---
name: conversation-recorder
description: Use when Codex is working in the JeeSite jeeSet project, or when the user asks to record AI collaboration, generate a daily/weekly/monthly report, review conversation history, or search/update an experience handbook.
---

# Conversation Recorder

## Overview

Keep project-scoped AI collaboration records without polluting Git or exposing local credentials. Store runtime data under `.local/conversation-logs/`, redact secrets by default, and use deterministic scripts for recording and statistics.

## Safety contract

- Never put conversation logs, reports, or the handbook in tracked source directories.
- Never read or record the value of `scripts/dev-env.ps1`, `JEESITE_JDBC_PASSWORD`, database passwords, tokens, cookies, authorization headers, private keys, or connection secrets.
- Redact sensitive values before writing. Do not use `--no-redact` unless the user explicitly requests unredacted local logs and accepts the risk.
- Record only the user's current request and a 2–5 item outcome summary. Do not copy full source files, terminal logs, test output, stack traces, or generated artifacts into the log.
- Skip recording when the user says not to record, the task contains highly sensitive personal data, or project writes are not authorized. Report only write failures that prevent the requested record.
- Treat `.local/conversation-logs/` as private runtime data even though Git ignores `.local/` in this project.

## Resolve paths

Set:

- `PROJECT_ROOT`: repository root containing the top-level `pom.xml`.
- `SKILL_DIR`: this skill directory.
- `LOG_DIR`: `${PROJECT_ROOT}/.local/conversation-logs` unless `CONVERSATION_RECORDER_LOG_DIR` or `--log-dir` explicitly overrides it.

The scripts resolve relative overrides against `PROJECT_ROOT` and work on Windows paths.

## Record one completed turn

After completing an in-scope task, call `scripts/record.py` exactly once:

```text
python {SKILL_DIR}/scripts/record.py {PROJECT_ROOT} \
  --input-file {UTF8_TEMP_INPUT_FILE} \
  --category "{CATEGORY}" \
  --summary "{OUTCOME_1}" \
  --summary "{OUTCOME_2}"
```

Create the temporary input file under `.local/`, never under a tracked source directory, and remove it after a successful append. The script creates the daily file, serializes concurrent writers, increments the conversation number, and redacts common secret formats.

Use `--status terminated` or `--status interrupted` only when the prior turn was observably incomplete. Do not invent an interruption state from missing context.

## Classify the task

Choose one category by the user's primary intent:

| Category | Typical JeeSite work |
|---|---|
| `快速代码生成与复用` | Add a module, controller, service, mapper, Vue view, or script |
| `代码纠错与实时调试排障` | Diagnose Spring Boot, Maven, SQL Server, Vue, Vite, or pnpm failures |
| `代码优化与规范整改` | Refactor, harden security, improve transactions, permissions, performance, or maintainability |
| `学习赋能与技术落地` | Explain architecture, research, evaluate options, or answer technical questions |
| `辅助文档与注释产出` | Edit docs, comments, configuration guidance, reports, skills, or plans |

In each summary, name the affected layer when useful: backend `modules`/`web-api`, classic frontend `web`, independent Vue checkout `frontend`, database/SQL Server, or local workflow `scripts`/`.local`.

## JeeSite project boundaries

- Keep backend business code inside existing `modules` boundaries; use `web-api` as the separated API application.
- Treat `frontend/` as the independent JeeSite Vue repository. Do not confuse it with the bundled `web-vue` module.
- Treat `scripts/` as repeatable local-development tooling and `.local/` as ignored runtime state.
- Summarize database work without logging JDBC credentials, database rows, or private connection strings.
- Preserve existing user changes and report validation separately for Maven/Spring Boot, Vue/pnpm, SQL Server, and local PowerShell scripts.

## Generate reports

Use the parser first; do not calculate counts from memory:

```text
python {SKILL_DIR}/scripts/report.py {PROJECT_ROOT} --type daily
python {SKILL_DIR}/scripts/report.py {PROJECT_ROOT} --type weekly
python {SKILL_DIR}/scripts/report.py {PROJECT_ROOT} --type monthly
python {SKILL_DIR}/scripts/stats.py {PROJECT_ROOT} --from YYYY-MM-DD --to YYYY-MM-DD
```

Write generated reports below `LOG_DIR/reports/`. A report must lead with outcomes and include:

1. Scope and conversation count.
2. Work by JeeSite layer.
3. Verified outputs and commands actually run.
4. Open risks or unverified items.
5. Reusable experience cards only when evidence supports them.

Do not create an empty report when the parser returns no conversations.

## Maintain experience

Keep `experience-handbook.md` under `LOG_DIR`. Search and inspect it with:

```text
python {SKILL_DIR}/scripts/experience.py {PROJECT_ROOT} search --keyword "关键词"
python {SKILL_DIR}/scripts/experience.py {PROJECT_ROOT} stats
python {SKILL_DIR}/scripts/experience.py {PROJECT_ROOT} dedup
```

Add an experience only when it is reusable and evidence-backed. Merge duplicates, mark later corrections, and avoid converting routine confirmations into experience cards. Recommend at most one highly relevant entry in a normal answer.

## Common mistakes

| Mistake | Correction |
|---|---|
| Writing to `conversation-logs/` at repository root | Use `.local/conversation-logs/` |
| Copying raw command output into a log | Record the verified conclusion and command name only |
| Logging `scripts/dev-env.ps1` or environment values | Record only that local environment configuration was used |
| Treating `frontend/` as part of the Maven reactor | Validate it separately with its pinned pnpm workflow |
| Claiming success from a file edit | Record the actual build, test, smoke check, or the fact it remains unverified |

## Validate the installation

Run the bundled isolated regression checks after changing the skill or its scripts:

```text
python {SKILL_DIR}/scripts/self_test.py
```
