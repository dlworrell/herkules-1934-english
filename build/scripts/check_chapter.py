#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Donovan Worrell
# SPDX-License-Identifier: Apache-2.0
"""Build one chapter from the retained pilot import and record what is wrong with it.

    check_chapter.py DEFINITION            check that the retained report is up to date
    check_chapter.py DEFINITION --write    write the report

The chapter goes to .edt/work/chapters/, which Git ignores. The report in
reports/chapters/ holds digests and findings, not the text. A finding does not fail
the command; a report that no longer matches the chapter does.
"""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
OUTPUTS = (
    "output/book.md",
    "output/book.html",
    "reports/document/quality.json",
    "reports/document/quality.md",
    "reports/document/reference-graph.json",
    "reports/document/reference-graph.md",
    "reports/document/validation.json",
    "reports/document/validation.md",
)


class ChapterError(Exception):
    """The chapter cannot be built or checked."""


class Page(HTMLParser):
    """The parts of an HTML page that the checks need."""

    def __init__(self, text: str) -> None:
        super().__init__()
        self.tags: list[str] = []
        self.ids: list[str] = []
        self.links: list[str] = []
        self.images_without_alt = 0
        self.language = ""
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        self.tags.append(tag)
        if tag == "html":
            self.language = values.get("lang") or ""
        if values.get("id"):
            self.ids.append(values["id"])
        if tag == "a" and values.get("href"):
            self.links.append(values["href"])
        if tag == "img" and values.get("alt") is None:
            self.images_without_alt += 1


def digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def toolkit_commit() -> str:
    match = re.search(r"engineering-docs-toolkit\.git@([0-9a-f]{40})\"", (ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    if not match:
        raise ChapterError("pyproject.toml does not pin engineering-docs-toolkit to a commit")
    return match.group(1)


def check_source(name: str) -> dict[str, str]:
    """The PDF, the checksum file and the import report must name the same file."""
    pdf = ROOT / "source" / "original" / f"{name}.pdf"
    actual = digest(pdf)
    recorded = (pdf.parent / "SHA256SUMS").read_text(encoding="utf-8").split()
    imported = json.loads((ROOT / "reports" / "pilot" / name / "import-report.json").read_text(encoding="utf-8"))["sha256"]
    if recorded != [actual, pdf.name]:
        raise ChapterError(f"source/original/SHA256SUMS does not match {pdf.name}")
    if imported != actual:
        raise ChapterError(f"the retained import was not made from this {pdf.name}")
    return {"path": str(pdf.relative_to(ROOT)), "sha256": actual}


def select_pages(document: dict, first: int, last: int) -> dict:
    root = document["root"]
    nodes = [node for node in root["children"] if first <= node["source_regions"][0]["page"] <= last]
    pages = [node["source_regions"][0]["page"] for node in nodes]
    if sorted(set(pages)) != list(range(first, last + 1)):
        raise ChapterError(f"the import does not hold every page from {first} to {last}")
    chapter = {key: value for key, value in root.items() if key != "fingerprint"}
    chapter["children"] = nodes
    chapter["metadata"] = {**root["metadata"], "page_range": f"{first}-{last}"}
    return {"page_count": last - first + 1, "root": chapter}


def build(definition: dict, chapter: dict) -> tuple[Path, list[str]]:
    work = ROOT / ".edt" / "work" / "chapters" / definition["slug"]
    if work.exists():
        shutil.rmtree(work)
    edom = work / "output" / "import" / "edom" / "canonical-document.edom.json"
    edom.parent.mkdir(parents=True)
    edom.write_text(json.dumps(chapter, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (work / "edt.toml").write_text(
        "schema_version = 1\n\n[project]\n"
        f'title = "HERKULES 1934, chapter {definition["number"]}"\n'
        f'language = "{definition["source_language"]}"\n\n'
        '[validation]\nfail_on = "error"\n\n[publish]\nformats = ["md", "html"]\n',
        encoding="utf-8",
    )
    messages = []
    for command in ("build", "check"):
        result = subprocess.run(
            [sys.executable, "-m", "edt.cli", command], cwd=work, capture_output=True, text=True
        )
        if command == "build" and result.returncode:
            raise ChapterError(f"edt build failed: {(result.stderr or result.stdout).strip()}")
        messages += [f"edt {command}: {line}" for line in result.stdout.splitlines() if command == "check"]
    return work, messages


def finding(area: str, check: str, passed: bool, detail: str) -> dict[str, str]:
    return {"area": area, "check": check, "result": "passed" if passed else "failed", "detail": detail}


def was_read(stem: str, text: str) -> bool:
    """A hyphen at the end of a line may split a word or belong to the term, so try both."""
    return any(stem in text.lower().replace("-\n", joint) for joint in ("", "-"))


def find_problems(definition: dict, chapter: dict, work: Path) -> list[dict[str, str]]:
    html = Page((work / "output" / "book.html").read_text(encoding="utf-8"))
    text = "\n".join(node["text"] for node in chapter["root"]["children"])
    sections, language = definition["sections"], definition["source_language"]
    headings = sum(tag in {"h1", "h2", "h3", "h4", "h5", "h6"} for tag in html.tags)
    tables, lists = html.tags.count("table"), html.tags.count("ul") + html.tags.count("ol")
    broken = [link for link in html.links if link.startswith("#") and link[1:] not in html.ids]
    unread = [n for n, title in sections.items() if not re.search(rf"^{re.escape(n)} {re.escape(title)}", text, re.M)]
    lost = [n for n, words in definition["warnings"].items() if words not in text]

    with (ROOT / "reference" / "glossary" / "terms.csv").open(encoding="utf-8", newline="") as handle:
        glossary = [row["swedish"].lower() for row in csv.DictReader(handle)]
    unread_terms = [term for term, stem in definition["terms"].items() if not was_read(stem, text)]
    undefined = [term for term, stem in definition["terms"].items() if not any(entry.startswith(stem) for entry in glossary)]
    not_mathematics = [node["source_regions"][0]["page"] for node in chapter["root"]["children"] if node["kind"] == "equation"]
    quality = json.loads((work / "reports" / "document" / "quality.json").read_text(encoding="utf-8"))

    english = (ROOT / "source" / "english" / f"{definition['slug']}.md").read_text(encoding="utf-8")
    present = re.findall(r"^#+ (\d+(?:\.\d+)*) ", english, re.M)
    untranslated = [n for n in sections if n not in present]
    placeholder = "to be translated" in english

    return [
        finding("text", "Every section heading was read", not unread, f"{len(sections) - len(unread)} of {len(sections)} found" + (f"; missing {', '.join(unread)}" if unread else "")),
        finding("text", "Every warning box was read", not lost, f"{len(definition['warnings']) - len(lost)} of {len(definition['warnings'])} found"),
        finding("text", "Every listed term was read", not unread_terms, f"{len(definition['terms']) - len(unread_terms)} of {len(definition['terms'])}" + (f"; missing {', '.join(unread_terms)}" if unread_terms else "")),
        finding("accessibility", "The page states the language of its text", html.language == language, f"the text is `{language}`, the page says `{html.language}`"),
        finding("accessibility", "Headings are marked as headings", headings >= len(sections), f"{headings} of {len(sections)}"),
        finding("accessibility", "Tables are marked as tables", tables >= len(definition["tables"]), f"{tables} of {len(definition['tables'])}"),
        finding("accessibility", "Lists are marked as lists", lists >= len(definition["lists"]), f"{lists} of {len(definition['lists'])}"),
        finding("accessibility", "Prose and tables are not marked as mathematics", not not_mathematics, "none" if not not_mathematics else f"page {', '.join(map(str, not_mathematics))} is marked as an equation, and the chapter has none"),
        finding("accessibility", "Every image has a text alternative", not html.images_without_alt, f"{html.tags.count('img')} images, {html.images_without_alt} without one. Pictures in the manual are not carried over"),
        finding("links", "Every link inside the page has a target", not broken, f"{len(html.links)} links, {len(broken)} broken"),
        finding("links", "No two parts share an id", len(html.ids) == len(set(html.ids)), f"{len(html.ids)} ids"),
        finding("links", "Each section can be reached by a link", len(html.links) >= len(sections), f"{len(html.links)} links for {len(sections)} sections"),
        finding("terminology", "Every listed term is in the glossary", not undefined, f"{len(definition['terms']) - len(undefined)} of {len(definition['terms'])}" + (f"; missing {', '.join(undefined)}" if undefined else "")),
        finding("translation", "Every section has an English heading", not untranslated, f"{len(sections) - len(untranslated)} of {len(sections)}" + (f"; missing {', '.join(untranslated)}" if untranslated else "")),
        finding("translation", "The English text is translated", not placeholder, "the file still says that the text is to be translated" if placeholder else "no placeholder text found"),
        finding("toolkit", "EDT's own score reflects the failures above", not quality["publication_ready"], f"EDT gives {quality['overall_score']} of 100 and calls the chapter " + ("ready to publish. It is not" if quality["publication_ready"] else "not ready to publish")),
    ]


def render(report: dict, definition_path: str) -> str:
    source, reading = report["source"], report["read_against_page_images"]
    lines = [
        f"# Chapter {report['number']}: what the pilot build gets right and wrong",
        "",
        f"<!-- Generated by build/scripts/check_chapter.py from {definition_path}. Do not edit. -->",
        "",
        f"This is one chapter, pages {source['pages'][0]} to {source['pages'][1]} of the Swedish manual. It says nothing about the",
        "rest of the edition. The chapter is not translated, not proofread and not ready to read.",
        "",
        "## Findings",
        "",
        "| Area | Check | Result | Detail |",
        "|---|---|---|---|",
    ]
    lines += [f"| {f['area'].capitalize()} | {f['check']} | {f['result']} | {f['detail']} |" for f in report["findings"]]
    failed = sum(f["result"] == "failed" for f in report["findings"])
    lines += ["", f"{failed} of {len(report['findings'])} checks failed. These are counts and simple rules, not a WCAG audit."]
    lines += ["", "`edt check` said: " + ("; ".join(f"`{m}`" for m in report["edt_messages"]) or "nothing") + "."]
    lines += ["", "## Seen by comparing the text with the pages", "", f"Read by {reading['by']} on {reading['date']}. Not checked by a Swedish speaker.", "", "Text recognition:", ""]
    lines += [f"- {item}" for item in reading["ocr"]]
    lines += ["", "In the manual itself:", ""]
    lines += [f"- {item}" for item in reading["source"]]
    lines += [
        "", "## Where it came from", "",
        "| Item | SHA-256 or commit |", "|---|---|",
        f"| `{source['path']}` | `{source['sha256']}` |",
        f"| `{source['import']}` | `{source['import_sha256']}` |",
        f"| engineering-docs-toolkit | `{report['toolkit_commit']}` |",
    ]
    lines += [f"| Built `{name}` | `{value}` |" for name, value in report["outputs"].items()]
    lines += ["", "## Run it again", "", "```sh", "python3 -m pip install -e .", "make chapter-check", "```", "", "The built chapter is in `.edt/work/chapters/`. `make chapter-report` rewrites this file.", ""]
    return "\n".join(lines)


def make_report(definition: dict) -> dict:
    first, last = definition["pages"]
    source = check_source(definition["source"])
    imported = ROOT / "output" / "pilot" / definition["source"] / "edom" / "canonical-document.edom.json"
    chapter = select_pages(json.loads(imported.read_text(encoding="utf-8")), first, last)
    work, messages = build(definition, chapter)
    return {
        "number": definition["number"],
        "slug": definition["slug"],
        "source": {**source, "pages": [first, last], "import": str(imported.relative_to(ROOT)), "import_sha256": digest(imported)},
        "toolkit_commit": toolkit_commit(),
        "outputs": {name: digest(work / name) for name in OUTPUTS},
        "edt_messages": messages,
        "findings": find_problems(definition, chapter, work),
        "read_against_page_images": definition["read_against_page_images"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("definition", type=Path)
    parser.add_argument("--write", action="store_true", help="write the report instead of checking it")
    args = parser.parse_args(argv)
    path = args.definition.resolve()
    try:
        if not path.is_relative_to(ROOT):
            raise ChapterError(f"{args.definition} is not in this repository")
        definition = json.loads(path.read_text(encoding="utf-8"))
        report = make_report(definition)
    except (ChapterError, OSError, KeyError, ValueError) as error:
        print(f"check_chapter: {error}", file=sys.stderr)
        return 2
    base = ROOT / "reports" / "chapters" / definition["slug"]
    files = {
        base.with_suffix(".json"): json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        base.with_suffix(".md"): render(report, str(path.relative_to(ROOT))),
    }
    failed = sum(f["result"] == "failed" for f in report["findings"])
    if args.write:
        base.parent.mkdir(parents=True, exist_ok=True)
        for target, content in files.items():
            target.write_text(content, encoding="utf-8")
    else:
        stale = [t for t, content in files.items() if not t.is_file() or t.read_text(encoding="utf-8") != content]
        if stale:
            print("Out of date: " + ", ".join(str(t.relative_to(ROOT)) for t in stale), file=sys.stderr)
            print("Run `make chapter-report` and review the difference.", file=sys.stderr)
            return 1
    print(f"Chapter {report['number']}: {failed} of {len(report['findings'])} checks failed, as recorded in reports/chapters/{definition['slug']}.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
