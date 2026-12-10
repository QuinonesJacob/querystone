"""Check the built package and smoke-test it installed (ADR 0030). A script, not a pytest
test: it needs the artifacts of `uv build` and installs the project's dependencies.

    cd web && npm ci && npm run build && cd ..
    uv build
    uv run python tests/package/smoke.py dist

1. The wheel and the sdist in DIST hold what they must (the built GUI, the demo's example
   data) and nothing they must not (databases, local config, node_modules, tests).
2. The wheel is installed into a fresh virtual environment outside the checkout, and from
   a working directory outside the checkout the installed commands are run:
   `querystone --help`, `querystone demo`, `querystone serve` (the GUI at /, its assets, 401
   without a token) and `querystone search`. The GUI and the examples must be the packaged
   ones.

Meaning search is off (QUERYSTONE_SEARCH_EMBEDDINGS=off): no model is downloaded. The demo's
throwaway tokens are never printed: its output is kept in memory and shown only on
failure, with tokens masked. Standard library only; needs `uv` on PATH. The work directory
(default: a new temporary directory) is removed at the end unless --keep is given.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

CHECKOUT = Path(__file__).resolve().parents[2]

EXAMPLE_FILES = [
    "seed_warehouse.py",
    "connections.example.yml",
    "queries/realization_rate.sql",
    "queries/booked_vs_collected.sql",
    "definitions/realization_rate.annotations.yml",
    "definitions/realization_rate_grain.annotations.yml",
    "definitions/booked_vs_collected.annotations.yml",
]
# Patterns (fnmatch) that must each match at least one file.
WHEEL_REQUIRED = [
    "querystone/__init__.py",
    "querystone/cli/demo.py",
    "querystone/_web/index.html",
    "querystone/_web/assets/*.js",
    "querystone/_web/assets/*.css",
    *(f"querystone/_examples/{name}" for name in EXAMPLE_FILES),
    "querystone-*.dist-info/licenses/LICENSE",
]
SDIST_REQUIRED = [
    "pyproject.toml",
    "hatch_build.py",
    "README.md",
    "LICENSE",
    "src/querystone/__init__.py",
    "web/dist/index.html",
    "web/dist/assets/*.js",
    "web/dist/assets/*.css",
    *(f"examples/{name}" for name in EXAMPLE_FILES),
]
# No file may have a directory with one of these names, or a file name matching these.
FORBIDDEN_DIRECTORIES = {"node_modules", "tests", "__pycache__", "querystone-demo", ".venv"}
FORBIDDEN_NAMES = [
    "*.db",
    "*.duckdb",
    "*.duckdb.wal",
    "*.pyc",
    "env.sh",
    "connections.yml",
    ".env",
    ".DS_Store",
]

TOKEN = re.compile(r"qs_[A-Za-z0-9_\-]{6,}")


class SmokeError(Exception):
    """A check failed; the message says which and why."""


def ok(message: str) -> None:
    print(f"ok: {message}", flush=True)


def masked(text: str) -> str:
    return TOKEN.sub("qs_***", text)


# ── 1. What the artifacts contain ────────────────────────────────────────────────────


def check_contents(kind: str, names: list[str], required: list[str]) -> None:
    missing = [pattern for pattern in required if not fnmatch.filter(names, pattern)]
    if missing:
        raise SmokeError(f"{kind} is missing: {', '.join(missing)}")
    forbidden = []
    for name in names:
        path = PurePosixPath(name)
        if FORBIDDEN_DIRECTORIES.intersection(path.parts[:-1]) or any(
            fnmatch.fnmatch(path.name, pattern) for pattern in FORBIDDEN_NAMES
        ):
            forbidden.append(name)
    if forbidden:
        raise SmokeError(f"{kind} must not contain: {', '.join(forbidden)}")
    ok(f"{kind} contents ({len(names)} files)")


def one(dist: Path, pattern: str) -> Path:
    found = sorted(dist.glob(pattern))
    if len(found) != 1:
        raise SmokeError(f"expected exactly one {pattern} in {dist}, found {len(found)}")
    return found[0].resolve()


def check_artifacts(dist: Path) -> Path:
    """Check both artifacts' file lists; returns the wheel."""
    wheel, sdist = one(dist, "querystone-*.whl"), one(dist, "querystone-*.tar.gz")
    with zipfile.ZipFile(wheel) as archive:
        names = [name for name in archive.namelist() if not name.endswith("/")]
    check_contents(f"wheel {wheel.name}", names, WHEEL_REQUIRED)
    with tarfile.open(sdist) as archive:
        members = [member.name for member in archive.getmembers() if member.isfile()]
    # Every sdist path starts with the same top directory (querystone-<version>/).
    names = [name.split("/", 1)[1] for name in members if "/" in name]
    check_contents(f"sdist {sdist.name}", names, SDIST_REQUIRED)
    return wheel


# ── 2. The wheel, installed ──────────────────────────────────────────────────────────


def outside_checkout(path: Path) -> bool:
    return not path.resolve().is_relative_to(CHECKOUT)


def base_env() -> dict[str, str]:
    """The process environment without anything pointing at the checkout or its venv."""
    dropped = {"VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME", "UV_PROJECT_ENVIRONMENT"}
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in dropped and not key.startswith("QUERYSTONE_")
    }
    env["QUERYSTONE_SEARCH_EMBEDDINGS"] = "off"  # Never download the embedding model.
    env["HF_HUB_OFFLINE"] = "1"
    return env


def run(command: list[str | Path], *, env: dict[str, str], cwd: Path, timeout: int = 300) -> str:
    """Run to completion and return stdout; a non-zero exit is a SmokeError (output
    masked)."""
    done = subprocess.run(
        [str(part) for part in command],
        env=env,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if done.returncode != 0:
        name = " ".join(Path(str(part)).name for part in command[:2])
        raise SmokeError(
            f"`{name} ...` exited {done.returncode}:\n{masked(done.stdout + done.stderr)}"
        )
    return done.stdout


def install(wheel: Path, work: Path, env: dict[str, str]) -> Path:
    """A fresh virtual environment in `work` with only the wheel (and its dependencies).
    Returns the directory holding its `python` and `querystone`."""
    uv = shutil.which("uv")
    if uv is None:
        raise SmokeError("uv is not on PATH")
    venv = work / "venv"
    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    run([uv, "venv", "--quiet", "--python", version, venv], env=env, cwd=work)
    scripts = venv / ("Scripts" if os.name == "nt" else "bin")
    python = scripts / ("python.exe" if os.name == "nt" else "python")
    run(
        [uv, "pip", "install", "--quiet", "--python", python, wheel], env=env, cwd=work, timeout=900
    )
    ok(f"installed {wheel.name} into a fresh environment (Python {version})")
    return scripts


def check_packaged_paths(scripts: Path, work: Path, env: dict[str, str]) -> None:
    """The package, its GUI and its examples all come from the environment, not the
    checkout."""
    code = (
        "import querystone\n"
        "from querystone.api.app import resolve_web_dist\n"
        "from querystone.cli.demo import resolve_examples\n"
        "print(querystone.__file__, resolve_web_dist(), resolve_examples(), sep='\\n')\n"
    )
    lines = run([scripts / "python", "-c", code], env=env, cwd=work).splitlines()
    package, gui, examples = (Path(line) for line in lines[-3:])
    for label, path in (("package", package), ("GUI", gui), ("examples", examples)):
        if not path.resolve().is_relative_to(work.resolve()) or not outside_checkout(path):
            raise SmokeError(f"the {label} was not loaded from the installed wheel: {path}")
    if gui.name != "_web" or examples.name != "_examples":
        raise SmokeError(f"expected the packaged GUI and examples, got {gui} and {examples}")
    ok("the GUI and the examples are the packaged ones")


def demo_env(directory: Path, env: dict[str, str]) -> dict[str, str]:
    """`env` plus the exports of the demo's env.sh."""
    result = dict(env)
    for line in (directory / "env.sh").read_text(encoding="utf-8").splitlines():
        if line.startswith("export "):
            key, _, value = shlex.split(line.removeprefix("export "))[0].partition("=")
            result[key] = value
    return result


def fetch(url: str) -> tuple[int, str, bytes]:
    """GET `url` → (status, content type, body); an HTTP error status is returned, not
    raised."""
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            return response.status, response.headers.get("content-type", ""), response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get("content-type", ""), error.read()


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def check_server(base: str) -> None:
    status, content_type, body = fetch(f"{base}/")
    page = body.decode("utf-8", "replace")
    if status != 200 or not content_type.startswith("text/html") or "Querystone" not in page:
        raise SmokeError(f"GET / did not return the GUI: {status} {content_type}")
    assets = re.findall(r'(?:src|href)="(/assets/[^"]+\.(?:js|css))"', page)
    if not any(asset.endswith(".js") for asset in assets):
        raise SmokeError("the GUI's index.html names no JavaScript asset")
    for asset in assets:
        status, _, body = fetch(f"{base}{asset}")
        if status != 200 or not body:
            raise SmokeError(f"GET {asset} returned {status} ({len(body)} bytes)")
    status, content_type, _ = fetch(f"{base}/library")
    if status != 200 or not content_type.startswith("text/html"):
        raise SmokeError(f"GET /library (a GUI route) returned {status} {content_type}")
    status, _, _ = fetch(f"{base}/api/v1/me")
    if status != 401:
        raise SmokeError(f"GET /api/v1/me without a token returned {status}, expected 401")
    ok(f"serve: GUI at /, {len(assets)} assets, 401 without a token")


def serve_and_check(scripts: Path, directory: Path, env: dict[str, str]) -> None:
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    log_path = directory / "serve.log"
    with log_path.open("w") as log:
        process = subprocess.Popen(
            [str(scripts / "querystone"), "serve", "--port", str(port)],
            env=env,
            cwd=directory,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    try:
        deadline = time.monotonic() + 60
        while True:
            if process.poll() is not None:
                raise SmokeError(f"serve exited early:\n{masked(log_path.read_text())}")
            try:
                fetch(f"{base}/")
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise SmokeError(
                        f"serve did not answer in 60 s:\n{masked(log_path.read_text())}"
                    ) from None
                time.sleep(0.25)
        check_server(base)
    finally:
        if process.poll() is None:
            process.send_signal(signal.SIGTERM if os.name == "nt" else signal.SIGINT)
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=20)


def smoke(wheel: Path, work: Path) -> None:
    env = base_env()
    scripts = install(wheel, work, env)
    querystone = scripts / "querystone"
    check_packaged_paths(scripts, work, env)
    if "demo" not in run([querystone, "--help"], env=env, cwd=work):
        raise SmokeError("`querystone --help` does not list the demo command")
    ok("querystone --help")
    directory = work / "demo"
    output = run([querystone, "demo", directory], env=env, cwd=work)  # Holds tokens: not printed.
    for id_ in ("realization_rate", "booked_vs_collected", "realization_rate_by_grain"):
        if f"{id_}: auto-applied" not in output:
            raise SmokeError(f"demo did not apply {id_}:\n{masked(output)}")
    ok("querystone demo (output not shown: it prints throwaway tokens)")
    env = demo_env(directory, env)
    serve_and_check(scripts, directory, env)
    hits = json.loads(run([querystone, "search", "realization", "--json"], env=env, cwd=work))
    if "realization_rate" not in {hit["id"] for hit in hits}:
        raise SmokeError(f"search did not find realization_rate: {[hit['id'] for hit in hits]}")
    ok(f"querystone search realization ({len(hits)} hits)")


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("dist", type=Path, help="directory holding the wheel and the sdist")
    parser.add_argument("--work", type=Path, help="work directory outside the checkout (new)")
    parser.add_argument("--keep", action="store_true", help="keep the work directory")
    args = parser.parse_args()
    work = args.work.resolve() if args.work else Path(tempfile.mkdtemp(prefix="querystone-pkg-"))
    try:
        if not outside_checkout(work):
            raise SmokeError(f"the work directory must be outside the checkout: {work}")
        if work.exists() and any(work.iterdir()):
            raise SmokeError(f"the work directory is not empty: {work}")
        work.mkdir(parents=True, exist_ok=True)
        wheel = check_artifacts(args.dist)
        smoke(wheel, work)
    except SmokeError as error:
        print(f"FAILED: {error}", file=sys.stderr)
        return 1
    finally:
        if not args.keep and outside_checkout(work) and work.is_dir():
            shutil.rmtree(work, ignore_errors=True)
    print("package smoke test passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
