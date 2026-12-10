"""Package the chat target's two plugins as the zips their hosts take (`make chat-zips`).

claude.ai takes a Claude plugin as a zip upload, with `.claude-plugin/plugin.json` at the zip's root, and a
ChatGPT workspace admin publishes an Agent Plugins 1.0 package as a ZIP with `plugin.json` at its root. This
script writes both into `dist/`, which git ignores:

- With no variant, from the committed packages, `pipelex-build/` and `pipelex-build-agent/`, which name the
  production console. It refuses a package the build would change, so a zip is always what is committed.
- With `--variant dev`, from a rendering of the target with its `[variants.dev.vars]` laid over its
  variables, written under `dist/` and never committed: the same skills, naming the dev console.

The zips are deterministic: entries sorted, every timestamp the zip format's earliest, every file mode
0644, so the same packages give the same bytes (docs/build-targets.md, "The chat target").
"""

from __future__ import annotations

import argparse
import sys
import zipfile
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

from scripts.gen_skill_docs import (
    TARGETS_DIR_NAME,
    build_target,
    load_target_config,
    remove_path,
    resolve_output_dir,
    with_variant,
    write_files,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
CHAT_TARGET = "pipelex-build"
DIST_DIR_NAME = "dist"
# The earliest time a zip entry can carry, so that an entry's bytes never depend on when it was written.
ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)
ZIP_FILE_MODE = 0o644


class ChatZips(NamedTuple):
    """The two zips one packaging wrote."""

    claude: Path
    agent: Path


def zip_directory(source_dir: Path, zip_path: Path) -> None:
    """Write every file under `source_dir` into `zip_path`, at its path relative to `source_dir`, deterministically."""
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(path for path in source_dir.rglob("*") if path.is_file())
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            info = zipfile.ZipInfo(path.relative_to(source_dir).as_posix(), date_time=ZIP_EPOCH)
            info.external_attr = ZIP_FILE_MODE << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes())


def package(base_dir: Path, *, variant: str | None = None) -> ChatZips:
    """Write the chat target's claude.ai zip and ChatGPT ZIP into `dist/`, for production or for `variant`."""
    config = load_target_config(base_dir / TARGETS_DIR_NAME, CHAT_TARGET)
    if config.agent_source is None:
        msg = f"targets/{CHAT_TARGET}.toml names no [plugin].agent_source"
        raise SystemExit(msg)
    dist_dir = base_dir / DIST_DIR_NAME
    suffix = "" if variant is None else f"-{variant}"
    if variant is None:
        result = build_target(base_dir, config, dry_run=True)
        stale = sorted(path for path, content in result.files.items() if not path.is_file() or path.read_text(encoding="utf-8") != content)
        if stale:
            names = ", ".join(path.relative_to(base_dir).as_posix() for path in stale)
            msg = f"the committed packages are not what the build renders ({names}): run `make build` first"
            raise SystemExit(msg)
        claude_dir = resolve_output_dir(base_dir, config.source)
        agent_dir = resolve_output_dir(base_dir, config.agent_source)
    else:
        staging = dist_dir / f"{CHAT_TARGET}{suffix}"
        remove_path(staging)
        claude_source = f"{DIST_DIR_NAME}/{CHAT_TARGET}{suffix}/{CHAT_TARGET}/"
        agent_source = f"{DIST_DIR_NAME}/{CHAT_TARGET}{suffix}/{CHAT_TARGET}-agent/"
        variant_config = with_variant(config, variant, source=claude_source, agent_source=agent_source)
        write_files(build_target(base_dir, variant_config).files)
        claude_dir = resolve_output_dir(base_dir, claude_source)
        agent_dir = resolve_output_dir(base_dir, agent_source)
    stem = f"{config.plugin_name}-{config.plugin_version}{suffix}"
    zips = ChatZips(claude=dist_dir / f"{stem}-claude.zip", agent=dist_dir / f"{stem}-chatgpt.zip")
    zip_directory(claude_dir, zips.claude)
    zip_directory(agent_dir, zips.agent)
    return zips


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Package the chat target's plugins as the zips claude.ai and ChatGPT take.")
    parser.add_argument("--variant", default=None, help="a [variants.<name>] of the chat target, such as dev; production when left out")
    args = parser.parse_args(argv)
    zips = package(REPO_ROOT, variant=args.variant)
    print(f"claude.ai zip: {zips.claude}")
    print(f"ChatGPT ZIP:   {zips.agent}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
