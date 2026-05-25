---
description: Generate an actionable, dependency-ordered tasks.md for the feature based on available design artifacts.
handoffs: 
  - label: Analyze For Consistency
    agent: speckit.analyze
    prompt: Run a project analysis for consistency
    send: true
  - label: Implement Project
    agent: speckit.implement
    prompt: Start the implementation in phases
    send: true
scripts:
  sh: scripts/bash/setup-tasks.sh --json
  ps: scripts/powershell/setup-tasks.ps1 -Json
---

## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty).

## Pre-Execution Checks

**Check for extension hooks (before tasks generation)**:
- Check if `.specify/extensions.yml` exists in the project root.
- If it exists, read it and look for entries under the `hooks.before_tasks` key
- If the YAML cannot be parsed or is invalid, skip hook checking silently and continue normally
- Filter out hooks where `enabled` is explicitly `false`. Treat hooks without an `enabled` field as enabled by default.
- For each remaining hook, do **not** attempt to interpret or evaluate hook `condition` expressions:
  - If the hook has no `condition` field, or it is null/empty, treat the hook as executable
  - If the hook defines a non-empty `condition`, skip the hook and leave condition evaluation to the HookExecutor implementation
- For each executable hook, output the following based on its `optional` flag:
  - **Optional hook** (`optional: true`):
    ```
    ## Extension Hooks

    **Optional Pre-Hook**: {extension}
    Command: `/{command}`
    Description: {description}

    Prompt: {prompt}
    To execute: `/{command}`
    ```
  - **Mandatory hook** (`optional: false`):
    ```
    ## Extension Hooks

    **Automatic Pre-Hook**: {extension}
    Executing: `/{command}`
    EXECUTE_COMMAND: {command}
    
    Wait for the result of the hook command before proceeding to the Outline.
    ```
- If no hooks are registered or `.specify/extensions.yml` does not exist, skip silently

## Outline

1. **Setup**: Run `{SCRIPT}` from repo root and parse FEATURE_DIR, TASKS_TEMPLATE, and AVAILABLE_DOCS list. `FEATURE_DIR` and `TASKS_TEMPLATE` must be absolute paths when provided. `AVAILABLE_DOCS` is a list of document names/relative paths available under `FEATURE_DIR` (for example `research.md` or `contracts/`). For single quotes in args like "I'm Groot", use escape syntax: e.g 'I'\''m Groot' (or double-quote if possible: "I'm Groot").

2. **Load design documents**: Read from FEATURE_DIR:
   - **Required**: plan.md (tech stack, libraries, structure), spec.md (user stories with priorities)
   - **Optional**: data-model.md (entities), contracts/ (interface contracts), research.md (decisions), quickstart.md (test scenarios)
   - Note: Not all projects have all documents. Generate tasks based on what's available.

3. **Execute task generation workflow**:
   - Load plan.md and extract tech stack, libraries, project structure
   - Load spec.md and extract user stories with their priorities (P1, P2, P3, etc.)
   - If data-model.md exists: Extract entities and map to user stories
   - If contracts/ exists: Map interface contracts to user stories
   - If research.md exists: Extract decisions for setup tasks
   - Generate tasks organized by user story (see Task Generation Rules below)
   - Generate dependency graph showing user story completion order
   - Create parallel execution examples per user story
   - Validate task completeness (each user story has all needed tasks, independently testable)

4. **Generate tasks.md**: Read the tasks template from TASKS_TEMPLATE (from the JSON output above) and use it as structure. If TASKS_TEMPLATE is empty, fall back to `.specify/templates/tasks-template.md`. Fill with:
   - Correct feature name from plan.md
   - Phase 1: Setup tasks (project initialization)
   - Phase 2: Foundational tasks (blocking prerequisites for all user stories)
   - Phase 3+: One phase per user story (in priority order from spec.md)
   - Each phase includes: story goal, independent test criteria, tests (if requested), implementation tasks
   - Final Phase: Polish & cross-cutting concerns
   - All tasks must follow the strict checklist format (see Task Generation Rules below)
   - Clear file paths for each task
   - Dependencies section showing story completion order
   - Parallel execution examples per story
   - Implementation strategy section (MVP first, incremental delivery)

5. **Report**: Output path to generated tasks.md and summary:
   - Total task count
   - Task count per user story
   - Ownership split: counts of `[AGENT]` / `[YOU:guided]` / `[YOU]` tasks, plus a one-line list of the `[YOU]` and `[YOU:guided]` learning contributions and the concept each targets
   - Parallel opportunities identified
   - Independent test criteria for each story
   - Suggested MVP scope (typically just User Story 1)
   - Format validation: Confirm ALL tasks follow the checklist format (checkbox, ID, labels including the `[Owner]` mode, concept tag, file paths)

6. **Check for extension hooks**: After tasks.md is generated, check if `.specify/extensions.yml` exists in the project root.
   - If it exists, read it and look for entries under the `hooks.after_tasks` key
   - If the YAML cannot be parsed or is invalid, skip hook checking silently and continue normally
   - Filter out hooks where `enabled` is explicitly `false`. Treat hooks without an `enabled` field as enabled by default.
   - For each remaining hook, do **not** attempt to interpret or evaluate hook `condition` expressions:
     - If the hook has no `condition` field, or it is null/empty, treat the hook as executable
     - If the hook defines a non-empty `condition`, skip the hook and leave condition evaluation to the HookExecutor implementation
   - For each executable hook, output the following based on its `optional` flag:
     - **Optional hook** (`optional: true`):
       ```
       ## Extension Hooks

       **Optional Hook**: {extension}
       Command: `/{command}`
       Description: {description}

       Prompt: {prompt}
       To execute: `/{command}`
       ```
     - **Mandatory hook** (`optional: false`):
       ```
       ## Extension Hooks

       **Automatic Hook**: {extension}
       Executing: `/{command}`
       EXECUTE_COMMAND: {command}
       ```
   - If no hooks are registered or `.specify/extensions.yml` does not exist, skip silently

Context for task generation: {ARGS}

The tasks.md should be immediately executable - each task must be specific enough that an LLM can complete it without additional context.

## Task Generation Rules

**CRITICAL**: Tasks MUST be organized by user story to enable independent implementation and testing.

**Tests are OPTIONAL**: Only generate test tasks if explicitly requested in the feature specification or if user requests TDD approach.

### Checklist Format (REQUIRED)

Every task MUST strictly follow this format:

```text
- [ ] [TaskID] [P?] [Story?] [Owner] Description with file path
```

**Format Components**:

1. **Checkbox**: ALWAYS start with `- [ ]` (markdown checkbox)
2. **Task ID**: Sequential number (T001, T002, T003...) in execution order
3. **[P] marker**: Include ONLY if task is parallelizable (different files, no dependencies on incomplete tasks)
4. **[Story] label**: REQUIRED for user story phase tasks only
   - Format: [US1], [US2], [US3], etc. (maps to user stories from spec.md)
   - Setup phase: NO story label
   - Foundational phase: NO story label  
   - User Story phases: MUST have story label
   - Polish phase: NO story label
5. **[Owner] label**: REQUIRED on EVERY task. One of `[AGENT]`, `[YOU:guided]`, or `[YOU]` (see Adaptive Ownership below)
6. **Description**: Clear action with exact file path

**Examples**:

- ✅ CORRECT: `- [ ] T001 [AGENT] Create project structure per implementation plan`
- ✅ CORRECT: `- [ ] T005 [P] [AGENT] Scaffold authentication middleware in src/middleware/auth.py`
- ✅ CORRECT: `- [ ] T012 [P] [US1] [YOU:guided] Implement token validation in src/auth/jwt.py (jwt-auth)`
- ✅ CORRECT: `- [ ] T014 [US1] [YOU] Implement rate-limiting strategy in src/services/rate_limiter.py (rate-limiting)`
- ❌ WRONG: `- [ ] Create User model` (missing ID, Owner label)
- ❌ WRONG: `T001 [US1] [AGENT] Create model` (missing checkbox)
- ❌ WRONG: `- [ ] [US1] [AGENT] Create User model` (missing Task ID)
- ❌ WRONG: `- [ ] T001 [US1] Create model` (missing Owner label and file path)
- ❌ WRONG: `- [ ] T001 [US1] [AGENT] Create model` (missing file path)

### Adaptive Ownership (REQUIRED)

pair-speckit is tuned for learning by doing, with **adaptive scaffolding** based on the
Zone of Proximal Development and the expertise-reversal effect. Mastery is tracked per
**leaf competency** on two independent axes: `understanding` (declarative — sets how much
the agent explains) and `implementation` (procedural — gates who codes). **Ownership is
decided by the `implementation` axis, never by a passed quiz.** A worked example (watching)
helps most on a HARD task or when understanding is shaky; on a SIMPLE task, guided doing
builds procedural skill faster. Support fades as mastery grows — feature after feature.

**Step 0a — Read the learning mode**: Read `.specify/pair-speckit.json` for `learning_mode` (`production` or `learning`). If the file is missing or invalid, ask the user to choose (native multiple-choice tool when available): `production` (velocity first, agent does what you've mastered) vs `learning` (you code more to learn, even at the cost of velocity), then persist `{"schema_version": 1, "learning_mode": "<choice>"}`. The mode selects which ownership matrix you use below.

**Step 0b — Read the skill assessment**: Read `FEATURE_DIR/skill-assessment.md` (produced by `__SPECKIT_COMMAND_PLAN__`) to get each leaf's `understanding`, `implementation`, and **`Retention`** (`new`/`fresh`/`due`) columns. If it is missing or in the old single-`level` format, fall back to treating every leaf as `implementation: unproven` / `understanding: unknown` / retention `new`, note this in the report, and recommend running `__SPECKIT_COMMAND_PLAN__` first.

**For each task**, determine (a) its dominant **leaf** (match to a `<family>/<leaf>` slug in the assessment; tag it in parentheses at the end of the description, e.g. `(observability/span-instrumentation)`) and (b) its **complexity**: `simple` (one obvious way), `moderate` (some judgement), `advanced` (hard / many interacting concerns). Then assign the owner from the matrix that matches the active learning mode, indexing on the leaf's **`implementation`** level.

**`production` mode matrix** (velocity first + a learning on-ramp — the agent takes mastered work and boilerplate; you code the accessible core of what you have NOT yet proven, starting at the simplest rung):

| `implementation` \ complexity | simple | moderate | advanced |
|---|---|---|---|
| **unproven** | `[YOU:guided]` (on-ramp — code the simplest rung)¹ | `[AGENT]` (worked example) | `[AGENT]` (worked example) |
| **emerging** | `[YOU]` (consolidate)² | `[YOU:guided]` (targeted gap) | `[AGENT]` (worked example) |
| **proven** | `[AGENT]` | `[AGENT]` | `[AGENT]` |

¹ If generation was `cannot`, give a fuller scaffold; if `understanding` is shaky/unknown, the agent adds a `★ Insight`. ² `[YOU]` only if generation was `can-produce` AND `understanding` is solid; otherwise `[YOU:guided]`.

**`learning` mode matrix** (learn deeply — you code a maximum, including consolidating what you know):

| `implementation` \ complexity | simple | moderate | advanced |
|---|---|---|---|
| **unproven** | `[YOU:guided]` (first guided practice) | `[AGENT]` (worked example) | `[AGENT]` (worked example) |
| **emerging** | `[YOU]` (easy for them) | `[YOU:guided]` (ZPD sweet spot) | `[YOU:guided]` (stretch, scaffolded) |
| **proven** | `[YOU]` (consolidate) | `[YOU]` (autonomous) | `[YOU]` (challenge) |

The three modes (executed in `__SPECKIT_COMMAND_IMPLEMENT__`):

- **`[AGENT]`** — agent codes it. When the leaf's `understanding` is shaky/unknown the agent ALSO explains as it goes (worked example with `★ Insight`); for pure boilerplate/config/tooling it just codes it.
- **`[YOU:guided]`** — agent prepares the file, signature, comments, fills the hard parts, and leaves a precise `# TODO(you)` gap; you write the accessible core (≈5-10 lines); agent reviews.
- **`[YOU]`** — agent gives the task and minimal context, then stops; you implement it solo; agent reviews lightly.

**Rules**:
- Concept-free work (project scaffolding, config, build/tooling, mechanical refactors, test fixtures) is always `[AGENT]`, regardless of level.
- Never assign `advanced` + `unproven` as anything but `[AGENT]` — coding an unproven competency from scratch causes overload and blocks the learner (the whole point is to learn without blocking).
- An `unproven` leaf MUST get its on-ramp: its simplest task is `[YOU:guided]`, never coded entirely by the agent. The agent does not steal the first rung.
- **Spaced-repetition refresher**: a leaf marked `due` in the Retention column — even if `proven`/`solid` — MUST get exactly ONE re-practice task owned by the user (`[YOU]` if `proven`, `[YOU:guided]` otherwise), so the spaced rep happens and reconsolidates it. Prefer to repurpose a real task that already touches that leaf rather than inventing busywork; only add a small standalone refresher if the feature has no such task. A `fresh` leaf gets no refresher (it is trusted). Tag refreshers so implement can credit the spaced rep.
- Keep `[YOU]`/`[YOU:guided]` contributions small and self-contained (≈5-10 lines).
- Don't over-load a single feature: aim for a sustainable handful of `[YOU]`/`[YOU:guided]` tasks per feature, spread across leaves.

Add a legend near the top of the generated tasks.md so the meaning is explicit:

```text
> **Ownership** (adaptive — mode: <production|learning>, gated on each leaf's `implementation` axis from your skill assessment):
> `[AGENT]` = agent codes it (and explains, when your understanding is still shaky) ·
> `[YOU:guided]` = agent scaffolds, you fill the core ·
> `[YOU]` = you code it solo. Leaf shown in parentheses, e.g. (observability/span-instrumentation).
```

### Task Organization

1. **From User Stories (spec.md)** - PRIMARY ORGANIZATION:
   - Each user story (P1, P2, P3...) gets its own phase
   - Map all related components to their story:
     - Models needed for that story
     - Services needed for that story
     - Interfaces/UI needed for that story
     - If tests requested: Tests specific to that story
   - Mark story dependencies (most stories should be independent)

2. **From Contracts**:
   - Map each interface contract → to the user story it serves
   - If tests requested: Each interface contract → contract test task [P] before implementation in that story's phase

3. **From Data Model**:
   - Map each entity to the user story(ies) that need it
   - If entity serves multiple stories: Put in earliest story or Setup phase
   - Relationships → service layer tasks in appropriate story phase

4. **From Setup/Infrastructure**:
   - Shared infrastructure → Setup phase (Phase 1)
   - Foundational/blocking tasks → Foundational phase (Phase 2)
   - Story-specific setup → within that story's phase

### Phase Structure

- **Phase 1**: Setup (project initialization)
- **Phase 2**: Foundational (blocking prerequisites - MUST complete before user stories)
- **Phase 3+**: User Stories in priority order (P1, P2, P3...)
  - Within each story: Tests (if requested) → Models → Services → Endpoints → Integration
  - Each phase should be a complete, independently testable increment
- **Final Phase**: Polish & Cross-Cutting Concerns
