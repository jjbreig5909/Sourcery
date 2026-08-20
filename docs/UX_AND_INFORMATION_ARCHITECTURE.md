# UX and Information Architecture

**Status:** Canonical — Foundation F0

Sourcery should feel like entering an investigation, not administering an intelligence platform. The product exposes a small investigative grammar and progressively reveals the machinery beneath it.

## The Case is home

Creating a Case requires only a title. Questions, hunches, URLs, files, datasets, archives, and other starting material are welcome seeds, not mandatory configuration fields.

Sourcery follows creation with a bounded orientation pass. It may inspect supplied material, state obvious coverage limitations, and propose a small set of useful Threads. Orientation creates a starting map; it does not promote interesting observations into conclusions.

Returning to a Case opens the **Case Brief**, not a blank chat, task queue, graph, document browser, activity feed, or dashboard.

The Brief answers: *What matters now?*

It contains:

- **Current Picture** — several short takeaways, each traceable to evidence or clearly labeled analysis;
- **Most Active Threads** — the inquiries currently doing meaningful work;
- **Needs You** — only genuine Waiting items: decisions, access, scope, material, or authorization Sourcery cannot responsibly supply itself;
- **Meaningful Changes** — evidence, coverage, interpretations, Resolutions, or Findings that changed since the user last looked;
- **Worth Pulling** — promising proposed next Threads or follow-ups, never dressed up as established discoveries; and
- **Important Findings** — durable conclusions worth keeping in view.

The Current Picture is not one giant synthetic paragraph. It is a small set of independently traceable statements that lets the user decide where to look next.

Operational problems may appear when they materially block or qualify the investigation, but the Brief is not a system-administration dashboard.

## One Case, multiple lenses

The primary Case lenses are **Brief**, **Threads**, **Timeline**, **Evidence**, and **Findings**.

They are views over the same Case. They do not create isolated workspaces or competing sources of truth.

| Lens | Primary question | What it emphasizes |
| --- | --- | --- |
| **Brief** | What matters now? | Current Picture, active work, meaningful change, decisions, and Findings. |
| **Threads** | What are we trying to learn? | Lines of inquiry, Current Reads, states, hierarchy, cross-links, and next work. |
| **Timeline** | What happened, and when? | The subject's chronology and source-supported or qualified event dates. |
| **Evidence** | What can we inspect and verify? | Artifacts, exact Anchors, provenance, coverage, source ancestry, contradictions, and limitations. |
| **Findings** | What durable conclusions have we earned? | Accepted syntheses, Thread lineage, evidence, counterevidence, uncertainty, and correction history. |

Timeline is the chronology of the subject under investigation. Sourcery's own activity, Jobs, Research Runs, tool calls, and agent history belong in Thread history or an unobtrusive research record, never in the investigative timeline.

Corkboard remains a deliberate hypothesis and relationship workbench reachable from the relevant Case or Thread. It is not the Case home or the universal truth store.

## Threads without ceremony

A Thread begins with the user's natural-language “hmm”: a question, suspected relationship, anomaly, unusual source, contradiction, recurring name, or vague suspicion.

Opening a Thread shows:

1. its concise **Current Read**;
2. the strongest evidence, contradiction, limitations, and coverage that matter now;
3. useful next work;
4. connected and child Threads;
5. the accepted Resolution, when present; and
6. progressively disclosed research history.

The Thread tree is deliberately subtle in ordinary Case views. It becomes a first-class spatial and navigational tool only when the user enters the Threads lens. This preserves the value of hierarchy without making every Case feel like a project plan.

Child Threads express decomposition or useful organization. They do not isolate memory. A Thread may surface material from any authorized part of the Case when it helps answer the current inquiry.

Cross-Thread relationships should be legible but restrained. The interface should favor meaningful labels such as “depends on,” “contradicts,” “shares evidence,” “continuation of,” or “contributes to” over a generic knot of lines.

## Thread state

Thread state is legible in human terms:

- **Active:** Sourcery has a useful next move.
- **Waiting:** the user genuinely needs to provide or decide something.
- **Resolved:** there is an accepted Resolution.
- **Dead:** there is a concise reason the line is not worth pursuing under the present evidence or scope.

`Waiting` must not mean work is queued, a tool failed, a source is temporarily unavailable, or the answer remains uncertain. Those are execution or research conditions that Sourcery should normally handle or explain without turning them into user obligations.

A Waiting item states exactly what Sourcery needs, why it matters, what happens if the user declines, and the recommended choice when Sourcery can provide one.

A Dead Thread remains inspectable and may be reopened when new material genuinely changes its prospects.

Do not add assignment fields, percent-complete bars, status matrices, approval queues, or required templates merely to make the system look controlled.

## Resolutions and Findings

Every Resolved Thread has a concise **Resolution**.

The default presentation answers:

- What did this Thread establish or bound?
- What remains uncertain?
- Why did Sourcery stop?
- Which evidence and coverage matter most?

A Resolution may remain a useful local answer and never become a Finding.

A **Finding** is reserved for a durable synthesis that deserves reuse beyond one Thread. A Finding may combine multiple branches and must show the Threads and Resolutions that contributed to it.

The interface should make lineage understandable without exposing database mechanics. A user should be able to move from:

> Finding → contributing Threads → material Claims → evidence relationship → exact Anchor → preserved Artifact and provenance

Each step should be deliberate and close. Not every layer needs to be visible at once.

Acceptance, epistemic assessment, and publication are separate. An internally accepted Finding is not automatically published. A published Finding is not rendered more certain merely because it left Sourcery.

## Evidence and Claim presentation

Evidence should always be near enough to inspect.

The user-facing distinction should normally be plain:

- **Source says** — an attributed assertion;
- **Observed** — a low-interpretation extraction, measurement, or visible fact about the material;
- **Sourcery assesses** — an analytic Claim or synthesis;
- **Hypothesis** — an idea under test;
- **Contested or limited** — material contradiction or qualification exists; and
- **Accepted Finding** — a durable conclusion accepted under the Case's authority policy.

The interface does not need to display these exact labels everywhere, but it must never make source text, model output, hypothesis, and accepted analysis look interchangeable.

Any material statement should lead to the original Page, timestamp, row, field, image region, or other exact Anchor through Lightbox or an equivalent viewer.

Uncertainty should be useful rather than ornamental. Show the one or two factors that materially limit the conclusion: a weak identity match, dependent sources, incomplete coverage, low-quality OCR, an unresolved chronology conflict, or another plausible explanation.

Do not reduce uncertainty to an unexplained percentage.

## Meaningful change

Sourcery performs a large amount of work that should not demand attention.

A change belongs in the Brief when it affects what the investigator should understand or do, such as:

- a material new source or version;
- evidence that supports, contradicts, or limits an active Claim;
- a changed Current Read;
- a reopened Dead Thread;
- a Resolution or Finding that may require correction;
- a meaningful coverage improvement or newly discovered gap;
- a genuine Waiting decision; or
- a promising lead that crosses the novelty and relevance threshold.

Routine retries, successful indexing, ordinary tool calls, and model narration belong in research history or operational detail, not the main experience.

## Autonomy in the interface

Sourcery should feel active without performing agent theater.

Show compactly:

- what Sourcery attempted;
- what it found;
- what failed or was unavailable;
- what changed in the investigation;
- why it stopped;
- what it recommends next; and
- what, if anything, needs the user.

Do not show a scrolling performance of internal thought.

Low-risk public research within approved boundaries proceeds quietly. Consequential actions surface at the point of decision with the relevant evidence, impact, options, and Sourcery's recommendation already assembled.

## Progressive disclosure

The common path remains simple:

1. Open the Case Brief.
2. Choose an active Thread, meaningful change, or Finding.
3. Inspect the concise assessment.
4. Open the evidence when useful.
5. Continue, redirect, resolve, or approve the consequential conclusion.

Advanced users can reach source genealogy, processing receipts, Coverage Snapshots, Research Runs, identity decisions, full Claim history, and detailed provenance without making those concepts prerequisites for ordinary use.

Simplicity means Sourcery carries the machinery. It does not mean hiding uncertainty, source scope, failures, or model involvement when they matter.

## Interaction principles

- Start with what changed and what matters; reveal mechanics on demand.
- Let Sourcery propose structure and next work, but make proposals visually distinct from accepted knowledge.
- Prefer concise briefings, source inspection, and one-action continuation over configuration pages.
- Keep the Thread hierarchy subtle until the user deliberately dives into it.
- Treat Timeline as subject chronology and research history as a separate concern.
- Make contradiction and limiting evidence as easy to inspect as support.
- Preserve the pleasurable investigative moments—opening a source, following a relationship, pulling a Thread—while keeping the visual system calm and legible.
- Do not expose internal epistemic machinery unless it helps the user judge the investigation.

The intended experience is simple interaction with a complex investigation engine. If a feature primarily helps administer the engine rather than investigate the Case, it must earn its place.
