# 0030 — The project is named Querystone (formerly cteforge)

Status: accepted · 2026-12-09

## Context
The project was first named cteforge. The name reads badly: "CTE" is not a word.
Querystone says what the product is: the trusted stone that queries are built on. The
name was free on PyPI and on GitHub.

## Decision
Rename everything, with no aliases for the old name:
- Python package and distribution `querystone` (`src/querystone/`, `pip install
  'querystone[postgres]'`), CLI command `querystone`, MCP server name `querystone`.
- Environment variables `QUERYSTONE_*` (were `CTEFORGE_*`).
- Token prefix `qs_pat_` (was `cfg_pat_`). A token is still the prefix + 43 URL-safe
  characters; lists and the Log still show its first 12 characters.
- SQL tag `/* querystone: <def> v<n> compile_id=... */` (ADR 0008).
- Default file names (`querystone.db`, `./querystone-demo`, `~/.cache/querystone/models`),
  the system actor `querystone` in the audit log, the GUI's browser storage keys.
- Repository `github.com/QuinonesJacob/querystone`.

In prose the product is "Querystone"; in code, commands and paths it is `querystone`.
Earlier ADRs use the new name: they describe the product as it is.

## Consequences
- No migration: there were no installs. Database table names did not contain the name.
- No token with the old prefix is in use (no installs); new tokens start with `qs_pat_`.
  A token is checked by its hash, never by its prefix, so the rename itself refuses
  nothing: a database from before the rename would still accept the tokens it holds.
- Queries already in a warehouse's query history keep the old tag (`/* cteforge: ... */`).
- GitHub redirects the old repository URL.
- `.gitignore` keeps the old local names (`cteforge.db`, `cteforge-demo/`) so data from
  before the rename can't be committed by accident.
