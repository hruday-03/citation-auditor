# Citation Auditor

An agent that checks whether a citation exists and actually supports the claim it's attached to.
Verdicts: SUPPORTS, MISREPRESENTS, METADATA_ERROR, NOT_FOUND, UNVERIFIABLE.

## Goal
Portfolio project to demonstrate agent design. The agent loop (tools, prompt,
stopping logic, state) is the core. Explain your choices there; don't just write code.

## Rules
- Cache every external API response to disk; never hit a live API in tests.
- Tool outputs returned to the agent must be short (passages, not whole papers).
- Keep changes small and scoped to the task I give you; ask before adding dependencies.
- Python, LangGraph, Pydantic.

## Decision records
- Record significant architectural/implementation decisions in `docs/decisions/`, one Markdown file per source file, with the source tree mirrored and every directory prefixed `d-`.
  Example: `citation_auditor/sub/example.py` → `docs/decisions/d-citation_auditor/d-sub/example.md`.
- Append new decisions to that file under a `##` heading (decision, why, cost). Don't create a file per decision.
- Skip trivial details; keep entries short. Create the file only when the source file has a real decision to record.
