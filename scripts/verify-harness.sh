#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Netresearch DTT GmbH
# verify-harness.sh — Portable harness consistency checker
# Checks AGENTS.md and related files for agent harness maturity.
# Dependencies: coreutils + git (jq optional, graceful fallback)
set -euo pipefail

# ---------------------------------------------------------------------------
# Globals
# ---------------------------------------------------------------------------
ERRORS=0
WARNINGS=0
FORMAT=""
MAX_LEVEL=3
SINGLE_CHECK=""
STATUS_ONLY=false
PLATFORM="${PLATFORM:-}"

# File names and platform/format identifiers used in more than one place
readonly AGENTS_MD="AGENTS.md"
readonly GITLAB_CI_FILE=".gitlab-ci.yml"
readonly COMPOSER_JSON="composer.json"
readonly GITHUB="github"
readonly GITLAB="gitlab"
readonly FORGEJO="forgejo"

# Collected output lines (for final rendering)
declare -a OUTPUT_LINES=()
declare -a GITHUB_LINES=()
declare -a GITLAB_LINES=()

# Per-level pass/total counters
declare -A LEVEL_PASS=( [1]=0 [2]=0 [3]=0 )
declare -A LEVEL_TOTAL=( [1]=0 [2]=0 [3]=0 )

# Track the first failing level-1 suggestion for --status
NEXT_STEP=""

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
usage() {
    cat <<'USAGE'
Usage: verify-harness.sh [OPTIONS]

Verify agent harness consistency in the current repository.
Must be run from the repo root.

Options:
  --format=text     Plain text output (default for terminals)
  --format=github   GitHub Actions annotations (auto-detected in CI)
  --format=gitlab   GitLab CI section annotations (auto-detected in CI)
  --platform=P      Target platform: github, gitlab or forgejo (auto-detected
                    from CI environment or git remote URL if not specified)
  --level=N         Only check up to level N (1, 2, or 3; default: all)
  --check=NAME      Run single check category: refs, commands, drift, structure
  --status          Show current maturity level summary only
  --help            Show this help message

Exit codes:
  0  All checks pass
  1  Errors found (Level 1/2 failures)
  2  Only warnings (Level 3 suggestions)
USAGE
    exit 0
}

# Detect output format: github if running in CI, otherwise text
detect_format() {
    if [[ -n "$FORMAT" ]]; then
        return
    fi
    if [[ "${GITHUB_ACTIONS:-}" == "true" ]]; then
        FORMAT="$GITHUB"
    elif [[ "${GITLAB_CI:-}" == "true" ]]; then
        FORMAT="$GITLAB"
    else
        FORMAT="text"
    fi
}

# Print the lower-cased host of a git remote URL, or nothing for a local path.
# Handles scheme URLs (https://user@host:port/path, ssh://git@host/path) and
# the scp-like form ([user@]host:path) that git uses when no slash precedes
# the first colon.
remote_host() {
    local url="$1" host=""
    if [[ "$url" == *"://"* ]]; then
        host="${url#*://}"
        host="${host%%/*}"
        host="${host##*@}"
        host="${host%%:*}"
    elif [[ "$url" =~ ^([^/@]+@)?([^/:]+): ]]; then
        host="${BASH_REMATCH[2]}"
    fi
    printf '%s\n' "${host,,}"
}

# Detect hosting platform from CI env, git remote, or flag
detect_platform() {
    if [[ -n "$PLATFORM" ]]; then
        if [[ "$PLATFORM" != "$GITHUB" && "$PLATFORM" != "$GITLAB" && "$PLATFORM" != "$FORGEJO" ]]; then
            echo "Error: Unsupported PLATFORM '${PLATFORM}'. Expected 'github', 'gitlab' or 'forgejo'." >&2
            exit 1
        fi
        return
    fi
    if [[ "${GITHUB_ACTIONS:-}" == "true" ]]; then
        # Forgejo/Gitea Actions also export GITHUB_ACTIONS=true. They are told
        # apart by what their runners set, not by the server's hostname: a
        # GitHub Enterprise Server can run on any hostname. The Forgejo runner
        # sets FORGEJO_ACTIONS=true (Forgejo Actions reference), the Gitea
        # act_runner sets GITEA_ACTIONS=true, and both point GITHUB_API_URL at
        # <instance>/api/v1, where GitHub uses api.github.com or /api/v3.
        if [[ "${FORGEJO_ACTIONS:-}" == "true" || "${GITEA_ACTIONS:-}" == "true" \
            || "${GITHUB_API_URL:-}" == */api/v1 ]]; then
            PLATFORM="$FORGEJO"
        else
            PLATFORM="$GITHUB"
        fi
        return
    fi
    if [[ "${GITLAB_CI:-}" == "true" ]]; then
        PLATFORM="$GITLAB"
        return
    fi
    # Only the remote's HOST names the platform. The whole URL also holds the
    # owner and repository name, so git@github.com:org/gitea-tools.git or
    # git@gitlab.com:team/github-tools.git would match the wrong name.
    local remote_url="" host=""
    remote_url=$(git remote get-url origin 2>/dev/null || true)
    host=$(remote_host "$remote_url")
    if [[ "$host" == *"$FORGEJO"* || "$host" == *"gitea"* ]]; then
        PLATFORM="$FORGEJO"
    elif [[ "$host" == *"$GITHUB"* ]]; then
        PLATFORM="$GITHUB"
    elif [[ "$host" == *"$GITLAB"* ]]; then
        PLATFORM="$GITLAB"
    elif [[ -f "$GITLAB_CI_FILE" ]]; then
        # Infer GitLab from CI config presence (e.g. self-hosted GitLab)
        PLATFORM="$GITLAB"
    elif [[ -d ".forgejo" || -d ".gitea" ]]; then
        # Infer Forgejo/Gitea from config presence (self-hosted)
        PLATFORM="$FORGEJO"
    elif [[ -d ".github" ]]; then
        PLATFORM="$GITHUB"
    else
        PLATFORM="$GITHUB"
    fi
}

# Record a passing check
pass() {
    local level="$1"
    local msg="$2"
    (( LEVEL_PASS[$level]++ )) || true
    (( LEVEL_TOTAL[$level]++ )) || true
    OUTPUT_LINES+=("  PASS|${level}|${msg}")
}

# Record a failing check (error)
fail() {
    local level="$1"
    local msg="$2"
    local file="${3-AGENTS.md}"
    (( ERRORS++ )) || true
    (( LEVEL_TOTAL[$level]++ )) || true
    OUTPUT_LINES+=("  FAIL|${level}|${msg}")
    GITHUB_LINES+=("::error file=${file}::${msg} -- required for Level ${level} harness maturity")
    GITLAB_LINES+=("ERROR: [Level ${level}] ${msg}${file:+ (${file})}")
    # Capture first actionable suggestion for --status
    if [[ -z "$NEXT_STEP" ]]; then
        NEXT_STEP="$msg"
    fi
}

# Record a warning
warn() {
    local level="$1"
    local msg="$2"
    local file="${3-AGENTS.md}"
    (( WARNINGS++ )) || true
    (( LEVEL_TOTAL[$level]++ )) || true
    OUTPUT_LINES+=("  WARN|${level}|${msg}")
    GITHUB_LINES+=("::warning file=${file}::${msg}")
    GITLAB_LINES+=("WARNING: [Level ${level}] ${msg}${file:+ (${file})}")
    if [[ -z "$NEXT_STEP" ]]; then
        NEXT_STEP="$msg"
    fi
}

# ---------------------------------------------------------------------------
# Level 1 checks — Basic
# ---------------------------------------------------------------------------
check_agents_md_exists() {
    if [[ -f "$AGENTS_MD" ]]; then
        pass 1 "AGENTS.md exists"
    else
        fail 1 "AGENTS.md missing at repo root"
    fi
}

check_agents_md_length() {
    if [[ ! -f "$AGENTS_MD" ]]; then
        fail 1 "AGENTS.md length check skipped (file missing)"
        return
    fi
    local lines
    lines=$(wc -l < "$AGENTS_MD")
    if (( lines < 150 )); then
        pass 1 "AGENTS.md is index-format (${lines} lines)"
    else
        fail 1 "AGENTS.md is ${lines} lines (should be under 150)"
    fi
}

check_agents_md_commands() {
    if [[ ! -f "$AGENTS_MD" ]]; then
        fail 1 "Commands section check skipped (AGENTS.md missing)"
        return
    fi
    if grep -qi '^## *\(available \)\?commands' "$AGENTS_MD"; then
        pass 1 "Commands section found"
    else
        fail 1 "AGENTS.md missing ## Commands section"
    fi
}

check_docs_exists() {
    if [[ -d "docs" ]]; then
        pass 1 "docs/ directory exists"
    else
        fail 1 "docs/ directory missing" ""
    fi
}

run_level1() {
    check_agents_md_exists
    check_agents_md_length
    check_agents_md_commands
    check_docs_exists
}

# ---------------------------------------------------------------------------
# Level 2 checks — Verified
# ---------------------------------------------------------------------------

# Check that all local file references in AGENTS.md resolve
check_refs() {
    if [[ ! -f "$AGENTS_MD" ]]; then
        fail 2 "Reference check skipped (AGENTS.md missing)"
        return
    fi
    local has_broken=false
    # Extract markdown links: [text](path) — skip http(s):// and #anchors
    while IFS= read -r ref; do
        # Strip anchor (#...) and query string (?...)
        local clean
        clean="${ref%%#*}"
        clean="${clean%%\?*}"
        # Skip empty after stripping
        [[ -z "$clean" ]] && continue
        # Skip URLs
        [[ "$clean" =~ ^https?:// ]] && continue
        # Check if file/dir exists
        if [[ ! -e "$clean" ]]; then
            warn 2 "Broken reference in AGENTS.md: ${ref} -> ${clean} not found"
            has_broken=true
        fi
    done < <(grep -oP '\]\(\K[^)]+' "$AGENTS_MD" 2>/dev/null || true)

    if [[ "$has_broken" == false ]]; then
        pass 2 "All references resolve"
    fi
}

# Check that documented commands have matching targets/scripts
check_commands() {
    if [[ ! -f "$AGENTS_MD" ]]; then
        fail 2 "Command check skipped (AGENTS.md missing)"
        return
    fi

    local found_any=false

    # -- Makefile targets --
    if [[ -f "Makefile" ]]; then
        found_any=true
        local has_make_issue=false
        while IFS= read -r target; do
            # Check if Makefile defines this target (pattern: "target:" at start of line)
            if ! grep -qE "^${target}[[:space:]]*:" "Makefile"; then
                warn 2 "make ${target}: no matching Makefile target (warning)"
                has_make_issue=true
            fi
        done < <(grep -oP '`make\s+\K[a-zA-Z0-9_-]+' "$AGENTS_MD" 2>/dev/null || true)
        if [[ "$has_make_issue" == false ]]; then
            local make_count
            make_count=$(grep -oP '`make\s+\K[a-zA-Z0-9_-]+' "$AGENTS_MD" 2>/dev/null | wc -l || true)
            if [[ "$make_count" -gt 0 ]]; then
                pass 2 "All make targets verified (${make_count} targets)"
            fi
        fi
    fi

    # -- composer.json scripts --
    if [[ -f "$COMPOSER_JSON" ]]; then
        found_any=true
        local has_composer_issue=false
        # Built-in composer commands that are NOT user-defined scripts
        local composer_builtins="install|update|require|remove|dump-autoload|dumpautoload|clear-cache|clearcache|config|create-project|exec|global|init|outdated|prohibits|why|why-not|search|self-update|selfupdate|show|status|validate|archive|browse|check-platform-reqs|diagnose|fund|licenses|run-script|suggests|upgrade"
        while IFS= read -r script; do
            # Skip built-in composer commands
            if echo "$script" | grep -qE "^(${composer_builtins})$"; then
                continue
            fi
            # Look for the script name in composer.json's scripts section
            # Using grep since jq is optional
            if ! grep -qE "\"${script}\"" "$COMPOSER_JSON"; then
                warn 2 "composer ${script}: no matching composer.json script (warning)"
                has_composer_issue=true
            fi
        done < <(grep -oP '`composer\s+\K[a-zA-Z0-9:_-]+' "$AGENTS_MD" 2>/dev/null || true)
        if [[ "$has_composer_issue" == false ]]; then
            local composer_count
            composer_count=$(grep -oP '`composer\s+\K[a-zA-Z0-9:_-]+' "$AGENTS_MD" 2>/dev/null | wc -l || true)
            if [[ "$composer_count" -gt 0 ]]; then
                pass 2 "All composer scripts verified (${composer_count} scripts)"
            fi
        fi
    fi

    # -- package.json scripts --
    if [[ -f "package.json" ]]; then
        found_any=true
        local has_npm_issue=false
        while IFS= read -r script; do
            if ! grep -qE "\"${script}\"" "package.json"; then
                warn 2 "npm run ${script}: no matching package.json script (warning)"
                has_npm_issue=true
            fi
        done < <(grep -oP '`npm run\s+\K[a-zA-Z0-9:_-]+' "$AGENTS_MD" 2>/dev/null || true)
        if [[ "$has_npm_issue" == false ]]; then
            local npm_count
            npm_count=$(grep -oP '`npm run\s+\K[a-zA-Z0-9:_-]+' "$AGENTS_MD" 2>/dev/null | wc -l || true)
            if [[ "$npm_count" -gt 0 ]]; then
                pass 2 "All npm scripts verified (${npm_count} scripts)"
            fi
        fi
    fi

    if [[ "$found_any" == false ]]; then
        pass 2 "No build system files found to check commands against"
    fi
}

check_architecture_doc() {
    if [[ -f "docs/ARCHITECTURE.md" ]]; then
        pass 2 "docs/ARCHITECTURE.md exists"
    else
        fail 2 "docs/ARCHITECTURE.md missing" ""
    fi
}

# Print .gitlab-ci.yml and every existing file it pulls in with include:
# local, one path per line; nothing when there is no .gitlab-ci.yml.
# Portable parser using awk — handles these GitLab CI forms:
#   include: { local: 'path' }
#   include:
#     - local: 'path'
#     - { local: 'path' }
# GitLab resolves a local path from the repository root, so a leading `/` is
# dropped, and `*` globs are expanded. The GitLab CI reference shows one path
# per `local:` and does not document a list; the inline list `local: [a, b]`
# is read as it always was, a nested block list under `local:` is not.
# Skips PCRE (-P) and lookaround for BSD/macOS grep portability: the script
# depends on coreutils and git only.
gitlab_ci_files() {
    [[ -f "$GITLAB_CI_FILE" ]] || return 0
    printf '%s\n' "$GITLAB_CI_FILE"
    local inc_pattern inc_file
    while IFS= read -r inc_pattern; do
        inc_pattern="${inc_pattern#/}"
        [[ -z "$inc_pattern" ]] && continue
        # shellcheck disable=SC2086  # word splitting and globbing are the point
        for inc_file in $inc_pattern; do
            # `./` keeps a name such as `-i` from reading as an option to
            # the sed and grep calls that receive it.
            [[ -f "$inc_file" ]] && printf './%s\n' "$inc_file"
        done
    done < <(awk '
        { line = $0; sub(/[[:space:]]+#.*/, "", line) }
        line ~ /^[[:space:]]*(-[[:space:]]*)?(include:[[:space:]]*)?([{][[:space:]]*)?local:[[:space:]]*[[]/ {
            # list form: local: [a.yml, b.yml]
            s = line; sub(/.*local:[[:space:]]*[[]/, "", s); sub(/[]].*/, "", s)
            n = split(s, a, /[[:space:]]*,[[:space:]]*/)
            for (i = 1; i <= n; i++) print a[i]
            next
        }
        line ~ /^[[:space:]]*(-[[:space:]]*)?(include:[[:space:]]*)?([{][[:space:]]*)?local:[[:space:]]*[^[:space:][]/ {
            # scalar forms: local: path, - local: path, { local: path }
            s = line; sub(/.*local:[[:space:]]*/, "", s); sub(/[[:space:]]*[,}].*/, "", s)
            print s
        }
    ' "$GITLAB_CI_FILE" 2>/dev/null | tr -d "'\"" || true)
}

# A repository may declare, in .harness/checkpoints.yml, the checkpoints that
# skills ship and that must run against it. The declaration is only worth
# anything if something executes it: an unread declaration reads as enforcement
# and buys false trust, which is the failure #61 measured one level down. So
# the two are checked against each other in both directions.
check_shipped_checkpoints() {
    local decl=".harness/checkpoints.yml"
    local runner="run-shipped-checkpoints"
    local wired=false
    local -a files=()

    # The same files check_ci_workflow reads: on GitLab the root config plus
    # its include: local files, on Forgejo/Gitea both workflow directories.
    if [[ "$PLATFORM" == "$GITLAB" ]]; then
        mapfile -t files < <(gitlab_ci_files)
    else
        local -a dirs=(".github/workflows")
        [[ "$PLATFORM" == "$FORGEJO" ]] && dirs=(".forgejo/workflows" ".gitea/workflows")
        local dir
        for dir in "${dirs[@]}"; do
            [[ -d "$dir" ]] || continue
            mapfile -t -O "${#files[@]}" files < <(find "$dir" -type f | sort)
        done
    fi
    # A comment that names the runner does not run it. YAML and the shell
    # both start a comment with `#` at the start of a line or after a blank.
    # The process substitution keeps sed's SIGPIPE, when grep -q stops
    # reading early, out of the pipefail status.
    if (( ${#files[@]} > 0 )) \
        && grep -q "$runner" < <(sed -E 's/(^|[[:space:]])#.*$//' -- "${files[@]}"); then
        wired=true
    fi

    if [[ -f "$decl" ]]; then
        if $wired; then
            pass 3 "shipped checkpoints are declared and run in CI"
        else
            fail 3 "${decl} declares checkpoints that no CI job runs — add the harness-checkpoints job, or the declaration enforces nothing" "$decl"
        fi
    elif $wired; then
        fail 3 "a CI job runs shipped checkpoints but ${decl} is missing — the job has nothing to run" "$decl"
    else
        warn 3 "no ${decl} — checks that skills ship run only if an agent chooses to (see agent-harness-skill#61)" "$decl"
    fi
}

check_ci_workflow() {
    if [[ "$PLATFORM" == "$GITLAB" ]]; then
        if [[ -f "$GITLAB_CI_FILE" ]]; then
            # Search root file and all include:local files for harness job
            local found_harness=false ci_file
            while IFS= read -r ci_file; do
                if grep -qE "harness-verify|verify-harness" -- "$ci_file"; then
                    found_harness=true
                    break
                fi
            done < <(gitlab_ci_files)
            if [[ "$found_harness" == true ]]; then
                pass 2 "CI harness job found in GitLab CI config"
            else
                warn 2 "CI config exists (.gitlab-ci.yml) but no harness-verify job found"
            fi
        else
            fail 2 "CI harness workflow missing -- create .gitlab-ci.yml with a harness-verify job" ""
        fi
    elif [[ "$PLATFORM" == "$FORGEJO" ]]; then
        if [[ -f ".forgejo/workflows/harness-verify.yml" || -f ".gitea/workflows/harness-verify.yml" ]]; then
            pass 2 "CI harness workflow exists"
        else
            fail 2 "CI harness workflow missing -- create .forgejo/workflows/harness-verify.yml" ""
        fi
    else
        if [[ -f ".github/workflows/harness-verify.yml" ]]; then
            pass 2 "CI harness workflow exists"
        else
            fail 2 "CI harness workflow missing -- create .github/workflows/harness-verify.yml" ""
        fi
    fi
}

run_level2() {
    check_refs
    check_commands
    check_architecture_doc
    check_ci_workflow
}

# ---------------------------------------------------------------------------
# Level 3 checks — Enforced
# ---------------------------------------------------------------------------

check_hooks_autosetup() {
    local found=false
    local via=""

    # Check .envrc for hooksPath
    if [[ -f ".envrc" ]] && grep -q "hooksPath" ".envrc"; then
        found=true
        via=".envrc"
    fi

    # Check for Husky
    if [[ -d ".husky" ]]; then
        found=true
        via=".husky"
    fi

    # Check composer.json for post-install-cmd with hooks
    if [[ -f "$COMPOSER_JSON" ]] && grep -q "post-install-cmd" "$COMPOSER_JSON" \
        && grep -q "hook" "$COMPOSER_JSON"; then
        found=true
        via="composer.json post-install-cmd"
    fi

    # captainhook/hook-installer is a composer plugin: enabling it under
    # config.allow-plugins activates the hooks on `composer install` and leaves
    # no post-install-cmd behind. Same test as checkpoint AH-21.
    local hook_installer=1
    if [[ -f "$COMPOSER_JSON" ]]; then
        hook_installer=0
        composer_hook_installer_enabled || hook_installer=$?
        if (( hook_installer == 0 )); then
            found=true
            via="captainhook/hook-installer (composer plugin)"
        fi
    fi

    if [[ "$found" == true ]]; then
        pass 3 "Git hooks auto-setup via ${via}"
    elif (( hook_installer == 2 )); then
        warn 3 "Git hooks auto-setup not verifiable: composer.json names captainhook/hook-installer, but it could not be read as JSON (needs jq, php or python3, and valid JSON)" "$COMPOSER_JSON"
    else
        warn 3 "No git hooks auto-setup detected (.envrc hooksPath, .husky/, a composer plugin installer, or composer.json post-install-cmd)"
    fi
}

# Does composer install the captainhook/hook-installer plugin and let it run?
# Returns 0 when config.allow-plugins permits the plugin (its own entry is
# true, or allow-plugins as a whole is true), unless an installed-package list
# exists and does not contain it: composer.lock (packages, packages-dev) or
# <vendor-dir>/composer/installed.json (config.vendor-dir, default vendor).
# Without such a list the permission counts: the plugin is usually required
# transitively (TYPO3 extensions get it through netresearch/typo3-ci-workflows
# and commit no composer.lock), so a direct require entry is not asked for.
# A list that exists but cannot be read is no proof of installation: 1.
# Returns 1 when the plugin is not permitted or a list lacks it, and 2 when
# composer.json cannot be read (no JSON parser, or invalid JSON) and names the
# package. The files are read as JSON, not grepped: a text match accepted
# `true` under `extra` and missed a key and value on separate lines.
composer_hook_installer_enabled() {
    local vendor="" rc=0 list
    vendor=$(composer_json_query composer "$COMPOSER_JSON") || rc=$?
    if (( rc == 1 )); then
        return 1
    elif (( rc > 1 )); then
        # JSON may escape the slash, so both spellings name the package.
        grep -qE 'captainhook\\?/hook-installer' "$COMPOSER_JSON" && return 2
        return 1
    fi
    # vendor-dir comes from the assessed repository. One that starts with `-`
    # or `/` or contains `..` points outside the repository or reads as an
    # option, so it is treated as having no installed.json.
    local -a lists=(./composer.lock)
    case "$vendor" in
        -* | /* | *..*) ;;
        *) lists+=("./${vendor%/}/composer/installed.json") ;;
    esac
    for list in "${lists[@]}"; do
        [[ -f "$list" ]] || continue
        composer_json_query list "$list" >/dev/null || return 1
    done
    return 0
}

# composer_json_query <composer|list> <file>
# composer: prints config.vendor-dir (default vendor) and returns 0 when
#   config.allow-plugins permits captainhook/hook-installer, else returns 1.
# list: returns 0 when the installed-package list (composer.lock, or
#   installed.json as a top-level array or {"packages": [...]}) names the
#   package, else 1.
# Returns 2 when the file cannot be read as JSON or no parser exists.
# jq is optional (see the header), so php and python3 stand in for it.
composer_json_query() {
    local mode="$1" file="$2" pkg="captainhook/hook-installer" rc=0
    if command -v jq >/dev/null 2>&1; then
        jq -er --arg p "$pkg" --arg m "$mode" '
            if $m == "composer" then
                (if type == "object" then . else {} end) as $j
                | ($j.config | if type == "object" then . else {} end) as $c
                | $c["allow-plugins"] as $a
                | if $a == true or (($a | type) == "object" and $a[$p] == true)
                  then ($c["vendor-dir"] | if type == "string" and . != "" then . else "vendor" end)
                  else false end
            else
                (if type == "array" then .
                 elif type == "object" then ([.packages, .["packages-dev"]] | map(arrays) | add // [])
                 else [] end)
                | any(.[]; type == "object" and .name == $p)
            end
        ' "$file" 2>/dev/null || rc=$?
    elif command -v php >/dev/null 2>&1; then
        # shellcheck disable=SC2016  # PHP variables, not shell ones
        php -r '
            $d = json_decode((string) file_get_contents($argv[1]), true);
            if (json_last_error() !== JSON_ERROR_NONE) { exit(2); }
            $p = $argv[2];
            if ($argv[3] === "composer") {
                $c = is_array($d) && is_array($d["config"] ?? null) ? $d["config"] : [];
                $a = array_key_exists("allow-plugins", $c) ? $c["allow-plugins"] : null;
                if (!($a === true || (is_array($a) && ($a[$p] ?? null) === true))) { exit(1); }
                $v = $c["vendor-dir"] ?? null;
                echo is_string($v) && $v !== "" ? $v : "vendor", "\n";
                exit(0);
            }
            $pk = [];
            if (is_array($d) && ($d === [] || array_keys($d) === range(0, count($d) - 1))) {
                $pk = $d;
            } elseif (is_array($d)) {
                foreach (["packages", "packages-dev"] as $k) {
                    if (is_array($d[$k] ?? null)) { $pk = array_merge($pk, $d[$k]); }
                }
            }
            foreach ($pk as $e) {
                if (is_array($e) && ($e["name"] ?? null) === $p) { exit(0); }
            }
            exit(1);
        ' -- "$file" "$pkg" "$mode" 2>/dev/null || rc=$?
    elif command -v python3 >/dev/null 2>&1; then
        # -I (isolated): the working directory is the assessed repository, and
        # without it `import json` would load a json.py placed there.
        python3 -I -c '
import json, sys
try:
    with open(sys.argv[1], encoding="utf-8") as fh:
        d = json.load(fh)
except (OSError, ValueError):
    sys.exit(2)
p, mode = sys.argv[2], sys.argv[3]
if mode == "composer":
    c = d.get("config") if isinstance(d, dict) and isinstance(d.get("config"), dict) else {}
    a = c.get("allow-plugins")
    if not (a is True or (isinstance(a, dict) and a.get(p) is True)):
        sys.exit(1)
    v = c.get("vendor-dir")
    print(v if isinstance(v, str) and v else "vendor")
    sys.exit(0)
if isinstance(d, list):
    pk = d
elif isinstance(d, dict):
    pk = [e for k in ("packages", "packages-dev") if isinstance(d.get(k), list) for e in d[k]]
else:
    pk = []
sys.exit(0 if any(isinstance(e, dict) and e.get("name") == p for e in pk) else 1)
' "$file" "$pkg" "$mode" 2>/dev/null || rc=$?
    else
        return 2
    fi
    (( rc <= 1 )) && return "$rc"
    return 2
}

check_pr_template() {
    if [[ "$PLATFORM" == "$FORGEJO" ]]; then
        # Forgejo/Gitea honour PR templates under .forgejo/, .gitea/ or .github/,
        # in either spelling (https://forgejo.org/docs/latest/user/issue-pull-request-templates/,
        # https://docs.gitea.com/usage/issue-pull-request-templates). Gitea also
        # reads a template at the repository root; the Forgejo page names only
        # the directories, so a root template is not counted for this platform.
        local f
        for f in .forgejo/pull_request_template.md .gitea/pull_request_template.md \
                 .forgejo/PULL_REQUEST_TEMPLATE.md .gitea/PULL_REQUEST_TEMPLATE.md \
                 .github/pull_request_template.md .github/PULL_REQUEST_TEMPLATE.md; do
            if [[ -f "$f" ]]; then
                pass 3 "PR template exists ($f)"
                return
            fi
        done
        warn 3 "PR template missing (create .forgejo/pull_request_template.md)"
        return
    fi
    if [[ "$PLATFORM" == "$GITLAB" ]]; then
        if [[ -d ".gitlab/merge_request_templates" ]]; then
            local tmpl_count
            tmpl_count=$(find .gitlab/merge_request_templates -maxdepth 1 -type f -name '*.md' 2>/dev/null | wc -l)
            if (( tmpl_count > 0 )); then
                pass 3 "MR template exists (.gitlab/merge_request_templates/, ${tmpl_count} template(s))"
                return
            fi
        fi
        warn 3 "MR template missing (create .gitlab/merge_request_templates/Default.md)"
    else
        if [[ -f ".github/pull_request_template.md" ]]; then
            pass 3 "PR template exists (repo-level)"
            return
        fi
        if [[ -d ".github/PULL_REQUEST_TEMPLATE" ]]; then
            pass 3 "PR template exists (directory form)"
            return
        fi
        local org=""
        # `|| true` is load-bearing under `set -euo pipefail`: with no origin
        # remote, git exits non-zero, pipefail makes the whole pipeline
        # non-zero, and set -e kills the script here — before anything is
        # rendered and with git's message swallowed by 2>/dev/null. The
        # verifier then produced zero bytes and exit 2, which reads as a
        # broken harness rather than a missing remote. A repository being made
        # agent-ready is exactly the case that has no remote yet.
        org=$(git remote get-url origin 2>/dev/null | sed -n 's|.*github\.com[:/]\([^/]*\)/.*|\1|p' || true)
        if [[ -n "$org" ]]; then
            local api_result=""
            api_result=$(gh api "repos/${org}/.github/contents/pull_request_template.md" --jq '.name' 2>/dev/null || true)
            if [[ "$api_result" == "pull_request_template.md" ]]; then
                pass 3 "PR template exists (org-level via ${org}/.github)"
                return
            fi
        fi
        warn 3 "PR template missing (.github/pull_request_template.md or org-level)"
    fi
}

check_drift() {
    # Skip if git is not available
    if ! command -v git &>/dev/null; then
        pass 3 "Drift check skipped (git not available)"
        return
    fi

    # Skip if not in a git repo
    if ! git rev-parse --git-dir &>/dev/null 2>&1; then
        pass 3 "Drift check skipped (not a git repository)"
        return
    fi

    # Skip if no parent commit (initial commit)
    if ! git rev-parse HEAD~1 &>/dev/null 2>&1; then
        pass 3 "Drift check skipped (no parent commit)"
        return
    fi

    # Check if build/CI files changed in last commit
    local build_files_changed=false
    local agents_changed=false

    while IFS= read -r changed_file; do
        case "$changed_file" in
            Makefile|composer.json|package.json|.github/workflows/*|.gitlab-ci.yml|.forgejo/workflows/*|.gitea/workflows/*)
                build_files_changed=true
                ;;
            AGENTS.md)
                agents_changed=true
                ;;
            *)
                ;;
        esac
    done < <(git diff --name-only HEAD~1 HEAD 2>/dev/null || true)

    if [[ "$build_files_changed" == true && "$agents_changed" == false ]]; then
        warn 3 "Potential drift: build/CI files changed in last commit but AGENTS.md was not updated"
    else
        pass 3 "No drift detected"
    fi
}

run_level3() {
    check_hooks_autosetup
    check_shipped_checkpoints
    check_pr_template
    check_drift
}

# ---------------------------------------------------------------------------
# Output rendering
# ---------------------------------------------------------------------------

render_text() {
    echo "Agent Harness Verification"
    echo "=========================="
    echo ""

    local current_level=0
    local level_names=( [1]="Basic" [2]="Verified" [3]="Enforced" )

    for line in "${OUTPUT_LINES[@]}"; do
        local kind level msg
        kind="${line%%|*}"
        local rest="${line#*|}"
        level="${rest%%|*}"
        msg="${rest#*|}"
        kind="${kind#"${kind%%[![:space:]]*}"}" # trim leading whitespace

        # Print level header when level changes
        if (( level != current_level )); then
            if (( current_level != 0 )); then
                echo ""
            fi
            echo "Level ${level} -- ${level_names[$level]}"
            current_level=$level
        fi

        case "$kind" in
            PASS) echo "  ✓ ${msg}" ;;
            FAIL) echo "  ✗ ${msg}" ;;
            WARN) echo "  ! ${msg}" ;;
            *) ;;
        esac
    done

    echo ""

    # Summary line
    local maturity_level=0
    for lvl in 1 2 3; do
        if (( ${LEVEL_TOTAL[$lvl]} > 0 && ${LEVEL_PASS[$lvl]} == ${LEVEL_TOTAL[$lvl]} )); then
            maturity_level=$lvl
        else
            break
        fi
    done

    local status="COMPLETE"
    if (( maturity_level == 0 )); then
        if (( LEVEL_TOTAL[1] > 0 && LEVEL_PASS[1] > 0 )); then
            status="PARTIAL"
        else
            status="NONE"
        fi
        maturity_level=1
    elif (( maturity_level < 3 )); then
        # Check if next level is partially done
        local next_lvl=$(( maturity_level + 1 ))
        if (( ${LEVEL_TOTAL[$next_lvl]} > 0 && ${LEVEL_PASS[$next_lvl]} < ${LEVEL_TOTAL[$next_lvl]} )); then
            status="PARTIAL"
        fi
    fi

    echo "Summary: Level ${maturity_level} ${status} | ${ERRORS} error(s), ${WARNINGS} warning(s)"
}

render_github() {
    if (( ${#GITHUB_LINES[@]} > 0 )); then
        for line in "${GITHUB_LINES[@]}"; do
            echo "$line"
        done
    fi
}

render_gitlab() {
    local ts
    ts=$(date +%s)
    echo -e "\e[0Ksection_start:${ts}:harness_verify[collapsed=false]\r\e[0KAgent Harness Verification"
    if (( ${#GITLAB_LINES[@]} > 0 )); then
        for line in "${GITLAB_LINES[@]}"; do
            echo "$line"
        done
    fi
    echo ""
    echo "Summary: ${ERRORS} error(s), ${WARNINGS} warning(s)"
    echo -e "\e[0Ksection_end:${ts}:harness_verify\r\e[0K"
}

render_status() {
    # Determine highest fully-passing level
    local maturity_level=0
    local level_names=( [1]="Basic" [2]="Verified" [3]="Enforced" )

    for lvl in 1 2 3; do
        if (( ${LEVEL_TOTAL[$lvl]} > 0 && ${LEVEL_PASS[$lvl]} == ${LEVEL_TOTAL[$lvl]} )); then
            maturity_level=$lvl
        else
            break
        fi
    done

    local status
    if (( maturity_level == 0 )); then
        if (( LEVEL_TOTAL[1] > 0 && LEVEL_PASS[1] > 0 )); then
            status="PARTIAL"
        else
            status="NONE"
        fi
        # Display as Level 1 when no level is fully complete
        local display_level=1
        echo "Harness Maturity: Level ${display_level} (${level_names[$display_level]}) -- ${status}"
    else
        echo "Harness Maturity: Level ${maturity_level} (${level_names[$maturity_level]}) -- COMPLETE"
    fi

    for lvl in 1 2 3; do
        if (( ${LEVEL_TOTAL[$lvl]} > 0 )); then
            echo "  Level ${lvl}: ${LEVEL_PASS[$lvl]}/${LEVEL_TOTAL[$lvl]} checks pass"
        fi
    done

    if [[ -n "$NEXT_STEP" ]]; then
        echo "Next step: ${NEXT_STEP}"
    fi
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
main() {
    # Parse arguments
    local arg
    while [[ $# -gt 0 ]]; do
        arg="$1"
        case "$arg" in
            --format=*)
                FORMAT="${arg#--format=}"
                ;;
            --platform=*)
                PLATFORM="${arg#--platform=}"
                if [[ ! "$PLATFORM" =~ ^(github|gitlab|forgejo)$ ]]; then
                    echo "Error: --platform must be 'github', 'gitlab' or 'forgejo'" >&2
                    exit 1
                fi
                ;;
            --level=*)
                MAX_LEVEL="${arg#--level=}"
                if [[ ! "$MAX_LEVEL" =~ ^[123]$ ]]; then
                    echo "Error: --level must be 1, 2, or 3" >&2
                    exit 1
                fi
                ;;
            --check=*)
                SINGLE_CHECK="${arg#--check=}"
                ;;
            --status)
                STATUS_ONLY=true
                ;;
            --help|-h)
                usage
                ;;
            *)
                echo "Unknown option: ${arg}" >&2
                echo "Run with --help for usage info" >&2
                exit 1
                ;;
        esac
        shift
    done

    detect_format
    detect_platform

    # Run single check category if requested
    if [[ -n "$SINGLE_CHECK" ]]; then
        case "$SINGLE_CHECK" in
            refs)       check_refs ;;
            commands)   check_commands ;;
            drift)      check_drift ;;
            structure)
                check_agents_md_exists
                check_docs_exists
                check_architecture_doc
                check_ci_workflow
                check_pr_template
                ;;
            *)
                echo "Unknown check: ${SINGLE_CHECK}" >&2
                echo "Valid checks: refs, commands, drift, structure" >&2
                exit 1
                ;;
        esac
    else
        # Run all checks up to MAX_LEVEL
        if (( MAX_LEVEL >= 1 )); then
            run_level1
        fi
        if (( MAX_LEVEL >= 2 )); then
            run_level2
        fi
        if (( MAX_LEVEL >= 3 )); then
            run_level3
        fi
    fi

    # Render output
    if [[ "$STATUS_ONLY" == true ]]; then
        render_status
    elif [[ "$FORMAT" == "$GITHUB" ]]; then
        render_github
    elif [[ "$FORMAT" == "$GITLAB" ]]; then
        render_gitlab
    else
        render_text
    fi

    # Exit code
    if (( ERRORS > 0 )); then
        exit 1
    elif (( WARNINGS > 0 )); then
        exit 2
    else
        exit 0
    fi
}

main "$@"
