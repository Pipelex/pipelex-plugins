"""The edit hook's verdict on the audio operators the MTHDS reference teaches, held by the vendored engine's schema.

The reference the skills read, `templates/skills/shared/writing-mthds.md.j2`, teaches `PipeTranscribe`, which turns a
recording into text, and `PipeSpeechGen`, which speaks a text. The MTHDS JSON Schema frozen into a `@pipelex/tools-wasm`
built before the standard had them refuses both types, so a session following the skills would have its write blocked by
the plugin's own hook. These tests take the reference's examples as they are written, with every optional field they show
in a comment turned on, so a re-vendor onto an engine that refuses one of them, or a reference that changes an example
into a form the engine refuses, fails here. A misspelled pipe type and a `speed` the standard does not take must still
block, so the passes cannot come from a hook that stopped reading the steps. They run
`templates/hooks/assets/check.mjs`, the copy every target carries byte for byte, as a Claude `PostToolUse` `Write` on a
method in a temporary directory, since the format stage writes back in place, and with the Pipelex credentials stripped,
so the validate stage never runs.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, NamedTuple

import pytest

REPO_ROOT = Path(__file__).parents[2]
CHECK_MJS = REPO_ROOT / "templates" / "hooks" / "assets" / "check.mjs"
SHARED = REPO_ROOT / "templates" / "skills" / "shared"
HOOK_TIMEOUT_SECONDS = 60
# What reaches the validate stage, and so the network: removed so that only the offline stages run.
CREDENTIAL_PREFIXES = ("PIPELEX_", "CLAUDE_PLUGIN_OPTION_")
# The category the lint renders a schema diagnostic under.
SCHEMA_DIAGNOSTIC = "[schema/"
TOML_FENCE = re.compile(r"^```toml\n(.*?)^```$", re.MULTILINE | re.DOTALL)
# An optional field the reference shows in a comment, such as `# voice = "…"   # optional: …`.
OPTIONAL_FIELD = re.compile(r"^# (?=[a-z_]+ +=)", re.MULTILINE)
RAW_MARKERS = re.compile(r"\{% (?:end)?raw %\}")

METHOD_HEADER = """domain      = "recordings"
description = "Transcribing a recording and speaking its summary"
main_pipe   = "{main_pipe}"
"""


class HookVerdict(NamedTuple):
    blocked: bool
    reason: str
    stdout: str
    stderr: str


def taught_example(*, reference: str, holding: str) -> str:
    """The one TOML example of the reference that holds `holding`, every optional field it shows in a comment turned on."""
    text = RAW_MARKERS.sub("", (SHARED / reference).read_text(encoding="utf-8"))
    examples: list[str] = [example for example in TOML_FENCE.findall(text) if holding in example]
    assert len(examples) == 1, f"expected one TOML example in {reference} holding {holding!r}, found {len(examples)}"
    return OPTIONAL_FIELD.sub("", examples[0])


@pytest.fixture(scope="module")
def both_pipes() -> str:
    """A method of the reference's `PipeTranscribe` and `PipeSpeechGen` examples."""
    transcribe = taught_example(reference="writing-mthds.md.j2", holding='type        = "PipeTranscribe"')
    speak = taught_example(reference="writing-mthds.md.j2", holding='type        = "PipeSpeechGen"')
    for field in ("speakers", "language", "vocabulary", "model"):
        assert re.search(rf"^{field} +=", transcribe, re.MULTILINE), f"the PipeTranscribe example no longer shows `{field}`"
    for field in ("text", "model", "voice", "speed", "output_format", "output_filename"):
        assert re.search(rf"^{field} +=", speak, re.MULTILINE), f"the PipeSpeechGen example no longer shows `{field}`"
    return f"{METHOD_HEADER.format(main_pipe='transcribe_interview')}\n{transcribe}\n{speak}"


@pytest.fixture(scope="module")
def offline_environment() -> dict[str, str]:
    return {key: value for key, value in os.environ.items() if not key.startswith(CREDENTIAL_PREFIXES)}


def run_hook(*, node: str, method_text: str, directory: Path, environment: dict[str, str]) -> HookVerdict:
    """One PostToolUse `Write` of `method_text`."""
    method = directory / "recordings.mthds"
    method.write_text(method_text, encoding="utf-8")
    payload = json.dumps({"hook_event_name": "PostToolUse", "tool_name": "Write", "tool_input": {"file_path": str(method)}})
    result = subprocess.run(
        [node, str(CHECK_MJS), "--platform=claude"],
        input=payload,
        capture_output=True,
        text=True,
        env=environment,
        timeout=HOOK_TIMEOUT_SECONDS,
        check=False,
    )
    assert result.returncode == 0, f"the hook exited {result.returncode}\nstdout: {result.stdout}\nstderr: {result.stderr}"
    blocked = False
    reason = ""
    if result.stdout.strip():
        decision: dict[str, Any] = json.loads(result.stdout)
        blocked = decision.get("decision") == "block"
        reason = str(decision.get("reason", ""))
    return HookVerdict(blocked=blocked, reason=reason, stdout=result.stdout, stderr=result.stderr)


class TestHookAudioPipes:
    def test_the_hook_passes_both_pipes_silently(self, both_pipes: str, node: str, offline_environment: dict[str, str], tmp_path: Path) -> None:
        verdict = run_hook(node=node, method_text=both_pipes, directory=tmp_path, environment=offline_environment)
        assert not (verdict.stdout.strip() or verdict.stderr.strip()), (
            f"the hook did not pass the audio pipes the skills teach silently: {verdict.reason or verdict.stdout} {verdict.stderr}\n{both_pipes}"
        )

    def test_the_hook_passes_the_transcribe_then_read_pattern_silently(self, node: str, offline_environment: dict[str, str], tmp_path: Path) -> None:
        """The pattern of the content types reference, whose second step reads the `Transcript` the first one produced."""
        pattern = taught_example(reference="native-content-types.md.j2", holding="[pipe.minute_meeting]")
        method_text = f"{METHOD_HEADER.format(main_pipe='minute_meeting')}\n{pattern}"
        verdict = run_hook(node=node, method_text=method_text, directory=tmp_path, environment=offline_environment)
        assert not (verdict.stdout.strip() or verdict.stderr.strip()), (
            f"the hook did not pass the pattern silently: {verdict.reason or verdict.stdout} {verdict.stderr}"
        )

    @pytest.mark.parametrize(
        ("written", "refused", "named"),
        [
            ('"PipeTranscribe"', '"PipeTranscrib"', r"\bPipeTranscrib\b"),
            ('"PipeSpeechGen"', '"PipeSpeechGeneration"', r"\bPipeSpeechGeneration\b"),
            ("= 0.9 ", "= 3.0 ", r"3\.0 is greater than the maximum of 2\.0 \(pipe\.\w+\.speed,"),
        ],
    )
    def test_the_hook_blocks_what_the_standard_refuses(
        self, written: str, refused: str, named: str, both_pipes: str, node: str, offline_environment: dict[str, str], tmp_path: Path
    ) -> None:
        """A misspelled type, or a speed over the standard's bound, blocks offline with a schema diagnostic naming it."""
        assert both_pipes.count(written) == 1, f"expected one {written!r} in the method"
        method_text = both_pipes.replace(written, refused)
        verdict = run_hook(node=node, method_text=method_text, directory=tmp_path, environment=offline_environment)
        assert verdict.blocked, f"the hook did not block {refused}: {verdict.stdout or 'pass'}"
        assert SCHEMA_DIAGNOSTIC in verdict.reason, f"the hook blocked {refused} without a schema diagnostic: {verdict.reason}"
        assert re.search(named, verdict.reason), f"the hook's diagnostic does not match {named!r} for {refused}: {verdict.reason}"
