/-
  HKRules.Rules.ImmD.NewCies2026
  Clean-room formalization of Hong Kong New Capital Investment Entrant Scheme (New CIES)
  2024-2026 Portfolio, Real-Estate Sub-Caps & Cap. 112 Schedule 16E FIHV Gates
  (mirroring `hk_rules_mcp/rules/new_cies_2026.py` and `facts/new_cies_2026.json`):
  - Five statutory effective-date regimes from 2024-03-01 through 2026-03-01+:
    * `2024-03-01_launch` (2024-03-01..2024-10-15): 24-month HK$30M own net-asset gate,
      residential real estate excluded, HK$10M non-residential aggregate real-estate cap,
      personal holding only
    * `2024-10-16_res_50m` (2024-10-16..2025-02-28): single residential property >= HK$50M
      counted up to HK$10M net-equity sub-cap inside HK$10M aggregate real-estate cap
    * `2025-03-01_6m_fihv` (2025-03-01..2025-09-16): 6-month net-asset window, family
      jointly-owned personal share included, and wholly-owned Cap. 112 Sch. 16E FIHV holding
      company permitted (>= 6 months incorporation age, >= 2 HK FTEs, >= HK$2M annual HK opex)
    * `2025-09-17_res_30m_re_15m` (2025-09-17..2026-02-28): residential price floor relaxed
      from HK$50M to HK$30M (HK$10M residential net-equity sub-cap preserved) and aggregate
      real-estate cap raised from HK$10M to HK$15M
    * `2026-03-01_fihv_zero_age` (>= 2026-03-01): 6-month FIHV minimum incorporation-age gate
      removed (0-month fresh FIHV permitted while preserving 100% ownership, >= 2 HK FTEs,
      and >= HK$2M annual HK opex substance gates)
  - Mandatory HK$3,000,000 dedicated CIES Investment Portfolio lock inside HK$30,000,000
    minimum permissible investment total
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.ImmD.NewCies2026

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Canonical rule identifier matching `RULE_ID` in `hk_rules_mcp/rules/new_cies_2026.py`. -/
def newCiesRuleId : String :=
  "investhk.new_cies.portfolio_gates"

/-- Canonical Tier 3 verification label emitted in Proof-Carrying JSON receipts. -/
def newCiesVerificationTier : String :=
  "tier3_lean4_proved"

/-- New CIES launch date (`2024-03-01`). -/
def newCiesLaunchDate : YMD :=
  { year := 2024, month := 3, day := 1 }

/-- Monotone integer date key `20240301` (`2024-03-01` scheme launch). -/
def cutoffLaunch2024_03_01Key : Nat :=
  20240301

/-- Monotone integer date key `20241016` (`2024-10-16` HK$50M residential property inclusion). -/
def cutoffRes50m2024_10_16Key : Nat :=
  20241016

/-- Monotone integer date key `20250301` (`2025-03-01` 6-month net-asset & FIHV enhancement). -/
def cutoff6mFihv2025_03_01Key : Nat :=
  20250301

/-- Monotone integer date key `20250917` (`2025-09-17` HK$30M residential floor & HK$15M RE cap). -/
def cutoffRes30mRe15m2025_09_17Key : Nat :=
  20250917

/-- Monotone integer date key `20260301` (`2026-03-01` zero-age FIHV relaxation). -/
def cutoffFihvZeroAge2026_03_01Key : Nat :=
  20260301

/-- Upper integer sanity bound (`10^18`) matching `MAX_SAFE_INT` in `hk_rules_mcp/rules/new_cies_2026.py`. -/
def maxSafeInt : Nat :=
  1_000_000_000_000_000_000

/-- Statutory minimum net-asset requirement (`HK$30,000,000 = 3,000,000,000` cents). -/
def netAssetsFloorCents : Cents :=
  3_000_000_000

/-- Statutory minimum permissible investment requirement (`HK$30,000,000 = 3,000,000,000` cents). -/
def permissibleInvestmentFloorCents : Cents :=
  3_000_000_000

/-- Mandatory dedicated CIES Investment Portfolio lock (`HK$3,000,000 = 300,000,000` cents). -/
def ciesPortfolioLockFloorCents : Cents :=
  300_000_000

/-- Cap. 112 Schedule 16E minimum qualifying full-time employees in Hong Kong (`2`). -/
def minFihvHkFullTimeEmployees : Nat :=
  2

/-- Cap. 112 Schedule 16E minimum annual operating expenditure in Hong Kong (`HK$2,000,000 = 200,000,000` cents). -/
def minFihvAnnualHkOpexCents : Cents :=
  200_000_000

/-- Investment holding vehicle mode (`personal` vs Cap. 112 Sch. 16E `fihv_holding_company`). -/
inductive HoldingMode where
  | personal
  | fihvHoldingCompany
  deriving Repr, DecidableEq

/-- Canonical wire slug for `HoldingMode`. -/
def HoldingMode.toSlug : HoldingMode → String
  | .personal => "personal"
  | .fihvHoldingCompany => "fihv_holding_company"

/-- Parse wire slug into `HoldingMode`. -/
def parseHoldingMode (s : String) : Option HoldingMode :=
  match s.trimAscii.toString with
  | "personal" => some .personal
  | "fihv_holding_company" => some .fihvHoldingCompany
  | _ => none

/-- The 5 effective-date regimes in `facts/new_cies_2026.json`. -/
inductive NewCiesRegime where
  | launch2024_03_01
  | res50m2024_10_16
  | sixMonthsFihv2025_03_01
  | res30mRe15m2025_09_17
  | fihvZeroAge2026_03_01
  deriving Repr, DecidableEq

/-- Canonical wire slug matching `regime_id` in `facts/new_cies_2026.json`. -/
def NewCiesRegime.toSlug : NewCiesRegime → String
  | .launch2024_03_01 => "2024-03-01_launch"
  | .res50m2024_10_16 => "2024-10-16_res_50m"
  | .sixMonthsFihv2025_03_01 => "2025-03-01_6m_fihv"
  | .res30mRe15m2025_09_17 => "2025-09-17_res_30m_re_15m"
  | .fihvZeroAge2026_03_01 => "2026-03-01_fihv_zero_age"

/-- Ordered FIHV holding-company failure reason codes matching `eval_new_cies`. -/
inductive FihvFailureReason where
  | notPermittedBefore2025_03_01
  | notWhollyOwned
  | incorporationUnder6Months
  | insufficientHkFullTimeEmployees
  | insufficientAnnualHkOpex
  deriving Repr, DecidableEq

/-- Canonical wire slug for `FihvFailureReason`. -/
def FihvFailureReason.toSlug : FihvFailureReason → String
  | .notPermittedBefore2025_03_01 => "fihv_not_permitted_before_2025_03_01"
  | .notWhollyOwned => "fihv_not_wholly_owned"
  | .incorporationUnder6Months => "fihv_incorporation_under_6_months"
  | .insufficientHkFullTimeEmployees => "fihv_insufficient_hk_full_time_employees"
  | .insufficientAnnualHkOpex => "fihv_insufficient_annual_hk_opex"

/-- Statutory regime parameter row mirroring `regimes` entries in `facts/new_cies_2026.json`. -/
structure RegimeConfig where
  regime : NewCiesRegime
  requiredNetAssetMonths : Nat
  includeFamilyJointPersonalShare : Bool
  residentialPriceFloorCents : Option Cents
  residentialEquitySubcapCents : Cents
  aggregateRealEstateCapCents : Cents
  fihvAllowed : Bool
  minFihvIncorporationMonths : Option Nat
  deriving Repr

/-- Route `appDate` (`appDate.toKey >= 20240301`) to its active `NewCiesRegime`. -/
def selectNewCiesRegime (appDate : YMD) : NewCiesRegime :=
  if appDate.toKey < 20241016 then
    .launch2024_03_01
  else if appDate.toKey < 20250301 then
    .res50m2024_10_16
  else if appDate.toKey < 20250917 then
    .sixMonthsFihv2025_03_01
  else if appDate.toKey < 20260301 then
    .res30mRe15m2025_09_17
  else
    .fihvZeroAge2026_03_01

/-- Exact statutory parameters for each of the 5 New CIES regimes (`facts/new_cies_2026.json`). -/
def regimeConfig : NewCiesRegime → RegimeConfig
  | .launch2024_03_01 => {
      regime := .launch2024_03_01
      requiredNetAssetMonths := 24
      includeFamilyJointPersonalShare := false
      residentialPriceFloorCents := none
      residentialEquitySubcapCents := 0
      aggregateRealEstateCapCents := 1_000_000_000
      fihvAllowed := false
      minFihvIncorporationMonths := none
    }
  | .res50m2024_10_16 => {
      regime := .res50m2024_10_16
      requiredNetAssetMonths := 24
      includeFamilyJointPersonalShare := false
      residentialPriceFloorCents := some 5_000_000_000
      residentialEquitySubcapCents := 1_000_000_000
      aggregateRealEstateCapCents := 1_000_000_000
      fihvAllowed := false
      minFihvIncorporationMonths := none
    }
  | .sixMonthsFihv2025_03_01 => {
      regime := .sixMonthsFihv2025_03_01
      requiredNetAssetMonths := 6
      includeFamilyJointPersonalShare := true
      residentialPriceFloorCents := some 5_000_000_000
      residentialEquitySubcapCents := 1_000_000_000
      aggregateRealEstateCapCents := 1_000_000_000
      fihvAllowed := true
      minFihvIncorporationMonths := some 6
    }
  | .res30mRe15m2025_09_17 => {
      regime := .res30mRe15m2025_09_17
      requiredNetAssetMonths := 6
      includeFamilyJointPersonalShare := true
      residentialPriceFloorCents := some 3_000_000_000
      residentialEquitySubcapCents := 1_000_000_000
      aggregateRealEstateCapCents := 1_500_000_000
      fihvAllowed := true
      minFihvIncorporationMonths := some 6
    }
  | .fihvZeroAge2026_03_01 => {
      regime := .fihvZeroAge2026_03_01
      requiredNetAssetMonths := 6
      includeFamilyJointPersonalShare := true
      residentialPriceFloorCents := some 3_000_000_000
      residentialEquitySubcapCents := 1_000_000_000
      aggregateRealEstateCapCents := 1_500_000_000
      fihvAllowed := true
      minFihvIncorporationMonths := some 0
    }

/-- Structured input mirroring `eval_new_cies` in `hk_rules_mcp/rules/new_cies_2026.py`. -/
structure NewCiesInput where
  appDate : YMD
  ownNetAssetsCents : Cents
  familyJointNetAssetsCents : Cents := 0
  netAssetsHoldingMonths : Nat
  permissibleFinancialExclCiesCents : Cents
  ciesPortfolioCents : Cents
  residentialPriceCents : Cents := 0
  residentialMortgageCents : Cents := 0
  nonResidentialNetEquityCents : Cents := 0
  holdingMode : HoldingMode := .personal
  fihvWhollyOwned : Bool := true
  fihvIncorporationMonths : Nat := 0
  fihvHkFullTimeEmployees : Nat := 0
  fihvAnnualHkOpexCents : Cents := 0
  deriving Repr

/-- Structured output receipt mirroring `eval_new_cies` in `hk_rules_mcp/rules/new_cies_2026.py`. -/
structure NewCiesResult where
  appDate : YMD
  holdingMode : HoldingMode
  regime : NewCiesRegime
  regimeApplied : String
  requiredNetAssetMonths : Nat
  countedNetAssetsCents : Cents
  netAssetGatePass : Bool
  residentialPriceFloorCents : Option Cents
  countedResidentialEquityCents : Cents
  countedNonResidentialEquityCents : Cents
  countedTotalRealEstateCents : Cents
  totalCountedInvestmentCents : Cents
  ciesPortfolio3mLockPass : Bool
  investment30mGatePass : Bool
  holdingVehiclePass : Bool
  holdingVehicleFailureReason : Option String
  eligible : Bool
  deriving Repr

/-- Evaluate the holding-vehicle gate and deterministic failure-reason precedence chain. -/
def evalHoldingVehicleGate
    (cfg : RegimeConfig)
    (mode : HoldingMode)
    (whollyOwned : Bool)
    (fihvMonths : Nat)
    (fihvFtes : Nat)
    (fihvOpex : Cents) : Bool × Option FihvFailureReason :=
  match mode with
  | .personal => (true, none)
  | .fihvHoldingCompany =>
    if !cfg.fihvAllowed then
      (false, some .notPermittedBefore2025_03_01)
    else if !whollyOwned then
      (false, some .notWhollyOwned)
    else if
      match cfg.minFihvIncorporationMonths with
      | some minM => decide (minM > 0) && decide (fihvMonths < minM)
      | none => false
    then
      (false, some .incorporationUnder6Months)
    else if decide (fihvFtes < 2) then
      (false, some .insufficientHkFullTimeEmployees)
    else if decide (fihvOpex < 200_000_000) then
      (false, some .insufficientAnnualHkOpex)
    else
      (true, none)

/--
  Deterministic New CIES net-asset, investment, real-estate sub-cap, and FIHV evaluator
  mirroring `eval_new_cies` in `hk_rules_mcp/rules/new_cies_2026.py`.
-/
def evalNewCies (inp : NewCiesInput) : NewCiesResult :=
  let reg := selectNewCiesRegime inp.appDate
  let cfg := regimeConfig reg
  let countedNetAssets :=
    if cfg.includeFamilyJointPersonalShare then
      inp.ownNetAssetsCents + inp.familyJointNetAssetsCents
    else
      inp.ownNetAssetsCents
  let netAssetGatePass :=
    decide (inp.netAssetsHoldingMonths ≥ cfg.requiredNetAssetMonths) &&
      decide (countedNetAssets ≥ 3_000_000_000)
  let countedResEquity :=
    match cfg.residentialPriceFloorCents with
    | some floorCents =>
      if decide (inp.residentialPriceCents ≥ floorCents) then
        Nat.min (inp.residentialPriceCents - inp.residentialMortgageCents) cfg.residentialEquitySubcapCents
      else
        0
    | none => 0
  let remainingReRoom := cfg.aggregateRealEstateCapCents - countedResEquity
  let countedNonResEquity := Nat.min inp.nonResidentialNetEquityCents remainingReRoom
  let countedTotalRe := countedResEquity + countedNonResEquity
  let totalCountedInv :=
    inp.permissibleFinancialExclCiesCents + inp.ciesPortfolioCents + countedTotalRe
  let ciesLockPass := decide (inp.ciesPortfolioCents ≥ 300_000_000)
  let inv30mPass := decide (totalCountedInv ≥ 3_000_000_000)
  let (hvPass, hvReasonOpt) :=
    evalHoldingVehicleGate
      cfg
      inp.holdingMode
      inp.fihvWhollyOwned
      inp.fihvIncorporationMonths
      inp.fihvHkFullTimeEmployees
      inp.fihvAnnualHkOpexCents
  let hvReasonStr := hvReasonOpt.map FihvFailureReason.toSlug
  let eligible := netAssetGatePass && ciesLockPass && inv30mPass && hvPass
  {
    appDate := inp.appDate
    holdingMode := inp.holdingMode
    regime := reg
    regimeApplied := reg.toSlug
    requiredNetAssetMonths := cfg.requiredNetAssetMonths
    countedNetAssetsCents := countedNetAssets
    netAssetGatePass := netAssetGatePass
    residentialPriceFloorCents := cfg.residentialPriceFloorCents
    countedResidentialEquityCents := countedResEquity
    countedNonResidentialEquityCents := countedNonResEquity
    countedTotalRealEstateCents := countedTotalRe
    totalCountedInvestmentCents := totalCountedInv
    ciesPortfolio3mLockPass := ciesLockPass
    investment30mGatePass := inv30mPass
    holdingVehiclePass := hvPass
    holdingVehicleFailureReason := hvReasonStr
    eligible := eligible
  }

/-- Boolean Gregorian calendar validity check (`1900..2100`). -/
private def isValidCalendarYmd (d : YMD) : Bool :=
  decide
    (1900 ≤ d.year ∧ d.year ≤ 2100 ∧
      1 ≤ d.month ∧ d.month ≤ 12 ∧
      1 ≤ d.day ∧ d.day ≤ daysInMonth d.year d.month)

/-- Validate input bounds and launch date (`>= 2024-03-01` and `0..10^18`). -/
def validateNewCiesInput (inp : NewCiesInput) : Except String Unit :=
  if !isValidCalendarYmd inp.appDate then
    .error s!"Invalid application_date: {inp.appDate.toISO}"
  else if decide (inp.appDate.toKey < 20240301) then
    .error "application_date must be >= 2024-03-01 (New CIES launched on 1 March 2024)."
  else if inp.ownNetAssetsCents > maxSafeInt ||
      inp.familyJointNetAssetsCents > maxSafeInt ||
      inp.netAssetsHoldingMonths > maxSafeInt ||
      inp.permissibleFinancialExclCiesCents > maxSafeInt ||
      inp.ciesPortfolioCents > maxSafeInt ||
      inp.residentialPriceCents > maxSafeInt ||
      inp.residentialMortgageCents > maxSafeInt ||
      inp.nonResidentialNetEquityCents > maxSafeInt ||
      inp.fihvIncorporationMonths > maxSafeInt ||
      inp.fihvHkFullTimeEmployees > maxSafeInt ||
      inp.fihvAnnualHkOpexCents > maxSafeInt then
    .error "New CIES numeric field out of range (0..1000000000000000000)."
  else
    .ok ()

/-! ## Private Helper Lemmas -/

private theorem reg_of_lt_20241016 (d : YMD) (h1 : d.toKey < 20241016) :
    selectNewCiesRegime d = .launch2024_03_01 := by
  unfold selectNewCiesRegime
  simp only [h1, ↓reduceIte]

private theorem reg_of_20241016_to_20250301
    (d : YMD) (hNot1 : ¬ d.toKey < 20241016) (h2 : d.toKey < 20250301) :
    selectNewCiesRegime d = .res50m2024_10_16 := by
  unfold selectNewCiesRegime
  simp only [hNot1, h2, ↓reduceIte]

private theorem reg_of_20250301_to_20250917
    (d : YMD) (h2 : 20250301 ≤ d.toKey) (h3 : d.toKey < 20250917) :
    selectNewCiesRegime d = .sixMonthsFihv2025_03_01 := by
  have hNot1 : ¬ d.toKey < 20241016 :=
    Nat.not_lt.mpr (Nat.le_trans (Nat.le_add_right 20241016 9285) h2)
  have hNot2 : ¬ d.toKey < 20250301 := Nat.not_lt.mpr h2
  unfold selectNewCiesRegime
  simp only [hNot1, hNot2, h3, ↓reduceIte]

private theorem reg_of_20250917_to_20260301
    (d : YMD) (h3 : 20250917 ≤ d.toKey) (h4 : d.toKey < 20260301) :
    selectNewCiesRegime d = .res30mRe15m2025_09_17 := by
  have hNot1 : ¬ d.toKey < 20241016 :=
    Nat.not_lt.mpr (Nat.le_trans (Nat.le_add_right 20241016 9901) h3)
  have hNot2 : ¬ d.toKey < 20250301 :=
    Nat.not_lt.mpr (Nat.le_trans (Nat.le_add_right 20250301 616) h3)
  have hNot3 : ¬ d.toKey < 20250917 := Nat.not_lt.mpr h3
  unfold selectNewCiesRegime
  simp only [hNot1, hNot2, hNot3, h4, ↓reduceIte]

private theorem reg_of_ge_20260301
    (d : YMD) (h4 : 20260301 ≤ d.toKey) :
    selectNewCiesRegime d = .fihvZeroAge2026_03_01 := by
  have hNot1 : ¬ d.toKey < 20241016 :=
    Nat.not_lt.mpr (Nat.le_trans (Nat.le_add_right 20241016 19285) h4)
  have hNot2 : ¬ d.toKey < 20250301 :=
    Nat.not_lt.mpr (Nat.le_trans (Nat.le_add_right 20250301 10000) h4)
  have hNot3 : ¬ d.toKey < 20250917 :=
    Nat.not_lt.mpr (Nat.le_trans (Nat.le_add_right 20250917 9384) h4)
  have hNot4 : ¬ d.toKey < 20260301 := Nat.not_lt.mpr h4
  unfold selectNewCiesRegime
  simp only [hNot1, hNot2, hNot3, hNot4, ↓reduceIte]

private theorem res_plus_clamped_nonres_le_agg
    (resEq nonRes aggCap : Nat)
    (hRes : resEq ≤ aggCap) :
    resEq + Nat.min nonRes (aggCap - resEq) ≤ aggCap := by
  have h1 : resEq + Nat.min nonRes (aggCap - resEq) ≤ resEq + (aggCap - resEq) :=
    Nat.add_le_add_left (Nat.min_le_right nonRes (aggCap - resEq)) resEq
  rw [Nat.add_sub_of_le hRes] at h1
  exact h1

private theorem counted_res_le_subcap
    (floorOpt : Option Nat) (price mort subcap : Nat) :
    (match floorOpt with
    | some floorCents =>
      if decide (price ≥ floorCents) then
        Nat.min (price - mort) subcap
      else
        0
    | none => 0) ≤ subcap := by
  cases floorOpt with
  | none => exact Nat.zero_le subcap
  | some floorCents =>
    dsimp
    split
    · exact Nat.min_le_right _ _
    · exact Nat.zero_le subcap

private theorem subcap_le_10m (reg : NewCiesRegime) :
    (regimeConfig reg).residentialEquitySubcapCents ≤ 1_000_000_000 := by
  cases reg
  · exact Nat.zero_le _
  · exact Nat.le_refl _
  · exact Nat.le_refl _
  · exact Nat.le_refl _
  · exact Nat.le_refl _

private theorem subcap_le_agg_cap (reg : NewCiesRegime) :
    (regimeConfig reg).residentialEquitySubcapCents ≤
      (regimeConfig reg).aggregateRealEstateCapCents := by
  cases reg
  · exact Nat.zero_le _
  · exact Nat.le_refl _
  · exact Nat.le_refl _
  · exact Nat.le_add_right 1_000_000_000 500_000_000
  · exact Nat.le_add_right 1_000_000_000 500_000_000

private theorem fihv_gate_6m_iff
    (cfg : RegimeConfig)
    (hAllow : cfg.fihvAllowed = true)
    (hMin6 : cfg.minFihvIncorporationMonths = some 6)
    (wo : Bool) (months ftes opex : Nat) :
    (evalHoldingVehicleGate cfg .fihvHoldingCompany wo months ftes opex).1 = true ↔
      wo = true ∧ months ≥ 6 ∧ ftes ≥ 2 ∧ opex ≥ 200_000_000 := by
  unfold evalHoldingVehicleGate
  simp only [hAllow, hMin6]
  cases wo with
  | false =>
    simp
  | true =>
    by_cases hm : months < 6
    · have hmDec : decide (months < 6) = true := decide_eq_true hm
      rw [hmDec]
      constructor
      · intro h
        simp at h
      · rintro ⟨_, hGe, _, _⟩
        exact absurd hGe (Nat.not_le_of_gt hm)
    · have hmDec : decide (months < 6) = false := decide_eq_false hm
      have hmGe : months ≥ 6 := Nat.le_of_not_lt hm
      rw [hmDec]
      by_cases hf : ftes < 2
      · have hfDec : decide (ftes < 2) = true := decide_eq_true hf
        rw [hfDec]
        constructor
        · intro h
          simp at h
        · rintro ⟨_, _, hFteGe, _⟩
          exact absurd hFteGe (Nat.not_le_of_gt hf)
      · have hfDec : decide (ftes < 2) = false := decide_eq_false hf
        have hfGe : ftes ≥ 2 := Nat.le_of_not_lt hf
        rw [hfDec]
        by_cases ho : opex < 200_000_000
        · have hoDec : decide (opex < 200_000_000) = true := decide_eq_true ho
          rw [hoDec]
          constructor
          · intro h
            simp at h
          · rintro ⟨_, _, _, hOpexGe⟩
            exact absurd hOpexGe (Nat.not_le_of_gt ho)
        · have hoDec : decide (opex < 200_000_000) = false := decide_eq_false ho
          have hoGe : opex ≥ 200_000_000 := Nat.le_of_not_lt ho
          rw [hoDec]
          simp [hmGe, hfGe, hoGe]

private theorem fihv_gate_0m_iff
    (cfg : RegimeConfig)
    (hAllow : cfg.fihvAllowed = true)
    (hMin0 : cfg.minFihvIncorporationMonths = some 0)
    (wo : Bool) (months ftes opex : Nat) :
    (evalHoldingVehicleGate cfg .fihvHoldingCompany wo months ftes opex).1 = true ↔
      wo = true ∧ ftes ≥ 2 ∧ opex ≥ 200_000_000 := by
  unfold evalHoldingVehicleGate
  simp only [hAllow, hMin0]
  cases wo with
  | false =>
    simp
  | true =>
    by_cases hf : ftes < 2
    · have hfDec : decide (ftes < 2) = true := decide_eq_true hf
      rw [hfDec]
      constructor
      · intro h
        simp at h
      · rintro ⟨_, hFteGe, _⟩
        exact absurd hFteGe (Nat.not_le_of_gt hf)
    · have hfDec : decide (ftes < 2) = false := decide_eq_false hf
      have hfGe : ftes ≥ 2 := Nat.le_of_not_lt hf
      rw [hfDec]
      by_cases ho : opex < 200_000_000
      · have hoDec : decide (opex < 200_000_000) = true := decide_eq_true ho
        rw [hoDec]
        constructor
        · intro h
          simp at h
        · rintro ⟨_, _, hOpexGe⟩
          exact absurd hOpexGe (Nat.not_le_of_gt ho)
      · have hoDec : decide (opex < 200_000_000) = false := decide_eq_false ho
        have hoGe : opex ≥ 200_000_000 := Nat.le_of_not_lt ho
        rw [hoDec]
        simp [hfGe, hoGe]

/-! ## Public Exported Statutory Theorems (Exact 5) -/

/--
  Theorem 1 (`five_regime_date_partition_and_2025_03_01_net_asset_relaxation`):
  Before `2025-03-01`, New CIES requires a `24`-month net-asset holding period and counts
  only the applicant's own net assets (`ownNetAssetsCents`); from `2025-03-01` onward,
  the required holding window drops to `6` months and includes the applicant's personal share
  of net assets jointly owned with family members (`ownNetAssetsCents + familyJointNetAssetsCents`).
-/
theorem five_regime_date_partition_and_2025_03_01_net_asset_relaxation
    (inp : NewCiesInput)
    (_hLaunch : inp.appDate.toKey ≥ 20240301) :
    (inp.appDate.toKey < 20250301 →
      (evalNewCies inp).requiredNetAssetMonths = 24 ∧
        (evalNewCies inp).countedNetAssetsCents = inp.ownNetAssetsCents) ∧
    (inp.appDate.toKey ≥ 20250301 →
      (evalNewCies inp).requiredNetAssetMonths = 6 ∧
        (evalNewCies inp).countedNetAssetsCents =
          inp.ownNetAssetsCents + inp.familyJointNetAssetsCents) := by
  constructor
  · intro hPre
    dsimp only [evalNewCies]
    by_cases h1 : inp.appDate.toKey < 20241016
    · rw [reg_of_lt_20241016 inp.appDate h1]
      exact ⟨rfl, rfl⟩
    · rw [reg_of_20241016_to_20250301 inp.appDate h1 hPre]
      exact ⟨rfl, rfl⟩
  · intro hPost
    dsimp only [evalNewCies]
    by_cases h3 : inp.appDate.toKey < 20250917
    · rw [reg_of_20250301_to_20250917 inp.appDate hPost h3]
      exact ⟨rfl, rfl⟩
    · by_cases h4 : inp.appDate.toKey < 20260301
      · rw [reg_of_20250917_to_20260301 inp.appDate (Nat.le_of_not_lt h3) h4]
        exact ⟨rfl, rfl⟩
      · rw [reg_of_ge_20260301 inp.appDate (Nat.le_of_not_lt h4)]
        exact ⟨rfl, rfl⟩

/--
  Theorem 2 (`mandatory_3m_cies_portfolio_lock_strictly_required`):
  Passing the dedicated CIES Investment Portfolio gate is equivalent to allocating at least
  `HK$3,000,000` (`300,000,000` cents), and any allocation below `300,000,000` cents renders
  the application ineligible regardless of total equities or real estate.
-/
theorem mandatory_3m_cies_portfolio_lock_strictly_required
    (inp : NewCiesInput) :
    ((evalNewCies inp).ciesPortfolio3mLockPass = true ↔ inp.ciesPortfolioCents ≥ 300_000_000) ∧
      (inp.ciesPortfolioCents < 300_000_000 → (evalNewCies inp).eligible = false) := by
  constructor
  · dsimp only [evalNewCies]
    exact decide_eq_true_iff
  · intro hLt
    have hDecFalse : decide (inp.ciesPortfolioCents ≥ 300_000_000) = false :=
      decide_eq_false (Nat.not_le.mpr hLt)
    dsimp only [evalNewCies]
    rw [hDecFalse]
    simp only [Bool.and_false, Bool.false_and]

/--
  Theorem 3 (`real_estate_residential_10m_subcap_and_10m_15m_aggregate_ceiling`):
  Counted real estate decomposes into residential plus non-residential equity, counted
  residential equity never exceeds `HK$10,000,000` (`1,000,000,000` cents), and counted
  aggregate real estate is bounded by `HK$10,000,000` (`1,000,000,000` cents) before
  `2025-09-17` and `HK$15,000,000` (`1,500,000,000` cents) from `2025-09-17` onward.
-/
theorem real_estate_residential_10m_subcap_and_10m_15m_aggregate_ceiling
    (inp : NewCiesInput)
    (_hLaunch : inp.appDate.toKey ≥ 20240301) :
    let r := evalNewCies inp
    r.countedTotalRealEstateCents =
        r.countedResidentialEquityCents + r.countedNonResidentialEquityCents ∧
      r.countedResidentialEquityCents ≤ 1_000_000_000 ∧
      (inp.appDate.toKey < 20250917 → r.countedTotalRealEstateCents ≤ 1_000_000_000) ∧
      (inp.appDate.toKey ≥ 20250917 → r.countedTotalRealEstateCents ≤ 1_500_000_000) := by
  dsimp only
  have hResLeSub :
      (evalNewCies inp).countedResidentialEquityCents ≤
        (regimeConfig (selectNewCiesRegime inp.appDate)).residentialEquitySubcapCents := by
    dsimp only [evalNewCies]
    exact counted_res_le_subcap _ _ _ _
  have hResLe10m :
      (evalNewCies inp).countedResidentialEquityCents ≤ 1_000_000_000 :=
    Nat.le_trans hResLeSub (subcap_le_10m (selectNewCiesRegime inp.appDate))
  have hResLeAgg :
      (evalNewCies inp).countedResidentialEquityCents ≤
        (regimeConfig (selectNewCiesRegime inp.appDate)).aggregateRealEstateCapCents :=
    Nat.le_trans hResLeSub (subcap_le_agg_cap (selectNewCiesRegime inp.appDate))
  have hTotLeAgg :
      (evalNewCies inp).countedTotalRealEstateCents ≤
        (regimeConfig (selectNewCiesRegime inp.appDate)).aggregateRealEstateCapCents := by
    change
      (evalNewCies inp).countedResidentialEquityCents +
        Nat.min inp.nonResidentialNetEquityCents
          ((regimeConfig (selectNewCiesRegime inp.appDate)).aggregateRealEstateCapCents -
            (evalNewCies inp).countedResidentialEquityCents) ≤
        (regimeConfig (selectNewCiesRegime inp.appDate)).aggregateRealEstateCapCents
    exact res_plus_clamped_nonres_le_agg _ _ _ hResLeAgg
  refine ⟨rfl, hResLe10m, ?_, ?_⟩
  · intro hPre
    by_cases h1 : inp.appDate.toKey < 20241016
    · rw [reg_of_lt_20241016 inp.appDate h1] at hTotLeAgg
      exact hTotLeAgg
    · by_cases h2 : inp.appDate.toKey < 20250301
      · rw [reg_of_20241016_to_20250301 inp.appDate h1 h2] at hTotLeAgg
        exact hTotLeAgg
      · rw [reg_of_20250301_to_20250917 inp.appDate (Nat.le_of_not_lt h2) hPre] at hTotLeAgg
        exact hTotLeAgg
  · intro hPost
    by_cases h4 : inp.appDate.toKey < 20260301
    · rw [reg_of_20250917_to_20260301 inp.appDate hPost h4] at hTotLeAgg
      exact hTotLeAgg
    · rw [reg_of_ge_20260301 inp.appDate (Nat.le_of_not_lt h4)] at hTotLeAgg
      exact hTotLeAgg

/--
  Theorem 4 (`residential_price_floor_50m_to_30m_relaxation_monotone`):
  Single residential property counts `0` toward New CIES before `2024-10-16`, counts `0`
  during `2024-10-16..2025-09-16` whenever transaction price is below `HK$50,000,000`
  (`5,000,000,000` cents), and counts `0` from `2025-09-17` onward whenever transaction price
  is below `HK$30,000,000` (`3,000,000,000` cents).
-/
theorem residential_price_floor_50m_to_30m_relaxation_monotone
    (inp : NewCiesInput)
    (_hLaunch : inp.appDate.toKey ≥ 20240301) :
    (inp.appDate.toKey < 20241016 →
      (evalNewCies inp).countedResidentialEquityCents = 0) ∧
    (20241016 ≤ inp.appDate.toKey ∧ inp.appDate.toKey < 20250917 ∧
        inp.residentialPriceCents < 5_000_000_000 →
      (evalNewCies inp).countedResidentialEquityCents = 0) ∧
    (inp.appDate.toKey ≥ 20250917 ∧ inp.residentialPriceCents < 3_000_000_000 →
      (evalNewCies inp).countedResidentialEquityCents = 0) := by
  refine ⟨?_, ?_, ?_⟩
  · intro hPre
    dsimp only [evalNewCies]
    rw [reg_of_lt_20241016 inp.appDate hPre]
    rfl
  · rintro ⟨hGe, hLt, hPriceLt⟩
    have hPriceDec : decide (inp.residentialPriceCents ≥ 5_000_000_000) = false :=
      decide_eq_false (Nat.not_le.mpr hPriceLt)
    dsimp only [evalNewCies]
    by_cases h2 : inp.appDate.toKey < 20250301
    · rw [reg_of_20241016_to_20250301 inp.appDate (Nat.not_lt.mpr hGe) h2]
      dsimp only [regimeConfig]
      rw [hPriceDec]
      rfl
    · rw [reg_of_20250301_to_20250917 inp.appDate (Nat.le_of_not_lt h2) hLt]
      dsimp only [regimeConfig]
      rw [hPriceDec]
      rfl
  · rintro ⟨hGe, hPriceLt⟩
    have hPriceDec : decide (inp.residentialPriceCents ≥ 3_000_000_000) = false :=
      decide_eq_false (Nat.not_le.mpr hPriceLt)
    dsimp only [evalNewCies]
    by_cases h4 : inp.appDate.toKey < 20260301
    · rw [reg_of_20250917_to_20260301 inp.appDate hGe h4]
      dsimp only [regimeConfig]
      rw [hPriceDec]
      rfl
    · rw [reg_of_ge_20260301 inp.appDate (Nat.le_of_not_lt h4)]
      dsimp only [regimeConfig]
      rw [hPriceDec]
      rfl

/--
  Theorem 5 (`fihv_2026_03_01_zero_age_relaxation_preserves_2fte_2m_opex_substance`):
  For `holdingMode = .fihvHoldingCompany`, FIHV holding fails before `2025-03-01`;
  during `2025-03-01..2026-02-28` passes iff 100% applicant-owned, `>= 6` months old,
  `>= 2` Hong Kong full-time employees, and `>= HK$2,000,000` (`200,000,000` cents) annual
  Hong Kong operating expenditure; and from `2026-03-01` onward drops the 6-month minimum
  incorporation-age gate while preserving 100% ownership, `>= 2` FTEs, and `>= HK$2M` opex.
-/
theorem fihv_2026_03_01_zero_age_relaxation_preserves_2fte_2m_opex_substance
    (inp : NewCiesInput)
    (_hLaunch : inp.appDate.toKey ≥ 20240301)
    (hFihv : inp.holdingMode = .fihvHoldingCompany) :
    (inp.appDate.toKey < 20250301 →
      (evalNewCies inp).holdingVehiclePass = false) ∧
    (20250301 ≤ inp.appDate.toKey ∧ inp.appDate.toKey < 20260301 →
      ((evalNewCies inp).holdingVehiclePass = true ↔
        inp.fihvWhollyOwned = true ∧
          inp.fihvIncorporationMonths ≥ 6 ∧
          inp.fihvHkFullTimeEmployees ≥ 2 ∧
          inp.fihvAnnualHkOpexCents ≥ 200_000_000)) ∧
    (inp.appDate.toKey ≥ 20260301 →
      ((evalNewCies inp).holdingVehiclePass = true ↔
        inp.fihvWhollyOwned = true ∧
          inp.fihvHkFullTimeEmployees ≥ 2 ∧
          inp.fihvAnnualHkOpexCents ≥ 200_000_000)) := by
  refine ⟨?_, ?_, ?_⟩
  · intro hPre
    dsimp only [evalNewCies]
    rw [hFihv]
    by_cases h1 : inp.appDate.toKey < 20241016
    · rw [reg_of_lt_20241016 inp.appDate h1]
      rfl
    · rw [reg_of_20241016_to_20250301 inp.appDate h1 hPre]
      rfl
  · rintro ⟨hGe, hLt⟩
    dsimp only [evalNewCies]
    rw [hFihv]
    by_cases h3 : inp.appDate.toKey < 20250917
    · rw [reg_of_20250301_to_20250917 inp.appDate hGe h3]
      exact fihv_gate_6m_iff _ rfl rfl
        inp.fihvWhollyOwned inp.fihvIncorporationMonths
        inp.fihvHkFullTimeEmployees inp.fihvAnnualHkOpexCents
    · rw [reg_of_20250917_to_20260301 inp.appDate (Nat.le_of_not_lt h3) hLt]
      exact fihv_gate_6m_iff _ rfl rfl
        inp.fihvWhollyOwned inp.fihvIncorporationMonths
        inp.fihvHkFullTimeEmployees inp.fihvAnnualHkOpexCents
  · intro hGe
    dsimp only [evalNewCies]
    rw [hFihv, reg_of_ge_20260301 inp.appDate hGe]
    exact fihv_gate_0m_iff _ rfl rfl
      inp.fihvWhollyOwned inp.fihvIncorporationMonths
      inp.fihvHkFullTimeEmployees inp.fihvAnnualHkOpexCents

/-! ## CLI & Proof-Carrying JSON Receipt Serializer -/

/-- Canonical list of the 5 exported Tier 3 Lean theorem names for `hk_new_cies_eval`. -/
def newCiesLeanTheorems : List String := [
  "HKRules.Rules.ImmD.NewCies2026.five_regime_date_partition_and_2025_03_01_net_asset_relaxation",
  "HKRules.Rules.ImmD.NewCies2026.mandatory_3m_cies_portfolio_lock_strictly_required",
  "HKRules.Rules.ImmD.NewCies2026.real_estate_residential_10m_subcap_and_10m_15m_aggregate_ceiling",
  "HKRules.Rules.ImmD.NewCies2026.residential_price_floor_50m_to_30m_relaxation_monotone",
  "HKRules.Rules.ImmD.NewCies2026.fihv_2026_03_01_zero_age_relaxation_preserves_2fte_2m_opex_substance"
]

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def parseBoundedNatCli (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n =>
    if n ≤ maxSafeInt then
      .ok n
    else
      .error s!"Field '{label}' out of range (0..{maxSafeInt})."
  | none =>
    .error s!"Invalid non-negative integer for {label}: {s}"

private def parseIsoDateCli (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseBool01Cli (label s : String) : Except String Bool :=
  match s.trimAscii.toString with
  | "1" => .ok true
  | "0" => .ok false
  | _ => .error s!"Invalid 0/1 boolean flag for {label}: {s}"

/-- Serialize a `NewCiesResult` into its canonical Proof-Carrying JSON receipt. -/
def renderNewCiesJsonReceipt (r : NewCiesResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr newCiesRuleId),
    ("verification_tier", jStr newCiesVerificationTier),
    ("application_date", jStr r.appDate.toISO),
    ("holding_mode", jStr r.holdingMode.toSlug),
    ("regime_applied", jStr r.regimeApplied),
    ("required_net_asset_months", jNat r.requiredNetAssetMonths),
    ("counted_net_assets_cents", jNat r.countedNetAssetsCents),
    ("net_asset_gate_pass", jBool r.netAssetGatePass),
    ("residential_price_floor_cents", jOptNat r.residentialPriceFloorCents),
    ("counted_residential_equity_cents", jNat r.countedResidentialEquityCents),
    ("counted_non_residential_equity_cents", jNat r.countedNonResidentialEquityCents),
    ("counted_total_real_estate_cents", jNat r.countedTotalRealEstateCents),
    ("total_counted_investment_cents", jNat r.totalCountedInvestmentCents),
    ("cies_portfolio_3m_lock_pass", jBool r.ciesPortfolio3mLockPass),
    ("investment_30m_gate_pass", jBool r.investment30mGatePass),
    ("holding_vehicle_pass", jBool r.holdingVehiclePass),
    ("holding_vehicle_failure_reason", jOptStr r.holdingVehicleFailureReason),
    ("eligible", jBool r.eligible),
    ("lean_theorems", jArr (newCiesLeanTheorems.map jStr))
  ]

/--
  CLI evaluator for Hong Kong New CIES 2024-2026 portfolio, real-estate sub-caps, and FIHV gates,
  where `whollyOwnedStr` is `"0"` or `"1"`.
-/
def evalNewCiesCli
    (appDateIso holdingModeStr whollyOwnedStr ownNetStr famJointStr holdMonthsStr
      finExclStr ciesPortStr resPriceStr resMortStr nonResEqStr fihvMonthsStr
      fihvFtesStr fihvOpexStr : String) :
    Except String String := do
  let appDate ← parseIsoDateCli "application_date" appDateIso
  let holdingMode ←
    match parseHoldingMode holdingModeStr with
    | some m => .ok m
    | none => .error s!"Unsupported holding_mode: {holdingModeStr}"
  let whollyOwned ← parseBool01Cli "fihv_wholly_owned_by_applicant" whollyOwnedStr
  let ownNet ← parseBoundedNatCli "own_net_assets_cents" ownNetStr
  let famJoint ← parseBoundedNatCli "family_joint_personal_share_net_assets_cents" famJointStr
  let holdMonths ← parseBoundedNatCli "net_assets_holding_months" holdMonthsStr
  let finExcl ← parseBoundedNatCli "permissible_financial_assets_excl_cies_portfolio_cents" finExclStr
  let ciesPort ← parseBoundedNatCli "cies_portfolio_cents" ciesPortStr
  let resPrice ← parseBoundedNatCli "residential_property_price_cents" resPriceStr
  let resMort ← parseBoundedNatCli "residential_mortgage_debt_cents" resMortStr
  let nonResEq ← parseBoundedNatCli "non_residential_net_equity_cents" nonResEqStr
  let fihvMonths ← parseBoundedNatCli "fihv_incorporation_months" fihvMonthsStr
  let fihvFtes ← parseBoundedNatCli "fihv_hk_full_time_employees" fihvFtesStr
  let fihvOpex ← parseBoundedNatCli "fihv_annual_hk_opex_cents" fihvOpexStr
  let inp : NewCiesInput := {
    appDate := appDate
    ownNetAssetsCents := ownNet
    familyJointNetAssetsCents := famJoint
    netAssetsHoldingMonths := holdMonths
    permissibleFinancialExclCiesCents := finExcl
    ciesPortfolioCents := ciesPort
    residentialPriceCents := resPrice
    residentialMortgageCents := resMort
    nonResidentialNetEquityCents := nonResEq
    holdingMode := holdingMode
    fihvWhollyOwned := whollyOwned
    fihvIncorporationMonths := fihvMonths
    fihvHkFullTimeEmployees := fihvFtes
    fihvAnnualHkOpexCents := fihvOpex
  }
  validateNewCiesInput inp
  .ok (renderNewCiesJsonReceipt (evalNewCies inp))

end HKRules.Rules.ImmD.NewCies2026
