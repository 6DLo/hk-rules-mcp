/-
  HKRules.Rules.IRD.SalariesDeductions
  Clean-room formalization of Inland Revenue Ordinance (Cap. 112) Part 4A concessionary
  Salaries Tax deductions for Years of Assessment 2025/26 and 2026/27:
  - Cap. 112 s.26K Voluntary Health Insurance Scheme (VHIS) HK$8,000 (`800,000` cents)
    strict per-insured-person deduction ceiling with zero cross-person subsidy
  - Cap. 112 s.12(1)(e) / s.12(6) Self-Education Expenses HK$100,000 (`10,000,000` cents)
    annual deduction ceiling
  - Cap. 112 s.26X / s.26Z(1) / s.26ZA Domestic Rents Deduction HK$100,000 (`10,000,000` cents)
    standard ceiling, HK$120,000 (`12,000,000` cents) newborn enhanced ceiling, and 1/N
    co-tenant ceiling reduction across `1..16` co-tenants
  - Combined Salaries Tax progressive (2%-17%) vs. two-tier standard-rate (15%/16%)
    monotonicity across MPF, s.26O/s.26S QDAP+TVC, VHIS, self-education, and domestic rent
  - YA 2025/26 one-off 100% tax reduction (maximum HK$3,000 per case) on the final tax
-/

import HKRules.Kernel.Money
import HKRules.Kernel.Json
import HKRules.Rules.IRD.Tax2026

/-- Lifted binary predicate across equal-length lists (`Forall₂`, pure Lean 4 core). -/
inductive List.Forall₂ {α β : Type u} (R : α → β → Prop) : List α → List β → Prop where
  | nil : List.Forall₂ R [] []
  | cons {a : α} {b : β} {as : List α} {bs : List β} :
      R a b → List.Forall₂ R as bs → List.Forall₂ R (a :: as) (b :: bs)

namespace HKRules.Rules.IRD.SalariesDeductions

open HKRules.Kernel.Money
open HKRules.Kernel.Json
open HKRules.Rules.IRD.Tax2026

/-- Canonical rule identifier matching `eval_tax("salaries", ...)` in `hk_rules_mcp/engine.py`. -/
def salariesDeductionsRuleId : String := "ird.salaries_tax.2026_27"

/-- Canonical regime label matching `eval_tax("salaries", ...)` in `hk_rules_mcp/engine.py`. -/
def salariesDeductionsRegimeApplied : String :=
  "IRD 2025/26 & 2026/27 Salaries Tax (lower of 2%-17% progressive vs 15%/16% standard)"

/-- CLI maximum number of VHIS insured persons accepted per taxpayer (`32`). -/
def maxVhisInsuredPersons : Nat := 32

/-- CLI maximum number of domestic-rent co-tenants under Cap. 112 s.26Z(1) (`16`). -/
def maxDomesticRentCotenants : Nat := 16

/-- Cap. 112 s.26K per-insured-person VHIS annual deduction ceiling: HK$8,000 (`800,000` cents). -/
def vhisPerPersonCapCents : Nat := 800000

/-- Cap a single insured person's qualifying VHIS premiums at HK$8,000 (`800,000` cents). -/
def evalCappedVhisPerson (v : Nat) : Nat :=
  min v vhisPerPersonCapCents

/-- Aggregate allowable VHIS deduction across a list of insured persons' qualifying premiums. -/
def evalCappedVhisCents (xs : List Nat) : Nat :=
  (xs.map evalCappedVhisPerson).foldl (· + ·) 0

/-- Cap. 112 s.12(1)(e) / s.12(6) self-education expenses annual ceiling: HK$100,000 (`10,000,000` cents). -/
def selfEducationCapCents : Nat := 10000000

/-- Cap qualifying self-education expenses at HK$100,000 (`10,000,000` cents). -/
def evalCappedSelfEducationCents (s : Nat) : Nat :=
  min s selfEducationCapCents

/-- Cap. 112 s.26Z standard annual domestic rents deduction ceiling: HK$100,000 (`10,000,000` cents). -/
def domesticRentStandardCapCents : Nat := 10000000

/-- Cap. 112 s.26ZA newborn enhanced annual domestic rents deduction ceiling: HK$120,000 (`12,000,000` cents). -/
def domesticRentNewbornCapCents : Nat := 12000000

/--
  Cap. 112 s.26Z(1) / s.26ZA per-taxpayer domestic rent deduction ceiling:
  standard HK$100,000 or newborn HK$120,000 divided in proportion to the number of co-tenants
  (`max 1 cotenants` so total evaluation remains division-by-zero safe).
-/
def evalDomesticRentCapCents (newborn : Bool) (cotenants : Nat) : Nat :=
  (if newborn then domesticRentNewbornCapCents else domesticRentStandardCapCents) / (max 1 cotenants)

/-- Cap qualifying domestic rent paid against the s.26Z(1) / s.26ZA co-tenant-adjusted ceiling. -/
def evalCappedDomesticRentCents (rent : Nat) (newborn : Bool) (cotenants : Nat := 1) : Nat :=
  min rent (evalDomesticRentCapCents newborn cotenants)

/-- Input record for Salaries Tax evaluation with Part 4A concessionary deductions. -/
structure SalariesWithDeductionsInput where
  gross : Nat
  mpf : Nat := 0
  otherDed : Nat := 0
  allow : Nat := 0
  qdap : Nat := 0
  tvc : Nat := 0
  vhis : List Nat := []
  selfEdu : Nat := 0
  rent : Nat := 0
  newborn : Bool := false
  cotenants : Nat := 1
  taxReductionMaxPerCaseCents : Nat := 0
  deriving Repr, DecidableEq

/-- Deterministic output record for Salaries Tax evaluation with Part 4A concessionary deductions. -/
structure SalariesWithDeductionsResult where
  mpfDedCents : Nat
  cappedQdapTvcCents : Nat
  cappedVhisCents : Nat
  cappedSelfEducationCents : Nat
  domesticRentCapCents : Nat
  cappedDomesticRentCents : Nat
  domesticRentCotenants : Nat
  netIncomeCents : Nat
  netChargeableIncomeCents : Nat
  progressiveCents : Nat
  standardRateCents : Nat
  taxBeforeReductionCents : Nat
  taxReductionCents : Nat
  taxPayableCents : Nat
  standardRateCapped : Bool
  deriving Repr, DecidableEq

/--
  Evaluate 2025/26 & 2026/27 Hong Kong Salaries Tax after mandatory MPF (`HK$18,000`),
  other statutory deductions, shared `QDAP + TVC` (`HK$60,000`), per-person `VHIS` (`HK$8,000` each),
  self-education (`HK$100,000`), and co-tenant-adjusted domestic rent (`HK$100,000 / N` or `HK$120,000 / N`).
  `taxPayableCents` is the final tax after the one-off reduction (`taxReductionMaxPerCaseCents = 0` for none).
-/
def evalSalariesWithDeductions (inp : SalariesWithDeductionsInput) :
    SalariesWithDeductionsResult :=
  let mpfDed := min inp.mpf 1800000
  let cappedQdapTvc := evalCappedQdapTvcCents inp.qdap inp.tvc
  let cappedVhis := evalCappedVhisCents inp.vhis
  let cappedSelfEdu := evalCappedSelfEducationCents inp.selfEdu
  let rentCap := evalDomesticRentCapCents inp.newborn inp.cotenants
  let cappedRent := evalCappedDomesticRentCents inp.rent inp.newborn inp.cotenants
  let netInc :=
    inp.gross -
      (mpfDed + inp.otherDed + cappedQdapTvc + cappedVhis + cappedSelfEdu + cappedRent)
  let nci := netInc - inp.allow
  let prog := evalSalariesProgressiveCents nci
  let std := evalSalariesStandardCents netInc
  let assessed := if prog ≤ std then prog else std
  let standardRateCapped := decide (std < prog)
  {
    mpfDedCents := mpfDed
    cappedQdapTvcCents := cappedQdapTvc
    cappedVhisCents := cappedVhis
    cappedSelfEducationCents := cappedSelfEdu
    domesticRentCapCents := rentCap
    cappedDomesticRentCents := cappedRent
    domesticRentCotenants := inp.cotenants
    netIncomeCents := netInc
    netChargeableIncomeCents := nci
    progressiveCents := prog
    standardRateCents := std
    taxBeforeReductionCents := assessed
    taxReductionCents := evalOneOffReductionCents assessed inp.taxReductionMaxPerCaseCents
    taxPayableCents := evalTaxAfterReductionCents assessed inp.taxReductionMaxPerCaseCents
    standardRateCapped := standardRateCapped
  }

private theorem foldl_add_shift (ys : List Nat) (acc : Nat) :
    ys.foldl (· + ·) acc = acc + ys.foldl (· + ·) 0 := by
  induction ys generalizing acc with
  | nil =>
    simp [List.foldl]
  | cons y rest ih =>
    dsimp [List.foldl]
    rw [ih (acc + y), ih (0 + y)]
    omega

private theorem foldl_add_cons (y : Nat) (ys : List Nat) :
    (y :: ys).foldl (· + ·) 0 = y + ys.foldl (· + ·) 0 := by
  dsimp [List.foldl]
  rw [foldl_add_shift ys (0 + y)]
  omega

private theorem evalCappedVhisCents_nil :
    evalCappedVhisCents [] = 0 :=
  rfl

private theorem evalCappedVhisCents_cons (v : Nat) (rest : List Nat) :
    evalCappedVhisCents (v :: rest) = evalCappedVhisPerson v + evalCappedVhisCents rest := by
  unfold evalCappedVhisCents
  dsimp [List.map]
  exact foldl_add_cons (evalCappedVhisPerson v) (rest.map evalCappedVhisPerson)

private theorem evalCappedVhisPerson_le_cap (v : Nat) :
    evalCappedVhisPerson v ≤ 800000 := by
  unfold evalCappedVhisPerson vhisPerPersonCapCents
  exact Nat.min_le_right v 800000

private theorem evalCappedVhisPerson_le_self (v : Nat) :
    evalCappedVhisPerson v ≤ v := by
  unfold evalCappedVhisPerson vhisPerPersonCapCents
  exact Nat.min_le_left v 800000

private theorem evalCappedVhisPerson_eq_cap_of_ge {v : Nat} (hv : 800000 ≤ v) :
    evalCappedVhisPerson v = 800000 := by
  unfold evalCappedVhisPerson vhisPerPersonCapCents
  omega

private theorem min_monotone_left {a b cap : Nat} (h : a ≤ b) :
    min a cap ≤ min b cap := by
  omega

private theorem min_monotone_both {r1 r2 c1 c2 : Nat} (hr : r1 ≤ r2) (hc : c1 ≤ c2) :
    min r1 c1 ≤ min r2 c2 := by
  omega

private theorem evalCappedVhisPerson_monotone {a b : Nat} (h : a ≤ b) :
    evalCappedVhisPerson a ≤ evalCappedVhisPerson b := by
  unfold evalCappedVhisPerson
  exact min_monotone_left h

private theorem evalCappedVhisCents_forall2_monotone {xs ys : List Nat}
    (h : List.Forall₂ (· ≤ ·) xs ys) :
    evalCappedVhisCents xs ≤ evalCappedVhisCents ys := by
  induction h with
  | nil =>
    rw [evalCappedVhisCents_nil]
    exact Nat.le_refl 0
  | cons hxy _ ih =>
    rw [evalCappedVhisCents_cons, evalCappedVhisCents_cons]
    exact Nat.add_le_add (evalCappedVhisPerson_monotone hxy) ih

private theorem evalCappedSelfEducationCents_monotone {a b : Nat} (h : a ≤ b) :
    evalCappedSelfEducationCents a ≤ evalCappedSelfEducationCents b := by
  unfold evalCappedSelfEducationCents
  exact min_monotone_left h

private theorem max_one_eq_of_ge_one {cotenants : Nat} (hCot : 1 ≤ cotenants) :
    max 1 cotenants = cotenants := by
  omega

private theorem domesticRentBaseCap_monotone_newborn {n1 n2 : Bool}
    (hNew : n1 = true → n2 = true) :
    (if n1 then domesticRentNewbornCapCents else domesticRentStandardCapCents) ≤
      (if n2 then domesticRentNewbornCapCents else domesticRentStandardCapCents) := by
  cases n1 with
  | false =>
    cases n2 with
    | false => exact Nat.le_refl domesticRentStandardCapCents
    | true =>
      dsimp
      unfold domesticRentStandardCapCents domesticRentNewbornCapCents
      decide
  | true =>
    have hn2 : n2 = true := hNew rfl
    subst hn2
    exact Nat.le_refl _

private theorem evalDomesticRentCapCents_monotone_newborn
    {n1 n2 : Bool} (cotenants : Nat) (hNew : n1 = true → n2 = true) :
    evalDomesticRentCapCents n1 cotenants ≤ evalDomesticRentCapCents n2 cotenants := by
  unfold evalDomesticRentCapCents
  exact Nat.div_le_div_right (domesticRentBaseCap_monotone_newborn hNew)

private theorem evalCappedDomesticRentCents_monotone
    {r1 r2 : Nat} {n1 n2 : Bool} (cotenants : Nat)
    (hr : r1 ≤ r2) (hn : n1 = true → n2 = true) :
    evalCappedDomesticRentCents r1 n1 cotenants ≤
      evalCappedDomesticRentCents r2 n2 cotenants := by
  unfold evalCappedDomesticRentCents
  exact min_monotone_both hr (evalDomesticRentCapCents_monotone_newborn cotenants hn)

private theorem salaries_standard_monotone {a b : Nat} (h : a ≤ b) :
    evalSalariesStandardCents a ≤ evalSalariesStandardCents b := by
  unfold evalSalariesStandardCents
  by_cases ha : a ≤ 500000000 <;> by_cases hb : b ≤ 500000000
  · simp only [ha, hb, ↓reduceIte]
    exact Nat.div_le_div_right (Nat.mul_le_mul_right 15 h)
  · simp only [ha, hb, ↓reduceIte]
    have h1 : (a * 15) / 100 ≤ (500000000 * 15) / 100 :=
      Nat.div_le_div_right (Nat.mul_le_mul_right 15 ha)
    have h2 : (500000000 * 15) / 100 = 75000000 := by decide
    rw [h2] at h1
    exact Nat.le_trans h1 (Nat.le_add_right 75000000 (((b - 500000000) * 16) / 100))
  · exfalso
    exact ha (Nat.le_trans h hb)
  · simp only [ha, hb, ↓reduceIte]
    have hSub : a - 500000000 ≤ b - 500000000 := Nat.sub_le_sub_right h 500000000
    have hMul : (a - 500000000) * 16 ≤ (b - 500000000) * 16 := Nat.mul_le_mul_right 16 hSub
    exact Nat.add_le_add_left (Nat.div_le_div_right hMul) 75000000

private theorem min_ite_monotone {p1 p2 s1 s2 : Nat} (hp : p1 ≤ p2) (hs : s1 ≤ s2) :
    (if p1 ≤ s1 then p1 else s1) ≤ (if p2 ≤ s2 then p2 else s2) := by
  by_cases h1 : p1 ≤ s1 <;> by_cases h2 : p2 ≤ s2 <;> simp only [h1, h2, ↓reduceIte] <;> omega

/--
  Theorem 1 (`vhis_per_person_no_cross_subsidy`):
  Under Cap. 112 s.26K, allowable VHIS deductions never exceed `HK$8,000 * N` (`800000 * xs.length`)
  or the raw premium sum `xs.foldl (· + ·) 0`, and once an insured person reaches the `HK$8,000`
  (`800,000` cents) ceiling, any excess premium on that person (`v1 ≥ 800000` vs. `v1' ≥ 800000`)
  leaves the aggregate allowable VHIS deduction across `(v1 :: rest)` unchanged (zero cross-person subsidy).
-/
theorem vhis_per_person_no_cross_subsidy
    (xs rest : List Nat) (v1 v1' : Nat) :
    evalCappedVhisCents xs ≤ 800000 * xs.length ∧
      evalCappedVhisCents xs ≤ xs.foldl (· + ·) 0 ∧
      (800000 ≤ v1 → 800000 ≤ v1' →
        evalCappedVhisCents (v1 :: rest) = evalCappedVhisCents (v1' :: rest)) := by
  have hBounds :
      evalCappedVhisCents xs ≤ 800000 * xs.length ∧
        evalCappedVhisCents xs ≤ xs.foldl (· + ·) 0 := by
    induction xs with
    | nil =>
      rw [evalCappedVhisCents_nil]
      exact ⟨Nat.zero_le _, Nat.le_refl 0⟩
    | cons x tail ih =>
      rw [evalCappedVhisCents_cons, foldl_add_cons]
      dsimp [List.length]
      have hCap := evalCappedVhisPerson_le_cap x
      have hSelf := evalCappedVhisPerson_le_self x
      have hLen : 800000 * (tail.length + 1) = 800000 + 800000 * tail.length := by
        rw [Nat.mul_add, Nat.mul_one, Nat.add_comm]
      constructor
      · rw [hLen]
        exact Nat.add_le_add hCap ih.1
      · exact Nat.add_le_add hSelf ih.2
  refine ⟨hBounds.1, hBounds.2, ?_⟩
  intro hv1 hv1'
  rw [evalCappedVhisCents_cons, evalCappedVhisCents_cons]
  rw [evalCappedVhisPerson_eq_cap_of_ge hv1, evalCappedVhisPerson_eq_cap_of_ge hv1']

/--
  Theorem 2 (`s26x_domestic_rent_newborn_and_cotenant_ceiling`):
  Under Cap. 112 s.26X / s.26Z(1) / s.26ZA, for `cotenants ≥ 1` and
  `baseCap = if newborn then 12000000 else 10000000`, each co-tenant's allowable domestic rent
  deduction is bounded by `baseCap / cotenants`, and the `cotenants`-fold aggregate ceiling across
  all `N` co-tenants never exceeds `baseCap` (`cotenants * (baseCap / cotenants) ≤ baseCap`).
-/
theorem s26x_domestic_rent_newborn_and_cotenant_ceiling
    (rent : Nat) (newborn : Bool) (cotenants : Nat) (hCot : 1 ≤ cotenants) :
    let baseCap := if newborn then 12000000 else 10000000
    evalCappedDomesticRentCents rent newborn cotenants ≤ baseCap / cotenants ∧
      cotenants * (baseCap / cotenants) ≤ baseCap := by
  dsimp
  have hMax : max 1 cotenants = cotenants := max_one_eq_of_ge_one hCot
  have hCapEq :
      evalDomesticRentCapCents newborn cotenants =
        (if newborn then 12000000 else 10000000) / cotenants := by
    unfold evalDomesticRentCapCents domesticRentNewbornCapCents domesticRentStandardCapCents
    rw [hMax]
  constructor
  · unfold evalCappedDomesticRentCents
    rw [hCapEq]
    exact Nat.min_le_right rent _
  · exact Nat.mul_div_le (if newborn then 12000000 else 10000000) cotenants

/--
  Theorem 3 (`s26za_newborn_ceiling_dominates_standard`):
  Under Cap. 112 s.26ZA, qualifying for the newborn enhanced domestic rent ceiling (`newborn = true`,
  `HK$120,000 / N`) always yields an allowable domestic rent deduction at least as large as the
  standard `s.26Z` ceiling (`newborn = false`, `HK$100,000 / N`) for every `rent` and `cotenants ≥ 1`.
-/
theorem s26za_newborn_ceiling_dominates_standard
    (rent cotenants : Nat) (hCot : 1 ≤ cotenants) :
    evalCappedDomesticRentCents rent false cotenants ≤
      evalCappedDomesticRentCents rent true cotenants := by
  let _ := hCot
  exact evalCappedDomesticRentCents_monotone cotenants (Nat.le_refl rent) (fun h => Bool.noConfusion h)

/--
  Theorem 4 (`concessionary_deductions_monotone_reduce_salaries_tax`):
  Pointwise non-decreasing VHIS schedules (`List.Forall₂ (· ≤ ·) xs ys`) monotonically increase
  `evalCappedVhisCents`, and for any two taxpayer profiles `inp1` and `inp2` sharing the same
  `gross`, `mpf`, `otherDed`, `allow`, one-off reduction maximum, and `cotenants ≥ 1`, increasing any combination of `qdap`,
  `tvc`, allowable `vhis`, `selfEdu`, `rent`, or `newborn` eligibility monotonically reduces (never
  increases) final `taxPayableCents` (after any one-off reduction) across both progressive (`2%-17%`) and standard (`15%/16%`) regimes.
-/
theorem concessionary_deductions_monotone_reduce_salaries_tax
    (inp1 inp2 : SalariesWithDeductionsInput)
    (hGross : inp1.gross = inp2.gross)
    (hMpf : inp1.mpf = inp2.mpf)
    (hOther : inp1.otherDed = inp2.otherDed)
    (hAllow : inp1.allow = inp2.allow)
    (hReduction : inp1.taxReductionMaxPerCaseCents = inp2.taxReductionMaxPerCaseCents)
    (hCotEq : inp1.cotenants = inp2.cotenants)
    (hCotGe : 1 ≤ inp1.cotenants)
    (hQdap : inp1.qdap ≤ inp2.qdap)
    (hTvc : inp1.tvc ≤ inp2.tvc)
    (hVhis : evalCappedVhisCents inp1.vhis ≤ evalCappedVhisCents inp2.vhis)
    (hSelfEdu : inp1.selfEdu ≤ inp2.selfEdu)
    (hRent : inp1.rent ≤ inp2.rent)
    (hNewborn : inp1.newborn = true → inp2.newborn = true) :
    (∀ {xs ys : List Nat},
      List.Forall₂ (· ≤ ·) xs ys → evalCappedVhisCents xs ≤ evalCappedVhisCents ys) ∧
      (evalSalariesWithDeductions inp2).taxPayableCents ≤
        (evalSalariesWithDeductions inp1).taxPayableCents := by
  let _ := hCotGe
  refine ⟨fun hForall => evalCappedVhisCents_forall2_monotone hForall, ?_⟩
  unfold evalSalariesWithDeductions
  dsimp only
  have hMpfDed : min inp1.mpf 1800000 ≤ min inp2.mpf 1800000 := by
    rw [hMpf]
    exact Nat.le_refl _
  have hOtherLe : inp1.otherDed ≤ inp2.otherDed := by
    rw [hOther]
    exact Nat.le_refl _
  have hQdapTvc :
      evalCappedQdapTvcCents inp1.qdap inp1.tvc ≤ evalCappedQdapTvcCents inp2.qdap inp2.tvc :=
    qdap_tvc_shared_cap_monotone hQdap hTvc
  have hSelf :
      evalCappedSelfEducationCents inp1.selfEdu ≤ evalCappedSelfEducationCents inp2.selfEdu :=
    evalCappedSelfEducationCents_monotone hSelfEdu
  have hRentDed :
      evalCappedDomesticRentCents inp1.rent inp1.newborn inp1.cotenants ≤
        evalCappedDomesticRentCents inp2.rent inp2.newborn inp2.cotenants := by
    rw [← hCotEq]
    exact evalCappedDomesticRentCents_monotone inp1.cotenants hRent hNewborn
  have hTotalDed :
      min inp1.mpf 1800000 + inp1.otherDed + evalCappedQdapTvcCents inp1.qdap inp1.tvc +
          evalCappedVhisCents inp1.vhis + evalCappedSelfEducationCents inp1.selfEdu +
          evalCappedDomesticRentCents inp1.rent inp1.newborn inp1.cotenants ≤
        min inp2.mpf 1800000 + inp2.otherDed + evalCappedQdapTvcCents inp2.qdap inp2.tvc +
          evalCappedVhisCents inp2.vhis + evalCappedSelfEducationCents inp2.selfEdu +
          evalCappedDomesticRentCents inp2.rent inp2.newborn inp2.cotenants :=
    Nat.add_le_add
      (Nat.add_le_add
        (Nat.add_le_add
          (Nat.add_le_add (Nat.add_le_add hMpfDed hOtherLe) hQdapTvc)
          hVhis)
        hSelf)
      hRentDed
  have hNetLe :
      inp2.gross -
          (min inp2.mpf 1800000 + inp2.otherDed + evalCappedQdapTvcCents inp2.qdap inp2.tvc +
            evalCappedVhisCents inp2.vhis + evalCappedSelfEducationCents inp2.selfEdu +
            evalCappedDomesticRentCents inp2.rent inp2.newborn inp2.cotenants) ≤
        inp1.gross -
          (min inp1.mpf 1800000 + inp1.otherDed + evalCappedQdapTvcCents inp1.qdap inp1.tvc +
            evalCappedVhisCents inp1.vhis + evalCappedSelfEducationCents inp1.selfEdu +
            evalCappedDomesticRentCents inp1.rent inp1.newborn inp1.cotenants) := by
    rw [← hGross]
    exact Nat.sub_le_sub_left hTotalDed inp1.gross
  have hNciLe :
      (inp2.gross -
          (min inp2.mpf 1800000 + inp2.otherDed + evalCappedQdapTvcCents inp2.qdap inp2.tvc +
            evalCappedVhisCents inp2.vhis + evalCappedSelfEducationCents inp2.selfEdu +
            evalCappedDomesticRentCents inp2.rent inp2.newborn inp2.cotenants)) - inp2.allow ≤
        (inp1.gross -
          (min inp1.mpf 1800000 + inp1.otherDed + evalCappedQdapTvcCents inp1.qdap inp1.tvc +
            evalCappedVhisCents inp1.vhis + evalCappedSelfEducationCents inp1.selfEdu +
            evalCappedDomesticRentCents inp1.rent inp1.newborn inp1.cotenants)) - inp1.allow := by
    rw [← hAllow]
    exact Nat.sub_le_sub_right hNetLe inp1.allow
  have hProgLe := salaries_progressive_monotone hNciLe
  have hStdLe := salaries_standard_monotone hNetLe
  rw [← hReduction]
  exact (one_off_reduction_capped_and_final_tax_monotone _ (min_ite_monotone hProgLe hStdLe)).2.2

private def parseNatStrict (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseBool01Strict (label s : String) : Except String Bool :=
  match s.trimAscii.toString with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"Invalid 0/1 flag for {label}: {s}"

private def parseVhisCsvStrict (vhisCsvStr : String) : Except String (List Nat) :=
  let trimmed := vhisCsvStr.trimAscii.toString
  if trimmed.isEmpty || trimmed == "none" then
    .ok []
  else
    let parts := trimmed.splitOn ","
    if parts.length > maxVhisInsuredPersons then
      .error s!"vhis_per_person_cents list length cannot exceed {maxVhisInsuredPersons}: {parts.length}"
    else
      parts.mapM (parseNatStrict "vhis_per_person_cents")

/-- Canonical full Lean theorem identifiers emitted in Proof-Carrying JSON receipts. -/
def salariesDeductionsLeanTheorems : List String := [
  "HKRules.Rules.IRD.Tax2026.salaries_tax_never_exceeds_standard_rate",
  "HKRules.Rules.IRD.Tax2026.salaries_progressive_monotone",
  "HKRules.Rules.IRD.Tax2026.one_off_reduction_capped_and_final_tax_monotone",
  "HKRules.Rules.IRD.SalariesDeductions.vhis_per_person_no_cross_subsidy",
  "HKRules.Rules.IRD.SalariesDeductions.s26x_domestic_rent_newborn_and_cotenant_ceiling",
  "HKRules.Rules.IRD.SalariesDeductions.s26za_newborn_ceiling_dominates_standard",
  "HKRules.Rules.IRD.SalariesDeductions.concessionary_deductions_monotone_reduce_salaries_tax"
]

/--
  CLI evaluator matching:
  `hk-rules tax-deductions <gross> <mpf> <other_ded> <allow> <qdap> <tvc> <vhis_csv_or_none> <self_edu> <rent> <newborn_0_or_1> <cotenants> [<year_of_assessment>]`
  Validating `vhis.length ≤ 32` and `1 ≤ cotenants ≤ 16`.
-/
def evalTaxDeductionsCli
    (grossStr mpfStr otherDedStr allowStr qdapStr tvcStr vhisCsvStr selfEduStr rentStr newbornStr cotenantsStr :
      String) (yaStr : String := "2026/27") :
    Except String String := do
  let some maxReduction := taxReductionMaxPerCaseForYear? yaStr
    | throw s!"Unsupported year_of_assessment: {yaStr}"
  let gross ← parseNatStrict "gross_income_cents" grossStr
  let mpf ← parseNatStrict "mpf_paid_cents" mpfStr
  let otherDed ← parseNatStrict "other_deductions_cents" otherDedStr
  let allow ← parseNatStrict "allowances_cents" allowStr
  let qdap ← parseNatStrict "qdap_cents" qdapStr
  let tvc ← parseNatStrict "tvc_cents" tvcStr
  let vhisList ← parseVhisCsvStrict vhisCsvStr
  let selfEdu ← parseNatStrict "self_education_cents" selfEduStr
  let rent ← parseNatStrict "domestic_rent_cents" rentStr
  let newborn ← parseBool01Strict "domestic_rent_newborn" newbornStr
  let cotenants ← parseNatStrict "domestic_rent_cotenants" cotenantsStr
  if cotenants < 1 || cotenants > maxDomesticRentCotenants then
    .error s!"domestic_rent_cotenants must be between 1 and {maxDomesticRentCotenants}: {cotenants}"
  else
    let r := evalSalariesWithDeductions {
      gross := gross
      mpf := mpf
      otherDed := otherDed
      allow := allow
      qdap := qdap
      tvc := tvc
      vhis := vhisList
      selfEdu := selfEdu
      rent := rent
      newborn := newborn
      cotenants := cotenants
      taxReductionMaxPerCaseCents := maxReduction
    }
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr salariesDeductionsRuleId),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("regime_applied", jStr salariesDeductionsRegimeApplied),
      ("year_of_assessment", jStr yaStr),
      ("tax_before_reduction_cents", jNat r.taxBeforeReductionCents),
      ("tax_reduction_maximum_per_case_cents", jNat maxReduction),
      ("tax_reduction_cents", jNat r.taxReductionCents),
      ("tax_payable_cents", jNat r.taxPayableCents),
      ("tax_payable_hkd", jStr (formatHKD r.taxPayableCents)),
      ("progressive_cents", jNat r.progressiveCents),
      ("standard_rate_cents", jNat r.standardRateCents),
      ("standard_rate_capped", jBool r.standardRateCapped),
      ("capped_qdap_tvc_cents", jNat r.cappedQdapTvcCents),
      ("capped_vhis_cents", jNat r.cappedVhisCents),
      ("capped_self_education_cents", jNat r.cappedSelfEducationCents),
      ("capped_domestic_rent_cents", jNat r.cappedDomesticRentCents),
      ("domestic_rent_cotenants", jNat r.domesticRentCotenants),
      ("lean_theorems", jArr (salariesDeductionsLeanTheorems.map jStr))
    ])

end HKRules.Rules.IRD.SalariesDeductions
