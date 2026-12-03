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