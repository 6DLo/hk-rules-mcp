/-
  HKRules.Rules.HKEX.PublicFloat2026
  Clean-room formalization of HKEX 1 Jan 2026 ongoing public float requirements
  (MB LR 8.08(1), 13.32B-13.32G, 19A.28B-19A.28G; GEM LR 11.23, 17.37B-17.37G, 25.21B-25.21G),
  mirroring `hk_hkex_public_float_eval` in `hk_rules_mcp/rules/hkex_public_float_2026.py`:
  - Treasury share denominator exclusion via exact integer cross-multiplication
  - Standard issuers: initial prescribed (25% or bespoke 15%-25%) OR (>= 125 trading days AND HK$1B AND 10%)
  - A+H / PRC issuers: (>= 125 trading days AND HK$1B) OR 5% of H+A class excluding treasury
  - Significant shortfall: exact half-threshold for bespoke < 25%, >= 125-trading-day
    HK$500M + 5% safe harbour for standard issuers, conjunctive < HK$500M AND < 5% for A+H
  - Zero automatic trading suspension from 2026-01-01; -PF special stock marker on significant shortfall only
  - 18-month Main Board vs 12-month GEM delisting cure windows

  Every exported theorem is stated about `evalPublicFloat`, the function called by
  the `hk-rules hkex-public-float` CLI command.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.HKEX.PublicFloat2026

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Parameters -/

def effectiveCutoffDate : YMD := { year := 2026, month := 1, day := 1 }

def maxShares : Nat := 1000000000000000
def maxMarketValueCents : Nat := 10000000000000000
def maxTradingDays : Nat := 100000
def bpsScale : Nat := 10000

def defaultPrescribedBps : Nat := 2500
def minBespokePrescribedBps : Nat := 1500
def maxBespokePrescribedBps : Nat := 2500

def altMinTradingDays : Nat := 125
def altMinMvCents : Nat := 100000000000
def altMinShareBps : Nat := 1000
def ahMinClassBps : Nat := 500

def sigDefaultLtBps : Nat := 1500
def sigBespokeFactor : Nat := 2
def sigSafeHarbourMinDays : Nat := 125
def sigSafeHarbourMinMvCents : Nat := 50000000000
def sigSafeHarbourMinBps : Nat := 500

/-! ## Types -/

inductive Board where
  | mainBoard
  | gem
  deriving Repr, DecidableEq

def Board.toSlug : Board → String
  | .mainBoard => "main_board"
  | .gem => "gem"

def boardCureMonths : Board → Nat
  | .mainBoard => 18
  | .gem => 12

inductive IssuerCategory where
  | standard
  | ahPrc
  deriving Repr, DecidableEq

def IssuerCategory.toSlug : IssuerCategory → String
  | .standard => "standard"
  | .ahPrc => "ah_prc"

inductive ComplianceStatus where
  | compliant
  | ordinaryShortfall
  | significantShortfall
  deriving Repr, DecidableEq

def ComplianceStatus.toSlug : ComplianceStatus → String
  | .compliant => "compliant"
  | .ordinaryShortfall => "ordinary_shortfall"
  | .significantShortfall => "significant_shortfall"

structure PublicFloatInput where
  evaluationDate : YMD
  board : Board
  issuerCategory : IssuerCategory
  issuedShares : Nat
  treasuryShares : Nat := 0
  publicShares : Nat
  publicFloatMarketValueCents : Nat
  prescribedBps : Nat := defaultPrescribedBps
  tradingDaysSinceListing : Nat := 0
  takeoversOfferorUndertaking : Bool := false
  deriving Repr, DecidableEq

def PublicFloatInput.denominator (inp : PublicFloatInput) : Nat :=
  inp.issuedShares - inp.treasuryShares

structure PublicFloatResult where
  evaluationDate : YMD
  board : Board
  issuerCategory : IssuerCategory
  issuedShares : Nat
  treasuryShares : Nat
  denominatorExclTreasury : Nat
  publicShares : Nat
  publicFloatMarketValueCents : Nat
  publicFloatBpsFloor : Nat
  exactRatioBps : Bool
  prescribedBps : Nat
  tradingDaysSinceListing : Nat
  meetsInitialPrescribed : Bool
  meetsAltThreshold : Bool
  meetsAhMarketValue : Bool
  meetsAhClassRatio : Bool
  compliancePath : String
  status : ComplianceStatus
  isCompliant : Bool
  significantShortfallRawTrigger : Bool
  safeHarbourApplied : Bool
  significantShortfall : Bool
  announcementWithin1BusinessDay : Bool
  monthlyReturnRequired : Bool
  automaticTradingSuspension : Bool
  specialStockMarker : Bool
  delistingCureMonths : Nat
  takeoversOfferorUndertaking : Bool
  deriving Repr, DecidableEq

/-! ## Validation & Evaluator -/

def PublicFloatInput.firstError (inp : PublicFloatInput) : Option String :=
  if inp.evaluationDate.toKey < effectiveCutoffDate.toKey then
    some "evaluation_date must be on or after 2026-01-01 (HKEX ongoing public float regime effective date)."
  else if inp.issuedShares = 0 ∨ maxShares < inp.issuedShares then
    some s!"Field 'issued_shares' out of range (1..{maxShares})."
  else if maxShares < inp.treasuryShares then
    some s!"Field 'treasury_shares' out of range (0..{maxShares})."
  else if inp.issuedShares ≤ inp.treasuryShares then
    some "treasury_shares must be strictly less than issued_shares."
  else if maxShares < inp.publicShares then
    some s!"Field 'public_shares' out of range (0..{maxShares})."
  else if inp.denominator < inp.publicShares then
    some "public_shares cannot exceed issued_shares - treasury_shares."
  else if maxMarketValueCents < inp.publicFloatMarketValueCents then
    some s!"Field 'public_float_market_value_cents' out of range (0..{maxMarketValueCents})."
  else if inp.prescribedBps < minBespokePrescribedBps ∨ maxBespokePrescribedBps < inp.prescribedBps then
    some s!"Field 'prescribed_bps' out of range ({minBespokePrescribedBps}..{maxBespokePrescribedBps})."
  else if maxTradingDays < inp.tradingDaysSinceListing then
    some s!"Field 'trading_days_since_listing' out of range (0..{maxTradingDays})."
  else
    none

def PublicFloatInput.receipt (inp : PublicFloatInput) : PublicFloatResult :=
  let denom := inp.denominator
  let p := inp.publicShares
  let mv := inp.publicFloatMarketValueCents
  let presc := inp.prescribedBps
  let days := inp.tradingDaysSinceListing
  let cure := boardCureMonths inp.board
  let (meetsInit, meetsAlt, meetsAhMv, meetsAhPct, path, status, sigRaw, safeApp, sigShort) :
      Bool × Bool × Bool × Bool × String × ComplianceStatus × Bool × Bool × Bool :=
    match inp.issuerCategory with
    | .standard =>
      let mInit := decide (presc * denom ≤ p * bpsScale)
      let mAlt :=
        decide (altMinTradingDays ≤ days) &&
        decide (altMinMvCents ≤ mv) &&
        decide (altMinShareBps * denom ≤ p * bpsScale)
      let comp := mInit || mAlt
      let pth :=
        if mInit && mAlt then "initial_prescribed_and_alternative"
        else if mInit then "initial_prescribed"
        else if mAlt then "alternative_threshold"
        else "none"
      if comp then
        (mInit, mAlt, false, false, pth, ComplianceStatus.compliant, false, false, false)
      else
        let raw :=
          if presc < defaultPrescribedBps then
            decide (p * bpsScale * sigBespokeFactor < presc * denom)
          else
            decide (p * bpsScale < sigDefaultLtBps * denom)
        let eligible :=
          decide (sigSafeHarbourMinDays ≤ days) &&
          decide (sigSafeHarbourMinMvCents ≤ mv) &&
          decide (sigSafeHarbourMinBps * denom ≤ p * bpsScale)
        let sApp := raw && eligible
        let sSh := raw && !eligible
        let st := if sSh then ComplianceStatus.significantShortfall else ComplianceStatus.ordinaryShortfall
        (mInit, mAlt, false, false, pth, st, raw, sApp, sSh)
    | .ahPrc =>
      let mMv := decide (altMinTradingDays ≤ days) && decide (altMinMvCents ≤ mv)
      let mPct := decide (ahMinClassBps * denom ≤ p * bpsScale)
      let comp := mMv || mPct
      let pth :=
        if mMv && mPct then "ah_both"
        else if mMv then "ah_market_value"
        else if mPct then "ah_class_ratio"
        else "none"
      if comp then
        (false, false, mMv, mPct, pth, ComplianceStatus.compliant, false, false, false)
      else
        let raw :=
          decide (mv < sigSafeHarbourMinMvCents) &&
          decide (p * bpsScale < sigSafeHarbourMinBps * denom)
        let st := if raw then ComplianceStatus.significantShortfall else ComplianceStatus.ordinaryShortfall
        (false, false, mMv, mPct, pth, st, raw, false, raw)
  let isComp := status == ComplianceStatus.compliant
  let nonComp := status != ComplianceStatus.compliant
  let cureOut := if status == ComplianceStatus.significantShortfall then cure else 0
  {
    evaluationDate := inp.evaluationDate
    board := inp.board
    issuerCategory := inp.issuerCategory
    issuedShares := inp.issuedShares
    treasuryShares := inp.treasuryShares
    denominatorExclTreasury := denom
    publicShares := p
    publicFloatMarketValueCents := mv
    publicFloatBpsFloor := (p * bpsScale) / denom
    exactRatioBps := (p * bpsScale) % denom == 0
    prescribedBps := presc
    tradingDaysSinceListing := days
    meetsInitialPrescribed := meetsInit
    meetsAltThreshold := meetsAlt
    meetsAhMarketValue := meetsAhMv
    meetsAhClassRatio := meetsAhPct
    compliancePath := path
    status := status
    isCompliant := isComp
    significantShortfallRawTrigger := sigRaw
    safeHarbourApplied := safeApp
    significantShortfall := sigShort
    announcementWithin1BusinessDay := nonComp
    monthlyReturnRequired := nonComp
    automaticTradingSuspension := false
    specialStockMarker := status == ComplianceStatus.significantShortfall
    delistingCureMonths := cureOut
    takeoversOfferorUndertaking := inp.takeoversOfferorUndertaking
  }

def evalPublicFloat (inp : PublicFloatInput) : Except String PublicFloatResult :=
  match inp.firstError with
  | some msg => .error msg
  | none => .ok inp.receipt

/-! ## Helper Lemmas -/

private theorem eval_ok_iff (inp : PublicFloatInput) (r : PublicFloatResult) :
    evalPublicFloat inp = .ok r ↔ inp.firstError = none ∧ inp.receipt = r := by
  unfold evalPublicFloat
  cases inp.firstError <;> simp

private theorem check_passes {α : Type} {c : Prop} [Decidable c] {a : α} {rest : Option α} :
    (if c then some a else rest) = none ↔ ¬c ∧ rest = none := by
  by_cases h : c <;> simp [h]

private theorem accepted_bounds (inp : PublicFloatInput) (h : inp.firstError = none) :
    effectiveCutoffDate.toKey ≤ inp.evaluationDate.toKey ∧
      1 ≤ inp.issuedShares ∧
      inp.treasuryShares < inp.issuedShares ∧
      inp.publicShares ≤ inp.denominator ∧
      minBespokePrescribedBps ≤ inp.prescribedBps ∧
      inp.prescribedBps ≤ maxBespokePrescribedBps := by
  unfold PublicFloatInput.firstError at h
  simp only [check_passes, not_or] at h
  obtain ⟨hDate, ⟨hIssPos, _⟩, _, hTrLt, _, hPubLe, _, ⟨hPrLo, hPrHi⟩, _⟩ := h
  exact ⟨by omega, by omega, by omega, by omega, by omega, by omega⟩

/-! ## General Property Theorems -/

/-- Holding public shares and total issued shares constant, increasing excluded treasury
    shares (while strictly below issued shares) never decreases public-float basis points. -/
theorem hkex_public_float_treasury_denominator_monotone
    (inp : PublicFloatInput) (t1 t2 : Nat) (r1 r2 : PublicFloatResult)
    (h1 : evalPublicFloat { inp with treasuryShares := t1 } = .ok r1)
    (h2 : evalPublicFloat { inp with treasuryShares := t2 } = .ok r2)
    (hLe : t1 ≤ t2) :
    r1.publicFloatBpsFloor ≤ r2.publicFloatBpsFloor := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff _ r1).mp h1
  obtain ⟨hb2, rfl⟩ := (eval_ok_iff _ r2).mp h2
  obtain ⟨_, _, ht2Lt, _, _, _⟩ := accepted_bounds { inp with treasuryShares := t2 } hb2
  have hDenomPos : 0 < inp.issuedShares - t2 := by
    change t2 < inp.issuedShares at ht2Lt
    omega
  have hDenomLe : inp.issuedShares - t2 ≤ inp.issuedShares - t1 := by omega
  change (inp.publicShares * bpsScale) / (inp.issuedShares - t1) ≤
    (inp.publicShares * bpsScale) / (inp.issuedShares - t2)
  exact Nat.div_le_div_left hDenomLe hDenomPos

/-- Any valid standard issuer satisfying >= 125 trading days, HK$1,000,000,000 market value,
    AND 10% Alternative Threshold is compliant and never enters ordinary or significant shortfall
    (and carries no -PF marker). -/
theorem hkex_alt_threshold_precludes_significant_shortfall
    (inp : PublicFloatInput) (r : PublicFloatResult)
    (h : evalPublicFloat inp = .ok r)
    (hStd : inp.issuerCategory = .standard)
    (hDays : altMinTradingDays ≤ inp.tradingDaysSinceListing)
    (hMv : altMinMvCents ≤ inp.publicFloatMarketValueCents)
    (hRatio : altMinShareBps * inp.denominator ≤ inp.publicShares * bpsScale) :
    r.status = .compliant ∧
      r.isCompliant = true ∧
      r.meetsAltThreshold = true ∧
      r.significantShortfall = false ∧
      r.specialStockMarker = false ∧
      r.announcementWithin1BusinessDay = false ∧
      r.delistingCureMonths = 0 := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold PublicFloatInput.receipt
  simp [hStd, hDays, hMv, hRatio]

/-- Disjunctive A+H ((>= 125 trading days AND HK$1B) OR 5%) vs conjunctive standard
    (initial prescribed OR (>= 125 trading days AND HK$1B AND 10%)): for any valid issuer
    with >= 125 trading days, >= HK$1B public-float market value and ratio in [5%, 10%),
    an A+H issuer complies whereas a standard 25%-prescribed issuer does not. -/
theorem hkex_ah_disjunctive_vs_standard_conjunctive
    (inp : PublicFloatInput) (rAh rStd : PublicFloatResult)
    (hAh : evalPublicFloat { inp with issuerCategory := .ahPrc } = .ok rAh)
    (hStd : evalPublicFloat { inp with issuerCategory := .standard, prescribedBps := defaultPrescribedBps } = .ok rStd)
    (hDays : altMinTradingDays ≤ inp.tradingDaysSinceListing)
    (hMv : altMinMvCents ≤ inp.publicFloatMarketValueCents)
    (hGe5 : ahMinClassBps * inp.denominator ≤ inp.publicShares * bpsScale)
    (hLt10 : inp.publicShares * bpsScale < altMinShareBps * inp.denominator) :
    rAh.status = .compliant ∧
      rAh.isCompliant = true ∧
      rStd.status ≠ .compliant ∧
      rStd.isCompliant = false := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff _ rAh).mp hAh
  obtain ⟨_, rfl⟩ := (eval_ok_iff _ rStd).mp hStd
  have hLt25 : inp.publicShares * bpsScale < defaultPrescribedBps * inp.denominator := by
    have hMul : altMinShareBps * inp.denominator ≤ defaultPrescribedBps * inp.denominator :=
      Nat.mul_le_mul_right inp.denominator (by decide)
    omega
  have hNotInit : ¬ (defaultPrescribedBps * inp.denominator ≤ inp.publicShares * bpsScale) := by omega
  have hNotAlt : ¬ (altMinShareBps * inp.denominator ≤ inp.publicShares * bpsScale) := by omega
  unfold PublicFloatInput.receipt
  simp only [PublicFloatInput.denominator] at hGe5 hNotInit hNotAlt ⊢
  simp [hDays, hMv, hGe5, hNotInit, hNotAlt]
  split <;> decide

/-- GEM delisting cure window (12 months) is strictly less than Main Board (18 months),
    and status classification forms a disjoint total partition matching cure-window assignment. -/
theorem hkex_gem_cure_window_lt_main_board
    (inp : PublicFloatInput) (r : PublicFloatResult)
    (h : evalPublicFloat inp = .ok r) :
    boardCureMonths .gem = 12 ∧
      boardCureMonths .mainBoard = 18 ∧
      boardCureMonths .gem < boardCureMonths .mainBoard ∧
      (r.status = .compliant ∨ r.status = .ordinaryShortfall ∨ r.status = .significantShortfall) ∧
      (r.status = .significantShortfall → r.delistingCureMonths = boardCureMonths inp.board) ∧
      (r.status ≠ .significantShortfall → r.delistingCureMonths = 0) := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  refine ⟨rfl, rfl, by decide, ?_, ?_, ?_⟩
  · cases inp.receipt.status <;> simp
  · intro hSig
    unfold PublicFloatInput.receipt at hSig ⊢
    change (if inp.receipt.status == ComplianceStatus.significantShortfall then boardCureMonths inp.board else 0) = boardCureMonths inp.board
    have : inp.receipt.status = ComplianceStatus.significantShortfall := hSig
    simp [this]
  · intro hNotSig
    unfold PublicFloatInput.receipt at hNotSig ⊢
    change (if inp.receipt.status == ComplianceStatus.significantShortfall then boardCureMonths inp.board else 0) = 0
    have : inp.receipt.status ≠ ComplianceStatus.significantShortfall := hNotSig
    simp [this]

/-- Effective 2026-01-01, no public float evaluation triggers automatic trading suspension,
    and the -PF special stock marker applies iff status is significant shortfall. -/
theorem hkex_no_auto_suspension_or_marker_2026
    (inp : PublicFloatInput) (r : PublicFloatResult)
    (h : evalPublicFloat inp = .ok r) :
    r.automaticTradingSuspension = false ∧
      r.specialStockMarker = (r.status == ComplianceStatus.significantShortfall) := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  exact ⟨rfl, rfl⟩

/-- For any non-compliant standard issuer, meeting the >= 125-trading-day, >= HK$500M,
    and >= 5% safe harbour prevents significant public float shortfall. -/
theorem hkex_standard_safe_harbour_precludes_significant_shortfall
    (inp : PublicFloatInput) (r : PublicFloatResult)
    (h : evalPublicFloat inp = .ok r)
    (hStd : inp.issuerCategory = .standard)
    (hNotComp : r.isCompliant = false)
    (hDays : sigSafeHarbourMinDays ≤ inp.tradingDaysSinceListing)
    (hMv : sigSafeHarbourMinMvCents ≤ inp.publicFloatMarketValueCents)
    (hRatio : sigSafeHarbourMinBps * inp.denominator ≤ inp.publicShares * bpsScale) :
    r.status = .ordinaryShortfall ∧ r.significantShortfall = false ∧ r.delistingCureMonths = 0 := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  have hAltDays : altMinTradingDays ≤ inp.tradingDaysSinceListing := hDays
  unfold PublicFloatInput.receipt at hNotComp ⊢
  simp only [hStd, hDays, hAltDays, hMv, hRatio, decide_true, Bool.true_and] at hNotComp ⊢
  by_cases hComp :
      (decide (inp.prescribedBps * inp.denominator ≤ inp.publicShares * bpsScale) ||
        (decide (altMinMvCents ≤ inp.publicFloatMarketValueCents) &&
          decide (altMinShareBps * inp.denominator ≤ inp.publicShares * bpsScale))) = true
  · simp [hComp] at hNotComp
  · simp only [Bool.not_eq_true] at hComp
    simp [hComp]

/-- For bespoke initial prescribed thresholds strictly below 25% (1500 <= prescribed_bps < 2500),
    the raw Significant Shortfall trigger uses exact cross-multiplication by 2 (no floor rounding). -/
theorem hkex_bespoke_prescribed_half_threshold_exact
    (inp : PublicFloatInput) (r : PublicFloatResult)
    (h : evalPublicFloat inp = .ok r)
    (hStd : inp.issuerCategory = .standard)
    (hBespoke : inp.prescribedBps < defaultPrescribedBps)
    (hNotComp : r.isCompliant = false) :
    r.significantShortfallRawTrigger = true ↔
      inp.publicShares * bpsScale * sigBespokeFactor < inp.prescribedBps * inp.denominator := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold PublicFloatInput.receipt at hNotComp ⊢
  simp only [hStd, hBespoke, ite_true] at hNotComp ⊢
  by_cases hComp :
      (decide (inp.prescribedBps * inp.denominator ≤ inp.publicShares * bpsScale) ||
        (decide (altMinTradingDays ≤ inp.tradingDaysSinceListing) &&
          decide (altMinMvCents ≤ inp.publicFloatMarketValueCents) &&
          decide (altMinShareBps * inp.denominator ≤ inp.publicShares * bpsScale))) = true
  · simp [hComp] at hNotComp
  · simp only [Bool.not_eq_true] at hComp
    simp [hComp]

/-- For any non-compliant A+H issuer, significant public float shortfall occurs iff
    H-share public float market value is strictly below HK$500,000,000. -/
theorem hkex_ah_ordinary_vs_significant_shortfall_partition
    (inp : PublicFloatInput) (r : PublicFloatResult)
    (h : evalPublicFloat inp = .ok r)
    (hAh : inp.issuerCategory = .ahPrc)
    (hNotComp : r.isCompliant = false) :
    (r.status = .significantShortfall ↔ inp.publicFloatMarketValueCents < sigSafeHarbourMinMvCents) ∧
      (r.status = .ordinaryShortfall ↔ sigSafeHarbourMinMvCents ≤ inp.publicFloatMarketValueCents) := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold PublicFloatInput.receipt at hNotComp ⊢
  simp only [hAh] at hNotComp ⊢
  by_cases hMv : altMinTradingDays ≤ inp.tradingDaysSinceListing ∧ altMinMvCents ≤ inp.publicFloatMarketValueCents
  · simp [hMv.1, hMv.2] at hNotComp
  · by_cases hPct : ahMinClassBps * inp.denominator ≤ inp.publicShares * bpsScale
    · simp [hPct] at hNotComp
    · have hLt5 : inp.publicShares * bpsScale < sigSafeHarbourMinBps * inp.denominator := by
        unfold ahMinClassBps at hPct
        unfold sigSafeHarbourMinBps
        omega
      have hNotAltMv : ¬ (altMinTradingDays ≤ inp.tradingDaysSinceListing ∧ altMinMvCents ≤ inp.publicFloatMarketValueCents) := hMv
      by_cases hSigMv : inp.publicFloatMarketValueCents < sigSafeHarbourMinMvCents
      · simp [hNotAltMv, hPct, hLt5, hSigMv]
      · have hGe500 : sigSafeHarbourMinMvCents ≤ inp.publicFloatMarketValueCents := by omega
        simp [hNotAltMv, hPct, hLt5, hSigMv, hGe500]

/-! ## CLI -/

def publicFloatLeanTheorems : List String := [
  "HKRules.Rules.HKEX.PublicFloat2026.hkex_public_float_treasury_denominator_monotone",
  "HKRules.Rules.HKEX.PublicFloat2026.hkex_alt_threshold_precludes_significant_shortfall",
  "HKRules.Rules.HKEX.PublicFloat2026.hkex_ah_disjunctive_vs_standard_conjunctive",
  "HKRules.Rules.HKEX.PublicFloat2026.hkex_gem_cure_window_lt_main_board",
  "HKRules.Rules.HKEX.PublicFloat2026.hkex_no_auto_suspension_or_marker_2026",
  "HKRules.Rules.HKEX.PublicFloat2026.hkex_standard_safe_harbour_precludes_significant_shortfall",
  "HKRules.Rules.HKEX.PublicFloat2026.hkex_bespoke_prescribed_half_threshold_exact",
  "HKRules.Rules.HKEX.PublicFloat2026.hkex_ah_ordinary_vs_significant_shortfall_partition"
]

private def parseNatStrict (label s : String) : Except String Nat :=
  if s.isEmpty || !(s.all Char.isDigit) then
    .error s!"Invalid non-negative integer for {label}: {s}"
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

private def parseBoardStrict (s : String) : Except String Board :=
  if s == "main_board" then .ok .mainBoard
  else if s == "gem" then .ok .gem
  else .error s!"Invalid board: {s}"

private def parseCategoryStrict (s : String) : Except String IssuerCategory :=
  if s == "standard" then .ok .standard
  else if s == "ah_prc" then .ok .ahPrc
  else .error s!"Invalid issuer_category: {s}"

def evalPublicFloatCli
    (dateStr boardStr catStr issuedStr treasuryStr publicStr mvStr prescStr daysStr undertakingStr : String) :
    Except String String := do
  let inp : PublicFloatInput := {
    evaluationDate := ← parseIsoStrict "evaluation_date" dateStr
    board := ← parseBoardStrict boardStr
    issuerCategory := ← parseCategoryStrict catStr
    issuedShares := ← parseNatStrict "issued_shares" issuedStr
    treasuryShares := ← parseNatStrict "treasury_shares" treasuryStr
    publicShares := ← parseNatStrict "public_shares" publicStr
    publicFloatMarketValueCents := ← parseNatStrict "public_float_market_value_cents" mvStr
    prescribedBps := ← parseNatStrict "prescribed_bps" prescStr
    tradingDaysSinceListing := ← parseNatStrict "trading_days_since_listing" daysStr
    takeoversOfferorUndertaking := ← parseBoolStrict "takeovers_offeror_undertaking" undertakingStr
  }
  let r ← evalPublicFloat inp
  return jObj [
    ("ok", jBool true),
    ("rule_id", jStr "hkex.ongoing_public_float_2026"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("evaluation_date", jStr r.evaluationDate.toISO),
    ("board", jStr r.board.toSlug),
    ("issuer_category", jStr r.issuerCategory.toSlug),
    ("issued_shares", jNat r.issuedShares),
    ("treasury_shares", jNat r.treasuryShares),
    ("denominator_excl_treasury", jNat r.denominatorExclTreasury),
    ("public_shares", jNat r.publicShares),
    ("public_float_market_value_cents", jNat r.publicFloatMarketValueCents),
    ("public_float_bps_floor", jNat r.publicFloatBpsFloor),
    ("exact_ratio_bps", jBool r.exactRatioBps),
    ("prescribed_bps", jNat r.prescribedBps),
    ("trading_days_since_listing", jNat r.tradingDaysSinceListing),
    ("meets_initial_prescribed", jBool r.meetsInitialPrescribed),
    ("meets_alt_threshold", jBool r.meetsAltThreshold),
    ("meets_ah_market_value", jBool r.meetsAhMarketValue),
    ("meets_ah_class_ratio", jBool r.meetsAhClassRatio),
    ("compliance_path", jStr r.compliancePath),
    ("status", jStr r.status.toSlug),
    ("is_compliant", jBool r.isCompliant),
    ("significant_shortfall_raw_trigger", jBool r.significantShortfallRawTrigger),
    ("safe_harbour_applied", jBool r.safeHarbourApplied),
    ("significant_shortfall", jBool r.significantShortfall),
    ("announcement_within_1_business_day", jBool r.announcementWithin1BusinessDay),
    ("monthly_return_required", jBool r.monthlyReturnRequired),
    ("automatic_trading_suspension", jBool r.automaticTradingSuspension),
    ("special_stock_marker", jBool r.specialStockMarker),
    ("delisting_cure_months", jNat r.delistingCureMonths),
    ("takeovers_offeror_undertaking", jBool r.takeoversOfferorUndertaking),
    ("lean_theorems", jArr (publicFloatLeanTheorems.map jStr))
  ]

private def runPublicFloatCli (args : List String) : IO UInt32 := do
  match args with
  | [dateStr, boardStr, catStr, issuedStr, treasuryStr, publicStr, mvStr, prescStr, daysStr, undertakingStr] =>
    match evalPublicFloatCli dateStr boardStr catStr issuedStr treasuryStr publicStr mvStr prescStr daysStr undertakingStr with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules hkex-public-float <evaluation_date> <board> <issuer_category> <issued_shares> <treasury_shares> <public_shares> <public_float_mv_cents> <prescribed_bps> <trading_days_since_listing> <takeovers_offeror_undertaking>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("hkex-public-float", runPublicFloatCli)
]

end HKRules.Rules.HKEX.PublicFloat2026
