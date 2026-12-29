---
name: pr-description
description: Write or refresh a Visceral pull request body for a draft, a new commit, or completed CI and Astra review. Use when asked to draft a PR description or when publishing a Visceral PR.
---

# Visceral PR descriptions

Read the request, the full diff from the merge base to the proposed head, and any existing PR body. Follow the headings and order in the [GitHub template](../../../.github/pull_request_template.md). Remove the hints and write for a maintainer who has not read the chat.

For a writing-only request, return Markdown. When publishing is authorized, read the live body and head before each update. Preserve author edits, issue links and required disclosures. After a push, immediately replace stale test and review results with pending entries. Refresh the evidence as results arrive and verify the saved body and head. Follow the [review and publication workflow](../pr-multi-model-review/SKILL.md) for status changes and review decisions.

## Context

Lead with the problem and its consequence. Give a concrete failing input, prior behavior or constraint. Cite a relevant issue or precise ISO clause when available. For example, a generic whitespace check can mishandle PDF's NUL and vertical tab.

## How this PR solves it

Describe the observable change and the implementation choice that makes it work. Connect each significant choice to the problem. State important limits or tradeoffs. For instance, classifying `%` as a delimiter still leaves comment handling to the tokenizer. Avoid a file-by-file inventory.

## Testing evidence

For parser or model changes, include the applicable [feature evidence](../../../docs/feature-development.md#evidence-to-copy-into-a-feature-pr). If only the model changed, follow the [model-only instructions](../../../docs/feature-development.md#model-only-changes). For other changes, include a meaningful failure case when one was exercised.

Pair each claim with a command or linked check, its observed outcome and what it covers. Include the targeted `make preflight` results for the pushed revision. Separate local results from [GitHub Actions](https://github.com/sbaluja10/visceral/actions) and link the actual run for the current commit. Label skipped, failed or pending checks honestly. Distinguish model proofs from implementation checks and feature timings from whole-parser performance.

## AI review evidence

Use the validator's output for the same PR and commit. Name the commit and round. Report Astra's verdict, readiness out of 10, evidence confidence, blocking finding count and any material unverified risks. State when the review is pending or unavailable. Green CI alone cannot establish approval. Summarize material findings, fixes and outstanding disagreements in your own words. Link the posted report when available. Omit local paths, private thread links, credentials and internal task identifiers.
