<!--
SPDX-FileCopyrightText: Donovan Worrell

SPDX-License-Identifier: Apache-2.0
Catalyst-File-ID: urn:uuid:d32269f3-8bcf-4485-960d-221976f64b31
-->

# EDT Deployment Plan

This repository consumes Engineering Docs Toolkit as the reusable document engine. The HERKULES repository remains the canonical home for HERKULES-specific source material, translation work, glossary decisions, reports, and generated publication outputs.

## Current migration step

Step 6: add EDT dependency metadata and safe build wrapper targets.

No existing content should be moved until the inventory in `MIGRATION.md` has been reviewed.

## Immediate goals

1. Preserve previous HERKULES work in `archive/pre-edt-work/`.
2. Keep active translation and reference work in canonical folders.
3. Use `edt/project.yml` as the project manifest.
4. Add EDT commands incrementally after the repository layout is stable.
5. Run an initial small-page pilot before processing the full manual.

## Canonical active folders

- `source/original/`
- `source/swedish/`
- `source/english/`
- `reference/glossary/`
- `reference/indexes/`
- `reference/concordance/`
- `reference/tm/`
- `reports/`
- `output/`

## Archive migration rule

Move old material into the archive first when it is obsolete, exploratory, or superseded. Promote material back into active folders only after review.

## EDT dependency strategy

The HERKULES project depends on EDT rather than copying EDT source into this repository.

Dependency metadata is declared in `pyproject.toml`:

```toml
dependencies = [
  "engineering-docs-toolkit @ git+https://github.com/dlworrell/engineering-docs-toolkit.git@362c92a7dc1b2935a6c8ec3400078dd222ea0035"
]
```

The commit is the reviewed version. Install it with the project, into a virtual
environment:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
```

The pilot also needs `pdftoppm` and Tesseract with Swedish: on Debian or Ubuntu,
`sudo apt-get install poppler-utils tesseract-ocr tesseract-ocr-swe`.

To move to a newer EDT, change the commit in `pyproject.toml` and here, run
`make edt-pilot chapter-report`, and review what changed in the reports.

## Build wrapper strategy

The legacy HERKULES build targets remain in place. EDT-specific targets are added beside them:

```sh
make edt-check
make edt-pilot
make edt-report
make edt-html
```

`make edt-pilot` imports pages 1 to 100 and rewrites `output/pilot`, `reports/pilot`, `reports/ocr` and `source/swedish/pilot`. It takes about two minutes. `make chapter-check` builds chapter 2 from that import in a few seconds and compares it with [the retained report](../reports/chapters/02-general-information.md).

## First EDT pilot

The first pilot should process a small representative page range before the entire manual:

1. Import source pages.
2. Run OCR if needed.
3. Build layout and semantic models.
4. Generate EDOM.
5. Export translation memory seeds.
6. Produce an accessibility and semantic report.
7. Generate a small HTML or DOCX preview.

The full manual should only be processed after the pilot validates the workflow.
