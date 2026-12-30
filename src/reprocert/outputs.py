"""Resolve declared outputs without reading an earlier invocation's files."""
from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Any

from .claim import OUTPUT_ARGUMENT

OUTPUT_PREFIX = "reprocert-run-"


def output_names(spec: dict[str, Any]) -> set[str]:
    return {item["output"] for item in spec.get("evidence", []) if isinstance(item, dict)}


def bind_command(command: list[str], directory: str) -> list[str]:
    # Only a complete, explicitly declared argv element is substituted. No shell.
    return [
        directory + "/" + arg[len(OUTPUT_ARGUMENT):]
        if arg.startswith(OUTPUT_ARGUMENT) else arg
        for arg in command
    ]


def bind_source(source: dict[str, Any], paths: dict[str, str]) -> dict[str, Any]:
    path = source.get("path")
    if isinstance(path, str) and path in paths:
        return {**source, "path": paths[path]}
    return source


def output_file(
    root: Path, relative: str, original_directory: os.stat_result | None = None
) -> Path:
    """Reject links, non-files and a replaced run directory before reading."""
    path = root
    parts = relative.split("/")
    for index, part in enumerate(parts):
        path = path / part
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError("output path contains a link")
        if index == 0 and original_directory is not None:
            if not os.path.samestat(info, original_directory):
                raise ValueError("output directory was replaced")
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("output must be a regular file without hard links")
    return path
