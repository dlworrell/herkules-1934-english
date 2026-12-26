<!--
SPDX-FileCopyrightText: Donovan Worrell

SPDX-License-Identifier: Apache-2.0
Catalyst-File-ID: urn:uuid:c243d725-b10b-4b39-a632-5bebcbdca205
-->

# HERKULES 1934 English Technical Edition

This repository contains the working English technical edition of Pelle Soderstrom's HERKULES 1934 workshop manual.

The goal is a reproducible technical publication: Swedish source notes, English translation, glossary, concordance, indexes, translation memory, review reports, accessibility reports, and generated outputs from one source tree.

## Relationship to EDT

This repository is the book project. Engineering Docs Toolkit (EDT) is the reusable engine.

HERKULES should contain HERKULES-specific assets, editorial history, source notes, translation work, glossary decisions, generated reports, and publication output. EDT should contain reusable document-processing code.

## Current structure

- `source/original/` original PDFs, scans, checksums, and provenance notes
- `source/swedish/` original-language transcription and page notes
- `source/english/` translated chapters
- `reference/glossary/` terminology tables
- `reference/indexes/` generated and curated indexes
- `reference/concordance/` parts and cross-reference tables
- `reference/tm/` translation memory files and TMX exports
- `reports/` OCR, semantic, translation, accessibility, and build reports
- `archive/pre-edt-work/` older exploratory work preserved for provenance and future reuse
- `build/scripts/` legacy build tooling until replaced by EDT wrappers
- `output/` generated files, ignored unless intentionally committed
- `edt/project.yml` EDT project manifest
- `pyproject.toml` Python project metadata and EDT dependency declaration

## Archive policy

Older work should not be thrown away. Material that predates the EDT-driven layout should move into `archive/pre-edt-work/` until reviewed.

Reusable material can later be promoted into the active folders:

- transcription and page notes into `source/swedish/`
- English draft material into `source/english/`
- terminology into `reference/glossary/`
- translation units into `reference/tm/`
- indexing and part-number work into `reference/indexes/` or `reference/concordance/`
- source PDF and scan provenance into `source/original/`

## Build

Legacy build targets remain available:

```sh
make build
make check
make indexes
make glossary
make pandoc
```

EDT-facing targets have been added conservatively:

```sh
make edt-check
make edt-pilot
make edt-report
make edt-html
```

## What works today

- `make build` joins the English chapters. They are placeholders: no chapter is translated yet.
- `make edt-pilot` reads pages 1 to 100 of the Swedish manual with EDT, by text recognition. [The setup](docs/edt-deployment.md) names the exact EDT version.
- `make chapter-check` builds chapter 2 from that import. [Its report](reports/chapters/02-general-information.md) lists what is wrong with it: the chapter fails 10 of 16 checks, so it is a test of the process, not something to read or to work on an engine from.

Whether the Swedish manual may be published here is [not confirmed](source/original/README.md).

## Releasing

Changes move `dev-daily` → `fitment` → `main`, and a release is published only after the owner approves it. See [docs/RELEASING.md](docs/RELEASING.md).
