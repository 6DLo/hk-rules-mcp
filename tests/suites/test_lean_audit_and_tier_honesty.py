"""Issue #109: tier step-down, receipt proof classification, and the Lean audit gate."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import lean_audit  # noqa: E402
from hk_rules_mcp import engine  # noqa: E402
from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, KERNEL_CHECKED_EXAMPLE, LEAN_THEOREM_KINDS  # noqa: E402
from hk_rules_mcp.mcp_server import execute_tool  # noqa: E402


# --- 1. Tier step-down honesty -------------------------------------------------------------------


@pytest.mark.parametrize(("kind", "extra"), (("stock", 0), ("lease", 2)))
def test_stock_and_lease_duty_are_tier3_with_their_own_theorems(kind: str, extra: int) -> None:
    # Issue #144: stock and lease duty are proved in Lean, so they are tier3 again, and they cite only
    # Cap. 117 stock / lease theorems (not unrelated ones such as Money.mulRatioCeilDollar_whole_dollar).
    res = execute_tool(
        "hk_stamp_duty_eval",
        {
            "instrument_type": kind,
            "consideration_cents": 100_000_000,
            "execution_date": "2026-03-01",
            "secondary_cents_or_band": extra,
        },
    )
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert res["lean_theorems"]
    for name in res["lean_theorems"]:
        assert name.startswith("HKRules.Rules.Cap117.StampDuty."), name
        assert kind in name.rsplit(".", 1)[1], name
        assert LEAN_THEOREM_KINDS[name] == GENERAL_PROPERTY, name
    assert res["lean_theorem_kinds"] == {name: GENERAL_PROPERTY for name in res["lean_theorems"]}


def test_residential_stamp_duty_stays_tier3() -> None:
    res = execute_tool(
        "hk_stamp_duty_eval",
        {"instrument_type": "residential", "consideration_cents": 500_000_000, "execution_date": "2026-03-01"},
    )
    assert res["verification_tier"] == "tier3_lean4_proved"


def test_nar1_calendar_receipt_is_tier3_with_its_own_theorems() -> None:
    # Issue #143: the 42-day due date, rollovers, 3/6/9-month bands and fee are proved in Lean
    # (HKRules/Rules/Cap622/Nar1Deadline.lean), so the calendar receipt is tier3 and cites those theorems only.
    res = execute_tool(
        "hk_deadline_penalty_eval",
        {"regime": "cap622_nar1", "anchor_date": "2026-05-02", "submission_date": "2026-06-15"},
    )
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert "verification_scope_note" not in res
    assert res["lean_theorems"] == list(engine.NAR1_DEADLINE_LEAN_THEOREMS)
    for name in res["lean_theorems"]:
        assert name.startswith("HKRules.Rules.Cap622.Nar1Deadline.nar1_"), name
    assert res["lean_theorem_kinds"] == {
        name: KERNEL_CHECKED_EXAMPLE if name.endswith("_example") else GENERAL_PROPERTY for name in res["lean_theorems"]
    }
    # The raw band -> fee table keeps its tier.
    assert engine.eval_nar1("private", 1)["verification_tier"] == "tier3_lean4_proved"


def test_nar1_calendar_receipt_steps_down_outside_pinned_holiday_years() -> None:
    # Issue #143 keeps the 1823 coverage guard: outside 2025-2027 the holiday list is not pinned, so the proved
    # receipt steps down to tier1_official_vectors with a stale_weight_warning.
    res = execute_tool(
        "hk_deadline_penalty_eval",
        {"regime": "cap622_nar1", "anchor_date": "2027-11-25", "submission_date": "2028-01-06"},
    )
    assert res["raw_42d_due_date"] == "2028-01-06"
    assert res["holiday_coverage_complete"] is False
    assert res["verification_tier"] == "tier1_official_vectors"
    assert "2028" in res["stale_weight_warning"]


# --- 2. Receipt proof classification -------------------------------------------------------------


def test_receipts_classify_each_cited_theorem() -> None:
    res = execute_tool(
        "hk_stamp_duty_eval",
        {"instrument_type": "residential", "consideration_cents": 500_000_000, "execution_date": "2026-03-01"},
    )
    kinds = res["lean_theorem_kinds"]
    assert list(kinds) == res["lean_theorems"]
    assert set(kinds.values()) <= {GENERAL_PROPERTY, KERNEL_CHECKED_EXAMPLE}
    assert kinds["HKRules.Rules.Cap117.StampDuty.scale2Post2026_monotone"] == GENERAL_PROPERTY
    assert kinds["HKRules.Rules.Cap117.StampDuty.scale2Post2026_all_12_handoffs_no_drop"] == KERNEL_CHECKED_EXAMPLE


def test_every_theorem_cited_by_python_exists_and_is_classified() -> None:
    cited: set[str] = set()
    for path in (REPO_ROOT / "hk_rules_mcp").rglob("*.py"):
        if path.name == "lean_theorem_kinds.py":
            continue
        cited |= set(re.findall(r"\"(HKRules\.[A-Za-z0-9_.]+)\"", path.read_text(encoding="utf-8")))
    assert cited
    assert sorted(cited - set(LEAN_THEOREM_KINDS)) == []


# --- 3. Lean audit gate --------------------------------------------------------------------------


def test_static_lean_audit_passes_on_repo() -> None:
    assert lean_audit.main(["--source", "--checks", "--kinds"]) == 0


def test_comments_and_strings_do_not_trigger_banned_tokens(tmp_path: Path) -> None:
    src = tmp_path / "Ok.lean"
    src.write_text(
        '/- we never use sorry or stop here /- nested -/ -/\n'
        "-- native_decide #eval run_cmd elab macro syntax @[init] IO.Process is banned\n"
        'def msg : String := "rolls forward and stops; sorry #eval run_cmd elab macro syntax @[init] IO.FS.readFile"\n'
        "theorem t : 1 = 1 := rfl\n",
        encoding="utf-8",
    )
    assert lean_audit.scan_banned([src]) == []


@pytest.mark.parametrize(
    ("snippet", "label"),
    (
        ("theorem t : 1 = 2 := by\n  sorry\n", "sorry"),
        ("theorem t : 1 = 1 := by\n  stop\n  rfl\n", "stop"),
        ("set_option debug.skipKernelTC true\n", "set_option debug.*"),
        ("theorem t : 1 = 1 := by native_decide\n", "native_decide"),
        ("axiom cheat : False\n", "axiom declaration"),
        ("#eval 1 + 1\n", "#eval"),
        ("def x := 1;#eval 2\n", "#eval"),
        ("run_cmd pure ()\n", "run_cmd"),
        ("theorem t : True := by run_tac pure ()\n", "run_tac/run_meta"),
        ("def x := run_meta pure ()\n", "run_tac/run_meta"),
        ("elab \"foo\" : term => pure default\n", "elab"),
        ("elab_rules : term | `(1) => pure default\n", "elab"),
        ("def x := term_elab\n", "elab"),
        ("def x := command_elab\n", "elab"),
        ("macro \"m\" : term => `(1)\n", "macro"),
        ("macro_rules | `(1) => `(1)\n", "macro"),
        ("syntax \"s\" : term\n", "syntax"),
        ("declare_syntax_cat mycat\n", "syntax"),
        ("initialize x : Nat := 1\n", "initialize"),
        ("builtin_initialize x : Nat := 1\n", "initialize"),
        ("@[init foo]\ndef x : Unit := ()\n", "init attribute"),
        ("@[simp, init foo]\ndef x : Unit := ()\n", "init attribute"),
        ("attribute [init foo] bar\n", "init attribute"),
        ("@[builtin_init foo]\ndef x : Unit := ()\n", "init attribute"),
        ("@[extern \"c_fn\"]\ndef x : Unit := ()\n", "extern/implemented_by"),
        ("@[implemented_by f]\ndef x : Unit := ()\n", "extern/implemented_by"),
        ("def f := IO.Process.spawn\n", "IO.Process/FS/getEnv"),
        ("def f := IO . Process.spawn\n", "IO.Process/FS/getEnv"),
        ("def g := IO. /-c-/ FS.readFile\n", "IO.Process/FS/getEnv"),
        ("def h := IO.getEnv\n", "IO.Process/FS/getEnv"),
        ("open IO in def f := 1\n", "open IO"),
        ("def p := System . FilePath.mk\n", "System.FilePath"),
        ("def r := Lean.Elab.runFrontend\n", "Lean.Elab"),
    ),
)
def test_banned_tokens_are_reported(tmp_path: Path, snippet: str, label: str) -> None:
    src = tmp_path / "Bad.lean"
    src.write_text(snippet, encoding="utf-8")
    problems = lean_audit.scan_banned([src])
    assert any(f"`{label}`" in p for p in problems), problems


def test_source_audit_fails_before_emitting_generated_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bad = tmp_path / "Bad.lean"
    bad.write_text("#eval 1 + 1\n", encoding="utf-8")
    out_file = tmp_path / "ChecksGen.lean"
    monkeypatch.setattr(lean_audit, "lean_sources", lambda: [bad])
    rc = lean_audit.main(["--source", "--emit-checks", str(out_file)])
    assert rc == 1
    assert not out_file.exists()


def test_check_sh_runs_lean_source_audit_before_lake_build() -> None:
    src = (REPO_ROOT / "scripts" / "check.sh").read_text(encoding="utf-8")
    audit_idx = src.find("lean_audit.py --source --emit-generated")
    build_idx = src.find("lake build HKRules")
    assert audit_idx != -1, "scripts/check.sh must invoke lean_audit.py --source --emit-generated"
    assert build_idx != -1 and audit_idx < build_idx, "source audit must run before lake build"


def test_public_theorem_names_and_kinds(tmp_path: Path) -> None:
    src = tmp_path / "Demo.lean"
    src.write_text(
        "namespace A.B\n"
        "private theorem hidden (n : Nat) : n = n := rfl\n"
        "theorem general (n : Nat) : n + 0 = n := by simp\n"
        "theorem closed : 2 + 2 = 4 := by decide\n"
        "theorem forall_stmt : ∀ n : Nat, n = n := fun _ => rfl\n"
        "end A.B\n",
        encoding="utf-8",
    )
    assert lean_audit.public_theorems([src]) == {
        "A.B.closed": KERNEL_CHECKED_EXAMPLE,
        "A.B.forall_stmt": GENERAL_PROPERTY,
        "A.B.general": GENERAL_PROPERTY,
    }


def test_struct_literal_assign_does_not_truncate_before_forall(tmp_path: Path) -> None:
    src = tmp_path / "Struct.lean"
    src.write_text(
        "namespace Demo\n"
        "theorem clamped_route :\n"
        "    (f { year := 2026, month := 1, day := 31 } = { year := 2026, month := 2, day := 28 }) ∧\n"
        "    (∀ n : Nat, n = n) := by\n"
        "  decide\n"
        "end Demo\n",
        encoding="utf-8",
    )
    assert lean_audit.public_theorems([src]) == {
        "Demo.clamped_route": GENERAL_PROPERTY,
    }
    assert (
        LEAN_THEOREM_KINDS["HKRules.Rules.IRD.FundTransition2026.s64_one_month_clamped_deadline_routing"]
        == GENERAL_PROPERTY
    )


def test_mutual_and_partial_end_namespace_stack(tmp_path: Path) -> None:
    src = tmp_path / "Scope.lean"
    src.write_text(
        "namespace A.B\n"
        "mutual\n"
        "theorem inside_mutual : 1 = 1 := rfl\n"
        "end\n"
        "theorem still_in_ab : 2 = 2 := rfl\n"
        "end B\n"
        "theorem now_in_a (n : Nat) : n = n := rfl\n"
        "end A\n",
        encoding="utf-8",
    )
    assert lean_audit.public_theorems([src]) == {
        "A.B.inside_mutual": KERNEL_CHECKED_EXAMPLE,
        "A.B.still_in_ab": KERNEL_CHECKED_EXAMPLE,
        "A.now_in_a": GENERAL_PROPERTY,
    }


def test_axioms_log_allowlist_and_coverage() -> None:
    log = (
        "info: .lake/build/ChecksGen.lean:9:0: 'A.ok' depends on axioms: [propext,\n Classical.choice,\n Quot.sound]\n"
        "info: .lake/build/ChecksGen.lean:10:0: 'A.pure' does not depend on any axioms\n"
        "info: .lake/build/ChecksGen.lean:11:0: 'A.bad' depends on axioms: [propext, sorryAx]\n"
    )
    assert lean_audit.parse_axioms_log(log) == {
        "A.ok": {"propext", "Classical.choice", "Quot.sound"},
        "A.pure": set(),
        "A.bad": {"propext", "sorryAx"},
    }
    problems = lean_audit.check_axioms_log(log, ["A.ok", "A.pure", "A.bad", "A.missing"])
    assert "A.bad depends on non-allowlisted axioms: sorryAx" in problems
    assert "no `#print axioms` output for A.missing" in problems
    assert lean_audit.check_axioms_log(log.split("info: .lake/build/ChecksGen.lean:11")[0], ["A.ok", "A.pure"]) == []


def test_axioms_log_distinguishes_benign_error_word_from_lean_diagnostic() -> None:
    benign_log = (
        "info: .lake/build/ChecksGen.lean:9:0: 'A.zero_error_bound' does not depend on any axioms\n"
        "-- note: no rounding error observed\n"
    )
    assert lean_audit.check_axioms_log(benign_log, ["A.zero_error_bound"]) == []

    diag_log = (
        "info: .lake/build/ChecksGen.lean:9:0: 'A.ok' does not depend on any axioms\n"
        ".lake/build/ChecksGen.lean:10:0: error: Unknown identifier `A.missing`\n"
    )
    problems = lean_audit.check_axioms_log(diag_log, ["A.ok"])
    assert "Lean reported an error while elaborating generated ChecksGen.lean" in problems


# --- 4. Fragment loader & generated ChecksGen / HKRulesRegistry (#169) ---------------------------


def test_load_lean_theorem_kinds_rejects_duplicates_and_invalid_kinds(tmp_path: Path) -> None:
    import json

    from hk_rules_mcp.lean_theorem_kinds import load_lean_theorem_kinds

    frag_dir = tmp_path / "kinds"
    frag_dir.mkdir()
    (frag_dir / "a.json").write_text(json.dumps({"HKRules.Rules.A.t1": GENERAL_PROPERTY}), encoding="utf-8")
    (frag_dir / "b.json").write_text(json.dumps({"HKRules.Rules.A.t1": KERNEL_CHECKED_EXAMPLE}), encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate theorem kind entry"):
        load_lean_theorem_kinds(frag_dir)

    (frag_dir / "b.json").write_text(json.dumps({"HKRules.Rules.B.t2": "bogus_kind"}), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid theorem kind"):
        load_lean_theorem_kinds(frag_dir)

    (frag_dir / "b.json").write_text(json.dumps({"HKRules.Rules.B.t2": KERNEL_CHECKED_EXAMPLE}), encoding="utf-8")
    assert load_lean_theorem_kinds(frag_dir) == {
        "HKRules.Rules.A.t1": GENERAL_PROPERTY,
        "HKRules.Rules.B.t2": KERNEL_CHECKED_EXAMPLE,
    }


def test_module_to_fragment_name_and_kind_fragment_checks(tmp_path: Path) -> None:
    assert lean_audit.module_to_fragment_name("HKRules.Rules.Cap117.StampDuty") == "cap117_stamp_duty.json"
    assert lean_audit.module_to_fragment_name("HKRules.Kernel.ClaimAudit") == "kernel_claim_audit.json"

    mod_dir = tmp_path / "HKRules" / "Rules" / "Demo"
    mod_dir.mkdir(parents=True)
    src = mod_dir / "Widget.lean"
    src.write_text(
        "namespace HKRules.Rules.Demo.Widget\n"
        "theorem widget_mono (n : Nat) : n ≤ n := Nat.le_refl n\n"
        "end HKRules.Rules.Demo.Widget\n",
        encoding="utf-8",
    )
    kinds_dir = tmp_path / "lean_kinds"
    written, removed = lean_audit.write_kind_fragments(kinds_dir=kinds_dir, paths=[src], root=tmp_path)
    assert written == ["demo_widget.json"]
    assert removed == []
    assert lean_audit.check_kind_fragments(kinds_dir=kinds_dir, paths=[src], root=tmp_path) == []

    # Stale fragment is detected and removed on rewrite.
    (kinds_dir / "stale_mod.json").write_text('{"HKRules.Rules.Old.t": "general_property"}\n', encoding="utf-8")
    problems = lean_audit.check_kind_fragments(kinds_dir=kinds_dir, paths=[src], root=tmp_path)
    assert any("stale_mod.json" in p for p in problems)
    _, removed2 = lean_audit.write_kind_fragments(kinds_dir=kinds_dir, paths=[src], root=tmp_path)
    assert removed2 == ["stale_mod.json"]


def test_emit_checks_and_registry_for_drop_in_plugin_module(tmp_path: Path) -> None:
    mod_dir = tmp_path / "HKRules" / "Rules" / "Cap999"
    mod_dir.mkdir(parents=True)
    plugin = mod_dir / "DropIn.lean"
    plugin.write_text(
        "namespace HKRules.Rules.Cap999.DropIn\n"
        "theorem dropin_ok (n : Nat) : n = n := rfl\n"
        "-- comment mentioning def cliCommands should be ignored\n"
        'def cliCommands : List (String × (List String → IO UInt32)) := [\n'
        '  ("cap999-dropin", fun _ => return 0)\n'
        "]\n"
        "end HKRules.Rules.Cap999.DropIn\n",
        encoding="utf-8",
    )
    checks_out = tmp_path / "ChecksGen.lean"
    reg_out = tmp_path / "HKRulesRegistry.lean"
    lean_audit.emit_checks(out_path=checks_out, paths=[plugin], root=tmp_path)
    lean_audit.emit_registry(out_path=reg_out, paths=[plugin], root=tmp_path)

    checks_text = checks_out.read_text(encoding="utf-8")
    assert "import HKRules.Rules.Cap999.DropIn" in checks_text
    assert "#print axioms HKRules.Rules.Cap999.DropIn.dropin_ok" in checks_text

    reg_text = reg_out.read_text(encoding="utf-8")
    assert "import HKRules.Rules.Cap999.DropIn" in reg_text
    assert "namespace HKRulesRegistry" in reg_text
    assert "HKRules.Rules.Cap999.DropIn.cliCommands" in reg_text

    plugins = lean_audit.discover_cli_plugins(paths=[plugin], root=tmp_path)
    assert plugins == [("HKRules.Rules.Cap999.DropIn", "HKRules.Rules.Cap999.DropIn.cliCommands", ["cap999-dropin"])]


def test_load_lean_theorem_kinds_rejects_empty_and_missing_dirs(tmp_path: Path) -> None:
    import json

    from hk_rules_mcp.lean_theorem_kinds import load_lean_theorem_kinds

    missing_dir = tmp_path / "does_not_exist"
    with pytest.raises(FileNotFoundError):
        load_lean_theorem_kinds(missing_dir)

    empty_dir = tmp_path / "empty_kinds"
    empty_dir.mkdir()
    with pytest.raises(ValueError, match="No Lean theorem-kind fragment"):
        load_lean_theorem_kinds(empty_dir)

    blank_json_dir = tmp_path / "blank_json_kinds"
    blank_json_dir.mkdir()
    (blank_json_dir / "only.json").write_text(json.dumps({}), encoding="utf-8")
    with pytest.raises(ValueError, match="contain no theorem entries"):
        load_lean_theorem_kinds(blank_json_dir)


def test_strip_comments_preserve_strings_handles_char_literals_and_primes() -> None:
    src = (
        "def q : Char := '\"'\n"
        "def a : Char := '\\''\n"
        "def s : String := \"kept--not-comment\" -- stripped\n"
        "def f' (x' : Nat) : Nat := x'\n"
    )
    out = lean_audit.strip_comments_preserve_strings(src)
    assert "def q : Char := '\"'" in out
    assert "def a : Char := '\\''" in out
    assert '"kept--not-comment"' in out
    assert "-- stripped" not in out
    assert "def f' (x' : Nat) : Nat := x'" in out


def test_extract_command_names_handles_concat_private_and_bounds() -> None:
    concat_src = (
        "def cliCommands : List (String × (List String → IO UInt32)) :=\n"
        '  [("cmd-a", fun _ => return 0)] ++\n'
        '  [("cmd-b", fun _ => return 0)]\n'
    )
    assert lean_audit._extract_command_names_from_def(concat_src, "cliCommands") == ["cmd-a", "cmd-b"]

    shadowed_src = (
        "private def cliCommands := [(\"private-cmd\", fun _ => return 0)]\n"
        "def cliCommands := [(\"public-cmd\", fun _ => return 0)]\n"
    )
    assert lean_audit._extract_command_names_from_def(shadowed_src, "cliCommands") == ["public-cmd"]

    bounded_src = (
        "def cliCommands := helper\n"
        "def other := [(\"wrong-cmd\", fun _ => return 0)]\n"
    )
    assert lean_audit._extract_command_names_from_def(bounded_src, "cliCommands") == []


def test_registry_and_coverage_fail_closed_on_empty_or_duplicate_cli_commands(tmp_path: Path) -> None:
    mod_dir = tmp_path / "HKRules" / "Rules" / "Demo"
    mod_dir.mkdir(parents=True)

    # Seed enough public theorems so check_checks_coverage reaches the CLI command checks.
    filler = mod_dir / "Filler.lean"
    thms = "\n".join(f"theorem filler_{idx} (n : Nat) : n = n := rfl" for idx in range(30))
    filler.write_text(f"namespace HKRules.Rules.Demo.Filler\n{thms}\nend HKRules.Rules.Demo.Filler\n", encoding="utf-8")

    bad_empty = mod_dir / "EmptyCli.lean"
    bad_empty.write_text(
        "namespace HKRules.Rules.Demo.EmptyCli\n"
        "def cliCommands : List (String × (List String → IO UInt32)) := []\n"
        "end HKRules.Rules.Demo.EmptyCli\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="no statically extractable commands"):
        lean_audit.render_registry_lean(paths=[bad_empty], root=tmp_path)
    empty_probs = lean_audit.check_checks_coverage(root=tmp_path)
    assert any("EmptyCli" in p and "no statically extractable commands" in p for p in empty_probs)

    bad_empty.write_text(
        "namespace HKRules.Rules.Demo.EmptyCli\n"
        "def cliCommands : List (String × (List String → IO UInt32)) := helperList\n"
        "end HKRules.Rules.Demo.EmptyCli\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="no statically extractable commands"):
        lean_audit.render_registry_lean(paths=[bad_empty], root=tmp_path)

    bad_empty.write_text(
        "namespace HKRules.Rules.Demo.EmptyCli\n"
        "def cliCommands : List (String × (List String → IO UInt32)) := [\n"
        '  ("dup", fun _ => return 0),\n'
        '  ("dup", fun _ => return 0)\n'
        "]\n"
        "end HKRules.Rules.Demo.EmptyCli\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicate CLI command `dup`"):
        lean_audit.render_registry_lean(paths=[bad_empty], root=tmp_path)
    dup_probs = lean_audit.check_checks_coverage(root=tmp_path)
    assert any("duplicate CLI command `dup`" in p for p in dup_probs)

    # Cross-module duplicate CLI command check.
    bad_empty.write_text(
        "namespace HKRules.Rules.Demo.EmptyCli\n"
        'def cliCommands := [("shared", fun _ => return 0)]\n'
        "end HKRules.Rules.Demo.EmptyCli\n",
        encoding="utf-8",
    )
    other = mod_dir / "OtherCli.lean"
    other.write_text(
        "namespace HKRules.Rules.Demo.OtherCli\n"
        'def cliCommands := [("shared", fun _ => return 0)]\n'
        "end HKRules.Rules.Demo.OtherCli\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicate CLI command `shared`"):
        lean_audit.render_registry_lean(paths=[bad_empty, other], root=tmp_path)


def test_referenced_theorems_audits_rules_lean_and_ignores_comments(tmp_path: Path) -> None:
    mod_dir = tmp_path / "HKRules" / "Rules" / "Demo"
    mod_dir.mkdir(parents=True)
    lean_file = mod_dir / "Demo.lean"
    thms = "\n".join(f"theorem ok_{idx} (n : Nat) : n = n := rfl" for idx in range(30))
    lean_file.write_text(
        "namespace HKRules.Rules.Demo\n"
        f"{thms}\n"
        '-- "HKRules.Rules.Demo.commented_thm"\n'
        'def receipt : String := "HKRules.Rules.Demo.missing_thm"\n'
        "end HKRules.Rules.Demo\n",
        encoding="utf-8",
    )
    probs = lean_audit.check_checks_coverage(root=tmp_path)
    assert any("HKRules.Rules.Demo.missing_thm" in p for p in probs)
    assert not any("commented_thm" in p for p in probs)

    # HKRules/Kernel/*.lean citations are also audited (matching ClaimAudit.lean).
    kernel_dir = tmp_path / "HKRules" / "Kernel"
    kernel_dir.mkdir(parents=True)
    (kernel_dir / "ClaimDemo.lean").write_text(
        'def receipt : String := "HKRules.Kernel.ClaimDemo.missing_kernel_thm"\n',
        encoding="utf-8",
    )
    kernel_probs = lean_audit.check_checks_coverage(root=tmp_path)
    assert any("HKRules.Kernel.ClaimDemo.missing_kernel_thm" in p for p in kernel_probs)


def test_extract_command_names_handles_indent_doc_comment_and_multiline_strings() -> None:
    indented = (
        "namespace Foo\n"
        "\n"
        '  def cliCommands := [("a", fun _ => return 0)]\n'
        "  def other := 1\n"
        "end Foo\n"
    )
    assert lean_audit._extract_command_names_from_def(indented, "cliCommands") == ["a"]

    doc_above = (
        "/-- Drop-in CLI command table auto-registered by HKRulesRegistry. -/\n"
        "def cliCommands : List (String × (List String → IO UInt32)) := [\n"
        '  ("a", fun _ => do\n'
        "    open Nat in\n"
        "    return 0)\n"
        "]\n"
    )
    no_comments = lean_audit.strip_comments_preserve_strings(doc_above)
    no_strings = lean_audit.strip_comments_and_strings(doc_above)
    assert (
        lean_audit._extract_command_names_from_def(
            no_comments, "cliCommands", code_no_strings=no_strings
        )
        == ["a"]
    )

    multiline_decoy = (
        'def helpText : String := "\n'
        "def cliCommands := []\n"
        '"\n'
        "def cliCommands := [\n"
        '  ("real-cmd", fun _ =>\n'
        '    let _ := "\n'
        "def decoy := 1\n"
        "end Fake\n"
        '"\n'
        "    return 0)\n"
        "]\n"
    )
    assert (
        lean_audit._extract_command_names_from_def(
            lean_audit.strip_comments_preserve_strings(multiline_decoy),
            "cliCommands",
            code_no_strings=lean_audit.strip_comments_and_strings(multiline_decoy),
        )
        == ["real-cmd"]
    )


def test_core_commands_empty_duplicate_and_plugin_collision_rejected(tmp_path: Path) -> None:
    hk_dir = tmp_path / "HKRules"
    mod_dir = hk_dir / "Rules" / "Demo"
    mod_dir.mkdir(parents=True)
    main_file = hk_dir / "Main.lean"
    plugin_file = mod_dir / "PluginCli.lean"
    plugin_file.write_text(
        "namespace HKRules.Rules.Demo.PluginCli\n"
        'def cliCommands := [("clash", fun _ => return 0)]\n'
        "end HKRules.Rules.Demo.PluginCli\n",
        encoding="utf-8",
    )

    main_file.write_text("private def coreCommands := helperList\n", encoding="utf-8")
    with pytest.raises(ValueError, match="coreCommands .* no statically extractable commands"):
        lean_audit.render_registry_lean(paths=[plugin_file], root=tmp_path)
    assert any("coreCommands" in p for p in lean_audit.check_checks_coverage(root=tmp_path))

    main_file.write_text(
        'private def coreCommands := [("dup", fun _ => return 0), ("dup", fun _ => return 0)]\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicate CLI command `dup`"):
        lean_audit.render_registry_lean(paths=[plugin_file], root=tmp_path)

    main_file.write_text(
        'private def coreCommands := [("clash", fun _ => return 0)]\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicate CLI command `clash`"):
        lean_audit.render_registry_lean(paths=[plugin_file], root=tmp_path)
    assert any("duplicate CLI command `clash`" in p for p in lean_audit.check_checks_coverage(root=tmp_path))
