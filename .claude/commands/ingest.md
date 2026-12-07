---
description: Index new files added to references/ (convert PDFs, build per-source indexes).
argument-hint: [path, optional]
---

Ingest: $ARGUMENTS

List files under `references/` (or the given path) that are not yet in `references/INDEX.md`. Delegate to `reference-scout` (haiku) to convert PDFs to `references/markdown/`, build per-source indexes, and update `references/INDEX.md`. Log the ingest in `logs/sessions/<today>.md`. Report what was added and any failures (e.g. scanned PDFs needing OCR).
