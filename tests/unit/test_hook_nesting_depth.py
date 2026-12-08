"""The edit hook's verdict on a document nested past the vendored engine's depth limit.

From `@pipelex/tools-wasm` 0.7.4 on, the engine stops parsing a document nested more than 128 levels deep and the hook
blocks it with the syntax diagnostic "nesting is too deep". The bundles built on earlier engines parsed such a document
until they ran out of stack, and the hook then passed the edit fail-open. The corpus holds nothing near the limit, so the
sweep cannot see the refusal. These tests write a value nested in arrays one level past the limit, which must block with
that diagnostic, and one at the limit, whose verdict must not name it, so a re-vendor onto an engine without the limit,
or one that moves it, fails here. They run `templates/hooks/assets/check.mjs`, the copy every target carries byte for
byte, as a Claude `PostToolUse` `Write` on a method in a temporary directory, with the Pipelex credentials stripped, so the
validate stage never runs.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).parents[2]
CHECK_MJS = REPO_ROOT / "templates" / "hooks" / "assets" / "check.mjs"
HOOK_TIMEOUT_SECONDS = 60
# What reaches the validate stage, and so the network: removed so that only the offline stages run.
CREDENTIAL_PREFIXES = ("PIPELEX_", "CLAUDE_PLUGIN_OPTION_")
DEPTH_DIAGNOSTIC = "nesting is too deep"
# The key counts one level and each array one more, so 127 arrays stand at the limit and 128 one past it.
ARRAYS_AT_LIMIT = 127

METHOD_HEADER = """domain      = "nesting"
description = "A value nested to the engine's depth limit"
main_pipe   = "noop"
"""


def method_with_arrays(*, depth: int) -> str:
    """A method whose one extra key holds a value nested `depth` arrays deep."""
    return f"{METHOD_HEADER}x = {'[' * depth}1{']' * depth}\n"


def hook_reason(*, node: str, method_text: str, directory: Path) -> tuple[bool, str]:
    """Whether one PostToolUse `Write` of `method_text` blocked, and the reason it gave."""
    method = directory / "nesting.mthds"
    method.write_text(method_text, encoding="utf-8")
    payload = json.dumps({"hook_event_name": "PostToolUse", "tool_name": "Write", "tool_input": {"file_path": str(method)}})
    environment = {key: value for key, value in os.environ.items() if not key.startswith(CREDENTIAL_PREFIXES)}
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
    assert "fail-open" not in result.stderr, f"the hook failed open: {result.stderr}"
    if not result.stdout.strip():
        return False, ""
    decision: dict[str, Any] = json.loads(result.stdout)
    return decision.get("decision") == "block", str(decision.get("reason", ""))


class TestHookNestingDepth:
    @pytest.mark.parametrize(
        ("depth", "past_the_limit"),
        [
            (ARRAYS_AT_LIMIT, False),
            (ARRAYS_AT_LIMIT + 1, True),
        ],
    )
    def test_the_hook_refuses_nesting_past_the_limit_and_only_there(self, depth: int, past_the_limit: bool, node: str, tmp_path: Path) -> None:
        blocked, reason = hook_reason(node=node, method_text=method_with_arrays(depth=depth), directory=tmp_path)
        if past_the_limit:
            assert blocked, f"the hook did not block a value {depth} arrays deep"
            assert DEPTH_DIAGNOSTIC in reason, f"the hook blocked a value {depth} arrays deep without the depth diagnostic: {reason}"
        else:
            assert DEPTH_DIAGNOSTIC not in reason, f"the hook named the depth limit for a value {depth} arrays deep: {reason}"
