# Multi-provider router

Claude Code can pin each agent to a Claude model. `tools/router.py` does the same job for **Anthropic, OpenAI and Gemini** (or any mix) without Claude Code. It uses only the Python standard library.

## What it does

1. **Classifies** the request into a tier with a cheap local rule set (no model call): `quick` (lookups), `core` (normal explanations, labs, problems) or `deep` (proofs, security reasoning, cross-source synthesis, "I still don't get it").
2. **Grounds** the request: it searches `references/markdown/` and `topics/` itself (keyword scoring), so grounding does not depend on any provider's tools.
3. **Calls** the model configured for that tier in `router.config.json`, using the matching agent prompt from `.claude/agents/<agent>.md` as the system prompt.
4. **Escalates**: if the agent replies `ESCALATE`, the router re-runs one tier up (or straight to `deep` for proofs, security or cross-source questions).
5. **Logs** every call to `logs/routing.md` and the day's session file, and, when it saves a note, adds the concept to `logs/progress.md`. This is deterministic code, not a hook that asks a model to remember.

## Configure

`router.config.json` has three parts:

| Key | Meaning |
|---|---|
| `agents` | Which tier each agent belongs to |
| `profiles` | For each profile name, a `provider` and `model` per tier |
| `providers` | The environment variable that holds each provider's API key |

Profiles that ship: `claude` (filled in), `openai`, `gemini` (model ids empty: fill in the ones you use), `mixed` (an example that uses three vendors), and `mock` (offline, for tests).

```json
"mixed": {
  "quick": { "provider": "gemini",    "model": "<your Gemini model id>" },
  "core":  { "provider": "anthropic", "model": "claude-sonnet-5-5" },
  "deep":  { "provider": "openai",    "model": "<your OpenAI model id>" }
}
```

API keys are read from `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` and `GEMINI_API_KEY`. They are never stored in the config or printed.

```powershell
$env:OPENAI_API_KEY = "..."          # this terminal only
$env:ROUTER_PROFILE = "openai"        # or pass --profile
```

## Use

```powershell
python tools/router.py route "why does Modbus lack authentication?"    # classify only, no network
python tools/router.py ask   "define MBAP header" --profile openai
python tools/router.py study "Purdue model levels" --save purdue-model # writes topics/purdue-model.md
python tools/router.py quiz  purdue-model --count 3 --profile gemini    # writes problems/*.json, then validates
python tools/router.py ask   "..." --tier deep --dry-run                # shows sources and prompt size, sends nothing
```

`--tier` forces a tier, `--agent` forces an agent, `-k` sets the number of excerpts (default 6).

## Tier mapping across vendors

| Tier | Claude | OpenAI / Gemini |
|---|---|---|
| quick | haiku | the vendor's small, fast model |
| core | sonnet | the vendor's mid-size model |
| deep | opus | the vendor's strongest reasoning model |

The tiers are not equivalent across vendors. Treat the mapping as a judgement call and adjust it per profile.

## Limits to know about

- **No tools for the model.** The router puts the excerpts in the prompt and the model replies with text; the router writes the files. A model cannot browse, so `quiz` can only cite entries that already exist in `references/markdown/real-world-cases.md`. Fetch and record new sources first (for example with Claude Code's `problem-setter`).
- **`quiz` validates, but does not repair.** Problems that fail `check_problems.py` are deleted and reported. Weaker models may need a stronger `core` tier or a retry.
- **Retrieval is keyword-based.** It is fast and offline, not semantic. Questions phrased very differently from your sources may miss; use `--dry-run` to see which excerpts were chosen.
- **Privacy.** For real providers the router sends your question and the selected excerpts from your local files to that provider, and prints a line saying so first. Do not put anything in `references/` you are not willing to send.
- **Live calls are untested here.** The provider adapters are tested offline against recorded request and response shapes. Check one call per provider with your own key before relying on it.

## Tests

```powershell
python tools/test_router.py
```

25 offline tests cover classification, retrieval, config errors, the three request/response shapes, key-leak safety, escalation, logging and quiz validation.
