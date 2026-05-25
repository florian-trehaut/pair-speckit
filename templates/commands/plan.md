---
description: Execute the implementation planning workflow using the plan template to generate design artifacts.
handoffs: 
  - label: Create Tasks
    agent: speckit.tasks
    prompt: Break the plan into tasks
    send: true
  - label: Create Checklist
    agent: speckit.checklist
    prompt: Create a checklist for the following domain...
scripts:
  sh: scripts/bash/setup-plan.sh --json
  ps: scripts/powershell/setup-plan.ps1 -Json
---

## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty).

## Pre-Execution Checks

**Check for extension hooks (before planning)**:
- Check if `.specify/extensions.yml` exists in the project root.
- If it exists, read it and look for entries under the `hooks.before_plan` key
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

1. **Setup**: Run `{SCRIPT}` from repo root and parse JSON for FEATURE_SPEC, IMPL_PLAN, SPECS_DIR, BRANCH. For single quotes in args like "I'm Groot", use escape syntax: e.g 'I'\''m Groot' (or double-quote if possible: "I'm Groot").

2. **Load context**: Read FEATURE_SPEC and `/memory/constitution.md`. Load IMPL_PLAN template (already copied).

3. **Execute plan workflow**: Follow the structure in IMPL_PLAN template to:
   - Fill Technical Context (mark unknowns as "NEEDS CLARIFICATION")
   - Fill Constitution Check section from constitution
   - Evaluate gates (ERROR if violations unjustified)
   - Phase 0: Reality-ground external dependencies (probe API / scrape / existing data — see Phase 0), then generate research.md (resolve all NEEDS CLARIFICATION)
   - Phase 1: Generate data-model.md, contracts/, quickstart.md
   - Phase 1: Update agent context by running the agent script
   - Re-evaluate Constitution Check post-design

4. **Skill Assessment** (pair-speckit adaptive learning): After the design artifacts exist (research.md, data-model.md, contracts/, quickstart.md) and before reporting, assess how well the user masters the **leaf competencies** THIS feature relies on. The assessment separates two independent axes per competency:
   - **`understanding`** (declarative — *do you grasp the idea?*): measured by an applied quiz with certainty-based marking. Drives **how much the agent explains**, never who codes.
   - **`implementation`** (procedural — *have you proven you can build it?*): proven only by writing working code in `__SPECKIT_COMMAND_IMPLEMENT__`; a light early signal comes from a generation question. Drives **ownership** in `__SPECKIT_COMMAND_TASKS__`.

   Recognition is not recall, and guessing a concept is not implementing it — so a passed quiz can raise `understanding` but can NEVER raise `implementation` or take a coding opportunity away from the user.

   This runs **after Phase 0 Reality Grounding**, so the tree and quiz rest on observed facts, not assumed ones. A divergence found while probing (DIVERGED verdict) is high-signal: fold it into an `★ Insight` and, if it exposes a competency gap, add or adjust a leaf so the assessment reflects what the real dependency actually demands.

   **First, ensure the learning mode is resolved**: read `.specify/pair-speckit.json`. If it is missing or invalid, ask the user to choose `production` (velocity first, agent does what you've mastered, you code the targeted learning gap) vs `learning` (you code more to learn, even at the cost of velocity) — use a native multiple-choice tool when available — then persist `{"schema_version": 1, "learning_mode": "<choice>"}`. This assessment is **diagnostic and never blocks** the workflow.

   The model is grounded in the Zone of Proximal Development and the expertise-reversal effect: a worked example (watching) helps most on a HARD task or when understanding is shaky; on a SIMPLE task, guided doing builds procedural skill faster. Support fades as mastery grows.

   **4a. Build/refresh the knowledge tree** (replaces flat concept slugs — a level on a broad concept like `observability` is meaningless):
   1. From the plan + artifacts + the project's actual stack, identify the broad **families** this feature touches (e.g. `observability`, `event-sourcing`, `config`).
   2. Read `.specify/knowledge-tree.json` (create `{"schema_version": 1, "families": {}}` if missing). Schema:

      ```json
      {
        "schema_version": 1,
        "families": {
          "<family-slug>": {
            "researched_at": "YYYY-MM-DD",
            "project_context": "one line: how THIS project uses it (stack + scope)",
            "source": "bootstrap|feature",
            "sources": ["https://…"],
            "leaves": {
              "<leaf-slug>": {"summary": "…", "relevant": true, "evidence": "code|docs|planned", "introduced_feature": "<feature-dir>"}
            }
          }
        }
      }
      ```

      The tree may already be populated by `__SPECKIT_COMMAND_KNOWLEDGE_TREE__` (a project-wide bootstrap that scans existing code AND docs). Such families carry `"source": "bootstrap"` and leaves may have `"evidence": "docs"|"planned"` (described but not yet built) and `"introduced_feature": null`. **Reuse them** — do not re-research a family already covering this feature. (`source`/`evidence` are optional metadata; treat missing ones as `feature`/`code`.)

   3. For each family that is **new or whose leaves do not cover what this feature does**, **online research is REQUIRED — do not decompose it from memory** (a domain you only think you know is exactly where the tree goes wrong):
      - **Search the web** for how the domain is canonically broken down, and **anchor on an established framework when one exists** (e.g. SWECOM / SFIA for software-engineering competencies, the OWASP taxonomy for security, the official **library docs** — via context7 when available — for a specific crate/lib/framework). This avoids the "granularity trap": leaves grounded in a recognised taxonomy beat leaves invented on the spot.
      - Decompose into canonical sub-competencies, then **prune to the project context** — keep only leaves coherent with the actual stack/feature, mark out-of-scope ones `"relevant": false` so they are never re-researched nor quizzed.
      - **Record the `sources`** you used (URLs / framework names) on the family, and set `researched_at`.
      - **If web tools are unavailable**, say so explicitly, decompose as best you can from library docs / model knowledge, and set `"researched_at": null` so the family is flagged for real research on the next run — never present an unresearched decomposition as authoritative.
      - Families already present and covering the feature are **reused without any web call** (cache); persist new families (leaves + sources + `project_context`).
   4. **Map the feature's tasks to leaves**, then select the **assessment set: at most 3-6 leaves total** that the feature's tasks actually exercise, prioritising leaves that are unassessed/stale in the profile and `implementation: unproven`. This caps friction. Leaves the feature touches but outside the set keep a conservative default (`understanding: unknown`, `implementation: unproven`) to be assessed in a later feature.

   **4b. Load the learner profile** `.specify/learner-profile.json`. Keys are **leaf slugs** (`<family>/<leaf>`). Canonical schema (used by tasks/implement too):

   ```json
   {
     "schema_version": 2,
     "concepts": {
       "<family>/<leaf>": {
         "understanding": "unknown|shaky|solid",
         "implementation": "unproven|emerging|proven",
         "last_quiz": {
           "feature": "<feature-dir>", "date": "YYYY-MM-DD",
           "result": "correct|incorrect", "confidence": "sure|unsure",
           "classification": "informed|guessed|misinformed|uninformed",
           "generation": "can-produce|partial|cannot|not-asked"
         },
         "contributions": 0,
         "memory": {
           "stability_days": 3,
           "last_practiced": "YYYY-MM-DD",
           "last_practiced_feature": "<feature-dir>",
           "reps": 1
         },
         "history": [
           {"feature": "<feature-dir>", "date": "YYYY-MM-DD", "source": "quiz|contribution|migration|review", "result": "…"}
         ],
         "last_updated": "YYYY-MM-DD"
       }
     }
   }
   ```

   The `memory` block is the **spaced-repetition state** (FSRS-lite, desired retention 0.9). It is `null`/absent until the leaf is first *consolidated* (a passed quiz raising `understanding` to `solid`, or a completed contribution). `stability_days` is the current review interval; `reps` counts spaced consolidations; `last_practiced_feature` is the feature dir at the last consolidation (its numeric prefix is the feature index, used for the hybrid clock).

   **Backward-compat / migration (run once, idempotent)** — before reading, inspect `schema_version`:
   - Absent file → create `{"schema_version": 2, "concepts": {}}`.
   - `schema_version` absent or `1` (old flat `level`/`quiz_correct` format) → **archive and restart fresh at leaf level**: move the entire old object under `_archived_v1`, then write `{"schema_version": 2, "concepts": {}, "_archived_v1": {…old…}}`. Rationale: old `understanding` is recognition-only (the signal this redesign distrusts), and a coarse `level` cannot be honestly split across leaves. Real coding evidence (`contributions`/`proficient`) is preserved in the archive; if the user knows a past contribution proves a specific leaf, they may hand-credit it. Note the migration in the report.
   - `schema_version: 2` → read normally. A v2 leaf with **no `memory` block** (written before spaced repetition existed) is fine: leave it absent and initialize it on the next consolidation (do not retro-date practice). This is additive — no archive needed.
   - Treat any leaf absent from the profile as first encounter (`understanding: unknown`, `implementation: unproven`, no `memory`).

   **4b-bis. Compute retention status and partition the leaves** (spaced repetition — learning a thing once is not acquiring it; mastery decays without spaced practice). For every leaf the feature touches that already has a `memory` block, derive a status from two clocks (the **hybrid** basis — whichever fires first):
   - **Calendar clock**: `days_elapsed = today − memory.last_practiced`. With desired retention fixed at 0.9, retrievability crosses 0.9 exactly when `days_elapsed = stability_days`, so the leaf is **due** when `days_elapsed ≥ memory.stability_days`. (No exponential to compute: the interval *is* `stability_days`.)
   - **Feature clock**: `features_elapsed = (numeric prefix of current feature dir) − (numeric prefix of memory.last_practiced_feature)`. The leaf is **due** when `features_elapsed ≥ 3` (FEATURE_DUE_THRESHOLD). If a prefix is unparseable, use the calendar clock alone.

   Classify each touched leaf:
   - **`fresh`** — has a `memory` block and is **not** due on either clock → trust the profile, do **not** re-quiz it. This is what keeps the budget constant as the profile grows.
   - **`due`** — has a `memory` block and is due on at least one clock → must be re-surfaced for a light review even though it was once mastered.
   - **`new`** — no `memory` block (never consolidated) → assess normally.

   Then build the **assessment set (≤3-6 leaves, see 4a.4)** from `new` + `due` leaves only, prioritising: `misinformed`-flagged > most-overdue `due` (largest `days_elapsed − stability_days`, or largest `features_elapsed`) > `new` at `implementation: unproven`. Cap `due` reviews at **3 per run** so resurfacing never floods a feature; any remaining `due` leaves roll to the next feature (still flagged in the artifact). `fresh` leaves are listed in the artifact with their status but are not quizzed.

   **4c. Quiz the assessment set** (ONE leaf at a time, native multiple-choice tool such as `AskUserQuestion` when available; otherwise Markdown tables):
   - **Applied, not trivia**: each question tests application of the leaf (what-breaks-if / spot-the-bug / order-the-steps / which-implementation-is-correct-and-why), grounded in this feature's artifacts. **3-4 plausible options, exactly one correct**, distractors are realistic misconceptions. Do NOT reveal the answer before the user picks.
   - **Randomize the correct option's position.** Do NOT default to putting the right answer first (option A) — that is predictable and lets the user pass by pattern, not knowledge. Place the correct answer in a different, effectively random slot each question; across a quiz the correct position should be roughly uniform (not always first, not always last).
   - **Certainty-Based Marking**: immediately after each answer, ask the user's confidence — `Sure` / `Unsure` (one tap). This classifies the response: correct+sure = `informed`, correct+unsure = `guessed`, incorrect+sure = `misinformed`, incorrect+unsure = `uninformed`.
   - **Generation question (only for leaves at `implementation: unproven`)**: one short free-text prompt — "in one line / pseudo-code, how would you approach it?" Grade it `can-produce` (coherent approach) / `partial` / `cannot`. This is the earliest procedural signal.
   - **After each answer** give brief `★ Insight` feedback (correct → reinforce WHY + one consequence; incorrect → correct answer + explanation + artifact pointer). Never shame a wrong answer.

   **4d. Update the two axes** (per leaf; the quiz NEVER touches `implementation`):
   - `understanding` (max ±1 step): `informed` → toward `solid`; `guessed` → **unchanged** (a lucky recognition is not understanding); `misinformed` → `shaky` and flag the leaf for a worked example next (dangerous overconfidence); `uninformed` → `shaky`/`unknown`, no penalty.
   - `implementation`: only the **generation** signal may move it here, softly — `can-produce` → `unproven` becomes `emerging` (this lets tasks pick `[YOU]` instead of `[YOU:guided]` on a simple task); `partial`/`cannot` → stay `unproven`. Full `proven` is earned only by a completed contribution in `__SPECKIT_COMMAND_IMPLEMENT__`.
   - **Spaced-repetition `memory` update** (FSRS-lite):
     - A quiz that **consolidates** the leaf (an `informed` answer keeping/raising `understanding` to `solid`) is a successful spaced rep: if there is no `memory` block, create one with `stability_days: 3`, `reps: 1`; if there is one and the leaf was **`due`**, grow it — `stability_days ×= 2.5` (GROWTH_FACTOR), `reps += 1`. Always set `last_practiced` = today and `last_practiced_feature` = current feature dir.
     - A **`due` leaf that lapses** (`misinformed`/`uninformed` on review) resets `stability_days` to 3 (re-learn from a short interval); the `understanding` demotion above still applies.
     - Reviewing a `fresh` leaf early (not due) does NOT grow stability — only on-or-after-due reps count, to avoid interval inflation. (You normally won't, since `fresh` leaves aren't quizzed.)
   - Record `last_quiz`, append a `history` entry (`source: "quiz"`, or `source: "review"` when the leaf was `due`), set `last_updated`, write the profile back.

   **4e. Write the assessment artifact** `FEATURE_DIR/skill-assessment.md` (grouped by family) so tasks/implement can read it:

   ```markdown
   # Skill Assessment: [FEATURE NAME]
   **Date**: YYYY-MM-DD · **Mode**: production|learning

   ## [family]
   | Leaf | Understanding | Implementation | Retention | Generation | Recommended on-ramp |
   |------|---------------|----------------|-----------|------------|---------------------|
   | observability/structured-logging | solid | proven | fresh | n/a | [AGENT] (mastered) |
   | observability/span-instrumentation | shaky | unproven | new | partial | [YOU:guided] simplest task (on-ramp) |
   | config/layered-sources | solid | proven | **due** | n/a | refresher rung (spaced review) |
   ```

   > Ownership is gated on `implementation`; `understanding` only sets how much the agent explains. The **Retention** column (`new`/`fresh`/`due`) tells `__SPECKIT_COMMAND_TASKS__` which leaves need a refresher rung: a `due` leaf, even if `proven`, gets one re-practice task to reconsolidate it. Final per-task mode is set by `__SPECKIT_COMMAND_TASKS__` crossing `implementation` level with task complexity under the active mode.

   - **If the feature exercises no leaf with real learning value**, say so in one line and skip the quiz (still write a minimal assessment noting "no assessed competencies").
   - **Formative, not blocking**: if an answer reveals the user disagrees with a recorded design decision, offer to revise the plan and re-evaluate the Constitution Check — but never halt over a wrong answer.
   - End with a short tally, e.g. `Assessment: 4 leaves — understanding 2 solid/1 shaky/1 unknown; implementation 1 proven/3 unproven; retention 1 due (config/layered-sources, refresher queued); tree refreshed; profile updated.`

5. **Stop and report**: Command ends after Phase 2 planning. Report branch, IMPL_PLAN path, generated artifacts, and the skill-assessment summary.

6. **Check for extension hooks**: After reporting, check if `.specify/extensions.yml` exists in the project root.
   - If it exists, read it and look for entries under the `hooks.after_plan` key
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

## Phases

### Phase 0: Outline & Research

**Reality Grounding** (pair-speckit — probe external reality *before* designing against it): code, specs and plans are not reality, and documented shapes drift from observed ones. A wrong assumption about an external dependency here propagates into `contracts/`, `data-model.md`, the knowledge tree and the quiz, so resolve it by **observation**, not from memory or docs. The agent always performs the probe (it is read-only and deterministic); the user learns from the findings.

- **0a. Gate — does this feature touch an external reality?** A reality is anything the feature must conform to but does not itself define: an API/service to call, a site/source to scrape, existing data/schema to build on, a third-party SDK whose runtime behavior matters. If none → state "No external reality to ground" in one line and skip to step 1 below. Otherwise list each dependency as a `<dependency-slug>`.

- **0b. Reuse what's already grounded** (cache, like the knowledge tree). Read `.specify/reality-probes.json` (create `{"schema_version": 1, "probes": {}}` if missing):

  ```json
  {
    "schema_version": 1,
    "probes": {
      "<dependency-slug>": {
        "kind": "api|scrape|data|sdk",
        "target": "base URL | db:table | page URL | package@version",
        "probed_at": "YYYY-MM-DD",
        "probed_feature": "<feature-dir>",
        "access": "read-only|mutating-consented|none",
        "verdict": "confirmed|diverged|unverified",
        "observation": "one line: the real facts observed",
        "evidence": ["<feature-dir>/probes/<file>"],
        "sources": ["doc URL the assumption came from"]
      }
    }
  }
  ```

  Reuse an existing probe whose `target` and scope still cover what THIS feature needs — no re-probe, no calls. Re-probe only when the feature relies on facts the recorded `observation` does not cover, or the dependency is volatile and `probed_at` predates the current feature by a wide margin.

- **0c. Probe each new/stale dependency — read-only, time-boxed (a spike, not the feature).** Never mutate external state; a probe that must write requires explicit user consent first. Build the thinnest probe that answers "is reality as assumed?". Per kind:
  - **API**: prefer schema introspection (OpenAPI / GraphQL); verify auth actually works with ONE authenticated read call; capture the *observed* response shape (not the documented one), status/error envelope, pagination mechanism, rate-limit headers, and which fields are actually null.
  - **Scrape**: fetch the real page; determine static-HTML vs JS-rendered (is the data in the initial HTML?); pick selectors that survive change (semantic tags / relative XPath, never auto-generated class names); check pagination and robots.txt / ToS; record the selectors that matched and sample extracted values.
  - **Existing data**: profile it — dimensions, types, central tendency / spread / extrema, null rate, duplicates, cardinality, encoding; sample the tails and nulls, not just the happy path; verify the assumed key is actually unique and assumed joins actually join.
  - **SDK/lib**: pin the real installed version; confirm the actual signature/behavior of the calls the feature relies on (via context7 or a minimal runnable snippet), not the remembered API.

- **0d. Record evidence (scrub secrets first).** Save raw samples / snapshots / profiles under `FEATURE_DIR/probes/` and reference them. **Strip credentials, tokens and PII before writing anything to the repo** — recorded responses otherwise leak secrets in plaintext. For each dependency, write a "Reality Probes" entry into `research.md`:

  ```text
  ### Reality Probe — <dependency>
  - **Assumption**: what the plan needs to be true
  - **Probe**: what was done (read-only) + access method
  - **Observation**: the real facts (schema / sample / profile) + evidence path
  - **Verdict**: CONFIRMED | DIVERGED (assumption was wrong → corrected) | UNVERIFIED (no access)
  - **Impact**: what this changes in contracts / data-model / scope
  ```

  Update `.specify/reality-probes.json` with each probe.

- **0e. Handle the verdicts (formative, never silently proceed):**
  - **CONFIRMED** → proceed; the observation is the source of truth for Phase 1.
  - **DIVERGED** → the assumption was wrong: correct the Technical Context / scope before Phase 1 and surface it as a high-signal `★ Insight` (if it touches a tracked competency, note it for the knowledge tree in step 4). If it contradicts the spec, offer to revise the spec — formative, not blocking.
  - **UNVERIFIED (no access)** → say so explicitly; do NOT treat the assumption as settled — record it as a `NEEDS CLARIFICATION` / risk that Phase 1 and `__SPECKIT_COMMAND_TASKS__` must carry forward (mirrors the no-web research fallback).

  The Skill Assessment (Outline step 4) runs after this, so the knowledge tree and quiz rest on observed facts — a question about a field's nullability or an API error path is only honest once observed.

1. **Extract unknowns from Technical Context** above:
   - For each NEEDS CLARIFICATION → research task
   - For each dependency → best practices task
   - For each integration → patterns task

2. **Generate and dispatch research agents**:

   ```text
   For each unknown in Technical Context:
     Task: "Research {unknown} for {feature context}"
   For each technology choice:
     Task: "Find best practices for {tech} in {domain}"
   ```

3. **Consolidate findings** in `research.md` using format:
   - Decision: [what was chosen]
   - Rationale: [why chosen]
   - Alternatives considered: [what else evaluated]

**Output**: research.md with all NEEDS CLARIFICATION resolved

### Phase 1: Design & Contracts

**Prerequisites:** `research.md` complete

1. **Extract entities from feature spec** → `data-model.md`:
   - Entity name, fields, relationships
   - Validation rules from requirements
   - State transitions if applicable
   - **Derive from Reality Probe observations, not assumptions**: where a Phase 0 Observation exists (existing-data profile, API response), the model MUST match the observed types / nullability / cardinality; annotate any field that is only assumed (UNVERIFIED) as provisional

2. **Define interface contracts** (if project has external interfaces) → `/contracts/`:
   - Identify what interfaces the project exposes to users or other systems
   - Document the contract format appropriate for the project type
   - Examples: public APIs for libraries, command schemas for CLI tools, endpoints for web services, grammars for parsers, UI contracts for applications
   - Skip if project is purely internal (build scripts, one-off tools, etc.)
   - For any contract facing a **probed** dependency, derive it from the *observed* request/response shape (Phase 0 Reality Probe), not the documented one; if the verdict was DIVERGED the corrected shape wins; if UNVERIFIED, mark the contract provisional

3. **Agent context update**:
   - Update the plan reference between the `<!-- SPECKIT START -->` and `<!-- SPECKIT END -->` markers in `__CONTEXT_FILE__` to point to the plan file created in step 1 (the IMPL_PLAN path)

**Output**: data-model.md, /contracts/*, quickstart.md, updated agent context file

## Key rules

- Use absolute paths for filesystem operations; use project-relative paths for references in documentation and agent context files
- ERROR on gate failures or unresolved clarifications
