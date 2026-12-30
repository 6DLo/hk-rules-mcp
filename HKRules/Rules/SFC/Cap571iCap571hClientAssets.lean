/-
  HKRules.Rules.SFC.Cap571iCap571hClientAssets
  Clean-room formalization of Hong Kong Securities and Futures client asset rules:
  - Securities and Futures (Client Money) Rules (Cap. 571I, commenced 2003-04-01):
      s.4(4) 1-BD segregation, s.4(3)(a)(ii) 2-BD settlement/margin exemption,
      s.10 1-BD non-client money removal, s.11 1-BD SFC non-compliance notice,
      s.8 standing authority (12-month non-PI cap, PI exemption, 14d reminder, 7d confirmation),
      s.12 penalty ceilings (with Cap. 221 Sch. 8 Level 3 HK$10,000 / Level 6 HK$100,000).
  - Securities and Futures (Client Securities) Rules (Cap. 571H, commenced 2003-04-01):
      s.4 standing authority (12-month non-PI cap, PI exemption, 14d reminder, 7d confirmation),
      s.5 safe-custody deposit (as soon as reasonably practicable),
      s.8A margin collateral repledging limit (2006-10-01 transitional 180% -> 2007-10-01 permanent 140%,
      s.8A(3) next-BD cure window), s.12 1-BD SFC notice, s.13 penalty ceilings.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.SFC.Cap571iCap571hClientAssets

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

def clientAssetsRuleId : String := "securities.cap571i_cap571h_client_assets"

def cap571iCommencement : YMD := { year := 2003, month := 4, day := 1 }
def cap571hCommencement : YMD := { year := 2003, month := 4, day := 1 }
def cap571hS8aCommencement : YMD := { year := 2006, month := 10, day := 1 }
def cap571hS8aPermanent140Date : YMD := { year := 2007, month := 10, day := 1 }

def cap571iSegregationDeadlineBd : Nat := 1
def cap571iSettlementMarginExemptionBd : Nat := 2
def cap571iLegacyPreSfoGraceBd : Nat := 4
def cap571iNonClientRemovalBd : Nat := 1
def cap571iNoticeBd : Nat := 1
def cap571hNoticeBd : Nat := 1
def cap571hS5PromptnessReviewAdvisoryBd : Nat := 1
def cap571hS8aCureDeadlineBd : Nat := 1
def cap571hTransitionalCapPct : Nat := 180
def cap571hPermanentCapPct : Nat := 140

def standingAuthorityMaxMonthsNonPi : Nat := 12
def standingAuthorityReminderDays : Nat := 14
def standingAuthorityConfirmDays : Nat := 7

def fineLevel3Hkd : Nat := 10000
def fineLevel6Hkd : Nat := 100000
def coreBreachIndictableFineHkd : Nat := 200000
def coreBreachIndictableMonths : Nat := 24
def coreBreachSummaryMonths : Nat := 6
def fraudCoreIndictableFineHkd : Nat := 1000000
def fraudCoreIndictableMonths : Nat := 84
def fraudCoreSummaryFineHkd : Nat := 500000
def fraudCoreSummaryMonths : Nat := 12

inductive EvaluationMode where
  | cap571iClientMoney
  | cap571hSafeCustody
  | standingAuthority
  | cap571hRepledgingLimit
  deriving Repr, DecidableEq

inductive MoneyEventType where
  | receiptSegregation
  | nonClientMoneyRemoval
  | nonComplianceNotice
  deriving Repr, DecidableEq

inductive AuthorityRegime where
  | cap571iClientMoney
  | cap571hClientSecurities
  deriving Repr, DecidableEq

def EvaluationMode.toSlug : EvaluationMode → String
  | .cap571iClientMoney => "cap571i_client_money"
  | .cap571hSafeCustody => "cap571h_safe_custody"
  | .standingAuthority => "standing_authority"
  | .cap571hRepledgingLimit => "cap571h_repledging_limit"

def parseEvaluationMode (s : String) : Option EvaluationMode :=
  match s with
  | "cap571i_client_money" => some .cap571iClientMoney
  | "cap571h_safe_custody" => some .cap571hSafeCustody
  | "standing_authority" => some .standingAuthority
  | "cap571h_repledging_limit" => some .cap571hRepledgingLimit
  | _ => none

def parseMoneyEventType (s : String) : Option MoneyEventType :=
  match s with
  | "receipt_segregation" => some .receiptSegregation
  | "non_client_money_removal" => some .nonClientMoneyRemoval
  | "non_compliance_notice" => some .nonComplianceNotice
  | _ => none

def parseAuthorityRegime (s : String) : Option AuthorityRegime :=
  match s with
  | "cap571i_client_money" => some .cap571iClientMoney
  | "cap571h_client_securities" => some .cap571hClientSecurities
  | _ => none

structure PenaltyReceipt where
  sectionRef : String
  indictableFineHkd : Nat
  indictableImprisonmentMonths : Nat
  summaryFineHkd : Nat
  summaryImprisonmentMonths : Nat
  deriving Repr, DecidableEq

def evalPenalty (compliant coreBreach intentToDefraud : Bool)
    (secCoreStd secCoreFraud secMinorStd secMinorFraud : String) : PenaltyReceipt :=
  if compliant then
    { sectionRef := "none"
      indictableFineHkd := 0
      indictableImprisonmentMonths := 0
      summaryFineHkd := 0
      summaryImprisonmentMonths := 0 }
  else if coreBreach then
    if intentToDefraud then
      { sectionRef := secCoreFraud
        indictableFineHkd := fraudCoreIndictableFineHkd
        indictableImprisonmentMonths := fraudCoreIndictableMonths
        summaryFineHkd := fraudCoreSummaryFineHkd
        summaryImprisonmentMonths := fraudCoreSummaryMonths }
    else
      { sectionRef := secCoreStd
        indictableFineHkd := coreBreachIndictableFineHkd
        indictableImprisonmentMonths := coreBreachIndictableMonths
        summaryFineHkd := fineLevel6Hkd
        summaryImprisonmentMonths := coreBreachSummaryMonths }
  else
    let fine := if intentToDefraud then fineLevel6Hkd else fineLevel3Hkd
    { sectionRef := if intentToDefraud then secMinorFraud else secMinorStd
      indictableFineHkd := 0
      indictableImprisonmentMonths := 0
      summaryFineHkd := fine
      summaryImprisonmentMonths := 0 }

/-- Exact Gregorian day count since 1970-01-01 shifted to Nat for dates with year >= 1900. -/
def ymdToDayNum (d : YMD) : Nat :=
  let y := if d.month ≤ 2 then d.year - 1 else d.year
  let era := y / 400
  let yoe := y - era * 400
  let mp := if d.month ≤ 2 then d.month + 9 else d.month - 3
  let doy := (153 * mp + 2) / 5 + d.day - 1
  let doe := yoe * 365 + yoe / 4 - yoe / 100 + doy
  era * 146097 + doe

def calendarDaysBetween (startDate endDate : YMD) : Nat :=
  ymdToDayNum endDate - ymdToDayNum startDate

def exceedsMonthsCap (startDate expiryDate : YMD) (maxMonths : Nat) : Bool :=
  let totalMonths := (startDate.month - 1) + maxMonths
  let targetYear := startDate.year + (totalMonths / 12)
  let targetMonth := (totalMonths % 12) + 1
  let targetDay := Nat.min startDate.day (daysInMonth targetYear targetMonth)
  let capKey := targetYear * 10000 + targetMonth * 100 + targetDay
  decide (capKey < expiryDate.toKey)

structure ClientMoneyResult where
  sectionRef : String
  deadlineBd : Nat
  segregationExempt : Bool
  sfcNoticeBd : Nat
  allGatesPassed : Bool
  deficiencies : List String
  penalty : PenaltyReceipt
  deriving Repr, DecidableEq

def evalCap571iClientMoney (evType : MoneyEventType) (bdElapsed : Nat)
    (due2bd intentToDefraud : Bool) : ClientMoneyResult :=
  let (deadlineBd, segExempt, compliant, defic, coreBreach, sfcNoticeBd, secRef) :=
    match evType with
    | .receiptSegregation =>
      let dl := if due2bd then cap571iSettlementMarginExemptionBd else cap571iSegregationDeadlineBd
      let ok := decide (bdElapsed ≤ dl)
      let ds := if ok then [] else ["cap571i_s4_segregation_deadline_exceeded"]
      let nbd := if ok then 0 else cap571iNoticeBd
      let sr := if due2bd then "Cap. 571I s. 4(3)(a)(ii)" else "Cap. 571I s. 4(4)"
      (dl, due2bd, ok, ds, true, nbd, sr)
    | .nonClientMoneyRemoval =>
      let ok := decide (bdElapsed ≤ cap571iNonClientRemovalBd)
      let ds := if ok then [] else ["cap571i_s10_non_client_money_removal_overdue"]
      let nbd := if ok then 0 else cap571iNoticeBd
      (cap571iNonClientRemovalBd, false, ok, ds, false, nbd, "Cap. 571I s. 10")
    | .nonComplianceNotice =>
      let ok := decide (bdElapsed ≤ cap571iNoticeBd)
      let ds := if ok then [] else ["cap571i_s11_sfc_notice_overdue"]
      (cap571iNoticeBd, false, ok, ds, false, cap571iNoticeBd, "Cap. 571I s. 11")
  { sectionRef := secRef
    deadlineBd := deadlineBd
    segregationExempt := segExempt
    sfcNoticeBd := sfcNoticeBd
    allGatesPassed := compliant
    deficiencies := defic
    penalty := evalPenalty compliant coreBreach intentToDefraud
      "Cap. 571I s. 12(1)" "Cap. 571I s. 12(2)" "Cap. 571I s. 12(3)" "Cap. 571I s. 12(4)" }

structure SafeCustodyResult where
  deposited : Bool
  promptnessReviewRequired : Bool
  sfcNoticeBd : Nat
  allGatesPassed : Bool
  deficiencies : List String
  penalty : PenaltyReceipt
  deriving Repr, DecidableEq

def evalCap571hSafeCustody (deposited : Bool) (bdElapsed : Nat)
    (intentToDefraud : Bool) : SafeCustodyResult :=
  let promptReview := deposited && decide (cap571hS5PromptnessReviewAdvisoryBd < bdElapsed)
  let ds := if deposited then [] else ["cap571h_s5_not_deposited_in_safe_custody"]
  let nbd := if deposited then 0 else cap571hNoticeBd
  { deposited := deposited
    promptnessReviewRequired := promptReview
    sfcNoticeBd := nbd
    allGatesPassed := deposited
    deficiencies := ds
    penalty := evalPenalty deposited true intentToDefraud
      "Cap. 571H s. 13(3)" "Cap. 571H s. 13(4)" "Cap. 571H s. 13(1)" "Cap. 571H s. 13(2)" }

structure StandingAuthorityResult where
  sectionRef : String
  durationCalendarDays : Nat
  maxMonthsCapApplicable : Bool
  maxMonthsCap : Nat
  exceeds12MonthCap : Bool
  allGatesPassed : Bool
  deficiencies : List String
  penalty : PenaltyReceipt
  deriving Repr, DecidableEq

def evalStandingAuthority (regime : AuthorityRegime) (isPi : Bool)
    (startDate expiryDate : YMD) (isRenewal : Bool)
    (reminderDays : Nat) (clientObjected : Bool) (confirmDays : Nat)
    (intentToDefraud : Bool) : StandingAuthorityResult :=
  let exceeds12m := (!isPi) && exceedsMonthsCap startDate expiryDate standingAuthorityMaxMonthsNonPi
  let d1 := if exceeds12m then ["standing_authority_exceeds_12_month_cap"] else []
  let d2 := if isRenewal && decide (reminderDays < standingAuthorityReminderDays)
            then ["standing_authority_reminder_less_than_14_days"] else []
  let d3 := if isRenewal && clientObjected
            then ["standing_authority_client_objected"] else []
  let d4 := if isRenewal && decide (standingAuthorityConfirmDays < confirmDays)
            then ["standing_authority_confirmation_exceeds_7_days"] else []
  let ds := d1 ++ d2 ++ d3 ++ d4
  let ok := ds.isEmpty
  let confirmationOffence :=
    isRenewal && (!exceeds12m) && decide (standingAuthorityReminderDays ≤ reminderDays) &&
      (!clientObjected) && decide (standingAuthorityConfirmDays < confirmDays)
  let (minorStd, minorFraud) := match regime with
    | .cap571iClientMoney => ("Cap. 571I s. 12(3)", "Cap. 571I s. 12(4)")
    | .cap571hClientSecurities => ("Cap. 571H s. 13(1)", "Cap. 571H s. 13(2)")
  let secRef := match regime with
    | .cap571iClientMoney => "Cap. 571I s. 8"
    | .cap571hClientSecurities => "Cap. 571H s. 4"
  { sectionRef := secRef
    durationCalendarDays := calendarDaysBetween startDate expiryDate
    maxMonthsCapApplicable := !isPi
    maxMonthsCap := if isPi then 0 else standingAuthorityMaxMonthsNonPi
    exceeds12MonthCap := exceeds12m
    allGatesPassed := ok
    deficiencies := ds
    penalty := evalPenalty (!confirmationOffence) false intentToDefraud
      minorStd minorFraud minorStd minorFraud }

structure RepledgingResult where
  regimeName : String
  limitApplies : Bool
  capPct : Nat
  maxRepledgedCents : Nat
  capExceeded : Bool
  excessCents : Nat
  withinCureWindow : Bool
  uncuredBreach : Bool
  sfcNoticeBd : Nat
  reportingBreachMaxFineHkd : Nat
  allGatesPassed : Bool
  deficiencies : List String
  penalty : PenaltyReceipt
  deriving Repr, DecidableEq

def repledgingCapPct (assessmentDate : YMD) (licensedPre : Bool) : String × Bool × Nat :=
  if decide (assessmentDate.toKey < cap571hS8aCommencement.toKey) then
    ("pre_section_8a_no_statutory_cap", false, 0)
  else if decide (assessmentDate.toKey < cap571hS8aPermanent140Date.toKey) && licensedPre then
    ("transitional_180_pct", true, cap571hTransitionalCapPct)
  else
    ("permanent_140_pct", true, cap571hPermanentCapPct)

def evalRepledgingLimit (assessmentDate : YMD) (licensedPre : Bool)
    (repledgedCents marginLoansCents cureBd : Nat)
    (intentToDefraud : Bool) : RepledgingResult :=
  let (regName, limitApplies, capPct) := repledgingCapPct assessmentDate licensedPre
  let maxCents := if limitApplies then (marginLoansCents * capPct) / 100 else 0
  let exceeds := limitApplies && decide (maxCents < repledgedCents)
  let excess := if exceeds then repledgedCents - maxCents else 0
  let withinCure := exceeds && decide (cureBd ≤ cap571hS8aCureDeadlineBd)
  let uncured := exceeds && decide (cap571hS8aCureDeadlineBd < cureBd)
  let ds :=
    if uncured then ["cap571h_s8a_uncured_excess_repledge"]
    else if exceeds then ["cap571h_s8a_repledging_cap_exceeded"]
    else []
  let nbd := if uncured then cap571hNoticeBd else 0
  let repFine :=
    if uncured then (if intentToDefraud then fineLevel6Hkd else fineLevel3Hkd) else 0
  { regimeName := regName
    limitApplies := limitApplies
    capPct := capPct
    maxRepledgedCents := maxCents
    capExceeded := exceeds
    excessCents := excess
    withinCureWindow := withinCure
    uncuredBreach := uncured
    sfcNoticeBd := nbd
    reportingBreachMaxFineHkd := repFine
    allGatesPassed := !exceeds
    deficiencies := ds
    penalty := evalPenalty (!uncured) true intentToDefraud
      "Cap. 571H s. 13(3)" "Cap. 571H s. 13(4)" "Cap. 571H s. 13(1)" "Cap. 571H s. 13(2)" }

/-! ## Universal General-Property Theorems -/

theorem cap571i_segregation_deadline_exact_1bd_unless_2bd_exempt
    (bdElapsed : Nat) (due2bd intentToDefraud : Bool) :
    let r := evalCap571iClientMoney .receiptSegregation bdElapsed due2bd intentToDefraud
    r.deadlineBd = (if due2bd then 2 else 1) ∧
    r.allGatesPassed = decide (bdElapsed ≤ if due2bd then 2 else 1) := by
  cases due2bd <;>
    simp [evalCap571iClientMoney, cap571iSegregationDeadlineBd,
      cap571iSettlementMarginExemptionBd]

theorem cap571i_non_client_and_notice_deadline_exact_1bd
    (bdElapsed : Nat) (intentToDefraud : Bool) :
    (evalCap571iClientMoney .nonClientMoneyRemoval bdElapsed false intentToDefraud).deadlineBd = 1 ∧
    (evalCap571iClientMoney .nonComplianceNotice bdElapsed false intentToDefraud).deadlineBd = 1 ∧
    (evalCap571iClientMoney .nonComplianceNotice bdElapsed false intentToDefraud).sfcNoticeBd = 1 := by
  simp [evalCap571iClientMoney, cap571iNonClientRemovalBd, cap571iNoticeBd]

theorem cap571h_safe_custody_deposit_required
    (deposited : Bool) (bdElapsed : Nat) (intentToDefraud : Bool) :
    (evalCap571hSafeCustody deposited bdElapsed intentToDefraud).allGatesPassed = deposited ∧
    ((evalCap571hSafeCustody deposited bdElapsed intentToDefraud).deficiencies.isEmpty = deposited) := by
  cases deposited <;> simp [evalCap571hSafeCustody]

theorem standing_authority_12m_cap_non_pi_only
    (regime : AuthorityRegime) (startDate expiryDate : YMD)
    (isRenewal : Bool) (rem confirm : Nat) (obj fraud : Bool) :
    (evalStandingAuthority regime true startDate expiryDate isRenewal rem obj confirm fraud).exceeds12MonthCap = false ∧
    (evalStandingAuthority regime true startDate expiryDate isRenewal rem obj confirm fraud).maxMonthsCapApplicable = false ∧
    (evalStandingAuthority regime true startDate expiryDate isRenewal rem obj confirm fraud).maxMonthsCap = 0 ∧
    (evalStandingAuthority regime false startDate expiryDate isRenewal rem obj confirm fraud).maxMonthsCapApplicable = true ∧
    (evalStandingAuthority regime false startDate expiryDate isRenewal rem obj confirm fraud).maxMonthsCap = 12 := by
  simp [evalStandingAuthority, standingAuthorityMaxMonthsNonPi]

theorem calendar_days_between_self (d : YMD) :
    calendarDaysBetween d d = 0 := by
  simp [calendarDaysBetween]

theorem standing_authority_deemed_renewal_gates
    (regime : AuthorityRegime) (isPi : Bool) (startDate expiryDate : YMD)
    (rem confirm : Nat) (obj fraud : Bool) :
    (rem < 14 → (evalStandingAuthority regime isPi startDate expiryDate true rem obj confirm fraud).allGatesPassed = false) ∧
    (obj = true → (evalStandingAuthority regime isPi startDate expiryDate true rem obj confirm fraud).allGatesPassed = false) ∧
    (7 < confirm → (evalStandingAuthority regime isPi startDate expiryDate true rem obj confirm fraud).allGatesPassed = false) := by
  refine ⟨?_, ?_, ?_⟩
  · intro h
    simp [evalStandingAuthority, standingAuthorityReminderDays, h]
  · intro h
    simp [evalStandingAuthority, h]
  · intro h
    simp [evalStandingAuthority, standingAuthorityConfirmDays, h]

theorem repledging_cap_effective_date_routing
    (d : YMD) (licensedPre : Bool) :
    (d.toKey < cap571hS8aCommencement.toKey → (repledgingCapPct d licensedPre).2.1 = false) ∧
    (cap571hS8aCommencement.toKey ≤ d.toKey → d.toKey < cap571hS8aPermanent140Date.toKey →
      licensedPre = true → (repledgingCapPct d licensedPre).2.1 = true ∧ (repledgingCapPct d licensedPre).2.2 = 180) ∧
    (cap571hS8aCommencement.toKey ≤ d.toKey → d.toKey < cap571hS8aPermanent140Date.toKey →
      licensedPre = false → (repledgingCapPct d licensedPre).2.1 = true ∧ (repledgingCapPct d licensedPre).2.2 = 140) ∧
    (cap571hS8aPermanent140Date.toKey ≤ d.toKey →
      (repledgingCapPct d licensedPre).2.1 = true ∧ (repledgingCapPct d licensedPre).2.2 = 140) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro h
    simp [repledgingCapPct, h]
  · intro h1 h2 hpre
    have hnot : ¬ (d.toKey < cap571hS8aCommencement.toKey) := Nat.not_lt.mpr h1
    simp [repledgingCapPct, hnot, h2, hpre, cap571hTransitionalCapPct]
  · intro h1 h2 hpre
    have hnot : ¬ (d.toKey < cap571hS8aCommencement.toKey) := Nat.not_lt.mpr h1
    simp [repledgingCapPct, hnot, h2, hpre, cap571hPermanentCapPct]
  · intro h
    have h1 : cap571hS8aCommencement.toKey ≤ cap571hS8aPermanent140Date.toKey := by decide
    have hnot1 : ¬ (d.toKey < cap571hS8aCommencement.toKey) := Nat.not_lt.mpr (Nat.le_trans h1 h)
    have hnot2 : ¬ (d.toKey < cap571hS8aPermanent140Date.toKey) := Nat.not_lt.mpr h
    simp [repledgingCapPct, hnot1, hnot2, cap571hPermanentCapPct]

theorem repledging_excess_zero_when_within_cap
    (d : YMD) (licensedPre : Bool) (repledged loans cureBd : Nat) (fraud : Bool)
    (h : let r := evalRepledgingLimit d licensedPre repledged loans cureBd fraud
         r.capExceeded = false) :
    (evalRepledgingLimit d licensedPre repledged loans cureBd fraud).excessCents = 0 ∧
    (evalRepledgingLimit d licensedPre repledged loans cureBd fraud).uncuredBreach = false ∧
    (evalRepledgingLimit d licensedPre repledged loans cureBd fraud).allGatesPassed = true := by
  simp only [evalRepledgingLimit] at h ⊢
  simp [h]

theorem penalty_zero_when_compliant
    (coreBreach fraud : Bool) (s1 s2 s3 s4 : String) :
    let p := evalPenalty true coreBreach fraud s1 s2 s3 s4
    p.indictableFineHkd = 0 ∧ p.indictableImprisonmentMonths = 0 ∧
    p.summaryFineHkd = 0 ∧ p.summaryImprisonmentMonths = 0 := by
  simp [evalPenalty]

theorem fraud_penalty_strictly_dominates_non_fraud
    (coreBreach : Bool) (s1 s2 s3 s4 : String) :
    (evalPenalty false coreBreach false s1 s2 s3 s4).summaryFineHkd <
    (evalPenalty false coreBreach true s1 s2 s3 s4).summaryFineHkd ∧
    (coreBreach = true →
      (evalPenalty false coreBreach false s1 s2 s3 s4).indictableFineHkd <
      (evalPenalty false coreBreach true s1 s2 s3 s4).indictableFineHkd) ∧
    (coreBreach = false →
      (evalPenalty false coreBreach false s1 s2 s3 s4).indictableFineHkd = 0 ∧
      (evalPenalty false coreBreach true s1 s2 s3 s4).indictableFineHkd = 0) := by
  cases coreBreach <;>
    simp [evalPenalty, fineLevel3Hkd, fineLevel6Hkd, coreBreachIndictableFineHkd,
      fraudCoreIndictableFineHkd, fraudCoreSummaryFineHkd]

theorem all_gates_passed_iff_empty_deficiencies
    (evType : MoneyEventType) (bdElapsed : Nat) (due2bd fraud : Bool)
    (deposited : Bool) (regime : AuthorityRegime) (isPi : Bool)
    (startDate expiryDate : YMD) (isRenewal : Bool) (rem confirm : Nat) (obj : Bool)
    (d : YMD) (licensedPre : Bool) (repledged loans cureBd : Nat) :
    ((evalCap571iClientMoney evType bdElapsed due2bd fraud).allGatesPassed = true ↔
      (evalCap571iClientMoney evType bdElapsed due2bd fraud).deficiencies = []) ∧
    ((evalCap571hSafeCustody deposited bdElapsed fraud).allGatesPassed = true ↔
      (evalCap571hSafeCustody deposited bdElapsed fraud).deficiencies = []) ∧
    ((evalStandingAuthority regime isPi startDate expiryDate isRenewal rem obj confirm fraud).allGatesPassed = true ↔
      (evalStandingAuthority regime isPi startDate expiryDate isRenewal rem obj confirm fraud).deficiencies = []) ∧
    ((evalRepledgingLimit d licensedPre repledged loans cureBd fraud).allGatesPassed = true ↔
      (evalRepledgingLimit d licensedPre repledged loans cureBd fraud).deficiencies = []) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · cases evType <;> by_cases h1 : due2bd = true <;> by_cases h2 : bdElapsed ≤ 1 <;>
      by_cases h3 : bdElapsed ≤ 2 <;>
      simp [evalCap571iClientMoney, cap571iSegregationDeadlineBd,
        cap571iSettlementMarginExemptionBd, cap571iNonClientRemovalBd,
        cap571iNoticeBd, h1, h2, h3]
  · cases deposited <;> simp [evalCap571hSafeCustody]
  · simp [evalStandingAuthority, List.isEmpty_iff]
  · simp only [evalRepledgingLimit]
    by_cases he : (repledgingCapPct d licensedPre).2.1 = true <;>
      by_cases hc : cap571hS8aCureDeadlineBd < cureBd <;>
      by_cases hx : loans * (repledgingCapPct d licensedPre).2.2 / 100 < repledged <;>
      simp [he, hc, hx]
    all_goals omega

/-! ## Strict CLI Parsing & JSON Rendering -/

private def isAllDigits (s : String) : Bool :=
  !s.isEmpty && s.toList.all (fun c => decide ('0' ≤ c && c ≤ '9'))

def parseNatStrict (field s : String) : Except String Nat :=
  if !isAllDigits s then
    .error s!"Invalid integer for {field}: {s}"
  else if s.length > 1 && s.startsWith "0" then
    .error s!"Leading zeros not permitted for {field}: {s}"
  else
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"Invalid integer for {field}: {s}"

def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {s}"

def parseIsoStrict (field s : String) : Except String YMD :=
  if s.length != 10 then
    .error s!"Invalid ISO date for {field}: {s}"
  else
    match s.splitOn "-" with
    | [yStr, mStr, dStr] =>
      if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
         isAllDigits yStr && isAllDigits mStr && isAllDigits dStr then
        match yStr.toNat?, mStr.toNat?, dStr.toNat? with
        | some y, some m, some d =>
          if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ daysInMonth y m then
            .ok { year := y, month := m, day := d }
          else
            .error s!"Calendar-invalid ISO date for {field}: {s}"
        | _, _, _ => .error s!"Invalid ISO date for {field}: {s}"
      else
        .error s!"Invalid ISO date for {field}: {s}"
    | _ => .error s!"Invalid ISO date for {field}: {s}"

private def penaltyFields (p : PenaltyReceipt) : List (String × String) := [
  ("penalty_section", jStr p.sectionRef),
  ("penalty_indictable_fine_hkd", jNat p.indictableFineHkd),
  ("penalty_indictable_imprisonment_months", jNat p.indictableImprisonmentMonths),
  ("penalty_summary_fine_hkd", jNat p.summaryFineHkd),
  ("penalty_summary_imprisonment_months", jNat p.summaryImprisonmentMonths)
]

/--
  CLI handler for `hk-rules cap571i-cap571h <mode> <mode args...>`.
-/
def runClientAssetsCli (args : List String) : IO UInt32 := do
  let res : Except String String :=
    match args with
    | ["cap571i_client_money", evStr, evDateStr, actDateStr, bdStr, due2Str, fraudStr] => do
      let ev ← match parseMoneyEventType evStr with
        | some v => .ok v
        | none => .error s!"Unsupported money_event_type: {evStr}"
      let evDate ← parseIsoStrict "event_date" evDateStr
      let actDate ← parseIsoStrict "action_date" actDateStr
      if decide (evDate.toKey < cap571iCommencement.toKey) then
        .error "event_date before Cap. 571I commencement"
      if decide (actDate.toKey < evDate.toKey) then
        .error "action_date before event_date"
      let bd ← parseNatStrict "business_days_elapsed" bdStr
      if decide (calendarDaysBetween evDate actDate < bd) then
        .error "business_days_elapsed cannot exceed calendar days elapsed between event_date and action_date"
      let due2 ← match ev with
        | .receiptSegregation => parseBoolStrict "settlement_or_margin_due_within_2bd" due2Str
        | _ => if due2Str == "-" then .ok false else .error "unexpected settlement_or_margin_due_within_2bd"
      let fraud ← parseBoolStrict "intent_to_defraud" fraudStr
      let r := evalCap571iClientMoney ev bd due2 fraud
      .ok (jObj ([
        ("ok", jBool true),
        ("rule_id", jStr clientAssetsRuleId),
        ("evaluation_mode", jStr "cap571i_client_money"),
        ("section_ref", jStr r.sectionRef),
        ("deadline_business_days", jNat r.deadlineBd),
        ("segregation_exempt", jBool r.segregationExempt),
        ("sfc_notice_deadline_business_days", jNat r.sfcNoticeBd),
        ("all_gates_passed", jBool r.allGatesPassed),
        ("deficiencies", jArr (r.deficiencies.map jStr))
      ] ++ penaltyFields r.penalty))
    | ["cap571h_safe_custody", evDateStr, actDateStr, depStr, bdStr, fraudStr] => do
      let evDate ← parseIsoStrict "event_date" evDateStr
      let actDate ← parseIsoStrict "action_date" actDateStr
      if decide (evDate.toKey < cap571hCommencement.toKey) then
        .error "event_date before Cap. 571H commencement"
      if decide (actDate.toKey < evDate.toKey) then
        .error "action_date before event_date"
      let dep ← parseBoolStrict "deposited_in_safe_custody" depStr
      let bd ← parseNatStrict "business_days_elapsed" bdStr
      if decide (calendarDaysBetween evDate actDate < bd) then
        .error "business_days_elapsed cannot exceed calendar days elapsed between event_date and action_date"
      let fraud ← parseBoolStrict "intent_to_defraud" fraudStr
      let r := evalCap571hSafeCustody dep bd fraud
      .ok (jObj ([
        ("ok", jBool true),
        ("rule_id", jStr clientAssetsRuleId),
        ("evaluation_mode", jStr "cap571h_safe_custody"),
        ("section_ref", jStr "Cap. 571H s. 5"),
        ("deposited_in_safe_custody", jBool r.deposited),
        ("promptness_review_required", jBool r.promptnessReviewRequired),
        ("sfc_notice_deadline_business_days", jNat r.sfcNoticeBd),
        ("all_gates_passed", jBool r.allGatesPassed),
        ("deficiencies", jArr (r.deficiencies.map jStr))
      ] ++ penaltyFields r.penalty))
    | ["standing_authority", regStr, piStr, startStr, expStr, renStr, remStr, objStr, confStr, fraudStr] => do
      let reg ← match parseAuthorityRegime regStr with
        | some v => .ok v
        | none => .error s!"Unsupported authority_regime: {regStr}"
      let isPi ← parseBoolStrict "is_professional_investor" piStr
      let sd ← parseIsoStrict "authority_start_date" startStr
      let ed ← parseIsoStrict "authority_expiry_date" expStr
      let comm := match reg with
        | .cap571iClientMoney => cap571iCommencement
        | .cap571hClientSecurities => cap571hCommencement
      if decide (sd.toKey < comm.toKey) then
        .error "authority_start_date before commencement"
      if decide (ed.toKey ≤ sd.toKey) then
        .error "authority_expiry_date must be after authority_start_date"
      let isRen ← parseBoolStrict "is_deemed_renewal" renStr
      let (rem, obj, conf) ←
        if isRen then do
          let r1 ← parseNatStrict "reminder_notice_days_before_expiry" remStr
          let o1 ← parseBoolStrict "client_objected_before_expiry" objStr
          let c1 ← parseNatStrict "confirmation_sent_days_after_expiry" confStr
          .ok (r1, o1, c1)
        else if remStr == "-" && objStr == "-" && confStr == "-" then
          .ok (0, false, 0)
        else
          .error "unexpected renewal field when is_deemed_renewal=false"
      let fraud ← parseBoolStrict "intent_to_defraud" fraudStr
      let r := evalStandingAuthority reg isPi sd ed isRen rem obj conf fraud
      let optNatJson (b : Bool) (n : Nat) : String := if b then jNat n else "null"
      let optBoolJson (b v : Bool) : String := if b then jBool v else "null"
      .ok (jObj ([
        ("ok", jBool true),
        ("rule_id", jStr clientAssetsRuleId),
        ("evaluation_mode", jStr "standing_authority"),
        ("authority_regime", jStr regStr),
        ("section_ref", jStr r.sectionRef),
        ("is_professional_investor", jBool isPi),
        ("duration_calendar_days", jNat r.durationCalendarDays),
        ("max_months_cap_applicable", jBool r.maxMonthsCapApplicable),
        ("max_months_cap", jNat r.maxMonthsCap),
        ("exceeds_12_month_cap", jBool r.exceeds12MonthCap),
        ("is_deemed_renewal", jBool isRen),
        ("reminder_notice_days_before_expiry", optNatJson isRen rem),
        ("required_reminder_days", jNat standingAuthorityReminderDays),
        ("client_objected_before_expiry", optBoolJson isRen obj),
        ("confirmation_sent_days_after_expiry", optNatJson isRen conf),
        ("max_confirmation_days", jNat standingAuthorityConfirmDays),
        ("all_gates_passed", jBool r.allGatesPassed),
        ("deficiencies", jArr (r.deficiencies.map jStr))
      ] ++ penaltyFields r.penalty))
    | ["cap571h_repledging_limit", dateStr, preStr, repStr, loanStr, cureStr, fraudStr] => do
      let d ← parseIsoStrict "assessment_date" dateStr
      if decide (d.toKey < cap571hCommencement.toKey) then
        .error "assessment_date before Cap. 571H commencement"
      let pre ← parseBoolStrict "intermediary_licensed_before_2006_10_01" preStr
      let rep ← parseNatStrict "aggregate_repledged_value_cents" repStr
      let loan ← parseNatStrict "aggregate_margin_loans_cents" loanStr
      let cure ← parseNatStrict "cure_business_days_elapsed" cureStr
      let fraud ← parseBoolStrict "intent_to_defraud" fraudStr
      let r := evalRepledgingLimit d pre rep loan cure fraud
      .ok (jObj ([
        ("ok", jBool true),
        ("rule_id", jStr clientAssetsRuleId),
        ("evaluation_mode", jStr "cap571h_repledging_limit"),
        ("section_ref", jStr "Cap. 571H s. 8A"),
        ("repledging_regime", jStr r.regimeName),
        ("limit_applies", jBool r.limitApplies),
        ("repledging_cap_pct", jNat r.capPct),
        ("max_repledged_value_cents", jNat r.maxRepledgedCents),
        ("repledging_cap_exceeded", jBool r.capExceeded),
        ("excess_repledged_value_cents", jNat r.excessCents),
        ("within_next_bd_cure_window", jBool r.withinCureWindow),
        ("uncured_s8a_breach", jBool r.uncuredBreach),
        ("sfc_notice_deadline_business_days", jNat r.sfcNoticeBd),
        ("reporting_breach_max_fine_hkd", jNat r.reportingBreachMaxFineHkd),
        ("all_gates_passed", jBool r.allGatesPassed),
        ("deficiencies", jArr (r.deficiencies.map jStr))
      ] ++ penaltyFields r.penalty))
    | _ => .error "Usage: hk-rules cap571i-cap571h <mode> <mode args...>"
  match res with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap571i-cap571h", runClientAssetsCli)
]

end HKRules.Rules.SFC.Cap571iCap571hClientAssets
