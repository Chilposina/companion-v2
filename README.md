# Companion v2 — a care-assistant that remembers people safely 🤝

Python · cryptography (AES-256-GCM) · anti-hallucination by design

**Idea:** an assistant of company for people who struggle to stay accompanied
on their own — older adults living alone as the primary case.

> Docs, specs and comments are in Spanish (the project's working language).
> Code identifiers are in English-friendly Spanish.

## What makes it different

- **"The LLM proposes, the code decides."** A person only exists in memory if
  their name literally appears in what the user said — the model can't invent
  people (anti-hallucination validator).
- **Encrypted memory.** Every sensitive value is stored with AES-256-GCM
  (`cifrado.py`).
- **Anti-merge.** Two different "Marías" never overwrite each other; ambiguity
  raises a question instead of guessing (`AmbiguedadNombre`).
- **Tested per module.** C1–C5 have their own test suites (`tests/`).

## Modules (C1–C5)

| Module | Responsibility |
|---|---|
| `captura` | Captures what the person says |
| `extraer` | Extracts people, facts and intentions (LLM proposes) |
| `memoria` | Remembers people by bond, not by frequency |
| `riesgo` | Detects risk situations |
| `ofertas` | Offers help without overwhelming |

## Run

```bash
pip install -r requirements.txt
```

## Status

Active. Product spec (v2) approved, C5 (people memory) implemented first —
the piece that makes the assistant feel safe to talk to.
