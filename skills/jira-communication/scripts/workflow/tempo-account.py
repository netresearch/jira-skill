#!/usr/bin/env -S uv run --script
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "atlassian-python-api>=3.41.0,<4",
#     "click>=8.1.0,<9",
# ]
# ///
"""Tempo Accounts (Server/DC) - read, create and link customers/accounts.

Tempo Accounts is a Jira plugin (rest/tempo-accounts/1/*), reachable with the
same Jira Personal Access Token this skill already uses elsewhere - no
separate credential. Creating and linking requires the Tempo "Manage
Accounts" permission, reading the "Browse Accounts" permission. Both are
independent of plain Jira project permissions.
"""

import sys
from pathlib import Path

# ═══════════════════════════════════════════════════════════════════════════════
# Shared library import (TR1.1.1 - PYTHONPATH approach)
# ═══════════════════════════════════════════════════════════════════════════════
_script_dir = Path(__file__).parent
_lib_path = _script_dir.parent / "lib"
if _lib_path.exists():
    sys.path.insert(0, str(_lib_path.parent))

import click
from lib.client import LazyJiraClient
from lib.output import error, format_output, format_table, success, warning

# ═══════════════════════════════════════════════════════════════════════════════
# CLI Definition
# ═══════════════════════════════════════════════════════════════════════════════


@click.group()
@click.option("--json", "output_json", is_flag=True, help="Output as JSON")
@click.option("--quiet", "-q", is_flag=True, help="Minimal output (just keys/ids)")
@click.option("--env-file", type=click.Path(), help="Environment file path")
@click.option("--profile", "-P", help="Jira profile name from ~/.jira/profiles.json")
@click.option("--debug", is_flag=True, help="Show debug information on errors")
@click.pass_context
def cli(ctx, output_json: bool, quiet: bool, env_file: str | None, profile: str | None, debug: bool):
    """Tempo Accounts management.

    Read and create Tempo customers/accounts and link an account to a Jira project.
    """
    ctx.ensure_object(dict)
    ctx.obj["json"] = output_json
    ctx.obj["quiet"] = quiet
    ctx.obj["debug"] = debug
    ctx.obj["client"] = LazyJiraClient(env_file=env_file, profile=profile)


@cli.group()
def customer():
    """Tempo customer (billing entity) management."""


@customer.command("create")
@click.argument("key")
@click.argument("name")
@click.option("--dry-run", is_flag=True, help="Show what would be created without making changes")
@click.pass_context
def customer_create(ctx, key: str, name: str, dry_run: bool):
    """Create a new Tempo customer.

    KEY: Short, stable customer key (e.g., NEWP)

    NAME: Full customer display name (e.g., "Example Customer GmbH")

    Example:

      tempo-account customer create NEWP "Example Customer GmbH"
    """
    client = ctx.obj["client"]

    if dry_run:
        warning("DRY RUN - No customer will be created")
        print("\nWould create Tempo customer:")
        print(f"  Key: {key}")
        print(f"  Name: {name}")
        return

    try:
        result = client.tempo_account_add_new_customer(key, name)
    except Exception as e:
        if ctx.obj["debug"]:
            raise
        error(f"Failed to create Tempo customer: {e}")
        sys.exit(1)

    if ctx.obj["quiet"]:
        print(key)
    elif ctx.obj["json"]:
        format_output(result, as_json=True)
    else:
        success(f"Created Tempo customer: {name}")
        print(f"  Key: {key}")


@cli.group()
def account():
    """Tempo account (cost-tracking entity) management."""


@account.command("create")
@click.argument("key")
@click.argument("name")
@click.option("--lead", required=True, help="Username of the account lead")
@click.option(
    "--customer-key",
    help="Key of an existing Tempo customer this account belongs to (omit for an account without customer)",
)
@click.option("--category", "category_key", help="Key of the Tempo account category (e.g. OPS)")
@click.option("--dry-run", is_flag=True, help="Show what would be created without making changes")
@click.pass_context
def account_create(
    ctx, key: str, name: str, lead: str, customer_key: str | None, category_key: str | None, dry_run: bool
):
    """Create a new Tempo account.

    KEY: Short, stable account key (e.g., NEWP)

    NAME: Full account display name (e.g., "Example Customer GmbH")

    --customer-key needs an existing Tempo customer (see: tempo-account
    customer create). Without it the account has no customer and is created
    as an open, non-global account.

    Examples:

      tempo-account account create NEWP "Example Customer GmbH" --lead jane.doe --customer-key NEWP

      tempo-account account create OPSNEWP "OPS Example Customer GmbH" --lead jane.doe --category OPS
    """
    client = ctx.obj["client"]

    data = _account_payload(key, name, lead, customer_key, category_key)

    if dry_run:
        warning("DRY RUN - No account will be created")
        print("\nWould create Tempo account:")
        print(f"  Name: {name}")
        _print_account(data)
        return

    try:
        result = client.tempo_account_add_account(data)
    except Exception as e:
        if ctx.obj["debug"]:
            raise
        error(f"Failed to create Tempo account: {e}")
        sys.exit(1)

    if ctx.obj["quiet"]:
        account_id = result.get("id") if isinstance(result, dict) else None
        print(account_id if account_id is not None else key)
    elif ctx.obj["json"]:
        format_output(result, as_json=True)
    else:
        success(f"Created Tempo account: {name}")
        _print_account(data)
        if isinstance(result, dict) and result.get("id") is not None:
            print(f"  Account ID: {result['id']}")
            print("  Note: use this Account ID with 'tempo-account account link' to attach it to a project.")


def _account_payload(key: str, name: str, lead: str, customer_key: str | None, category_key: str | None) -> dict:
    """Build the Tempo account payload. Optional parts are only sent when given."""
    data: dict = {"key": key, "name": name, "lead": {"name": lead}}
    if customer_key:
        data["customer"] = {"key": customer_key}
    else:
        # The payload shape that is known to work on Tempo Server without a customer.
        data["status"] = "OPEN"
        data["global"] = False
    if category_key:
        data["category"] = {"key": category_key}
    return data


def _print_account(data: dict) -> None:
    print(f"  Key: {data['key']}")
    print(f"  Lead: {data['lead']['name']}")
    print(f"  Customer: {data.get('customer', {}).get('key', '-')}")
    if "category" in data:
        print(f"  Category: {data['category']['key']}")


@account.command("link")
@click.argument("account_id", type=int)
@click.argument("project_key")
@click.option("--default", "default_account", is_flag=True, help="Mark this as the project's default account")
@click.option("--dry-run", is_flag=True, help="Show what would be linked without making changes")
@click.pass_context
def account_link(ctx, account_id: int, project_key: str, default_account: bool, dry_run: bool):
    """Link an existing Tempo account to a Jira project.

    ACCOUNT_ID: Numeric Tempo account id (printed by 'account create')

    PROJECT_KEY: Key of the Jira project to link the account to (e.g., NEWP)

    Example:

      tempo-account account link 42 NEWP --default
    """
    client = ctx.obj["client"]

    try:
        project = client.project(project_key)
    except Exception as e:
        error(f"Could not resolve project '{project_key}': {e}")
        sys.exit(1)

    project_id = project.get("id") if isinstance(project, dict) else None
    if not project_id:
        error(f"Project '{project_key}' has no numeric id in the API response")
        sys.exit(1)

    if dry_run:
        warning("DRY RUN - No link will be created")
        print("\nWould link Tempo account to project:")
        print(f"  Account ID: {account_id}")
        print(f"  Project: {project_key} (id={project_id})")
        print(f"  Default account: {default_account}")
        return

    try:
        result = client.tempo_account_associate_with_jira_project(
            account_id, project_id, default_account=default_account
        )
    except Exception as e:
        if ctx.obj["debug"]:
            raise
        error(f"Failed to link Tempo account to project: {e}")
        sys.exit(1)

    if ctx.obj["quiet"]:
        print(project_key)
    elif ctx.obj["json"]:
        format_output(result, as_json=True)
    else:
        success(f"Linked Tempo account {account_id} to project {project_key}")
        if default_account:
            print("  Marked as default account")


# ═══════════════════════════════════════════════════════════════════════════════
# Read commands
# ═══════════════════════════════════════════════════════════════════════════════

_ACCOUNT_API = "rest/tempo-accounts/1/account"


def _summarize_account(raw: dict, links: list | None = None) -> dict:
    """Reduce a Tempo account payload to the fields worth showing (no avatar URLs)."""
    lead = raw.get("lead") or {}
    customer = raw.get("customer") or {}
    category = raw.get("category") or {}
    summary: dict = {
        "id": raw.get("id"),
        "key": raw.get("key"),
        "name": raw.get("name"),
        "status": raw.get("status"),
        "global": raw.get("global"),
        "lead": {"name": lead.get("name"), "displayName": lead.get("displayName")} if lead else None,
        "customer": (
            {"id": customer.get("id"), "key": customer.get("key"), "name": customer.get("name")} if customer else None
        ),
        "category": (
            {"id": category.get("id"), "key": category.get("key"), "name": category.get("name")} if category else None
        ),
    }
    if links is None:
        links = raw.get("links")
    if links is not None:
        summary["projects"] = [
            {
                "id": link.get("scope"),
                "key": link.get("key"),
                "name": link.get("name"),
                "default": bool(link.get("defaultAccount")),
            }
            for link in links
            if link.get("scopeType", "PROJECT") == "PROJECT"
        ]
    return summary


def _fail(ctx, message: str, exc: Exception) -> None:
    if ctx.obj["debug"]:
        raise exc
    error(f"{message}: {exc}")
    sys.exit(1)


@account.command("get")
@click.argument("key")
@click.pass_context
def account_get(ctx, key: str):
    """Show one Tempo account with its customer, category, lead and linked projects.

    KEY: Account key (e.g., OPSNEWP, case-insensitive) or numeric account id
    (e.g., 42). An all-digit value is always treated as an id.

    --quiet prints only the numeric account id, which is what
    'account link' expects.

    Examples:

      tempo-account account get OPSNEWP

      tempo-account account get 42
    """
    client = ctx.obj["client"]
    # Tempo keys are upper case; upper-casing matches the case-insensitive list filters.
    path = f"{_ACCOUNT_API}/{key}" if key.isdigit() else f"{_ACCOUNT_API}/key/{key.upper()}"
    try:
        raw = client.get(path)
    except Exception as e:
        _fail(ctx, f"Could not read Tempo account '{key}'", e)
    if not isinstance(raw, dict) or raw.get("id") is None:
        error(f"Tempo account '{key}' not found")
        sys.exit(1)

    try:
        links = client.get(f"{_ACCOUNT_API}/{raw['id']}/link") or []
    except Exception as e:
        warning(f"Could not read the project links of '{key}': {e}")
        links = None

    data = _summarize_account(raw, links)

    if ctx.obj["quiet"]:
        print(data["id"])
    elif ctx.obj["json"]:
        format_output(data, as_json=True)
    else:
        _print_account_details(data)


def _print_account_details(data: dict) -> None:
    print(f"{data['key']}: {data['name']}")
    print(f"  ID: {data['id']}")
    print(f"  Status: {data['status'] or '-'}")
    lead = data["lead"] or {}
    lead_display = lead.get("name") or "-"
    if lead.get("displayName"):
        lead_display += f" ({lead['displayName']})"
    print(f"  Lead: {lead_display}")
    customer = data["customer"]
    print(f"  Customer: {customer['key']} - {customer['name']} (id={customer['id']})" if customer else "  Customer: -")
    category = data["category"]
    print(f"  Category: {category['key']} - {category['name']}" if category else "  Category: -")
    print(f"  Global: {data['global']}")
    if "projects" not in data:
        print("  Projects: (could not be read)")
    elif not data["projects"]:
        print("  Projects: -")
    else:
        print("  Projects:")
        for proj in data["projects"]:
            suffix = " (default)" if proj["default"] else ""
            print(f"    {proj['key']} - {proj['name']}{suffix}")


@account.command("list")
@click.option("--customer", "customer_key", help="Only accounts of this Tempo customer (customer key)")
@click.option("--project", "project_key", help="Only accounts linked to this Jira project (project key)")
@click.option("--include-archived", is_flag=True, help="Also list archived accounts")
@click.pass_context
def account_list(ctx, customer_key: str | None, project_key: str | None, include_archived: bool):
    """List Tempo accounts, optionally filtered by customer and/or linked project.

    Both filters can be combined. Lists the accounts the token may browse.

    Examples:

      tempo-account account list --customer NEWP

      tempo-account account list --project NEWP
    """
    client = ctx.obj["client"]
    try:
        raw_accounts = (
            client.tempo_account_get_accounts(skip_archived="false" if include_archived else "true", expand="true")
            or []
        )
    except Exception as e:
        _fail(ctx, "Could not read Tempo accounts", e)

    accounts = [_summarize_account(a) for a in raw_accounts if isinstance(a, dict)]

    if customer_key:
        wanted = customer_key.lower()
        accounts = [a for a in accounts if a["customer"] and str(a["customer"].get("key", "")).lower() == wanted]

    if project_key:
        wanted = project_key.lower()
        accounts = [
            a for a in accounts if any(str(p.get("key") or "").lower() == wanted for p in a.get("projects", []))
        ]

    accounts.sort(key=lambda a: str(a["key"]))

    if ctx.obj["quiet"]:
        for a in accounts:
            print(a["key"])
    elif ctx.obj["json"]:
        format_output(accounts, as_json=True)
    else:
        rows = [
            {
                "ID": a["id"],
                "KEY": a["key"],
                "NAME": a["name"],
                "STATUS": a["status"] or "",
                "CUSTOMER": (a["customer"] or {}).get("key") or "",
                "CATEGORY": (a["category"] or {}).get("key") or "",
                "LEAD": (a["lead"] or {}).get("name") or "",
                "PROJECTS": ", ".join(f"{p['key']}*" if p["default"] else str(p["key"]) for p in a.get("projects", [])),
            }
            for a in accounts
        ]
        print(format_table(rows, ["ID", "KEY", "NAME", "STATUS", "CUSTOMER", "CATEGORY", "LEAD", "PROJECTS"]))
        if any(p["default"] for a in accounts for p in a.get("projects", [])):
            print("\n* = default account of that project")


@customer.command("list")
@click.option("--search", help="Only customers whose key or name contains this text")
@click.pass_context
def customer_list(ctx, search: str | None):
    """List Tempo customers.

    --quiet prints only the customer keys.

    Example:

      tempo-account customer list --search example
    """
    client = ctx.obj["client"]
    try:
        raw_customers = client.tempo_account_get_customers(query=search) or []
    except Exception as e:
        _fail(ctx, "Could not read Tempo customers", e)

    customers = [
        {"id": c.get("id"), "key": c.get("key"), "name": c.get("name")} for c in raw_customers if isinstance(c, dict)
    ]
    customers.sort(key=lambda c: str(c["key"]))

    if ctx.obj["quiet"]:
        for c in customers:
            print(c["key"])
    elif ctx.obj["json"]:
        format_output(customers, as_json=True)
    else:
        rows = [{"ID": c["id"], "KEY": c["key"], "NAME": c["name"]} for c in customers]
        print(format_table(rows, ["ID", "KEY", "NAME"]))


if __name__ == "__main__":
    cli()
