"""Capture screenshots of every ThreadMind page (needs backend :8000 and Vite :5173 running).

  python scripts/app_screenshots.py
Writes docs/screenshots/*.png and reports/app_console_errors.json.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "screenshots"
BASE = os.environ.get("THREADMIND_BASE_URL", "http://127.0.0.1:5173").rstrip("/")
OUT = Path(os.environ["THREADMIND_SHOT_DIR"]) if os.environ.get("THREADMIND_SHOT_DIR") else OUT
ERRORS_FILE = os.environ.get("THREADMIND_ERRORS_FILE", "reports/app_console_errors.json")
PAGES = [
    ("01-overview", "/", "Latest verified metrics"),
    ("02-adaption-lab", "/adaption", "Credit ledger"),
    ("03-dataset-explorer", "/datasets", "Validate a new JSON"),
    ("04-model-studio", "/models", "Compatibility checks"),
    ("05-research-intelligence", "/research", "Main claims"),
    ("06-knowledge-graph", "/graph", "Highlight contradictions"),
    ("07-evidence-explorer", "/evidence", "Sources:"),
    ("08-evaluation-center", "/evaluation", "Remaining errors (200-example stage)"),
    ("09-reports-releases", "/reports", "200-example evaluation report"),
    ("10-project-timeline", "/timeline", "Open model release"),
    ("11-settings", "/settings", "Inference backend"),
]


def shoot(page, width: int, stem: str) -> None:
    """Full-page screenshot at the current state (used for the extra 200-example Evaluation Center view)."""
    h = page.evaluate("document.documentElement.scrollHeight")
    page.set_viewport_size({"width": width, "height": min(max(h, 900), 10000)})
    page.wait_for_timeout(400)
    page.screenshot(path=str(OUT / f"{stem}.png"))
    page.set_viewport_size({"width": width, "height": 900})
    print("saved", stem, h)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    errors: dict[str, list[str]] = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for width, suffix in ((1440, ""), (390, "-mobile")):
            page = b.new_page(viewport={"width": width, "height": 900}, device_scale_factor=1)
            page.on("console", lambda m, n=None: m.type == "error" and errors.setdefault(page.url, []).append(m.text))
            for name, path, text in PAGES:
                page.goto(BASE + path)
                page.get_by_text(text).first.wait_for(timeout=20000)
                if path == "/graph":
                    page.locator(".react-flow__node").first.wait_for(timeout=20000)
                page.wait_for_timeout(1200)
                if path == "/research":
                    page.get_by_role("button", name="Load sample").click()
                    page.get_by_role("button", name="Validate").click()
                    page.get_by_test_id("validation-result").wait_for(timeout=10000)
                    page.get_by_role("button", name="Analyze").click()
                    page.get_by_text(re.compile(r"Live inference is (not configured|currently unavailable)")).last.wait_for(timeout=10000)
                if path == "/graph" and not suffix:
                    page.get_by_role("button", name="Highlight contradictions").click()
                    page.locator(".react-flow__node").first.click()
                    page.wait_for_timeout(600)
                if path == "/evaluation" and not suffix:
                    shoot(page, width, f"{name}-200{suffix}")
                    page.get_by_label("Evaluation").select_option("short")
                    page.get_by_text("Example-by-example").first.wait_for(timeout=20000)
                    page.wait_for_timeout(800)
                    name = f"{name}-20-historical"
                h = page.evaluate("document.documentElement.scrollHeight")
                page.set_viewport_size({"width": width, "height": min(max(h, 900), 10000)})
                page.wait_for_timeout(400)
                page.screenshot(path=str(OUT / f"{name}{suffix}.png"))
                page.set_viewport_size({"width": width, "height": 900})
                print("saved", name + suffix, h)
            page.close()
        b.close()
    (ROOT / ERRORS_FILE).write_text(json.dumps(errors, indent=2), encoding="utf-8")
    print("console errors:", sum(len(v) for v in errors.values()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
