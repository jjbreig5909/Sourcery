# Sourcery Vision

**Status:** Canonical — Foundation F0

## What Sourcery Is

Sourcery is a self-hosted investigative research system that turns overwhelming public information into material people can actually reason about.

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

- identify useful sources;
- understand what an artifact actually establishes;
- follow people, organizations, dates, places, identifiers, and relationships;
- reconcile conflicting information;
- distinguish repetition from independent corroboration;
- remember what has already been investigated;
- identify unanswered questions;
- test hypotheses;
- revisit old conclusions when new material appears; and
- preserve enough provenance that another person can verify the work.

Existing tools tend to solve individual pieces of that problem.

Sourcery should connect them.

---

## The Product Thesis

Sourcery should not attempt to reinvent every search engine, OSINT utility, document processor, public database, or AI model.

Sourcery should become the investigative layer that knows how to use them together.

A document corpus, court record, archived webpage, API response, SEC filing, OSINT result, image, audio recording, dataset row, historical snapshot, or manually recorded observation may all become useful investigative material.

Sourcery preserves that material, understands where it came from, connects it to an investigation, and helps determine what it actually supports.

**Evidence is not a lifecycle stage or a generic bucket of source material.** Evidence is the role that anchored material or an attributed assertion plays relative to a particular claim, question, or conclusion. The same artifact may support one claim, contradict another, limit a third, and provide context for a fourth.

Sourcery's long-term advantage is not any particular AI model.

Its advantage is accumulated artifacts, provenance, evidence relationships, research history, and investigative memory.

---

## The Investigative Flow

Investigation often moves through a recognizable human flow:

**Question or hunch → research → observation → lead → hypothesis → testing and challenge → resolution → finding**

Corroboration, contradiction, correction, and renewed uncertainty may occur anywhere in that flow.

This describes how an investigation develops. It is not a required workflow and must not become a database lifecycle in which material is mechanically promoted from one object type to the next.

An observation may immediately answer a narrow question. A hypothesis may die without producing a conclusion. Contradiction may reopen a previously resolved line of inquiry. Material becomes evidence only through its relationship to what the investigator is trying to establish.

A user should still be able to begin with something as simple as:

> “What the hell is going on with this company?”

Sourcery handles the investigative bookkeeping underneath.

---

## Cases and Threads

A **Case** is the root investigation. Creating one requires only a title, although a question, hunch, URL, document, dataset, archive, or other starting material may be supplied.

Sourcery performs a bounded orientation pass and suggests promising **Threads** without treating interesting discoveries as conclusions.

A Thread is any line of inquiry worth following. Threads may begin as questions, hypotheses, unusual sources, contradictions, recurring names, vague suspicions, or simple moments of “Hmm.” They may contain child Threads, cross-reference other Threads, and draw on the shared knowledge of the entire Case.

Optional **Sections** may organize Threads for human convenience. Sections carry no epistemic meaning.

Threads remain in one of four simple user-facing states:

- **Active** — useful research can continue now.
- **Waiting** — Sourcery genuinely needs a decision, source, access, clarification, or authorization from the user.
- **Resolved** — the Thread has a concise, traceable Resolution.
- **Dead** — the line of inquiry was abandoned or disproved for a recorded reason, but may be reopened if circumstances change.

A Resolution records the bounded answer reached by one Thread. It does not automatically become a Finding.

A **Finding** is a durable conclusion or synthesis worth preserving beyond one Thread. It may draw from multiple Threads and branches, while retaining visible lineage back through those Threads to the underlying claims, evidence, and provenance.

The user should approve consequential conclusions, not complete epistemic paperwork.

---

## The Case Experience

Returning to an established Case opens a **Case Brief**, not a document browser, graph, activity feed, or dashboard.

The Brief makes the investigation understandable now:

- **Current Picture** — several short, traceable takeaways;
- **Most Active Threads**;
- **Needs You**;
- **Meaningful Changes**;
- **Worth Pulling**; and
- **Important Findings**.

The primary Case lenses are:

- **Brief**;
- **Threads**;
- **Timeline**;
- **Evidence**; and
- **Findings**.

These are views over one investigation, not separate stores of truth. Timeline represents chronology in the subject of the investigation. Sourcery's own execution history belongs in research history, not the subject timeline.

The Thread hierarchy should remain visually subtle until the investigator deliberately enters the Threads workspace. Moving into Threads should feel like intentionally diving into the investigation.

---

## Core Capabilities

### Corpus intelligence

Sourcery can acquire, preserve, process, search, and reason over large collections of documents and data while retaining exact provenance to the underlying material.

### Live OSINT research

Sourcery can use external investigative resources including public APIs, databases, archives, search systems, OSINT utilities, MCP servers, and specialized services.

External tools are capabilities Sourcery uses, not features Sourcery must reinvent.

### Autonomous research

Sourcery can break a research objective into questions, choose appropriate tools, execute bounded research, follow promising leads, seek contradictory evidence, and decide what appears worth investigating next.

Autonomy should feel like delegating work to a capable researcher, not configuring an automation platform. The user is the escalation point, not the default operator.

### Investigation memory

Sourcery remembers not only successful Findings, but searches performed, material examined, unresolved questions, rejected explanations, contradictions, corrections, dead ends, prior interpretations, and why work stopped.

Threads contribute to and consult shared Case knowledge rather than behaving as isolated memory silos. Durable memory is broad; model context remains selective and relevant.

### Evidence-centered reasoning

Material claims remain connected to the anchored material and attributed assertions that support, contradict, limit, or contextualize them.

Sourcery distinguishes what a source says, what a tool extracted, what Sourcery or the investigator infers, what remains hypothetical, and what has been accepted as a durable conclusion.

### Passive research

When new material appears or unused compute is available, Sourcery may continue bounded useful work: processing backlogs, checking standing questions, enriching existing knowledge, revisiting Dead Threads when genuinely warranted, or identifying meaningful changes.

Passive work remains tied to approved scope, useful stopping conditions, and a real investigative purpose.

---

## The Experience

Sourcery should feel more like entering an investigation than administering a database.

The default experience should emphasize:

- what we currently know;
- why we think it;
- what changed;
- what appears interesting;
- what remains uncertain; and
- what Sourcery can investigate next.

Evidence and complexity should always be reachable without always being visible.

Advanced capability should reveal itself progressively as the investigation demands it.

Corkboard, timelines, evidence views, source history, research activity, and other investigative surfaces should make complicated research easier to understand rather than merely displaying more information.

Exploration should be enjoyable.

Curiosity is part of the product.

---

## Autonomy and Control

Sourcery should not treat every action as equally dangerous.

Low-risk, reversible public research within approved boundaries should generally proceed without interruption.

Actions that materially widen scope, consume unusual resources, involve sensitive people or data, require credentials or privileged access, release information to remote systems, perform destructive or irreversible operations, communicate externally, publish, or accept consequential conclusions should receive proportionate oversight.

The goal is neither unrestricted autonomy nor confirmation-dialog hell.

The goal is trustworthy delegation.

---

## Compute Philosophy

Jefflix is Sourcery's home, but not necessarily its only computer.

Sourcery should eventually treat trusted computers as a pool of capabilities:

- CPU;
- GPU;
- RAM;
- storage;
- network availability; and
- specialized software.

Workers may join and leave without threatening investigation integrity. Jefflix remains the authority for accepted state and preserved evidence until a deliberate architecture decision says otherwise.

Sourcery consumes spare capacity rather than competing with the user's real workloads.

Interactive use, gaming, work, Plex, and other declared priorities win.

Sourcery eats the leftovers.

---

## What Sourcery Is Not

Sourcery is not:

- a truth oracle;
- an automatic accusation machine;
- a conspiracy generator;
- a replacement for human judgment;
- merely “chat with PDFs”;
- merely a knowledge graph;
- merely an OSINT launcher;
- a general web crawler with a prettier interface;
- an excuse to automate every possible task;
- an enterprise workflow system disguised as an investigation tool; or
- a universal ontology project.

---

## The Goal

Sourcery succeeds when a person can investigate something vastly larger or more complicated than they could reasonably handle alone while remaining able to understand and verify how the resulting conclusions were reached.

The desired experience is simple:

Ask an interesting question.

Let Sourcery do the complicated work.

Follow whatever becomes interesting.

See the receipts.

Keep pulling the thread.
