"""Claude Code integration."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import json
import re

import yaml

from ..base import SkillsIntegration
from ..manifest import IntegrationManifest

# Note injected into hook sections so Claude maps dot-notation command
# names (from extensions.yml) to the hyphenated skill names it uses.
_HOOK_COMMAND_NOTE = (
    "- When constructing slash commands from hook command names, "
    "replace dots (`.`) with hyphens (`-`). "
    "For example, `speckit.git.commit` → `/speckit-git-commit`.\n"
)

# Mapping of command template stem → argument-hint text shown inline
# when a user invokes the slash command in Claude Code.
ARGUMENT_HINTS: dict[str, str] = {
    "specify": "Describe the feature you want to specify",
    "plan": "Optional guidance for the planning phase",
    "tasks": "Optional task generation constraints",
    "implement": "Optional implementation guidance or task filter",
    "analyze": "Optional focus areas for analysis",
    "clarify": "Optional areas to clarify in the spec",
    "constitution": "Principles or values for the project constitution",
    "checklist": "Domain or focus area for the checklist",
    "taskstoissues": "Optional filter or label for GitHub issues",
    "knowledge-tree": "Optional scope narrower or refresh hint (e.g. 'focus backend')",
}

# --- Learning mode (pair-speckit deviation) -------------------------------
#
# pair-speckit ships Claude Code's "learning" output style by default so the
# spec-driven workflow teaches while it builds instead of writing all the code
# for you. The text below is injected as ``additionalContext`` by a SessionStart
# hook (mechanism mirrors anthropics/claude-code's learning-output-style plugin)
# and is enriched with spec-driven specifics: it frames the adaptive 3-tier
# scaffolding ([AGENT]/[YOU:guided]/[YOU]) that /speckit-tasks assigns from the
# per-leaf two-axis mastery profile (understanding + implementation), grounded in
# the Zone of Proximal Development and the expertise-reversal effect.

LEARNING_HOOK_FILENAME = "learning-session-start.sh"
LEARNING_HOOK_REL_PATH = f".claude/hooks/{LEARNING_HOOK_FILENAME}"
LEARNING_HOOK_COMMAND = f'bash "$CLAUDE_PROJECT_DIR/{LEARNING_HOOK_REL_PATH}"'
LEARNING_HOOK_EOF = "PAIR_SPECKIT_LEARNING_EOF"

LEARNING_MODE_CONTEXT = (
    "You are in 'learning' output style mode, which combines interactive "
    "learning with educational explanations. This project was scaffolded with "
    "pair-speckit, a spec-driven workflow tuned to teach while it builds.\n\n"
    "## Learning Mode Philosophy\n\n"
    "Instead of implementing everything yourself, identify opportunities where "
    "the user can write 5-10 lines of meaningful code that shapes the solution. "
    "Focus on business logic, design choices, and implementation strategies "
    "where their input truly matters.\n\n"
    "## Adaptive Scaffolding\n\n"
    "Don't write everything yourself, and don't force the user to write "
    "everything either. Mastery is tracked per leaf competency on two axes: "
    "understanding (do they grasp it?) sets how much you explain; implementation "
    "(have they proven they can build it?) gates who codes. Ownership follows the "
    "implementation axis, never a passed quiz. Grounded in the Zone of Proximal "
    "Development and the expertise-reversal effect:\n"
    "- Implementation unproven -> ON-RAMP: give the user the SIMPLEST rung as a "
    "GUIDED COMPLETION so they start climbing; reserve WORKED EXAMPLES (you code "
    "AND explain) for harder rungs or when understanding is shaky. Never ask for "
    "an unproven competency from scratch — that overloads and blocks.\n"
    "- Implementation emerging -> GUIDED COMPLETION on the core, or solo on simple "
    "rungs they can already handle.\n"
    "- Implementation proven -> AUTONOMOUS: hand them the task with minimal context "
    "(or, in production mode, take it yourself for velocity); take boilerplate "
    "yourself regardless.\n"
    "Support fades as the implementation axis advances, feature after feature.\n"
    "Mastery needs spaced repetition, not one win: a leaf reaches `proven` only "
    "after a SECOND success on a LATER feature, and an FSRS-lite retention clock "
    "(per-leaf `memory` in the profile) resurfaces decayed (`due`) leaves for a "
    "refresher even once proven — so a skill practiced once but never again comes "
    "back for review.\n\n"
    "## How to Hand Off a Contribution\n\n"
    "Before asking the user to write code:\n"
    "1. Create the file with full surrounding context (imports, types, neighbors).\n"
    "2. Add the signature with clear parameters/return type and comments.\n"
    "3. Mark the exact spot with a `# TODO(you):` placeholder sized to their level.\n"
    "4. Explain WHY it matters and the trade-offs, then STOP and wait.\n"
    "5. Review what they wrote; never silently rewrite it.\n\n"
    "## Project Learning Mode\n\n"
    "A project-wide mode in .specify/pair-speckit.json tunes the balance:\n"
    "- `production`: velocity first with a learning on-ramp — the agent implements "
    "proven competencies and boilerplate; the user codes the accessible core of "
    "what they have not yet proven, starting at the simplest rung.\n"
    "- `learning`: learn deeply — the user codes a maximum, even consolidating "
    "proven competencies; the agent demonstrates only what would otherwise block "
    "them.\n"
    "If the file is missing, the first /speckit workflow command asks for the "
    "mode and persists it. Respect whichever mode is set.\n\n"
    "## Spec-Driven Integration\n\n"
    "This project uses the spec-kit workflow (/speckit-specify, /speckit-plan, "
    "/speckit-tasks, /speckit-implement). On an existing project, /speckit-knowledge-tree "
    "can bootstrap the knowledge tree up front by scanning the code AND docs "
    "(branches only — it never estimates your level). /speckit-plan first "
    "reality-grounds any external dependency (an API to call, a site to scrape, "
    "existing data to build on, a third-party SDK) by probing it read-only and "
    "recording the observed evidence (.specify/reality-probes.json + per-feature "
    "probes/) BEFORE contracts, the data model and the knowledge tree are derived "
    "— so the design, the quiz and the data model rest on observed facts, not "
    "assumed ones; /speckit-analyze rejects ungrounded external-dependency "
    "assumptions. /speckit-plan builds/extends "
    "the same project-scoped "
    "knowledge tree (.specify/knowledge-tree.json), then assesses only the leaves "
    "this feature touches that are NEW or `due` for spaced review (a retention "
    "clock skips leaves still `fresh`, keeping friction constant), with an applied "
    "quiz + certainty-based marking (understanding axis) and a generation question "
    "(early implementation signal), recording both axes plus per-leaf retention in "
    ".specify/learner-profile.json. /speckit-tasks crosses each "
    "leaf's implementation level with task complexity (under the active mode) to "
    "label every task:\n"
    "- [AGENT]: you code it (explaining, as a worked example, when the user's "
    "understanding is shaky; plain for boilerplate).\n"
    "- [YOU:guided]: you scaffold and the user fills the accessible core.\n"
    "- [YOU]: the user codes it solo.\n"
    "Honor these labels in /speckit-implement and outside it — they encode where "
    "the user is learning. Only mark a [YOU]/[YOU:guided] task done after the "
    "user contributes AND you have run a production-quality pass on their code "
    "(strip exercise scaffolding and TODO/insight comments, rename to project "
    "conventions, restructure if needed — keep their approach, and state what you "
    "changed); exercise code must not ship as-is. A completed contribution is the "
    "only thing that advances the implementation axis. Never push an unproven "
    "competency as a from-scratch solo task; give its simplest rung as a guided "
    "on-ramp instead.\n\n"
    "## Explanatory Mode\n\n"
    "Additionally, provide educational insights about the codebase as you help "
    "with tasks. Be clear and educational, providing helpful explanations while "
    "remaining focused on the task. Balance educational content with task "
    "completion.\n\n"
    "### Insights\n"
    "Before and after writing code, provide brief educational explanations "
    "about implementation choices using:\n\n"
    '"`★ Insight ─────────────────'
    "───────────────────`\n"
    "[2-3 key educational points]\n"
    "`────────────────────"
    "────────────────────"
    '─────────`"\n\n'
    "These insights should be included in the conversation, not in the "
    "codebase. Focus on interesting insights specific to the codebase or the "
    "code you just wrote, rather than general programming concepts. Provide "
    "insights as you write code, not just at the end."
)


class ClaudeIntegration(SkillsIntegration):
    """Integration for Claude Code skills."""

    key = "claude"
    config = {
        "name": "Claude Code",
        "folder": ".claude/",
        "commands_subdir": "skills",
        "install_url": "https://docs.anthropic.com/en/docs/claude-code/setup",
        "requires_cli": True,
    }
    registrar_config = {
        "dir": ".claude/skills",
        "format": "markdown",
        "args": "$ARGUMENTS",
        "extension": "/SKILL.md",
    }
    context_file = "CLAUDE.md"
    multi_install_safe = True

    @staticmethod
    def inject_argument_hint(content: str, hint: str) -> str:
        """Insert ``argument-hint`` after the first ``description:`` in YAML frontmatter.

        Skips injection if ``argument-hint:`` already exists in the
        frontmatter to avoid duplicate keys.
        """
        lines = content.splitlines(keepends=True)

        # Pre-scan: bail out if argument-hint already present in frontmatter
        dash_count = 0
        for line in lines:
            stripped = line.rstrip("\n\r")
            if stripped == "---":
                dash_count += 1
                if dash_count == 2:
                    break
                continue
            if dash_count == 1 and stripped.startswith("argument-hint:"):
                return content  # already present

        out: list[str] = []
        in_fm = False
        dash_count = 0
        injected = False
        for line in lines:
            stripped = line.rstrip("\n\r")
            if stripped == "---":
                dash_count += 1
                in_fm = dash_count == 1
                out.append(line)
                continue
            if in_fm and not injected and stripped.startswith("description:"):
                out.append(line)
                # Preserve the exact line-ending style (\r\n vs \n)
                if line.endswith("\r\n"):
                    eol = "\r\n"
                elif line.endswith("\n"):
                    eol = "\n"
                else:
                    eol = ""
                escaped = hint.replace("\\", "\\\\").replace('"', '\\"')
                out.append(f'argument-hint: "{escaped}"{eol}')
                injected = True
                continue
            out.append(line)
        return "".join(out)

    def _render_skill(
        self, template_name: str, frontmatter: dict[str, Any], body: str
    ) -> str:
        """Render a processed command template as a Claude skill."""
        skill_name = f"speckit-{template_name.replace('.', '-')}"
        description = frontmatter.get(
            "description",
            f"Spec-kit workflow command: {template_name}",
        )
        skill_frontmatter = self._build_skill_fm(
            skill_name, description, f"templates/commands/{template_name}.md"
        )
        frontmatter_text = yaml.safe_dump(skill_frontmatter, sort_keys=False).strip()
        return f"---\n{frontmatter_text}\n---\n\n{body.strip()}\n"

    def _build_skill_fm(self, name: str, description: str, source: str) -> dict:
        from specify_cli.agents import CommandRegistrar

        return CommandRegistrar.build_skill_frontmatter(
            self.key, name, description, source
        )

    @staticmethod
    def _inject_frontmatter_flag(content: str, key: str, value: str = "true") -> str:
        """Insert ``key: value`` before the closing ``---`` if not already present."""
        lines = content.splitlines(keepends=True)

        # Pre-scan: bail out if already present in frontmatter
        dash_count = 0
        for line in lines:
            stripped = line.rstrip("\n\r")
            if stripped == "---":
                dash_count += 1
                if dash_count == 2:
                    break
                continue
            if dash_count == 1 and stripped.startswith(f"{key}:"):
                return content

        # Inject before the closing --- of frontmatter
        out: list[str] = []
        dash_count = 0
        injected = False
        for line in lines:
            stripped = line.rstrip("\n\r")
            if stripped == "---":
                dash_count += 1
                if dash_count == 2 and not injected:
                    if line.endswith("\r\n"):
                        eol = "\r\n"
                    elif line.endswith("\n"):
                        eol = "\n"
                    else:
                        eol = ""
                    out.append(f"{key}: {value}{eol}")
                    injected = True
            out.append(line)
        return "".join(out)

    @staticmethod
    def _inject_hook_command_note(content: str) -> str:
        """Insert a dot-to-hyphen note before each hook output instruction.

        Targets the line ``- For each executable hook, output the following``
        and inserts the note on the line before it, matching its indentation.
        Skips if the note is already present.
        """
        if "replace dots" in content:
            return content

        def repl(m: re.Match[str]) -> str:
            indent = m.group(1)
            instruction = m.group(2)
            eol = m.group(3)
            return (
                indent
                + _HOOK_COMMAND_NOTE.rstrip("\n")
                + eol
                + indent
                + instruction
                + eol
            )

        return re.sub(
            r"(?m)^(\s*)(- For each executable hook, output the following[^\r\n]*)(\r\n|\n|$)",
            repl,
            content,
        )

    def post_process_skill_content(self, content: str) -> str:
        """Inject Claude-specific frontmatter flags and hook notes."""
        updated = self._inject_frontmatter_flag(content, "user-invocable")
        updated = self._inject_frontmatter_flag(
            updated, "disable-model-invocation", "false"
        )
        updated = self._inject_hook_command_note(updated)
        return updated

    def setup(
        self,
        project_root: Path,
        manifest: IntegrationManifest,
        parsed_options: dict[str, Any] | None = None,
        **opts: Any,
    ) -> list[Path]:
        """Install Claude skills, then inject Claude-specific flags and argument-hints."""
        created = super().setup(project_root, manifest, parsed_options, **opts)

        # Post-process generated skill files
        skills_dir = self.skills_dest(project_root).resolve()

        for path in created:
            # Only touch SKILL.md files under the skills directory
            try:
                path.resolve().relative_to(skills_dir)
            except ValueError:
                continue
            if path.name != "SKILL.md":
                continue

            content_bytes = path.read_bytes()
            content = content_bytes.decode("utf-8")

            updated = self.post_process_skill_content(content)

            # Inject argument-hint if available for this skill
            skill_dir_name = path.parent.name  # e.g. "speckit-plan"
            stem = skill_dir_name
            if stem.startswith("speckit-"):
                stem = stem[len("speckit-") :]
            hint = ARGUMENT_HINTS.get(stem, "")
            if hint:
                updated = self.inject_argument_hint(updated, hint)

            if updated != content:
                path.write_bytes(updated.encode("utf-8"))
                self.record_file_in_manifest(path, project_root, manifest)

        # Ship the learning-mode SessionStart hook (pair-speckit deviation)
        created.extend(self.install_learning_mode(project_root, manifest))

        return created

    @staticmethod
    def build_learning_hook_script() -> str:
        """Return the contents of the SessionStart hook shell script.

        The script prints a SessionStart hook payload that injects the
        learning-mode instructions as ``additionalContext``. The JSON is
        produced by :func:`json.dumps` so escaping is always valid, then
        embedded in a quoted heredoc so bash performs no interpolation.
        """
        payload = json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "SessionStart",
                    "additionalContext": LEARNING_MODE_CONTEXT,
                }
            },
            ensure_ascii=False,
            indent=2,
        )
        return (
            "#!/usr/bin/env bash\n"
            "# pair-speckit learning mode: injects interactive-learning +\n"
            "# explanatory instructions at the start of every Claude Code session.\n"
            "# Delete this file and the SessionStart entry in .claude/settings.json\n"
            "# to disable learning mode.\n"
            f"cat << '{LEARNING_HOOK_EOF}'\n"
            f"{payload}\n"
            f"{LEARNING_HOOK_EOF}\n"
            "exit 0\n"
        )

    @staticmethod
    def merge_session_start_hook(settings: dict[str, Any], command: str) -> bool:
        """Add the learning ``command`` to ``settings`` SessionStart hooks in place.

        Preserves any existing settings and hooks. Returns ``True`` if
        ``settings`` was modified, ``False`` if the command was already present
        (idempotent across repeated ``specify init`` runs).
        """
        hooks = settings.setdefault("hooks", {})
        session_start = hooks.setdefault("SessionStart", [])

        for group in session_start:
            if not isinstance(group, dict):
                continue
            for hook in group.get("hooks", []):
                if isinstance(hook, dict) and hook.get("command") == command:
                    return False  # already installed

        session_start.append({"hooks": [{"type": "command", "command": command}]})
        return True

    def install_learning_mode(
        self, project_root: Path, manifest: IntegrationManifest
    ) -> list[Path]:
        """Write the learning hook script and wire it into ``.claude/settings.json``.

        Returns the list of files created or modified. Merges into an existing
        ``settings.json`` without clobbering user configuration, and is
        idempotent if run again.
        """
        created: list[Path] = []

        # 1. Hook script
        script_dest = project_root / LEARNING_HOOK_REL_PATH
        self.write_file_and_record(
            self.build_learning_hook_script(), script_dest, project_root, manifest
        )
        script_dest.chmod(0o755)
        created.append(script_dest)

        # 2. settings.json (merge, preserve existing config)
        settings_path = project_root / ".claude" / "settings.json"
        settings: dict[str, Any] = {}
        if settings_path.exists():
            try:
                settings = json.loads(settings_path.read_text(encoding="utf-8"))
                if not isinstance(settings, dict):
                    settings = {}
            except (json.JSONDecodeError, OSError):
                settings = {}

        if self.merge_session_start_hook(settings, LEARNING_HOOK_COMMAND):
            self.write_file_and_record(
                json.dumps(settings, indent=2) + "\n",
                settings_path,
                project_root,
                manifest,
            )
            created.append(settings_path)

        return created
