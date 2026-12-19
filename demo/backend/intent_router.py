from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from service import load_dotenv_file

VALID_TARGET_FACETS = (
    "overall",
    "problem",
    "task",
    "method",
    "dataset",
    "contribution",
)

FACET_LABELS_VI: Dict[str, str] = {
    "overall": "Tổng thể",
    "problem": "Problem (Vấn đề)",
    "task": "Task (Nhiệm vụ)",
    "method": "Method (Phương pháp)",
    "dataset": "Dataset (Bộ dữ liệu)",
    "contribution": "Contribution (Đóng góp)",
}

PROVIDER_DISPLAY_LABELS: Dict[str, str] = {
    "gemini": "Gemini (Google AI Studio)",
    "bedrock_claude": "Claude Haiku 4.5 (AWS Bedrock)",
    "bedrock_deepseek": "DeepSeek (AWS Bedrock)",
    "bedrock": "AWS Bedrock",
    "anthropic": "Claude (Anthropic)",
    "deepseek": "DeepSeek API",
    "openai": "OpenAI",
    "openrouter": "OpenRouter",
    "groq": "Groq",
}

DEFAULT_PROVIDER_CONFIG: Dict[str, Dict[str, str]] = {
    "gemini": {
        "kind": "gemini",
        "api_key_env": "GEMINI_API_KEY",
        "model_env": "GEMINI_INTENT_MODEL",
        "default_model": "gemini-3.1-flash-lite,gemini-3.5-flash-lite,gemini-3.6-flash,gemini-3.8-flash",
        "base_url_env": "GEMINI_BASE_URL",
        "default_base_url": "https://generativelanguage.googleapis.com/v1beta",
    },
    "bedrock_claude": {
        "kind": "bedrock",
        "model_env": "BEDROCK_CLAUDE_MODEL",
        "default_model": "us.anthropic.claude-haiku-4-5-20251001-v1:0",
    },
    "bedrock_deepseek": {
        "kind": "bedrock",
        "model_env": "BEDROCK_DEEPSEEK_MODEL",
        "default_model": "deepseek.v3.2",
    },
    "bedrock": {
        "kind": "bedrock",
        "model_env": "BEDROCK_INTENT_MODEL",
        "default_model": "us.anthropic.claude-haiku-4-5-20251001-v1:0",
    },
    "anthropic": {
        "kind": "anthropic",
        "api_key_env": "ANTHROPIC_API_KEY",
        "model_env": "ANTHROPIC_INTENT_MODEL",
        "default_model": "claude-haiku-4-5",
        "base_url_env": "ANTHROPIC_BASE_URL",
        "default_base_url": "https://api.anthropic.com/v1",
    },
    "deepseek": {
        "kind": "openai_compatible",
        "api_key_env": "DEEPSEEK_API_KEY",
        "model_env": "DEEPSEEK_INTENT_MODEL",
        "default_model": "deepseek-chat",
        "base_url_env": "DEEPSEEK_BASE_URL",
        "default_base_url": "https://api.deepseek.com/v1",
    },
    "openai": {
        "kind": "openai_compatible",
        "api_key_env": "OPENAI_API_KEY",
        "model_env": "OPENAI_INTENT_MODEL",
        "default_model": "gpt-4o-mini",
        "base_url_env": "OPENAI_BASE_URL",
        "default_base_url": "https://api.openai.com/v1",
    },
    "openrouter": {
        "kind": "openai_compatible",
        "api_key_env": "OPENROUTER_API_KEY",
        "model_env": "OPENROUTER_INTENT_MODEL",
        "default_model": "google/gemini-2.5-flash",
        "base_url_env": "OPENROUTER_BASE_URL",
        "default_base_url": "https://openrouter.ai/api/v1",
    },
    "groq": {
        "kind": "openai_compatible",
        "api_key_env": "GROQ_API_KEY",
        "model_env": "GROQ_INTENT_MODEL",
        "default_model": "llama-3.1-8b-instant",
        "base_url_env": "GROQ_BASE_URL",
        "default_base_url": "https://api.groq.com/openai/v1",
    },
}

FALLBACK_SYSTEM_PROMPT = (
    "Classify the academic search query into one target_facet: "
    "problem, task, method, dataset, contribution, or overall. "
    'Return ONLY JSON: {"target_facet":"...","confidence":0.8,"reason":"1 short Vietnamese sentence"}'
)


def _extract_json_object(raw_text: str) -> Dict[str, Any]:
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("Empty LLM response")
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE).strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        text = fence_match.group(1).strip()
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("LLM response JSON is not an object")
    return parsed


def _is_rate_limit_error(exc: Exception) -> bool:
    if isinstance(exc, urllib.error.HTTPError) and exc.code == 429:
        return True
    msg = str(exc).lower()
    return "429" in msg or "rate limit" in msg or "throttl" in msg or "quota" in msg


class SearchIntentRouter:
    """Multi-provider LLM API router with ordered failover chain for search intent classification.

    Prompt is loaded from demo/backend/prompts/search_intent_router.md (or INTENT_PROMPT_PATH).
    """

    def __init__(self, demo_dir: Path, cache_size: int = 256) -> None:
        self.demo_dir = demo_dir
        self.env_path = demo_dir / ".env"
        self.default_prompt_path = demo_dir / "backend" / "prompts" / "search_intent_router.md"
        self._cache_size = cache_size
        self._cache: OrderedDict[Tuple[str, str], Dict[str, Any]] = OrderedDict()
        self._key_cursor: Dict[str, int] = {}

    def _get_env(self) -> Dict[str, str]:
        file_env = load_dotenv_file(self.env_path)
        merged = dict(file_env)
        for k, v in os.environ.items():
            if v is not None and v != "":
                merged[k] = v
        return merged

    def _load_system_prompt(self, env: Dict[str, str]) -> str:
        custom_path = (env.get("INTENT_PROMPT_PATH") or "").strip()
        prompt_path = (
            Path(custom_path)
            if custom_path and Path(custom_path).is_absolute()
            else ((self.demo_dir / custom_path).resolve() if custom_path else self.default_prompt_path)
        )
        try:
            if prompt_path.is_file():
                text = prompt_path.read_text(encoding="utf-8").strip()
                if text:
                    return text
        except OSError:
            pass
        return FALLBACK_SYSTEM_PROMPT

    def _resolve_provider_list(self, env: Dict[str, str]) -> List[str]:
        raw = (
            env.get("INTENT_LLM_PROVIDERS")
            or env.get("INTENT_LLM_PROVIDER")
            or "gemini,bedrock_claude,bedrock_deepseek"
        ).strip()
        items = [part.strip().lower() for part in raw.split(",") if part.strip()]
        if not items or all(item in ("disabled", "none", "off") for item in items):
            return []
        return [item for item in items if item not in ("disabled", "none", "off")]

    def _resolve_provider_config(self, provider: str, env: Dict[str, str], timeout_sec: float) -> Dict[str, Any]:
        spec = DEFAULT_PROVIDER_CONFIG.get(provider, DEFAULT_PROVIDER_CONFIG["openai"])
        kind = spec["kind"]
        single_override = len(self._resolve_provider_list(env)) == 1

        if kind == "bedrock":
            region = (env.get("AWS_REGION") or env.get("AWS_DEFAULT_REGION") or "us-east-1").strip()
            bearer_token = (
                env.get("BEDROCK_API_KEY")
                or env.get("AWS_BEARER_TOKEN_BEDROCK")
                or ""
            ).strip()
            access_key = (env.get("AWS_ACCESS_KEY_ID") or "").strip()
            secret_key = (env.get("AWS_SECRET_ACCESS_KEY") or "").strip()
            session_token = (env.get("AWS_SESSION_TOKEN") or "").strip()
            aws_profile = (env.get("AWS_PROFILE") or "").strip()
            raw_model = (
                (env.get("INTENT_LLM_MODEL") if single_override else "")
                or env.get(spec["model_env"])
                or spec["default_model"]
            ).strip()
            models = [m.strip() for m in raw_model.split(",") if m.strip()]
            configured = bool(bearer_token or (access_key and secret_key) or aws_profile)
            return {
                "provider": provider,
                "kind": "bedrock",
                "configured": configured,
                "model": models[0] if models else "",
                "models": models,
                "region": region,
                "bearer_token": bearer_token,
                "access_key": access_key,
                "secret_key": secret_key,
                "session_token": session_token,
                "aws_profile": aws_profile,
                "timeout_sec": timeout_sec,
            }

        raw_api_key = (
            (env.get("INTENT_LLM_API_KEY") if single_override else "")
            or env.get(spec["api_key_env"])
            or ""
        ).strip()
        api_keys = [k.strip() for k in raw_api_key.split(",") if k.strip()]
        raw_model = (
            (env.get("INTENT_LLM_MODEL") if single_override else "")
            or env.get(spec["model_env"])
            or spec["default_model"]
        ).strip()
        models = [m.strip() for m in raw_model.split(",") if m.strip()]
        base_url = (
            (env.get("INTENT_LLM_BASE_URL") if single_override else "")
            or env.get(spec["base_url_env"])
            or spec["default_base_url"]
        ).strip().rstrip("/")

        return {
            "provider": provider,
            "kind": kind,
            "configured": bool(api_keys),
            "api_key": api_keys[0] if api_keys else "",
            "api_keys": api_keys,
            "model": models[0] if models else "",
            "models": models,
            "base_url": base_url,
            "timeout_sec": timeout_sec,
        }

    def list_providers(self) -> Dict[str, Any]:
        env = self._get_env()
        chain = self._resolve_provider_list(env)
        # Always show providers in chain + default known ones that have credentials configured
        ordered_ids: List[str] = []
        for p in chain + ["gemini", "bedrock_claude", "bedrock_deepseek"]:
            if p not in ordered_ids:
                ordered_ids.append(p)

        options: List[Dict[str, Any]] = [
            {
                "id": "auto",
                "label": f"Tự động ({' → '.join(chain) if chain else 'Tắt'})",
                "model": "",
                "configured": bool(chain),
            }
        ]
        for pid in ordered_ids:
            cfg = self._resolve_provider_config(pid, env, timeout_sec=5.0)
            if pid in chain or cfg["configured"]:
                models_list: List[str] = cfg.get("models") or ([cfg["model"]] if cfg.get("model") else [])
                base_label = PROVIDER_DISPLAY_LABELS.get(pid, pid)
                if len(models_list) > 1:
                    for m_name in models_list:
                        options.append(
                            {
                                "id": f"{pid}:{m_name}",
                                "label": base_label,
                                "model": m_name,
                                "configured": bool(cfg["configured"]),
                            }
                        )
                else:
                    options.append(
                        {
                            "id": pid,
                            "label": base_label,
                            "model": cfg["model"],
                            "configured": bool(cfg["configured"]),
                        }
                    )
        options.append(
            {
                "id": "disabled",
                "label": "Tắt AI (chọn facet thủ công)",
                "model": "",
                "configured": True,
            }
        )
        return {
            "default_provider": "auto",
            "active_chain": chain,
            "prompt_file": str(self.default_prompt_path.name),
            "providers": options,
        }

    def _post_json(
        self,
        url: str,
        payload: Dict[str, Any],
        headers: Dict[str, str],
        timeout_sec: float,
    ) -> Dict[str, Any]:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw)

    def _call_gemini(self, query: str, cfg: Dict[str, Any], system_prompt: str) -> str:
        model = urllib.parse.quote(cfg["model"], safe="-._")
        api_key = urllib.parse.quote(cfg["api_key"], safe="")
        url = f"{cfg['base_url']}/models/{model}:generateContent?key={api_key}"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": f"Search query: {query}"}]}],
            "generationConfig": {
                "temperature": 0.0,
                "maxOutputTokens": 180,
                "responseMimeType": "application/json",
            },
        }
        data = self._post_json(
            url,
            payload,
            headers={"Content-Type": "application/json"},
            timeout_sec=cfg["timeout_sec"],
        )
        candidates = data.get("candidates") or []
        if not candidates:
            raise ValueError("Gemini returned no candidates")
        parts = candidates[0].get("content", {}).get("parts") or []
        return "".join(str(p.get("text") or "") for p in parts).strip()

    def _call_bedrock(self, query: str, cfg: Dict[str, Any], system_prompt: str) -> str:
        if cfg["bearer_token"]:
            model_id = urllib.parse.quote(cfg["model"], safe="")
            url = f"https://bedrock-runtime.{cfg['region']}.amazonaws.com/model/{model_id}/converse"
            payload = {
                "system": [{"text": system_prompt}],
                "messages": [{"role": "user", "content": [{"text": f"Search query: {query}"}]}],
                "inferenceConfig": {"maxTokens": 200, "temperature": 0.0},
            }
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {cfg['bearer_token']}",
            }
            data = self._post_json(url, payload, headers=headers, timeout_sec=cfg["timeout_sec"])
            blocks = data.get("output", {}).get("message", {}).get("content") or []
            return "".join(
                str(b.get("text") or "") for b in blocks if isinstance(b, dict) and "text" in b
            ).strip()

        try:
            import boto3  # type: ignore
            from botocore.config import Config  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "AWS Bedrock cần AWS_BEARER_TOKEN_BEDROCK hoặc cài boto3 (pip install boto3)"
            ) from exc

        session_kwargs: Dict[str, Any] = {"region_name": cfg["region"]}
        if cfg["aws_profile"]:
            session_kwargs["profile_name"] = cfg["aws_profile"]
        elif cfg["access_key"] and cfg["secret_key"]:
            session_kwargs["aws_access_key_id"] = cfg["access_key"]
            session_kwargs["aws_secret_access_key"] = cfg["secret_key"]
            if cfg["session_token"]:
                session_kwargs["aws_session_token"] = cfg["session_token"]

        session = boto3.Session(**session_kwargs)
        client = session.client(
            "bedrock-runtime",
            config=Config(
                connect_timeout=cfg["timeout_sec"],
                read_timeout=cfg["timeout_sec"],
                retries={"max_attempts": 1},
            ),
        )
        response = client.converse(
            modelId=cfg["model"],
            system=[{"text": system_prompt}],
            messages=[{"role": "user", "content": [{"text": f"Search query: {query}"}]}],
            inferenceConfig={"maxTokens": 200, "temperature": 0.0},
        )
        blocks = response.get("output", {}).get("message", {}).get("content") or []
        return "".join(
            str(b.get("text") or "") for b in blocks if isinstance(b, dict) and "text" in b
        ).strip()

    def _call_anthropic(self, query: str, cfg: Dict[str, Any], system_prompt: str) -> str:
        url = f"{cfg['base_url']}/messages"
        payload = {
            "model": cfg["model"],
            "max_tokens": 180,
            "temperature": 0.0,
            "system": system_prompt,
            "messages": [{"role": "user", "content": f"Search query: {query}"}],
        }
        headers = {
            "Content-Type": "application/json",
            "x-api-key": cfg["api_key"],
            "anthropic-version": "2023-06-01",
        }
        data = self._post_json(url, payload, headers=headers, timeout_sec=cfg["timeout_sec"])
        blocks = data.get("content") or []
        return "".join(
            str(b.get("text") or "") for b in blocks if isinstance(b, dict) and b.get("type") == "text"
        ).strip()

    def _call_openai_compatible(self, query: str, cfg: Dict[str, Any], system_prompt: str) -> str:
        url = f"{cfg['base_url']}/chat/completions"
        payload: Dict[str, Any] = {
            "model": cfg["model"],
            "temperature": 0.0,
            "max_tokens": 200,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Search query: {query}"},
            ],
        }
        if cfg["provider"] in ("openai", "deepseek", "groq"):
            payload["response_format"] = {"type": "json_object"}
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg['api_key']}",
        }
        if cfg["provider"] == "openrouter":
            headers["HTTP-Referer"] = "http://localhost:5173"
            headers["X-Title"] = "DS300 FacetRec Demo"
        data = self._post_json(url, payload, headers=headers, timeout_sec=cfg["timeout_sec"])
        choices = data.get("choices") or []
        if not choices:
            raise ValueError(f"{cfg['provider']} returned no choices")
        return str(choices[0].get("message", {}).get("content") or "").strip()

    def _call_provider(self, query: str, cfg: Dict[str, Any], system_prompt: str) -> Tuple[str, str]:
        kind = cfg["kind"]
        models: List[str] = cfg.get("models") or ([cfg["model"]] if cfg.get("model") else [])
        if not models:
            raise ValueError(f"Missing model for {cfg['provider']}")

        if kind == "bedrock":
            last_exc: Optional[Exception] = None
            for model_name in models:
                try:
                    return self._call_bedrock(query, {**cfg, "model": model_name}, system_prompt), model_name
                except Exception as exc:
                    last_exc = exc
            assert last_exc is not None
            raise last_exc

        api_keys: List[str] = cfg.get("api_keys") or ([cfg["api_key"]] if cfg.get("api_key") else [])
        if not api_keys:
            raise ValueError(f"Missing API key for {cfg['provider']}")

        provider_name = cfg["provider"]
        last_exc = None
        for model_name in models:
            start_idx = self._key_cursor.get(provider_name, 0) % len(api_keys)
            for offset in range(len(api_keys)):
                idx = (start_idx + offset) % len(api_keys)
                key_cfg = {**cfg, "api_key": api_keys[idx], "model": model_name}
                try:
                    if kind == "gemini":
                        out = self._call_gemini(query, key_cfg, system_prompt)
                    elif kind == "anthropic":
                        out = self._call_anthropic(query, key_cfg, system_prompt)
                    else:
                        out = self._call_openai_compatible(query, key_cfg, system_prompt)
                    self._key_cursor[provider_name] = (idx + 1) % len(api_keys)
                    return out, model_name
                except Exception as exc:
                    last_exc = exc
                    self._key_cursor[provider_name] = (idx + 1) % len(api_keys)
                    continue
        assert last_exc is not None
        raise last_exc

    def detect_intent_sync(self, query: str, provider_override: Optional[str] = None) -> Dict[str, Any]:
        t0 = time.perf_counter()
        q = " ".join((query or "").split()).strip()
        env = self._get_env()
        override = (provider_override or "auto").strip()
        override_low = override.lower()
        pinned_model: Optional[str] = None

        if override_low in ("disabled", "none", "off"):
            providers: List[str] = []
        elif override_low and override_low != "auto":
            if ":" in override:
                p_part, m_part = override.split(":", 1)
                providers = [p_part.strip().lower()]
                pinned_model = m_part.strip() or None
            else:
                providers = [override_low]
        else:
            providers = self._resolve_provider_list(env)

        timeout_raw = env.get("INTENT_LLM_TIMEOUT_SEC") or "5"
        try:
            timeout_sec = max(1.0, min(20.0, float(timeout_raw)))
        except ValueError:
            timeout_sec = 5.0

        if len(q) < 2:
            return {
                "query": q,
                "target_facet": "overall",
                "confidence": 1.0,
                "reason": "Truy vấn ngắn — mặc định gợi ý tổng thể (Overall).",
                "provider": providers[0] if providers else "disabled",
                "model": "",
                "source": "fallback",
                "rate_limited": False,
                "warning": None,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            }

        if not providers:
            return {
                "query": q,
                "target_facet": "overall",
                "confidence": 1.0,
                "reason": "LLM Intent Router đang tắt — chọn facet thủ công nếu muốn.",
                "provider": "disabled",
                "model": "",
                "source": "fallback",
                "rate_limited": False,
                "warning": None,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            }

        chain_sig = f"{','.join(providers)}:{pinned_model or ''}"
        cache_key = (chain_sig, q.lower())
        cached = self._cache.get(cache_key)
        if cached is not None:
            self._cache.move_to_end(cache_key)
            return {
                **cached,
                "query": q,
                "source": "cache",
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            }

        system_prompt = self._load_system_prompt(env)
        errors: List[str] = []
        skipped_unconfigured: List[str] = []
        saw_rate_limit = False

        for provider in providers:
            cfg = self._resolve_provider_config(provider, env, timeout_sec)
            if pinned_model:
                cfg = {**cfg, "model": pinned_model, "models": [pinned_model]}
            if not cfg["configured"]:
                skipped_unconfigured.append(provider)
                continue

            try:
                raw_text, used_model = self._call_provider(q, cfg, system_prompt)
                parsed = _extract_json_object(raw_text)
                raw_facet = str(parsed.get("target_facet") or "overall").strip().lower()
                target_facet = raw_facet if raw_facet in VALID_TARGET_FACETS else "overall"

                try:
                    confidence = max(0.0, min(1.0, float(parsed.get("confidence", 0.75))))
                except (TypeError, ValueError):
                    confidence = 0.75

                reason = str(parsed.get("reason") or "").strip()
                if not reason:
                    reason = f"Phân tích truy vấn hướng về khía cạnh {FACET_LABELS_VI[target_facet]}."

                result = {
                    "query": q,
                    "target_facet": target_facet,
                    "confidence": round(confidence, 3),
                    "reason": reason,
                    "provider": provider,
                    "model": used_model,
                    "source": "llm_api",
                    "rate_limited": False,
                    "warning": None,
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                }
                self._cache[cache_key] = result
                if len(self._cache) > self._cache_size:
                    self._cache.popitem(last=False)
                return result
            except Exception as exc:
                if _is_rate_limit_error(exc):
                    saw_rate_limit = True
                    errors.append(f"{provider}(429 Rate Limit)")
                else:
                    errors.append(f"{provider}({type(exc).__name__})")

        if saw_rate_limit:
            warning = (
                f"API tạm vượt giới hạn tốc độ (429 Rate Limit: {', '.join(errors)}) — "
                "tự động chuyển sang Tổng thể. Bạn có thể đổi model AI hoặc bấm chọn 5 nút facet thủ công."
            )
            reason = warning
        elif errors:
            warning = (
                f"Không thể gọi LLM API ({', '.join(errors)}) — tự động chuyển sang Tổng thể."
            )
            reason = warning
        else:
            warning = (
                f"Chưa cấu hình API key cho [{', '.join(skipped_unconfigured)}] trong demo/.env — "
                "đang dùng gợi ý Tổng thể."
            )
            reason = warning

        return {
            "query": q,
            "target_facet": "overall",
            "confidence": 0.0,
            "reason": reason,
            "provider": providers[0],
            "model": "",
            "source": "fallback",
            "rate_limited": saw_rate_limit,
            "warning": warning,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        }
