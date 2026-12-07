# Adding your own content

The Modbus, Purdue and Italian material is example content. To study something else:

1. **Add sources.** Put books, PDFs, markdown or company docs under `references/` (`books/`, `pdfs/`, `markdown/`, `company-docs/`). Run `/ingest`. PDFs are converted once into `references/markdown/<name>.md` plus a `<name>.index.md` with a table of contents, per-section summaries and key terms; `references/INDEX.md` gets one line per source.
2. **Study.** `/study <concept>`. Pick a lowercase-kebab-case slug; it will be shared by the note, lab, progress row and web pages.
3. **Practice.** `/quiz <concept>` for problems, `/lab <concept>` for a hands-on lab. Open the website to solve them.
4. **Verify real-world examples.** The problem writer fetches sources and records them in `references/markdown/real-world-cases.md` before citing them.

## Lab README format

Labs have a fixed structure because the website turns it into a stepper:

`# Lab: <title>`, `## Before you start`, `## Goal`, `## Prerequisites`, `## Source references`, `## Safety`, `## Files`, `## Steps` (one numbered list, which becomes the tick boxes), `## Expected result`, `## Done when`, `## Stretch goals`.

Keep a solution in `labs/<slug>/solution/` and try the starter file first.

## Copyright

Books and company documents in `references/` stay on your machine (the folder is git-ignored). If you publish study notes, paraphrase rather than reproduce text you do not have the right to share.

## Tips

- Prefer sources you can read fully. If a PDF will not extract, the agents say so instead of guessing.
- Items marked `[?]` in converted notes were uncertain after OCR: check them in the original.
- Keep the 7-column table in `logs/progress.md` intact; the site parses it.
