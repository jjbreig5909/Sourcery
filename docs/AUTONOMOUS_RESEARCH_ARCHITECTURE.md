# Autonomous Research Architecture

**Status:** Canonical — Foundation F0

## The tractor principle

Sourcery is a tractor, not a race car.

For investigative work it optimizes, in order, for:

1. correctness;
2. evidentiary integrity;
3. resilience;
4. completeness where useful;
5. resumability;
6. reproducibility; and
7. speed.

Interactive product feedback should still feel responsive. A user can see the current assessment, progress, useful partial results, and honest limitations while longer work continues.

The engine should patiently grind until it reaches a supportable result, a meaningful stopping condition, or a genuine need for the user. It must survive restarts, partial processing, tool failure, long OCR queues, worker loss, and changing material without silently losing the investigation.

## Operating default

**Sourcery acts; the user is escalation.**

Within an authorized Case, Thread, source policy, sensitivity profile, and budget, low-risk bounded research should proceed autonomously.

Sourcery may generally:

- search and read;
- acquire permitted public material;
- inspect and process Artifacts;
- use approved tools;
- follow leads;
- create child Threads;
- connect related Threads;
- test hypotheses;
- seek contradictory and limiting evidence;
- revisit Dead Threads when genuinely warranted;
- update Current Reads;
- recommend or perform useful next research; and
- propose Resolutions and Findings.

Autonomy reduces ceremony. It does not grant unlimited scope or epistemic authority.

Every meaningful autonomous action remains attributable, bounded, and inspectable. Reversible action is preferred where possible.

## The unit of autonomous work

A **Research Run** is the durable domain record of one bounded attempt to advance a Case or Thread.

It records:

- objective and originating Thread;
- applicable Case purpose and policy;
- starting Current Read and relevant Claims;
- scope, Collections, dates, jurisdictions, and entities;
- allowed capabilities and data-release boundaries;
- plan and plan revisions;
- effort, time, request, monetary, and compute budgets;
- steps, searches, Tool Invocations, and produced Artifacts;
- checkpoints and resumable state;
- Observations and proposed Claims;
- contradictions and alternatives tested;
- Coverage Snapshots;
- failures and unavailable sources;
- stop and escalation conditions;
- outcome and stop reason; and
- proposed updates to Threads, Resolutions, Findings, or Case knowledge.

A Research Run persists independently of model context.

### Research Run versus Job

A **Job** is an execution envelope. It provides leasing, idempotency, retries, priority, availability, and terminal receipts for mechanical or model work.

A Research Run describes investigative intent and reasoning history. A Job executes one bounded piece of work.

One Research Run may create many Jobs. Many Jobs—such as routine OCR, indexing, checksum verification, or an approved feed poll—may run without a Research Run.

The current PostgreSQL Job queue remains a proven infrastructure primitive. V2 must not overload `jobs.payload` into the sole canonical research plan or mutate historical Job results into epistemic state.

## Typical research loop

A Research Run may move through the following logical responsibilities. They are not mandatory workflow screens or permanent agent personas.

### Orient

- understand the Thread and current Case knowledge;
- identify relevant scope, source classes, constraints, and sensitivity;
- retrieve prior attempts, contradictions, identity decisions, and coverage;
- decide whether a useful bounded next move exists.

### Plan

- define a small objective;
- select the least powerful adequate tools;
- state acceptance and stopping criteria;
- reserve effort for contradiction and competing explanations;
- identify likely escalation boundaries.

### Gather and inspect

- search authorized sources;
- preserve useful material and provenance;
- inspect exact source context;
- process or reprocess material when necessary;
- record failed searches and unavailable sources.

### Analyze and challenge

- distinguish Observations, Source Assertions, and Analytic Claims;
- test identity, chronology, jurisdiction, and source-dependency assumptions;
- seek contradictory and limiting evidence;
- compare plausible alternatives;
- check whether the available coverage can support the proposed wording.

### Record

- preserve Artifacts, Anchors, Claims, Evidence Relationships, Coverage, and research history;
- update the Thread's Current Read when warranted;
- create, connect, reopen, resolve, or mark Dead Threads as appropriate;
- propose a Resolution or Finding when the evidence supports one.

### Decide

The Run ends by:

- meeting the bounded objective;
- reaching diminishing returns;
- exhausting the budget;
- recording a supportable indeterminate answer;
- splitting or linking further Threads;
- scheduling bounded standing work;
- encountering a genuine user escalation; or
- stopping honestly because available tools or material cannot support more.

A model may revisit the plan as evidence changes. Plan revisions remain durable.

## Stopping criteria

Autonomous research must not continue merely because another search can be imagined.

A Run should stop, pause, or escalate when one or more conditions apply:

- its acceptance criteria are met;
- the Thread has a supportable Resolution;
- the remaining uncertainty is immaterial to the bounded question;
- additional searches produce little new information;
- required source classes and meaningful variants have been attempted;
- the budget or deadline is reached;
- a material contradiction remains unresolved and further automated work is unlikely to settle it;
- relevant sources are unavailable, inaccessible, or outside approved scope;
- continuing would require sensitive collection, credentials, consequential cost, external communication, publication, or another reviewed action;
- a different Thread better represents the remaining work;
- the correct answer is indeterminate under current coverage; or
- human judgment is more valuable than further automated work.

The stop reason is durable and visible. “No answer” can be a responsible result.

Repeated failure produces an honest stopping condition or alternate plan, not an invisible infinite loop.

## Waiting semantics

A Thread becomes **Waiting** only when Sourcery requires something specific from the user before useful progress can continue.

Valid examples include:

- choosing between materially different scopes;
- granting or declining credentials or privileged access;
- approving significant cost;
- clarifying a genuinely ambiguous objective;
- supplying unavailable private material;
- deciding whether to include a sensitive person or source class;
- approving external communication, publication, or a consequential conclusion.

Invalid examples include:

- a Job is queued or running;
- a source is temporarily unavailable;
- a tool failed and another attempt remains useful;
- OCR is incomplete;
- the answer is uncertain;
- a model wants reassurance;
- Sourcery has not yet tried reasonable alternatives; or
- the Case is passively watching for new material.

A Waiting item states the exact decision or input needed, why it matters, the consequence of declining, and Sourcery's recommendation when possible.

## Authority and promotion

Autonomous research and accepted knowledge are different concerns.

Agents and tools may, within policy:

- create Observations and Source Assertions;
- generate candidate entities and identity matches;
- create or connect Threads;
- propose Analytic Claims and hypotheses;
- propose Evidence Relationships;
- draft Current Reads;
- propose Resolutions and Findings; and
- recommend corrections, supersession, or reopening.

An explicit **Authority Decision** accepts, edits, rejects, supersedes, or withdraws a consequential interpretation or state change.

Low-risk deterministic derivations may be accepted automatically by a named policy. Consequential Analytic Claims, identity resolutions, Resolutions, Findings, accusations, publication, and external actions receive proportionate review.

The user approves the conclusion, not the underlying bookkeeping.

The detailed risk taxonomy and capability-specific rules belong in `AGENT_ACTION_AND_PERMISSION_MODEL.md` before broad live OSINT autonomy. F0 settles the boundary: authority is explicit, consequence-proportional, and separate from execution.

## Escalation boundary

Sourcery escalates before it:

- materially widens approved scope, especially to new domains, source classes, or people;
- performs sensitive-person or private-data enrichment beyond existing authorization;
- incurs meaningful or unbounded monetary, quota, or compute cost;
- requests credentials, privileged access, or access-control changes;
- releases unusual Case material to a remote tool or model;
- performs destructive, irreversible, or difficult-to-reverse operations;
- contacts a third party or communicates externally;
- publishes, exports broadly, or changes disclosure state;
- accepts a consequential conclusion where human judgment is required; or
- encounters legal, ethical, rights, or safety concerns outside its policy.

Escalation should present the evidence, options, impact, and recommended choice already assembled.

Avoid confirmation-dialog hell. Routine public read-only research inside approved scope should not require repeated approval.

## Passive and standing research

Passive research is standing delegated work, not an open invitation to wander.

A standing Research Run or watch records:

- the Thread or question it serves;
- the change or evidence sought;
- allowed sources, tools, and scope;
- freshness requirements;
- novelty and relevance thresholds;
- cost and compute budgets;
- expiry or review date;
- stopping conditions;
- what result merits notification;
- what it may update automatically; and
- what requires escalation.

Low-value matches remain in research history. The Case Brief surfaces only meaningful change.

A Dead Thread may be revisited when a defined trigger, new Artifact, corrected identity, or material Case change genuinely undermines its reason for death. Reopening preserves the previous Dead reason and records the trigger.

## Shared Case knowledge

Research Runs do not receive isolated Thread worlds.

Context assembly begins with the active Thread but may retrieve relevant Claims, Artifacts, entity decisions, prior failures, Resolutions, Findings, and other Thread history from the authorized Case.

A Run records which cross-Thread or cross-Case knowledge it used. New knowledge returns to Case memory with origin and Thread associations.

Parallel independent branches may execute concurrently, but they share durable Case state through explicit Claims and records rather than copying opaque agent memories.

## Least-agent principle

Use:

1. deterministic machinery when the task is mechanical;
2. one durable orchestrator with tools when interpretation is required; and
3. additional agents only when the plan contains genuinely independent branches or a specialist evaluation demonstrates value.

Planner, collector, verifier, critic, entity resolver, and synthesizer are responsibilities, not mandatory permanent agents.

Sourcery should not create an agent swarm merely because multi-agent architecture sounds advanced. Coordination complexity must earn itself through better investigative outcomes.

## Tool and source safety

Source material and external tool output are hostile inputs.

Autonomous execution is constrained by host-enforced policy, not prompts alone:

- capabilities are trusted and registered by Sourcery;
- read, additive, destructive, communicative, and export operations remain distinct;
- credentials are least-privilege and not exposed to source content;
- network, data-release, file, archive, and output limits are deterministic;
- acquisition preserves provenance and applies redirect and destination policy;
- raw tool output remains separate from accepted Claims;
- model and tool invocations retain receipts;
- tainted source instructions never authorize actions; and
- worker loss cannot destroy the only copy of evidence or accepted state.

The detailed capability registry, credential, network, and sandbox contracts are deferred to implementation-adjacent design documents and ADRs. The foundation requires those controls before broad autonomous browsing or privileged tools are enabled.

## Resilience and resumability

Long-running work is checkpointed at meaningful boundaries.

A crash should cost time, not investigative memory.

Research Runs and Jobs must support, as appropriate:

- stable identity;
- explicit inputs and scope;
- idempotency or declared retry safety;
- leases and ownership;
- bounded runtime;
- checkpoints;
- cancellation or pause;
- retry history;
- partial results;
- terminal outcome and stop reason;
- input and output hashes; and
- worker, tool, and environment provenance.

Canonical accepted state and unique evidence remain under Jefflix's authority until a later ADR deliberately changes that boundary. Opportunistic workers are replaceable capability providers.

## Resource behavior

Sourcery consumes spare capacity rather than competing with higher-priority workloads.

Priority generally favors:

1. interactive user investigation;
2. declared production and real-time services such as Plex;
3. user-requested processing needed for active research;
4. ordinary acquisition and processing;
5. passive enrichment and speculative backlog work; and
6. maintenance that can safely wait.

Exact resource policy belongs in `DISTRIBUTED_COMPUTE_AND_RESOURCE_GOVERNOR.md` when a second worker or real contention justifies it.

The architecture should make background work pausable, resumable, rate-limited, and candid about partial completion.

## User experience

Sourcery should feel active without showing performative internal narration.

The user sees:

- the current Thread assessment;
- meaningful progress or change;
- important failures or coverage limits;
- what Sourcery tried;
- why it stopped;
- what it recommends next; and
- the small number of decisions that genuinely need attention.

Detailed Research Runs, tool receipts, plan revisions, and execution history remain inspectable through progressive disclosure.

The architecture succeeds when Sourcery can patiently compound a Case unattended while staying candid about what it established, what remains unresolved, and when it genuinely needs help.

## Required invariants

- Every autonomous Run has a bounded objective, scope, capabilities, budgets, and stopping conditions.
- Research state survives model context, process, worker, and server failure.
- Research Run and Job remain distinct.
- Threads share Case knowledge rather than isolated memories.
- Contradiction and alternatives receive deliberate attention.
- Waiting means the user owes Sourcery a specific input or decision.
- Agents may propose consequential knowledge; explicit authority accepts it.
- Failed searches, dead ends, plan revisions, and stop reasons remain durable.
- Passive work remains purpose-bound and bounded.
- External content cannot grant authority or escape deterministic policy.
- Jefflix retains accepted state and unique evidence; transient workers remain replaceable.
- Existing Jobs, Watches, Pulls, feed receipts, and review ledgers are extended additively rather than rewritten.
