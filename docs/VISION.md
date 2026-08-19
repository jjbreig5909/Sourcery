# Sourcery Vision

## What Sourcery Is

Sourcery is a self-hosted investigative research system that turns overwhelming public information into evidence people can actually reason about.

It combines large-scale corpus intelligence, live OSINT research, autonomous investigation, durable research memory, and evidence-centered visualization into an experience designed for one simple purpose:

> Help a curious person investigate complicated things without requiring them to operate a complicated investigation system.

Sourcery's defining product principle is:

> **Complex investigation. Simple interaction.**

The machinery behind Sourcery may be sophisticated. Using Sourcery should not feel sophisticated.

---

## The Problem

Enormous amounts of potentially important information are technically public but practically inaccessible.

Government releases, court records, corporate filings, public datasets, archived websites, FOIA productions, media, APIs, registries, and other sources frequently contain more information than any individual can realistically inspect.

Search helps, but search alone does not investigate.

An investigator must still:

- identify useful sources
- understand what an artifact actually establishes
- follow people, organizations, dates, places, identifiers, and relationships
- reconcile conflicting information
- distinguish repetition from independent corroboration
- remember what has already been investigated
- identify unanswered questions
- test hypotheses
- revisit old conclusions when new evidence appears
- preserve enough provenance that another person can verify the work

Existing tools tend to solve individual pieces of that problem.

Sourcery should connect them.

---

## The Product Thesis

Sourcery should not attempt to reinvent every search engine, OSINT utility, document processor, public database, or AI model.

Sourcery should become the investigative layer that knows how to use them together.

A document corpus is one source of evidence.

A court record is evidence.

An archived webpage is evidence.

An API response is evidence.

An SEC filing is evidence.

An OSINT tool result is evidence.

An image, audio recording, dataset row, historical snapshot, or manually recorded observation may also be evidence.

Sourcery preserves these artifacts, understands where they came from, connects them to an investigation, and helps determine what they actually support.

Its long-term advantage is not any particular AI model.

Its advantage is accumulated evidence, provenance, relationships, research history, and investigative memory.

---

## The Investigative Loop

A Sourcery investigation should be able to move naturally through:

**Question → Research → Observation → Evidence → Lead → Hypothesis → Corroboration → Contradiction → Finding**

These are not rigid workflow gates.

They are concepts Sourcery uses internally to keep sophisticated research understandable and honest.

A user should still be able to begin with something as simple as:

> “What the hell is going on with this company?”

Sourcery handles the investigative bookkeeping underneath.

---

## Core Capabilities

### Corpus intelligence

Sourcery can acquire, preserve, process, search, and reason over large collections of documents and data while retaining exact provenance to the underlying evidence.

### Live OSINT research

Sourcery can use external investigative resources including public APIs, databases, archives, search systems, OSINT utilities, MCP servers, and specialized services.

External tools are capabilities Sourcery uses, not features Sourcery must reinvent.

### Autonomous research

Sourcery can break a research objective into questions, choose appropriate tools, execute bounded research, follow promising leads, seek contradictory evidence, and decide what appears worth investigating next.

Autonomy should feel like delegating work to a capable researcher, not configuring an automation platform.

### Investigation memory

Sourcery remembers not only successful findings, but searches performed, evidence examined, unresolved questions, rejected hypotheses, contradictions, corrections, and dead ends.

Research should compound instead of repeatedly starting from zero.

### Evidence-centered reasoning

Material claims remain connected to the evidence that supports or limits them.

Sourcery distinguishes direct evidence, inference, allegation, hypothesis, and speculation rather than collapsing them into a single graph edge or AI-generated statement.

### Passive research

When new evidence appears or unused compute is available, Sourcery may continue bounded useful work: processing backlogs, checking standing questions, enriching entities, revisiting hypotheses, or identifying potentially interesting changes.

---

## The Experience

Sourcery should feel more like entering an investigation than administering a database.

The default experience should emphasize:

- what we currently know
- why we think it
- what changed
- what appears interesting
- what remains uncertain
- what Sourcery can investigate next

Evidence and complexity should always be reachable without always being visible.

Advanced capability should reveal itself progressively as the investigation demands it.

Corkboard, timelines, evidence views, source history, agent activity, and other investigative surfaces should make complicated research easier to understand rather than merely displaying more information.

Exploration should be enjoyable.

Curiosity is part of the product.

---

## Autonomy and Control

Sourcery should not treat every action as equally dangerous.

Low-risk, reversible public research should generally be easy to delegate.

Actions that widen collection scope, consume unusual resources, affect sensitive individuals, modify important conclusions, expose information externally, or create other meaningful consequences should receive proportionate oversight.

The goal is neither unrestricted autonomy nor confirmation-dialog hell.

The goal is trustworthy delegation.

---

## Compute Philosophy

Jefflix is Sourcery's home, but not necessarily its only computer.

Sourcery should eventually treat trusted computers as a pool of capabilities:

- CPU
- GPU
- RAM
- storage
- network availability
- specialized software

Workers may join and leave without threatening investigation integrity.

Sourcery consumes spare capacity rather than competing with the user's real workloads.

Interactive use, gaming, work, Plex, and other declared priorities win.

Sourcery eats the leftovers.

---

## What Sourcery Is Not

Sourcery is not:

- a truth oracle
- an automatic accusation machine
- a conspiracy generator
- a replacement for human judgment
- merely “chat with PDFs”
- merely a knowledge graph
- merely an OSINT launcher
- a general web crawler with a prettier interface
- an excuse to automate every possible task
- an enterprise workflow system disguised as an investigation tool

---

## The Goal

Sourcery succeeds when a person can investigate something vastly larger or more complicated than they could reasonably handle alone while remaining able to understand and verify how the resulting conclusions were reached.

The desired experience is simple:

Ask an interesting question.

Let Sourcery do the complicated work.

Follow whatever becomes interesting.

See the receipts.

Keep pulling the thread.