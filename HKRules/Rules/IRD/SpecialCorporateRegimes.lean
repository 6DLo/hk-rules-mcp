/-
  HKRules.Rules.IRD.SpecialCorporateRegimes
  Clean-room formalization of Hong Kong Inland Revenue Ordinance (Cap. 112) special corporate regimes,
  mirroring `eval_corporate_concession` in `hk_rules_mcp/rules/cap112_special_regimes.py`:
  - ss.14C-14F & Sch. 17B: Qualifying Corporate Treasury Centre (QCTC) 8.25% half-rate, non-FI & CMC gates,
    and s.14E 75% 1-year / unweighted multi-year safe harbour rules
  - ss.14G-14N, 14IA-14IG, 14IL-14IM & Sch. 17F (Ord. No. 9 of 2017, s.14H/14J from 2017-04-01; Ord. No. 5 of 2024):
    Aircraft Leasing 8.25%, pre-YA 2023/24 >12-month head-lease gate (s.14G(1)), 20% deemed tax base grandfathering
    (owner-only, s.14I(3)(a)), FTE/OPEX floors, s.14K safe harbour, s.14IL subleases, s.14IM funding leases, and
    financier gates (aircraft disposals out of scope)
  - ss.14O-14ZB, 14PA, 14RA-14RI & Sch. 17FA (Ord. No. 5 of 2020 & Ord. No. 15 of 2026): Ship Leasing
    0% / 8.25% / 15%, pre-YA 2025/26 >12-month head-lease gate (s.14O(1)), s.14U safe harbour, s.14RB
    cost deduction (10% reducing balance), operating-lease-only s.14RG/14RH(2) clawback, and s.14RI subleasing.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.IRD.SpecialCorporateRegimes

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Statutory Constants -/

def bpsDenominator : Nat := 10000
def standardCorpRateBps : Nat := 1650
def halfRateBps : Nat := 825
def shipZeroRateBps : Nat := 0
def shipElective15RateBps : Nat := 1500
def legacyTaxBasePct : Nat := 20
def qctcSafeHarbourPct : Nat := 75
def safeHarbourNum : Nat := 3
def safeHarbourDen : Nat := 4
def notionalAnnualAllowancePct : Nat := 10
def preReformHeadLeaseGtMonths : Nat := 12

def qctcFirstYear : Nat := 2016
def aircraftFirstYear : Nat := 2017
def aircraft2024ReformYear : Nat := 2023
def shipFirstYear : Nat := 2020
def ship2026ReformYear : Nat := 2025

def qctcCommencementKey : Nat := 20160401
def aircraftCommencementKey : Nat := 20170401
def shipCommencementKey : Nat := 20200401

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

def maxShCentsBound : Nat := 1000000000000000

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
  governingDateStr : String := ""
  governingDateKey : Nat := 0
  hasGoverningDate : Bool := false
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
  hasLeaseTerm : Bool := false
  leaseTermMonths : Nat := 0
  isSublease : Bool := false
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
  yearsInHkBusiness : Nat := 0
  shQpY0 : Nat := 0
  shTpY0 : Nat := 0
  shQaY0 : Nat := 0
  shTaY0 : Nat := 0
  shQpY1 : Nat := 0
  shTpY1 : Nat := 0
  shQaY1 : Nat := 0
  shTaY1 : Nat := 0
  shQpY2 : Nat := 0
  shTpY2 : Nat := 0
  shQaY2 : Nat := 0
  shTaY2 : Nat := 0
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
  headLeaseGtMonthsRequired : Nat
  leaseTermEligible : Bool
  substanceFloorApplies : Bool
  minFteRequired : Nat
  minOpexCentsRequired : Nat
  substanceMet : Bool
  qctcCtpSafeHarbourMet : Bool
  qctcCtaSafeHarbourMet : Bool
  qctcGateMet : Bool
  safeHarbourEvaluated : Bool
  safeHarbourSection : String
  oneYearSafeHarbourPassed : Bool
  multiYearSafeHarbourPassed : Bool
  safeHarbourPassed : Bool
  safeHarbourTrack : String
  concessionEligible : Bool
  concessionaryRateBps : Nat
  appliedTaxRateBps : Nat
  eligibleFor20PctTaxBase : Bool
  effectiveRateBpsOnBase : Nat
  capexDeductionCents : Nat
  disposalClawbackBasis : String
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
  standardCorpTaxExclConcessionCapexCents : Nat
  taxSavingVsStandardCents : Int
  deriving Repr, DecidableEq

/-! ## Core Pure Evaluators -/

def reducingBalanceWdvTail (costCents : Nat) (years : Nat) : Nat :=
  match years with
  | 0 => costCents
  | n + 1 => reducingBalanceWdvTail (costCents - (costCents * notionalAnnualAllowancePct) / 100) n

def statutoryCitation : Regime → String
  | .qctc => "Cap. 112 ss. 14C-14F & Sch. 17B (Ord. No. 12 of 2016, gazetted 2016-06-03)"
  | .aircraftLessor =>
    "Cap. 112 ss. 14G-14I, 14IA-14IG, 14IL-14IM & Sch. 17F (Ord. No. 9 of 2017, commenced 2017-04-01, gazetted 2017-07-07; Ord. No. 5 of 2024, 2024-03-01; aircraft disposals out of scope)"
  | .aircraftLeasingManager =>
    "Cap. 112 ss. 14J-14L & Sch. 17F (Ord. No. 9 of 2017, commenced 2017-04-01, gazetted 2017-07-07; Ord. No. 5 of 2024, 2024-03-01)"
  | .shipLessor =>
    "Cap. 112 ss. 14O-14S, 14PA, 14RA-14RI & Sch. 17FA (Ord. No. 5 of 2020, 2020-04-01; Ord. No. 15 of 2026, 2026-12-04)"
  | .shipLeasingManager =>
    "Cap. 112 ss. 14T-14V & Sch. 17FA (Ord. No. 5 of 2020, 2020-04-01; Ord. No. 15 of 2026, 2026-12-04)"

def commencementDateKey : Regime → Nat
  | .qctc => qctcCommencementKey
  | .aircraftLessor | .aircraftLeasingManager => aircraftCommencementKey
  | .shipLessor | .shipLeasingManager => shipCommencementKey

def safeHarbourSection : Regime → String
  | .qctc => "s. 14E & Sch. 17B (CIR s. 14F)"
  | .aircraftLeasingManager => "s. 14K & Sch. 17F (CIR s. 14L)"
  | .shipLeasingManager => "s. 14U & Sch. 17FA (CIR s. 14V)"
  | .aircraftLessor | .shipLessor => ""

def headLeaseGtMonthsReq (r : Regime) (yaStart : Nat) (isSublease : Bool) (lt : LeaseType) : Nat :=
  match r with
  | .aircraftLessor =>
    if yaStart < aircraft2024ReformYear && !isSublease then preReformHeadLeaseGtMonths else 0
  | .shipLessor =>
    if yaStart < ship2026ReformYear && (!isSublease || lt == .fundingLease) then preReformHeadLeaseGtMonths else 0
  | _ => 0

def headLeaseTermOk (r : Regime) (yaStart : Nat) (isSublease : Bool) (lt : LeaseType) (hasTerm : Bool) (termMonths : Nat) : Bool :=
  let req := headLeaseGtMonthsReq r yaStart isSublease lt
  !hasTerm || decide (req == 0) || decide (termMonths > req)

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

def ratioGe75 (q t : Nat) : Bool :=
  decide (0 < t) && decide (safeHarbourDen * q ≥ safeHarbourNum * t)

def avg2Ge75 (q0 t0 q1 t1 : Nat) : Bool :=
  decide (0 < t0) && decide (0 < t1) &&
    decide (safeHarbourDen * (q0 * t1 + q1 * t0) ≥ 2 * safeHarbourNum * t0 * t1)

def avg3Ge75 (q0 t0 q1 t1 q2 t2 : Nat) : Bool :=
  decide (0 < t0) && decide (0 < t1) && decide (0 < t2) &&
    decide (safeHarbourDen * (q0 * t1 * t2 + q1 * t0 * t2 + q2 * t0 * t1) ≥
      3 * safeHarbourNum * t0 * t1 * t2)

structure MultiYearSafeHarbourResult where
  evaluated : Bool
  oneYearPassed : Bool
  multiYearPassed : Bool
  overallPassed : Bool
  track : String
  deriving Repr, DecidableEq

def evalMultiYearSafeHarbour
    (r : Regime) (years : Nat)
    (qp0 tp0 qa0 ta0 qp1 tp1 qa1 ta1 qp2 tp2 qa2 ta2 : Nat) : MultiYearSafeHarbourResult :=
  let applies := years >= 1 && (r == .qctc || r == .aircraftLeasingManager || r == .shipLeasingManager)
  if !applies then
    { evaluated := false, oneYearPassed := false, multiYearPassed := false,
      overallPassed := true, track := "not_evaluated" }
  else
    let oneYr := ratioGe75 qp0 tp0 && ratioGe75 qa0 ta0
    let multiYr :=
      if years == 1 then false
      else if years == 2 then avg2Ge75 qp0 tp0 qp1 tp1 && avg2Ge75 qa0 ta0 qa1 ta1
      else avg3Ge75 qp0 tp0 qp1 tp1 qp2 tp2 && avg3Ge75 qa0 ta0 qa1 ta1 qa2 ta2
    let overall := oneYr || multiYr
    let track :=
      if oneYr then "one_year_safe_harbour"
      else if multiYr && years == 2 then "two_year_average_safe_harbour"
      else if multiYr then "three_year_average_safe_harbour"
      else "failed_safe_harbour_needs_cir_determination"
    { evaluated := true, oneYearPassed := oneYr, multiYearPassed := multiYr,
      overallPassed := overall, track := track }

def monthApportionedClawback (base s14r2Months s14raMonths : Nat) : Nat :=
  let total := s14r2Months + s14raMonths
  if total == 0 then 0 else (base * s14raMonths) / total

def shipDisposalClawback (base s14r2Months s14raMonths cap : Nat) : Nat :=
  Nat.min (monthApportionedClawback base s14r2Months s14raMonths) cap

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
  let yaInForce :=
    match inp.regime with
    | .qctc => decide (inp.yearStart >= qctcFirstYear)
    | .aircraftLessor | .aircraftLeasingManager => decide (inp.yearStart >= aircraftFirstYear)
    | .shipLessor | .shipLeasingManager => decide (inp.yearStart >= shipFirstYear)
  let regimeInForce := yaInForce && (!inp.hasGoverningDate || decide (inp.governingDateKey >= commencementDateKey inp.regime))
  let sReq := substanceReq inp.regime inp.yearStart inp.elect15PctRate
  let subMet := decide (inp.hkFteCount >= sReq.minFte) && decide (inp.hkOpexCents >= sReq.minOpexCents)
  let leaseOk :=
    match inp.regime with
    | .aircraftLessor =>
      if inp.yearStart < aircraft2024ReformYear then inp.leaseType == .operatingLease else true
    | _ => true
  let hlReq := headLeaseGtMonthsReq inp.regime inp.yearStart inp.isSublease inp.leaseType
  let termOk := headLeaseTermOk inp.regime inp.yearStart inp.isSublease inp.leaseType inp.hasLeaseTerm inp.leaseTermMonths
  let sh := evalMultiYearSafeHarbour inp.regime inp.yearsInHkBusiness
    inp.shQpY0 inp.shTpY0 inp.shQaY0 inp.shTaY0
    inp.shQpY1 inp.shTpY1 inp.shQaY1 inp.shTaY1
    inp.shQpY2 inp.shTpY2 inp.shQaY2 inp.shTaY2
  let ctpOk := decide (inp.qctcTotalProfitsCents > 0) &&
    decide (inp.qctcCtpCents * 100 >= inp.qctcTotalProfitsCents * qctcSafeHarbourPct)
  let ctaOk := decide (inp.qctcTotalAssetsCents > 0) &&
    decide (inp.qctcCtaCents * 100 >= inp.qctcTotalAssetsCents * qctcSafeHarbourPct)
  let qctcTrackOk :=
    match inp.qctcTrack with
    | .commissionerDetermination => true
    | .safeHarbour1yr | .safeHarbour3yr =>
      if sh.evaluated then sh.overallPassed else (ctpOk && ctaOk)
    | .dedicated =>
      if sh.evaluated then sh.overallPassed else true
  let qctcOk :=
    match inp.regime with
    | .qctc => (!inp.isFinancialInstitution) && inp.centralMgmtControlInHk && qctcTrackOk
    | _ => true
  let mgrShOk :=
    match inp.regime with
    | .qctc => true
    | _ => if sh.evaluated then sh.overallPassed else true
  let eligible := regimeInForce && inp.electionMade && subMet && leaseOk && termOk && qctcOk && mgrShOk
  let concRate := concessionaryRateBps inp.regime inp.yearStart inp.elect15PctRate inp.isAssociatedManagement
  let appliedRate := if eligible then concRate else standardCorpRateBps
  let elect15Applied :=
    (inp.regime == .shipLessor || inp.regime == .shipLeasingManager) &&
    inp.elect15PctRate && decide (inp.yearStart >= ship2026ReformYear)
  let elig20 :=
    match inp.regime with
    | .aircraftLessor =>
      eligible && (inp.leaseType == .operatingLease) && (!inp.isSublease) &&
      (decide (inp.yearStart < aircraft2024ReformYear) || (inp.acquiredBeforeYa2023_24 && inp.usedBeforeYa2023_24)) &&
      (!inp.connectedForeignAllowance) && (!inp.electedActualBasis)
    | .shipLessor =>
      eligible && (inp.leaseType == .operatingLease) && (!inp.isSublease) && decide (inp.yearStart < ship2026ReformYear)
    | _ => false
  let shipDispYr :=
    inp.regime == .shipLessor && decide (inp.yearStart >= ship2026ReformYear) &&
    inp.leaseType == .operatingLease && decide (inp.disposalConsiderationCents > 0)
  let capexDed :=
    match inp.regime with
    | .aircraftLessor =>
      if eligible && inp.yearStart >= aircraft2024ReformYear && inp.leaseType != .fundingLease && !inp.isSublease && !elig20 then
        inp.acquisitionCostCents - inp.notionalAllowanceCents
      else 0
    | .shipLessor =>
      if eligible && inp.yearStart >= ship2026ReformYear && inp.leaseType == .operatingLease && !inp.isSublease && !shipDispYr then
        reducingBalanceWdvTail inp.acquisitionCostCents inp.priorS14r2Years
      else 0
    | _ => 0
  let clawCap := if inp.regime == .shipLessor then capexDed + inp.priorDaGrantedCents else 0
  let rawClaw :=
    if shipDispYr then
      if inp.s14r2CompletedMonths > 0 then
        monthApportionedClawback inp.disposalConsiderationCents inp.s14r2CompletedMonths inp.s14raCompletedMonths
      else
        inp.disposalConsiderationCents
    else 0
  let clawBasis :=
    if shipDispYr then
      if inp.s14r2CompletedMonths > 0 then "s14rh2_apportioned" else "s14rg_unapportioned"
    else "none"
  let claw := if shipDispYr then Nat.min rawClaw clawCap else 0
  let clawCapped := shipDispYr && decide (rawClaw > clawCap)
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
  let exclCapexTax := ((inp.qualifyingProfitsCents - dedInt) * standardCorpRateBps) / bpsDenominator
  let saving : Int := (baseTax : Int) - (effTax : Int)
  {
    regimeInForce := regimeInForce
    elect15PctApplied := elect15Applied
    leaseTypeEligible := leaseOk
    headLeaseGtMonthsRequired := hlReq
    leaseTermEligible := termOk
    substanceFloorApplies := sReq.floorApplies
    minFteRequired := sReq.minFte
    minOpexCentsRequired := sReq.minOpexCents
    substanceMet := subMet
    qctcCtpSafeHarbourMet := ctpOk
    qctcCtaSafeHarbourMet := ctaOk
    qctcGateMet := qctcOk
    safeHarbourEvaluated := sh.evaluated
    safeHarbourSection := safeHarbourSection inp.regime
    oneYearSafeHarbourPassed := sh.oneYearPassed
    multiYearSafeHarbourPassed := sh.multiYearPassed
    safeHarbourPassed := sh.overallPassed
    safeHarbourTrack := sh.track
    concessionEligible := eligible
    concessionaryRateBps := concRate
    appliedTaxRateBps := appliedRate
    eligibleFor20PctTaxBase := elig20
    effectiveRateBpsOnBase := effRateOnBase
    capexDeductionCents := capexDed
    disposalClawbackBasis := clawBasis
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
    standardCorpTaxExclConcessionCapexCents := exclCapexTax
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
  exact ⟨hElig.1.1.1.1.2, hElig.1.1.2, hElig.1.2, hElig.2⟩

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
        · simp only [hRefPos, decide_true, Bool.not_false, Bool.and_self, ↓reduceIte] at hPos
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
  have hRate : (evalSpecialRegime inp).appliedTaxRateBps ≤ standardCorpRateBps := by
    unfold evalSpecialRegime
    dsimp only
    cases hElig :
        ((match inp.regime with
          | .qctc => decide (inp.yearStart ≥ qctcFirstYear)
          | .aircraftLessor | .aircraftLeasingManager => decide (inp.yearStart ≥ aircraftFirstYear)
          | .shipLessor | .shipLeasingManager => decide (inp.yearStart ≥ shipFirstYear)) &&
        (!inp.hasGoverningDate || decide (inp.governingDateKey ≥ commencementDateKey inp.regime)) &&
        inp.electionMade &&
        (decide (inp.hkFteCount ≥ (substanceReq inp.regime inp.yearStart inp.elect15PctRate).minFte) &&
          decide (inp.hkOpexCents ≥ (substanceReq inp.regime inp.yearStart inp.elect15PctRate).minOpexCents)) &&
        (match inp.regime with
          | .aircraftLessor => if inp.yearStart < aircraft2024ReformYear then inp.leaseType == .operatingLease else true
          | _ => true) &&
        headLeaseTermOk inp.regime inp.yearStart inp.isSublease inp.leaseType inp.hasLeaseTerm inp.leaseTermMonths &&
        (match inp.regime with
          | .qctc => (!inp.isFinancialInstitution) && inp.centralMgmtControlInHk &&
              (match inp.qctcTrack with
               | .commissionerDetermination => true
               | .safeHarbour1yr | .safeHarbour3yr =>
                   if (evalMultiYearSafeHarbour inp.regime inp.yearsInHkBusiness
                        inp.shQpY0 inp.shTpY0 inp.shQaY0 inp.shTaY0
                        inp.shQpY1 inp.shTpY1 inp.shQaY1 inp.shTaY1
                        inp.shQpY2 inp.shTpY2 inp.shQaY2 inp.shTaY2).evaluated
                   then (evalMultiYearSafeHarbour inp.regime inp.yearsInHkBusiness
                        inp.shQpY0 inp.shTpY0 inp.shQaY0 inp.shTaY0
                        inp.shQpY1 inp.shTpY1 inp.shQaY1 inp.shTaY1
                        inp.shQpY2 inp.shTpY2 inp.shQaY2 inp.shTaY2).overallPassed
                   else decide (inp.qctcTotalProfitsCents > 0) &&
                        decide (inp.qctcCtpCents * 100 ≥ inp.qctcTotalProfitsCents * qctcSafeHarbourPct) &&
                        (decide (inp.qctcTotalAssetsCents > 0) &&
                        decide (inp.qctcCtaCents * 100 ≥ inp.qctcTotalAssetsCents * qctcSafeHarbourPct))
               | .dedicated =>
                   if (evalMultiYearSafeHarbour inp.regime inp.yearsInHkBusiness
                        inp.shQpY0 inp.shTpY0 inp.shQaY0 inp.shTaY0
                        inp.shQpY1 inp.shTpY1 inp.shQaY1 inp.shTaY1
                        inp.shQpY2 inp.shTpY2 inp.shQaY2 inp.shTaY2).evaluated
                   then (evalMultiYearSafeHarbour inp.regime inp.yearsInHkBusiness
                        inp.shQpY0 inp.shTpY0 inp.shQaY0 inp.shTaY0
                        inp.shQpY1 inp.shTpY1 inp.shQaY1 inp.shTaY1
                        inp.shQpY2 inp.shTpY2 inp.shQaY2 inp.shTaY2).overallPassed
                   else true)
          | _ => true) &&
        (match inp.regime with
          | .qctc => true
          | _ => if (evalMultiYearSafeHarbour inp.regime inp.yearsInHkBusiness
                        inp.shQpY0 inp.shTpY0 inp.shQaY0 inp.shTaY0
                        inp.shQpY1 inp.shTpY1 inp.shQaY1 inp.shTaY1
                        inp.shQpY2 inp.shTpY2 inp.shQaY2 inp.shTaY2).evaluated
                 then (evalMultiYearSafeHarbour inp.regime inp.yearsInHkBusiness
                        inp.shQpY0 inp.shTpY0 inp.shQaY0 inp.shTaY0
                        inp.shQpY1 inp.shTpY1 inp.shQaY1 inp.shTaY1
                        inp.shQpY2 inp.shTpY2 inp.shQaY2 inp.shTaY2).overallPassed
                 else true))
    · exact Nat.le_refl _
    · exact Nat.le_of_lt (cap112_concession_le_standard_corp _ _ _ _)
  have hBase : (evalSpecialRegime inp).assessableProfitsCents ≤
      (inp.qualifyingProfitsCents + (evalSpecialRegime inp).disposalClawbackCents) -
      ((evalSpecialRegime inp).capexDeductionCents + (evalSpecialRegime inp).deductibleInterestCents) := by
    by_cases hE20 : (evalSpecialRegime inp).eligibleFor20PctTaxBase = true
    · cases hR : inp.regime
      · simp [evalSpecialRegime, hR] at hE20
      · have hCap : (evalSpecialRegime inp).capexDeductionCents = 0 := by
          unfold evalSpecialRegime at hE20 ⊢
          simp only [hR] at hE20 ⊢
          rw [hE20]
          simp
        have hClaw : (evalSpecialRegime inp).disposalClawbackCents = 0 := by
          simp [evalSpecialRegime, hR]
        have hAss : (evalSpecialRegime inp).assessableProfitsCents =
            ((inp.qualifyingProfitsCents - (evalSpecialRegime inp).deductibleInterestCents) *
              legacyTaxBasePct) / 100 := by
          unfold evalSpecialRegime at hE20 ⊢
          simp only [hR] at hE20 ⊢
          rw [hE20]; rfl
        rw [hAss, hClaw, hCap, Nat.add_zero, Nat.zero_add]
        exact h20 _
      · simp [evalSpecialRegime, hR] at hE20
      · have hLt : inp.yearStart < ship2026ReformYear := by
          simp only [evalSpecialRegime, hR, Bool.and_eq_true, decide_eq_true_eq] at hE20
          exact hE20.2
        have hNotGe : ¬ (inp.yearStart ≥ ship2026ReformYear) := by omega
        have hCap : (evalSpecialRegime inp).capexDeductionCents = 0 := by
          simp [evalSpecialRegime, hR, hNotGe]
        have hClaw : (evalSpecialRegime inp).disposalClawbackCents = 0 := by
          simp [evalSpecialRegime, hR, hNotGe]
        have hAss : (evalSpecialRegime inp).assessableProfitsCents =
            ((inp.qualifyingProfitsCents - (evalSpecialRegime inp).deductibleInterestCents) *
              legacyTaxBasePct) / 100 := by
          unfold evalSpecialRegime at hE20 ⊢
          simp only [hR] at hE20 ⊢
          rw [hE20]; rfl
        rw [hAss, hClaw, hCap, Nat.add_zero, Nat.zero_add]
        exact h20 _
      · simp [evalSpecialRegime, hR] at hE20
    · have hF : (evalSpecialRegime inp).eligibleFor20PctTaxBase = false :=
        Bool.eq_false_iff.mpr hE20
      have hAss : (evalSpecialRegime inp).assessableProfitsCents =
          (inp.qualifyingProfitsCents + (evalSpecialRegime inp).disposalClawbackCents) -
          ((evalSpecialRegime inp).capexDeductionCents + (evalSpecialRegime inp).deductibleInterestCents) := by
        unfold evalSpecialRegime at hF ⊢
        dsimp only at hF ⊢
        rw [hF]; rfl
      rw [hAss]
      exact Nat.le_refl _
  have h1 : (evalSpecialRegime inp).effectiveTaxCents =
      ((evalSpecialRegime inp).assessableProfitsCents *
        (evalSpecialRegime inp).appliedTaxRateBps) / bpsDenominator := by
    rfl
  have h2 : (evalSpecialRegime inp).baselineStandardCorpTaxCents =
      (((inp.qualifyingProfitsCents + (evalSpecialRegime inp).disposalClawbackCents) -
        ((evalSpecialRegime inp).capexDeductionCents + (evalSpecialRegime inp).deductibleInterestCents)) *
        standardCorpRateBps) / bpsDenominator := by
    rfl
  rw [h1, h2]
  exact Nat.div_le_div_right (Nat.mul_le_mul hBase hRate)

/-- QCTC eligibility under safe harbour (1-year or 3-year) without multi-year inputs requires strictly
    positive totals and exact >= 75% ratios for both Corporate Treasury Profits and Assets. -/
theorem cap112_qctc_safe_harbour_requires_75pct (inp : SpecialRegimeInput)
    (hReg : inp.regime = .qctc)
    (hLegacy : inp.yearsInHkBusiness = 0)
    (hTrack : inp.qctcTrack = .safeHarbour1yr ∨ inp.qctcTrack = .safeHarbour3yr)
    (hElig : (evalSpecialRegime inp).concessionEligible = true) :
    0 < inp.qctcTotalProfitsCents ∧
    inp.qctcTotalProfitsCents * 75 ≤ inp.qctcCtpCents * 100 ∧
    0 < inp.qctcTotalAssetsCents ∧
    inp.qctcTotalAssetsCents * 75 ≤ inp.qctcCtaCents * 100 := by
  have hEvalFalse :
      (evalMultiYearSafeHarbour .qctc 0
        inp.shQpY0 inp.shTpY0 inp.shQaY0 inp.shTaY0
        inp.shQpY1 inp.shTpY1 inp.shQaY1 inp.shTaY1
        inp.shQpY2 inp.shTpY2 inp.shQaY2 inp.shTaY2).evaluated = false := by
    simp [evalMultiYearSafeHarbour]
  simp only [evalSpecialRegime, hReg, hLegacy, hEvalFalse, Bool.false_eq_true, ↓reduceIte,
    Bool.and_eq_true, decide_eq_true_eq, qctcSafeHarbourPct] at hElig
  have hQctc := hElig.1.2.2
  rcases hTrack with hT | hT <;>
    simp only [hT, Bool.and_eq_true, decide_eq_true_eq] at hQctc <;>
    exact ⟨hQctc.1.1, of_decide_eq_true hQctc.1.2, hQctc.2.1, of_decide_eq_true hQctc.2.2⟩

/-- Exact characterization of the 75% (3/4) safe harbour ratio test across ss. 14E / 14K / 14U. -/
theorem cap112_safe_harbour_ratio_ge_75_iff (q t : Nat) :
    ratioGe75 q t = true ↔ 0 < t ∧ safeHarbourDen * q ≥ safeHarbourNum * t := by
  unfold ratioGe75
  simp only [Bool.and_eq_true, decide_eq_true_eq]

/-- Safe harbour ratio test is monotone in qualifying numerator. -/
theorem cap112_safe_harbour_monotone (q1 q2 t : Nat) (hq : q1 ≤ q2)
    (h : ratioGe75 q1 t = true) : ratioGe75 q2 t = true := by
  unfold ratioGe75 at h ⊢
  simp only [Bool.and_eq_true, decide_eq_true_eq] at h ⊢
  exact ⟨h.1, Nat.le_trans h.2 (Nat.mul_le_mul_left safeHarbourDen hq)⟩

/-- Passing the 1-year safe harbour guarantees overall safe harbour passage across ss. 14E / 14K / 14U. -/
theorem cap112_safe_harbour_one_year_implies_overall
    (r : Regime) (years : Nat)
    (qp0 tp0 qa0 ta0 qp1 tp1 qa1 ta1 qp2 tp2 qa2 ta2 : Nat)
    (h1 : (evalMultiYearSafeHarbour r years qp0 tp0 qa0 ta0 qp1 tp1 qa1 ta1 qp2 tp2 qa2 ta2).oneYearPassed = true) :
    (evalMultiYearSafeHarbour r years qp0 tp0 qa0 ta0 qp1 tp1 qa1 ta1 qp2 tp2 qa2 ta2).overallPassed = true ∧
    (evalMultiYearSafeHarbour r years qp0 tp0 qa0 ta0 qp1 tp1 qa1 ta1 qp2 tp2 qa2 ta2).track = "one_year_safe_harbour" := by
  unfold evalMultiYearSafeHarbour at h1 ⊢
  dsimp only at h1 ⊢
  by_cases hNot : (!(decide (years ≥ 1) && (r == .qctc || r == .aircraftLeasingManager || r == .shipLeasingManager))) = true
  · simp [hNot] at h1
  · have hF : (!(decide (years ≥ 1) && (r == .qctc || r == .aircraftLeasingManager || r == .shipLeasingManager))) = false :=
      Bool.eq_false_iff.mpr hNot
    simp only [hF, Bool.false_eq_true, ↓reduceIte] at h1 ⊢
    rw [h1]
    simp

/-- Pre-reform non-sublease head leases (aircraft s.14G(1) pre-YA 2023/24, ship s.14O(1) pre-YA 2025/26)
    and pre-YA 2025/26 ship funding-lease sub-leases require strictly more than 12 months (12 fails, 13 passes). -/
theorem cap112_head_lease_term_gt_12_gate (yaStart : Nat) :
    (yaStart < aircraft2024ReformYear →
      headLeaseTermOk .aircraftLessor yaStart false .operatingLease true 12 = false ∧
      headLeaseTermOk .aircraftLessor yaStart false .operatingLease true 13 = true) ∧
    (yaStart < ship2026ReformYear →
      headLeaseTermOk .shipLessor yaStart false .operatingLease true 12 = false ∧
      headLeaseTermOk .shipLessor yaStart false .operatingLease true 13 = true ∧
      headLeaseTermOk .shipLessor yaStart true .fundingLease true 12 = false ∧
      headLeaseTermOk .shipLessor yaStart true .fundingLease true 13 = true) := by
  constructor
  · intro h
    simp [headLeaseTermOk, headLeaseGtMonthsReq, preReformHeadLeaseGtMonths, h]
  · intro h
    simp [headLeaseTermOk, headLeaseGtMonthsReq, preReformHeadLeaseGtMonths, h]

/-- Ship disposal clawback (ss. 14RG & 14RH(2)) applies strictly to operating leases. -/
theorem cap112_ship_clawback_operating_only (inp : SpecialRegimeInput)
    (hNonOp : inp.leaseType ≠ .operatingLease) :
    (evalSpecialRegime inp).disposalClawbackCents = 0 ∧
    (evalSpecialRegime inp).disposalClawbackBasis = "none" := by
  have hBeq : (inp.leaseType == .operatingLease) = false := beq_false_of_ne hNonOp
  unfold evalSpecialRegime
  simp [hBeq]

/-! ## CLI Wiring -/

def specialRegimeLeanTheorems : List String := [
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_concession_le_standard_corp",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_aircraft_20pct_base_gate",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_substance_gate_monotone",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_ship_s14rh_clawback_bounded",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_interest_gate_requires_bo_and_stt",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_ship_manager_rate_routing",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_effective_tax_le_baseline",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_qctc_safe_harbour_requires_75pct",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_safe_harbour_ratio_ge_75_iff",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_safe_harbour_monotone",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_safe_harbour_one_year_implies_overall",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_head_lease_term_gt_12_gate",
  "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_ship_clawback_operating_only"
]

private def isAsciiDigit (c : Char) : Bool :=
  c.val.toNat ≥ 48 && c.val.toNat ≤ 57

private def parseNatIn (field : String) (lo hi : Nat) (s : String) : Except String Nat :=
  if s.isEmpty || !(s.all isAsciiDigit) then
    .error s!"Invalid integer for {field}: {s}"
  else
    match s.toNat? with
    | some n => if lo ≤ n && n ≤ hi then .ok n else .error s!"{field} out of range [{lo}, {hi}]: {s}"
    | none => .error s!"Invalid integer for {field}: {s}"

private def parseFlag (field : String) (s : String) : Except String Bool :=
  match s with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"Invalid boolean flag for {field} (expected 0 or 1): {s}"

private def parseCanonicalIsoOpt (field : String) (s : String) : Except String (Bool × String × Nat) :=
  if s.isEmpty then .ok (false, "", 0)
  else if s.length != 10 then .error s!"{field} must be canonical ISO YYYY-MM-DD"
  else
    match s.splitOn "-" with
    | [yStr, mStr, dStr] =>
      if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
          yStr.all isAsciiDigit && mStr.all isAsciiDigit && dStr.all isAsciiDigit then
        match parseISO s with
        | some d =>
          if d.toISO == s then .ok (true, d.toISO, d.toKey)
          else .error s!"{field} must be canonical ISO YYYY-MM-DD"
        | none => .error s!"Invalid calendar date for {field}: {s}"
      else
        .error s!"{field} must be canonical ISO YYYY-MM-DD"
    | _ => .error s!"{field} must be canonical ISO YYYY-MM-DD"

private def renderSpecialRegimeResult (inp : SpecialRegimeInput) (r : SpecialRegimeResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr "ird.cap112.special_corporate_regimes"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("regime", jStr inp.regime.toSlug),
    ("year_of_assessment_start", jNat inp.yearStart),
    ("governing_date", jStr inp.governingDateStr),
    ("statutory_citation", jStr (statutoryCitation inp.regime)),
    ("regime_in_force", jBool r.regimeInForce),
    ("election_made", jBool inp.electionMade),
    ("elect_15pct_applied", jBool r.elect15PctApplied),
    ("lease_type", jStr inp.leaseType.toSlug),
    ("lease_type_eligible", jBool r.leaseTypeEligible),
    ("head_lease_gt_months_required", jNat r.headLeaseGtMonthsRequired),
    ("lease_term_eligible", jBool r.leaseTermEligible),
    ("is_sublease", jBool inp.isSublease),
    ("substance_floor_applies", jBool r.substanceFloorApplies),
    ("min_fte_required", jNat r.minFteRequired),
    ("min_opex_cents_required", jNat r.minOpexCentsRequired),
    ("substance_met", jBool r.substanceMet),
    ("qctc_ctp_safe_harbour_met", jBool r.qctcCtpSafeHarbourMet),
    ("qctc_cta_safe_harbour_met", jBool r.qctcCtaSafeHarbourMet),
    ("qctc_gate_met", jBool r.qctcGateMet),
    ("safe_harbour_evaluated", jBool r.safeHarbourEvaluated),
    ("safe_harbour_section", jStr r.safeHarbourSection),
    ("one_year_safe_harbour_passed", jBool r.oneYearSafeHarbourPassed),
    ("multi_year_safe_harbour_passed", jBool r.multiYearSafeHarbourPassed),
    ("safe_harbour_passed", jBool r.safeHarbourPassed),
    ("safe_harbour_track", jStr r.safeHarbourTrack),
    ("concession_eligible", jBool r.concessionEligible),
    ("standard_corp_rate_bps", jNat standardCorpRateBps),
    ("concessionary_rate_bps", jNat r.concessionaryRateBps),
    ("applied_tax_rate_bps", jNat r.appliedTaxRateBps),
    ("eligible_for_20pct_tax_base", jBool r.eligibleFor20PctTaxBase),
    ("effective_rate_bps_on_base", jNat r.effectiveRateBpsOnBase),
    ("capex_deduction_cents", jNat r.capexDeductionCents),
    ("disposal_clawback_basis", jStr r.disposalClawbackBasis),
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
    ("standard_corp_tax_excl_concession_capex_cents", jNat r.standardCorpTaxExclConcessionCapexCents),
    ("tax_saving_vs_standard_cents", toString r.taxSavingVsStandardCents),
    ("lean_theorems", jArr (specialRegimeLeanTheorems.map jStr))
  ]

def evalSpecialRegimeCli (args : List String) : Except String String := do
  let arr := args.toArray
  if h : arr.size ≠ 33 ∧ arr.size ≠ 49 then
    throw "Usage: hk-rules cap112-special-regimes <33 or 49 positional args>"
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
    let (hasGov, govStr, govKey, hasTerm, termVal, isSub, yrsHk,
         qp0, tp0, qa0, ta0, qp1, tp1, qa1, ta1, qp2, tp2, qa2, ta2) ←
      if h49 : arr.size = 49 then do
        have hlt49 : ∀ i, i < 49 → i < arr.size := fun i hi => by omega
        let (hg, gs, gk) ← parseCanonicalIsoOpt "governing_date" (arr[33]'(hlt49 33 (by omega)))
        let termS := arr[34]'(hlt49 34 (by omega))
        let (ht, tv) ←
          if termS.isEmpty then .ok (false, 0)
          else do
            let n ← parseNatIn "lease_term_months" 0 1200 termS
            .ok (true, n)
        let sub ← parseFlag "is_sublease" (arr[35]'(hlt49 35 (by omega)))
        let yrs ← parseNatIn "years_in_hk_business" 0 200 (arr[36]'(hlt49 36 (by omega)))
        let qp0 ← parseNatIn "sh_qp_y0_cents" 0 maxShCentsBound (arr[37]'(hlt49 37 (by omega)))
        let tp0 ← parseNatIn "sh_tp_y0_cents" 0 maxShCentsBound (arr[38]'(hlt49 38 (by omega)))
        let qa0 ← parseNatIn "sh_qa_y0_cents" 0 maxShCentsBound (arr[39]'(hlt49 39 (by omega)))
        let ta0 ← parseNatIn "sh_ta_y0_cents" 0 maxShCentsBound (arr[40]'(hlt49 40 (by omega)))
        let qp1 ← parseNatIn "sh_qp_y1_cents" 0 maxShCentsBound (arr[41]'(hlt49 41 (by omega)))
        let tp1 ← parseNatIn "sh_tp_y1_cents" 0 maxShCentsBound (arr[42]'(hlt49 42 (by omega)))
        let qa1 ← parseNatIn "sh_qa_y1_cents" 0 maxShCentsBound (arr[43]'(hlt49 43 (by omega)))
        let ta1 ← parseNatIn "sh_ta_y1_cents" 0 maxShCentsBound (arr[44]'(hlt49 44 (by omega)))
        let qp2 ← parseNatIn "sh_qp_y2_cents" 0 maxShCentsBound (arr[45]'(hlt49 45 (by omega)))
        let tp2 ← parseNatIn "sh_tp_y2_cents" 0 maxShCentsBound (arr[46]'(hlt49 46 (by omega)))
        let qa2 ← parseNatIn "sh_qa_y2_cents" 0 maxShCentsBound (arr[47]'(hlt49 47 (by omega)))
        let ta2 ← parseNatIn "sh_ta_y2_cents" 0 maxShCentsBound (arr[48]'(hlt49 48 (by omega)))
        if yrs >= 1 then
          if qp0 > tp0 then throw "sh_qp_y0_cents must not exceed sh_tp_y0_cents"
          if qa0 > ta0 then throw "sh_qa_y0_cents must not exceed sh_ta_y0_cents"
          if qp1 > tp1 then throw "sh_qp_y1_cents must not exceed sh_tp_y1_cents"
          if qa1 > ta1 then throw "sh_qa_y1_cents must not exceed sh_ta_y1_cents"
          if qp2 > tp2 then throw "sh_qp_y2_cents must not exceed sh_tp_y2_cents"
          if qa2 > ta2 then throw "sh_qa_y2_cents must not exceed sh_ta_y2_cents"
          if regime == .qctc && qctcTrack == .dedicated then
            if qp0 < tp0 || qa0 < ta0 then
              throw "qctc_track='dedicated' is incompatible with non-100% corporate treasury profits or assets"
            if yrs >= 2 && (qp1 < tp1 || qa1 < ta1) then
              throw "qctc_track='dedicated' is incompatible with non-100% corporate treasury profits or assets"
            if yrs >= 3 && (qp2 < tp2 || qa2 < ta2) then
              throw "qctc_track='dedicated' is incompatible with non-100% corporate treasury profits or assets"
        .ok (hg, gs, gk, ht, tv, sub, yrs, qp0, tp0, qa0, ta0, qp1, tp1, qa1, ta1, qp2, tp2, qa2, ta2)
      else
        .ok (false, "", 0, false, 0, false, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    let inp : SpecialRegimeInput := {
      regime := regime
      yearStart := ya
      governingDateStr := govStr
      governingDateKey := govKey
      hasGoverningDate := hasGov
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
      hasLeaseTerm := hasTerm
      leaseTermMonths := termVal
      isSublease := isSub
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
      yearsInHkBusiness := yrsHk
      shQpY0 := qp0
      shTpY0 := tp0
      shQaY0 := qa0
      shTaY0 := ta0
      shQpY1 := qp1
      shTpY1 := tp1
      shQaY1 := qa1
      shTaY1 := ta1
      shQpY2 := qp2
      shTpY2 := tp2
      shQaY2 := qa2
      shTaY2 := ta2
    }
    return renderSpecialRegimeResult inp (evalSpecialRegime inp)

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
