# UX and Information Architecture

**Status:** Proposed

Sourcery should feel like entering an investigation, not administering an intelligence platform. The product exposes a small investigative grammar and progressively reveals the machinery beneath it.

## The Case is home

Creating a Case requires only a title. Questions, hunches, URLs, files, and datasets are welcome seeds, not mandatory configuration fields. Sourcery follows creation with a bounded orientation pass and proposes a practical starting map.

Returning to a Case opens the **Case Brief**, not a blank chat, task queue, or dashboard. The Brief answers the question: *what matters now?*

It contains:

- **Current Picture** — a handful of short takeaways, each traceable to evidence or a clearly labeled inference.
- **Most Active Threads** — the inquiries currently doing meaningful work.
- **Needs You** — only genuine Waiting items: decisions, access, scope, or authorization Sourcery cannot responsibly supply itself.
- **Meaningful Changes** — evidence, coverage, or interpretations that changed since the user last looked.
- **Worth Pulling** — promising proposed next Threads or follow-ups, never dressed up as discoveries.
- **Important Findings** — durable conclusions worth keeping in view.

The Current Picture is not a giant synthetic paragraph. It is a small set of independently traceable statements that lets the user decide where to look next.

## One Case, multiple lenses

**Threads**, **Timeline**, **Evidence**, and **Findings** are lenses over the same Case. They do not create isolated workspaces or competing sources of truth.

| Lens | Primary question | What it emphasizes |
| --- | --- | --- |
| **Threads** | What are we trying to learn? | Lines of inquiry, Current Reads, state, and relationships. |
| **Timeline** | What happened, and when? | The subject's chronology and source-supported event dates. |
| **Evidence** | What can we inspect and verify? | Sources, documents, passages, provenance, coverage, and contradictions. |
| **Findings** | What durable conclusions have we earned? | Syntheses, lineage, counterevidence, and limitations. |

Timeline is the chronology of the subject under investigation. Sourcery's own activity, job runs, and agent history belong in Thread history or an unobtrusive activity record, never in the investigative timeline.

## Threads without ceremony

A Thread begins with the user's natural-language “hmm”: a question, suspected relationship, anomaly, or observation. Opening it shows the Current Read first, then the evidence and limitations that matter, history, connected Threads, and useful next steps.

The Thread tree is deliberately subtle in ordinary Case views. It becomes a first-class spatial and navigational tool only when the user enters the Threads lens. This preserves the value of hierarchy without making every Case feel like a project plan.

State is legible in human terms:

- **Active:** Sourcery is pursuing it.
- **Waiting:** the user genuinely needs to provide something.
- **Resolved:** there is a Resolution.
- **Dead:** it has a brief reason and can be reopened.

Do not add approval queues, assignment fields, status matrices, or required templates merely to make the system look controlled. Evidence discipline belongs in provenance, citations, clear labels, and the research engine—not UI ceremony.

## Evidence and conclusion behavior

Evidence should always be near enough to inspect. Any material statement should lead to its original source page, timestamp, or row through Lightbox or an equivalent evidence view. Facts, attributed claims, inferences, hypotheses, and coverage limitations must look different from one another.

Resolved Threads earn a Resolution. Findings are reserved for syntheses that deserve durable reuse, may combine multiple Threads, and visibly preserve their Thread lineage. The interface should make it easy to understand what informed a Finding without forcing users to navigate a database schema.

## Interaction principles

- Start with what changed and what matters; reveal mechanics on demand.
- Let Sourcery propose structure and next work, but make proposals visually distinct from established knowledge.
- Prefer concise briefings, source inspection, and one-click continuation over configuration pages.
- Make uncertainty useful: show the limiting evidence, coverage gap, or unresolved contradiction next to the claim.
- Preserve the pleasurable, tactile investigative moments—opening a source, following a relationship, pulling a Thread—while keeping the visual system calm and legible.

The intended experience is simple interaction with a complex investigation engine. If a feature primarily helps administer the engine rather than investigate the Case, it must earn its place.
