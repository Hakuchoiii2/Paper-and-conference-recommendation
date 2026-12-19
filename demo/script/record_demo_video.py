"""Record a crisp, seamless 1280x720 demo walkthrough video of DS300 FacetRec using Playwright.

Note: Chromium's native OS <select> popup windows live outside the CDP page compositor, so
Playwright's video recorder cannot capture native <select> popups. To make every dropdown menu
clearly visible in the video, `show_select_and_pick()` renders a pixel-accurate DOM dropdown
menu directly under the <select> with all real <option> entries, pauses 3.5-4.5s so viewers can
read every option, highlights the target choice, and applies `select_option()`.

Output: demo/docs/demo_walkthrough.webm
Requires the local demo backend running at http://127.0.0.1:8000.
"""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE_URL = "http://127.0.0.1:8000"
DEMO_DIR = Path(__file__).resolve().parents[1]
OUT_DIR = DEMO_DIR / "docs"
TMP_VIDEO_DIR = OUT_DIR / "_tmp_video"
FINAL_VIDEO_PATH = OUT_DIR / "demo_walkthrough.webm"


def smooth_scroll(page, y: int, steps: int = 12, delay: float = 0.06) -> None:
    current = page.evaluate("window.scrollY")
    for i in range(1, steps + 1):
        target = int(current + (y - current) * (i / steps))
        page.evaluate(f"window.scrollTo(0, {target})")
        time.sleep(delay)


def show_select_and_pick(
    page,
    locator,
    target_value: str,
    pause_open: float = 3.5,
    pause_highlight: float = 1.2,
    pause_after: float = 3.0,
) -> None:
    """Visually render all options of a <select> as an in-DOM menu overlay so it appears crisply in video."""
    locator.scroll_into_view_if_needed()
    time.sleep(0.5)

    # Render an accurate in-DOM dropdown panel anchored to the <select>
    locator.evaluate(
        """(el, targetVal) => {
            const old = document.getElementById('__demo_select_overlay');
            if (old) old.remove();
            const rect = el.getBoundingClientRect();
            const panel = document.createElement('div');
            panel.id = '__demo_select_overlay';
            panel.style.position = 'fixed';
            panel.style.left = Math.max(12, Math.min(rect.left, window.innerWidth - Math.max(rect.width, 320) - 16)) + 'px';
            panel.style.top = (rect.bottom + 6) + 'px';
            panel.style.minWidth = Math.max(rect.width, 300) + 'px';
            panel.style.maxWidth = '460px';
            panel.style.background = '#ffffff';
            panel.style.border = '1.5px solid #3b82f6';
            panel.style.borderRadius = '10px';
            panel.style.boxShadow = '0 16px 36px rgba(15, 23, 42, 0.22)';
            panel.style.padding = '6px';
            panel.style.zIndex = '999999';
            panel.style.fontFamily = 'system-ui, -apple-system, Segoe UI, Roboto, sans-serif';
            panel.style.fontSize = '12.5px';
            panel.style.lineHeight = '1.35';

            // Keep inside viewport vertically
            const estHeight = Math.min(el.options.length * 32 + 16, 320);
            if (rect.bottom + estHeight + 16 > window.innerHeight && rect.top > estHeight) {
                panel.style.top = (rect.top - estHeight - 6) + 'px';
            }

            Array.from(el.options).forEach((opt) => {
                const row = document.createElement('div');
                row.dataset.optValue = opt.value;
                const isSelected = opt.value === el.value;
                row.style.display = 'flex';
                row.style.alignItems = 'center';
                row.style.gap = '8px';
                row.style.padding = '7px 10px';
                row.style.borderRadius = '7px';
                row.style.color = isSelected ? '#1d4ed8' : '#1e293b';
                row.style.background = isSelected ? '#eff6ff' : 'transparent';
                row.style.fontWeight = isSelected ? '600' : '500';
                row.style.transition = 'background 150ms ease, color 150ms ease';
                row.textContent = (isSelected ? '✓  ' : '    ') + opt.text;
                panel.appendChild(row);
            });
            document.body.appendChild(panel);
            el.style.outline = '2px solid #2563eb';
            el.style.outlineOffset = '1px';
        }""",
        target_value,
    )
    time.sleep(pause_open)

    # Highlight the option about to be chosen
    page.evaluate(
        """(targetVal) => {
            const panel = document.getElementById('__demo_select_overlay');
            if (!panel) return;
            panel.querySelectorAll('[data-opt-value]').forEach((row) => {
                if (row.dataset.optValue === targetVal) {
                    row.style.background = '#2563eb';
                    row.style.color = '#ffffff';
                    row.style.fontWeight = '700';
                }
            });
        }""",
        target_value,
    )
    time.sleep(pause_highlight)

    # Apply the actual selection & remove overlay
    locator.select_option(target_value)
    locator.evaluate(
        """(el) => {
            el.style.outline = '';
            el.style.outlineOffset = '';
            const old = document.getElementById('__demo_select_overlay');
            if (old) old.remove();
        }"""
    )
    time.sleep(pause_after)


def record_demo() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if TMP_VIDEO_DIR.exists():
        shutil.rmtree(TMP_VIDEO_DIR, ignore_errors=True)
    TMP_VIDEO_DIR.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome",
            headless=True,
        )
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(TMP_VIDEO_DIR),
            record_video_size={"width": 1280, "height": 720},
        )
        page = context.new_page()

        # ------------------------------------------------------------------
        # 1. Homepage (ExplorePage): Show Embedding & Overall Method Menus
        # ------------------------------------------------------------------
        print("[1/8] Opening ExplorePage & showcasing Embedding / Overall menus ...")
        page.goto(BASE_URL, wait_until="networkidle")
        time.sleep(3.5)

        smooth_scroll(page, 400)
        time.sleep(2.0)

        # Open Embedding dropdown (4 encoders) -> pick Sentence-BERT all-mpnet-base-v2
        emb_select = page.locator("select").nth(0)
        show_select_and_pick(
            page, emb_select, "sbert-mpnet", pause_open=3.8, pause_highlight=1.2, pause_after=3.2
        )

        # Open Paper Overall Method dropdown (BO1-BO4) -> pick BO4 hybrid
        paper_overall_select = page.locator("select").nth(1)
        show_select_and_pick(
            page, paper_overall_select, "bo4_hybrid", pause_open=3.5, pause_highlight=1.2, pause_after=2.5
        )

        smooth_scroll(page, 0)
        time.sleep(1.5)

        # ------------------------------------------------------------------
        # 2. Search + LLM Intent Router Menu (show all 8 AI model options, use Gemini free)
        # ------------------------------------------------------------------
        print("[2/8] Searching local KB & showcasing AI Intent Router model menu ...")
        page.get_by_role("button", name="Chỉ kho có sẵn (4.210 bài)").click()
        time.sleep(1.0)

        search_input = page.locator("input[type='text']").first
        search_input.click()
        search_input.type("contrastive learning for graph neural networks", delay=40)
        time.sleep(3.0)  # Pause to show autocomplete WITHOUT calling LLM + manual hint

        # Open the AI Intent Model selector dropdown (shows all 4 Gemini models + Bedrock + Disabled)
        ai_model_select = page.locator("select[aria-label='Chọn model AI phân tích ý định tìm kiếm']")
        if ai_model_select.count() > 0:
            show_select_and_pick(
                page, ai_model_select, "auto", pause_open=4.5, pause_highlight=1.2, pause_after=1.0
            )

        # Click "Tìm kiếm" to trigger Gemini intent detection once
        page.get_by_role("button", name="Tìm kiếm").click()
        time.sleep(4.2)  # Show "Hướng gợi ý khi mở bài: Phương pháp (Method) (gemini)" clearly

        # ------------------------------------------------------------------
        # 3. Open First Search Result -> AnalysisResultPage (BF4 Method active)
        # ------------------------------------------------------------------
        print("[3/8] Opening first paper -> AnalysisResultPage ...")
        page.locator("ul.divide-y button").first.click()
        page.wait_for_url("**/analyses/**", timeout=20000)
        page.wait_for_load_state("networkidle")
        time.sleep(3.5)

        # Scroll down to show 5 Facets + Embedding menu + BF4 6-button bar
        smooth_scroll(page, 540)
        time.sleep(3.5)

        # Show Embedding selector on AnalysisResultPage
        analysis_emb_select = page.locator("select[aria-label='Chọn mô hình embedding để xếp hạng lại']")
        if analysis_emb_select.count() > 0:
            show_select_and_pick(
                page, analysis_emb_select, "sbert-mpnet", pause_open=3.2, pause_highlight=1.0, pause_after=2.5
            )

        # ------------------------------------------------------------------
        # 4. Left Column: BF4 Facet Switching + Paper BO Menu + Paper Detail Explanation
        # ------------------------------------------------------------------
        print("[4/8] Demonstrating BF4 switching & Paper BO menu ...")
        smooth_scroll(page, 850)
        time.sleep(3.0)

        page.get_by_role("button", name="Dataset", exact=True).click()
        time.sleep(3.5)

        page.get_by_role("button", name="Tổng thể", exact=True).click()
        time.sleep(2.5)

        # Show Paper Overall Method dropdown (BO1-BO4) while in Overall mode -> pick BO4
        paper_method_select = page.locator("select[aria-label='Chọn phương pháp gợi ý bài báo']")
        if paper_method_select.count() > 0:
            show_select_and_pick(
                page, paper_method_select, "bo4_hybrid", pause_open=3.5, pause_highlight=1.2, pause_after=2.8
            )

        # Switch back to BF4 Method
        page.get_by_role("button", name="Method", exact=True).click()
        time.sleep(3.2)

        # ------------------------------------------------------------------
        # 5. Open Top-1 Recommended Paper -> 5-Facet Alignment Explanation
        # ------------------------------------------------------------------
        print("[5/8] Opening Top-1 recommended paper explanation ...")
        first_paper_link = page.locator("a[href*='/papers/']").first
        first_paper_link.click()
        page.wait_for_url("**/papers/**", timeout=15000)
        page.wait_for_load_state("networkidle")
        time.sleep(3.0)
        smooth_scroll(page, 480)
        time.sleep(3.8)

        page.go_back(wait_until="networkidle")
        time.sleep(2.5)
        smooth_scroll(page, 850)
        time.sleep(1.5)

        # ------------------------------------------------------------------
        # 6. Right Column: Conference Method Menu (6 methods) + Top-1 Conference Detail
        # ------------------------------------------------------------------
        print("[6/8] Showcasing Conference Recommendation menu (6 methods) & 5-Facet Detail ...")
        conf_select = page.locator("select[aria-label='Chọn phương pháp gợi ý hội nghị']")
        show_select_and_pick(
            page, conf_select, "fulltext_prior_norm", pause_open=4.5, pause_highlight=1.2, pause_after=3.5
        )
        show_select_and_pick(
            page, conf_select, "facet_first_venue_aligned", pause_open=3.0, pause_highlight=1.2, pause_after=3.5
        )

        # Open Top-1 conference detail page (5-Facet breakdown + 5 historical papers)
        first_conf_link = page.locator("a[href*='/conferences/']").first
        first_conf_link.click()
        page.wait_for_url("**/conferences/**", timeout=15000)
        page.wait_for_load_state("networkidle")
        time.sleep(3.2)
        smooth_scroll(page, 500)
        time.sleep(4.0)

        # ------------------------------------------------------------------
        # 7. Manuscript InputPage (/analyze): Show Embedding & Conference Menus
        # ------------------------------------------------------------------
        print("[7/8] Showing Manuscript Analysis page (/analyze) & menus ...")
        page.goto(f"{BASE_URL}/analyze", wait_until="networkidle")
        time.sleep(3.0)
        smooth_scroll(page, 420)
        time.sleep(1.5)

        input_emb = page.locator("#embedding-select")
        if input_emb.count() > 0:
            show_select_and_pick(
                page, input_emb, "sbert-mpnet", pause_open=3.5, pause_highlight=1.0, pause_after=1.8
            )

        input_conf = page.locator("#conf-method-select")
        if input_conf.count() > 0:
            show_select_and_pick(
                page, input_conf, "facet_first_venue_aligned", pause_open=4.2, pause_highlight=1.2, pause_after=2.5
            )

        # ------------------------------------------------------------------
        # 8. Multi-LLM Extractor Comparison (/compare)
        # ------------------------------------------------------------------
        print("[8/8] Showing Multi-LLM Extractor Comparison page (/compare) ...")
        page.goto(f"{BASE_URL}/compare", wait_until="networkidle")
        time.sleep(3.5)
        smooth_scroll(page, 340)
        time.sleep(3.5)

        video = page.video
        context.close()
        browser.close()

        recorded_path = Path(video.path()) if video else None

    if not recorded_path or not recorded_path.exists():
        raise RuntimeError("Playwright did not produce a video file.")

    shutil.move(str(recorded_path), str(FINAL_VIDEO_PATH))
    shutil.rmtree(TMP_VIDEO_DIR, ignore_errors=True)
    size_mb = FINAL_VIDEO_PATH.stat().st_size / (1024 * 1024)
    print(f"DONE! Saved full demo video with visible menus to {FINAL_VIDEO_PATH} ({size_mb:.2f} MB)")
    return FINAL_VIDEO_PATH


if __name__ == "__main__":
    record_demo()
