/-
  HKRules.Rules.IRD.MachineryDepreciation
  Clean-room formalization of Inland Revenue Ordinance (Cap. 112) Part 6 (ss.39B-39D),
  s.16G, s.16H(1), s.16I (Schedule 17 Parts 1 & 3), and Inland Revenue Rules (Cap. 112A) Rule 2:
  - Part 6 Plant & Machinery Pooling System: 60% Initial Allowance (IA) on qualifying capital
    additions plus 10% / 20% / 30% Annual Allowance (AA) on the reduced pool balance
    (yielding 64% / 68% / 72% effective Year-1 allowance rather than additive 70% / 80% / 90%)
  - s.16G prescribed fixed assets and s.16H(1) / s.16I environmental protection machinery &
    environment-friendly vehicles 100% immediate write-offs
  - Leased-out exclusion routing s.16G and s.16H(1) / s.16I assets back into Part 6 pooling
  - s.39D disposal proceeds reduction and balancing charge when proceeds exceed pool balance
-/

import HKRules.Kernel.Money

namespace HKRules.Rules.IRD.MachineryDepreciation

open HKRules.Kernel.Money

/-- Cap. 112 s.39B statutory Initial Allowance rate (`60%`). -/
def initialAllowanceRatePct : Nat := 60

/-- Cap. 112A Rule 2 statutory Annual Allowance reducing-balance pool rates (`10%`, `20%`, `30%`). -/
inductive PoolRate where
  | r10
  | r20
  | r30
  deriving Repr, DecidableEq

/-- Percentage integer (`10`, `20`, or `30`) corresponding to a `PoolRate`. -/
def PoolRate.toPct : PoolRate → Nat
  | .r10 => 10
  | .r20 => 20
  | .r30 => 30

/-- Parse an integer percentage (`10`, `20`, or `30`) into a `PoolRate`. -/
def parsePoolRatePct : Nat → Option PoolRate
  | 10 => some .r10
  | 20 => some .r20
  | 30 => some .r30
  | _ => none

/-- Cap. 112 machinery / fixed-asset tax depreciation classification. -/
inductive AssetTreatment where
  | pool10pct
  | pool20pct
  | pool30pct
  | s16gPrescribedFixedAsset
  | s16iEnvironmental
  deriving Repr, DecidableEq

/-- Map a Cap. 112A Rule 2 `PoolRate` to its direct Part 6 `AssetTreatment`. -/
def PoolRate.toPoolTreatment : PoolRate → AssetTreatment
  | .r10 => .pool10pct
  | .r20 => .pool20pct
  | .r30 => .pool30pct

/-- Canonical wire slug matching `cap112_depreciation.py`. -/
def AssetTreatment.toSlug : AssetTreatment → String
  | .pool10pct => "pool_10pct"
  | .pool20pct => "pool_20pct"
  | .pool30pct => "pool_30pct"
  | .s16gPrescribedFixedAsset => "s16g_prescribed_fixed_asset"
  | .s16iEnvironmental => "s16i_environmental"

/-- Parse a canonical wire slug into an `AssetTreatment`. -/
def parseAssetTreatment (s : String) : Option AssetTreatment :=
  match s.trimAscii.toString with
  | "pool_10pct" => some .pool10pct
  | "pool_20pct" => some .pool20pct
  | "pool_30pct" => some .pool30pct
  | "s16g_prescribed_fixed_asset" => some .s16gPrescribedFixedAsset
  | "s16i_environmental" => some .s16iEnvironmental
  | _ => none

/-- Input parameters for Cap. 112 machinery / fixed-asset depreciation evaluation. -/
structure DepreciationInput where
  assetTreatment : AssetTreatment
  isLeasedOut : Bool := false
  fallbackPoolRate : PoolRate := .r30
  openingWdvCents : Cents := 0
  qualifyingAdditionsCents : Cents
  disposalProceedsCents : Cents := 0
  deriving Repr, DecidableEq

/-- Deterministic output receipt for Cap. 112 machinery / fixed-asset depreciation evaluation. -/
structure DepreciationResult where
  regimeApplied : String
  assetTreatment : AssetTreatment
  isLeasedOut : Bool
  poolRateAppliedPct : Option Nat
  immediateWriteoffCents : Cents
  initialAllowanceCents : Cents
  annualAllowanceCents : Cents
  totalDeductibleAllowanceCents : Cents
  balancingChargeCents : Cents
  closingWdvCents : Cents
  staleWeightWarning : Option String
  deriving Repr, DecidableEq

/--
  CLI / handler boundary check rejecting positive Part 6 `openingWdvCents` on non-leased
  100% immediate write-off assets (`s.16G` / `s.16I`), matching `cap112_depreciation.py`.
-/
def validateDepreciationInput (inp : DepreciationInput) : Except String Unit :=
  match inp.assetTreatment with
  | .s16gPrescribedFixedAsset | .s16iEnvironmental =>
    if !inp.isLeasedOut && decide (inp.openingWdvCents > 0) then
      .error "Immediate 100% write-off assets under s.16G / s.16I carry no Part 6 pool opening_wdv_cents (set opening_wdv_cents=0 or is_leased_out=True for Part 6 fallback)."
    else
      .ok ()
  | .pool10pct | .pool20pct | .pool30pct =>
    .ok ()

/-- Whether `inp` qualifies for a non-leased `s.16G` or `s.16H(1) / s.16I` 100% immediate write-off. -/
def isImmediateWriteoffActive (inp : DepreciationInput) : Bool :=
  match inp.assetTreatment with
  | .s16gPrescribedFixedAsset | .s16iEnvironmental => !inp.isLeasedOut
  | .pool10pct | .pool20pct | .pool30pct => false

/-- Whether `inp` triggers the leased-out exclusion fallback from `s.16G` / `s.16I` into Part 6 pooling. -/
def isLeasedFallbackTriggered (inp : DepreciationInput) : Bool :=
  match inp.assetTreatment with
  | .s16gPrescribedFixedAsset | .s16iEnvironmental => inp.isLeasedOut
  | .pool10pct | .pool20pct | .pool30pct => false

/-- Effective Part 6 Annual Allowance pool rate percentage when routed through Part 6 pooling. -/
def effectivePoolRatePct (inp : DepreciationInput) : Nat :=
  match inp.assetTreatment with
  | .pool10pct => 10
  | .pool20pct => 20
  | .pool30pct => 30
  | .s16gPrescribedFixedAsset | .s16iEnvironmental => inp.fallbackPoolRate.toPct

/-- Regime description string matching `cap112_depreciation.py` character-for-character. -/
def evalRegimeApplied (inp : DepreciationInput) : String :=
  match inp.assetTreatment, inp.isLeasedOut with
  | .s16gPrescribedFixedAsset, false =>
    "Cap. 112 s.16G 100% Immediate Write-Off for Prescribed Fixed Assets"
  | .s16iEnvironmental, false =>
    "Cap. 112 s.16H(1) / s.16I 100% Immediate Deduction for Environmental Protection Machinery & Environment-Friendly Vehicles (Sch. 17 Pt 1 & Pt 3)"
  | .s16gPrescribedFixedAsset, true =>
    let r := inp.fallbackPoolRate.toPct
    s!"Cap. 112 s.16G Leased-Out Exclusion -> Part 6 s.39B {r}% Pool (60% IA + {r}% AA)"
  | .s16iEnvironmental, true =>
    let r := inp.fallbackPoolRate.toPct
    s!"Cap. 112 s.16H(1) / s.16I Leased-Out Exclusion -> Part 6 s.39B {r}% Pool (60% IA + {r}% AA)"
  | .pool10pct, _ =>
    "Cap. 112 Part 6 s.39B Pooling System (60% IA + 10% AA on reduced balance)"
  | .pool20pct, _ =>
    "Cap. 112 Part 6 s.39B Pooling System (60% IA + 20% AA on reduced balance)"
  | .pool30pct, _ =>
    "Cap. 112 Part 6 s.39B Pooling System (60% IA + 30% AA on reduced balance)"

/-- Stale-weight trap warning matching `cap112_depreciation.py` character-for-character. -/
def evalStaleWeightWarning (inp : DepreciationInput) : Option String :=
  if isLeasedFallbackTriggered inp then
    let sectionRef :=
      if inp.assetTreatment == .s16gPrescribedFixedAsset then
        "s.16G"
      else
        "s.16H(1) / s.16I"
    let r := effectivePoolRatePct inp
    some s!"Leased-out machinery/hardware/vehicles are excluded from Cap. 112 {sectionRef} 100% immediate write-off and routed to Part 6 pooling (60% IA + {r}% AA on reduced pool)."
  else if !(isImmediateWriteoffActive inp) &&
      decide (inp.qualifyingAdditionsCents > 0) &&
      decide (inp.openingWdvCents == 0) &&
      decide (inp.disposalProceedsCents == 0) then
    let r := effectivePoolRatePct inp
    let effY1Pct := 60 + (40 * r) / 100
    some s!"Cap. 112 s.39B applies {r}% AA to the reduced pool after 60% IA ({effY1Pct}% Year-1 allowance, not {60 + r}%)."
  else
    none

/-- Total deterministic evaluator for Cap. 112 Part 6 pooling and `s.16G` / `s.16I` write-offs. -/
def evalDepreciation (inp : DepreciationInput) : DepreciationResult :=
  if isImmediateWriteoffActive inp then
    let immediateWriteoff := inp.qualifyingAdditionsCents
    let balancingCharge :=
      if inp.disposalProceedsCents > inp.openingWdvCents then
        inp.disposalProceedsCents - inp.openingWdvCents
      else
        0
    let closingWdv :=
      if inp.disposalProceedsCents > inp.openingWdvCents then
        0
      else
        inp.openingWdvCents - inp.disposalProceedsCents
    {
      regimeApplied := evalRegimeApplied inp
      assetTreatment := inp.assetTreatment
      isLeasedOut := inp.isLeasedOut
      poolRateAppliedPct := none
      immediateWriteoffCents := immediateWriteoff
      initialAllowanceCents := 0
      annualAllowanceCents := 0
      totalDeductibleAllowanceCents := immediateWriteoff
      balancingChargeCents := balancingCharge
      closingWdvCents := closingWdv
      staleWeightWarning := evalStaleWeightWarning inp
    }
  else
    let ratePct := effectivePoolRatePct inp
    let ia := (inp.qualifyingAdditionsCents * initialAllowanceRatePct) / 100
    let poolAfterIa := inp.openingWdvCents + (inp.qualifyingAdditionsCents - ia)
    let balancingCharge :=
      if inp.disposalProceedsCents > poolAfterIa then
        inp.disposalProceedsCents - poolAfterIa
      else
        0
    let reducedPool := poolAfterIa - inp.disposalProceedsCents
    let aa :=
      if inp.disposalProceedsCents > poolAfterIa then
        0
      else
        (reducedPool * ratePct) / 100
    let closingWdv :=
      if inp.disposalProceedsCents > poolAfterIa then
        0
      else
        reducedPool - aa
    {
      regimeApplied := evalRegimeApplied inp
      assetTreatment := inp.assetTreatment
      isLeasedOut := inp.isLeasedOut
      poolRateAppliedPct := some ratePct
      immediateWriteoffCents := 0
      initialAllowanceCents := ia
      annualAllowanceCents := aa
      totalDeductibleAllowanceCents := ia + aa
      balancingChargeCents := balancingCharge
      closingWdvCents := closingWdv
      staleWeightWarning := evalStaleWeightWarning inp
    }

/--
  Cap. 112 Part 6 & `s.16G` / `s.16I` basis conservation theorem:
  Across every `AssetTreatment` mode and `isLeasedOut` flag, opening WDV plus qualifying
  additions plus any s.39D balancing charge equals disposal proceeds plus total deductible
  allowances plus closing WDV.
-/
theorem depreciation_pool_basis_conservation (inp : DepreciationInput) :
    let r := evalDepreciation inp
    inp.openingWdvCents + inp.qualifyingAdditionsCents + r.balancingChargeCents =
      inp.disposalProceedsCents + r.totalDeductibleAllowanceCents + r.closingWdvCents := by
  unfold evalDepreciation initialAllowanceRatePct Cents
  dsimp
  split
  · dsimp
    split <;> omega
  · dsimp
    split
    · omega
    · unfold effectivePoolRatePct PoolRate.toPct
      cases inp.assetTreatment <;> cases inp.fallbackPoolRate <;> dsimp <;> omega

/--
  Cap. 112 s.39B Year-1 reducing-balance theorem (`64%` / `68%` / `72%`, never additive `70%` / `80%` / `90%`):
  With zero opening WDV and zero disposal proceeds:
  1. For arbitrary `additions : Cents`, Year-1 total deductible allowances are bounded above by
     `(additions * 64) / 100`, `(additions * 68) / 100`, and `(additions * 72) / 100`.
  2. On exact whole dollars (`additions = dollars * 100`), Year-1 total deductible allowances equal
     `dollars * 64`, `dollars * 68`, and `dollars * 72` cents (`64%`, `68%`, `72%`).
  3. Whenever `additions ≥ 100` (`≥ HK$1.00`), Year-1 allowances are strictly less than the
     naive additive rates `(additions * 70) / 100`, `(additions * 80) / 100`, and `(additions * 90) / 100`.
-/
theorem year1_reducing_balance_64_68_72_never_additive (additions : Cents) (dollars : Nat) :
    let r10 := evalDepreciation { assetTreatment := .pool10pct, qualifyingAdditionsCents := additions }
    let r20 := evalDepreciation { assetTreatment := .pool20pct, qualifyingAdditionsCents := additions }
    let r30 := evalDepreciation { assetTreatment := .pool30pct, qualifyingAdditionsCents := additions }
    let d10 := evalDepreciation { assetTreatment := .pool10pct, qualifyingAdditionsCents := dollars * 100 }
    let d20 := evalDepreciation { assetTreatment := .pool20pct, qualifyingAdditionsCents := dollars * 100 }
    let d30 := evalDepreciation { assetTreatment := .pool30pct, qualifyingAdditionsCents := dollars * 100 }
    r10.totalDeductibleAllowanceCents ≤ (additions * 64) / 100 ∧
      r20.totalDeductibleAllowanceCents ≤ (additions * 68) / 100 ∧
      r30.totalDeductibleAllowanceCents ≤ (additions * 72) / 100 ∧
      d10.totalDeductibleAllowanceCents = dollars * 64 ∧
      d20.totalDeductibleAllowanceCents = dollars * 68 ∧
      d30.totalDeductibleAllowanceCents = dollars * 72 ∧
      (100 ≤ additions →
        r10.totalDeductibleAllowanceCents < (additions * 70) / 100 ∧
          r20.totalDeductibleAllowanceCents < (additions * 80) / 100 ∧
          r30.totalDeductibleAllowanceCents < (additions * 90) / 100) := by
  unfold evalDepreciation isImmediateWriteoffActive effectivePoolRatePct initialAllowanceRatePct Cents
  simp only [Bool.false_eq_true, ↓reduceIte, Nat.zero_add, Nat.sub_zero, Nat.not_lt_zero]
  refine ⟨by omega, by omega, by omega, by omega, by omega, by omega, ?_⟩
  intro hGe
  exact ⟨by omega, by omega, by omega⟩

/--
  Cap. 112 s.39D balancing charge complementarity theorem:
  Whenever a positive balancing charge arises, both closing WDV and Annual Allowance are zero;
  conversely, whenever closing WDV is positive, the balancing charge is zero.
-/
theorem balancing_charge_and_closing_wdv_complementary (inp : DepreciationInput) :
    let r := evalDepreciation inp
    (0 < r.balancingChargeCents → r.closingWdvCents = 0 ∧ r.annualAllowanceCents = 0) ∧
      (0 < r.closingWdvCents → r.balancingChargeCents = 0) := by
  unfold evalDepreciation Cents
  dsimp
  split
  · dsimp
    split <;> omega
  · dsimp
    split <;> omega

/--
  Cap. 112 `s.16G` / `s.16H(1)` & `s.16I` leased-out exclusion routing theorem:
  Leasing out a prescribed fixed asset (`s.16G`) or environmental machinery / vehicle (`s.16I`)
  disqualifies the 100% immediate write-off (`immediateWriteoffCents = 0`) and produces the
  exact Part 6 initial allowance, annual allowance, total deductible allowance, balancing charge,
  and closing WDV of the configured `fallbackPoolRate` pool.
-/
theorem s16g_s16i_leased_out_routes_to_part6_pool
    (inp : DepreciationInput)
    (hLeased : inp.isLeasedOut = true)
    (hImmediate :
      inp.assetTreatment = .s16gPrescribedFixedAsset ∨
        inp.assetTreatment = .s16iEnvironmental) :
    let r := evalDepreciation inp
    let p :=
      evalDepreciation
        { inp with
          assetTreatment := inp.fallbackPoolRate.toPoolTreatment
          isLeasedOut := false }
    r.immediateWriteoffCents = 0 ∧
      r.poolRateAppliedPct = some inp.fallbackPoolRate.toPct ∧
      r.initialAllowanceCents = p.initialAllowanceCents ∧
      r.annualAllowanceCents = p.annualAllowanceCents ∧
      r.totalDeductibleAllowanceCents = p.totalDeductibleAllowanceCents ∧
      r.balancingChargeCents = p.balancingChargeCents ∧
      r.closingWdvCents = p.closingWdvCents := by
  rcases inp with ⟨treat, leased, fb, openWdv, adds, disp⟩
  dsimp at hLeased hImmediate ⊢
  subst hLeased
  rcases hImmediate with rfl | rfl <;>
    cases fb <;>
    exact ⟨rfl, rfl, rfl, rfl, rfl, rfl, rfl⟩

end HKRules.Rules.IRD.MachineryDepreciation
