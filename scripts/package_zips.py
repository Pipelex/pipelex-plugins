"""Package the Pipelex plugin's packages as the zips their hosts take (`make zips`).

claude.ai takes a Claude plugin as a zip upload, with `.claude-plugin/plugin.json` at the zip's root, and a
ChatGPT workspace admin publishes an Agent Plugins 1.0 package as a ZIP with `plugin.json` at its root. Mistral
Vibe on the web and on the desktop takes no zip but imports a folder as one skill, so the one-skill package's zip
holds that folder, `pipelex/`, as its one top folder, with the package's README beside it, for a person to unzip
and import. This script writes a zip for each of them into `dist/`, which git ignores:

- With no variant, the committed packages, `pipelex/`, `pipelex-agent/` and `pipelex-vibe/`, which name the
  production console. It refuses a package the build would change, so a zip is always what is committed.
- With `--variant dev`, the target rendered with its `[variants.dev.vars]` laid over its variables, in
  memory and never written to the repository: the same skills, naming the dev console.
- With `--release`, the committed packages again, into `dist/release/` under names that carry no version:
  the assets of the GitHub Release that `.github/workflows/release-tag.yml` publishes. Their names are
  half of the permanent links `releases/latest/download/<name>` that the install page and the website give,
  so renaming one breaks a published link.

A zip holds exactly the files the build renders for its package, read from the rendering rather than from
the directory, so a stray file in a package directory, an ignored `.DS_Store` or an orphan the build has
not pruned yet, never ships. The zips are deterministic: entries sorted, every timestamp the zip format's
earliest, every file mode 0644, so the same rendering gives the same bytes (docs/build-targets.md, "The
Pipelex plugin").
"""

from __future__ import annotations

import argparse
import sys
import zipfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

from scripts.gen_skill_docs import (
    TARGETS_DIR_NAME,
    TargetConfig,
    build_target,
    load_target_config,
    resolve_output_dir,
    with_variant,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
PIPELEX_TARGET = "pipelex"
DIST_DIR_NAME = "dist"
# Where `--release` writes, alone in its directory so that the release workflow attaches the directory's zips.
RELEASE_DIR_NAME = "release"
# The earliest time a zip entry can carry, so that an entry's bytes never depend on when it was written.
ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)
ZIP_FILE_MODE = 0o644
# Unix, whose mode bits `external_attr` carries; Python records 0 on Windows and 3 elsewhere.
ZIP_CREATE_SYSTEM = 3


class PipelexZips(NamedTuple):
    """The zips one packaging wrote, one per package."""

    claude: Path
    agent: Path
    vibe: Path


# The GitHub Release's assets, whose names are published in permanent download links: never rename one.
RELEASE_ZIP_NAMES = PipelexZips(
    claude=Path("pipelex-claude-plugin.zip"),
    agent=Path("pipelex-chatgpt-plugin.zip"),
    vibe=Path("pipelex-vibe-skill.zip"),
)


def zip_package(files: Mapping[Path, str], package_dir: Path, zip_path: Path) -> None:
    """Write the files of `files` that lie under `package_dir` into `zip_path`, at their paths relative to it, deterministically."""
    entries = sorted((path.relative_to(package_dir).as_posix(), content) for path, content in files.items() if path.is_relative_to(package_dir))
    if not entries:
        msg = f"nothing to zip under {package_dir}"
        raise SystemExit(msg)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in entries:
            info = zipfile.ZipInfo(name, date_time=ZIP_EPOCH)
            info.external_attr = ZIP_FILE_MODE << 16
            # The host system is recorded in every entry, so it is pinned for the same bytes on every machine.
            info.create_system = ZIP_CREATE_SYSTEM
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, content.encode("utf-8"))


def _rendering(base_dir: Path, config: TargetConfig, *, variant: str | None) -> tuple[TargetConfig, dict[Path, str]]:
    """The configuration packaged and what the build renders for it, checked against the committed packages for production."""
    if variant is None:
        files = build_target(base_dir, config, dry_run=True).files
        stale = sorted(path for path, content in files.items() if not path.is_file() or path.read_text(encoding="utf-8") != content)
        if stale:
            names = ", ".join(path.relative_to(base_dir).as_posix() for path in stale)
            msg = f"the committed packages are not what the build renders ({names}): run `make build` first"
            raise SystemExit(msg)
        return config, files
    # The variant is checked before anything else, and its rendering stays in memory: the paths below
    # are where its files would go, under the ignored dist/, and nothing is written there but the zips.
    staged = f"{DIST_DIR_NAME}/{PIPELEX_TARGET}-{variant}"
    variant_config = with_variant(
        config,
        variant,
        source=f"{staged}/{PIPELEX_TARGET}/",
        agent_source=f"{staged}/{PIPELEX_TARGET}-agent/",
        single_skill_source=f"{staged}/{PIPELEX_TARGET}-vibe/",
    )
    return variant_config, build_target(base_dir, variant_config, dry_run=True).files


def _zip_paths(base_dir: Path, config: TargetConfig, *, variant: str | None, release: bool) -> PipelexZips:
    """Where the zips go: under a versioned name in `dist/`, or a GitHub Release's permanent names in `dist/release/`."""
    dist_dir = base_dir / DIST_DIR_NAME
    if release:
        return PipelexZips(*(dist_dir / RELEASE_DIR_NAME / name for name in RELEASE_ZIP_NAMES))
    suffix = "" if variant is None else f"-{variant}"
    stem = f"{config.plugin_name}-{config.plugin_version}{suffix}"
    return PipelexZips(claude=dist_dir / f"{stem}-claude.zip", agent=dist_dir / f"{stem}-chatgpt.zip", vibe=dist_dir / f"{stem}-vibe.zip")


def package(base_dir: Path, *, variant: str | None = None, release: bool = False) -> PipelexZips:
    """Write the Pipelex target's claude.ai zip, ChatGPT ZIP and Vibe zip into `dist/`, for production, for `variant` or for a GitHub Release."""
    if release and variant is not None:
        msg = "a GitHub Release carries the production packages alone: it takes no variant"
        raise SystemExit(msg)
    config = load_target_config(base_dir / TARGETS_DIR_NAME, PIPELEX_TARGET)
    packaged, files = _rendering(base_dir, config, variant=variant)
    if packaged.agent_source is None:
        msg = f"targets/{PIPELEX_TARGET}.toml names no [plugin].agent_source"
        raise SystemExit(msg)
    if packaged.single_skill is None:
        msg = f"targets/{PIPELEX_TARGET}.toml has no [single_skill]"
        raise SystemExit(msg)
    zips = _zip_paths(base_dir, config, variant=variant, release=release)
    zip_package(files, resolve_output_dir(base_dir, packaged.source), zips.claude)
    zip_package(files, resolve_output_dir(base_dir, packaged.agent_source), zips.agent)
    zip_package(files, resolve_output_dir(base_dir, packaged.single_skill.source), zips.vibe)
    return zips


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Package the Pipelex plugin's packages as the zips claude.ai, ChatGPT and Mistral Vibe take.")
    parser.add_argument("--variant", default=None, help="a [variants.<name>] of the Pipelex target, such as dev; production when left out")
    parser.add_argument("--release", action="store_true", help="write a GitHub Release's assets, under their permanent names, into dist/release/")
    args = parser.parse_args(argv)
    zips = package(REPO_ROOT, variant=args.variant, release=args.release)
    print(f"claude.ai zip: {zips.claude}")
    print(f"ChatGPT ZIP:   {zips.agent}")
    print(f"Vibe zip:      {zips.vibe}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
