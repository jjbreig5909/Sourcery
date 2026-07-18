# Sourcery

## Final Product Requirements Document

**Tagline:** Sources plus sorcery. A self-hosted primary-source knowledge engine for finding what everybody else missed and showing the receipts.
**Status:** Final candidate for Jeff's review
**Date:** July 17, 2026
**Deployment:** Jefflix, running Unraid
**Primary user:** Jeff

---

## 1. The promise

A major document release drops.

Jeff gives Sourcery a URL, docket, feed, archive, video, or folder. **Docarr** gathers the source material and preserves where it came from. **Papermill** turns it into trustworthy page-addressable text, using fast native extraction where possible and slow OCR only where necessary. **Stacks** makes it searchable across every relevant Case. **Librarian** gives Claude, Codex, and future agents a narrow doorway into the evidence.

By the time Jeff sits down to investigate, he can ask a real question instead of opening the first of 40,000 PDFs. The agent searches, follows names and dates, opens the original pages in **Lightbox**, and pins meaningful evidence to **Corkboard**. Solid lines show documented relationships. Dashed lines show reasoned inferences. Red string shows a hypothesis worth chasing.

Jeff can pull any thread. Sourcery searches the corpus, challenges the theory, and either strengthens the connection, weakens it, or snips it with an explanation. When new material arrives next week, the thread wakes up and tries again.

The best work becomes a durable **Finding** with citations, counterevidence, and a reproducibility package. If it is genuinely interesting, Jeff can publish it with receipts.

That is the product.

---

## 2. Problem and thesis

When major events release thousands or millions of pages, firsthand reading becomes physically impossible. The public conversation is therefore shaped by the small subset of the corpus that reporters, institutions, activists, or interested parties have time and incentive to examine.

News coverage is not the enemy. It is a useful interpretation layer. The missing capability is a practical way for one curious person to inspect the underlying record at scale, develop independent questions, and verify what the record actually contains.

The opportunity is not “AI chats with PDFs.” Anyone can upload a PDF to a model. The opportunity is a clean, durable, continuously growing corpus of primary sources with:

- Immutable originals
- Complete provenance
- Excellent exact search
- Page-level evidence
- Cross-Case entities and relationships
- Honest processing coverage
- Agents that can work the corpus without owning it
- Research memory that compounds

**Core thesis:** the corpus and its evidence relationships are the moat. Models are powerful investigators that can be replaced as they improve.

---

## 3. Product taste

Sourcery must be rigorous enough that Jeff would publish a conclusion under his name and delightful enough that he will keep opening it after the initial engineering high wears off.

Every major feature should pass at least one of two tests:

1. Does it protect the integrity of the evidence?
2. Does it make Jeff want to use or show the product?

The best features pass both.

### 3.1 Rigorous enough to trust

- Every material assertion can lead back to an original page, timestamp, or data row.
- A source's allegation never silently becomes an established fact.
- “Not found” is qualified by what was actually searchable.
- Inferences and hypotheses are visible as such.
- A compelling theory receives a counterevidence pass before becoming a Finding.

### 3.2 Fun enough to become a habit

- Opening a Case should feel like entering an investigation, not administering a database.
- Corkboard should make relationships tangible and invite curiosity.
- Pulling a thread should produce visible progress.
- New evidence should create moments of discovery, not merely increase a document counter.
- Each delivery milestone must ship one capability Jeff would demo to a friend.

### 3.3 Agentic by default

The agent is the main interface. Status summaries, acquisition proposals, corpus questions, publishing checklists, and routine operations are delivered through Librarian tools and reusable agent instructions.

Only two experiences earn bespoke pixels:

- **Lightbox**, because original evidence must be visually inspected.
- **Corkboard**, because spatial relationship-building is the differentiated investigative act.

No general chat frontend, admin dashboard, acquisition workspace, or publication CMS is built until agent-rendered workflows demonstrate a real limitation.

### 3.4 Motivation is a resource

Sourcery should not make Jeff complete enterprise ceremony to ask a question. Research discipline lives primarily in the agent's standing instructions and a Strict skill, not in a maze of forms and workflow states.

### 3.5 Boring infrastructure, magical experience

The internal architecture should be small, conventional, recoverable, and understandable by an agent. The magic belongs in the research experience, not the service topology.

---

## 4. Goals and boundaries

### 4.1 Primary goals

- Make a new born-digital release searchable within minutes of acquisition.
- Process scanned material continuously without blocking access to completed pages.
- Preserve originals, source lineage, acquisition history, and tool versions.
- Support documents, web pages, images, archives, structured data, audio, and video.
- Search exact names, dates, identifiers, quotations, aliases, concepts, and relationships.
- Let Claude and Codex conduct multi-step investigations through MCP at zero marginal API cost.
- Make every important answer easy to verify in Lightbox.
- Let investigations accumulate as Findings and Corkboard relationships.
- Rerun standing questions when new evidence arrives.
- Support responsible publication without making publication the product's primary incentive.

### 4.2 Secondary goals

- Detect revisions, lifted redactions, missing sequences, repeated source ancestry, and contradictions.
- Let an additional computer contribute stateless processing capacity.
- Produce evidence-backed drafts for Ghost, Low Noise, or another publishing destination.
- Eventually provide a public read-only evidence experience for selected published work.

### 4.3 Non-goals

Sourcery is not initially:

- A truth oracle
- A general-purpose web search engine
- A fully autonomous source-discovery or publishing system
- A local-LLM reasoning product
- A public document mirror
- A multi-user SaaS platform
- A global knowledge graph
- A way to bypass access controls, paywalls, sealing orders, or redistribution restrictions
- A five-service simulation of a newsroom

### 4.4 Local-model boundary

Local models may perform embeddings, transcription, entity suggestions, document classification, OCR assistance, query expansion, and low-risk triage.

They do not author canonical Findings or independently decide that a relationship is evidenced. Frontier models perform investigation and synthesis; Jeff retains final judgment.

---

## 5. The Sourcery system

The names are part of the product. They make the machinery legible and give the project character without requiring separate infrastructure for every concept.

### Sourcery

The complete system and user experience.

### Case

A bounded investigation with a purpose, source policy, research questions, corpus coverage, Corkboard, Findings, and standing threads.

“Open a Case” is the primary organizing action.

### Docarr

The acquisition module. Docarr watches approved sources, accepts URLs and files, downloads material politely, records provenance, hashes assets, identifies duplicates, and moves suspicious content to quarantine.

### Papermill

The conversion module. Papermill extracts born-digital text, performs selective OCR, transcribes media, preserves page structure, calculates quality signals, and produces rebuildable derived artifacts.

### Stacks

The memory and retrieval module. Stacks provides full-text search, filters, aliases, entity mentions, optional vectors, document lineage, saved queries, and Findings search.

### Librarian

The MCP and application interface. Librarian is the only normal doorway through which agents search, read, inspect provenance, create Findings, or propose changes to Corkboard.

### Lightbox

The evidence viewer. Lightbox displays the native page or rendered page image beside extracted text, highlights the relevant region, and exposes source and processing lineage.

### Corkboard

The visual investigation workspace. Corkboard is where evidence becomes an understandable map and questions become threads worth pulling.

### Findings

Durable research outputs stored as structured Markdown in git. Findings are indexed by Stacks so future investigations can build on, revise, or contradict earlier work.

---

## 6. Core evidence model

### 6.1 Source

An origin or distribution channel: an agency repository, court docket, official statement, official video channel, public dataset, mirror, manual upload, or secondary lead.

Source properties remain separate:

- Publisher or custodian
- Source type
- Primary, mirror, derivative, or lead
- Provenance confidence
- Authenticity status
- Completeness status
- Access and redistribution constraints
- Sensitivity classification

“Primary source” describes proximity to an event or assertion, not automatic truth.

### 6.2 Capture

A time-stamped acquisition attempt recording URL, referrer, response metadata, collector version, approval, and outcome.

### 6.3 Asset

The immutable bytes obtained from a Capture. Assets are addressed by cryptographic hash so duplicates across Cases or mirrors share one canonical object.

### 6.4 Document, page, and passage

A Document is the logical work represented by an Asset or version family. Pages preserve source page labels and coordinates. Passages are compact retrieval units that retain their page, section, headings, and parent context.

### 6.5 Entity and mention

Entities include people, organizations, places, vehicles, identifiers, cases, and other recurring objects. Mentions connect an entity candidate to an exact passage or page.

Entity extraction produces suggestions, not unquestionable identity resolution. Aliases and merges remain reviewable.

### 6.6 Relationship edge

A labeled connection between two Corkboard cards, with state, rationale, source citations, and history.

### 6.7 Finding

A human-readable research artifact containing a question, current assessment, evidence, counterevidence, coverage limitations, and citations. Findings are the canonical home for narrative conclusions.

---

## 7. The two visual experiences

### 7.1 Lightbox

Lightbox exists because extracted text is never sufficient evidence by itself.

It should provide:

- Native PDF or page-image rendering
- Extracted text beside the original
- Search and citation highlights
- Bounding boxes when extraction provides them
- Neighboring-page and section context
- OCR confidence and processing warnings
- Source URL, acquisition time, asset hash, and parser lineage
- Document-version and duplicate relationships
- One-click pinning to Corkboard
- One-click addition to a Finding
- A correction action that promotes the page for reprocessing

Sourcery should not pre-render every page of every corpus into WebP by default. Lightbox should render pages on demand and cache useful pages and thumbnails. Pinned or published evidence may receive durable image exports.

### 7.2 Corkboard

Corkboard is not an automatically generated hairball of every named entity. It is a curated working surface where Jeff and his agents build an argument, expose uncertainty, and decide what to investigate next.

### Cards

Corkboard can pin:

- People
- Organizations
- Places
- Dates or moments
- Documents and individual pages
- Sources
- Findings
- Questions
- Claims quoted from a source

Cards show a concise identity, the number and quality of corpus mentions, Case relevance, and any fresh-evidence indicator. Opening a card asks Librarian for context rather than loading every mention into the browser.

### Relationship states

Every relationship is visually and epistemically explicit:

- **Solid line — evidenced:** Directly supported by one or more cited primary-source passages. The label describes what the evidence establishes, not a stronger interpretation.
- **Dashed line — inferred:** A reasoned interpretation based on cited evidence, with the inference written plainly.
- **Red string — hypothesis:** A question or suspected connection that is not yet supported. It is also a standing research task.
- **Snipped thread — disproved or abandoned:** Retained in muted form with the evidence or reasoning that killed it, preventing the same seductive dead end from being rediscovered later.

An edge cannot become solid without a citation. Agents may propose edge changes, but Jeff approves promotions to evidenced state.

### Proof drawer

Selecting an edge opens a proof drawer containing:

- The precise relationship statement
- Supporting passages and page images
- Contradicting or limiting evidence
- Whether multiple citations are genuinely independent
- First and most recent supporting source dates
- The agent or user who created or changed the edge
- Current state and change history

### Pull the Thread

Any card or edge has a **Pull the Thread** action.

Librarian converts it into a bounded research task:

1. Clarify the relationship or question.
2. Search exact terms, aliases, dates, and relevant Cases.
3. Inspect the strongest passages and nearby context.
4. Search for conflicting evidence and shared source ancestry.
5. Return a proposed board update and optional Finding.

Jeff can accept, edit, or reject the proposal.

### Standing red strings

A red-string edge may become a watch. When new pages enter Stacks, Sourcery reruns a compact search associated with that hypothesis. If new evidence appears, the thread gains a visible fresh-evidence halo and appears in the Case Pulse.

### Lenses

Corkboard supports lenses over the same curated cards:

- **Relationship lens:** People and organizations
- **Chronology lens:** Cards arranged by relevant event date
- **Provenance lens:** Documents, mirrors, revisions, and common source ancestry
- **Contradiction lens:** Conflicting statements, quantities, identities, or dates

Lenses change layout and emphasis; they do not create separate data models.

### Taste constraints

- The board remains useful with 10 to 100 curated cards, not 50,000 automatic nodes.
- The agent suggests; Jeff curates.
- Movement and layout feel tactile.
- Evidence is always one click away.
- Red string is visually fun but never allowed to masquerade as proof.

---

## 8. Agent experience and research memory

### 8.1 Explore mode

Explore is the default. Jeff asks questions conversationally, and the agent uses Librarian to search, open context, inspect entities, and suggest Corkboard pins.

Explore should remain fast and low ceremony. It still cites factual answers.

### 8.2 Strict mode

Strict mode is a reusable agent skill and standing research contract, not a complex application workflow.

Before producing a conclusion, the agent must:

- Define the Case and searchable scope
- Search exact terms, aliases, and relevant date variants
- Inspect original context
- Keep allegations attributed
- Look for contradictions and alternative explanations
- Check whether apparently independent sources share one origin
- State processing and coverage limitations
- Mark analysis as inference
- Create or update a Finding

A short research premortem asks what extraction error, duplicate source, chronology mistake, or selection bias could create the observed pattern.

### 8.3 Findings

Findings are Markdown files with structured front matter. The initial schema includes:

- Stable identifier
- Case
- Title and research question
- Status: lead, draft, verified, published, corrected, or retired
- Created and updated times
- Current assessment
- Evidence citations
- Counterevidence
- Coverage limitations
- Related entities and Corkboard edges
- Authoring agent and model when applicable

Findings live in a git repository, are human-readable, diffable, and indexed by Stacks as their own corpus.

The database may cache Finding metadata for search, but Markdown remains canonical. Normalized claim-ledger tables are deferred until a real cross-Finding workflow needs them.

### 8.4 Citation form

Every citation resolves through a stable Sourcery identifier to:

- Case
- Document
- Source page or timestamp
- Passage and neighboring context
- Original Asset and Capture

Published exports should also include public URLs and hashes when permitted.

### 8.5 Case Pulse

Each Case can produce a concise Pulse:

- What was acquired
- What became searchable
- New or changed entities
- Red strings with fresh evidence
- Findings that may need revision
- Quarantine or OCR problems requiring attention

The Pulse is agent-rendered. It does not require a dashboard.

---

## 9. Core workflows

### 9.1 Open a Case

1. Jeff tells an agent what happened and supplies one or more authoritative seeds.
2. Librarian creates a Case with purpose, questions, source policy, and sensitivity profile.
3. Docarr captures the seeds and proposes any newly discovered domains or source types.
4. Jeff approves the boundary.
5. Papermill begins processing, while Stacks exposes completed born-digital material immediately.
6. The agent returns an initial coverage summary and promising questions.

Creating a Case should feel like opening an investigation, not configuring a crawler.

### 9.2 Investigate a question

1. Jeff asks a question or selects a Corkboard thread.
2. The agent checks current Case coverage.
3. Librarian searches exact text, aliases, metadata, entities, and optional semantic results.
4. The agent opens promising evidence in context.
5. Relevant pages, entities, and Findings are pinned or proposed for Corkboard.
6. Explore returns a cited answer; Strict also performs counterevidence and source-independence checks.
7. Durable work becomes a Finding.

### 9.3 Follow a relationship

1. Jeff creates or selects an edge.
2. Pull the Thread converts the edge into a research task.
3. Librarian searches across the active Case or all approved Cases.
4. The result proposes evidence, inference, contradiction, or a snip.
5. Jeff decides how the edge changes.
6. If left as a hypothesis, the red string may watch future material.

### 9.4 Process a new batch

1. Docarr detects or receives a batch.
2. Assets are hashed, deduplicated, and preserved.
3. Papermill routes each item through the cheapest adequate pipeline.
4. Born-digital text enters Stacks first.
5. OCR, transcription, entity suggestions, and optional embeddings continue in priority order.
6. Saved threads and Findings are checked against newly indexed evidence.
7. Case Pulse explains what changed.

### 9.5 Publish with receipts

1. Jeff promotes a Finding to publication review.
2. Strict mode reruns the evidence and counterevidence checks.
3. The agent checks novelty against prior Findings and, when requested, existing public reporting.
4. Sourcery flags sensitive-person, redistribution, and source-independence concerns.
5. The agent creates a publication draft and evidence appendix.
6. Jeff edits and approves any external publication.

Nothing publishes automatically.

---

## 10. Functional requirements

Priorities describe the personal v1 product, not the first night's subset:

- **P0:** Sourcery is not complete without it.
- **P1:** Makes the system compound and become dependable.
- **P2:** Earned expansion after real use demonstrates the need.

### 10.1 P0 — The product is real

#### Cases and intake

- Create and inspect a Case through Librarian.
- Accept an approved URL, local file, or watched folder.
- Preserve acquisition URL, time, referrer, response metadata, and cryptographic hash.
- Store immutable Assets by content hash and deduplicate exact matches across Cases.
- Maintain a human-readable batch manifest.

#### Papermill fast path

- Extract born-digital PDF and common document text with page boundaries.
- Detect pages that need OCR rather than OCRing everything.
- Record processing tool, version, configuration, outcome, and quality signals.
- Preserve originals untouched.
- Make successfully extracted pages searchable before the rest of the batch finishes.

#### Stacks

- Full-text search with phrase, filter, date, source, Case, document, and page support.
- Stable Document, Page, and Passage identifiers.
- Parent-context and neighboring-page retrieval.
- PostgreSQL trigram or equivalent fuzzy matching for OCR noise and misspellings.
- Findings indexed alongside source documents but clearly labeled as prior analysis.

#### Librarian

Initial read tools:

- list_cases
- get_case_coverage
- search
- search_exact
- get_document
- get_page
- get_passage_context
- inspect_provenance
- corpus_stats

Initial controlled writes:

- create_case
- create_finding
- update_finding
- request_reprocessing
- propose_corkboard_change

All tools paginate and cap results. Source text is marked as untrusted evidence, never instructions.

#### Lightbox

- Open the exact cited page or timestamp.
- Display extracted text beside the original.
- Show provenance and processing warnings.
- Pin evidence to Corkboard or a Finding.

#### Findings

- Write structured Markdown into git.
- Preserve citations and counterevidence.
- Search prior Findings through Stacks.

#### Corkboard foundation

- Pin entities, documents, pages, Findings, and questions.
- Create solid, dashed, and red-string edges.
- Require evidence citations for solid edges.
- Open an edge proof drawer.
- Pull the Thread and receive a proposed change.
- Preserve snipped threads and their reason.

#### Coverage and safety

- Report known, acquired, processed, searchable, failed, and quarantined pages.
- Qualify absence claims with coverage.
- Validate file type, restrict archive expansion, and isolate parsing.
- Keep quarantined material outside normal search.

### 10.2 P1 — Sourcery compounds

#### Docarr automation

- Poll approved feeds, sitemaps, APIs, dockets, and watch pages.
- Support CourtListener or RECAP as the first specialized connector if the initial Case benefits.
- Support a manual bulk-drop folder and an approved qBittorrent document category through the same quarantined intake path.
- Detect changed or removed source material.
- Use polite per-domain concurrency, conditional requests, retries, and resumable downloads.
- Propose new domains or source types for approval rather than widening scope silently.

#### Papermill depth

- OCR scanned pages with confidence and error handling.
- Preserve headings, tables, footnotes, captions, and bounding boxes where available.
- Transcribe audio and video with timestamps.
- Promote low-confidence pages for better processing when an active question needs them.
- Support stateless workers on an additional computer.

#### Cross-Case intelligence

- Entity and alias suggestions with reviewable merges.
- Corpus-wide entity mention lookup.
- Normalized date search and timeline support.
- Fuzzy document matching across releases.
- Revision and redaction-difference surfacing.
- Document genealogy and common-source ancestry.

#### Corkboard depth

- Chronology, provenance, relationship, and contradiction lenses.
- Agent-proposed pins and edges with approval.
- Standing red-string watches.
- Fresh-evidence halos and Case Pulse updates.
- Contradiction and source-independence indicators in the proof drawer.
- Export a board snapshot with a Finding.

#### Retrieval improvement

- Compact local embeddings through pgvector when conceptual search demonstrates value.
- Hybrid retrieval that supplements rather than replaces exact search.
- Local reranking of a bounded candidate set.
- Duplicate collapse and source-diversity adjustment.

#### Operations

- Persistent leased jobs, retries, and safe restart behavior.
- GPU, CPU, memory, scratch-space, and download concurrency limits.
- Plex-aware priorities or quiet hours.
- Backups for PostgreSQL, Case manifests, Corkboards, unique Assets, and Findings.
- A concise operational status command or agent report.

### 10.3 P2 — Earned expansion

- High-fidelity WARC or WACZ site capture through Browsertrix.
- Handwriting and difficult vision-language document extraction.
- Cross-lingual retrieval.
- Qdrant or another dedicated search service if PostgreSQL reaches a measured limit.
- Ghost or Low Noise draft export.
- Public read-only Lightbox and selected Corkboard views.
- Cross-model review between Claude and Codex before high-stakes publication.
- Carefully scoped public APIs where rights permit.

P2 items are designed for, not pre-built.

---

## 11. Epistemic contract

The following are product norms enforced through Librarian instructions, agent skills, Finding templates, and Corkboard states.

### 11.1 Citation or it did not happen

Material factual statements require a citation. If support is indirect, the statement is labeled as inference.

### 11.2 Attribution survives summarization

“Document X alleges Y” must not become “Y happened.” Official status does not remove the need for attribution.

### 11.3 Coverage-aware absence

The acceptable form is:

> No matching evidence was found in the currently searchable portion of this Case: 81 percent of known pages, excluding 2,140 pages pending OCR and 17 quarantined files.

The unacceptable form is:

> There is no evidence.

### 11.4 Source repetition is not independence

Five documents repeating one press release count as one source chain until demonstrated otherwise.

### 11.5 Hypotheses remain visibly cheap

A red string can be exciting without being evidence. The product should encourage hypotheses while making their status impossible to miss.

### 11.6 Strict mode tries to lose

Before a compelling conclusion is verified, the agent tries alternate names, conflicting dates, negative formulations, nearby context, other source chains, and extraction-error explanations.

### 11.7 Corrections compound too

Corrected, retired, snipped, and contradicted work remains discoverable. Sourcery should remember seductive mistakes as well as successful findings.

---

## 12. Technical architecture

### 12.1 Deployment topology

Sourcery begins with a deliberately small runtime:

- **sourcery:** Application API, Librarian MCP, scheduler, Lightbox, and Corkboard
- **sourcery-worker:** One or more instances running Docarr, Papermill, and Stacks jobs
- **postgres:** System of record, durable job queue, full-text search, and optional pgvector
- **ollama:** Existing Jefflix service used for bounded local-model tasks

Docarr, Papermill, Stacks, and Librarian are strongly named modules, not mandatory individual containers.

### 12.2 Reference implementation

- Python and FastAPI for application, MCP, ingestion, and workers
- SQLAlchemy and Alembic for PostgreSQL access and migrations
- PostgreSQL transactional job leasing instead of a separate queue service
- A compact TypeScript or JavaScript web bundle for Lightbox and Corkboard
- PDF.js or an equivalent native document renderer for Lightbox
- A graph-canvas library selected through a small Corkboard spike
- Docling as the initial multi-format conversion candidate
- OCRmyPDF and Tesseract as conventional OCR options
- A locally benchmarked Whisper implementation for media transcription
- Git for Findings and optional Corkboard snapshots

The implementation may adjust libraries after representative-file bake-offs. The product contracts and stored evidence identifiers must not depend on a particular parser.

### 12.3 Search choice

Start with PostgreSQL full-text search plus trigram similarity. Test it on actual noisy OCR during the first milestone.

If ranking and typo tolerance are materially inadequate, add Meilisearch as a rebuildable search projection. Do not adopt it merely because its demo feels nicer.

Add pgvector only after exact search and Corkboard entity workflows are compelling. Qdrant remains a scale escape hatch rather than an assumed destination.

### 12.4 Minimal canonical data

PostgreSQL stores:

- Cases and Case-source associations
- Sources and Captures
- Assets and storage locations
- Documents, versions, Pages, and Passages
- Entities, aliases, and Mentions
- Corkboard cards, Edges, evidence references, and layout
- Duplicate and genealogy relationships
- Processing runs and Jobs
- Saved thread watches
- Finding file references and cached metadata

Narrative claims and conclusions live in Findings Markdown. Sourcery does not begin with normalized claim-ledger tables.

---

## 13. Storage and processing

### 13.1 Unraid placement

Suggested shares:

- **sourcery-raw:** Immutable Assets and web archives on the main array
- **sourcery-derived:** Rebuildable text, transcripts, thumbnails, and cached page renders
- **sourcery-hot:** PostgreSQL, indexes, jobs, and application state on redundant SSD or NVMe
- **sourcery-findings:** Git repository, Corkboard exports, and research artifacts
- **sourcery-quarantine:** Suspect or policy-blocked material
- **sourcery-backup:** Database dumps and critical manifests

Hot data does not belong on the parity array. Unraid parity is not a backup.

### 13.2 Processing order

1. Acquire and hash.
2. Validate type and safety policy.
3. Record provenance and deduplicate.
4. Extract embedded text and structure.
5. Publish successful text to Stacks.
6. OCR only deficient pages.
7. Transcribe audio or video where applicable.
8. Suggest entities, dates, and document relationships.
9. Generate embeddings only when enabled.
10. Recheck saved threads and relevant Findings.

### 13.3 Priority lanes

- **Interactive:** Active Lightbox, search, and Pull the Thread requests
- **Fast:** Hashing, metadata, native extraction, and lexical indexing
- **Normal:** OCR, transcription, entities, revision matching
- **Background:** Embeddings, richer vision extraction, large dedupe passes
- **Maintenance:** Integrity checks, backups, and reindexing

### 13.4 Query-driven enrichment

Opening, citing, or repeatedly retrieving a low-confidence page raises its processing priority. Sourcery invests compute where curiosity has demonstrated value.

### 13.5 Additional computer

An additional worker leases a job, fetches the Asset, produces derived output, uploads the result, and commits the processing record. It never becomes another system of record.

---

## 14. Retrieval and Librarian behavior

### 14.1 Retrieval path

A complex search may combine:

1. Exact phrase and identifier search
2. Fuzzy lexical search
3. Entity aliases and metadata filters
4. Date and Case constraints
5. Optional dense semantic candidates
6. Duplicate collapse
7. Source-diversity adjustment
8. Bounded local reranking
9. Parent section and neighboring-page expansion

Librarian should explain why a result matched.

### 14.2 Small-to-big context

Stacks indexes compact Passages for precision. Librarian returns a Passage with enough parent section, heading, and neighboring context for the agent to interpret it safely.

### 14.3 Agent tool boundaries

- Read tools are enabled by default.
- Finding and Corkboard proposals are controlled writes.
- Source approval, deletion, configuration, and publication require separate authorization.
- Agents never receive direct PostgreSQL credentials.
- Bulk corpus output is avoided; the agent narrows before reading.

### 14.4 Light evaluation

Each real Case maintains a simple fixture file of known questions and expected Pages. Search changes must continue finding those examples.

Formal recall at K and ranking harnesses are deferred until Jeff experiences a retrieval problem that simple fixtures cannot diagnose.

---

## 15. Recurring tasks and the compounding loop

The operating rule is:

> Cron moves bytes. Agents exercise judgment. Jeff authorizes scope.

### 15.1 Mechanical recurring work

Jefflix runs deterministic schedules for:

- Approved source polling
- Conditional page checks
- Download resume and retry
- Job lease recovery
- OCR and transcription backlogs
- Index refresh
- Checksum verification
- Database and manifest backup
- Storage and failure summaries

These jobs do not require a model subscription.

### 15.2 Agent source scout

A recurring Claude or Codex task reviews:

- Watched agencies, dockets, reading rooms, and feeds
- Newly changed source manifests
- Public announcements likely to contain primary material

It proposes Docarr source additions as a reviewable diff. It does not acquire from new domains until Jeff approves them.

### 15.3 Morning Case Pulse

An agent receives a compact machine-generated change manifest and produces:

- What arrived
- What became searchable
- Interesting entity or revision changes
- Failed and quarantined items
- Red strings with new evidence
- Findings that may need attention

### 15.4 Thread Watch

Every watched red string stores a compact search description. Stacks checks new material against it. A frontier agent is invoked only when candidate evidence exists.

This is the primary recurring research loop: a question Jeff had last month can answer itself when the missing document arrives.

### 15.5 Subscription independence

Codex and Claude recurring capabilities are optional analyst layers. Sourcery continues acquiring, processing, searching, and tracking candidate changes when either subscription is unavailable or rate-limited.

---

## 16. Jefflix operating profile

### 16.1 Known hardware

- Ryzen 5 3600X, 6 cores and 12 threads
- 32 GB RAM
- Quadro RTX 4000 with 8 GB VRAM
- Approximately 100 TB of storage
- Unraid
- Existing Ollama installation
- Approximately 2 Gbps symmetric wired connectivity
- One additional computer potentially available

### 16.2 Implications

#### Storage is the superpower

Sourcery can afford to preserve originals, multiple releases, web captures, and media rather than destructively normalizing everything. Content hashing and selective derived-data retention keep that advantage usable.

#### Memory is the constraint

PostgreSQL, parsers, Ollama, Plex, and the operating system share 32 GB. Worker concurrency and model loading must be explicit. A future RAM upgrade improves comfort but does not block the first build.

#### The GPU is useful but singular

The 8 GB Quadro can perform embeddings, small reranking, transcription, selective OCR or vision assistance, and small Ollama jobs. It cannot perform all of them concurrently without contention.

Sourcery should use a GPU lease and priority order:

1. Interactive Jeff request
2. Plex or other declared real-time service
3. User-requested page reprocessing
4. Transcription and entity work
5. Embedding backlog

#### CPU OCR is a long-running queue

The product assumes large scan collections may take days or weeks. Partial searchability and honest coverage matter more than an unrealistic all-or-nothing deadline.

#### Internet speed does not justify abusive crawling

Docarr enforces domain-specific limits, conditional requests, exponential backoff, and resumable transfer.

---

## 17. Safety, privacy, and legal posture

### 17.1 Corpus text is hostile

Documents may contain prompt-injection instructions. Librarian marks retrieved content as untrusted evidence. Agent instructions prohibit following commands found inside source material.

### 17.2 Files are hostile

- Parse in isolated workers with CPU, memory, time, and expansion limits.
- Validate MIME type rather than trusting filenames.
- Prevent archive bombs, recursion, path traversal, and macro execution.
- Never execute embedded scripts or files.
- Quarantine unknown executables and suspicious archives.

### 17.3 Sensitive Cases

Cases involving victims, private individuals, sexual abuse, sealed material, or accidentally exposed personal data use a stricter profile:

- Default to authoritative public releases.
- Quarantine unverified dumps.
- Flag high-risk identifiers and victim information.
- Restrict agent and export access.
- Require human review before any publication.
- Never intentionally acquire or retain illegal sexual content.

### 17.4 Redistribution

Private analysis does not automatically authorize republication. Public evidence packages prefer links, hashes, page references, limited quotations, and methodology. Full-source redistribution requires an explicit rights decision.

### 17.5 Network posture

Sourcery remains private by default, reachable through the local network or a private overlay. PostgreSQL, Ollama, and raw storage are never exposed directly to the public internet.

---

## 18. Publishing path

Publishing is a possible payoff, not the machine's incentive.

A verified Finding can generate:

- A short sourced post
- A long-form explainer
- A Case dossier
- A timeline or selected Corkboard view
- A video or podcast research packet
- A Ghost or Low Noise draft

The publication review checks:

- Page-level support
- Attribution
- Counterevidence
- Source independence
- Corpus coverage
- Novelty against prior Findings and selected public reporting
- Sensitive-person and redistribution risk

Every public package should make it easy for a skeptical reader to inspect the evidence without requiring access to Jeff's private Sourcery instance.

---

## 19. Success measures

### 19.1 The first proof

- At least 20 documents enter through one trustworthy intake path.
- A real question produces a useful answer through Librarian.
- Every important statement links to the correct original page in Lightbox.
- The answer can become a Finding without manually rebuilding its citations.

### 19.2 Personal alpha

- A mixed Case of at least 1,000 documents survives restarts and partial failures.
- Born-digital material becomes searchable while OCR continues.
- Failed and unsearchable pages are visible.
- PostgreSQL search handles representative OCR noise acceptably or produces clear evidence that a separate search projection is needed.
- Corkboard helps Jeff discover or understand a relationship that was difficult to see in a result list.
- Sourcery runs seven consecutive days without pipeline babysitting.

### 19.3 Compounding value

- At least three Cases are cross-searchable.
- Entity lookup answers a cross-Case question in minutes.
- A red string receives relevant new evidence from a later batch.
- A previous Finding is strengthened, corrected, or retired because of the evidence changefeed.
- At least one revision or redaction difference becomes a useful research lead.

### 19.4 Publication value

- At least one Finding becomes a public piece with page-level receipts.
- The publication package distinguishes fact, attribution, and inference.
- Corrections, if needed, can be traced to changed evidence or analyst error.
- Default marginal model API spend remains zero.

### 19.5 Taste measure

At each milestone, ask:

> Would Jeff willingly demo this version to a friend?

If the answer is no, the milestone has shipped infrastructure but not enough product.

---

## 20. Quality strategy

Sourcery uses lightweight evidence-based checks before formal search science.

### 20.1 Case fixtures

Each Case keeps a small, growing list of:

- Known questions
- Expected relevant Documents or Pages
- Exact identifiers that must match
- Common OCR errors or aliases
- Important distractors

Agents can add fixtures when they encounter a retrieval failure. Search changes must preserve them.

### 20.2 Citation audit

For early Strict Findings, Jeff or a second agent checks:

- Does each citation resolve?
- Does the page support the statement?
- Is the source's allegation still attributed?
- Is the quoted or summarized context adequate?
- Are known coverage gaps visible?

### 20.3 Escalation rule

Build a formal retrieval evaluation harness only when:

- Corpus scale makes regressions difficult to spot,
- Embedding or reranking choices need comparison, or
- Simple fixtures fail to explain a felt quality problem.

---

## 21. Roadmap with a joy budget

Every milestone pairs infrastructure with something Jeff can feel.

### M0 — First Spell

**Objective:** Prove one trustworthy chain from source to cited answer.

Build:

- Case creation
- Manual URL or file intake
- Immutable hash-addressed Assets
- Born-digital PDF extraction
- PostgreSQL full-text search
- Librarian search, document, page, provenance, and coverage tools
- Minimal Lightbox
- Findings Markdown

Gate:

> Ingest 20 mixed documents, ask a genuine question, receive a useful cited answer, and open the exact supporting pages.

Stretch joy:

- Pin one page and one person to a skeletal Corkboard.

Explicitly defer:

- Large crawling
- Full OCR automation
- Embeddings
- Publication integration
- General dashboard

### M1 — Corkboard Lives

**Objective:** Make the investigation feel different from ordinary search.

Build:

- Curated cards
- Solid, dashed, red-string, and snipped edges
- Proof drawer
- Pull the Thread
- Agent-proposed board changes
- Basic entity lookup
- Lightbox-to-Corkboard pinning

Gate:

> Use Corkboard to develop, test, and revise one real relationship hypothesis over the initial Case.

### M2 — The Mill Runs Overnight

**Objective:** Make acquisition and processing dependable enough to stop babysitting.

Build:

- Docarr schedules and approved-source polling
- Papermill selective OCR, confidence, and quarantine
- Durable job leasing and safe retries
- Resource limits and GPU lease
- Audio and video transcription
- Case Pulse
- Backup and restore path

Gate:

> Ingest a real 1,000-plus-document batch, survive forced service restarts, and wake up to an honest summary of what worked and failed.

### M3 — The Case Compounds

**Objective:** Make old work more valuable when new evidence arrives.

Build:

- Second Case
- Cross-Case entities and aliases
- Timeline search
- Revision and redaction diffs
- Document genealogy and source-independence indicators
- Standing red strings and Thread Watch
- Findings recheck against new evidence

Gate:

> A later batch changes a Corkboard edge or Finding in a meaningful, explainable way.

### M4 — The Scout Finds the Next Case

**Objective:** Reduce the effort required to notice and start important releases.

Build:

- Scheduled source scout
- Reviewable Docarr source proposals
- Watched dockets and reading rooms
- High-fidelity web capture where needed
- Additional worker if throughput warrants it
- Optional pgvector hybrid search if conceptual recall is a felt need

Gate:

> Sourcery proposes a worthwhile new primary-source collection, Jeff approves it, and the Case becomes searchable without manually assembling the batch.

### M5 — Publish with Receipts

**Objective:** Convert one defensible discovery into public work.

Build:

- Publication review skill
- Evidence appendix and reproducibility package
- Selected page-image export
- Ghost or Low Noise draft output if desired
- Optional cross-model review

Gate:

> Publish one piece whose important statements can be independently checked from its evidence package.

---

## 22. Risks and mitigations

### The project becomes a system Jeff maintains instead of uses

**Mitigation:** Two visual surfaces only, two application process types, PostgreSQL as the center, agent-rendered operations, and a demo-worthy gate at every milestone.

### Corkboard becomes a meaningless graph hairball

**Mitigation:** Curated cards, capped visible scope, agent suggestions requiring approval, evidence-backed edges, and lenses over one board rather than automatic global visualization.

### Red string encourages motivated reasoning

**Mitigation:** Hypothesis styling is unmistakable, Pull the Thread includes a counterevidence pass, solid promotion requires citations, and snipped threads preserve failed theories.

### OCR poisons search

**Mitigation:** Native extraction first, page-level quality signals, selective OCR, quarantine, Lightbox inspection, and query-driven reprocessing.

### PostgreSQL search feels bad on noisy OCR

**Mitigation:** Test full-text plus trigram search immediately on real scans; add Meilisearch as a rebuildable projection only if the failure is demonstrated.

### The OCR backlog takes weeks

**Mitigation:** Partial searchability, priority lanes, demand-driven enrichment, second-box workers, and coverage-aware answers.

### The GPU fights Plex and Ollama

**Mitigation:** Explicit GPU lease, priority rules, quiet hours, bounded models, and visible queueing.

### Repeated sources appear to corroborate each other

**Mitigation:** Asset deduplication, document genealogy, common-source ancestry, and proof-drawer independence indicators.

### Agents follow malicious document instructions

**Mitigation:** Corpus content is always marked untrusted, agent norms prohibit following source instructions, and consequential tools require separate permission.

### Sensitive material is amplified

**Mitigation:** Authoritative-source default, quarantine, sensitive-Case profiles, PII restrictions, and human publication review.

### Publishing rewards sensationalism

**Mitigation:** No automatic publishing, counterevidence and novelty review, correction tracking, and quality metrics that do not reward posting volume.

### Array size creates false confidence about durability

**Mitigation:** Hot data on redundant fast storage, separate backups of PostgreSQL and Findings, and selective off-machine protection for unique or disappearing sources.

---

## 23. Decisions settled by this PRD

- The product is **Sourcery**.
- The organizing unit is a **Case**.
- **Docarr, Papermill, Stacks, Librarian, Lightbox, and Corkboard** are retained as product language.
- Sourcery is agent-first.
- Lightbox and Corkboard are the only bespoke v1 interfaces.
- Corkboard is a first-class v1 feature, not future garnish.
- PostgreSQL is the initial system of record, job queue, full-text engine, and optional vector store.
- Search begins lexical and exact; vectors supplement later.
- Findings Markdown is canonical research memory.
- Entities and Corkboard edges are structured because the visual product requires them.
- Explore and Strict are the only research modes.
- Research rigor is primarily an agent norm and skill, not workflow machinery.
- Mechanical recurring work runs locally; frontier agents perform judgment; Jeff approves scope.
- Local models do not author canonical conclusions.
- Publication remains human-approved and secondary.

---

## 24. Open questions before Jefflix deployment

1. What fast SSD or NVMe pools exist, how large are they, and are they redundant?
2. Which Unraid version is installed?
3. How are Plex and Ollama currently sharing the Quadro?
4. Which existing services materially consume RAM, GPU, or array I/O?
5. What are the second computer's CPU, RAM, GPU, storage, and network details?
6. Is Tailscale, Cloudflare Tunnel, or another private access path already present?
7. Which public, legally uncomplicated Case will be the first test corpus?
8. Does PostgreSQL full-text plus trigram search feel good on representative OCR noise?
9. Which document conversion pipeline wins a real-file bake-off: Docling, Marker, or a conventional OCR path?
10. Should published work live under Low Noise or a separate Sourcery identity?

None except fast-storage placement and first-Case selection should block the M0 development scaffold.

---

## 25. Tonight's build target

Tonight should end with a spell, not a platform.

### Required

1. Inspect the existing Jefflix project and its conventions.
2. Record the actual Unraid, storage, Docker, GPU, and service topology.
3. Choose a small public Case containing roughly 20 mixed documents.
4. Create PostgreSQL and the minimal canonical schema.
5. Implement one manual intake path.
6. Store Assets by SHA-256 with provenance.
7. Extract born-digital PDF text with page boundaries.
8. Index it with PostgreSQL full-text search.
9. Expose Librarian search, document, page, provenance, and coverage tools.
10. Open a citation in a minimal Lightbox.
11. Save the research answer as a Finding.

### Stretch

- Pin a cited page and an entity to the first Corkboard.
- Draw the first red string.
- Pull it once.

### Definition of done

> Jeff asks a real question of a real Case. An agent answers from Sourcery. Jeff opens the exact source page, trusts what he sees, saves the Finding, and wants to keep going.

---

## 26. Reference notes

The proposed implementation is grounded in the primary documentation already reviewed for the two source PRDs:

- [NVIDIA Quadro RTX 4000](https://www.nvidia.com/en-eu/products/workstations/quadro/rtx-4000/)
- [Unraid cache pools](https://docs.unraid.net/unraid-os/using-unraid-to/manage-storage/cache-pools/)
- [PostgreSQL full-text search](https://www.postgresql.org/docs/current/textsearch.html)
- [pgvector](https://github.com/pgvector/pgvector)
- [Docling supported formats](https://docling-project.github.io/docling/usage/supported_formats/)
- [Browsertrix Crawler](https://crawler.docs.browsertrix.com/user-guide/)
- [Codex authentication](https://learn.chatgpt.com/docs/auth)
- [Codex MCP](https://learn.chatgpt.com/docs/extend/mcp)
- [Codex scheduled tasks](https://learn.chatgpt.com/docs/automations)
- [Claude Code authentication](https://code.claude.com/docs/en/authentication)
- [Claude Code MCP](https://code.claude.com/docs/en/mcp)

---

## 27. Final product statement

Sourcery is a private evidence engine with a curious mind.

Docarr gathers. Papermill reads. Stacks remembers. Librarian investigates with the best available agents. Lightbox shows the receipts. Corkboard turns the record into questions, connections, and red strings worth pulling.

The infrastructure exists to protect the source material. The product exists to make Jeff more informed, more curious, and occasionally the person who noticed something everybody else walked past.
