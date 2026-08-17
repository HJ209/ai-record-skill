#!/usr/bin/env python3
"""Safely append one redacted conversation record to a project-local log."""

import argparse
import json
import os
import re
import sys
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from paths import resolve_log_dir


CATEGORIES = (
    "快速代码生成与复用",
    "代码纠错与实时调试排障",
    "代码优化与规范整改",
    "学习赋能与技术落地",
    "辅助文档与注释产出",
)

STATUS_SUFFIX = {
    "normal": "",
    "terminated": " ⚠️ 用户终止",
    "interrupted": " ⚠️ 异常中断",
}

REDACTION_RULES = (
    (
        re.compile(
            r"-----BEGIN (?P<kind>(?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY)-----.*?-----END (?P=kind)-----",
            re.DOTALL,
        ),
        "[REDACTED PRIVATE KEY]",
    ),
    (
        re.compile(r"(?i)(\bauthorization\b\s*[:=]\s*)(?:Bearer\s+)?[^\r\n]+"),
        r"\1[REDACTED]",
    ),
    (
        re.compile(r"(?i)(\b(?:cookie|set-cookie)\b\s*[:=]\s*)[^\r\n]+"),
        r"\1[REDACTED]",
    ),
    (re.compile(r"(?i)(\bBearer\s+)([A-Za-z0-9._~+/=-]+)"), r"\1[REDACTED]"),
    (
        re.compile(
            r'''(\b(?:password|passwd|pwd|token|secret|api[_-]?key|JEESITE_JDBC_PASSWORD)\b\s*[:=]\s*)("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^\s,;]+)''',
            re.IGNORECASE,
        ),
        r"\1[REDACTED]",
    ),
    (
        re.compile(r"(?i)([?;&](?:password|pwd|token|secret|api[_-]?key)=)([^&;\s]+)"),
        r"\1[REDACTED]",
    ),
)


def redact(text: str) -> str:
    """Remove common credential values while retaining enough context for reports."""
    redacted = text
    for pattern, replacement in REDACTION_RULES:
        redacted = pattern.sub(replacement, redacted)
    return redacted


def quote_markdown(text: str) -> str:
    lines = text.splitlines() or [""]
    return "\n".join(">" if line == "" else f"> {line}" for line in lines)


@contextmanager
def exclusive_lock(log_file: Path, timeout_seconds: float = 5.0):
    """Use an atomic lock directory so numbering remains unique across processes."""
    lock_dir = Path(f"{log_file}.lock")
    deadline = time.monotonic() + timeout_seconds
    while True:
        try:
            lock_dir.mkdir()
            break
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Timed out waiting for log lock: {lock_dir}")
            time.sleep(0.05)
    try:
        yield
    finally:
        try:
            lock_dir.rmdir()
        except FileNotFoundError:
            pass


def next_number(content: str) -> int:
    numbers = [int(value) for value in re.findall(r"^## \[\d{2}:\d{2}\] 对话 #(\d+)", content, re.MULTILINE)]
    return max(numbers, default=0) + 1


def append_record(
    project_root: str | Path,
    user_input: str,
    summaries: list[str],
    category: str,
    status: str = "normal",
    date_str: str | None = None,
    time_str: str | None = None,
    log_dir: str | Path | None = None,
    should_redact: bool = True,
) -> dict:
    now = datetime.now()
    date_value = date_str or now.strftime("%Y-%m-%d")
    time_value = time_str or now.strftime("%H:%M")
    datetime.strptime(date_value, "%Y-%m-%d")
    datetime.strptime(time_value, "%H:%M")

    target_dir = resolve_log_dir(project_root, log_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    log_file = target_dir / f"{date_value}.md"

    safe_input = redact(user_input) if should_redact else user_input
    safe_summaries = [redact(item) if should_redact else item for item in summaries]
    if not safe_summaries:
        safe_summaries = ["状态：本轮未提供反馈摘要"]

    with exclusive_lock(log_file):
        existing = log_file.read_text(encoding="utf-8") if log_file.exists() else ""
        number = next_number(existing)
        header = f"# 对话记录 - {date_value}\n" if not existing else ""

        summary_lines = "\n".join(f"- {item}" for item in safe_summaries)
        block = (
            f"\n---\n\n"
            f"## [{time_value}] 对话 #{number}{STATUS_SUFFIX[status]}\n\n"
            f"### 场景分类\n`{category}`\n\n"
            f"### 用户输入\n{quote_markdown(safe_input)}\n\n"
            f"### AI 反馈摘要\n{summary_lines}\n"
        )
        with log_file.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(header)
            stream.write(block)
            stream.flush()
            os.fsync(stream.fileno())

    return {"path": str(log_file), "number": number, "redacted": should_redact}


def main() -> int:
    parser = argparse.ArgumentParser(description="追加一条已脱敏的对话记录")
    parser.add_argument("project_root", help="项目根目录")
    parser.add_argument("--input-file", required=True, help="包含用户原始输入的 UTF-8 文件")
    parser.add_argument("--summary", action="append", default=[], help="AI 反馈摘要，可重复")
    parser.add_argument("--category", choices=CATEGORIES, required=True)
    parser.add_argument("--status", choices=STATUS_SUFFIX, default="normal")
    parser.add_argument("--date", dest="date_str", help="覆盖日期 YYYY-MM-DD")
    parser.add_argument("--time", dest="time_str", help="覆盖时间 HH:MM")
    parser.add_argument("--log-dir", help="覆盖日志目录；相对路径基于项目根目录")
    parser.add_argument("--no-redact", action="store_true", help="显式关闭脱敏（不推荐）")
    args = parser.parse_args()

    try:
        user_input = Path(args.input_file).read_text(encoding="utf-8")
        result = append_record(
            args.project_root,
            user_input,
            args.summary,
            args.category,
            args.status,
            args.date_str,
            args.time_str,
            args.log_dir,
            not args.no_redact,
        )
    except (OSError, TimeoutError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
