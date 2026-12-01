"""Codebase scanner and dry-run/in-place migrator for deprecated Gemini model strings."""

from dataclasses import dataclass, field
import difflib
from pathlib import Path
import re
from typing import Dict, Iterable, List, Optional, Tuple

TARGET_MODEL = "gemini-3.5-flash-lite"

MODEL_MIGRATION_MAP: Dict[str, str] = {
    "gemini-2.5-flash": TARGET_MODEL,
    "gemini-2.5-flash-preview": TARGET_MODEL,
    "gemini-2.5-flash-latest": TARGET_MODEL,
    "gemini-2.0-flash": TARGET_MODEL,
    "gemini-2.0-flash-lite": TARGET_MODEL,
}

DEFAULT_EXTENSIONS = {
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".env",
    ".md",
}

IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".next",
    "dist",
    "build",
}

# Match longer model ids first so suffixes like -preview/-latest aren't split.
_SORTED_MODELS = sorted(MODEL_MIGRATION_MAP.keys(), key=len, reverse=True)
_MODEL_PATTERN = re.compile(
    r"(?P<prefix>models/)?(?P<model>" + "|".join(re.escape(m) for m in _SORTED_MODELS) + r")(?![\w.-])"
)


@dataclass(frozen=True)
class Finding:
    """Single deprecated Gemini model reference detected in a file."""

    file_path: str
    line: int
    column: int
    matched_text: str
    replacement_text: str
    line_preview: str


@dataclass
class MigrationOutcome:
    """Summary of scan and migration operations across a target path."""

    files_scanned: int
    files_with_findings: int
    total_findings: int
    applied: bool
    findings: List[Finding] = field(default_factory=list)
    diffs: Dict[str, str] = field(default_factory=dict)


def _iter_candidate_files(root: Path, extensions: Optional[Iterable[str]] = None) -> List[Path]:
    allowed_ext = {e.lower() for e in (extensions or DEFAULT_EXTENSIONS)}
    if root.is_file():
        return [root]

    results: List[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in IGNORED_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in allowed_ext or path.name.startswith(".env"):
            results.append(path)
    return results


def _replace_match(match: re.Match) -> str:
    prefix = match.group("prefix") or ""
    old_model = match.group("model")
    return f"{prefix}{MODEL_MIGRATION_MAP[old_model]}"


def scan_text(text: str, file_path: str = "<memory>") -> Tuple[List[Finding], str]:
    """Scan text for deprecated Gemini model strings and return findings plus rewritten text."""
    findings: List[Finding] = []
    new_lines: List[str] = []

    for line_no, line_text in enumerate(text.splitlines(keepends=True), start=1):
        for match in _MODEL_PATTERN.finditer(line_text):
            matched_full = match.group(0)
            replacement_full = _replace_match(match)
            findings.append(
                Finding(
                    file_path=file_path,
                    line=line_no,
                    column=match.start() + 1,
                    matched_text=matched_full,
                    replacement_text=replacement_full,
                    line_preview=line_text.rstrip("\r\n").strip(),
                )
            )
        new_lines.append(_MODEL_PATTERN.sub(_replace_match, line_text))

    return findings, "".join(new_lines)


def scan_path(root: Path, extensions: Optional[Iterable[str]] = None) -> MigrationOutcome:
    """Scan a file or directory without modifying files."""
    return migrate_path(root=root, apply=False, extensions=extensions)


def migrate_path(
    root: Path,
    apply: bool = False,
    extensions: Optional[Iterable[str]] = None,
) -> MigrationOutcome:
    """Scan and optionally migrate deprecated Gemini model references with unified diffs."""
    target = Path(root)
    files = _iter_candidate_files(target, extensions=extensions)
    all_findings: List[Finding] = []
    diffs: Dict[str, str] = {}
    files_with_findings = 0

    for file_path in files:
        try:
            original = file_path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue

        file_findings, updated = scan_text(original, file_path=str(file_path))
        if not file_findings:
            continue

        files_with_findings += 1
        all_findings.extend(file_findings)
        diff_lines = difflib.unified_diff(
            original.splitlines(keepends=True),
            updated.splitlines(keepends=True),
            fromfile=f"a/{file_path.as_posix()}",
            tofile=f"b/{file_path.as_posix()}",
        )
        diffs[str(file_path)] = "".join(diff_lines)

        if apply and updated != original:
            file_path.write_text(updated, encoding="utf-8")

    return MigrationOutcome(
        files_scanned=len(files),
        files_with_findings=files_with_findings,
        total_findings=len(all_findings),
        applied=apply,
        findings=all_findings,
        diffs=diffs,
    )
