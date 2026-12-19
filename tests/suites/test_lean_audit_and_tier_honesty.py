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
from server import engine  # noqa: E402
from server.lean_theorem_kinds import GENERAL_PROPERTY, KERNEL_CHECKED_EXAMPLE, LEAN_THEOREM_KINDS  # noqa: E402
from server.mcp_server import execute_tool  # noqa: E402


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


def test_nar1_calendar_receipt_is_tier2_but_band_lookup_stays_tier3() -> None:
    res = execute_tool(
        "hk_deadline_penalty_eval",
        {"regime": "cap622_nar1", "anchor_date": "2026-05-02", "submission_date": "2026-06-15"},
    )
    assert res["verification_tier"] == "tier2_boundary_swept"
    assert "Python-only" in res["verification_scope_note"]
    # The raw band -> fee table that Lean does model keeps its tier.
    assert engine.eval_nar1("private", 1)["verification_tier"] == "tier3_lean4_proved"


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
    for path in (REPO_ROOT / "server").rglob("*.py"):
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
        "-- native_decide is banned\n"
        'def msg : String := "rolls forward and stops; sorry"\n'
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
    ),
)
def test_banned_tokens_are_reported(tmp_path: Path, snippet: str, label: str) -> None:
    src = tmp_path / "Bad.lean"
    src.write_text(snippet, encoding="utf-8")
    problems = lean_audit.scan_banned([src])
    assert any(f"`{label}`" in p for p in problems), problems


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
        "info: tests/Checks.lean:9:0: 'A.ok' depends on axioms: [propext,\n Classical.choice,\n Quot.sound]\n"
        "info: tests/Checks.lean:10:0: 'A.pure' does not depend on any axioms\n"
        "info: tests/Checks.lean:11:0: 'A.bad' depends on axioms: [propext, sorryAx]\n"
    )
    assert lean_audit.parse_axioms_log(log) == {
        "A.ok": {"propext", "Classical.choice", "Quot.sound"},
        "A.pure": set(),
        "A.bad": {"propext", "sorryAx"},
    }
    problems = lean_audit.check_axioms_log(log, ["A.ok", "A.pure", "A.bad", "A.missing"])
    assert "A.bad depends on non-allowlisted axioms: sorryAx" in problems
    assert "no `#print axioms` output for A.missing" in problems
    assert lean_audit.check_axioms_log(log.split("info: tests/Checks.lean:11")[0], ["A.ok", "A.pure"]) == []


def test_axioms_log_distinguishes_benign_error_word_from_lean_diagnostic() -> None:
    benign_log = (
        "info: tests/Checks.lean:9:0: 'A.zero_error_bound' does not depend on any axioms\n"
        "-- note: no rounding error observed\n"
    )
    assert lean_audit.check_axioms_log(benign_log, ["A.zero_error_bound"]) == []

    diag_log = (
        "info: tests/Checks.lean:9:0: 'A.ok' does not depend on any axioms\n"
        "tests/Checks.lean:10:0: error: Unknown identifier `A.missing`\n"
    )
    problems = lean_audit.check_axioms_log(diag_log, ["A.ok"])
    assert "Lean reported an error while elaborating tests/Checks.lean" in problems
