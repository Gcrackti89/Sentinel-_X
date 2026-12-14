"""High-confidence secret pattern scan for tracked files and Git history.

Prints rule names and file locations only -- never matched values.
Exit code 1 when a high-confidence hit is found.
"""

import re
import subprocess
import sys
from pathlib import Path

RULES: list[tuple[str, re.Pattern[str]]] = [
    ("private_key_block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    (
        "github_token",
        re.compile(r"\b(ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b"),
    ),
    ("openai_style_key", re.compile(r"\bsk-[A-Za-z0-9_-]{32,}\b")),
    ("aws_access_key_id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    (
        "credential_assignment",
        re.compile(
            r"(?i)\b(api[_-]?key|access[_-]?token|client[_-]?secret|password)\s*[:=]\s*['\"][^'\"]{12,}['\"]"
        ),
    ),
]

PLACEHOLDER_MARKERS = (
    "example",
    "placeholder",
    "changeme",
    "your-",
    "your_",
    "xxxx",
    "test-",
    "test_",
    "dummy",
    "redacted",
)


def _is_placeholder(line: str) -> bool:
    lowered = line.lower()
    return any(marker in lowered for marker in PLACEHOLDER_MARKERS)


def scan_working_tree(root: Path) -> list[str]:
    findings: list[str] = []
    listed = subprocess.run(
        ["git", "ls-files"], cwd=root, capture_output=True, text=True, check=False
    )
    files = [line for line in listed.stdout.splitlines() if line.strip()]
    for rel in files:
        path = root / rel
        if not path.is_file() or path.suffix.lower() in {
            ".lock",
            ".png",
            ".ico",
            ".svg",
        }:
            continue
        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        for number, line in enumerate(lines, start=1):
            for rule, pattern in RULES:
                if pattern.search(line) and not _is_placeholder(line):
                    findings.append(f"{rule}: {rel}:{number}")
    return findings


def scan_history(root: Path) -> list[str]:
    findings: list[str] = []
    commits = (
        subprocess.run(
            ["git", "rev-list", "--all"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        .stdout.splitlines()
    )
    patterns = [pattern.pattern for _, pattern in RULES]
    for commit in commits:
        for pattern in patterns:
            result = subprocess.run(
                ["git", "grep", "-I", "-l", "-E", pattern, commit],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
            for hit in result.stdout.splitlines():
                if hit.strip():
                    findings.append(f"history: {commit[:12]}: {hit.strip()}")
    return sorted(set(findings))


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    findings = scan_working_tree(root)
    if "--history" in sys.argv:
        findings.extend(scan_history(root))
    # Deduplicate while preserving order.
    findings = list(dict.fromkeys(findings))
    if findings:
        print("Secret pattern findings (values intentionally not shown):")
        for finding in findings:
            print(f"  {finding}")
        return 1
    print("Secret pattern scan: no high-confidence findings.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
