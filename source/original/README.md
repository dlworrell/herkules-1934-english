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

After adding or replacing the source PDF, record provenance and checksums in this directory. `make edt-pilot` writes `SHA256SUMS` and `provenance.md`. Check the file from the top of the repository with `(cd source/original && sha256sum --check SHA256SUMS)`.

What the current PDF says about itself: author Pelle Söderström, made with Microsoft Word on 16 October 2015, 337 pages, third edition.

Large generated artifacts should not be committed unless they are intentionally preserved as source material.
