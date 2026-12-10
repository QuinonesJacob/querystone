# Querystone

Open-source server (MCP + GUI) that turns a team's trusted SQL into a library agents can
search, reuse, change safely, and build on. Trusted SQL keeps its logic exactly (formatting is normalized);
only the parts that change are described as typed variables. The analyst decides what
changes (ADR 0015); the SQL determines the format (ADR 0014).

**Read first:** `docs/DESIGN.md` (what and why) and `docs/decisions/` (one ADR per decision).
Don't contradict them silently. If code must change a decision, update DESIGN.md and the ADR
in the same change, and tell the user.

## Stack
Python 3.12 · uv · sqlglot (pinned exactly; ADR 0012) · pydantic v2 · duckdb · pyyaml ·
typer · fastembed (ONNX embeddings for meaning search; ADR 0023) · pytest · ruff ·
import-linter. GUI: React/TS under `web/` (Vite), served by the API.

## Architecture
```
entry points   cli/  mcp/  api/            thin adapters, no logic
                      │
orchestration      services/               use-cases; the ONLY layer that does I/O via adapters
                 ┌────┴──────────────┐
pure core        │                   │  I/O adapters (import only domain; never each other)
 domain ← parsing ← templating ←    │  warehouse/ (HARDENED)  files/  store/  audit/
                 {compose, trust}    │  embedding/
```
Enforced by import-linter contracts in `pyproject.toml` (`uv run lint-imports`).

## Directory map
- `docs/` — design doc + ADRs (docs/CLAUDE.md)
- `src/querystone/domain/` — pure models, variable types, definition file codec
- `src/querystone/parsing/` — sqlglot analysis of SQL; warehouse-type mapping
- `src/querystone/templating/` — annotations → template, render, round-trip check
- `src/querystone/compose/` — (M2) combine definitions
- `src/querystone/trust/` — (M2) trust-label policy
- `src/querystone/warehouse/` — HARDENED connectors
- `src/querystone/files/` — definition files on disk
- `src/querystone/store/` — (M3) database repositories
- `src/querystone/audit/` — (M3) audit log, SQL tag
- `src/querystone/embedding/` — embedding model for meaning search (fastembed; ADR 0023)
- `src/querystone/services/` — use-cases
- `src/querystone/cli/` — Typer CLI
- `src/querystone/mcp/` — (M4) MCP server
- `src/querystone/api/` — (M5) HTTP API
- `web/` — (M5) GUI
- `examples/` — synthetic DuckDB warehouse, sample queries and definitions
- `tests/` — unit, integration, golden snapshots; `tests/package/` the package smoke script

Each has its own CLAUDE.md. Read it before adding files there.

Packaging (ADR 0030): `pyproject.toml` + the hatchling build hook `hatch_build.py` (root;
it only checks and maps files). A built wheel also holds `querystone/_web/` (the built
`web/dist`) and `querystone/_examples/` (the demo's inputs from `examples/`). Those two
exist only in built packages: never create them under `src/`.

## Where things go
- Variable types and their input validation → `domain/variables.py`. Never re-validate inputs elsewhere.
- Definition YAML (de)serialization → `domain/codec.py`. Reading/writing files → `files/`. The M3 store reuses the same codec.
- Any `import sqlglot` → only in `parsing/`, `templating/`, `compose/`. Never in `domain/`.
- Warehouse type string → VariableType / sqlglot DataType → `parsing/types.py`. Not in `warehouse/`.
- Building SQL literals from values → `templating/literals.py` only. Never f-strings or string concatenation of values into SQL.
- Dialect names → `domain/dialects.py` (`Dialect` enum). Don't pass raw dialect strings around.
- Permissions are tools (ADR 0027): the catalog, roles and token metadata →
  `domain/access.py`; policy (effective tools, who may do what) → `trust/approval.py`;
  every use-case checks one tool with `services/auth.require`. Outside trust/'s
  admin-role rules for agents, never check a role name for a permission.
- Errors → subclasses of `QuerystoneError` in `domain/errors.py`.
- Warehouse connections → `warehouse/` only. Services receive a `Warehouse` protocol object.
- Embedding model → `embedding/` only (the only importer of fastembed). Search document
  text → `domain/search.py`; vectors → store `search_vectors`; similarity and fusion →
  `services/_meaning.py` / `services/search.py`. Tests never load the real model.

## Conventions
- Modules and files: snake_case. Pydantic models: PascalCase, frozen where practical.
- Public functions have type hints; core modules are pure (no I/O, no globals, no env reads).
- Tests mirror the source tree under `tests/unit/<module>/`.
- Conventional commits (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`).

## Commands
- `uv sync` — install
- `uv run pytest` — tests (`-m "not e2e"` skips the real-server tests in `tests/e2e/`)
- `uv run pytest tests/e2e` — product wired together: GUI↔API contract, `demo` + `serve` +
  MCP over HTTP and stdio (needs `web/dist`: `cd web && npm run build`)
- `uv run lint-imports` — layering contracts
- `uv run ruff check . && uv run ruff format --check .` — lint
- `cd web && npm run typecheck && npm test && npm run build` — GUI checks and build
- `uv run python examples/seed_warehouse.py` — build `examples/warehouse.duckdb`
- `uv run querystone demo [DIR]` then `source DIR/env.sh && uv run querystone serve` — local
  product (GUI + API on :8765, MCP at /mcp); `uv run querystone mcp` — MCP over stdio
- `uv run querystone --help` — CLI
- `cd web && npm ci && npm run build && cd .. && uv build` — the package (wheel + sdist in
  `dist/`); the build fails without `web/dist/index.html`. Then `uv run python
  tests/package/smoke.py dist` — checks both artifacts and smoke-tests the wheel installed
  in a fresh environment outside the checkout. Nothing is published (ADR 0030).
- CI: `.github/workflows/ci.yml` — lint, tests, GUI + browser e2e, the package (`package`
  job: build, contents, clean install, smoke test), and the live connector
  tests against Postgres / ClickHouse / MySQL service containers (`live-databases` job)

## Out of scope
- A full semantic layer or BI dashboards. Describe the holes, not the world (ADR 0002).
- Storing result rows. Duplicating the warehouse's own query history (ADR 0008).
