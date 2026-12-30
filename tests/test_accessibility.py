"""Automated structural and WCAG 2.1 AA contrast accessibility tests."""

from __future__ import annotations

import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX_HTML = ROOT / "frontend" / "public" / "index.html"
MAIN_CSS = ROOT / "frontend" / "src" / "styles" / "main.css"
ZONE_MAP_JS = ROOT / "frontend" / "src" / "components" / "zoneMap.js"
TRIAGE_JS = ROOT / "frontend" / "src" / "components" / "triageBoard.js"
SW_JS = ROOT / "frontend" / "public" / "sw.js"


class _A11yHtmlParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.html_lang: str | None = None
        self.in_title = False
        self.title_text = ""
        self.viewport_content = ""
        self.landmarks: dict[str, int] = {}
        self.h1_count = 0
        self.ids: set[str] = set()
        self.label_fors: set[str] = set()
        self.form_controls: list[dict[str, str]] = []
        self.skip_link_href: str | None = None
        self.inline_handlers: list[str] = []
        self.positive_tabindex: list[str] = []
        self.has_polite_live = False
        self.has_assertive_live = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ad = {k: (v or "") for k, v in attrs}
        if tag == "html":
            self.html_lang = ad.get("lang")
        if tag == "title":
            self.in_title = True
        if tag == "meta" and ad.get("name") == "viewport":
            self.viewport_content = ad.get("content", "")
        if tag in {"header", "nav", "main", "aside", "footer"}:
            self.landmarks[tag] = self.landmarks.get(tag, 0) + 1
        if tag == "h1":
            self.h1_count += 1
        if "id" in ad and ad["id"]:
            self.ids.add(ad["id"])
        if tag == "label" and ad.get("for"):
            self.label_fors.add(ad["for"])
        if tag in {"input", "select", "textarea"} and ad.get("type") != "hidden":
            self.form_controls.append(ad)
        if tag == "a" and "skip-link" in ad.get("class", ""):
            self.skip_link_href = ad.get("href")
        for attr_name in ad:
            if attr_name.startswith("on"):
                self.inline_handlers.append(f"<{tag} {attr_name}>")
        if "tabindex" in ad:
            try:
                if int(ad["tabindex"]) > 0:
                    self.positive_tabindex.append(f"<{tag} tabindex={ad['tabindex']}>")
            except ValueError:
                pass
        if ad.get("aria-live") == "polite" or ad.get("role") == "status":
            self.has_polite_live = True
        if ad.get("aria-live") == "assertive" or ad.get("role") == "alert":
            self.has_assertive_live = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_text += data


def _rel_luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    rgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast_ratio(fg: str, bg: str) -> float:
    l1, l2 = sorted((_rel_luminance(fg), _rel_luminance(bg)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


class TestAccessibility(unittest.TestCase):
    def setUp(self) -> None:
        self.html = INDEX_HTML.read_text(encoding="utf-8")
        self.parser = _A11yHtmlParser()
        self.parser.feed(self.html)
        self.css = MAIN_CSS.read_text(encoding="utf-8")

    def test_document_landmarks_heading_and_zoom(self) -> None:
        self.assertTrue(self.html.lstrip().startswith("<!DOCTYPE html>"))
        self.assertEqual(self.parser.html_lang, "en")
        self.assertTrue(self.parser.title_text.strip())
        self.assertNotIn("user-scalable=no", self.parser.viewport_content.lower())
        self.assertNotIn("maximum-scale=1", self.parser.viewport_content.lower())
        self.assertEqual(self.parser.h1_count, 1)
        self.assertEqual(self.parser.landmarks.get("main"), 1)
        for lm in ("header", "nav", "aside", "footer"):
            self.assertGreaterEqual(self.parser.landmarks.get(lm, 0), 1, f"Missing <{lm}> landmark")

    def test_skip_link_live_regions_and_clean_semantics(self) -> None:
        self.assertIsNotNone(self.parser.skip_link_href)
        target_id = (self.parser.skip_link_href or "").lstrip("#")
        self.assertIn(target_id, self.parser.ids)
        self.assertTrue(self.parser.has_polite_live)
        self.assertTrue(self.parser.has_assertive_live)
        self.assertEqual(self.parser.inline_handlers, [])
        self.assertEqual(self.parser.positive_tabindex, [])

    def test_all_static_form_controls_have_labels(self) -> None:
        for ctrl in self.parser.form_controls:
            ctrl_id = ctrl.get("id", "")
            has_label = ctrl_id in self.parser.label_fors or bool(ctrl.get("aria-label"))
            self.assertTrue(has_label, f"Unlabeled form control: {ctrl}")

    def test_css_tokens_meet_wcag_aa_contrast(self) -> None:
        tokens = dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9a-fA-F]{6})\s*;", self.css))
        text_pairs = [
            ("ink-primary", "bg-canvas"),
            ("ink-primary", "bg-surface"),
            ("ink-secondary", "bg-surface"),
            ("ink-secondary", "bg-canvas"),
            ("ink-secondary", "bg-subtle"),
            ("brand", "bg-surface"),
            ("brand", "brand-tint"),
            ("critical", "critical-tint"),
            ("high", "high-tint"),
            ("ok", "ok-tint"),
        ]
        for fg, bg in text_pairs:
            ratio = _contrast_ratio(tokens[fg], tokens[bg])
            self.assertGreaterEqual(ratio, 4.5, f"{fg} on {bg} contrast too low: {ratio:.2f}")

        border_ratio = _contrast_ratio(tokens["border-strong"], tokens["bg-surface"])
        self.assertGreaterEqual(border_ratio, 3.0, f"Interactive border contrast too low: {border_ratio:.2f}")

        self.assertIn("prefers-reduced-motion: reduce", self.css)
        self.assertIn("pointer: coarse", self.css)
        self.assertIn("forced-colors: active", self.css)

    def test_interactive_svg_map_and_progress_meter_are_accessible(self) -> None:
        map_js = ZONE_MAP_JS.read_text(encoding="utf-8")
        self.assertIn('role: "button"', map_js)
        self.assertIn('tabindex: "0"', map_js)
        self.assertIn('"Enter"', map_js)
        self.assertIn('"keyup"', map_js)
        self.assertIn('"aria-hidden": "true"', map_js)

        triage_js = TRIAGE_JS.read_text(encoding="utf-8")
        self.assertIn('meter.setAttribute("aria-label"', triage_js)
        self.assertIn('lang = "en"', triage_js)

        sw_js = SW_JS.read_text(encoding="utf-8")
        self.assertIn("sahayam-v5", sw_js)


if __name__ == "__main__":
    unittest.main()
