---
description: Bootstrap or refresh the pair-speckit knowledge tree (.specify/knowledge-tree.json) by scanning an existing project's code AND documentation, so adaptive learning works on projects that never used spec-kit, used it partially, or have no feature yet. Catalogs the branches (families + leaves); never estimates your level.
---

## User Input

```text
$ARGUMENTS
```

Treat the input (if any) as a **scope narrower or refresh hint**, e.g. "focus on the backend", "only the payments module", "re-research observability". If empty, scan the whole project.

## Purpose

pair-speckit tracks mastery per **leaf competency** against a project-scoped **knowledge tree** in `.specify/knowledge-tree.json`. Normally that tree grows one feature at a time inside `__SPECKIT_COMMAND_PLAN__`. This command **bootstraps it up front from what already exists**, so the adaptive learning layer has branches to hang assessments on even before the first spec-kit feature.

It builds **branches only** (families + leaves). It does **NOT** estimate your level on any leaf: understanding is earned by an applied quiz and implementation by writing code (both in `__SPECKIT_COMMAND_PLAN__` / `__SPECKIT_COMMAND_IMPLEMENT__`). A catalog of what the project involves is not evidence of what *you* can do — so this command never writes levels into `.specify/learner-profile.json`.

## Outline

1. **Resolve paths**: find the repo root (`git rev-parse --show-toplevel`, else the current directory) and ensure `.specify/` exists (it is created by `specify init`; if it is missing, note that the project may not be initialized and continue, creating `.specify/knowledge-tree.json` anyway).

2. **Scan the project — code AND documentation** (broad, evidence-grounded). Gather evidence of what the project *uses* and what it *intends to build*:
   - **Stack / dependencies**: manifests and lockfiles — `package.json`, `pyproject.toml`/`requirements.txt`, `go.mod`, `Cargo.toml`, `pom.xml`/`build.gradle`, `Gemfile`, `composer.json`, `*.csproj`, etc. — plus infra/config (`Dockerfile`, `docker-compose*`, `*.tf`, k8s manifests, CI config).
   - **Structure**: top-level directories and module layout; representative source files in the main areas (entrypoints, services, domain modules) — read excerpts, do not exhaustively read every file.
   - **Documentation and intent** (do not skip — docs often describe planned, not-yet-built capabilities, and a rich tree should include them): `README*`, `docs/`, design docs, ADRs, roadmaps, `/memory/constitution.md`, and any existing spec-kit artifacts (`specs/*/spec.md`, `plan.md`, `data-model.md`, `research.md`).
   - Honor the `$ARGUMENTS` scope narrower if provided.

3. **Infer concept families** grounded in the evidence — the technical/domain areas this project actually involves or plans (e.g. `observability`, `auth`, `event-sourcing`, `config`, `persistence`, `payments`). Be specific to THIS project; do not emit generic families with no evidence. Tag each family's evidence basis: `code` (implemented), `docs` (documented/planned), or both.

4. **For each family, research and decompose into leaves** (same approach as `__SPECKIT_COMMAND_PLAN__` step 4a). **Online research is REQUIRED — do not decompose a family from memory**, since the whole point is a tree more reliable than the model's intuition:
   - **Search the web** for the canonical decomposition and **anchor on an established framework when one exists** (e.g. SWECOM / SFIA for software-engineering competencies, OWASP for security, the official **library docs** — via context7 when available — for a specific crate/lib/framework). This avoids the "granularity trap": leaves grounded in a recognised taxonomy beat leaves invented on the spot.
   - Break the family into canonical sub-competencies, then **prune to the project context** — keep leaves coherent with the actual stack/scope, mark out-of-scope ones `"relevant": false` so they are never re-researched nor quizzed.
   - Set each leaf's `evidence` to `code` (something already built uses it), `docs` (described/planned but not yet implemented), or `planned`. **Record the family's `sources`** (URLs / framework names) and `researched_at`.
   - **If web tools are unavailable**, say so explicitly, decompose as best you can from library docs / model knowledge, and set `"researched_at": null` so the family is flagged for real research on a later run — never present an unresearched decomposition as authoritative.
   - Unlike the per-feature assessment, there is **no 3-6 leaf cap here** — the tree is a catalog and can be broad; the cap only governs how many leaves a single feature quizzes.

5. **Merge additively into `.specify/knowledge-tree.json`** (idempotent; never destructive). Schema (shared with `__SPECKIT_COMMAND_PLAN__`):

   ```json
   {
     "schema_version": 1,
     "families": {
       "<family-slug>": {
         "researched_at": "YYYY-MM-DD",
         "project_context": "one line: how THIS project uses/plans it (stack + scope)",
         "source": "bootstrap|feature",
         "sources": ["https://…"],
         "leaves": {
           "<leaf-slug>": {"summary": "…", "relevant": true, "evidence": "code|docs|planned", "introduced_feature": null}
         }
       }
     }
   }
   ```

   - Absent file → create `{"schema_version": 1, "families": {}}` first.
   - **Preserve everything already present** (families/leaves added by prior `__SPECKIT_COMMAND_PLAN__` runs, including their `introduced_feature`): only ADD new families/leaves and fill missing fields. Never delete or overwrite a `relevant`/level-bearing entry the user's history depends on.
   - New entries from this command use `"source": "bootstrap"`, `"introduced_feature": null`.
   - On a refresh (`$ARGUMENTS` asks to re-research a family, or a family's leaves clearly no longer match the code), update that family's leaves and `researched_at`, but keep leaves that other features reference.

6. **Do NOT write levels.** Leave `.specify/learner-profile.json` untouched (create it as `{"schema_version": 2, "concepts": {}}` only if you want to ensure it exists, but add NO leaf entries and NO `understanding`/`implementation`/`memory` values). Levels are unknown until the first quiz/contribution on a feature that touches the leaf — that is by design.

7. **Report** (concise):
   - Families discovered (with evidence basis code/docs/both) and leaf counts, e.g. `observability (code): 4 leaves; payments (docs/planned): 3 leaves`.
   - What was **added** vs **already present** (merge summary), and any family **refreshed**.
   - Sources consulted.
   - One explicit line: "No mastery levels were set — the tree catalogs competencies; your level on each leaf is assessed the first time a feature touches it (`__SPECKIT_COMMAND_PLAN__`)."
   - If the project has essentially no code and no informative docs (greenfield): say so and recommend running `__SPECKIT_COMMAND_PLAN__` on the first feature instead (or re-running this command once a constitution / design docs exist).

This command is **diagnostic and non-destructive**: it only reads the project and writes/extends `.specify/knowledge-tree.json`. It never modifies source code, specs, or mastery levels.
