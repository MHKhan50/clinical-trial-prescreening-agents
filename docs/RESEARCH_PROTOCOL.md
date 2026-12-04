# Research protocol

## Research question
Can a modular multi-agent workflow produce transparent, reproducible clinical-trial prescreening traces while escalating uncertainty and preserving human control?

## Agents
Intake and deduplication; protocol parsing; eligibility evaluation; evidence trace; safety, consent and equity audit; mandatory human review gate.

## Baselines
1. Single-pass deterministic rules. 2. Independent per-trial matching without shared intake validation. 3. Multi-agent pipeline with trace and safety gate.

## Metrics
Criterion-level precision/recall against expert-adjudicated labels; unknown/abstention recall; false exclusion rate; evidence trace completeness; duplicate handling; subgroup performance; consent-gate violations; escalation rate; latency and cost.

## Study design
Use versioned synthetic cohorts with controlled missingness, conflicting fields, protocol amendments and demographic variation. Domain experts should author and adjudicate criteria before any clinical dataset is considered. Report confidence intervals and error taxonomy.

## Limitations
This release uses fictional profiles and protocols. It has no registry/EHR integration and is not suitable for patient care, diagnosis, treatment selection or actual recruitment.
