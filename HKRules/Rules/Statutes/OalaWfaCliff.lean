/-
  HKRules.Rules.Statutes.OalaWfaCliff
  Clean-room formalization of `hk_oala_wfa_eval` and `hk_benefit_cliff_eval` in
  `hk_rules_mcp/rules/welfare_oala_wfa_cliff_2026.py` (issue #170):

  - SWD Old Age Living Allowance (OALA):
    2025/26 (from 2025-02-01) HK$4,250/mo, single HK$10,770/HK$406,000, couple HK$16,440/HK$616,000;
    2026/27 (from 2026-02-01) HK$4,345/mo, single HK$10,900/HK$415,000, couple HK$16,680/HK$630,000.
    Individual or married couple means only (co-residing adult children excluded).
    Eligible annuity lump-sum premium disregarded from assets; regular payouts counted as income;
    surrender value counted as assets. Under-65 spouse mandatory and TVC accrued MPF disregarded
    from assets and monthly mandatory MPF disregarded from income.
  - WFSFAA Working Family Allowance (WFA):
    2025/26 (2025-04-01..2026-03-31) and 2026/27 (2026-04-01..2027-03-31) schedules with
    4p == 5p and 6p..10+ income plateaus and strictly climbing PRH-aligned asset limits.
    Working hour tiers in integer hour tenths: standard 1440 / 1680 / 1920 vs single-parent
    360 / 540 / 720. Full / 3/4 / Half household and child rates, CSSA exclusivity, and 6-month total.
  - Multi-Scheme Benefit-Cliff Compositor:
    Exact discrete benefit-loss basis points, cliff detection soundness, and optional 2026/27
    PRH ordinary-family and Cap. 91 OLAS gate breach flags.

  Pure Lean 4.36.0 using exact integer arithmetic only.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Kernel.Money

namespace HKRules.Rules.Statutes.OalaWfaCliff

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Kernel.Money

/-! ## Constants & Cutoffs -/

def oalaMinAge : Nat := 65
def oalaCutoff2026 : YMD := { year := 2026, month := 2, day := 1 }
def wfaCutoff2026 : YMD := { year := 2026, month := 4, day := 1 }
def prhMinDate : YMD := { year := 2026, month := 4, day := 1 }
def ladMinDate : YMD := { year := 2026, month := 3, day := 27 }
def ladUpgradeDate : YMD := { year := 2026, month := 12, day := 4 }
def elderLegalAidAge : Nat := 60
def bpsDenominator : Nat := 10000
def claimPeriodMonths : Nat := 6

def maxAge : Nat := 130
def maxHouseholdSize : Nat := 20
def maxHoursTenths : Nat := 20000
def maxIncomeCents : Nat := 1000000000000
def maxAssetCents : Nat := 10000000000000

/-! ## Exported Theorem Lists -/

def oalaLeanTheorems : List String := [
  "HKRules.Rules.Statutes.OalaWfaCliff.oala_regime_cutoff_routing",
  "HKRules.Rules.Statutes.OalaWfaCliff.oala_income_asset_limit_order",
  "HKRules.Rules.Statutes.OalaWfaCliff.oala_co_residing_children_irrelevant",
  "HKRules.Rules.Statutes.OalaWfaCliff.oala_annuity_premium_disregarded_and_surrender_counted",
  "HKRules.Rules.Statutes.OalaWfaCliff.oala_spouse_under65_mpf_disregards_only_help"
]

def wfaLeanTheorems : List String := [
  "HKRules.Rules.Statutes.OalaWfaCliff.wfa_regime_cutoff_routing",
  "HKRules.Rules.Statutes.OalaWfaCliff.wfa_income_plateau_4p_eq_5p_and_6p_plus",
  "HKRules.Rules.Statutes.OalaWfaCliff.wfa_asset_limits_strictly_climb_1_to_10",
  "HKRules.Rules.Statutes.OalaWfaCliff.wfa_2026_asset_limits_match_prh_ordinary",
  "HKRules.Rules.Statutes.OalaWfaCliff.wfa_single_parent_hour_dominance",
  "HKRules.Rules.Statutes.OalaWfaCliff.wfa_cssa_blocks_allowance",
  "HKRules.Rules.Statutes.OalaWfaCliff.wfa_allowance_monotone_in_hours_and_antitone_in_income",
  "HKRules.Rules.Statutes.OalaWfaCliff.wfa_total_equals_household_plus_children",
  "HKRules.Rules.Statutes.OalaWfaCliff.wfa_six_month_total_is_six_times_monthly"
]

def cliffLeanTheorems : List String :=
  oalaLeanTheorems ++ wfaLeanTheorems ++ [
    "HKRules.Rules.Statutes.OalaWfaCliff.cliff_detected_iff_loss_gt_delta",
    "HKRules.Rules.Statutes.OalaWfaCliff.cliff_detected_iff_net_cash_negative",
    "HKRules.Rules.Statutes.OalaWfaCliff.cliff_detected_implies_loss_bps_ge_10000",
    "HKRules.Rules.Statutes.OalaWfaCliff.cliff_zero_delta_never_triggers",
    "HKRules.Rules.Statutes.OalaWfaCliff.cliff_gate_breach_soundness"
  ]

/-! ## Regimes & Enumerations -/

inductive SchemeRegime where
  | y2025_26
  | y2026_27
  deriving Repr, DecidableEq

def SchemeRegime.toSlug : SchemeRegime → String
  | .y2025_26 => "2025_26"
  | .y2026_27 => "2026_27"

inductive MaritalStatus where
  | single
  | married
  deriving Repr, DecidableEq

inductive HourTier where
  | none
  | basic
  | medium
  | higher
  deriving Repr, DecidableEq

def HourTier.rank : HourTier → Nat
  | .none => 0
  | .basic => 1
  | .medium => 2
  | .higher => 3

def HourTier.toSlug : HourTier → String
  | .none => "none"
  | .basic => "basic"
  | .medium => "medium"
  | .higher => "higher"

inductive IncomeBand where
  | none
  | half
  | threeQuarter
  | full
  deriving Repr, DecidableEq

def IncomeBand.rank : IncomeBand → Nat
  | .none => 0
  | .half => 1
  | .threeQuarter => 2
  | .full => 3

def IncomeBand.toSlug : IncomeBand → String
  | .none => "none"
  | .half => "half"
  | .threeQuarter => "three_quarter"
  | .full => "full"

/-! ## SWD Old Age Living Allowance (OALA) -/

def oalaRegimeFor (d : YMD) : SchemeRegime :=
  if oalaCutoff2026.toKey ≤ d.toKey then .y2026_27 else .y2025_26

def oalaMonthlyAllowanceCents : SchemeRegime → Cents
  | .y2025_26 => 425000
  | .y2026_27 => 434500

def oalaIncomeLimitCents (r : SchemeRegime) (m : MaritalStatus) : Cents :=
  match r, m with
  | .y2025_26, .single => 1077000
  | .y2025_26, .married => 1644000
  | .y2026_27, .single => 1090000
  | .y2026_27, .married => 1668000

def oalaAssetLimitCents (r : SchemeRegime) (m : MaritalStatus) : Cents :=
  match r, m with
  | .y2025_26, .single => 40600000
  | .y2025_26, .married => 61600000
  | .y2026_27, .single => 41500000
  | .y2026_27, .married => 63000000

structure OalaInput where
  assessmentDate : YMD
  applicantAge : Nat
  maritalStatus : MaritalStatus
  baseMonthlyIncomeCents : Cents
  grossAssetsCents : Cents
  spouseAge : Option Nat
  spouseAlsoEligible : Bool
  annuityLumpSumPremiumCents : Cents
  annuityMonthlyPayoutCents : Cents
  annuitySurrenderValueCents : Cents
  spouseUnder65MpfTvcAccruedCents : Cents
  spouseUnder65MandatoryMpfMonthlyCents : Cents
  coResidingChildrenIncomeCents : Cents
  coResidingChildrenAssetsCents : Cents
  deriving Repr

structure OalaResult where
  regime : SchemeRegime
  incomeLimitCents : Cents
  assetLimitCents : Cents
  spouseUnder65DisregardApplied : Bool
  disregardedMpfTvcAssetCents : Cents
  disregardedMpfIncomeCents : Cents
  countableMonthlyIncomeCents : Cents
  countableAssetsCents : Cents
  agePass : Bool
  incomePass : Bool
  assetPass : Bool
  eligible : Bool
  monthlyAllowanceCents : Cents
  coupleTotalMonthlyAllowanceCents : Cents
  deriving Repr

def evalOala (inp : OalaInput) : OalaResult :=
  let r := oalaRegimeFor inp.assessmentDate
  let isMarried := inp.maritalStatus == .married
  let allowance := oalaMonthlyAllowanceCents r
  let incLimit := oalaIncomeLimitCents r inp.maritalStatus
  let assLimit := oalaAssetLimitCents r inp.maritalStatus
  let spouseUnder65 :=
    match inp.spouseAge with
    | some sa => isMarried && (sa < oalaMinAge)
    | none => false
  let disMpfAsset := if spouseUnder65 then inp.spouseUnder65MpfTvcAccruedCents else 0
  let disMpfIncome := if spouseUnder65 then inp.spouseUnder65MandatoryMpfMonthlyCents else 0
  let remBaseAssets := (inp.grossAssetsCents - inp.annuityLumpSumPremiumCents) - disMpfAsset
  let countableAssets := remBaseAssets + inp.annuitySurrenderValueCents
  let countableIncome := (inp.baseMonthlyIncomeCents - disMpfIncome) + inp.annuityMonthlyPayoutCents
  let agePass := inp.applicantAge ≥ oalaMinAge
  let incomePass := countableIncome ≤ incLimit
  let assetPass := countableAssets ≤ assLimit
  let eligible := agePass && incomePass && assetPass
  let monthly := if eligible then allowance else 0
  let spouseReceives :=
    match inp.spouseAge with
    | some sa => eligible && isMarried && (sa ≥ oalaMinAge) && inp.spouseAlsoEligible
    | none => false
  let coupleTotal := if eligible then (if spouseReceives then allowance * 2 else allowance) else 0
  {
    regime := r
    incomeLimitCents := incLimit
    assetLimitCents := assLimit
    spouseUnder65DisregardApplied := spouseUnder65
    disregardedMpfTvcAssetCents := disMpfAsset
    disregardedMpfIncomeCents := disMpfIncome
    countableMonthlyIncomeCents := countableIncome
    countableAssetsCents := countableAssets
    agePass := agePass
    incomePass := incomePass
    assetPass := assetPass
    eligible := eligible
    monthlyAllowanceCents := monthly
    coupleTotalMonthlyAllowanceCents := coupleTotal
  }

theorem oala_regime_cutoff_routing (d : YMD) :
    (d.toKey < oalaCutoff2026.toKey → oalaRegimeFor d = .y2025_26) ∧
    (oalaCutoff2026.toKey ≤ d.toKey → oalaRegimeFor d = .y2026_27) := by
  unfold oalaRegimeFor
  constructor <;> intro h
  · have hNot : ¬ (oalaCutoff2026.toKey ≤ d.toKey) := by omega
    simp [hNot]
  · simp [h]

theorem oala_income_asset_limit_order (r : SchemeRegime) :
    oalaIncomeLimitCents r .single < oalaIncomeLimitCents r .married ∧
    oalaAssetLimitCents r .single < oalaAssetLimitCents r .married ∧
    oalaMonthlyAllowanceCents .y2025_26 < oalaMonthlyAllowanceCents .y2026_27 ∧
    oalaIncomeLimitCents .y2025_26 .single < oalaIncomeLimitCents .y2026_27 .single ∧
    oalaIncomeLimitCents .y2025_26 .married < oalaIncomeLimitCents .y2026_27 .married ∧
    oalaAssetLimitCents .y2025_26 .single < oalaAssetLimitCents .y2026_27 .single ∧
    oalaAssetLimitCents .y2025_26 .married < oalaAssetLimitCents .y2026_27 .married := by
  cases r <;> decide

theorem oala_co_residing_children_irrelevant (inp : OalaInput) (cInc cAss : Cents) :
    evalOala { inp with coResidingChildrenIncomeCents := cInc, coResidingChildrenAssetsCents := cAss } =
      evalOala inp := by
  rfl

private theorem oala_asset_anti_prem (g p1 p2 d s : Nat) (hp : p1 ≤ p2) :
    (g - p2 - d) + s ≤ (g - p1 - d) + s := by omega

private theorem oala_asset_anti_dis (g p d1 d2 s : Nat) (hd : d1 ≤ d2) :
    (g - p - d2) + s ≤ (g - p - d1) + s := by omega

private theorem oala_inc_anti_dis (b d1 d2 pay : Nat) (hd : d1 ≤ d2) :
    (b - d2) + pay ≤ (b - d1) + pay := by omega

private theorem oala_add_surr (rem s1 s2 : Nat) (hs : s1 ≤ s2) :
    (rem + s1) + (s2 - s1) = rem + s2 := by omega

theorem oala_annuity_premium_disregarded_and_surrender_counted (inp : OalaInput) (p1 p2 s1 s2 : Cents)
    (hp : p1 ≤ p2) (hs : s1 ≤ s2) :
    (evalOala { inp with annuityLumpSumPremiumCents := p2 }).countableAssetsCents ≤
      (evalOala { inp with annuityLumpSumPremiumCents := p1 }).countableAssetsCents ∧
    ((evalOala { inp with annuitySurrenderValueCents := s1 }).countableAssetsCents + (s2 - s1) =
      (evalOala { inp with annuitySurrenderValueCents := s2 }).countableAssetsCents) := by
  unfold evalOala
  dsimp only
  constructor
  · exact oala_asset_anti_prem _ _ _ _ _ hp
  · exact oala_add_surr _ _ _ hs

theorem oala_spouse_under65_mpf_disregards_only_help (inp : OalaInput) (a1 a2 i1 i2 : Cents)
    (ha : a1 ≤ a2) (hi : i1 ≤ i2) :
    ((evalOala { inp with spouseUnder65MpfTvcAccruedCents := a2 }).countableAssetsCents ≤
      (evalOala { inp with spouseUnder65MpfTvcAccruedCents := a1 }).countableAssetsCents) ∧
    ((evalOala { inp with spouseUnder65MandatoryMpfMonthlyCents := i2 }).countableMonthlyIncomeCents ≤
      (evalOala { inp with spouseUnder65MandatoryMpfMonthlyCents := i1 }).countableMonthlyIncomeCents) ∧
    (inp.maritalStatus = .single →
      (evalOala { inp with spouseUnder65MpfTvcAccruedCents := a2, spouseUnder65MandatoryMpfMonthlyCents := i2 }).eligible =
      (evalOala { inp with spouseUnder65MpfTvcAccruedCents := a1, spouseUnder65MandatoryMpfMonthlyCents := i1 }).eligible) := by
  refine ⟨?_, ?_, ?_⟩
  · unfold evalOala
    dsimp only
    apply oala_asset_anti_dis
    split
    · split <;> omega
    · exact Nat.le_refl _
  · unfold evalOala
    dsimp only
    apply oala_inc_anti_dis
    split
    · split <;> omega
    · exact Nat.le_refl _
  · intro hSingle
    unfold evalOala
    simp [hSingle]
    cases inp.spouseAge <;> simp

/-! ## WFSFAA Working Family Allowance (WFA) -/

def wfaRegimeFor (d : YMD) : SchemeRegime :=
  if wfaCutoff2026.toKey ≤ d.toKey then .y2026_27 else .y2025_26

def sizeBucket (householdSize : Nat) : Nat :=
  if householdSize ≤ 1 then 1
  else if householdSize ≥ 10 then 10
  else householdSize

def sizeBucketLabel (householdSize : Nat) : String :=
  if householdSize ≥ 10 then "10+" else toString (sizeBucket householdSize)

def incomePlateauKind (householdSize : Nat) : String :=
  if householdSize == 4 || householdSize == 5 then "4p_5p_plateau"
  else if householdSize ≥ 6 then "6p_plus_plateau"
  else "none"

def wfaFullIncomeLimit (r : SchemeRegime) (householdSize : Nat) : Cents :=
  match r, sizeBucket householdSize with
  | .y2025_26, 1 => 1200000
  | .y2025_26, 2 => 1620000
  | .y2025_26, 3 => 2050000
  | .y2025_26, 4 => 2580000
  | .y2025_26, 5 => 2580000
  | .y2025_26, _ => 2760000
  | .y2026_27, 1 => 1250000
  | .y2026_27, 2 => 1680000
  | .y2026_27, 3 => 2100000
  | .y2026_27, 4 => 2650000
  | .y2026_27, 5 => 2650000
  | .y2026_27, _ => 2760000

def wfaThreeQuarterIncomeLimit (r : SchemeRegime) (householdSize : Nat) : Cents :=
  match r, sizeBucket householdSize with
  | .y2025_26, 1 => 1440000
  | .y2025_26, 2 => 1940000
  | .y2025_26, 3 => 2460000
  | .y2025_26, 4 => 3100000
  | .y2025_26, 5 => 3100000
  | .y2025_26, _ => 3310000
  | .y2026_27, 1 => 1500000
  | .y2026_27, 2 => 2010000
  | .y2026_27, 3 => 2520000
  | .y2026_27, 4 => 3170000
  | .y2026_27, 5 => 3170000
  | .y2026_27, _ => 3310000

def wfaHalfIncomeLimit (r : SchemeRegime) (householdSize : Nat) : Cents :=
  match r, sizeBucket householdSize with
  | .y2025_26, 1 => 1680000
  | .y2025_26, 2 => 2260000
  | .y2025_26, 3 => 2870000
  | .y2025_26, 4 => 3610000
  | .y2025_26, 5 => 3610000
  | .y2025_26, _ => 3860000
  | .y2026_27, 1 => 1750000
  | .y2026_27, 2 => 2350000
  | .y2026_27, 3 => 2940000
  | .y2026_27, 4 => 3700000
  | .y2026_27, 5 => 3700000
  | .y2026_27, _ => 3860000

def wfaAssetLimit (r : SchemeRegime) (householdSize : Nat) : Cents :=
  match r, sizeBucket householdSize with
  | .y2025_26, 1 => 29100000
  | .y2025_26, 2 => 39400000
  | .y2025_26, 3 => 51400000
  | .y2025_26, 4 => 60000000
  | .y2025_26, 5 => 66600000
  | .y2025_26, 6 => 72100000
  | .y2025_26, 7 => 77000000
  | .y2025_26, 8 => 80500000
  | .y2025_26, 9 => 89200000
  | .y2025_26, _ => 96100000
  | .y2026_27, 1 => 29500000
  | .y2026_27, 2 => 40000000
  | .y2026_27, 3 => 52100000
  | .y2026_27, 4 => 60800000
  | .y2026_27, 5 => 67500000
  | .y2026_27, 6 => 73100000
  | .y2026_27, 7 => 78100000
  | .y2026_27, 8 => 81600000
  | .y2026_27, 9 => 90400000
  | .y2026_27, _ => 97400000

/-- 2026/27 PRH ordinary-family base income limits (from `facts/ha_income_asset_limits.json`). -/
def prhOrdinaryIncomeLimit2026 (householdSize : Nat) : Cents :=
  match sizeBucket householdSize with
  | 1 => 1323000
  | 2 => 2068000
  | 3 => 2587000
  | 4 => 3202000
  | 5 => 4015000
  | 6 => 4662000
  | 7 => 5140000
  | 8 => 5747000
  | 9 => 6338000
  | _ => 6915000

/-- 2026/27 PRH ordinary-family base net asset limits (from `facts/ha_income_asset_limits.json`). -/
def prhOrdinaryAssetLimit2026 (householdSize : Nat) : Cents :=
  match sizeBucket householdSize with
  | 1 => 29500000
  | 2 => 40000000
  | 3 => 52100000
  | 4 => 60800000
  | 5 => 67500000
  | 6 => 73100000
  | 7 => 78100000
  | 8 => 81600000
  | 9 => 90400000
  | _ => 97400000

def wfaHourTier (workingHoursTenths : Nat) (isSingleParent : Bool) : HourTier :=
  if isSingleParent then
    if workingHoursTenths ≥ 720 then .higher
    else if workingHoursTenths ≥ 540 then .medium
    else if workingHoursTenths ≥ 360 then .basic
    else .none
  else
    if workingHoursTenths ≥ 1920 then .higher
    else if workingHoursTenths ≥ 1680 then .medium
    else if workingHoursTenths ≥ 1440 then .basic
    else .none

def wfaIncomeBand (r : SchemeRegime) (householdSize : Nat) (monthlyIncomeCents : Cents) : IncomeBand :=
  if monthlyIncomeCents ≤ wfaFullIncomeLimit r householdSize then .full
  else if monthlyIncomeCents ≤ wfaThreeQuarterIncomeLimit r householdSize then .threeQuarter
  else if monthlyIncomeCents ≤ wfaHalfIncomeLimit r householdSize then .half
  else .none

def wfaHouseholdRateCents : HourTier → IncomeBand → Cents
  | .basic, .full => 115000
  | .basic, .threeQuarter => 86300
  | .basic, .half => 57500
  | .medium, .full => 138000
  | .medium, .threeQuarter => 103500
  | .medium, .half => 69000
  | .higher, .full => 161000
  | .higher, .threeQuarter => 120800
  | .higher, .half => 80500
  | _, _ => 0

def wfaChildRateCents : IncomeBand → Cents
  | .full => 161000
  | .threeQuarter => 120800
  | .half => 80500
  | .none => 0

structure WfaInput where
  assessmentDate : YMD
  householdSize : Nat
  eligibleChildren : Nat
  workingHoursTenths : Nat
  monthlyIncomeCents : Cents
  householdAssetsCents : Cents
  isSingleParent : Bool
  receivingCssa : Bool
  deriving Repr

structure WfaResult where
  regime : SchemeRegime
  sizeBucketLabel : String
  plateauKind : String
  fullIncomeLimitCents : Cents
  threeQuarterIncomeLimitCents : Cents
  halfIncomeLimitCents : Cents
  assetLimitCents : Cents
  hourTier : HourTier
  incomeBand : IncomeBand
  assetPass : Bool
  receivingCssa : Bool
  eligible : Bool
  householdMonthlyAllowanceCents : Cents
  childUnitMonthlyAllowanceCents : Cents
  childTotalMonthlyAllowanceCents : Cents
  totalMonthlyAllowanceCents : Cents
  sixMonthClaimTotalCents : Cents
  deriving Repr

def evalWfa (inp : WfaInput) : WfaResult :=
  let r := wfaRegimeFor inp.assessmentDate
  let fullLim := wfaFullIncomeLimit r inp.householdSize
  let tqLim := wfaThreeQuarterIncomeLimit r inp.householdSize
  let halfLim := wfaHalfIncomeLimit r inp.householdSize
  let assetLim := wfaAssetLimit r inp.householdSize
  let ht := wfaHourTier inp.workingHoursTenths inp.isSingleParent
  let ib := wfaIncomeBand r inp.householdSize inp.monthlyIncomeCents
  let assetPass := inp.householdAssetsCents ≤ assetLim
  let eligible := (!inp.receivingCssa) && (ht != .none) && (ib != .none) && assetPass
  let hhRate := if eligible then wfaHouseholdRateCents ht ib else 0
  let chUnit := if eligible then wfaChildRateCents ib else 0
  let chTotal := inp.eligibleChildren * chUnit
  let total := hhRate + chTotal
  {
    regime := r
    sizeBucketLabel := sizeBucketLabel inp.householdSize
    plateauKind := incomePlateauKind inp.householdSize
    fullIncomeLimitCents := fullLim
    threeQuarterIncomeLimitCents := tqLim
    halfIncomeLimitCents := halfLim
    assetLimitCents := assetLim
    hourTier := ht
    incomeBand := ib
    assetPass := assetPass
    receivingCssa := inp.receivingCssa
    eligible := eligible
    householdMonthlyAllowanceCents := hhRate
    childUnitMonthlyAllowanceCents := chUnit
    childTotalMonthlyAllowanceCents := chTotal
    totalMonthlyAllowanceCents := total
    sixMonthClaimTotalCents := total * claimPeriodMonths
  }

theorem wfa_regime_cutoff_routing (d : YMD) :
    (d.toKey < wfaCutoff2026.toKey → wfaRegimeFor d = .y2025_26) ∧
    (wfaCutoff2026.toKey ≤ d.toKey → wfaRegimeFor d = .y2026_27) := by
  unfold wfaRegimeFor
  constructor <;> intro h
  · have hNot : ¬ (wfaCutoff2026.toKey ≤ d.toKey) := by omega
    simp [hNot]
  · simp [h]

private theorem sizeBucket_bounds (s : Nat) : 1 ≤ sizeBucket s ∧ sizeBucket s ≤ 10 := by
  unfold sizeBucket
  by_cases h1 : s ≤ 1
  · simp [h1]
  · by_cases h2 : s ≥ 10
    · simp [h1, h2]
    · simp [h1, h2]; omega

private theorem sizeBucket_ge_six {s : Nat} (hs : 6 ≤ s) : 6 ≤ sizeBucket s ∧ sizeBucket s ≤ 10 := by
  unfold sizeBucket
  have h1 : ¬ (s ≤ 1) := by omega
  by_cases h2 : s ≥ 10
  · simp [h1, h2]
  · simp [h1, h2]; omega

theorem wfa_income_plateau_4p_eq_5p_and_6p_plus (r : SchemeRegime) (s : Nat) (hs : 6 ≤ s) :
    (wfaFullIncomeLimit r 4 = wfaFullIncomeLimit r 5) ∧
    (wfaThreeQuarterIncomeLimit r 4 = wfaThreeQuarterIncomeLimit r 5) ∧
    (wfaHalfIncomeLimit r 4 = wfaHalfIncomeLimit r 5) ∧
    (wfaFullIncomeLimit r s = wfaFullIncomeLimit r 6) ∧
    (wfaThreeQuarterIncomeLimit r s = wfaThreeQuarterIncomeLimit r 6) ∧
    (wfaHalfIncomeLimit r s = wfaHalfIncomeLimit r 6) := by
  have hb := sizeBucket_ge_six hs
  have h1 : sizeBucket s = 6 ∨ sizeBucket s = 7 ∨ sizeBucket s = 8 ∨ sizeBucket s = 9 ∨ sizeBucket s = 10 := by
    omega
  have h4 : sizeBucket 4 = 4 := by decide
  have h5 : sizeBucket 5 = 5 := by decide
  have h6 : sizeBucket 6 = 6 := by decide
  rcases h1 with h | h | h | h | h <;> cases r <;>
    simp only [wfaFullIncomeLimit, wfaThreeQuarterIncomeLimit, wfaHalfIncomeLimit, h, h4, h5, h6] <;>
    decide

theorem wfa_asset_limits_strictly_climb_1_to_10 (r : SchemeRegime) :
    wfaAssetLimit r 1 < wfaAssetLimit r 2 ∧
    wfaAssetLimit r 2 < wfaAssetLimit r 3 ∧
    wfaAssetLimit r 3 < wfaAssetLimit r 4 ∧
    wfaAssetLimit r 4 < wfaAssetLimit r 5 ∧
    wfaAssetLimit r 5 < wfaAssetLimit r 6 ∧
    wfaAssetLimit r 6 < wfaAssetLimit r 7 ∧
    wfaAssetLimit r 7 < wfaAssetLimit r 8 ∧
    wfaAssetLimit r 8 < wfaAssetLimit r 9 ∧
    wfaAssetLimit r 9 < wfaAssetLimit r 10 := by
  cases r <;> decide

theorem wfa_2026_asset_limits_match_prh_ordinary (s : Nat) :
    wfaAssetLimit .y2026_27 s = prhOrdinaryAssetLimit2026 s := by
  unfold wfaAssetLimit prhOrdinaryAssetLimit2026
  have hb := sizeBucket_bounds s
  have hc :
      sizeBucket s = 1 ∨ sizeBucket s = 2 ∨ sizeBucket s = 3 ∨ sizeBucket s = 4 ∨ sizeBucket s = 5 ∨
      sizeBucket s = 6 ∨ sizeBucket s = 7 ∨ sizeBucket s = 8 ∨ sizeBucket s = 9 ∨ sizeBucket s = 10 := by
    omega
  rcases hc with h | h | h | h | h | h | h | h | h | h <;> simp [h]

theorem wfa_single_parent_hour_dominance (h : Nat) :
    (wfaHourTier h false).rank ≤ (wfaHourTier h true).rank := by
  unfold wfaHourTier
  simp only [Bool.false_eq_true, ↓reduceIte]
  by_cases h1 : h ≥ 1920
  · have ht : h ≥ 720 := by omega
    simp [h1, ht, HourTier.rank]
  · by_cases h2 : h ≥ 1680
    · have ht : h ≥ 720 := by omega
      simp [h1, h2, ht, HourTier.rank]
    · by_cases h3 : h ≥ 1440
      · have ht : h ≥ 720 := by omega
        simp [h1, h2, h3, ht, HourTier.rank]
      · simp [h1, h2, h3, HourTier.rank]

private theorem wfaHourTier_monotone {h1 h2 : Nat} (sp : Bool) (hle : h1 ≤ h2) :
    (wfaHourTier h1 sp).rank ≤ (wfaHourTier h2 sp).rank := by
  unfold wfaHourTier
  cases sp
  · simp only [Bool.false_eq_true, ↓reduceIte]
    by_cases a : h1 ≥ 1920
    · have b : h2 ≥ 1920 := by omega
      simp [a, b, HourTier.rank]
    · by_cases c : h1 ≥ 1680
      · by_cases b : h2 ≥ 1920
        · simp [a, c, b, HourTier.rank]
        · have b2 : h2 ≥ 1680 := by omega
          simp [a, c, b, b2, HourTier.rank]
      · by_cases d : h1 ≥ 1440
        · by_cases b : h2 ≥ 1920
          · simp [a, c, d, b, HourTier.rank]
          · by_cases b2 : h2 ≥ 1680
            · simp [a, c, d, b, b2, HourTier.rank]
            · have b3 : h2 ≥ 1440 := by omega
              simp [a, c, d, b, b2, b3, HourTier.rank]
        · simp [a, c, d, HourTier.rank]
  · simp only [↓reduceIte]
    by_cases a : h1 ≥ 720
    · have b : h2 ≥ 720 := by omega
      simp [a, b, HourTier.rank]
    · by_cases c : h1 ≥ 540
      · by_cases b : h2 ≥ 720
        · simp [a, c, b, HourTier.rank]
        · have b2 : h2 ≥ 540 := by omega
          simp [a, c, b, b2, HourTier.rank]
      · by_cases d : h1 ≥ 360
        · by_cases b : h2 ≥ 720
          · simp [a, c, d, b, HourTier.rank]
          · by_cases b2 : h2 ≥ 540
            · simp [a, c, d, b, b2, HourTier.rank]
            · have b3 : h2 ≥ 360 := by omega
              simp [a, c, d, b, b2, b3, HourTier.rank]
        · simp [a, c, d, HourTier.rank]

private theorem not_le_of_le_not_le {x y z : Nat} (h1 : x ≤ y) (h2 : ¬ x ≤ z) : ¬ y ≤ z :=
  fun hy => h2 (Nat.le_trans h1 hy)

private theorem wfaIncomeBand_antitone (r : SchemeRegime) (s : Nat) {i1 i2 : Cents} (hle : i1 ≤ i2) :
    (wfaIncomeBand r s i2).rank ≤ (wfaIncomeBand r s i1).rank := by
  unfold wfaIncomeBand
  by_cases a : i1 ≤ wfaFullIncomeLimit r s
  · simp only [a, ↓reduceIte, IncomeBand.rank]
    by_cases a2 : i2 ≤ wfaFullIncomeLimit r s
    · simp [a2]
    · by_cases b2 : i2 ≤ wfaThreeQuarterIncomeLimit r s
      · simp [a2, b2]
      · by_cases c2 : i2 ≤ wfaHalfIncomeLimit r s
        · simp [a2, b2, c2]
        · simp [a2, b2, c2]
  · by_cases b : i1 ≤ wfaThreeQuarterIncomeLimit r s
    · have a2 : ¬ (i2 ≤ wfaFullIncomeLimit r s) := not_le_of_le_not_le hle a
      simp only [a, b, a2, ↓reduceIte, IncomeBand.rank]
      by_cases b2 : i2 ≤ wfaThreeQuarterIncomeLimit r s
      · simp [b2]
      · by_cases c2 : i2 ≤ wfaHalfIncomeLimit r s
        · simp [b2, c2]
        · simp [b2, c2]
    · by_cases c : i1 ≤ wfaHalfIncomeLimit r s
      · have a2 : ¬ (i2 ≤ wfaFullIncomeLimit r s) := not_le_of_le_not_le hle a
        have b2 : ¬ (i2 ≤ wfaThreeQuarterIncomeLimit r s) := not_le_of_le_not_le hle b
        simp only [a, b, c, a2, b2, ↓reduceIte, IncomeBand.rank]
        by_cases c2 : i2 ≤ wfaHalfIncomeLimit r s
        · simp [c2]
        · simp [c2]
      · have a2 : ¬ (i2 ≤ wfaFullIncomeLimit r s) := not_le_of_le_not_le hle a
        have b2 : ¬ (i2 ≤ wfaThreeQuarterIncomeLimit r s) := not_le_of_le_not_le hle b
        have c2 : ¬ (i2 ≤ wfaHalfIncomeLimit r s) := not_le_of_le_not_le hle c
        simp [a, b, c, a2, b2, c2, IncomeBand.rank]

private theorem wfaHouseholdRate_mono {t1 t2 : HourTier} {b1 b2 : IncomeBand}
    (ht : t1.rank ≤ t2.rank) (hb : b1.rank ≤ b2.rank) :
    wfaHouseholdRateCents t1 b1 ≤ wfaHouseholdRateCents t2 b2 := by
  cases t1 <;> cases t2 <;> cases b1 <;> cases b2 <;>
    simp [HourTier.rank, IncomeBand.rank, wfaHouseholdRateCents] at *

private theorem wfaChildRate_mono {b1 b2 : IncomeBand} (hb : b1.rank ≤ b2.rank) :
    wfaChildRateCents b1 ≤ wfaChildRateCents b2 := by
  cases b1 <;> cases b2 <;> simp [IncomeBand.rank, wfaChildRateCents] at *

theorem wfa_cssa_blocks_allowance (inp : WfaInput) :
    (evalWfa { inp with receivingCssa := true }).eligible = false ∧
    (evalWfa { inp with receivingCssa := true }).totalMonthlyAllowanceCents = 0 := by
  simp [evalWfa]

theorem wfa_allowance_monotone_in_hours_and_antitone_in_income (inp : WfaInput)
    (h1 h2 i1 i2 a1 a2 : Nat) (hh : h1 ≤ h2) (hi : i1 ≤ i2) (ha : a1 ≤ a2) :
    (evalWfa { inp with workingHoursTenths := h1 }).totalMonthlyAllowanceCents ≤
      (evalWfa { inp with workingHoursTenths := h2 }).totalMonthlyAllowanceCents ∧
    (evalWfa { inp with monthlyIncomeCents := i2 }).totalMonthlyAllowanceCents ≤
      (evalWfa { inp with monthlyIncomeCents := i1 }).totalMonthlyAllowanceCents ∧
    (evalWfa { inp with householdAssetsCents := a2 }).totalMonthlyAllowanceCents ≤
      (evalWfa { inp with householdAssetsCents := a1 }).totalMonthlyAllowanceCents := by
  refine ⟨?_, ?_, ?_⟩
  · unfold evalWfa
    dsimp only
    have hr := wfaHourTier_monotone inp.isSingleParent hh
    generalize wfaHourTier h1 inp.isSingleParent = t1 at hr ⊢
    generalize wfaHourTier h2 inp.isSingleParent = t2 at hr ⊢
    generalize wfaIncomeBand (wfaRegimeFor inp.assessmentDate) inp.householdSize inp.monthlyIncomeCents = b
    cases inp.receivingCssa <;>
    by_cases hp : inp.householdAssetsCents ≤ wfaAssetLimit (wfaRegimeFor inp.assessmentDate) inp.householdSize
    · simp only [Bool.not_false, Bool.true_and, hp, decide_true, Bool.and_true]
      cases t1 <;> cases t2 <;> cases b <;> simp [HourTier.rank, wfaHouseholdRateCents, wfaChildRateCents] at *
    · simp [hp]
    · simp [hp]
    · simp [hp]
  · unfold evalWfa
    dsimp only
    have hb := wfaIncomeBand_antitone (wfaRegimeFor inp.assessmentDate) inp.householdSize hi
    generalize wfaHourTier inp.workingHoursTenths inp.isSingleParent = t
    generalize wfaIncomeBand (wfaRegimeFor inp.assessmentDate) inp.householdSize i1 = b1 at hb ⊢
    generalize wfaIncomeBand (wfaRegimeFor inp.assessmentDate) inp.householdSize i2 = b2 at hb ⊢
    cases inp.receivingCssa <;>
    by_cases hp : inp.householdAssetsCents ≤ wfaAssetLimit (wfaRegimeFor inp.assessmentDate) inp.householdSize
    · simp only [Bool.not_false, Bool.true_and, hp, decide_true, Bool.and_true]
      cases t <;> cases b1 <;> cases b2 <;> simp [IncomeBand.rank, wfaHouseholdRateCents, wfaChildRateCents] at *
      all_goals
        first
        | omega
        | exact Nat.add_le_add (by omega) (Nat.mul_le_mul_left inp.eligibleChildren (by omega))
    · simp [hp]
    · simp [hp]
    · simp [hp]
  · unfold evalWfa
    dsimp only
    generalize wfaAssetLimit (wfaRegimeFor inp.assessmentDate) inp.householdSize = lim
    by_cases h2 : a2 ≤ lim
    · have h1 : a1 ≤ lim := Nat.le_trans ha h2
      simp [h1, h2]
    · simp [h2]

theorem wfa_total_equals_household_plus_children (inp : WfaInput) :
    (evalWfa inp).totalMonthlyAllowanceCents =
      (evalWfa inp).householdMonthlyAllowanceCents +
      inp.eligibleChildren * (evalWfa inp).childUnitMonthlyAllowanceCents := by
  rfl

theorem wfa_six_month_total_is_six_times_monthly (inp : WfaInput) :
    (evalWfa inp).sixMonthClaimTotalCents = (evalWfa inp).totalMonthlyAllowanceCents * 6 := by
  rfl

/-! ## Cross-Scheme Gate Helpers (PRH 2026/27 & Cap. 91 OLAS) -/

def evalPrhGate (householdSize : Nat) (monthlyIncomeCents netAssetCents : Cents) : Bool :=
  (monthlyIncomeCents ≤ prhOrdinaryIncomeLimit2026 householdSize) &&
  (netAssetCents ≤ prhOrdinaryAssetLimit2026 householdSize)

def evalOlasGate (assessmentDate : YMD) (applicantAge : Nat)
    (monthlyIncomeCents disposableCapitalCents : Cents) : Bool :=
  let olasLimit := if ladUpgradeDate.toKey ≤ assessmentDate.toKey then 46137000 else 45232000
  let elderDisregard := if applicantAge ≥ elderLegalAidAge then olasLimit else 0
  let countableCapital := disposableCapitalCents - elderDisregard
  monthlyIncomeCents * 12 + countableCapital ≤ olasLimit

/-! ## Multi-Scheme Benefit-Cliff Compositor -/

structure CliffInput where
  assessmentDate : YMD
  householdSize : Nat
  eligibleChildren : Nat
  workingHoursTenths : Nat
  householdAssetsCents : Cents
  baseMonthlyIncomeCents : Cents
  newMonthlyIncomeCents : Cents
  isSingleParent : Bool
  receivingCssa : Bool
  includeOala : Bool
  oalaApplicantAge : Nat
  oalaMaritalStatus : MaritalStatus
  oalaBaseMonthlyIncomeCents : Cents
  oalaNewMonthlyIncomeCents : Cents
  oalaGrossAssetsCents : Cents
  oalaAnnuityLumpSumPremiumCents : Cents
  oalaAnnuityMonthlyPayoutCents : Cents
  oalaAnnuitySurrenderValueCents : Cents
  oalaSpouseAge : Option Nat
  oalaSpouseAlsoEligible : Bool
  oalaSpouseUnder65MpfTvcAccruedCents : Cents
  oalaSpouseUnder65MandatoryMpfMonthlyCents : Cents
  includePrhGate : Bool
  includeLegalAidGate : Bool
  legalAidDisposableCapitalCents : Cents
  legalAidApplicantAge : Nat
  deriving Repr

structure CliffResult where
  wfaRegime : SchemeRegime
  incomeDeltaCents : Cents
  baseWfaMonthlyCents : Cents
  newWfaMonthlyCents : Cents
  wfaLossCents : Cents
  baseOalaMonthlyCents : Cents
  newOalaMonthlyCents : Cents
  oalaLossCents : Cents
  baseTotalMonthlyBenefitCents : Cents
  newTotalMonthlyBenefitCents : Cents
  benefitLossCents : Cents
  sixMonthBenefitLossCents : Cents
  netMonthlyCashDeltaCents : Int
  effectiveLossBps : Nat
  cliffDetected : Bool
  prhEligibleBase : Bool
  prhEligibleNew : Bool
  prhGateBreached : Bool
  olasEligibleBase : Bool
  olasEligibleNew : Bool
  olasGateBreached : Bool
  anyGateBreached : Bool
  deriving Repr

def evalBenefitCliff (inp : CliffInput) : CliffResult :=
  let wfaBase := evalWfa {
    assessmentDate := inp.assessmentDate
    householdSize := inp.householdSize
    eligibleChildren := inp.eligibleChildren
    workingHoursTenths := inp.workingHoursTenths
    monthlyIncomeCents := inp.baseMonthlyIncomeCents
    householdAssetsCents := inp.householdAssetsCents
    isSingleParent := inp.isSingleParent
    receivingCssa := inp.receivingCssa
  }
  let wfaNew := evalWfa {
    assessmentDate := inp.assessmentDate
    householdSize := inp.householdSize
    eligibleChildren := inp.eligibleChildren
    workingHoursTenths := inp.workingHoursTenths
    monthlyIncomeCents := inp.newMonthlyIncomeCents
    householdAssetsCents := inp.householdAssetsCents
    isSingleParent := inp.isSingleParent
    receivingCssa := inp.receivingCssa
  }
  let baseOalaMonthly :=
    if inp.includeOala then
      (evalOala {
        assessmentDate := inp.assessmentDate
        applicantAge := inp.oalaApplicantAge
        maritalStatus := inp.oalaMaritalStatus
        baseMonthlyIncomeCents := inp.oalaBaseMonthlyIncomeCents
        grossAssetsCents := inp.oalaGrossAssetsCents
        spouseAge := inp.oalaSpouseAge
        spouseAlsoEligible := inp.oalaSpouseAlsoEligible
        annuityLumpSumPremiumCents := inp.oalaAnnuityLumpSumPremiumCents
        annuityMonthlyPayoutCents := inp.oalaAnnuityMonthlyPayoutCents
        annuitySurrenderValueCents := inp.oalaAnnuitySurrenderValueCents
        spouseUnder65MpfTvcAccruedCents := inp.oalaSpouseUnder65MpfTvcAccruedCents
        spouseUnder65MandatoryMpfMonthlyCents := inp.oalaSpouseUnder65MandatoryMpfMonthlyCents
        coResidingChildrenIncomeCents := 0
        coResidingChildrenAssetsCents := 0
      }).coupleTotalMonthlyAllowanceCents
    else 0
  let newOalaMonthly :=
    if inp.includeOala then
      (evalOala {
        assessmentDate := inp.assessmentDate
        applicantAge := inp.oalaApplicantAge
        maritalStatus := inp.oalaMaritalStatus
        baseMonthlyIncomeCents := inp.oalaNewMonthlyIncomeCents
        grossAssetsCents := inp.oalaGrossAssetsCents
        spouseAge := inp.oalaSpouseAge
        spouseAlsoEligible := inp.oalaSpouseAlsoEligible
        annuityLumpSumPremiumCents := inp.oalaAnnuityLumpSumPremiumCents
        annuityMonthlyPayoutCents := inp.oalaAnnuityMonthlyPayoutCents
        annuitySurrenderValueCents := inp.oalaAnnuitySurrenderValueCents
        spouseUnder65MpfTvcAccruedCents := inp.oalaSpouseUnder65MpfTvcAccruedCents
        spouseUnder65MandatoryMpfMonthlyCents := inp.oalaSpouseUnder65MandatoryMpfMonthlyCents
        coResidingChildrenIncomeCents := 0
        coResidingChildrenAssetsCents := 0
      }).coupleTotalMonthlyAllowanceCents
    else 0
  let baseWfa := wfaBase.totalMonthlyAllowanceCents
  let newWfa := wfaNew.totalMonthlyAllowanceCents
  let wfaLoss := baseWfa - newWfa
  let oalaLoss := baseOalaMonthly - newOalaMonthly
  let baseTotal := baseWfa + baseOalaMonthly
  let newTotal := newWfa + newOalaMonthly
  let benefitLoss := baseTotal - newTotal
  let incomeDelta := inp.newMonthlyIncomeCents - inp.baseMonthlyIncomeCents
  let netCashDelta : Int :=
    (Int.ofNat inp.newMonthlyIncomeCents + Int.ofNat newTotal) -
    (Int.ofNat inp.baseMonthlyIncomeCents + Int.ofNat baseTotal)
  let cliff := (incomeDelta > 0) && (benefitLoss > incomeDelta)
  let effBps := if incomeDelta > 0 then (benefitLoss * bpsDenominator) / incomeDelta else 0
  let prhBase := if inp.includePrhGate then evalPrhGate inp.householdSize inp.baseMonthlyIncomeCents inp.householdAssetsCents else false
  let prhNew := if inp.includePrhGate then evalPrhGate inp.householdSize inp.newMonthlyIncomeCents inp.householdAssetsCents else false
  let prhBreached := prhBase && (!prhNew)
  let olasBase := if inp.includeLegalAidGate then evalOlasGate inp.assessmentDate inp.legalAidApplicantAge inp.baseMonthlyIncomeCents inp.legalAidDisposableCapitalCents else false
  let olasNew := if inp.includeLegalAidGate then evalOlasGate inp.assessmentDate inp.legalAidApplicantAge inp.newMonthlyIncomeCents inp.legalAidDisposableCapitalCents else false
  let olasBreached := olasBase && (!olasNew)
  {
    wfaRegime := wfaBase.regime
    incomeDeltaCents := incomeDelta
    baseWfaMonthlyCents := baseWfa
    newWfaMonthlyCents := newWfa
    wfaLossCents := wfaLoss
    baseOalaMonthlyCents := baseOalaMonthly
    newOalaMonthlyCents := newOalaMonthly
    oalaLossCents := oalaLoss
    baseTotalMonthlyBenefitCents := baseTotal
    newTotalMonthlyBenefitCents := newTotal
    benefitLossCents := benefitLoss
    sixMonthBenefitLossCents := benefitLoss * claimPeriodMonths
    netMonthlyCashDeltaCents := netCashDelta
    effectiveLossBps := effBps
    cliffDetected := cliff
    prhEligibleBase := prhBase
    prhEligibleNew := prhNew
    prhGateBreached := prhBreached
    olasEligibleBase := olasBase
    olasEligibleNew := olasNew
    olasGateBreached := olasBreached
    anyGateBreached := prhBreached || olasBreached
  }

theorem cliff_detected_iff_loss_gt_delta (inp : CliffInput) :
    (evalBenefitCliff inp).cliffDetected = true ↔
      (evalBenefitCliff inp).incomeDeltaCents > 0 ∧
      (evalBenefitCliff inp).benefitLossCents > (evalBenefitCliff inp).incomeDeltaCents := by
  unfold evalBenefitCliff
  simp

private theorem cliff_iff_net_neg_aux (bi ni bb nb : Nat) (hPos : bi < ni) :
    (ni - bi > 0 ∧ bb - nb > ni - bi) ↔
      ((Int.ofNat ni + Int.ofNat nb) - (Int.ofNat bi + Int.ofNat bb) < 0) := by
  simp only [Int.ofNat_eq_natCast]
  omega

private theorem bps_ge_10000_of_loss_gt_delta {loss delta : Nat} (hPos : 0 < delta) (hGt : delta < loss) :
    10000 ≤ (loss * 10000) / delta ∧
    (10000 * (loss - delta) ≥ delta → 10000 < (loss * 10000) / delta) := by
  constructor
  · have hMul : 10000 * delta ≤ loss * 10000 := by omega
    calc 10000
        = (10000 * delta) / delta := (Nat.mul_div_cancel 10000 hPos).symm
      _ ≤ (loss * 10000) / delta := Nat.div_le_div_right hMul
  · intro hBp
    have hMul : 10001 * delta ≤ loss * 10000 := by omega
    have hDiv : 10001 ≤ (loss * 10000) / delta := by
      calc 10001
          = (10001 * delta) / delta := (Nat.mul_div_cancel 10001 hPos).symm
        _ ≤ (loss * 10000) / delta := Nat.div_le_div_right hMul
    omega

theorem cliff_detected_iff_net_cash_negative (inp : CliffInput)
    (hInc : inp.baseMonthlyIncomeCents < inp.newMonthlyIncomeCents) :
    (evalBenefitCliff inp).cliffDetected = true ↔
      (evalBenefitCliff inp).netMonthlyCashDeltaCents < 0 := by
  unfold evalBenefitCliff
  dsimp only
  simp only [Bool.and_eq_true, decide_eq_true_eq]
  exact cliff_iff_net_neg_aux _ _ _ _ hInc

theorem cliff_detected_implies_loss_bps_ge_10000 (inp : CliffInput)
    (hCliff : (evalBenefitCliff inp).cliffDetected = true) :
    (evalBenefitCliff inp).effectiveLossBps ≥ bpsDenominator ∧
    (bpsDenominator * ((evalBenefitCliff inp).benefitLossCents - (evalBenefitCliff inp).incomeDeltaCents) ≥
      (evalBenefitCliff inp).incomeDeltaCents →
      (evalBenefitCliff inp).effectiveLossBps > bpsDenominator) := by
  have hDef := (cliff_detected_iff_loss_gt_delta inp).mp hCliff
  unfold evalBenefitCliff at hDef ⊢
  dsimp only at hDef ⊢
  have hPos : 0 < inp.newMonthlyIncomeCents - inp.baseMonthlyIncomeCents := hDef.1
  simp only [hPos, ↓reduceIte]
  exact bps_ge_10000_of_loss_gt_delta hPos hDef.2

theorem cliff_zero_delta_never_triggers (inp : CliffInput)
    (hEq : inp.newMonthlyIncomeCents = inp.baseMonthlyIncomeCents) :
    (evalBenefitCliff inp).cliffDetected = false ∧
    (evalBenefitCliff inp).effectiveLossBps = 0 := by
  unfold evalBenefitCliff
  simp [hEq]

theorem cliff_gate_breach_soundness (inp : CliffInput) :
    ((evalBenefitCliff inp).prhGateBreached = true ↔
      (evalBenefitCliff inp).prhEligibleBase = true ∧ (evalBenefitCliff inp).prhEligibleNew = false) ∧
    ((evalBenefitCliff inp).olasGateBreached = true ↔
      (evalBenefitCliff inp).olasEligibleBase = true ∧ (evalBenefitCliff inp).olasEligibleNew = false) := by
  unfold evalBenefitCliff
  simp only [Bool.and_eq_true, Bool.not_eq_true', and_self]

/-! ## Strict CLI Parsing & JSON Receipt Encoding -/

private def jInt (x : Int) : String :=
  if x < 0 then "-" ++ toString (-x).toNat else toString x.toNat

private def parseBoundedNat (raw : String) (hi : Nat) : Option Nat :=
  match raw.toNat? with
  | some n => if n ≤ hi then some n else none
  | none => none

private def parseOptNat (raw : String) (hi : Nat) : Option (Option Nat) :=
  if raw == "none" then some none
  else match parseBoundedNat raw hi with
    | some n => some (some n)
    | none => none

private def parseBoolFlag (raw : String) : Option Bool :=
  if raw == "1" || raw == "true" then some true
  else if raw == "0" || raw == "false" then some false
  else none

private def parseMarital (raw : String) : Option MaritalStatus :=
  if raw == "single" then some .single
  else if raw == "married" then some .married
  else none

private def errJson (msg : String) : IO UInt32 := do
  IO.println (jObj [("ok", jBool false), ("error", jStr msg)])
  return 1

private def parseStrictDate (raw : String) : Option YMD :=
  match parseISO raw with
  | some d => if d.toISO == raw then some d else none
  | none => none

private def oalaReceiptJson (d : YMD) (res : OalaResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr "swd.oala.2026_02_01"),
    ("scheme", jStr "oala"),
    ("assessment_date", jStr d.toISO),
    ("regime", jStr res.regime.toSlug),
    ("income_limit_cents", jNat res.incomeLimitCents),
    ("asset_limit_cents", jNat res.assetLimitCents),
    ("spouse_under_65_disregard_applied", jBool res.spouseUnder65DisregardApplied),
    ("co_residing_children_excluded", jBool true),
    ("disregarded_mpf_tvc_asset_cents", jNat res.disregardedMpfTvcAssetCents),
    ("disregarded_mpf_income_cents", jNat res.disregardedMpfIncomeCents),
    ("countable_monthly_income_cents", jNat res.countableMonthlyIncomeCents),
    ("countable_assets_cents", jNat res.countableAssetsCents),
    ("age_pass", jBool res.agePass),
    ("income_pass", jBool res.incomePass),
    ("asset_pass", jBool res.assetPass),
    ("eligible", jBool res.eligible),
    ("monthly_allowance_cents", jNat res.monthlyAllowanceCents),
    ("couple_total_monthly_allowance_cents", jNat res.coupleTotalMonthlyAllowanceCents),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr (oalaLeanTheorems.map jStr))
  ]

private def wfaReceiptJson (d : YMD) (res : WfaResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr "wfsfaa.wfa.2026_27"),
    ("scheme", jStr "wfa"),
    ("assessment_date", jStr d.toISO),
    ("regime", jStr res.regime.toSlug),
    ("size_bucket", jStr res.sizeBucketLabel),
    ("income_plateau_kind", jStr res.plateauKind),
    ("full_income_limit_cents", jNat res.fullIncomeLimitCents),
    ("three_quarter_income_limit_cents", jNat res.threeQuarterIncomeLimitCents),
    ("half_income_limit_cents", jNat res.halfIncomeLimitCents),
    ("asset_limit_cents", jNat res.assetLimitCents),
    ("hour_tier", jStr res.hourTier.toSlug),
    ("income_band", jStr res.incomeBand.toSlug),
    ("asset_pass", jBool res.assetPass),
    ("receiving_cssa", jBool res.receivingCssa),
    ("eligible", jBool res.eligible),
    ("household_monthly_allowance_cents", jNat res.householdMonthlyAllowanceCents),
    ("child_unit_monthly_allowance_cents", jNat res.childUnitMonthlyAllowanceCents),
    ("child_total_monthly_allowance_cents", jNat res.childTotalMonthlyAllowanceCents),
    ("total_monthly_allowance_cents", jNat res.totalMonthlyAllowanceCents),
    ("six_month_claim_total_cents", jNat res.sixMonthClaimTotalCents),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr (wfaLeanTheorems.map jStr))
  ]

private def cliffReceiptJson (d : YMD) (res : CliffResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr "hk.welfare.benefit_cliff.compositor"),
    ("assessment_date", jStr d.toISO),
    ("wfa_regime", jStr res.wfaRegime.toSlug),
    ("income_delta_cents", jNat res.incomeDeltaCents),
    ("base_wfa_monthly_cents", jNat res.baseWfaMonthlyCents),
    ("new_wfa_monthly_cents", jNat res.newWfaMonthlyCents),
    ("wfa_loss_cents", jNat res.wfaLossCents),
    ("base_oala_monthly_cents", jNat res.baseOalaMonthlyCents),
    ("new_oala_monthly_cents", jNat res.newOalaMonthlyCents),
    ("oala_loss_cents", jNat res.oalaLossCents),
    ("base_total_monthly_benefit_cents", jNat res.baseTotalMonthlyBenefitCents),
    ("new_total_monthly_benefit_cents", jNat res.newTotalMonthlyBenefitCents),
    ("benefit_loss_cents", jNat res.benefitLossCents),
    ("six_month_benefit_loss_cents", jNat res.sixMonthBenefitLossCents),
    ("net_monthly_cash_delta_cents", jInt res.netMonthlyCashDeltaCents),
    ("effective_loss_bps", jNat res.effectiveLossBps),
    ("cliff_detected", jBool res.cliffDetected),
    ("prh_eligible_base", jBool res.prhEligibleBase),
    ("prh_eligible_new", jBool res.prhEligibleNew),
    ("prh_gate_breached", jBool res.prhGateBreached),
    ("olas_eligible_base", jBool res.olasEligibleBase),
    ("olas_eligible_new", jBool res.olasEligibleNew),
    ("olas_gate_breached", jBool res.olasGateBreached),
    ("any_gate_breached", jBool res.anyGateBreached),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr (cliffLeanTheorems.map jStr))
  ]

def runOalaCli (args : List String) : IO UInt32 := do
  match args with
  | [dS, ageS, marS, incS, assS, spAgeS, spAlsoS, annPremS, annPayS, annSurrS, mpfTvcS, mpfMoS, chIncS, chAssS] =>
    match parseStrictDate dS, parseBoundedNat ageS maxAge, parseMarital marS,
          parseBoundedNat incS maxIncomeCents, parseBoundedNat assS maxAssetCents,
          parseOptNat spAgeS maxAge, parseBoolFlag spAlsoS,
          parseBoundedNat annPremS maxAssetCents, parseBoundedNat annPayS maxIncomeCents,
          parseBoundedNat annSurrS maxAssetCents, parseBoundedNat mpfTvcS maxAssetCents,
          parseBoundedNat mpfMoS maxIncomeCents, parseBoundedNat chIncS maxIncomeCents,
          parseBoundedNat chAssS maxAssetCents with
    | some d, some age, some mar, some inc, some ass,
      some spAge, some spAlso, some annPrem, some annPay,
      some annSurr, some mpfTvc, some mpfMo, some chInc, some chAss =>
      let res := evalOala {
        assessmentDate := d
        applicantAge := age
        maritalStatus := mar
        baseMonthlyIncomeCents := inc
        grossAssetsCents := ass
        spouseAge := spAge
        spouseAlsoEligible := spAlso
        annuityLumpSumPremiumCents := annPrem
        annuityMonthlyPayoutCents := annPay
        annuitySurrenderValueCents := annSurr
        spouseUnder65MpfTvcAccruedCents := mpfTvc
        spouseUnder65MandatoryMpfMonthlyCents := mpfMo
        coResidingChildrenIncomeCents := chInc
        coResidingChildrenAssetsCents := chAss
      }
      IO.println (oalaReceiptJson d res)
      return 0
    | _, _, _, _, _, _, _, _, _, _, _, _, _, _ =>
      errJson "Invalid oala arguments."
  | _ => errJson "Expected 14 arguments for oala-eval."

def runWfaCli (args : List String) : IO UInt32 := do
  match args with
  | [dS, sizeS, chS, hrsS, incS, assS, spS, cssaS] =>
    match parseStrictDate dS, parseBoundedNat sizeS maxHouseholdSize,
          parseBoundedNat chS (maxHouseholdSize - 1), parseBoundedNat hrsS maxHoursTenths,
          parseBoundedNat incS maxIncomeCents, parseBoundedNat assS maxAssetCents,
          parseBoolFlag spS, parseBoolFlag cssaS with
    | some d, some sz, some ch, some hrs, some inc, some ass, some sp, some cssa =>
      if sz < 1 then errJson "household_size must be at least 1."
      else if ch ≥ sz then errJson "eligible_children must be less than household_size."
      else if sp && ch < 1 then errJson "single_parent household requires at least 1 eligible child."
      else
        let res := evalWfa {
          assessmentDate := d
          householdSize := sz
          eligibleChildren := ch
          workingHoursTenths := hrs
          monthlyIncomeCents := inc
          householdAssetsCents := ass
          isSingleParent := sp
          receivingCssa := cssa
        }
        IO.println (wfaReceiptJson d res)
        return 0
    | _, _, _, _, _, _, _, _ => errJson "Invalid wfa arguments."
  | _ => errJson "Expected 8 arguments for wfa-eval."

def runCliffCli (args : List String) : IO UInt32 := do
  match args with
  | [dS, sizeS, chS, hrsS, assS, baseIncS, newIncS, spS, cssaS,
     incOalaS, oAgeS, oMarS, oBaseS, oNewS, oAssS, oPremS, oPayS, oSurrS, oSpAgeS, oSpAlsoS, oMpfTvcS, oMpfMoS,
     incPrhS, incLadS, ladCapS, ladAgeS] =>
    match parseStrictDate dS, parseBoundedNat sizeS maxHouseholdSize,
          parseBoundedNat chS (maxHouseholdSize - 1), parseBoundedNat hrsS maxHoursTenths,
          parseBoundedNat assS maxAssetCents, parseBoundedNat baseIncS maxIncomeCents,
          parseBoundedNat newIncS maxIncomeCents, parseBoolFlag spS, parseBoolFlag cssaS,
          parseBoolFlag incOalaS, parseBoundedNat oAgeS maxAge, parseMarital oMarS,
          parseOptNat oBaseS maxIncomeCents, parseOptNat oNewS maxIncomeCents, parseOptNat oAssS maxAssetCents,
          parseBoundedNat oPremS maxAssetCents, parseBoundedNat oPayS maxIncomeCents, parseBoundedNat oSurrS maxAssetCents,
          parseOptNat oSpAgeS maxAge, parseBoolFlag oSpAlsoS,
          parseBoundedNat oMpfTvcS maxAssetCents, parseBoundedNat oMpfMoS maxIncomeCents,
          parseBoolFlag incPrhS, parseBoolFlag incLadS, parseOptNat ladCapS maxAssetCents, parseBoundedNat ladAgeS maxAge with
    | some d, some sz, some ch, some hrs, some ass, some baseInc, some newInc, some sp, some cssa,
      some incOala, some oAge, some oMar, some oBase, some oNew, some oAss, some oPrem, some oPay, some oSurr,
      some oSpAge, some oSpAlso, some oMpfTvc, some oMpfMo,
      some incPrh, some incLad, some ladCap, some ladAge =>
      if sz < 1 then errJson "household_size must be at least 1."
      else if ch ≥ sz then errJson "eligible_children must be less than household_size."
      else if sp && ch < 1 then errJson "single_parent household requires at least 1 eligible child."
      else if newInc < baseInc then errJson "new_monthly_income_cents must be >= base_monthly_income_cents."
      else if incPrh && d.toKey < prhMinDate.toKey then errJson "PRH 2026/27 gate is covered from 2026-04-01."
      else if incLad && d.toKey < ladMinDate.toKey then errJson "Legal Aid OLAS gate is covered from 2026-03-27."
      else
        let res := evalBenefitCliff {
          assessmentDate := d
          householdSize := sz
          eligibleChildren := ch
          workingHoursTenths := hrs
          householdAssetsCents := ass
          baseMonthlyIncomeCents := baseInc
          newMonthlyIncomeCents := newInc
          isSingleParent := sp
          receivingCssa := cssa
          includeOala := incOala
          oalaApplicantAge := oAge
          oalaMaritalStatus := oMar
          oalaBaseMonthlyIncomeCents := oBase.getD baseInc
          oalaNewMonthlyIncomeCents := oNew.getD newInc
          oalaGrossAssetsCents := oAss.getD ass
          oalaAnnuityLumpSumPremiumCents := oPrem
          oalaAnnuityMonthlyPayoutCents := oPay
          oalaAnnuitySurrenderValueCents := oSurr
          oalaSpouseAge := oSpAge
          oalaSpouseAlsoEligible := oSpAlso
          oalaSpouseUnder65MpfTvcAccruedCents := oMpfTvc
          oalaSpouseUnder65MandatoryMpfMonthlyCents := oMpfMo
          includePrhGate := incPrh
          includeLegalAidGate := incLad
          legalAidDisposableCapitalCents := ladCap.getD ass
          legalAidApplicantAge := ladAge
        }
        IO.println (cliffReceiptJson d res)
        return 0
    | _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _ =>
      errJson "Invalid cliff arguments."
  | _ => errJson "Expected 26 arguments for benefit-cliff-eval."

def cliCommands : List (String × (List String → IO UInt32)) := [
  ("oala-eval", runOalaCli),
  ("wfa-eval", runWfaCli),
  ("benefit-cliff-eval", runCliffCli)
]

end HKRules.Rules.Statutes.OalaWfaCliff
