/-
  HKRules.Rules.HousingAuthority.Eligibility2026
  Clean-room formalization of Hong Kong Housing Authority (HKHA) Public Rental Housing (PRH),
  Home Ownership Scheme (HOS), White Form Secondary Market Scheme (WSM), and Green Form
  Subsidised Home Ownership Scheme (GSH) eligibility rules (Issue #81, effective 1 April 2026):
  - Statutory 5% mandatory employee MPF deduction (< HK$7,100 exempt, half-up to nearest cent,
    capped at HK$1,500/month per earner; voluntary contributions excluded)
  - PRH 2026/27 Ordinary Family (`1..10+`) and Non-Related Elderly (`2..10+`) schedules
  - Remark (2) `2x` net asset ceiling for all-elderly (`60+`) ordinary PRH households
  - HOS 2025 / WSM 2025 White Form `1p` vs `2p+` schedules and unborn child (`>= 16` weeks)
    effective household size promotion
  - Green Form (`hos_green_form`, `gsh_green_form`) income & net asset exemptions
  - Universal Hong Kong domestic property ownership disqualification and priority-ordered
    disqualification reason emission
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.HousingAuthority.Eligibility2026

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Cap. 485 Schedule 2 monthly minimum relevant income (`HK$7,100` = `710,000` cents). -/
def haMpfMinRelevantIncomeCents : Cents := 710000

/-- Cap. 485 Schedule 3 maximum deductible mandatory MPF per earner (`HK$1,500` = `150,000` cents). -/
def haMpfMaxDeductionPerEarnerCents : Cents := 150000

/-- Maximum per-earner breakdown cardinality accepted by the Housing Authority evaluator. -/
def haMaxEarners : Nat := 16

/-- Effective date cutoff for the 2026/27 PRH income and net asset schedule (`2026-04-01`). -/
def haPrh2026Cutoff : YMD :=
  { year := 2026, month := 4, day := 1 }

/-- Supported Hong Kong Housing Authority subsidised housing schemes. -/
inductive HousingScheme where
  | prh
  | hosWhiteForm
  | wsmWhiteForm
  | hosGreenForm
  | gshGreenForm
  deriving Repr, DecidableEq

/-- Canonical snake_case identifier matching `HA_SCHEMES` in `hk_rules_mcp/engine.py`. -/
def HousingScheme.toSlug : HousingScheme → String
  | .prh => "prh"
  | .hosWhiteForm => "hos_white_form"
  | .wsmWhiteForm => "wsm_white_form"
  | .hosGreenForm => "hos_green_form"
  | .gshGreenForm => "gsh_green_form"

/-- Whether a Housing Authority scheme is Green Form (exempt from income and net asset caps). -/
def HousingScheme.isGreenForm : HousingScheme → Bool
  | .hosGreenForm | .gshGreenForm => true
  | _ => false

/-- Parse a `HousingScheme` from its canonical CLI / JSON slug. -/
def parseHousingScheme (s : String) : Option HousingScheme :=
  match s.trimAscii.toString with
  | "prh" => some .prh
  | "hos_white_form" => some .hosWhiteForm
  | "wsm_white_form" => some .wsmWhiteForm
  | "hos_green_form" => some .hosGreenForm
  | "gsh_green_form" => some .gshGreenForm
  | _ => none

/-- 5% rounded half-up to the nearest Hong Kong cent (`(c * 5 + 50) / 100`). -/
def pct5HalfUp (c : Cents) : Cents :=
  (c * 5 + 50) / 100

/--
  Statutory employee mandatory MPF deduction in exact HK cents (Housing Authority Remark 1 /
  Cap. 485 Schedules 2 & 3), mirroring `calc_statutory_employee_mpf_cents`:
  - `< HK$7,100` (`710,000` cents): `0` cents
  - `HK$7,100 .. HK$30,000`: `5%` rounded half-up to nearest cent
  - `> HK$30,000`: capped at `HK$1,500` (`150,000` cents)
-/
def calcStatutoryEmployeeMpfCents (monthlyGrossCents : Cents) : Cents :=
  if monthlyGrossCents < haMpfMinRelevantIncomeCents then
    0
  else
    let ded := pct5HalfUp monthlyGrossCents
    if haMpfMaxDeductionPerEarnerCents < ded then
      haMpfMaxDeductionPerEarnerCents
    else
      ded

/-- Clamp effective household size into schedule bucket `1..10` (`>= 10` maps to `10`). -/
def clampSizeBucket (effectiveSize : Nat) : Nat :=
  if effectiveSize ≥ 10 then 10 else effectiveSize

/-- Format schedule bucket label (`"10+"` when clamped at `10`, otherwise decimal string). -/
def formatSizeBucket (bucket : Nat) : String :=
  if bucket == 10 then "10+" else toString bucket

/--
  PRH 2026/27 Ordinary Family monthly income and base net asset limits `(incomeCents, assetCents)`
  for effective household sizes `1..10+` (effective `>= 2026-04-01`).
-/
def prhOrdinaryLimits2026 (effectiveSize : Nat) : Cents × Cents :=
  match effectiveSize with
  | 0 | 1 => (1323000, 29500000)
  | 2 => (2068000, 40000000)
  | 3 => (2587000, 52100000)
  | 4 => (3202000, 60800000)
  | 5 => (4015000, 67500000)
  | 6 => (4662000, 73100000)
  | 7 => (5140000, 78100000)
  | 8 => (5747000, 81600000)
  | 9 => (6338000, 90400000)
  | _ => (6915000, 97400000)

/--
  PRH 2026/27 Non-Related Elderly Persons household monthly income and net asset limits
  `(incomeCents, assetCents)` for effective household sizes `2..10+` (effective `>= 2026-04-01`).
-/
def prhNonRelatedElderlyLimits2026 (effectiveSize : Nat) : Cents × Cents :=
  match effectiveSize with
  | 0 | 1 | 2 => (2482000, 80000000)
  | 3 => (3104000, 104200000)
  | 4 => (3842000, 121600000)
  | 5 => (4818000, 135000000)
  | 6 => (5894000, 146200000)
  | 7 => (6168000, 156200000)
  | 8 => (6896000, 163200000)
  | 9 => (7606000, 180800000)
  | _ => (8298000, 194800000)

/--
  HOS 2025 / WSM 2025 White Form monthly income and net asset limits `(incomeCents, assetCents)`
  for single-person (`1`) vs two-or-more-person (`2+`) effective household sizes.
-/
def whiteFormLimits2025 (effectiveSize : Nat) : Cents × Cents :=
  match effectiveSize with
  | 0 | 1 => (3000000, 61500000)
  | _ => (6000000, 123000000)

/-- Sum a list of exact cent values. -/
def sumCents : List Cents → Cents
  | [] => 0
  | x :: xs => x + sumCents xs

/-- Input specification for the Housing Authority eligibility evaluator (`eval_housing`). -/
structure HousingInput where
  scheme : HousingScheme
  householdSize : Nat
  monthlyGrossIncomeCents : Option Cents := none
  mandatoryMpfDeductionCents : Option Cents := none
  earnerMonthlyGrossIncomesCents : Option (List Cents) := none
  netAssetCents : Option Cents := none
  applicationDate : YMD := haPrh2026Cutoff
  allElderly60Plus : Bool := false
  isNonRelatedElderly : Bool := false
  unbornChildren16wPlus : Nat := 0
  ownsHkDomesticProperty : Bool := false
  hasValidGreenFormOrPrhTenancy : Bool := false
  deriving Repr, DecidableEq

/-- Validate domain preconditions mirroring `eval_housing` in `hk_rules_mcp/engine.py`. -/
def validateHousingInput (inp : HousingInput) : Except String Unit := do
  if inp.householdSize < 1 then
    .error "household_size must be at least 1."
  if inp.scheme == .prh && decide (inp.applicationDate.toKey < haPrh2026Cutoff.toKey) then
    .error "PRH 2026/27 schedule requires application_date >= 2026-04-01."
  match inp.earnerMonthlyGrossIncomesCents with
  | some earners =>
    if earners.isEmpty || earners.length > haMaxEarners then
      .error s!"earner_monthly_gross_incomes_cents must be a list of 1..{haMaxEarners} integers."
    let totalGross := sumCents earners
    match inp.monthlyGrossIncomeCents with
    | some gross =>
      if gross != totalGross then
        .error "monthly_gross_income_cents conflicts with sum(earner_monthly_gross_incomes_cents)."
    | none => pure ()
  | none =>
    if (!inp.scheme.isGreenForm) && inp.monthlyGrossIncomeCents.isNone then
      .error "Either monthly_gross_income_cents or earner_monthly_gross_incomes_cents is required."
  if (!inp.scheme.isGreenForm) && inp.netAssetCents.isNone then
    .error "Missing required integer field: net_asset_cents"
  let effectiveSize := inp.householdSize + inp.unbornChildren16wPlus
  if inp.scheme == .prh && inp.isNonRelatedElderly && effectiveSize < 2 then
    .error "Non-related elderly PRH households require effective household size >= 2."

/-- Resolved gross income, deductible MPF, assessable monthly income, and optional per-earner MPF list. -/
structure ResolvedIncome where
  totalGrossCents : Cents
  deductibleMpfCents : Cents
  assessableMonthlyIncomeCents : Cents
  perEarnerMpf : Option (List Cents)
  deriving Repr, DecidableEq

/--
  Resolve household gross income, capped mandatory MPF deduction, and assessable monthly income.
  Note: depends on `householdSize` (for the declared household earner cap), never on
  `unbornChildren16wPlus` or `allElderly60Plus`.
-/
def resolveIncomeAndMpf
    (householdSize : Nat)
    (monthlyGrossIncomeCents : Option Cents)
    (mandatoryMpfDeductionCents : Option Cents)
    (earnerMonthlyGrossIncomesCents : Option (List Cents)) : ResolvedIncome :=
  match earnerMonthlyGrossIncomesCents with
  | some earners =>
    let totalGross := sumCents earners
    let perEarner := earners.map calcStatutoryEmployeeMpfCents
    let autoMpfTotal := sumCents perEarner
    let dedMpf :=
      match mandatoryMpfDeductionCents with
      | none => autoMpfTotal
      | some decl => if decl ≤ autoMpfTotal then decl else autoMpfTotal
    {
      totalGrossCents := totalGross
      deductibleMpfCents := dedMpf
      assessableMonthlyIncomeCents := totalGross - dedMpf
      perEarnerMpf := some perEarner
    }
  | none =>
    let totalGross := monthlyGrossIncomeCents.getD 0
    let dedMpf :=
      match mandatoryMpfDeductionCents with
      | none => 0
      | some decl =>
        let fivePctCap := pct5HalfUp totalGross
        let householdEarnerCap := (Nat.max 1 householdSize) * haMpfMaxDeductionPerEarnerCents
        let cap := if fivePctCap ≤ householdEarnerCap then fivePctCap else householdEarnerCap
        if decl ≤ cap then decl else cap
    {
      totalGrossCents := totalGross
      deductibleMpfCents := dedMpf
      assessableMonthlyIncomeCents := totalGross - dedMpf
      perEarnerMpf := none
    }

/-- Resolved statutory schedule metadata and optional income / asset ceilings. -/
structure ResolvedSchedule where
  ruleId : String
  regimeApplied : String
  incomeLimitCents : Option Cents
  assetLimitCents : Option Cents
  elderlyAssetDoubled : Bool
  deriving Repr, DecidableEq

/-- Resolve rule ID, regime label, and income/asset ceilings across all 5 Housing Authority schemes. -/
def resolveSchemeSchedule
    (scheme : HousingScheme)
    (effectiveSize : Nat)
    (allElderly60Plus : Bool)
    (isNonRelatedElderly : Bool) : ResolvedSchedule :=
  match scheme with
  | .prh =>
    if isNonRelatedElderly then
      let (incLim, astLim) := prhNonRelatedElderlyLimits2026 effectiveSize
      {
        ruleId := "ha.prh.non_related_elderly_2026_27"
        regimeApplied :=
          "Housing Authority PRH Non-Related Elderly Household Limits (effective >= 2026-04-01)"
        incomeLimitCents := some incLim
        assetLimitCents := some astLim
        elderlyAssetDoubled := true
      }
    else
      let (incLim, baseAstLim) := prhOrdinaryLimits2026 effectiveSize
      if allElderly60Plus then
        {
          ruleId := "ha.prh.ordinary_2026_27"
          regimeApplied :=
            "Housing Authority PRH Ordinary Family Limits with Remark (2) All-Elderly 2x Asset Ceiling " ++
              "(effective >= 2026-04-01)"
          incomeLimitCents := some incLim
          assetLimitCents := some (2 * baseAstLim)
          elderlyAssetDoubled := true
        }
      else
        {
          ruleId := "ha.prh.ordinary_2026_27"
          regimeApplied :=
            "Housing Authority PRH Ordinary Family Income & Net Asset Limits (effective >= 2026-04-01)"
          incomeLimitCents := some incLim
          assetLimitCents := some baseAstLim
          elderlyAssetDoubled := false
        }
  | .hosWhiteForm =>
    let (incLim, astLim) := whiteFormLimits2025 effectiveSize
    {
      ruleId := "ha.hos.white_form_2025_26"
      regimeApplied := "Housing Authority HOS 2025 White Form Income & Net Asset Limits"
      incomeLimitCents := some incLim
      assetLimitCents := some astLim
      elderlyAssetDoubled := false
    }
  | .wsmWhiteForm =>
    let (incLim, astLim) := whiteFormLimits2025 effectiveSize
    {
      ruleId := "ha.wsm.white_form_2025_26"
      regimeApplied :=
        "Housing Authority WSM 2025 White Form Secondary Market Income & Net Asset Limits"
      incomeLimitCents := some incLim
      assetLimitCents := some astLim
      elderlyAssetDoubled := false
    }
  | .hosGreenForm =>
    {
      ruleId := "ha.hos.green_form"
      regimeApplied := "Housing Authority HOS Green Form Eligibility (Income & Net Asset Exempt)"
      incomeLimitCents := none
      assetLimitCents := none
      elderlyAssetDoubled := false
    }
  | .gshGreenForm =>
    {
      ruleId := "ha.gsh.green_form"
      regimeApplied :=
        "Housing Authority Green Form Subsidised Home Ownership Scheme (GSH) Eligibility (Income & Net Asset Exempt)"
      incomeLimitCents := none
      assetLimitCents := none
      elderlyAssetDoubled := false
    }

/-- Evaluate an optional statutory cap gate (unconditionally `true` when Green-Form exempt). -/
def evalCapGate (isExempt : Bool) (amountCents : Cents) (limitOpt : Option Cents) : Bool :=
  if isExempt then
    true
  else
    match limitOpt with
    | some lim => decide (amountCents ≤ lim)
    | none => true

/-- Emit disqualification reason slugs in exact `hk_rules_mcp/engine.py` order. -/
def evalDisqualificationReasons
    (propertyGatePassed greenFormGatePassed incomeGatePassed assetGatePassed : Bool) : List String :=
  (if !propertyGatePassed then ["owns_hk_domestic_property"] else []) ++
    (if !greenFormGatePassed then ["missing_green_form_or_prh_tenancy"] else []) ++
    (if !incomeGatePassed then ["assessable_income_exceeds_limit"] else []) ++
    (if !assetGatePassed then ["net_assets_exceed_limit"] else [])

/-- Complete deterministic evaluation result matching `eval_housing` in `hk_rules_mcp/engine.py`. -/
structure HousingResult where
  ruleId : String
  applicationDateUsed : YMD
  regimeApplied : String
  scheme : HousingScheme
  householdSize : Nat
  unbornChildren16wPlus : Nat
  effectiveHouseholdSize : Nat
  householdSizeBucket : String
  totalMonthlyGrossIncomeCents : Cents
  deductibleMandatoryMpfCents : Cents
  assessableMonthlyIncomeCents : Cents
  assessableMonthlyIncomeHkd : String
  netAssetCents : Cents
  netAssetHkd : String
  incomeLimitExempt : Bool
  assetLimitExempt : Bool
  incomeLimitCents : Option Cents
  incomeLimitHkd : Option String
  assetLimitCents : Option Cents
  assetLimitHkd : Option String
  elderlyAssetDoubled : Bool
  mpfDeductionRescuedIncomeGate : Bool
  incomeGatePassed : Bool
  assetGatePassed : Bool
  propertyGatePassed : Bool
  greenFormGatePassed : Bool
  eligible : Bool
  disqualificationReasons : List String
  perEarnerMandatoryMpfCents : Option (List Cents)
  deriving Repr, DecidableEq

/-- Pure deterministic evaluator mirroring `eval_housing` across all 5 Housing Authority schemes. -/
def evalHousing (inp : HousingInput) : HousingResult :=
  let isGreenForm := inp.scheme.isGreenForm
  let effectiveSize := inp.householdSize + inp.unbornChildren16wPlus
  let sizeBucket := clampSizeBucket effectiveSize
  let inc :=
    resolveIncomeAndMpf
      inp.householdSize
      inp.monthlyGrossIncomeCents
      inp.mandatoryMpfDeductionCents
      inp.earnerMonthlyGrossIncomesCents
  let resolvedNetAssets := inp.netAssetCents.getD 0
  let sched :=
    resolveSchemeSchedule
      inp.scheme
      effectiveSize
      inp.allElderly60Plus
      inp.isNonRelatedElderly
  let incomeGatePassed := evalCapGate isGreenForm inc.assessableMonthlyIncomeCents sched.incomeLimitCents
  let assetGatePassed := evalCapGate isGreenForm resolvedNetAssets sched.assetLimitCents
  let propertyGatePassed := !inp.ownsHkDomesticProperty
  let greenFormGatePassed := if isGreenForm then inp.hasValidGreenFormOrPrhTenancy else true
  let eligible := incomeGatePassed && assetGatePassed && propertyGatePassed && greenFormGatePassed
  let disqualifications :=
    evalDisqualificationReasons
      propertyGatePassed
      greenFormGatePassed
      incomeGatePassed
      assetGatePassed
  let mpfRescued :=
    match sched.incomeLimitCents with
    | none => false
    | some lim =>
      (!isGreenForm) &&
        decide (lim < inc.totalGrossCents) &&
        decide (inc.assessableMonthlyIncomeCents ≤ lim)
  {
    ruleId := sched.ruleId
    applicationDateUsed := inp.applicationDate
    regimeApplied := sched.regimeApplied
    scheme := inp.scheme
    householdSize := inp.householdSize
    unbornChildren16wPlus := inp.unbornChildren16wPlus
    effectiveHouseholdSize := effectiveSize
    householdSizeBucket := formatSizeBucket sizeBucket
    totalMonthlyGrossIncomeCents := inc.totalGrossCents
    deductibleMandatoryMpfCents := inc.deductibleMpfCents
    assessableMonthlyIncomeCents := inc.assessableMonthlyIncomeCents
    assessableMonthlyIncomeHkd := formatHKD inc.assessableMonthlyIncomeCents
    netAssetCents := resolvedNetAssets
    netAssetHkd := formatHKD resolvedNetAssets
    incomeLimitExempt := isGreenForm
    assetLimitExempt := isGreenForm
    incomeLimitCents := sched.incomeLimitCents
    incomeLimitHkd := sched.incomeLimitCents.map formatHKD
    assetLimitCents := sched.assetLimitCents
    assetLimitHkd := sched.assetLimitCents.map formatHKD
    elderlyAssetDoubled := sched.elderlyAssetDoubled
    mpfDeductionRescuedIncomeGate := mpfRescued
    incomeGatePassed := incomeGatePassed
    assetGatePassed := assetGatePassed
    propertyGatePassed := propertyGatePassed
    greenFormGatePassed := greenFormGatePassed
    eligible := eligible
    disqualificationReasons := disqualifications
    perEarnerMandatoryMpfCents := inc.perEarnerMpf
  }

/-- Validated evaluator returning an error message on invalid inputs or `HousingResult` on valid inputs. -/
def evalHousingChecked (inp : HousingInput) : Except String HousingResult := do
  validateHousingInput inp
  return evalHousing inp

/-! ## Private Helper Lemmas -/

private theorem pct5HalfUp_monotone {a b : Cents} (h : a ≤ b) :
    pct5HalfUp a ≤ pct5HalfUp b := by
  unfold pct5HalfUp Cents at *
  have hAdd : a * 5 + 50 ≤ b * 5 + 50 := by omega
  exact Nat.div_le_div_right hAdd

private theorem calcStatutoryEmployeeMpfCents_below_min {g : Cents} (h : g < 710000) :
    calcStatutoryEmployeeMpfCents g = 0 := by
  have hMin : g < haMpfMinRelevantIncomeCents := h
  unfold calcStatutoryEmployeeMpfCents
  simp [hMin]

private theorem calcStatutoryEmployeeMpfCents_le_cap (g : Cents) :
    calcStatutoryEmployeeMpfCents g ≤ 150000 := by
  unfold calcStatutoryEmployeeMpfCents
  by_cases h1 : g < haMpfMinRelevantIncomeCents
  · simp [h1]
  · simp only [h1, ↓reduceIte]
    by_cases h2 : haMpfMaxDeductionPerEarnerCents < pct5HalfUp g
    · simp only [h2, ↓reduceIte]
      decide
    · simp only [h2, ↓reduceIte]
      exact Nat.not_lt.mp h2

private theorem calcStatutoryEmployeeMpfCents_le_self (g : Cents) :
    calcStatutoryEmployeeMpfCents g ≤ g := by
  by_cases h1 : g < 710000
  · rw [calcStatutoryEmployeeMpfCents_below_min h1]
    exact Nat.zero_le g
  · have hCap : calcStatutoryEmployeeMpfCents g ≤ 150000 :=
      calcStatutoryEmployeeMpfCents_le_cap g
    have hGe : 710000 ≤ g := Nat.not_lt.mp h1
    exact Nat.le_trans hCap (Nat.le_trans (by decide : 150000 ≤ 710000) hGe)

private theorem calcStatutoryEmployeeMpfCents_monotone {g1 g2 : Cents} (h : g1 ≤ g2) :
    calcStatutoryEmployeeMpfCents g1 ≤ calcStatutoryEmployeeMpfCents g2 := by
  by_cases h1 : g1 < haMpfMinRelevantIncomeCents
  · have hZero : calcStatutoryEmployeeMpfCents g1 = 0 := by
      unfold calcStatutoryEmployeeMpfCents
      simp [h1]
    rw [hZero]
    exact Nat.zero_le _
  · have hGe1 : haMpfMinRelevantIncomeCents ≤ g1 := Nat.not_lt.mp h1
    have h2 : ¬ (g2 < haMpfMinRelevantIncomeCents) :=
      Nat.not_lt.mpr (Nat.le_trans hGe1 h)
    have hPct : pct5HalfUp g1 ≤ pct5HalfUp g2 := pct5HalfUp_monotone h
    unfold calcStatutoryEmployeeMpfCents
    simp only [h1, h2, ↓reduceIte]
    by_cases c1 : haMpfMaxDeductionPerEarnerCents < pct5HalfUp g1
    · have c2 : haMpfMaxDeductionPerEarnerCents < pct5HalfUp g2 :=
        Nat.lt_of_lt_of_le c1 hPct
      simp only [c1, c2, ↓reduceIte]
      exact Nat.le_refl _
    · simp only [c1, ↓reduceIte]
      by_cases c2 : haMpfMaxDeductionPerEarnerCents < pct5HalfUp g2
      · simp only [c2, ↓reduceIte]
        exact Nat.not_lt.mp c1
      · simp only [c2, ↓reduceIte]
        exact hPct

private theorem pair_mono_of_step
    (f : Nat → Cents × Cents)
    (hStep : ∀ n : Nat, (f n).1 ≤ (f (n + 1)).1 ∧ (f n).2 ≤ (f (n + 1)).2)
    {s1 s2 : Nat}
    (hLe : s1 ≤ s2) :
    (f s1).1 ≤ (f s2).1 ∧ (f s1).2 ≤ (f s2).2 := by
  induction s2 with
  | zero =>
    have h0 : s1 = 0 := Nat.eq_zero_of_le_zero hLe
    subst h0
    exact ⟨Nat.le_refl _, Nat.le_refl _⟩
  | succ k ih =>
    by_cases hEq : s1 = k + 1
    · subst hEq
      exact ⟨Nat.le_refl _, Nat.le_refl _⟩
    · have hk : s1 ≤ k := by omega
      have prev := ih hk
      have step := hStep k
      exact ⟨Nat.le_trans prev.1 step.1, Nat.le_trans prev.2 step.2⟩

private theorem prhOrdinary_step_lt {s : Nat} (h1 : 1 ≤ s) (h9 : s < 10) :
    (prhOrdinaryLimits2026 s).1 < (prhOrdinaryLimits2026 (s + 1)).1 ∧
      (prhOrdinaryLimits2026 s).2 < (prhOrdinaryLimits2026 (s + 1)).2 := by
  match s with
  | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 => decide
  | 0 => omega
  | _ + 10 => omega

private theorem prhOrdinary_strict_mono {s1 s2 : Nat}
    (h1 : 1 ≤ s1) (hLt : s1 < s2) (h10 : s2 ≤ 10) :
    (prhOrdinaryLimits2026 s1).1 < (prhOrdinaryLimits2026 s2).1 ∧
      (prhOrdinaryLimits2026 s1).2 < (prhOrdinaryLimits2026 s2).2 := by
  induction s2 with
  | zero => omega
  | succ k ih =>
    by_cases hEq : s1 = k
    · subst hEq
      exact prhOrdinary_step_lt h1 (by omega)
    · have hk1 : s1 < k := by omega
      have prev := ih hk1 (by omega)
      have step := prhOrdinary_step_lt (by omega : 1 ≤ k) (by omega : k < 10)
      exact ⟨Nat.lt_trans prev.1 step.1, Nat.lt_trans prev.2 step.2⟩

private theorem prhOrdinary_const_ge_10 {s : Nat} (h10 : 10 ≤ s) :
    prhOrdinaryLimits2026 s = prhOrdinaryLimits2026 10 := by
  match s with
  | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 => omega
  | _ + 10 => rfl

private theorem prhOrdinary_step_le (s : Nat) :
    (prhOrdinaryLimits2026 s).1 ≤ (prhOrdinaryLimits2026 (s + 1)).1 ∧
      (prhOrdinaryLimits2026 s).2 ≤ (prhOrdinaryLimits2026 (s + 1)).2 := by
  match s with
  | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 => decide
  | _ + 10 =>
    dsimp [prhOrdinaryLimits2026]
    exact ⟨Nat.le_refl _, Nat.le_refl _⟩

private theorem prhOrdinary_monotone_all {s1 s2 : Nat} (h : s1 ≤ s2) :
    (prhOrdinaryLimits2026 s1).1 ≤ (prhOrdinaryLimits2026 s2).1 ∧
      (prhOrdinaryLimits2026 s1).2 ≤ (prhOrdinaryLimits2026 s2).2 :=
  pair_mono_of_step prhOrdinaryLimits2026 prhOrdinary_step_le h

private theorem prhNre_step_lt {s : Nat} (h2 : 2 ≤ s) (h9 : s < 10) :
    (prhNonRelatedElderlyLimits2026 s).1 < (prhNonRelatedElderlyLimits2026 (s + 1)).1 ∧
      (prhNonRelatedElderlyLimits2026 s).2 < (prhNonRelatedElderlyLimits2026 (s + 1)).2 := by
  match s with
  | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 => decide
  | 0 | 1 => omega
  | _ + 10 => omega

private theorem prhNre_strict_mono {s1 s2 : Nat}
    (h2 : 2 ≤ s1) (hLt : s1 < s2) (h10 : s2 ≤ 10) :
    (prhNonRelatedElderlyLimits2026 s1).1 < (prhNonRelatedElderlyLimits2026 s2).1 ∧
      (prhNonRelatedElderlyLimits2026 s1).2 < (prhNonRelatedElderlyLimits2026 s2).2 := by
  induction s2 with
  | zero => omega
  | succ k ih =>
    by_cases hEq : s1 = k
    · subst hEq
      exact prhNre_step_lt h2 (by omega)
    · have hk1 : s1 < k := by omega
      have prev := ih hk1 (by omega)
      have step := prhNre_step_lt (by omega : 2 ≤ k) (by omega : k < 10)
      exact ⟨Nat.lt_trans prev.1 step.1, Nat.lt_trans prev.2 step.2⟩

private theorem prhNre_const_ge_10 {s : Nat} (h10 : 10 ≤ s) :
    prhNonRelatedElderlyLimits2026 s = prhNonRelatedElderlyLimits2026 10 := by
  match s with
  | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 => omega
  | _ + 10 => rfl

private theorem prhNre_step_le (s : Nat) :
    (prhNonRelatedElderlyLimits2026 s).1 ≤ (prhNonRelatedElderlyLimits2026 (s + 1)).1 ∧
      (prhNonRelatedElderlyLimits2026 s).2 ≤ (prhNonRelatedElderlyLimits2026 (s + 1)).2 := by
  match s with
  | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 => decide
  | _ + 10 =>
    dsimp [prhNonRelatedElderlyLimits2026]
    exact ⟨Nat.le_refl _, Nat.le_refl _⟩

private theorem prhNre_monotone_all {s1 s2 : Nat} (h : s1 ≤ s2) :
    (prhNonRelatedElderlyLimits2026 s1).1 ≤ (prhNonRelatedElderlyLimits2026 s2).1 ∧
      (prhNonRelatedElderlyLimits2026 s1).2 ≤ (prhNonRelatedElderlyLimits2026 s2).2 :=
  pair_mono_of_step prhNonRelatedElderlyLimits2026 prhNre_step_le h

private theorem whiteForm_step_le (s : Nat) :
    (whiteFormLimits2025 s).1 ≤ (whiteFormLimits2025 (s + 1)).1 ∧
      (whiteFormLimits2025 s).2 ≤ (whiteFormLimits2025 (s + 1)).2 := by
  match s with
  | 0 | 1 => decide
  | _ + 2 =>
    dsimp [whiteFormLimits2025]
    exact ⟨Nat.le_refl _, Nat.le_refl _⟩

private theorem whiteForm_monotone_all {s1 s2 : Nat} (h : s1 ≤ s2) :
    (whiteFormLimits2025 s1).1 ≤ (whiteFormLimits2025 s2).1 ∧
      (whiteFormLimits2025 s1).2 ≤ (whiteFormLimits2025 s2).2 :=
  pair_mono_of_step whiteFormLimits2025 whiteForm_step_le h

private theorem evalCapGate_mono_some
    (exempt : Bool) (amt lim1 lim2 : Cents)
    (hLim : lim1 ≤ lim2)
    (hOk : evalCapGate exempt amt (some lim1) = true) :
    evalCapGate exempt amt (some lim2) = true := by
  unfold evalCapGate at hOk ⊢
  cases exempt with
  | true => rfl
  | false =>
    simp only [Bool.false_eq_true, ↓reduceIte, decide_eq_true_eq] at hOk ⊢
    exact Nat.le_trans hOk hLim

private theorem schedule_gates_monotone_in_size
    (scheme : HousingScheme)
    (allEld nre : Bool)
    (incAmt astAmt : Cents)
    {s1 s2 : Nat}
    (hSize : s1 ≤ s2) :
    let sc1 := resolveSchemeSchedule scheme s1 allEld nre
    let sc2 := resolveSchemeSchedule scheme s2 allEld nre
    (evalCapGate scheme.isGreenForm incAmt sc1.incomeLimitCents = true →
      evalCapGate scheme.isGreenForm incAmt sc2.incomeLimitCents = true) ∧
      (evalCapGate scheme.isGreenForm astAmt sc1.assetLimitCents = true →
        evalCapGate scheme.isGreenForm astAmt sc2.assetLimitCents = true) := by
  cases scheme with
  | prh =>
    cases nre with
    | true =>
      have hm := prhNre_monotone_all hSize
      dsimp [resolveSchemeSchedule]
      exact ⟨
        evalCapGate_mono_some _ incAmt _ _ hm.1,
        evalCapGate_mono_some _ astAmt _ _ hm.2
      ⟩
    | false =>
      have hm := prhOrdinary_monotone_all hSize
      cases allEld with
      | true =>
        dsimp [resolveSchemeSchedule]
        have hAst2 : 2 * (prhOrdinaryLimits2026 s1).2 ≤ 2 * (prhOrdinaryLimits2026 s2).2 :=
          Nat.mul_le_mul_left 2 hm.2
        exact ⟨
          evalCapGate_mono_some _ incAmt _ _ hm.1,
          evalCapGate_mono_some _ astAmt _ _ hAst2
        ⟩
      | false =>
        dsimp [resolveSchemeSchedule]
        exact ⟨
          evalCapGate_mono_some _ incAmt _ _ hm.1,
          evalCapGate_mono_some _ astAmt _ _ hm.2
        ⟩
  | hosWhiteForm =>
    have hm := whiteForm_monotone_all hSize
    dsimp [resolveSchemeSchedule]
    exact ⟨
      evalCapGate_mono_some _ incAmt _ _ hm.1,
      evalCapGate_mono_some _ astAmt _ _ hm.2
    ⟩
  | wsmWhiteForm =>
    have hm := whiteForm_monotone_all hSize
    dsimp [resolveSchemeSchedule]
    exact ⟨
      evalCapGate_mono_some _ incAmt _ _ hm.1,
      evalCapGate_mono_some _ astAmt _ _ hm.2
    ⟩
  | hosGreenForm =>
    dsimp [resolveSchemeSchedule, evalCapGate, HousingScheme.isGreenForm]
    exact ⟨id, id⟩
  | gshGreenForm =>
    dsimp [resolveSchemeSchedule, evalCapGate, HousingScheme.isGreenForm]
    exact ⟨id, id⟩

/-! ## Exported Statutory Theorems (Exact 5 Public Theorems) -/

/--
  Theorem 1 (`statutory_mpf_deduction_monotone_and_capped`):
  - Below `HK$7,100` (`710000` cents), employee mandatory MPF deduction is `0`.
  - Monotonically non-decreasing across all gross income levels (`g1 ≤ g2`).
  - Bounded above by `HK$1,500` (`150000` cents) and by gross income `g`.
  - Rescues a 1-person single-earner PRH applicant at `HK$13,926` (`1392600` cents)
    into assessable monthly income `1322970 ≤ 1323000`.
-/
theorem statutory_mpf_deduction_monotone_and_capped
    (g g1 g2 : Cents) :
    (g < 710000 → calcStatutoryEmployeeMpfCents g = 0) ∧
      (g1 ≤ g2 → calcStatutoryEmployeeMpfCents g1 ≤ calcStatutoryEmployeeMpfCents g2) ∧
      (calcStatutoryEmployeeMpfCents g ≤ 150000 ∧ calcStatutoryEmployeeMpfCents g ≤ g) ∧
      (1392600 - calcStatutoryEmployeeMpfCents 1392600 = 1322970 ∧ 1322970 ≤ 1323000) := by
  refine ⟨?_, ?_, ⟨calcStatutoryEmployeeMpfCents_le_cap g, calcStatutoryEmployeeMpfCents_le_self g⟩, ?_⟩
  · intro hLt
    exact calcStatutoryEmployeeMpfCents_below_min hLt
  · intro hLe
    exact calcStatutoryEmployeeMpfCents_monotone hLe
  · decide

/--
  Theorem 2 (`prh_and_white_form_limits_monotone_in_effective_size`):
  - PRH 2026/27 ordinary-family limits (`1..10`) and non-related elderly limits (`2..10`)
    are strictly increasing across `1..10` (`2..10` for NRE) and constant for `size ≥ 10`.
  - HOS / WSM White Form limits are non-decreasing (`1p ≤ 2p+` and across all sizes).
  - Increasing `unbornChildren16wPlus` while holding resolved assessable income, net assets,
    and household flags fixed preserves resolved assessable income, net assets, and eligibility.
-/
theorem prh_and_white_form_limits_monotone_in_effective_size
    (inp : HousingInput)
    (u' : Nat)
    (hUnborn : inp.unbornChildren16wPlus ≤ u') :
    (∀ s1 s2 : Nat, 1 ≤ s1 → s1 < s2 → s2 ≤ 10 →
      (prhOrdinaryLimits2026 s1).1 < (prhOrdinaryLimits2026 s2).1 ∧
        (prhOrdinaryLimits2026 s1).2 < (prhOrdinaryLimits2026 s2).2) ∧
      (∀ s : Nat, 10 ≤ s → prhOrdinaryLimits2026 s = prhOrdinaryLimits2026 10) ∧
      (∀ s1 s2 : Nat, 2 ≤ s1 → s1 < s2 → s2 ≤ 10 →
        (prhNonRelatedElderlyLimits2026 s1).1 < (prhNonRelatedElderlyLimits2026 s2).1 ∧
          (prhNonRelatedElderlyLimits2026 s1).2 < (prhNonRelatedElderlyLimits2026 s2).2) ∧
      (∀ s : Nat, 10 ≤ s →
        prhNonRelatedElderlyLimits2026 s = prhNonRelatedElderlyLimits2026 10) ∧
      ((whiteFormLimits2025 1).1 ≤ (whiteFormLimits2025 2).1 ∧
        (whiteFormLimits2025 1).2 ≤ (whiteFormLimits2025 2).2 ∧
        ∀ s1 s2 : Nat, s1 ≤ s2 →
          (whiteFormLimits2025 s1).1 ≤ (whiteFormLimits2025 s2).1 ∧
            (whiteFormLimits2025 s1).2 ≤ (whiteFormLimits2025 s2).2) ∧
      (let r := evalHousing inp
       let r' := evalHousing { inp with unbornChildren16wPlus := u' }
       r'.assessableMonthlyIncomeCents = r.assessableMonthlyIncomeCents ∧
         r'.netAssetCents = r.netAssetCents ∧
         (r.eligible = true → r'.eligible = true)) := by
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_⟩
  · intro s1 s2 h1 hLt h10
    exact prhOrdinary_strict_mono h1 hLt h10
  · intro s h10
    exact prhOrdinary_const_ge_10 h10
  · intro s1 s2 h2 hLt h10
    exact prhNre_strict_mono h2 hLt h10
  · intro s h10
    exact prhNre_const_ge_10 h10
  · refine ⟨by decide, by decide, ?_⟩
    intro s1 s2 hLe
    exact whiteForm_monotone_all hLe
  · dsimp [evalHousing]
    refine ⟨rfl, rfl, ?_⟩
    intro hElig
    have hEff : inp.householdSize + inp.unbornChildren16wPlus ≤ inp.householdSize + u' :=
      Nat.add_le_add_left hUnborn inp.householdSize
    have hGates :=
      schedule_gates_monotone_in_size
        inp.scheme
        inp.allElderly60Plus
        inp.isNonRelatedElderly
        (resolveIncomeAndMpf
          inp.householdSize
          inp.monthlyGrossIncomeCents
          inp.mandatoryMpfDeductionCents
          inp.earnerMonthlyGrossIncomesCents).assessableMonthlyIncomeCents
        (inp.netAssetCents.getD 0)
        hEff
    simp only [Bool.and_eq_true] at hElig ⊢
    exact ⟨⟨⟨hGates.1 hElig.1.1.1, hGates.2 hElig.1.1.2⟩, hElig.1.2⟩, hElig.2⟩

/--
  Theorem 3 (`remark2_all_elderly_doubles_prh_asset_ceiling`):
  For any ordinary PRH household (`scheme = .prh`, `isNonRelatedElderly = false`),
  setting `allElderly60Plus = true` preserves `incomeLimitCents`, sets `assetLimitCents`
  to `some (2 * baseAssetLimit)`, sets `elderlyAssetDoubled = true`, and monotonically
  preserves eligibility (`(eval false).eligible = true → (eval true).eligible = true`).
-/
theorem remark2_all_elderly_doubles_prh_asset_ceiling
    (inp : HousingInput)
    (hPrh : inp.scheme = .prh)
    (hOrd : inp.isNonRelatedElderly = false) :
    let eval (eld : Bool) := evalHousing { inp with allElderly60Plus := eld }
    let baseLimits := prhOrdinaryLimits2026 (inp.householdSize + inp.unbornChildren16wPlus)
    (eval true).incomeLimitCents = (eval false).incomeLimitCents ∧
      (eval false).incomeLimitCents = some baseLimits.1 ∧
      (eval false).assetLimitCents = some baseLimits.2 ∧
      (eval true).assetLimitCents = some (2 * baseLimits.2) ∧
      (eval true).elderlyAssetDoubled = true ∧
      ((eval false).eligible = true → (eval true).eligible = true) := by
  dsimp [evalHousing]
  rw [hPrh, hOrd]
  dsimp [resolveSchemeSchedule, HousingScheme.isGreenForm]
  refine ⟨rfl, rfl, rfl, rfl, rfl, ?_⟩
  intro hElig
  simp only [Bool.and_eq_true] at hElig ⊢
  have hDouble :
      (prhOrdinaryLimits2026 (inp.householdSize + inp.unbornChildren16wPlus)).2 ≤
        2 * (prhOrdinaryLimits2026 (inp.householdSize + inp.unbornChildren16wPlus)).2 :=
    Nat.le_mul_of_pos_left _ (by decide)
  have hAsset :
      evalCapGate false (inp.netAssetCents.getD 0)
        (some (2 * (prhOrdinaryLimits2026 (inp.householdSize + inp.unbornChildren16wPlus)).2)) = true :=
    evalCapGate_mono_some false (inp.netAssetCents.getD 0) _ _ hDouble hElig.1.1.2
  exact ⟨⟨⟨hElig.1.1.1, hAsset⟩, hElig.1.2⟩, hElig.2⟩

/--
  Theorem 4 (`green_form_income_and_asset_exemption_invariance`):
  For `scheme ∈ {.hosGreenForm, .gshGreenForm}`, `incomeGatePassed = true`,
  `assetGatePassed = true`, and `eligible = (!ownsHkDomesticProperty && hasValidGreenFormOrPrhTenancy)`
  independently of income, MPF, per-earner list, and net asset inputs.
-/
theorem green_form_income_and_asset_exemption_invariance
    (inp : HousingInput)
    (gross' mpf' : Option Cents)
    (earners' : Option (List Cents))
    (assets' : Option Cents)
    (hGreen : inp.scheme = .hosGreenForm ∨ inp.scheme = .gshGreenForm) :
    let r := evalHousing inp
    let r' := evalHousing {
      inp with
      monthlyGrossIncomeCents := gross'
      mandatoryMpfDeductionCents := mpf'
      earnerMonthlyGrossIncomesCents := earners'
      netAssetCents := assets'
    }
    r.incomeLimitExempt = true ∧
      r.assetLimitExempt = true ∧
      r.incomeLimitCents = none ∧
      r.assetLimitCents = none ∧
      r.incomeGatePassed = true ∧
      r.assetGatePassed = true ∧
      r.eligible = (!inp.ownsHkDomesticProperty && inp.hasValidGreenFormOrPrhTenancy) ∧
      r'.eligible = r.eligible := by
  rcases hGreen with h | h <;>
    (dsimp [evalHousing]
     rw [h]
     dsimp [HousingScheme.isGreenForm, resolveSchemeSchedule, evalCapGate]
     refine ⟨rfl, rfl, rfl, rfl, rfl, rfl, ?_, rfl⟩
     cases inp.ownsHkDomesticProperty <;> cases inp.hasValidGreenFormOrPrhTenancy <;> rfl)

/--
  Theorem 5 (`domestic_property_ownership_universal_disqualifier`):
  Across all 5 Housing Authority schemes, Hong Kong domestic property ownership
  (`ownsHkDomesticProperty = true`) universally disqualifies the household (`eligible = false`)
  and records `"owns_hk_domestic_property"` in `disqualificationReasons`.
-/
theorem domestic_property_ownership_universal_disqualifier
    (inp : HousingInput)
    (hOwn : inp.ownsHkDomesticProperty = true) :
    (evalHousing inp).propertyGatePassed = false ∧
      (evalHousing inp).eligible = false ∧
      "owns_hk_domestic_property" ∈ (evalHousing inp).disqualificationReasons := by
  dsimp [evalHousing, evalDisqualificationReasons]
  rw [hOwn]
  refine ⟨rfl, ?_, List.Mem.head _⟩
  cases evalCapGate inp.scheme.isGreenForm
    (resolveIncomeAndMpf inp.householdSize inp.monthlyGrossIncomeCents
      inp.mandatoryMpfDeductionCents inp.earnerMonthlyGrossIncomesCents).assessableMonthlyIncomeCents
    (resolveSchemeSchedule inp.scheme (inp.householdSize + inp.unbornChildren16wPlus)
      inp.allElderly60Plus inp.isNonRelatedElderly).incomeLimitCents <;>
  cases evalCapGate inp.scheme.isGreenForm (inp.netAssetCents.getD 0)
    (resolveSchemeSchedule inp.scheme (inp.householdSize + inp.unbornChildren16wPlus)
      inp.allElderly60Plus inp.isNonRelatedElderly).assetLimitCents <;>
  rfl

/-! ## CLI Parser & Deterministic JSON Receipt Emitter -/

private def parseNatArg (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseOptNatArg (label s : String) : Except String (Option Nat) :=
  let t := s.trimAscii.toString
  if t.isEmpty || t == "none" || t == "None" || t == "null" || t == "-" then
    .ok none
  else
    (parseNatArg label t).map some

private def parseOptEarnersCsv (s : String) : Except String (Option (List Cents)) :=
  let t := s.trimAscii.toString
  if t == "none" || t == "None" || t == "null" || t == "-" then
    .ok none
  else if t.isEmpty || t == "[]" then
    .ok (some [])
  else
    ((t.splitOn ",").mapM (parseNatArg "earner_monthly_gross_incomes_cents")).map some

private def parseIsoDateArg (label s : String) : Except String YMD :=
  let t := s.trimAscii.toString
  if t.isEmpty || t == "none" || t == "None" || t == "null" then
    .ok haPrh2026Cutoff
  else
    match parseISO t with
    | some d => .ok d
    | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def jOptNatField : Option Nat → String
  | some n => jNat n
  | none => "null"

private def jOptStrField : Option String → String
  | some s => jStr s
  | none => "null"

/-- Exported list of the 5 kernel-verified Lean 4 theorems for `ha_housing`. -/
def haHousingLeanTheorems : List String := [
  "HKRules.Rules.HousingAuthority.Eligibility2026.statutory_mpf_deduction_monotone_and_capped",
  "HKRules.Rules.HousingAuthority.Eligibility2026.prh_and_white_form_limits_monotone_in_effective_size",
  "HKRules.Rules.HousingAuthority.Eligibility2026.remark2_all_elderly_doubles_prh_asset_ceiling",
  "HKRules.Rules.HousingAuthority.Eligibility2026.green_form_income_and_asset_exemption_invariance",
  "HKRules.Rules.HousingAuthority.Eligibility2026.domestic_property_ownership_universal_disqualifier"
]

/-- Render a `HousingResult` as deterministic JSON matching `eval_housing` in `hk_rules_mcp/engine.py`. -/
def renderHousingJson (r : HousingResult) : String :=
  let baseFields : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr r.ruleId),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr (haHousingLeanTheorems.map jStr)),
    ("application_date_used", jStr r.applicationDateUsed.toISO),
    ("regime_applied", jStr r.regimeApplied),
    ("scheme", jStr r.scheme.toSlug),
    ("household_size", jNat r.householdSize),
    ("unborn_children_16w_plus", jNat r.unbornChildren16wPlus),
    ("effective_household_size", jNat r.effectiveHouseholdSize),
    ("household_size_bucket", jStr r.householdSizeBucket),
    ("total_monthly_gross_income_cents", jNat r.totalMonthlyGrossIncomeCents),
    ("deductible_mandatory_mpf_cents", jNat r.deductibleMandatoryMpfCents),
    ("assessable_monthly_income_cents", jNat r.assessableMonthlyIncomeCents),
    ("assessable_monthly_income_hkd", jStr r.assessableMonthlyIncomeHkd),
    ("net_asset_cents", jNat r.netAssetCents),
    ("net_asset_hkd", jStr r.netAssetHkd),
    ("income_limit_exempt", jBool r.incomeLimitExempt),
    ("asset_limit_exempt", jBool r.assetLimitExempt),
    ("income_limit_cents", jOptNatField r.incomeLimitCents),
    ("income_limit_hkd", jOptStrField r.incomeLimitHkd),
    ("asset_limit_cents", jOptNatField r.assetLimitCents),
    ("asset_limit_hkd", jOptStrField r.assetLimitHkd),
    ("elderly_asset_doubled", jBool r.elderlyAssetDoubled),
    ("mpf_deduction_rescued_income_gate", jBool r.mpfDeductionRescuedIncomeGate),
    ("income_gate_passed", jBool r.incomeGatePassed),
    ("asset_gate_passed", jBool r.assetGatePassed),
    ("property_gate_passed", jBool r.propertyGatePassed),
    ("green_form_gate_passed", jBool r.greenFormGatePassed),
    ("eligible", jBool r.eligible),
    ("disqualification_reasons", jArr (r.disqualificationReasons.map jStr))
  ]
  let allFields :=
    match r.perEarnerMandatoryMpfCents with
    | some xs => baseFields ++ [("per_earner_mandatory_mpf_cents", jArr (xs.map jNat))]
    | none => baseFields
  jObj allFields

/--
  CLI entrypoint matching:
  `hk-rules housing <scheme> <household_size> <unborn_16w> <gross_or_none> <mpf_or_none> <earners_csv_or_none> <net_assets_or_none> <app_date_iso> <flags_mask>`
  where `flags_mask` bits `0..3` encode:
  - bit 0 (`1`): `all_elderly_60_plus`
  - bit 1 (`2`): `is_non_related_elderly`
  - bit 2 (`4`): `owns_hk_domestic_property`
  - bit 3 (`8`): `has_valid_green_form_or_prh_tenancy`
-/
def evalHousingCli
    (schemeStr sizeStr unbornStr grossStr mpfStr earnersStr assetsStr appDateStr flagsStr : String) :
    Except String String := do
  let scheme ←
    match parseHousingScheme schemeStr with
    | some sc => .ok sc
    | none => .error s!"Unsupported housing scheme: {schemeStr}"
  let householdSize ← parseNatArg "household_size" sizeStr
  let unborn ← parseNatArg "unborn_children_16w_plus" unbornStr
  let grossOpt ← parseOptNatArg "monthly_gross_income_cents" grossStr
  let mpfOpt ← parseOptNatArg "mandatory_mpf_deduction_cents" mpfStr
  let earnersOpt ← parseOptEarnersCsv earnersStr
  let assetsOpt ← parseOptNatArg "net_asset_cents" assetsStr
  let appDate ← parseIsoDateArg "application_date" appDateStr
  let flags ← parseNatArg "flags_mask" flagsStr
  if flags > 15 then
    .error s!"flags_mask out of range (expected 0..15): {flags}"
  let inp : HousingInput := {
    scheme := scheme
    householdSize := householdSize
    monthlyGrossIncomeCents := grossOpt
    mandatoryMpfDeductionCents := mpfOpt
    earnerMonthlyGrossIncomesCents := earnersOpt
    netAssetCents := assetsOpt
    applicationDate := appDate
    allElderly60Plus := (flags &&& 1) != 0
    isNonRelatedElderly := (flags &&& 2) != 0
    unbornChildren16wPlus := unborn
    ownsHkDomesticProperty := (flags &&& 4) != 0
    hasValidGreenFormOrPrhTenancy := (flags &&& 8) != 0
  }
  let res ← evalHousingChecked inp
  return renderHousingJson res

end HKRules.Rules.HousingAuthority.Eligibility2026
