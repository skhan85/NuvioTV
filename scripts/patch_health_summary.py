#!/usr/bin/env python3
"""Generate a Markdown patch-health summary table for GitHub Actions job summaries."""

from __future__ import annotations

import os
import pathlib
import sys


def parse_notes(notes_path: str | None) -> dict[str, str]:
    status_by_patch: dict[str, str] = {}
    if not notes_path or not os.path.exists(notes_path):
        return status_by_patch
    with open(notes_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            patch_name = line.split(":", 1)[0].strip()
            if patch_name:
                status_by_patch[patch_name] = "3-way"
    return status_by_patch


def build_summary(patches_dir: str = "bob-patches", notes_path: str | None = None, rc: int = 0) -> str:
    pdir = pathlib.Path(patches_dir)
    base_file = pdir / "BASE"
    base_sha = base_file.read_text(encoding="utf-8").strip()[:7] if base_file.exists() else "unknown"
    notes = parse_notes(notes_path)

    lines = [
        f"### Patch Health Summary (BASE `{base_sha}`)",
        "",
        "| Patch | Status | Hunks |",
        "|---|---|---|",
    ]
    for patch in sorted(pdir.glob("*.patch")):
        content = patch.read_text(encoding="utf-8", errors="replace")
        hunks = sum(1 for ln in content.splitlines() if ln.startswith("@@ "))
        status = notes.get(patch.name, "manual" if rc == 2 else "clean")
        lines.append(f"| `{patch.name}` | `{status}` | {hunks} |")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    notes_path = os.environ.get("REBASE_NOTES_FILE")
    rc = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    summary = build_summary("bob-patches", notes_path, rc)
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as f:
            f.write(summary + "\n")
    else:
        print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
