---
name: pr-description
description: Write or refresh a Visceral pull request body for a draft, a new commit, or completed CI and AI reviews. Use when asked to draft a PR description or when publishing a Visceral PR.
---

# Visceral PR descriptions

Start from the [GitHub template](../../../.github/pull_request_template.md). Read the request, the full diff from the merge base to the proposed head, and any existing PR body. Preserve relevant author edits, issue links and required disclosures. Use the four headings in order, remove the template hints and write for a maintainer who has not read the chat.

For a writing-only request, return Markdown. When publishing is authorized, put all four sections in the PR body. After a push, clear stale test and review claims immediately. Read the live body and head again before updating, preserve unrelated edits and refresh the evidence as results arrive. Check the saved body and head afterward. A head change invalidates the evidence and requires a fresh review.

## Context

Lead with the problem and its consequence. Give a concrete failing input, prior behavior or constraint. Cite a relevant issue or precise ISO clause when available. For example, a generic whitespace check can mishandle PDF's NUL and vertical tab.

## How this PR solves it

Describe the observable change and the implementation choice that makes it work. Connect each significant choice to the problem. State important limits or tradeoffs. For instance, classifying `%` as a delimiter still leaves comment handling to the tokenizer. Avoid a file-by-file inventory.

## Testing evidence

Pair each claim with a command or linked check, its observed outcome and what it covers. Include a meaningful failure case when one was exercised. Separate local results from [GitHub Actions](https://github.com/sbaluja10/visceral/actions) and link the actual run for the current commit. Label skipped, failed or pending checks honestly. Distinguish model proofs from implementation checks and feature timings from whole-parser performance.

## AI review evidence

Use the [review workflow](../pr-multi-model-review/SKILL.md) for review and readiness decisions. Start with both reviewers pending. For each completed review on the current head, include the reviewer, verdict, confidence out of 10, and blocking finding count. Name the commit and round. Summarize material findings and fixes, including outstanding disagreements. Link the posted report when available.

Use the validator's output for the same PR and commit. Keep missing or unavailable reviews explicit. Never infer approval from green CI or count a previous commit's reviews. Summarize reviewer text in your own words. Omit local paths, private thread links, credentials and internal task identifiers.
