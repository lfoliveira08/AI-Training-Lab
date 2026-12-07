# Security notes

This is a local learning tool, not a hardened service. It is designed to run on your own computer.

## What the server does

- Binds to `127.0.0.1` only.
- Accepts requests only when the `Host` header is `127.0.0.1:<port>` or `localhost:<port>`, and when an `Origin` header is present it must match.
- Requires `Content-Type: application/json` on `POST`, caps the body at 4096 bytes, and validates ids against a slug pattern (this blocks path traversal).
- Judges answers server-side and never writes answers or solutions into `site/`.
- Returns a problem's solution (403 otherwise) only after it has been solved or given up on.

## What it does not do

- No authentication or HTTPS. Anyone who can reach the port on your machine can use it. Do not expose it to a network.
- The "earned solution" gate is a learning aid, not a secret store: the answers live in `problems/*.json`, and anyone with the repository can read them.

## Privacy

- `references/` and `logs/` are git-ignored. Check `git status` before pushing if you change `.gitignore`.
- Agents are told to use generic search terms and never to put your name, email or project details in outside requests.

## Defensive content

The Modbus and OT problems and the lab are defensive study material. The lab runs against a simulator on `127.0.0.1`; do not point scripts at equipment you do not own.
