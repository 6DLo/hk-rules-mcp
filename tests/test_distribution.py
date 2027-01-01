"""Distribution, wheel/sdist self-containment, CLI stdio default, and release workflow supply-chain tests."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

import hk_rules_mcp  # noqa: E402
from hk_rules_mcp.mcp_server import SERVER_INFO, cli_main, load_lock, main  # noqa: E402


def test_cli_version_and_mutually_exclusive_transport_flags(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_cli:
        cli_main(["--version"])
    assert exc_cli.value.code == 0
    out_cli = capsys.readouterr().out.strip()
    assert out_cli == f"hk-rules-mcp {hk_rules_mcp.__version__}"
    assert SERVER_INFO["version"] == hk_rules_mcp.__version__

    with pytest.raises(SystemExit) as exc_mod:
        main(["--version"])
    assert exc_mod.value.code == 0
    assert capsys.readouterr().out.strip() == f"hk-rules-mcp {hk_rules_mcp.__version__}"

    with pytest.raises(SystemExit) as exc_conflict:
        cli_main(["--stdio", "--http"])
    assert exc_conflict.value.code == 2
    capsys.readouterr()


def test_cli_main_defaults_to_stdio_without_flags() -> None:
    req_lines = (
        "\n".join(
            [
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
                json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 2,
                        "method": "tools/call",
                        "params": {
                            "name": "hk_stamp_duty_eval",
                            "arguments": {
                                "instrument_type": "residential",
                                "consideration_cents": 10_500_000_000,
                                "execution_date": "2026-06-15",
                            },
                        },
                    }
                ),
            ]
        )
        + "\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", "from hk_rules_mcp.mcp_server import cli_main; raise SystemExit(cli_main([]))"],
        cwd=str(REPO_ROOT),
        input=req_lines,
        text=True,
        capture_output=True,
        check=True,
        timeout=15,
    )
    assert proc.stderr == ""
    responses = [json.loads(ln) for ln in proc.stdout.strip().splitlines()]
    assert len(responses) == 2
    assert responses[0]["result"]["serverInfo"] == {"name": "hk-rules-mcp", "version": hk_rules_mcp.__version__}
    assert responses[1]["result"]["structuredContent"]["duty_cents"] == 575_000_000


def test_stdio_malformed_json_batch_and_non_numeric_port_env() -> None:
    env = os.environ.copy()
    for bad_port in ("", "not-a-port"):
        env["PORT"] = bad_port
        ver_proc = subprocess.run(
            [sys.executable, "-c", "from hk_rules_mcp.mcp_server import cli_main; raise SystemExit(cli_main(['--version']))"],
            cwd=str(REPO_ROOT),
            env=env,
            text=True,
            capture_output=True,
            check=True,
            timeout=15,
        )
        assert ver_proc.stdout.strip() == f"hk-rules-mcp {hk_rules_mcp.__version__}"

        req_lines = "\n".join(
            [
                "{malformed json",
                json.dumps([]),
                json.dumps(["not-an-object"]),
                json.dumps(
                    [
                        {"jsonrpc": "2.0", "id": 1, "method": "ping"},
                        {"jsonrpc": "2.0", "method": "notifications/initialized"},
                        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
                    ]
                ),
            ]
        ) + "\n"
        stdio_proc = subprocess.run(
            [sys.executable, "-c", "from hk_rules_mcp.mcp_server import cli_main; raise SystemExit(cli_main(['--stdio']))"],
            cwd=str(REPO_ROOT),
            env=env,
            input=req_lines,
            text=True,
            capture_output=True,
            check=True,
            timeout=15,
        )
        assert stdio_proc.stderr == ""
        out_lines = [json.loads(ln) for ln in stdio_proc.stdout.strip().splitlines()]
        assert len(out_lines) == 4
        assert out_lines[0] == {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        assert out_lines[1]["error"]["code"] == -32600
        assert out_lines[2]["error"]["code"] == -32600
        assert out_lines[3] == [
            {"jsonrpc": "2.0", "id": 1, "result": {}},
            {"jsonrpc": "2.0", "id": 2, "result": {}},
        ]


def test_wheel_and_sdist_bundle_locked_facts_and_run_outside_repo(tmp_path: Path) -> None:
    build_root = tmp_path / "build_work"
    stale_file = build_root / "lib" / "hk_rules_mcp" / "_data" / "stale_leftover.json"
    stale_file.parent.mkdir(parents=True, exist_ok=True)
    stale_file.write_text("{}", encoding="utf-8")

    dist_dir = tmp_path / "dist"
    build_proc = subprocess.run(
        [
            sys.executable,
            "setup.py",
            "build",
            "--build-base",
            str(build_root),
            "bdist_wheel",
            "--dist-dir",
            str(dist_dir),
            "--bdist-dir",
            str(tmp_path / "bdist_tmp"),
            "sdist",
            "--dist-dir",
            str(dist_dir),
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert build_proc.returncode == 0, f"Wheel/sdist build failed:\n{build_proc.stderr}"

    # Working tree must remain completely untouched (no hk_rules_mcp/_data generated in-place)
    assert not (REPO_ROOT / "hk_rules_mcp" / "_data").exists()

    wheels = list(dist_dir.glob("hk_rules_mcp-*.whl"))
    sdists = list(dist_dir.glob("hk_rules_mcp-*.tar.gz"))
    assert len(wheels) == 1
    assert len(sdists) == 1

    lock_doc = load_lock()

    with tarfile.open(sdists[0], "r:gz") as tf:
        sdist_names = set(tf.getnames())
    prefix = f"hk_rules_mcp-{hk_rules_mcp.__version__}"
    for rel in ("LICENSE", "README.md", "pyproject.toml", "setup.py", "server.json", "facts/lock.json"):
        assert f"{prefix}/{rel}" in sdist_names, f"Missing {rel} in sdist archive"
    for pin in lock_doc["pins"]:
        assert f"{prefix}/{pin['file']}" in sdist_names, f"Missing {pin['file']} in sdist archive"
    for pin_frag in sorted((REPO_ROOT / "facts" / "pins").glob("*.json")):
        rel_frag = pin_frag.relative_to(REPO_ROOT).as_posix()
        assert f"{prefix}/{rel_frag}" in sdist_names, f"Missing {rel_frag} in sdist archive"
    kind_frags = sorted((REPO_ROOT / "hk_rules_mcp" / "lean_kinds").glob("*.json"))
    assert len(kind_frags) >= 40
    for kind_frag in kind_frags:
        rel_kind = kind_frag.relative_to(REPO_ROOT).as_posix()
        assert f"{prefix}/{rel_kind}" in sdist_names, f"Missing {rel_kind} in sdist archive"

    site_pkgs = tmp_path / "isolated_site_packages"
    site_pkgs.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(wheels[0]) as zf:
        wheel_names = set(zf.namelist())
        assert "hk_rules_mcp/rules/__init__.py" in wheel_names
        assert "hk_rules_mcp/_data/server.json" in wheel_names
        assert "hk_rules_mcp/_data/facts/lock.json" in wheel_names
        assert "hk_rules_mcp/_data/stale_leftover.json" not in wheel_names
        # Never pollute top-level site-packages with bare facts/, server/, or server.json
        assert not any(n.startswith(("facts/", "server/")) or n == "server.json" for n in wheel_names)

        ep_files = [n for n in wheel_names if n.endswith(".dist-info/entry_points.txt")]
        assert len(ep_files) == 1
        ep_text = zf.read(ep_files[0]).decode("utf-8")
        assert "hk-rules-mcp = hk_rules_mcp.mcp_server:cli_main" in ep_text

        for pin in lock_doc["pins"]:
            rel_path = Path(pin["file"]).as_posix()
            assert rel_path.startswith("facts/")
            bundled_path = f"hk_rules_mcp/_data/{rel_path}"
            assert bundled_path in wheel_names, f"Missing bundled fact {bundled_path} in wheel"
            raw_bytes = zf.read(bundled_path)
            assert hashlib.sha256(raw_bytes).hexdigest() == pin["sha256"]

        for fact_json in sorted((REPO_ROOT / "facts").rglob("*.json")):
            rel_fact = fact_json.relative_to(REPO_ROOT).as_posix()
            bundled_fact = f"hk_rules_mcp/_data/{rel_fact}"
            assert bundled_fact in wheel_names, f"Missing bundled JSON {bundled_fact} in wheel"
            assert hashlib.sha256(zf.read(bundled_fact)).hexdigest() == hashlib.sha256(
                fact_json.read_bytes()
            ).hexdigest()

        for kind_frag in kind_frags:
            rel_kind = kind_frag.relative_to(REPO_ROOT).as_posix()
            assert rel_kind in wheel_names, f"Missing theorem-kind fragment {rel_kind} in wheel"
            assert hashlib.sha256(zf.read(rel_kind)).hexdigest() == hashlib.sha256(
                kind_frag.read_bytes()
            ).hexdigest()

        zf.extractall(site_pkgs)

    isolated_cwd = tmp_path / "empty_cwd"
    isolated_cwd.mkdir()
    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{site_pkgs}{os.pathsep}{existing_pp}" if existing_pp else str(site_pkgs)

    probe_code = """
import json, pathlib, sys
import hk_rules_mcp
from fastapi.testclient import TestClient
from hk_rules_mcp import mcp_server

expected_root = pathlib.Path(sys.argv[1]).resolve()
pkg_file = pathlib.Path(mcp_server.__file__).resolve()
assert pkg_file.is_relative_to(expected_root), f"Loaded non-isolated module: {pkg_file} (expected under {expected_root})"
assert not (pkg_file.parent.parent / "facts").exists()

manifest = mcp_server.execute_tool("hk_rules_manifest", {})
assert manifest["gazetted_holidays_loaded"] >= 50
assert len(manifest["fact_lock"]["pins"]) >= 6

housing = mcp_server.execute_tool(
    "hk_housing_eval",
    {
        "scheme": "prh",
        "household_size": 1,
        "monthly_gross_income_cents": 1_323_000,
        "net_asset_cents": 29_500_000,
        "application_date": "2026-04-01",
    },
)
assert housing["eligible"] is True
assert housing["fact_provenance"][0]["file"] == "facts/ha_income_asset_limits.json"

visa = mcp_server.execute_tool(
    "hk_visa_eval",
    {"scheme": "ttps", "university_name": "HKU", "work_experience_years": 3},
)
assert visa["eligible"] is True
assert visa["university_verified"] is True
assert visa["matched_university_en"] == "University of Hong Kong"
assert visa["fact_provenance"][0]["file"] == "facts/immd_eligible_universities.json"

stamp = mcp_server.execute_tool(
    "hk_stamp_duty_eval",
    {"instrument_type": "residential", "consideration_cents": 460_000_000, "execution_date": "2026-06-15"},
)
assert stamp["duty_cents"] == 7_750_000
assert stamp["fact_provenance"][0]["file"] == "facts/cap117_stamp_duty_20260226.json"

nar1 = mcp_server.execute_tool(
    "hk_deadline_penalty_eval",
    {"regime": "cap622_nar1", "anchor_date": "2026-11-13", "submission_date": "2026-12-28", "company_category": "private"},
)
assert nar1["is_on_time"] is True
assert nar1["fee_cents"] == 10_500

wk = TestClient(mcp_server.app).get("/.well-known/mcp.json")
assert wk.status_code == 200
assert wk.json()["name"] == "io.github.DUCKJAIII/hk-rules-mcp"
assert wk.json()["packages"][0]["identifier"] == "hk-rules-mcp"
print("ISOLATED_WHEEL_OK")
"""
    proc = subprocess.run(
        [sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, sys.argv[1])\n{probe_code}", str(site_pkgs)],
        cwd=str(isolated_cwd),
        env=env,
        text=True,
        capture_output=True,
        check=True,
        timeout=15,
    )
    assert "ISOLATED_WHEEL_OK" in proc.stdout


def test_setup_bundles_facts_pins_subdirs_and_rejects_missing_lock_or_manifest(tmp_path: Path) -> None:
    staging = tmp_path / "pkg_staging"
    staging.mkdir()
    for fname in ("setup.py", "pyproject.toml", "README.md", "LICENSE", "MANIFEST.in", "server.json"):
        shutil.copy2(REPO_ROOT / fname, staging / fname)
    shutil.copytree(REPO_ROOT / "hk_rules_mcp", staging / "hk_rules_mcp", ignore=shutil.ignore_patterns("__pycache__", "_data"))
    shutil.copytree(REPO_ROOT / "facts", staging / "facts")

    sample_pin_file = staging / "facts" / "pins" / "sample_pin.json"
    sample_pin_file.parent.mkdir(parents=True, exist_ok=True)
    sample_pin_file.write_text(json.dumps({"pins": []}), encoding="utf-8")

    dist_dir = tmp_path / "dist"
    subprocess.run(
        [
            sys.executable,
            "setup.py",
            "build",
            "--build-base",
            str(tmp_path / "build"),
            "bdist_wheel",
            "--dist-dir",
            str(dist_dir),
            "--bdist-dir",
            str(tmp_path / "bdist"),
        ],
        cwd=str(staging),
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    wheels = list(dist_dir.glob("hk_rules_mcp-*.whl"))
    assert len(wheels) == 1
    with zipfile.ZipFile(wheels[0]) as zf:
        assert "hk_rules_mcp/_data/facts/pins/sample_pin.json" in set(zf.namelist())

    (staging / "server.json").unlink()
    missing_manifest = subprocess.run(
        [sys.executable, "setup.py", "build", "--build-base", str(tmp_path / "build2")],
        cwd=str(staging),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert missing_manifest.returncode != 0
    assert "Missing required MCP registry manifest" in missing_manifest.stderr

    shutil.copy2(REPO_ROOT / "server.json", staging / "server.json")
    (staging / "facts" / "lock.json").unlink()
    missing_lock = subprocess.run(
        [sys.executable, "setup.py", "build", "--build-base", str(tmp_path / "build3")],
        cwd=str(staging),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert missing_lock.returncode != 0
    assert "Missing required fact lock file" in missing_lock.stderr


def test_release_workflow_supply_chain_pins_and_readme_marker() -> None:
    wf_path = REPO_ROOT / ".github" / "workflows" / "release.yml"
    assert wf_path.is_file()
    wf_text = wf_path.read_text(encoding="utf-8")

    uses_targets = re.findall(r"^\s*-?\s*uses:\s*([^\s#]+)", wf_text, re.MULTILINE)
    assert len(uses_targets) >= 5
    sha_pin_re = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*@[0-9a-f]{40}$")
    for target in uses_targets:
        assert sha_pin_re.match(target), f"Unpinned GitHub Action in release.yml: {target!r}"

    assert re.search(r"MCP_PUBLISHER_LINUX_AMD64_SHA256:\s*[0-9a-f]{64}", wf_text)
    assert "sha256sum -c -" in wf_text
    assert "id-token: write" in wf_text

    readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "mcp-name: io.github.DUCKJAIII/hk-rules-mcp" in readme_text



def test_lockfiles_pin_every_package_with_sha256_hashes_and_zero_overlap() -> None:
    import tomllib

    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    req_re = re.compile(r"^([A-Za-z0-9_.-]+)==([^\s\\]+)(.*)$", re.DOTALL)
    hash_re = re.compile(r"--hash=sha256:[0-9a-f]{64}")

    def parse_lockfile(path: Path) -> dict[str, list[str]]:
        assert path.is_file(), f"Missing lockfile: {path}"
        logical_entries: list[str] = []
        buf: list[str] = []
        for raw_ln in path.read_text(encoding="utf-8").splitlines():
            ln = raw_ln.strip()
            if not ln or ln.startswith("#"):
                continue
            if ln.endswith("\\"):
                buf.append(ln[:-1].strip())
            else:
                buf.append(ln)
                logical_entries.append(" ".join(buf))
                buf = []
        assert not buf, f"Trailing line continuation in {path.name}"
        assert logical_entries, f"Empty lockfile {path.name}"

        pinned: dict[str, list[str]] = {}
        for entry in logical_entries:
            m = req_re.match(entry)
            assert m is not None, f"Unpinned requirement in {path.name}: {entry!r}"
            norm_name = m.group(1).lower().replace("_", "-")
            assert norm_name not in pinned, f"Duplicate package {norm_name!r} in {path.name}"
            hashes = hash_re.findall(m.group(3))
            assert len(hashes) >= 1, f"Missing --hash=sha256 digest for {norm_name} in {path.name}"
            pinned[norm_name] = hashes
        return pinned

    runtime_pins = parse_lockfile(REPO_ROOT / "requirements.lock")
    dev_pins = parse_lockfile(REPO_ROOT / "requirements-dev.lock")
    release_pins = parse_lockfile(REPO_ROOT / "requirements-release.lock")
    assert not (set(runtime_pins) & set(dev_pins)), "Duplicate packages across requirements.lock and requirements-dev.lock"
    assert not (set(runtime_pins) & set(release_pins)), "Duplicate packages across requirements.lock and requirements-release.lock"
    assert not (set(dev_pins) & set(release_pins)), "Duplicate packages across requirements-dev.lock and requirements-release.lock"

    combined = set(runtime_pins) | set(dev_pins)
    name_prefix_re = re.compile(r"^\s*([A-Za-z0-9_.-]+)")
    for dep in pyproject["project"]["dependencies"]:
        dep_name = name_prefix_re.match(dep).group(1).lower().replace("_", "-")
        assert dep_name in runtime_pins, f"Runtime dependency {dep_name!r} missing from requirements.lock"
    for dep in pyproject["project"]["optional-dependencies"]["dev"]:
        dep_name = name_prefix_re.match(dep).group(1).lower().replace("_", "-")
        assert dep_name in combined, f"Dev dependency {dep_name!r} missing from requirements-dev.lock"
    assert "build" in dev_pins
    assert "twine" in release_pins


def test_all_workflows_hardened_and_dependabot_configured() -> None:
    workflows_dir = REPO_ROOT / ".github" / "workflows"
    wf_files = sorted(workflows_dir.glob("*.yml"))
    assert len(wf_files) >= 5
    sha_pin_re = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*@[0-9a-f]{40}$")

    for wf_path in wf_files:
        text = wf_path.read_text(encoding="utf-8")
        uses_targets = re.findall(r"^\s*-?\s*uses:\s*([^\s#]+)", text, re.MULTILINE)
        for target in uses_targets:
            assert sha_pin_re.match(target), f"Unpinned GitHub Action in {wf_path.name}: {target!r}"

        # Every actions/checkout step must set persist-credentials: false.
        lines = text.splitlines()
        checkout_steps = 0
        for idx, line in enumerate(lines):
            m_checkout = re.match(r"^(\s*)-\s*uses:\s*actions/checkout@[0-9a-f]{40}\b", line)
            if not m_checkout:
                continue
            checkout_steps += 1
            base_indent = len(m_checkout.group(1))
            step_lines = [line]
            for follow in lines[idx + 1 :]:
                stripped = follow.strip()
                if not stripped or stripped.startswith("#"):
                    step_lines.append(follow)
                    continue
                indent = len(follow) - len(follow.lstrip(" "))
                if indent <= base_indent:
                    break
                step_lines.append(follow)
            assert any("persist-credentials: false" in ln for ln in step_lines), (
                f"Missing persist-credentials: false on actions/checkout in {wf_path.name} (line {idx + 1})"
            )
        assert checkout_steps >= 1, f"Expected actions/checkout in {wf_path.name}"

        assert not re.search(r'pip install\s+-e\s+(?:\.|"\.\[dev\]")', text), (
            f"Unpinned editable pip install remains in {wf_path.name}"
        )

    for gate_wf in ("deploy-cloudrun-hk.yml", "release.yml"):
        gate_text = (workflows_dir / gate_wf).read_text(encoding="utf-8")
        assert "bash scripts/check.sh\n" in gate_text or gate_text.rstrip().endswith("bash scripts/check.sh")
        assert "check.sh --fast" not in gate_text, f"{gate_wf} must run full check.sh, not --fast"

    dependabot_path = REPO_ROOT / ".github" / "dependabot.yml"
    assert dependabot_path.is_file()
    dependabot_text = dependabot_path.read_text(encoding="utf-8")
    for ecosystem in ("github-actions", "docker", "pip"):
        assert f'"{ecosystem}"' in dependabot_text or f"'{ecosystem}'" in dependabot_text or ecosystem in dependabot_text
