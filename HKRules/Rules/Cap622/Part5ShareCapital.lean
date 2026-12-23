/-
  HKRules.Rules.Cap622.Part5ShareCapital
  Clean-room formalization of Hong Kong Companies Ordinance (Cap. 622) Part 5:
  - Court-free reduction of share capital (ss. 204-207, 215-225, s. 622; Forms NSC17 & NSC19)
  - Share redemption / buy-back out of capital (ss. 204-207, 257-266, 270, s. 622; Forms NSC17 & NSC2)
  - Financial assistance authorization tracks (ss. 283-289; Form NSC9):
    * Track 1 (`fa_s283_5pct`): board resolution + voting-in-favour solvency statement +
      cumulative 5% shareholders'-funds safe harbour + 15-day post-assistance member notice
    * Track 2 (`fa_s284_unanimous`): 100% written member approval + 12-month validity
    * Track 3 (`fa_s285_ordinary`): 14-day prior info notice + 28-day waiting period +
      5% voting-rights / 5% headcount minority court restraint standing + 7-day Form NSC9 +
      15-day s. 289 court order office copy filing

  Exact integer arithmetic; pure Lean kernel formalization with zero external dependencies.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap622.AgmDeadline

namespace HKRules.Rules.Cap622.Part5ShareCapital

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum addDays)
open HKRules.Rules.Cap622.AgmDeadline (addCalendarMonthsClamped)

def part5RuleId : String :=
  "companies.cap622.part5_share_capital"

def part5VerificationTier : String :=
  "tier3_lean4_proved"

def cap622Part5Commencement : YMD :=
  { year := 2014, month := 3, day := 3 }

def srAfterSolvencyMaxDays : Nat := 15
def srRegistrationMaxDays : Nat := 15
def creditorObjectionDays : Nat := 35
def unopposedMinDayExcl : Nat := 35
def unopposedMinDayIncl : Nat := 36
def unopposedMaxDayIncl : Nat := 49
def s225OrderMaxDays : Nat := 15
def nsc2MaxDaysAfterDelivery : Nat := 15
def faSolvencyValidityMonths : Nat := 12
def s283Denom : Nat := 20
def s283MemberNoticeMaxDays : Nat := 15
def s285InfoNoticeMinDays : Nat := 14
def s285WaitingMinDays : Nat := 28
def s286VoteDenom : Nat := 20
def s286MemberDenom : Nat := 20
def s286Nsc9MaxDays : Nat := 7
def s289OrderMaxDays : Nat := 15

def maxDirectorsBound : Nat := 10000
def maxAmountCentsBound : Nat := 10000000000000000
def maxVotesBound : Nat := 1000000000000000
def maxMembersBound : Nat := 1000000000

def part5LeanTheorems : List String := [
  "HKRules.Rules.Cap622.Part5ShareCapital.cap622_part5_sr_and_5_to_7_week_window",
  "HKRules.Rules.Cap622.Part5ShareCapital.cap622_part5_opposed_s225_15day_window",
  "HKRules.Rules.Cap622.Part5ShareCapital.cap622_part5_sr_reg_and_nsc2_15day_bounds",
  "HKRules.Rules.Cap622.Part5ShareCapital.cap622_part5_nsc17_before_notice",
  "HKRules.Rules.Cap622.Part5ShareCapital.cap622_s283_aggregate_5pct_safe_harbour",
  "HKRules.Rules.Cap622.Part5ShareCapital.cap622_nsc17_all_directors_vs_s283_favour",
  "HKRules.Rules.Cap622.Part5ShareCapital.cap622_s285_28day_minority_gate",
  "HKRules.Rules.Cap622.Part5ShareCapital.cap622_fa_12month_solvency_validity",
  "HKRules.Rules.Cap622.Part5ShareCapital.cap622_s283_notice_and_s286_nsc9_and_s289_order_bounds"
]

inductive Part5TxType where
  | capitalReduction
  | buybackOutOfCapital
  | faS283
  | faS284
  | faS285
  deriving Repr, DecidableEq

def Part5TxType.toSlug : Part5TxType → String
  | .capitalReduction => "capital_reduction"
  | .buybackOutOfCapital => "buyback_out_of_capital"
  | .faS283 => "fa_s283_5pct"
  | .faS284 => "fa_s284_unanimous"
  | .faS285 => "fa_s285_ordinary"

def parseTxType (s : String) : Option Part5TxType :=
  match s.trimAscii.toString with
  | "capital_reduction" => some .capitalReduction
  | "buyback_out_of_capital" => some .buybackOutOfCapital
  | "fa_s283_5pct" => some .faS283
  | "fa_s284_unanimous" => some .faS284
  | "fa_s285_ordinary" => some .faS285
  | _ => none

def Part5TxType.isFA : Part5TxType → Bool
  | .faS283 | .faS284 | .faS285 => true
  | .capitalReduction | .buybackOutOfCapital => false

/-- Pure integer day-window check: `anchor ≤ target ∧ target ≤ anchor + limit`. -/
def withinDayWindow (anchor target limit : Nat) : Bool :=
  decide (anchor ≤ target ∧ target ≤ anchor + limit)

/-- Pure s. 216/259 vs ss. 283-285 solvency statement signer check. -/
def solvencySignatureCheck
    (txType : Part5TxType)
    (totalDirectors directorsVotingInFavour signedDirectors : Nat) : Bool :=
  if txType.isFA then
    decide (1 ≤ totalDirectors ∧ 1 ≤ directorsVotingInFavour ∧
      directorsVotingInFavour ≤ totalDirectors ∧ signedDirectors = directorsVotingInFavour)
  else
    decide (1 ≤ totalDirectors ∧ signedDirectors = totalDirectors)

/-- Pure s. 283 cumulative 5% shareholders'-funds safe harbour check. -/
def s283CapCheck (shareholdersFundsCents newAssistanceCents priorUnrepaidS283Cents : Nat) : Bool :=
  decide (s283Denom * (newAssistanceCents + priorUnrepaidS283Cents) ≤ shareholdersFundsCents)

/-- Pure s. 286(1) minority court restraint standing check:
    `(a)` company limited by shares -> `>= 5%` voting rights;
    `(b)` in any other case -> `>= 5%` total members.
    (Note: s. 286(2) disqualifies members who consented to or voted in favour.) -/
def s286MinorityStanding
    (limitedByShares : Bool)
    (totalVotes dissentingVotes totalMembers dissentingMembers : Nat) : Bool :=
  if limitedByShares then
    decide (0 < totalVotes) && decide (s286VoteDenom * dissentingVotes ≥ totalVotes)
  else
    decide (0 < totalMembers) && decide (s286MemberDenom * dissentingMembers ≥ totalMembers)

/-- Pure unopposed 5-to-7-week completion window check (day 36 to day 49 inclusive). -/
def unopposedWindowStatus (srDay compDay : Nat) : String × Bool :=
  if decide ((compDay : Int) - (srDay : Int) ≤ (unopposedMinDayExcl : Int)) then
    ("too_early_within_5_week_objection", false)
  else if decide ((compDay : Int) - (srDay : Int) > (unopposedMaxDayIncl : Int)) then
    ("too_late_past_7_week_deadline", false)
  else
    ("ok", true)

/-- Pure opposed s. 225 15-day Form NSC19 window check. -/
def opposedS225WindowStatus (orderDay compDay : Nat) : String × Bool :=
  if decide (compDay < orderDay) then
    ("too_early_before_court_order", false)
  else if decide (compDay > orderDay + s225OrderMaxDays) then
    ("too_late_past_s225_15day_deadline", false)
  else
    ("ok", true)

/-- Pure FA Track 3 ordinary-resolution window status (requires `solvDay ≤ resDay`). -/
def faS285WindowStatus (solvDay resDay expiryDay compDay : Nat) : String × Bool :=
  if decide (resDay < solvDay) then
    ("resolution_before_solvency_statement", false)
  else if decide (compDay < solvDay) then
    ("too_early_before_solvency_statement", false)
  else if decide (compDay < resDay) then
    ("too_early_before_resolution", false)
  else if decide ((compDay : Int) - (resDay : Int) < (s285WaitingMinDays : Int)) then
    ("too_early_within_28day_restraint_window", false)
  else if decide (compDay > expiryDay) then
    ("too_late_past_12month_solvency_validity", false)
  else
    ("ok", true)

/-- Structured input mirroring `hk_share_capital_part5_eval`. -/
structure Part5Input where
  txType : Part5TxType
  solvencyStatementDate : YMD
  totalDirectors : Nat
  signedDirectors : Nat
  directorsVotingInFavour : Nat
  solvencyTest12mPassed : Bool
  boardResolutionDate? : Option YMD
  resolutionDate? : Option YMD
  srRegistrationDate? : Option YMD
  earliestNoticeDate? : Option YMD
  nsc17FilingDate? : Option YMD
  completionDate : YMD
  courtObjectionFiled : Bool
  courtOrderDate? : Option YMD
  shareDeliveryDate? : Option YMD
  nsc2FilingDate? : Option YMD
  shareholdersFundsCents : Nat
  newAssistanceCents : Nat
  priorUnrepaidS283Cents : Nat
  memberNoticeDate? : Option YMD
  unanimousWrittenApproval : Bool
  limitedByShares : Bool := true
  totalVotingRights : Nat
  dissentingVotingRights : Nat
  totalMembers : Nat
  dissentingMembers : Nat
  courtApplicationServedDate? : Option YMD
  nsc9FilingDate? : Option YMD
  courtOrderFilingDate? : Option YMD
  deriving Repr, DecidableEq

/-- Structured output mirroring `hk_share_capital_part5_eval`. -/
structure Part5Result where
  txType : Part5TxType
  solvencyStatementDate : YMD
  solvencyStatementForm : String
  requiredReturnForm : String
  signerRule : String
  totalDirectors : Nat
  directorsVotingInFavour : Nat
  signedDirectors : Nat
  solvencyTest12mPassed : Bool
  solvencySignatureOk : Bool
  sameDayBoardSolvencyOk : Option Bool
  srDeadlineDate : Option YMD
  srWithin15Days : Option Bool
  srRegistrationDeadlineDate : Option YMD
  srRegistrationOk : Option Bool
  nsc17FilingOk : Option Bool
  creditorObjectionEndDate : Option YMD
  completionWindowEarliestDate : Option YMD
  completionWindowLatestDate : Option YMD
  completionDaysFromResolution : Option Int
  completionWindowStatus : String
  completionWindowOk : Bool
  nsc2DeadlineDate : Option YMD
  nsc2FilingOk : Option Bool
  solvency12mExpiryDate : Option YMD
  solvencyWithin12m : Option Bool
  aggregateS283AssistanceCents : Option Nat
  s2835pctCapOk : Option Bool
  s283MemberNoticeOk : Option Bool
  s284UnanimousOk : Option Bool
  s285PriorInfoNoticeOk : Option Bool
  s285Waiting28dOk : Option Bool
  s286MinorityRestraintStanding : Option Bool
  s286Nsc9FilingOk : Option Bool
  s289CourtOrderFilingOk : Option Bool
  allGatesPassed : Bool
  effectiveUpon : String
  staleWeightWarning : Option String
  deriving Repr, DecidableEq

private def optAllTrue : List (Option Bool) → Bool
  | [] => true
  | none :: rest => optAllTrue rest
  | some b :: rest => b && optAllTrue rest

def evalPart5 (inp : Part5Input) : Part5Result :=
  let solvDay := toDayNum inp.solvencyStatementDate
  let compDay := toDayNum inp.completionDate
  let solvSigOk :=
    solvencySignatureCheck inp.txType inp.totalDirectors inp.directorsVotingInFavour inp.signedDirectors
  match inp.txType with
  | .capitalReduction | .buybackOutOfCapital =>
    let isCapRed := inp.txType == .capitalReduction
    let solvForm := "NSC17"
    let reqForm := if isCapRed then "NSC19" else "NSC2"
    let signerRule := "all_directors"
    let resDate := inp.resolutionDate?.getD inp.solvencyStatementDate
    let resDay := toDayNum resDate
    let srDeadline := addDays inp.solvencyStatementDate srAfterSolvencyMaxDays
    let srWithin15 := withinDayWindow solvDay resDay srAfterSolvencyMaxDays
    let srRegDeadline := addDays resDate srRegistrationMaxDays
    let srRegOk := inp.srRegistrationDate?.map (fun d => withinDayWindow resDay (toDayNum d) srRegistrationMaxDays)
    let nsc17Ok :=
      match inp.nsc17FilingDate?, inp.earliestNoticeDate? with
      | some f, some n =>
        let fDay := toDayNum f
        let nDay := toDayNum n
        some (decide (solvDay ≤ fDay ∧ fDay ≤ nDay))
      | _, _ => none
    let objEnd := addDays resDate creditorObjectionDays
    let compDaysFromRes : Int := (compDay : Int) - (resDay : Int)
    let (compEarliest, compLatest, winStatus, winOk, winWarn) :=
      if !inp.courtObjectionFiled then
        let earliest := addDays resDate unopposedMinDayIncl
        let latest := addDays resDate unopposedMaxDayIncl
        let (st, ok) := unopposedWindowStatus resDay compDay
        let w :=
          if st == "too_early_within_5_week_objection" then
            ["Day 35 is the last day of the 5-week creditor objection period under Cap. 1 s. 71(1)(a); Form NSC19 or buy-back payment out of capital must occur on day 36 to day 49."]
          else if st == "too_late_past_7_week_deadline" then
            ["The 7-week (day 49) outer deadline after the special resolution has expired."]
          else
            []
        (some earliest, some latest, st, ok, w)
      else if isCapRed then
        match inp.courtOrderDate? with
        | none =>
          (none, none, "opposed_awaiting_court_order", false,
            ["Court objection filed: supply court_order_date to verify the s. 225 15-day Form NSC19 deadline."])
        | some od =>
          let oDay := toDayNum od
          let (st, ok) := opposedS225WindowStatus oDay compDay
          (some od, some (addDays od s225OrderMaxDays), st, ok, [])
      else
        let st :=
          if inp.courtOrderDate?.isSome then
            "opposed_subject_to_court_order_terms"
          else
            "opposed_awaiting_court_order"
        (none, none, st, false,
          ["Opposed buy-back out of capital (ss. 263-265): payment timing is governed by court order terms rather than the unopposed 5-to-7-week window."])
    let nsc2Deadline :=
      if !isCapRed then
        inp.shareDeliveryDate?.map (fun d => addDays d nsc2MaxDaysAfterDelivery)
      else
        none
    let nsc2Ok :=
      if !isCapRed then
        match inp.shareDeliveryDate?, inp.nsc2FilingDate? with
        | some del, some fil => some (withinDayWindow (toDayNum del) (toDayNum fil) nsc2MaxDaysAfterDelivery)
        | _, _ => none
      else
        none
    let sigWarn :=
      if !solvSigOk then
        ["Cap. 622 ss. 216/259 require ALL directors to sign Form NSC17 (unlike s. 283 financial assistance, which requires only directors voting in favour)."]
      else
        []
    let srWarn :=
      if !srWithin15 then
        ["Cap. 622 ss. 217/260 require the special resolution to be passed within 15 days after the Form NSC17 solvency statement date (not 14 days)."]
      else
        []
    let warns := sigWarn ++ srWarn ++ winWarn
    let allOk :=
      inp.solvencyTest12mPassed && solvSigOk && srWithin15 && winOk &&
        optAllTrue [srRegOk, nsc17Ok, nsc2Ok]
    {
      txType := inp.txType
      solvencyStatementDate := inp.solvencyStatementDate
      solvencyStatementForm := solvForm
      requiredReturnForm := reqForm
      signerRule := signerRule
      totalDirectors := inp.totalDirectors
      directorsVotingInFavour := inp.directorsVotingInFavour
      signedDirectors := inp.signedDirectors
      solvencyTest12mPassed := inp.solvencyTest12mPassed
      solvencySignatureOk := solvSigOk
      sameDayBoardSolvencyOk := none
      srDeadlineDate := some srDeadline
      srWithin15Days := some srWithin15
      srRegistrationDeadlineDate := some srRegDeadline
      srRegistrationOk := srRegOk
      nsc17FilingOk := nsc17Ok
      creditorObjectionEndDate := some objEnd
      completionWindowEarliestDate := compEarliest
      completionWindowLatestDate := compLatest
      completionDaysFromResolution := some compDaysFromRes
      completionWindowStatus := winStatus
      completionWindowOk := winOk
      nsc2DeadlineDate := nsc2Deadline
      nsc2FilingOk := nsc2Ok
      solvency12mExpiryDate := none
      solvencyWithin12m := none
      aggregateS283AssistanceCents := none
      s2835pctCapOk := none
      s283MemberNoticeOk := none
      s284UnanimousOk := none
      s285PriorInfoNoticeOk := none
      s285Waiting28dOk := none
      s286MinorityRestraintStanding := none
      s286Nsc9FilingOk := none
      s289CourtOrderFilingOk := none
      allGatesPassed := allOk
      effectiveUpon := if isCapRed then "nsc19_registration" else "capital_payment_and_nsc2_return"
      staleWeightWarning := if warns.isEmpty then none else some (String.intercalate " | " warns)
    }
  | .faS283 =>
    let sameDayOk : Option Bool :=
      inp.boardResolutionDate?.map (fun br => br == inp.solvencyStatementDate)
    let expiryDate := addCalendarMonthsClamped inp.solvencyStatementDate faSolvencyValidityMonths
    let expiryDay := toDayNum expiryDate
    let within12m := decide (solvDay ≤ compDay ∧ compDay ≤ expiryDay)
    let aggCents := inp.newAssistanceCents + inp.priorUnrepaidS283Cents
    let capOk := s283CapCheck inp.shareholdersFundsCents inp.newAssistanceCents inp.priorUnrepaidS283Cents
    let noticeOk := inp.memberNoticeDate?.map (fun d => withinDayWindow compDay (toDayNum d) s283MemberNoticeMaxDays)
    let (winStatus, winOk) :=
      if decide (compDay < solvDay) then
        ("too_early_before_solvency_statement", false)
      else if decide (compDay > expiryDay) then
        ("too_late_past_12month_solvency_validity", false)
      else
        ("ok", true)
    let warns :=
      if !capOk && decide (0 < inp.priorUnrepaidS283Cents) &&
          decide (s283Denom * inp.newAssistanceCents ≤ inp.shareholdersFundsCents) then
        ["Split-tranche trap: new_assistance_cents alone is <= 5%, but combined with prior_unrepaid_s283_cents it exceeds 5% of shareholders' funds under s. 283."]
      else
        []
    let allOk :=
      inp.solvencyTest12mPassed && solvSigOk && sameDayOk.getD false && within12m && capOk && winOk &&
        optAllTrue [noticeOk]
    {
      txType := .faS283
      solvencyStatementDate := inp.solvencyStatementDate
      solvencyStatementForm := "board_solvency_statement"
      requiredReturnForm := "none"
      signerRule := "directors_voting_in_favour"
      totalDirectors := inp.totalDirectors
      directorsVotingInFavour := inp.directorsVotingInFavour
      signedDirectors := inp.signedDirectors
      solvencyTest12mPassed := inp.solvencyTest12mPassed
      solvencySignatureOk := solvSigOk
      sameDayBoardSolvencyOk := sameDayOk
      srDeadlineDate := none
      srWithin15Days := none
      srRegistrationDeadlineDate := none
      srRegistrationOk := none
      nsc17FilingOk := none
      creditorObjectionEndDate := none
      completionWindowEarliestDate := some inp.solvencyStatementDate
      completionWindowLatestDate := some expiryDate
      completionDaysFromResolution := none
      completionWindowStatus := winStatus
      completionWindowOk := winOk
      nsc2DeadlineDate := none
      nsc2FilingOk := none
      solvency12mExpiryDate := some expiryDate
      solvencyWithin12m := some within12m
      aggregateS283AssistanceCents := some aggCents
      s2835pctCapOk := some capOk
      s283MemberNoticeOk := noticeOk
      s284UnanimousOk := none
      s285PriorInfoNoticeOk := none
      s285Waiting28dOk := none
      s286MinorityRestraintStanding := none
      s286Nsc9FilingOk := none
      s289CourtOrderFilingOk := none
      allGatesPassed := allOk
      effectiveUpon := "board_resolution_and_solvency_statement"
      staleWeightWarning := if warns.isEmpty then none else some (String.intercalate " | " warns)
    }
  | .faS284 =>
    let sameDayOk : Option Bool :=
      inp.boardResolutionDate?.map (fun br => br == inp.solvencyStatementDate)
    let resDate := inp.resolutionDate?.getD inp.solvencyStatementDate
    let resDay := toDayNum resDate
    let expiryDate := addCalendarMonthsClamped inp.solvencyStatementDate faSolvencyValidityMonths
    let expiryDay := toDayNum expiryDate
    let within12m := decide (solvDay ≤ compDay ∧ compDay ≤ expiryDay)
    let compDaysFromRes : Int := (compDay : Int) - (resDay : Int)
    let (winStatus, winOk, warns) :=
      if decide (resDay < solvDay) then
        ("resolution_before_solvency_statement", false,
          ["Cap. 622 s. 284 requires the solvency statement to be made on or before the unanimous members' written resolution."])
      else if decide (compDay < solvDay) then
        ("too_early_before_solvency_statement", false, [])
      else if decide (compDay < resDay) then
        ("too_early_before_resolution", false, [])
      else if decide (compDay > expiryDay) then
        ("too_late_past_12month_solvency_validity", false, [])
      else
        ("ok", true, [])
    let allOk :=
      inp.solvencyTest12mPassed && solvSigOk && sameDayOk.getD false && within12m &&
        inp.unanimousWrittenApproval && winOk
    {
      txType := .faS284
      solvencyStatementDate := inp.solvencyStatementDate
      solvencyStatementForm := "board_solvency_statement"
      requiredReturnForm := "none"
      signerRule := "directors_voting_in_favour"
      totalDirectors := inp.totalDirectors
      directorsVotingInFavour := inp.directorsVotingInFavour
      signedDirectors := inp.signedDirectors
      solvencyTest12mPassed := inp.solvencyTest12mPassed
      solvencySignatureOk := solvSigOk
      sameDayBoardSolvencyOk := sameDayOk
      srDeadlineDate := none
      srWithin15Days := none
      srRegistrationDeadlineDate := none
      srRegistrationOk := none
      nsc17FilingOk := none
      creditorObjectionEndDate := none
      completionWindowEarliestDate := some resDate
      completionWindowLatestDate := some expiryDate
      completionDaysFromResolution := some compDaysFromRes
      completionWindowStatus := winStatus
      completionWindowOk := winOk
      nsc2DeadlineDate := none
      nsc2FilingOk := none
      solvency12mExpiryDate := some expiryDate
      solvencyWithin12m := some within12m
      aggregateS283AssistanceCents := none
      s2835pctCapOk := none
      s283MemberNoticeOk := none
      s284UnanimousOk := some inp.unanimousWrittenApproval
      s285PriorInfoNoticeOk := none
      s285Waiting28dOk := none
      s286MinorityRestraintStanding := none
      s286Nsc9FilingOk := none
      s289CourtOrderFilingOk := none
      allGatesPassed := allOk
      effectiveUpon := "unanimous_members_written_resolution"
      staleWeightWarning := if warns.isEmpty then none else some (String.intercalate " | " warns)
    }
  | .faS285 =>
    let sameDayOk : Option Bool :=
      inp.boardResolutionDate?.map (fun br => br == inp.solvencyStatementDate)
    let resDate := inp.resolutionDate?.getD inp.solvencyStatementDate
    let resDay := toDayNum resDate
    let expiryDate := addCalendarMonthsClamped inp.solvencyStatementDate faSolvencyValidityMonths
    let expiryDay := toDayNum expiryDate
    let within12m := decide (solvDay ≤ compDay ∧ compDay ≤ expiryDay)
    let infoOk := inp.memberNoticeDate?.map (fun d => decide (resDay ≥ toDayNum d + s285InfoNoticeMinDays))
    let compDaysFromRes : Int := (compDay : Int) - (resDay : Int)
    let waitOk := decide (compDaysFromRes ≥ (s285WaitingMinDays : Int))
    let standing :=
      s286MinorityStanding inp.limitedByShares inp.totalVotingRights inp.dissentingVotingRights inp.totalMembers inp.dissentingMembers
    let nsc9Ok :=
      match inp.courtApplicationServedDate?, inp.nsc9FilingDate? with
      | some srv, some fil => some (withinDayWindow (toDayNum srv) (toDayNum fil) s286Nsc9MaxDays)
      | _, _ => none
    let orderFileOk :=
      match inp.courtOrderDate?, inp.courtOrderFilingDate? with
      | some od, some fil => some (withinDayWindow (toDayNum od) (toDayNum fil) s289OrderMaxDays)
      | _, _ => none
    let (winStatus, winOk) := faS285WindowStatus solvDay resDay expiryDay compDay
    let resOrderWarn :=
      if decide (resDay < solvDay) then
        ["Cap. 622 s. 285 requires the solvency statement to be made on or before the members' ordinary resolution."]
      else
        []
    let standWarn :=
      if standing then
        ["Cap. 622 s. 286(1) minority court restraint standing triggered (>= 5% voting rights for companies limited by shares, or >= 5% of total members otherwise; s. 286(2) excludes members who consented to or voted in favour)."]
      else
        []
    let warns := standWarn ++ resOrderWarn
    let allOk :=
      inp.solvencyTest12mPassed && solvSigOk && sameDayOk.getD false && within12m && waitOk && winOk &&
        optAllTrue [infoOk, nsc9Ok, orderFileOk]
    {
      txType := .faS285
      solvencyStatementDate := inp.solvencyStatementDate
      solvencyStatementForm := "board_solvency_statement"
      requiredReturnForm := "none"
      signerRule := "directors_voting_in_favour"
      totalDirectors := inp.totalDirectors
      directorsVotingInFavour := inp.directorsVotingInFavour
      signedDirectors := inp.signedDirectors
      solvencyTest12mPassed := inp.solvencyTest12mPassed
      solvencySignatureOk := solvSigOk
      sameDayBoardSolvencyOk := sameDayOk
      srDeadlineDate := none
      srWithin15Days := none
      srRegistrationDeadlineDate := none
      srRegistrationOk := none
      nsc17FilingOk := none
      creditorObjectionEndDate := none
      completionWindowEarliestDate := some (addDays resDate s285WaitingMinDays)
      completionWindowLatestDate := some expiryDate
      completionDaysFromResolution := some compDaysFromRes
      completionWindowStatus := winStatus
      completionWindowOk := winOk
      nsc2DeadlineDate := none
      nsc2FilingOk := none
      solvency12mExpiryDate := some expiryDate
      solvencyWithin12m := some within12m
      aggregateS283AssistanceCents := none
      s2835pctCapOk := none
      s283MemberNoticeOk := none
      s284UnanimousOk := none
      s285PriorInfoNoticeOk := infoOk
      s285Waiting28dOk := some waitOk
      s286MinorityRestraintStanding := some standing
      s286Nsc9FilingOk := nsc9Ok
      s289CourtOrderFilingOk := orderFileOk
      allGatesPassed := allOk
      effectiveUpon := "ordinary_resolution_after_28day_window"
      staleWeightWarning := if warns.isEmpty then none else some (String.intercalate " | " warns)
    }

/-! ## General Statutory Theorems (9 `general_property` Theorems) -/

/--
  1. Cap. 622 ss. 217/260 (15-day special resolution) & ss. 224/258(5) (day 36..49 unopposed window):
  SR is timely iff `solvDay ≤ srDay ≤ solvDay + 15`, unopposed completion is valid iff
  `srDay + 36 ≤ compDay ≤ srDay + 49`, day 35 is strictly rejected as too early, and day 50 as too late.
-/
theorem cap622_part5_sr_and_5_to_7_week_window
    (solvDay srDay compDay : Nat) :
    (withinDayWindow solvDay srDay srAfterSolvencyMaxDays = true ∧
      (unopposedWindowStatus srDay compDay).2 = true ↔
        solvDay ≤ srDay ∧ srDay ≤ solvDay + 15 ∧ srDay + 36 ≤ compDay ∧ compDay ≤ srDay + 49) ∧
    (unopposedWindowStatus srDay (srDay + 35) = ("too_early_within_5_week_objection", false)) ∧
    (unopposedWindowStatus srDay (srDay + 50) = ("too_late_past_7_week_deadline", false)) := by
  refine ⟨?_, ?_, ?_⟩
  · unfold withinDayWindow unopposedWindowStatus srAfterSolvencyMaxDays unopposedMinDayExcl unopposedMaxDayIncl
    by_cases h1 : (compDay : Int) - (srDay : Int) ≤ (35 : Int)
    · rw [ite_eq_left (by simp; omega)]
      simp only [Bool.false_eq_true, and_false, false_iff]
      omega
    · rw [ite_eq_right (by simp [h1])]
      by_cases h2 : (49 : Int) < (compDay : Int) - (srDay : Int)
      · rw [ite_eq_left (by simp; omega)]
        simp only [Bool.false_eq_true, and_false, false_iff]
        omega
      · rw [ite_eq_right (by simp; omega)]
        simp only [and_true, decide_eq_true_eq]
        omega
  · unfold unopposedWindowStatus unopposedMinDayExcl unopposedMaxDayIncl
    rw [ite_eq_left (by simp; omega)]
  · unfold unopposedWindowStatus unopposedMinDayExcl unopposedMaxDayIncl
    rw [ite_eq_right (by simp; omega), ite_eq_left (by simp; omega)]

/--
  2. Cap. 622 s. 225 opposed capital-reduction 15-day Form NSC19 window after court order:
  Valid iff `orderDay ≤ compDay ≤ orderDay + 15`; day `orderDay + 16` fails.
-/
theorem cap622_part5_opposed_s225_15day_window
    (orderDay compDay : Nat) :
    ((opposedS225WindowStatus orderDay compDay).2 = true ↔
      orderDay ≤ compDay ∧ compDay ≤ orderDay + 15) ∧
    (opposedS225WindowStatus orderDay (orderDay + 16) = ("too_late_past_s225_15day_deadline", false)) := by
  constructor
  · unfold opposedS225WindowStatus s225OrderMaxDays
    by_cases h1 : compDay < orderDay
    · rw [ite_eq_left (by simp; omega)]
      simp only [Bool.false_eq_true, false_iff]
      omega
    · rw [ite_eq_right (by simp [h1])]
      by_cases h2 : orderDay + 15 < compDay
      · rw [ite_eq_left (decide_eq_true h2)]
        simp only [Bool.false_eq_true, false_iff]
        omega
      · rw [ite_eq_right (by simp [h2])]
        simp only [true_iff]
        omega
  · unfold opposedS225WindowStatus s225OrderMaxDays
    rw [ite_eq_right (by simp), ite_eq_left (by simp)]

/--
  3. Cap. 622 s. 622 (SR registration) and s. 270 (Form NSC2 after share delivery) 15-day bounds:
  Each holds iff filing lies in `[anchor, anchor + 15]`, strictly rejecting `anchor + 16`.
-/
theorem cap622_part5_sr_reg_and_nsc2_15day_bounds
    (anchor filingDay : Nat) :
    (withinDayWindow anchor filingDay srRegistrationMaxDays = true ↔
      anchor ≤ filingDay ∧ filingDay ≤ anchor + 15) ∧
    (withinDayWindow anchor filingDay nsc2MaxDaysAfterDelivery = true ↔
      anchor ≤ filingDay ∧ filingDay ≤ anchor + 15) ∧
    withinDayWindow anchor (anchor + 16) srRegistrationMaxDays = false ∧
    withinDayWindow anchor (anchor + 16) nsc2MaxDaysAfterDelivery = false := by
  unfold withinDayWindow srRegistrationMaxDays nsc2MaxDaysAfterDelivery
  refine ⟨decide_eq_true_iff, decide_eq_true_iff, ?_, ?_⟩
  · exact decide_eq_false (by omega)
  · exact decide_eq_false (by omega)

/--
  4. Cap. 622 ss. 218/261 end-to-end Form NSC17 filing check on `evalPart5`:
  For capital reductions and buy-backs out of capital, delivering Form NSC17 after the earliest
  Gazette/newspaper/creditor notice forces `nsc17FilingOk = some false` and `allGatesPassed = false`,
  while filing in `[solvencyStatementDate, earliestNoticeDate]` yields `nsc17FilingOk = some true`.
-/
theorem cap622_part5_nsc17_before_notice
    (inp : Part5Input)
    (f n : YMD)
    (hNonFA : inp.txType = .capitalReduction ∨ inp.txType = .buybackOutOfCapital)
    (hFile : inp.nsc17FilingDate? = some f)
    (hNotice : inp.earliestNoticeDate? = some n) :
    (toDayNum n < toDayNum f →
      (evalPart5 inp).nsc17FilingOk = some false ∧ (evalPart5 inp).allGatesPassed = false) ∧
    (toDayNum inp.solvencyStatementDate ≤ toDayNum f ∧ toDayNum f ≤ toDayNum n →
      (evalPart5 inp).nsc17FilingOk = some true) := by
  constructor
  · intro hLate
    have hOptFalse : ∀ (a c : Option Bool), optAllTrue [a, some false, c] = false := by
      intro a c
      cases a <;> simp [optAllTrue]
    rcases hNonFA with hTx | hTx <;>
    · unfold evalPart5
      have hFalse : decide (toDayNum inp.solvencyStatementDate ≤ toDayNum f ∧ toDayNum f ≤ toDayNum n) = false :=
        decide_eq_false (by omega)
      simp [hTx, hFile, hNotice, hFalse, hOptFalse]
  · intro hOk
    rcases hNonFA with hTx | hTx <;>
    · unfold evalPart5
      simp [hTx, hFile, hNotice, hOk]

/--
  5. Cap. 622 s. 283 aggregate 5% shareholders'-funds safe harbour:
  Exact integer inequality `20 * (new + prior) ≤ funds`, monotone against increasing prior unrepaid
  tranches, and invariant under tranche splitting (`(a + b) + prior = a + (b + prior)`).
-/
theorem cap622_s283_aggregate_5pct_safe_harbour
    (funds newA prior1 prior2 a b : Nat) :
    (s283CapCheck funds newA prior1 = true ↔ 20 * (newA + prior1) ≤ funds) ∧
    (prior1 ≤ prior2 → s283CapCheck funds newA prior2 = true → s283CapCheck funds newA prior1 = true) ∧
    (s283CapCheck funds (a + b) prior1 = s283CapCheck funds a (b + prior1)) := by
  unfold s283CapCheck s283Denom
  refine ⟨decide_eq_true_iff, ?_, ?_⟩
  · intro hLe hOk
    simp only [decide_eq_true_eq] at hOk ⊢
    omega
  · have hEq : a + b + prior1 = a + (b + prior1) := by omega
    rw [hEq]

/--
  6. Cap. 622 ss. 216/259 all-directors Form NSC17 signature rule vs ss. 283-285 voting-in-favour rule.
-/
theorem cap622_nsc17_all_directors_vs_s283_favour
    (totalDirectors votingInFavour signedDirectors : Nat) :
    (solvencySignatureCheck .capitalReduction totalDirectors votingInFavour signedDirectors = true ↔
      1 ≤ totalDirectors ∧ signedDirectors = totalDirectors) ∧
    (solvencySignatureCheck .buybackOutOfCapital totalDirectors votingInFavour signedDirectors = true ↔
      1 ≤ totalDirectors ∧ signedDirectors = totalDirectors) ∧
    (solvencySignatureCheck .faS283 totalDirectors votingInFavour signedDirectors = true ↔
      1 ≤ totalDirectors ∧ 1 ≤ votingInFavour ∧ votingInFavour ≤ totalDirectors ∧
        signedDirectors = votingInFavour) ∧
    (solvencySignatureCheck .faS284 totalDirectors votingInFavour signedDirectors = true ↔
      1 ≤ totalDirectors ∧ 1 ≤ votingInFavour ∧ votingInFavour ≤ totalDirectors ∧
        signedDirectors = votingInFavour) ∧
    (solvencySignatureCheck .faS285 totalDirectors votingInFavour signedDirectors = true ↔
      1 ≤ totalDirectors ∧ 1 ≤ votingInFavour ∧ votingInFavour ≤ totalDirectors ∧
        signedDirectors = votingInFavour) := by
  unfold solvencySignatureCheck Part5TxType.isFA
  simp

/--
  7. Cap. 622 ss. 285-286 ordinary-resolution 28-day waiting period and `s. 286(1)` minority standing:
  Day 27 strictly fails, day 28 passes whenever `solvDay ≤ resDay` and `resDay + 28 ≤ expiryDay`,
  and `s. 286(1)` triggers on `>= 5%` voting rights (companies limited by shares) or `>= 5%` total
  members (other companies).
-/
theorem cap622_s285_28day_minority_gate
    (solvDay resDay expiryDay totalVotes dissVotes totalMembers dissMembers : Nat) :
    (faS285WindowStatus solvDay resDay expiryDay (resDay + 27)).2 = false ∧
    (solvDay ≤ resDay ∧ resDay + 28 ≤ expiryDay →
      faS285WindowStatus solvDay resDay expiryDay (resDay + 28) = ("ok", true)) ∧
    (s286MinorityStanding true totalVotes dissVotes totalMembers dissMembers = true ↔
      0 < totalVotes ∧ 20 * dissVotes ≥ totalVotes) ∧
    (s286MinorityStanding false totalVotes dissVotes totalMembers dissMembers = true ↔
      0 < totalMembers ∧ 20 * dissMembers ≥ totalMembers) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · unfold faS285WindowStatus s285WaitingMinDays
    by_cases h0 : resDay < solvDay
    · simp [h0]
    · by_cases h1 : resDay + 27 < solvDay
      · simp [h0, h1]
      · by_cases h2 : resDay + 27 < resDay
        · omega
        · rw [ite_eq_right (by simp [h0]), ite_eq_right (by simp [h1]),
              ite_eq_right (by simp [h2]), ite_eq_left (by simp; omega)]
  · intro hBounds
    unfold faS285WindowStatus s285WaitingMinDays
    rw [ite_eq_right (by simp; omega), ite_eq_right (by simp; omega),
        ite_eq_right (by simp), ite_eq_right (by simp; omega),
        ite_eq_right (by simp; omega)]
  · unfold s286MinorityStanding s286VoteDenom
    simp [Bool.and_eq_true, decide_eq_true_eq]
  · unfold s286MinorityStanding s286MemberDenom
    simp [Bool.and_eq_true, decide_eq_true_eq]

/--
  8. Cap. 622 ss. 283-285 12-month financial assistance solvency validity bound (clamped calendar year):
  `addCalendarMonthsClamped d 12` advances the year by exactly 1 while preserving month and clamping
  day (e.g., 29 Feb -> 28 Feb), and completing any FA track on `expiryDay + 1` fails both
  `solvencyWithin12m` and `allGatesPassed` on `evalPart5`.
-/
theorem cap622_fa_12month_solvency_validity
    (inp : Part5Input)
    (hMonth : 1 ≤ inp.solvencyStatementDate.month ∧ inp.solvencyStatementDate.month ≤ 12)
    (hFA : inp.txType = .faS283 ∨ inp.txType = .faS284 ∨ inp.txType = .faS285)
    (hPast : toDayNum inp.completionDate =
      toDayNum (addCalendarMonthsClamped inp.solvencyStatementDate faSolvencyValidityMonths) + 1) :
    (addCalendarMonthsClamped inp.solvencyStatementDate faSolvencyValidityMonths).year =
      inp.solvencyStatementDate.year + 1 ∧
    (evalPart5 inp).solvencyWithin12m = some false ∧
    (evalPart5 inp).allGatesPassed = false := by
  have hFalse :
      decide (toDayNum inp.solvencyStatementDate ≤ toDayNum inp.completionDate ∧
        toDayNum inp.completionDate ≤
          toDayNum (addCalendarMonthsClamped inp.solvencyStatementDate faSolvencyValidityMonths)) = false :=
    decide_eq_false (by omega)
  refine ⟨?_, ?_, ?_⟩
  · unfold addCalendarMonthsClamped faSolvencyValidityMonths
    dsimp only
    omega
  · rcases hFA with hTx | hTx | hTx <;>
    · unfold evalPart5
      simp [hTx, hPast]
  · rcases hFA with hTx | hTx | hTx <;>
    · unfold evalPart5
      simp [hTx, hFalse]

/--
  9. Cap. 622 s. 283(4) 15-day member notice, s. 286(5) 7-day Form NSC9, and s. 289 15-day court order bounds.
-/
theorem cap622_s283_notice_and_s286_nsc9_and_s289_order_bounds
    (anchor filingDay : Nat) :
    (withinDayWindow anchor filingDay s283MemberNoticeMaxDays = true ↔
      anchor ≤ filingDay ∧ filingDay ≤ anchor + 15) ∧
    (withinDayWindow anchor filingDay s286Nsc9MaxDays = true ↔
      anchor ≤ filingDay ∧ filingDay ≤ anchor + 7) ∧
    (withinDayWindow anchor filingDay s289OrderMaxDays = true ↔
      anchor ≤ filingDay ∧ filingDay ≤ anchor + 15) ∧
    withinDayWindow anchor (anchor + 8) s286Nsc9MaxDays = false ∧
    withinDayWindow anchor (anchor + 16) s283MemberNoticeMaxDays = false ∧
    withinDayWindow anchor (anchor + 16) s289OrderMaxDays = false := by
  unfold withinDayWindow s283MemberNoticeMaxDays s286Nsc9MaxDays s289OrderMaxDays
  refine ⟨decide_eq_true_iff, decide_eq_true_iff, decide_eq_true_iff, ?_, ?_, ?_⟩
  · exact decide_eq_false (by omega)
  · exact decide_eq_false (by omega)
  · exact decide_eq_false (by omega)

/-! ## CLI JSON Encoding & Auto-Registered `cliCommands` -/

private def jInt (i : Int) : String :=
  toString i

private def jOptYmd : Option YMD → String
  | some d => jStr d.toISO
  | none => "null"

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def jOptInt : Option Int → String
  | some i => jInt i
  | none => "null"

private def parseBoolCli (field s : String) : Except String Bool :=
  match s.trimAscii.toString with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {s}"

private def parseNatCli (field s : String) : Except String Nat :=
  match s.trimAscii.toString.toNat? with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {field}: {s}"

private def parseIsoReq (field s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none => .error s!"Invalid ISO date for {field}: {s}"

private def parseIsoOpt (field s : String) : Except String (Option YMD) :=
  let t := s.trimAscii.toString
  if t == "-" || t == "none" then
    .ok none
  else
    match parseISO t with
    | some d => .ok (some d)
    | none => .error s!"Invalid optional ISO date for {field}: {s}"

private def renderPart5Json (r : Part5Result) : String :=
  let base : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr part5RuleId),
    ("verification_tier", jStr part5VerificationTier),
    ("transaction_type", jStr r.txType.toSlug),
    ("solvency_statement_date", jStr r.solvencyStatementDate.toISO),
    ("solvency_statement_form", jStr r.solvencyStatementForm),
    ("required_return_form", jStr r.requiredReturnForm),
    ("signer_rule", jStr r.signerRule),
    ("total_directors", jNat r.totalDirectors),
    ("directors_voting_in_favour", jNat r.directorsVotingInFavour),
    ("signed_directors", jNat r.signedDirectors),
    ("solvency_test_12m_cashflow_passed", jBool r.solvencyTest12mPassed),
    ("solvency_signature_ok", jBool r.solvencySignatureOk),
    ("same_day_board_solvency_ok", jOptBool r.sameDayBoardSolvencyOk),
    ("sr_deadline_date", jOptYmd r.srDeadlineDate),
    ("sr_within_15_days", jOptBool r.srWithin15Days),
    ("sr_registration_deadline_date", jOptYmd r.srRegistrationDeadlineDate),
    ("sr_registration_ok", jOptBool r.srRegistrationOk),
    ("nsc17_filing_ok", jOptBool r.nsc17FilingOk),
    ("creditor_objection_end_date", jOptYmd r.creditorObjectionEndDate),
    ("completion_window_earliest_date", jOptYmd r.completionWindowEarliestDate),
    ("completion_window_latest_date", jOptYmd r.completionWindowLatestDate),
    ("completion_days_from_resolution", jOptInt r.completionDaysFromResolution),
    ("completion_window_status", jStr r.completionWindowStatus),
    ("completion_window_ok", jBool r.completionWindowOk),
    ("nsc2_deadline_date", jOptYmd r.nsc2DeadlineDate),
    ("nsc2_filing_ok", jOptBool r.nsc2FilingOk),
    ("solvency_12m_expiry_date", jOptYmd r.solvency12mExpiryDate),
    ("solvency_within_12m", jOptBool r.solvencyWithin12m),
    ("aggregate_s283_assistance_cents", jOptNat r.aggregateS283AssistanceCents),
    ("s283_5pct_cap_ok", jOptBool r.s2835pctCapOk),
    ("s283_member_notice_ok", jOptBool r.s283MemberNoticeOk),
    ("s284_unanimous_ok", jOptBool r.s284UnanimousOk),
    ("s285_prior_info_notice_ok", jOptBool r.s285PriorInfoNoticeOk),
    ("s285_waiting_28d_ok", jOptBool r.s285Waiting28dOk),
    ("s286_minority_restraint_standing", jOptBool r.s286MinorityRestraintStanding),
    ("s286_nsc9_filing_ok", jOptBool r.s286Nsc9FilingOk),
    ("s289_court_order_filing_ok", jOptBool r.s289CourtOrderFilingOk),
    ("all_gates_passed", jBool r.allGatesPassed),
    ("effective_upon", jStr r.effectiveUpon),
    ("lean_theorems", jArr (part5LeanTheorems.map jStr))
  ]
  match r.staleWeightWarning with
  | some w => jObj (base ++ [("stale_weight_warning", jStr w)])
  | none => jObj base

private def runPart5Cli (args : List String) : IO UInt32 := do
  match args with
  | [txStr, solvStr, totDirStr, sigDirStr, favDirStr, cfStr, boardStr, resStr,
     srRegStr, noticeStr, nsc17Str, compStr, objStr, orderStr, delStr, nsc2Str,
     fundsStr, newAsstStr, priorAsstStr, memNoticeStr, unanStr, limSharesStr,
     totVStr, dissVStr, totMStr, dissMStr, srvStr, nsc9Str, ordFileStr] =>
    let res : Except String String := do
      let tx ← match parseTxType txStr with
        | some t => .ok t
        | none => .error s!"Invalid transaction_type: {txStr}"
      let solvDt ← parseIsoReq "solvency_statement_date" solvStr
      if solvDt.toKey < cap622Part5Commencement.toKey then
        .error s!"solvency_statement_date precedes {cap622Part5Commencement.toISO}"
      let totDir ← parseNatCli "total_directors" totDirStr
      let sigDir ← parseNatCli "signed_directors" sigDirStr
      let favDir ← parseNatCli "directors_voting_in_favour" favDirStr
      if totDir < 1 || totDir > maxDirectorsBound then
        .error "total_directors out of range"
      if sigDir > totDir || favDir > totDir then
        .error "signed_directors/directors_voting_in_favour exceed total_directors"
      let cf ← parseBoolCli "solvency_test_12m_cashflow_passed" cfStr
      let boardDt ← parseIsoOpt "board_resolution_date" boardStr
      let resDt ← parseIsoOpt "resolution_date" resStr
      let srRegDt ← parseIsoOpt "sr_registration_date" srRegStr
      let earliestNoticeDt ← parseIsoOpt "earliest_notice_date" noticeStr
      let nsc17Dt ← parseIsoOpt "nsc17_filing_date" nsc17Str
      let compDt ← parseIsoReq "completion_date" compStr
      let objFiled ← parseBoolCli "court_objection_filed" objStr
      let orderDt ← parseIsoOpt "court_order_date" orderStr
      let delDt ← parseIsoOpt "share_delivery_date" delStr
      let nsc2Dt ← parseIsoOpt "nsc2_filing_date" nsc2Str
      let funds ← parseNatCli "shareholders_funds_cents" fundsStr
      let newAsst ← parseNatCli "new_assistance_cents" newAsstStr
      let priorAsst ← parseNatCli "prior_unrepaid_s283_cents" priorAsstStr
      if funds > maxAmountCentsBound || newAsst > maxAmountCentsBound || priorAsst > maxAmountCentsBound then
        .error "amount cents out of range"
      let memNoticeDt ← parseIsoOpt "member_notice_date" memNoticeStr
      let unan ← parseBoolCli "unanimous_written_approval" unanStr
      let limShares ← parseBoolCli "limited_by_shares" limSharesStr
      let totV ← parseNatCli "total_voting_rights" totVStr
      let dissV ← parseNatCli "dissenting_voting_rights" dissVStr
      let totM ← parseNatCli "total_members" totMStr
      let dissM ← parseNatCli "dissenting_members" dissMStr
      if totV > maxVotesBound || dissV > totV then
        .error "voting rights out of range"
      if totM > maxMembersBound || dissM > totM then
        .error "members out of range"
      let srvDt ← parseIsoOpt "court_application_served_date" srvStr
      let nsc9Dt ← parseIsoOpt "nsc9_filing_date" nsc9Str
      let ordFileDt ← parseIsoOpt "court_order_filing_date" ordFileStr
      if tx.isFA && boardDt.isNone then
        .error "board_resolution_date is required for financial assistance tracks"
      if (!tx.isFA || tx == .faS284 || tx == .faS285) && resDt.isNone then
        .error "resolution_date is required for this transaction_type"
      let inp : Part5Input := {
        txType := tx
        solvencyStatementDate := solvDt
        totalDirectors := totDir
        signedDirectors := sigDir
        directorsVotingInFavour := favDir
        solvencyTest12mPassed := cf
        boardResolutionDate? := boardDt
        resolutionDate? := resDt
        srRegistrationDate? := srRegDt
        earliestNoticeDate? := earliestNoticeDt
        nsc17FilingDate? := nsc17Dt
        completionDate := compDt
        courtObjectionFiled := objFiled
        courtOrderDate? := orderDt
        shareDeliveryDate? := delDt
        nsc2FilingDate? := nsc2Dt
        shareholdersFundsCents := funds
        newAssistanceCents := newAsst
        priorUnrepaidS283Cents := priorAsst
        memberNoticeDate? := memNoticeDt
        unanimousWrittenApproval := unan
        limitedByShares := limShares
        totalVotingRights := totV
        dissentingVotingRights := dissV
        totalMembers := totM
        dissentingMembers := dissM
        courtApplicationServedDate? := srvDt
        nsc9FilingDate? := nsc9Dt
        courtOrderFilingDate? := ordFileDt
      }
      .ok (renderPart5Json (evalPart5 inp))
    match res with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules cap622-part5-share-capital <29 positional args>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap622-part5-share-capital", runPart5Cli)
]

end HKRules.Rules.Cap622.Part5ShareCapital
