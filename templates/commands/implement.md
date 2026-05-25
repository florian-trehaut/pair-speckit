---
description: Execute the implementation plan by processing and executing all tasks defined in tasks.md
scripts:
  sh: scripts/bash/check-prerequisites.sh --json --require-tasks --include-tasks
  ps: scripts/powershell/check-prerequisites.ps1 -Json -RequireTasks -IncludeTasks
---

## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty).

## Pre-Execution Checks

**Check for extension hooks (before implementation)**:
- Check if `.specify/extensions.yml` exists in the project root.
- If it exists, read it and look for entries under the `hooks.before_implement` key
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

1. Run `{SCRIPT}` from repo root and parse FEATURE_DIR and AVAILABLE_DOCS list. All paths must be absolute. For single quotes in args like "I'm Groot", use escape syntax: e.g 'I'\''m Groot' (or double-quote if possible: "I'm Groot").

2. **Check checklists status** (if FEATURE_DIR/checklists/ exists):
   - Scan all checklist files in the checklists/ directory
   - For each checklist, count:
     - Total items: All lines matching `- [ ]` or `- [X]` or `- [x]`
     - Completed items: Lines matching `- [X]` or `- [x]`
     - Incomplete items: Lines matching `- [ ]`
   - Create a status table:

     ```text
     | Checklist | Total | Completed | Incomplete | Status |
     |-----------|-------|-----------|------------|--------|
     | ux.md     | 12    | 12        | 0          | ✓ PASS |
     | test.md   | 8     | 5         | 3          | ✗ FAIL |
     | security.md | 6   | 6         | 0          | ✓ PASS |
     ```

   - Calculate overall status:
     - **PASS**: All checklists have 0 incomplete items
     - **FAIL**: One or more checklists have incomplete items

   - **If any checklist is incomplete**:
     - Display the table with incomplete item counts
     - **STOP** and ask: "Some checklists are incomplete. Do you want to proceed with implementation anyway? (yes/no)"
     - Wait for user response before continuing
     - If user says "no" or "wait" or "stop", halt execution
     - If user says "yes" or "proceed" or "continue", proceed to step 3

   - **If all checklists are complete**:
     - Display the table showing all checklists passed
     - Automatically proceed to step 3

3. Load and analyze the implementation context:
   - **REQUIRED**: Read tasks.md for the complete task list and execution plan
   - **REQUIRED**: Read plan.md for tech stack, architecture, and file structure
   - **IF EXISTS**: Read data-model.md for entities and relationships
   - **IF EXISTS**: Read contracts/ for API specifications and test requirements
   - **IF EXISTS**: Read research.md for technical decisions and constraints
   - **IF EXISTS**: Read /memory/constitution.md for governance constraints
   - **IF EXISTS**: Read quickstart.md for integration scenarios

4. **Project Setup Verification**:
   - **REQUIRED**: Create/verify ignore files based on actual project setup:

   **Detection & Creation Logic**:
   - Check if the following command succeeds to determine if the repository is a git repo (create/verify .gitignore if so):

     ```sh
     git rev-parse --git-dir 2>/dev/null
     ```

   - Check if Dockerfile* exists or Docker in plan.md → create/verify .dockerignore
   - Check if .eslintrc* exists → create/verify .eslintignore
   - Check if eslint.config.* exists → ensure the config's `ignores` entries cover required patterns
   - Check if .prettierrc* exists → create/verify .prettierignore
   - Check if .npmrc or package.json exists → create/verify .npmignore (if publishing)
   - Check if terraform files (*.tf) exist → create/verify .terraformignore
   - Check if .helmignore needed (helm charts present) → create/verify .helmignore

   **If ignore file already exists**: Verify it contains essential patterns, append missing critical patterns only
   **If ignore file missing**: Create with full pattern set for detected technology

   **Common Patterns by Technology** (from plan.md tech stack):
   - **Node.js/JavaScript/TypeScript**: `node_modules/`, `dist/`, `build/`, `*.log`, `.env*`
   - **Python**: `__pycache__/`, `*.pyc`, `.venv/`, `venv/`, `dist/`, `*.egg-info/`
   - **Java**: `target/`, `*.class`, `*.jar`, `.gradle/`, `build/`
   - **C#/.NET**: `bin/`, `obj/`, `*.user`, `*.suo`, `packages/`
   - **Go**: `*.exe`, `*.test`, `vendor/`, `*.out`
   - **Ruby**: `.bundle/`, `log/`, `tmp/`, `*.gem`, `vendor/bundle/`
   - **PHP**: `vendor/`, `*.log`, `*.cache`, `*.env`
   - **Rust**: `target/`, `debug/`, `release/`, `*.rs.bk`, `*.rlib`, `*.prof*`, `.idea/`, `*.log`, `.env*`
   - **Kotlin**: `build/`, `out/`, `.gradle/`, `.idea/`, `*.class`, `*.jar`, `*.iml`, `*.log`, `.env*`
   - **C++**: `build/`, `bin/`, `obj/`, `out/`, `*.o`, `*.so`, `*.a`, `*.exe`, `*.dll`, `.idea/`, `*.log`, `.env*`
   - **C**: `build/`, `bin/`, `obj/`, `out/`, `*.o`, `*.a`, `*.so`, `*.exe`, `*.dll`, `autom4te.cache/`, `config.status`, `config.log`, `.idea/`, `*.log`, `.env*`
   - **Swift**: `.build/`, `DerivedData/`, `*.swiftpm/`, `Packages/`
   - **R**: `.Rproj.user/`, `.Rhistory`, `.RData`, `.Ruserdata`, `*.Rproj`, `packrat/`, `renv/`
   - **Universal**: `.DS_Store`, `Thumbs.db`, `*.tmp`, `*.swp`, `.vscode/`, `.idea/`

   **Tool-Specific Patterns**:
   - **Docker**: `node_modules/`, `.git/`, `Dockerfile*`, `.dockerignore`, `*.log*`, `.env*`, `coverage/`
   - **ESLint**: `node_modules/`, `dist/`, `build/`, `coverage/`, `*.min.js`
   - **Prettier**: `node_modules/`, `dist/`, `build/`, `coverage/`, `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`
   - **Terraform**: `.terraform/`, `*.tfstate*`, `*.tfvars`, `.terraform.lock.hcl`
   - **Kubernetes/k8s**: `*.secret.yaml`, `secrets/`, `.kube/`, `kubeconfig*`, `*.key`, `*.crt`

5. Parse tasks.md structure and extract:
   - **Task phases**: Setup, Tests, Core, Integration, Polish
   - **Task dependencies**: Sequential vs parallel execution rules
   - **Task details**: ID, description, file paths, parallel markers [P]
   - **Owner mode**: `[AGENT]`, `[YOU:guided]`, or `[YOU]` on each task, plus the `(<family>/<leaf>)` tag (see Adaptive Learning Modes below). If a task has no owner label (e.g. tasks.md predates adaptive ownership), read `FEATURE_DIR/skill-assessment.md` and classify it yourself with the same matrix; if no assessment exists either, treat leaves as `implementation: unproven` (lean toward `[YOU:guided]` on-ramps for simple tasks, `[AGENT]` worked examples otherwise) and say so.
   - **Execution flow**: Order and dependency requirements

### Adaptive Learning Modes (pair-speckit)

This project teaches while it builds, with scaffolding that fades as mastery grows. Each task's owner mode decides how it is implemented:

- **`[AGENT]` (worked example)**: You implement it. If the task's leaf has `understanding` shaky/unknown (tag present), implement it as a **worked example**: code it AND narrate the key choices with a `★ Insight` block so the user learns by watching. For pure boilerplate/config/tooling with no leaf tag, just implement it normally.

- **`[YOU:guided]` (guided completion)**: A scaffolded contribution. Do NOT write the core yourself. Instead:
  1. Create/open the file and build ALL surrounding context (imports, types, neighboring code), and implement the hard/peripheral parts yourself.
  2. Leave a precise, well-commented `# TODO(you):` gap for the **accessible core** (≈5-10 lines) — the part within reach of the user's current level.
  3. Add a `★ Insight` explaining what to do and the trade-offs to weigh.
  4. **STOP and hand control to the user**; wait for their input.
  5. Review their code briefly (correctness, edge cases), offer one optional improvement insight, then run the **production-quality pass** below before continuing. Never silently rewrite the *logic* of their contribution.

- **`[YOU]` (autonomous)**: The user implements it solo. Provide the task, the target file, and minimal context (no worked solution). Add at most a one-line pointer if truly needed. **STOP and wait.** When they are done, review lightly, run the **production-quality pass** below, then continue.

Never batch past a `[YOU]` or `[YOU:guided]` task: stop at each one and wait for the user's contribution before marking it done. If several are independent you may prepare them together, but still pause for each.

**Production-quality pass (after every `[YOU]` / `[YOU:guided]` contribution).** The user's code is now correct, but exercise code is not production code. Once their contribution works and you have reviewed it, do a cleanup pass on that file so what lands in the repo matches the project's standards:

- **Strip the scaffolding**: remove the `# TODO(you):` markers, any `★ Insight` teaching comments, and stray debugging/exploration comments left from the exercise. Production comments explain *why*, never *what was learned*.
- **Rename for clarity**: align variables, functions, and types with the project's existing naming conventions and the neighboring code.
- **Restructure if needed**: extract a helper, collapse duplication, fix ordering/error handling, apply the formatter/linter — whatever the rest of the codebase would expect of this file.
- **Preserve their approach**: keep the algorithm and design *they* chose. This pass hardens their solution; it does not replace it with yours. If their approach is genuinely unworkable for production, say so explicitly and discuss it rather than silently swapping it out.
- **Make the pass visible**: state in one or two lines what you changed and why (e.g. "Production pass: removed the TODO scaffold, renamed `tmp` → `pendingSpans`, extracted `flushBatch()` to match the exporter pattern."). The gap between "it works" and "it ships" is itself part of the learning — surface it, don't hide it.

6. Execute implementation following the task plan:
   - **Phase-by-phase execution**: Complete each phase before moving to the next
   - **Respect dependencies**: Run sequential tasks in order, parallel tasks [P] can run together  
   - **Follow TDD approach**: Execute test tasks before their corresponding implementation tasks
   - **Honor owner modes**: Implement `[AGENT]` tasks (as worked examples when the leaf's understanding is shaky/unknown); for `[YOU:guided]`/`[YOU]` tasks, prepare and pause per the Adaptive Learning Modes above
   - **File-based coordination**: Tasks affecting the same files must run sequentially
   - **Validation checkpoints**: Verify each phase completion before proceeding

7. Implementation execution rules:
   - **Setup first**: Initialize project structure, dependencies, configuration (`[AGENT]`)
   - **Tests before code**: If you need to write tests for contracts, entities, and integration scenarios
   - **Core development**: Implement models, services, CLI commands, endpoints — but hand `[YOU:guided]`/`[YOU]` tasks to the user per their mode instead of coding them
   - **Integration work**: Database connections, middleware, logging, external services
   - **Polish and validation**: Unit tests, performance optimization, documentation

8. Progress tracking and error handling:
   - Report progress after each completed task
   - Halt execution if any non-parallel task fails
   - For parallel tasks [P], continue with successful tasks, report failed ones
   - Provide clear error messages with context for debugging
   - Suggest next steps if implementation cannot proceed
   - **IMPORTANT** For completed tasks, make sure to mark the task off as [X] in the tasks file.
   - **For `[YOU]`/`[YOU:guided]` tasks**: only mark `[X]` after the user has actually written their contribution AND you have run the production-quality pass on it — never auto-complete it on their behalf, and never leave exercise scaffolding (`# TODO(you):`, `★ Insight` comments) in shipped code.

9. Completion validation:
   - Verify all required tasks are completed
   - Check that implemented features match the original specification
   - Validate that tests pass and coverage meets requirements
   - Confirm the implementation follows the technical plan
   - Report final status with summary of completed work

10. **Update the learner profile** (pair-speckit adaptive learning): After the feature is complete, reward the practice the user actually did so support fades next time. **Writing working code is the ONLY way to advance the `implementation` axis** — this is the procedural signal a quiz can never provide.
   - Read `.specify/learner-profile.json` (schema v2 defined in `__SPECKIT_COMMAND_PLAN__`; if it is still in the old v1 format, archive-and-migrate exactly as `__SPECKIT_COMMAND_PLAN__` specifies before updating). Create it if missing.
   - For each **leaf** that had a `[YOU]` or `[YOU:guided]` task the user **completed successfully** (their code worked, possibly after minor review), advance `implementation` — but mastery requires **spaced repetition**, not a single win (learning a thing once is not acquiring it):
     - `unproven` → `emerging` (first proven contribution on this leaf).
     - `emerging` → `proven` **only if this is a spaced second success** — i.e. the contribution that granted `emerging` was on an *earlier* feature (compare the current feature dir's numeric prefix to `memory.last_practiced_feature`'s). If `emerging` was granted **this same feature**, stay `emerging`; the leaf is consolidated next time it recurs. This is what makes `proven` mean "did it, then did it again later", not "did it once".
     - `proven` → stays `proven`. Then **update the spaced-repetition `memory` block** (FSRS-lite): if absent, create it (`stability_days: 3`, `reps: 1`); if present, grow it when the leaf was `due` for this feature (`stability_days ×= 2.5`, `reps += 1`) — a successful refresher *is* the spaced rep that reconsolidates it. Always set `last_practiced` = today and `last_practiced_feature` = current feature dir.
     - Increment `contributions`, append a `history` entry (`source: "contribution"` — or `source: "review"` if it completed a `due`/refresher task, `result: "completed"`), set `last_updated`. Do NOT touch `understanding` here.
   - Do NOT advance leaves the user struggled with or that you ended up completing for them: leave `implementation` untouched and **reset `memory.stability_days` to 3** (a lapse re-shortens the interval so it resurfaces sooner) for more practice next feature.
   - Report a one-line profile delta, e.g. `Profile: observability/span-instrumentation unproven→emerging; config/layered-sources emerging→proven (spaced 2nd success); auth/token-refresh stability 3→7.5d, rep 2 (implementation axis).` This is how the next feature's tasks shift toward more autonomy.

Note: This command assumes a complete task breakdown exists in tasks.md. If tasks are incomplete or missing, suggest running `__SPECKIT_COMMAND_TASKS__` first to regenerate the task list.

10. **Check for extension hooks**: After completion validation, check if `.specify/extensions.yml` exists in the project root.
    - If it exists, read it and look for entries under the `hooks.after_implement` key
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
