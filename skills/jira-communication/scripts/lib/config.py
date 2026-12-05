# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Lufox Digital GmbH

"""Environment configuration handling for Jira CLI scripts."""

import json
import os
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

# === INLINE_START: config ===

# Ensure UTF-8 output on Windows — reuse the shared helper so behavior
# stays in sync (see output.py for the full rationale).
if sys.platform == "win32":
    from .output import _ensure_utf8_streams

    _ensure_utf8_streams()


def normalize_netloc(url: str) -> str:
    """Normalize a URL's netloc by lowercasing and stripping default ports."""
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    scheme = parsed.scheme.lower()
    if scheme == "https" and host.endswith(":443"):
        host = host[:-4]
    elif scheme == "http" and host.endswith(":80"):
        host = host[:-3]
    return host


# Jira sites that moved to another host name. A configured JIRA_URL on the
# old host is used as the new one at load time, so an unchanged ~/.env.jira or
# profiles.json keeps working; jira-setup.py --fix-jira-url rewrites the files.
MOVED_JIRA_HOSTS = {"jira.netresearch.de": "jira.lufox.de"}

_moved_host_notices: set[str] = set()


def moved_jira_url(url: str) -> str | None:
    """Return ``url`` on its new host when its host moved, else None.

    Only an exact host match (case-insensitive, default port ignored) on http
    or https counts; the result is always https and keeps path and query.
    """
    if not isinstance(url, str):
        return None
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in ("http", "https"):
        return None
    new_host = MOVED_JIRA_HOSTS.get(normalize_netloc(url.strip()))
    if new_host is None:
        return None
    return parsed._replace(scheme="https", netloc=new_host).geturl()


def apply_moved_host(url: str) -> str:
    """Map a JIRA_URL on a moved host to the new host, with a one-time notice.

    The notice goes to stderr once per old host and process, and not at all
    when ``JIRA_HOST_NOTICE_SHOWN`` is set in the environment (a parent already
    printed it; printing sets it for child processes). Any other URL is
    returned unchanged.
    """
    new_url = moved_jira_url(url)
    if new_url is None:
        return url
    old_host = normalize_netloc(url.strip())
    # JIRA_HOST_NOTICE_SHOWN: a parent process (another skill's runner, or
    # this one) already printed the notice; its children stay quiet.
    if old_host not in _moved_host_notices and not os.environ.get("JIRA_HOST_NOTICE_SHOWN"):
        _moved_host_notices.add(old_host)
        os.environ["JIRA_HOST_NOTICE_SHOWN"] = "1"
        new_base = f"https://{MOVED_JIRA_HOSTS[old_host]}"
        print(
            f"JIRA_URL points to {old_host}; using {new_base} — update your config: "
            "uv run scripts/core/jira-setup.py --fix-jira-url",
            file=sys.stderr,
        )
    return new_url


def _same_jira_host(url_a: str, url_b: str) -> bool:
    """Whether two URLs name the same Jira site, a moved host counting as its new one."""
    host_a = normalize_netloc(moved_jira_url(url_a) or url_a)
    host_b = normalize_netloc(moved_jira_url(url_b) or url_b)
    return bool(host_a) and host_a == host_b


DEFAULT_ENV_FILE = Path.home() / ".env.jira"
PROFILES_FILE = Path.home() / ".jira" / "profiles.json"

# Cloud authentication: JIRA_USERNAME + JIRA_API_TOKEN
# Server/DC authentication: JIRA_PERSONAL_TOKEN (PAT)
REQUIRED_URL = "JIRA_URL"
CLOUD_VARS = ["JIRA_USERNAME", "JIRA_API_TOKEN"]
SERVER_VARS = ["JIRA_PERSONAL_TOKEN"]
OPTIONAL_VARS = ["JIRA_CLOUD"]
ALL_VARS = [REQUIRED_URL] + CLOUD_VARS + SERVER_VARS + OPTIONAL_VARS


def load_env(env_file: str | None = None) -> dict:
    """Load configuration from file with environment variable fallback.

    Priority order:
    1. Explicit env_file parameter (must exist if specified)
    2. ~/.env.jira (if exists)
    3. Environment variables (fallback for missing values)

    Supports two authentication modes:
    - Cloud: JIRA_URL + JIRA_USERNAME + JIRA_API_TOKEN
    - Server/DC: JIRA_URL + JIRA_PERSONAL_TOKEN

    Args:
        env_file: Path to environment file. If specified, file must exist.

    Returns:
        Dictionary of configuration values

    Raises:
        FileNotFoundError: If explicit env_file doesn't exist
    """
    config = {}
    path = Path(env_file) if env_file else DEFAULT_ENV_FILE

    # Load from file if it exists (or raise if explicitly specified but missing)
    if path.exists():
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, _, value = line.partition("=")
                    key = key.strip()
                    # Strip optional 'export' prefix (bash compatibility)
                    if key.startswith("export "):
                        key = key[7:].strip()
                    config[key] = value.strip().strip('"').strip("'")
    elif env_file:
        # Explicit file was specified but doesn't exist
        raise FileNotFoundError(f"Environment file not found: {path}")

    # Fill in missing values from environment variables
    for var in ALL_VARS:
        if var not in config and var in os.environ:
            config[var] = os.environ[var]

    if config.get(REQUIRED_URL):
        config[REQUIRED_URL] = apply_moved_host(config[REQUIRED_URL])

    return config


_ENV_URL_PREFIX = re.compile(r"^[ \t]*(?:export[ \t]+)?JIRA_URL[ \t]*=[ \t]*")


def _write_with_backup(path: Path, new_text: str) -> Path:
    """Back up ``path`` next to itself, then replace its content.

    Backup and new file keep the original permission bits; the backup name
    carries a UTC timestamp and is never overwritten. A symlinked config file
    is edited at its target, so the link stays a link.
    """
    path = Path(os.path.realpath(path))
    mode = path.stat().st_mode & 0o777
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    backup = path.with_name(f"{path.name}.bak-{stamp}")
    original = path.read_bytes()
    fd = os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    with os.fdopen(fd, "wb") as f:
        f.write(original)
    os.chmod(backup, mode)

    tmp = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(new_text)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return backup


def fix_moved_url_in_env_file(path: Path, dry_run: bool = False) -> Path | None:
    """Rewrite a JIRA_URL on a moved host in an env file, in place.

    Only the URL inside the value changes; quotes, ``export``, comments and
    every other line stay byte for byte. Nothing is written when no line
    needs a change, or with ``dry_run``.

    Returns:
        The backup path (with ``dry_run``: ``path`` itself, nothing written),
        or None when the file did not need a change
    """
    text = path.read_bytes().decode("utf-8")
    lines = text.splitlines(keepends=True)
    changed = False
    for i, line in enumerate(lines):
        body = line.rstrip("\r\n")
        ending = line[len(body) :]
        match = _ENV_URL_PREFIX.match(body)
        if not match:
            continue
        rest = body[match.end() :]
        value = rest.rstrip()
        inner = value.strip('"').strip("'")
        new_inner = moved_jira_url(inner)
        if new_inner is None:
            continue
        lines[i] = match.group(0) + value.replace(inner, new_inner, 1) + rest[len(value) :] + ending
        changed = True
    if not changed:
        return None
    if dry_run:
        return path
    return _write_with_backup(path, "".join(lines))


def fix_moved_urls_in_profiles(path: Path, dry_run: bool = False) -> Path | None:
    """Rewrite profile URLs on a moved host in profiles.json, in place.

    The file is edited as text so formatting and key order stay; the result
    is parsed again and must differ from the original only in those URLs.

    Returns:
        The backup path (with ``dry_run``: ``path`` itself, nothing written),
        or None when no profile needed a change

    Raises:
        ValueError: If the file is not valid profiles JSON, or the text edit
            would change anything besides the profile URLs
    """
    text = path.read_bytes().decode("utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in {path}: {e}") from e
    profiles = data.get("profiles") if isinstance(data, dict) else None
    if not isinstance(profiles, dict):
        raise ValueError(f"Invalid profiles format: missing 'profiles' key in {path}")

    expected = json.loads(text)
    new_text = text
    needed = False
    for name, prof in profiles.items():
        url = prof.get("url") if isinstance(prof, dict) else None
        new_url = moved_jira_url(url) if isinstance(url, str) else None
        if new_url is None:
            continue
        needed = True
        expected["profiles"][name]["url"] = new_url
        new_text = new_text.replace(json.dumps(url), json.dumps(new_url))
    if not needed:
        return None
    if json.loads(new_text) != expected:
        raise ValueError(
            f"{path}: the old URL is written in another form or also appears outside a profile's 'url' field; "
            "edit it by hand"
        )
    if dry_run:
        return path
    return _write_with_backup(path, new_text)


def validate_config(config: dict) -> list:
    """Validate configuration has all required variables.

    Supports two authentication modes:
    - Cloud: JIRA_URL + JIRA_USERNAME + JIRA_API_TOKEN
    - Server/DC: JIRA_URL + JIRA_PERSONAL_TOKEN

    Args:
        config: Configuration dictionary

    Returns:
        List of validation errors (empty if valid)
    """
    errors = []

    # JIRA_URL is always required
    if REQUIRED_URL not in config or not config[REQUIRED_URL]:
        errors.append(f"Missing required variable: {REQUIRED_URL}")

    # Validate URL format
    if REQUIRED_URL in config and config[REQUIRED_URL]:
        url = config[REQUIRED_URL]
        if not url.startswith(("http://", "https://")):
            errors.append(f"JIRA_URL must start with http:// or https://: {url}")

    # Check for valid authentication configuration
    has_cloud_auth = all(config.get(var) for var in CLOUD_VARS)
    has_server_auth = config.get("JIRA_PERSONAL_TOKEN")

    if not has_cloud_auth and not has_server_auth:
        errors.append(
            "Missing authentication credentials. Provide either:\n"
            "    - JIRA_USERNAME + JIRA_API_TOKEN (for Cloud)\n"
            "    - JIRA_PERSONAL_TOKEN (for Server/DC)"
        )

    return errors


def get_auth_mode(config: dict) -> str:
    """Determine authentication mode from config.

    Args:
        config: Configuration dictionary

    Returns:
        'cloud' for Cloud auth, 'pat' for Personal Access Token
    """
    if config.get("JIRA_PERSONAL_TOKEN"):
        return "pat"
    return "cloud"


def load_profiles() -> dict:
    """Load and validate profiles from ~/.jira/profiles.json.

    Returns:
        Parsed profiles dictionary

    Raises:
        FileNotFoundError: If profiles.json doesn't exist
        ValueError: If profiles.json is invalid
    """
    if not PROFILES_FILE.exists():
        raise FileNotFoundError(f"Profiles file not found: {PROFILES_FILE}")

    try:
        data = json.loads(PROFILES_FILE.read_text())
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in {PROFILES_FILE}: {e}") from e

    if not isinstance(data, dict) or "profiles" not in data:
        raise ValueError(f"Invalid profiles format: missing 'profiles' key in {PROFILES_FILE}")

    if not isinstance(data["profiles"], dict) or not data["profiles"]:
        raise ValueError(f"No profiles defined in {PROFILES_FILE}")

    return data


def resolve_profile(
    issue_key: str | None = None, url: str | None = None, profile: str | None = None, project_dir: str | None = None
) -> dict:
    """Resolve a Jira profile using the priority algorithm.

    Priority:
    1. Explicit profile name
    2. Full Jira URL → match host against profile.url
    3. Ticket key → match project prefix against profiles[].projects
    4. .jira-profile file in project directory
    5. Default profile from profiles.json

    Args:
        issue_key: Jira issue key (e.g. WEB-1381)
        url: Full Jira URL
        profile: Explicit profile name
        project_dir: Project directory path to check for .jira-profile

    Returns:
        Profile configuration dictionary with 'name' key added

    Raises:
        FileNotFoundError: If profiles.json doesn't exist
        ValueError: If profile cannot be resolved or is ambiguous
    """
    data = load_profiles()
    profiles = data["profiles"]

    # Step 1: Explicit profile name
    if profile:
        if profile not in profiles:
            available = ", ".join(sorted(profiles.keys()))
            raise ValueError(f"Profile '{profile}' not found. Available: {available}")
        result = dict(profiles[profile])
        result["name"] = profile
        return result

    # Step 2: Full Jira URL → match host (normalized to strip default ports)
    # An exact host match wins over a match through a moved host, so a
    # new-host URL picks a new-host profile even when an old-host profile
    # is still configured next to it.
    if url:
        input_host = normalize_netloc(url)
        if input_host:
            for same_site in (
                lambda prof_url: normalize_netloc(prof_url) == input_host,
                lambda prof_url: _same_jira_host(url, prof_url),
            ):
                for name, prof in profiles.items():
                    if same_site(prof.get("url", "")):
                        result = dict(prof)
                        result["name"] = name
                        return result

    # Step 3: Ticket key → match project prefix
    if issue_key:
        match = re.match(r"^([A-Z][A-Z0-9_]+)-\d+$", issue_key)
        if match:
            prefix = match.group(1)
            matching_profiles = []
            for name, prof in profiles.items():
                projects = prof.get("projects")
                if isinstance(projects, list) and prefix in projects:
                    matching_profiles.append(name)

            if len(matching_profiles) == 1:
                result = dict(profiles[matching_profiles[0]])
                result["name"] = matching_profiles[0]
                return result
            elif len(matching_profiles) > 1:
                names = ", ".join(sorted(matching_profiles))
                raise ValueError(f"{prefix} found in profiles: {names}. Use --profile to disambiguate.")

    # Step 4: .jira-profile file in project directory
    if project_dir:
        profile_file = Path(project_dir) / ".jira-profile"
        if profile_file.exists():
            dir_profile = profile_file.read_text().strip()
            if dir_profile in profiles:
                result = dict(profiles[dir_profile])
                result["name"] = dir_profile
                return result
            else:
                print(
                    f"⚠ .jira-profile references unknown profile '{dir_profile}', skipping",
                    file=sys.stderr,
                )

    # Step 5: Default profile
    default_name = data.get("default")
    if default_name and default_name in profiles:
        result = dict(profiles[default_name])
        result["name"] = default_name
        return result

    # No match found
    available = ", ".join(sorted(profiles.keys()))
    raise ValueError(f"Could not resolve profile. Available profiles: {available}. Use --profile to specify one.")


def is_cloud_url(url: str) -> bool:
    """Check if a Jira URL points to Atlassian Cloud.

    Uses strict domain matching: must be exactly 'atlassian.net' or end with
    '.atlassian.net'. This prevents bypass via malicious domains like
    'attacker-atlassian.net.evil.com'.

    Args:
        url: Jira instance URL

    Returns:
        True if the URL is an Atlassian Cloud instance
    """
    netloc = urlparse(url).netloc.lower()
    return netloc == "atlassian.net" or netloc.endswith(".atlassian.net")


def resolve_is_cloud(config: dict) -> bool:
    """Whether ``config`` describes a Jira Cloud site.

    ``JIRA_CLOUD`` set to ``true`` or ``false`` (case-insensitive) wins, so a
    Cloud site behind a proxy or custom domain can be declared as Cloud. Any
    other value, or no value, falls back to ``is_cloud_url(JIRA_URL)``.

    Args:
        config: Configuration dictionary

    Returns:
        True if the site is to be treated as Jira Cloud
    """
    cloud_setting = str(config.get("JIRA_CLOUD", "")).strip().lower()
    if cloud_setting in ("true", "false"):
        return cloud_setting == "true"
    return is_cloud_url(config.get("JIRA_URL", "") or "")


def profile_to_config(prof: dict) -> dict:
    """Convert a profile dict to the env-style config dict used by the client.

    Args:
        prof: Profile dictionary from profiles.json

    Returns:
        Config dictionary compatible with validate_config/get_jira_client

    Raises:
        ValueError: If required fields are missing
    """
    url = prof.get("url")
    if not url:
        raise ValueError("Profile is missing required 'url' field")
    config = {"JIRA_URL": apply_moved_host(url)}

    auth = prof.get("auth", "pat")
    if auth == "cloud":
        if not prof.get("username") or not prof.get("api_token"):
            raise ValueError("Profile is missing required 'username' and/or 'api_token' fields for cloud auth")
        config["JIRA_USERNAME"] = prof["username"]
        config["JIRA_API_TOKEN"] = prof["api_token"]
    else:
        if not prof.get("token"):
            raise ValueError("Profile is missing required 'token' field for PAT auth")
        config["JIRA_PERSONAL_TOKEN"] = prof["token"]

    if "cloud" in prof:
        if not isinstance(prof["cloud"], bool):
            raise ValueError("Profile field 'cloud' must be true or false")
        config["JIRA_CLOUD"] = "true" if prof["cloud"] else "false"

    return config


def load_config(
    profile: str | None = None, env_file: str | None = None, issue_key: str | None = None, url: str | None = None
) -> dict:
    """Unified configuration loader combining profiles and legacy env files.

    Priority:
    1. Explicit --env-file → legacy env file behavior
    2. profiles.json exists → profile resolution
    3. Legacy fallback → ~/.env.jira

    Args:
        profile: Explicit profile name
        env_file: Explicit env file path
        issue_key: Issue key for auto-resolution
        url: Jira URL for auto-resolution

    Returns:
        Config dictionary ready for get_jira_client
    """
    # --env-file always takes precedence
    if env_file:
        return load_env(env_file)

    # Try profile resolution if profiles.json exists
    if PROFILES_FILE.exists():
        try:
            cwd = os.getcwd()
        except OSError:
            cwd = None

        prof = resolve_profile(
            issue_key=issue_key,
            url=url,
            profile=profile,
            project_dir=cwd,
        )
        return profile_to_config(prof)

    # Explicit --profile but no profiles.json
    if profile:
        raise FileNotFoundError(
            f"Profile '{profile}' requested but {PROFILES_FILE} does not exist.\n"
            f"  Run: uv run scripts/core/jira-setup.py --profile {profile}"
        )

    # Legacy fallback
    return load_env()


# ═══════════════════════════════════════════════════════════════════════════════
# Workflow status sets (qa / working / resolved) used by intent verbs
# ═══════════════════════════════════════════════════════════════════════════════

DEFAULT_QA_STATUSES = (
    "QA",
    "Review",
    "In Review",
    "Code Review",
    "Ready for QA",
    "QA2",
    "UAT",
    "Acceptance",
    "Testing",
)
# "QA failed" semantically reads like a QA stage, but functionally it's a
# reject-target ("review verdict: send back to dev"). Putting it in the working
# set means `QA → QA failed` correctly classifies as REJECT rather than FORWARD.
DEFAULT_WORKING_STATUSES = (
    "In Progress",
    "Open",
    "Reopened",
    "To Do",
    "In Development",
    "Backlog",
    "QA failed",
)
DEFAULT_RESOLVED_STATUSES = (
    "Closed",
    "Resolved",
    "Done",
    "Won't Fix",
    "Cancelled",
)


def _split_csv(value: str | None) -> list[str] | None:
    if not value:
        return None
    return [item.strip() for item in value.split(",") if item.strip()]


def _settings_profile(profile: str | None, issue_key: str | None, url: str | None) -> dict:
    """The profile that supplies workflow settings, or ``{}`` without one.

    Resolution mirrors :func:`load_config`, so the profile that authenticates
    also supplies the settings. A missing or unresolvable profile is not an
    error here: the caller falls back to env vars and defaults.
    """
    if not PROFILES_FILE.exists():
        return {}
    try:
        cwd = os.getcwd()
    except OSError:
        cwd = None
    try:
        return resolve_profile(profile=profile, issue_key=issue_key, url=url, project_dir=cwd)
    except (ValueError, FileNotFoundError):
        return {}


def _resolve_name_set(prof: dict, profile_key: str, env_key: str, defaults: tuple[str, ...]) -> frozenset[str]:
    """A name set from the profile field, else the env var, else ``defaults``."""
    from_profile = prof.get(profile_key)
    if isinstance(from_profile, list) and from_profile:
        return frozenset(str(s) for s in from_profile)
    from_env = _split_csv(os.environ.get(env_key))
    if from_env:
        return frozenset(from_env)
    return frozenset(defaults)


def load_status_sets(
    profile: str | None = None,
    issue_key: str | None = None,
    url: str | None = None,
) -> dict[str, frozenset[str]]:
    """Resolve qa / working / resolved status name sets.

    Profile resolution mirrors :func:`load_config` — explicit profile name
    wins, otherwise falls back to issue-key project prefix, URL host, the
    project-directory ``.jira-profile`` marker, or the default profile from
    ``profiles.json``. This keeps CLI behaviour consistent: the same profile
    that authenticates also supplies the workflow status sets.

    Priority per set: profile field → env var → built-in default.

    Profile fields: ``qa_status_names``, ``working_status_names``,
    ``resolved_status_names`` (each a JSON list).

    Env vars: ``JIRA_QA_STATUS_NAMES``, ``JIRA_WORKING_STATUS_NAMES``,
    ``JIRA_RESOLVED_STATUS_NAMES`` (comma-separated).
    """
    prof = _settings_profile(profile, issue_key, url)
    return {
        "qa": _resolve_name_set(prof, "qa_status_names", "JIRA_QA_STATUS_NAMES", DEFAULT_QA_STATUSES),
        "working": _resolve_name_set(
            prof, "working_status_names", "JIRA_WORKING_STATUS_NAMES", DEFAULT_WORKING_STATUSES
        ),
        "resolved": _resolve_name_set(
            prof, "resolved_status_names", "JIRA_RESOLVED_STATUS_NAMES", DEFAULT_RESOLVED_STATUSES
        ),
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Issue types the claim hint skips
# ═══════════════════════════════════════════════════════════════════════════════

# The issue type of the bootstrap issue ``jira-create.py project
# --bootstrap-issues`` creates as KEY-1. It carries project settings and is
# never worked on, so a "claim it" hint after editing it is noise.
BOOTSTRAP_ISSUE_TYPE = "Issue Number One"
DEFAULT_CLAIM_EXEMPT_ISSUE_TYPES = (BOOTSTRAP_ISSUE_TYPE,)


def load_claim_exempt_issue_types(
    profile: str | None = None,
    issue_key: str | None = None,
    url: str | None = None,
) -> frozenset[str]:
    """Issue type names that never get the "claim it" hint.

    Profile resolution as in :func:`load_status_sets`. Priority: profile field
    ``claim_exempt_issue_types`` (JSON list) → env var
    ``JIRA_CLAIM_EXEMPT_ISSUE_TYPES`` (comma-separated) → built-in default
    (the bootstrap issue type). Names match exactly, as status names do.
    """
    prof = _settings_profile(profile, issue_key, url)
    return _resolve_name_set(
        prof, "claim_exempt_issue_types", "JIRA_CLAIM_EXEMPT_ISSUE_TYPES", DEFAULT_CLAIM_EXEMPT_ISSUE_TYPES
    )


# === INLINE_END: config ===
