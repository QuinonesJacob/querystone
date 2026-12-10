# 0030 — An installable package: the wheel carries the GUI and the demo

Status: accepted · 2026-12-09 · amends ADR 0019 (where the GUI is served from)

## Context
Querystone could only be run from a source checkout. The wheel held the Python package
and nothing else: `querystone serve` looked for the GUI in `<repo>/web/dist` (build output,
git-ignored, needs Node to produce), and `querystone demo` read `<repo>/examples/`. Installed
anywhere else, `serve` had no GUI and `demo` stopped with "run the demo from a Querystone
checkout". Trying the product took a clone, uv, Node and a GUI build.

The goal: one command to try it, and users need only Python.

## Decision

### What the wheel contains
- The Python package, as before.
- **The built GUI**: `web/dist/**` → `querystone/_web/`.
- **The demo's inputs** from `examples/` → `querystone/_examples/`: `seed_warehouse.py`,
  the two queries, the three annotation files the demo proposes, and
  `connections.example.yml` (the template for a real connection file). Not the generated
  `definitions/*.yml` (the demo does not read them), never `warehouse.duckdb` or any other
  build output or local file.

`_web` and `_examples` exist only in built packages, never in the source tree. They are
data: nothing imports them (the seed script is run by path, as before).

The sdist carries the same files at their checkout paths (`web/dist/`, `examples/…`) plus
`src/querystone`, `hatch_build.py`, `pyproject.toml`, README and LICENSE, and nothing else:
it is what a wheel is built from, not a copy of the repository. A wheel built from the
sdist is the same as one built from the checkout, and needs no Node.

### How it is built
`pyproject.toml` lists the bundle (`[tool.hatch.build.hooks.custom]`: `require` and
`bundle`); the hatchling build hook `hatch_build.py` applies it. The hook only checks and
maps files; it never runs npm.

- **A build fails when `web/dist/index.html` is missing**, for the wheel and for the
  sdist, with a message that says to build the GUI. A package without a GUI is never
  produced. So the GUI is built first: `npm ci && npm run build` in `web/`, then
  `uv build`.
- **Editable installs bundle nothing and are never refused** (`uv sync`, `pip install -e .`):
  a checkout serves `web/dist` and reads `examples/` in place. This is why a hook is used
  and not hatchling's `force-include` setting alone: that setting also applies to editable
  builds, so `uv sync` would fail in every checkout without a built GUI (and copy a stale
  GUI into the environment in the others).

### Lookup order at run time
A source checkout behaves exactly as before; the packaged copy is the last resort.

- **GUI** (`api/app.py` `resolve_web_dist`): the `web_dist` argument → `QUERYSTONE_WEB_DIST` →
  the checkout's `web/dist` → the packaged `_web`. A directory counts only when it holds an
  `index.html`. A directory named by the argument or the variable is final: without an
  `index.html` there is no GUI (and `/` returns the JSON hint), never a silent fallback.
- **Demo examples** (`cli/demo.py` `resolve_examples`): `--examples DIR` → the checkout's
  `examples/` → the packaged `_examples`. A directory counts only when it holds
  `seed_warehouse.py`; with none, `demo` exits 1 and says so.
- Both are found relative to the package (`Path(__file__)`), like the checkout paths. No
  new dependency.
- The demo's printed MCP snippet starts `uv run --directory <checkout> querystone mcp` in a
  checkout, as before, and the installed `querystone` script (by full path) otherwise.

### Package metadata
`pyproject.toml` has project URLs, keywords, classifiers and an author, so the package is
ready for an index. The licence is declared once, as the SPDX expression
`license = "Apache-2.0"`; there is no licence classifier, because the packaging standard
(PEP 639) deprecates it next to an expression and tools may reject the pair.

### CI
The `package` job (`.github/workflows/ci.yml`): checks that a build without the GUI
fails; builds the GUI and runs `uv build`; then runs `tests/package/smoke.py`, which
- checks the file lists of the wheel and the sdist: the GUI and the demo files are there;
  no database (`*.db`, `*.duckdb`), `env.sh`, `connections.yml`, `node_modules`, `tests/`
  or bytecode is;
- installs the wheel into a fresh virtual environment outside the checkout and, from a
  directory outside the checkout, runs `querystone --help`, `querystone demo`, `querystone
  serve` (the GUI at `/`, its JS and CSS, a GUI route, 401 on the API without a token) and
  `querystone search`, and checks that the GUI and examples in use are the packaged ones.

Meaning search is off in the job (no model download). The demo's throwaway tokens are
never printed. Nothing is uploaded or published. The same script runs locally.

## Consequences
- An installed wheel is the whole local product: `querystone demo`, then `querystone serve`,
  with only Python on the machine.
- **Publishing to PyPI is a separate, later decision and is not done here.** Until then
  the README quickstart stays a source checkout. Installing straight from the git URL
  does not work as a shortcut: the repository has no built GUI, so that build fails (by
  the rule above) instead of installing a server without one.
- **The GUI must be built before `uv build`.** A stale `web/dist` is packaged as it is: a
  release is built from a fresh `npm ci && npm run build`, as CI does.
- **Size**: the wheel is about 0.5 MB and the sdist about 0.45 MB; the GUI is about 0.4 MB
  of that before compression. Both grow with the GUI.
- **The bundled GUI contains third-party JavaScript under its own licences** (React,
  React DOM and React Router, all MIT, compiled into `_web/assets/*.js`). The build strips
  their licence comments and the package does not yet ship their notices. Shipping a
  notices file with the package is to be settled before the first publication.
- A new example the demo reads must be added to the `bundle` list in `pyproject.toml`; a
  unit test runs the demo from exactly the bundled files, and the `package` job runs it
  from the wheel.
- `hatch_build.py` is a new file at the repository root (where hatchling looks for it).
