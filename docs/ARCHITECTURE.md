<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<!-- SPDX-FileCopyrightText: Netresearch DTT GmbH -->

# Architecture

## System Overview

The jira-skill plugin provides two Claude Code skills for Jira integration: `jira-communication` (API operations via Python CLI scripts) and `jira-syntax` (wiki markup syntax, templates, validation).

## Components

### jira-communication Skill (`skills/jira-communication/`)

Python CLI scripts organized into three tiers:

- **Core** (`scripts/core/`): Fundamental operations -- issue get/update, JQL search, worklog, attachments, setup, and validation.
- **Workflow** (`scripts/workflow/`): Higher-level operations -- issue creation, transitions, comments, sprints, boards.
- **Utility** (`scripts/utility/`): Support tools -- field search, user info, issue linking.

All scripts use `uv` for dependency management and share a common base for authentication, output formatting, and error handling.

### jira-syntax Skill (`skills/jira-syntax/`)

Reference material and templates for Jira wiki markup syntax. Loaded on-demand by Claude Code when wiki markup formatting is needed.

### Plugin Metadata (`.claude-plugin/plugin.json`)

Declares the plugin's skills, version, and entry points for Claude Code discovery.

## Data Flow

```
User prompt (e.g., "search Jira for open bugs")
  -> Claude Code activates jira-communication skill
  -> Skill instructs agent to run appropriate Python script
  -> Script reads credentials from a profile in ~/.jira/profiles.json, or from
     --env-file / ~/.env.jira / JIRA_* environment variables (lib/config.py)
  -> Script calls Jira REST API
  -> Structured output returned to agent
```

## Key Design Decisions

- **Zero MCP overhead**: Scripts invoked via Bash, no tool descriptions loaded into context.
- **uv for dependency management**: Fast, reproducible Python environments without Docker.
- **Dual deployment support**: Works with both Jira Server/DC and Jira Cloud via environment-based configuration.

## Output format decision records

These proposals concern the Jira commands evaluated on 2026-12-02 at [revision cc2155a](https://github.com/netresearch/jira-skill/tree/cc2155a79b94d864cd75544eca2f82c39d6dca60). Each comparison below gives the existing format first. The model tests used Claude Haiku 5.5 with caching disabled, frozen anonymized or synthetic cases, an expected answer fixed before the run, and paired runs in both orders. Task totals include fresh input, output and follow-up rounds across all attempts. Tool output counts use `o200k_base` and measure a different quantity. Repeated runs on these small samples do not establish monthly savings.

### ADR 1. Preserve existing search and export formats

**Status:** Proposed.

**Decision.** Keep the table and JSON export for JQL searches. Defer the proposed compact page containing issue keys, complete field values and pagination metadata. Consumers can continue to export successive pages for local processing.

**Evidence.** In eight native tasks per format, the compact page reduced captured tool output from 5,019 to 3,213 tokens and total model use from 78,186 to 72,025. Both returned eight exact answers. The candidate made additional helper calls in three runs. On cases derived from archived searches, total use rose 5.1%.

Direct multipage reading favored the prototype when the answer required every list element and the page bounds. Against the table (which shortens lists) it raised exact answers from 3/4 to 4/4. Against raw JSON (which omits page metadata) it raised them from 0/4 to 4/4 and lowered task totals from 51,829 to 27,177. The observed seven-page job already exported JSON for local matching. Replaying that approach on two frozen page pairs produced identical tool output (412 tokens per arm), four exact answers per arm and totals of 23,315 and 23,330.

**Revisit when** a recurring direct-read job needs complete lists and pagination together. Repeat the test against both the existing display and the local export on unseen pages. Check ordered rows, complete list fields and page bounds, and compare total tokens per exact answer.

### ADR 2. Keep full comment bodies available on the first read

**Status:** Proposed.

**Decision.** Keep the existing comment-list response for issue discussion. Defer replacing bodies with an ID, timestamp and short preview followed by a detail lookup.

**Evidence.** The native task required the latest visible comment verbatim. Eight of eight answers were exact in each arm. The preview cut captured tool output from 7,537 to 2,756 tokens. Model tool calls rose from nine to 16, and task totals rose from 63,119 to 76,175 (+20.7%). Archive-shaped cases cost 4.0% more and small controls 44.2% more with previews. A short preview can identify a comment while leaving its correction or decision in the omitted text.

**Revisit when** observed long discussions can usually be resolved from metadata or a preview. Test that workload alongside cases with a late correction and partial pages. Count every detail read and require the exact requested body and correct page interpretation at a lower cost per correct answer.

### ADR 3. Keep full worklog entries for totals and detail questions

**Status:** Proposed.

**Decision.** Keep the existing worklog listing. Defer returning only a seconds total and per-entry IDs, issue keys and seconds with separately fetched descriptions.

**Evidence.** The native tasks required exact durations and the requested detail. Captured tool output fell from 20,478 to 2,668 tokens. Model tool calls rose from eight to 17, including one additional helper call in the compact arm. Both arms answered 8/8 correctly. Total model use rose from 76,438 to 81,001 (+6.0%). The archive-shaped cases benefited (−13.3%), while the smaller controls cost 43.6% more. The study found no original task that supplied the detail ID in advance, an assumption that made targeted retrieval easier in the experiment.

**Revisit when** actual requests establish a repeatable totals-only workload or reliably identify the entry needing detail. Compare it with the existing listing on small and large cases, including the cost of discovering an ID. Check exact seconds, per-issue totals where requested, and verbatim details.

### ADR 4. Retain the existing syntax validation output

**Status:** Proposed.

**Decision.** Keep the validator's diagnostics and exit status available alongside the exact Jira markup. The tested alternative gave the model the same material.

**Evidence.** A replay of two historical cases in both orders yielded 764 tool tokens in each arm. Both produced 4/4 exact answers and cost 6,360 and 6,333 model tokens respectively. Passing and failing controls also had identical tool output (450 tokens per arm). The small difference in model totals cannot be attributed to an output change.

**Revisit when** a concrete alternative removes repeated content from a real validator result. Test valid and invalid markup against the existing result and compare exact draft, diagnostics, actual exit code and total tokens per successful task.

### ADR 5. Keep QA text self-contained

**Status:** Proposed.

**Decision.** Keep repeated lines in ordinary and peer QA text. The candidate replaced identical lines of at least 72 characters with references to their first occurrence. Consumers reading a slice would then need access to the referenced line.

**Evidence.** Across ten current snapshots, ordinary output fell from 29,053 to 28,936 tokens and peer output from 47,103 to 46,759. Ten observed QA commands redirected text to files. Replaying seven whole-file reads and two filtered reads on the later snapshots reduced 33,789 tool tokens to 33,732. Both filters returned identical text.

On synthetic evidence extraction, totals per exact answer rose from 2,637 (7/8 exact) to 3,209 (6/8). In a separate native test the model ran the unchanged peer wrapper against frozen text and read its output file. Each attempt used two tool calls, for a total of eight across four attempts per format. Tool output fell from 884 to 828 tokens, while total model use rose from 32,384 to 32,534. Two of four answers met the strict schema with the original text. None of four met it with line references. Separate diagnostics found a correct reason combined with the verdict in the reason field. The original failing answers were unavailable for retrospective classification.

**Revisit when** observed file selections contain substantial repeated text. Compare the same offsets and filters, including reads that omit the first occurrence. Require cheaper exact answers covering the verdict, signal names, reason, handover, links and independent verification state.

### ADR 6. Preserve the peer QA JSON field contract

**Status:** Proposed.

**Decision.** Keep full JSON values at their documented locations. The proposed encoding replaces duplicate descriptions, comments and issue links with paths to values already present in the bundle. Existing readers would need a decoder to access the replaced fields.

**Evidence.** Across ten peer snapshots, output shrank from 507,914 to 412,024 tokens (18.9%). All ten original documents were recovered exactly. The prototype substituted structurally equal values and retained partial or differently ordered lists, missing fields and empty values. None of the eight distinct historical shell tool calls containing the ten QA commands requested JSON. The observed saving therefore measures serialized output alone.

**Revisit when** a recurring consumer actually reads duplicate JSON fields. Exercise its existing field lookups on complete, partial, reordered and empty values, check full round-trip equality and include decoding, follow-up reads and answer quality in the task comparison.
