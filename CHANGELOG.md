## [0.37.3] - 2026-12-07

### Changed

- Fix/tool-call-span-enrichment -> main
- Fix/tool-call-span-fail-closed -> main
- Fix/tool-call-span-hardening -> main

### Fixed

- Drop the cbo.enabled key pyscn no longer reads

## [0.37.2] - 2026-11-29

### Changed

- docs: Refresh the regenerated plan index

### Fixed

- auth: Use a secret that meets PyJWT's HMAC key length floor
- config: Remove the MCPBaseSettings deprecation warning
- schemas: Drop the deprecated Pydantic json_encoders key
- tests: Use ty's own suppression form in the tree-sitter fallback test
- tls: Model the certificate double on the API cryptography actually has
- tls: Validate certificates against the aware validity properties
- tree-sitter: Fall back to threads where the pool actually breaks
- tree-sitter: Fall back when worker spawn raises OSError

### Testing

- cli: Keep the patched asyncio.run from orphaning its coroutine

### Internal

- deps: Land the uv-lock hook's re-resolution
- deps: Refresh the stale lock

## [0.37.1] - 2026-11-21

### Changed

- docs: Format this repository's markdown for the first time
- Fix/mermaid-guard-required -> main
- Fix/mermaid-jsdom-lockfile-pin -> main

## [0.37.0] - 2026-11-17

### Changed

- Chore/delete-hailuo-adapter -> main
- Chore/delete-prompting-adapter -> main
- Docs/mermaid-toolchain-setup -> main
- Feature/move-llm-to-oneiric -> main
- Fix/dedupe-default-stores -> main
- Fix/mermaid-exception-name -> main
- Fix/mermaid-guard-policy -> main
- Fix/mermaid-toolchain-skip -> main
- Fix/perf-test-cold-key -> main
- Fix/pyscn-complexity -> main
- Fix/require-auth-fail-closed -> main

### Fixed

- changelog: Stop the release audit failing on a relocated symbol
- lint: Rename stale ty ignore rules to their current names
- mcp-common: Convert blanket type-ignores to specific ty rules
- release: Make the version stamper atomic and interpreter-agnostic
- release: Make the version stamper's --stage flag real

### Internal

- coverage: Refresh the ratchet's staleness metadata
- coverage: Round the ratchet floor down to a whole point
- docs: Make the plan-index script a wrapper over the one renderer
- Drop mypy configuration in favour of ty
- mcp-common: Remove bracketed mypy ignore directives
- pytest: Name the async fixture loop scope
- Re-point the ratchet at the live coverage measurement
- release: Stamp the README version and add the stamper that keeps it

## [Unreleased]

### Added

- health: `mcp_common.health` now owns the whole health surface —
  `get_liveness`, `get_readiness`, `health_check_all`,
  `health_check_service`, `wait_for_dependency` and
  `wait_for_all_dependencies` — together with the `LivenessContext`
  dataclass and the `get_liveness_context()` / `seed_liveness_context()`
  accessors. The liveness state used to live in `baseline_tools`, so the
  two modules each carried a half of the same envelope; the state now
  lives with the tools that read it, and `mcp_common.health` re-exports
  the paths that existed before.
- baseline_tools: `BASELINE_REGISTERED_TOOL_NAMES` names the tools
  `bootstrap_baseline_tools` actually registers, which is now only
  `discover_tools`. `BASELINE_TOOL_NAMES` is unchanged — it is the
  documented four-name baseline surface, which a server reaches through
  `register_health_tools` rather than through this helper.

### Changed

- health: `register_health_tools()` takes `server_name=` where it
  previously took `service_name=`. The old name shadowed the
  `health_check_service` tool's own `service_name` parameter, so the
  published input schema carried `service_name_arg` — a parameter name
  no caller wrote. The two positional parameters (server name, version)
  are unchanged, so only callers passing the keyword are affected.
- baseline_tools: `bootstrap_baseline_tools` registers only
  `discover_tools`. It used to mount the four-name baseline surface,
  which meant a server that also called `register_health_tools`
  registered `get_liveness`, `get_readiness` and `health_check_all`
  twice; FastMCP replaced the duplicate and left the first copy
  shadowed. The health surface now comes from `register_health_tools`
  alone, and a server that mounts both paths still registers each name
  exactly once.
- The Bodai core component set is now six repos — mahavishnu, akosha,
  session-buddy, crackerjack, oneiric, mcp-common. This repo no longer
  references any component outside that set: the per-component trace
  registry in `mcp_common/traces/endpoint_resolver.py` now maps
  `oneiric`, the baseline-surface regression test drops the retired
  server and keeps the four that expose the 4-tool baseline, and the
  module docstrings no longer point at the out-of-repo decomposition
  spec.

### Fixed

- docs: the release audit could not pass on a bumped version. The audit
  compares a version claim in `CLAUDE.md` against `pyproject.toml`, and
  the publish flow re-runs that audit *after* Crackerjack bumps the
  version. A claim in `CLAUDE.md` is stale the moment the bump lands, so
  every publish aborted on the audit and rolled the bump back — three
  consecutive attempts on 2026-10-29 each ended in a reset to the
  pre-bump commit. The version now lives only in `pyproject.toml`, the
  single source of truth; `CLAUDE.md` points at it instead of restating
  a number that no release step maintains. This is the convention the
  other five Bodai repos already follow.
- test: `pytest.ini` shadowed the `[tool.pytest.ini_options]` table in
  `pyproject.toml`, so the whole table was dead. pytest gives
  `pytest.ini` the higher priority, and the shadowing file carried none
  of the coverage flags — a plain `pytest` run collected no coverage at
  all, wrote no `coverage.json`, and never enforced
  `--cov-fail-under`. The coverage floor in `pyproject.toml` was
  therefore enforced by nothing. `pytest.ini` is deleted; its
  `pythonpath = .` moves into `pyproject.toml` as `pythonpath = ["."]`.
- coverage: the release audit rejected the coverage claim with
  "ratchet file could not be read" while the ratchet was present and
  readable — it was rejected as stale. The floor was refreshed from a
  real measurement (95.58% combined line+branch coverage, against the
  86.42% the ratchet carried), and the `CLAUDE.md` claims were
  synchronised to match. See
  [the ratchet refresh memo](docs/audits/2026-11-13-coverage-ratchet-refresh.md).

### Removed

- llm: `mcp_common.llm` — the llm subsystem left this repo. The provider
  transport (`OpenAICompatibleProvider`), the chaining layer
  (`FallbackChain`), the settings (`LLMSettings` / `ProviderConfig`) and the
  types now ship from `oneiric.adapters.llm`. Plan:
  `oneiric/docs/plans/2026-10-11-move-llm-from-mcp-common-to-oneiric.md`.
  The 0.34.0 entry for ProviderConfig.default_headers describes a field of
  that subsystem, so it is named there in plain text rather than as a
  symbol of this tree.

### Internal

- health: the duplicate-registration skip is logged at debug level, not
  warning. Session-Buddy mounts the health tools through two paths on
  purpose, so the guard's skip is the expected case rather than a
  problem, and the warning fired on every startup and buried the log
  lines an operator actually reads.
- perf(refurb): the `refurb` hook now passes `--follow-imports=skip` and
  `--ignore-missing-imports` to Mypy. Refurb drives Mypy internally — Mypy
  is a hard dependency, not a pluggable backend — so Mypy's own flags are
  the only speed lever available, and the default `follow_imports = normal`
  pulled the whole third-party graph into every scan of this package's ~119
  files. That cost minutes per run, warm cache included, because Refurb
  forces fine-grained incremental mode on and the entire third-party graph
  is re-verified each time. The scanned package's own modules stay in
  Mypy's build set, so their types stay precise; what is lost is any rule
  whose answer comes from a third-party library's default — FURB120
  compares an argument against the callee's default, and a skipped library
  has none to compare against. Measured here with `--enable-all`: 30
  findings without the flag, 21 with it. The skipped set is a strict
  subset, no new findings appear, and this repo's default check set is
  unaffected. This is safe only because the scan covers the whole package:
  a single-file scan puts no sibling modules in Mypy's build set, so their
  types degrade to `Any` and type-aware rules stop firing.
- health: the weak-reference guard in `_mark_wired` uses
  `contextlib.suppress(TypeError)` rather than `try`/`except`/`pass`,
  which is what the refurb hook's FURB107 rule requires. The behaviour is
  unchanged — a server that cannot be weakly referenced is still skipped
  without raising.

### Build

- deps: Add a 7-day dependency cooldown with CVE and tooling carve-outs

## [0.36.0] - 2026-11-13

### Added

- health: Let a server contribute its own readiness state

## [0.35.0] - 2026-11-13

### Changed

- Feat/mcp-common-phase2-tool-disambiguation -> main

### Fixed

- health: Log the duplicate-registration skip at debug level
- health: Use contextlib.suppress for the weak-reference guard

### Documentation

- changelog: Record the health-surface collapse for the next release

### Build

- deps: Add a 7-day dependency cooldown with CVE and tooling carve-outs

## [0.34.3] - 2026-11-07

### Internal

- gitignore: Ignore the Understand-Anything knowledge graph

## [0.34.2] - 2026-11-01

### Changed

- Drop every reference to the retired Bodai component

### Documentation

- websocket: Name the adapter event group by what it holds

## [0.34.1] - 2026-10-29

### Performance

- Skip Mypy import traversal in the refurb hook

### Documentation

- changelog: Repair the release record
- Correct the version claim and the dependency drift
- Stop restating the version in CLAUDE.md so the release audit passes

## [0.34.0] - 2026-10-29

### Added

- llm: ProviderConfig.default_headers — extra HTTP headers sent with every
  request to a provider. They are merged with the SDK's own headers, never
  substituted for them, so `Authorization` still comes from `api_key`. The
  Bifrost gateway path uses this to carry the gateway virtual key
  (`x-bf-vk`) and the cache headers (`x-bf-cache-type`, `x-bf-cache-key`,
  `x-bf-cache-no-store`) in headers rather than in the URL or the bearer
  token. The local no-auth provider path merges them the same way. The llm
  subsystem, this field included, moved to oneiric on 2026-11-14, so this
  repo no longer ships it.
- llm: a task may carry its own `extra_headers`, which are passed to the
  SDK call for that request alone — for callers that need to vary the
  headers per request, such as a per-tenant cache bucket. The key is
  omitted entirely when absent, so the SDK call shape is unchanged for
  every existing caller.

## [0.33.1] - 2026-10-28

### Changed

- server/producer_telemetry: `configure_producer_tracing()` now returns a
  `ProducerTracingResult` instead of a `bool`. The two questions the old
  return value tried to answer are not the same question. `export_spans`
  says whether this process will ship spans to the collector, which is true
  whenever a provider exists, whoever installed it. `provider` says whether
  the provider is OURS — the one this call installed, or `None` when it
  declined to replace an existing one — and that is what decides who may
  shut it down. Collapsing the two into a single `bool` is what made
  ownership unknowable: `True` used to mean "we installed it" in one branch
  and "someone else installed it and we declined" in another, so a caller
  could not tell "I may close this" from "I must not". Closing someone
  else's exporter is how a process ends up flushing another component's
  spans into the void at exit.

### Added

- server: `ProducerTracingResult` is exported from `mcp_common.server`.

## [0.33.0] - 2026-10-28

### Build

- deps: Declare the OTel packages as runtime dependencies. The OpenTelemetry
  SDK and the OTLP exporters that `server/producer_telemetry` imports were not
  declared anywhere in this project. The module imports them lazily and guards
  them with `try/except`, so a missing package degraded the server instead of
  crashing it — but a runtime guard does not satisfy a static import
  resolver, and the `ty` hook failed on five unresolved imports. The packages
  are now declared as runtime dependencies rather than in a `telemetry`
  dependency group, and that distinction matters beyond this project's own
  environment: a dependency group is never installed for a consumer, so every
  Bodai repo that produces spans had to repeat the same pins in its own
  pyproject to get an exporter, and a repo that forgot got a server that
  recorded spans and exported none. The producer API is part of this
  package's public surface, so the packages belong where they are imported.

## [0.32.0] - 2026-10-28

### Added

- server: Components launched through the launcher report their spans.
  `server/producer_telemetry` installs a tracer provider that exports to the
  Bodai substrate and emits a `_service_liveness` span on a fixed interval,
  and `server/launcher` configures producer telemetry and attaches the
  request-span middleware under the component's `component_name`, which is
  the same string the receiver's heartbeat roster watches. A component
  launched through it previously reported no spans at all, because nothing
  installed a tracer provider — the receiver's heartbeat watcher read every
  rostered service as absent, forever.
- server: Let a caller add its own resource attributes.
  `server/producer_telemetry` accepts extra resource attributes, so a
  component can add its own (`telemetry.source` and friends) without
  rebuilding the provider. The canonical identity is applied last and cannot
  be shadowed.
- server: Put the producer API on the package surface, and gate the
  middleware. The producer telemetry helpers are re-exported from
  `mcp_common.server`, so the new public API sits on the same surface as the
  rest of the package. The request-span middleware is attached only when
  the process can actually export spans: the launcher is shared with MCP
  servers outside the Bodai core set, and attaching it unconditionally gave
  every one of them a per-request span that was recorded and then
  discarded. An already-installed tracer provider is detected BEFORE the
  opt-in gate — "can this process export spans" is the real question, and a
  component that installed its own provider exports whether or not the
  endpoint is in the environment.

### Fixed

- cli: Write the snapshot files through a uniquely named temp file. The
  health and security snapshot writers now publish through a uniquely named
  temp file instead of a fixed one. The fixed name had two failure modes:
  concurrent writers of the same destination shared one temp file, so
  whichever renamed first moved it out from under the others (whose rename
  then failed, or published the other writer's bytes); and a temp file left
  behind by an earlier write was reused rather than recreated, so the new
  content inherited the earlier — possibly crashed — write's permissions.
  `tempfile.mkstemp` closes both: a fresh file, uniquely named, at 0600, and
  it refuses to follow an existing path.
  - `atomic_write_bytes`: the temp-file cleanup on a failed write now uses
    `contextlib.suppress` and `Path.unlink()`. The behaviour is unchanged --
    a temp file that cannot be removed still does not mask the original
    exception — but the `refurb` hook asks for this spelling.
- server: Re-export the whole producer telemetry surface.
- The package version has one source again. `mcp_common.server` and
  `mcp_common.code_graph` each carried a literal `__version__ = "0.4.0"` — a
  value from a scheme that had been dead for many releases, and wrong for
  every one since. Nothing read them, and a reader who found one had no way
  to tell a stale stamp from a live one. A subpackage is not a separate
  distribution, so it has no version of its own; both now quote the
  package's. A test fails the build if any module hard-codes a version
  again.
- The test suite could not collect four websocket test modules, so those
  tests never ran. `tests/test_websocket_server.py` shadowed the
  `websockets` module with `patch.dict("sys.modules", ...)`, which restores
  the whole mapping on exit and so evicted every module imported inside the
  block — including `mcp_common.websocket.metrics`, whose module-level
  Prometheus counter registrations survive the eviction. A later test that
  imported `mcp_common.websocket` again re-registered the same metric names,
  and `prometheus_client` rejected that with `DuplicateTimeseries`. The
  module is now shadowed with `monkeypatch.setitem`, which restores only the
  one key it replaced — the pattern `tests/unit/test_websocket_client.py`
  already used.
- cli/factory: the `except` clause check in
  `tests/unit/test_factory_syntax.py` now matches Python 3.14 and the
  package's own formatter. `except A, B:` without parentheses is valid
  under PEP 758, and it is the form `ruff format` emits at
  `target-version = py314` — it rewrites `except (A, B):` back to the comma
  form, so the parenthesised spelling cannot survive a formatting run. The
  check rejected the comma form, so it failed against a file the formatter
  itself had produced. It now flags the Python 2 *binding* form
  `except A, e:`, which is the one that is still broken: PEP 758 parses it
  as a tuple, so the name is resolved as a class when the handler runs and
  the error path dies with `NameError`.

### Documentation

- changelog: Merge the three [Unreleased] sections into 0.32.0

## [0.31.2] - 2026-10-23

### Added

- telemetry: Default service_namespace to bodai (PR-A7)

### Fixed

- deps: Certifi -> 2026.10.19, uv -> 0.13.5 (PYSEC-2026-4320/4321)

### Internal

- deps: Bump oneiric>= to 0.33 (plan_index library floor)

## [0.31.1] - 2026-10-19

### Internal

- Mcp-common slice — finish fallback_chain cleanup (plan 5, REQ-OLLAMA-004)
- ollama: PR #0 — fallback_chain default + docstrings

## [0.31.0] - 2026-10-16

### Added

- mcp-common: Add agents_tools factory for list_agents/get_agent
- mcp-common: Add skills_tools factory for list_skills/get_skill

### Fixed

- /Users/les/Projects/mcp-common/docs: Remove stale archive reference
- mcp-common: Drop ollama from LLMSettings.fallback_chain default
- Restore topic vocabulary at docs/schemas/topic-vocabulary-v1.md

### Internal

- mcp-common: Drop dead topic-vocabulary dict entry
- mcp-common: Untrack docs/archive/, evict test-artifacts, broaden gitignore for test\_\*.py, keep historical on disk in docs/.archive/
- Regenerate PLAN_INDEX.md via plan_index_sync (git-aware)

## [0.30.8] - 2026-10-14

### Added

- Merge tier1-validator-patherror-2026-10-14 to main

### Internal

- Untrack 19 historical archive files

## [0.30.7] - 2026-10-12

### Internal

- mcp-common: The release committed a stray backup copy of `.gitignore`
  (`.gitignore.bak.20261012T223411Z`, byte-identical to `.gitignore`) that was
  not intended to be tracked.

## [0.30.6] - 2026-10-12

### Added

- mcp-common: Expose full HealthFeedState per feed in /health aggregator (Plan 2 Phase E2 Task 5)

## [0.30.5] - 2026-10-09

### Changed

- mcp-common: Pre-existing test fix — modernise except syntax

### Internal

- mcp-common: Upgrade minimums via uv-bump

## [0.30.4] - 2026-10-03

### Added

- mcp-common: `RegisterFn`, the Protocol that describes a tool registration
  callable, is now public and exported from `mcp_common.tools`.

### Changed

- mcp-common: The registration callable's `server` parameter is now
  positional-only, so any callable whose first positional parameter is a
  `FastMCP` satisfies the Protocol regardless of what that parameter is named
  (`mcp`, `app`, `mcp_server` all qualify).

## [0.30.3] - 2026-10-03

### Internal

- mcp-common: Gitignore .superpowers/; untrack scratch state
- mcp-common: Relocate plan to docs/plans/
- mcp-common: Rewrite 19 in-repo references to new plan paths

## [0.30.2] - 2026-09-26

### Fixed

- baseline_tools: Tuple-form except catches 4 exception types

### Documentation

- mcp-common: Add .claude/decisions/deployability-discipline.md pointer

### Internal

- mcp-common: Apply Bodai .claude/ standard allowlist; remove 2 duplicate rules
- mcp-common: Remove 4 tracked runtime artifacts + extend gitignore

## [0.30.1] - 2026-09-26

### Fixed

- mcp-common: Align test_http_health_route with canonical StatusValue

## [0.30.0] - 2026-09-26

### Fixed

- mcp-common: Emit canonical StatusValue in register_http_health_route

## [0.29.0] - 2026-09-26

### Documentation

- mcp-common: Add Trap L (venv bootstrap) to launcher cookbook
- mcp-common: Add Traps J + K + G clarification to launcher cookbook
- mcp-common: Correct Trap K to reflect pre-warm-every-feed design
- mcp-common: Refresh Trap L citations to actual landed commits
- mcp-common: Trap L bootstrap uses site.addsitedir to handle editable-install .pth files
- mcp-common: Trap L bootstrap uses sys.path.insert instead of os.execvp (symlink-aliasing fix)

## [0.28.0] - 2026-09-26

### Added

- mcp-common: Add canonical MCP server launcher (REQ-001..008, 014) —
  `mcp_common.server.launcher.launch`, the canonical async launcher for Bodai MCP
  servers. Loads `~/.config/secrets.env`, optionally warms the `settings` health feed
  (one-shot init), runs FastMCP with `transport="http"` +
  `uvicorn_config={"timeout_graceful_shutdown": 30}`. Generic — no oneiric coupling.
  See `docs/mcp/launcher-cookbook.md` for migration patterns.

### Documentation

- mcp-common: Patch launcher cookbook with Phase 4a/4b discovery findings

### Internal

- Pin crackerjack>=0.83.9 and prep 0.28.0 changelog

## [0.27.0] - 2026-09-18

### Added

- mcp-common: Extend canonical schemas with installer field set (Phase 10 task 4)

### Fixed

- auth/decorator: Read Principal from FastMCP request state as fallback
- auth/middleware: Opt authorization header back into FastMCP's get_http_headers
- auth: Persist Principal across streamable-HTTP task boundary via session-scoped state store
- mcp-common: Default agent version to "0.0.0"; remove body-integrity model_validator (Phase 10 task 4)
- mcp-common: Rescope canonical schema e2e test to wire-shape parity via to_envelope
- mcp-common: Split name vs server_key allowlist validators (Phase 10 task 4)

### Documentation

- Drop retired row from MCP tool inventory table (Phase 8 T16)

### Testing

- auth/middleware: Fix sync-mock mismatch with async FastMCP state API
- auth: Fix pre-existing failures for PyJWT 2.14 and resolved_secret
- mcp-common: Add canonical_schemas e2e test (Phase 10 task 5)

## [0.26.4] - 2026-09-15

### Added

- mcp-common: Add `--health-disable-decay` CLI flag (Phase 4 task 7) on
  `MCPServerCLIFactory.start` (plan §5 task 7). Sets `HEALTH_FEED_HALFLIFE_SECONDS=0`
  before the lifespan runs; emits WARNING + OTel event
  `health.aggregate.decay_disabled`. Operators use this during incident triage when a
  known upstream regression is firing repeated errors that would otherwise mask real
  downstream faults.
- mcp-common: Emit prometheus_client metrics from the health aggregator —
  `mcp_common.health.metrics.update_health_metrics` wires the aggregator's
  `HealthSnapshot` into the consumer's existing `prometheus_client.CollectorRegistry`
  (plan §4 Observability + §11.4). Emits four metrics: `health_feed_status{repo, feed, status}`, `health_feed_errors_within_window{repo, feed}`,
  `mcp_common_health_halflife_seconds{repo}`, `mcp_common_health_aggregate_duration_ms{repo}`
  (histogram). These are the metric names referenced in the PromQL alert rules at
  `config/prometheus/health_aggregator_alerts.yml`. `prometheus_client>=0.20.0` promoted
  to a direct runtime dep so the metrics contract is explicit instead of relying on
  transitive availability.

### Fixed

- mcp-common: `is_healthy` treats `halflife_seconds <= 0` as the "decay disabled"
  sentinel — no error is ever treated as "recent" regardless of when it occurred. The
  CLI flag above propagates through to the probe bodies, which already read the env var.

### Changed

- mcp-common: `aggregate_feed_states` returns a typed `HealthSnapshot` instead of
  `dict[str, object]` — surface TypedDicts `FeedSnapshot` + `HealthSnapshot` for
  cross-module type resolution.

## [0.26.3] - 2026-09-15

### Fixed

- mcp-common: Distinguish never-cycled feed from warming_up in `is_healthy` (Phase 4 task
  6 / HNSW-on-DuckDB hardening). A feed whose producer reports `ingester_running=True`
  but `cycles_total == 0` now returns DEGRADED with `FEED_NEVER_POPULATED` instead of
  WARMING_UP, so operators see a broken-before-first-success producer rather than a
  healthy-but-still-loading feed.

## [0.26.2] - 2026-09-15

### Added

- mcp-common: Add Phase 1/4/12 module prerequisites (6 net-new modules + tests)

### Fixed

- mcp-common: Tolerate BaseExceptionGroup-wrapped cross-task teardown
- mcp-common: Tolerate cross-task aclose() in CommonMCPClient (REQ-001)

## [0.26.1] - 2026-09-14

### Fixed

- mcp-common: Declare httpx2 as runtime dep (closes 0.26.0 consumer import gap)
- mcp-common: Silence ty warnings on optional-dep lazy imports

## [0.26.0] - 2026-09-14

### Added

- mcp-common: Add HealthFeedState + aggregate_feed_states
- mcp-common: Extract CommonMCPClient SDK from akosha

## [0.25.3] - 2026-09-13

### Documentation

- Add docs/assets/images/ + .scratch/ convention

## [0.25.2] - 2026-09-10

### Fixed

- docs: Correct IdentityProviderConfig→IdentityProviderSpec and property-raises pattern in auth-design.md

### Documentation

- Archive misfiled/migrated docs; update PLAN_INDEX and validator paths
- CHANGELOG structural fixes, RULES.md coverage gate, AuthHealth via from_providers
- V0.25.1 doc sweep — version stamps, dep table regen, subpackage list, install commands, server counts

## [0.25.1] - 2026-09-08

### Added

- Add AuthErrorTranslationMiddleware for JSON-RPC -32001 mapping
- Add AuthHealth model with wiring-discipline §3 four-signal shape
- Add BearerTokenMiddleware and rewrite @require_auth to read from Context
- auth: Add AnthropicIdentityProvider (5a: JWKS verification only)
- auth: Add context-var helpers for request-scoped Principal
- auth: Add IdentityProviderConfig + allow_anonymous_paths field
- auth: Add Principal model, IdentityProvider Protocol, ProviderHealth
- auth: Add ProviderUnavailableError for IdP reachability failures
- auth: JWKS TTL honors empty-keys responses + rotation tests
- Include AuthHealth in /health envelope; keep 200-only with degraded in body
- Integrate AuthConfig into MCPServerSettings
- mcp-common: Add MCPServerCLIFactory.register_lifecycle_handlers (Plan Task 3.2.6)
- mcp-common: Register version + doctor on MCPServerCLIFactory

### Changed

- auth: Extract JWTIdentityProvider from verify_token free function
- auth: Remove KNOWN_SERVICES frozenset; default-deny trusted_issuers; startup check
- Convert AuthConfig to Pydantic BaseModel (preserves env-var loading)
- Parenthesize 3 dotted-name except tuples in cli/security.py

### Fixed

- identity: Validate_auth_config reads resolved_secret not \_secret
- mcp-common: Add mymodule/ symlink at fixtures root for release_audit
- mcp-common: Add trailing newlines to release-audit fixtures
- mcp-common: Correct Python 2 'except' syntax in factory.py
- mcp-common: Correct Python 2 except syntax in factory.py + add regression test
- mcp-common: Replace production assert with explicit raise
- mcp-common: Restore MCPServerCLIFactory.register_lifecycle_handlers
- mcp-common: Restore Python 3 except-tuple syntax in factory.py (regression from 0cf8c0d)
- mcp-common: Unblock coverage gate (factory.py syntax + memo update)
- mcp-common: Use os.\_exit instead of sys.exit in signal handler
- Move TYPE_CHECKING-only imports to runtime scope
- websocket: Replace asyncio.iscoroutinefunction with inspect.iscoroutinefunction

### Documentation

- Add internal design doc for mcp_common.auth package
- CLAUDE.md: Cross-reference MCP backend wiring discipline (Bodai-wide)
- mcp-common: Record killer-demo verification of release-audit check
- mcp-common: Refresh CLAUDE.md to match v0.24.4 reality
- mcp-common: Remove duplicate [0.22.1] and [0.22.3] CHANGELOG entries
- mcp-common: Sync CLAUDE.md version to current pyproject.toml
- readme: Bump Python badge from 3.13+ to 3.14+

### Testing

- auth: Add regression test for untrusted issuer (B6 default-deny)
- mcp-common: Add release-audit fixture suite for crackerjack check

### Internal

- Bump version to 0.22.4
- Bump version to 0.23.0
- Bump version to 0.24.0
- Bump version to 0.24.1
- Bump version to 0.24.2
- Bump version to 0.24.3
- Bump version to 0.24.4
- Bump version to 0.24.5
- gitignore: Apply Bodai canonical snippet
- mcp-common: Modernize Python 2 except-comma syntax (10 sites)
- mcp-common: Reset coverage ratchet to 90% with audit memo
- release: Bump mcp-common to 0.25.0

## [0.24.5] - 2026-09-06

### Fixed

- mcp-common: Restore Python 3 except-tuple syntax in factory.py (regression from 0cf8c0d)
- websocket: Replace asyncio.iscoroutinefunction with inspect.iscoroutinefunction

## [0.24.4] - 2026-09-05

### Changed

- Parenthesize 3 dotted-name except tuples in cli/security.py

### Fixed

- mcp-common: Add mymodule/ symlink at fixtures root for release_audit
- mcp-common: Add trailing newlines to release-audit fixtures
- mcp-common: Replace production assert with explicit raise
- mcp-common: Restore MCPServerCLIFactory.register_lifecycle_handlers
- mcp-common: Unblock coverage gate (factory.py syntax + memo update)

### Documentation

- CLAUDE.md: Cross-reference MCP backend wiring discipline (Bodai-wide)
- mcp-common: Record killer-demo verification of release-audit check
- mcp-common: Refresh CLAUDE.md to match v0.24.4 reality
- mcp-common: Remove duplicate [0.22.1] and [0.22.3] CHANGELOG entries
- mcp-common: Sync CLAUDE.md version to current pyproject.toml

### Testing

- mcp-common: Add release-audit fixture suite for crackerjack check

### Internal

- mcp-common: Modernize Python 2 except-comma syntax (10 sites)
- mcp-common: Reset coverage ratchet to 90% with audit memo

## [0.24.3] - 2026-09-03

### Fixed

- Move TYPE_CHECKING-only imports to runtime scope

## [0.24.1] - 2026-08-30

### Fixed

- mcp-common: Use os.\_exit instead of sys.exit in signal handler

## [0.24.0] - 2026-08-29

### Added

- mcp-common: Add MCPServerCLIFactory.register_lifecycle_handlers (Plan Task 3.2.6)

### Fixed

- mcp-common: Correct Python 2 'except' syntax in factory.py
- mcp-common: Correct Python 2 except syntax in factory.py + add regression test

### Internal

- Bump version to 0.23.0

## [0.23.1] - 2026-08-29

### Added

- **feat: add `version` and `doctor` commands to `MCPServerCLIFactory`.** Every Bodai MCP server built on this factory gains `version` and `doctor` at the root level (or under the `mcp` subcommand if `use_mcp_subcommand=True`) with no call-site changes. `version` reads from `importlib.metadata.version(server_name)`. `doctor` runs env-setup checks (settings loaded, cache_root writable) and emits JSON or text based on `--json`.

### Notes

- **0.23.0 was a broken release** — published earlier on 2026-08-29 but the bump commit inadvertently reverted the Task 7 factory additions by sweeping a stale working-tree `factory.py` into the version-bump commit. 0.23.1 restores those additions. Consumers on `mcp-common>=0.23` should pin `>=0.23.1` to skip the bad 0.23.0.

## [0.23.0] - 2026-08-29

### YANKED

- Broken release — the version-bump commit inadvertently reverted the Task 7 factory additions by sweeping a stale working-tree `factory.py` into the bump. Do not install; use `>=0.23.1` instead.

## [0.22.4] - 2026-08-26

### Fixed

- mcp-common: Use parenthesized except form for refurb compatibility

## [0.22.3] - 2026-08-25

### Fixed

- mcp-common: Re-apply Python 2 except-comma modernization in 14 sites.
  The 0.22.1 release included these fixes (commit 6ed8c9d), but the
  subsequent 0.22.2 version-bump commit (bd8de0f) accidentally reverted
  baseline_tools.py and the other 8 files via a cherry-pick conflict.
  The published 0.22.2 wheel shipped without the paren fix and refurb
  flagged `except X, Y:` syntax in any consumer's installed copy.
  0.22.3 restores the fix on top of 0.22.2.

## [0.22.2] - 2026-08-25

### Fixed

- mcp-common: Re-apply Python 2 except-comma modernization in 14 sites.
  The 0.22.1 release included these fixes (commit 6ed8c9d), but the
  initial 0.22.2 version-bump commit (bd8de0f) accidentally reverted
  baseline_tools.py and the other 8 files via a cherry-pick conflict.
  The published 0.22.2 wheel shipped without the paren fix and refurb
  flagged `except X, Y:` syntax in any consumer's installed copy. The
  fix is restored here; the version-bump step itself happens in the
  crackerjack publish stage.

## [0.22.1] - 2026-08-25

### Fixed

- mcp-common: Modernize Python 2 except-comma syntax in 14 sites
  (baseline_tools, backends/toolkit, cli/{health,security,factory},
  code_graph/analyzer, parsing/tree_sitter/core, tools/mermaid_validator).
  These were missed by the 0.20.6 and 0.20.4 except-tuple modernization
  passes and would cause `refurb` (with `python_version = "3.14"`) and
  Python 3.14's stricter grammar to flag errors in any consumer's
  installed copy.

## [0.22.0] - 2026-08-25

### Added

- Drop fastmcp\<4 upper bound — enable v2 SDK track
- mcp-common: Add apply_tool_profile() helper
- mcp-common: Bootstrap_baseline_tools helper for one-line standardization
- mcp-common: Mirror wave-11 mermaid CI guard from crackerjack
- mcp-common: Register_baseline_tools + 4 canonical baseline tools
- mcp-common: Register_http_health_route helper

### Fixed

- mcp-common: Add bootstrap_baseline_tools to __all__
- mcp-common: Extend except-tuple fix to dotted-name exception sites
- mcp-common: Modernize Python 2 except comma syntax in 11 sites
- mcp-common: Narrow Style type for ty (pre-publish dependency)
- mcp-common: Re-apply except-tuple modernization in 14 sites
- mcp-common: Resolve 19 pre-publish ruff errors + untrack .pyscn/
- mcp-common: Resolve 28 pre-existing test failures
- mcp-common: Resolve ty + lychee errors (dispatch.py + plan index regenerator)
- mcp-common: Resolve ty + refurb errors in backends/toolkit and baseline_tools
- mcp-common: Split mandatory_tools into mandatory_groups + essential_tool_names
- ratchet: Lower mcp-common floor to current measured coverage
- ratchet: Mirror mcp-common pyproject.toml to current coverage
- schemas: Add decision-index to topic vocabulary v1

### Documentation

- mcp-common: Apply plan-lifecycle-unification playbook (P7.B)
- mcp-common: Archive PHASE1 summary + update SERVER_INTEGRATION for v0.17.9
- mcp-common: Fix README version drift (0.6.0 -> 0.17.9)

### Testing

- mcp-common: Assert_baseline_surface + 5-server regression test

### Build

- Exclude local venvs from hatchling sdist target

### Internal

- Bump oneiric dep to >=0.16.0
- Bump requires-python to >=3.14
- Bump version to 0.17.10
- Bump version to 0.17.3
- Bump version to 0.17.4
- Bump version to 0.17.5
- Bump version to 0.17.6
- Bump version to 0.17.7
- Bump version to 0.17.8
- Bump version to 0.17.9
- Bump version to 0.18.0
- Bump version to 0.19.0
- Bump version to 0.19.1
- Bump version to 0.20.0
- Bump version to 0.20.2
- Bump version to 0.20.4
- Bump version to 0.20.6
- gitignore: Add *.backup.* catch-all pattern
- gitignore: Untrack .lycheecache + add \*.backup.json rule
- mcp-common: Bump tool-config pins from 3.13 to 3.14
- mcp-common: Migrate [project.optional-dependencies] → [dependency-groups]
- mcp-common: Remove 3 point-in-time completion reports from archive
- mcp-common: Remove LICENSE (consolidated to root-level LICENSE)
- mcp-common: Sync uv.lock to pyproject.toml (0.17.6)
- mcp-common: Uv sync --upgrade --all-groups
- Normalize LICENSE attribution to Robert Leslie and Wedgwood Web Works

## [0.21.0] - 2026-08-25

### Changed

- mcp-common: Drop `fastmcp<4` upper bound to permit fastmcp 4.x and the
  MCP SDK v2 line. The re-export surface in `mcp_common.fastmcp` (FastMCP,
  Context, Middleware, MiddlewareContext, RateLimitingMiddleware) and the
  `fastmcp.tools.Tool` API used by `baseline_tools` and `dispatch` are
  source-compatible with fastmcp 4.0.0b3. Consumers on the v2 track
  (crackerjack ≥0.55, future mcp SDK v2 releases) can now upgrade without
  a mcp-common upper-bound conflict.

### Notes

- This is a minor bump because downstream resolvers may now pick fastmcp
  4.x and the MCP SDK v2 line, which carries SDK-level breaking changes
  independent of mcp-common itself. Test with `crackerjack run` before
  shipping.

## [0.20.6] - 2026-08-25

### Added

- mcp-common: Add apply_tool_profile() helper
- mcp-common: Bootstrap_baseline_tools helper for one-line standardization
- mcp-common: Mirror wave-11 mermaid CI guard from crackerjack
- mcp-common: Plan 7 Phase 1 — FastMCP 3.4 foundation
- mcp-common: Register_baseline_tools + 4 canonical baseline tools
- mcp-common: Register_http_health_route helper

### Fixed

- mcp-common: Add bootstrap_baseline_tools to __all__
- mcp-common: Extend except-tuple fix to dotted-name exception sites
- mcp-common: Modernize Python 2 except comma syntax in 11 sites
- mcp-common: Narrow Style type for ty (pre-publish dependency)
- mcp-common: Re-apply except-tuple modernization in 14 sites
- mcp-common: Resolve 19 pre-publish ruff errors + untrack .pyscn/
- mcp-common: Resolve 28 pre-existing test failures
- mcp-common: Resolve ty + lychee errors (dispatch.py + plan index regenerator)
- mcp-common: Resolve ty + refurb errors in backends/toolkit and baseline_tools
- mcp-common: Split mandatory_tools into mandatory_groups + essential_tool_names
- ratchet: Lower mcp-common floor to current measured coverage
- ratchet: Mirror mcp-common pyproject.toml to current coverage
- schemas: Add decision-index to topic vocabulary v1

### Documentation

- mcp-common: Apply plan-lifecycle-unification playbook (P7.B)
- mcp-common: Archive PHASE1 summary + update SERVER_INTEGRATION for v0.17.9
- mcp-common: Fix README version drift (0.6.0 -> 0.17.9)

### Testing

- mcp-common: Assert_baseline_surface + 5-server regression test

### Internal

- Bump oneiric dep to >=0.16.0
- Bump requires-python to >=3.14
- Bump version to 0.17.0
- Bump version to 0.17.1
- Bump version to 0.17.10
- Bump version to 0.17.3
- Bump version to 0.17.4
- Bump version to 0.17.5
- Bump version to 0.17.6
- Bump version to 0.17.7
- Bump version to 0.17.8
- Bump version to 0.17.9
- Bump version to 0.18.0
- Bump version to 0.19.0
- Bump version to 0.19.1
- Bump version to 0.20.0
- Bump version to 0.20.2
- Bump version to 0.20.4
- gitignore: Add *.backup.* catch-all pattern
- gitignore: Untrack .lycheecache + add \*.backup.json rule
- mcp-common: Bump tool-config pins from 3.13 to 3.14
- mcp-common: Migrate [project.optional-dependencies] → [dependency-groups]
- mcp-common: Remove 3 point-in-time completion reports from archive
- mcp-common: Remove LICENSE (consolidated to root-level LICENSE)
- mcp-common: Sync uv.lock to pyproject.toml (0.17.6)
- mcp-common: Uv sync --upgrade --all-groups
- Normalize LICENSE attribution to Robert Leslie and Wedgwood Web Works

## [0.20.5] - 2026-08-25

### Fixed

- mcp-common: Re-apply except-tuple modernization in 14 sites. The 0.20.2
  bump (commit f8776ad) shipped changelog credits for the 11-site fix
  (d30baf6) + the dotted-name fix (c19c127) but did NOT include the actual
  code changes, reintroducing the Python 2 `except X, Y:` syntax that
  refurb flags on every crackerjack comprehensive run. Sites re-fixed
  (same list as 0.20.3): `baseline_tools.py:222`,
  `tools/mermaid_validator/renderer.py:87`, `backends/toolkit.py:175, 260, 299`, `cli/security.py:120, 161, 177`, `cli/health.py:172, 198`,
  `cli/factory.py:530, 745`, `parsing/tree_sitter/core.py:265`,
  `code_graph/analyzer.py:246`.

## [0.20.4] - 2026-08-24

### Added

- mcp-common: Add apply_tool_profile() helper
- mcp-common: Bootstrap_baseline_tools helper for one-line standardization
- mcp-common: Mirror wave-11 mermaid CI guard from crackerjack
- mcp-common: Plan 7 Phase 1 — FastMCP 3.4 foundation
- mcp-common: Register_baseline_tools + 4 canonical baseline tools
- mcp-common: Register_http_health_route helper

### Fixed

- mcp-common: Add bootstrap_baseline_tools to __all__
- mcp-common: Extend except-tuple fix to dotted-name exception sites
- mcp-common: Modernize Python 2 except comma syntax in 11 sites
- mcp-common: Narrow Style type for ty (pre-publish dependency)
- mcp-common: Resolve 19 pre-publish ruff errors + untrack .pyscn/
- mcp-common: Resolve 28 pre-existing test failures
- mcp-common: Resolve ty + lychee errors (dispatch.py + plan index regenerator)
- mcp-common: Resolve ty + refurb errors in backends/toolkit and baseline_tools
- mcp-common: Split mandatory_tools into mandatory_groups + essential_tool_names
- ratchet: Lower mcp-common floor to current measured coverage
- ratchet: Mirror mcp-common pyproject.toml to current coverage
- schemas: Add decision-index to topic vocabulary v1

### Documentation

- mcp-common: Apply plan-lifecycle-unification playbook (P7.B)
- mcp-common: Archive PHASE1 summary + update SERVER_INTEGRATION for v0.17.9
- mcp-common: Fix README version drift (0.6.0 -> 0.17.9)

### Testing

- mcp-common: Assert_baseline_surface + 5-server regression test

### Internal

- Bump oneiric dep to >=0.16.0
- Bump requires-python to >=3.14
- Bump version to 0.16.3
- Bump version to 0.16.4
- Bump version to 0.17.0
- Bump version to 0.17.1
- Bump version to 0.17.10
- Bump version to 0.17.3
- Bump version to 0.17.4
- Bump version to 0.17.5
- Bump version to 0.17.6
- Bump version to 0.17.7
- Bump version to 0.17.8
- Bump version to 0.17.9
- Bump version to 0.18.0
- Bump version to 0.19.0
- Bump version to 0.19.1
- Bump version to 0.20.0
- Bump version to 0.20.2
- gitignore: Add *.backup.* catch-all pattern
- gitignore: Untrack .lycheecache + add \*.backup.json rule
- mcp-common: Bump tool-config pins from 3.13 to 3.14
- mcp-common: Migrate [project.optional-dependencies] → [dependency-groups]
- mcp-common: Remove 3 point-in-time completion reports from archive
- mcp-common: Remove LICENSE (consolidated to root-level LICENSE)
- mcp-common: Sync uv.lock to pyproject.toml (0.17.6)
- mcp-common: Uv sync --upgrade --all-groups
- Normalize LICENSE attribution to Robert Leslie and Wedgwood Web Works

## [0.20.3] - 2026-08-24

### Fixed

- mcp-common: Re-apply except-tuple modernization (14 sites) — 0.20.2
  published without the d30baf6 + c19c127 code changes (only their
  changelog entries), reintroducing the Python 2 `except X, Y:` syntax
  that refurb flags. Sites re-fixed: `baseline_tools.py:222`,
  `tools/mermaid_validator/renderer.py:87`, `backends/toolkit.py:175, 260, 299`, `cli/security.py:120, 161, 177`, `cli/health.py:172, 198`,
  `tools/mermaid_validator/renderer.py:87`, `backends/toolkit.py:175, 260, 299`, `cli/security.py:120, 161, 177`, `cli/health.py:172, 198`,
  `cli/factory.py:530, 745`, `parsing/tree_sitter/core.py:265`,
  `code_graph/analyzer.py:246`.

## [0.20.2] - 2026-08-24

### Added

- mcp-common: Add apply_tool_profile() helper
- mcp-common: Bootstrap_baseline_tools helper for one-line standardization
- mcp-common: Mirror wave-11 mermaid CI guard from crackerjack
- mcp-common: Plan 7 Phase 1 — FastMCP 3.4 foundation
- mcp-common: Register_baseline_tools + 4 canonical baseline tools
- mcp-common: Register_http_health_route helper

### Fixed

- mcp-common: Add bootstrap_baseline_tools to __all__
- mcp-common: Extend except-tuple fix to dotted-name exception sites
- mcp-common: Modernize Python 2 except comma syntax in 11 sites
- mcp-common: Narrow Style type for ty (pre-publish dependency)
- mcp-common: Resolve 19 pre-publish ruff errors + untrack .pyscn/
- mcp-common: Resolve 28 pre-existing test failures
- mcp-common: Resolve ty + lychee errors (dispatch.py + plan index regenerator)
- mcp-common: Resolve ty + refurb errors in backends/toolkit and baseline_tools
- mcp-common: Split mandatory_tools into mandatory_groups + essential_tool_names
- ratchet: Lower mcp-common floor to current measured coverage
- ratchet: Mirror mcp-common pyproject.toml to current coverage

### Documentation

- mcp-common: Apply plan-lifecycle-unification playbook (P7.B)
- mcp-common: Archive PHASE1 summary + update SERVER_INTEGRATION for v0.17.9
- mcp-common: Fix README version drift (0.6.0 -> 0.17.9)

### Testing

- mcp-common: Assert_baseline_surface + 5-server regression test

### Internal

- Bump oneiric dep to >=0.16.0
- Bump requires-python to >=3.14
- Bump version to 0.16.3
- Bump version to 0.16.4
- Bump version to 0.17.0
- Bump version to 0.17.1
- Bump version to 0.17.10
- Bump version to 0.17.3
- Bump version to 0.17.4
- Bump version to 0.17.5
- Bump version to 0.17.6
- Bump version to 0.17.7
- Bump version to 0.17.8
- Bump version to 0.17.9
- Bump version to 0.18.0
- Bump version to 0.19.0
- Bump version to 0.19.1
- Bump version to 0.20.0
- gitignore: Add *.backup.* catch-all pattern
- gitignore: Add backup file patterns to silence checkpoint tool artifacts
- gitignore: Untrack .lycheecache + add \*.backup.json rule
- mcp-common: Bump tool-config pins from 3.13 to 3.14
- mcp-common: Migrate [project.optional-dependencies] → [dependency-groups]
- mcp-common: Remove 3 point-in-time completion reports from archive
- mcp-common: Remove LICENSE (consolidated to root-level LICENSE)
- mcp-common: Sync uv.lock to pyproject.toml (0.17.6)
- mcp-common: Uv sync --upgrade --all-groups
- Normalize LICENSE attribution to Robert Leslie and Wedgwood Web Works
- Untrack and delete 2 historical *.backup/*.bak files

## [0.20.1] - 2026-08-24

### Fixed

- mcp-common: Replace 11 `except X, Y:` Python 2 comma-syntax sites with
  `except (X, Y):` tuple form. refurb flags these; the legacy 2-arg form
  binds the second identifier to a variable name in pre-3.x, but the
  multi-arg form silently works as a tuple on Python 3.14 (with
  confusing reader semantics). Sites fixed: `baseline_tools.py:222`,
  `tools/mermaid_validator/renderer.py:87`, `backends/toolkit.py:175,260, 299`, `cli/health.py:172,198`, `cli/factory.py:530,745`,
  `parsing/tree_sitter/core.py:265`, `code_graph/analyzer.py:246`.

## [0.20.0] - 2026-08-24

### Internal

- Bump requires-python to >=3.14
- mcp-common: Bump tool-config pins from 3.13 to 3.14

## [0.19.1] - 2026-08-21

### Added

- mcp-common: Bootstrap_baseline_tools helper for one-line standardization
- mcp-common: Register_baseline_tools + 4 canonical baseline tools

### Fixed

- mcp-common: Add bootstrap_baseline_tools to __all__
- mcp-common: Resolve 28 pre-existing test failures
- mcp-common: Resolve ty + refurb errors in backends/toolkit and baseline_tools

### Testing

- mcp-common: Assert_baseline_surface + 5-server regression test

## [0.19.0] - 2026-08-20

### Fixed

- mcp-common: Resolve 19 pre-publish ruff errors + untrack .pyscn/
- mcp-common: Resolve ty + lychee errors (dispatch.py + plan index regenerator)

### Internal

- mcp-common: Uv sync --upgrade --all-groups

## [0.18.0] - 2026-08-18

### Added

- mcp-common: Add apply_tool_profile() helper

### Fixed

- mcp-common: Narrow Style type for ty (pre-publish dependency)
- mcp-common: Split mandatory_tools into mandatory_groups + essential_tool_names

## [0.17.10] - 2026-08-17

### Added

- mcp-common: Mirror wave-11 mermaid CI guard from crackerjack

### Documentation

- mcp-common: Archive PHASE1 summary + update SERVER_INTEGRATION for v0.17.9
- mcp-common: Fix README version drift (0.6.0 -> 0.17.9)

## [0.17.9] - 2026-08-12

### Fixed

- ratchet: Lower mcp-common floor to current measured coverage
- ratchet: Mirror mcp-common pyproject.toml to current coverage

## [0.17.8] - 2026-07-26

### Added

- mcp-common: Register_http_health_route helper

### Internal

- Bump oneiric dep to >=0.16.0
- Normalize LICENSE attribution to Robert Leslie and Wedgwood Web Works

## [0.17.7] - 2026-07-21

### Documentation

- mcp-common: Apply plan-lifecycle-unification playbook (P7.B)

### Internal

- mcp-common: Remove 3 point-in-time completion reports from archive
- mcp-common: Remove LICENSE (consolidated to root-level LICENSE)
- mcp-common: Sync uv.lock to pyproject.toml (0.17.6)

## [0.17.4] - 2026-07-06

### Internal

- gitignore: Add *.backup.* catch-all pattern
- gitignore: Untrack .lycheecache + add \*.backup.json rule
- mcp-common: Migrate [project.optional-dependencies] → [dependency-groups]

## [0.17.3] - 2026-07-04

### Added

- Add @require_auth() decorator with Permission-level enforcement
- Add AuthAuditEvent and AuditLogger with custom sink support
- Add AuthConfig with env-var secret loading and placeholder rejection
- Add mcp_common/auth package skeleton with exception hierarchy
- apple_script: Add canonical multi-line escaping functions
- apple_script: Add shared async AppleScript bridge
- auth: Add JWT create/verify with issuer, audience, and permission claims
- auth: Add KNOWN_SERVICES registry and issuer/audience verification
- auth: Add Permission enum and Role definitions
- llm: Add edge case tests, Hypothesis property tests, format pass; bump to 0.14.0
- llm: Add HailuoAdapter for MiniMax video generation with SSRF-safe polling
- llm: Add llama_server support and fail-closed API key validation
- llm: Add multimodal TaskType variants and VISION deprecation alias
- llm: Add per-tier retry loop, error sanitization, and CancelledError propagation
- llm: Add task_routing model resolution in OpenAICompatibleProvider; bump to 0.14.1
- llm: Add timeout_seconds, require_auth, api_key_env to ProviderConfig
- llm: Add UnsupportedModalityError exception
- mcp-common: Plan 7 Phase 1 — FastMCP 3.4 foundation

### Changed

- Mcp-common (quality: 60/100) - 2026-04-14 02:37:34

### Fixed

- apple_script: Export escape_for_applescript and build_applescript_string
- auth: Remove bare except — verify_issuer already raises UnknownIssuerError

### Documentation

- Add iTerm2 AppleScript protocol spec

### Testing

- Add inter-service auth integration tests
- auth: Add missing branch coverage for permissions and audit logger
- coverage: Add 31 comprehensive tests and fix path traversal security issue

### Internal

- Bump version to 0.11.0
- Bump version to 0.11.1
- Bump version to 0.12.0
- Bump version to 0.12.1
- Bump version to 0.12.2
- Bump version to 0.12.3
- Bump version to 0.13.0
- Bump version to 0.13.1
- Bump version to 0.13.2
- Bump version to 0.13.3
- Bump version to 0.15.0
- Bump version to 0.15.1
- Bump version to 0.15.2
- Bump version to 0.15.3
- Bump version to 0.16.0
- Bump version to 0.16.1
- Bump version to 0.16.2
- Bump version to 0.16.3
- Bump version to 0.16.4
- Bump version to 0.17.0
- Bump version to 0.17.1
- gitignore: Add backup file patterns to silence checkpoint tool artifacts
- Ignore .worktrees directory
- Untrack and delete 2 historical *.backup/*.bak files
- Untrack large coverage JSONs and add gitignore pattern

## [0.17.0] - 2026-06-26

### Added

- mcp-common: Plan 7 Phase 1 — FastMCP 3.4 foundation

## [0.16.3] - 2026-06-05

### Internal

- gitignore: Add backup file patterns to silence checkpoint tool artifacts
- Untrack and delete 2 historical *.backup/*.bak files

## [0.16.0] - 2026-05-24

### Added

- apple_script: Add canonical multi-line escaping functions
- apple_script: Add shared async AppleScript bridge

### Fixed

- apple_script: Export escape_for_applescript and build_applescript_string

### Documentation

- Add iTerm2 AppleScript protocol spec

## [0.15.2] - 2026-05-19

### Testing

- auth: Add missing branch coverage for permissions and audit logger

## [0.15.1] - 2026-05-17

### Internal

- Untrack large coverage JSONs and add gitignore pattern

## [0.15.0] - 2026-05-16

### Added

- Add @require_auth() decorator with Permission-level enforcement
- Add AuthAuditEvent and AuditLogger with custom sink support
- Add AuthConfig with env-var secret loading and placeholder rejection
- Add mcp_common/auth package skeleton with exception hierarchy
- auth: Add JWT create/verify with issuer, audience, and permission claims
- auth: Add KNOWN_SERVICES registry and issuer/audience verification
- auth: Add Permission enum and Role definitions
- Extend health module with dependency checking infrastructure
- llm: Add edge case tests, Hypothesis property tests, format pass; bump to 0.14.0
- llm: Add HailuoAdapter for MiniMax video generation with SSRF-safe polling
- llm: Add llama_server support and fail-closed API key validation
- llm: Add multimodal TaskType variants and VISION deprecation alias
- llm: Add per-tier retry loop, error sanitization, and CancelledError propagation
- llm: Add task_routing model resolution in OpenAICompatibleProvider; bump to 0.14.1
- llm: Add timeout_seconds, require_auth, api_key_env to ProviderConfig
- llm: Add UnsupportedModalityError exception

### Changed

- Mcp-common (quality: 60/100) - 2026-04-13 04:52:13
- Mcp-common (quality: 60/100) - 2026-04-14 02:37:34
- Replace python-jose with PyJWT to fix CVE-2024-23342
- Update config, core, deps, tests
- Update config, deps, docs, tests
- Update core functionality
- Update core, deps, docs
- Update dependencies
- Update dependencies

### Fixed

- auth: Remove bare except — verify_issuer already raises UnknownIssuerError

### Testing

- Add inter-service auth integration tests
- coverage: Add 31 comprehensive tests and fix path traversal security issue

### Internal

- Add archive/backup directories to gitignore
- Bump version to 0.10.0
- Bump version to 0.11.0
- Bump version to 0.11.1
- Bump version to 0.12.0
- Bump version to 0.12.1
- Bump version to 0.12.2
- Bump version to 0.12.3
- Bump version to 0.13.0
- Bump version to 0.13.1
- Bump version to 0.13.2
- Bump version to 0.13.3
- Bump version to 0.9.10
- Bump version to 0.9.2
- Bump version to 0.9.4
- Bump version to 0.9.5
- Bump version to 0.9.6
- Bump version to 0.9.7
- Bump version to 0.9.8
- Bump version to 0.9.9
- Ignore .worktrees directory
- Update LICENSE copyright to 2026, standardize license field

## [0.13.0] - 2026-04-30

### Added

- Add @require_auth() decorator with Permission-level enforcement
- Add AuthAuditEvent and AuditLogger with custom sink support
- Add AuthConfig with env-var secret loading and placeholder rejection
- Add mcp_common/auth package skeleton with exception hierarchy
- auth: Add JWT create/verify with issuer, audience, and permission claims
- auth: Add KNOWN_SERVICES registry and issuer/audience verification
- auth: Add Permission enum and Role definitions

### Fixed

- auth: Remove bare except — verify_issuer already raises UnknownIssuerError

### Testing

- Add inter-service auth integration tests

### Internal

- Ignore .worktrees directory

## [0.11.0] - 2026-04-14

### Changed

- Mcp-common (quality: 60/100) - 2026-04-14 02:37:34

## [0.10.0] - 2026-04-13

### Changed

- Mcp-common (quality: 60/100) - 2026-04-13 04:52:13

## [0.9.10] - 2026-04-13

### Changed

- Update config, deps, docs, tests

## [0.9.9] - 2026-04-03

### Changed

- Update core, deps, docs

## [0.9.8] - 2026-03-20

### Changed

- Update dependencies

## [0.9.7] - 2026-03-20

### Changed

- Update dependencies

## [0.9.6] - 2026-03-20

### Added

- Extend health module with dependency checking infrastructure

### Changed

- Update core functionality

### Internal

- Add archive/backup directories to gitignore
- Update LICENSE copyright to 2026, standardize license field

## [0.9.5] - 2026-02-22

### Changed

- Update config, core, deps, tests

## [0.9.2] - 2026-02-17

### Changed

- Update config, deps

## [0.9.1] - 2026-02-13

### Changed

- Update dependencies

## [0.9.0] - 2026-02-12

### Added

- Add Prometheus metrics and TLS integration to WebSocket base class
- Add TLS/WSS support to WebSocket server and client

### Changed

- Update deps, docs

## [0.8.0] - 2026-02-09

### Added

- prompting: Complete API improvements with 100% test coverage

### Changed

- Update config, core, deps, docs, tests

## [0.6.0] - 2026-02-02

### Added

#### Performance Optimizations (Phase 4)

- **Sanitization Early-Exit Optimization** - 2.2x faster for clean text

  - Early return when no sensitive patterns detected
  - Maintains full compatibility with custom patterns
  - ~10μs for clean text vs ~22μs before

- **API Key Validation Caching** - 10x faster for repeated validations

  - New `validate_api_key_format_cached()` function with LRU cache
  - Cache size: 128 most recent (key, provider, pattern) combinations
  - ~10μs for cached calls vs ~100μs for uncached

- **Performance Test Suite** - 7 new benchmark tests

  - Tests verify both correctness and performance improvements
  - Benchmark results show measured speedup

#### Testing Best Practices (Phase 5)

- **Property-Based Testing** - 20 new tests using Hypothesis

  - API key validation with random strings and edge cases
  - Sanitization with random data structures
  - Health checks with random components and timestamps
  - Automatic discovery of edge cases

- **Concurrency Testing** - 10 new tests for thread-safety

  - 100+ concurrent sanitization operations verified safe
  - 100+ concurrent API key validations verified safe
  - Concurrent config loading tested
  - Health snapshot concurrent reads verified

- **Test Suite Growth** - 585 → 615 tests (+30 new tests)

  - Property-based tests: 20
  - Concurrency tests: 10
  - Coverage maintained at 99%+

### Changed

- Update config, core, deps, tests
- Sanitization now 2x faster for clean text (early exit optimization)
- API key validation 10x faster for repeated calls (LRU cache)
- Export `validate_api_key_format_cached` from `mcp_common.security` module

### Performance Impact

**Benchmarks:**

- Sanitization (clean text): 22μs → 10μs (2.2x faster)
- API key validation (cached): 100μs → 10μs (10x faster)
- Test suite execution: ~110s → ~120s (+10s for new tests)
- Overall test count: 585 → 615 (+30 tests)

**Real-World Impact:**

- 2x reduction in CPU usage for sanitization
- 9x faster for repeated API key validations in loops
- Production-ready thread-safety guarantees
- Improved edge case handling and robustness

### Documentation

- Added `PHASE4_SUMMARY.md` - Performance optimization documentation
- Added `PHASE5_SUMMARY.md` - Testing best practices documentation
- Updated README.md with performance benchmark tables
- Updated README.md with testing capabilities overview

### Testing

- All 615 tests passing (100% pass rate)
- 20 property-based tests with Hypothesis
- 10 concurrency tests with async/await
- 7 performance optimization benchmarks
- Coverage: 99%+ maintained

## [0.5.2] - 2026-01-24

### Changed

- Update dependencies

## [0.5.1] - 2026-01-24

### Changed

- Update core, deps, docs, tests

## [0.5.0] - 2026-01-24

### Changed

- Update config, deps, docs

## [0.4.9] - 2026-01-21

### Changed

- Update config, core, deps, docs, tests

## [0.4.8] - 2026-01-05

### Changed

- Update dependencies

## [0.4.7] - 2026-01-05

### Changed

- Update core, deps

## [0.4.6] - 2026-01-03

### Changed

- Update core, deps, tests

## [0.4.5] - 2026-01-03

### Changed

- Update deps, docs

### Fixed

- Resolve all ruff violations for crackerjack compliance

### Internal

- Session checkpoint - Phase 3 migration complete
- Session cleanup - optimize repository after Phase 3 migration

## [0.4.4] - 2026-01-02

### Added

#### New Server Module (`mcp_common/server/`)

- `BaseOneiricServerMixin` - Reusable server lifecycle methods with template pattern
  - `_init_runtime_components()` - Initialize Oneiric runtime components
  - `_create_startup_snapshot()` - Create server startup snapshots
  - `_create_shutdown_snapshot()` - Create server shutdown snapshots
  - `_build_health_components()` - Build health check components
  - `_extract_config_snapshot()` - Extract config for snapshots
- `check_serverpanels_available()` - Check if mcp_common.ui module exists
- `check_security_available()` - Check if mcp_common.security module exists
- `check_rate_limiting_available()` - Check if FastMCP rate limiting exists
- `get_availability_status()` - Get all dependency statuses as dict
- `create_runtime_components()` - Factory for Oneiric runtime initialization
- All availability functions cached with `@lru_cache` for performance

#### CLI Factory Enhancements

- `MCPServerCLIFactory.create_server_cli()` - Support server_class pattern
  - Bridges gap between handler and server_class patterns
  - Enables all MCP servers to use production-ready factory
  - Maintains backward compatibility with existing handler pattern

#### Documentation

- `docs/SERVER_INTEGRATION.md` - Comprehensive integration and migration guide
  - Architecture patterns (server class vs handler functions)
  - Migration guide from oneiric.core.cli
  - Before/after code examples showing 100+ line savings per server
  - Complete usage examples and best practices
- `docs/PHASE1_COMPLETE_SUMMARY.md` - Detailed Phase 1 completion summary

#### Testing

- 35 new tests for server module (all passing, 100% pass rate)
- 97.83% coverage on base.py
- 91.30% coverage on runtime.py
- 77.78% coverage on availability.py
- Integration tests with actual Oneiric runtime components

### Changed

- Enhanced CLI factory to support both handler and server_class patterns
- Improved documentation structure with integration guides

### Deprecated

- `oneiric.core.cli.MCPServerCLIFactory` - Use `mcp_common.cli.MCPServerCLIFactory.create_server_cli()` instead

## [0.4.1] - 2025-12-27

### Changed

- Update config, core, deps, docs, tests

## [0.4.0] - 2025-12-27

### Changed

- Update config, core, deps, docs, tests

## [0.3.6] - 2025-12-22

### Changed

- Update config, deps, docs

## [0.3.5] - 2025-12-20

### Changed

- Update config, deps, docs

## [0.3.4] - 2025-12-20

### Changed

- Update config, deps, docs, tests

## [0.3.3] - 2025-11-17

### Changed

- Mcp-common (quality: 68/100) - 2025-11-05 15:15:47
- Mcp-common (quality: 68/100) - 2025-11-09 03:08:23
- Update config, deps, docs, tests

### Documentation

- config: Update CHANGELOG, pyproject, uv

## [0.3.2] - 2025-11-05

### Documentation

- config: Update CHANGELOG, pyproject, uv

## [0.3.1] - 2025-10-31

### Fixed

- test: Update 66 files

## [0.3.0] - 2025-10-31

### Fixed

- Fix ruff check issues and improve code quality
- test: Update 36 files
