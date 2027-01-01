/-
  HKRules.Rules.Cap628.FiResolutionLacStay
  Clean-room formalization of Hong Kong:
  - Financial Institutions (Resolution) Ordinance (Cap. 628, eff. 2017-07-07):
    * Part 5 s. 90(4)(b) temporary suspension of termination rights (ends no later than
      expiry of the 1st business day following publication day, rolling over weekends,
      public holidays, and Cap. 1 s. 71(2) severe-weather days)
    * Part 6 ss. 102-104 No Creditor Worse Off than in Liquidation (NCWOL) safeguard
    * Part 6 ss. 106(a) & 107(3)-(4) 3-month (beginning on notice date) Resolution Compensation Tribunal review window
      (with good-cause extension)
  - Loss-absorbing Capacity Requirements -- Banking Sector Rules (Cap. 628B, eff. 2018-12-14):
    * rr. 18-22 external LAC RWA/leverage ratios & G-SIB TLAC floors (16%/6% eff. 2019-01-01;
      18%/6.75% eff. 2022-01-01)
    * rr. 23-27 internal LAC scalar (75% default; max 90% non-HK parent or 100% HK parent)
    * Sch. 1 external LAC debt qualifying criteria (>= 12 months, >= HK$2,000,000)
  - Contractual Recognition of Suspension of Termination Rights -- Banking Sector Rules
    (Cap. 628C, eff. 2021-08-27)

  Every exported theorem is stated directly about `evalCap628Firo`, the evaluator called
  by `hk-rules cap628-firo`.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap628.FiResolutionLacStay

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Statutory Parameters -/

def firoCommencementDate : YMD := { year := 2017, month := 7, day := 7 }
def lacRulesCommencementDate : YMD := { year := 2018, month := 12, day := 14 }
def stayRulesCommencementDate : YMD := { year := 2021, month := 8, day := 27 }
def tlacPhase1Date : YMD := { year := 2019, month := 1, day := 1 }
def tlacPhase2Date : YMD := { year := 2022, month := 1, day := 1 }

def bpsDenom : Nat := 10000
def s90FollowingBusinessDays : Nat := 1
def gsibRwaFloorPhase1Bps : Nat := 1600
def gsibRwaFloorPhase2Bps : Nat := 1800
def gsibLreFloorPhase1Bps : Nat := 600
def gsibLreFloorPhase2Bps : Nat := 675
def internalScalarDefaultBps : Nat := 7500
def internalScalarMaxForeignBps : Nat := 9000
def internalScalarMaxHkBps : Nat := 10000
def debtMinRemainingMonths : Nat := 12
def debtMinDenominationCents : Nat := 200000000
def rctReviewPeriodMonths : Nat := 3

def maxAmountCents : Nat := 100000000000000000
def maxMonths : Nat := 1200
def maxSevereWeatherDates : Nat := 30
def stayRolloverFuel : Nat := 366

/-! ## Calendar Arithmetic -/

/-- Convert Gregorian `YMD` (`year ≥ 1`) to days since proleptic `0000-03-01` (Hinnant algorithm). -/
def toDayNum (d : YMD) : Nat :=
  let y := if d.month ≤ 2 then d.year - 1 else d.year
  let era := y / 400
  let yoe := y - era * 400
  let mp := if d.month > 2 then d.month - 3 else d.month + 9
  let doy := (153 * mp + 2) / 5 + d.day - 1
  let doe := yoe * 365 + yoe / 4 - yoe / 100 + doy
  era * 146097 + doe

/-- Inverse of `toDayNum` back to Gregorian `YMD`. -/
def fromDayNum (z : Nat) : YMD :=
  let era := z / 146097
  let doe := z - era * 146097
  let yoe := (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365
  let y := yoe + era * 400
  let doy := doe - (365 * yoe + yoe / 4 - yoe / 100)
  let mp := (5 * doy + 2) / 153
  let day := doy - (153 * mp + 2) / 5 + 1
  let month := if mp < 10 then mp + 3 else mp - 9
  let year := if month ≤ 2 then y + 1 else y
  { year := year, month := month, day := day }

/-- Day of week (`0 = Sunday`, ..., `5 = Friday`, `6 = Saturday`). -/
def dayOfWeek (z : Nat) : Nat :=
  (z + 3) % 7

def isNonBusinessDay (holidayDays weatherDays : List Nat) (z : Nat) : Bool :=
  dayOfWeek z == 0 || dayOfWeek z == 6 || holidayDays.contains z || weatherDays.contains z

/-- Fuel-bounded search for the first business day at or after `cur`. -/
def findBusinessDayFrom (holidayDays weatherDays : List Nat) : Nat → Nat → Option (Nat × List Nat)
  | 0, cur =>
    if isNonBusinessDay holidayDays weatherDays cur then none else some (cur, [])
  | fuel + 1, cur =>
    if isNonBusinessDay holidayDays weatherDays cur then
      match findBusinessDayFrom holidayDays weatherDays fuel (cur + 1) with
      | some (found, skipped) => some (found, cur :: skipped)
      | none => none
    else
      some (cur, [])

/-- Exact calendar-month addition clamped to the target month's last day. -/
def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let total := (d.year * 12 + (d.month - 1)) + months
  let y := total / 12
  let m := (total % 12) + 1
  let maxD := daysInMonth y m
  { year := y, month := m, day := min d.day maxD }

def prevDay (d : YMD) : YMD :=
  if d.day > 1 then
    { year := d.year, month := d.month, day := d.day - 1 }
  else if d.month > 1 then
    let pm := d.month - 1
    { year := d.year, month := pm, day := daysInMonth d.year pm }
  else
    { year := d.year - 1, month := 12, day := 31 }

/-- Last day of a period of months counting `start` as Day 1 (Cap. 628 s. 107(3)). -/
def periodBeginningWith (start : YMD) (months : Nat) : YMD :=
  let endD := addMonthsClamped start months
  if endD.day == start.day then prevDay endD else endD

def ceilBps (a b : Nat) : Nat :=
  (a * b + bpsDenom - 1) / bpsDenom

def ceilBpsSq (amt a b : Nat) : Nat :=
  let denom := bpsDenom * bpsDenom
  (amt * a * b + denom - 1) / denom

/-! ## Types -/

inductive EntityRole where
  | resolutionEntity
  | materialSubsidiary
  deriving Repr, DecidableEq

def EntityRole.toSlug : EntityRole → String
  | .resolutionEntity => "resolution_entity"
  | .materialSubsidiary => "material_subsidiary"

structure Cap628FiroInput where
  assessmentDate : YMD
  entityRole : EntityRole
  isGsib : Bool
  capitalComponentBps : Nat
  resolutionComponentBps : Nat
  leverageCapitalComponentBps : Nat
  leverageResolutionComponentBps : Nat
  eligibleLacCents : Nat
  rwaCents : Nat
  leverageExposureCents : Nat
  parentInHongKong : Bool := false
  internalLacScalarBps : Option Nat := none
  debtRemainingMaturityMonths : Option Nat := none
  debtDenominationCents : Option Nat := none
  stayPublicationDate : Option YMD := none
  severeWeatherDates : List YMD := []
  holidayDates : List YMD := []
  contractGovernedByForeignLaw : Option Bool := none
  contractualStayClauseIncluded : Option Bool := none
  actualResolutionRecoveryCents : Nat := 0
  hypotheticalLiquidationRecoveryCents : Nat := 0
  ncwolNoticeDate : Option YMD := none
  rctReviewApplicationDate : Option YMD := none
  rctExtensionGranted : Bool := false
  deriving Repr, DecidableEq

structure Cap628FiroResult where
  assessmentDate : YMD
  entityRole : EntityRole
  isGsib : Bool
  firoInForce : Bool
  lacRulesInForce : Bool
  stayRulesInForce : Bool
  tlacPhase : String
  gsibRwaFloorBps : Nat
  gsibLreFloorBps : Nat
  modelledExternalRwaBps : Nat
  modelledExternalLreBps : Nat
  effectiveScalarBps : Nat
  maxInternalScalarBps : Nat
  internalLacScalarValid : Bool
  requiredLacRwaBps : Nat
  requiredLacLreBps : Nat
  requiredLacRwaCents : Nat
  requiredLacLreCents : Nat
  requiredLacCents : Nat
  eligibleLacCents : Nat
  lacBindingConstraint : String
  lacRatioCompliant : Bool
  lacShortfallCents : Nat
  debtGateStatus : String
  debtMaturityCompliant : Option Bool
  debtDenominationCompliant : Option Bool
  debtInstrumentQualifying : Option Bool
  stayPublicationDate : Option String
  stayExpiryDate : Option String
  stayCalendarDaysSpan : Nat
  skippedNonBusinessDays : List String
  contractualStayRequired : Option Bool
  contractualStayCompliant : Option Bool
  contractualStayStatus : String
  ncwolEligible : Bool
  ncwolCompensationCents : Nat
  rctReviewPeriodMonths : Nat
  rctReviewDeadlineDate : Option String
  rctApplicationTimely : Option Bool
  rctApplicationDaysAfterDeadline : Nat
  decisionEffectStatus : String
  overallCompliant : Bool
  deriving Repr, DecidableEq

/-! ## Evaluator -/

private def buildCap628FiroResult
    (inp : Cap628FiroInput)
    (stayPubOut stayExpOut : Option String)
    (staySpan : Nat)
    (skippedStrs : List String) : Cap628FiroResult :=
  let aKey := inp.assessmentDate.toKey
  let firoInForce := decide (firoCommencementDate.toKey ≤ aKey)
  let lacRulesInForce := decide (lacRulesCommencementDate.toKey ≤ aKey)
  let stayRulesInForce := decide (stayRulesCommencementDate.toKey ≤ aKey)

  let tlacPhase :=
    if tlacPhase2Date.toKey ≤ aKey then "phase2_2022"
    else if tlacPhase1Date.toKey ≤ aKey then "phase1_2019"
    else "pre_tlac"
  let rawRwaFloor :=
    if tlacPhase2Date.toKey ≤ aKey then gsibRwaFloorPhase2Bps
    else if tlacPhase1Date.toKey ≤ aKey then gsibRwaFloorPhase1Bps
    else 0
  let rawLreFloor :=
    if tlacPhase2Date.toKey ≤ aKey then gsibLreFloorPhase2Bps
    else if tlacPhase1Date.toKey ≤ aKey then gsibLreFloorPhase1Bps
    else 0

  let activeRwaFloor := if inp.isGsib then rawRwaFloor else 0
  let activeLreFloor := if inp.isGsib then rawLreFloor else 0
  let modelledExtRwa := max (inp.capitalComponentBps + inp.resolutionComponentBps) activeRwaFloor
  let modelledExtLre := max (inp.leverageCapitalComponentBps + inp.leverageResolutionComponentBps) activeLreFloor

  let maxScalar := if inp.parentInHongKong then internalScalarMaxHkBps else internalScalarMaxForeignBps
  let scalarInputVal := inp.internalLacScalarBps.getD 0
  let effScalar :=
    match inp.entityRole with
    | .resolutionEntity => bpsDenom
    | .materialSubsidiary => scalarInputVal
  let scalarValid :=
    match inp.entityRole with
    | .resolutionEntity => true
    | .materialSubsidiary =>
      if lacRulesInForce then
        decide (internalScalarDefaultBps ≤ scalarInputVal && scalarInputVal ≤ maxScalar)
      else
        true
  let reqRwaBps :=
    match inp.entityRole with
    | .resolutionEntity => modelledExtRwa
    | .materialSubsidiary => if lacRulesInForce then ceilBps modelledExtRwa scalarInputVal else 0
  let reqLreBps :=
    match inp.entityRole with
    | .resolutionEntity => modelledExtLre
    | .materialSubsidiary => if lacRulesInForce then ceilBps modelledExtLre scalarInputVal else 0

  let reqRwaCents := if lacRulesInForce then ceilBpsSq inp.rwaCents modelledExtRwa effScalar else 0
  let reqLreCents := if lacRulesInForce then ceilBpsSq inp.leverageExposureCents modelledExtLre effScalar else 0
  let reqLacCents := if lacRulesInForce then max reqRwaCents reqLreCents else 0
  let binding :=
    if lacRulesInForce then (if reqRwaCents ≥ reqLreCents then "rwa" else "leverage") else "not_in_force"
  let lacOk := if lacRulesInForce then (scalarValid && decide (reqLacCents ≤ inp.eligibleLacCents)) else true
  let lacShort :=
    if lacRulesInForce then
      (if reqLacCents ≤ inp.eligibleLacCents then 0 else reqLacCents - inp.eligibleLacCents)
    else 0

  let debtApplies := lacRulesInForce && inp.entityRole == .resolutionEntity
  let debtMatOk : Option Bool :=
    if debtApplies then
      inp.debtRemainingMaturityMonths.map (fun m => decide (debtMinRemainingMonths ≤ m))
    else none
  let debtDenOk : Option Bool :=
    if debtApplies then
      inp.debtDenominationCents.map (fun d => decide (debtMinDenominationCents ≤ d))
    else none
  let debtQual : Option Bool :=
    match debtMatOk, debtDenOk with
    | some m, some d => some (m && d)
    | _, _ => none
  let debtGateStatus :=
    match debtQual with
    | some true => "qualifying"
    | some false => "non_qualifying"
    | none => "not_applicable"

  let stayReq : Option Bool :=
    match inp.contractGovernedByForeignLaw with
    | none => none
    | some fl => some (stayRulesInForce && fl)
  let stayOk : Option Bool :=
    match stayReq with
    | none => none
    | some false => some true
    | some true => inp.contractualStayClauseIncluded
  let stayStatus :=
    match stayReq, stayOk with
    | none, _ => "not_evaluated"
    | some false, _ => "not_required"
    | some true, some true => "compliant"
    | some true, _ => "non_compliant"

  let ncwolElig := firoInForce && decide (inp.actualResolutionRecoveryCents < inp.hypotheticalLiquidationRecoveryCents)
  let ncwolComp := if ncwolElig then inp.hypotheticalLiquidationRecoveryCents - inp.actualResolutionRecoveryCents else 0

  let rctDeadlineOut : Option String :=
    if !firoInForce then none
    else inp.ncwolNoticeDate.map (fun nd => (periodBeginningWith nd rctReviewPeriodMonths).toISO)
  let rctTimely : Option Bool :=
    if !firoInForce then none
    else
      match inp.ncwolNoticeDate, inp.rctReviewApplicationDate with
      | some nd, some ad =>
        some (decide (ad.toKey ≤ (periodBeginningWith nd rctReviewPeriodMonths).toKey) || inp.rctExtensionGranted)
      | _, _ => none
  let rctDaysLate :=
    if !firoInForce then 0
    else
      match inp.ncwolNoticeDate, inp.rctReviewApplicationDate with
      | some nd, some ad =>
        let dl := periodBeginningWith nd rctReviewPeriodMonths
        if ad.toKey ≤ dl.toKey then 0 else toDayNum ad - toDayNum dl
      | _, _ => 0
  let effectStatus :=
    if !firoInForce then "not_applicable_pre_firo"
    else
      match inp.ncwolNoticeDate, inp.rctReviewApplicationDate with
      | none, _ => "no_notice_issued"
      | some _, none => "review_window_open_3_months"
      | some _, some _ =>
        match rctTimely with
        | some true => "pending_rct_review"
        | _ => "effective_s106a_deadline_passed"

  let debtNotFail := match debtQual with | some false => false | _ => true
  let stayNotFail := match stayOk with | some false => false | _ => true
  let overallOk := firoInForce && lacOk && scalarValid && debtNotFail && stayNotFail

  {
    assessmentDate := inp.assessmentDate
    entityRole := inp.entityRole
    isGsib := inp.isGsib
    firoInForce := firoInForce
    lacRulesInForce := lacRulesInForce
    stayRulesInForce := stayRulesInForce
    tlacPhase := tlacPhase
    gsibRwaFloorBps := activeRwaFloor
    gsibLreFloorBps := activeLreFloor
    modelledExternalRwaBps := modelledExtRwa
    modelledExternalLreBps := modelledExtLre
    effectiveScalarBps := effScalar
    maxInternalScalarBps := maxScalar
    internalLacScalarValid := scalarValid
    requiredLacRwaBps := reqRwaBps
    requiredLacLreBps := reqLreBps
    requiredLacRwaCents := reqRwaCents
    requiredLacLreCents := reqLreCents
    requiredLacCents := reqLacCents
    eligibleLacCents := inp.eligibleLacCents
    lacBindingConstraint := binding
    lacRatioCompliant := lacOk
    lacShortfallCents := lacShort
    debtGateStatus := debtGateStatus
    debtMaturityCompliant := debtMatOk
    debtDenominationCompliant := debtDenOk
    debtInstrumentQualifying := debtQual
    stayPublicationDate := stayPubOut
    stayExpiryDate := stayExpOut
    stayCalendarDaysSpan := staySpan
    skippedNonBusinessDays := skippedStrs
    contractualStayRequired := stayReq
    contractualStayCompliant := stayOk
    contractualStayStatus := stayStatus
    ncwolEligible := ncwolElig
    ncwolCompensationCents := ncwolComp
    rctReviewPeriodMonths := rctReviewPeriodMonths
    rctReviewDeadlineDate := rctDeadlineOut
    rctApplicationTimely := rctTimely
    rctApplicationDaysAfterDeadline := rctDaysLate
    decisionEffectStatus := effectStatus
    overallCompliant := overallOk
  }

def invalidInputs (inp : Cap628FiroInput) : Bool :=
  let aKey := inp.assessmentDate.toKey
  let lacInForce := decide (lacRulesCommencementDate.toKey ≤ aKey)
  let stayInForce := decide (stayRulesCommencementDate.toKey ≤ aKey)
  let badScalar := match inp.internalLacScalarBps with | some s => s > bpsDenom | none => false
  let badMat := match inp.debtRemainingMaturityMonths with | some m => m > maxMonths | none => false
  let badDen := match inp.debtDenominationCents with | some d => d > maxAmountCents | none => false
  let missingScalar := lacInForce && inp.entityRole == .materialSubsidiary && inp.internalLacScalarBps.isNone
  let missingDebt := lacInForce && inp.entityRole == .resolutionEntity &&
    (inp.debtRemainingMaturityMonths.isNone || inp.debtDenominationCents.isNone)
  let weatherWithoutStay := !inp.severeWeatherDates.isEmpty && inp.stayPublicationDate.isNone
  let clauseWithoutLaw := inp.contractualStayClauseIncluded.isSome && inp.contractGovernedByForeignLaw.isNone
  let missingStayClause := stayInForce && inp.contractGovernedByForeignLaw == some true &&
    inp.contractualStayClauseIncluded.isNone
  let noticeAfterAssess :=
    match inp.ncwolNoticeDate with | some nd => decide (aKey < nd.toKey) | none => false
  let rctAfterAssess :=
    match inp.rctReviewApplicationDate with | some ad => decide (aKey < ad.toKey) | none => false
  let badRctChronology :=
    match inp.ncwolNoticeDate, inp.rctReviewApplicationDate with
    | none, some _ => true
    | some nd, some ad => decide (ad.toKey < nd.toKey)
    | _, _ => false
  inp.capitalComponentBps > bpsDenom || inp.resolutionComponentBps > bpsDenom ||
  inp.leverageCapitalComponentBps > bpsDenom || inp.leverageResolutionComponentBps > bpsDenom ||
  badScalar || badMat || badDen ||
  inp.eligibleLacCents > maxAmountCents || inp.rwaCents > maxAmountCents ||
  inp.leverageExposureCents > maxAmountCents ||
  inp.actualResolutionRecoveryCents > maxAmountCents ||
  inp.hypotheticalLiquidationRecoveryCents > maxAmountCents ||
  inp.severeWeatherDates.length > maxSevereWeatherDates ||
  missingScalar || missingDebt || weatherWithoutStay ||
  clauseWithoutLaw || missingStayClause ||
  noticeAfterAssess || rctAfterAssess || badRctChronology

def evalCap628Firo (inp : Cap628FiroInput) : Except String Cap628FiroResult :=
  if invalidInputs inp then
    .error "invalid Cap. 628 input parameter."
  else
    let firoInForce := decide (firoCommencementDate.toKey ≤ inp.assessmentDate.toKey)
    if firoInForce then
      match inp.stayPublicationDate with
      | none =>
        .ok (buildCap628FiroResult inp none none 0 [])
      | some pub =>
        let pubDay := toDayNum pub
        let holDays := inp.holidayDates.map toDayNum
        let weathDays := inp.severeWeatherDates.map toDayNum
        match findBusinessDayFrom holDays weathDays stayRolloverFuel (pubDay + s90FollowingBusinessDays) with
        | none => .error "Unable to locate following business day within rollover horizon."
        | some (expDay, skippedDays) =>
          .ok (buildCap628FiroResult inp (some pub.toISO) (some (fromDayNum expDay).toISO) (expDay - pubDay)
            (skippedDays.map (fun d => (fromDayNum d).toISO)))
    else
      .ok (buildCap628FiroResult inp none none 0 [])

/-! ## Helper Lemmas -/

private theorem findBusinessDayFrom_spec
    (holidayDays weatherDays : List Nat) (fuel cur found : Nat) (skipped : List Nat)
    (h : findBusinessDayFrom holidayDays weatherDays fuel cur = some (found, skipped)) :
    cur ≤ found ∧
    isNonBusinessDay holidayDays weatherDays found = false ∧
    (∀ d, cur ≤ d → d < found → isNonBusinessDay holidayDays weatherDays d = true) := by
  induction fuel generalizing cur skipped with
  | zero =>
    unfold findBusinessDayFrom at h
    split at h
    · cases h
    · cases h
      rename_i hnb
      simp only [Bool.not_eq_true] at hnb
      exact ⟨Nat.le_refl _, hnb, fun d h1 h2 => by omega⟩
  | succ f ih =>
    unfold findBusinessDayFrom at h
    split at h
    · rename_i hCurBad
      cases hRec : findBusinessDayFrom holidayDays weatherDays f (cur + 1) with
      | none => simp [hRec] at h
      | some p =>
        simp [hRec] at h
        obtain ⟨hf, _⟩ := h
        subst hf
        obtain ⟨hLe, hOk, hMin⟩ := ih (cur + 1) p.2 hRec
        refine ⟨Nat.le_trans (Nat.le_succ cur) hLe, hOk, ?_⟩
        intro d h1 h2
        by_cases hEq : d = cur
        · subst hEq; exact hCurBad
        · exact hMin d (by omega) h2
    · cases h
      rename_i hnb
      simp only [Bool.not_eq_true] at hnb
      exact ⟨Nat.le_refl _, hnb, fun d h1 h2 => by omega⟩

private theorem evalCap628Firo_inv
    (inp : Cap628FiroInput) (r : Cap628FiroResult)
    (h : evalCap628Firo inp = .ok r) :
    invalidInputs inp = false ∧
    ∃ pubOut expOut span skipped, r = buildCap628FiroResult inp pubOut expOut span skipped := by
  unfold evalCap628Firo at h
  cases hInv : invalidInputs inp
  · rw [hInv] at h
    dsimp only [Bool.false_eq_true, ↓reduceIte] at h
    refine ⟨rfl, ?_⟩
    cases hFiro : decide (firoCommencementDate.toKey ≤ inp.assessmentDate.toKey)
    · rw [hFiro] at h
      exact ⟨none, none, 0, [], (Except.ok.inj h).symm⟩
    · rw [hFiro] at h
      cases hPub : inp.stayPublicationDate with
      | none =>
        rw [hPub] at h
        exact ⟨none, none, 0, [], (Except.ok.inj h).symm⟩
      | some pub =>
        rw [hPub] at h
        cases hFind : findBusinessDayFrom (inp.holidayDates.map toDayNum) (inp.severeWeatherDates.map toDayNum)
            stayRolloverFuel (toDayNum pub + s90FollowingBusinessDays) with
        | none => simp [hFind] at h
        | some p =>
          simp only [hFind] at h
          exact ⟨some pub.toISO, some (fromDayNum p.1).toISO, p.1 - toDayNum pub,
                 p.2.map (fun d => (fromDayNum d).toISO), (Except.ok.inj h).symm⟩
  · rw [hInv] at h; cases h

/-! ## End-to-End Theorems on `evalCap628Firo` -/

theorem cap628_regime_commencement_routing
    (inp : Cap628FiroInput) (r : Cap628FiroResult)
    (h : evalCap628Firo inp = .ok r) :
    r.firoInForce = decide (firoCommencementDate.toKey ≤ inp.assessmentDate.toKey) ∧
    r.lacRulesInForce = decide (lacRulesCommencementDate.toKey ≤ inp.assessmentDate.toKey) ∧
    r.stayRulesInForce = decide (stayRulesCommencementDate.toKey ≤ inp.assessmentDate.toKey) ∧
    (tlacPhase2Date.toKey ≤ inp.assessmentDate.toKey → r.tlacPhase = "phase2_2022") ∧
    (tlacPhase1Date.toKey ≤ inp.assessmentDate.toKey →
      inp.assessmentDate.toKey < tlacPhase2Date.toKey → r.tlacPhase = "phase1_2019") ∧
    (inp.assessmentDate.toKey < tlacPhase1Date.toKey → r.tlacPhase = "pre_tlac") := by
  obtain ⟨_, _, _, _, _, hr⟩ := evalCap628Firo_inv inp r h
  subst hr
  refine ⟨rfl, rfl, rfl, ?_, ?_, ?_⟩
  · intro h2; unfold buildCap628FiroResult; dsimp only; simp only [h2, ↓reduceIte]
  · intro h1 hlt2
    unfold buildCap628FiroResult; dsimp only
    have hnot2 : ¬ (tlacPhase2Date.toKey ≤ inp.assessmentDate.toKey) := by omega
    simp only [hnot2, h1, ↓reduceIte]
  · intro hlt1
    unfold buildCap628FiroResult; dsimp only
    have hnot2 : ¬ (tlacPhase2Date.toKey ≤ inp.assessmentDate.toKey) := by
      unfold tlacPhase1Date tlacPhase2Date at *; simp only [YMD.toKey] at *; omega
    have hnot1 : ¬ (tlacPhase1Date.toKey ≤ inp.assessmentDate.toKey) := by omega
    simp only [hnot2, hnot1, ↓reduceIte]

theorem cap628b_gsib_tlac_floors_exact
    (inp : Cap628FiroInput) (r : Cap628FiroResult)
    (h : evalCap628Firo inp = .ok r) :
    r.gsibRwaFloorBps ≤ r.modelledExternalRwaBps ∧
    r.gsibLreFloorBps ≤ r.modelledExternalLreBps ∧
    (inp.capitalComponentBps + inp.resolutionComponentBps ≤ r.modelledExternalRwaBps) ∧
    (inp.leverageCapitalComponentBps + inp.leverageResolutionComponentBps ≤ r.modelledExternalLreBps) ∧
    r.modelledExternalRwaBps = max (inp.capitalComponentBps + inp.resolutionComponentBps) r.gsibRwaFloorBps ∧
    r.modelledExternalLreBps = max (inp.leverageCapitalComponentBps + inp.leverageResolutionComponentBps) r.gsibLreFloorBps ∧
    (inp.isGsib = false → r.gsibRwaFloorBps = 0 ∧ r.gsibLreFloorBps = 0) ∧
    (inp.isGsib = true → tlacPhase2Date.toKey ≤ inp.assessmentDate.toKey →
      r.gsibRwaFloorBps = 1800 ∧ r.gsibLreFloorBps = 675) ∧
    (inp.isGsib = true → tlacPhase1Date.toKey ≤ inp.assessmentDate.toKey →
      inp.assessmentDate.toKey < tlacPhase2Date.toKey →
      r.gsibRwaFloorBps = 1600 ∧ r.gsibLreFloorBps = 600) := by
  obtain ⟨_, _, _, _, _, hr⟩ := evalCap628Firo_inv inp r h
  subst hr
  unfold buildCap628FiroResult; dsimp only
  refine ⟨Nat.le_max_right _ _, Nat.le_max_right _ _, Nat.le_max_left _ _, Nat.le_max_left _ _,
    rfl, rfl, ?_, ?_, ?_⟩
  · intro hng; simp [hng]
  · intro hg h2; simp [hg, h2, gsibRwaFloorPhase2Bps, gsibLreFloorPhase2Bps]
  · intro hg h1 hlt2
    have hnot2 : ¬ (tlacPhase2Date.toKey ≤ inp.assessmentDate.toKey) := by omega
    simp [hg, hnot2, h1, gsibRwaFloorPhase1Bps, gsibLreFloorPhase1Bps]

theorem cap628b_internal_lac_scalar_bounds
    (inp : Cap628FiroInput) (r : Cap628FiroResult)
    (h : evalCap628Firo inp = .ok r) :
    r.maxInternalScalarBps = (if inp.parentInHongKong then internalScalarMaxHkBps else internalScalarMaxForeignBps) ∧
    (inp.entityRole = .resolutionEntity →
      r.effectiveScalarBps = bpsDenom ∧ r.internalLacScalarValid = true) ∧
    (inp.entityRole = .materialSubsidiary → r.lacRulesInForce = true →
      r.effectiveScalarBps = inp.internalLacScalarBps.getD 0 ∧
      (r.internalLacScalarValid = true ↔
        internalScalarDefaultBps ≤ inp.internalLacScalarBps.getD 0 ∧
        inp.internalLacScalarBps.getD 0 ≤ r.maxInternalScalarBps) ∧
      (r.internalLacScalarValid = false → r.lacRatioCompliant = false ∧ r.overallCompliant = false)) := by
  obtain ⟨_, _, _, _, _, hr⟩ := evalCap628Firo_inv inp r h
  subst hr
  unfold buildCap628FiroResult; dsimp only
  refine ⟨rfl, ?_, ?_⟩
  · intro hre; rw [hre]; exact ⟨rfl, rfl⟩
  · intro hms hlac
    rw [hms, hlac]
    simp only [↓reduceIte, Bool.and_eq_true, decide_eq_true_eq]
    refine ⟨trivial, trivial, ?_⟩
    intro hbad
    simp only [decide_eq_false_iff_not] at hbad
    simp [hbad]

theorem cap628b_required_lac_max_of_rwa_and_lre
    (inp : Cap628FiroInput) (r : Cap628FiroResult)
    (h : evalCap628Firo inp = .ok r) :
    r.requiredLacCents = max r.requiredLacRwaCents r.requiredLacLreCents ∧
    (r.lacRulesInForce = true →
      (r.lacRatioCompliant = true ↔
        r.internalLacScalarValid = true ∧ r.requiredLacCents ≤ inp.eligibleLacCents) ∧
      inp.eligibleLacCents + r.lacShortfallCents = max inp.eligibleLacCents r.requiredLacCents) ∧
    (r.lacRulesInForce = false →
      r.requiredLacCents = 0 ∧ r.lacRatioCompliant = true ∧ r.lacShortfallCents = 0) := by
  obtain ⟨_, _, _, _, _, hr⟩ := evalCap628Firo_inv inp r h
  subst hr
  unfold buildCap628FiroResult; dsimp only
  by_cases hlac : lacRulesCommencementDate.toKey ≤ inp.assessmentDate.toKey
  · have ht : decide (lacRulesCommencementDate.toKey ≤ inp.assessmentDate.toKey) = true := decide_eq_true hlac
    rw [ht]
    simp only [↓reduceIte, Bool.true_eq_false, false_implies, and_true, true_implies]
    refine ⟨trivial, ?_, ?_⟩
    · simp [Bool.and_eq_true, decide_eq_true_eq]
    · have hshort : ∀ a b : Nat, a + (if b ≤ a then 0 else b - a) = max a b := by
        intro a b; split <;> omega
      exact hshort _ _
  · have hf : decide (lacRulesCommencementDate.toKey ≤ inp.assessmentDate.toKey) = false := decide_eq_false hlac
    rw [hf]
    simp

theorem cap628b_debt_qualifying_criteria_exact
    (inp : Cap628FiroInput) (r : Cap628FiroResult)
    (h : evalCap628Firo inp = .ok r) :
    ((r.lacRulesInForce = false ∨ inp.entityRole = .materialSubsidiary) →
      r.debtInstrumentQualifying = none ∧ r.debtGateStatus = "not_applicable") ∧
    (∀ m d, r.lacRulesInForce = true → inp.entityRole = .resolutionEntity →
      inp.debtRemainingMaturityMonths = some m → inp.debtDenominationCents = some d →
      r.debtInstrumentQualifying = some (decide (debtMinRemainingMonths ≤ m) && decide (debtMinDenominationCents ≤ d))) := by
  obtain ⟨_, _, _, _, _, hr⟩ := evalCap628Firo_inv inp r h
  subst hr
  unfold buildCap628FiroResult; dsimp only
  refine ⟨?_, ?_⟩
  · intro hNA
    cases hNA with
    | inl hf => simp [hf]
    | inr hm => simp [hm]
  · intro m d hlac hre hm hd
    simp [hlac, hre, hm, hd]

theorem cap628_s90_next_business_day_strictly_after
    (inp : Cap628FiroInput) (r : Cap628FiroResult) (pub : YMD)
    (h : evalCap628Firo inp = .ok r)
    (hFiro : r.firoInForce = true)
    (hPub : inp.stayPublicationDate = some pub) :
    1 ≤ r.stayCalendarDaysSpan ∧
    ∃ expDay skipped,
      findBusinessDayFrom (inp.holidayDates.map toDayNum) (inp.severeWeatherDates.map toDayNum)
        stayRolloverFuel (toDayNum pub + s90FollowingBusinessDays) = some (expDay, skipped) ∧
      toDayNum pub < expDay ∧
      r.stayExpiryDate = some (fromDayNum expDay).toISO ∧
      isNonBusinessDay (inp.holidayDates.map toDayNum) (inp.severeWeatherDates.map toDayNum) expDay = false ∧
      (∀ d, toDayNum pub + s90FollowingBusinessDays ≤ d → d < expDay →
        isNonBusinessDay (inp.holidayDates.map toDayNum) (inp.severeWeatherDates.map toDayNum) d = true) ∧
      r.stayCalendarDaysSpan = expDay - toDayNum pub := by
  have hFiroCond : decide (firoCommencementDate.toKey ≤ inp.assessmentDate.toKey) = true := by
    have hrout := (cap628_regime_commencement_routing inp r h).1
    exact hrout.symm.trans hFiro
  unfold evalCap628Firo at h
  cases hInv : invalidInputs inp
  · rw [hInv] at h
    dsimp only [Bool.false_eq_true, ↓reduceIte] at h
    rw [hFiroCond] at h
    rw [hPub] at h
    cases hFind : findBusinessDayFrom (inp.holidayDates.map toDayNum) (inp.severeWeatherDates.map toDayNum)
        stayRolloverFuel (toDayNum pub + s90FollowingBusinessDays) with
    | none => simp [hFind] at h
    | some p =>
      simp only [hFind] at h
      have hr : r = buildCap628FiroResult inp (some pub.toISO) (some (fromDayNum p.1).toISO)
          (p.1 - toDayNum pub) (p.2.map (fun d => (fromDayNum d).toISO)) := (Except.ok.inj h).symm
      subst hr
      have ⟨hLe, hBiz, hMin⟩ := findBusinessDayFrom_spec
        (inp.holidayDates.map toDayNum) (inp.severeWeatherDates.map toDayNum)
        stayRolloverFuel (toDayNum pub + s90FollowingBusinessDays) p.1 p.2 hFind
      have hLe1 : toDayNum pub + 1 ≤ p.1 := hLe
      refine ⟨by unfold buildCap628FiroResult; dsimp only; omega,
              p.1, p.2, rfl, by omega, rfl, hBiz, hMin, rfl⟩
  · rw [hInv] at h; cases h

theorem cap628c_contractual_stay_gate_exact
    (inp : Cap628FiroInput) (r : Cap628FiroResult)
    (h : evalCap628Firo inp = .ok r) :
    (inp.contractGovernedByForeignLaw = none →
      r.contractualStayRequired = none ∧
      r.contractualStayCompliant = none ∧
      r.contractualStayStatus = "not_evaluated") ∧
    (∀ fl, inp.contractGovernedByForeignLaw = some fl →
      r.contractualStayRequired = some (r.stayRulesInForce && fl) ∧
      (r.contractualStayRequired = some false →
        r.contractualStayCompliant = some true ∧ r.contractualStayStatus = "not_required") ∧
      (r.contractualStayRequired = some true →
        r.contractualStayCompliant = inp.contractualStayClauseIncluded)) := by
  obtain ⟨_, _, _, _, _, hr⟩ := evalCap628Firo_inv inp r h
  subst hr
  unfold buildCap628FiroResult; dsimp only
  refine ⟨fun hn => by simp [hn], ?_⟩
  intro fl hfl
  rw [hfl]
  cases hsr : decide (stayRulesCommencementDate.toKey ≤ inp.assessmentDate.toKey) <;>
  cases fl <;> simp

theorem cap628_ncwol_and_rct_timeliness_exact
    (inp : Cap628FiroInput) (r : Cap628FiroResult)
    (h : evalCap628Firo inp = .ok r) :
    r.rctReviewPeriodMonths = 3 ∧
    (r.firoInForce = false →
      r.decisionEffectStatus = "not_applicable_pre_firo" ∧
      r.rctReviewDeadlineDate = none ∧
      r.rctApplicationTimely = none) ∧
    (r.ncwolEligible = true ↔
      r.firoInForce = true ∧
      inp.actualResolutionRecoveryCents < inp.hypotheticalLiquidationRecoveryCents) ∧
    r.ncwolCompensationCents =
      (if r.firoInForce then inp.hypotheticalLiquidationRecoveryCents - inp.actualResolutionRecoveryCents else 0) ∧
    (∀ nd ad, r.firoInForce = true →
      inp.ncwolNoticeDate = some nd → inp.rctReviewApplicationDate = some ad →
      r.rctReviewDeadlineDate = some (periodBeginningWith nd rctReviewPeriodMonths).toISO ∧
      r.rctApplicationTimely = some (decide (ad.toKey ≤ (periodBeginningWith nd rctReviewPeriodMonths).toKey) || inp.rctExtensionGranted)) := by
  obtain ⟨_, _, _, _, _, hr⟩ := evalCap628Firo_inv inp r h
  subst hr
  unfold buildCap628FiroResult; dsimp only
  refine ⟨rfl, fun hf => by simp [hf], ?_, ?_, ?_⟩
  · simp [Bool.and_eq_true, decide_eq_true_eq]
  · by_cases hf : firoCommencementDate.toKey ≤ inp.assessmentDate.toKey <;>
    by_cases hlt : inp.actualResolutionRecoveryCents < inp.hypotheticalLiquidationRecoveryCents
    · simp [hf, hlt]
    · simp [hf, hlt]; omega
    · simp [hf, hlt]
    · simp [hf, hlt]
  · intro nd ad hf hnd had
    simp [hf, hnd, had]

theorem cap628_lac_compliance_monotonic_in_eligible
    (inp₁ : Cap628FiroInput) (elig₂ : Nat) (r₁ r₂ : Cap628FiroResult)
    (h₁ : evalCap628Firo inp₁ = .ok r₁)
    (h₂ : evalCap628Firo { inp₁ with eligibleLacCents := elig₂ } = .ok r₂)
    (hLe : inp₁.eligibleLacCents ≤ elig₂) :
    (r₁.lacRatioCompliant = true → r₂.lacRatioCompliant = true) ∧
    r₂.lacShortfallCents ≤ r₁.lacShortfallCents := by
  obtain ⟨_, _, _, _, _, hr1⟩ := evalCap628Firo_inv inp₁ r₁ h₁
  obtain ⟨_, _, _, _, _, hr2⟩ := evalCap628Firo_inv { inp₁ with eligibleLacCents := elig₂ } r₂ h₂
  have a1 := cap628b_required_lac_max_of_rwa_and_lre inp₁ r₁ h₁
  have a2 := cap628b_required_lac_max_of_rwa_and_lre { inp₁ with eligibleLacCents := elig₂ } r₂ h₂
  have hReqEq : r₁.requiredLacCents = r₂.requiredLacCents := by rw [hr1, hr2]; rfl
  have hLacEq : r₁.lacRulesInForce = r₂.lacRulesInForce := by rw [hr1, hr2]; rfl
  have hScalEq : r₁.internalLacScalarValid = r₂.internalLacScalarValid := by rw [hr1, hr2]; rfl
  cases hf : r₁.lacRulesInForce
  · have hf2 : r₂.lacRulesInForce = false := hLacEq.symm.trans hf
    have z1 := a1.2.2 hf
    have z2 := a2.2.2 hf2
    exact ⟨fun _ => z2.2.1, by omega⟩
  · have hf2 : r₂.lacRulesInForce = true := hLacEq.symm.trans hf
    have b1 := a1.2.1 hf
    have b2 := a2.2.1 hf2
    constructor
    · intro hok
      have ⟨hs, hReqLe⟩ := b1.1.mp hok
      exact b2.1.mpr ⟨hScalEq.symm.trans hs, by dsimp only; omega⟩
    · dsimp only at b2; omega

/-! ## CLI -/

def cap628FiroLeanTheorems : List String := [
  "HKRules.Rules.Cap628.FiResolutionLacStay.cap628_regime_commencement_routing",
  "HKRules.Rules.Cap628.FiResolutionLacStay.cap628b_gsib_tlac_floors_exact",
  "HKRules.Rules.Cap628.FiResolutionLacStay.cap628b_internal_lac_scalar_bounds",
  "HKRules.Rules.Cap628.FiResolutionLacStay.cap628b_required_lac_max_of_rwa_and_lre",
  "HKRules.Rules.Cap628.FiResolutionLacStay.cap628b_debt_qualifying_criteria_exact",
  "HKRules.Rules.Cap628.FiResolutionLacStay.cap628_s90_next_business_day_strictly_after",
  "HKRules.Rules.Cap628.FiResolutionLacStay.cap628c_contractual_stay_gate_exact",
  "HKRules.Rules.Cap628.FiResolutionLacStay.cap628_ncwol_and_rct_timeliness_exact",
  "HKRules.Rules.Cap628.FiResolutionLacStay.cap628_lac_compliance_monotonic_in_eligible"
]

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def parseNatStrict (label s : String) : Except String Nat :=
  if s.isEmpty || !(s.all Char.isDigit) then
    .error s!"Invalid non-negative integer for {label}: {s}"
  else if s.length > 1 && s.startsWith "0" then
    .error s!"Leading zeros not permitted for {label}: {s}"
  else
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseOptNatStrict (label s : String) : Except String (Option Nat) :=
  if s == "-" then .ok none
  else do return some (← parseNatStrict label s)

private def parseBoolStrict (label s : String) : Except String Bool :=
  if s == "true" then .ok true
  else if s == "false" then .ok false
  else .error s!"Invalid boolean for {label}: {s}"

private def parseOptBoolStrict (label s : String) : Except String (Option Bool) :=
  if s == "-" then .ok none
  else do return some (← parseBoolStrict label s)

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => if d.toISO == s then .ok d else .error s!"{label} must use YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseOptIsoStrict (label s : String) : Except String (Option YMD) :=
  if s == "-" then .ok none
  else do return some (← parseIsoStrict label s)

private def parseDateListStrict (label s : String) : Except String (List YMD) :=
  if s == "-" then .ok []
  else (s.splitOn ",").mapM (parseIsoStrict label)

private def parseEntityRole (s : String) : Except String EntityRole :=
  if s == "resolution_entity" then .ok .resolutionEntity
  else if s == "material_subsidiary" then .ok .materialSubsidiary
  else .error s!"Unsupported entity_role: {s}"

/--
  `hk-rules cap628-firo` CLI (24 positional arguments; use `-` for omitted optional values):
  `<assessment_date> <entity_role> <is_gsib> <capital_component_bps> <resolution_component_bps>
   <leverage_capital_component_bps> <leverage_resolution_component_bps> <eligible_lac_cents>
   <rwa_cents> <leverage_exposure_cents> <parent_in_hong_kong> <internal_lac_scalar_bps|->
   <debt_remaining_maturity_months|-> <debt_denomination_cents|-> <stay_publication_date|->
   <severe_weather_csv|-> <holiday_csv|-> <contract_governed_by_foreign_law|->
   <contractual_stay_clause_included|-> <actual_resolution_recovery_cents>
   <hypothetical_liquidation_recovery_cents> <ncwol_notice_date|->
   <rct_review_application_date|-> <rct_extension_granted>`.
-/
def evalCap628FiroCli (args : List String) : Except String String := do
  match args with
  | [aDateStr, roleStr, gsibStr, capStr, resStr, lCapStr, lResStr, eligStr, rwaStr, lreStr,
     hkParStr, scalarStr, matStr, denomStr, stayPubStr, weathStr, holStr,
     forLawStr, clauseStr, actRecStr, hypRecStr, noticeStr, appStr, extStr] =>
    let inp : Cap628FiroInput := {
      assessmentDate := ← parseIsoStrict "assessment_date" aDateStr
      entityRole := ← parseEntityRole roleStr
      isGsib := ← parseBoolStrict "is_gsib" gsibStr
      capitalComponentBps := ← parseNatStrict "capital_component_bps" capStr
      resolutionComponentBps := ← parseNatStrict "resolution_component_bps" resStr
      leverageCapitalComponentBps := ← parseNatStrict "leverage_capital_component_bps" lCapStr
      leverageResolutionComponentBps := ← parseNatStrict "leverage_resolution_component_bps" lResStr
      eligibleLacCents := ← parseNatStrict "eligible_lac_cents" eligStr
      rwaCents := ← parseNatStrict "rwa_cents" rwaStr
      leverageExposureCents := ← parseNatStrict "leverage_exposure_cents" lreStr
      parentInHongKong := ← parseBoolStrict "parent_in_hong_kong" hkParStr
      internalLacScalarBps := ← parseOptNatStrict "internal_lac_scalar_bps" scalarStr
      debtRemainingMaturityMonths := ← parseOptNatStrict "debt_remaining_maturity_months" matStr
      debtDenominationCents := ← parseOptNatStrict "debt_denomination_cents" denomStr
      stayPublicationDate := ← parseOptIsoStrict "stay_publication_date" stayPubStr
      severeWeatherDates := ← parseDateListStrict "severe_weather_dates" weathStr
      holidayDates := ← parseDateListStrict "holiday_dates" holStr
      contractGovernedByForeignLaw := ← parseOptBoolStrict "contract_governed_by_foreign_law" forLawStr
      contractualStayClauseIncluded := ← parseOptBoolStrict "contractual_stay_clause_included" clauseStr
      actualResolutionRecoveryCents := ← parseNatStrict "actual_resolution_recovery_cents" actRecStr
      hypotheticalLiquidationRecoveryCents := ← parseNatStrict "hypothetical_liquidation_recovery_cents" hypRecStr
      ncwolNoticeDate := ← parseOptIsoStrict "ncwol_notice_date" noticeStr
      rctReviewApplicationDate := ← parseOptIsoStrict "rct_review_application_date" appStr
      rctExtensionGranted := ← parseBoolStrict "rct_extension_granted" extStr
    }
    let r ← evalCap628Firo inp
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr "hkma.cap628.fi_resolution_lac_stay"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("assessment_date", jStr r.assessmentDate.toISO),
      ("entity_role", jStr r.entityRole.toSlug),
      ("is_gsib", jBool r.isGsib),
      ("firo_in_force", jBool r.firoInForce),
      ("lac_rules_in_force", jBool r.lacRulesInForce),
      ("stay_rules_in_force", jBool r.stayRulesInForce),
      ("tlac_phase", jStr r.tlacPhase),
      ("gsib_rwa_floor_bps", jNat r.gsibRwaFloorBps),
      ("gsib_lre_floor_bps", jNat r.gsibLreFloorBps),
      ("modelled_external_rwa_bps", jNat r.modelledExternalRwaBps),
      ("modelled_external_lre_bps", jNat r.modelledExternalLreBps),
      ("effective_scalar_bps", jNat r.effectiveScalarBps),
      ("max_internal_scalar_bps", jNat r.maxInternalScalarBps),
      ("internal_lac_scalar_valid", jBool r.internalLacScalarValid),
      ("required_lac_rwa_bps", jNat r.requiredLacRwaBps),
      ("required_lac_lre_bps", jNat r.requiredLacLreBps),
      ("required_lac_rwa_cents", jNat r.requiredLacRwaCents),
      ("required_lac_lre_cents", jNat r.requiredLacLreCents),
      ("required_lac_cents", jNat r.requiredLacCents),
      ("eligible_lac_cents", jNat r.eligibleLacCents),
      ("lac_binding_constraint", jStr r.lacBindingConstraint),
      ("lac_ratio_compliant", jBool r.lacRatioCompliant),
      ("lac_shortfall_cents", jNat r.lacShortfallCents),
      ("debt_gate_status", jStr r.debtGateStatus),
      ("debt_maturity_compliant", jOptBool r.debtMaturityCompliant),
      ("debt_denomination_compliant", jOptBool r.debtDenominationCompliant),
      ("debt_instrument_qualifying", jOptBool r.debtInstrumentQualifying),
      ("stay_publication_date", jOptStr r.stayPublicationDate),
      ("stay_expiry_date", jOptStr r.stayExpiryDate),
      ("stay_calendar_days_span", jNat r.stayCalendarDaysSpan),
      ("skipped_non_business_days", jArr (r.skippedNonBusinessDays.map jStr)),
      ("contractual_stay_required", jOptBool r.contractualStayRequired),
      ("contractual_stay_compliant", jOptBool r.contractualStayCompliant),
      ("contractual_stay_status", jStr r.contractualStayStatus),
      ("ncwol_eligible", jBool r.ncwolEligible),
      ("ncwol_compensation_cents", jNat r.ncwolCompensationCents),
      ("rct_review_period_months", jNat r.rctReviewPeriodMonths),
      ("rct_review_deadline_date", jOptStr r.rctReviewDeadlineDate),
      ("rct_application_timely", jOptBool r.rctApplicationTimely),
      ("rct_application_days_after_deadline", jNat r.rctApplicationDaysAfterDeadline),
      ("decision_effect_status", jStr r.decisionEffectStatus),
      ("overall_compliant", jBool r.overallCompliant),
      ("lean_theorems", jArr (cap628FiroLeanTheorems.map jStr))
    ]
  | _ => .error "expected 24 arguments"

private def runCap628FiroCli (args : List String) : IO UInt32 := do
  if args.length != 24 then
    IO.eprintln "Usage: hk-rules cap628-firo <24 positional args>"
    return 1
  match evalCap628FiroCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap628-firo", runCap628FiroCli)
]

end HKRules.Rules.Cap628.FiResolutionLacStay
