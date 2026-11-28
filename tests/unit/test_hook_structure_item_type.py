"""The edit hook's verdict on a structure field's `item_type` and `value_type`, held by the vendored engine's schema.

From `@pipelex/tools-wasm` 0.7.0 on, the MTHDS JSON Schema frozen into the vendored `check.mjs` follows
pipelex v0.122.0 and holds a concept structure field's `item_type` (on a `list`) and `value_type` (on a
`dict`) to the field types: `text`, `list`, `dict`, `integer`, `boolean`, `number`, `date`, `datetime`,
`time`, `concept` or `Any`. A list of concepts is written `item_type = "concept"` with
`item_concept_ref`, and a bare concept name, which the bundles built on earlier engines passed, is
refused. The MTHDS Test Corpus carries the accepted form (`feature_structured_output_delivery_round`)
and no entry with a refused one, so the corpus sweep cannot see the refusal, and a re-vendor onto an
engine that dropped it would pass every other test. These tests run `templates/hooks/assets/check.mjs`,
the copy every target carries byte for byte, as a Claude `PostToolUse` `Write` on a copy of the method
in a temporary directory, since the format stage writes back in place, and with the Pipelex
credentials stripped, so the validate stage never runs.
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

STRUCTURE_METHOD = """domain      = "delivery_rounds"
description = "Filing a delivery round"
main_pipe   = "file_round"

[concept.Stop]
description = "One stop on the round"

[concept.Stop.structure]
address = {{ type = "text", description = "The address the driver stops at", required = true }}

[concept.DeliveryRound]
description = "A day's round as the depot files it"

[concept.DeliveryRound.structure]
stops = {{ {field}, description = "The stops of the round", required = true }}

[pipe.file_round]
type        = "PipeLLM"
description = "Files the round sheet"
inputs      = {{ round_sheet = "Text" }}
output      = "DeliveryRound"
prompt      = \"\"\"
File this round sheet.

$round_sheet
\"\"\"
"""

# A concept named where a field type belongs, on a list and on a dict, and a type name MTHDS lacks.
REFUSED_FIELDS = (
    'type = "list", item_type = "Stop"',
    'type = "dict", key_type = "text", value_type = "Stop"',
    'type = "list", item_type = "string"',
)
# A list and a dict of a field type, and a list of concepts written as the standard writes it.
ACCEPTED_FIELDS = (
    'type = "list", item_type = "text"',
    'type = "dict", key_type = "text", value_type = "text"',
    'type = "list", item_type = "concept", item_concept_ref = "Stop"',
)


class HookVerdict(NamedTuple):
    blocked: bool
    reason: str
    stdout: str
    stderr: str


@pytest.fixture(scope="module")
def offline_environment() -> dict[str, str]:
    return {key: value for key, value in os.environ.items() if not key.startswith(CREDENTIAL_PREFIXES)}


def run_hook(*, node: str, field: str, directory: Path, environment: dict[str, str]) -> HookVerdict:
    """One PostToolUse `Write` of a method whose `DeliveryRound.stops` field is declared as `field`."""
    method = directory / "delivery_rounds.mthds"
    method.write_text(STRUCTURE_METHOD.format(field=field), encoding="utf-8")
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
    assert result.returncode == 0, f"{field}: the hook exited {result.returncode}\nstdout: {result.stdout}\nstderr: {result.stderr}"
    blocked = False
    reason = ""
    if result.stdout.strip():
        decision: dict[str, Any] = json.loads(result.stdout)
        blocked = decision.get("decision") == "block"
        reason = str(decision.get("reason", ""))
    return HookVerdict(blocked=blocked, reason=reason, stdout=result.stdout, stderr=result.stderr)


class TestHookStructureItemType:
    @pytest.mark.parametrize("field", REFUSED_FIELDS)
    def test_the_hook_blocks_an_item_or_value_type_that_is_not_a_field_type(
        self, field: str, node: str, offline_environment: dict[str, str], tmp_path: Path
    ) -> None:
        """A concept name or an unknown type as `item_type` or `value_type` blocks offline with a schema diagnostic."""
        verdict = run_hook(node=node, field=field, directory=tmp_path, environment=offline_environment)
        assert verdict.blocked, f"{field!r} names no field type, but the hook did not block it: {verdict.stdout or 'pass'}"
        assert SCHEMA_DIAGNOSTIC in verdict.reason, f"the hook blocked {field!r} without a schema diagnostic: {verdict.reason}"

    @pytest.mark.parametrize("field", ACCEPTED_FIELDS)
    def test_the_hook_passes_a_field_type_silently(self, field: str, node: str, offline_environment: dict[str, str], tmp_path: Path) -> None:
        verdict = run_hook(node=node, field=field, directory=tmp_path, environment=offline_environment)
        assert not (verdict.stdout.strip() or verdict.stderr.strip()), (
            f"{field!r} names a field type, but the hook did not pass it silently: {verdict.reason or verdict.stdout} {verdict.stderr}"
        )
