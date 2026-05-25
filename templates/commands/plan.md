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
   - Phase 0: Generate research.md (resolve all NEEDS CLARIFICATION)
   - Phase 1: Generate data-model.md, contracts/, quickstart.md
   - Phase 1: Update agent context by running the agent script
   - Re-evaluate Constitution Check post-design

4. **Skill Assessment** (pair-speckit adaptive learning): After the design artifacts exist (research.md, data-model.md, contracts/, quickstart.md) and before reporting, run a short per-concept quiz that measures how well the user masters the technical concepts THIS feature relies on.

   **First, ensure the learning mode is resolved**: read `.specify/pair-speckit.json`. If it is missing or invalid, ask the user to choose `production` (velocity first, agent does what you've mastered) vs `learning` (you code more to learn, even at the cost of velocity) — use a native multiple-choice tool when available — then persist `{"schema_version": 1, "learning_mode": "<choice>"}`. This setting is read by `__SPECKIT_COMMAND_TASKS__` to pick the ownership matrix.
 The result decides, in `__SPECKIT_COMMAND_TASKS__`, which work the agent generates and which the user codes — so the user keeps learning without getting blocked. This assessment is **diagnostic and never blocks** the workflow.

   The model is grounded in the Zone of Proximal Development and the expertise-reversal effect: novices learn from worked examples (watching), intermediates from guided completion, and the proficient from solving alone. Support fades as mastery grows.

   **4a. Identify key concepts**: From the plan + artifacts, extract **3-6 distinct technical concepts** this feature exercises (e.g. `jwt-auth`, `password-hashing`, `sql-transactions`, `async-concurrency`, `rest-pagination`, `state-machine`). Use short kebab-case slugs. Prefer concepts that map to real implementation tasks.

   **4b. Load the learner profile**: Read `.specify/learner-profile.json` if it exists (it carries levels earned on previous features). Schema (canonical — used by tasks/implement too):

   ```json
   {
     "schema_version": 1,
     "concepts": {
       "<concept-slug>": {
         "level": "novice|intermediate|proficient",
         "quiz_correct": false,
         "contributions": 0,
         "history": [
           {"feature": "<feature-dir-name>", "date": "YYYY-MM-DD", "source": "quiz|contribution", "result": "correct|incorrect|completed"}
         ],
         "last_updated": "YYYY-MM-DD"
       }
     }
   }
   ```

   If the file does not exist, create it with `{"schema_version": 1, "concepts": {}}`. Treat concepts absent from the profile as **novice** (first encounter).

   **4c. Quiz one question per concept** (ONE at a time):
   - Each question tests genuine understanding of the concept (why/what-if/trade-off), not trivia, and is grounded in this feature's artifacts where possible.
   - **3-4 plausible options, exactly one correct.** Distractors are realistic misconceptions or rejected alternatives, never absurd.
   - **Do NOT reveal the answer before the user picks.**
   - **Rendering**: if you have a native multiple-choice question tool (e.g. Claude Code's `AskUserQuestion`), use it (you may batch the concept questions there). Otherwise render Markdown tables, one question at a time:

     ```markdown
     **[concept-slug]**: [question]

     | Option | Answer |
     |--------|--------|
     | A | [option A] |
     | B | [option B] |
     | C | [option C] |

     _Reply with the option letter._
     ```

   - **After each answer** give brief feedback with a `★ Insight` (correct → reinforce WHY + one consequence; incorrect → give the correct answer, explain, point to the artifact). Clear misunderstandings before moving on. Never shame a wrong answer.

   **4d. Update levels** (apply per concept, max ±1 step per quiz):
   - First encounter (not in profile): correct → `intermediate`; incorrect → `novice`.
   - `novice` + correct → `intermediate`; `novice` + incorrect → `novice`.
   - `intermediate` + correct → `proficient` *candidate* (set `quiz_correct: true`; full `proficient` is confirmed only once a `[YOU]`/`[YOU:guided]` contribution on this concept succeeds in implement); `intermediate` + incorrect → `intermediate`.
   - `proficient` + incorrect → `intermediate` (regression by one step); `proficient` + correct → `proficient`.
   - Append a `history` entry (`source: "quiz"`) and set `last_updated`. Write `.specify/learner-profile.json` back.

   **4e. Write the assessment artifact** `FEATURE_DIR/skill-assessment.md` so tasks/implement can read it:

   ```markdown
   # Skill Assessment: [FEATURE NAME]
   **Date**: YYYY-MM-DD

   | Concept | Level | Quiz | Recommended default mode |
   |---------|-------|------|--------------------------|
   | jwt-auth | novice | ✗ | [AGENT] worked example (watch + learn) |
   | sql-transactions | intermediate | ✓ | [YOU:guided] completion |
   | rest-pagination | proficient | ✓ | [YOU] autonomous |

   > Modes: [AGENT] = agent codes and explains (worked example) · [YOU:guided] = agent prepares, you fill the core · [YOU] = you code it solo. Final per-task mode is set by /speckit-tasks crossing concept level with task complexity.
   ```

   - **If the feature exercises no concept with real learning value**, say so in one line and skip the quiz (still write a minimal assessment noting "no assessed concepts").
   - **Formative, not blocking**: if an answer reveals the user disagrees with a recorded design decision, offer to revise the plan and re-evaluate the Constitution Check — but never halt over a wrong answer.
   - End with a short tally, e.g. `Assessment: 4 concepts — 2 [AGENT], 1 [YOU:guided], 1 [YOU]; profile updated.`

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

2. **Define interface contracts** (if project has external interfaces) → `/contracts/`:
   - Identify what interfaces the project exposes to users or other systems
   - Document the contract format appropriate for the project type
   - Examples: public APIs for libraries, command schemas for CLI tools, endpoints for web services, grammars for parsers, UI contracts for applications
   - Skip if project is purely internal (build scripts, one-off tools, etc.)

3. **Agent context update**:
   - Update the plan reference between the `<!-- SPECKIT START -->` and `<!-- SPECKIT END -->` markers in `__CONTEXT_FILE__` to point to the plan file created in step 1 (the IMPL_PLAN path)

**Output**: data-model.md, /contracts/*, quickstart.md, updated agent context file

## Key rules

- Use absolute paths for filesystem operations; use project-relative paths for references in documentation and agent context files
- ERROR on gate failures or unresolved clarifications
