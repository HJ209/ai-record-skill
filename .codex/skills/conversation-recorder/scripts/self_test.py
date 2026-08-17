#!/usr/bin/env python3
"""Run isolated regression tests for the conversation recorder scripts."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parent


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def subprocess_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def record_command(project_root: Path, input_file: Path) -> list[str]:
    return [
        sys.executable,
        str(SCRIPTS / "record.py"),
        str(project_root),
        "--input-file",
        str(input_file),
        "--category",
        "辅助文档与注释产出",
        "--summary",
        "安装 skill，cookie=session-value",
        "--date",
        "2026-08-17",
        "--time",
        "14:30",
    ]


class ConversationRecorderTests(unittest.TestCase):
    def test_default_log_dir_is_project_local_runtime_directory(self):
        paths = load_module("recorder_paths", SCRIPTS / "paths.py")
        with tempfile.TemporaryDirectory() as temp_dir:
            project_root = Path(temp_dir)
            self.assertEqual(
                paths.resolve_log_dir(project_root),
                project_root.resolve() / ".local" / "conversation-logs",
            )

    def test_record_redacts_secrets_and_increments_number(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project_root = Path(temp_dir)
            input_file = project_root / "input.txt"
            input_file.write_text(
                "password=topsecret\n"
                "JEESITE_JDBC_PASSWORD: anothersecret\n"
                "token=abc123\n"
                'api_key="two word secret"\n'
                "Authorization: Bearer auth-secret\n"
                "-----BEGIN PRIVATE KEY-----\n"
                "private-key-material\n"
                "-----END PRIVATE KEY-----",
                encoding="utf-8",
            )
            command = record_command(project_root, input_file)

            subprocess.run(command, capture_output=True, text=True, check=True, env=subprocess_env())
            second = subprocess.run(
                command, capture_output=True, text=True, check=True, env=subprocess_env()
            )
            payload = json.loads(second.stdout)
            log_file = project_root / ".local" / "conversation-logs" / "2026-08-17.md"
            content = log_file.read_text(encoding="utf-8")

            self.assertEqual(payload["number"], 2)
            self.assertIn("对话 #1", content)
            self.assertIn("对话 #2", content)
            for secret in (
                "topsecret",
                "anothersecret",
                "abc123",
                "session-value",
                "word secret",
                "auth-secret",
                "private-key-material",
            ):
                self.assertNotIn(secret, content)
            self.assertGreaterEqual(content.count("[REDACTED]"), 5)

    def test_report_reads_project_local_runtime_directory_by_default(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project_root = Path(temp_dir)
            log_dir = project_root / ".local" / "conversation-logs"
            log_dir.mkdir(parents=True)
            (log_dir / "2026-08-17.md").write_text(
                "# 对话记录 - 2026-08-17\n\n"
                "---\n\n"
                "## [14:30] 对话 #1\n\n"
                "### 场景分类\n`辅助文档与注释产出`\n\n"
                "### 用户输入\n> 采用\n\n"
                "### AI 反馈摘要\n- 决策：采用项目私有日志\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "report.py"),
                    str(project_root),
                    "--type",
                    "daily",
                    "--date",
                    "2026-08-17",
                ],
                capture_output=True,
                text=True,
                check=True,
                env=subprocess_env(),
            )
            self.assertEqual(json.loads(result.stdout)["total_conversations"], 1)

    def test_concurrent_recording_keeps_unique_sequence_numbers(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project_root = Path(temp_dir)
            input_file = project_root / "input.txt"
            input_file.write_text("并发记录", encoding="utf-8")
            command = record_command(project_root, input_file)

            def run_once(_):
                result = subprocess.run(
                    command, capture_output=True, text=True, check=True, env=subprocess_env()
                )
                return json.loads(result.stdout)["number"]

            with ThreadPoolExecutor(max_workers=8) as pool:
                numbers = sorted(pool.map(run_once, range(8)))
            self.assertEqual(numbers, list(range(1, 9)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
