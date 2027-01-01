/-
  HKRules.Rules.Banking.BaselCapitalBuffers
  Clean-room formalization of Hong Kong Banking (Capital) Rules (Cap. 155L):
  - s. 3B / Table 1 Pillar 1 minimum capital ratios (4.5% CET1, 6.0% Tier 1, 8.0% Total; eff. 2015-01-01)
  - Part 1B s. 3M CCoB phase-in (2016: 0.625%, 2017: 1.25%, 2018: 1.875%, 2019+: 2.5%),
    ss. 3N-3R CCyB (0..250 bps), and ss. 3S-3V higher-of G-SIB/D-SIB HLA (1.0%..3.5%)
  - s. 3G / s. 3J Table 1AA net CET1 ratio quartile and Maximum Distributable Amount (0/20/40/60/100%)
  - Part 11 ss. 356-358 Basel III Final Reform output floor phase-in (L.N. 167 of 2023, L.N. 132 of 2024):
    2025: 50%, 2026: 55%, 2027: 60%, 2028: 65%, 2029: 70%, 2030+: 72.5%

  Exact integer math throughout (no floating point): `bpsDenom = 10000`, `tenthBpsScale = 100000`
  so transitional CCoB rates (625, 1250, 1875, 2500 tenth-bps) and quartile comparisons
  cross-multiply with zero rounding loss.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Banking.BaselCapitalBuffers

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Parameters -/

def s3bCommencementDate : YMD := { year := 2015, month := 1, day := 1 }
def ccobPhaseInStartDate : YMD := { year := 2016, month := 1, day := 1 }
def ccobFullDate : YMD := { year := 2019, month := 1, day := 1 }
def outputFloorCommencementDate : YMD := { year := 2025, month := 1, day := 1 }
def outputFloorFullDate : YMD := { year := 2030, month := 1, day := 1 }

def bpsDenom : Nat := 10000
def tenthBpsScale : Nat := 100000
def minCet1ConstBps : Nat := 450
def minTier1ConstBps : Nat := 600
def minTotalConstBps : Nat := 800

def maxAmountCents : Nat := 100000000000000000
def maxCcybBps : Nat := 250
def maxCcybTenthBps : Nat := 2500
def maxYear : Nat := 2100

/-! ## Types -/

inductive HlaBucket where
  | none
  | bucket1
  | bucket2
  | bucket3
  | bucket4
  | bucket5
  deriving Repr, DecidableEq

def HlaBucket.toBps : HlaBucket → Nat
  | .none => 0
  | .bucket1 => 100
  | .bucket2 => 150
  | .bucket3 => 200
  | .bucket4 => 250
  | .bucket5 => 350

structure BaselCapitalInput where
  assessmentDate : YMD
  cet1CapitalCents : Nat
  at1CapitalCents : Nat
  tier2CapitalCents : Nat
  actualRwaCents : Nat
  useInternalModels : Bool
  standardizedRwaCents : Nat
  ccybTenthBps : Nat
  gsibHlaBucket : HlaBucket
  dsibHlaBucket : HlaBucket
  distributableProfitCents : Nat := 0
  deriving Repr, DecidableEq

structure BaselCapitalResult where
  assessmentDate : YMD
  regime : String
  s3bInForce : Bool
  ccobInForce : Bool
  outputFloorInForce : Bool
  outputFloorApplied : Bool
  outputFloorBps : Nat
  flooredRwaCents : Nat
  effectiveRwaCents : Nat
  outputFloorBinding : Bool
  tier1CapitalCents : Nat
  totalCapitalCents : Nat
  minCet1Bps : Nat
  minTier1Bps : Nat
  minTotalBps : Nat
  cet1RatioBps : Nat
  tier1RatioBps : Nat
  totalRatioBps : Nat
  cet1MinCompliant : Bool
  tier1MinCompliant : Bool
  totalMinCompliant : Bool
  pillar1Compliant : Bool
  ccobTenthBps : Nat
  bufferPhaseInPct : Nat
  ccybCapTenthBps : Nat
  effectiveCcybTenthBps : Nat
  effectiveCcybBps : Nat
  ccybCapped : Bool
  gsibHlaBps : Nat
  dsibHlaBps : Nat
  effectiveHlaTenthBps : Nat
  effectiveHlaBps : Nat
  hlaSource : String
  bufferLevelTenthBps : Nat
  bufferLevelBps : Nat
  totalCet1TargetTenthBps : Nat
  netCet1RatioTenthBps : Nat
  netCet1RatioBps : Nat
  distributionBand : String
  maxDistributionPct : Nat
  distributionRestricted : Bool
  maxDistributableAmountCents : Nat
  bufferCompliant : Bool
  overallCompliant : Bool
  deriving Repr, DecidableEq

/-! ## Helpers & Evaluator -/

def ccobTenthBpsFor (d : YMD) : Nat :=
  if d.year < 2016 then 0
  else if d.year ≥ 2019 then 2500
  else if d.year == 2016 then 625
  else if d.year == 2017 then 1250
  else 1875

def bufferPhasePctFor (d : YMD) : Nat :=
  if d.year < 2016 then 0
  else if d.year ≥ 2019 then 100
  else if d.year == 2016 then 25
  else if d.year == 2017 then 50
  else 75

def ccybCapTenthBpsFor (d : YMD) : Nat :=
  if d.year < 2016 then 0
  else if d.year ≥ 2019 then 2500
  else if d.year == 2016 then 625
  else if d.year == 2017 then 1250
  else 1875

def outputFloorBpsFor (d : YMD) : Nat :=
  if d.year < 2025 then 0
  else if d.year ≥ 2030 then 7250
  else if d.year == 2025 then 5000
  else if d.year == 2026 then 5500
  else if d.year == 2027 then 6000
  else if d.year == 2028 then 6500
  else 7000

def bandFor (p1Ok : Bool) (bufTenth netNum bufThresh : Nat) : String :=
  if !p1Ok then "pillar1_breach"
  else if bufTenth == 0 || bufThresh < netNum then "above_buffer_level"
  else if 3 * bufThresh < 4 * netNum then "quartile_4"
  else if 2 * bufThresh < 4 * netNum then "quartile_3"
  else if bufThresh < 4 * netNum then "quartile_2"
  else "quartile_1"

def netCet1NumFor (cet1 at1 tier2 effRwa : Nat) : Nat :=
  let availCet1 := cet1 * tenthBpsScale - minCet1ConstBps * 10 * effRwa
  let availTier1 := (cet1 + at1) * tenthBpsScale - minTier1ConstBps * 10 * effRwa
  let availTotal := (cet1 + at1 + tier2) * tenthBpsScale - minTotalConstBps * 10 * effRwa
  Nat.min availCet1 (Nat.min availTier1 availTotal)

def table1aaPctFor : String → Nat
  | "pillar1_breach" => 0
  | "quartile_1" => 0
  | "quartile_2" => 20
  | "quartile_3" => 40
  | "quartile_4" => 60
  | _ => 100

def BaselCapitalInput.firstError (inp : BaselCapitalInput) : Option String :=
  if inp.assessmentDate.year < 2015 then
    some "assessment_date must be on or after 2015-01-01 (Cap. 155L s. 3B commencement; pre-2015 regimes are not modeled)."
  else if maxYear < inp.assessmentDate.year then
    some s!"assessment_date must be between 2015-01-01 and {maxYear}-12-31."
  else if maxAmountCents < inp.cet1CapitalCents then
    some s!"Field 'cet1_capital_cents' out of range (0..{maxAmountCents})."
  else if maxAmountCents < inp.at1CapitalCents then
    some s!"Field 'at1_capital_cents' out of range (0..{maxAmountCents})."
  else if maxAmountCents < inp.tier2CapitalCents then
    some s!"Field 'tier2_capital_cents' out of range (0..{maxAmountCents})."
  else if inp.actualRwaCents == 0 || maxAmountCents < inp.actualRwaCents then
    some s!"Field 'actual_rwa_cents' out of range (1..{maxAmountCents})."
  else if maxAmountCents < inp.standardizedRwaCents then
    some s!"Field 'standardized_rwa_cents' out of range (0..{maxAmountCents})."
  else if maxCcybTenthBps < inp.ccybTenthBps then
    some s!"Field 'ccyb_tenth_bps' out of range (0..{maxCcybTenthBps})."
  else if maxAmountCents < inp.distributableProfitCents then
    some s!"Field 'distributable_profit_cents' out of range (0..{maxAmountCents})."
  else if outputFloorCommencementDate.toKey ≤ inp.assessmentDate.toKey &&
      inp.useInternalModels && inp.standardizedRwaCents == 0 then
    some "standardized_rwa_cents must be >= 1 when use_internal_models is true on or after 2025-01-01."
  else
    none

def BaselCapitalInput.receipt (inp : BaselCapitalInput) : BaselCapitalResult :=
  let s3bInForce := true
  let ccobInForce := decide (2016 ≤ inp.assessmentDate.year)
  let ccobFull := decide (2019 ≤ inp.assessmentDate.year)
  let floorInForce := decide (2025 ≤ inp.assessmentDate.year)
  let regime :=
    if !ccobInForce then "basel3_s3b_minimums_only"
    else if !ccobFull then "basel3_ccob_phase_in"
    else if !floorInForce then "basel3_full_buffers"
    else "basel3_final_output_floor"
  let floorBps := outputFloorBpsFor inp.assessmentDate
  let floorApplied := floorInForce && inp.useInternalModels
  let flooredRwa := if floorApplied then (inp.standardizedRwaCents * floorBps) / bpsDenom else 0
  let effRwa := if floorApplied then Nat.max inp.actualRwaCents flooredRwa else inp.actualRwaCents
  let floorBinding := floorApplied && decide (inp.actualRwaCents < flooredRwa)
  let minCet1 := minCet1ConstBps
  let minTier1 := minTier1ConstBps
  let minTotal := minTotalConstBps
  let tier1Cents := inp.cet1CapitalCents + inp.at1CapitalCents
  let totalCents := tier1Cents + inp.tier2CapitalCents
  let cet1Ratio := (inp.cet1CapitalCents * bpsDenom) / effRwa
  let tier1Ratio := (tier1Cents * bpsDenom) / effRwa
  let totalRatio := (totalCents * bpsDenom) / effRwa
  let cet1Ok := decide (minCet1 * effRwa ≤ inp.cet1CapitalCents * bpsDenom)
  let tier1Ok := decide (minTier1 * effRwa ≤ tier1Cents * bpsDenom)
  let totalOk := decide (minTotal * effRwa ≤ totalCents * bpsDenom)
  let p1Ok := cet1Ok && tier1Ok && totalOk
  let ccobTenth := ccobTenthBpsFor inp.assessmentDate
  let phasePct := bufferPhasePctFor inp.assessmentDate
  let ccybCap := ccybCapTenthBpsFor inp.assessmentDate
  let effCcybTenth := Nat.min inp.ccybTenthBps ccybCap
  let effCcyb := effCcybTenth / 10
  let ccybCapped := ccobInForce && decide (ccybCap < inp.ccybTenthBps)
  let gsibBps := inp.gsibHlaBucket.toBps
  let dsibBps := inp.dsibHlaBucket.toBps
  let effHlaTenth := (Nat.max gsibBps dsibBps * phasePct) / 10
  let effHla := effHlaTenth / 10
  let hlaSrc :=
    if effHlaTenth == 0 then "none"
    else if dsibBps ≤ gsibBps then "gsib"
    else "dsib"
  let bufTenth := ccobTenth + effCcybTenth + effHlaTenth
  let bufBps := bufTenth / 10
  let targetTenth := minCet1 * 10 + bufTenth
  let netNum := netCet1NumFor inp.cet1CapitalCents inp.at1CapitalCents inp.tier2CapitalCents effRwa
  let netTenth := netNum / effRwa
  let netBps := netTenth / 10
  let bufThresh := bufTenth * effRwa
  let band := bandFor p1Ok bufTenth netNum bufThresh
  let maxPct := table1aaPctFor band
  let bufOk := p1Ok && (decide (bufTenth = 0) || decide (bufThresh < netNum))
  let restricted := decide (maxPct < 100)
  let mda := (inp.distributableProfitCents * maxPct) / 100
  let overall := p1Ok && bufOk
  {
    assessmentDate := inp.assessmentDate
    regime := regime
    s3bInForce := s3bInForce
    ccobInForce := ccobInForce
    outputFloorInForce := floorInForce
    outputFloorApplied := floorApplied
    outputFloorBps := floorBps
    flooredRwaCents := flooredRwa
    effectiveRwaCents := effRwa
    outputFloorBinding := floorBinding
    tier1CapitalCents := tier1Cents
    totalCapitalCents := totalCents
    minCet1Bps := minCet1
    minTier1Bps := minTier1
    minTotalBps := minTotal
    cet1RatioBps := cet1Ratio
    tier1RatioBps := tier1Ratio
    totalRatioBps := totalRatio
    cet1MinCompliant := cet1Ok
    tier1MinCompliant := tier1Ok
    totalMinCompliant := totalOk
    pillar1Compliant := p1Ok
    ccobTenthBps := ccobTenth
    bufferPhaseInPct := phasePct
    ccybCapTenthBps := ccybCap
    effectiveCcybTenthBps := effCcybTenth
    effectiveCcybBps := effCcyb
    ccybCapped := ccybCapped
    gsibHlaBps := gsibBps
    dsibHlaBps := dsibBps
    effectiveHlaTenthBps := effHlaTenth
    effectiveHlaBps := effHla
    hlaSource := hlaSrc
    bufferLevelTenthBps := bufTenth
    bufferLevelBps := bufBps
    totalCet1TargetTenthBps := targetTenth
    netCet1RatioTenthBps := netTenth
    netCet1RatioBps := netBps
    distributionBand := band
    maxDistributionPct := maxPct
    distributionRestricted := restricted
    maxDistributableAmountCents := mda
    bufferCompliant := bufOk
    overallCompliant := overall
  }

/-- `hk_cap155l_basel_capital_eval`: first validation error, or the receipt. Called by the CLI. -/
def evalBaselCapital (inp : BaselCapitalInput) : Except String BaselCapitalResult :=
  match inp.firstError with
  | some msg => .error msg
  | none => .ok inp.receipt

/-! ## Helper Lemmas -/

private theorem eval_ok_iff (inp : BaselCapitalInput) (r : BaselCapitalResult) :
    evalBaselCapital inp = .ok r ↔ inp.firstError = none ∧ inp.receipt = r := by
  unfold evalBaselCapital
  cases inp.firstError <;> simp

private theorem date_toKey_order {d : YMD} :
    (d.toKey < s3bCommencementDate.toKey → d.toKey < ccobPhaseInStartDate.toKey) ∧
    (d.toKey < ccobPhaseInStartDate.toKey → d.toKey < ccobFullDate.toKey) ∧
    (d.toKey < ccobFullDate.toKey → d.toKey < outputFloorCommencementDate.toKey) := by
  simp only [s3bCommencementDate, ccobPhaseInStartDate, ccobFullDate, outputFloorCommencementDate, YMD.toKey]
  omega

private theorem band_rank (s : String) :
    s = "pillar1_breach" ∨ s = "quartile_1" ∨ s = "quartile_2" ∨
      s = "quartile_3" ∨ s = "quartile_4" ∨ s = "above_buffer_level" →
    table1aaPctFor s ≤ 100 := by
  rintro (rfl | rfl | rfl | rfl | rfl | rfl) <;> simp [table1aaPctFor]

/-! ## Exported General-Property Theorems -/

/-- Effective-date routing across all four supported Cap. 155L regimes (s. 3B only, CCoB phase-in,
    full Basel III buffers, and Basel III Final Reform output floor from 2025-01-01). Pre-2015 dates are rejected. -/
theorem cap155l_regime_cutoff_routing
    (inp : BaselCapitalInput) (r : BaselCapitalResult) (h : evalBaselCapital inp = .ok r) :
    2015 ≤ inp.assessmentDate.year ∧
      r.s3bInForce = true ∧
      r.ccobInForce = decide (2016 ≤ inp.assessmentDate.year) ∧
      r.outputFloorInForce = decide (2025 ≤ inp.assessmentDate.year) ∧
      (r.ccobInForce = false → r.regime = "basel3_s3b_minimums_only" ∧ r.ccobTenthBps = 0) ∧
      (r.ccobInForce = true → inp.assessmentDate.year < 2019 → r.regime = "basel3_ccob_phase_in") ∧
      (2019 ≤ inp.assessmentDate.year → r.outputFloorInForce = false → r.regime = "basel3_full_buffers") ∧
      (r.outputFloorInForce = true → r.regime = "basel3_final_output_floor") := by
  obtain ⟨hErr, rfl⟩ := (eval_ok_iff inp r).mp h
  have hGe2015 : 2015 ≤ inp.assessmentDate.year := by
    unfold BaselCapitalInput.firstError at hErr
    by_cases hLt : inp.assessmentDate.year < 2015
    · simp [hLt] at hErr
    · omega
  unfold BaselCapitalInput.receipt
  dsimp only
  refine ⟨hGe2015, rfl, rfl, rfl, ?_, ?_, ?_, ?_⟩
  · intro hC
    simp only [decide_eq_false_iff_not, Nat.not_le] at hC
    have h2 : ¬ 2016 ≤ inp.assessmentDate.year := by omega
    simp [h2, ccobTenthBpsFor, hC]
  · intro hC hLtF
    simp only [decide_eq_true_eq] at hC
    have hNotF : ¬ 2019 ≤ inp.assessmentDate.year := by omega
    simp [hC, hNotF]
  · intro hGeF hNoO
    simp only [decide_eq_false_iff_not, Nat.not_le] at hNoO
    have hC : 2016 ≤ inp.assessmentDate.year := by omega
    have hNotO : ¬ 2025 ≤ inp.assessmentDate.year := by omega
    simp [hC, hGeF, hNotO]
  · intro hO
    simp only [decide_eq_true_eq] at hO
    have hC : 2016 ≤ inp.assessmentDate.year := by omega
    have hF : 2019 ≤ inp.assessmentDate.year := by omega
    simp [hC, hF, hO]

/-- Cap. 155L s. 3B / Table 1 Pillar 1 minimums (4.5% CET1, 6.0% Tier 1, 8.0% Total) and exact
    cross-multiplied compliance checks against `effectiveRwaCents`. -/
theorem cap155l_pillar1_minimums_exact
    (inp : BaselCapitalInput) (r : BaselCapitalResult) (h : evalBaselCapital inp = .ok r) :
    r.minCet1Bps = 450 ∧ r.minTier1Bps = 600 ∧ r.minTotalBps = 800 ∧
      (r.cet1MinCompliant = true ↔ 450 * r.effectiveRwaCents ≤ inp.cet1CapitalCents * bpsDenom) ∧
      (r.tier1MinCompliant = true ↔ 600 * r.effectiveRwaCents ≤ r.tier1CapitalCents * bpsDenom) ∧
      (r.totalMinCompliant = true ↔ 800 * r.effectiveRwaCents ≤ r.totalCapitalCents * bpsDenom) ∧
      (r.overallCompliant = true → r.pillar1Compliant = true ∧ r.bufferCompliant = true) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold BaselCapitalInput.receipt
  dsimp only
  refine ⟨rfl, rfl, rfl, by simp [minCet1ConstBps], by simp [minTier1ConstBps], by simp [minTotalConstBps], ?_⟩
  intro hOv
  rw [Bool.and_eq_true] at hOv
  exact hOv

private theorem ccyb_le_max_of_ok (inp : BaselCapitalInput) (hErr : inp.firstError = none) :
    inp.ccybTenthBps ≤ maxCcybTenthBps := by
  unfold BaselCapitalInput.firstError at hErr
  split at hErr <;> try contradiction
  split at hErr <;> try contradiction
  split at hErr <;> try contradiction
  split at hErr <;> try contradiction
  split at hErr <;> try contradiction
  split at hErr <;> try contradiction
  split at hErr <;> try contradiction
  split at hErr <;> try contradiction
  omega

/-- Cap. 155L s. 3M CCoB phase-in, ss. 3T(2)/3V(2) HLA phase-in pct, and s. 3O/s. 3Q CCyB transitional cap. -/
theorem cap155l_ccob_phase_in_schedule
    (inp : BaselCapitalInput) (r : BaselCapitalResult) (h : evalBaselCapital inp = .ok r) :
    (inp.assessmentDate.year < 2016 →
      r.ccobTenthBps = 0 ∧ r.bufferPhaseInPct = 0 ∧ r.ccybCapTenthBps = 0) ∧
    (inp.assessmentDate.year = 2016 →
      r.ccobTenthBps = 625 ∧ r.bufferPhaseInPct = 25 ∧ r.ccybCapTenthBps = 625) ∧
    (inp.assessmentDate.year = 2017 →
      r.ccobTenthBps = 1250 ∧ r.bufferPhaseInPct = 50 ∧ r.ccybCapTenthBps = 1250) ∧
    (inp.assessmentDate.year = 2018 →
      r.ccobTenthBps = 1875 ∧ r.bufferPhaseInPct = 75 ∧ r.ccybCapTenthBps = 1875) ∧
    (2019 ≤ inp.assessmentDate.year →
      r.ccobTenthBps = 2500 ∧ r.bufferPhaseInPct = 100 ∧ r.ccybCapTenthBps = 2500 ∧
      r.bufferLevelBps = r.bufferLevelTenthBps / 10) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold BaselCapitalInput.receipt ccobTenthBpsFor bufferPhasePctFor ccybCapTenthBpsFor
  dsimp only
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · intro hLt; simp [hLt]
  · intro hY; simp [hY]
  · intro hY; simp [hY]
  · intro hY; simp [hY]
  · intro hFull
    have hNotLt : ¬ inp.assessmentDate.year < 2016 := by omega
    simp [hNotLt, hFull]

/-- Cap. 155L s. 3G / ss. 3S-3V: effective HLA takes the phased higher of G-SIB and D-SIB (never the sum),
    and effective CCyB obeys the transitional cap. -/
theorem cap155l_hla_takes_max_not_sum
    (inp : BaselCapitalInput) (r : BaselCapitalResult) (h : evalBaselCapital inp = .ok r) :
    (r.ccobInForce = true →
      r.effectiveHlaTenthBps = (Nat.max inp.gsibHlaBucket.toBps inp.dsibHlaBucket.toBps * r.bufferPhaseInPct) / 10 ∧
      r.effectiveHlaTenthBps ≤ ((inp.gsibHlaBucket.toBps + inp.dsibHlaBucket.toBps) * r.bufferPhaseInPct) / 10 ∧
      r.effectiveCcybTenthBps = Nat.min inp.ccybTenthBps r.ccybCapTenthBps ∧
      r.effectiveCcybTenthBps ≤ r.ccybCapTenthBps ∧
      r.bufferLevelTenthBps = r.ccobTenthBps + r.effectiveCcybTenthBps + r.effectiveHlaTenthBps) ∧
    (2019 ≤ inp.assessmentDate.year →
      r.effectiveHlaBps = Nat.max inp.gsibHlaBucket.toBps inp.dsibHlaBucket.toBps ∧
      r.effectiveCcybTenthBps = inp.ccybTenthBps) ∧
    (r.ccobInForce = false →
      r.effectiveHlaTenthBps = 0 ∧ r.effectiveHlaBps = 0 ∧
      r.effectiveCcybTenthBps = 0 ∧ r.hlaSource = "none") := by
  obtain ⟨hErr, rfl⟩ := (eval_ok_iff inp r).mp h
  have hCcybLe : inp.ccybTenthBps ≤ maxCcybTenthBps := ccyb_le_max_of_ok inp hErr
  unfold BaselCapitalInput.receipt
  dsimp only
  refine ⟨?_, ?_, ?_⟩
  · intro _
    refine ⟨rfl, ?_, rfl, Nat.min_le_right _ _, rfl⟩
    have hMaxLe : Nat.max inp.gsibHlaBucket.toBps inp.dsibHlaBucket.toBps ≤
        inp.gsibHlaBucket.toBps + inp.dsibHlaBucket.toBps :=
      Nat.max_le.mpr ⟨Nat.le_add_right _ _, Nat.le_add_left _ _⟩
    exact Nat.div_le_div_right (Nat.mul_le_mul_right _ hMaxLe)
  · intro hFull
    have hNotLt : ¬ inp.assessmentDate.year < 2016 := by omega
    have hPhase : bufferPhasePctFor inp.assessmentDate = 100 := by
      unfold bufferPhasePctFor; simp [hNotLt, hFull]
    have hCap : ccybCapTenthBpsFor inp.assessmentDate = 2500 := by
      unfold ccybCapTenthBpsFor; simp [hNotLt, hFull]
    constructor
    · rw [hPhase]
      omega
    · rw [hCap]
      have hLe : inp.ccybTenthBps ≤ 2500 := hCcybLe
      exact Nat.min_eq_left hLe
  · intro hNoC
    have hLt : inp.assessmentDate.year < 2016 := by
      simp only [decide_eq_false_iff_not, Nat.not_le] at hNoC
      exact hNoC
    have hPhase : bufferPhasePctFor inp.assessmentDate = 0 := by
      unfold bufferPhasePctFor; simp [hLt]
    have hCap : ccybCapTenthBpsFor inp.assessmentDate = 0 := by
      unfold ccybCapTenthBpsFor; simp [hLt]
    simp [hPhase, hCap]

/-- Part 11 ss. 356-358 output floor phase-in (50%..72.5%) and binding max(actual, floored) rule. -/
theorem cap155l_output_floor_phase_in_and_binding
    (inp : BaselCapitalInput) (r : BaselCapitalResult) (h : evalBaselCapital inp = .ok r) :
    (inp.assessmentDate.year < 2025 →
      r.outputFloorBps = 0 ∧ r.outputFloorApplied = false ∧ r.flooredRwaCents = 0 ∧ r.effectiveRwaCents = inp.actualRwaCents) ∧
    (inp.assessmentDate.year = 2025 → r.outputFloorBps = 5000) ∧
    (inp.assessmentDate.year = 2026 → r.outputFloorBps = 5500) ∧
    (inp.assessmentDate.year = 2027 → r.outputFloorBps = 6000) ∧
    (inp.assessmentDate.year = 2028 → r.outputFloorBps = 6500) ∧
    (inp.assessmentDate.year = 2029 → r.outputFloorBps = 7000) ∧
    (2030 ≤ inp.assessmentDate.year → r.outputFloorBps = 7250) ∧
    (r.outputFloorApplied = false → r.flooredRwaCents = 0 ∧ r.effectiveRwaCents = inp.actualRwaCents) ∧
    (r.outputFloorApplied = true →
      r.flooredRwaCents = (inp.standardizedRwaCents * r.outputFloorBps) / bpsDenom ∧
      r.effectiveRwaCents = Nat.max inp.actualRwaCents r.flooredRwaCents ∧
      inp.actualRwaCents ≤ r.effectiveRwaCents ∧
      (r.outputFloorBinding = true ↔ inp.actualRwaCents < r.flooredRwaCents)) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold BaselCapitalInput.receipt outputFloorBpsFor
  dsimp only
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
  · intro hLt
    have hNot : ¬ 2025 ≤ inp.assessmentDate.year := by omega
    simp [hLt, hNot]
  · intro hY; simp [hY]
  · intro hY; simp [hY]
  · intro hY; simp [hY]
  · intro hY; simp [hY]
  · intro hY; simp [hY]
  · intro hFull
    have hNotLt : ¬ inp.assessmentDate.year < 2025 := by omega
    simp [hNotLt, hFull]
  · intro hNoApp
    simp [hNoApp]
  · intro hApp
    simp only [hApp, ↓reduceIte, Bool.true_and, decide_eq_true_eq]
    exact ⟨trivial, trivial, Nat.le_max_left _ _, trivial⟩

private theorem bandFor_spec (p1 : Bool) (bt n b : Nat) :
    (p1 = false → bandFor p1 bt n (bt * b) = "pillar1_breach" ∧ table1aaPctFor (bandFor p1 bt n (bt * b)) = 0) ∧
    (p1 = true → (bt = 0 ∨ bt * b < n) →
      bandFor p1 bt n (bt * b) = "above_buffer_level" ∧ table1aaPctFor (bandFor p1 bt n (bt * b)) = 100) ∧
    (p1 = true → bt ≠ 0 → n ≤ bt * b → 3 * (bt * b) < 4 * n →
      bandFor p1 bt n (bt * b) = "quartile_4" ∧ table1aaPctFor (bandFor p1 bt n (bt * b)) = 60) ∧
    (p1 = true → bt ≠ 0 → 4 * n ≤ 3 * (bt * b) → 2 * (bt * b) < 4 * n →
      bandFor p1 bt n (bt * b) = "quartile_3" ∧ table1aaPctFor (bandFor p1 bt n (bt * b)) = 40) ∧
    (p1 = true → bt ≠ 0 → 4 * n ≤ 2 * (bt * b) → bt * b < 4 * n →
      bandFor p1 bt n (bt * b) = "quartile_2" ∧ table1aaPctFor (bandFor p1 bt n (bt * b)) = 20) ∧
    (p1 = true → bt ≠ 0 → 4 * n ≤ bt * b →
      bandFor p1 bt n (bt * b) = "quartile_1" ∧ table1aaPctFor (bandFor p1 bt n (bt * b)) = 0) := by
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_⟩
  · intro h; simp [bandFor, h, table1aaPctFor]
  · intro h hA
    rcases hA with rfl | hGt <;> simp [bandFor, table1aaPctFor, *]
  · intro h hNz hLe hQ4
    have hNotLt : ¬ bt * b < n := Nat.not_lt.mpr hLe
    simp [bandFor, h, hNz, hNotLt, hQ4, table1aaPctFor]
  · intro h hNz hLe3 hQ3
    have hNotLt : ¬ bt * b < n := by omega
    have hNotQ4 : ¬ 3 * (bt * b) < 4 * n := Nat.not_lt.mpr hLe3
    simp [bandFor, h, hNz, hNotLt, hNotQ4, hQ3, table1aaPctFor]
  · intro h hNz hLe2 hQ2
    have hNotLt : ¬ bt * b < n := by omega
    have hNotQ4 : ¬ 3 * (bt * b) < 4 * n := by omega
    have hNotQ3 : ¬ 2 * (bt * b) < 4 * n := Nat.not_lt.mpr hLe2
    simp [bandFor, h, hNz, hNotLt, hNotQ4, hNotQ3, hQ2, table1aaPctFor]
  · intro h hNz hLe1
    have hNotLt : ¬ bt * b < n := by omega
    have hNotQ4 : ¬ 3 * (bt * b) < 4 * n := by omega
    have hNotQ3 : ¬ 2 * (bt * b) < 4 * n := by omega
    have hNotQ2 : ¬ bt * b < 4 * n := Nat.not_lt.mpr hLe1
    simp [bandFor, h, hNz, hNotLt, hNotQ4, hNotQ3, hNotQ2, table1aaPctFor]

/-- Cap. 155L s. 3G / s. 3J Table 1AA distribution bands derived by exact cross-multiplication
    between `netCet1NumFor` and `bufferLevelTenthBps * effectiveRwaCents`. -/
theorem cap155l_table_1aa_distribution_bands
    (inp : BaselCapitalInput) (r : BaselCapitalResult) (h : evalBaselCapital inp = .ok r) :
    let n := netCet1NumFor inp.cet1CapitalCents inp.at1CapitalCents inp.tier2CapitalCents r.effectiveRwaCents
    let b := r.bufferLevelTenthBps * r.effectiveRwaCents
    (r.pillar1Compliant = false → r.distributionBand = "pillar1_breach" ∧ r.maxDistributionPct = 0) ∧
    (r.pillar1Compliant = true → (r.bufferLevelTenthBps = 0 ∨ b < n) →
      r.distributionBand = "above_buffer_level" ∧ r.maxDistributionPct = 100 ∧ r.distributionRestricted = false) ∧
    (r.pillar1Compliant = true → r.bufferLevelTenthBps ≠ 0 → n ≤ b → 3 * b < 4 * n →
      r.distributionBand = "quartile_4" ∧ r.maxDistributionPct = 60) ∧
    (r.pillar1Compliant = true → r.bufferLevelTenthBps ≠ 0 → 4 * n ≤ 3 * b → 2 * b < 4 * n →
      r.distributionBand = "quartile_3" ∧ r.maxDistributionPct = 40) ∧
    (r.pillar1Compliant = true → r.bufferLevelTenthBps ≠ 0 → 4 * n ≤ 2 * b → b < 4 * n →
      r.distributionBand = "quartile_2" ∧ r.maxDistributionPct = 20) ∧
    (r.pillar1Compliant = true → r.bufferLevelTenthBps ≠ 0 → 4 * n ≤ b →
      r.distributionBand = "quartile_1" ∧ r.maxDistributionPct = 0) ∧
    (r.distributionRestricted = true ↔ r.maxDistributionPct < 100) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold BaselCapitalInput.receipt
  dsimp only
  refine ⟨(bandFor_spec _ _ _ _).1, ?_, (bandFor_spec _ _ _ _).2.2.1,
    (bandFor_spec _ _ _ _).2.2.2.1, (bandFor_spec _ _ _ _).2.2.2.2.1,
    (bandFor_spec _ _ _ _).2.2.2.2.2, by simp [decide_eq_true_eq]⟩
  intro hP1 hAbv
  have ⟨hb, hp⟩ := (bandFor_spec _ _ _ _).2.1 hP1 hAbv
  exact ⟨hb, hp, by rw [hp]; decide⟩

private theorem bandFor_valid (p1 : Bool) (bt n th : Nat) :
    bandFor p1 bt n th = "pillar1_breach" ∨ bandFor p1 bt n th = "quartile_1" ∨
      bandFor p1 bt n th = "quartile_2" ∨ bandFor p1 bt n th = "quartile_3" ∨
      bandFor p1 bt n th = "quartile_4" ∨ bandFor p1 bt n th = "above_buffer_level" := by
  unfold bandFor
  cases p1
  · exact Or.inl rfl
  · simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte]
    by_cases h2 : (bt == 0 || decide (th < n)) = true
    · rw [h2]; exact Or.inr (Or.inr (Or.inr (Or.inr (Or.inr rfl))))
    · have h2f : (bt == 0 || decide (th < n)) = false := Bool.eq_false_iff.mpr h2
      rw [h2f]; simp only [Bool.false_eq_true, ↓reduceIte]
      by_cases h3 : 3 * th < 4 * n
      · simp [h3]
      · simp only [h3, ↓reduceIte]
        by_cases h4 : 2 * th < 4 * n
        · simp [h4]
        · simp only [h4, ↓reduceIte]
          by_cases h5 : th < 4 * n <;> simp [h5]

private theorem bandFor_mono_pct (p1 p2 : Bool) (bt n1 n2 th : Nat)
    (hp : p1 = true → p2 = true) (hn : n1 ≤ n2) :
    table1aaPctFor (bandFor p1 bt n1 th) ≤ table1aaPctFor (bandFor p2 bt n2 th) := by
  cases p1
  · simp [bandFor, table1aaPctFor]
  · have hp2 := hp rfl
    subst hp2
    unfold bandFor
    simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte]
    by_cases hA1 : bt = 0 ∨ th < n1
    · have hA1' : (bt == 0 || decide (th < n1)) = true := by
        rcases hA1 with rfl | hLt <;> simp [*]
      have hA2' : (bt == 0 || decide (th < n2)) = true := by
        rcases hA1 with rfl | hLt
        · simp
        · simp [Nat.lt_of_lt_of_le hLt hn]
      simp [hA1', hA2', table1aaPctFor]
    · have hA1' : (bt == 0 || decide (th < n1)) = false := by
        simp only [Bool.or_eq_false_iff, beq_eq_false_iff_ne, decide_eq_false_iff_not]
        exact ⟨fun h => hA1 (Or.inl h), fun h => hA1 (Or.inr h)⟩
      rw [hA1']
      simp only [Bool.false_eq_true, ↓reduceIte]
      by_cases hA2' : (bt == 0 || decide (th < n2)) = true
      · rw [hA2']; simp only [↓reduceIte, table1aaPctFor]
        by_cases q4 : 3 * th < 4 * n1
        · simp [q4]
        · by_cases q3 : 2 * th < 4 * n1
          · simp [q4, q3]
          · by_cases q2 : th < 4 * n1 <;> simp [q4, q3, q2]
      · have hA2f : (bt == 0 || decide (th < n2)) = false := Bool.eq_false_iff.mpr hA2'
        rw [hA2f]; simp only [Bool.false_eq_true, ↓reduceIte]
        by_cases q4 : 3 * th < 4 * n1
        · have q4' : 3 * th < 4 * n2 := by omega
          simp [q4, q4', table1aaPctFor]
        · by_cases q3 : 2 * th < 4 * n1
          · have q3' : 2 * th < 4 * n2 := by omega
            by_cases q4' : 3 * th < 4 * n2 <;> simp [q4, q3, q3', q4', table1aaPctFor]
          · by_cases q2 : th < 4 * n1
            · have q2' : th < 4 * n2 := by omega
              by_cases q4' : 3 * th < 4 * n2
              · simp [q4, q3, q2, q4', table1aaPctFor]
              · by_cases q3' : 2 * th < 4 * n2 <;> simp [q4, q3, q2, q2', q3', q4', table1aaPctFor]
            · by_cases q4' : 3 * th < 4 * n2
              · simp [q4, q3, q2, q4', table1aaPctFor]
              · by_cases q3' : 2 * th < 4 * n2
                · simp [q4, q3, q2, q3', q4', table1aaPctFor]
                · by_cases q2' : th < 4 * n2 <;> simp [q4, q3, q2, q2', q3', q4', table1aaPctFor]

/-- Maximum Distributable Amount (MDA) never exceeds `distributableProfitCents` and is monotone in it. -/
theorem cap155l_mda_bounded_and_monotone
    (inp₁ inp₂ : BaselCapitalInput) (r₁ r₂ : BaselCapitalResult)
    (h₁ : evalBaselCapital inp₁ = .ok r₁)
    (h₂ : evalBaselCapital inp₂ = .ok r₂)
    (hSameDate : inp₁.assessmentDate = inp₂.assessmentDate)
    (hSameCet1 : inp₁.cet1CapitalCents = inp₂.cet1CapitalCents)
    (hSameAt1 : inp₁.at1CapitalCents = inp₂.at1CapitalCents)
    (hSameT2 : inp₁.tier2CapitalCents = inp₂.tier2CapitalCents)
    (hSameAct : inp₁.actualRwaCents = inp₂.actualRwaCents)
    (hSameIm : inp₁.useInternalModels = inp₂.useInternalModels)
    (hSameStd : inp₁.standardizedRwaCents = inp₂.standardizedRwaCents)
    (hSameCcyb : inp₁.ccybTenthBps = inp₂.ccybTenthBps)
    (hSameGsib : inp₁.gsibHlaBucket = inp₂.gsibHlaBucket)
    (hSameDsib : inp₁.dsibHlaBucket = inp₂.dsibHlaBucket)
    (hProf : inp₁.distributableProfitCents ≤ inp₂.distributableProfitCents) :
    r₁.maxDistributableAmountCents = (inp₁.distributableProfitCents * r₁.maxDistributionPct) / 100 ∧
      r₁.maxDistributionPct ≤ 100 ∧
      r₁.maxDistributableAmountCents ≤ inp₁.distributableProfitCents ∧
      r₁.maxDistributionPct = r₂.maxDistributionPct ∧
      r₁.maxDistributableAmountCents ≤ r₂.maxDistributableAmountCents := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp₁ r₁).mp h₁
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp₂ r₂).mp h₂
  unfold BaselCapitalInput.receipt
  dsimp only
  have hLe100 : ∀ p1 bt n th, table1aaPctFor (bandFor p1 bt n th) ≤ 100 :=
    fun p1 bt n th => band_rank _ (bandFor_valid p1 bt n th)
  have hMdaBound : ∀ (p k : Nat), k ≤ 100 → (p * k) / 100 ≤ p := by
    intro p k hk
    have hmul : p * k ≤ p * 100 := Nat.mul_le_mul_left p hk
    have hdiv : (p * k) / 100 ≤ (p * 100) / 100 := Nat.div_le_div_right hmul
    rw [Nat.mul_div_cancel p (by decide : 0 < 100)] at hdiv
    exact hdiv
  rw [← hSameDate, ← hSameCet1, ← hSameAt1, ← hSameT2, ← hSameAct,
      ← hSameIm, ← hSameStd, ← hSameCcyb, ← hSameGsib, ← hSameDsib]
  refine ⟨rfl, hLe100 _ _ _ _, hMdaBound _ _ (hLe100 _ _ _ _), rfl, ?_⟩
  exact Nat.div_le_div_right (Nat.mul_le_mul_right _ hProf)

/-- Raising CET1 capital (holding everything else fixed) preserves Pillar 1 and overall compliance
    and weakly increases the Table 1AA maximum distribution percentage. -/
theorem cap155l_higher_cet1_preserves_compliance_and_band
    (inp₁ inp₂ : BaselCapitalInput) (r₁ r₂ : BaselCapitalResult)
    (h₁ : evalBaselCapital inp₁ = .ok r₁)
    (h₂ : evalBaselCapital inp₂ = .ok r₂)
    (hSameDate : inp₁.assessmentDate = inp₂.assessmentDate)
    (hCet1 : inp₁.cet1CapitalCents ≤ inp₂.cet1CapitalCents)
    (hSameAt1 : inp₁.at1CapitalCents = inp₂.at1CapitalCents)
    (hSameT2 : inp₁.tier2CapitalCents = inp₂.tier2CapitalCents)
    (hSameAct : inp₁.actualRwaCents = inp₂.actualRwaCents)
    (hSameIm : inp₁.useInternalModels = inp₂.useInternalModels)
    (hSameStd : inp₁.standardizedRwaCents = inp₂.standardizedRwaCents)
    (hSameCcyb : inp₁.ccybTenthBps = inp₂.ccybTenthBps)
    (hSameGsib : inp₁.gsibHlaBucket = inp₂.gsibHlaBucket)
    (hSameDsib : inp₁.dsibHlaBucket = inp₂.dsibHlaBucket) :
    (r₁.pillar1Compliant = true → r₂.pillar1Compliant = true) ∧
      (r₁.overallCompliant = true → r₂.overallCompliant = true) ∧
      r₁.maxDistributionPct ≤ r₂.maxDistributionPct := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp₁ r₁).mp h₁
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp₂ r₂).mp h₂
  unfold BaselCapitalInput.receipt
  dsimp only
  rw [← hSameDate, ← hSameAt1, ← hSameT2, ← hSameAct, ← hSameIm, ← hSameStd, ← hSameCcyb, ← hSameGsib, ← hSameDsib]
  have hP1Mono : ∀ (mc mt1 mtot rwa a t2 : Nat),
      let ok1 := decide (mc * rwa ≤ inp₁.cet1CapitalCents * bpsDenom) &&
                 decide (mt1 * rwa ≤ (inp₁.cet1CapitalCents + a) * bpsDenom) &&
                 decide (mtot * rwa ≤ (inp₁.cet1CapitalCents + a + t2) * bpsDenom)
      let ok2 := decide (mc * rwa ≤ inp₂.cet1CapitalCents * bpsDenom) &&
                 decide (mt1 * rwa ≤ (inp₂.cet1CapitalCents + a) * bpsDenom) &&
                 decide (mtot * rwa ≤ (inp₂.cet1CapitalCents + a + t2) * bpsDenom)
      ok1 = true → ok2 = true := by
    intro mc mt1 mtot rwa a t2 ok1 ok2 hOk1
    simp only [ok1, ok2, Bool.and_eq_true, decide_eq_true_eq] at hOk1 ⊢
    have hm1 : inp₁.cet1CapitalCents * bpsDenom ≤ inp₂.cet1CapitalCents * bpsDenom :=
      Nat.mul_le_mul_right bpsDenom hCet1
    have hm2 : (inp₁.cet1CapitalCents + a) * bpsDenom ≤ (inp₂.cet1CapitalCents + a) * bpsDenom :=
      Nat.mul_le_mul_right bpsDenom (by omega)
    have hm3 : (inp₁.cet1CapitalCents + a + t2) * bpsDenom ≤ (inp₂.cet1CapitalCents + a + t2) * bpsDenom :=
      Nat.mul_le_mul_right bpsDenom (by omega)
    exact ⟨⟨Nat.le_trans hOk1.1.1 hm1, Nat.le_trans hOk1.1.2 hm2⟩, Nat.le_trans hOk1.2 hm3⟩
  have hNetMono : ∀ (rwa a t2 : Nat),
      netCet1NumFor inp₁.cet1CapitalCents a t2 rwa ≤ netCet1NumFor inp₂.cet1CapitalCents a t2 rwa := by
    intro rwa a t2
    unfold netCet1NumFor
    have e1 := Nat.sub_le_sub_right (Nat.mul_le_mul_right tenthBpsScale hCet1) (minCet1ConstBps * 10 * rwa)
    have e2 := Nat.sub_le_sub_right (Nat.mul_le_mul_right tenthBpsScale (Nat.add_le_add_right hCet1 a)) (minTier1ConstBps * 10 * rwa)
    have e3 := Nat.sub_le_sub_right (Nat.mul_le_mul_right tenthBpsScale (Nat.add_le_add_right (Nat.add_le_add_right hCet1 a) t2)) (minTotalConstBps * 10 * rwa)
    exact Nat.le_min.mpr ⟨Nat.le_trans (Nat.min_le_left _ _) e1,
      Nat.le_min.mpr ⟨Nat.le_trans (Nat.le_trans (Nat.min_le_right _ _) (Nat.min_le_left _ _)) e2,
        Nat.le_trans (Nat.le_trans (Nat.min_le_right _ _) (Nat.min_le_right _ _)) e3⟩⟩
  refine ⟨?_, ?_, ?_⟩
  · exact hP1Mono _ _ _ _ _ _
  · intro hOv
    rw [Bool.and_eq_true] at hOv ⊢
    have hP2 := hP1Mono _ _ _ _ _ _ hOv.1
    refine ⟨hP2, ?_⟩
    have hBuf := (Bool.and_eq_true _ _).mp hOv.2
    rw [Bool.and_eq_true]
    refine ⟨hP2, ?_⟩
    rcases Bool.or_eq_true_iff.mp hBuf.2 with hZ | hGt
    · exact Bool.or_eq_true_iff.mpr (Or.inl hZ)
    · refine Bool.or_eq_true_iff.mpr (Or.inr ?_)
      simp only [decide_eq_true_eq] at hGt ⊢
      exact Nat.lt_of_lt_of_le hGt (hNetMono _ _ _)
  · exact bandFor_mono_pct _ _ _ _ _ _ (hP1Mono _ _ _ _ _ _) (hNetMono _ _ _)

/-! ## CLI -/

def cap155lLeanTheorems : List String := [
  "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_regime_cutoff_routing",
  "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_pillar1_minimums_exact",
  "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_ccob_phase_in_schedule",
  "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_hla_takes_max_not_sum",
  "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_output_floor_phase_in_and_binding",
  "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_table_1aa_distribution_bands",
  "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_mda_bounded_and_monotone",
  "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_higher_cet1_preserves_compliance_and_band"
]

private def parseNatStrict (label s : String) : Except String Nat :=
  if s.isEmpty || !(s.all Char.isDigit) then
    .error s!"Invalid non-negative integer for {label}: {s}"
  else if s.length > 1 && s.startsWith "0" then
    .error s!"Leading zeros not permitted for {label}: {s}"
  else
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseBoolStrict (label s : String) : Except String Bool :=
  if s == "true" then .ok true
  else if s == "false" then .ok false
  else .error s!"Invalid boolean for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => if d.toISO == s then .ok d else .error s!"{label} must use YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseHlaBucket (label s : String) : Except String HlaBucket :=
  if s == "none" then .ok .none
  else if s == "bucket_1" then .ok .bucket1
  else if s == "bucket_2" then .ok .bucket2
  else if s == "bucket_3" then .ok .bucket3
  else if s == "bucket_4" then .ok .bucket4
  else if s == "bucket_5" then .ok .bucket5
  else .error s!"Unsupported {label}: {s}"

/--
  `hk-rules cap155l-basel-capital <assessment_date> <cet1_capital_cents> <at1_capital_cents>
  <tier2_capital_cents> <actual_rwa_cents> <use_internal_models> <standardized_rwa_cents>
  <ccyb_bps> <gsib_hla_bucket> <dsib_hla_bucket> <distributable_profit_cents> [ccyb_tenth_bps]`.
-/
private def resolveCcybTenthBps (ccybBpsStr : String) (ccybTenthOpt : Option String) : Except String Nat := do
  let ccybBps ← parseNatStrict "ccyb_bps" ccybBpsStr
  if maxCcybBps < ccybBps then
    throw s!"Field 'ccyb_bps' out of range (0..{maxCcybBps})."
  match ccybTenthOpt with
  | none => return ccybBps * 10
  | some tenthStr =>
    let tenth ← parseNatStrict "ccyb_tenth_bps" tenthStr
    if maxCcybTenthBps < tenth then
      throw s!"Field 'ccyb_tenth_bps' out of range (0..{maxCcybTenthBps})."
    if ccybBps != 0 && tenth != ccybBps * 10 then
      throw "When ccyb_tenth_bps is provided with non-zero ccyb_bps, ccyb_tenth_bps must equal ccyb_bps * 10."
    return tenth

private def renderReceipt (r : BaselCapitalResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr "hkma.cap155l.basel_capital_buffers"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("assessment_date", jStr r.assessmentDate.toISO),
    ("regime", jStr r.regime),
    ("s3b_in_force", jBool r.s3bInForce),
    ("ccob_in_force", jBool r.ccobInForce),
    ("output_floor_in_force", jBool r.outputFloorInForce),
    ("output_floor_applied", jBool r.outputFloorApplied),
    ("output_floor_bps", jNat r.outputFloorBps),
    ("floored_rwa_cents", jNat r.flooredRwaCents),
    ("effective_rwa_cents", jNat r.effectiveRwaCents),
    ("output_floor_binding", jBool r.outputFloorBinding),
    ("tier1_capital_cents", jNat r.tier1CapitalCents),
    ("total_capital_cents", jNat r.totalCapitalCents),
    ("min_cet1_bps", jNat r.minCet1Bps),
    ("min_tier1_bps", jNat r.minTier1Bps),
    ("min_total_bps", jNat r.minTotalBps),
    ("cet1_ratio_bps", jNat r.cet1RatioBps),
    ("tier1_ratio_bps", jNat r.tier1RatioBps),
    ("total_ratio_bps", jNat r.totalRatioBps),
    ("cet1_min_compliant", jBool r.cet1MinCompliant),
    ("tier1_min_compliant", jBool r.tier1MinCompliant),
    ("total_min_compliant", jBool r.totalMinCompliant),
    ("pillar1_compliant", jBool r.pillar1Compliant),
    ("ccob_tenth_bps", jNat r.ccobTenthBps),
    ("buffer_phase_in_pct", jNat r.bufferPhaseInPct),
    ("ccyb_cap_tenth_bps", jNat r.ccybCapTenthBps),
    ("effective_ccyb_tenth_bps", jNat r.effectiveCcybTenthBps),
    ("effective_ccyb_bps", jNat r.effectiveCcybBps),
    ("ccyb_capped", jBool r.ccybCapped),
    ("gsib_hla_bps", jNat r.gsibHlaBps),
    ("dsib_hla_bps", jNat r.dsibHlaBps),
    ("effective_hla_tenth_bps", jNat r.effectiveHlaTenthBps),
    ("effective_hla_bps", jNat r.effectiveHlaBps),
    ("hla_source", jStr r.hlaSource),
    ("buffer_level_tenth_bps", jNat r.bufferLevelTenthBps),
    ("buffer_level_bps", jNat r.bufferLevelBps),
    ("total_cet1_target_tenth_bps", jNat r.totalCet1TargetTenthBps),
    ("net_cet1_ratio_tenth_bps", jNat r.netCet1RatioTenthBps),
    ("net_cet1_ratio_bps", jNat r.netCet1RatioBps),
    ("distribution_band", jStr r.distributionBand),
    ("max_distribution_pct", jNat r.maxDistributionPct),
    ("distribution_restricted", jBool r.distributionRestricted),
    ("max_distributable_amount_cents", jNat r.maxDistributableAmountCents),
    ("buffer_compliant", jBool r.bufferCompliant),
    ("overall_compliant", jBool r.overallCompliant),
    ("lean_theorems", jArr (cap155lLeanTheorems.map jStr))
  ]

def evalBaselCapitalCli (args : List String) : Except String String := do
  match args with
  | [dateStr, cet1Str, at1Str, t2Str, actRwaStr, imStr, stdRwaStr, ccybStr, gsibStr, dsibStr, profStr] =>
    let ccybTenth ← resolveCcybTenthBps ccybStr none
    let inp : BaselCapitalInput := {
      assessmentDate := ← parseIsoStrict "assessment_date" dateStr
      cet1CapitalCents := ← parseNatStrict "cet1_capital_cents" cet1Str
      at1CapitalCents := ← parseNatStrict "at1_capital_cents" at1Str
      tier2CapitalCents := ← parseNatStrict "tier2_capital_cents" t2Str
      actualRwaCents := ← parseNatStrict "actual_rwa_cents" actRwaStr
      useInternalModels := ← parseBoolStrict "use_internal_models" imStr
      standardizedRwaCents := ← parseNatStrict "standardized_rwa_cents" stdRwaStr
      ccybTenthBps := ccybTenth
      gsibHlaBucket := ← parseHlaBucket "gsib_hla_bucket" gsibStr
      dsibHlaBucket := ← parseHlaBucket "dsib_hla_bucket" dsibStr
      distributableProfitCents := ← parseNatStrict "distributable_profit_cents" profStr
    }
    let r ← evalBaselCapital inp
    return renderReceipt r
  | [dateStr, cet1Str, at1Str, t2Str, actRwaStr, imStr, stdRwaStr, ccybStr, gsibStr, dsibStr, profStr, tenthStr] =>
    let ccybTenth ← resolveCcybTenthBps ccybStr (some tenthStr)
    let inp : BaselCapitalInput := {
      assessmentDate := ← parseIsoStrict "assessment_date" dateStr
      cet1CapitalCents := ← parseNatStrict "cet1_capital_cents" cet1Str
      at1CapitalCents := ← parseNatStrict "at1_capital_cents" at1Str
      tier2CapitalCents := ← parseNatStrict "tier2_capital_cents" t2Str
      actualRwaCents := ← parseNatStrict "actual_rwa_cents" actRwaStr
      useInternalModels := ← parseBoolStrict "use_internal_models" imStr
      standardizedRwaCents := ← parseNatStrict "standardized_rwa_cents" stdRwaStr
      ccybTenthBps := ccybTenth
      gsibHlaBucket := ← parseHlaBucket "gsib_hla_bucket" gsibStr
      dsibHlaBucket := ← parseHlaBucket "dsib_hla_bucket" dsibStr
      distributableProfitCents := ← parseNatStrict "distributable_profit_cents" profStr
    }
    let r ← evalBaselCapital inp
    return renderReceipt r
  | _ => .error "expected 11 or 12 arguments"

private def runBaselCapitalCli (args : List String) : IO UInt32 := do
  if args.length != 11 && args.length != 12 then
    IO.eprintln "Usage: hk-rules cap155l-basel-capital <assessment_date> <cet1_capital_cents> <at1_capital_cents> <tier2_capital_cents> <actual_rwa_cents> <use_internal_models> <standardized_rwa_cents> <ccyb_bps> <gsib_hla_bucket> <dsib_hla_bucket> <distributable_profit_cents> [ccyb_tenth_bps]"
    return 1
  match evalBaselCapitalCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap155l-basel-capital", runBaselCapitalCli)
]

end HKRules.Rules.Banking.BaselCapitalBuffers
