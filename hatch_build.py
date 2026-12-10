"""Hatchling build hook (ADR 0030): what a Querystone wheel and sdist bundle.

Configured in pyproject.toml under `[tool.hatch.build.hooks.custom]`:
- `require` — files that must exist before anything is built (the built GUI's
  `web/dist/index.html`). A missing one fails the build: a package is never produced
  without a GUI.
- `bundle` — path in the checkout → path inside the wheel (the built GUI and the demo's
  example data).

A wheel gets every `bundle` entry at its path inside the package. An sdist gets the same
sources at their checkout paths, so the wheel built from that sdist finds them. An
editable install (`uv sync`, `pip install -e .`) gets nothing and is never refused: a
checkout serves `web/dist` and reads `examples/` in place.

This hook only checks and maps files. It never runs npm or anything else.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class BundleHook(BuildHookInterface):
    PLUGIN_NAME = "custom"

    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        if version == "editable":
            return
        root = Path(self.root)
        missing = [path for path in self.config.get("require", []) if not (root / path).is_file()]
        if missing:
            raise FileNotFoundError(
                f"cannot build the {self.target_name}: missing {', '.join(missing)}. "
                "Build the GUI first (`npm ci && npm run build` in web/)."
            )
        for source, target in self.config.get("bundle", {}).items():
            build_data["force_include"][source] = target if self.target_name == "wheel" else source
