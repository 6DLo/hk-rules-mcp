/-
  HKRules.Rules.Banking.LiquidityLcrNsfr
  Clean-room formalization of Hong Kong Banking (Liquidity) Rules (Cap. 155Q Parts 2, 3, 3A, 6)
  and Banking Ordinance (Cap. 155 ss. 97H, 97I; L.N. 176 of 2017), mirroring
  `hk_cap155q_banking_liquidity_eval` in `hk_rules_mcp/rules/cap155q_banking_liquidity_lcr_nsfr.py`:
  - Cap. 155Q commencement (`2015-01-01`): LCR 60%->70%->80%->90%->100% phase-in (rr. 4-6) & LMR 25% (rr. 7-8)
  - Part 3A commencement (`2018-01-01`, L.N. 176 of 2017): NSFR 100% (r. 8A), 30-day self-rectification
    for [90%, 100%) with clean 12-month history (r. 8B) and r. 8C notice; CFR 50% (2018) -> 75% (2019+, r. 8D)
  - Rule 6 HQLA monetization carve-out avoids r. 4 breach while still triggering r. 14(3)(b) notification
  - Exact integer-bps cross-multiplication (`num * 10000 ≥ minBps * denom`) with zero floating-point math
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Banking.LiquidityLcrNsfr

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Parameters -/

def cap155qCommencementDate : YMD := { year := 2015, month := 1, day := 1 }
def part3aCommencementDate : YMD := { year := 2018, month := 1, day := 1 }

def bpsDenom : Nat := 10000
def lcr2015Bps : Nat := 6000
def lcr2016Bps : Nat := 7000
def lcr2017Bps : Nat := 8000
def lcr2018Bps : Nat := 9000
def lcr2019Bps : Nat := 10000

def lmrMinBps : Nat := 2500
def nsfrMinBps : Nat := 10000
def nsfrSelfRectFloorBps : Nat := 9000
def nsfrSelfRectDays : Nat := 30
def cfr2018Bps : Nat := 5000
def cfr2019Bps : Nat := 7500

def maxAmountCents : Nat := 1000000000000000000

/-! ## Exact Gregorian Day Number (1900..2100, pure Nat) -/

/-- Days since 1600-03-01 (Hinnant civil-to-days shifted into non-negative `Nat` for `year ≥ 1900`). -/
def daysSince1600Mar1 (d : YMD) : Nat :=
  let yAdj := if d.month ≤ 2 then d.year - 1 else d.year
  let mAdj := if d.month ≤ 2 then d.month + 9 else d.month - 3
  let yRel := yAdj - 1600
  let era := yRel / 400
  let yoe := yRel % 400
  let doy := (153 * mAdj + 2) / 5 + d.day - 1
  let doe := yoe * 365 + yoe / 4 - yoe / 100 + doy
  era * 146097 + doe

/-! ## Types -/

inductive AiCategory where
  | category1
  | category2
  | category2a
  deriving Repr, DecidableEq

def AiCategory.toSlug : AiCategory → String
  | .category1 => "category_1"
  | .category2 => "category_2"
  | .category2a => "category_2a"

structure LiquidityInput where
  assessmentDate : YMD
  aiCategory : AiCategory
  hasHqla : Bool := false
  hqlaCents : Nat := 0
  hasNetOutflows : Bool := false
  netCashOutflowsCents : Nat := 0
  isMonetizingHqlaR6 : Bool := false
  anticipatedLcrShortfallR5 : Bool := false
  hasAsf : Bool := false
  asfCents : Nat := 0
  hasRsf : Bool := false
  rsfCents : Nat := 0
  noNsfrShortfallPrior12m : Bool := false
  nsfrFirstShortfallDate? : Option YMD := none
  hasLiqAssets : Bool := false
  liquefiableAssetsCents : Nat := 0
  hasQualLiab : Bool := false
  qualifyingLiabilitiesCents : Nat := 0
  anticipatedLmrShortfallR8 : Bool := false
  hasCfrAvail : Bool := false
  coreFundingAvailableCents : Nat := 0
  hasCfrReq : Bool := false
  coreFundingRequiredCents : Nat := 0
  deriving Repr, DecidableEq

structure LiquidityResult where
  assessmentDate : YMD
  aiCategory : AiCategory
  cap155qInForce : Bool
  part3aInForce : Bool
  regimeApplied : String
  lcrActive : Bool
  lcrMinBps : Nat
  lcrRatioBps : Nat
  lcrMeetsFloor : Bool
  lcrRequiredHqlaCents : Nat
  lcrShortfallCents : Nat
  lcrRule4Breach : Bool
  lcrMonetizationR6Event : Bool
  lcrR5NotificationRequired : Bool
  lcrR14NotificationRequired : Bool
  nsfrActive : Bool
  nsfrMinBps : Nat
  nsfrRatioBps : Nat
  nsfrMeetsFloor : Bool
  nsfrMeets90PctFloor : Bool
  nsfrRequiredAsfCents : Nat
  nsfrShortfallCents : Nat
  nsfrDaysSinceFirstShortfall : Nat
  nsfrR8bSelfRectificationActive : Bool
  nsfrR8cNotificationRequired : Bool
  nsfrRule8aBreach : Bool
  nsfrR14NotificationRequired : Bool
  lmrActive : Bool
  lmrMinBps : Nat
  lmrRatioBps : Nat
  lmrMeetsFloor : Bool
  lmrRequiredAssetsCents : Nat
  lmrShortfallCents : Nat
  lmrRule7Breach : Bool
  lmrR8NotificationRequired : Bool
  lmrR14NotificationRequired : Bool
  cfrActive : Bool
  cfrMinBps : Nat
  cfrRatioBps : Nat
  cfrMeetsFloor : Bool
  cfrRequiredAvailableCents : Nat
  cfrShortfallCents : Nat
  cfrRule8dBreach : Bool
  cfrR14NotificationRequired : Bool
  immediateMaNotificationR14Required : Bool
  anyMaNotificationRequired : Bool
  overallCompliant : Bool
  deriving Repr, DecidableEq

/-! ## Core Arithmetic Helpers -/

def lcrPhaseBps (d : YMD) : Nat :=
  if d.toKey < cap155qCommencementDate.toKey then 0
  else if d.year == 2015 then lcr2015Bps
  else if d.year == 2016 then lcr2016Bps
  else if d.year == 2017 then lcr2017Bps
  else if d.year == 2018 then lcr2018Bps
  else lcr2019Bps

def cfrPhaseBps (d : YMD) : Nat :=
  if d.toKey < part3aCommencementDate.toKey then 0
  else if d.year == 2018 then cfr2018Bps
  else cfr2019Bps

def regimeName (d : YMD) : String :=
  if d.toKey < cap155qCommencementDate.toKey then "pre_cap155q"
  else if d.year == 2015 then "cap155q_2015_lcr60"
  else if d.year == 2016 then "cap155q_2016_lcr70"
  else if d.year == 2017 then "cap155q_2017_lcr80"
  else if d.year == 2018 then "cap155q_2018_lcr90_nsfr_cfr50"
  else "cap155q_2019_full_lcr100_nsfr100_cfr75"

def ceilRequiredCents (denom minBps : Nat) : Nat :=
  if minBps == 0 then 0 else (denom * minBps + bpsDenom - 1) / bpsDenom

def meetsFloorCrossMul (num denom minBps : Nat) : Bool :=
  decide (minBps * denom ≤ num * bpsDenom)

def evalRatioCore (active : Bool) (num denom minBps : Nat) : Bool × Nat × Nat × Nat :=
  if !active then (true, 0, 0, 0)
  else
    let meets := meetsFloorCrossMul num denom minBps
    let ratio := (num * bpsDenom) / denom
    let req := ceilRequiredCents denom minBps
    let shortfall := if meets then 0 else req - num
    (meets, ratio, req, shortfall)

def validYMD (d : YMD) : Bool :=
  d.year ≥ 1900 && d.year ≤ 2100 && d.month ≥ 1 && d.month ≤ 12 &&
    d.day ≥ 1 && d.day ≤ daysInMonth d.year d.month

/-! ## Evaluator -/

def evalLiquidityCore (inp : LiquidityInput) : LiquidityResult :=
  let d := inp.assessmentDate
  let capInForce := decide (cap155qCommencementDate.toKey ≤ d.toKey)
  let p3aInForce := decide (part3aCommencementDate.toKey ≤ d.toKey)
  let lcrActive := (inp.aiCategory == .category1) && capInForce
  let nsfrActive := (inp.aiCategory == .category1) && p3aInForce
  let lmrActive := (inp.aiCategory == .category2 || inp.aiCategory == .category2a) && capInForce
  let cfrActive := (inp.aiCategory == .category2a) && p3aInForce

  let lcrMin := if lcrActive then lcrPhaseBps d else 0
  let nsfrMin := if nsfrActive then nsfrMinBps else 0
  let lmrMin := if lmrActive then lmrMinBps else 0
  let cfrMin := if cfrActive then cfrPhaseBps d else 0

  let (lcrMeets, lcrRatio, lcrReq, lcrShort) :=
    evalRatioCore lcrActive inp.hqlaCents inp.netCashOutflowsCents lcrMin
  let lcrR4Breach := lcrActive && !lcrMeets && !inp.isMonetizingHqlaR6
  let lcrR6Event := lcrActive && !lcrMeets && inp.isMonetizingHqlaR6
  let lcrR5Notice := lcrActive && inp.anticipatedLcrShortfallR5
  let lcrR14Notice := lcrR4Breach || lcrR6Event

  let (nsfrMeets, nsfrRatio, nsfrReq, nsfrShort) :=
    evalRatioCore nsfrActive inp.asfCents inp.rsfCents nsfrMin
  let nsfrMeets90 := !nsfrActive || meetsFloorCrossMul inp.asfCents inp.rsfCents nsfrSelfRectFloorBps
  let nsfrDays :=
    match inp.nsfrFirstShortfallDate? with
    | some fd => daysSince1600Mar1 d - daysSince1600Mar1 fd
    | none => 0
  let nsfrR8bActive :=
    nsfrActive && !nsfrMeets && nsfrMeets90 && inp.noNsfrShortfallPrior12m &&
      inp.nsfrFirstShortfallDate?.isSome && decide (nsfrDays ≤ nsfrSelfRectDays)
  let nsfrR8cNotice := nsfrR8bActive
  let nsfrR8aBreach := nsfrActive && !nsfrMeets && !nsfrR8bActive
  let nsfrR14Notice := nsfrR8aBreach

  let (lmrMeets, lmrRatio, lmrReq, lmrShort) :=
    evalRatioCore lmrActive inp.liquefiableAssetsCents inp.qualifyingLiabilitiesCents lmrMin
  let lmrR7Breach := lmrActive && !lmrMeets
  let lmrR8Notice := lmrActive && inp.anticipatedLmrShortfallR8
  let lmrR14Notice := lmrR7Breach

  let (cfrMeets, cfrRatio, cfrReq, cfrShort) :=
    evalRatioCore cfrActive inp.coreFundingAvailableCents inp.coreFundingRequiredCents cfrMin
  let cfrR8dBreach := cfrActive && !cfrMeets
  let cfrR14Notice := cfrR8dBreach

  let immR14 := lcrR14Notice || nsfrR14Notice || lmrR14Notice || cfrR14Notice
  let anyNotice := immR14 || lcrR5Notice || lmrR8Notice || nsfrR8cNotice
  let overall := !lcrR4Breach && !nsfrR8aBreach && !lmrR7Breach && !cfrR8dBreach

  {
    assessmentDate := d
    aiCategory := inp.aiCategory
    cap155qInForce := capInForce
    part3aInForce := p3aInForce
    regimeApplied := regimeName d
    lcrActive := lcrActive
    lcrMinBps := lcrMin
    lcrRatioBps := lcrRatio
    lcrMeetsFloor := lcrMeets
    lcrRequiredHqlaCents := lcrReq
    lcrShortfallCents := lcrShort
    lcrRule4Breach := lcrR4Breach
    lcrMonetizationR6Event := lcrR6Event
    lcrR5NotificationRequired := lcrR5Notice
    lcrR14NotificationRequired := lcrR14Notice
    nsfrActive := nsfrActive
    nsfrMinBps := nsfrMin
    nsfrRatioBps := nsfrRatio
    nsfrMeetsFloor := nsfrMeets
    nsfrMeets90PctFloor := nsfrMeets90
    nsfrRequiredAsfCents := nsfrReq
    nsfrShortfallCents := nsfrShort
    nsfrDaysSinceFirstShortfall := nsfrDays
    nsfrR8bSelfRectificationActive := nsfrR8bActive
    nsfrR8cNotificationRequired := nsfrR8cNotice
    nsfrRule8aBreach := nsfrR8aBreach
    nsfrR14NotificationRequired := nsfrR14Notice
    lmrActive := lmrActive
    lmrMinBps := lmrMin
    lmrRatioBps := lmrRatio
    lmrMeetsFloor := lmrMeets
    lmrRequiredAssetsCents := lmrReq
    lmrShortfallCents := lmrShort
    lmrRule7Breach := lmrR7Breach
    lmrR8NotificationRequired := lmrR8Notice
    lmrR14NotificationRequired := lmrR14Notice
    cfrActive := cfrActive
    cfrMinBps := cfrMin
    cfrRatioBps := cfrRatio
    cfrMeetsFloor := cfrMeets
    cfrRequiredAvailableCents := cfrReq
    cfrShortfallCents := cfrShort
    cfrRule8dBreach := cfrR8dBreach
    cfrR14NotificationRequired := cfrR14Notice
    immediateMaNotificationR14Required := immR14
    anyMaNotificationRequired := anyNotice
    overallCompliant := overall
  }

def evalBankingLiquidity (inp : LiquidityInput) : Except String LiquidityResult := do
  if !validYMD inp.assessmentDate then
    throw "Invalid assessment_date."
  if inp.hqlaCents > maxAmountCents || inp.netCashOutflowsCents > maxAmountCents ||
     inp.asfCents > maxAmountCents || inp.rsfCents > maxAmountCents ||
     inp.liquefiableAssetsCents > maxAmountCents || inp.qualifyingLiabilitiesCents > maxAmountCents ||
     inp.coreFundingAvailableCents > maxAmountCents || inp.coreFundingRequiredCents > maxAmountCents then
    throw "Amount exceeds MAX_AMOUNT_CENTS."
  let d := inp.assessmentDate
  let capInForce := cap155qCommencementDate.toKey ≤ d.toKey
  let p3aInForce := part3aCommencementDate.toKey ≤ d.toKey
  let lcrActive := inp.aiCategory == .category1 && capInForce
  let nsfrActive := inp.aiCategory == .category1 && p3aInForce
  let lmrActive := (inp.aiCategory == .category2 || inp.aiCategory == .category2a) && capInForce
  let cfrActive := inp.aiCategory == .category2a && p3aInForce

  if lcrActive && (!inp.hasHqla || !inp.hasNetOutflows) then
    throw "Missing required LCR field for active Category 1 assessment."
  if inp.hasNetOutflows && inp.netCashOutflowsCents == 0 then
    throw "net_cash_outflows_cents must be >= 1."
  if nsfrActive && (!inp.hasAsf || !inp.hasRsf) then
    throw "Missing required NSFR field for active Category 1 assessment."
  if inp.hasRsf && inp.rsfCents == 0 then
    throw "rsf_cents must be >= 1."
  if inp.nsfrFirstShortfallDate?.isSome then
    if !nsfrActive then
      throw "nsfr_first_shortfall_date is not applicable when NSFR is inactive."
    match inp.nsfrFirstShortfallDate? with
    | some fd =>
      if !validYMD fd then
        throw "Invalid nsfr_first_shortfall_date."
      if d.toKey < fd.toKey then
        throw "nsfr_first_shortfall_date cannot be after assessment_date."
    | none => pure ()
  if lmrActive && (!inp.hasLiqAssets || !inp.hasQualLiab) then
    throw "Missing required LMR field for active Category 2/2A assessment."
  if inp.hasQualLiab && inp.qualifyingLiabilitiesCents == 0 then
    throw "qualifying_liabilities_cents must be >= 1."
  if cfrActive && (!inp.hasCfrAvail || !inp.hasCfrReq) then
    throw "Missing required CFR field for active Category 2A assessment."
  if inp.hasCfrReq && inp.coreFundingRequiredCents == 0 then
    throw "core_funding_required_cents must be >= 1."

  let res := evalLiquidityCore inp
  if nsfrActive && !res.nsfrMeetsFloor && res.nsfrMeets90PctFloor && inp.noNsfrShortfallPrior12m &&
     inp.nsfrFirstShortfallDate?.isNone then
    throw "Missing required nsfr_first_shortfall_date when claiming Rule 8B NSFR self-rectification."
  return res

/-! ## General Theorems -/

theorem cap155q_effective_date_regime_routing (inp : LiquidityInput) :
    let r := evalLiquidityCore inp
    (inp.assessmentDate.toKey < cap155qCommencementDate.toKey →
      r.cap155qInForce = false ∧ r.part3aInForce = false ∧ r.regimeApplied = "pre_cap155q" ∧
      r.overallCompliant = true ∧ r.immediateMaNotificationR14Required = false) ∧
    (cap155qCommencementDate.toKey ≤ inp.assessmentDate.toKey ∧
     inp.assessmentDate.toKey < part3aCommencementDate.toKey →
      r.cap155qInForce = true ∧ r.part3aInForce = false ∧
      r.nsfrActive = false ∧ r.cfrActive = false) ∧
    (part3aCommencementDate.toKey ≤ inp.assessmentDate.toKey →
      r.cap155qInForce = true ∧ r.part3aInForce = true) := by
  dsimp [evalLiquidityCore, cap155qCommencementDate, part3aCommencementDate, regimeName, YMD.toKey]
  refine ⟨?_, ?_, ?_⟩
  · intro h
    have hp : ¬ (20180101 ≤ inp.assessmentDate.year * 10000 + inp.assessmentDate.month * 100 + inp.assessmentDate.day) := by omega
    have hc : ¬ (20150101 ≤ inp.assessmentDate.year * 10000 + inp.assessmentDate.month * 100 + inp.assessmentDate.day) := by omega
    simp [hc, hp, h]
  · intro ⟨hc, hp⟩
    have hpn : ¬ (20180101 ≤ inp.assessmentDate.year * 10000 + inp.assessmentDate.month * 100 + inp.assessmentDate.day) := by omega
    simp [hc, hpn]
  · intro hp
    have hc : 20150101 ≤ inp.assessmentDate.year * 10000 + inp.assessmentDate.month * 100 + inp.assessmentDate.day := by omega
    simp [hc, hp]

theorem cap155q_lcr_phase_in_monotone_and_exact (d : YMD) (h1 : cap155qCommencementDate.toKey ≤ d.toKey) :
    (d.year = 2015 → lcrPhaseBps d = 6000) ∧
    (d.year = 2016 → lcrPhaseBps d = 7000) ∧
    (d.year = 2017 → lcrPhaseBps d = 8000) ∧
    (d.year = 2018 → lcrPhaseBps d = 9000) ∧
    (2019 ≤ d.year → lcrPhaseBps d = 10000) ∧
    6000 ≤ lcrPhaseBps d ∧ lcrPhaseBps d ≤ 10000 := by
  unfold lcrPhaseBps
  have hNotLt : ¬ (d.toKey < cap155qCommencementDate.toKey) := by omega
  simp only [hNotLt, ↓reduceIte]
  unfold lcr2015Bps lcr2016Bps lcr2017Bps lcr2018Bps lcr2019Bps
  by_cases h2015 : d.year == 2015 <;> by_cases h2016 : d.year == 2016 <;>
    by_cases h2017 : d.year == 2017 <;> by_cases h2018 : d.year == 2018 <;>
    simp_all <;> omega

theorem cap155q_cfr_phase_in_monotone_and_exact (d : YMD) (h1 : part3aCommencementDate.toKey ≤ d.toKey) :
    (d.year = 2018 → cfrPhaseBps d = 5000) ∧
    (2019 ≤ d.year → cfrPhaseBps d = 7500) ∧
    5000 ≤ cfrPhaseBps d ∧ cfrPhaseBps d ≤ 7500 := by
  unfold cfrPhaseBps
  have hNotLt : ¬ (d.toKey < part3aCommencementDate.toKey) := by omega
  simp only [hNotLt, ↓reduceIte]
  unfold cfr2018Bps cfr2019Bps
  by_cases h2018 : d.year == 2018 <;> simp_all <;> omega

theorem cap155q_cross_mul_exact_iff_floor_div (num denom minBps : Nat) (hDenom : 0 < denom) :
    meetsFloorCrossMul num denom minBps = true ↔ minBps ≤ (num * bpsDenom) / denom := by
  unfold meetsFloorCrossMul
  rw [decide_eq_true_eq]
  exact (Nat.le_div_iff_mul_le hDenom).symm

theorem cap155q_shortfall_cents_exact_restoration (num denom minBps : Nat) (_hDenom : 0 < denom) :
    let (_, _, _, short) := evalRatioCore true num denom minBps
    meetsFloorCrossMul (num + short) denom minBps = true ∧
      (meetsFloorCrossMul num denom minBps = true → short = 0) := by
  dsimp [evalRatioCore]
  by_cases hM : meetsFloorCrossMul num denom minBps = true
  · simp [hM]
  · have hMf : meetsFloorCrossMul num denom minBps = false := by
      cases h : meetsFloorCrossMul num denom minBps <;> simp_all
    simp only [hMf, Bool.false_eq_true, ↓reduceIte]
    have hMinPos : minBps ≠ 0 := by
      intro hz
      subst hz
      simp [meetsFloorCrossMul] at hMf
    have hCeil : ceilRequiredCents denom minBps = (denom * minBps + 9999) / 10000 := by
      simp [ceilRequiredCents, hMinPos, bpsDenom]
    have hLt : num * 10000 < denom * minBps := by
      unfold meetsFloorCrossMul bpsDenom at hMf
      have hNot : ¬ (minBps * denom ≤ num * 10000) := of_decide_eq_false hMf
      rw [Nat.mul_comm minBps denom] at hNot
      omega
    have hReqGeNum : num ≤ ceilRequiredCents denom minBps := by
      rw [hCeil]
      omega
    have hSum : num + (ceilRequiredCents denom minBps - num) = ceilRequiredCents denom minBps :=
      Nat.add_sub_cancel' hReqGeNum
    refine ⟨?_, False.elim⟩
    rw [hSum]
    unfold meetsFloorCrossMul
    rw [decide_eq_true_eq, hCeil, Nat.mul_comm minBps denom]
    unfold bpsDenom
    omega

theorem cap155q_r6_monetization_avoids_r4_breach_still_notifies_r14
    (inp : LiquidityInput)
    (hCat : inp.aiCategory = .category1)
    (hIn : cap155qCommencementDate.toKey ≤ inp.assessmentDate.toKey)
    (hShort : (evalLiquidityCore inp).lcrMeetsFloor = false)
    (hR6 : inp.isMonetizingHqlaR6 = true) :
    let r := evalLiquidityCore inp
    r.lcrRule4Breach = false ∧ r.lcrMonetizationR6Event = true ∧
      r.lcrR14NotificationRequired = true ∧ r.immediateMaNotificationR14Required = true := by
  have hS : (evalRatioCore true inp.hqlaCents inp.netCashOutflowsCents (lcrPhaseBps inp.assessmentDate)).1 = false := by
    simpa [evalLiquidityCore, hCat, hIn] using hShort
  simp [evalLiquidityCore, hCat, hIn, hS, hR6]

theorem cap155q_r8b_nsfr_self_rectification_and_r8c_notification
    (inp : LiquidityInput)
    (hActive : (evalLiquidityCore inp).nsfrActive = true)
    (hShort : (evalLiquidityCore inp).nsfrMeetsFloor = false) :
    let r := evalLiquidityCore inp
    (r.nsfrR8bSelfRectificationActive = true →
      r.nsfrRule8aBreach = false ∧ r.nsfrR8cNotificationRequired = true ∧
      r.nsfrR14NotificationRequired = false ∧ r.nsfrMeets90PctFloor = true ∧
      r.nsfrDaysSinceFirstShortfall ≤ 30) ∧
    (r.nsfrMeets90PctFloor = false →
      r.nsfrR8bSelfRectificationActive = false ∧ r.nsfrRule8aBreach = true ∧
      r.nsfrR14NotificationRequired = true ∧ r.immediateMaNotificationR14Required = true) := by
  have hCat : inp.aiCategory = .category1 := by
    simp only [evalLiquidityCore, Bool.and_eq_true, beq_iff_eq] at hActive
    exact hActive.1
  have hP3a : part3aCommencementDate.toKey ≤ inp.assessmentDate.toKey := by
    simp only [evalLiquidityCore, Bool.and_eq_true, decide_eq_true_eq] at hActive
    exact hActive.2
  have hS : (evalRatioCore true inp.asfCents inp.rsfCents nsfrMinBps).1 = false := by
    simpa [evalLiquidityCore, hCat, hP3a] using hShort
  refine ⟨?_, ?_⟩
  · intro hR8b
    have hR8b' := hR8b
    simp only [evalLiquidityCore, hCat, hP3a, beq_self_eq_true, decide_true,
      Bool.and_true, Bool.true_and, Bool.not_true, Bool.false_or,
      Bool.and_eq_true, nsfrSelfRectDays] at hR8b'
    have hDays :
        (match inp.nsfrFirstShortfallDate? with
          | some fd => daysSince1600Mar1 inp.assessmentDate - daysSince1600Mar1 fd
          | none => 0) ≤ 30 := of_decide_eq_true hR8b'.2
    refine ⟨?_, hR8b, ?_, ?_, hDays⟩
    · simp [evalLiquidityCore, hCat, hP3a, hS, hR8b', nsfrSelfRectDays, hDays]
    · simp [evalLiquidityCore, hCat, hP3a, hS, hR8b', nsfrSelfRectDays, hDays]
    · simp [evalLiquidityCore, hCat, hP3a, hR8b'.1.1.1]
  · intro hBelow90
    have h90 : meetsFloorCrossMul inp.asfCents inp.rsfCents nsfrSelfRectFloorBps = false := by
      simpa [evalLiquidityCore, hCat, hP3a] using hBelow90
    simp [evalLiquidityCore, hCat, hP3a, hS, h90]

theorem cap155q_category_scope_and_monotonic_compliance (inp : LiquidityInput) (delta : Nat) :
    let r := evalLiquidityCore inp
    (inp.aiCategory = .category1 → r.lmrActive = false ∧ r.cfrActive = false) ∧
    (inp.aiCategory = .category2 → r.lcrActive = false ∧ r.nsfrActive = false ∧ r.cfrActive = false) ∧
    (inp.aiCategory = .category2a → r.lcrActive = false ∧ r.nsfrActive = false) ∧
    (let r2 := evalLiquidityCore { inp with
        hqlaCents := inp.hqlaCents + delta
        asfCents := inp.asfCents + delta
        liquefiableAssetsCents := inp.liquefiableAssetsCents + delta
        coreFundingAvailableCents := inp.coreFundingAvailableCents + delta }
     (r.lcrMeetsFloor = true → r2.lcrMeetsFloor = true) ∧
     (r.nsfrMeetsFloor = true → r2.nsfrMeetsFloor = true) ∧
     (r.lmrMeetsFloor = true → r2.lmrMeetsFloor = true) ∧
     (r.cfrMeetsFloor = true → r2.cfrMeetsFloor = true)) := by
  have mono_floor : ∀ (active : Bool) (num denom minBps : Nat),
      (evalRatioCore active num denom minBps).1 = true →
      (evalRatioCore active (num + delta) denom minBps).1 = true := by
    intro active num denom minBps h
    unfold evalRatioCore at h ⊢
    cases active
    · simp
    · simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte, meetsFloorCrossMul, decide_eq_true_eq] at h ⊢
      have : num * bpsDenom ≤ (num + delta) * bpsDenom := Nat.mul_le_mul_right _ (Nat.le_add_right _ _)
      omega
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro h; simp [evalLiquidityCore, h]
  · intro h; simp [evalLiquidityCore, h]
  · intro h; simp [evalLiquidityCore, h]
  · dsimp [evalLiquidityCore]
    exact ⟨mono_floor _ _ _ _, mono_floor _ _ _ _, mono_floor _ _ _ _, mono_floor _ _ _ _⟩

/-! ## CLI -/

def cap155qLeanTheorems : List String := [
  "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_effective_date_regime_routing",
  "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_lcr_phase_in_monotone_and_exact",
  "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_cfr_phase_in_monotone_and_exact",
  "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_cross_mul_exact_iff_floor_div",
  "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_shortfall_cents_exact_restoration",
  "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_r6_monetization_avoids_r4_breach_still_notifies_r14",
  "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_r8b_nsfr_self_rectification_and_r8c_notification",
  "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_category_scope_and_monotonic_compliance"
]

private def parseStrictNat (label s : String) : Except String Nat :=
  if s.isEmpty || !(s.all Char.isDigit) then
    .error s!"Invalid non-negative integer for {label}: {s}"
  else if s.length > 1 && s.startsWith "0" then
    .error s!"Leading zeros not permitted for {label}: {s}"
  else
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseOptNat (label s : String) : Except String (Bool × Nat) :=
  if s == "-" then .ok (false, 0)
  else
    match parseStrictNat label s with
    | .ok n => .ok (true, n)
    | .error e => .error e

private def parseBoolStrict (label s : String) : Except String Bool :=
  if s == "true" then .ok true
  else if s == "false" then .ok false
  else .error s!"Invalid boolean for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => if d.toISO == s then .ok d else .error s!"{label} must use YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseOptIsoStrict (label s : String) : Except String (Option YMD) :=
  if s == "-" then .ok none
  else
    match parseIsoStrict label s with
    | .ok d => .ok (some d)
    | .error e => .error e

private def parseAiCategory (s : String) : Except String AiCategory :=
  if s == "category_1" then .ok .category1
  else if s == "category_2" then .ok .category2
  else if s == "category_2a" then .ok .category2a
  else .error s!"Unsupported ai_category: {s}"

/--
  `hk-rules cap155q-liquidity <assessment_date> <ai_category>
  <hqla_cents|-> <net_cash_outflows_cents|-> <is_monetizing_hqla_r6> <anticipated_lcr_shortfall_r5>
  <asf_cents|-> <rsf_cents|-> <no_nsfr_shortfall_prior_12m> <nsfr_first_shortfall_date|->
  <liquefiable_assets_cents|-> <qualifying_liabilities_cents|-> <anticipated_lmr_shortfall_r8>
  <core_funding_available_cents|-> <core_funding_required_cents|->`.
-/
def evalBankingLiquidityCli (args : List String) : Except String String := do
  match args with
  | [dateStr, catStr, hqlaStr, outStr, r6Str, r5Str, asfStr, rsfStr, noPriorStr, firstShortStr,
     liqStr, qualStr, r8Str, cfrAvStr, cfrRqStr] =>
    let (hasHqla, hqla) ← parseOptNat "hqla_cents" hqlaStr
    let (hasOut, out) ← parseOptNat "net_cash_outflows_cents" outStr
    let (hasAsf, asf) ← parseOptNat "asf_cents" asfStr
    let (hasRsf, rsf) ← parseOptNat "rsf_cents" rsfStr
    let (hasLiq, liq) ← parseOptNat "liquefiable_assets_cents" liqStr
    let (hasQual, qual) ← parseOptNat "qualifying_liabilities_cents" qualStr
    let (hasCfrAv, cfrAv) ← parseOptNat "core_funding_available_cents" cfrAvStr
    let (hasCfrRq, cfrRq) ← parseOptNat "core_funding_required_cents" cfrRqStr
    let inp : LiquidityInput := {
      assessmentDate := ← parseIsoStrict "assessment_date" dateStr
      aiCategory := ← parseAiCategory catStr
      hasHqla := hasHqla
      hqlaCents := hqla
      hasNetOutflows := hasOut
      netCashOutflowsCents := out
      isMonetizingHqlaR6 := ← parseBoolStrict "is_monetizing_hqla_r6" r6Str
      anticipatedLcrShortfallR5 := ← parseBoolStrict "anticipated_lcr_shortfall_r5" r5Str
      hasAsf := hasAsf
      asfCents := asf
      hasRsf := hasRsf
      rsfCents := rsf
      noNsfrShortfallPrior12m := ← parseBoolStrict "no_nsfr_shortfall_prior_12m" noPriorStr
      nsfrFirstShortfallDate? := ← parseOptIsoStrict "nsfr_first_shortfall_date" firstShortStr
      hasLiqAssets := hasLiq
      liquefiableAssetsCents := liq
      hasQualLiab := hasQual
      qualifyingLiabilitiesCents := qual
      anticipatedLmrShortfallR8 := ← parseBoolStrict "anticipated_lmr_shortfall_r8" r8Str
      hasCfrAvail := hasCfrAv
      coreFundingAvailableCents := cfrAv
      hasCfrReq := hasCfrRq
      coreFundingRequiredCents := cfrRq
    }
    let r ← evalBankingLiquidity inp
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr "hkma.cap155q.banking_liquidity_lcr_nsfr"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("assessment_date", jStr r.assessmentDate.toISO),
      ("ai_category", jStr r.aiCategory.toSlug),
      ("cap155q_in_force", jBool r.cap155qInForce),
      ("part3a_in_force", jBool r.part3aInForce),
      ("regime_applied", jStr r.regimeApplied),
      ("lcr_active", jBool r.lcrActive),
      ("lcr_min_bps", jNat r.lcrMinBps),
      ("lcr_ratio_bps", jNat r.lcrRatioBps),
      ("lcr_meets_floor", jBool r.lcrMeetsFloor),
      ("lcr_required_hqla_cents", jNat r.lcrRequiredHqlaCents),
      ("lcr_shortfall_cents", jNat r.lcrShortfallCents),
      ("lcr_rule4_breach", jBool r.lcrRule4Breach),
      ("lcr_monetization_r6_event", jBool r.lcrMonetizationR6Event),
      ("lcr_r5_notification_required", jBool r.lcrR5NotificationRequired),
      ("lcr_r14_notification_required", jBool r.lcrR14NotificationRequired),
      ("nsfr_active", jBool r.nsfrActive),
      ("nsfr_min_bps", jNat r.nsfrMinBps),
      ("nsfr_ratio_bps", jNat r.nsfrRatioBps),
      ("nsfr_meets_floor", jBool r.nsfrMeetsFloor),
      ("nsfr_meets_90pct_floor", jBool r.nsfrMeets90PctFloor),
      ("nsfr_required_asf_cents", jNat r.nsfrRequiredAsfCents),
      ("nsfr_shortfall_cents", jNat r.nsfrShortfallCents),
      ("nsfr_days_since_first_shortfall", jNat r.nsfrDaysSinceFirstShortfall),
      ("nsfr_r8b_self_rectification_active", jBool r.nsfrR8bSelfRectificationActive),
      ("nsfr_r8c_notification_required", jBool r.nsfrR8cNotificationRequired),
      ("nsfr_rule8a_breach", jBool r.nsfrRule8aBreach),
      ("nsfr_r14_notification_required", jBool r.nsfrR14NotificationRequired),
      ("lmr_active", jBool r.lmrActive),
      ("lmr_min_bps", jNat r.lmrMinBps),
      ("lmr_ratio_bps", jNat r.lmrRatioBps),
      ("lmr_meets_floor", jBool r.lmrMeetsFloor),
      ("lmr_required_assets_cents", jNat r.lmrRequiredAssetsCents),
      ("lmr_shortfall_cents", jNat r.lmrShortfallCents),
      ("lmr_rule7_breach", jBool r.lmrRule7Breach),
      ("lmr_r8_notification_required", jBool r.lmrR8NotificationRequired),
      ("lmr_r14_notification_required", jBool r.lmrR14NotificationRequired),
      ("cfr_active", jBool r.cfrActive),
      ("cfr_min_bps", jNat r.cfrMinBps),
      ("cfr_ratio_bps", jNat r.cfrRatioBps),
      ("cfr_meets_floor", jBool r.cfrMeetsFloor),
      ("cfr_required_available_cents", jNat r.cfrRequiredAvailableCents),
      ("cfr_shortfall_cents", jNat r.cfrShortfallCents),
      ("cfr_rule8d_breach", jBool r.cfrRule8dBreach),
      ("cfr_r14_notification_required", jBool r.cfrR14NotificationRequired),
      ("immediate_ma_notification_r14_required", jBool r.immediateMaNotificationR14Required),
      ("any_ma_notification_required", jBool r.anyMaNotificationRequired),
      ("overall_compliant", jBool r.overallCompliant),
      ("lean_theorems", jArr (cap155qLeanTheorems.map jStr))
    ]
  | _ => .error "expected 15 arguments"

private def runBankingLiquidityCli (args : List String) : IO UInt32 := do
  if args.length != 15 then
    IO.eprintln "Usage: hk-rules cap155q-liquidity <assessment_date> <ai_category> <hqla_cents|-> <net_cash_outflows_cents|-> <is_monetizing_hqla_r6> <anticipated_lcr_shortfall_r5> <asf_cents|-> <rsf_cents|-> <no_nsfr_shortfall_prior_12m> <nsfr_first_shortfall_date|-> <liquefiable_assets_cents|-> <qualifying_liabilities_cents|-> <anticipated_lmr_shortfall_r8> <core_funding_available_cents|-> <core_funding_required_cents|->"
    return 1
  match evalBankingLiquidityCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap155q-liquidity", runBankingLiquidityCli)
]

end HKRules.Rules.Banking.LiquidityLcrNsfr
