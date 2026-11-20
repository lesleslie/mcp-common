# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

For a shorter, tool-neutral bootstrap document, start with `AGENTS.md`.

## Project Overview

**mcp-common** is a Oneiric-native foundation library for building production-grade MCP (Model Context Protocol) servers. It provides battle-tested patterns extracted from 8 production servers including crackerjack, session-buddy, and fastblocks.

**Current Status: Oneiric-Native (Production Ready)** — version: see [`pyproject.toml`](pyproject.toml)

- ✅ Core package structure complete
- ✅ MCPBaseSettings with YAML + environment variable support
- ✅ HTTPClientAdapter with connection pooling (implemented)
- ✅ ServerPanels for Rich UI (implemented)
- ✅ Security utilities (API key validation, sanitization)
- ✅ Health check system (HTTP connectivity, component health)
- ✅ Exception hierarchy (MCPServerError, validation errors)
- ✅ ValidationMixin for Pydantic models
- ✅ Comprehensive test suite with **96% line, 93% branch** coverage (post optional-dep stub exclusion; see [coverage memo](docs/audits/2026-09-05-coverage-ratchet-memo.md) and [ratchet refresh](docs/audits/2026-11-13-coverage-ratchet-refresh.md))
- ✅ Complete example server (`examples/weather_server.py`)
- ✅ Oneiric CLI Factory with lifecycle management (NEW in v0.3.3)
- ✅ CLI example server (`examples/cli_server.py`)

## Architecture

### Oneiric Design Patterns

This library follows **Oneiric patterns**, using standard Python libraries directly:

- **Pydantic BaseModel** for settings validation
- **Rich Console** for terminal UI
- **httpx** for HTTP with connection pooling
- **YAML + env vars** for layered configuration
- **Standard Python logging** (no custom wrappers)

**No framework dependencies** - just clean Python with Pydantic and Rich.

**Key Benefits:**

- Zero framework lock-in
- Direct library usage (easier to understand)
- Standard Python patterns
- Minimal dependency tree

### Reference Implementations

The design is extracted from these production servers (located in `../` relative to this repo):

**Primary Pattern Sources:**

- **crackerjack** (`../crackerjack/mcp/`) - Rich UI panels (ServerPanels), MCP server structure, tool organization
- **session-buddy** (`../session-buddy/`) - YAML configuration patterns, settings management
- **fastblocks** (`../fastblocks/`) - Adapter organization, module structure

**Key Patterns from Production Servers:**

- **Rich UI Panels:** `crackerjack/ui/` - Professional console output with Rich library
- **Tool Registration:** `crackerjack/mcp/` - FastMCP tool organization patterns
- **Configuration Layering:** YAML + environment variables with clear priority
- **MCP Server Structure:** Clean separation of concerns (tools, adapters, settings)

When implementing features, **always reference these codebases** for proven patterns. Look at working production code for guidance.

## Development Commands

### Environment Setup

```bash
# Install with development dependencies (recommended)
uv sync --group dev

# Or with pip
pip install -e ".[dev]"
```

### Testing

```bash
# Run all tests with coverage (requires 90% minimum)
uv run pytest

# Run specific test file
uv run pytest tests/test_config.py -v

# Run with coverage report
uv run pytest --cov=mcp_common --cov-report=html

# Run only unit tests
uv run pytest -m unit

# Run only integration tests
uv run pytest -m integration

# Skip slow tests (performance benchmarks)
uv run pytest -m "not slow"

# Run specific test by name
uv run pytest tests/test_http_client.py::test_connection_pooling -v

# Run property-based tests only
uv run pytest -k "PropertyBased" -v

# Run concurrency tests only
uv run pytest tests/test_concurrency.py -v

# Run performance optimization tests
uv run pytest tests/test_performance_optimizations.py -v
```

**Test Suite Composition (v0.6.0):**

| Test Type | Count | Description |
|-----------|-------|-------------|
| Property-Based | 20 | Hypothesis tests with random inputs |
| Concurrency | 10 | Thread-safety and race condition tests |
| Performance | 7 | Benchmark and optimization verification |
| Unit/Integration | 578 | Traditional tests |
| **Total** | **2054** | 100% pass rate, 90%+ coverage |

**Testing Best Practices:**

1. **Property-Based Testing** - Use Hypothesis for edge case discovery

   ```python
   from hypothesis import given, strategies as st


   @given(st.text(min_size=16, max_size=100))
   def test_validate_random_strings(key: str) -> None:
       """Test validation with random inputs."""
       result = validate_api_key_format(key, provider="generic")
       assert isinstance(result, str)
   ```

2. **Concurrency Testing** - Verify thread-safety with async tests

   ```python
   @pytest.mark.asyncio
   async def test_concurrent_sanitization() -> None:
       """Test concurrent sanitization is thread-safe."""
       data = {"api_key": "sk-test-key"}
       tasks = [asyncio.to_thread(sanitize_output, data) for _ in range(100)]
       results = await asyncio.gather(*tasks)
       assert all(r == results[0] for r in results)
   ```

3. **Performance Testing** - Use pytest-benchmark for optimizations

   ```python
   @pytest.mark.benchmark(group="sanitization", min_rounds=100)
   def test_sanitize_no_match(benchmark) -> None:
       """Benchmark clean text sanitization."""
       text = "Regular message with no sensitive data"
       result = benchmark(sanitize_output, text)
       assert result == text
   ```

### Code Quality

```bash
# Format code (Ruff)
uv run ruff format

# Check formatting without changes
uv run ruff format --check

# Lint code
uv run ruff check

# Auto-fix linting issues
uv run ruff check --fix

# Type checking (MyPy with strict mode)
uv run mypy mcp_common tests

# Security scan (Bandit)
uv run bandit -r mcp_common

# Run all quality checks (format + lint + type check + test)
uv run ruff format && uv run ruff check && uv run mypy mcp_common tests && uv run pytest
```

### Using Hatch Scripts (Alternative)

```bash
hatch run test           # Run tests
hatch run test-cov       # Tests with coverage
hatch run lint           # Lint only
hatch run format         # Format code
hatch run type-check     # Type check
hatch run security       # Security scan
hatch run all            # All checks
```

## Package Structure

Generated from `find mcp_common -maxdepth 2 -type d -o -name "*.py" | sort` on 2026-09-05:

### The LLM subsystem moved to oneiric (2026-11-14)

`mcp_common/llm/` is gone. The LLM subsystem — the provider transport
(`OpenAICompatibleProvider`), the chaining layer (`FallbackChain`), the
settings (`LLMSettings` / `ProviderConfig`), and the types — now ships from
`oneiric.adapters.llm`. Plan:
`oneiric/docs/plans/2026-10-11-move-llm-from-mcp-common-to-oneiric.md`.

**Release ordering — this is a hard constraint, not a preference.** The
*published* crackerjack wheel imports `mcp_common.llm`, so:

1. oneiric publishes the version carrying the moved code;
2. crackerjack publishes a version that imports `oneiric.adapters.llm`;
3. session-buddy and mahavishnu publish;
4. **only then** does mcp-common publish.

Two consequences an operator will hit locally:

- `crackerjack run` inside this repo cannot start until step 2 lands: the
  CLI's own import chain reaches `crackerjack/adapters/ai/unified.py`,
  which imports `mcp_common.llm`. The failure is
  `ModuleNotFoundError: No module named 'mcp_common.llm'` at import
  time, not a test failure.
- This repo's `uv.lock` pins the crackerjack version. After crackerjack
  publishes, refresh it: `uv lock --upgrade-package crackerjack`.

Key subpackages (full listing cross-referenced below):

- `mcp_common/auth/` — JWT auth (audit.py excluded from coverage)
- `mcp_common/baseline_tools.py` — Baseline MCP tool surface (excluded from coverage)
- `mcp_common/bootstrap.py` — Server bootstrap helpers
- `mcp_common/cli/` — CLI factory + lifecycle handlers (incl. `register_lifecycle_handlers`)
- `mcp_common/code_graph/` — Code graph analyzer
- `mcp_common/config/` — Layered configuration (`MCPBaseSettings`, `ValidationMixin`)
- `mcp_common/contracts.py` — Shared contracts (excluded from coverage)
- `mcp_common/exceptions.py` — Exception hierarchy
- `mcp_common/fastmcp/` — FastMCP runtime (excluded from coverage)
- `mcp_common/health/` — Health check models + per-feed aggregator
- `mcp_common/interfaces/` — Adapter interface protocols
- `mcp_common/parsing/tree_sitter/` — Tree-sitter parsers
- `mcp_common/profiles/` — Tool profile gating (minimal / standard / full)
- `mcp_common/schemas/` — Shared Pydantic schemas
- `mcp_common/security/` — API key validation + sanitization
- `mcp_common/server/` — Server base + runtime + telemetry + availability
- `mcp_common/testing/` — Test baseline surface
- `mcp_common/tools/` — MCP tools registry (dispatch.py, profiles.py excluded from coverage; mermaid_validator subtree for tree-sitter-backed validation)
- `mcp_common/ui/` — Rich UI panels
- `mcp_common/validation/` — Validators (excluded from coverage)
- `mcp_common/websocket/` — WebSocket server + client + TLS + auth + metrics + protocol

See `find mcp_common -maxdepth 2 -type d -o -name "*.py" | sort` for the full current listing.

**Note:** This library uses standard Python logging - configure as needed for your server.

## Usage Patterns

### Oneiric Adapter Pattern

Adapters in this library follow simple, direct patterns with no framework overhead:

```python
from mcp_common.adapters.http import HTTPClientSettings, HTTPClientAdapter
import logging

logger = logging.getLogger(__name__)


class MyAdapter:
    """Example adapter using Oneiric patterns."""

    def __init__(self, settings: MySettings):
        self.settings = settings
        self._client = None

    async def initialize(self):
        """Initialize resources."""
        # Create client/connections
        logger.info("Resource initialized")

    async def cleanup(self):
        """Cleanup on shutdown."""
        # Close resources
        if self._client:
            await self._client.aclose()
        logger.info("Resource closed")
```

### Key Principles

1. **Direct instantiation** - No dependency injection required, use direct object creation
2. **Standard Python logging** - Use `logging.getLogger(__name__)` for logging
3. **Simple lifecycle** - Implement `initialize()` and `cleanup()` as needed
4. **Type hints everywhere** - Full type coverage for clarity
5. **Settings via constructor** - Pass settings directly during initialization

## Implementation Guidelines

### When Implementing a New Feature

1. **Read relevant documentation** in `docs/` or `README.md` for the specific feature
2. **Reference production code** in `../crackerjack`, `../session-buddy`, or `../fastblocks`
   - For Rich UI: Study `crackerjack/ui/panels.py`
   - For configuration: Study `session-buddy` settings patterns
   - For HTTP clients: Study `examples/weather_server.py`
3. **Implement with type safety** - Full type hints required
4. **Write tests first** (TDD approach, target 90%+ coverage)
5. **Use direct instantiation** - No dependency injection needed
6. **Run quality checks** with `uv run pytest` and linting

**Development Cycle:**

```bash
# 1. Implement feature
vim mcp_common/adapters/my_feature.py

# 2. Write tests
vim tests/test_my_feature.py

# 3. Run tests
uv run pytest tests/test_my_feature.py -v

# 4. Run quality checks
uv run ruff format
uv run ruff check
uv run mypy mcp_common tests

# 5. Run full test suite with coverage
uv run pytest --cov=mcp_common
```

### Settings Pattern

All settings extend `MCPBaseSettings` (which extends Pydantic BaseModel):

```python
from mcp_common.config import MCPBaseSettings
from pydantic import Field


class MyServerSettings(MCPBaseSettings):
    """Server configuration using Oneiric pattern.

    Loads from (priority order):
    1. settings/my-server.yaml
    2. settings/local.yaml (gitignored)
    3. Environment variables MY_SERVER_*
    4. Defaults below
    """

    api_key: str = Field(description="API key")
    timeout: int = Field(default=30, description="Timeout in seconds")


# Load configuration
settings = MyServerSettings.load("my-server")
```

### HTTP Client Usage

Use HTTP client adapters via direct instantiation:

```python
from mcp_common.adapters.http import HTTPClientAdapter, HTTPClientSettings

# Create HTTP client with settings
http_settings = HTTPClientSettings(
    timeout=30,
    max_connections=50,
    retry_attempts=3,
)
http_adapter = HTTPClientAdapter(settings=http_settings)


# Use in tools
@mcp.tool()
async def my_tool():
    # Use the adapter directly
    response = await http_adapter.get("https://api.example.com")
    return response.json()


# Cleanup on shutdown
await http_adapter._cleanup_resources()
```

**Global Instance Pattern:**

```python
# Global instances (initialized in main())
settings: MySettings
http_adapter: HTTPClientAdapter


async def main():
    global settings, http_adapter

    # Initialize settings
    settings = MySettings.load("my-server")

    # Create HTTP adapter
    http_settings = HTTPClientSettings(timeout=settings.timeout)
    http_adapter = HTTPClientAdapter(settings=http_settings)

    # Run server
    try:
        await mcp.run()
    finally:
        await http_adapter._cleanup_resources()
```

### Testing

Tests use standard pytest mocking:

```python
import pytest
from unittest.mock import AsyncMock


@pytest.fixture
def mock_http():
    """Create mock HTTP adapter."""
    mock = AsyncMock()
    mock.get.return_value.json.return_value = {"ok": True}
    return mock


async def test_my_tool(mock_http):
    """Test with mocked HTTP client."""
    # Replace global instance with mock
    global http_adapter
    http_adapter = mock_http

    result = await my_tool()
    assert result["ok"] is True
    mock_http.get.assert_called_once()
```

**Advanced Testing Patterns (v0.6.0):**

The test suite includes three advanced testing approaches:

1. **Property-Based Testing** (20 tests)

   - Uses Hypothesis to generate random inputs
   - Discovers edge cases automatically
   - Tests invariants across thousands of examples
   - Located in: `tests/test_security_*.py`, `tests/test_health.py`

2. **Concurrency Testing** (10 tests)

   - Verifies thread-safety with async/await
   - Tests 100+ concurrent operations
   - Validates no race conditions
   - Located in: `tests/test_concurrency.py`

3. **Performance Testing** (7 tests)

   - Uses pytest-benchmark for measurements
   - Verifies optimization claims
   - Tracks performance regressions
   - Located in: `tests/test_performance_optimizations.py`

## Quality Standards

This project follows **strict quality standards** enforced by test suite and linting:

- **Test Coverage:** 90% line, 80% branch (up from unmeasurable in pre-omit era; ratchet floor matches other Bodai repos)
  - 2054 total tests
  - Property-based testing with Hypothesis
  - Concurrency testing for thread-safety
  - Performance testing for optimization verification
- **Type Safety:** Strict MyPy (`strict = true` in pyproject.toml)
  - Full type hints required for all functions and methods
  - No `Any` types without justification
  - Type stubs (`.pyi`) for external dependencies if needed
- **Code Style:** Ruff with comprehensive rule set (136 enabled rules - see pyproject.toml)
  - Line length: 100 characters
  - Python 3.14+ target
  - Google-style docstrings
- **Security:** Bandit security scanning (no security issues tolerated)
- **Documentation:**
  - Google-style docstrings required for all public APIs
  - Type hints serve as primary documentation for parameters/returns
  - Complex logic requires inline comments explaining "why", not "what"

**Before committing, always run:**

```bash
# Format + lint + type check + test
uv run ruff format && uv run ruff check && uv run mypy mcp_common tests && uv run pytest
```

## Key Documentation Files

- **`README.md`** - **START HERE** - User-facing documentation with quickstart and examples
- **`examples/README.md`** - Complete example server documentation
- **`docs/ARCHITECTURE.md`** - Complete technical design (if exists - check docs/)
- **`docs/MCP_ECOSYSTEM_CRITICAL_AUDIT.md`** - Analysis of 9 production servers that informed design
- **`docs/SECURITY_IMPLEMENTATION.md`** - Security features and patterns
- **`docs/ONEIRIC_CLI_FACTORY_*.md`** - CLI factory documentation and implementation guides

## Common Pitfalls to Avoid

1. **Forgetting to call `.load()`** - Always use `MySettings.load("server-name")` not `MySettings()`
2. **Missing cleanup** - Always cleanup resources in `finally` blocks (HTTP clients, etc.)
3. **Not validating API keys** - Use `get_api_key()` or `get_api_key_secure()` for validation
4. **Hardcoding paths** - Use Path expansion (`~` → home) via MCPBaseSettings
5. **Creating new clients per request** - Use HTTPClientAdapter for connection pooling
6. **Ignoring test coverage** - Must maintain ≥96% line coverage (enforced by CI ratchet at `.coverage-ratchet.json`). Exceptions require an audit memo in `docs/audits/`.
7. **Skipping type hints** - Strict MyPy requires full type coverage
8. **Missing docstrings** - All public APIs need Google-style docstrings
9. **Not using ServerPanels** - Use Rich UI for professional console output

## Implemented Components

Current components as of the current release:

- **CLI factory**: `MCPServerCLIFactory` with lifecycle management (`create_app`, `register_lifecycle_handlers`, `create_handlers`)
- **Settings**: `MCPBaseSettings` with YAML + env var layered configuration
- **HTTP client**: `HTTPClientAdapter` with connection pooling
- **UI panels**: `ServerPanels` Rich UI
- **Security**: API key validation, sanitization, prompt-injection guards
- **Health**: HTTP connectivity + component health probes
- **Exceptions**: `MCPServerError` hierarchy + validation errors
- **Validation**: `ValidationMixin` for Pydantic models
- **WebSocket**: Real-time server + client + TLS
- **Profiles**: minimal / standard / full tool profiles
- **Optional-dep adapters**: auth-audit, FastMCP, mermaid validator, tree-sitter

See CHANGELOG.md for the full version history.

## Working Example

See `examples/weather_server.py` for a complete working MCP server demonstrating:

- HTTPClientAdapter with connection pooling
- MCPBaseSettings with YAML configuration via `.load()`
- ServerPanels for startup UI
- Global instance pattern (no dependency injection)
- FastMCP tool integration (optional)
- Error handling and validation

**Run the example:**

```bash
cd examples
python weather_server.py
```

## Version and Release Information

- **Current Version:** defined in `pyproject.toml` (`[project] version`) — the
  single source of truth (Oneiric-Native - production ready)

See CHANGELOG.md for the full version history.

> **Why this file does not restate the version.** Crackerjack's release audit
> compares a version claim in this file against `pyproject.toml`, and the
> publish flow re-runs that audit *after* the version bump. A claim here is
> therefore stale the moment Crackerjack bumps, so every publish of a repo that
> carries one aborts on the audit and rolls the bump back. Crackerjack's bump
> updates `pyproject.toml` and `CHANGELOG.md`; `mcp_common/_version.py`
> resolves from installed package metadata, so it needs no edit. Nothing
> rewrites this prose file — and should not. Point at `pyproject.toml`
> instead. The other five Bodai repos carry no version claim for the same
> reason.

## External Dependencies and Their Roles

- **pydantic>=2.13.5** - Data validation and settings management (MCPBaseSettings)
- **rich>=15.0.0** - Terminal UI for beautiful console output (ServerPanels)
- **httpx2>=2.13.1** - Async HTTP client used by the MCP client and the health checks
- **pyyaml>=6.0.3** - YAML configuration file parsing
- **fastmcp>=4.0.11** - MCP protocol host for the server and the examples (a required runtime dependency, not optional)

## Development Dependencies

The `dev` dependency group declares four packages; the remaining test and lint
tooling arrives transitively through `crackerjack`:

- **crackerjack>=0.85.0** - Quality gates, and the source of the tooling below
- **pytest-benchmark>=5.3.0** - Performance benchmarking
- **respx>=0.23.1** - HTTP mocking
- **uv-bump>=0.6.0** - Raises dependency minimums in `pyproject.toml` to the latest feasible version

Used by this project's own `[tool.*]` configuration:

- **pytest** - Test framework
- **pytest-asyncio** - Async test support
- **pytest-cov** - Coverage reporting
- **pytest-mock** - Mocking utilities
- **hypothesis** - Property-based testing
- **ruff** - Linting and formatting
- **pyright** - Static type checking
- **bandit** - Security scanning
- **codespell** - Spelling checks
- **creosote** - Dead dependency detection
- **refurb** - FURB rewrite rules
- **complexipy** - Cyclomatic-complexity limits

`session-buddy` is a reference implementation, not a dependency.

<!-- CRACKERJACK INTEGRATION START -->

This project uses crackerjack for Python project management and quality assurance.

For optimal development experience with this crackerjack - enabled project, use these specialized agents:

- **🏗️ crackerjack-architect**: Expert in crackerjack's modular architecture and Python project management patterns. **Use PROACTIVELY** for all feature development, architectural decisions, and ensuring code follows crackerjack standards from the start.

- **🐍 python-pro**: Modern Python development with type hints, async/await patterns, and clean architecture

- **🧪 pytest-hypothesis-specialist**: Advanced testing patterns, property-based testing, and test optimization

- **🧪 crackerjack-test-specialist**: Advanced testing specialist for complex testing scenarios and coverage optimization

- **🏗️ backend-architect**: System design, API architecture, and service integration patterns

- **🔒 security-auditor**: Security analysis, vulnerability detection, and secure coding practices

```bash

Task tool with subagent_type ="crackerjack-architect" for feature planning


Task tool with subagent_type ="python-pro" for code implementation


Task tool with subagent_type ="pytest-hypothesis-specialist" for test development


Task tool with subagent_type ="security-auditor" for security analysis
```

**💡 Pro Tip**: The crackerjack-architect agent automatically ensures code follows crackerjack patterns from the start, eliminating the need for retrofitting and quality fixes.

This project follows crackerjack's clean code philosophy:

- **EVERY LINE OF CODE IS A LIABILITY**: The best code is no code

- **DRY (Don't Repeat Yourself)**: If you write it twice, you're doing it wrong

- **YAGNI (You Ain't Gonna Need It)**: Build only what's needed NOW

- **KISS (Keep It Simple, Stupid)**: Complexity is the enemy of maintainability

- \*\*Cognitive complexity ≤15 \*\*per function (automatically enforced)

- **Coverage ratchet system**: Never decrease coverage, always improve toward 100%

- **Type annotations required**: All functions must have return type hints

- **Security patterns**: No hardcoded paths, proper temp file handling

- **Python 3.14+ modern patterns**: Use `|` unions, pathlib over os.path

```bash
python -m crackerjack
python -m crackerjack -t
python -m crackerjack --ai-agent -t
python -m crackerjack -a patch
```

1. **Plan with crackerjack-architect**: Ensure proper architecture from the start
2. **Implement with python-pro**: Follow modern Python patterns
3. **Test comprehensively**: Use pytest-hypothesis-specialist for robust testing
4. **Run quality checks**: `python -m crackerjack -t` before committing
5. **Security review**: Use security-auditor for final validation

- **Use crackerjack-architect agent proactively** for all significant code changes
- **Never reduce test coverage** - the ratchet system only allows improvements, except via documented audit memo (see `docs/audits/2026-09-05-coverage-ratchet-memo.md` for the canonical example)
- **Follow crackerjack patterns** - the tools will enforce quality automatically
- **Leverage AI agent auto-fixing** - `python -m crackerjack --ai-agent -t` for autonomous quality fixes

______________________________________________________________________

- This project is enhanced by crackerjack's intelligent Python project management.\*

<!-- CRACKERJACK INTEGRATION END -->

## MCP Backend Wiring Discipline (Bodai-wide)

Every Bodai MCP server's `/health` endpoint must aggregate per-feed state
(`healthy | degraded | dead`) and return 503 when any feed is not healthy.
Every registered tool must have a working data feed exposing
`feed.entities_count`, `feed.last_updated_timestamp`, `feed.errors_total`,
`feed.cycles_total`. Every tool registration requires
`tests/integration/test_<tool>_e2e.py` asserting non-empty results.
End-to-end smoke tests in CI must spin up the server and assert non-empty
responses per tool. Monthly Bodai-wide audit cadence.

Canonical rule: `.claude/decisions/mcp-backend-wiring-discipline.md`
(lives in the mahavishnu repo and is cross-referenced for the ecosystem).

When adding any new MCP tool to this repo:

- [ ] Tool registration includes `tests/integration/test_<tool>_e2e.py`.
- [ ] Data feed exposes the four mandatory metrics.
- [ ] `/health` aggregator includes this feed's state.
- [ ] CI smoke test calls this tool and asserts non-empty response.

# Worktree location preference (per-repo)

Inherit the user-level convention from `~/.claude/CLAUDE.md`. The canonical path for this repo is:

```
~/.local/state/mahavishnu/worktrees/<basename-of-cwd>/
```

The superpowers `using-git-worktrees` skill reads this block before its hard-coded project-local default, so the XDG path wins.
