"""Setuptools build hook bundling repo-root `facts/*.json`, `server.json`, and `roadmap.json` into wheels."""

from __future__ import annotations

import shutil
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py


class BundleFactsBuildPy(build_py):
    """Copy SHA-256-locked `facts/**/*.json`, `server.json`, and `roadmap.json` into `server/_data/` inside wheels."""

    def run(self) -> None:
        super().run()
        root = Path(__file__).resolve().parent
        target_dir = Path(self.build_lib) / "server" / "_data"
        if target_dir.exists():
            shutil.rmtree(target_dir)

        facts_src = root / "facts"
        if not (facts_src / "lock.json").is_file():
            raise RuntimeError(f"Missing required fact lock file: {facts_src / 'lock.json'}")

        server_json_src = root / "server.json"
        if not server_json_src.is_file():
            raise RuntimeError(f"Missing required MCP registry manifest: {server_json_src}")

        facts_dst = target_dir / "facts"
        facts_dst.mkdir(parents=True, exist_ok=True)
        for src_file in sorted(facts_src.rglob("*.json")):
            if src_file.is_file():
                rel = src_file.relative_to(facts_src)
                dst_file = facts_dst / rel
                dst_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_file, dst_file)

        shutil.copy2(server_json_src, target_dir / "server.json")

        roadmap_json_src = root / "roadmap.json"
        if roadmap_json_src.is_file():
            shutil.copy2(roadmap_json_src, target_dir / "roadmap.json")


setup(cmdclass={"build_py": BundleFactsBuildPy})
