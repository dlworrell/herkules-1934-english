# SPDX-FileCopyrightText: 2026 Donovan Worrell
# SPDX-License-Identifier: Apache-2.0
"""The chapter check: what it refuses, what it finds, and when a report is out of date."""
import contextlib
from hashlib import sha256
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_chapter", ROOT / "build/scripts/check_chapter.py")
chapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chapter)


def node(page, text, kind="paragraph"):
    return {"id": f"p{page}", "kind": kind, "text": text, "source_regions": [{"page": page}], "children": []}


def document(*nodes):
    return {"root": {"id": "document", "kind": "document", "metadata": {}, "fingerprint": "x", "children": list(nodes)}}


DEFINITION = {
    "slug": "09-test", "source_language": "sv",
    "sections": {"9": "Kylning", "9.1": "Pump"}, "tables": {"9.1": "Values"}, "lists": {"9.1": 2},
    "warnings": {"9.1": "OBSERVERA!"}, "terms": {"Kylare": "kylare"},
}
GOOD_TEXT = "9 Kylning\nEn kyl-\nare\n9.1 Pump\nOBSERVERA! Het."
GOOD_HTML = (
    '<html lang="sv"><body><a href="#a">9</a><a href="#b">9.1</a><h1 id="a">9 Kylning</h1>'
    '<h2 id="b">9.1 Pump</h2><table></table><ul></ul><img src="x" alt="Pump"></body></html>'
)


class ChapterTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        patch = mock.patch.object(chapter, "ROOT", self.root)
        patch.start()
        self.addCleanup(patch.stop)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def failures(self, html=GOOD_HTML, text=GOOD_TEXT, kind="paragraph", ready=False,
                 terms="Kylare,Radiator,", english="# 9 Cooling\n## 9.1 Pump\n"):
        self.write("work/output/book.html", html)
        self.write("work/reports/document/quality.json", json.dumps({"overall_score": 50, "publication_ready": ready}))
        self.write("reference/glossary/terms.csv", f"swedish,english,notes\n{terms}\n")
        self.write("source/english/09-test.md", english)
        found = chapter.find_problems(DEFINITION, document(node(1, text, kind)), self.root / "work")
        return {item["check"] for item in found if item["result"] == "failed"}

    def test_a_good_chapter_has_no_failures(self):
        self.assertEqual(set(), self.failures())

    def test_each_problem_is_found(self):
        cases = {
            "Every section heading was read": {"text": GOOD_TEXT.replace("9.1 Pump", "Pump")},
            "Every warning box was read": {"text": GOOD_TEXT.replace("OBSERVERA! Het.", "")},
            "Every listed term was read": {"text": GOOD_TEXT.replace("kyl-\nare", "sak")},
            "The page states the language of its text": {"html": GOOD_HTML.replace('"sv"', '"en"')},
            "Headings are marked as headings": {"html": GOOD_HTML.replace("h2", "p")},
            "Tables are marked as tables": {"html": GOOD_HTML.replace("table", "div")},
            "Lists are marked as lists": {"html": GOOD_HTML.replace("ul>", "div>")},
            "Prose and tables are not marked as mathematics": {"kind": "equation"},
            "Every image has a text alternative": {"html": GOOD_HTML.replace(' alt="Pump"', "")},
            "Every link inside the page has a target": {"html": GOOD_HTML.replace('"#b"', '"#c"')},
            "No two parts share an id": {"html": GOOD_HTML.replace("<ul>", '<ul id="a">')},
            "Each section can be reached by a link": {"html": GOOD_HTML.replace('<a href="#b">9.1</a>', "")},
            "Every listed term is in the glossary": {"terms": "Motorblock,Engine block,"},
            "Every section has an English heading": {"english": "# 9 Cooling\n"},
            "The English text is translated": {"english": "# 9 Cooling\n## 9.1 Pump\nText to be translated.\n"},
            "EDT's own score reflects the failures above": {"ready": True},
        }
        for check, change in cases.items():
            with self.subTest(check=check):
                self.assertEqual({check}, self.failures(**change))

    def test_a_term_split_at_the_end_of_a_line_is_read(self):
        for text in ("atmosfär-övertryck", "Atmosfär-\növertryck", "atmos-\nfär-övertryck"):
            with self.subTest(text=text):
                self.assertTrue(chapter.was_read("atmosfär-övertryck", text))
        self.assertFalse(chapter.was_read("atmosfär-övertryck", "atmosfär\növertryck"))

    def test_a_definition_outside_the_repository_is_refused_before_the_build(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(chapter, "make_report") as build, \
                contextlib.redirect_stderr(io.StringIO()) as errors:
            outside = Path(folder) / "c.json"
            outside.write_text('{"slug": "c"}', encoding="utf-8")
            self.assertEqual(2, chapter.main([str(outside)]))
        build.assert_not_called()
        self.assertIn("is not in this repository", errors.getvalue())

    def test_a_missing_page_is_refused(self):
        with self.assertRaisesRegex(chapter.ChapterError, "every page from 1 to 3"):
            chapter.select_pages(document(node(1, "a"), node(3, "c")), 1, 3)

    def test_only_the_chapter_is_kept(self):
        kept = chapter.select_pages(document(node(1, "a"), node(2, "b"), node(3, "c")), 2, 2)
        self.assertEqual(["b"], [item["text"] for item in kept["root"]["children"]])

    def source(self, recorded=None, imported=None):
        value = sha256(b"pdf").hexdigest()
        self.write("source/original/M.pdf", "pdf")
        self.write("source/original/SHA256SUMS", f"{recorded or value}  M.pdf\n")
        self.write("reports/pilot/M/import-report.json", json.dumps({"sha256": imported or value}))
        return value

    def test_the_source_must_match_its_records(self):
        self.assertEqual(self.source(), chapter.check_source("M")["sha256"])
        self.source(recorded="0" * 64)
        with self.assertRaisesRegex(chapter.ChapterError, "SHA256SUMS"):
            chapter.check_source("M")
        self.source(imported="0" * 64)
        with self.assertRaisesRegex(chapter.ChapterError, "not made from this"):
            chapter.check_source("M")

    def test_an_unpinned_toolkit_is_refused(self):
        line = 'dependencies = ["engineering-docs-toolkit @ git+https://github.com/dlworrell/engineering-docs-toolkit.git{}"]'
        self.write("pyproject.toml", line.format("@" + "a" * 40))
        self.assertEqual("a" * 40, chapter.toolkit_commit())
        for pin in ("", "@main"):
            self.write("pyproject.toml", line.format(pin))
            with self.assertRaises(chapter.ChapterError):
                chapter.toolkit_commit()

    def test_a_changed_report_is_reported(self):
        self.write("edt/chapters/c.json", json.dumps({"slug": "c"}))
        definition = str(self.root / "edt/chapters/c.json")
        report = {"number": "9", "findings": []}
        with mock.patch.object(chapter, "make_report", return_value=report), \
                mock.patch.object(chapter, "render", return_value="report\n"), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(1, chapter.main([definition]))
            self.assertEqual(0, chapter.main([definition, "--write"]))
            self.assertEqual(0, chapter.main([definition]))
            self.write("reports/chapters/c.md", "edited\n")
            self.assertEqual(1, chapter.main([definition]))
        self.assertIn("reports/chapters/c.md", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
