# Working in Visceral

Visceral targets [ISO 32000-1:2008 (PDF 1.7)](specification.md). Keep the parser in Blood. Use Python for reference checks, orchestration and measurement. For Blood changes, use `blood guide` and `blood guide std` with the compiler pinned in [package.blood](../package.blood).

## Context management

- Read only the file sections relevant to the task.
- Delegate independent investigations that require reading large amounts of code or logs to subagents. Ask for concise findings with file and line references.
- Redirect verbose command output to a log. Preserve the command’s exit status and bring only a summary and relevant failure details into the conversation.
