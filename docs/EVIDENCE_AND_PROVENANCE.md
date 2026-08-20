# Evidence and Provenance

**Status:** Canonical — Foundation F0

## Purpose

This document defines how Sourcery preserves investigative material and keeps every consequential conclusion traceable to what was actually acquired, inspected, processed, and used.

It extends the existing Sourcery evidence kernel. It does not replace the proven `Source → Capture → Asset ← Document → Page → Passage` chain, exact Page citations, selective OCR receipts, Lightbox behavior, coverage accounting, or immutable raw storage.

The governing distinction is:

> An Artifact is preserved material. Evidence is the role an exact part of that material or a prior assertion plays relative to a specific Claim.

## Preservation layers

### Source and Collection

A **Source** describes the origin, custodian, publisher, distribution channel, or service through which material becomes available.

A **Collection** describes a bounded body of material and its methodology or scope: a docket, release, archive, dataset, registry, feed, reading room, records collection, or equivalent.

Source identity and Collection identity are distinct from the bytes acquired from them. They may record:

- official, primary, mirror, derivative, or lead status;
- custodian and publisher;
- temporal, geographic, jurisdictional, and subject coverage;
- update cadence and version behavior;
- identifiers and record-count expectations;
- known omissions and methodology;
- access, retention, redistribution, and sensitivity constraints; and
- known dependencies on other Sources or Collections.

“Official” or “primary” describes provenance and proximity. It does not make every assertion true.

### Capture or Acquisition

A **Capture** records one attempt to retrieve, receive, observe, import, or manually add material.

The receipt begins before acquisition work when practical and records:

- stable identity;
- requested target and referrer or originating action;
- Case, Source, Collection, Research Run, and Tool Invocation context where applicable;
- acting user, agent, worker, collector, and version;
- request time, completion time, and outcome;
- response or transfer metadata;
- redirects and final target where relevant;
- approval and policy decisions;
- errors, retries, truncation, and size limits; and
- the resulting immutable content objects or an explicit reason none were produced.

A failed attempt is still durable research history. It must not disappear merely because it produced no Artifact.

The current `Capture` table remains the canonical receipt for existing HTTP PDF intake. V2 generalizes the pattern; it does not alter the meaning of existing rows.

### Asset

An **Asset** is an immutable content object, normally identified by a cryptographic hash and byte size.

The existing SHA-256 Asset and read-only content-addressed storage layout remain authoritative for acquired PDF bytes. Exact duplicate bytes may be deduplicated globally without collapsing their distinct Captures, Sources, Case associations, or interpretations.

An Asset hash establishes byte identity within the limits of the hashing and storage process. It does not by itself establish authenticity, authorship, completeness, logical document identity, or source independence.

### Artifact

An **Artifact** is the stable logical identity of an investigative item as Sourcery needs to refer to it over time.

Examples include a filing, memorandum, webpage, API record, dataset, email, photograph, recording, report, court order, document package, or manually recorded item.

Artifact identity is not defined solely by bytes:

- one Artifact may have several versions;
- one version may have several representations;
- identical bytes may have arrived through distinct source chains;
- different bytes may represent the same logical work; and
- identity may remain uncertain or disputed.

Identity decisions retain rationale, provenance, and reversibility. Sourcery must not merge Artifacts merely because a model thinks they look similar.

An Artifact is not an epistemic conclusion. It may contain assertions, be cited as evidence, or merely remain examined material.

### Artifact Version

An **Artifact Version** is one distinguishable state, release, edition, revision, amendment, or observed instance of an Artifact.

A version may be identified by an official version number, filing amendment, publication timestamp, release package, capture time, content change, or an explicit investigative decision.

Version relationships are typed and directional. Useful relationships include:

- `revision_of`;
- `supersedes`;
- `corrects`;
- `redaction_release_of`;
- `translation_of`;
- `derived_from`; and
- `duplicate_expression_of`.

Uncertain version relationships remain proposals or qualified Claims rather than silently becoming accepted genealogy.

### Representation

A **Representation** is a concrete encoding, rendering, or structured expression of an Artifact Version.

Examples include:

- a source PDF;
- HTML response bytes;
- a DOM snapshot;
- WARC or WACZ capture;
- JSON or XML response;
- spreadsheet file;
- rendered page image;
- transcript;
- OCR text and word coordinates;
- normalized table;
- audio waveform; or
- video rendition.

A preserved source Representation is backed by an immutable Asset whenever technically and legally practical. Derived Representations remain distinct from source Representations and retain the processing lineage that created them.

A derived text extraction never replaces the original file. A screenshot never becomes the only record of a webpage when a stronger capture was available. A normalized API row never erases the raw response from which it came.

## Anchors and citations

### Anchor

An **Anchor** is a stable, exact, media-aware selector into a particular Representation.

An Anchor identifies the smallest useful verifiable target without pretending all media are pages. Depending on the representation, it may use:

- PDF Page identity and source page label;
- page plus bounding box or polygon;
- exact text quote with prefix and suffix;
- character or byte positions;
- DOM, CSS, XPath, or element identity;
- JSON Pointer or equivalent structured path;
- dataset record identifier and field;
- spreadsheet sheet, row, column, cell, or range;
- image region;
- audio or video time range;
- archive member path; or
- a compound selector using more than one method.

Every Anchor targets a specific Representation identity or hash. Selectors may be migrated or re-resolved, but the originally cited target and selector remain available.

A citation is a user-facing reference to an Anchor plus enough Artifact, Source, and provenance context to inspect it. The Anchor is the durable machine target; the citation is its presentation.

### Anchor robustness

Where practical, Sourcery preserves complementary selectors. For example, an HTML citation may retain both a DOM path and exact text quote; a PDF citation may retain Page identity, source label, extracted quote, and coordinates.

When a representation changes, Sourcery may create a mapped Anchor for the new version. It must not silently move an old citation to text that merely looks similar.

Low-confidence OCR, failed selector resolution, missing media, and representation drift remain visible to the reasoning and user layers.

## Provenance lineage

Provenance explains how an item came to exist and what it depends on.

Sourcery records typed relationships among Sources, Collections, Captures, Assets, Artifacts, Versions, Representations, Anchors, processing activities, tools, models, users, agents, and workers.

Minimum lineage questions are:

1. Where did this material come from?
2. When and under what scope was it acquired?
3. What exact bytes or structured output were preserved?
4. What processing produced the representation or extracted value being used?
5. Which earlier material or tool output did it depend on?
6. Who or what made the relevant identity, interpretation, or acceptance decision?
7. Can the result be reproduced, and what prevents exact reproduction?

Lineage relationships may express derivation, quotation, import, mirror, revision, common origin, transformation, or uncertain dependency.

Multiple Sources or URLs do not imply independence. Sourcery preserves known or suspected common ancestry and avoids converting a count of copies into a count of corroborating source chains.

## Processing provenance

A **Processing Run** records a deterministic or model-assisted transformation of preserved material.

It includes, as applicable:

- target Artifact Version, Representation, Anchor, Document, or Page;
- tool, provider, model, and version;
- configuration and prompt or template version;
- input identities and hashes;
- start and completion times;
- acting worker and environment;
- metrics, quality signals, warnings, and outcome;
- produced Representations, files, or structured outputs;
- cost or resource use;
- local or remote execution;
- data released outside Sourcery; and
- reproducibility limitations.

The existing `ProcessingRun` records for Documents and Pages remain valid. V2 may add a generalized typed subject relation or companion record rather than widening or rewriting past rows.

Sourcery does not require private model chain-of-thought. It preserves inputs, outputs, actions, concise rationales, and decisions necessary to audit the result.

## External tools and model outputs

A search engine result, API response, MCP result, browser observation, OSINT utility output, or model output is not accepted knowledge merely because a tool returned it.

Every meaningful **Tool Invocation** records:

- the trusted capability definition and version;
- acting user, agent, worker, and parent Research Run;
- inputs and input Artifact references;
- allowed network and data-release scope;
- start, completion, retries, and outcome;
- cost, quota, or rate-limit consumption where relevant;
- raw output or a justified lightweight receipt;
- normalized outputs and the process that produced them;
- policy or approval decisions; and
- reproducibility qualification.

Where practical and lawful, raw output is preserved before normalization. Transient search snippets may begin as lookup receipts and leads; Sourcery should acquire the underlying source before using them for consequential Claims.

Capture strength is consequence-proportional. Sourcery may distinguish:

1. **Lookup receipt** — target, time, response metadata, and bounded result;
2. **Standard capture** — immutable response bytes or equivalent representation plus hash and headers;
3. **Browser archive** — page state, DOM/resources, screenshot, and replayable capture where useful; and
4. **Forensic capture** — stronger request/response, environment, QA, and chain-of-custody detail.

These are capture profiles, not user-facing workflow gates.

## Temporal semantics

Sourcery must not overload one `date` field.

Relevant time types include:

- event or valid time in the subject matter;
- effective time;
- source publication, filing, or issue time;
- first and last observation time;
- acquisition or capture time;
- processing time;
- analytic recording time;
- correction or supersession time; and
- uncertainty or range around any of the above.

Time values record source, precision, timezone where relevant, and whether they are asserted, inferred, or unknown.

A Capture timestamp is not automatically the event date. Acquisition order is not chronology. Two apparently contradictory Claims may both be valid in different periods.

Timeline uses event and valid time from the subject of the investigation. Capture, processing, and research-execution time remain available in provenance and the research ledger.

## Coverage snapshots

A **Coverage Snapshot** freezes the scope under which a search, Research Run, Resolution, Finding, or absence statement was made.

It records, as applicable:

- included Cases, Collections, Sources, Artifact Versions, and Representations;
- date, jurisdiction, and entity scope;
- known units and processed/searchable units;
- native, OCR, quarantined, failed, blank, unavailable, and excluded material;
- connector and tool availability;
- queries, exact terms, aliases, filters, and limits;
- failures, truncation, rate limits, or access restrictions;
- snapshot time; and
- the Research Run or decision that created it.

A current Case coverage view is a projection. A Coverage Snapshot is durable evidence of what the system could and could not inspect at a particular time.

“No matching material was found in this snapshot” may support a carefully scoped Claim. It must never be silently rewritten as “there is no evidence.”

## Evidence Relationships

An Artifact, Representation, or Anchor is not intrinsically supporting or contradicting.

An **Evidence Relationship** connects an exact Anchor or prior Claim revision to a target Claim revision and records one role:

- **supporting** — increases the case for the target Claim;
- **contradicting** — conflicts with or provides evidence against it;
- **limiting** — narrows its scope, strength, applicability, or permissible wording; or
- **contextual** — helps interpret it without materially supporting or opposing it.

Each relationship includes a concise rationale and keeps separate:

- directness;
- extraction or observation quality;
- source quality;
- attribution;
- source ancestry and likely independence;
- temporal and jurisdictional fit;
- entity-identity assumptions;
- authority state; and
- authoring actor or process.

Support and contradiction may coexist. Sourcery does not delete one side to produce a cleaner story.

Evidence Relationships and their interpretation are defined further in `CLAIMS_CONFIDENCE_AND_CONTRADICTION.md`.

## Evolution of the current PDF kernel

The current PDF path is a proven specialization and remains protected:

```text
Case -> Source -> Capture -> Asset <- Document -> Page -> Passage
                                      \             \-> ProcessingRun
                                       \-> Lightbox / exact citations
```

V2 evolves this path additively:

- `Asset` continues to identify immutable PDF bytes.
- `Capture` continues to record each acquisition attempt and its outcome.
- `Document` remains the existing Case-local logical PDF record.
- `Page` remains the authoritative stable PDF citation target and source-label carrier.
- `Passage` remains the searchable page-derived retrieval unit.
- native extraction, OCR text, OCR coordinates, quality states, and receipts remain derived Representations or processing outputs without losing their existing identifiers;
- an Anchor may directly reference an existing Page and optionally add quote or region selectors; and
- Artifact, Version, Representation, and Case-association records may be added around this chain through compatibility mappings.

The migration must not:

- rename or repurpose current Asset, Document, Page, Passage, Capture, or ProcessingRun identities;
- invent Page numbers for non-page media;
- change existing Lightbox URLs or citation meaning without a compatibility layer;
- replace original PDF bytes with OCR or normalized text;
- weaken citation ownership checks;
- discard existing OCR coverage categories or receipts; or
- rewrite old Finding citations into unverified generic Anchors.

The Federal Register Case remains the regression fixture for these guarantees.

## Storage and identity boundaries

Immutable content identity may be global to avoid duplicate storage. Case inclusion, interpretation, policy, sensitivity, and accepted Claims remain Case-bound unless explicitly shared.

Deletion from a Case does not necessarily delete a globally preserved Asset. Retention and rights policy determine whether bytes may remain, be isolated, or be removed. Any destructive action affecting unique evidence requires consequence-proportional review and a durable receipt.

Canonical records live in conventional durable storage. Search indexes, embeddings, thumbnails, graph projections, summaries, and caches are rebuildable and never the sole provenance record.

## Required invariants

- Acquisition attempts, including failures, remain durable.
- Preserved source bytes are immutable and content-addressed where practical.
- Logical identity, version identity, and byte identity remain distinct.
- Derived Representations never replace their source Representation.
- Every Anchor targets a specific Representation and retains its original selector.
- Every material citation can reach the preserved source and its acquisition and processing lineage.
- External tool and model outputs retain invocation provenance.
- Source ancestry and dependency remain visible when judging corroboration.
- Temporal meanings remain distinct.
- Absence and completeness statements retain a Coverage Snapshot.
- Evidence roles are relative to Claim revisions.
- Existing PDF/Page citation guarantees survive v2 unchanged through additive compatibility.
