from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import re
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from schemas import (
    ExploreConferenceItem,
    ExploreOpenPaperRequest,
    ExploreOpenPaperResponse,
    ExplorePaperItem,
    ExploreProfileItem,
    ExploreProfileResponse,
    ExploreProfileSyncRequest,
    ExploreRecommendationItem,
    ExploreRecommendationsResponse,
    ExploreSearchResponse,
    FacetKey,
)
from service import (
    BO4_CONFIG_BY_EMB,
    CONF_FACET_FIRST_TOP_M,
    CONF_SOFTMAX_K,
    CONF_SOFTMAX_TAU,
    CONF_VENUE_ALIGNED_WEIGHTS,
    FIXED_WEIGHTS,
    build_tfidf_vector,
    normalize_embedding_model,
)

FACETS: List[FacetKey] = ["problem", "task", "method", "dataset", "contribution"]
FIELDS: List[str] = ["whole_text", *FACETS]


def reconstruct_openalex_abstract(inverted_index: Optional[Dict[str, List[int]]]) -> str:
    if not inverted_index or not isinstance(inverted_index, dict):
        return ""
    pos_to_word: Dict[int, str] = {}
    for word, positions in inverted_index.items():
        if not isinstance(positions, list):
            continue
        for pos in positions:
            pos_to_word[int(pos)] = word
    if not pos_to_word:
        return ""
    max_pos = max(pos_to_word.keys())
    return " ".join(pos_to_word.get(i, "") for i in range(max_pos + 1)).strip()


def _tokenize_simple(text: str) -> List[str]:
    return [t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) >= 2]


def _pack_vectors(vecs: Dict[str, np.ndarray], dim: int = 768) -> bytes:
    arr = np.zeros((len(FIELDS), dim), dtype=np.float32)
    for i, f in enumerate(FIELDS):
        v = vecs.get(f)
        if v is not None and v.shape == (dim,):
            arr[i] = v.astype(np.float32)
    return arr.tobytes()


def _unpack_vectors(blob: Optional[bytes], dim: int = 768) -> Dict[str, np.ndarray]:
    if not blob:
        return {f: np.zeros(dim, dtype=np.float32) for f in FIELDS}
    arr = np.frombuffer(blob, dtype=np.float32)
    if arr.size != len(FIELDS) * dim:
        return {f: np.zeros(dim, dtype=np.float32) for f in FIELDS}
    arr = arr.reshape((len(FIELDS), dim))
    return {f: arr[i].copy() for i, f in enumerate(FIELDS)}


class ExploreEngine:
    """Shopee-style Hybrid Paper Search + 5-Facet Mean-Vector User Profile Engine.

    Syncs 100% with data/exp_b/multifacet_v1:
    - Encoders: Sentence-BERT all-mpnet-base-v2 (768d, default), SPECTER2 (768d), and TF-IDF baseline
    - PRESENT-facet masking for both mean user profile and normalized cosine aggregation
    - Persistent SQLite storage for cached external papers and per-user reading profiles
    """

    def __init__(self, service: Any, db_path: Path) -> None:
        self.service = service
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.dim = 768
        if self.service.corpus_dense.get("whole_text") is not None:
            self.dim = int(self.service.corpus_dense["whole_text"].shape[1])

        # Precompute lowercase title index and O(1) KB lookup tables
        self._pid_to_idx: Dict[str, int] = {
            pid: i for i, pid in enumerate(self.service.corpus_pids)
        }
        self._title_to_pid: Dict[str, str] = {}
        self._local_search_index: List[Tuple[str, str, set[str], Optional[int]]] = []
        for pid in self.service.corpus_pids:
            p = self.service.papers[pid]
            t_low = p.title.strip().lower()
            if t_low and t_low not in self._title_to_pid:
                self._title_to_pid[t_low] = pid
            toks = set(_tokenize_simple(f"{p.title} {p.venue or ''}"))
            self._local_search_index.append((pid, t_low, toks, p.year))

        # In-memory cache for encoded non-KB profile papers: (emb_key, cache_key) -> (vecs, masks)
        self._ext_vec_cache: Dict[
            Tuple[str, str], Tuple[Dict[str, np.ndarray], Dict[str, bool]]
        ] = {}
        # In-memory TTL cache for external search (OpenAlex / arXiv): q_low -> (ts, items, warning)
        self._ext_search_cache: Dict[
            str, Tuple[float, List[ExplorePaperItem], Optional[str]]
        ] = {}

        # Precompute deterministic Cold-Start order:
        # 1) Facet completeness (5/5 facets first) + Recency (newer year first)
        # 2) Round-robin across real conferences (excluding dataset-source tags like CSFCUBE/SCIFACT)
        #    for broad topic/venue exploration on page 1, followed by remaining corpus papers.
        self._cold_start_pids: List[str] = self._build_cold_start_order()

        self._init_db()

    def _build_cold_start_order(self) -> List[str]:
        non_venue_tags = {"", "CSFCUBE", "SCIFACT"}
        venue_buckets: Dict[str, List[Tuple[int, int, str]]] = {}
        other_papers: List[Tuple[int, int, str]] = []

        for pid in self.service.corpus_pids:
            p = self.service.papers[pid]
            pf = self.service.paper_facets.get(pid, {})
            facet_count = sum(1 for f in FACETS if pf.get(f))
            year = int(p.year) if isinstance(p.year, int) else 0
            raw_venue = (p.venue or "").strip()
            entry = (facet_count, year, pid)
            if raw_venue.upper() not in non_venue_tags:
                venue_buckets.setdefault(raw_venue, []).append(entry)
            else:
                other_papers.append(entry)

        for entries in venue_buckets.values():
            entries.sort(key=lambda x: (-x[0], -x[1], x[2]))

        ordered_venues = sorted(
            venue_buckets.keys(),
            key=lambda v: (
                -venue_buckets[v][0][0],
                -venue_buckets[v][0][1],
                -len(venue_buckets[v]),
                v,
            ),
        )

        ordered_pids: List[str] = []
        round_idx = 0
        while True:
            added_in_round = False
            for v in ordered_venues:
                bucket = venue_buckets[v]
                if round_idx < len(bucket):
                    ordered_pids.append(bucket[round_idx][2])
                    added_in_round = True
            if not added_in_round:
                break
            round_idx += 1

        other_papers.sort(key=lambda x: (-x[0], -x[1], x[2]))
        ordered_pids.extend(pid for _, _, pid in other_papers)
        return ordered_pids

    def _resolve_kb_pid(self, paper_id: Optional[str], title: Optional[str] = None) -> Optional[str]:
        """Resolve a profile/analysis paper_id or title to a canonical Local KB paper_id (PXXXXXX)."""
        pid = (paper_id or "").strip()
        if pid in self._pid_to_idx:
            return pid
        if pid.upper() in self._pid_to_idx:
            return pid.upper()
        m = re.match(r"^ana_(?:kb|pre_ex)_(p\d+)(?:_|$)", pid, flags=re.IGNORECASE)
        if m:
            cand = m.group(1).upper()
            if cand in self._pid_to_idx:
                return cand
        t_low = (title or "").strip().lower()
        if t_low and t_low in self._title_to_pid:
            return self._title_to_pid[t_low]
        return None

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cached_papers (
                    paper_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    abstract TEXT NOT NULL,
                    authors_json TEXT NOT NULL,
                    year INTEGER,
                    venue TEXT,
                    url TEXT,
                    cited_by_count INTEGER,
                    source TEXT NOT NULL,
                    facets_json TEXT NOT NULL,
                    extraction_source TEXT NOT NULL,
                    bert_vecs_blob BLOB,
                    bert_masks_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS profile_interactions (
                    user_id TEXT NOT NULL,
                    paper_id TEXT NOT NULL,
                    analysis_id TEXT,
                    title TEXT NOT NULL,
                    abstract TEXT NOT NULL,
                    authors_json TEXT NOT NULL,
                    year INTEGER,
                    venue TEXT,
                    url TEXT,
                    source TEXT NOT NULL,
                    facets_json TEXT NOT NULL,
                    extraction_source TEXT NOT NULL,
                    bert_vecs_blob BLOB,
                    bert_masks_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, paper_id)
                )
                """
            )
            # Safe migration for existing SQLite databases created before analysis_id was added
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(profile_interactions)").fetchall()
            }
            if "analysis_id" not in cols:
                conn.execute("ALTER TABLE profile_interactions ADD COLUMN analysis_id TEXT")
            # Persistent per-encoder vector store for external (non-KB) papers.
            # Flag is_external=1 marks papers outside the 4,210 standardized KB corpus:
            # they are used only to build user profiles and NEVER recommended as candidates.
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS external_paper_vectors (
                    paper_id TEXT NOT NULL,
                    emb_key TEXT NOT NULL,
                    is_external INTEGER NOT NULL DEFAULT 1,
                    content_hash TEXT NOT NULL,
                    vecs_blob BLOB NOT NULL,
                    masks_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (paper_id, emb_key)
                )
                """
            )
            conn.commit()

    @staticmethod
    def _external_content_hash(
        title: str, abstract: str, facets_map: Dict[str, Any]
    ) -> str:
        payload = json.dumps(
            {
                "t": (title or "").strip(),
                "a": (abstract or "").strip(),
                "f": {
                    f: [str(x).strip() for x in (facets_map.get(f) or []) if str(x).strip()]
                    for f in FACETS
                },
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]

    def _load_external_vectors_db(
        self, emb_key: str, paper_ids: List[str]
    ) -> Dict[str, Tuple[str, Dict[str, np.ndarray], Dict[str, bool]]]:
        if not paper_ids:
            return {}
        placeholders = ",".join("?" for _ in paper_ids)
        with self._connect() as conn:
            db_rows = conn.execute(
                f"""
                SELECT paper_id, content_hash, vecs_blob, masks_json
                FROM external_paper_vectors
                WHERE emb_key = ? AND is_external = 1 AND paper_id IN ({placeholders})
                """,
                [emb_key, *paper_ids],
            ).fetchall()
        out: Dict[str, Tuple[str, Dict[str, np.ndarray], Dict[str, bool]]] = {}
        for r in db_rows:
            vecs = _unpack_vectors(r["vecs_blob"], self.dim)
            masks = json.loads(r["masks_json"] or "{}")
            for f in FIELDS:
                masks.setdefault(f, False)
            out[r["paper_id"]] = (r["content_hash"], vecs, masks)
        return out

    def _save_external_vectors_db(
        self,
        emb_key: str,
        entries: List[Tuple[str, str, Dict[str, np.ndarray], Dict[str, bool]]],
    ) -> None:
        if not entries:
            return
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO external_paper_vectors (
                    paper_id, emb_key, is_external, content_hash, vecs_blob, masks_json, updated_at
                ) VALUES (?, ?, 1, ?, ?, ?, ?)
                """,
                [
                    (
                        pid,
                        emb_key,
                        c_hash,
                        _pack_vectors(vecs, self.dim),
                        json.dumps(masks),
                        now_iso,
                    )
                    for pid, c_hash, vecs, masks in entries
                ],
            )
            conn.commit()

    # ------------------------------------------------------------------
    # 1. Hybrid Search (Local 4,210 KB + Cached + Live OpenAlex up to present)
    # ------------------------------------------------------------------
    def _search_local(self, query: str, limit: int) -> List[ExplorePaperItem]:
        q_low = query.strip().lower()
        q_toks = _tokenize_simple(q_low)
        if not q_low:
            return []

        scored: List[Tuple[float, ExplorePaperItem]] = []
        seen_titles: set[str] = set()

        # Check cached external papers first
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM cached_papers ORDER BY created_at DESC").fetchall()
        for r in rows:
            t_low = (r["title"] or "").strip().lower()
            t_toks = set(_tokenize_simple(r["title"]))
            score = 0.0
            if q_low in t_low:
                score += 3.0 + (1.0 if t_low.startswith(q_low) else 0.0)
            if q_toks:
                overlap = sum(1 for t in q_toks if t in t_toks) / len(q_toks)
                score += 2.0 * overlap
            if score >= 0.8:
                seen_titles.add(t_low)
                abstract = r["abstract"] or ""
                scored.append(
                    (
                        score,
                        ExplorePaperItem(
                            paper_id=r["paper_id"],
                            title=r["title"],
                            abstract=abstract,
                            abstract_snippet=abstract[:240] + ("..." if len(abstract) > 240 else ""),
                            authors=json.loads(r["authors_json"] or "[]"),
                            year=r["year"],
                            venue=r["venue"],
                            url=r["url"],
                            cited_by_count=r["cited_by_count"],
                            source="cached",
                            has_facets=True,
                        ),
                    )
                )

        # Search 4,210 local corpus papers
        for pid, t_low, t_toks, year in self._local_search_index:
            if t_low in seen_titles:
                continue
            score = 0.0
            if q_low in t_low:
                score += 3.0 + (1.0 if t_low.startswith(q_low) else 0.0)
            if q_toks:
                overlap = sum(1 for t in q_toks if t in t_toks) / len(q_toks)
                score += 2.0 * overlap
            if score < 0.75:
                continue
            p = self.service.papers[pid]
            abstract = p.abstract or ""
            scored.append(
                (
                    score,
                    ExplorePaperItem(
                        paper_id=pid,
                        title=p.title,
                        abstract=abstract,
                        abstract_snippet=abstract[:240] + ("..." if len(abstract) > 240 else ""),
                        authors=p.authors,
                        year=year,
                        venue=p.venue,
                        url=p.url,
                        cited_by_count=None,
                        source="local",
                        has_facets=True,
                    ),
                )
            )

        scored.sort(key=lambda x: (-x[0], -(x[1].year or 0), x[1].paper_id))
        return [item for _, item in scored[:limit]]

    def _get_openalex_api_key(self) -> str:
        key = (os.environ.get("OPENALEX_API_KEY") or self.service.env.get("OPENALEX_API_KEY") or "").strip()
        if not key:
            # Hot-read demo/.env in case user pasted the key after uvicorn started
            from service import load_dotenv_file

            fresh_env = load_dotenv_file(self.service.demo_dir / ".env")
            key = (fresh_env.get("OPENALEX_API_KEY") or "").strip()
            if key:
                self.service.env["OPENALEX_API_KEY"] = key
        return key

    def _search_arxiv_sync(self, query: str, limit: int) -> Tuple[List[ExplorePaperItem], Optional[str]]:
        cleaned = re.sub(r"[/\\]+", " ", query.strip())
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if not cleaned:
            return [], None
        params = urllib.parse.urlencode(
            {
                "search_query": f"all:{cleaned}",
                "start": "0",
                "max_results": str(min(max(limit, 5), 15)),
                "sortBy": "relevance",
                "sortOrder": "descending",
            }
        )
        url = f"https://export.arxiv.org/api/query?{params}"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "DS300-FacetRec-Demo/1.0 (academic research demo)",
                "Accept": "application/atom+xml",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=4.0) as resp:
                xml_bytes = resp.read()
        except Exception as exc:
            return [], f"arXiv API tạm thời không phản hồi ({exc.__class__.__name__})"

        ns = {"atom": "http://www.w3.org/2005/Atom"}
        try:
            root = ET.fromstring(xml_bytes)
        except Exception:
            return [], "Không thể phân tích dữ liệu trả về từ arXiv API"

        items: List[ExplorePaperItem] = []
        for entry in root.findall("atom:entry", ns):
            raw_id = (entry.findtext("atom:id", default="", namespaces=ns) or "").strip()
            title = re.sub(
                r"\s+",
                " ",
                (entry.findtext("atom:title", default="", namespaces=ns) or ""),
            ).strip()
            abstract = re.sub(
                r"\s+",
                " ",
                (entry.findtext("atom:summary", default="", namespaces=ns) or ""),
            ).strip()
            if not title or not abstract or not raw_id:
                continue
            arxiv_slug = raw_id.rsplit("/", 1)[-1]
            paper_id = f"ARXIV_{arxiv_slug}"
            authors = [
                (a.findtext("atom:name", default="", namespaces=ns) or "").strip()
                for a in entry.findall("atom:author", ns)[:5]
            ]
            authors = [a for a in authors if a]
            published = (entry.findtext("atom:published", default="", namespaces=ns) or "").strip()
            year: Optional[int] = None
            if len(published) >= 4 and published[:4].isdigit():
                year = int(published[:4])
            items.append(
                ExplorePaperItem(
                    paper_id=paper_id,
                    title=title,
                    abstract=abstract,
                    abstract_snippet=abstract[:240] + ("..." if len(abstract) > 240 else ""),
                    authors=authors,
                    year=year,
                    venue="arXiv",
                    url=raw_id,
                    cited_by_count=None,
                    source="openalex",
                    has_facets=False,
                )
            )
        return items[:limit], None

    def _search_openalex_sync(self, query: str, limit: int) -> Tuple[List[ExplorePaperItem], Optional[str]]:
        q_clean = query.strip()
        if not q_clean:
            return [], None

        cache_key = f"{q_clean.lower()}|{limit}"
        cached = self._ext_search_cache.get(cache_key)
        if cached is not None and (time.time() - cached[0]) < 600.0:
            return cached[1], cached[2]

        api_key = self._get_openalex_api_key()
        query_params: Dict[str, str] = {
            "search": q_clean,
            "filter": "has_abstract:true,primary_topic.field.id:fields/17",
            "per-page": str(min(max(limit, 5), 20)),
            "select": "id,title,abstract_inverted_index,publication_year,authorships,primary_location,cited_by_count,doi",
        }
        headers = {
            "User-Agent": "DS300-FacetRec-Demo/1.0 (academic research demo)",
            "Accept": "application/json",
        }
        if api_key:
            query_params["api_key"] = api_key
            headers["Authorization"] = f"Bearer {api_key}"

        url = f"https://api.openalex.org/works?{urllib.parse.urlencode(query_params)}"
        req = urllib.request.Request(url, headers=headers)
        oa_err_msg: Optional[str] = None
        data: Dict[str, Any] = {}
        try:
            with urllib.request.urlopen(req, timeout=4.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                oa_err_msg = "OpenAlex hết hạn mức miễn phí (HTTP 429)"
            else:
                oa_err_msg = f"OpenAlex tạm thời không phản hồi (HTTP {exc.code})"
        except Exception as exc:
            oa_err_msg = f"OpenAlex tạm thời không phản hồi ({exc.__class__.__name__})"

        if oa_err_msg is not None:
            arxiv_items, arxiv_err = self._search_arxiv_sync(q_clean, limit)
            if arxiv_items:
                warn = f"{oa_err_msg} — tự động chuyển sang tìm bài mới qua arXiv API."
                self._ext_search_cache[cache_key] = (time.time(), arxiv_items, warn)
                return arxiv_items, warn
            final_warn = f"{oa_err_msg}. Thêm OPENALEX_API_KEY vào demo/.env để tăng hạn mức."
            if arxiv_err:
                final_warn = f"{oa_err_msg}; {arxiv_err}"
            return [], final_warn

        items: List[ExplorePaperItem] = []
        for w in data.get("results", []):
            title = (w.get("title") or "").strip()
            if not title:
                continue
            abstract = reconstruct_openalex_abstract(w.get("abstract_inverted_index"))
            if not abstract:
                continue
            oa_raw_id = (w.get("id") or "").rsplit("/", 1)[-1]
            if not oa_raw_id:
                continue
            paper_id = f"OA_{oa_raw_id}"
            authors = []
            for a in (w.get("authorships") or [])[:5]:
                name = (a.get("author") or {}).get("display_name")
                if name:
                    authors.append(name)
            venue = None
            pl = w.get("primary_location") or {}
            src = pl.get("source") or {}
            if src.get("display_name"):
                venue = str(src["display_name"])
            paper_url = w.get("doi") or pl.get("landing_page_url") or w.get("id")
            items.append(
                ExplorePaperItem(
                    paper_id=paper_id,
                    title=title,
                    abstract=abstract,
                    abstract_snippet=abstract[:240] + ("..." if len(abstract) > 240 else ""),
                    authors=authors,
                    year=w.get("publication_year"),
                    venue=venue,
                    url=paper_url,
                    cited_by_count=w.get("cited_by_count"),
                    source="openalex",
                    has_facets=False,
                )
            )
        res_items = items[:limit]
        self._ext_search_cache[cache_key] = (time.time(), res_items, None)
        return res_items, None

    async def search(
        self,
        query: str,
        limit: int = 12,
        include_external: bool = True,
        scope: str = "all",
    ) -> ExploreSearchResponse:
        t0 = time.perf_counter()
        q = query.strip()
        if not q:
            return ExploreSearchResponse(
                query="",
                total=0,
                local_count=0,
                external_count=0,
                latency_ms=0.0,
                items=[],
            )

        effective_scope = (scope or "all").lower()
        if not include_external and effective_scope == "all":
            effective_scope = "local"

        local_items: List[ExplorePaperItem] = []
        external_items: List[ExplorePaperItem] = []
        external_warning: Optional[str] = None

        if effective_scope in ("all", "local"):
            local_items = self._search_local(q, limit=limit)

        if effective_scope in ("all", "external"):
            external_items, external_warning = await asyncio.to_thread(
                self._search_openalex_sync, q, limit
            )

        # Interleave / merge with title deduplication (keep newer OpenAlex + Local)
        seen_titles = {it.title.strip().lower() for it in local_items}
        unique_ext = [
            it for it in external_items if it.title.strip().lower() not in seen_titles
        ]

        # Present balanced mix: up to half local, half OpenAlex (or fill from whichever has more)
        merged: List[ExplorePaperItem] = []
        if effective_scope == "local":
            merged = local_items[:limit]
        elif effective_scope == "external":
            merged = external_items[:limit]
        elif unique_ext and local_items:
            half = max(1, limit // 2)
            merged.extend(unique_ext[:half])
            merged.extend(local_items[: limit - len(merged)])
            if len(merged) < limit:
                used_ids = {m.paper_id for m in merged}
                for it in unique_ext + local_items:
                    if it.paper_id not in used_ids and len(merged) < limit:
                        merged.append(it)
                        used_ids.add(it.paper_id)
        else:
            merged = (local_items + unique_ext)[:limit]

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return ExploreSearchResponse(
            query=q,
            total=len(merged),
            local_count=sum(1 for x in merged if x.source in ("local", "cached")),
            external_count=sum(1 for x in merged if x.source == "openalex"),
            external_warning=external_warning,
            latency_ms=elapsed_ms,
            items=merged,
        )

    # ------------------------------------------------------------------
    # 2. Open Paper -> Extract 5 Facets -> Encode BERT -> Save Profile -> Related Papers
    # ------------------------------------------------------------------
    def _encode_6fields_single(
        self, title: str, abstract: str, facets: Dict[FacetKey, List[str]]
    ) -> Tuple[Dict[str, np.ndarray], Dict[str, bool]]:
        texts_map: Dict[str, str] = {
            "whole_text": f"{title.strip()}. {abstract.strip()}".strip(". ")
        }
        for f in FACETS:
            concepts = [c.strip() for c in facets.get(f, []) if c and c.strip()]
            texts_map[f] = "; ".join(concepts)

        non_empty = [f for f in FIELDS if texts_map[f]]
        vecs: Dict[str, np.ndarray] = {f: np.zeros(self.dim, dtype=np.float32) for f in FIELDS}
        masks: Dict[str, bool] = {f: False for f in FIELDS}

        if non_empty:
            model = self.service._get_dense_model()
            embs = model.encode(
                [texts_map[f] for f in non_empty],
                normalize_embeddings=True,
                show_progress_bar=False,
                convert_to_numpy=True,
            )
            for idx, f in enumerate(non_empty):
                vecs[f] = embs[idx].astype(np.float32)
                masks[f] = True
        return vecs, masks

    def _extract_facets_for_external(
        self, title: str, abstract: str, use_llm: bool
    ) -> Tuple[Dict[FacetKey, List[str]], str]:
        if use_llm and self.service.model_runner.enable_real_llm:
            try:
                model_key = self.service.model_runner.loaded_model_key or "Qwen3-4B"
                if not self.service.model_runner.loaded_model_key:
                    self.service.model_runner.load_model(model_key)
                raw = self.service.model_runner.extract_facets(title, abstract, model_key)
                facets_out: Dict[FacetKey, List[str]] = {}
                for f in FACETS:
                    fo = raw.get(f)
                    if fo is not None and hasattr(fo, "items"):
                        facets_out[f] = [
                            item.concept.strip()
                            for item in fo.items
                            if getattr(item, "concept", "").strip()
                        ]
                    else:
                        facets_out[f] = []
                return facets_out, model_key
            except Exception:
                pass

        # Fast heuristic extraction (when LLM not loaded or user chooses instant preview)
        h_out = self.service._extract_heuristic_facets(title, abstract)
        facets_out = {
            f: [item.concept for item in h_out[f].items if item.concept.strip()]
            for f in FACETS
        }
        return facets_out, "heuristic_fast"

    def preview_paper(self, paper_id: str, user_id: str = "") -> Optional[Dict[str, Any]]:
        """Read-only preview of a paper from Local KB or cached_papers without mutating profile."""
        pid = paper_id.strip()
        in_profile = False
        if user_id.strip():
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT 1 FROM profile_interactions WHERE user_id = ? AND paper_id = ?",
                    (user_id.strip(), pid),
                ).fetchone()
                in_profile = row is not None

        if pid in self.service.papers:
            p = self.service.papers[pid]
            abstract = p.abstract or ""
            return {
                "paper": ExplorePaperItem(
                    paper_id=pid,
                    title=p.title,
                    abstract=abstract,
                    abstract_snippet=abstract[:240] + ("..." if len(abstract) > 240 else ""),
                    authors=p.authors,
                    year=p.year,
                    venue=p.venue,
                    url=p.url,
                    cited_by_count=None,
                    source="local",
                    has_facets=True,
                ),
                "in_profile": in_profile,
                "is_analyzed": in_profile,
            }

        with self._connect() as conn:
            cached = conn.execute(
                "SELECT * FROM cached_papers WHERE paper_id = ?", (pid,)
            ).fetchone()
        if cached is not None:
            abstract = cached["abstract"] or ""
            return {
                "paper": ExplorePaperItem(
                    paper_id=pid,
                    title=cached["title"],
                    abstract=abstract,
                    abstract_snippet=abstract[:240] + ("..." if len(abstract) > 240 else ""),
                    authors=json.loads(cached["authors_json"] or "[]"),
                    year=cached["year"],
                    venue=cached["venue"],
                    url=cached["url"],
                    cited_by_count=cached["cited_by_count"],
                    source="cached",
                    has_facets=cached["extraction_source"] != "heuristic_fast",
                ),
                "in_profile": in_profile,
                "is_analyzed": in_profile and cached["extraction_source"] != "heuristic_fast",
            }
        return None

    async def open_paper(self, req: ExploreOpenPaperRequest) -> ExploreOpenPaperResponse:
        t0 = time.perf_counter()
        pid = req.paper_id.strip()

        title = (req.title or "").strip()
        abstract = (req.abstract or "").strip()
        authors = list(req.authors or [])
        year = req.year
        venue = req.venue
        url = req.url
        cited_by_count = req.cited_by_count
        source = req.source or "local"

        facets: Dict[FacetKey, List[str]] = {f: [] for f in FACETS}
        extraction_source = "precomputed_kb"
        vecs: Dict[str, np.ndarray] = {}
        masks: Dict[str, bool] = {}

        # Case A: Paper exists in Local 4,210 KB
        if pid in self.service.papers:
            p = self.service.papers[pid]
            idx = self._pid_to_idx[pid]
            title = p.title
            abstract = p.abstract
            authors = p.authors
            year = p.year
            venue = p.venue
            url = p.url
            source = "local"
            facets = {f: list(self.service.paper_facets.get(pid, {}).get(f, [])) for f in FACETS}
            extraction_source = "Qwen3-4B (KB)"
            for f in FIELDS:
                vecs[f] = self.service.corpus_dense[f][idx].astype(np.float32)
                masks[f] = bool(self.service.corpus_dense_mask[f][idx])
        else:
            # Case B: Check cached_papers SQLite table
            with self._connect() as conn:
                cached = conn.execute(
                    "SELECT * FROM cached_papers WHERE paper_id = ?", (pid,)
                ).fetchone()

            need_reextract = cached is None or (
                req.use_llm and cached["extraction_source"] == "heuristic_fast"
            )

            if not need_reextract and cached is not None:
                title = cached["title"]
                abstract = cached["abstract"]
                authors = json.loads(cached["authors_json"] or "[]")
                year = cached["year"]
                venue = cached["venue"]
                url = cached["url"]
                cited_by_count = cached["cited_by_count"]
                source = "cached"
                facets = json.loads(cached["facets_json"] or "{}")
                for f in FACETS:
                    facets.setdefault(f, [])
                extraction_source = cached["extraction_source"]
                vecs = _unpack_vectors(cached["bert_vecs_blob"], self.dim)
                masks = json.loads(cached["bert_masks_json"] or "{}")
                for f in FIELDS:
                    masks.setdefault(f, False)
            else:
                # Case C: Brand-new external paper (OpenAlex) -> extract 5 facets + encode BERT
                if not title:
                    raise ValueError("Thiếu tiêu đề bài báo để phân tích.")
                facets, extraction_source = await asyncio.to_thread(
                    self._extract_facets_for_external, title, abstract, req.use_llm
                )
                vecs, masks = await asyncio.to_thread(
                    self._encode_6fields_single, title, abstract, facets
                )
                now_iso = datetime.now(timezone.utc).isoformat()
                with self._connect() as conn:
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO cached_papers (
                            paper_id, title, abstract, authors_json, year, venue, url,
                            cited_by_count, source, facets_json, extraction_source,
                            bert_vecs_blob, bert_masks_json, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            pid,
                            title,
                            abstract,
                            json.dumps(authors, ensure_ascii=False),
                            year,
                            venue,
                            url,
                            cited_by_count,
                            source,
                            json.dumps(facets, ensure_ascii=False),
                            extraction_source,
                            _pack_vectors(vecs, self.dim),
                            json.dumps(masks),
                            now_iso,
                        ),
                    )
                    conn.commit()

        # Save to User Profile Storage if requested
        if req.add_to_profile and req.user_id.strip():
            now_iso = datetime.now(timezone.utc).isoformat()
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO profile_interactions (
                        user_id, paper_id, title, abstract, authors_json, year, venue, url,
                        source, facets_json, extraction_source, bert_vecs_blob, bert_masks_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        req.user_id.strip(),
                        pid,
                        title,
                        abstract,
                        json.dumps(authors, ensure_ascii=False),
                        year,
                        venue,
                        url,
                        source,
                        json.dumps(facets, ensure_ascii=False),
                        extraction_source,
                        _pack_vectors(vecs, self.dim),
                        json.dumps(masks),
                        now_iso,
                    ),
                )
                conn.commit()

        # Compute Item-to-Item related papers from the 4,210 KB
        related, _ = self._rank_against_kb_bert(
            query_vecs=vecs,
            query_masks=masks,
            exclude_ids={pid},
            exclude_titles={title.strip().lower()},
            method=req.method,
            top_k=req.top_k,
        )

        # Compute related conferences via Gated 5-Facet k-NN on 602 Train papers (excluding self-match)
        related_confs = self._rank_conferences_bert(
            query_vecs=vecs,
            query_masks=masks,
            top_k=5,
            exclude_titles={title.strip().lower()},
        )

        profile_count = 0
        if req.user_id.strip():
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT COUNT(*) AS c FROM profile_interactions WHERE user_id = ?",
                    (req.user_id.strip(),),
                ).fetchone()
                profile_count = int(row["c"]) if row else 0

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return ExploreOpenPaperResponse(
            paper=ExplorePaperItem(
                paper_id=pid,
                title=title,
                abstract=abstract,
                abstract_snippet=abstract[:240] + ("..." if len(abstract) > 240 else ""),
                authors=authors,
                year=year,
                venue=venue,
                url=url,
                cited_by_count=cited_by_count,
                source=source,
                has_facets=True,
            ),
            facets=facets,
            facet_masks={f: bool(masks.get(f, False)) for f in FACETS},
            extraction_source=extraction_source,
            added_to_profile=bool(req.add_to_profile and req.user_id.strip()),
            profile_count=profile_count,
            latency_ms=elapsed_ms,
            related_papers=related,
            related_conferences=related_confs,
        )

    def _rank_conferences_bert(
        self,
        query_vecs: Dict[str, np.ndarray],
        query_masks: Dict[str, bool],
        top_k: int = 5,
        exclude_titles: Optional[set[str]] = None,
    ) -> List[ExploreConferenceItem]:
        """Rank top-K conferences for the currently viewed paper using Facet-First Venue-Aligned (m=3, 0.20×5)
        or Full-text temp_softmax (k=30, tau=0.02) when facets are unavailable — matching feat/conf-v2."""
        n_train = len(self.service.conf_train_pool)
        if n_train == 0 or not self.service.conf_train_dense:
            return []

        whole_qv = query_vecs.get("whole_text")
        whole_sims = (
            np.clip(self.service.conf_train_dense["whole_text"] @ whole_qv, 0.0, 1.0)
            if whole_qv is not None and query_masks.get("whole_text", False)
            else np.zeros(n_train, dtype=np.float32)
        )

        facet_sims: Dict[FacetKey, np.ndarray] = {}
        for f in FACETS:
            if query_masks.get(f, False):
                raw = np.clip(self.service.conf_train_dense[f] @ query_vecs[f], 0.0, 1.0)
                facet_sims[f] = np.where(self.service.conf_train_dense_mask[f], raw, -1.0)
            else:
                facet_sims[f] = np.full(n_train, -1.0, dtype=np.float32)

        exclude_norm = exclude_titles or set()
        valid_indices: List[int] = []
        venue_indices: Dict[str, List[int]] = {}
        for i in range(n_train):
            row_title = (self.service.conf_train_pool[i].get("title") or "").strip().lower()
            if row_title and row_title in exclude_norm:
                continue
            valid_indices.append(i)
            cid = self.service.conf_train_pool[i]["conference_id"]
            venue_indices.setdefault(cid, []).append(i)

        has_any_facet = any(query_masks.get(f, False) for f in FACETS)
        out: List[ExploreConferenceItem] = []

        if not has_any_facet:
            whole_rows = sorted(
                [(float(whole_sims[i]), self.service.conf_train_pool[i]["paper_id"], i) for i in valid_indices],
                key=lambda x: (-x[0], x[1]),
            )[:CONF_SOFTMAX_K]
            scores: Dict[str, float] = {}
            votes: Dict[str, int] = {}
            if whole_rows:
                max_s = whole_rows[0][0]
                exps = [math.exp((s - max_s) / CONF_SOFTMAX_TAU) for s, _, _ in whole_rows]
                tot = sum(exps) or 1.0
                for (_, _, idx), w in zip(whole_rows, exps):
                    cid = self.service.conf_train_pool[idx]["conference_id"]
                    scores[cid] = scores.get(cid, 0.0) + w / tot
                    votes[cid] = votes.get(cid, 0) + 1
            for rank_idx, cid in enumerate(sorted(scores.keys(), key=lambda c: (-scores[c], c))[:top_k], start=1):
                conf = self.service.conferences.get(cid)
                if not conf:
                    continue
                out.append(
                    ExploreConferenceItem(
                        rank=rank_idx,
                        conference_id=cid,
                        acronym=conf.acronym,
                        canonical_name=conf.name,
                        match_score=round(float(scores[cid]), 4),
                        vote_count=votes.get(cid, 0),
                        homepage_url=conf.url,
                        supporting_facets=[],
                    )
                )
            return out

        scored_venues: List[Tuple[float, str, Dict[FacetKey, float], int]] = []
        for cid, v_idxs in venue_indices.items():
            num = 0.0
            den = 0.0
            per_f: Dict[FacetKey, float] = {}
            for f in FACETS:
                if not query_masks.get(f, False):
                    continue
                f_vals = sorted(
                    [float(facet_sims[f][i]) for i in v_idxs if float(facet_sims[f][i]) >= 0.0],
                    reverse=True,
                )
                if not f_vals:
                    continue
                m_eff = min(CONF_FACET_FIRST_TOP_M, len(f_vals))
                r_vf = sum(f_vals[:m_eff]) / m_eff
                per_f[f] = r_vf
                w_f = CONF_VENUE_ALIGNED_WEIGHTS[f]
                num += w_f * r_vf
                den += w_f
            if den > 0.0:
                scored_venues.append((num / den, cid, per_f, len(v_idxs)))

        scored_venues.sort(key=lambda x: (-x[0], x[1]))
        for rank_idx, (sc, cid, per_f, v_cnt) in enumerate(scored_venues[:top_k], start=1):
            conf = self.service.conferences.get(cid)
            if not conf:
                continue
            supporting = [f for f, _ in sorted(per_f.items(), key=lambda x: -x[1])[:3]]
            if not supporting:
                supporting = ["problem", "task", "method"]
            out.append(
                ExploreConferenceItem(
                    rank=rank_idx,
                    conference_id=cid,
                    acronym=conf.acronym,
                    canonical_name=conf.name,
                    match_score=round(float(sc), 4),
                    vote_count=v_cnt,
                    homepage_url=conf.url,
                    supporting_facets=supporting,
                )
            )
        return out

    # ------------------------------------------------------------------
    # 3. User Profile Retrieval & Reset
    # ------------------------------------------------------------------
    async def sync_analysis_to_profile(
        self, req: ExploreProfileSyncRequest
    ) -> ExploreProfileResponse:
        """Sync any completed analysis (from Explore or Manuscript) into the unified User Profile."""
        uid = req.user_id.strip() or "default_user"
        pid = (req.paper_id or req.analysis_id).strip()
        title = req.title.strip()
        abstract = req.abstract.strip()

        clean_facets: Dict[FacetKey, List[str]] = {
            f: [c.strip() for c in (req.facets.get(f) or []) if c and c.strip()]
            for f in FACETS
        }

        # Reuse precomputed dense vectors if paper_id/title matches Local KB; otherwise encode
        vecs: Dict[str, np.ndarray] = {}
        masks: Dict[str, bool] = {}
        matched_kb_pid = self._resolve_kb_pid(pid, title)

        if matched_kb_pid and matched_kb_pid in self._pid_to_idx:
            idx = self._pid_to_idx[matched_kb_pid]
            for f in FIELDS:
                vecs[f] = self.service.corpus_dense[f][idx].astype(np.float32)
                masks[f] = bool(self.service.corpus_dense_mask[f][idx])
        else:
            vecs, masks = await asyncio.to_thread(
                self._encode_6fields_single, title, abstract, clean_facets
            )

        now_iso = datetime.now(timezone.utc).isoformat()
        canonical_pid = matched_kb_pid or pid
        if not matched_kb_pid:
            c_hash = self._external_content_hash(title, abstract, clean_facets)
            self._ext_vec_cache[("sbert-mpnet", f"{canonical_pid}|{c_hash}")] = (vecs, masks)
            self._save_external_vectors_db("sbert-mpnet", [(canonical_pid, c_hash, vecs, masks)])
        with self._connect() as conn:
            # Deduplicate per user by normalized title or canonical_pid so re-analyzing
            # the same paper with a new analysis_id/embedding overwrites cleanly instead of duplicating.
            conn.execute(
                """
                DELETE FROM profile_interactions
                WHERE user_id = ?
                  AND (paper_id = ? OR LOWER(TRIM(title)) = LOWER(TRIM(?)))
                """,
                (uid, canonical_pid, title),
            )
            conn.execute(
                """
                INSERT OR REPLACE INTO profile_interactions (
                    user_id, paper_id, analysis_id, title, abstract, authors_json, year, venue, url,
                    source, facets_json, extraction_source, bert_vecs_blob, bert_masks_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    canonical_pid,
                    req.analysis_id,
                    title,
                    abstract,
                    "[]",
                    req.year,
                    req.venue,
                    None,
                    req.source,
                    json.dumps(clean_facets, ensure_ascii=False),
                    req.extraction_source,
                    _pack_vectors(vecs, self.dim),
                    json.dumps(masks),
                    now_iso,
                ),
            )
            conn.commit()
        return self.get_profile(uid)

    def get_profile(self, user_id: str) -> ExploreProfileResponse:
        uid = user_id.strip()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT paper_id, analysis_id, title, year, venue, source, facets_json, extraction_source, bert_masks_json, created_at
                FROM profile_interactions
                WHERE user_id = ?
                ORDER BY created_at DESC
                """,
                (uid,),
            ).fetchall()

        items: List[ExploreProfileItem] = []
        facet_counters: Dict[FacetKey, Counter] = {f: Counter() for f in FACETS}
        facet_coverage: Dict[FacetKey, int] = {f: 0 for f in FACETS}

        for r in rows:
            f_dict = json.loads(r["facets_json"] or "{}")
            m_dict = json.loads(r["bert_masks_json"] or "{}")
            clean_facets: Dict[FacetKey, List[str]] = {}
            for f in FACETS:
                vals = [str(x).strip() for x in (f_dict.get(f) or []) if str(x).strip()]
                clean_facets[f] = vals
                if m_dict.get(f, bool(vals)):
                    facet_coverage[f] += 1
                for c in vals:
                    facet_counters[f][c] += 1

            items.append(
                ExploreProfileItem(
                    paper_id=r["paper_id"],
                    analysis_id=r["analysis_id"],
                    title=r["title"],
                    year=r["year"],
                    venue=r["venue"],
                    source=r["source"],
                    extraction_source=r["extraction_source"],
                    facets=clean_facets,
                    created_at=r["created_at"],
                )
            )

        top_concepts: Dict[FacetKey, List[str]] = {
            f: [c for c, _ in facet_counters[f].most_common(6)] for f in FACETS
        }

        return ExploreProfileResponse(
            user_id=uid,
            paper_count=len(items),
            facet_coverage=facet_coverage,
            top_concepts=top_concepts,
            items=items,
        )

    def delete_profile(self, user_id: str, paper_id: Optional[str] = None) -> ExploreProfileResponse:
        uid = user_id.strip()
        with self._connect() as conn:
            if paper_id:
                conn.execute(
                    "DELETE FROM profile_interactions WHERE user_id = ? AND paper_id = ?",
                    (uid, paper_id.strip()),
                )
            else:
                conn.execute("DELETE FROM profile_interactions WHERE user_id = ?", (uid,))
            conn.commit()
        return self.get_profile(uid)

    # ------------------------------------------------------------------
    # 4. Personalized Recommendations (5-Facet Mean Vector -> Cosine vs KB)
    # ------------------------------------------------------------------
    def _rank_against_kb_bert(
        self,
        query_vecs: Dict[str, np.ndarray],
        query_masks: Dict[str, bool],
        exclude_ids: set[str],
        exclude_titles: set[str],
        method: str = "weighted_facets",
        top_k: int = 18,
        offset: int = 0,
        emb_key: str = "sbert-mpnet",
    ) -> Tuple[List[ExploreRecommendationItem], bool]:
        corpus_mat = self.service.dense_corpus.get(emb_key) or self.service.corpus_dense
        corpus_mask = self.service.dense_corpus_mask.get(emb_key) or self.service.corpus_dense_mask
        n_papers = len(self.service.corpus_pids)
        per_facet_sims: Dict[FacetKey, np.ndarray] = {
            f: np.zeros(n_papers, dtype=np.float32) for f in FACETS
        }
        has_any_facet = any(query_masks.get(f, False) for f in FACETS)

        qv_full = query_vecs.get("whole_text")
        full_sims = (
            np.clip(corpus_mat["whole_text"] @ qv_full, 0.0, 1.0)
            if (qv_full is not None and query_masks.get("whole_text", False))
            else np.zeros(n_papers, dtype=np.float32)
        )
        if method == "bo4_hybrid" and has_any_facet:
            bo4_alpha, bo4_weights = BO4_CONFIG_BY_EMB.get(emb_key, BO4_CONFIG_BY_EMB["sbert-mpnet"])
            w_scores = np.zeros(n_papers, dtype=np.float32)
            for f in FACETS:
                if query_masks.get(f, False):
                    raw = np.clip(corpus_mat[f] @ query_vecs[f], 0.0, 1.0)
                    valid = corpus_mask[f]
                    per_facet_sims[f] = np.where(valid, raw, 0.0)
                    f_eff = np.where(valid, raw, full_sims)
                else:
                    per_facet_sims[f] = np.zeros(n_papers, dtype=np.float32)
                    f_eff = full_sims
                w_scores += bo4_weights[f] * f_eff
            total_scores = bo4_alpha * full_sims + (1.0 - bo4_alpha) * w_scores
        elif method == "whole_text" or not has_any_facet:
            total_scores = full_sims
        else:
            weights = {f: 0.20 for f in FACETS} if method == "equal_facets" else FIXED_WEIGHTS
            weighted_sum = np.zeros(n_papers, dtype=np.float32)
            weight_denom = np.zeros(n_papers, dtype=np.float32)
            for f in FACETS:
                if query_masks.get(f, False):
                    qv = query_vecs[f]
                    raw = np.clip(corpus_mat[f] @ qv, 0.0, 1.0)
                    valid = corpus_mask[f]
                    sims = np.where(valid, raw, 0.0)
                    weighted_sum += np.where(valid, weights[f] * raw, 0.0)
                    weight_denom += np.where(valid, weights[f], 0.0)
                else:
                    sims = np.zeros(n_papers, dtype=np.float32)
                per_facet_sims[f] = sims
            total_scores = np.where(
                weight_denom > 0.0, weighted_sum / np.maximum(weight_denom, 1e-8), 0.0
            )

        sorted_indices = np.argsort(-total_scores)
        out: List[ExploreRecommendationItem] = []
        valid_seen = 0
        has_more = False

        for idx in sorted_indices:
            i = int(idx)
            pid = self.service.corpus_pids[i]
            if pid in exclude_ids:
                continue
            p = self.service.papers[pid]
            if p.title.strip().lower() in exclude_titles:
                continue
            if valid_seen < offset:
                valid_seen += 1
                continue
            if len(out) >= top_k:
                has_more = True
                break
            valid_seen += 1

            score = float(total_scores[i])
            f_scores = {f: round(float(per_facet_sims[f][i]), 4) for f in FACETS}
            supporting = sorted(
                [f for f in FACETS if f_scores[f] > 0.20],
                key=lambda f: -f_scores[f],
            )[:3]
            if not supporting:
                supporting = ["problem", "task", "method"]

            abstract = p.abstract or ""
            out.append(
                ExploreRecommendationItem(
                    rank=offset + len(out) + 1,
                    paper_id=pid,
                    title=p.title,
                    abstract_snippet=abstract[:220] + ("..." if len(abstract) > 220 else ""),
                    authors=p.authors,
                    year=p.year,
                    venue=p.venue,
                    url=p.url,
                    source="local",
                    total_score=round(score, 4),
                    per_facet_scores=f_scores,
                    supporting_facets=supporting,
                    facets=self.service.paper_facets.get(pid, {f: [] for f in FACETS}),
                )
            )
        return out, has_more

    def _rank_against_kb_tfidf(
        self,
        profile_rows: List[sqlite3.Row],
        exclude_ids: set[str],
        exclude_titles: set[str],
        method: str = "weighted_facets",
        top_k: int = 18,
        offset: int = 0,
    ) -> Tuple[List[ExploreRecommendationItem], bool]:
        # Build mean TF-IDF profile vector per field across read papers
        mean_vecs: Dict[str, Dict[str, float]] = {}
        has_field: Dict[str, bool] = {}

        for field in FIELDS:
            acc: Dict[str, float] = {}
            count = 0
            for r in profile_rows:
                if field == "whole_text":
                    txt = f"{r['title']}. {r['abstract']}"
                else:
                    f_dict = json.loads(r["facets_json"] or "{}")
                    txt = "; ".join(f_dict.get(field) or [])
                if not txt.strip():
                    continue
                f_idf = self.service.field_idf.get(field, self.service.idf)
                f_def = self.service.field_default_idf.get(field, self.service.default_idf)
                vec = build_tfidf_vector(txt, f_idf, f_def)
                if not vec:
                    continue
                count += 1
                for tok, w in vec.items():
                    acc[tok] = acc.get(tok, 0.0) + w
            if count > 0 and acc:
                norm = math.sqrt(sum(v * v for v in acc.values())) or 1.0
                mean_vecs[field] = {k: v / norm for k, v in acc.items()}
                has_field[field] = True
            else:
                mean_vecs[field] = {}
                has_field[field] = False

        def dot_sparse(a: Dict[str, float], b: Dict[str, float]) -> float:
            if not a or not b:
                return 0.0
            if len(a) > len(b):
                a, b = b, a
            return sum(v * b[k] for k, v in a.items() if k in b)

        has_any_facet = any(has_field[f] for f in FACETS)
        weights = {f: 0.20 for f in FACETS} if method == "equal_facets" else FIXED_WEIGHTS
        scored: List[Tuple[float, Dict[FacetKey, float], int]] = []

        for i, pid in enumerate(self.service.corpus_pids):
            if pid in exclude_ids:
                continue
            p = self.service.papers[pid]
            if p.title.strip().lower() in exclude_titles:
                continue

            f_scores: Dict[FacetKey, float] = {f: 0.0 for f in FACETS}
            if method == "whole_text" or not has_any_facet:
                total = dot_sparse(mean_vecs["whole_text"], self.service.corpus_tfidf["whole_text"][i])
            else:
                w_sum = 0.0
                w_den = 0.0
                for f in FACETS:
                    doc_vec = self.service.corpus_tfidf[f][i]
                    if has_field[f] and doc_vec:
                        s = dot_sparse(mean_vecs[f], doc_vec)
                        f_scores[f] = round(s, 4)
                        w_sum += weights[f] * s
                        w_den += weights[f]
                total = (w_sum / w_den) if w_den > 0 else 0.0
            scored.append((total, f_scores, i))

        scored.sort(key=lambda x: -x[0])
        has_more = (offset + top_k) < len(scored)
        out: List[ExploreRecommendationItem] = []
        for total, f_scores, i in scored[offset : offset + top_k]:
            pid = self.service.corpus_pids[i]
            p = self.service.papers[pid]
            supporting = sorted(
                [f for f in FACETS if f_scores[f] > 0.05],
                key=lambda f: -f_scores[f],
            )[:3]
            if not supporting:
                supporting = ["problem", "task", "method"]
            abstract = p.abstract or ""
            out.append(
                ExploreRecommendationItem(
                    rank=offset + len(out) + 1,
                    paper_id=pid,
                    title=p.title,
                    abstract_snippet=abstract[:220] + ("..." if len(abstract) > 220 else ""),
                    authors=p.authors,
                    year=p.year,
                    venue=p.venue,
                    url=p.url,
                    source="local",
                    total_score=round(float(total), 4),
                    per_facet_scores=f_scores,
                    supporting_facets=supporting,
                    facets=self.service.paper_facets.get(pid, {f: [] for f in FACETS}),
                )
            )
        return out, has_more

    def get_recommendations(
        self,
        user_id: str,
        embedding: str = "sbert-mpnet",
        method: str = "weighted_facets",
        top_k: int = 18,
        offset: int = 0,
    ) -> ExploreRecommendationsResponse:
        t0 = time.perf_counter()
        uid = user_id.strip()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM profile_interactions WHERE user_id = ? ORDER BY created_at DESC",
                (uid,),
            ).fetchall()

        corpus_size = len(self.service.corpus_pids)

        # Cold-start: user hasn't read any papers yet -> paginate through precomputed diverse KB order
        # (5/5 facet completeness + recency + round-robin venue diversity)
        if not rows:
            starter_items: List[ExploreRecommendationItem] = []
            valid_seen = 0
            has_more = False
            for pid in self._cold_start_pids:
                pf = self.service.paper_facets.get(pid, {})
                if valid_seen < offset:
                    valid_seen += 1
                    continue
                if len(starter_items) >= top_k:
                    has_more = True
                    break
                valid_seen += 1
                p = self.service.papers[pid]
                abstract = p.abstract or ""
                starter_items.append(
                    ExploreRecommendationItem(
                        rank=offset + len(starter_items) + 1,
                        paper_id=pid,
                        title=p.title,
                        abstract_snippet=abstract[:220] + ("..." if len(abstract) > 220 else ""),
                        authors=p.authors,
                        year=p.year,
                        venue=p.venue,
                        url=p.url,
                        source="local",
                        total_score=0.0,
                        per_facet_scores={f: 0.0 for f in FACETS},
                        supporting_facets=[f for f in FACETS if pf.get(f)][:3],
                        facets=pf,
                    )
                )

            return ExploreRecommendationsResponse(
                user_id=uid,
                mode="cold_start",
                embedding=embedding,
                method=method,
                profile_size=0,
                corpus_size=corpus_size,
                offset=offset,
                has_more=has_more,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 1),
                items=starter_items,
            )

        exclude_ids = {r["paper_id"] for r in rows}
        exclude_titles = {(r["title"] or "").strip().lower() for r in rows}

        emb_key = normalize_embedding_model(embedding)
        if emb_key == "tfidf" or not bool(self.service.dense_corpus.get(emb_key)):
            items, has_more = self._rank_against_kb_tfidf(
                profile_rows=rows,
                exclude_ids=exclude_ids,
                exclude_titles=exclude_titles,
                method=method,
                top_k=top_k,
                offset=offset,
            )
            emb_used = "tfidf"
        else:
            # Unified fast dense path for sbert-mpnet & specter2:
            # 1) Reuse precomputed KB vectors via _resolve_kb_pid (handles PXXXXXX, ana_kb_pXXXXXX_..., and title match)
            # 2) Reuse RAM cache for external papers keyed by (emb_key, paper_id|content_hash)
            # 3) Reuse persistent SQLite external_paper_vectors (is_external=1, never recommended as candidates)
            # 4) Batch-encode ONLY brand-new uncached external texts in ONE forward pass, then persist to SQLite
            sp_mat = self.service.dense_corpus[emb_key]
            sp_mask = self.service.dense_corpus_mask[emb_key]

            row_vecs: List[Dict[str, np.ndarray]] = []
            row_masks: List[Dict[str, bool]] = []
            ext_candidates: List[Tuple[int, sqlite3.Row, Dict[str, Any], str]] = []

            for r_idx, r in enumerate(rows):
                kb_pid = self._resolve_kb_pid(r["paper_id"], r["title"])
                if kb_pid is not None:
                    idx = self._pid_to_idx[kb_pid]
                    v_map = {f: sp_mat[f][idx].astype(np.float32) for f in FIELDS}
                    m_map = {f: bool(sp_mask[f][idx]) for f in FIELDS}
                    row_vecs.append(v_map)
                    row_masks.append(m_map)
                    continue

                f_map = json.loads(r["facets_json"] or "{}")
                c_hash = self._external_content_hash(r["title"], r["abstract"], f_map)
                cache_key = f"{r['paper_id']}|{c_hash}"
                cached = self._ext_vec_cache.get((emb_key, cache_key))
                if cached is not None:
                    row_vecs.append(cached[0])
                    row_masks.append(cached[1])
                    continue

                v_map = {f: np.zeros(self.dim, dtype=np.float32) for f in FIELDS}
                m_map = {f: False for f in FIELDS}
                row_vecs.append(v_map)
                row_masks.append(m_map)
                ext_candidates.append((r_idx, r, f_map, c_hash))

            db_ext_map = self._load_external_vectors_db(
                emb_key, [r["paper_id"] for _, r, _, _ in ext_candidates]
            )
            pending_encode_items: List[Tuple[int, str, str]] = []  # (row_idx, field, text)
            pending_save_meta: List[Tuple[int, str, str]] = []  # (row_idx, paper_id, content_hash)

            for r_idx, r, f_map, c_hash in ext_candidates:
                pid_ext = r["paper_id"]
                db_hit = db_ext_map.get(pid_ext)
                if db_hit is not None and db_hit[0] == c_hash:
                    row_vecs[r_idx] = db_hit[1]
                    row_masks[r_idx] = db_hit[2]
                    self._ext_vec_cache[(emb_key, f"{pid_ext}|{c_hash}")] = (db_hit[1], db_hit[2])
                    continue

                pending_save_meta.append((r_idx, pid_ext, c_hash))
                for field in FIELDS:
                    txt = (
                        f"{(r['title'] or '').strip()}. {(r['abstract'] or '').strip()}".strip(". ")
                        if field == "whole_text"
                        else "; ".join(
                            str(x).strip() for x in (f_map.get(field) or []) if str(x).strip()
                        )
                    )
                    if txt:
                        pending_encode_items.append((r_idx, field, txt))

            if pending_encode_items:
                sp_model = self.service._get_dense_model(emb_key)
                batch_texts = [t for _, _, t in pending_encode_items]
                embs = sp_model.encode(
                    batch_texts,
                    batch_size=32,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                    convert_to_numpy=True,
                )
                for vec, (r_idx, field, _) in zip(embs, pending_encode_items):
                    row_vecs[r_idx][field] = vec.astype(np.float32)
                    row_masks[r_idx][field] = True

            if pending_save_meta:
                to_persist: List[Tuple[str, str, Dict[str, np.ndarray], Dict[str, bool]]] = []
                for r_idx, pid_ext, c_hash in pending_save_meta:
                    self._ext_vec_cache[(emb_key, f"{pid_ext}|{c_hash}")] = (
                        row_vecs[r_idx],
                        row_masks[r_idx],
                    )
                    to_persist.append((pid_ext, c_hash, row_vecs[r_idx], row_masks[r_idx]))
                self._save_external_vectors_db(emb_key, to_persist)

            mean_vecs: Dict[str, np.ndarray] = {}
            mean_masks: Dict[str, bool] = {}
            for field in FIELDS:
                acc = np.zeros(self.dim, dtype=np.float32)
                cnt = 0
                for v_map, m_map in zip(row_vecs, row_masks):
                    if m_map.get(field, False):
                        vec = v_map[field]
                        if np.linalg.norm(vec) > 0:
                            acc += vec
                            cnt += 1
                if cnt > 0:
                    mean_v = acc / float(cnt)
                    norm = float(np.linalg.norm(mean_v))
                    mean_vecs[field] = (mean_v / norm).astype(np.float32) if norm > 0 else acc
                    mean_masks[field] = norm > 0
                else:
                    mean_vecs[field] = acc
                    mean_masks[field] = False

            items, has_more = self._rank_against_kb_bert(
                query_vecs=mean_vecs,
                query_masks=mean_masks,
                exclude_ids=exclude_ids,
                exclude_titles=exclude_titles,
                method=method,
                top_k=top_k,
                offset=offset,
                emb_key=emb_key,
            )
            emb_used = emb_key

        return ExploreRecommendationsResponse(
            user_id=uid,
            mode="personalized",
            embedding=emb_used,
            method=method,
            profile_size=len(rows),
            corpus_size=corpus_size,
            offset=offset,
            has_more=has_more,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 1),
            items=items,
        )
