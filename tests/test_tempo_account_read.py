# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH

"""Tests for the read commands of tempo-account: account get/list, customer list."""

import json
from unittest import mock

import click.testing
from conftest import load_script

_tempo_mod = load_script("tempo-account", "workflow")


def _account(acc_id, key, customer=None, category=None, links=None, status="OPEN"):
    raw = {
        "id": acc_id,
        "key": key,
        "name": f"{key} name",
        "status": status,
        "global": False,
        "lead": {"name": "jane.doe", "displayName": "Jane Doe", "avatarUrls": {"48x48": "https://x/a.png"}},
        "leadAvatar": "https://x/a.png",
    }
    if customer:
        raw["customer"] = {"id": 7, "key": customer, "name": f"{customer} GmbH"}
    if category:
        raw["category"] = {"id": 9, "key": category, "name": "Operations", "categorytype": {"id": 4}}
    if links is not None:
        raw["links"] = links
    return raw


def _link(project_key, scope, default=False):
    return {
        "id": 1,
        "scopeType": "PROJECT",
        "scope": scope,
        "accountId": 1,
        "key": project_key,
        "name": f"{project_key} project",
        "linkType": "MANUAL",
        "defaultAccount": default,
    }


def _invoke(mock_client, args):
    mock_client.url = "https://jira.example.com"
    runner = click.testing.CliRunner()
    with mock.patch("lib.client.get_jira_client", return_value=mock_client):
        return runner.invoke(_tempo_mod.cli, args)


class TestAccountGet:
    def _client(self):
        mc = mock.Mock()

        def fake_get(path, *args, **kwargs):
            if path in ("rest/tempo-accounts/1/account/key/OPSNEWP", "rest/tempo-accounts/1/account/42"):
                return _account(42, "OPSNEWP", customer="NEWP", category="OPS")
            if path == "rest/tempo-accounts/1/account/42/link":
                return [_link("NEWP", 10101, default=True), _link("OTHER", 10102)]
            raise AssertionError(f"unexpected GET {path}")

        mc.get.side_effect = fake_get
        return mc

    def test_table_output_shows_customer_category_lead_and_projects(self):
        result = _invoke(self._client(), ["account", "get", "OPSNEWP"])
        assert result.exit_code == 0, result.output
        assert "OPSNEWP: OPSNEWP name" in result.output
        assert "ID: 42" in result.output
        assert "Lead: jane.doe (Jane Doe)" in result.output
        assert "Customer: NEWP - NEWP GmbH (id=7)" in result.output
        assert "Category: OPS - Operations" in result.output
        assert "NEWP - NEWP project (default)" in result.output
        assert "OTHER - OTHER project" in result.output

    def test_json_output_is_compact_and_parseable(self):
        result = _invoke(self._client(), ["--json", "account", "get", "OPSNEWP"])
        assert result.exit_code == 0, result.output
        data = json.loads(result.output)
        assert data["id"] == 42
        assert data["customer"] == {"id": 7, "key": "NEWP", "name": "NEWP GmbH"}
        assert data["category"] == {"id": 9, "key": "OPS", "name": "Operations"}
        assert data["lead"] == {"name": "jane.doe", "displayName": "Jane Doe"}
        assert data["projects"][0] == {"id": 10101, "key": "NEWP", "name": "NEWP project", "default": True}
        assert "avatar" not in result.output.lower()

    def test_quiet_prints_only_the_numeric_id(self):
        result = _invoke(self._client(), ["--quiet", "account", "get", "OPSNEWP"])
        assert result.exit_code == 0, result.output
        assert result.output.strip() == "42"

    def test_numeric_value_is_read_as_id(self):
        mc = self._client()
        result = _invoke(mc, ["--quiet", "account", "get", "42"])
        assert result.exit_code == 0, result.output
        assert result.output.strip() == "42"
        mc.get.assert_any_call("rest/tempo-accounts/1/account/42")

    def test_key_is_case_insensitive(self):
        mc = self._client()
        result = _invoke(mc, ["--quiet", "account", "get", "opsNewp"])
        assert result.exit_code == 0, result.output
        mc.get.assert_any_call("rest/tempo-accounts/1/account/key/OPSNEWP")

    def test_unknown_key_exits_nonzero(self):
        mc = mock.Mock()
        mc.get.side_effect = Exception("Account not found")
        result = _invoke(mc, ["account", "get", "NOPE"])
        assert result.exit_code == 1
        assert "Account not found" in result.output

    def test_unreadable_links_still_show_the_account(self):
        mc = mock.Mock()

        def fake_get(path, *args, **kwargs):
            if path.endswith("/link"):
                raise Exception("forbidden")
            return _account(42, "OPSNEWP")

        mc.get.side_effect = fake_get
        result = _invoke(mc, ["account", "get", "OPSNEWP"])
        assert result.exit_code == 0, result.output
        assert "Projects: (could not be read)" in result.output


class TestAccountList:
    def _client(self):
        mc = mock.Mock()
        mc.tempo_account_get_accounts.return_value = [
            _account(2, "OPSNEWP", customer="NEWP", category="OPS", links=[_link("NEWP", 10101, default=True)]),
            _account(1, "NEWP", customer="NEWP", links=[_link("NEWP", 10101), _link("SHARED", 10200)]),
            _account(3, "OTHER", customer="OTHER", links=[_link("SHARED", 10200)]),
            _account(4, "NOCUST", links=[]),
        ]
        return mc

    def test_lists_all_sorted_by_key(self):
        mc = self._client()
        result = _invoke(mc, ["--quiet", "account", "list"])
        assert result.exit_code == 0, result.output
        assert result.output.split() == ["NEWP", "NOCUST", "OPSNEWP", "OTHER"]
        mc.tempo_account_get_accounts.assert_called_once_with(skip_archived="true", expand="true")

    def test_include_archived_passes_through(self):
        mc = self._client()
        _invoke(mc, ["--quiet", "account", "list", "--include-archived"])
        mc.tempo_account_get_accounts.assert_called_once_with(skip_archived="false", expand="true")

    def test_customer_filter_is_case_insensitive(self):
        result = _invoke(self._client(), ["--quiet", "account", "list", "--customer", "newp"])
        assert result.output.split() == ["NEWP", "OPSNEWP"]

    def test_project_filter_uses_links(self):
        result = _invoke(self._client(), ["--quiet", "account", "list", "--project", "SHARED"])
        assert result.output.split() == ["NEWP", "OTHER"]

    def test_filters_combine(self):
        result = _invoke(self._client(), ["--quiet", "account", "list", "--customer", "NEWP", "--project", "SHARED"])
        assert result.output.split() == ["NEWP"]

    def test_table_marks_default_project(self):
        result = _invoke(self._client(), ["account", "list", "--customer", "NEWP"])
        assert result.exit_code == 0, result.output
        assert "NEWP*" in result.output
        assert "* = default account of that project" in result.output

    def test_json_output_is_a_list(self):
        result = _invoke(self._client(), ["--json", "account", "list", "--project", "NEWP"])
        data = json.loads(result.output)
        assert [a["key"] for a in data] == ["NEWP", "OPSNEWP"]

    def test_api_error_exits_nonzero(self):
        mc = mock.Mock()
        mc.tempo_account_get_accounts.side_effect = Exception("boom")
        result = _invoke(mc, ["account", "list"])
        assert result.exit_code == 1
        assert "boom" in result.output


class TestCustomerList:
    def _client(self):
        mc = mock.Mock()
        mc.tempo_account_get_customers.return_value = [
            {"id": 8, "key": "ZED", "name": "Zed AG"},
            {"id": 7, "key": "NEWP", "name": "Example Customer GmbH"},
        ]
        return mc

    def test_search_is_passed_as_query(self):
        mc = self._client()
        result = _invoke(mc, ["customer", "list", "--search", "example"])
        assert result.exit_code == 0, result.output
        mc.tempo_account_get_customers.assert_called_once_with(query="example")
        assert "Example Customer GmbH" in result.output

    def test_without_search_lists_all(self):
        mc = self._client()
        result = _invoke(mc, ["--quiet", "customer", "list"])
        mc.tempo_account_get_customers.assert_called_once_with(query=None)
        assert result.output.split() == ["NEWP", "ZED"]

    def test_json_output(self):
        result = _invoke(self._client(), ["--json", "customer", "list"])
        assert json.loads(result.output)[0] == {"id": 7, "key": "NEWP", "name": "Example Customer GmbH"}
