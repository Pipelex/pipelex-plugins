"""The edit hook's verdict on the MTHDS 11.2.0 meaning keys, held by the vendored engine's schema.

pipelex v0.134.0, following MTHDS 11.2.0, gave every concrete pipe an optional `action`, the step as a task in the
imperative, and its own `hints` (`stage`, `task`, `focus`, `stakes`), and gave a file concept and a file input slot
`file_formats`, the formats the file may be. The MTHDS JSON Schema frozen into a `@pipelex/tools-wasm` before 0.8.0
predates the three keys and refuses them with "Additional properties are not allowed", so `/pipelex-meaning`'s
correct second pass was blocked by the plugin's own hook although the runtime and the hosted validator accept it.
These tests run `templates/hooks/assets/check.mjs`, the copy every target carries byte for byte, as a Claude
`PostToolUse` `Write` on a method in a temporary directory, since the format stage writes back in place, and with the
Pipelex credentials stripped, so the validate stage never runs. A misspelled key must still block, so the accepted
forms cannot pass because the hook stopped reading the pipe's or the slot's properties.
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

CONTRACT_METHOD = """domain      = "contracts"
description = "Reviewing a signed contract"
main_pipe   = "review_contract"

[concept.ContractReview]
description = "A review of a contract"

[concept.ContractReview.structure]
summary = {{ type = "text", description = "What the contract commits to", required = true }}

[pipe.review_contract]
type        = "PipeLLM"
description = "Review the signed contract and say what it commits to"
{pipe_fields}
output      = "ContractReview"
prompt      = "Review this contract and say what it commits to: @contract"

[pipe.review_contract.inputs]
contract = {{ concept = "Document", description = "The signed contract, as a PDF or a Word document"{slot_fields} }}
"""

SALES_METHOD = """domain      = "sales"
description = "Reading the quarter's sales figures"
main_pipe   = "read_sales"

[concept.SalesSheet]
description  = "The quarter's sales figures, as a spreadsheet"
refines      = "Document"
{concept_fields}

[pipe.read_sales]
type        = "PipeLLM"
description = "Summarize the quarter's sales figures"
inputs      = {{ sheet = "SalesSheet" }}
output      = "Text"
prompt      = "Summarize these sales figures: @sheet"
"""


class MethodCase(NamedTuple):
    label: str
    text: str


def contract(*, pipe_fields: str = "", slot_fields: str = "") -> str:
    return CONTRACT_METHOD.format(pipe_fields=pipe_fields, slot_fields=slot_fields)


# Each key alone, then all three together as `/pipelex-meaning` writes them, and a file concept's own formats.
ACCEPTED = (
    MethodCase("a pipe's action", contract(pipe_fields='action      = "Review the contract"')),
    MethodCase("a pipe's hints", contract(pipe_fields='hints       = { stage = "judgment", task = "decision", stakes = "high" }')),
    MethodCase("a file slot's file_formats", contract(slot_fields=', file_formats = ["pdf", "docx"]')),
    MethodCase(
        "all three together",
        contract(
            pipe_fields='action      = "Review the contract"\nhints       = { task = "decision", stakes = "high" }',
            slot_fields=', file_formats = ["pdf", "docx"]',
        ),
    ),
    MethodCase("a file concept's file_formats", SALES_METHOD.format(concept_fields='file_formats = ["xlsx", "csv"]')),
)


class MisspelledCase(NamedTuple):
    label: str
    text: str
    # What the schema diagnostic must name: the misspelled key on a pipe, whose blueprint is one table, and the slot
    # on an input, whose blueprint is a union of a concept string and a table, which the engine reports as a whole.
    named: str


# The same keys under names the blueprints do not have.
MISSPELLED = (
    MisspelledCase("actoin", contract(pipe_fields='actoin      = "Review the contract"'), named="'actoin' was unexpected"),
    MisspelledCase("file_format", contract(slot_fields=', file_format = ["pdf", "docx"]'), named="'pipe.review_contract.inputs' does not match"),
)


class HookVerdict(NamedTuple):
    blocked: bool
    reason: str
    stdout: str
    stderr: str


@pytest.fixture(scope="module")
def offline_environment() -> dict[str, str]:
    return {key: value for key, value in os.environ.items() if not key.startswith(CREDENTIAL_PREFIXES)}


def run_hook(*, node: str, case: MethodCase | MisspelledCase, directory: Path, environment: dict[str, str]) -> HookVerdict:
    """One PostToolUse `Write` of the case's method."""
    method = directory / "method.mthds"
    method.write_text(case.text, encoding="utf-8")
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
    assert result.returncode == 0, f"{case.label}: the hook exited {result.returncode}\nstdout: {result.stdout}\nstderr: {result.stderr}"
    blocked = False
    reason = ""
    if result.stdout.strip():
        decision: dict[str, Any] = json.loads(result.stdout)
        blocked = decision.get("decision") == "block"
        reason = str(decision.get("reason", ""))
    return HookVerdict(blocked=blocked, reason=reason, stdout=result.stdout, stderr=result.stderr)


class TestHookMeaningKeys:
    @pytest.mark.parametrize("case", ACCEPTED, ids=[case.label for case in ACCEPTED])
    def test_the_hook_passes_a_meaning_key_silently(self, case: MethodCase, node: str, offline_environment: dict[str, str], tmp_path: Path) -> None:
        verdict = run_hook(node=node, case=case, directory=tmp_path, environment=offline_environment)
        assert not (verdict.stdout.strip() or verdict.stderr.strip()), (
            f"{case.label} is a form MTHDS 11.2.0 accepts, but the hook did not pass it silently: {verdict.reason or verdict.stdout} {verdict.stderr}"
        )

    @pytest.mark.parametrize("case", MISSPELLED, ids=[case.label for case in MISSPELLED])
    def test_the_hook_blocks_a_misspelled_meaning_key(
        self, case: MisspelledCase, node: str, offline_environment: dict[str, str], tmp_path: Path
    ) -> None:
        """A property the blueprint lacks still blocks offline with a schema diagnostic, so the passes above are not vacuous."""
        verdict = run_hook(node=node, case=case, directory=tmp_path, environment=offline_environment)
        assert verdict.blocked, f"{case.label!r} names no property of its blueprint, but the hook did not block it: {verdict.stdout or 'pass'}"
        assert SCHEMA_DIAGNOSTIC in verdict.reason, f"the hook blocked {case.label!r} without a schema diagnostic: {verdict.reason}"
        assert case.named in verdict.reason, f"the hook's diagnostic on {case.label!r} does not say {case.named!r}: {verdict.reason}"
