"""Tests for tree-sitter core parser.

These tests require tree-sitter to be installed.
Run with: pytest tests/parsing/tree_sitter/test_core.py -v
"""

from __future__ import annotations

import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from mcp_common.parsing.tree_sitter import (
    ContentHashLRUCache,
    SupportedLanguage,
    TreeSitterParser,
)

# Skip all tests in this module if tree-sitter is not installed
pytest.importorskip("tree_sitter")


class TestTreeSitterParser:
    """Tests for TreeSitterParser."""

    @pytest.fixture
    def parser(self) -> TreeSitterParser:
        """Create parser instance."""
        return TreeSitterParser()

    def test_detect_language_python(self, parser: TreeSitterParser) -> None:
        assert parser.detect_language(Path("test.py")) == SupportedLanguage.PYTHON
        assert parser.detect_language(Path("test.pyi")) == SupportedLanguage.PYTHON

    def test_detect_language_go(self, parser: TreeSitterParser) -> None:
        assert parser.detect_language(Path("main.go")) == SupportedLanguage.GO

    def test_detect_language_javascript(self, parser: TreeSitterParser) -> None:
        assert parser.detect_language(Path("app.js")) == SupportedLanguage.JAVASCRIPT
        assert parser.detect_language(Path("app.mjs")) == SupportedLanguage.JAVASCRIPT

    def test_detect_language_typescript(self, parser: TreeSitterParser) -> None:
        assert parser.detect_language(Path("app.ts")) == SupportedLanguage.TYPESCRIPT
        assert parser.detect_language(Path("component.tsx")) == SupportedLanguage.TYPESCRIPT

    def test_detect_language_rust(self, parser: TreeSitterParser) -> None:
        assert parser.detect_language(Path("main.rs")) == SupportedLanguage.RUST

    def test_detect_language_unknown(self, parser: TreeSitterParser) -> None:
        assert parser.detect_language(Path("README.md")) == SupportedLanguage.UNKNOWN
        assert parser.detect_language(Path("config.yaml")) == SupportedLanguage.UNKNOWN

    @pytest.mark.asyncio
    async def test_parse_file_not_found(self, parser: TreeSitterParser) -> None:
        result = await parser.parse_file(Path("/nonexistent/file.py"))

        assert not result.success
        assert "File not found" in result.error

    @pytest.mark.asyncio
    async def test_parse_unsupported_language(self, parser: TreeSitterParser) -> None:
        with tempfile.NamedTemporaryFile(suffix=".md", delete=False) as f:
            f.write(b"# Markdown content")
            f.flush()

            with pytest.raises(Exception) as exc_info:
                await parser.parse_file(Path(f.name))

            assert "not supported" in str(exc_info.value).lower()

    def test_get_cache_stats(self, parser: TreeSitterParser) -> None:
        stats = parser.get_cache_stats()

        assert "hits" in stats
        assert "misses" in stats
        assert "hit_rate" in stats

    def test_clear_cache(self, parser: TreeSitterParser) -> None:
        count = parser.clear_cache()
        assert isinstance(count, int)

    def test_shutdown(self, parser: TreeSitterParser) -> None:
        # Should not raise
        parser.shutdown()


class TestExecutorFallback:
    """The thread fallback has to fire where the failure actually happens.

    ``ProcessPoolExecutor`` construction succeeds in an environment where
    spawning a worker cannot -- a sandbox, a spawn policy, a re-exec of
    ``__main__``. The failure then surfaces at the first task as
    ``BrokenProcessPool``, long after the constructor that the
    ``except`` clause guards has returned. A fallback that only catches
    construction errors never fires, and every parse in that environment
    fails.
    """

    @pytest.fixture
    def parser(self) -> TreeSitterParser:
        return TreeSitterParser()

    async def test_broken_process_pool_falls_back_to_threads(
        self, parser: TreeSitterParser, tmp_path: Path
    ) -> None:
        """A pool that cannot spawn its worker must not lose the parse."""
        from concurrent.futures import Future
        from concurrent.futures.process import BrokenProcessPool

        class _BrokenPool:
            """A pool whose task fails the way a real broken pool's does."""

            def __init__(self, error: BaseException) -> None:
                self._error = error

            def submit(self, fn, *args, **kwargs):  # type: ignore[no-untyped-def]
                future: Future = Future()
                future.set_exception(self._error)
                return future

            def shutdown(self, wait: bool = True, cancel_futures: bool = False):  # type: ignore[no-untyped-def]
                return None

        # Two ways the pool fails, and both must reach the fallback.
        # Each case parses DIFFERENT content: the parser caches by
        # content hash, so a repeat would be served from the cache and
        # never reach the executor at all.
        for index, error in enumerate(
            (
                BrokenProcessPool("worker could not be spawned"),
                # A child that cannot chdir into the parent's working
                # directory -- deleted underneath the process -- fails
                # with a bare errno and no filename.
                FileNotFoundError(2, "No such file or directory"),
            )
        ):
            src = tmp_path / f"sample{index}.py"
            src.write_text(f"def f{index}():\n    return {index}\n")
            parser._executor = _BrokenPool(error)  # type: ignore[assignment]

            result = await parser.parse_file(src)

            # The parse came back rather than raising, and the parser
            # now holds a thread pool.
            assert result.file_path == str(src)
            assert isinstance(parser._executor, ThreadPoolExecutor), (
                f"the pool failure did not fall back to threads: {error!r}"
            )


class TestTreeSitterParserWithGrammar:
    """Tests that require grammars to be loaded."""

    @pytest.fixture
    def parser_with_grammar(self) -> TreeSitterParser:
        """Create parser and load Python grammar."""
        parser = TreeSitterParser()

        # Load Python grammar
        from mcp_common.parsing.tree_sitter.grammars import load_python_grammar

        load_python_grammar()

        return parser

    @pytest.mark.asyncio
    async def test_parse_python_file(
        self,
        parser_with_grammar: TreeSitterParser,
    ) -> None:
        """Test parsing a Python file."""
        code = '''
def hello(name: str) -> str:
    """Say hello."""
    return f"Hello, {name}!"

class Greeter:
    def __init__(self, greeting: str):
        self.greeting = greeting

    def greet(self, name: str) -> str:
        return f"{self.greeting}, {name}!"
'''.encode()

        with tempfile.NamedTemporaryFile(suffix=".py", delete=False) as f:
            f.write(code)
            f.flush()

            result = await parser_with_grammar.parse_file(Path(f.name))

            assert result.success
            assert result.language == SupportedLanguage.PYTHON
            assert len(result.symbols) >= 2  # At least hello function and Greeter class

    @pytest.mark.asyncio
    async def test_parse_with_cache(
        self,
        parser_with_grammar: TreeSitterParser,
    ) -> None:
        """Test that caching works."""
        code = b"def foo(): pass"

        with tempfile.NamedTemporaryFile(suffix=".py", delete=False) as f:
            f.write(code)
            f.flush()

            # First parse
            result1 = await parser_with_grammar.parse_file(Path(f.name))
            assert not result1.from_cache

            # Second parse (should be cached)
            result2 = await parser_with_grammar.parse_file(Path(f.name))
            assert result2.from_cache
