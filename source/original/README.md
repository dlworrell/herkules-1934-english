# Original Source Material

This directory holds the canonical source artifacts for the HERKULES book project.

Keep original source filenames. Do not rename incoming manual files just to normalize them.

The EDT pilot manifest currently expects the primary source PDF at:

```text
source/original/Manual-HERKULES-2015-10-16-1.pdf
```

`make edt-pilot` will fail before generating pilot output when this file is missing.

Expected contents include:

- scanned manual PDFs
- original page images
- source checksums
- acquisition or provenance notes

After adding or replacing the source PDF, record provenance and checksums in this directory. `make edt-pilot` writes `SHA256SUMS` and `provenance.md`. Check the file with `sha256sum --check SHA256SUMS`.

What the current PDF says about itself: author Pelle Söderström, made with Microsoft Word on 16 October 2015, 337 pages, third edition. Its settings allow opening it but not copying or printing.

Still unknown: who gave this copy to the project, when, and whether the author allows it to be published here or translated. [Source handling](../../docs/source-handling.md) says not to commit source PDFs until redistribution rights are confirmed.

Large generated artifacts should not be committed unless they are intentionally preserved as source material.
