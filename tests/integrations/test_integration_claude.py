"""Tests for ClaudeIntegration."""

import codecs
import json
import os
from unittest.mock import patch

import yaml

from specify_cli.integrations import INTEGRATION_REGISTRY, get_integration
from specify_cli.integrations.base import IntegrationBase
from specify_cli.integrations.claude import ARGUMENT_HINTS
from specify_cli.integrations.manifest import IntegrationManifest


class TestClaudeIntegration:
    def test_registered(self):
        assert "claude" in INTEGRATION_REGISTRY
        assert get_integration("claude") is not None

    def test_is_base_integration(self):
        assert isinstance(get_integration("claude"), IntegrationBase)

    def test_config_uses_skills(self):
        integration = get_integration("claude")
        assert integration.config["folder"] == ".claude/"
        assert integration.config["commands_subdir"] == "skills"

    def test_registrar_config_uses_skill_layout(self):
        integration = get_integration("claude")
        assert integration.registrar_config["dir"] == ".claude/skills"
        assert integration.registrar_config["format"] == "markdown"
        assert integration.registrar_config["args"] == "$ARGUMENTS"
        assert integration.registrar_config["extension"] == "/SKILL.md"

    def test_context_file(self):
        integration = get_integration("claude")
        assert integration.context_file == "CLAUDE.md"

    def test_setup_creates_skill_files(self, tmp_path):
        integration = get_integration("claude")
        manifest = IntegrationManifest("claude", tmp_path)
        created = integration.setup(tmp_path, manifest, script_type="sh")

        skill_files = [path for path in created if path.name == "SKILL.md"]
        assert skill_files

        skills_dir = tmp_path / ".claude" / "skills"
        assert skills_dir.is_dir()

        plan_skill = skills_dir / "speckit-plan" / "SKILL.md"
        assert plan_skill.exists()

        content = plan_skill.read_text(encoding="utf-8")
        assert "{SCRIPT}" not in content
        assert "{ARGS}" not in content
        assert "__AGENT__" not in content
        assert "__SPECKIT_COMMAND_" not in content, "unprocessed __SPECKIT_COMMAND_*__"
        assert "/speckit." not in content, (
            "skills agent must use /speckit-<name> not /speckit.<name>"
        )

        parts = content.split("---", 2)
        parsed = yaml.safe_load(parts[1])
        assert parsed["name"] == "speckit-plan"
        assert parsed["user-invocable"] is True
        assert parsed["disable-model-invocation"] is False
        assert parsed["metadata"]["source"] == "templates/commands/plan.md"

    def test_setup_upserts_context_section(self, tmp_path):
        integration = get_integration("claude")
        manifest = IntegrationManifest("claude", tmp_path)
        integration.setup(tmp_path, manifest, script_type="sh")

        ctx_path = tmp_path / integration.context_file
        assert ctx_path.exists()
        content = ctx_path.read_text(encoding="utf-8")
        assert "<!-- SPECKIT START -->" in content
        assert "<!-- SPECKIT END -->" in content
        assert "read the current plan" in content

    def test_upsert_context_section_strips_bom(self, tmp_path):
        """Existing context file with UTF-8 BOM must be cleaned up on upsert."""
        integration = get_integration("claude")
        ctx_path = tmp_path / integration.context_file

        # Write a file that starts with a UTF-8 BOM (as the old PowerShell script did)
        bom = codecs.BOM_UTF8
        ctx_path.write_bytes(bom + b"# CLAUDE.md\n\nSome existing content.\n")

        integration.upsert_context_section(tmp_path)

        result = ctx_path.read_bytes()
        assert not result.startswith(bom), "BOM must be stripped after upsert"
        content = result.decode("utf-8")
        assert "<!-- SPECKIT START -->" in content
        assert "Some existing content." in content

    def test_remove_context_section_strips_bom(self, tmp_path):
        """remove_context_section must clean BOM from context file on Windows-authored files."""
        integration = get_integration("claude")
        ctx_path = tmp_path / integration.context_file

        marker_content = (
            "# CLAUDE.md\n\n"
            "<!-- SPECKIT START -->\n"
            "For additional context about technologies to be used, project structure,\n"
            "shell commands, and other important information, read the current plan\n"
            "<!-- SPECKIT END -->\n"
        )
        ctx_path.write_bytes(codecs.BOM_UTF8 + marker_content.encode("utf-8"))

        result = integration.remove_context_section(tmp_path)

        assert result is True
        assert ctx_path.exists(), "File should exist (non-empty content remains)"
        remaining = ctx_path.read_bytes()
        assert not remaining.startswith(codecs.BOM_UTF8), (
            "BOM must be stripped after remove"
        )
        assert b"<!-- SPECKIT" not in remaining
        assert b"# CLAUDE.md" in remaining

    def test_ai_flag_auto_promotes_and_enables_skills(self, tmp_path):
        from typer.testing import CliRunner
        from specify_cli import app

        project = tmp_path / "claude-promote"
        project.mkdir()
        old_cwd = os.getcwd()
        try:
            os.chdir(project)
            runner = CliRunner()
            result = runner.invoke(
                app,
                [
                    "init",
                    "--here",
                    "--ai",
                    "claude",
                    "--script",
                    "sh",
                    "--no-git",
                    "--ignore-agent-tools",
                ],
                catch_exceptions=False,
            )
        finally:
            os.chdir(old_cwd)

        assert result.exit_code == 0, result.output
        assert (project / ".claude" / "skills" / "speckit-plan" / "SKILL.md").exists()
        assert not (project / ".claude" / "commands").exists()

        init_options = json.loads(
            (project / ".specify" / "init-options.json").read_text(encoding="utf-8")
        )
        assert init_options["ai"] == "claude"
        assert init_options["ai_skills"] is True
        assert init_options["integration"] == "claude"

    def test_integration_flag_creates_skill_files(self, tmp_path):
        from typer.testing import CliRunner
        from specify_cli import app

        project = tmp_path / "claude-integration"
        project.mkdir()
        old_cwd = os.getcwd()
        try:
            os.chdir(project)
            runner = CliRunner()
            result = runner.invoke(
                app,
                [
                    "init",
                    "--here",
                    "--integration",
                    "claude",
                    "--script",
                    "sh",
                    "--no-git",
                    "--ignore-agent-tools",
                ],
                catch_exceptions=False,
            )
        finally:
            os.chdir(old_cwd)

        assert result.exit_code == 0, result.output
        assert (
            project / ".claude" / "skills" / "speckit-specify" / "SKILL.md"
        ).exists()
        assert (project / ".specify" / "integrations" / "claude.manifest.json").exists()

    def test_interactive_claude_selection_uses_integration_path(self, tmp_path):
        from typer.testing import CliRunner
        from specify_cli import app

        project = tmp_path / "claude-interactive"
        project.mkdir()
        old_cwd = os.getcwd()
        try:
            os.chdir(project)
            runner = CliRunner()
            with (
                patch("specify_cli._stdin_is_interactive", return_value=True),
                patch("specify_cli.select_with_arrows", return_value="claude"),
            ):
                result = runner.invoke(
                    app,
                    [
                        "init",
                        "--here",
                        "--script",
                        "sh",
                        "--no-git",
                        "--ignore-agent-tools",
                    ],
                    catch_exceptions=False,
                )
        finally:
            os.chdir(old_cwd)

        assert result.exit_code == 0, result.output
        assert (project / ".specify" / "integration.json").exists()
        assert (project / ".specify" / "integrations" / "claude.manifest.json").exists()

        skill_file = project / ".claude" / "skills" / "speckit-plan" / "SKILL.md"
        assert skill_file.exists()
        skill_content = skill_file.read_text(encoding="utf-8")
        assert "user-invocable: true" in skill_content
        assert "disable-model-invocation: false" in skill_content

        init_options = json.loads(
            (project / ".specify" / "init-options.json").read_text(encoding="utf-8")
        )
        assert init_options["ai"] == "claude"
        assert init_options["ai_skills"] is True
        assert init_options["integration"] == "claude"

    def test_claude_init_remains_usable_when_converter_fails(self, tmp_path):
        """Claude init should succeed even without install_ai_skills."""
        from typer.testing import CliRunner
        from specify_cli import app

        runner = CliRunner()
        target = tmp_path / "fail-proj"

        result = runner.invoke(
            app,
            [
                "init",
                str(target),
                "--ai",
                "claude",
                "--script",
                "sh",
                "--no-git",
                "--ignore-agent-tools",
            ],
        )

        assert result.exit_code == 0
        assert (target / ".claude" / "skills" / "speckit-specify" / "SKILL.md").exists()

    def test_claude_hooks_render_skill_invocation(self, tmp_path):
        from specify_cli.extensions import HookExecutor

        project = tmp_path / "claude-hooks"
        project.mkdir()
        init_options = project / ".specify" / "init-options.json"
        init_options.parent.mkdir(parents=True, exist_ok=True)
        init_options.write_text(json.dumps({"ai": "claude", "ai_skills": True}))

        hook_executor = HookExecutor(project)
        message = hook_executor.format_hook_message(
            "before_plan",
            [
                {
                    "extension": "test-ext",
                    "command": "speckit.plan",
                    "optional": False,
                }
            ],
        )

        assert "Executing: `/speckit-plan`" in message
        assert "EXECUTE_COMMAND: speckit.plan" in message
        assert "EXECUTE_COMMAND_INVOCATION: /speckit-plan" in message

    def test_claude_preset_creates_new_skill_without_commands_dir(self, tmp_path):
        from specify_cli import save_init_options
        from specify_cli.presets import PresetManager

        project = tmp_path / "claude-preset-skill"
        project.mkdir()
        save_init_options(project, {"ai": "claude", "ai_skills": True, "script": "sh"})

        skills_dir = project / ".claude" / "skills"
        skills_dir.mkdir(parents=True, exist_ok=True)

        preset_dir = tmp_path / "claude-skill-command"
        preset_dir.mkdir()
        (preset_dir / "commands").mkdir()
        (preset_dir / "commands" / "speckit.research.md").write_text(
            "---\ndescription: Research workflow\n---\n\npreset:claude-skill-command\n"
        )
        manifest_data = {
            "schema_version": "1.0",
            "preset": {
                "id": "claude-skill-command",
                "name": "Claude Skill Command",
                "version": "1.0.0",
                "description": "Test",
            },
            "requires": {"speckit_version": ">=0.1.0"},
            "provides": {
                "templates": [
                    {
                        "type": "command",
                        "name": "speckit.research",
                        "file": "commands/speckit.research.md",
                    }
                ]
            },
        }
        with open(preset_dir / "preset.yml", "w") as f:
            yaml.dump(manifest_data, f)

        manager = PresetManager(project)
        manager.install_from_directory(preset_dir, "0.1.5")

        skill_file = skills_dir / "speckit-research" / "SKILL.md"
        assert skill_file.exists()
        content = skill_file.read_text(encoding="utf-8")
        assert "preset:claude-skill-command" in content
        assert "name: speckit-research" in content
        assert "user-invocable: true" in content
        assert "disable-model-invocation: false" in content

        metadata = manager.registry.get("claude-skill-command")
        assert "speckit-research" in metadata.get("registered_skills", [])


class TestClaudeArgumentHints:
    """Verify that argument-hint frontmatter is injected for Claude skills."""

    def test_all_skills_have_hints(self, tmp_path):
        """Every generated SKILL.md must contain an argument-hint line."""
        i = get_integration("claude")
        m = IntegrationManifest("claude", tmp_path)
        created = i.setup(tmp_path, m, script_type="sh")
        skill_files = [f for f in created if f.name == "SKILL.md"]
        assert len(skill_files) > 0
        for f in skill_files:
            content = f.read_text(encoding="utf-8")
            assert "argument-hint:" in content, (
                f"{f.parent.name}/SKILL.md is missing argument-hint frontmatter"
            )

    def test_hints_match_expected_values(self, tmp_path):
        """Each skill's argument-hint must match the expected text."""
        i = get_integration("claude")
        m = IntegrationManifest("claude", tmp_path)
        created = i.setup(tmp_path, m, script_type="sh")
        skill_files = [f for f in created if f.name == "SKILL.md"]
        for f in skill_files:
            # Extract stem: speckit-plan -> plan
            stem = f.parent.name
            if stem.startswith("speckit-"):
                stem = stem[len("speckit-") :]
            expected_hint = ARGUMENT_HINTS.get(stem)
            assert expected_hint is not None, (
                f"No expected hint defined for skill '{stem}'"
            )
            content = f.read_text(encoding="utf-8")
            assert f'argument-hint: "{expected_hint}"' in content, (
                f"{f.parent.name}/SKILL.md: expected hint '{expected_hint}' not found"
            )

    def test_hint_is_inside_frontmatter(self, tmp_path):
        """argument-hint must appear between the --- delimiters, not in the body."""
        i = get_integration("claude")
        m = IntegrationManifest("claude", tmp_path)
        created = i.setup(tmp_path, m, script_type="sh")
        skill_files = [f for f in created if f.name == "SKILL.md"]
        for f in skill_files:
            content = f.read_text(encoding="utf-8")
            parts = content.split("---", 2)
            assert len(parts) >= 3, f"No frontmatter in {f.parent.name}/SKILL.md"
            frontmatter = parts[1]
            body = parts[2]
            assert "argument-hint:" in frontmatter, (
                f"{f.parent.name}/SKILL.md: argument-hint not in frontmatter section"
            )
            assert "argument-hint:" not in body, (
                f"{f.parent.name}/SKILL.md: argument-hint leaked into body"
            )

    def test_hint_appears_after_description(self, tmp_path):
        """argument-hint must immediately follow the description line."""
        i = get_integration("claude")
        m = IntegrationManifest("claude", tmp_path)
        created = i.setup(tmp_path, m, script_type="sh")
        skill_files = [f for f in created if f.name == "SKILL.md"]
        for f in skill_files:
            content = f.read_text(encoding="utf-8")
            lines = content.splitlines()
            found_description = False
            for idx, line in enumerate(lines):
                if line.startswith("description:"):
                    found_description = True
                    assert idx + 1 < len(lines), (
                        f"{f.parent.name}/SKILL.md: description is last line"
                    )
                    assert lines[idx + 1].startswith("argument-hint:"), (
                        f"{f.parent.name}/SKILL.md: argument-hint does not follow description"
                    )
                    break
            assert found_description, (
                f"{f.parent.name}/SKILL.md: no description: line found in output"
            )

    def test_inject_argument_hint_only_in_frontmatter(self):
        """inject_argument_hint must not modify description: lines in the body."""
        from specify_cli.integrations.claude import ClaudeIntegration

        content = (
            "---\ndescription: My command\n---\n\ndescription: this is body text\n"
        )
        result = ClaudeIntegration.inject_argument_hint(content, "Test hint")
        lines = result.splitlines()
        hint_count = sum(1 for ln in lines if ln.startswith("argument-hint:"))
        assert hint_count == 1, (
            f"Expected exactly 1 argument-hint line, found {hint_count}"
        )

    def test_inject_argument_hint_skips_if_already_present(self):
        """inject_argument_hint must not duplicate if argument-hint already exists."""
        from specify_cli.integrations.claude import ClaudeIntegration

        content = (
            "---\n"
            "description: My command\n"
            'argument-hint: "Existing hint"\n'
            "---\n"
            "\n"
            "Body text\n"
        )
        result = ClaudeIntegration.inject_argument_hint(content, "New hint")
        assert result == content, "Content should be unchanged when hint already exists"
        lines = result.splitlines()
        hint_count = sum(1 for ln in lines if ln.startswith("argument-hint:"))
        assert hint_count == 1


class TestClaudeDisableModelInvocation:
    """Verify disable-model-invocation is false for Claude skills."""

    def test_setup_sets_disable_model_invocation_false(self, tmp_path):
        """Generated SKILL.md files must have disable-model-invocation: false."""
        i = get_integration("claude")
        m = IntegrationManifest("claude", tmp_path)
        created = i.setup(tmp_path, m, script_type="sh")
        skill_files = [f for f in created if f.name == "SKILL.md"]
        assert len(skill_files) > 0
        for f in skill_files:
            content = f.read_text(encoding="utf-8")
            parts = content.split("---", 2)
            parsed = yaml.safe_load(parts[1])
            assert parsed["disable-model-invocation"] is False, (
                f"{f.parent.name}: expected disable-model-invocation: false"
            )

    def test_disable_model_invocation_not_true(self, tmp_path):
        """No Claude skill should have disable-model-invocation: true."""
        i = get_integration("claude")
        m = IntegrationManifest("claude", tmp_path)
        created = i.setup(tmp_path, m, script_type="sh")
        for f in created:
            if f.name != "SKILL.md":
                continue
            content = f.read_text(encoding="utf-8")
            assert "disable-model-invocation: true" not in content, (
                f"{f.parent.name}: must not have disable-model-invocation: true"
            )

    def test_non_claude_agents_lack_disable_model_invocation(self, tmp_path):
        """Non-Claude skill agents should not get disable-model-invocation."""
        from specify_cli.agents import CommandRegistrar

        fm = CommandRegistrar.build_skill_frontmatter(
            "codex", "speckit-plan", "desc", "templates/commands/plan.md"
        )
        assert "disable-model-invocation" not in fm
        assert "user-invocable" not in fm

    def test_skills_default_post_process_is_identity(self, tmp_path):
        """SkillsIntegration agents without an override leave content unchanged."""
        # ``agy`` is a plain SkillsIntegration with no post-process override,
        # so it stands in for the base-class default behavior.
        agy = get_integration("agy")
        if agy is None:
            return  # agy not registered in this build
        content = "---\nname: test\n---\nBody"
        assert agy.post_process_skill_content(content) == content


class TestClaudeHookCommandNote:
    """Verify dot-to-hyphen normalization note is injected in hook sections."""

    def test_hook_note_injected_in_skills_with_hooks(self, tmp_path):
        """Skills that have hook sections should get the normalization note."""
        i = get_integration("claude")
        m = IntegrationManifest("claude", tmp_path)
        created = i.setup(tmp_path, m, script_type="sh")
        specify_skill = tmp_path / ".claude/skills/speckit-specify/SKILL.md"
        assert specify_skill.exists()
        content = specify_skill.read_text(encoding="utf-8")
        # specify.md has hook sections
        assert "replace dots" in content, (
            "speckit-specify should have dot-to-hyphen hook note"
        )

    def test_hook_note_not_in_skills_without_hooks(self, tmp_path):
        """Skills without hook sections should not get the note."""
        from specify_cli.integrations.claude import ClaudeIntegration

        content = "---\nname: test\ndescription: test\n---\n\nNo hooks here.\n"
        result = ClaudeIntegration._inject_hook_command_note(content)
        assert "replace dots" not in result

    def test_hook_note_idempotent(self, tmp_path):
        """Injecting the note twice should not duplicate it."""
        from specify_cli.integrations.claude import ClaudeIntegration

        content = (
            "---\nname: test\n---\n\n"
            "- For each executable hook, output the following based on its flag:\n"
        )
        once = ClaudeIntegration._inject_hook_command_note(content)
        twice = ClaudeIntegration._inject_hook_command_note(once)
        assert once == twice, "Hook note injection should be idempotent"

    def test_hook_note_preserves_indentation(self, tmp_path):
        """The injected note should match the indentation of the target line."""
        from specify_cli.integrations.claude import ClaudeIntegration

        content = (
            "---\nname: test\n---\n\n"
            "   - For each executable hook, output the following\n"
        )
        result = ClaudeIntegration._inject_hook_command_note(content)
        lines = result.splitlines()
        note_line = [l for l in lines if "replace dots" in l][0]
        assert note_line.startswith("   "), "Note should preserve indentation"

    def test_post_process_injects_all_claude_flags(self):
        """post_process_skill_content should inject all Claude-specific fields."""
        i = get_integration("claude")
        content = (
            "---\nname: test\ndescription: test\n---\n\n"
            "- For each executable hook, output the following\n"
        )
        result = i.post_process_skill_content(content)
        assert "user-invocable: true" in result
        assert "disable-model-invocation: false" in result
        assert "replace dots" in result


class TestClaudeLearningMode:
    """Verify the pair-speckit learning-mode SessionStart hook is shipped."""

    def test_setup_creates_learning_hook_script(self, tmp_path):
        """setup() must create an executable learning-session-start.sh."""
        i = get_integration("claude")
        m = IntegrationManifest("claude", tmp_path)
        i.setup(tmp_path, m, script_type="sh")

        script = tmp_path / ".claude" / "hooks" / "learning-session-start.sh"
        assert script.exists()
        assert script.read_text(encoding="utf-8").startswith("#!/usr/bin/env bash")
        # Executable bit set for the owner
        assert script.stat().st_mode & 0o100, "hook script must be executable"

    def test_setup_wires_hook_into_settings_json(self, tmp_path):
        """setup() must register the hook under hooks.SessionStart in settings.json."""
        i = get_integration("claude")
        m = IntegrationManifest("claude", tmp_path)
        i.setup(tmp_path, m, script_type="sh")

        settings_path = tmp_path / ".claude" / "settings.json"
        assert settings_path.exists()
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        commands = [
            hook.get("command")
            for group in settings["hooks"]["SessionStart"]
            for hook in group.get("hooks", [])
        ]
        assert any("learning-session-start.sh" in (c or "") for c in commands)

    def test_hook_script_emits_valid_session_start_json(self, tmp_path):
        """Running the generated hook with bash must emit valid SessionStart JSON."""
        import shutil
        import subprocess

        bash = shutil.which("bash")
        if bash is None:
            return  # bash unavailable on this platform

        i = get_integration("claude")
        m = IntegrationManifest("claude", tmp_path)
        i.setup(tmp_path, m, script_type="sh")
        script = tmp_path / ".claude" / "hooks" / "learning-session-start.sh"

        result = subprocess.run(
            [bash, str(script)], capture_output=True, text=True, timeout=10
        )
        assert result.returncode == 0, result.stderr
        payload = json.loads(result.stdout)
        out = payload["hookSpecificOutput"]
        assert out["hookEventName"] == "SessionStart"
        ctx = out["additionalContext"]
        assert "learning" in ctx.lower()
        # The three adaptive scaffolding modes must all be described.
        assert "[AGENT]" in ctx
        assert "[YOU:guided]" in ctx
        assert "[YOU]" in ctx

    def test_merge_session_start_hook_is_idempotent(self):
        """Merging the same command twice must not duplicate it."""
        from specify_cli.integrations.claude import (
            ClaudeIntegration,
            LEARNING_HOOK_COMMAND,
        )

        settings: dict = {}
        first = ClaudeIntegration.merge_session_start_hook(
            settings, LEARNING_HOOK_COMMAND
        )
        second = ClaudeIntegration.merge_session_start_hook(
            settings, LEARNING_HOOK_COMMAND
        )
        assert first is True
        assert second is False
        assert len(settings["hooks"]["SessionStart"]) == 1

    def test_merge_session_start_hook_preserves_existing(self):
        """Merging must keep unrelated settings and pre-existing hooks intact."""
        from specify_cli.integrations.claude import (
            ClaudeIntegration,
            LEARNING_HOOK_COMMAND,
        )

        settings = {
            "model": "claude-opus-4-7",
            "hooks": {
                "SessionStart": [
                    {"hooks": [{"type": "command", "command": "echo existing"}]}
                ],
                "PreToolUse": [{"hooks": [{"type": "command", "command": "guard"}]}],
            },
        }
        changed = ClaudeIntegration.merge_session_start_hook(
            settings, LEARNING_HOOK_COMMAND
        )
        assert changed is True
        assert settings["model"] == "claude-opus-4-7"
        assert settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"] == "guard"
        assert len(settings["hooks"]["SessionStart"]) == 2

    def test_init_learning_mode_flag_writes_config(self, tmp_path):
        """`specify init --learning-mode production` writes .specify/pair-speckit.json."""
        from typer.testing import CliRunner

        from specify_cli import app

        target = tmp_path / "lm-proj"
        runner = CliRunner()
        result = runner.invoke(
            app,
            [
                "init",
                str(target),
                "--integration",
                "claude",
                "--script",
                "sh",
                "--no-git",
                "--ignore-agent-tools",
                "--learning-mode",
                "production",
            ],
            catch_exceptions=False,
        )
        assert result.exit_code == 0, result.output
        cfg_path = target / ".specify" / "pair-speckit.json"
        assert cfg_path.exists()
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert cfg["learning_mode"] == "production"
        assert cfg["schema_version"] == 1

    def test_init_without_learning_mode_writes_no_config(self, tmp_path):
        """Without the flag, no pair-speckit.json is written (Claude asks later)."""
        from typer.testing import CliRunner

        from specify_cli import app

        target = tmp_path / "no-lm-proj"
        runner = CliRunner()
        result = runner.invoke(
            app,
            [
                "init",
                str(target),
                "--integration",
                "claude",
                "--script",
                "sh",
                "--no-git",
                "--ignore-agent-tools",
            ],
            catch_exceptions=False,
        )
        assert result.exit_code == 0, result.output
        assert not (target / ".specify" / "pair-speckit.json").exists()

    def test_init_invalid_learning_mode_rejected(self, tmp_path):
        """An invalid --learning-mode value exits non-zero."""
        from typer.testing import CliRunner

        from specify_cli import app

        target = tmp_path / "bad-lm-proj"
        runner = CliRunner()
        result = runner.invoke(
            app,
            [
                "init",
                str(target),
                "--integration",
                "claude",
                "--script",
                "sh",
                "--no-git",
                "--ignore-agent-tools",
                "--learning-mode",
                "turbo",
            ],
        )
        assert result.exit_code != 0

    def test_install_learning_mode_idempotent_on_rerun(self, tmp_path):
        """Re-running setup must not duplicate the SessionStart hook entry."""
        i = get_integration("claude")
        m1 = IntegrationManifest("claude", tmp_path)
        i.setup(tmp_path, m1, script_type="sh")
        m2 = IntegrationManifest("claude", tmp_path)
        i.setup(tmp_path, m2, script_type="sh")

        settings_path = tmp_path / ".claude" / "settings.json"
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        learning_entries = [
            hook
            for group in settings["hooks"]["SessionStart"]
            for hook in group.get("hooks", [])
            if "learning-session-start.sh" in hook.get("command", "")
        ]
        assert len(learning_entries) == 1
