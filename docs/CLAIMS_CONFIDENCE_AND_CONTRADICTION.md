# Claims, Confidence, and Contradiction

**Status:** Canonical — Foundation F0

## Purpose

This document defines how Sourcery represents what sources say, what investigators observe, what Sourcery or the investigator concludes, why a conclusion is or is not supportable, and how that assessment changes.

The model is rigorous enough to protect investigative integrity without requiring the user to complete a form for every thought.

The governing rules are:

> Attribution survives synthesis.

> Evidence bears on a Claim; it is not a generic truth label attached to material.

> Confidence is a reasoned assessment, not one universal number.

> Contradiction, limitation, uncertainty, and correction remain visible.

## Claims and revisions

A **Claim** is a durable proposition Sourcery needs to attribute, test, compare, cite, reuse, resolve, or synthesize.

Claims have stable identities and immutable revisions. A revision records:

- the exact proposition;
- Claim kind;
- subject, predicate, object, or other structured shape when useful;
- qualifiers and material wording limits;
- attribution;
- event, valid, publication, or other relevant time;
- jurisdiction, capacity, geography, population, or other scope;
- authoring user, agent, tool, or deterministic process;
- origin Thread and other associated Threads;
- authority and epistemic state;
- supersession or correction relationship; and
- enough provenance to reproduce how the revision was formed.

Ordinary wording edits may remain draft history. Once a Claim is cited, accepted, used by a Resolution or Finding, or otherwise consequential, a changed proposition creates a new revision rather than silently altering the old one.

## Minimum Claim kinds

### Observation

An **Observation** is a low-interpretation record of what was encountered, extracted, measured, or visibly present.

Examples:

- “The PDF page contains the name ‘John A. Smith.’”
- “The filing reports a value of $500 million in the revenue row.”
- “The API returned no records for the supplied parameters.”
- “The photograph shows a tail number that OCR read as N123AB.”

An Observation should identify its exact Anchor or Tool Invocation and any extraction uncertainty. It does not automatically establish identity, causation, truth, or significance.

### Source Assertion

A **Source Assertion** records that a source, person, organization, record, or tool asserts a proposition.

Examples:

- “The NTSB report states that the sensor input was erroneous.”
- “The witness alleged that the meeting occurred.”
- “Boeing stated that the software update addressed the identified condition.”
- “The search service classified these two records as likely duplicates.”

The asserted proposition remains attributed. Accurate transcription of an assertion does not mean Sourcery accepts the assertion as true.

Source Assertions are normally anchored to the exact place where the assertion appears. When an assertion is only known through another source, the dependency and intermediate attribution remain visible.

### Analytic Claim

An **Analytic Claim** is an assessment made by Sourcery or the investigator from Observations, Source Assertions, other Claims, assumptions, and coverage.

Examples:

- “The available records support that the companies were under common control during this period.”
- “The chronology is inconsistent with the proposed explanation.”
- “The corpus does not establish that the two people with the same surname are the same person.”
- “The repeated articles appear to derive from one press release and should not count as independent corroboration.”

Analytic Claims make their inferential step explicit. They do not masquerade as quotations or source facts.

### Hypothesis

A **Hypothesis** is an Analytic Claim explicitly under test.

Hypothesis is therefore a posture, not a separate truth-bearing object. It should be cheap to create and easy to revise, connect, split, reject, or abandon.

A hypothesis may be:

- unassessed;
- under test;
- supported;
- contested;
- not supported; or
- indeterminate.

These assessments always retain reasons, evidence, and coverage. “Not supported” means the searched material did not earn the Claim; it does not necessarily prove the opposite.

## Attribution

Attribution identifies whose assertion or judgment is being represented.

The minimum distinction is:

- **source-attributed** — a named source or speaker asserts the proposition;
- **investigator-authored** — the user makes or accepts the analytic assessment;
- **Sourcery-authored** — an agent or deterministic process proposes or produces the assessment;
- **tool-produced** — an external or internal tool returned the value, classification, or candidate; and
- **unknown or disputed attribution** — the origin cannot responsibly be resolved.

Attribution is not a quality score. An official source may be authoritative yet mistaken, self-interested, incomplete, or speaking outside its competence. An anonymous source may be difficult to evaluate but still material. Sourcery preserves the distinction rather than flattening both into generic “facts.”

Summarization must not drop attribution. “The complaint alleges X” cannot become “X happened.” “The model extracted X” cannot become “the source states X” until the extraction is verified against the source.

## Evidence Relationships

An **Evidence Relationship** connects an exact Anchor or prior Claim revision to a target Claim revision and explains how it bears on that target.

### Supporting

**Supporting** material increases the case for the target Claim.

Support may be direct or inferential, strong or weak, independent or dependent. The role alone does not answer those questions.

### Contradicting

**Contradicting** material conflicts with the target Claim or provides evidence against it.

Contradiction may concern:

- factual content;
- entity identity;
- quantity;
- chronology;
- jurisdiction;
- capacity or role;
- causal interpretation;
- source authenticity;
- extraction correctness; or
- the permissible breadth of the Claim.

A contradiction does not automatically “win.” Sourcery preserves both sides and evaluates whether the conflict is real, temporal, semantic, attributable, or caused by poor extraction or identity resolution.

### Limiting

**Limiting** material narrows the Claim's scope, certainty, generality, or wording without necessarily opposing its core.

Examples:

- the evidence establishes presence but not participation;
- a result applies only to one jurisdiction or time period;
- a report used incomplete data;
- a source could not independently verify part of its account;
- a statement supports association but not wrongdoing.

Limiting evidence is first-class because it often determines whether a conclusion is responsible.

### Contextual

**Contextual** material helps interpret a Claim but does not materially support or contradict it.

Examples include definitions, institutional background, surrounding chronology, source methodology, or the legal framework relevant to a filing.

Context must not be counted as corroboration merely because it is cited nearby.

### Relationship requirements

Every material Evidence Relationship records:

- source Anchor or source Claim revision;
- target Claim revision;
- role;
- concise rationale;
- directness;
- attribution path;
- relevant time, jurisdiction, and scope fit;
- source ancestry and likely dependency;
- extraction or observation quality;
- identity assumptions;
- authoring actor or process;
- authority state; and
- supersession or challenge history where applicable.

The same source Anchor may support one Claim, limit another, contradict a third, and contextualize a fourth.

## Confidence without fake precision

Sourcery must not produce one universal confidence percentage by averaging unrelated dimensions.

At minimum, it keeps the following separate.

### Extraction or observation quality

How reliably was the relevant content read, measured, transcribed, or located?

Relevant signals may include native text versus OCR, OCR confidence, image quality, parser warnings, missing context, selector stability, transcription uncertainty, and human verification.

This dimension concerns the representation of the source, not whether the source is truthful.

### Source quality

How suitable is the source for this particular proposition?

Source quality is contextual rather than a permanent global score. Relevant considerations include:

- proximity to the event or record;
- competence and access;
- contemporaneity;
- known methodology;
- authenticity and chain of custody;
- incentives, interests, or adversarial posture;
- history of correction or reliability;
- completeness;
- internal consistency; and
- whether the source distinguishes observation from interpretation.

Sourcery may retain source profiles and quality notes. It should avoid declaring an entire publisher universally reliable or unreliable.

### Evidence directness

How many inferential steps separate the evidence from the Claim?

A practical qualitative vocabulary is:

- **direct** — the material itself establishes the narrowly worded proposition, assuming authenticity and correct interpretation;
- **near-direct** — one modest, explicit inference is required;
- **indirect** — multiple inferences or assumptions are required; or
- **remote/contextual** — useful mainly as background or a lead.

Directness is not strength by itself. A direct statement from a weak or interested source may remain weak evidence of the underlying event while being strong evidence that the source made the statement.

### Source independence and ancestry

Do apparently separate sources derive from genuinely distinct information chains?

Sourcery records known and suspected dependencies such as:

- quotation;
- syndication;
- shared press release;
- common dataset;
- copied filing;
- mirror;
- common witness;
- shared investigator;
- revision or derivative work; and
- circular citation.

Independence may be **established**, **likely**, **uncertain**, **dependent**, or **common-origin** with a reason. It should not be inferred from different URLs, publishers, or filenames alone.

A count of sources and a count of independent source chains are different facts.

### Analytic confidence

**Analytic confidence** expresses how strongly the total record supports an Analytic Claim under its stated scope and coverage.

A practical qualitative vocabulary is:

- **High** — the Claim is strongly supported by relevant evidence, material alternatives and contradictions have been tested, and remaining limitations are unlikely to change the core bounded assessment.
- **Moderate** — the Claim is supported, but meaningful limitations, dependencies, assumptions, or unresolved contradictions remain.
- **Low** — some evidence points toward the Claim, but major gaps, weak directness, identity uncertainty, source dependence, or plausible alternatives prevent a stronger assessment.
- **Indeterminate** — the available record does not support a responsible directional assessment.

Confidence is always accompanied by concise reasons. It is not automatically computed from source counts and is not a substitute for showing the evidence.

Sourcery may use numerical metrics inside specialized processors or calibrated models. Those values remain their own quality signals and must not be presented as a universal probability that a Claim is true.

### Coverage sufficiency

How adequate was the searchable and accessible scope for the question?

Coverage may be described as:

- **sufficient for the bounded Claim**;
- **materially limited**;
- **incomplete but usable**; or
- **insufficient to assess**.

The description links to the applicable Coverage Snapshot and states the missing source classes, dates, jurisdictions, processing failures, aliases, or tools that matter.

Coverage sufficiency is a judgment about the question. A corpus may be 99 percent processed yet omit the one collection necessary to answer it.

## Assumptions and uncertainty

A material **assumption** is recorded when a conclusion depends on something not established by the available evidence.

Examples include:

- two aliases refer to the same person;
- a document date reflects the event date;
- a source had firsthand access;
- an apparent duplicate is independent;
- a translated phrase preserves the original meaning.

Assumptions remain linked to dependent Claims and may themselves be represented as Claims under test.

Useful uncertainty reasons include:

- incomplete coverage;
- source conflict;
- source dependence;
- low-quality extraction;
- ambiguous identity;
- missing temporal scope;
- missing jurisdiction or capacity;
- unknown authenticity;
- unverifiable attribution;
- plausible competing explanations;
- sparse sample;
- unavailable source;
- methodological limitation; and
- unresolved processing error.

Sourcery surfaces the few uncertainty reasons that materially affect the user's decision. It does not dump every internal field into the interface.

## Contradiction handling

Contradiction is a durable relationship, not an exception to be summarized away.

When potentially contradictory material appears, Sourcery should:

1. preserve both propositions and their exact attribution;
2. check whether they concern the same entity, time, jurisdiction, capacity, quantity, and definition;
3. inspect extraction quality and source ancestry;
4. determine whether one source supersedes or corrects another;
5. consider whether the apparent conflict is an unresolved competing explanation;
6. update dependent Current Reads, Resolutions, and Findings when material; and
7. retain the prior assessment and reason for change.

A contradiction may resolve by:

- correcting an extraction;
- narrowing one Claim;
- separating two identities;
- separating two time periods or jurisdictions;
- identifying a correction or superseding source;
- preferring one account with stated reasons;
- leaving the issue contested; or
- concluding that the available coverage cannot resolve it.

Sourcery must be willing to leave a contradiction unresolved.

## Competing explanations

Plausible explanations that cannot all be true should be connected through typed Claim-to-Claim relationships such as:

- `alternative_to`;
- `competes_with`;
- `incompatible_with`;
- `narrows`;
- `depends_on`; or
- `supersedes`.

A dedicated competing-hypothesis object is not required in F0. The durable Claims, their relationships, evidence, assumptions, and Research Runs are sufficient until a concrete evaluation workflow earns additional structure.

Research should deliberately test meaningful alternatives, especially before accepting a compelling conclusion.

## Absence and negative Claims

“No matching material was found” is an Observation about a search and Coverage Snapshot.

“There is no evidence” is a much broader Analytic Claim that is rarely supportable.

A responsible negative or absence Claim identifies:

- the exact proposition sought;
- the Collections and date range searched;
- searchable versus unavailable scope;
- aliases, variants, and filters used;
- relevant tools and their limits;
- failed or excluded material;
- the snapshot time; and
- whether the result establishes absence, only non-discovery, or insufficient coverage.

Failure to find support for Claim A is not automatically support for the opposite of A.

## Findings and Resolutions

A Resolution or Finding is not a magic promotion that makes every included statement true.

Each material conclusion should distinguish:

- accepted source-attributed Claims;
- accepted Analytic Claims;
- unresolved hypotheses;
- strongest supporting evidence;
- important contradicting and limiting evidence;
- material assumptions;
- competing explanations;
- analytic confidence with reasons; and
- coverage limitations.

A Finding may use concise narrative Markdown as its durable human-readable form. Structured Claim, Evidence Relationship, Coverage, and Thread-lineage references keep that narrative inspectable and revisable.

A Finding's acceptance state, epistemic assessment, and publication state remain separate.

## Correction, supersession, and withdrawal

Sourcery corrects knowledge without destroying the history that produced it.

### Claim correction

A materially changed proposition creates a new Claim revision. The new revision may:

- correct;
- narrow;
- broaden;
- supersede; or
- withdraw the prior revision.

The reason, author, evidence, and authority decision are recorded.

### Evidence Relationship correction

A relationship may be superseded when:

- the Anchor was wrong;
- extraction was corrected;
- the rationale overstated what the material established;
- source ancestry changed the independence assessment;
- identity resolution changed;
- temporal or jurisdictional scope was wrong; or
- a later source corrected the underlying assertion.

The original relationship remains part of the research history.

### Resolution and Finding correction

A changed Claim may mark dependent Resolutions and Findings for recheck. Accepted revisions preserve:

- the previous text and structured dependencies;
- the triggering evidence or correction;
- who or what approved the change;
- the new assessment and confidence reasons; and
- publication correction or withdrawal status where applicable.

Correction should compound the Case's memory rather than erase an embarrassing mistake.

## Authority

Agents and tools may create Observations, Source Assertions, hypotheses, candidate Analytic Claims, Evidence Relationships, and proposed revisions within policy.

Low-risk deterministic records may be accepted automatically under an explicit policy. Consequential analytic Claims, Resolutions, Findings, accusations, identity resolutions, and publication decisions receive proportionate authority review.

Authority answers “who may accept this?” It does not answer “is this true?” The evidence and assessment remain separately inspectable.

## User-facing presentation

The internal model should normally surface as a small amount of plain language:

- the Claim or takeaway;
- whether it is source-attributed, inferred, hypothetical, contested, or accepted;
- the strongest support;
- the most important contradiction or limitation;
- a concise confidence statement with reasons;
- the applicable coverage limitation; and
- a direct path to the exact evidence.

The user should not need to choose Claim kinds, score sources, or manually connect every Evidence Relationship. Sourcery performs that bookkeeping and asks for judgment only when it matters.

## Compatibility with the current implementation

The current system already contains valuable but specialized epistemic structures:

- Corkboard edges with `hypothesis`, `inferred`, `evidenced`, and `snipped` states;
- exact Page excerpts and `supporting`, `contradicting`, and `limiting` roles;
- proposal, decision, and stale-version ledgers;
- Finding Markdown with citations, counterevidence, coverage limitations, and recheck proposals; and
- conservative source-diversity and document-genealogy behavior.

V2 preserves these records and maps them forward.

It must not treat current edge states as universal Claim states. It must not treat Finding statuses such as `verified` or `published` as one combined epistemic/workflow/publication scale. It must not discard prose counterevidence, but future consequential counterevidence should gain exact Anchors and Evidence Relationships.

Initial direct creation of a current Finding remains historical behavior. The roadmap must introduce a compatible proposal and authority path before generalized autonomous agents can accept consequential Findings.

## Required invariants

- Source Assertions never silently become unqualified Analytic Claims.
- Evidence role is relative to a target Claim revision.
- Supporting, contradicting, limiting, and contextual material may coexist.
- Extraction quality, source quality, directness, independence, analytic confidence, and coverage remain distinct.
- No universal numeric confidence score is required or implied.
- Claims retain attribution, qualifiers, time, scope, and revision history.
- Absence Claims retain a Coverage Snapshot.
- Competing explanations are preserved and tested rather than collapsed prematurely.
- Corrections and supersession are explicit and non-destructive.
- Consequential conclusions retain authority decisions and lineage to Threads, Claims, Anchors, and provenance.
