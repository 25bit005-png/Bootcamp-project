"""Tests verifying English/Tamil translation parity and serving."""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

from backend.app import create_app
from backend.config import AppConfig
from backend.services.firebase_store import SampleDataRepository

I18N_PATH = Path(__file__).resolve().parent.parent / "frontend" / "src" / "pages" / "i18n.js"


class TestI18n(unittest.TestCase):
    def test_en_and_ta_dictionaries_have_exact_key_and_placeholder_parity(self) -> None:
        script = f"""
import {{ pathToFileURL }} from 'node:url';
globalThis.window = {{ localStorage: {{ getItem: () => null, setItem: () => {{}} }} }};
globalThis.document = {{ documentElement: {{ lang: 'en' }} }};
const mod = await import(pathToFileURL({json.dumps(str(I18N_PATH))}).href);
const enKeys = Object.keys(mod.TRANSLATIONS.en).sort();
const taKeys = Object.keys(mod.TRANSLATIONS.ta).sort();
const missingInTa = enKeys.filter((k) => !(k in mod.TRANSLATIONS.ta));
const extraInTa = taKeys.filter((k) => !(k in mod.TRANSLATIONS.en));
const emptyInTa = taKeys.filter((k) => !String(mod.TRANSLATIONS.ta[k] || '').trim());
const placeholderMismatches = enKeys.filter((k) => {{
  const enP = (String(mod.TRANSLATIONS.en[k]).match(/\\{{[^}}]+\\}}/g) || []).sort().join(',');
  const taP = (String(mod.TRANSLATIONS.ta[k] || '').match(/\\{{[^}}]+\\}}/g) || []).sort().join(',');
  return enP !== taP;
}});
const hasTamilScript = /[\\u0B80-\\u0BFF]/.test(mod.TRANSLATIONS.ta.brandTitle);
console.log(JSON.stringify({{
  count: enKeys.length,
  missingInTa,
  extraInTa,
  emptyInTa,
  placeholderMismatches,
  hasTamilScript
}}));
"""
        proc = subprocess.run(
            ["node", "--input-type=module", "-e", script],
            capture_output=True,
            text=True,
            check=True,
        )
        report = json.loads(proc.stdout.strip())
        self.assertGreater(report["count"], 100)
        self.assertEqual(report["missingInTa"], [])
        self.assertEqual(report["extraInTa"], [])
        self.assertEqual(report["emptyInTa"], [])
        self.assertEqual(report["placeholderMismatches"], [])
        self.assertTrue(report["hasTamilScript"])

    def test_i18n_module_and_language_toggle_served_and_precached(self) -> None:
        app = create_app(AppConfig(db_mode="sample"), SampleDataRepository())
        client = app.test_client()

        with client.get("/") as res:
            self.assertEqual(res.status_code, 200)
            self.assertIn(b'data-lang="ta"', res.data)
            self.assertIn("தமிழ்".encode("utf-8"), res.data)

        with client.get("/src/pages/i18n.js") as res:
            self.assertEqual(res.status_code, 200)
            self.assertIn("சகாயம்".encode("utf-8"), res.data)

        with client.get("/sw.js") as res:
            self.assertEqual(res.status_code, 200)
            self.assertIn(b"sahayam-v4", res.data)
            self.assertIn(b"/src/pages/i18n.js", res.data)


if __name__ == "__main__":
    unittest.main()
