# [PROJECT_NAME] Constitution
<!-- Example: Spec Constitution, TaskFlow Constitution, etc. -->

## Core Principles

<!--
  pair-speckit convention: this project is built in learning mode. Include a
  "Learning by Doing" principle stating that human mastery is tracked per leaf
  competency on two axes — understanding (declarative, from an applied quiz with
  certainty-based marking; sets how much the agent explains) and implementation
  (procedural, advanced only by writing working code; gates who codes). Ownership
  is gated on the implementation axis, never on a passed quiz. The human implements
  the accessible core of competencies not yet proven (starting at the simplest
  on-ramp) via [YOU]/[YOU:guided] tasks; the agent handles scaffolding, boilerplate
  and proven competencies via [AGENT] tasks (worked examples when understanding is
  shaky). /speckit-tasks and /speckit-implement must honor this split. Adapt the
  wording to the project.

  pair-speckit convention: also include a "Ground Decisions in Observed Reality"
  principle. Any feature that depends on an external reality it does not define —
  an API to call, a source to scrape, existing data/schema to build on, a
  third-party SDK whose behavior matters — must be grounded by an empirical probe
  BEFORE the design commits to it. The documented shape drifts from the observed
  one, so contracts and the data model are derived from observed evidence (a real
  response sample, page structure, or data profile), recorded read-only and with
  secrets scrubbed, never from assumptions. An assumption that cannot be verified
  is carried forward as an explicit risk, not silently trusted. /speckit-plan
  probes and records (.specify/reality-probes.json + per-feature evidence) and
  /speckit-analyze rejects ungrounded external-dependency assumptions.
-->

### [PRINCIPLE_1_NAME]
<!-- Example: I. Library-First -->
[PRINCIPLE_1_DESCRIPTION]
<!-- Example: Every feature starts as a standalone library; Libraries must be self-contained, independently testable, documented; Clear purpose required - no organizational-only libraries -->

### [PRINCIPLE_2_NAME]
<!-- Example: II. CLI Interface -->
[PRINCIPLE_2_DESCRIPTION]
<!-- Example: Every library exposes functionality via CLI; Text in/out protocol: stdin/args → stdout, errors → stderr; Support JSON + human-readable formats -->

### [PRINCIPLE_3_NAME]
<!-- Example: III. Test-First (NON-NEGOTIABLE) -->
[PRINCIPLE_3_DESCRIPTION]
<!-- Example: TDD mandatory: Tests written → User approved → Tests fail → Then implement; Red-Green-Refactor cycle strictly enforced -->

### [PRINCIPLE_4_NAME]
<!-- Example: IV. Integration Testing -->
[PRINCIPLE_4_DESCRIPTION]
<!-- Example: Focus areas requiring integration tests: New library contract tests, Contract changes, Inter-service communication, Shared schemas -->

### [PRINCIPLE_5_NAME]
<!-- Example: V. Observability, VI. Versioning & Breaking Changes, VII. Simplicity -->
[PRINCIPLE_5_DESCRIPTION]
<!-- Example: Text I/O ensures debuggability; Structured logging required; Or: MAJOR.MINOR.BUILD format; Or: Start simple, YAGNI principles -->

## [SECTION_2_NAME]
<!-- Example: Additional Constraints, Security Requirements, Performance Standards, etc. -->

[SECTION_2_CONTENT]
<!-- Example: Technology stack requirements, compliance standards, deployment policies, etc. -->

## [SECTION_3_NAME]
<!-- Example: Development Workflow, Review Process, Quality Gates, etc. -->

[SECTION_3_CONTENT]
<!-- Example: Code review requirements, testing gates, deployment approval process, etc. -->

## Governance
<!-- Example: Constitution supersedes all other practices; Amendments require documentation, approval, migration plan -->

[GOVERNANCE_RULES]
<!-- Example: All PRs/reviews must verify compliance; Complexity must be justified; Use [GUIDANCE_FILE] for runtime development guidance -->

**Version**: [CONSTITUTION_VERSION] | **Ratified**: [RATIFICATION_DATE] | **Last Amended**: [LAST_AMENDED_DATE]
<!-- Example: Version: 2.1.1 | Ratified: 2025-06-13 | Last Amended: 2025-07-16 -->
