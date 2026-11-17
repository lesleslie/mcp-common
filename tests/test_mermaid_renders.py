"""Wave-11 CI guard: every fenced mermaid block in this repo must parse.

Wraps `mcp_common.tools.mermaid_validator.renderer.find_broken_mermaid_blocks`,
which uses `mermaid.parse()` via Node.js (no chrome dependency). Mirrors
the ratchet pattern established by other Bodai repos.

The guard needs a Node toolchain: `mermaid-cli` (e.g. `brew install
mermaid-cli`), the `jsdom` dev dep (`npm install`), and `node` itself. When
that toolchain is absent the guard SKIPS rather than fails, because a missing
toolchain means the diagrams were never checked, which is a different thing
from a diagram being broken. Set MCP_COMMON_REQUIRE_MERMAID=1 to turn the
skip into a failure where the guard has to be enforced.

If this test fails, run:
  python -c "from mcp_common.tools.mermaid_validator.renderer import find_broken_mermaid_blocks; [print(e) for e in find_broken_mermaid_blocks()]"
to see the broken blocks directly.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from mcp_common.tools.mermaid_validator import renderer
from mcp_common.tools.mermaid_validator.renderer import (
    MermaidToolchainUnavailable,
    extract_mermaid_blocks,
    find_broken_mermaid_blocks,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

_TRUTHY = {"1", "true", "yes", "on"}


def _mermaid_required() -> bool:
    """Whether an absent toolchain should fail rather than skip."""
    return os.environ.get("MCP_COMMON_REQUIRE_MERMAID", "").strip().lower() in _TRUTHY


def _run_mermaid_guard(root: Path) -> None:
    """Fail on a broken diagram; skip when the toolchain is absent."""
    try:
        errors = find_broken_mermaid_blocks(root=root)
    except MermaidToolchainUnavailable as exc:
        if _mermaid_required():
            pytest.fail(f"mermaid validator required but unavailable: {exc}")
        pytest.skip(f"mermaid validator unavailable: {exc}")
    if errors:
        formatted = "\n".join(f"  {e.relpath}:{e.line}  {e.error}" for e in errors)
        pytest.fail(f"{len(errors)} broken mermaid block(s):\n{formatted}")


def test_all_mermaid_blocks_parse() -> None:
    """Every fenced ```mermaid block in the repo must parse via mermaid.parse()."""
    _run_mermaid_guard(REPO_ROOT)


def test_extract_mermaid_blocks_finds_expected_count() -> None:
    """Sanity check: the extractor should find at least one block in the repo."""
    readme = REPO_ROOT / "README.md"
    if readme.exists():
        blocks = extract_mermaid_blocks(readme)
        assert len(blocks) >= 1, f"expected at least one mermaid block in {readme}"


class TestToolchainUnavailable:
    """An absent toolchain is an environment condition, not a broken diagram."""

    def _block(self) -> renderer.MermaidBlock:
        return renderer.MermaidBlock(
            file=Path("doc.md"), line=1, code="graph TD; A-->B"
        )

    def test_missing_jsdom_is_toolchain_unavailable(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(renderer, "_locate_jsdom", lambda: None)
        with pytest.raises(MermaidToolchainUnavailable, match="jsdom"):
            renderer.validate_mermaid_blocks([self._block()])

    def test_missing_mermaid_core_is_toolchain_unavailable(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(renderer, "_locate_mermaid_core", lambda: None)
        with pytest.raises(MermaidToolchainUnavailable, match="mermaid"):
            renderer.validate_mermaid_blocks([self._block()])

    def test_missing_node_is_toolchain_unavailable(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(renderer, "_locate_mermaid_core", lambda: Path("core.mjs"))
        monkeypatch.setattr(renderer, "_locate_jsdom", lambda: Path("api.js"))

        def _no_node(*args, **kwargs):
            raise FileNotFoundError("node")

        monkeypatch.setattr(subprocess, "run", _no_node)
        with pytest.raises(MermaidToolchainUnavailable, match="node is not on PATH"):
            renderer.validate_mermaid_blocks([self._block()])

    def test_guard_skips_when_the_toolchain_is_absent(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Hermetic: an ambient MCP_COMMON_REQUIRE_MERMAID must not change
        # what this test asserts.
        monkeypatch.delenv("MCP_COMMON_REQUIRE_MERMAID", raising=False)

        def _unavailable(root=None, paths=None):
            raise MermaidToolchainUnavailable("jsdom not found")

        monkeypatch.setattr(
            sys.modules[__name__], "find_broken_mermaid_blocks", _unavailable
        )
        with pytest.raises(pytest.skip.Exception):
            _run_mermaid_guard(REPO_ROOT)

    def test_guard_fails_when_the_toolchain_is_required(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("MCP_COMMON_REQUIRE_MERMAID", "1")

        def _unavailable(root=None, paths=None):
            raise MermaidToolchainUnavailable("jsdom not found")

        monkeypatch.setattr(
            sys.modules[__name__], "find_broken_mermaid_blocks", _unavailable
        )
        with pytest.raises(pytest.fail.Exception):
            _run_mermaid_guard(REPO_ROOT)

    def test_guard_still_fails_on_a_broken_diagram(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def _broken(root=None, paths=None):
            return [
                renderer.MermaidValidationError(
                    file=Path("doc.md"), line=3, error="parse error"
                )
            ]

        monkeypatch.setattr(
            sys.modules[__name__], "find_broken_mermaid_blocks", _broken
        )
        with pytest.raises(pytest.fail.Exception):
            _run_mermaid_guard(REPO_ROOT)
