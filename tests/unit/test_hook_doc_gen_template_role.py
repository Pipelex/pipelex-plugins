"""The edit hook's verdict on a `PipeDocGen` naming a `template_role`, held by the vendored engine's schema.

pipelex v0.123.0 gave the `PipeDocGen` blueprint an optional `template_role`, such as `letterhead`, which lets the host
running a method bind a file of the step's format to that role for the run while the step keeps its own
`template_file`, or its auto-layout, as the fallback. The MTHDS JSON Schema frozen into a `@pipelex/tools-wasm` before
0.7.1 predates the field and refuses it with "Additional properties are not allowed ('template_role' was unexpected)",
so a builder's correct method was blocked by the plugin's own hook although the runtime and the hosted validator
accept it. The MTHDS Test Corpus carries no entry naming a role, so the corpus sweep cannot see the refusal, and a
re-vendor onto an engine that lacks the field would pass every other test. These tests run
`templates/hooks/assets/check.mjs`, the copy every target carries byte for byte, as a Claude `PostToolUse` `Write` on a
method in a temporary directory, since the format stage writes back in place, and with the Pipelex credentials
stripped, so the validate stage never runs. A misspelled field must still block, so the accepted forms cannot pass
because the hook stopped reading the step's properties.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any, NamedTuple

import pytest

REPO_ROOT = Path(__file__).parents[2]
CHECK_MJS = REPO_ROOT / "templates" / "hooks" / "assets" / "check.mjs"
HOOK_TIMEOUT_SECONDS = 60
# What reaches the validate stage, and so the network: removed so that only the offline stages run.
CREDENTIAL_PREFIXES = ("PIPELEX_", "CLAUDE_PLUGIN_OPTION_")
# The category the lint renders a schema diagnostic under.
SCHEMA_DIAGNOSTIC = "[schema/"

DOC_GEN_METHOD = """domain      = "letters"
description = "Printing a letter on the organization's letterhead"
main_pipe   = "print_letter"

[concept.Letter]
description = "A letter to send"

[concept.Letter.structure]
body = {{ type = "text", description = "The letter's text", required = true }}

[pipe.print_letter]
type        = "PipeDocGen"
description = "Print the letter on the organization's letterhead"
inputs      = {{ letter = "Letter" }}
output      = "Document"
{fields}
"""

# A role with the step's own template as its fallback, as pipelex's PipeDocGen page teaches it, a role falling back
# on the auto-layout, and a deck's role, which keeps its fallback in `template_file`.
ACCEPTED_FIELDS = (
    'format = "docx"\ntemplate_role = "letterhead"\ntemplate_file = "letter.docx"',
    'format = "xlsx"\ntemplate_role = "letterhead"',
    'format = "pptx"\ntemplate_role = "letterhead"\ntemplate_file = "letter.pptx"',
)
# The same role under a name the blueprint does not have.
MISSPELLED_FIELDS = 'format = "docx"\ntemplate_rol = "letterhead"'


class HookVerdict(NamedTuple):
    blocked: bool
    reason: str
    stdout: str
    stderr: str


@pytest.fixture(scope="module")
def offline_environment() -> dict[str, str]:
    return {key: value for key, value in os.environ.items() if not key.startswith(CREDENTIAL_PREFIXES)}


def run_hook(*, node: str, fields: str, directory: Path, environment: dict[str, str]) -> HookVerdict:
    """One PostToolUse `Write` of a method whose `PipeDocGen` step carries `fields` after its output."""
    method = directory / "letters.mthds"
    method.write_text(DOC_GEN_METHOD.format(fields=fields), encoding="utf-8")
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
    assert result.returncode == 0, f"{fields}: the hook exited {result.returncode}\nstdout: {result.stdout}\nstderr: {result.stderr}"
    blocked = False
    reason = ""
    if result.stdout.strip():
        decision: dict[str, Any] = json.loads(result.stdout)
        blocked = decision.get("decision") == "block"
        reason = str(decision.get("reason", ""))
    return HookVerdict(blocked=blocked, reason=reason, stdout=result.stdout, stderr=result.stderr)


class TestHookDocGenTemplateRole:
    @pytest.mark.parametrize("fields", ACCEPTED_FIELDS)
    def test_the_hook_passes_a_template_role_silently(self, fields: str, node: str, offline_environment: dict[str, str], tmp_path: Path) -> None:
        verdict = run_hook(node=node, fields=fields, directory=tmp_path, environment=offline_environment)
        assert not (verdict.stdout.strip() or verdict.stderr.strip()), (
            f"{fields!r} names a template role the standard accepts, but the hook did not pass it silently: "
            f"{verdict.reason or verdict.stdout} {verdict.stderr}"
        )

    def test_the_hook_blocks_a_misspelled_template_role(self, node: str, offline_environment: dict[str, str], tmp_path: Path) -> None:
        """A property the blueprint lacks still blocks offline with a schema diagnostic, so the passes above are not vacuous."""
        verdict = run_hook(node=node, fields=MISSPELLED_FIELDS, directory=tmp_path, environment=offline_environment)
        assert verdict.blocked, f"{MISSPELLED_FIELDS!r} names no property of PipeDocGen, but the hook did not block it: {verdict.stdout or 'pass'}"
        assert SCHEMA_DIAGNOSTIC in verdict.reason, f"the hook blocked {MISSPELLED_FIELDS!r} without a schema diagnostic: {verdict.reason}"
        assert "template_rol" in verdict.reason, f"the hook's diagnostic does not name the misspelled property: {verdict.reason}"
