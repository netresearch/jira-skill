# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH

"""Tests for a JIRA_URL on a moved Jira host (jira.netresearch.de -> jira.lufox.de)."""

import importlib.util
import json
import os
import stat
import sys
from pathlib import Path
from unittest import mock

import click.testing
import pytest

_test_dir = Path(__file__).parent
_scripts_path = _test_dir.parent / "skills" / "jira-communication" / "scripts"
sys.path.insert(0, str(_scripts_path))
sys.path.insert(0, str(_test_dir.parent / "scripts"))

import lib.config as config  # noqa: E402
from detect_jira_issues import resolve_profile_suggestion  # noqa: E402

_core_path = _scripts_path / "core"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, _core_path / filename)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {filename} from {_core_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


jira_setup = _load("jira_setup_moved_host", "jira-setup.py")
jira_attachment = _load("jira_attachment_moved_host", "jira-attachment.py")

OLD = "https://jira.netresearch.de"
NEW = "https://jira.lufox.de"
NOTICE = "JIRA_URL points to jira.netresearch.de; using https://jira.lufox.de — update your config"
TOKEN = "s3cr3t-pat-value"


@pytest.fixture(autouse=True)
def _fresh_notice_state(monkeypatch):
    # setenv first so monkeypatch restores the original state, even when the
    # code under test sets the flag in os.environ.
    monkeypatch.setenv("JIRA_HOST_NOTICE_SHOWN", "")
    monkeypatch.delenv("JIRA_HOST_NOTICE_SHOWN")
    config._moved_host_notices.clear()
    yield
    config._moved_host_notices.clear()


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


class TestMovedJiraUrl:
    @pytest.mark.parametrize(
        ("url", "expected"),
        [
            (OLD, NEW),
            (OLD + "/", NEW + "/"),
            ("http://jira.netresearch.de", NEW),
            ("https://JIRA.Netresearch.DE", NEW),
            ("https://jira.netresearch.de:443/jira", NEW + "/jira"),
            (OLD + "/browse/NRS-1?focusedId=2", NEW + "/browse/NRS-1?focusedId=2"),
        ],
    )
    def test_old_host_maps_to_new(self, url, expected):
        assert config.moved_jira_url(url) == expected

    @pytest.mark.parametrize(
        "url",
        [
            NEW,
            NEW + "/browse/NRS-1",
            "https://xjira.netresearch.de",
            "https://jira.netresearch.de.evil.example",
            "https://jira.netresearch.de:8443",
            "https://company.atlassian.net",
            "ftp://jira.netresearch.de",
            "",
        ],
    )
    def test_other_urls_untouched(self, url):
        assert config.moved_jira_url(url) is None
        assert config.apply_moved_host(url) == url


class TestLoadTimeMapping:
    def test_env_file_url_is_mapped_with_one_notice(self, tmp_path, capsys):
        env = tmp_path / ".env.jira"
        env.write_text(f"JIRA_URL={OLD}\nJIRA_PERSONAL_TOKEN={TOKEN}\n")

        first = config.load_env(str(env))
        second = config.load_env(str(env))

        assert first["JIRA_URL"] == NEW
        assert second["JIRA_URL"] == NEW
        assert first["JIRA_PERSONAL_TOKEN"] == TOKEN
        err = capsys.readouterr().err
        assert err.count(NOTICE) == 1
        assert "jira-setup.py --fix-jira-url" in err
        assert TOKEN not in err

    def test_notice_marks_and_honours_the_shared_flag(self, tmp_path, capsys, monkeypatch):
        env = tmp_path / ".env.jira"
        env.write_text(f"JIRA_URL={OLD}\n")
        config.load_env(str(env))
        assert os.environ.get("JIRA_HOST_NOTICE_SHOWN") == "1"
        assert capsys.readouterr().err.count(NOTICE) == 1

        config._moved_host_notices.clear()  # a child process starts with an empty set
        assert config.load_env(str(env))["JIRA_URL"] == NEW
        assert capsys.readouterr().err == ""

    def test_environment_variable_is_mapped(self, tmp_path, capsys):
        missing_default = tmp_path / "absent.env"
        with (
            mock.patch.object(config, "DEFAULT_ENV_FILE", missing_default),
            mock.patch.dict(os.environ, {"JIRA_URL": OLD, "JIRA_PERSONAL_TOKEN": TOKEN}, clear=True),
        ):
            loaded = config.load_env()
        assert loaded["JIRA_URL"] == NEW
        assert capsys.readouterr().err.count(NOTICE) == 1

    def test_lufox_url_untouched_and_silent(self, tmp_path, capsys):
        env = tmp_path / ".env.jira"
        env.write_text(f"JIRA_URL={NEW}\nJIRA_PERSONAL_TOKEN={TOKEN}\n")
        assert config.load_env(str(env))["JIRA_URL"] == NEW
        assert capsys.readouterr().err == ""

    def test_profile_url_is_mapped(self, capsys):
        cfg = config.profile_to_config({"url": OLD, "auth": "pat", "token": TOKEN})
        assert cfg["JIRA_URL"] == NEW
        assert capsys.readouterr().err.count(NOTICE) == 1

    @pytest.mark.parametrize(("profile_url", "given_url"), [(OLD, NEW + "/browse/NRS-1"), (NEW, OLD + "/browse/NRS-1")])
    def test_profile_found_by_url_on_either_host(self, tmp_path, profile_url, given_url):
        profiles = tmp_path / "profiles.json"
        profiles.write_text(
            json.dumps(
                {
                    "profiles": {
                        "other": {"url": "https://jira.example.com", "token": "x"},
                        "ours": {"url": profile_url, "token": "y"},
                    }
                }
            )
        )
        with mock.patch.object(config, "PROFILES_FILE", profiles):
            assert config.resolve_profile(url=given_url)["name"] == "ours"

    def test_exact_profile_wins_over_moved_host_profile(self, tmp_path):
        profiles = tmp_path / "profiles.json"
        profiles.write_text(
            json.dumps({"profiles": {"old": {"url": OLD, "token": "o"}, "new": {"url": NEW, "token": "n"}}})
        )
        with (
            mock.patch.object(config, "PROFILES_FILE", profiles),
            mock.patch("detect_jira_issues.PROFILES_FILE", profiles),
        ):
            assert config.resolve_profile(url=NEW + "/browse/NRS-1")["name"] == "new"
            assert config.resolve_profile(url=OLD + "/browse/NRS-1")["name"] == "old"
            assert resolve_profile_suggestion(issue_keys=[], hosts=[NEW]) == "new"
            assert resolve_profile_suggestion(issue_keys=[], hosts=[OLD]) == "old"

    @pytest.mark.parametrize(("profile_url", "given_host"), [(OLD, NEW), (NEW, OLD)])
    def test_hook_suggests_profile_on_either_host(self, tmp_path, profile_url, given_host):
        profiles = tmp_path / "profiles.json"
        profiles.write_text(json.dumps({"profiles": {"ours": {"url": profile_url, "token": "y"}}}))
        with mock.patch("detect_jira_issues.PROFILES_FILE", profiles):
            assert resolve_profile_suggestion(issue_keys=[], hosts=[given_host]) == "ours"


class TestAttachmentOnMovedHost:
    def test_old_host_attachment_is_fetched_from_new_host(self):
        resolved = jira_attachment.resolve_attachment_url(OLD + "/secure/attachment/1/a.txt", NEW)
        assert resolved == NEW + "/secure/attachment/1/a.txt"

    def test_lookalike_host_still_rejected(self):
        assert jira_attachment.resolve_attachment_url("https://jira.netresearch.de.evil.example/a", NEW) is None


class TestFixEnvFile:
    def test_rewrites_only_the_url_and_keeps_a_backup(self, tmp_path):
        env = tmp_path / ".env.jira"
        original = f'# my jira\nexport JIRA_URL="{OLD}" \t\r\nJIRA_PERSONAL_TOKEN={TOKEN}\n# end\n'
        env.write_bytes(original.encode())
        env.chmod(0o600)

        backup = config.fix_moved_url_in_env_file(env)

        assert backup is not None
        assert backup.parent == env.parent
        assert backup.name.startswith(".env.jira.bak-")
        assert backup.read_bytes() == original.encode()
        assert env.read_bytes() == original.replace(OLD, NEW).encode()
        assert _mode(env) == 0o600
        assert _mode(backup) == 0o600

    def test_symlinked_file_is_edited_at_its_target(self, tmp_path):
        target_dir = tmp_path / "dotfiles"
        target_dir.mkdir()
        target = target_dir / "env.jira"
        target.write_text(f"JIRA_URL={OLD}\n")
        link = tmp_path / ".env.jira"
        link.symlink_to(target)

        assert config.fix_moved_url_in_env_file(link) is not None

        assert link.is_symlink()
        assert target.read_text() == f"JIRA_URL={NEW}\n"

    def test_group_readable_mode_kept_under_strict_umask(self, tmp_path):
        env = tmp_path / ".env.jira"
        env.write_text(f"JIRA_URL={OLD}\n")
        env.chmod(0o640)
        old_umask = os.umask(0o077)
        try:
            backup = config.fix_moved_url_in_env_file(env)
        finally:
            os.umask(old_umask)
        assert _mode(env) == 0o640
        assert backup is not None
        assert _mode(backup) == 0o640

    def test_non_ascii_content_kept_byte_for_byte(self, tmp_path):
        env = tmp_path / ".env.jira"
        original = f"# Jira für Ümläute ✓\nJIRA_URL={OLD}\n"
        env.write_bytes(original.encode("utf-8"))
        config.fix_moved_url_in_env_file(env)
        assert env.read_bytes() == original.replace(OLD, NEW).encode("utf-8")

    def test_writes_utf8_whatever_the_locale(self, tmp_path):
        env = tmp_path / ".env.jira"
        env.write_text(f"JIRA_URL={OLD}\n")
        real_fdopen = config.os.fdopen
        encodings = []

        def spy(fd, mode="r", *args, **kwargs):
            if "w" in mode and "b" not in mode:
                encodings.append(kwargs.get("encoding"))
            return real_fdopen(fd, mode, *args, **kwargs)

        with mock.patch.object(config.os, "fdopen", side_effect=spy):
            config.fix_moved_url_in_env_file(env)
        assert encodings == ["utf-8"]

    def test_failed_replace_leaves_no_temp_file(self, tmp_path):
        env = tmp_path / ".env.jira"
        env.write_text(f"JIRA_URL={OLD}\n")
        with mock.patch.object(config.os, "replace", side_effect=OSError("disk full")), pytest.raises(OSError):
            config.fix_moved_url_in_env_file(env)
        assert (
            sorted(p.name for p in tmp_path.iterdir() if p.name.startswith(".env.jira.tmp") or ".tmp-" in p.name) == []
        )
        assert env.read_text() == f"JIRA_URL={OLD}\n"

    def test_second_run_changes_nothing(self, tmp_path):
        env = tmp_path / ".env.jira"
        env.write_text(f"JIRA_URL={OLD}\n")
        assert config.fix_moved_url_in_env_file(env) is not None
        assert config.fix_moved_url_in_env_file(env) is None
        assert len(list(tmp_path.glob(".env.jira.bak-*"))) == 1

    @pytest.mark.parametrize("url", [NEW, "https://jira.netresearch.de.evil.example"])
    def test_other_url_untouched_without_backup(self, tmp_path, url):
        env = tmp_path / ".env.jira"
        env.write_text(f"JIRA_URL={url}\nJIRA_PERSONAL_TOKEN={TOKEN}\n")
        before = env.read_bytes()
        assert config.fix_moved_url_in_env_file(env) is None
        assert env.read_bytes() == before
        assert list(tmp_path.glob("*.bak-*")) == []


class TestFixProfiles:
    def test_rewrites_old_profile_urls_and_keeps_layout(self, tmp_path):
        profiles = tmp_path / "profiles.json"
        original = (
            '{\n  "default": "nr",\n  "profiles": {\n'
            f'    "nr": {{"url": "{OLD}", "token": "{TOKEN}"}},\n'
            '    "mkk": {"url": "https://jira.example.com", "token": "x"}\n  }\n}\n'
        )
        profiles.write_text(original)
        profiles.chmod(0o600)

        backup = config.fix_moved_urls_in_profiles(profiles)

        assert backup is not None
        assert backup.read_text() == original
        assert profiles.read_text() == original.replace(OLD, NEW)
        assert _mode(profiles) == 0o600
        assert _mode(backup) == 0o600
        assert config.fix_moved_urls_in_profiles(profiles) is None

    def test_lufox_profiles_untouched(self, tmp_path):
        profiles = tmp_path / "profiles.json"
        profiles.write_text(json.dumps({"profiles": {"nr": {"url": NEW, "token": "x"}}}))
        before = profiles.read_bytes()
        assert config.fix_moved_urls_in_profiles(profiles) is None
        assert profiles.read_bytes() == before

    def test_url_outside_url_field_refused(self, tmp_path):
        profiles = tmp_path / "profiles.json"
        profiles.write_text(json.dumps({"note": OLD, "profiles": {"nr": {"url": OLD, "token": "x"}}}))
        before = profiles.read_bytes()
        with pytest.raises(ValueError, match="edit it by hand"):
            config.fix_moved_urls_in_profiles(profiles)
        assert profiles.read_bytes() == before
        assert list(tmp_path.glob("*.bak-*")) == []


class TestSetupFixOption:
    def test_fix_jira_url_rewrites_both_files_without_printing_secrets(self, tmp_path):
        env = tmp_path / ".env.jira"
        env.write_text(f"JIRA_URL={OLD}\nJIRA_PERSONAL_TOKEN={TOKEN}\n")
        profiles = tmp_path / "profiles.json"
        profiles.write_text(json.dumps({"profiles": {"nr": {"url": OLD, "token": TOKEN}}}))

        with mock.patch.object(jira_setup, "PROFILES_FILE", profiles):
            result = click.testing.CliRunner().invoke(jira_setup.main, ["--fix-jira-url", "--output", str(env)])

        assert result.exit_code == 0, result.output
        assert f"JIRA_URL={NEW}\n" in env.read_text()
        assert json.loads(profiles.read_text())["profiles"]["nr"]["url"] == NEW
        assert TOKEN not in result.output
        assert len(list(tmp_path.glob("*.bak-*"))) == 2

    def test_interactive_setup_saves_the_new_host(self, tmp_path):
        env = tmp_path / ".env.jira"
        with (
            mock.patch.object(jira_setup, "validate_url", return_value=(True, "ok")) as validate,
            mock.patch.object(jira_setup, "validate_credentials", return_value=(True, "ok")),
        ):
            result = click.testing.CliRunner().invoke(
                jira_setup.main,
                ["--url", OLD, "--type", "server", "--output", str(env), "--force"],
                input=f"{TOKEN}\ny\n",
            )
        assert result.exit_code == 0, result.output
        validate.assert_called_once_with(NEW)
        assert f"JIRA_URL={NEW}" in env.read_text()

    def test_dry_run_reports_and_writes_nothing(self, tmp_path):
        env = tmp_path / ".env.jira"
        env.write_text(f"JIRA_URL={OLD}\nJIRA_PERSONAL_TOKEN={TOKEN}\n")
        profiles = tmp_path / "profiles.json"
        profiles.write_text(json.dumps({"profiles": {"nr": {"url": OLD, "token": TOKEN}}}))
        before = {p: p.read_bytes() for p in (env, profiles)}

        with mock.patch.object(jira_setup, "PROFILES_FILE", profiles):
            result = click.testing.CliRunner().invoke(
                jira_setup.main, ["--fix-jira-url", "--dry-run", "--output", str(env)]
            )

        assert result.exit_code == 0, result.output
        assert result.output.count("would move") == 2
        assert {p: p.read_bytes() for p in (env, profiles)} == before
        assert list(tmp_path.glob("*.bak-*")) == []
        assert TOKEN not in result.output

    def test_fix_jira_url_with_missing_files_succeeds(self, tmp_path):
        with mock.patch.object(jira_setup, "PROFILES_FILE", tmp_path / "profiles.json"):
            result = click.testing.CliRunner().invoke(
                jira_setup.main, ["--fix-jira-url", "--output", str(tmp_path / ".env.jira")]
            )
        assert result.exit_code == 0, result.output
        assert "not found" in result.output
