"""Combined GST prefaces need the same fragments as headings rendered by GitHub."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
import unittest


ROOT = Path(__file__).resolve().parents[1] / "prefaces"
LOCALES = {"en": "Page", "ru": "Страница"}


class CombinedLinksTest(unittest.TestCase):
    def check_links(self, combined, lang):
        prefix = LOCALES[lang]
        markdown = combined.read_text(encoding="utf-8")
        links = re.findall(rf"(?m)^- \[({prefix} \d\d [^\]]+)\]\(#([^\n)]+)\)$", markdown)
        headings = re.findall(rf"(?m)^## ({prefix} \d\d .+)$", markdown)
        self.assertEqual(len(links), 8)
        self.assertEqual([title for title, _ in links], headings)
        # GitHub removes the punctuation (including the em dash) but replaces
        # each space independently, so both spaces around the dash remain.
        for title, target in links:
            cleaned = re.sub(r"[^\w -]", "", title).lower().replace(" ", "-")
            self.assertEqual(target, cleaned)
        first = f"{prefix.lower()}-01--title-vol-1"
        self.assertEqual(links[0][1], first)

    def test_committed_english_and_russian_toc(self):
        for lang in LOCALES:
            with self.subTest(lang=lang):
                self.check_links(ROOT / f"gstpref_all.{lang}.md", lang)

    @contextmanager
    def generated(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            script = folder / "build_combined.py"
            shutil.copyfile(ROOT / script.name, script)
            for source in ROOT.glob("gstpref[0-9][0-9]*.md"):
                shutil.copyfile(source, folder / source.name)
            subprocess.run(
                [sys.executable, str(script)], check=True, capture_output=True,
                env={**os.environ, "DICT": "gst"}, timeout=20,
            )
            yield folder

    def test_generated_english_and_russian_toc(self):
        with self.generated() as folder:
            for lang in LOCALES:
                with self.subTest(lang=lang):
                    self.check_links(folder / f"gstpref_all.{lang}.md", lang)

    def test_generated_scan_metadata_is_not_lost_after_date_line(self):
        with self.generated() as folder:
            for lang, prefix in LOCALES.items():
                with self.subTest(lang=lang):
                    markdown = (folder / f"gstpref_all.{lang}.md").read_text(encoding="utf-8")
                    self.assertIn(f"## {prefix} 01 — Title (vol. 1)", markdown)
                    suffix = ".md" if lang == "en" else ".ru.md"
                    for page in range(1, 9):
                        source = (folder / f"gstpref{page:02d}{suffix}").read_text(encoding="utf-8")
                        vol = re.search(r"(?m)^volume:\s*(\S+)", source).group(1)
                        scan = re.search(r"(?m)^source_scan:\s*(\S+)", source).group(1)
                        data_url = re.search(r"(?m)^source_url:\s*(\S+)", source)
                        url = data_url.group(1) if data_url else ""
                        self.assertRegex(
                            markdown, rf"(?m)^## {prefix} {page:02d} .+ \(vol\. {re.escape(vol)}\)$"
                        )
                        self.assertIn(f"[{scan}]({url})</sub>", markdown)
                    self.assertNotIn("source_scan:", markdown)


if __name__ == "__main__":
    unittest.main()
