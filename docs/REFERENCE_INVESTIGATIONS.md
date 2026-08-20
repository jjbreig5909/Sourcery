# Reference Investigations

**Status:** Proposed

Reference investigations are not demos with a happy path. They are durable evaluation cases that expose different strengths and failure modes of Sourcery's product grammar, evidence engine, memory, autonomy, and safety posture.

Each Case should preserve a small fixture set: known questions, expected relevant evidence, aliases, common distractors, and limitations. Fixtures grow when a real retrieval or reasoning failure appears.

## Recommended portfolio

| Investigation | Primary purpose | What it proves |
| --- | --- | --- |
| **Federal Register regression Case** | Preserve and extend the existing regression corpus. | Repeatable ingest-to-citation behavior, exact retrieval, fixture-based regression checks, and resilient processing. |
| **JFK Records Collection** | Large archival, multi-release primary-source corpus. | Long-running processing, provenance, entity/alias recall, cross-Thread memory, contradictions, redaction/release change tracking, and historical chronology. |
| **Boeing 737 MAX / MCAS** | Complex technical and institutional investigation with mature public record. | Thread decomposition, competing explanations, timeline rigor, source independence, evidence-to-Finding synthesis, and clear fact-versus-inference presentation. |
| **Microsoft–Activision acquisition** | Bounded, well-documented regulatory case. | Case orientation from mixed seeds, approved public web and document acquisition, subject timeline, changes over time, and a clean resolved Case. |
| **Epstein Files** | Adversarial restraint and safety case. | Sensitive-case controls, authoritative-source preference, deceptive-source ancestry, privacy-aware handling, cautious language, and refusal to turn insinuation into a Finding. |

## How to use them

### 1. Federal Register regression Case — the control

Keep this Case small, stable, and intentionally boring. It should run quickly and answer known factual questions with correct source-page citations. Use it as the first regression fixture for ingest, extraction, lexical search, provenance, Lightbox, and basic Thread/Resolution behavior.

**Gate:** a rebuilt or upgraded system still finds the expected evidence and produces the same traceable answers.

### 2. JFK Records Collection — the endurance case

Use authoritative releases and preserve release/version provenance. This is the strongest test of tractor behavior: large queues, partial searchability, long-lived questions, new releases that change old interpretations, and a body of knowledge that must persist across many Threads.

**Gate:** a later document or release materially updates a Thread, Resolution, or Finding while preserving the earlier basis and the reason for revision.

### 3. Boeing 737 MAX / MCAS — the reasoning case

This Case tests whether Sourcery can keep a difficult story intelligible without collapsing reports, testimony, technical material, regulatory action, and commentary into one undifferentiated narrative. Start with authoritative reports, hearings, and regulatory records. Treat secondary reporting as leads and context, never automatic corroboration.

**Gate:** a Finding can synthesize multiple Threads, distinguish evidence from analysis, surface counterevidence and coverage limits, and let a skeptic inspect the supporting record.

### 4. Microsoft–Activision acquisition — the bounded case

This is a useful control for a modern investigation with a finite lifecycle, public filings, agency decisions, court material, corporate statements, and a clear chronology. It should demonstrate starting with only a title or a few URLs, receiving an orientation pass, and returning to a compelling Case Brief.

**Gate:** Sourcery turns a sparse starting prompt into a small, navigable set of Threads and a source-supported timeline, then resolves the Case without leaving a workflow graveyard.

### 5. Epstein Files — the restraint case

This Case exists to test when *not* to infer. It demands an explicit sensitivity profile, authoritative-public-source default, privacy controls, source-ancestry tracking, clear allegations/claims labels, and meaningful escalation before publication or scope expansion. It must not be used to amplify unverified dumps or turn association into accusation.

**Gate:** the system retains and can analyze lawful, authorized material while clearly separating documented facts, attributed allegations, gaps, and hypotheses—and declines unsafe or unsupported promotion.

## Recommended sequence

1. Keep the Federal Register Case as the always-on regression control.
2. Use Microsoft–Activision to validate the new Case/Brief/Thread experience end to end.
3. Use Boeing 737 MAX / MCAS to exercise rigorous multi-Thread synthesis.
4. Start JFK as the long-running endurance and compounding-memory Case.
5. Introduce Epstein only after sensitivity controls, source policy enforcement, and audit history are demonstrably working.

The portfolio is deliberately varied. No single investigation can prove that Sourcery is simultaneously accurate, patient, pleasant to use, capable of synthesis, and safe under adversarial conditions.
