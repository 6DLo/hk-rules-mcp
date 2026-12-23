/-
  HKRules.Rules.IRD.SpecialCorporateRegimes
  Clean-room formalization of Hong Kong Inland Revenue Ordinance (Cap. 112) special corporate regimes,
  mirroring `eval_corporate_concession` in `hk_rules_mcp/rules/cap112_special_regimes.py`:
  - ss.14C-14F: Qualifying Corporate Treasury Centre (QCTC) 8.25% half-rate, non-FI & CMC gates,
    and 75% safe harbour rules (Sch. 17B)
  - ss.14G-14N & 2024 Amendment Ordinance (from YA 2023/24): Aircraft Leasing 8.25% half-rate,
    pre-YA 2023/24 20% deemed tax base grandfathering (vs actual profits + 100% capex deduction),
    FTE/OPEX substance floors, and associated non-HK financier subject-to-tax & beneficial ownership gates
  - ss.14O-14RH & 2026 Amendment Ordinance (from YA 2025/26): Ship Leasing 0% / 8.25% / 15% rates,
    halved 15%-election substance floors, s.14RA acquisition cost deduction (10% reducing balance),
    and s.14RH(2) completed-months disposal clawback capped at total deductions granted.
-/

import HKRules.Kernel.Json

namespace HKRules.Rules.IRD.SpecialCorporateRegimes

open HKRules.Kernel.Json

/-! ## Statutory Constants -/

def bpsDenominator : Nat := 10000
def standardCorpRateBps : Nat := 1650
def halfRateBps : Nat := 825
def shipZeroRateBps : Nat := 0
def shipElective15RateBps : Nat := 1500
def legacyTaxBasePct : Nat := 20
def qctcSafeHarbourPct : Nat := 75
def notionalAnnualAllowancePct : Nat := 10

def qctcFirstYear : Nat := 2016
def aircraftFirstYear : Nat := 2017
def aircraft2024ReformYear : Nat := 2023
def shipFirstYear : Nat := 2020
def ship2026ReformYear : Nat := 2025

def aircraftLessorMinFte : Nat := 1
def aircraftLessorMinOpexCents : Nat := 200000000
def aircraftManagerMinFte : Nat := 2
def aircraftManagerMinOpexCents : Nat := 100000000

def shipLessorZeroMinFte : Nat := 2
def shipLessorZeroMinOpexCents : Nat := 780000000
def shipLessor15MinFte : Nat := 1
def shipLessor15MinOpexCents : Nat := 390000000
def shipManagerStdMinFte : Nat := 1
def shipManagerStdMinOpexCents : Nat := 100000000
def shipManager15MinFte : Nat := 1
def shipManager15MinOpexCents : Nat := 50000000

/-! ## Types -/

inductive Regime where
  | qctc
  | aircraftLessor
  | aircraftLeasingManager
  | shipLessor
  | shipLeasingManager
  deriving Repr, DecidableEq

def Regime.toSlug : Regime → String
  | .qctc => "qctc"
  | .aircraftLessor => "aircraft_lessor"
  | .aircraftLeasingManager => "aircraft_leasing_manager"
  | .shipLessor => "ship_lessor"
  | .shipLeasingManager => "ship_leasing_manager"

def parseRegime? : String → Option Regime
  | "qctc" => some .qctc
  | "aircraft_lessor" => some .aircraftLessor
  | "aircraft_leasing_manager" => some .aircraftLeasingManager
  | "ship_lessor" => some .shipLessor
  | "ship_leasing_manager" => some .shipLeasingManager
  | _ => none

inductive QctcTrack where
  | dedicated
  | safeHarbour1yr
  | safeHarbour3yr
  | commissionerDetermination
  deriving Repr, DecidableEq

def parseQctcTrack? : String → Option QctcTrack
  | "dedicated" => some .dedicated
  | "safe_harbour_1yr" => some .safeHarbour1yr
  | "safe_harbour_3yr" => some .safeHarbour3yr
  | "commissioner_determination" => some .commissionerDetermination
  | _ => none

inductive LeaseType where
  | operatingLease
  | wetLease
  | fundingLease
  deriving Repr, DecidableEq

def LeaseType.toSlug : LeaseType → String
  | .operatingLease => "operating_lease"
  | .wetLease => "wet_lease"
  | .fundingLease => "funding_lease"

def parseLeaseType? : String → Option LeaseType
  | "operating_lease" => some .operatingLease
  | "wet_lease" => some .wetLease
  | "funding_lease" => some .fundingLease
  | _ => none

structure SpecialRegimeInput where
  regime : Regime
  yearStart : Nat
  qualifyingProfitsCents : Nat
  hkFteCount : Nat
  hkOpexCents : Nat
  electionMade : Bool
  elect15PctRate : Bool
  isFinancialInstitution : Bool
  centralMgmtControlInHk : Bool
  qctcTrack : QctcTrack
  qctcCtpCents : Nat
  qctcTotalProfitsCents : Nat
  qctcCtaCents : Nat
  qctcTotalAssetsCents : Nat
  leaseType : LeaseType
  acquiredBeforeYa2023_24 : Bool
  usedBeforeYa2023_24 : Bool
  electedActualBasis : Bool
  connectedForeignAllowance : Bool
  acquisitionCostCents : Nat
  notionalAllowanceCents : Nat
  priorS14r2Years : Nat
  disposalConsiderationCents : Nat
  s14r2CompletedMonths : Nat
  s14raCompletedMonths : Nat
  priorDaGrantedCents : Nat
  isAssociatedManagement : Bool
  associatedInterestPaidCents : Nat
  lenderIsNonHkAssociate : Bool
  lenderOverseasTaxRateBps : Nat
  lenderTaxActuallyPaid : Bool
  lenderIsBeneficialOwner : Bool
  lenderDeferredByLoss : Bool
  deriving Repr, DecidableEq

structure SubstanceReq where
  floorApplies : Bool
  minFte : Nat
  minOpexCents : Nat
  deriving Repr, DecidableEq

structure SpecialRegimeResult where
  regimeInForce : Bool
  elect15PctApplied : Bool
  leaseTypeEligible : Bool
  substanceFloorApplies : Bool
  minFteRequired : Nat
  minOpexCentsRequired : Nat
  substanceMet : Bool
  qctcCtpSafeHarbourMet : Bool
  qctcCtaSafeHarbourMet : Bool
  qctcGateMet : Bool
  concessionEligible : Bool
  concessionaryRateBps : Nat
  appliedTaxRateBps : Nat
  eligibleFor20PctTaxBase : Bool
  effectiveRateBpsOnBase : Nat
  capexDeductionCents : Nat
  disposalClawbackCapCents : Nat
  disposalClawbackRawCents : Nat
  disposalClawbackCents : Nat
  disposalClawbackCapped : Bool
  interestReferenceRateBps : Nat
  deductibleInterestCents : Nat
  disallowedOrDeferredInterestCents : Nat
  interestDeductionStatus : String
  assessableProfitsCents : Nat
  effectiveTaxCents : Nat
  baselineStandardCorpTaxCents : Nat
  taxSavingVsStandardCents : Int
  deriving Repr, DecidableEq

/-! ## Core Pure Evaluators -/

def reducingBalanceWdv (costCents : Nat) : Nat → Nat
  | 0 => costCents
  | n + 1 =>
    let prev := reducingBalanceWdv costCents n
    prev - (prev * notionalAnnualAllowancePct) / 100

def reducingBalanceWdvTail (costCents : Nat) (years : Nat) : Nat :=
  match years with
  | 0 => costCents
  | n + 1 => reducingBalanceWdvTail (costCents - (costCents * notionalAnnualAllowancePct) / 100) n

def substanceReq (r : Regime) (yaStart : Nat) (elect15 : Bool) : SubstanceReq :=
  match r with
  | .qctc => { floorApplies := false, minFte := 0, minOpexCents := 0 }
  | .aircraftLessor =>
    if yaStart >= aircraft2024ReformYear then
      { floorApplies := true, minFte := aircraftLessorMinFte, minOpexCents := aircraftLessorMinOpexCents }
    else
      { floorApplies := false, minFte := 0, minOpexCents := 0 }
  | .aircraftLeasingManager =>
    if yaStart >= aircraft2024ReformYear then
      { floorApplies := true, minFte := aircraftManagerMinFte, minOpexCents := aircraftManagerMinOpexCents }
    else
      { floorApplies := false, minFte := 0, minOpexCents := 0 }
  | .shipLessor =>
    if yaStart < shipFirstYear then
      { floorApplies := false, minFte := 0, minOpexCents := 0 }
    else if elect15 && yaStart >= ship2026ReformYear then
      { floorApplies := true, minFte := shipLessor15MinFte, minOpexCents := shipLessor15MinOpexCents }
    else
      { floorApplies := true, minFte := shipLessorZeroMinFte, minOpexCents := shipLessorZeroMinOpexCents }
  | .shipLeasingManager =>
    if yaStart < shipFirstYear then
      { floorApplies := false, minFte := 0, minOpexCents := 0 }
    else if elect15 && yaStart >= ship2026ReformYear then
      { floorApplies := true, minFte := shipManager15MinFte, minOpexCents := shipManager15MinOpexCents }
    else
      { floorApplies := true, minFte := shipManagerStdMinFte, minOpexCents := shipManagerStdMinOpexCents }

def substanceMet (r : Regime) (yaStart : Nat) (elect15 : Bool) (fte opex : Nat) : Bool :=
  let req := substanceReq r yaStart elect15
  decide (fte >= req.minFte) && decide (opex >= req.minOpexCents)

def concessionaryRateBps (r : Regime) (yaStart : Nat) (elect15 isAssoc : Bool) : Nat :=
  match r with
  | .qctc | .aircraftLessor | .aircraftLeasingManager => halfRateBps
  | .shipLessor =>
    if elect15 && yaStart >= ship2026ReformYear then shipElective15RateBps else shipZeroRateBps
  | .shipLeasingManager =>
    if elect15 && yaStart >= ship2026ReformYear then shipElective15RateBps
    else if isAssoc then shipZeroRateBps
    else halfRateBps

def monthApportionedClawback (base s14r2Months s14raMonths : Nat) : Nat :=
  let total := s14r2Months + s14raMonths
  if total == 0 then 0 else (base * s14raMonths) / total

def shipDisposalClawback (disposal s14r2Months s14raMonths cap : Nat) : Nat :=
  Nat.min (monthApportionedClawback disposal s14r2Months s14raMonths) cap

def evalInterestGate
    (interestPaid : Nat)
    (isNonHkAssoc : Bool)
    (overseasRateBps refRateBps : Nat)
    (taxActuallyPaid isBo deferredByLoss : Bool) : Nat × String :=
  if interestPaid == 0 then
    (0, "none")
  else if !isNonHkAssoc then
    (interestPaid, "allowed_non_associated_or_hk_lender")
  else if !isBo then
    (0, "disallowed_conduit_not_beneficial_owner")
  else if overseasRateBps < refRateBps then
    (0, "disallowed_below_reference_tax_rate")
  else if refRateBps > 0 && !taxActuallyPaid then
    if deferredByLoss then (0, "deferred_lender_loss")
    else (0, "disallowed_tax_not_paid")
  else
    (interestPaid, "allowed")

def evalSpecialRegime (inp : SpecialRegimeInput) : SpecialRegimeResult :=
  let regimeInForce :=
    match inp.regime with
    | .qctc => decide (inp.yearStart >= qctcFirstYear)
    | .aircraftLessor | .aircraftLeasingManager => decide (inp.yearStart >= aircraftFirstYear)
    | .shipLessor | .shipLeasingManager => decide (inp.yearStart >= shipFirstYear)
  let sReq := substanceReq inp.regime inp.yearStart inp.elect15PctRate
  let subMet := decide (inp.hkFteCount >= sReq.minFte) && decide (inp.hkOpexCents >= sReq.minOpexCents)
  let leaseOk :=
    match inp.regime with
    | .aircraftLessor =>
      if inp.yearStart < aircraft2024ReformYear then inp.leaseType == .operatingLease else true
    | _ => true
  let ctpOk := decide (inp.qctcTotalProfitsCents > 0) &&
    decide (inp.qctcCtpCents * 100 >= inp.qctcTotalProfitsCents * qctcSafeHarbourPct)
  let ctaOk := decide (inp.qctcTotalAssetsCents > 0) &&
    decide (inp.qctcCtaCents * 100 >= inp.qctcTotalAssetsCents * qctcSafeHarbourPct)
  let qctcTrackOk :=
    match inp.qctcTrack with
    | .safeHarbour1yr | .safeHarbour3yr => ctpOk && ctaOk
    | .dedicated | .commissionerDetermination => true
  let qctcOk :=
    match inp.regime with
    | .qctc => (!inp.isFinancialInstitution) && inp.centralMgmtControlInHk && qctcTrackOk
    | _ => true
  let eligible := regimeInForce && inp.electionMade && subMet && leaseOk && qctcOk
  let concRate := concessionaryRateBps inp.regime inp.yearStart inp.elect15PctRate inp.isAssociatedManagement
  let appliedRate := if eligible then concRate else standardCorpRateBps
  let elect15Applied :=
    (inp.regime == .shipLessor || inp.regime == .shipLeasingManager) &&
    inp.elect15PctRate && decide (inp.yearStart >= ship2026ReformYear)
  let elig20 :=
    match inp.regime with
    | .aircraftLessor =>
      -- Pre-YA 2023/24 operating leases qualify automatically under the 2017 regime;
      -- YA 2023/24+ grandfathering requires both acquisition and use before YA 2023/24.
      eligible && (inp.leaseType == .operatingLease) &&
      (decide (inp.yearStart < aircraft2024ReformYear) || (inp.acquiredBeforeYa2023_24 && inp.usedBeforeYa2023_24)) &&
      (!inp.connectedForeignAllowance) && (!inp.electedActualBasis)
    | .shipLessor =>
      eligible && (inp.leaseType == .operatingLease) && decide (inp.yearStart < ship2026ReformYear)
    | _ => false
  let capexDed :=
    match inp.regime with
    | .aircraftLessor =>
      -- Funding leases are taxed on net finance charges/actual basis, not upfront cost deduction.
      if eligible && inp.yearStart >= aircraft2024ReformYear && inp.leaseType != .fundingLease && !elig20 then
        inp.acquisitionCostCents - inp.notionalAllowanceCents
      else 0
    | .shipLessor =>
      -- s.14RA replaces the s.14R(2) 20% operating-lease tax base strictly for operating leases.
      if eligible && inp.yearStart >= ship2026ReformYear && inp.leaseType == .operatingLease then
        reducingBalanceWdvTail inp.acquisitionCostCents inp.priorS14r2Years
      else 0
    | _ => 0
  let clawCap := capexDed + inp.priorDaGrantedCents
  let totalMonths := inp.s14r2CompletedMonths + inp.s14raCompletedMonths
  let rawClaw :=
    if inp.regime == .shipLessor && inp.yearStart >= ship2026ReformYear &&
       inp.disposalConsiderationCents > 0 && totalMonths > 0 then
      monthApportionedClawback inp.disposalConsiderationCents inp.s14r2CompletedMonths inp.s14raCompletedMonths
    else 0
  let claw :=
    if inp.regime == .shipLessor && inp.yearStart >= ship2026ReformYear &&
       inp.disposalConsiderationCents > 0 && totalMonths > 0 then
      Nat.min rawClaw clawCap
    else 0
  let clawCapped := decide (rawClaw > clawCap)
  let (dedInt, intStatus) :=
    evalInterestGate inp.associatedInterestPaidCents inp.lenderIsNonHkAssociate
      inp.lenderOverseasTaxRateBps appliedRate inp.lenderTaxActuallyPaid
      inp.lenderIsBeneficialOwner inp.lenderDeferredByLoss
  let disallowedInt := inp.associatedInterestPaidCents - dedInt
  let assessable :=
    if elig20 then
      ((inp.qualifyingProfitsCents - dedInt) * legacyTaxBasePct) / 100
    else
      (inp.qualifyingProfitsCents + claw) - (capexDed + dedInt)
  let effRateOnBase :=
    if elig20 then (appliedRate * legacyTaxBasePct) / 100 else appliedRate
  let effTax := (assessable * appliedRate) / bpsDenominator
  let baseAssessable := (inp.qualifyingProfitsCents + claw) - (capexDed + dedInt)
  let baseTax := (baseAssessable * standardCorpRateBps) / bpsDenominator
  let saving : Int := (baseTax : Int) - (effTax : Int)
  {
    regimeInForce := regimeInForce
    elect15PctApplied := elect15Applied
    leaseTypeEligible := leaseOk
    substanceFloorApplies := sReq.floorApplies
    minFteRequired := sReq.minFte
    minOpexCentsRequired := sReq.minOpexCents
    substanceMet := subMet
    qctcCtpSafeHarbourMet := ctpOk
    qctcCtaSafeHarbourMet := ctaOk
    qctcGateMet := qctcOk
    concessionEligible := eligible
    concessionaryRateBps := concRate
    appliedTaxRateBps := appliedRate
    eligibleFor20PctTaxBase := elig20
    effectiveRateBpsOnBase := effRateOnBase
    capexDeductionCents := capexDed
    disposalClawbackCapCents := clawCap
    disposalClawbackRawCents := rawClaw
    disposalClawbackCents := claw
    disposalClawbackCapped := clawCapped
    interestReferenceRateBps := appliedRate
    deductibleInterestCents := dedInt
    disallowedOrDeferredInterestCents := disallowedInt
    interestDeductionStatus := intStatus
    assessableProfitsCents := assessable
    effectiveTaxCents := effTax
    baselineStandardCorpTaxCents := baseTax
    taxSavingVsStandardCents := saving
  }

/-! ## Constructive Lean 4.36.0 Theorems -/

/-- Every concessionary rate (0%, 8.25%, 15%) is strictly below the 16.5% standard corporate rate. -/
theorem cap112_concession_le_standard_corp
    (r : Regime) (yaStart : Nat) (elect15 isAssoc : Bool) :
    concessionaryRateBps r yaStart elect15 isAssoc < standardCorpRateBps := by
  cases r <;> simp only [concessionaryRateBps, halfRateBps, shipZeroRateBps, shipElective15RateBps,
    standardCorpRateBps]
  · omega
  · omega
  · omega
  · split <;> omega
  · split
    · omega
    · split <;> omega

/-- Pre-YA 2023/24 aircraft 20% deemed tax base applies to pre-2023/24 operating leases
    (and from YA 2023/24 onward only when acquired and used before YA 2023/24),
    with no unclawedback foreign capital allowance and no election for actual basis. -/
theorem cap112_aircraft_20pct_base_gate (inp : SpecialRegimeInput)
    (hReg : inp.regime = .aircraftLessor)
    (hElig : (evalSpecialRegime inp).eligibleFor20PctTaxBase = true) :
    inp.leaseType = .operatingLease ∧
    (inp.yearStart < aircraft2024ReformYear ∨
      (inp.acquiredBeforeYa2023_24 = true ∧ inp.usedBeforeYa2023_24 = true)) ∧
    inp.connectedForeignAllowance = false ∧
    inp.electedActualBasis = false := by
  simp only [evalSpecialRegime, hReg, Bool.and_eq_true, Bool.or_eq_true, beq_iff_eq,
    Bool.not_eq_true', decide_eq_true_eq] at hElig
  exact ⟨hElig.1.1.1.2, hElig.1.1.2, hElig.1.2, hElig.2⟩

/-- Economic substance checks are monotone in both FTE headcount and HK OPEX cents. -/
theorem cap112_substance_gate_monotone
    (r : Regime) (yaStart : Nat) (elect15 : Bool)
    (fte1 fte2 opex1 opex2 : Nat)
    (hFte : fte1 ≤ fte2) (hOpex : opex1 ≤ opex2)
    (hMet : substanceMet r yaStart elect15 fte1 opex1 = true) :
    substanceMet r yaStart elect15 fte2 opex2 = true := by
  simp only [substanceMet, Bool.and_eq_true, decide_eq_true_eq] at hMet ⊢
  omega

/-- Month-proportioned s.14RH(2) disposal clawback never exceeds either the base amount or the statutory cap. -/
theorem cap112_ship_s14rh_clawback_bounded
    (base s14r2Months s14raMonths cap : Nat) :
    monthApportionedClawback base s14r2Months s14raMonths ≤ base ∧
    shipDisposalClawback base s14r2Months s14raMonths cap ≤ cap := by
  constructor
  · simp only [monthApportionedClawback]
    split
    · omega
    · rename_i hNe
      have hPos : 0 < s14r2Months + s14raMonths := by
        simp only [beq_iff_eq] at hNe
        omega
      have hMul : base * s14raMonths ≤ base * (s14r2Months + s14raMonths) :=
        Nat.mul_le_mul_left base (Nat.le_add_left s14raMonths s14r2Months)
      have hDiv : (base * s14raMonths) / (s14r2Months + s14raMonths) ≤
          (base * (s14r2Months + s14raMonths)) / (s14r2Months + s14raMonths) :=
        Nat.div_le_div_right hMul
      rwa [Nat.mul_div_cancel base hPos] at hDiv
  · simp only [shipDisposalClawback]
    exact Nat.min_le_right _ _

/-- A positive interest deduction paid to a non-HK associate requires beneficial ownership,
    overseas tax rate >= borrower's HK reference rate, and (when reference rate > 0) tax actually paid. -/
theorem cap112_interest_gate_requires_bo_and_stt
    (interestPaid overseasRateBps refRateBps : Nat)
    (taxActuallyPaid isBo deferredByLoss : Bool)
    (hPos : (evalInterestGate interestPaid true overseasRateBps refRateBps taxActuallyPaid isBo deferredByLoss).1 > 0) :
    isBo = true ∧ refRateBps ≤ overseasRateBps ∧ (refRateBps > 0 → taxActuallyPaid = true) := by
  unfold evalInterestGate at hPos
  by_cases hZero : interestPaid = 0
  · simp [hZero] at hPos
  · have hBeq : (interestPaid == 0) = false := beq_false_of_ne hZero
    simp only [hBeq, Bool.false_eq_true, ↓reduceIte] at hPos
    cases isBo
    · simp at hPos
    · simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte] at hPos
      by_cases hLt : overseasRateBps < refRateBps
      · simp [hLt] at hPos
      · simp only [hLt, ↓reduceIte] at hPos
        refine ⟨rfl, by omega, ?_⟩
        intro hRefPos
        cases taxActuallyPaid
        · have hCond : (decide (refRateBps > 0) && true) = true := by
            simp [hRefPos]
          simp only [hRefPos, decide_true, Bool.not_false, Bool.and_self, ↓reduceIte] at hPos
          cases deferredByLoss <;> simp at hPos
        · rfl

/-- Ship leasing manager routing: 0% for associated, 8.25% for non-associated (HK$1M OPEX floor),
    and 15% annual election from YA 2025/26 (halved HK$500k OPEX floor). -/
theorem cap112_ship_manager_rate_routing (yaStart : Nat) (hYa : yaStart ≥ ship2026ReformYear) :
    concessionaryRateBps .shipLeasingManager yaStart false true = 0 ∧
    concessionaryRateBps .shipLeasingManager yaStart false false = 825 ∧
    concessionaryRateBps .shipLeasingManager yaStart true true = 1500 ∧
    (substanceReq .shipLeasingManager yaStart false).minOpexCents = 100000000 ∧
    (substanceReq .shipLeasingManager yaStart true).minOpexCents = 50000000 := by
  have hGe : yaStart ≥ shipFirstYear := by
    simp only [shipFirstYear, ship2026ReformYear] at hYa ⊢
    omega
  have hNotLt : ¬ (yaStart < shipFirstYear) := by omega
  simp [concessionaryRateBps, substanceReq, hYa, hNotLt, shipZeroRateBps, halfRateBps,
    shipElective15RateBps, shipManagerStdMinOpexCents, shipManager15MinOpexCents]

/-- Effective profits tax under any special corporate regime never exceeds the 16.5% standard baseline. -/
theorem cap112_effective_tax_le_baseline (inp : SpecialRegimeInput) :
    (evalSpecialRegime inp).effectiveTaxCents ≤ (evalSpecialRegime inp).baselineStandardCorpTaxCents := by
  have h20 : ∀ x : Nat, (x * legacyTaxBasePct) / 100 ≤ x := fun x => by
    simp only [legacyTaxBasePct]; omega
  unfold evalSpecialRegime
  dsimp only
  apply Nat.div_le_div_right
  refine Nat.mul_le_mul ?_ ?_
  · cases hR : inp.regime <;> dsimp only [beq_iff_eq, Bool.and_eq_true, Bool.not_eq_true', decide_eq_true_eq]
    · simp only [Bool.false_eq_true, ↓reduceIte]; exact Nat.le_refl _
    · by_cases hE20 :
          ((decide (inp.yearStart ≥ aircraftFirstYear) && inp.electionMade &&
            (decide (inp.hkFteCount ≥ (substanceReq .aircraftLessor inp.yearStart inp.elect15PctRate).minFte) &&
              decide (inp.hkOpexCents ≥ (substanceReq .aircraftLessor inp.yearStart inp.elect15PctRate).minOpexCents)) &&
            (if inp.yearStart < aircraft2024ReformYear then inp.leaseType == .operatingLease else true) &&
            true) && (inp.leaseType == .operatingLease) &&
            (decide (inp.yearStart < aircraft2024ReformYear) || (inp.acquiredBeforeYa2023_24 && inp.usedBeforeYa2023_24)) &&
            (!inp.connectedForeignAllowance) && (!inp.electedActualBasis)) = true
      · simp only [hE20, ↓reduceIte, Bool.not_true, Bool.and_false, Bool.false_eq_true,
          Nat.zero_add]
        exact h20 _
      · simp only [hE20]; exact Nat.le_refl _
    · simp only [Bool.false_eq_true, ↓reduceIte]; exact Nat.le_refl _
    · by_cases hE20 :
          ((decide (inp.yearStart ≥ shipFirstYear) && inp.electionMade &&
            (decide (inp.hkFteCount ≥ (substanceReq .shipLessor inp.yearStart inp.elect15PctRate).minFte) &&
              decide (inp.hkOpexCents ≥ (substanceReq .shipLessor inp.yearStart inp.elect15PctRate).minOpexCents)) &&
            true && true) && (inp.leaseType == .operatingLease) && decide (inp.yearStart < ship2026ReformYear)) = true
      · have hLt : inp.yearStart < ship2026ReformYear := by
          simp only [Bool.and_eq_true, decide_eq_true_eq] at hE20; exact hE20.2
        have hNotGe : ¬ (inp.yearStart ≥ ship2026ReformYear) := by omega
        simp only [hE20, ↓reduceIte, hNotGe, Bool.false_and, Bool.and_false,
          decide_false, Bool.false_eq_true, Nat.add_zero, Nat.zero_add]
        exact h20 _
      · simp only [hE20]; exact Nat.le_refl _
    · simp only [Bool.false_eq_true, ↓reduceIte]; exact Nat.le_refl _
  · by_cases hElig :
        ((match inp.regime with
          | .qctc => decide (inp.yearStart ≥ qctcFirstYear)
          | .aircraftLessor | .aircraftLeasingManager => decide (inp.yearStart ≥ aircraftFirstYear)
          | .shipLessor | .shipLeasingManager => decide (inp.yearStart ≥ shipFirstYear)) &&
        inp.electionMade &&
        (decide (inp.hkFteCount ≥ (substanceReq inp.regime inp.yearStart inp.elect15PctRate).minFte) &&
          decide (inp.hkOpexCents ≥ (substanceReq inp.regime inp.yearStart inp.elect15PctRate).minOpexCents)) &&
        (match inp.regime with
          | .aircraftLessor => if inp.yearStart < aircraft2024ReformYear then inp.leaseType == .operatingLease else true
          | _ => true) &&
        (match inp.regime with
          | .qctc => (!inp.isFinancialInstitution) && inp.centralMgmtControlInHk &&
              (match inp.qctcTrack with
               | .safeHarbour1yr | .safeHarbour3yr =>
                   decide (inp.qctcTotalProfitsCents > 0) &&
                   decide (inp.qctcCtpCents * 100 ≥ inp.qctcTotalProfitsCents * qctcSafeHarbourPct) &&
                   (decide (inp.qctcTotalAssetsCents > 0) &&
                   decide (inp.qctcCtaCents * 100 ≥ inp.qctcTotalAssetsCents * qctcSafeHarbourPct))
               | .dedicated | .commissionerDetermination => true)
          | _ => true)) = true
    · simp only [hElig, ↓reduceIte]
      exact Nat.le_of_lt (cap112_concession_le_standard_corp _ _ _ _)
    · simp only [hElig]
      exact Nat.le_refl _

/-- QCTC eligibility under safe harbour (1-year or 3-year) requires strictly positive totals
    and exact >= 75% ratios for both Corporate Treasury Profits and Corporate Treasury Assets. -/
theorem cap112_qctc_safe_harbour_requires_75pct (inp : SpecialRegimeInput)
    (hReg : inp.regime = .qctc)
    (hTrack : inp.qctcTrack = .safeHarbour1yr ∨ inp.qctcTrack = .safeHarbour3yr)
    (hElig : (evalSpecialRegime inp).concessionEligible = true) :
    0 < inp.qctcTotalProfitsCents ∧
    inp.qctcTotalProfitsCents * 75 ≤ inp.qctcCtpCents * 100 ∧
    0 < inp.qctcTotalAssetsCents ∧
    inp.qctcTotalAssetsCents * 75 ≤ inp.qctcCtaCents * 100 := by
  simp only [evalSpecialRegime, hReg, Bool.and_eq_true, decide_eq_true_eq] at hElig
  have hQctc := hElig.2
  rcases hTrack with hT | hT <;>
    simp only [hT, Bool.and_eq_true, decide_eq_true_eq, qctcSafeHarbourPct] at hQctc <;>
    exact ⟨hQctc.2.1.1, of_decide_eq_true hQctc.2.1.2, hQctc.2.2.1, of_decide_eq_true hQctc.2.2.2⟩

/-! ## CLI Wiring -/

def specialRegimeLeanTheorems : List String := [
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_concession_le_standard_corp",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_aircraft_20pct_base_gate",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_substance_gate_monotone",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_ship_s14rh_clawback_bounded",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_interest_gate_requires_bo_and_stt",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_ship_manager_rate_routing",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_effective_tax_le_baseline",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_qctc_safe_harbour_requires_75pct"
]

private def parseNatIn (field : String) (lo hi : Nat) (s : String) : Except String Nat :=
  match s.toNat? with
  | some n => if lo ≤ n && n ≤ hi then .ok n else .error s!"{field} out of range [{lo}, {hi}]: {s}"
  | none => .error s!"Invalid integer for {field}: {s}"

private def parseFlag (field : String) (s : String) : Except String Bool :=
  match s with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"Invalid boolean flag for {field} (expected 0 or 1): {s}"

def evalSpecialRegimeCli (args : List String) : Except String String := do
  let arr := args.toArray
  if h : arr.size ≠ 33 then
    throw "Usage: hk-rules cap112-special-regimes <33 positional args>"
  else
    have hlt : ∀ i, i < 33 → i < arr.size := fun i hi => by omega
    let regS := arr[0]'(hlt 0 (by omega))
    let yaS := arr[1]'(hlt 1 (by omega))
    let profS := arr[2]'(hlt 2 (by omega))
    let fteS := arr[3]'(hlt 3 (by omega))
    let opexS := arr[4]'(hlt 4 (by omega))
    let elecS := arr[5]'(hlt 5 (by omega))
    let e15S := arr[6]'(hlt 6 (by omega))
    let fiS := arr[7]'(hlt 7 (by omega))
    let cmcS := arr[8]'(hlt 8 (by omega))
    let trackS := arr[9]'(hlt 9 (by omega))
    let ctpS := arr[10]'(hlt 10 (by omega))
    let tprofS := arr[11]'(hlt 11 (by omega))
    let ctaS := arr[12]'(hlt 12 (by omega))
    let tassS := arr[13]'(hlt 13 (by omega))
    let leaseS := arr[14]'(hlt 14 (by omega))
    let acqPreS := arr[15]'(hlt 15 (by omega))
    let usedPreS := arr[16]'(hlt 16 (by omega))
    let elecActS := arr[17]'(hlt 17 (by omega))
    let connForeignS := arr[18]'(hlt 18 (by omega))
    let acqCostS := arr[19]'(hlt 19 (by omega))
    let notAllowS := arr[20]'(hlt 20 (by omega))
    let priorYrsS := arr[21]'(hlt 21 (by omega))
    let dispS := arr[22]'(hlt 22 (by omega))
    let mR2S := arr[23]'(hlt 23 (by omega))
    let mRAS := arr[24]'(hlt 24 (by omega))
    let priorDaS := arr[25]'(hlt 25 (by omega))
    let isAssocS := arr[26]'(hlt 26 (by omega))
    let intPaidS := arr[27]'(hlt 27 (by omega))
    let nonHkAssocS := arr[28]'(hlt 28 (by omega))
    let oRateS := arr[29]'(hlt 29 (by omega))
    let taxPaidS := arr[30]'(hlt 30 (by omega))
    let isBoS := arr[31]'(hlt 31 (by omega))
    let defLossS := arr[32]'(hlt 32 (by omega))
    let some regime := parseRegime? regS
      | throw s!"Unsupported regime: {regS}"
    let some qctcTrack := parseQctcTrack? trackS
      | throw s!"Unsupported qctc_track: {trackS}"
    let some leaseType := parseLeaseType? leaseS
      | throw s!"Unsupported lease_type: {leaseS}"
    let ya ← parseNatIn "year_of_assessment_start" 2016 2100 yaS
    let inp : SpecialRegimeInput := {
      regime := regime
      yearStart := ya
      qualifyingProfitsCents := ← parseNatIn "qualifying_profits_cents" 0 (10 ^ 16) profS
      hkFteCount := ← parseNatIn "hk_fte_count" 0 100000 fteS
      hkOpexCents := ← parseNatIn "hk_opex_cents" 0 (10 ^ 16) opexS
      electionMade := ← parseFlag "election_made" elecS
      elect15PctRate := ← parseFlag "elect_15pct_rate" e15S
      isFinancialInstitution := ← parseFlag "is_financial_institution" fiS
      centralMgmtControlInHk := ← parseFlag "central_mgmt_control_in_hk" cmcS
      qctcTrack := qctcTrack
      qctcCtpCents := ← parseNatIn "qctc_ctp_cents" 0 (10 ^ 16) ctpS
      qctcTotalProfitsCents := ← parseNatIn "qctc_total_profits_cents" 0 (10 ^ 16) tprofS
      qctcCtaCents := ← parseNatIn "qctc_cta_cents" 0 (10 ^ 16) ctaS
      qctcTotalAssetsCents := ← parseNatIn "qctc_total_assets_cents" 0 (10 ^ 16) tassS
      leaseType := leaseType
      acquiredBeforeYa2023_24 := ← parseFlag "acquired_before_ya_2023_24" acqPreS
      usedBeforeYa2023_24 := ← parseFlag "used_in_qualifying_before_ya_2023_24" usedPreS
      electedActualBasis := ← parseFlag "elected_actual_basis" elecActS
      connectedForeignAllowance := ← parseFlag "connected_person_unclawedback_foreign_allowance" connForeignS
      acquisitionCostCents := ← parseNatIn "acquisition_cost_cents" 0 (10 ^ 16) acqCostS
      notionalAllowanceCents := ← parseNatIn "notional_allowance_cents" 0 (10 ^ 16) notAllowS
      priorS14r2Years := ← parseNatIn "prior_s14r2_years" 0 50 priorYrsS
      disposalConsiderationCents := ← parseNatIn "disposal_consideration_cents" 0 (10 ^ 16) dispS
      s14r2CompletedMonths := ← parseNatIn "s14r2_completed_months" 0 1200 mR2S
      s14raCompletedMonths := ← parseNatIn "s14ra_completed_months" 0 1200 mRAS
      priorDaGrantedCents := ← parseNatIn "prior_da_granted_cents" 0 (10 ^ 16) priorDaS
      isAssociatedManagement := ← parseFlag "is_associated_management" isAssocS
      associatedInterestPaidCents := ← parseNatIn "associated_interest_paid_cents" 0 (10 ^ 16) intPaidS
      lenderIsNonHkAssociate := ← parseFlag "lender_is_non_hk_associate" nonHkAssocS
      lenderOverseasTaxRateBps := ← parseNatIn "lender_overseas_tax_rate_bps" 0 10000 oRateS
      lenderTaxActuallyPaid := ← parseFlag "lender_tax_actually_paid" taxPaidS
      lenderIsBeneficialOwner := ← parseFlag "lender_is_beneficial_owner" isBoS
      lenderDeferredByLoss := ← parseFlag "lender_deferred_by_loss" defLossS
    }
    let r := evalSpecialRegime inp
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr "ird.cap112.special_corporate_regimes"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("regime", jStr regime.toSlug),
      ("year_of_assessment_start", jNat ya),
      ("regime_in_force", jBool r.regimeInForce),
      ("election_made", jBool inp.electionMade),
      ("elect_15pct_applied", jBool r.elect15PctApplied),
      ("lease_type", jStr leaseType.toSlug),
      ("lease_type_eligible", jBool r.leaseTypeEligible),
      ("substance_floor_applies", jBool r.substanceFloorApplies),
      ("min_fte_required", jNat r.minFteRequired),
      ("min_opex_cents_required", jNat r.minOpexCentsRequired),
      ("substance_met", jBool r.substanceMet),
      ("qctc_ctp_safe_harbour_met", jBool r.qctcCtpSafeHarbourMet),
      ("qctc_cta_safe_harbour_met", jBool r.qctcCtaSafeHarbourMet),
      ("qctc_gate_met", jBool r.qctcGateMet),
      ("concession_eligible", jBool r.concessionEligible),
      ("standard_corp_rate_bps", jNat standardCorpRateBps),
      ("concessionary_rate_bps", jNat r.concessionaryRateBps),
      ("applied_tax_rate_bps", jNat r.appliedTaxRateBps),
      ("eligible_for_20pct_tax_base", jBool r.eligibleFor20PctTaxBase),
      ("effective_rate_bps_on_base", jNat r.effectiveRateBpsOnBase),
      ("capex_deduction_cents", jNat r.capexDeductionCents),
      ("disposal_clawback_cap_cents", jNat r.disposalClawbackCapCents),
      ("disposal_clawback_raw_cents", jNat r.disposalClawbackRawCents),
      ("disposal_clawback_cents", jNat r.disposalClawbackCents),
      ("disposal_clawback_capped", jBool r.disposalClawbackCapped),
      ("interest_reference_rate_bps", jNat r.interestReferenceRateBps),
      ("deductible_interest_cents", jNat r.deductibleInterestCents),
      ("disallowed_or_deferred_interest_cents", jNat r.disallowedOrDeferredInterestCents),
      ("interest_deduction_status", jStr r.interestDeductionStatus),
      ("assessable_profits_cents", jNat r.assessableProfitsCents),
      ("effective_tax_cents", jNat r.effectiveTaxCents),
      ("baseline_standard_corp_tax_cents", jNat r.baselineStandardCorpTaxCents),
      ("tax_saving_vs_standard_cents", toString r.taxSavingVsStandardCents),
      ("lean_theorems", jArr (specialRegimeLeanTheorems.map jStr))
    ]

private def runSpecialRegimeCli (args : List String) : IO UInt32 := do
  match evalSpecialRegimeCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap112-special-regimes", runSpecialRegimeCli)
]

end HKRules.Rules.IRD.SpecialCorporateRegimes
