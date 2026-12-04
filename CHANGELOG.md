<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<!-- SPDX-FileCopyrightText: Lufox Digital GmbH -->

# Changelog

All notable changes to the Jira Integration Skill will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [5.3.0] - 2026-12-04

### Added

- Document the measured trade-offs and reconsideration criteria for Jira command output formats.
- `jira-setup.py --fix-jira-url` rewrites a `JIRA_URL` on `jira.netresearch.de` to `https://jira.lufox.de` in `~/.env.jira` (or `--output`) and `~/.jira/profiles.json`. Each changed file is backed up first as `<file>.bak-<UTC time>` with the original permissions; only the URL changes, and a second run changes nothing. `--dry-run` reports which files would change and writes nothing.

### Changed

- The company name in licence files, copyright and SPDX lines, package metadata and the README is now Lufox Digital GmbH (formerly Netresearch DTT GmbH), with links to <https://www.lufox.de/>. Package names and repository URLs are unchanged.
- `scripts/verify-harness.sh` is re-synced with `verify-harness.sh` from agent-harness-skill v1.11.2. The CaptainHook check reads `composer.json` as JSON and counts a permitted `captainhook/hook-installer` unless `composer.lock` or the installed-package list lacks it, the platform comes from the origin remote's host, and the shipped-checkpoint check finds the runner in GitLab `include: local` files and `.gitea/workflows` but not in comments.
- `scripts/verify-harness.sh` is re-synced with the agent-harness skill's current `verify-harness.sh`. Level 3 now also reports a missing `.harness/checkpoints.yml` (a warning) and counts an enabled `captainhook/hook-installer` plugin as git-hook auto-setup.
- A `JIRA_URL` on `jira.netresearch.de` (env file, environment or profile) is used as `https://jira.lufox.de`, where that Jira now lives, with a one-time notice on stderr naming `jira-setup.py --fix-jira-url` (skipped when `JIRA_HOST_NOTICE_SHOWN` is set; printing it sets the variable for child processes). Profile matching by URL, the issue-detection hook and attachment downloads treat links on either host as the same site; a lookalike host is not matched.

### Fixed

- `jira-comment.py list` prints each comment's time in local time with the zone (`[2026-11-25 12:16 CET]`). It printed the UTC stamp without a zone, which reads as local time.

## [5.2.0] - 2026-11-17

### Added

- `validate-jira-syntax.sh` warns when a `**`-or-deeper bullet follows a blank line, heading, table row, block tag or paragraph outside a list instead of a list item, because Jira then renders an empty bullet with the item nested under it. A non-blank line inside a list continues the item above it and keeps the list open; `{code}`/`{noformat}` content is skipped. The quick reference states the rule and `SKILL.md` lists it under Common Mistakes. `lint_wiki_markup` in `jira-communication`, which gates posting, is unchanged ([#340](https://github.com/netresearch/jira-skill/pull/340))

## [5.1.0] - 2026-11-15

### Added

- `jira-move.py issue … --issue-type X --json` reports `"type_verified"`: `true` when the read-back after the change shows the target type, `false` when the read-back fails or returns no type, because Jira can answer 204 and keep the old type. A read-back that shows another type still exits 1 without JSON output ([#334](https://github.com/netresearch/jira-skill/pull/334))

### Fixed

- `jira-move.py issue … --issue-type X` keeps a type change that Jira already applied when a read after the change fails (an expired session, a CAPTCHA, a timeout, a server or authentication error on the read-back of the issue or its transitions): it warns, keeps the change and exits 0, as `references/issue-editing.md` describes, instead of "Failed to move" with exit 1. When the read-back fails or returns no type, it prints `Type change sent … (unverified)` instead of `Changed …` ([#334](https://github.com/netresearch/jira-skill/pull/334))
- The refusal for an unconfirmed workflow names the cause of a failed scheme read (HTTP status, timeout, unparsable body) and advises a retry, instead of always blaming missing project-admin rights; a readable scheme that maps neither type is reported as a scheme gap ([#334](https://github.com/netresearch/jira-skill/pull/334))

## [5.0.0] - 2026-11-12

### Added

- The markup lint of the seven gated write options (`jira-comment.py add`/`edit`, `jira-transition.py do --comment` and `path --comment`, `jira-worklog.py add --comment`, and the `--description` of `jira-create.py issue` and `jira-issue.py update`) refuses a reference to another comment by position, such as "the comment above", "the above comment", "Kommentar oben" or "der obige Kommentar", because comment order is a per-user setting. Text that posted before now aborts with a `reference:` finding; `--force` posts it with a warning. A bare "see above", "the comment above the method" and content inside `{code}`/`{noformat}` are not flagged ([#328](https://github.com/netresearch/jira-skill/pull/328))

### Changed

- **Breaking:** `jira-move.py issue … --issue-type X` refuses a type change when the two types have the same statuses but the workflow scheme cannot confirm they run the same workflow, because the account cannot read the scheme (it needs project-admin rights) or the scheme does not name both types. Up to 4.3.3 equal status sets passed. Pass `--assume-same-workflow` when you know both types run the same workflow; it allows only this case and does not override the other refusals (missing status, different workflows in the scheme, different status sets). The refusal names which case applies and gives advice for it ([#330](https://github.com/netresearch/jira-skill/pull/330))
- `references/comments.md` allows time words ("previous", "earlier", "next", "later") and the comment permalink (`?focusedCommentId=`) to refer to another comment; on a ticket with restricted comments, pair the time word with the comment's heading or timestamp ([#327](https://github.com/netresearch/jira-skill/pull/327))
- `skills/jira-communication/AGENTS.md`: `AuthenticationError` subclasses `Exception`, not `requests.RequestException`, so a function that treats any read failure as unknown must name it in its `except` clause ([#331](https://github.com/netresearch/jira-skill/pull/331))

## [4.3.3] - 2026-11-10

### Fixed

- `jira-move.py issue … --issue-type X` refuses a type change whose target type runs another workflow. Jira's REST edit (`PUT /rest/api/2/issue/{key}` with only `issuetype`) accepts such a change but does not migrate the issue's workflow the way the UI's Move does, so the issue kept its old workflow while the scheme named the new one; Jira's Move then refused the issue ("incorrectly associated with the status") and add-ons that look up the workflow step failed on every view. Before the change, also on `--dry-run`, the command refuses when the target type lacks the current status, when the project's workflow scheme (readable for project admins) maps the two types to different workflows, or, where the scheme is unreadable or does not name both types, when the two types have different status sets. An issue whose transitions already lead to statuses outside its own type's workflow may only be changed to a type that has all of them, which sets back the type of the workflow it runs. After the change the command reads the issue's transitions; when they show the issue did not get the new type's workflow, it sets the old type back and exits 1, and when they cannot be read it warns and keeps the change. `--issue-type` is matched against the project's type names without regard to case. Limit: without project-admin rights, two different workflows with identical status sets pass the check before the change, and the check after it cannot tell them apart either, so run type changes as a project admin where the scheme matters; in that case the issue's status exists in both workflows, so Jira's Move still accepts it and repairs it. `references/issue-editing.md` describes both checks and the repair paths ([#325](https://github.com/netresearch/jira-skill/pull/325))

## [4.3.2] - 2026-11-04

### Fixed

- The Jira reminder hook stays silent for the reports of background subagents and finished background commands, which Claude Code passes to `UserPromptSubmit` as `<task-notification>` prompts; a typed prompt that quotes the tag still gets the reminder. For prompts the user types it names each issue key at most once per session instead of repeating the same hint on every prompt. The keys already named are kept per session in `<session_id>.json`, on POSIX in `<temp dir>/jira-skill-hook-<uid>/` (used only when it is a real directory owned by the user with mode `0700`), on Windows in `%LOCALAPPDATA%\jira-skill\hook-state\`; when any of these checks fails, the hook names the keys on every prompt as before. A new `SessionStart` hook (matcher `compact|clear`) in `hooks/hooks.json` deletes the session's record, so the keys are named again after `/compact` or `/clear`. `docs/SECURITY-ASSURANCE.md` describes the state file ([#317](https://github.com/netresearch/jira-skill/pull/317))

## [4.3.1] - 2026-10-29

### Fixed

- `JIRA_CLOUD=true` now routes JQL search and user lookup as Cloud when `JIRA_URL` is not an `*.atlassian.net` host, such as a Cloud site behind a reverse proxy or a custom domain. `get_jira_client` already passed the flag to the library, but `LazyJiraClient.jql()` and `is_cloud_client()` decided from the URL alone, so `jira-search.py`, `jira-qa-gather.py` and `jira-worklog-query.py` hit the removed `/rest/api/2/search` and failed with "The requested API has been removed" (CHANGE-2046). `is_cloud_client()` now returns the client's boolean `cloud` attribute when it has one, which `JIRA_CLOUD=false` also overrides for an `atlassian.net` URL, and falls back to the URL otherwise; `jql()` uses it. New tests `test_cloud_flag_overrides_non_cloud_url`, `test_cloud_flag_false_overrides_cloud_url` and `test_find_users_honours_cloud_flag_over_url`.
- A `JIRA_CLOUD` value other than `true` or `false` (case-insensitive), such as `1` or an empty string, now falls back to URL detection instead of forcing Server/DC. With `jql()` trusting the flag, `JIRA_CLOUD=1` on an `atlassian.net` URL would otherwise hit the removed search endpoint. New test `TestJiraClientCloudFlag`.
- `jira-validate.py --json` reports `server_type` from `JIRA_CLOUD` as well as the URL, and the wiki-render preflight (`lib/preview.py`) skips a Cloud site declared by `JIRA_CLOUD=true` instead of calling the Server/DC-only render endpoint. Both decided from the URL alone. All callers share the new `resolve_is_cloud()` in `lib/config.py`.
- A profile can declare its deployment type with `"cloud": true` or `"cloud": false`, which sets `JIRA_CLOUD`. Profiles had no way to do this, so a Cloud site behind a proxy configured as a profile was always routed as Server/DC. A value other than a boolean is rejected.
- `jira-setup.py` saves the chosen type: `JIRA_CLOUD` in the env file, `cloud` in the profile. Before, a Cloud site behind a proxy set up as Cloud was saved without the flag, and every script then treated it as Server/DC. Writing the type also when the URL suggests it keeps an exported `JIRA_CLOUD` from filling the missing key in the env file. `--migrate` carries `JIRA_CLOUD` into the profile.
- The Jira reminder hook (`UserPromptSubmit`) starts `scripts/detect_jira_issues.py` through `uv run --offline` with `requires-python = ">=3.11"`, like every other script. It used the first `python3` on `PATH`, which on macOS with the Command Line Tools is Python 3.9, where the hook failed at import and the reminder never appeared. The hook now needs uv and an installed Python 3.11 or later; without them it stays silent and never blocks a prompt ([#309](https://github.com/netresearch/jira-skill/pull/309))

## [4.3.0] - 2026-10-23

### Added

- `jira-fields.py meta PROJECT TYPE` and `meta --edit KEY`: list the fields of a create or edit screen with id, name, required flag, type and allowed values, so a "not on the appropriate screen" refusal is diagnosed without raw `createmeta`/`editmeta` calls. Eval `screen_fields_via_meta_not_raw_rest`

## [4.2.0] - 2026-10-23

### Added

- `jira-issue.py work KEY` prints a `!! CLAIM KEY` notice on stderr (a `claim` field with `--json`) when the ticket is not assigned to the caller or its status says nobody works on it (category To Do or Done, or a configured QA or resolved status), naming `jira-issue.py update KEY --assignee me` and `jira-transition.py list KEY`. `jira-comment.py add` prints a one-line warning before posting only when both hold — the ticket is not the caller's and its status says nobody works on it — and still posts; `--quiet`, `--dry-run` and `JIRA_TICKET_STATE=0` skip it ([#302](https://github.com/netresearch/jira-skill/pull/302))

## [4.1.0] - 2026-10-23

### Added

- Every writing command of `jira-communication` ends with the ticket's state on stderr: status and resolution, issue type, assignee, time spent against the original and remaining estimate, labels, and hints such as `ticket is "Open" while you work on it` or `resolution is set while the ticket is not done`. `JIRA_TICKET_STATE=0` turns it off; `--quiet` and `--json` print no text block ([#296](https://github.com/netresearch/jira-skill/pull/296))
- The `--json` output of those commands carries the same facts and hints as a `ticket_state` field; existing keys are unchanged. `jira-attachment.py add --json` prints a list, so its state goes to stderr as text ([#298](https://github.com/netresearch/jira-skill/pull/298))

### Changed

- CodeQL runs in the `codeql` job of `security.yml`; the separate `codeql.yml` workflow is removed ([#297](https://github.com/netresearch/jira-skill/pull/297))

## [4.0.0] - 2026-10-21

### BREAKING CHANGES

- Python 3.10 is no longer supported. Every script declares `requires-python = ">=3.11"` in its PEP 723 header, `jira-validate.py` rejects Python 3.10, and the `compatibility` line of `skills/jira-communication/SKILL.md` names Python 3.11+. Behaviour on Python 3.11 and later is unchanged ([#291](https://github.com/netresearch/jira-skill/pull/291))

## [3.34.0] - 2026-10-08

### Added

- `jira-qa-gather.py` prints a "Self-review check" section and a `self_review` JSON object that say, from the changelog and the worklog, whether the reviewer worked on the ticket in any round: authored a handover into a QA status, moved it into an In Progress-category status outside QA, or logged work on it. The verdict is `self`, `other` or `unknown`; `unknown` replaces `other` whenever an input needed to rule the reviewer out could not be read or is incomplete (worklog, `/myself`, status list, a truncated changelog, an authorless handover, a move into an unlisted or uncategorised status), and `reason` names the cause. A `self` verdict adds a `WARNING:` line next to status and assignee. Workflows that unassign a ticket on its move into QA left the previous assignee-based hint silent. The handover selection moved into `lib/changelog.py` (`last_into_qa_index`), shared with the `qa` verb, and the issue is fetched with `expand=renderedFields,changelog`, so `--json` carries the changelog inside `issue` ([#286](https://github.com/netresearch/jira-skill/pull/286))
- `jira-comment.py add --visibility role:<project role>|group:<group>` restricts a new comment to a project role or a group. The value is validated before anything is sent, and `--dry-run` shows the restriction. `references/comments.md` gains the section "Restricted comments (visibility)" ([#278](https://github.com/netresearch/jira-skill/pull/278))
- `jira-create.py project` takes `--copy-roles` (adds the groups and users of each project role of `--from-project` that the new project lacks, before the bootstrap issue is created), `--category NAME|ID` (resolved before the project is created, so an unknown name aborts without side effects) and `--assignee-type PROJECT_LEAD|UNASSIGNED`. If the category or default assignee cannot be set, the remaining steps still run and the command exits 1 naming the partially configured project ([#287](https://github.com/netresearch/jira-skill/pull/287))
- `tempo-account.py account create` takes `--category KEY` to set the account category ([#288](https://github.com/netresearch/jira-skill/pull/288))

### Changed

- `tempo-account.py account create` no longer requires `--customer-key`; without it the account is created open and non-global. With `--customer-key` and without `--category` the payload is unchanged ([#288](https://github.com/netresearch/jira-skill/pull/288))
- The pre-commit hooks from `netresearch/skill-repo-skill` run at v2.4.0 ([#285](https://github.com/netresearch/jira-skill/pull/285))

## [3.33.0] - 2026-10-07

### Added

- `jira-comment.py add`/`edit` and `jira-worklog.py add` take `--dry-run`: the wiki-markup escape and lint run, the body that would be posted is printed, and nothing is written. All seven surfaces that write wiki markup now offer the preview SKILL.md describes. Under `--dry-run`, `--json` emits the previewed record with `"dry_run": true` and `--quiet` the body alone (the time spent for a worklog); the three commands skip the mention lookup during a preview ([#271](https://github.com/netresearch/jira-skill/pull/271))
- `docs/SECURITY-ASSURANCE.md`: security assurance case describing how Jira credentials are read, stored and sent, with trust boundaries, threats and countermeasures; linked from a new README section "Governance and policies" ([#270](https://github.com/netresearch/jira-skill/pull/270))

### Changed

- `jira-create.py issue --dry-run` prints the whole description instead of its first 50 characters and lists the `--fields-json` fields as applied last, winning over the flags. `jira-create.py issue` and `jira-issue.py update` refuse `--fields-json` that is not a JSON object ([#271](https://github.com/netresearch/jira-skill/pull/271))
- Project-authored files carry SPDX licence and copyright notices, and ShellCheck in `validate.yml` runs at style severity ([#270](https://github.com/netresearch/jira-skill/pull/270))
- `dependency-audit.yml` runs pip-audit on the PEP 723 dependencies for pull requests that change `skills/jira-communication/scripts/`, not only weekly ([#281](https://github.com/netresearch/jira-skill/pull/281))

### Fixed

- `jira-worklog-query.py` returns the user's Tempo worklogs instead of failing with HTTP 405 on `--backend tempo`, and on `--backend auto` wherever Tempo Timesheets runs on Jira Server/DC. It listed worklogs with a GET on `/rest/tempo-timesheets/4/worklogs`, which on DC accepts only POST, and a POST there creates worklogs. It now calls `POST /rest/tempo-timesheets/4/worklogs/search` with `worker` set to the Jira user key and an optional `projectKey`, sharing the request loop of the `--tempo-account` search. `--user` is resolved to the user key (an unknown username is sent unchanged, a failed lookup aborts the query), and the Tempo path no longer filters client-side by username, which dropped every entry for accounts whose key differs from the username (e.g. `JIRAUSER12345`). New tests `test_posts_to_search_endpoint`, `test_body_without_user_or_project`, `test_auto_detect_405_searches_with_current_user_key`, `test_explicit_user_resolved_to_key`, `test_explicit_user_not_found_falls_back_to_username` and `test_explicit_user_lookup_failure_fails` ([#277](https://github.com/netresearch/jira-skill/pull/277), fixes [#275](https://github.com/netresearch/jira-skill/issues/275))
- The prompt hook no longer reports SPDX license identifiers (GPL-2, AGPL-3, LGPL-3, MPL-2, EPL-2, EUPL-1, CDDL-1) as Jira issue references; the license prefixes join the denylist next to CVE, CWE and UTF ([#273](https://github.com/netresearch/jira-skill/pull/273))
- `jira-move.py` passes `JIRA_TIMEOUT` to its issue-type PUT, which went through the raw client session without a timeout ([#270](https://github.com/netresearch/jira-skill/pull/270))
- `jira-syntax` evals: the seven `not_content` assertions are graded as must-not (the shared grader inverts only `must_not`), the patterns that rejected correct answers are corrected, and the suite reaches the validator's minimum of 10 evals ([#281](https://github.com/netresearch/jira-skill/pull/281))

### Security

- `jira-attachment.py download` resolves the attachment URL against `JIRA_URL` and sends the authenticated request only to an `https://` URL on the host and port of `JIRA_URL`; every other value exits non-zero before any request. `download-all` applies the same check to each attachment's `content` URL and skips the ones that fail it, and a redirect is followed only to an `https://` location (case-insensitive scheme, relative locations resolved). Attachment downloads now need an `https://` `JIRA_URL`. The test `test_relative_path_always_accepted`, which accepted relative values without resolving them, is replaced by `test_relative_path_resolves_against_configured_base` ([#280](https://github.com/netresearch/jira-skill/pull/280); also released in 3.32.4)

### Documentation

- `references/worklog.md`: the Tempo account search can return far fewer worklogs than an account holds, depending on the token's user (one account: 707 worklogs with a user's token, 1 with a technical user's). New section "When the account search comes back short" on counting per issue and comparing what two tokens can see ([#272](https://github.com/netresearch/jira-skill/pull/272))

## [3.32.4] - 2026-10-06

### Security

- `jira-attachment.py download` resolves the attachment URL against `JIRA_URL` and sends the authenticated request only to an `https://` URL on the host and port of `JIRA_URL`; every other value exits non-zero before any request. `download-all` applies the same check to each attachment's `content` URL and skips the ones that fail it, and a redirect is followed only to an `https://` location (case-insensitive scheme, relative locations resolved). Attachment downloads now need an `https://` `JIRA_URL`. Backported from [#280](https://github.com/netresearch/jira-skill/pull/280) onto 3.32.3; 3.32.4 contains no other change

## [3.32.3] - 2026-09-27

### Fixed

- `jira-worklog-query.py --tempo-account` returns the account's worklogs instead of failing with HTTP 500. The request to `POST /rest/tempo-timesheets/4/worklogs/search` no longer sends `limit` or `offset`, which Tempo Timesheets 4 on Jira Server rejects in that body; without them it answers with a plain list of every matching worklog. An offset is still sent when a server answers with paging metadata, and the next offset falls back to the page length when the metadata names no `limit`. New test `test_first_request_sends_no_paging_fields` ([#266](https://github.com/netresearch/jira-skill/pull/266))
- The same Tempo account search pages on from the current request's offset when the paging metadata says there is more but names no offset. It computed the next offset from 0 before, so pages of equal size repeated until `MAX_PAGES` aborted the query ([#266](https://github.com/netresearch/jira-skill/pull/266))

### Documentation

- `references/comments.md`: never refer to another Jira comment as "above" or "below". Comment order is a per-user preference (`jira.issue.actions.order`, `asc` or `desc`, readable via `GET /rest/api/2/mypreferences?key=jira.issue.actions.order`), so a positional reference names a different comment, or none, for the next reader. Name a comment by its heading, content or timestamp instead; inside a single comment "above" and "below" stay fine, and editing the original comment avoids the reference altogether ([#264](https://github.com/netresearch/jira-skill/pull/264))

## [3.32.2] - 2026-09-24

### Added

- The jira-syntax quick reference lists what each status marker draws, taken from the render endpoint of Jira Server 9.12, and names the marker for a pending step in a review: `(i) pending: …`. In a review comment `(x)` already means a blocking failure, and `(-)` renders as a red no-entry sign; three of seven tickets in one maintenance window marked pending steps with `(-)`. `SKILL.md` gains the matching row under Common Mistakes, and the jira-syntax evals gain `pending_step_marker_in_review` ([#260](https://github.com/netresearch/jira-skill/pull/260)).

## [3.32.1] - 2026-09-24

### Fixed

- The render preflight no longer refuses a comment for mentioning a resolved issue ([#256](https://github.com/netresearch/jira-skill/issues/256)). Jira draws a link to a resolved issue as `<a class="issue-link" data-issue-key="K"><del>K</del></a>`: status styling, not a text effect, and no rephrasing or escaping changes it, so the only way past was `--force`, which also silenced a genuine span in the same text. `preflight_render` now unwraps exactly that shape (an `issue-link` anchor whose whole content is `<del>` around its own `data-issue-key`) before collecting spans; a span around the link (`-PROJ-1-`), containing it, or right after it (`PROJ-1-x und zu- und`) is still reported. Tags are matched with quoted attribute values taken whole, because the link's `title` carries the issue summary and a literal `>` in it would otherwise end the tag early, leave the marker in place and truncate a genuine span around the link. The strikethrough suite applies an independently written equivalent of that normalisation to the curated oracle, which shrinks `ORACLE_KNOWN_MISSES` from five cases to the one genuine autolink-boundary case: the other four were the resolved styling alone, with nothing struck

## [3.32.0] - 2026-09-18

### Fixed

- The dash-strikethrough rule was a guess, and it was wrong in both directions. It is now a grammar measured against a live Jira Server 9.12 wiki renderer, and the defect it detects is repaired rather than reported ([#226](https://github.com/netresearch/jira-skill/issues/226)). The old rule flagged any whitespace-preceded dash run followed by a word character. **False positive, the common one:** `journalctl -b -p crit` renders literally on its own, and so do `--strict ... -v` and `offset by -5 seconds` — a dash that *leads* a word can never close a span, so two flags cannot pair with each other. Five tests and a section of the quick reference asserted the opposite, which is why drafts kept being bounced for text Jira renders fine. **False negative, the damaging one:** `{{nr-pforum}}-Extensions ... zu- und abschaltbar` is struck through end to end — any inline element's closing punctuation (`}}`, `*`, `_`, `]`, `!`, `{color}`) is a non-word character and therefore a valid opener, and a German elliptical compound is a valid closer. A flag is not immune either: add a trailing-dash word later on the same line and `-b ... zu-` is one span
- `find_strikethrough_spans()` implements the measured grammar and the lint reports only spans it finds; `escape_strikethrough()` repairs them, and `jira-comment.py add`/`edit` apply it before posting and report on stderr how many lines they changed, showing the first five (`\-` prints as a plain hyphen, so the reader sees no difference in prose). `--no-auto-escape` keeps the markup verbatim. Links, bare URLs and `!images!` are masked before the scan — the literal `/-/` in a GitLab merge-request URL is inert, and escaping it would break the link — while `{{monospace}}` is not, because Jira does parse text effects inside it. `{quote}` and `{panel}` are no longer treated as verbatim for the same reason; only `{code}` and `{noformat}` are
- The model is a deliberate **superset**: it may predict a span Jira would not draw (cost: one redundant `\-`, invisible in prose — the exception is two macros written against each other, where it can land inside a link target; three of the corpus's clean cases, all pinned) and must never miss one (cost: mangled text). It is also **not exact, and cannot be** — Jira substitutes autolinked issue keys before text effects run, so `OPS-899-x ... zu-` is struck on an instance where OPS-899 exists and clean on one where it does not. The same string, two renderings, decided by instance state that no source-level model can see

- A review of the above found four more defects in it, all of the same kind — a class the corpus alphabet did not contain, so nothing could have caught them. **U+00A0**: `str.isspace()` counts it and Jira does not, so `a -x<NBSP>- y` is struck through while the model called it clean; the delimiter whitespace class is ASCII-only now. NBSP arrives in anything pasted out of Word or Outlook. **A backslash-escaped bracket** was masked as a link, hiding the live dashes in `\[a -x- b\] z`. **A bare URL** was matched to the next whitespace, swallowing `{{...}}` and everything in it; measured, Jira's autolink stops at `{`, `}`, `]` and `|`, and does not fire at all after a pipe or an alphanumeric — while a square-bracketed link resolves anywhere, which also removed 19 of the 23 over-predictions. **The awk mirror** toggled its block flag on either tag, so `{noformat}` / `{code}` / `{noformat}` left it convinced it was still inside a block and it missed every span in the rest of the file; it tracks the open tag by name now, the way the Jira renderer and the Python side do
- The awk scan runs under a UTF-8 locale when the machine has one (`JIRA_SYNTAX_SCAN_LOCALE` overrides it, which is how the parity test still exercises the C-only fallback). Under `LC_ALL=C` a non-ASCII SYMBOL — `§`, `€`, `°`, `±` — is a run of high bytes and reads as a word character, so the opener boundary was lost and a real span missed. The fold list covers the punctuation that shows up in prose; the locale covers the rest
- The corpus alphabet gained `§`, U+00A0, `\[` and two tokens carrying U+00A0 INSIDE a region, which is why it grew to 11645 cases. Those three classes were each a live defect, and not one of them was reachable from the tokens the generator had. `--repin` recomputes the pinned lists from the recorded verdicts without calling Jira, so a model change no longer costs a full re-record - it was used four times while converging on this grammar

### Added

- The escape, lint and render-preview gates now run on every `--comment` and `--description` that writes wiki markup, not only on `jira-comment.py add`/`edit`. The other five — `jira-transition.py do --comment`, `jira-transition.py path --comment`, `jira-worklog.py add --comment`, and the `--description` of `jira-create.py issue` / `jira-issue.py update` — post the same markup through the same renderer and mangled it the same way, so the earlier fix for [#226](https://github.com/netresearch/jira-skill/issues/226) reached only two of the seven places the defect lives. `path` additionally had no mention gate. Each carries `--force`, `--no-auto-escape` and `--no-preflight`, spelled as on the comment path; a field written through `--fields-json` stays ungated by design, as do the two `--description` fields of `jira-version.py`, where it is unverified whether Jira renders them as wiki markup at all. Under `--dry-run` the escape and the lint run but the render call does not, so a preview prints the text a real run would post. `jira-create issue` is the one asymmetric case: the language lint gets the project key, the renderer gets none, because `POST /rest/api/1.0/render` resolves `issueKey` to a real issue and answers 404 for a project — so passing it would have printed "render preview unavailable" on every create
- `jira-comment.py add`/`edit` ask the Jira instance how it will render the comment before posting it, and refuse to post anything that comes back struck through. The local grammar is measured but it is still a model of the source text, and one class of defect sits outside it by construction: Jira substitutes autolinked issue keys before text effects run, so `{{OPS-899-Divergenzanalyse.pdf}}` renders struck through on an instance where OPS-899 exists and literally on one where it does not — same string, two renderings, decided by a row in the Jira database. Escaping the dash does not fix it, measured. `POST /rest/api/1.0/render` is the endpoint behind Jira's own preview button, so the verdict is the renderer's rather than ours. The check is advisory in every failure direction: no credentials, a Cloud instance (the endpoint is Server/DC only), a non-200 or a network error each print one warning and get out of the way. `--force` posts despite a struck preview, `--no-preflight` skips the call entirely, and `RenderVerdict.available` keeps "the renderer says this is clean" distinguishable from "nobody could ask it"
- `tests/fixtures/strikethrough_corpus.json` — 11645 generated cases with the verdict a live renderer returned for each, produced by `scripts/generate-strikethrough-corpus.py`. It exists because two hand-derived versions of this rule shipped wrong, and the second was wrong *while passing 168 hand-picked cases*: the case a human picks is a case they already thought of. The generator enumerates every ordered pair and triple over an alphabet of dash-relevant tokens instead. It found that a span body can contain a dash after all, which is why `journalctl -b -p crit; ... zu-` is one span. Against it the model has no unexplained misses; the 15 it does miss all put two macro-shaped tokens on one unbroken run of non-whitespace, which written prose does not do, and both those and the 12 over-predictions are pinned by name so neither list can grow unnoticed
- `tests/fixtures/strikethrough_oracle.json` — 209 curated cases with their full rendered HTML, re-recorded by `scripts/verify-render-oracle.py --live --record`. "Verified against Jira Server 9.12" is now a command rather than a sentence in a comment
- The parity test between `lib/markup.py` and the awk implementation in `validate-jira-syntax.sh` runs both over every single-line curated case in every locale on the machine, instead of twelve hand-picked ones. It caught two real divergences while being written: non-ASCII typographic quotes under `LC_ALL=C`, and a masked region reading as a word character in awk

## [3.31.3] - 2026-09-17

### Fixed

- The Jira hook reminder now instructs invoking the skill instead of offering the scripts as an alternative to it. It read "The jira-communication skill can help. Use the Skill tool to invoke it, or run scripts directly via uv run" and then listed ten ready-to-paste commands; that "or" reads as an equivalence and is not one — the scripts are an execution layer, the skill carries the conventions (which fields a project expects, wiki markup, the QA checklist). It cost a service record its version field: asked to bring an IOS inventory issue up to date, an agent that had only the hook edited the description and never looked at the structured fields, while the conventions say in two places to set `customfield_12180` (Current Version), including as step 5 of the QA checklist it was working through. The message now marks the commands as the skill's execution layer, names `netresearch-jira` for NR projects — the separate skill the field conventions live in, which the hook never mentioned — and puts the full-field read (`--json get`) next to the field-setting command. Three tests pin the change; reverting only the hook fails exactly those three

## [3.31.2] - 2026-09-16

### Added

- `references/fields-and-users.md`: confirm a custom field's `schema.type` before reading its value. The reference explained how to find the `id` and carried value shapes for three common fields, but no way to ask an arbitrary field what it returns, so a field whose name reads like an amount gets parsed as one — on jira.netresearch.de `Vertrieb: Budget` is an `option` with three size brackets, and `float()` on it raises `TypeError` and kills the caller. It shipped and waited, because no issue in the queried set carried a value at first. The new section adds the one-call lookup, a table of what each `schema.type` actually delivers in `fields` (`option` as `{value,id}`, `array` by its `schema.items`, `user` differing between Server/DC and Cloud, Tempo `account` readable as an object but writable only as the bare account id), and the corollary that a field empty everywhere you looked says nothing about its type — query one issue with `"<Field>" is not EMPTY` and read the raw JSON

## [3.31.1] - 2026-09-12

### Fixed

- `jira-comment.py list`: a truncated read now says so on **stderr**, in every output mode. The notice was a `print()` inside the table branch, so it vanished the moment the table went through a pipe — and `--json` and `--quiet` never carried it at all, which is the worse half: a caller parsing JSON received 10 of 163 comments with nothing to distinguish that from the whole history. The failure it produces is a confident negative drawn from a cut nobody saw; it has already reached a public ticket comment ("no `ready for QA` comment") that someone else had to correct. stdout keeps the existing line for readability. Four tests, each seen failing against a mutation aimed at it — removing the warning reddens the three presence tests, and warning unconditionally reddens the absence test

### Documentation

- `references/comments.md`: `--limit 0` is documented, with the distinction that decides which to use — ten comments is the right default for harvesting an ID and the wrong one for answering a question about what a ticket says, because a busy ticket carries its decisions in the middle of its history. Plus the rule against putting `| head`, `| tail` or `| grep` between `list` and the reader: they cut bodies mid-sentence and drop whole comments silently, and what survives looks like a complete answer. `--truncate N`, `--json | jq`, or a file read in windows do the same job without hiding the cut

## [3.31.0] - 2026-09-11

### Added

- README: the `/plugin install` step missing from the marketplace section, a "Without a marketplace" section covering the skills-directory route, and a note that `npx skills` installs `SKILL.md` skills only — not the hooks this repo also ships

### Fixed

- Hook: the injected issue-reference hint lists `jira-issue.py update`, so setting a field no longer means finding it in `SKILL.md` first

## [3.30.1] - 2026-09-05

### Fixed

- `jira-communication` / `jira-syntax`: the strikethrough check now catches **single**-dash options, not only `--flags`. Jira opens a `-text-` span on any run of dashes preceded by whitespace (or a `{{` opener) and followed by a word character, so `journalctl -b -p crit` is a matched pair and strikes through everything between `-b` and `-p`. Both implementations previously required two dashes (`--[A-Za-z]`) and the reference documented single-dash options as deliberately out of scope, which was wrong. `_FLAG_DASH_RE` and the `validate-jira-syntax.sh` awk pattern are now `-+\w`; the message names the single-dash case. Exemptions are unchanged and covered by tests: em/en-dash typography (`---`, `--` followed by a space), list bullets (`- item`), dashes inside a word (`Round-1`, `2026-09-04`), escaped dashes (`\-`), and anything inside `{code}`/`{noformat}`. The awk word class is written as `[^[:space:][:punct:]]` so it is locale-independent: POSIX `[[:alnum:]]` is ASCII-only under `LC_ALL=C` (letting the standalone validator pass a non-ASCII case the comment lint rejects), while an explicit high-byte range is rejected outright in a multibyte locale and would disable the rule silently. `tests/test_validator_parity.py` runs both implementations over the same fixtures in every locale available on the machine, so the pair cannot drift apart again.

## [3.30.0] - 2026-09-03

### Added

- `jira-markup`: a warning when German prose is posted to an English-only project

### Changed

- `jira-communication`: the shipped scripts are declared in `allowed-tools`, not the interpreter

### Fixed

- `jira-comment`: markup findings and language findings are labelled separately

### Documentation

- Corrected the quoted-content claim in the language guard: the guard inspects
  quoted content too, so a quoted German block is reported like any other

## [3.29.1] - 2026-08-28

### Documentation

- `expand=transitions.fields` under-reports the `resolution` field: a transition that reports it absent may still accept `--resolution` and set it. Attempt the transition with `--resolution` and treat only the "cannot be set" error as a rejection (intent-verbs)

## [3.29.0] - 2026-08-27

### Changed

- `jira-qa-gather` prints the description and every comment (all pages, chronological, with author and date — the same rendering as `jira-issue work`) in its text output, so a QA reviewer no longer needs a second `jira-issue work KEY` call per ticket; `--no-body` restores the metadata-only shape, and `--json` gains a `description` key. The shared rendering moved to `lib/render.py`
- `jira-link create FROM TO` without `--type` now fails with a usage error that shows the `--type Relates` example and points to `list-types`, instead of the bare `Missing option '--type' / '-t'`

## [3.28.0] - 2026-08-17

### Added

- Every command that posts mention-capable wiki markup verifies `[~username]` mentions against Jira inside the posting call — `jira-comment add`/`edit`, `jira-transition do --comment`, `jira-worklog add --comment`, and the `--description` of `jira-create issue`/`jira-issue update`. An unknown username aborts with candidate suggestions in the form that actually notifies (`[~name]` on Server/DC, `[~accountid:...]` on Cloud, where a plain username mention can never notify and is always flagged); mentions inside `{code}`/`{noformat}` blocks and backslash-escaped literals are ignored; auth/transport failures surface as themselves, never as "unknown user". Skip with `--no-verify-mentions` (#199)
- `jira-issue get`/`work`/`qa`, `jira-comment list`, `jira-worklog list` and `jira-board` print the technical identifier next to each display name (Server/DC username, `accountid:<id>` on Cloud), so ticket participants can be mentioned or assigned without a separate user lookup (#199)

### Fixed

- `lib.client.resolve_assignee` and the new `lib.users.find_users` (now also used by `jira-user.py`'s fallbacks) search users with `username=` on Server/DC (`query=` only on Cloud) — the previous unconditional `query=` returned the library's error string on Server/DC, so email identifiers only ever resolved through the raw fallback (#199)
- `resolve_assignee` resolves an exact username first and accepts a search result only on an exact field match or a single unambiguous candidate; with several fuzzy candidates it falls back to the raw identifier so Jira rejects it visibly instead of silently assigning an arbitrary user (#199)

## [3.27.1] - 2026-08-14

### Fixed

- `jira-create` accepts `-` for `--description` to read the description from stdin, matching `jira-issue update` (#196)

## [3.27.0] - 2026-08-13

### Documentation

- `jira-communication`: `references/comments.md` documents how to verify a comment actually renders as intended — `GET .../comment/<id>?expand=renderedBody` and what to grep for (`<del>` = strikethrough trap fired, literal backslash = escape leaked, `&#45;` = correctly escaped dash). A 2xx on add/edit proves the write, not the rendering.

### Documentation

- `AGENTS.md`: the release workflow goes through a release PR now — `main` requires pull requests, so the old direct-push flow only worked via owner bypass. The steps also name all four version surfaces (`.claude-plugin/plugin.json`, `plugin.json`, both `SKILL.md`), require the signed annotated tag on the verified merge commit (the old step 7 showed a lightweight tag), and describe the actual release artifacts (zip + tar.gz per package, checksums with Sigstore signature, SLSA provenance).

## [3.26.0] - 2026-08-13

### Fixed

- `jira-syntax`: `validate-jira-syntax.sh` no longer fails wholesale on the hybrid template files (#190). Files containing Markdown code fences are wrappers around a Jira-markup payload: the untagged fences are now extracted and validated as Jira markup, while language-tagged fences (bash usage examples) and wrapper prose are skipped. Draft files without fences keep the full strict treatment, so `templates/*.md` validate their actual payload and the documented build check exits 0.

### Added

- `jira-communication`: the pre-post markup lint (`lib/markup.py`, used by `jira-comment.py add`/`edit`) flags flag-like tokens (`--strict`) outside code blocks (#189) — Jira parses `-text-` as strikethrough, even inside `{{...}}` monospace, so a pair of CLI flags strikes through everything between them. Escaped dashes (`\-`) pass; em/en-dash typography and single-dash options stay out of scope. Same rule as the `jira-syntax` shell validator; `--force` semantics unchanged.

- `jira-syntax`: `validate-jira-syntax.sh` warns on flag-like tokens (`--strict`) outside `{code}`/`{noformat}` blocks. Jira parses `-text-` as strikethrough, the opening dash needs only whitespace (or a `{{` monospace opener) before it, and text effects apply inside `{{...}}` monospace, so a pair of CLI flags in prose strikes through everything between them. Backslash-escaped dashes (`\-`) pass.

### Documentation

- `jira-syntax`: `references/jira-syntax-quick-reference.md` documents the dash-strikethrough trap for CLI flags and the escape — `{{\-\-strict}}` renders as literal `--strict`, each `\-` reaching the rendered HTML as a `&#45;` entity (verified against the Jira Server 9.12 wiki renderer).
- `jira-communication`: `references/troubleshooting.md` corrects the task-checkbox claim — inline `{task}` checkboxes ARE toggleable via the API; the old claim had probed the wrong endpoint (#187).
- `jira-communication`: `references/troubleshooting.md` drops its internal-skill pointer (public repo), inlines the curl gotchas, and makes the 204 wording precise.

## [3.25.1] - 2026-08-12

### Fixed
- List jira-create.py in the detected-issue reminder (hook)

## [3.25.0] - 2026-08-08

### Added
- Add delete subcommand; report assignee and empty link sets in qa-gather (worklog)
- Add Agent Plugins 1.0.0 portable manifest (manifest)

### Fixed
- Pass limit= to user_find_by_user_string (jira-user)
- Declare the split license in both manifests (license)

## [3.23.1] - 2026-07-30

### Fixed

- `jira-communication`: `jira-create.py project --bootstrap-issues` printed its `✓ Created KEY-1: Projektmanagement` line to stdout even under `--json` / `--quiet`, so the JSON payload failed to parse (`json.loads` → "Extra data") and `--quiet` emitted two lines instead of the project key. `_create_bootstrap_issues` accepted the context dict but never consulted it; it now suppresses the line in both modes. Covered by two regression tests.

### Documentation

- `jira-communication`: `references/troubleshooting.md` documents both `--json | jq` failure modes. `jq: parse error: Invalid numeric literal at line 1, column 10` is `uv run`'s cold-cache `Installed N packages` notice reaching `jq` — uv writes it to stderr, so only a merged pipe (`2>&1`, a wrapper, or a harness capturing combined output) breaks, with `grep -v '^Installed'` as the fallback. `Cannot index array with string` is the payload shape: list-style subcommands emit a bare array, so the path is `.[]`, never `.issues[]`. Includes a per-subcommand array-vs-object table (`watchers list` is the one list subcommand that wraps its result).
- `jira-communication`: `references/watchers.md` shipped a broken bulk-watch pipeline (`jq -r '.issues[].key'`), which exits 5 against a bare array. Corrected to `.[].key`.
- `jira-communication`: the `--resolution` rule is no longer unconditional. Workflows whose terminal transition screens omit the field reject `--resolution` outright, and a follow-up `--fields-json` update fails on the edit screen for the same reason. Documented handling: prefer another terminal transition whose screen carries the field, otherwise transition without `--resolution` and verify with `resolution is EMPTY` rather than assuming the workflow post-function fired. Covered in `SKILL.md` and `references/intent-verbs.md`, cross-linked from the generic "Field 'xyz' cannot be set" section in `references/troubleshooting.md`.
- `jira-communication`: `references/versions.md` records that renaming a version propagates to every issue carrying it — issues hold a reference by numeric ID — so the rolling-placeholder release pattern needs no per-issue `fixVersions` pass. Verified against a sandbox project: the issue's `fixVersions` name changed with the version untouched by any issue edit. Also documents the sharp edge that the *old* name does not merely stop matching in JQL, it becomes invalid (`The value '<old>' does not exist for the field 'fixVersion'`, non-zero exit), so saved filters keyed on the old name break loudly rather than returning nothing.
- `jira-communication`: `references/versions.md` also warns that version `create` / `update` require project-admin rights, while assigning an existing version to an issue is an ordinary issue edit. A plain project member can do the latter and not the former, and the failure surfaces mid-procedure.
- `jira-communication`: `references/issue-editing.md`'s labels section generalised to all array-valued fields. `jira-issue.py update` has no append path (Jira's `update` verb with `add`/`remove` is not exposed), so `fixVersions`, `versions` and `components` are replaced wholesale by `--fields-json`; only `labels` has incremental `--add-label` / `--remove-label`.
- `jira-communication`: `references/links.md` dropped its "Real-world reference" section, which pointed at the internal-only `netresearch-jira` skill (via a dead GitHub URL). A public, general-purpose skill should not send readers to a reference they cannot reach; the direction semantics it corroborated are already documented in full here. Same policy applied to the two other pointers at the internal-only skill: the routing aside in `references/intent-verbs.md` is now phrased generically, and the `_create_bootstrap_issues` docstring in `jira-create.py` keeps the convention's name without the unreachable file path.

## [3.23.0] - 2026-07-27

### Changed

- `jira-communication`: `jira-create.py project --bootstrap-issues` now creates only the XXX-1 config-hub issue, using this Jira instance's dedicated "Issue Number One" issue type (summary "Projektmanagement") instead of a plain Task — falls back to Task if a `--from-project` template's issue type scheme doesn't include it. No longer auto-creates a PM Epic or Deployment Epic (dropped as unnecessary bootstrap overhead — create them by hand if a project actually needs them).

## [3.22.1] - 2026-07-26

### Fixed

- `jira-communication`: `jira-create.py project --bootstrap-issues` failed to create both Epic-type issues ("Epic Name is required") — this Jira instance requires the Epic Name custom field, which wasn't being set. Now populated automatically from the issue summary.
- `jira-communication`: `jira-create.py project` now checks whether `KEY-1` already resolves to an issue before creating — reusing an old, renamed-away project key silently skips Jira's issue numbering (the old key's redirect is permanent), so the new project's first bootstrap issue would silently NOT be `KEY-1`. Aborts with a clear error unless `--force` is passed. Discovered during a real project creation where the key had been used by a project since renamed to a different key back in 2012.

## [3.22.0] - 2026-07-25

### Added

- `jira-communication`: `jira-create.py project` creates a new Jira project by copying the permission/notification/workflow schemes from an existing project, with an optional `--bootstrap-issues` flag for the XXX-1/2/3 (config hub, PM epic, deployment epic) convention ([#165](https://github.com/netresearch/jira-skill/pull/165)).
- `jira-communication`: new `tempo-account.py` script (`customer create`, `account create`, `account link`) wrapping Tempo Accounts management ([#165](https://github.com/netresearch/jira-skill/pull/165)).

### Documentation

- `jira-syntax`: documented that validation gates the post — run it as its own step, never chained with the posting command ([#164](https://github.com/netresearch/jira-skill/pull/164)).
- `jira-communication`: documented clearing a field via `--fields-json` with an explicit `null` (typed flags like `--assignee ""` are a no-op) ([#164](https://github.com/netresearch/jira-skill/pull/164)).

## [3.21.1] - 2026-07-18

### Documentation

- `jira-communication`: `issue-editing.md`'s reference-index entry now points to `--fields-json` for custom-field updates, so it is found before guessing a non-existent `--field` flag ([#158](https://github.com/netresearch/jira-skill/pull/158)).

## [3.21.0] - 2026-07-16

### Added

- `jira-communication`: wiki-markup lint flags inline emphasis (`*bold*`, `_italic_`) glued mid-word, where Jira does not render it ([#160](https://github.com/netresearch/jira-skill/pull/160)).

### Documentation

- `jira-communication`: documented that `jira-search.py` query-subcommand options (`-f`, `-n`, `--order-by`) must come after `query`, not before it ([#161](https://github.com/netresearch/jira-skill/pull/161)).

## [3.20.0] - 2026-07-13

### Added

- `jira-communication`: wiki-markup lint flags `||` (header separators) inside table data rows, with escaped-pipe handling ([#153](https://github.com/netresearch/jira-skill/pull/153)).

### Changed

- `jira-syntax`: trimmed generic content from the quick-reference; fixed TOC links and the inline-code placeholder ([#156](https://github.com/netresearch/jira-skill/pull/156)).

### Documentation

- `jira-communication`: skill triggers on keyless Jira intent ("create/find a ticket", "pick a project"); clarified MCP-connector access ([#154](https://github.com/netresearch/jira-skill/pull/154)).
- `jira-syntax`: noted PowerShell has no code-block lexer; added validator hint ([#155](https://github.com/netresearch/jira-skill/pull/155)).

## [3.19.0] - 2026-07-06

### Added

- `jira-communication`: `jira-worklog-query.py` gains `--tempo-account` to query a customer/Tempo account's worked time ([#149](https://github.com/netresearch/jira-skill/pull/149)).

## [3.18.3] - 2026-07-01

### Documentation

- All skills: added a "no editorializing" rule for written output — commit messages, PR/MR descriptions, review comments, tickets, and chat state what changed, not how good it is ([#150](https://github.com/netresearch/jira-skill/pull/150)).
- `AGENTS.md`: documented the `atlassian-python-api >=3.41,<4` pin rationale (no Jira Cloud test tenant) ([#148](https://github.com/netresearch/jira-skill/pull/148)).

## [3.18.2] - 2026-06-27

### Fixed

- `hooks`: the Jira-key guard no longer flags `CWE`/`CVE`/encoding IDs or `PROJ-123`-style placeholders as real keys, and blocks the `PROJ`/`EXAMPLE`/`AES`/`TLS` prefixes ([#146](https://github.com/netresearch/jira-skill/pull/146)).

### Documentation

- `jira-communication`: check `jira-attachment download` exit status instead of file size, and document its auth requirement ([#145](https://github.com/netresearch/jira-skill/pull/145)); document unassigning an issue ([#144](https://github.com/netresearch/jira-skill/pull/144)).
- `jira-syntax`: document the `(/)` and `(x)` status emoticons and checklist semantics ([#141](https://github.com/netresearch/jira-skill/pull/141)).

## [3.18.1] - 2026-06-24

### Documentation

- `jira-communication`: note the Jira Cloud `[~accountId]` mention form, transition-by-status-name, and `[~mention]` username gotchas ([#140](https://github.com/netresearch/jira-skill/pull/140)).
- `jira-editing`: epic-link is edit-screen-only; subtask↔standard conversion is via the UI "Convert to Issue" ([#142](https://github.com/netresearch/jira-skill/pull/142)).

## [3.18.0] - 2026-06-18

### Added

- `jira-attachment download-all`: bulk-download every attachment on an issue in one call, with per-file progress and resilient error handling ([#134](https://github.com/netresearch/jira-skill/pull/134)).
- `jira-issue transition`: tolerant, Unicode-safe transition-name matching — transitions resolve case- and whitespace-insensitively (and across Unicode normalisation forms) instead of requiring an exact label match ([#136](https://github.com/netresearch/jira-skill/pull/136)).

### Fixed

- `jira-communication`: surface the comment count and never render requested fields silently — when a field is requested but absent it is reported rather than dropped without notice ([#127](https://github.com/netresearch/jira-skill/pull/127), [#130](https://github.com/netresearch/jira-skill/pull/130)).

### Documentation

- `jira-syntax`: clarified wiki-markup escaping rules and fixed table pipe (`|`) escaping in the reference ([#133](https://github.com/netresearch/jira-skill/pull/133)).
- `jira-syntax`: warn that a bare GitLab `!N` reference renders as image markup in Jira wiki syntax ([#138](https://github.com/netresearch/jira-skill/pull/138)).

## [3.17.0] - 2026-06-11

### Added

- `jira-comment add` / `edit`: comments are now linted for wiki-markup problems before posting. The new `lib/markup.py` `lint_wiki_markup()` helper catches the most damaging authoring mistakes: block-markup tags (`{code}`, `{noformat}`, `{quote}`, `{panel}`) used inline — these are block-level macros, so an unescaped tag with other text on the same line opens a real block mid-prose and swallows the rest of the line — plus unbalanced (odd-count) block tags and unclosed blocks. Escaped tags (`\{code\}`), inline-monospace lookalikes (`{{code}}`) and other tags inside an open block are ignored, matching the Jira Server 9.12 renderer. Findings abort the post with an explanatory error; `--force` posts anyway and downgrades findings to warnings. ([#131](https://github.com/netresearch/jira-skill/pull/131))
- `validate-jira-syntax.sh`: new error for block tags used inline (same rule as the comment lint; escaped `\{code\}` literals and `{{code}}` monospace lookalikes are stripped per line before testing), and a new warning for unescaped `*` inside `{{...}}` monospace blocks, which turns bold mid-token (e.g. `{{jira-*backup-*}}` renders "backup-" bold). Escape as `\*`.

### Changed

- `validate-jira-syntax.sh`: the unescaped-brace-inside-`{{...}}` check now skips backslash-escaped braces (`\{` `\}`), which render literally and are fine; the `{code}` language extraction and the tag-balance counts for `{code}`/`{panel}`/`{noformat}`/`{quote}`/`{anchor}` now ignore escaped literals (`\{code\}`) and inline-monospace lookalikes (`{{code}}`) — both are prose, not block markup.
- `references/cross-project-refs.md` and the quick reference now document escaping (`\{` `\}` `\*`) as the primary fix for literal braces and `*` inside `{{...}}` monospace, verified against the Jira Server 9.12 wiki renderer; splitting into separate `{{...}}` references remains a fallback when escaping hurts readability.

## [3.16.0] - 2026-06-09

### Added

- `jira-transition path KEY TARGET_STATUS`: walk a multi-stage workflow to a target status in one call, instead of repeating `list` + `do` per stage. Runs the `list → pick → do` loop internally. Because the Jira API only exposes transitions from the issue's *current* status, the walk is greedy rather than a full graph search: at each step it takes the target if directly reachable, else the single non-backward transition (names matching `reopen/cancel/reject/decline/abort/back`, or targets already visited, count as backward); an ambiguous step stops and lists the options for an explicit `do`. `--resolution`/`--comment` apply to the final transition only, `--max-steps` (default 10) caps the walk, and `--dry-run` previews the first step. Motivated by closing a ticket sitting deep in a `QA → UAT → Ready for deployment → Resolved → Closed` workflow, which previously cost 8 round-trips. Documented in `references/intent-verbs.md`.

## [3.15.0] - 2026-05-28

### Fixed

- `jira-search query`, `jira-qa-gather`, `jira-worklog-query`: JQL search now works on Atlassian Cloud. Atlassian's CHANGE-2046 removed `/rest/api/2/search` and `/rest/api/3/search` from Cloud; `atlassian-python-api` hardcodes `api_version=2` so its `jql()` method failed with "The requested API has been removed" on every `*.atlassian.net` instance. `LazyJiraClient.jql()` now overrides the library and calls the new cursor-paginated `/rest/api/3/search/jql` endpoint directly on Cloud while Server/DC still goes through the library unchanged. The override translates cursor pagination (`nextPageToken`/`isLast`) back to the `startAt`/`total` shape the callers expect, so paginating loops keep terminating correctly on Cloud — no caller changes needed. Cloud detection uses `is_cloud_url(client.url)` (strict `.atlassian.net` match) rather than the library's `cloud` flag for cross-version robustness. Surgical override rather than bumping `atlassian-python-api` to 4.x — the 4.x line still has open Cloud-pathway bugs and the project cannot verify against a Cloud tenant. Inefficiency caveat: each call drains pages from index 0 up to `start + limit` because the new endpoint is cursor-based and we cannot resume from an offset, so deep pagination is O(N²) until upstream Cloud-aware `jql()` lands. Original fix by [@rschmied](https://github.com/rschmied) in [#107](https://github.com/netresearch/jira-skill/pull/107); pagination + Cloud-detection hardening in [#112](https://github.com/netresearch/jira-skill/pull/112).

### Changed

- `validate-jira-syntax.sh`: the "Unsupported `{code:<lang>}` language" error now suggests the closest-fit valid language for common stumbles instead of always falling back to the full valid-languages list. Identifiers are matched case-insensitively (`Dockerfile`, `Makefile`, `HCL`, `TypeScript` etc. all resolve). Recognised hints: `hcl/tf/terraform/tofu` → `{code:none}`, `dockerfile/containerfile` → `{code:bash}` or `{code:none}`, `rust/rs` → `{code:none}`, `kotlin/kt` → `{code:java}` or `{code:none}`, `typescript/ts/tsx` → `{code:javascript}` or `{code:none}`, `shell/zsh/fish/console` → `{code:bash}` or `{code:none}`, `make/makefile` → `{code:none}`, `ini/toml/conf/properties` → `{code:none}`, `diff/patch` → `{code:none}`, `go-template/gotmpl/jinja/jinja2` → `{code:none}`. Unknown languages still get the full valid-languages list.

### Added

- `jira-issue update --description / -d`: typed flag for plain description edits — previously required `--fields-json '{"description": "..."}'` with its JSON-escaping fragility. `--description -` reads the body from stdin so multi-line wiki markup can be piped in without shell-escape gymnastics. `references/issue-editing.md` updated; the long-tail `--fields-json` route remains for custom-field payloads.
- `jira-issue work / qa / qa-fail / act`: four single-call intent verbs that compose existing API endpoints (issue + comments + changelog + remote_links + transitions) into the right bundle for one specific intent — replacing the common `jira-issue get` + `jira-comment list` 2-call (or worse, with shell-side filtering, 5–6-call) pattern.
  - `work KEY` — description + all comments + attachments + links (use when starting work on a ticket)
  - `qa KEY` — description + handover bundle (comments around the most recent INTO_QA transition, before-or-after agnostic — empirically 80% of handover comments precede the transition click)
  - `qa-fail KEY` — description + reviewer rejection comment + implementer scope/clarification context from the same QA window
  - `act KEY` — meta + available transitions (one call before transitioning, replaces meta-fetch + transition-list)
  - All verbs support `--json`, `--quiet` and the standard global flags; `work`, `qa`, `qa-fail` also support `--truncate N` (act has no body to truncate)
  - Status-set classification configurable per profile via `qa_status_names` / `working_status_names` / `resolved_status_names` (or env vars). Defaults cover common single-stage and multi-stage QA workflows. Multi-stage progressions (`QA→QA2`, `Review→UAT`, `QA→Acceptance`) are correctly classified as forward, not as fail.
  - SKILL.md `## Auto-Trigger` rewritten as an intent-routing table; `references/intent-verbs.md` documents the heuristics, status sets, and configuration.
- `lib/changelog.py`: `extract_status_transitions_with_authors()`, `classify_transition()`, `find_transition_window()` helpers used by the intent verbs.
- `lib/config.py`: `load_status_sets(profile=...)` resolves the three status sets from profile fields, env vars, or built-in defaults.
- `jira-link create`: `--source` / `--target` named aliases for `FROM_KEY` / `TO_KEY`. `--source S --target T --type X` is equivalent to `create T S --type X`. Mixing positional with named forms is rejected. The named form is recommended when the direction matters (it always does) so the call-site reads as English instead of relying on positional convention.
- `jira-link bulk-create`: read a CSV (`--from-csv PATH`, or `-` for stdin) with header `from,to,type` and create one link per row, mirroring the same direction convention as `create` ("TO does X to FROM"). `--dry-run` previews each resolved sentence without POSTing. `--skip-existing` checks the FROM ticket's `issuelinks` and skips rows where a link of the same type already connects FROM and TO (either direction) — useful because Jira Server is not idempotent on link creation. `--abort-on-error` (default) halts on the first failed row; `--continue-on-error` logs and keeps going. Per-row output uses `[N/M]` indices, ends with a `created: K, skipped: S, failed: F` summary, and the `--json` mode emits one JSON object per line plus a final `summary: true` object (JSONL). Link types are resolved once via a single `get_issue_link_types()` call regardless of how many rows reference them.
- `jira-link bulk-delete`: delete many issue links by ID, either from a comma-separated `--ids` list or a file (`--ids-file PATH`, `-` for stdin). Each ID is fetched first so per-row output shows the affected issues (`[101] TEST-2 ↔ TEST-1 (Blocks)`). Same `--dry-run`, `--abort-on-error / --continue-on-error`, and JSONL summary semantics as `bulk-create`.
- `jira-link invert`: one-shot fix for a backwards link. Given `--id N`, fetches the link, deletes it, and re-creates it with FROM/TO swapped. `--dry-run` shows `Would invert: <current sentence> → <new sentence>`. If the inverted POST fails, the script attempts to re-create the original; if that rollback also fails, it exits non-zero with an `INCONSISTENT STATE` error referencing both directions and the original link ID so the human can fix it in the Jira UI.
- `jira-search query --order-by "FIELD [ASC|DESC]"`: append an `ORDER BY` clause to the JQL without editing the query string. Repeatable for multi-key sorts (`--order-by "priority DESC" --order-by "created ASC"` produces one comma-separated `ORDER BY`). Errors with exit 2 if the JQL already contains `ORDER BY` and points at the embedded form as the natural alternative.
- `references/jql-quick-reference.md`: new top-level "Sorting (`ORDER BY`)" section near the top showing both equivalent forms (embedded vs. flag).

## [3.13.1] - 2026-04-30

### Added

- `jira-syntax`: validator now flags `{code:LANG}` whose `LANG` is not in the Jira Server source-code formatter set, mirroring the server-side error and pointing at `{code:none}`. Quick reference replaces the vague "many more — check Jira documentation" line with the authoritative formatter list grouped by category, calls out the literal `c#`/`c++` form, and lists common identifiers that look valid but are not (typescript, rust, shell, yml, typoscript). ([#94](https://github.com/netresearch/jira-skill/pull/94))

### Fixed

- `jira-worklog list`: extract plain text from Cloud ADF (`{type, content}`) comment payloads instead of rendering the raw dict's `repr()`; `--truncate` no longer raises `TypeError` when slicing such a comment. Adds a shared `comment_to_text()` helper in `lib/output.py` (also used by `jira-worklog-query.py`) that normalizes None / Server-string / Cloud ADF dict comment shapes to text. ([#92](https://github.com/netresearch/jira-skill/pull/92))
- `jira-syntax` validator: switch ERRORS/WARNINGS counters to pre-increment so `(( ))` returns the new (non-zero) value — the post-increment form returned 0 on first call and tripped `set -e`, aborting the script before the summary printed and making warning-only runs exit with code 1.
- `jira-syntax` validator: treat `{code:language}` as a placeholder warning rather than a hard error so the bundled templates (which intentionally ship the literal word "language" as a fill-in) still run cleanly.
- `jira-syntax` validator: use Bash built-in `[[ ]]` pattern matching for the `{code:LANG}` membership test — avoids spawning `printf`+`grep` per unique language and keeps shell-significant identifiers (`c#`, `c++`) literal.
- `jira-syntax` quick reference: backtick the `<name>` token in the reference blockquote so Markdown renderers don't strip it as an HTML tag.

### Changed

- CI/release: grant the reusable release workflow `id-token: write` and `attestations: write` (required by `actions/attest-build-provenance` for SLSA build-provenance attestations on release archives); drop unused `pull-requests: write`. Drop the deprecated `with: { bump, attest }` inputs and the `workflow_dispatch` trigger from `.github/workflows/release.yml` — both inputs are ignored upstream and the manual trigger did nothing useful since releases ship via signed tag-push only. ([#91](https://github.com/netresearch/jira-skill/pull/91), [#93](https://github.com/netresearch/jira-skill/pull/93))

## [3.13.0] - 2026-04-27

### Added

- **`jira-qa-gather.py`**: Single-call discovery utility for QA reviewers. Returns issue + description + comments + worklog + structured issue links + web/remote links + URLs extracted from prose (MR/PR/pipeline/commit/tag/release/issue) + sibling tickets in one shot. Supports `--json`, `--quiet`, `--no-siblings`, `--sibling-window`, `--max-siblings`. Designed for the [`peer-qa-review`](https://github.com/netresearch/peer-qa-review-skill) skill but useful for any review workflow. Reuses comment data from the initial issue fetch (no second API call); sibling search uses `updated >= -Nd` so open tickets are included; project/issue keys quoted in JQL; exception messages sanitized via `_sanitize_error`. CLI smoke tests added in `tests/test_cli_smoke.py`. Companion reference `references/qa-gather.md`. ([#80](https://github.com/netresearch/jira-skill/pull/80))
- `jira-search.py --start-at`: server-side pagination flag for large result sets.

### Fixed

- `jira-syntax`: correct closing-tag detection for `{code}` and `{panel}` macros; tighter regex; here-string + occurrence-count rewrite; restore executable bit on `validate-jira-syntax.sh`; remove false-positive suppression from inline-code warning.
- `jira-search`: harden pagination output and validation.
- `jira-validate`: use `LazyJiraClient` in `check_connectivity`; always show the "ignored `--profile`" warning when applicable.
- `jira-transition`: fix hardcoded comment truncation.
- SKILL.md compatibility line: drop `curl` from the dependency list (no longer required).

## [3.12.0] - 2026-04-19

### Added

- **`jira-watchers.py`**: List, add, and remove watchers on issues with `--dry-run` previews and idempotent self-watch defaults. Surfaces `isWatching` state in the list header, distinguishes 403 vs 404 error shapes, and pins DC vs Cloud watcher-delete parameter mapping.
- **`jira-version.py`**: Full version CRUD — list (paginated, `--query`, `--order-by`, client-side status filter), get (by ID or name with `--project`, optional `--counts`), create (dates, flags, `--dry-run`, 409 duplicate-name surfacing), update via safe-merge helper (GET + merge + PUT), release/unrelease, archive/unarchive, move (`--after` / `--position`), merge (`--dry-run` counts preview), delete (with reassign flags, orphan warning, dry-run reference counts).
- `evals/run-evals.sh` — headless runner for the comprehensive eval suite using `claude --print --output-format stream-json --plugin-dir`. Emits per-eval pass/fail and tool-call counts, plus an optional consolidated `--results-json`. Documented in root `AGENTS.md`.
- 5 new eval cases (IDs 14–18) probing reference-load behavior for the refactored skill.
- Reference docs `watchers.md` and `versions.md` with "When to load" headers.

### Changed

- **Progressive-disclosure refactor of `jira-communication/SKILL.md`**: extract advanced examples into 8 new feature-class references (`issue-editing`, `creation`, `comments`, `worklog`, `attachments`, `links`, `agile`, `fields-and-users`). SKILL.md drops from 491 to 392 words. All 12 references carry standardized "When to load" headers so Claude loads the right one on demand. A 3× baseline + 3× post-refactor eval comparison shows zero pass→fail regressions, and tool-call delta ≤ +1 per eval versus the stricter max_baseline vs min_post rubric (worst case: eval 11 gains one Read call to load `references/creation.md`).
- Scrub Netresearch-specific identifiers (`doreen.wienhold`, `doreen`) from eval prompts; `create-issue-with-reporter` uses `paul.siedler` as the reporter and the former `user-search` eval is reframed as `user-me` to exercise `jira-user.py me`.

## [3.11.0] - 2026-04-17

### Added

- **`jira-link.py list`**: List all issue links on an issue with IDs, link type, direction, and related issue key/summary/status. Supports `--json` and `--quiet` output modes.
- **`jira-link.py delete`**: Remove an issue link by `--id` or by the combination of `--to`/`--type`. Detects ambiguous matches and requires `--id` to disambiguate. Supports `--dry-run` preview.
- **`jira-issue.py time-in-status PROJ-123 [--status X]`**: report cumulative time an issue has spent in each status (or in a single status when `--status` is given). Re-entered statuses are summed. `--status` accepts a fuzzy term — "review" resolves to "In Review" on most instances; ambiguous matches list candidates. ([#72](https://github.com/netresearch/jira-skill/issues/72))
- **`jira-board.py list --name PATTERN`**: server-side partial match on board name, so the Jira API does the filtering. Eliminates pulling thousands of boards to grep client-side on large instances. ([#72](https://github.com/netresearch/jira-skill/issues/72))
- **`references/jql-cookbook.md`**: translation guide for turning natural-language queries like *"open bugs stale for 2 weeks"* into safe JQL. Covers `statusCategory` vs. `status`, "blocked" disambiguation, resolver pointers, and worked examples. Complements the existing `jql-quick-reference.md`. ([#72](https://github.com/netresearch/jira-skill/issues/72))

### Changed

- SKILL.md: add examples for the new `jira-link list`/`delete` subcommands and the previously-undocumented `jira-weblink delete`. Full CRUD for both scripts is still discoverable via `--help`; SKILL.md shows the operations most relevant to the new delete workflow within the 500-word cap.
- **`jira-issue.py --json get` now returns compact JSON by default** — null and empty-list fields are stripped, trimming the typical issue payload from ~50 KB (dominated by null `customfield_*` entries) to a few KB. Pass `--raw` to restore the full Jira response. ([#72](https://github.com/netresearch/jira-skill/issues/72))
- SKILL.md: add examples for `jira-issue get --expand changelog,transitions`, compact-vs-`--raw` JSON, `time-in-status`, and `jira-board list --name`. Reference the new `jql-cookbook.md`.

## [3.10.1] - 2026-04-16

### Fixed

- Windows: ensure UTF-8 stdout/stderr to prevent `charmap` codec errors that caused duplicate Jira operations (issues, comments, transitions) when Unicode status symbols failed to print after successful API calls ([#61](https://github.com/netresearch/jira-skill/pull/61))
- DRY up Windows UTF-8 stream configuration — `config.py` now reuses `output._ensure_utf8_streams()` instead of duplicating the logic
- Fix ruff F541 lint error (f-string without placeholders) in `jira-user.py`

## [3.10.0] - 2026-04-16

### Added

- **`jira-attachment.py add`**: Upload files as Jira issue attachments with `--dry-run` preview. Supports `--json`, `--quiet`, and default output modes. ([#64](https://github.com/netresearch/jira-skill/pull/64))
- **`jira-create.py --reporter`**: Set issue reporter at creation time via `--reporter` / `-r` flag, reusing `resolve_assignee()` for user resolution. ([#62](https://github.com/netresearch/jira-skill/pull/62))
- **`jira-user.py search`**: Search users by partial name, username, or email with `--limit` option. Server/DC and Cloud API fallback. ([#62](https://github.com/netresearch/jira-skill/pull/62))
- Evals 11-13 with baseline/iteration proofs for reporter, user search, and attachment upload

### Fixed

- CI: renamed `lint.yml` to `validate.yml` per skill-repo convention ([#63](https://github.com/netresearch/jira-skill/pull/63))

## [3.9.0] - 2026-04-09

### Added

- **`jira-weblink.py`**: Full CRUD for Jira web links (remote links) — `add`, `list`, `update`, `delete` subcommands for managing external URLs on issues. Supports identification by link ID or URL with proper conflict detection. ([#60](https://github.com/netresearch/jira-skill/pull/60))
- **`jira-issue.py get`**: Now displays issue links (with directional arrows `→`/`←`) and web links (`[id] title — url`) in both text and JSON output. Web links available as `webLinks` key in JSON. ([#60](https://github.com/netresearch/jira-skill/pull/60))
- `--fields weblinks` pseudo-field to explicitly request web link fetching when filtering fields

### Fixed

- `--fields` parsing now filters empty tokens and preserves field order
- Removed duplicate `LICENSE` file (split licensing already covered by `LICENSE-MIT` and `LICENSE-CC-BY-SA-4.0`)
- Corrected `composer.json` license field to `(MIT AND CC-BY-SA-4.0)`
- Added CLAUDE.md symlinks in skill directories for agent discovery
- CI: use reusable harness-verify workflow from skill-repo-skill

## [3.8.0] - 2026-04-02

### Added

- **`jira-worklog-query.py`**: Cross-cutting worklog query tool with date range, user, project, issue, epic, and sprint filters. Supports summary, detail, JSON, and quiet output modes. Auto-detects Tempo Timesheets plugin for faster server-side filtering with fallback to Jira REST API. ([#59](https://github.com/netresearch/jira-skill/pull/59))

### Fixed

- Use `${CLAUDE_SKILL_DIR}` for script paths in SKILL.md for portability ([#58](https://github.com/netresearch/jira-skill/pull/58))

## [3.7.0] - 2026-04-02

### Added

- **`jira-issue.py delete`**: Delete issues with `--dry-run` preview and `--delete-subtasks` support. Uses library's native `delete_issue()` method. Closes [#54](https://github.com/netresearch/jira-skill/issues/54). ([#56](https://github.com/netresearch/jira-skill/pull/56))
- **`jira-move.py` type change**: Support changing issue type within the same project via `--issue-type` flag (e.g., `jira-move issue PROJ-123 PROJ --issue-type Task`). Matches Jira's own "Move" semantics. Closes [#55](https://github.com/netresearch/jira-skill/issues/55). ([#57](https://github.com/netresearch/jira-skill/pull/57))

### Fixed

- Hook output shows absolute `uv run` commands instead of bare script names
- Pre-existing ruff lint error in test file (extraneous f-string prefix)

## [3.6.1] - 2026-03-26

### Fixed

- Resolve all open issues: multi-profile auto-resolution, error sanitization, validate script improvements ([#47](https://github.com/netresearch/jira-skill/pull/47), [#48](https://github.com/netresearch/jira-skill/pull/48))
- Pin reusable workflow reference to commit SHA ([#49](https://github.com/netresearch/jira-skill/pull/49))
- Use branch ref for org-internal reusable workflows ([#52](https://github.com/netresearch/jira-skill/pull/52))

### Changed

- Update astral-sh/setup-uv action to v8 ([#53](https://github.com/netresearch/jira-skill/pull/53))

## [3.6.0] - 2026-03-22

### Added

- **`--assignee me` support**: Shared `resolve_assignee()` in `lib/client.py` resolves `"me"` via `client.myself()` on Cloud and Server/DC. Works on any script with `--assignee`. ([#38](https://github.com/netresearch/jira-skill/pull/38))
- **Subtask type auto-detection**: `resolve_subtask_type()` queries Jira API `subtask` boolean — no naming convention assumptions. `jira-create.py` auto-resolves when `--parent` given. ([#39](https://github.com/netresearch/jira-skill/pull/39))
- **`jira-fields.py types [PROJECT]`**: List available issue types with subtask flag
- **`jira-comment.py delete`**: Delete comments. Closes [#33](https://github.com/netresearch/jira-skill/issues/33). ([#40](https://github.com/netresearch/jira-skill/pull/40))
- **Skill evals**: 14 eval scenarios testing all common Jira operations

### Changed

- **SKILL.md rewritten for direct execution**: Copy-paste recipes for all operations. Agents go from 3-9 tool calls to 1 per task (-52% average)
- **Assignee resolution deduplicated**: Shared `resolve_assignee()` replaces duplicated blocks in `jira-create.py` and `jira-issue.py`

## [3.5.0] - 2026-03-21

### Added

- **`jira-move.py`**: Move issues between projects ([#37](https://github.com/netresearch/jira-skill/pull/37))

## [3.4.0] - 2026-03-17

### Added

- Agent Skills spec frontmatter and improved descriptions

## [3.3.5] - 2026-02-27

### Fixed

- **jira-issue.py**: Guard assignee lookup against non-list API response on Server/DC
- **jira-create.py**: Same assignee lookup fix applied to issue creation
- **plugin.json**: Align plugin name with SKILL.md
- **composer.json**: Rename package to match repository name

### Documentation

- **SKILL.md**: Add working directory note clarifying script path context

## [3.3.4] - 2026-02-25

### Added

- **Multi-profile support**: Work with multiple Jira instances via `~/.jira/profiles.json` (#15)
  - New config format `~/.jira/profiles.json` with named profiles and project mappings
  - Automatic profile resolution: URL host matching, project key mapping, directory context
  - `--profile`/`-P` flag added to all 14 CLI scripts
  - `jira-setup.py --profile NAME`: Create/update named profiles interactively
  - `jira-setup.py --migrate`: Convert existing `~/.env.jira` to profiles.json
  - `jira-validate.py --profile NAME`: Validate specific profile
  - `jira-validate.py --all-profiles`: Validate all profiles with status table
  - `.jira-profile` file support for per-directory profile selection
  - Hook script detects and suggests profiles from issue keys and URLs
  - Full backwards compatibility: `~/.env.jira` continues to work as fallback
- **New library functions** in `scripts/lib/config.py`:
  - `load_profiles()`: Load and validate profiles.json
  - `resolve_profile()`: Priority-based profile resolution algorithm
  - `profile_to_config()`: Convert profile to env-style config dict
  - `load_config()`: Unified loader combining profiles and legacy env files
- **Comprehensive test suite**: 187 tests covering CLI smoke tests, config, client, and security (#15)

### Fixed

- **SKILL.md**: Clean frontmatter and align description with quality standards

## [3.3.3] - 2026-02-20

Internal maintenance release (CI improvements).

## [3.3.2] - 2026-02-15

### Fixed

- **SKILL.md**: Align description with writing-skills quality standard

## [3.3.1] - 2026-02-07

Internal maintenance release (CI improvements).

## [3.3.0] - 2026-01-30

### Added

- **allowed-tools field** (experimental): Pre-approved tool permissions per Agent Skills spec
  - jira-communication: `Bash(uv run scripts/*:*) Read`
  - jira-syntax: `Bash(scripts/validate-jira-syntax.sh:*) Read`
  - See: https://agentskills.io/specification#allowed-tools-field
- **GitHub Actions release workflow**: Automated package building on tag push (#11)
  - `jira-integration-plugin-*.zip` - Full plugin for multi-skill platforms
  - `jira-communication-skill-*.zip` - Standalone skill for Claude Desktop
  - `jira-syntax-skill-*.zip` - Standalone skill for Claude Desktop

### Changed

- **README.md**: Clarify this is a plugin containing skills, not a standalone skill
- **README.md**: Add installation options for plugin vs individual skill packages
- **README.md**: Reference Agent Skills specification for cross-platform compatibility
- Remove root-level SKILL.md (redundant for plugin architecture)

## [3.2.1] - 2026-01-22

### Fixed

- **hooks.json**: Remove duplicate hooks declaration (#12)

## [3.2.0] - 2026-01-22

### Added

- **UserPromptSubmit hook**: Auto-detect Jira issue keys in user prompts (#10)
- **AGENTS.md**: Document release workflow

## [3.1.6] - 2026-01-14

### Fixed

- **jira-issue.py**: Use `accountId` for assignee updates on Jira Cloud (#9)
- **jira-link.py**: Use correct API format for `create_issue_link`
- **Documentation**: Add working directory note and fix script tables (#8)

## [3.1.5] - 2026-01-07

### Changed

- **SKILL.md**: Reduce size for context efficiency

## [3.1.4] - 2026-01-07

### Changed

- **jira-communication SKILL.md**: Reduce size for context efficiency

## [3.1.3] - 2026-01-06

### Added

- **Agent Skills branding**: Cross-platform compatibility improvements (#6)

### Fixed

- **plugin.json**: Update skills schema to path strings format (breaking schema change)

### Changed

- **Author metadata**: Remove email from author nodes, add URL to plugin.json
- **Documentation**: Add source repository footer for contributions

## [3.1.2] - 2025-12-19

### Added

- **Auto-trigger**: Automatic activation on Jira URLs and interactive auth setup
- **CAPTCHA detection**: Challenge detection for Jira Server/DC authentication

### Fixed

- **Security**: Address security issues identified by CodeQL scan
- **skill-creator**: Apply skill-creator best practices to SKILL.md files

## [3.1.1] - 2025-12-15

### Fixed

- **composer.json**: Add Netresearch to description, update email

## [3.1.0] - 2025-12-12

### Added

- **Attachment support**: Download and list issue attachments via `jira-issue.py`
- **Output improvements**: Enhanced table formatting and field display (#4)

### Fixed

- **jira-transition.py**: Use `set_issue_status` for Jira Server/DC compatibility
- **jira-comment.py**: Restore comment support via `update` parameter
- **Consistency improvements**: Standardized output formatting across scripts

### Documentation

- **AGENTS.md**: Adopt [agents.md](https://agents.md) convention for AI agent instructions
  - Root AGENTS.md with global rules and SKILL.md conventions
  - Scoped AGENTS.md files for jira-communication and jira-syntax skills
  - CLAUDE.md now symlinks to AGENTS.md for backward compatibility
- **Branding**: Added Netresearch attribution to README.md and SKILL.md

## [3.0.2] - 2025-11-26

### Added

- **composer.json**: Composer-based skill package distribution via `netresearch/agent-jira-skill`
- **references/jql-quick-reference.md**: Validated JQL syntax reference (validated against official docs)
- **references/troubleshooting.md**: Setup and error guidance for common issues
- **Environment variable fallback**: `~/.env.jira` is now optional when `JIRA_URL` and auth env vars are directly set (file takes priority if present)

### Fixed

- **jira-worklog.py**: Auto-normalize `--started` timestamp format (handles ISO8601 without timezone)
- **jira-worklog.py**: Use correct atlassian-python-api method for adding worklogs
- **jira-user.py**: Resolve user lookup on Jira Server/DC with multi-fallback approach (direct username, REST API search, Cloud-compatible fallback)
- **jira-issue.py**: Add missing `--json`, `--quiet`, `--full` flags to `get` subcommand
- **jira-issue.py**: Fix `--fields` parameter to pass string instead of list to Jira API
- **jira-issue.py**: Add truncation notice with `--full` option for complete content retrieval

### Improved

- **SKILL.md**: Enhanced description with explicit 11-point capability list
- **Cross-references**: Added references to jira-syntax skill for content formatting
- **Workflow examples**: Added common workflow patterns with prominent flag ordering warning

### Documentation

- CLI flag ordering requirement documented in SKILL.md
- Cleaned up outdated documentation files

## [3.0.1] - 2025-11-25

### BREAKING CHANGES

- **jira-search.py**: Replaced `--output` choice option with standard `--json` and `--quiet` flags
  - `--output table` → default (no flags)
  - `--output json` → `--json`
  - `--output keys` → `--quiet`

### Added

- **jira-validate.py**: Added `--json` and `--quiet` options for consistent CLI interface
- **jira-fields.py**: Added `--quiet` option (outputs field IDs only)
- **jira-link.py**: Added `--quiet` option (outputs link type names only)

### Fixed

- All 12 scripts now consistently support `--help`, `--json`, and `--quiet` as documented in SKILL.md

## [3.0.0] - 2025-11-25

### BREAKING CHANGES

- **Removed MCP server dependency**: The `mcp-atlassian` Docker-based MCP server is no longer used
- **New invocation pattern**: All operations now use `uv run scripts/...` instead of MCP tool calls
- **Skill renamed**: `jira-mcp` → `jira-communication`

### Added

- **Script-based architecture**: Lightweight Python scripts with PEP 723 inline dependencies
- **Shared library** (`lib/`): Common utilities for client initialization, config, and output formatting
- **Core scripts** (`scripts/core/`):
  - `jira-validate.py` - Environment validation with actionable error messages
  - `jira-worklog.py` - Time tracking (add, list)
  - `jira-issue.py` - Issue operations (get, update)
  - `jira-search.py` - JQL search queries
- **Workflow scripts** (`scripts/workflow/`):
  - `jira-create.py` - Issue creation with all common fields
  - `jira-transition.py` - Status transitions with comments
  - `jira-comment.py` - Comment operations
  - `jira-sprint.py` - Sprint operations (list, issues, current)
  - `jira-board.py` - Board operations (list, issues)
- **Utility scripts** (`scripts/utility/`):
  - `jira-fields.py` - Field search and listing
  - `jira-user.py` - User information
  - `jira-link.py` - Issue linking
- **New features**:
  - `--dry-run` flag for all write operations
  - `--json`, `--quiet` output format options
  - Actionable error messages with suggestions
  - Auto-detection of Jira Cloud vs Server/DC

### Changed

- **Dependencies**: Now uses `uv`/`uvx` instead of Docker
- **Context usage**: Reduced from ~8,000-12,000 tokens to ~500 tokens
- **Startup time**: Reduced from 3-5s (Docker) to <1s

### Removed

- `mcp-atlassian` MCP server configuration
- Docker dependency
- Confluence operations (separate skill if needed)
- Old `jira-mcp` skill (use git history for reference)

### Migration

See `skills/jira-communication/references/migration-guide.md` for detailed migration instructions from v2.x.

## [2.0.1] - 2025-11-25

### Fixed
- **SKILL.md Frontmatter**: Removed invalid fields (`version`, `mcp_servers`) that are not recognized by Claude Code skill loading
- **Skill Triggering**: Moved "when to use" information from SKILL.md body to `description` field for proper skill activation
- **plugin.json Structure**: Added missing `skills` array declaration with proper paths to both skills

### Improved
- **Token Efficiency**: Reduced jira-mcp/SKILL.md from ~415 to ~129 lines (69% reduction)
- **Token Efficiency**: Reduced jira-syntax/SKILL.md from ~243 to ~83 lines (66% reduction)
- **Progressive Disclosure**: SKILL.md files now serve as lean entry points, directing to comprehensive reference files
- **Navigation**: Added Table of Contents to `jql-reference.md` and `jira-syntax-quick-reference.md` for easier navigation

### Changed
- **Description Field**: Now includes comprehensive trigger patterns (10 triggers for jira-mcp, 8 for jira-syntax)
- **SKILL.md Structure**: Follows skill-creator best practices with concise body pointing to references
- **Reference Files**: Long reference files (>100 lines) now have TOCs for better discoverability

### Documentation
- Updated CLAUDE.md to reflect leaner skill architecture
- Skills validated against skill-creator framework best practices

## [2.0.0] - 2024-11-07

### ⚠️ BREAKING CHANGES

**Major architectural redesign**: The unified `jira` skill has been split into two specialized skills within a single plugin:

- **jira-mcp**: MCP server communication and Jira API operations
- **jira-syntax**: Jira wiki markup syntax validation and templates

**Migration Required**: See MIGRATION.md for upgrade instructions.

### Changed
- **Plugin name**: `jira` → `jira-integration`
- **Skill structure**: Single unified skill → Two specialized skills
- **File organization**: Templates, references, and scripts reorganized by skill
- **Activation patterns**: Skills now activate independently based on context

### Added
- **jira-mcp skill**: Dedicated MCP communication and API operations
  - `references/jql-reference.md`: Comprehensive JQL syntax guide with examples
  - `references/mcp-tools-guide.md`: Complete MCP tool documentation
  - `references/workflow-patterns.md`: Common multi-step operation sequences
- **jira-syntax skill**: Dedicated syntax validation and templates
  - Same templates moved from unified skill
  - Same syntax reference and validation scripts
- **MIGRATION.md**: Complete migration guide from v1.x to v2.0.0
- **Plugin-level configuration**: Both skills declared in single `plugin.json`

### Improved
- **Separation of concerns**: API operations vs syntax enforcement
- **Offline capability**: jira-syntax works without MCP server for validation
- **Clearer activation**: Skills activate based on specific context
- **Better documentation**: Dedicated references for each domain
- **Easier maintenance**: Update skills independently

### Removed
- Old unified `skills/jira/` directory (archived in `archive/jira-unified/`)

## [1.0.3] - 2024-11-07

### Fixed
- Added Docker as explicit prerequisite in README.md to prevent installation errors
- Removed references to non-existent templates (Task Template, Comment Templates) from documentation
- Updated template section to accurately reflect available resources

### Added
- CHANGELOG.md following Keep a Changelog format for better version tracking

## [1.0.2] - 2024-11-07

### Fixed
- Moved MCP server configuration inline to avoid collisions when working on this project
- Fixed environment file path for Docker-based MCP server execution
- Corrected `JIRA_ENV_FILE` reference to use `${HOME}/.env.jira` instead of relative path

### Changed
- Updated plugin metadata for better marketplace integration
- Cleaned up CLAUDE.md documentation for clearer skill guidance

## [1.0.1] - 2024-11-06

### Changed
- Updated plugin metadata and documentation
- Improved CLAUDE.md with clearer project architecture guidance

## [1.0.0] - 2024-11-06

### Added
- Initial release of Jira Integration Skill
- Automatic MCP server configuration via bundled `.mcp.json`
- Docker-based mcp-atlassian server integration
- Comprehensive Jira wiki markup syntax enforcement
- Bug report template with proper Jira formatting
- Feature request template with acceptance criteria structure
- Complete Jira syntax quick reference documentation
- Syntax validation script for Jira wiki markup
- Support for all mcp-atlassian MCP tools:
  - Issue CRUD operations (create, read, update, search)
  - JQL query support for advanced searching
  - Project and sprint management
  - Worklog tracking and time logging
  - Comment management with proper formatting
  - Issue linking (blocks, relates to, duplicates, epic)
  - Attachment upload and download
  - Issue transitions and workflow management
  - Batch operations for bulk updates
- Comprehensive README with installation and usage examples
- Integration with Netresearch Claude Code Marketplace
- MIT License

### Documentation
- Complete README.md with installation, usage, and troubleshooting
- SKILL.md activation patterns and workflow guidance
- CLAUDE.md project architecture and development guidelines
- Jira syntax quick reference with examples
- Template documentation for bug reports and feature requests

## Release Notes

### Version 1.0.2
This release focuses on improving the reliability of MCP server configuration by moving it inline with the skill. This prevents configuration conflicts and ensures the correct environment file path is used for Docker-based execution.

### Version 1.0.0
First stable release providing comprehensive Jira integration through Claude Code. The skill enforces proper Jira wiki markup syntax across all operations, includes ready-to-use templates, and provides seamless Docker-based MCP server integration with zero manual configuration required.

## Links

- [Repository](https://github.com/netresearch/jira-skill)
- [mcp-atlassian](https://github.com/sooperset/mcp-atlassian)
- [Claude Code Marketplace](https://github.com/netresearch/claude-code-marketplace)
- [Jira Wiki Markup Reference](https://jira.atlassian.com/secure/WikiRendererHelpAction.jspa?section=all)

[Unreleased]: https://github.com/netresearch/jira-skill/compare/v5.3.0...HEAD
[5.3.0]: https://github.com/netresearch/jira-skill/compare/v5.2.0...v5.3.0
[5.2.0]: https://github.com/netresearch/jira-skill/compare/v5.1.0...v5.2.0
[5.1.0]: https://github.com/netresearch/jira-skill/compare/v5.0.0...v5.1.0
[5.0.0]: https://github.com/netresearch/jira-skill/compare/v4.3.3...v5.0.0
[4.3.3]: https://github.com/netresearch/jira-skill/compare/v4.3.2...v4.3.3
[4.3.2]: https://github.com/netresearch/jira-skill/compare/v4.3.1...v4.3.2
[4.3.1]: https://github.com/netresearch/jira-skill/compare/v4.3.0...v4.3.1
[4.3.0]: https://github.com/netresearch/jira-skill/compare/v4.2.0...v4.3.0
[4.2.0]: https://github.com/netresearch/jira-skill/compare/v4.1.0...v4.2.0
[4.1.0]: https://github.com/netresearch/jira-skill/compare/v4.0.0...v4.1.0
[4.0.0]: https://github.com/netresearch/jira-skill/compare/v3.34.0...v4.0.0
[3.34.0]: https://github.com/netresearch/jira-skill/compare/v3.33.0...v3.34.0
[3.33.0]: https://github.com/netresearch/jira-skill/compare/v3.32.3...v3.33.0
[3.32.4]: https://github.com/netresearch/jira-skill/compare/v3.32.3...v3.32.4
[3.32.3]: https://github.com/netresearch/jira-skill/compare/v3.32.2...v3.32.3
[3.32.2]: https://github.com/netresearch/jira-skill/compare/v3.32.1...v3.32.2
[3.32.1]: https://github.com/netresearch/jira-skill/compare/v3.32.0...v3.32.1
[3.32.0]: https://github.com/netresearch/jira-skill/compare/v3.31.3...v3.32.0
[3.31.3]: https://github.com/netresearch/jira-skill/compare/v3.31.2...v3.31.3
[3.31.2]: https://github.com/netresearch/jira-skill/compare/v3.31.1...v3.31.2
[3.31.1]: https://github.com/netresearch/jira-skill/compare/v3.31.0...v3.31.1
[3.31.0]: https://github.com/netresearch/jira-skill/compare/v3.30.1...v3.31.0
[3.30.1]: https://github.com/netresearch/jira-skill/compare/v3.30.0...v3.30.1
[3.30.0]: https://github.com/netresearch/jira-skill/compare/v3.29.1...v3.30.0
[3.29.1]: https://github.com/netresearch/jira-skill/compare/v3.29.0...v3.29.1
[3.29.0]: https://github.com/netresearch/jira-skill/compare/v3.28.0...v3.29.0
[3.28.0]: https://github.com/netresearch/jira-skill/compare/v3.27.1...v3.28.0
[3.27.1]: https://github.com/netresearch/jira-skill/compare/v3.27.0...v3.27.1
[3.25.1]: https://github.com/netresearch/jira-skill/compare/v3.25.0...v3.25.1
[3.25.0]: https://github.com/netresearch/jira-skill/compare/v3.23.1...v3.25.0
[3.23.1]: https://github.com/netresearch/jira-skill/compare/v3.23.0...v3.23.1
[3.23.0]: https://github.com/netresearch/jira-skill/compare/v3.22.1...v3.23.0
[3.22.1]: https://github.com/netresearch/jira-skill/compare/v3.22.0...v3.22.1
[3.22.0]: https://github.com/netresearch/jira-skill/compare/v3.21.1...v3.22.0
[3.21.1]: https://github.com/netresearch/jira-skill/compare/v3.21.0...v3.21.1
[3.21.0]: https://github.com/netresearch/jira-skill/compare/v3.20.0...v3.21.0
[3.20.0]: https://github.com/netresearch/jira-skill/compare/v3.19.0...v3.20.0
[3.19.0]: https://github.com/netresearch/jira-skill/compare/v3.18.3...v3.19.0
[3.18.3]: https://github.com/netresearch/jira-skill/compare/v3.18.2...v3.18.3
[3.18.2]: https://github.com/netresearch/jira-skill/compare/v3.18.1...v3.18.2
[3.18.1]: https://github.com/netresearch/jira-skill/compare/v3.18.0...v3.18.1
[3.18.0]: https://github.com/netresearch/jira-skill/compare/v3.17.0...v3.18.0
[3.17.0]: https://github.com/netresearch/jira-skill/compare/v3.16.0...v3.17.0
[3.16.0]: https://github.com/netresearch/jira-skill/compare/v3.15.0...v3.16.0
[3.15.0]: https://github.com/netresearch/jira-skill/compare/v3.14.0...v3.15.0
[3.13.1]: https://github.com/netresearch/jira-skill/compare/v3.13.0...v3.13.1
[3.13.0]: https://github.com/netresearch/jira-skill/compare/v3.12.0...v3.13.0
[3.12.0]: https://github.com/netresearch/jira-skill/compare/v3.11.0...v3.12.0
[3.11.0]: https://github.com/netresearch/jira-skill/compare/v3.10.1...v3.11.0
[3.10.1]: https://github.com/netresearch/jira-skill/compare/v3.10.0...v3.10.1
[3.10.0]: https://github.com/netresearch/jira-skill/compare/v3.9.0...v3.10.0
[3.9.0]: https://github.com/netresearch/jira-skill/compare/v3.8.0...v3.9.0
[3.8.0]: https://github.com/netresearch/jira-skill/compare/v3.7.0...v3.8.0
[3.7.0]: https://github.com/netresearch/jira-skill/compare/v3.6.1...v3.7.0
[3.6.1]: https://github.com/netresearch/jira-skill/compare/v3.6.0...v3.6.1
[3.6.0]: https://github.com/netresearch/jira-skill/compare/v3.5.0...v3.6.0
[3.5.0]: https://github.com/netresearch/jira-skill/compare/v3.4.0...v3.5.0
[3.4.0]: https://github.com/netresearch/jira-skill/compare/v3.3.5...v3.4.0
[3.3.5]: https://github.com/netresearch/jira-skill/compare/v3.3.4...v3.3.5
[3.3.4]: https://github.com/netresearch/jira-skill/compare/v3.3.3...v3.3.4
[3.3.3]: https://github.com/netresearch/jira-skill/compare/v3.3.2...v3.3.3
[3.3.2]: https://github.com/netresearch/jira-skill/compare/v3.3.1...v3.3.2
[3.3.1]: https://github.com/netresearch/jira-skill/compare/v3.3.0...v3.3.1
[3.3.0]: https://github.com/netresearch/jira-skill/compare/v3.2.1...v3.3.0
[3.2.1]: https://github.com/netresearch/jira-skill/compare/v3.2.0...v3.2.1
[3.2.0]: https://github.com/netresearch/jira-skill/compare/v3.1.6...v3.2.0
[3.1.6]: https://github.com/netresearch/jira-skill/compare/v3.1.5...v3.1.6
[3.1.5]: https://github.com/netresearch/jira-skill/compare/v3.1.4...v3.1.5
[3.1.4]: https://github.com/netresearch/jira-skill/compare/v3.1.3...v3.1.4
[3.1.3]: https://github.com/netresearch/jira-skill/compare/v3.1.2...v3.1.3
[3.1.2]: https://github.com/netresearch/jira-skill/compare/v3.1.1...v3.1.2
[3.1.1]: https://github.com/netresearch/jira-skill/compare/v3.1.0...v3.1.1
[3.1.0]: https://github.com/netresearch/jira-skill/compare/v3.0.2...v3.1.0
[3.0.2]: https://github.com/netresearch/jira-skill/compare/v3.0.1...v3.0.2
[3.0.1]: https://github.com/netresearch/jira-skill/compare/v3.0.0...v3.0.1
[3.0.0]: https://github.com/netresearch/jira-skill/compare/2.0.1...v3.0.0
[2.0.1]: https://github.com/netresearch/jira-skill/compare/2.0.0...2.0.1
[2.0.0]: https://github.com/netresearch/jira-skill/compare/1.0.3...2.0.0
[1.0.3]: https://github.com/netresearch/jira-skill/compare/1.0.2...1.0.3
[1.0.2]: https://github.com/netresearch/jira-skill/compare/1.0.1...1.0.2
[1.0.1]: https://github.com/netresearch/jira-skill/compare/1.0.0...1.0.1
[1.0.0]: https://github.com/netresearch/jira-skill/releases/tag/1.0.0
