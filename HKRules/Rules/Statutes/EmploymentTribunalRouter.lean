/-
  HKRules.Rules.Statutes.EmploymentTribunalRouter
  Clean-room formalization of Hong Kong employment claim forum routing & statutory time limits:
  - Cap. 453 MECAB (<=10 claimants, <=HK$15,000/claimant from 2021-09-17, historical bands
    1997-06-25 / 2021-09-17, 12-month bar unless memorandum filed, s. 10 abandon excess)
  - Cap. 25 Labour Tribunal (>HK$15,000 / >10 claimants / late, no lawyers, s. 23(2))
  - Cap. 347 s. 4(1) 6-year limitation, Cap. 453A & Cap. 25B filing fee schedules
  - Cap. 57 ss. 31N / 32I / 32J 3-month written notice (and Commissioner extension) & 9-month filing bars
  - Cap. 282 s. 18A employees' compensation, Cap. 338/336/CFI tort exclusions, insolvency proof override
  - Cap. 1 s. 71(1A) / CACV 220/2000 <=7-day near-miss and ambiguity scope-note Tier 1 step-downs
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Statutes.EmploymentTribunalRouter

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover

/-! ## Statutory Constants & Bands -/

def verifiedFromDate : YMD := { year := 2021, month := 9, day := 17 }
def maxCents : Cents := 1000000000000
def maxClaimants : Nat := 200
def maxClosedDays : Nat := 7

def mecabTimeLimitMonths : Nat := 12
def limitationMonths : Nat := 72
def writtenNoticeMonths : Nat := 3
def partViaNoticeExtensionMaxMonths : Nat := 6
def partViaFilingMonths : Nat := 9

def reviewFeeCents : Cents := 4500
def leaveToAppealFeeCents : Cents := 4500
def smallClaimsMaxCents : Cents := 7500000
def districtCourtMaxCents : Cents := 300000000

def ruleId : String := "employment.claim_forum"

structure MecabLimit where
  maxClaimants : Nat
  maxCentsPerClaimant : Cents
  deriving Repr, DecidableEq

/-- Cap. 453 Schedule paragraphs (a), (b), and (c): routed by `right_of_action_to`. -/
def mecabLimitsFor (last : YMD) : MecabLimit :=
  let k := last.toKey
  if k < 19970625 then { maxClaimants := 5, maxCentsPerClaimant := 500000 }
  else if k < 20210917 then { maxClaimants := 10, maxCentsPerClaimant := 800000 }
  else { maxClaimants := 10, maxCentsPerClaimant := 1500000 }

/-- Cap. 453A Schedule item 1 filing fee (HK$20 / HK$30 / HK$50). -/
def mecabFeeCents (total : Cents) : Cents :=
  if total ≤ 200000 then 2000
  else if total ≤ 500000 then 3000
  else 5000

/-- Cap. 25B Schedule item 1 filing fee (HK$20 / HK$30 / HK$40 / HK$50). -/
def labourTribunalFeeCents (total : Cents) : Cents :=
  if total ≤ 200000 then 2000
  else if total ≤ 500000 then 3000
  else if total ≤ 1000000 then 4000
  else 5000

def feeForForum (isMecab : Bool) (total : Cents) : Cents :=
  if isMecab then mecabFeeCents total else labourTribunalFeeCents total

/-! ## Theorem Lists by Claim Mode -/

def moneyLeanTheorems : List String := [
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_mecab_limits_monotone_claimants",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_mecab_limits_monotone_amount",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_mecab_limits_cutoffs_exact",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_total_excess_zero_iff_all_le",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_total_excess_le_total",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_money_forum_mecab_iff",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_money_abandoned_conservation",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_money_outside_empty_iff_mecab",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_mecab_fee_bands_monotone_and_bounded",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_lt_fee_bands_monotone_and_bounded",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_lt_fee_le_mecab_fee",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_representation_no_lawyers",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_insolvency_proof_overrides_and_tier3",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_tier_stepdown_honesty"
]

def severanceLeanTheorems : List String :=
  moneyLeanTheorems ++ [
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_period_beginning_with_le_add_months",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_notice_or_filing_met_iff"
  ]

def partViaLeanTheorems : List String := [
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_period_beginning_with_le_add_months",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_notice_or_filing_met_iff",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_part_via_forum_iff",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_part_via_ignores_amount",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_lt_fee_bands_monotone_and_bounded",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_representation_no_lawyers",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_insolvency_proof_overrides_and_tier3",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_tier_stepdown_honesty"
]

def courtLeanTheorems : List String := [
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_tort_forum_thresholds",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_employees_comp_always_district_court",
  "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_tier_stepdown_honesty"
]

/-! ## Calendar Helpers (Matching Python `_add_calendar_months_clamped` Exactly) -/

def addCalendarMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let month0 := (d.month - 1) + months
  let year := d.year + month0 / 12
  let month := month0 % 12 + 1
  let maxDay := daysInMonth year month
  { year := year, month := month, day := min d.day maxDay }

def prevDay (d : YMD) : YMD :=
  if d.day > 1 then
    { year := d.year, month := d.month, day := d.day - 1 }
  else if d.month > 1 then
    let pm := d.month - 1
    { year := d.year, month := pm, day := daysInMonth d.year pm }
  else
    { year := d.year - 1, month := 12, day := 31 }

def nextDay (d : YMD) : YMD :=
  if d.day < daysInMonth d.year d.month then
    { year := d.year, month := d.month, day := d.day + 1 }
  else if d.month < 12 then
    { year := d.year, month := d.month + 1, day := 1 }
  else
    { year := d.year + 1, month := 1, day := 1 }

/-- Last day of a period of months counting `start` as day 1 (Cap. 57 ss. 31N and 32I(b)). -/
def periodBeginningWith (start : YMD) (months : Nat) : YMD :=
  let endD := addCalendarMonthsClamped start months
  if endD.day == start.day then prevDay endD else endD

def justMissed (done lastDay : YMD) : Bool :=
  let dOrd := toDayNum done
  let lOrd := toDayNum lastDay
  decide (lOrd < dOrd ∧ dOrd - lOrd ≤ maxClosedDays)

/-! ## Domain Types -/

inductive ClaimType where
  | contractOrOrdinance
  | severancePayment
  | partVia
  | employeesCompensation
  | tort
  deriving Repr, DecidableEq

def ClaimType.toSlug : ClaimType → String
  | .contractOrOrdinance => "contract_or_ordinance"
  | .severancePayment => "severance_payment"
  | .partVia => "part_via"
  | .employeesCompensation => "employees_compensation"
  | .tort => "tort"

def parseClaimType (s : String) : Option ClaimType :=
  match s with
  | "contract_or_ordinance" => some .contractOrOrdinance
  | "severance_payment" => some .severancePayment
  | "part_via" => some .partVia
  | "employees_compensation" => some .employeesCompensation
  | "tort" => some .tort
  | _ => none

inductive Forum where
  | mecab
  | labourTribunal
  | none
  | smallClaimsTribunal
  | districtCourt
  | courtOfFirstInstance
  | insolvencyProof
  deriving Repr, DecidableEq

def Forum.toSlug : Forum → String
  | .mecab => "mecab"
  | .labourTribunal => "labour_tribunal"
  | .none => "none"
  | .smallClaimsTribunal => "small_claims_tribunal"
  | .districtCourt => "district_court"
  | .courtOfFirstInstance => "court_of_first_instance"
  | .insolvencyProof => "insolvency_proof"

def Forum.isBoardOrTribunal : Forum → Bool
  | .mecab => true
  | .labourTribunal => true
  | _ => false

def Forum.courtRank : Forum → Nat
  | .smallClaimsTribunal => 1
  | .districtCourt => 2
  | .courtOfFirstInstance => 3
  | _ => 0

inductive TimeStatus where
  | inTime
  | partlyInTime
  | outOfTime
  deriving Repr, DecidableEq

def TimeStatus.toSlug : TimeStatus → String
  | .inTime => "in_time"
  | .partlyInTime => "partly_in_time"
  | .outOfTime => "out_of_time"

def timeStatusOf (filing d1 d2 : YMD) : TimeStatus :=
  let ok1 := filing.toKey ≤ d1.toKey
  let ok2 := filing.toKey ≤ d2.toKey
  if ok1 && ok2 then .inTime
  else if ok1 || ok2 then .partlyInTime
  else .outOfTime

/-! ## Amount Aggregation Helpers -/

def totalAmounts : List Nat → Nat
  | [] => 0
  | x :: xs => x + totalAmounts xs

def totalExcess (limit : Nat) : List Nat → Nat
  | [] => 0
  | x :: xs => (x - limit) + totalExcess limit xs

def hasAmountAtMost (limit : Nat) : List Nat → Bool
  | [] => false
  | x :: xs => (x ≤ limit) || hasAmountAtMost limit xs

/-! ## Notice or Filing Condition (Cap. 57 ss. 31N and 32I) -/

structure NoticeOrFilingResult where
  met : Bool
  lastDayForWrittenNotice : YMD
  metByWrittenNotice : Bool
  lastDayForFiling : YMD
  metByFiling : Bool
  hasScopeNote : Bool
  deriving Repr, DecidableEq

def evalNoticeOrFilingCore
    (relevant filing : YMD)
    (writtenNotice? extended? : Option YMD)
    (filingMonths : Nat) : NoticeOrFilingResult :=
  let noticeLast0 := periodBeginningWith relevant writtenNoticeMonths
  let filingLast0 := periodBeginningWith relevant filingMonths
  let (noticeLast, filingLast) :=
    match extended? with
    | some ext =>
      if filingMonths == writtenNoticeMonths then (ext, ext)
      else (ext, filingLast0)
    | none => (noticeLast0, filingLast0)
  let byNotice :=
    match writtenNotice? with
    | some n => decide (n.toKey ≤ noticeLast.toKey)
    | none => false
  let byFiling := decide (filing.toKey ≤ filingLast.toKey)
  let earlyNote :=
    match writtenNotice? with
    | some n => !byFiling && byNotice && decide (n.toKey < relevant.toKey)
    | none => false
  let missFilingNote := !byFiling && !byNotice && justMissed filing filingLast
  let missNoticeNote :=
    match writtenNotice? with
    | some n => !byFiling && justMissed n noticeLast
    | none => false
  {
    met := byNotice || byFiling
    lastDayForWrittenNotice := noticeLast
    metByWrittenNotice := byNotice
    lastDayForFiling := filingLast
    metByFiling := byFiling
    hasScopeNote := earlyNote || missFilingNote || missNoticeNote
  }

/-! ## Core Evaluators -/

structure MoneyInput where
  filingDate : YMD
  amounts : List Nat
  rightOfActionFrom : YMD
  rightOfActionTo? : Option YMD
  abandonExcess : Bool
  memorandumFiled : Bool
  relevantDate? : Option YMD
  writtenNoticeDate? : Option YMD
  commissionerExtendedTo? : Option YMD
  submittedToProof : Bool
  deriving Repr, DecidableEq

structure MoneyResult where
  forum : Forum
  sectionStr : String
  claimants : Nat
  totalClaimedCents : Nat
  maxClaimants : Nat
  maxCentsPerClaimant : Nat
  outsideBecause : List String
  possibleWith : List String
  abandoned : Bool
  abandonedCents : Nat
  mostRecoverableCents : Nat
  boardDay1 : YMD
  boardDay2 : YMD
  boardTimeStatus : TimeStatus
  hasLateClaimNote : Bool
  hasSeveranceOfLatePart : Bool
  limitDay1 : YMD
  limitDay2 : YMD
  limitTimeStatus : TimeStatus
  severanceCondition? : Option NoticeOrFilingResult
  filingFeeCents? : Option Nat
  lawyersMayAppear? : Option Bool
  representationSection? : Option String
  hasScopeNote : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def tierForScopeNote (hasNote : Bool) : VerificationTier :=
  if hasNote then .tier1OfficialVectors else .tier3Lean4Proved

def evalMoneyCore (inp : MoneyInput) : MoneyResult :=
  let first := inp.rightOfActionFrom
  let last := inp.rightOfActionTo?.getD first
  let limits := mecabLimitsFor last
  let limit := limits.maxCentsPerClaimant
  let count := inp.amounts.length
  let total := totalAmounts inp.amounts
  let tooMany := decide (count > limits.maxClaimants)
  let excess := totalExcess limit inp.amounts
  let boardDay1 := addCalendarMonthsClamped first mecabTimeLimitMonths
  let boardDay2 := addCalendarMonthsClamped last mecabTimeLimitMonths
  let limitDay1 := addCalendarMonthsClamped first limitationMonths
  let limitDay2 := addCalendarMonthsClamped last limitationMonths
  let boardStatus := timeStatusOf inp.filingDate boardDay1 boardDay2
  let limitStatus := timeStatusOf inp.filingDate limitDay1 limitDay2
  let late := (boardStatus != .inTime) && !inp.memorandumFiled
  let abandoned := inp.abandonExcess && !tooMany && !late
  let overAmount := decide (excess > 0) && !abandoned
  let lateLabel := if boardStatus == .outOfTime then "over_12_months" else "partly_over_12_months"
  let outside :=
    (if tooMany then ["over_claimant_limit"] else []) ++
    (if overAmount then ["over_amount_limit"] else []) ++
    (if late then [lateLabel] else [])
  let possibleWith :=
    if !outside.isEmpty && !tooMany then
      (if decide (excess > 0) then ["abandon_excess"] else []) ++
      (if late then ["memorandum_filed"] else [])
    else []
  let allLate := late && (boardStatus == .outOfTime)
  let notePartlyLate := outside == ["partly_over_12_months"]
  let noteMixed := decide (excess > 0) && !abandoned && !tooMany && !allLate && hasAmountAtMost limit inp.amounts
  let noteLateBoard := outside.isEmpty && (limitStatus != .inTime)
  let noteNearBoard := !inp.memorandumFiled && (justMissed inp.filingDate boardDay1 || justMissed inp.filingDate boardDay2)
  let noteNearLimit := justMissed inp.filingDate limitDay1 || justMissed inp.filingDate limitDay2
  let sevCond? :=
    inp.relevantDate?.map fun rel =>
      evalNoticeOrFilingCore rel inp.filingDate inp.writtenNoticeDate? inp.commissionerExtendedTo? writtenNoticeMonths
  let sevNote :=
    match sevCond? with
    | some c => c.hasScopeNote
    | none => false
  let rawHasNote := notePartlyLate || noteMixed || noteLateBoard || noteNearBoard || noteNearLimit || sevNote
  let rawForum := if outside.isEmpty then Forum.mecab else Forum.labourTribunal
  let recoverable := if abandoned then total - excess else total
  if inp.submittedToProof then
    {
      forum := .insolvencyProof
      sectionStr := "Cap. 453 s. 5(3)(b) and Cap. 25 s. 8A(1)(b)"
      claimants := count
      totalClaimedCents := total
      maxClaimants := limits.maxClaimants
      maxCentsPerClaimant := limit
      outsideBecause := outside
      possibleWith := possibleWith
      abandoned := abandoned
      abandonedCents := if abandoned then excess else 0
      mostRecoverableCents := recoverable
      boardDay1 := boardDay1
      boardDay2 := boardDay2
      boardTimeStatus := boardStatus
      hasLateClaimNote := false
      hasSeveranceOfLatePart := false
      limitDay1 := limitDay1
      limitDay2 := limitDay2
      limitTimeStatus := limitStatus
      severanceCondition? := none
      filingFeeCents? := none
      lawyersMayAppear? := none
      representationSection? := none
      hasScopeNote := false
      verificationTier := .tier3Lean4Proved
    }
  else
    let isMecab := rawForum == .mecab
    {
      forum := rawForum
      sectionStr := if isMecab then "Cap. 453 s. 5 and Sch." else "Cap. 25 s. 7 and Sch."
      claimants := count
      totalClaimedCents := total
      maxClaimants := limits.maxClaimants
      maxCentsPerClaimant := limit
      outsideBecause := outside
      possibleWith := possibleWith
      abandoned := abandoned
      abandonedCents := if abandoned then excess else 0
      mostRecoverableCents := recoverable
      boardDay1 := boardDay1
      boardDay2 := boardDay2
      boardTimeStatus := boardStatus
      hasLateClaimNote := outside == ["over_12_months"]
      hasSeveranceOfLatePart := late && (boardStatus == .partlyInTime)
      limitDay1 := limitDay1
      limitDay2 := limitDay2
      limitTimeStatus := limitStatus
      severanceCondition? := sevCond?
      filingFeeCents? := some (feeForForum isMecab recoverable)
      lawyersMayAppear? := some false
      representationSection? := some (if isMecab then "Cap. 453 s. 22(2)" else "Cap. 25 s. 23(2)")
      hasScopeNote := rawHasNote
      verificationTier := tierForScopeNote rawHasNote
    }

structure PartViaInput where
  filingDate : YMD
  relevantDate : YMD
  amounts? : Option (List Nat)
  writtenNoticeDate? : Option YMD
  commissionerExtendedTo? : Option YMD
  memorandumFiled : Bool
  submittedToProof : Bool
  deriving Repr, DecidableEq

structure PartViaResult where
  forum : Forum
  sectionStr : String
  lastFilingDay : YMD
  jurisdictionInTime : Bool
  possibleWith : List String
  remediesCondition : NoticeOrFilingResult
  filingFeeCents? : Option Nat
  hasOtherFees : Bool
  lawyersMayAppear? : Option Bool
  representationSection? : Option String
  hasScopeNote : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalPartViaCore (inp : PartViaInput) : PartViaResult :=
  let lastDay := addCalendarMonthsClamped inp.relevantDate partViaFilingMonths
  let inTime := decide (inp.filingDate.toKey ≤ lastDay.toKey)
  let cond := evalNoticeOrFilingCore inp.relevantDate inp.filingDate inp.writtenNoticeDate? inp.commissionerExtendedTo? partViaFilingMonths
  let nearJur := !inp.memorandumFiled && justMissed inp.filingDate lastDay
  let rawHasNote := cond.hasScopeNote || nearJur
  let allowed := inTime || inp.memorandumFiled
  if inp.submittedToProof then
    {
      forum := .insolvencyProof
      sectionStr := "Cap. 453 s. 5(3)(b) and Cap. 25 s. 8A(1)(b)"
      lastFilingDay := lastDay
      jurisdictionInTime := inTime
      possibleWith := []
      remediesCondition := cond
      filingFeeCents? := none
      hasOtherFees := false
      lawyersMayAppear? := none
      representationSection? := none
      hasScopeNote := false
      verificationTier := .tier3Lean4Proved
    }
  else
    {
      forum := if allowed then .labourTribunal else .none
      sectionStr := "Cap. 57 s. 32J and Cap. 25 Sch. para. 7"
      lastFilingDay := lastDay
      jurisdictionInTime := inTime
      possibleWith := if allowed then [] else ["memorandum_filed"]
      remediesCondition := cond
      filingFeeCents? := if allowed then inp.amounts?.map (fun xs => labourTribunalFeeCents (totalAmounts xs)) else none
      hasOtherFees := allowed
      lawyersMayAppear? := if allowed then some false else none
      representationSection? := if allowed then some "Cap. 25 s. 23(2)" else none
      hasScopeNote := rawHasNote
      verificationTier := tierForScopeNote rawHasNote
    }

structure CourtResult where
  forum : Forum
  sectionStr : String
  hasDefamationNote : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalTortCore (amount : Cents) : CourtResult :=
  if amount ≤ smallClaimsMaxCents then
    { forum := .smallClaimsTribunal, sectionStr := "Cap. 338 s. 5 and Sch. para. 1", hasDefamationNote := true, verificationTier := .tier3Lean4Proved }
  else if amount ≤ districtCourtMaxCents then
    { forum := .districtCourt, sectionStr := "Cap. 336 s. 32", hasDefamationNote := false, verificationTier := .tier3Lean4Proved }
  else
    { forum := .courtOfFirstInstance, sectionStr := "Above the limit in Cap. 336 s. 32", hasDefamationNote := false, verificationTier := .tier3Lean4Proved }

def evalEmployeesCompCore : CourtResult :=
  { forum := .districtCourt, sectionStr := "Cap. 282 s. 18A", hasDefamationNote := false, verificationTier := .tier3Lean4Proved }

/-! ## Constructive Kernel Theorems -/

/-- MECAB maximum claimants (5 -> 10 -> 10) is monotonically non-decreasing in date order. -/
theorem employment_mecab_limits_monotone_claimants (d₁ d₂ : YMD) (h : d₁.toKey ≤ d₂.toKey) :
    (mecabLimitsFor d₁).maxClaimants ≤ (mecabLimitsFor d₂).maxClaimants := by
  unfold mecabLimitsFor
  dsimp only
  by_cases h1 : d₁.toKey < 19970625
  · simp only [h1, ↓reduceIte]
    by_cases h2 : d₂.toKey < 19970625
    · simp [h2]
    · simp only [h2, ↓reduceIte]
      by_cases h3 : d₂.toKey < 20210917 <;> simp [h3]
  · have h2 : ¬ d₂.toKey < 19970625 := by omega
    simp only [h1, h2, ↓reduceIte]
    by_cases h3 : d₁.toKey < 20210917
    · simp only [h3, ↓reduceIte]
      by_cases h4 : d₂.toKey < 20210917 <;> simp [h4]
    · have h4 : ¬ d₂.toKey < 20210917 := by omega
      simp [h3, h4]

/-- MECAB per-claimant ceiling (HK$5,000 -> HK$8,000 -> HK$15,000) is monotonically non-decreasing in date order. -/
theorem employment_mecab_limits_monotone_amount (d₁ d₂ : YMD) (h : d₁.toKey ≤ d₂.toKey) :
    (mecabLimitsFor d₁).maxCentsPerClaimant ≤ (mecabLimitsFor d₂).maxCentsPerClaimant := by
  unfold mecabLimitsFor
  dsimp only
  by_cases h1 : d₁.toKey < 19970625
  · simp only [h1, ↓reduceIte]
    by_cases h2 : d₂.toKey < 19970625
    · simp [h2]
    · simp only [h2, ↓reduceIte]
      by_cases h3 : d₂.toKey < 20210917 <;> simp [h3]
  · have h2 : ¬ d₂.toKey < 19970625 := by omega
    simp only [h1, h2, ↓reduceIte]
    by_cases h3 : d₁.toKey < 20210917
    · simp only [h3, ↓reduceIte]
      by_cases h4 : d₂.toKey < 20210917 <;> simp [h4]
    · have h4 : ¬ d₂.toKey < 20210917 := by omega
      simp [h3, h4]

/-- Exact Cap. 453 Schedule bands across the 1997-06-25 and 2021-09-17 cutoffs. -/
theorem employment_mecab_limits_cutoffs_exact (d : YMD) :
    (d.toKey < 19970625 → mecabLimitsFor d = { maxClaimants := 5, maxCentsPerClaimant := 500000 }) ∧
    (19970625 ≤ d.toKey ∧ d.toKey < 20210917 → mecabLimitsFor d = { maxClaimants := 10, maxCentsPerClaimant := 800000 }) ∧
    (20210917 ≤ d.toKey → mecabLimitsFor d = { maxClaimants := 10, maxCentsPerClaimant := 1500000 }) := by
  unfold mecabLimitsFor
  refine ⟨?_, ?_, ?_⟩
  · intro h; simp [h]
  · intro ⟨h1, h2⟩
    have hNot : ¬ d.toKey < 19970625 := by omega
    simp [hNot, h2]
  · intro h
    have hNot1 : ¬ d.toKey < 19970625 := by omega
    have hNot2 : ¬ d.toKey < 20210917 := by omega
    simp [hNot1, hNot2]

/-- Total excess above `limit` is zero iff every claimant's amount is at or below `limit`. -/
theorem employment_total_excess_zero_iff_all_le (limit : Nat) (amounts : List Nat) :
    totalExcess limit amounts = 0 ↔ ∀ a ∈ amounts, a ≤ limit := by
  induction amounts with
  | nil => simp [totalExcess]
  | cons x xs ih =>
    simp only [totalExcess, List.mem_cons, forall_eq_or_imp, Nat.add_eq_zero_iff, Nat.sub_eq_zero_iff_le]
    exact and_congr_right fun _ => ih

/-- Total excess never exceeds the total claimed amount. -/
theorem employment_total_excess_le_total (limit : Nat) (amounts : List Nat) :
    totalExcess limit amounts ≤ totalAmounts amounts := by
  induction amounts with
  | nil => simp [totalExcess, totalAmounts]
  | cons x xs ih =>
    simp only [totalExcess, totalAmounts]
    omega

private theorem total_sub_excess_le_cap (limit : Nat) (amounts : List Nat) :
    totalAmounts amounts - totalExcess limit amounts ≤ amounts.length * limit := by
  induction amounts with
  | nil => simp [totalAmounts, totalExcess]
  | cons x xs ih =>
    have hTail : totalExcess limit xs ≤ totalAmounts xs := employment_total_excess_le_total limit xs
    simp only [totalAmounts, totalExcess, List.length_cons, Nat.add_mul, Nat.one_mul]
    omega

/-- Non-insolvency money claims route to MECAB iff claimant count, excess/abandonment, and time/memorandum all pass. -/
theorem employment_money_forum_mecab_iff (inp : MoneyInput) (hNotProof : inp.submittedToProof = false) :
    let last := inp.rightOfActionTo?.getD inp.rightOfActionFrom
    let limits := mecabLimitsFor last
    let boardStatus := timeStatusOf inp.filingDate
      (addCalendarMonthsClamped inp.rightOfActionFrom mecabTimeLimitMonths)
      (addCalendarMonthsClamped last mecabTimeLimitMonths)
    (evalMoneyCore inp).forum = .mecab ↔
      inp.amounts.length ≤ limits.maxClaimants ∧
      (totalExcess limits.maxCentsPerClaimant inp.amounts = 0 ∨
        (inp.abandonExcess = true ∧ (boardStatus = .inTime ∨ inp.memorandumFiled = true))) ∧
      (boardStatus = .inTime ∨ inp.memorandumFiled = true) := by
  unfold evalMoneyCore
  rw [hNotProof]
  dsimp only
  let last := inp.rightOfActionTo?.getD inp.rightOfActionFrom
  let limits := mecabLimitsFor last
  let boardStatus := timeStatusOf inp.filingDate
    (addCalendarMonthsClamped inp.rightOfActionFrom mecabTimeLimitMonths)
    (addCalendarMonthsClamped last mecabTimeLimitMonths)
  let tooMany := decide (inp.amounts.length > limits.maxClaimants)
  let excess := totalExcess limits.maxCentsPerClaimant inp.amounts
  let late := (boardStatus != .inTime) && !inp.memorandumFiled
  let abandoned := inp.abandonExcess && !tooMany && !late
  let overAmount := decide (excess > 0) && !abandoned
  have hEmpty :
      ((if tooMany then ["over_claimant_limit"] else []) ++
        (if overAmount then ["over_amount_limit"] else []) ++
        (if late then [if boardStatus == .outOfTime then "over_12_months" else "partly_over_12_months"] else [])).isEmpty = true ↔
      (tooMany = false ∧ overAmount = false ∧ late = false) := by
    cases tooMany <;> cases overAmount <;> cases late <;> simp
  have hForum :
      (if ((if tooMany then ["over_claimant_limit"] else []) ++
            (if overAmount then ["over_amount_limit"] else []) ++
            (if late then [if boardStatus == .outOfTime then "over_12_months" else "partly_over_12_months"] else [])).isEmpty
        then Forum.mecab else Forum.labourTribunal) = Forum.mecab ↔
      (tooMany = false ∧ overAmount = false ∧ late = false) := by
    rw [← hEmpty]
    cases (((if tooMany then ["over_claimant_limit"] else []) ++
            (if overAmount then ["over_amount_limit"] else []) ++
            (if late then [if boardStatus == .outOfTime then "over_12_months" else "partly_over_12_months"] else [])).isEmpty) <;> simp
  have hTooMany : tooMany = false ↔ inp.amounts.length ≤ limits.maxClaimants := by
    simp [tooMany]
  have hLate : late = false ↔ (boardStatus = .inTime ∨ inp.memorandumFiled = true) := by
    cases hBs : boardStatus <;> cases hM : inp.memorandumFiled <;> simp [late, hBs, hM]
  constructor
  · intro hf
    have ⟨ht, ho, hl⟩ := hForum.mp hf
    have hCount := hTooMany.mp ht
    have hTime := hLate.mp hl
    refine ⟨hCount, ?_, hTime⟩
    by_cases hEx : excess = 0
    · exact Or.inl hEx
    · have hPos : decide (excess > 0) = true := decide_eq_true (Nat.pos_of_ne_zero hEx)
      simp only [overAmount, hPos, Bool.true_and, Bool.not_eq_false'] at ho
      simp only [abandoned, ht, hl, Bool.not_false, Bool.and_true] at ho
      exact Or.inr ⟨ho, hTime⟩
  · intro ⟨hCount, hAmt, hTime⟩
    apply hForum.mpr
    have ht := hTooMany.mpr hCount
    have hl := hLate.mpr hTime
    refine ⟨ht, ?_, hl⟩
    rcases hAmt with hEx | ⟨hAb, _⟩
    · simp [overAmount, excess, last, limits, hEx]
    · simp [overAmount, abandoned, hAb, ht, hl]

/-- Under Cap. 453 s. 10 abandonment, `abandoned + recoverable = total` and `recoverable ≤ claimants * limit`. -/
theorem employment_money_abandoned_conservation (inp : MoneyInput) (hAb : (evalMoneyCore inp).abandoned = true) :
    let r := evalMoneyCore inp
    r.abandonedCents + r.mostRecoverableCents = r.totalClaimedCents ∧
      r.mostRecoverableCents ≤ r.claimants * r.maxCentsPerClaimant := by
  unfold evalMoneyCore at hAb ⊢
  let last := inp.rightOfActionTo?.getD inp.rightOfActionFrom
  let limits := mecabLimitsFor last
  let excess := totalExcess limits.maxCentsPerClaimant inp.amounts
  have hExLe : excess ≤ totalAmounts inp.amounts := employment_total_excess_le_total limits.maxCentsPerClaimant inp.amounts
  have hCap := total_sub_excess_le_cap limits.maxCentsPerClaimant inp.amounts
  cases hProof : inp.submittedToProof <;> simp [hProof] at hAb ⊢ <;>
    simp only [hAb] <;>
    exact ⟨Nat.add_sub_of_le hExLe, hCap⟩

/-- For non-insolvency money claims, `outsideBecause` is empty iff the forum is MECAB,
    and exceeding `maxClaimants` leaves `possibleWith` empty. -/
theorem employment_money_outside_empty_iff_mecab (inp : MoneyInput) (hNotProof : inp.submittedToProof = false) :
    let r := evalMoneyCore inp
    (r.outsideBecause = [] ↔ r.forum = .mecab) ∧
      (r.maxClaimants < r.claimants → r.possibleWith = []) := by
  unfold evalMoneyCore
  rw [hNotProof]
  dsimp only
  constructor
  · cases hOut :
      (if decide (inp.amounts.length > (mecabLimitsFor (inp.rightOfActionTo?.getD inp.rightOfActionFrom)).maxClaimants)
        then ["over_claimant_limit"] else []) ++
      (if decide (totalExcess (mecabLimitsFor (inp.rightOfActionTo?.getD inp.rightOfActionFrom)).maxCentsPerClaimant inp.amounts > 0) &&
          !(inp.abandonExcess &&
            !decide (inp.amounts.length > (mecabLimitsFor (inp.rightOfActionTo?.getD inp.rightOfActionFrom)).maxClaimants) &&
            !((timeStatusOf inp.filingDate (addCalendarMonthsClamped inp.rightOfActionFrom mecabTimeLimitMonths)
              (addCalendarMonthsClamped (inp.rightOfActionTo?.getD inp.rightOfActionFrom) mecabTimeLimitMonths) != .inTime) && !inp.memorandumFiled))
        then ["over_amount_limit"] else []) ++
      (if (timeStatusOf inp.filingDate (addCalendarMonthsClamped inp.rightOfActionFrom mecabTimeLimitMonths)
            (addCalendarMonthsClamped (inp.rightOfActionTo?.getD inp.rightOfActionFrom) mecabTimeLimitMonths) != .inTime) && !inp.memorandumFiled
        then [if timeStatusOf inp.filingDate (addCalendarMonthsClamped inp.rightOfActionFrom mecabTimeLimitMonths)
              (addCalendarMonthsClamped (inp.rightOfActionTo?.getD inp.rightOfActionFrom) mecabTimeLimitMonths) == .outOfTime
              then "over_12_months" else "partly_over_12_months"] else []) <;> simp
  · intro hGt
    have hToo : decide (inp.amounts.length > (mecabLimitsFor (inp.rightOfActionTo?.getD inp.rightOfActionFrom)).maxClaimants) = true :=
      decide_eq_true hGt
    simp [hToo]

/-- Cap. 453A filing fees are monotone non-decreasing and bounded in [HK$20, HK$50]. -/
theorem employment_mecab_fee_bands_monotone_and_bounded (a b : Cents) (h : a ≤ b) :
    2000 ≤ mecabFeeCents a ∧ mecabFeeCents a ≤ 5000 ∧ mecabFeeCents a ≤ mecabFeeCents b := by
  have hNat : (a : Nat) ≤ (b : Nat) := h
  unfold mecabFeeCents
  by_cases h1 : a ≤ 200000
  · simp only [h1, ↓reduceIte]
    by_cases h3 : b ≤ 200000
    · simp [h3]
    · by_cases h4 : b ≤ 500000 <;> simp [h3, h4]
  · by_cases h2 : a ≤ 500000
    · have h3 : ¬ b ≤ 200000 := fun hb => h1 (Nat.le_trans hNat hb)
      simp only [h1, h2, h3, ↓reduceIte]
      by_cases h4 : b ≤ 500000 <;> simp [h4]
    · have h3 : ¬ b ≤ 200000 := fun hb => h1 (Nat.le_trans hNat hb)
      have h4 : ¬ b ≤ 500000 := fun hb => h2 (Nat.le_trans hNat hb)
      simp [h1, h2, h3, h4]

/-- Cap. 25B filing fees are monotone non-decreasing and bounded in [HK$20, HK$50]. -/
theorem employment_lt_fee_bands_monotone_and_bounded (a b : Cents) (h : a ≤ b) :
    2000 ≤ labourTribunalFeeCents a ∧ labourTribunalFeeCents a ≤ 5000 ∧
      labourTribunalFeeCents a ≤ labourTribunalFeeCents b := by
  have hNat : (a : Nat) ≤ (b : Nat) := h
  unfold labourTribunalFeeCents
  by_cases h1 : a ≤ 200000
  · simp only [h1, ↓reduceIte]
    by_cases h4 : b ≤ 200000
    · simp [h4]
    · by_cases h5 : b ≤ 500000
      · simp [h4, h5]
      · by_cases h6 : b ≤ 1000000 <;> simp [h4, h5, h6]
  · by_cases h2 : a ≤ 500000
    · have h4 : ¬ b ≤ 200000 := fun hb => h1 (Nat.le_trans hNat hb)
      simp only [h1, h2, h4, ↓reduceIte]
      by_cases h5 : b ≤ 500000
      · simp [h5]
      · by_cases h6 : b ≤ 1000000 <;> simp [h5, h6]
    · by_cases h3 : a ≤ 1000000
      · have h4 : ¬ b ≤ 200000 := fun hb => h1 (Nat.le_trans hNat hb)
        have h5 : ¬ b ≤ 500000 := fun hb => h2 (Nat.le_trans hNat hb)
        simp only [h1, h2, h3, h4, h5, ↓reduceIte]
        by_cases h6 : b ≤ 1000000 <;> simp [h6]
      · have h4 : ¬ b ≤ 200000 := fun hb => h1 (Nat.le_trans hNat hb)
        have h5 : ¬ b ≤ 500000 := fun hb => h2 (Nat.le_trans hNat hb)
        have h6 : ¬ b ≤ 1000000 := fun hb => h3 (Nat.le_trans hNat hb)
        simp [h1, h2, h3, h4, h5, h6]

/-- Cap. 25B filing fee never exceeds Cap. 453A filing fee for the same claim total (Cap. 453A skips HK$40). -/
theorem employment_lt_fee_le_mecab_fee (total : Cents) :
    labourTribunalFeeCents total ≤ mecabFeeCents total := by
  unfold labourTribunalFeeCents mecabFeeCents
  by_cases h1 : total ≤ 200000
  · simp [h1]
  · by_cases h2 : total ≤ 500000
    · simp [h1, h2]
    · by_cases h3 : total ≤ 1000000 <;> simp [h1, h2, h3]

private theorem prevDay_toKey_le (d : YMD) (hy : 1 ≤ d.year) (hm1 : 1 ≤ d.month) (hm2 : d.month ≤ 12)
    (hd1 : 1 ≤ d.day) :
    (prevDay d).toKey ≤ d.toKey := by
  unfold prevDay YMD.toKey
  by_cases hDay : d.day > 1
  · simp [hDay]
  · simp only [hDay, ↓reduceIte]
    by_cases hMon : d.month > 1
    · simp only [hMon, ↓reduceIte]
      have hDim : daysInMonth d.year (d.month - 1) ≤ 31 := by
        have hm : d.month - 1 = 1 ∨ d.month - 1 = 2 ∨ d.month - 1 = 3 ∨ d.month - 1 = 4 ∨
            d.month - 1 = 5 ∨ d.month - 1 = 6 ∨ d.month - 1 = 7 ∨ d.month - 1 = 8 ∨
            d.month - 1 = 9 ∨ d.month - 1 = 10 ∨ d.month - 1 = 11 := by omega
        rcases hm with h | h | h | h | h | h | h | h | h | h | h <;>
          simp [h, daysInMonth]
        cases isLeapYear d.year <;> decide
      omega
    · simp [hMon]; omega

/-- Counting the first day ("beginning with", Cap. 57 ss. 31N / 32I(b)) never ends later than
    counting from the day after (Cap. 57 s. 32J(2)). -/
theorem employment_period_beginning_with_le_add_months (start : YMD) (months : Nat)
    (hy : 1 ≤ start.year) (hd1 : 1 ≤ start.day) :
    (periodBeginningWith start months).toKey ≤ (addCalendarMonthsClamped start months).toKey := by
  unfold periodBeginningWith
  dsimp only
  let endD := addCalendarMonthsClamped start months
  have hEy : 1 ≤ endD.year := by
    simp only [endD, addCalendarMonthsClamped]; omega
  have hEm1 : 1 ≤ endD.month := by
    simp only [endD, addCalendarMonthsClamped]; omega
  have hEm2 : endD.month ≤ 12 := by
    simp only [endD, addCalendarMonthsClamped]; omega
  have hDimPos : 1 ≤ daysInMonth endD.year endD.month := by
    have hm : endD.month = 1 ∨ endD.month = 2 ∨ endD.month = 3 ∨ endD.month = 4 ∨
        endD.month = 5 ∨ endD.month = 6 ∨ endD.month = 7 ∨ endD.month = 8 ∨
        endD.month = 9 ∨ endD.month = 10 ∨ endD.month = 11 ∨ endD.month = 12 := by omega
    rcases hm with h | h | h | h | h | h | h | h | h | h | h | h <;>
      simp [h, daysInMonth]
    cases isLeapYear endD.year <;> decide
  have hEd1 : 1 ≤ endD.day := by
    simp only [endD, addCalendarMonthsClamped]
    exact Nat.le_min.mpr ⟨hd1, hDimPos⟩
  split
  · exact prevDay_toKey_le endD hEy hEm1 hEm2 hEd1
  · exact Nat.le_refl _

/-- Under Cap. 57 ss. 31N and 32I, the condition is met iff written notice OR filing is in time,
    and Commissioner extension moves the notice deadline (and filing deadline only for 3-month s. 31N). -/
theorem employment_notice_or_filing_met_iff
    (relevant filing : YMD) (writtenNotice? extended? : Option YMD) (filingMonths : Nat) :
    let r := evalNoticeOrFilingCore relevant filing writtenNotice? extended? filingMonths
    (r.met = true ↔ r.metByWrittenNotice = true ∨ r.metByFiling = true) ∧
      (∀ ext, extended? = some ext →
        r.lastDayForWrittenNotice = ext ∧
        (filingMonths = writtenNoticeMonths → r.lastDayForFiling = ext) ∧
        (filingMonths ≠ writtenNoticeMonths → r.lastDayForFiling = periodBeginningWith relevant filingMonths)) := by
  unfold evalNoticeOrFilingCore
  dsimp only
  refine ⟨by simp [Bool.or_eq_true], ?_⟩
  intro ext hExt
  rw [hExt]
  dsimp only
  by_cases hEq : filingMonths = writtenNoticeMonths
  · simp [hEq]
  · have hBeq : (filingMonths == writtenNoticeMonths) = false := beq_false_of_ne hEq
    simp [hBeq, hEq]

/-- Non-insolvency Part VIA claims belong to the Labour Tribunal iff within 9 months (s. 32J(2))
    or covered by a memorandum; otherwise no tribunal/court has jurisdiction and no fees apply. -/
theorem employment_part_via_forum_iff (inp : PartViaInput) (hNotProof : inp.submittedToProof = false) :
    let r := evalPartViaCore inp
    let lastDay := addCalendarMonthsClamped inp.relevantDate partViaFilingMonths
    (r.forum = .labourTribunal ↔ inp.filingDate.toKey ≤ lastDay.toKey ∨ inp.memorandumFiled = true) ∧
    (r.forum = .none → r.possibleWith = ["memorandum_filed"] ∧ r.filingFeeCents? = none ∧ r.hasOtherFees = false) := by
  unfold evalPartViaCore
  rw [hNotProof]
  dsimp only
  by_cases h1 : inp.filingDate.toKey ≤ (addCalendarMonthsClamped inp.relevantDate partViaFilingMonths).toKey <;>
    cases inp.memorandumFiled <;>
    simp [h1]

/-- Part VIA jurisdiction, forum, and remedies condition are completely independent of claim amounts. -/
theorem employment_part_via_ignores_amount
    (inp : PartViaInput) (a1 a2 : Option (List Nat)) :
    let r1 := evalPartViaCore { inp with amounts? := a1 }
    let r2 := evalPartViaCore { inp with amounts? := a2 }
    r1.forum = r2.forum ∧ r1.lastFilingDay = r2.lastFilingDay ∧
      r1.jurisdictionInTime = r2.jurisdictionInTime ∧ r1.remediesCondition = r2.remediesCondition := by
  unfold evalPartViaCore
  cases inp.submittedToProof <;> simp

/-- Tort claims route strictly by Cap. 338 / Cap. 336 ceilings and are monotonically non-decreasing in court rank. -/
theorem employment_tort_forum_thresholds (a b : Cents) (h : a ≤ b) :
    (a ≤ smallClaimsMaxCents → (evalTortCore a).forum = .smallClaimsTribunal ∧ (evalTortCore a).hasDefamationNote = true) ∧
    (smallClaimsMaxCents < a ∧ a ≤ districtCourtMaxCents → (evalTortCore a).forum = .districtCourt ∧ (evalTortCore a).hasDefamationNote = false) ∧
    (districtCourtMaxCents < a → (evalTortCore a).forum = .courtOfFirstInstance ∧ (evalTortCore a).hasDefamationNote = false) ∧
    (evalTortCore a).forum.courtRank ≤ (evalTortCore b).forum.courtRank := by
  have hNat : (a : Nat) ≤ (b : Nat) := h
  unfold evalTortCore smallClaimsMaxCents districtCourtMaxCents
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro h1; simp [h1]
  · intro ⟨h1, h2⟩
    have hNot : ¬ a ≤ 7500000 := Nat.not_le_of_gt h1
    simp [hNot, h2]
  · intro h1
    have hNot1 : ¬ a ≤ 7500000 := Nat.not_le_of_gt (Nat.lt_trans (by decide) h1)
    have hNot2 : ¬ a ≤ 300000000 := Nat.not_le_of_gt h1
    simp [hNot1, hNot2]
  · by_cases ha1 : a ≤ 7500000
    · simp only [ha1, ↓reduceIte, Forum.courtRank]
      by_cases hb1 : b ≤ 7500000
      · simp [hb1]
      · by_cases hb2 : b ≤ 300000000 <;> simp [hb1, hb2]
    · by_cases ha2 : a ≤ 300000000
      · have hb1 : ¬ b ≤ 7500000 := fun hb => ha1 (Nat.le_trans hNat hb)
        simp only [ha1, ha2, hb1, ↓reduceIte, Forum.courtRank]
        by_cases hb2 : b ≤ 300000000 <;> simp [hb2]
      · have hb1 : ¬ b ≤ 7500000 := fun hb => ha1 (Nat.le_trans hNat hb)
        have hb2 : ¬ b ≤ 300000000 := fun hb => ha2 (Nat.le_trans hNat hb)
        simp [ha1, ha2, hb1, hb2, Forum.courtRank]

/-- Cap. 282 s. 18A employees' compensation always routes to the District Court. -/
theorem employment_employees_comp_always_district_court :
    evalEmployeesCompCore.forum = .districtCourt ∧
      evalEmployeesCompCore.sectionStr = "Cap. 282 s. 18A" ∧
      evalEmployeesCompCore.verificationTier = .tier3Lean4Proved := by
  exact ⟨rfl, rfl, rfl⟩

/-- Whenever `submittedToProof = true`, both money and Part VIA claims route to `insolvency_proof`
    with cleared notes and Tier 3 verification. -/
theorem employment_insolvency_proof_overrides_and_tier3 (m : MoneyInput) (p : PartViaInput)
    (hm : m.submittedToProof = true) (hp : p.submittedToProof = true) :
    (evalMoneyCore m).forum = .insolvencyProof ∧
      (evalMoneyCore m).hasScopeNote = false ∧
      (evalMoneyCore m).verificationTier = .tier3Lean4Proved ∧
    (evalPartViaCore p).forum = .insolvencyProof ∧
      (evalPartViaCore p).hasScopeNote = false ∧
      (evalPartViaCore p).verificationTier = .tier3Lean4Proved := by
  unfold evalMoneyCore evalPartViaCore
  simp [hm, hp]

/-- Whenever a claim is heard by MECAB or the Labour Tribunal, lawyers may not appear
    (Cap. 453 s. 22(2) / Cap. 25 s. 23(2)). -/
theorem employment_representation_no_lawyers (m : MoneyInput) (p : PartViaInput) :
    ((evalMoneyCore m).forum.isBoardOrTribunal = true → (evalMoneyCore m).lawyersMayAppear? = some false) ∧
    ((evalPartViaCore p).forum.isBoardOrTribunal = true → (evalPartViaCore p).lawyersMayAppear? = some false) := by
  constructor
  · unfold evalMoneyCore
    cases m.submittedToProof <;> simp [Forum.isBoardOrTribunal]
  · unfold evalPartViaCore
    cases p.submittedToProof
    · dsimp only
      by_cases ha : (decide (p.filingDate.toKey ≤ (addCalendarMonthsClamped p.relevantDate partViaFilingMonths).toKey) || p.memorandumFiled) = true <;>
        simp [ha, Forum.isBoardOrTribunal]
    · simp [Forum.isBoardOrTribunal]

/-- Honest tier step-down: `tierForScopeNote` yields Tier 1 iff a scope note is present, else Tier 3. -/
theorem employment_tier_stepdown_honesty (hasNote : Bool) :
    (tierForScopeNote hasNote = .tier1OfficialVectors ↔ hasNote = true) ∧
      (tierForScopeNote hasNote = .tier3Lean4Proved ↔ hasNote = false) := by
  cases hasNote <;> simp [tierForScopeNote]

/-! ## Strict CLI Input Parsers & JSON Serialization -/

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "1" | "true" => .ok true
  | "0" | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {s}"

private def parseNatBounded (field s : String) (lo hi : Nat) : Except String Nat :=
  if s.isEmpty || !s.all Char.isDigit then
    .error s!"Invalid integer for {field}: {s}"
  else
    match s.toNat? with
    | some n =>
      if n ≥ lo && n ≤ hi then .ok n
      else .error s!"{field} out of range [{lo}, {hi}]: {n}"
    | none => .error s!"Invalid integer for {field}: {s}"

private def parseIsoStrict (field s : String) : Except String YMD :=
  match parseISO s with
  | none => .error s!"Invalid ISO date for {field}: {s}"
  | some d =>
    if d.toISO != s then
      .error s!"{field} must use canonical YYYY-MM-DD: {s}"
    else
      .ok d

private def parseOptIsoStrict (field s : String) : Except String (Option YMD) :=
  if s == "-" then .ok none
  else do
    let d ← parseIsoStrict field s
    .ok (some d)

private def parseOptBoolStrict (field s : String) : Except String (Option Bool) :=
  if s == "-" then .ok none
  else do
    let b ← parseBoolStrict field s
    .ok (some b)

private def parseAmountsList (s : String) : Except String (List Nat) := do
  if s.isEmpty then .error "claimant_amounts_cents must list 1 to 200 amounts."
  let parts := s.splitOn ","
  if parts.length < 1 || parts.length > maxClaimants then
    .error s!"claimant_amounts_cents must list 1 to {maxClaimants} amounts."
  let mut out : List Nat := []
  for p in parts do
    let n ← parseNatBounded "claimant_amounts_cents" p 1 maxCents
    out := out ++ [n]
  return out

private def parseOptAmountsList (s : String) : Except String (Option (List Nat)) :=
  if s == "-" then .ok none
  else do
    let xs ← parseAmountsList s
    .ok (some xs)

private def checkNotAfterFiling (field : String) (d filing : YMD) : Except String Unit :=
  if d.toKey > filing.toKey then
    .error s!"{field} must not be after filing_date."
  else
    .ok ()

private def checkExtensionBounds (isPartVia : Bool) (relevant : YMD) (ext : YMD) : Except String Unit := do
  let noticeLast := periodBeginningWith relevant writtenNoticeMonths
  if ext.toKey ≤ noticeLast.toKey then
    throw s!"commissioner_extended_to must be after {noticeLast.toISO}, the end of the 3 months."
  if isPartVia then
    let latest := periodBeginningWith (nextDay noticeLast) partViaNoticeExtensionMaxMonths
    if ext.toKey > latest.toKey then
      throw s!"The Commissioner can extend the 3 months by up to 6 more (Cap. 57 s. 32I(a)), to {latest.toISO}."

private def encodeNoticeCondition (sectionStr : String) (c : NoticeOrFilingResult) : String :=
  jObj [
    ("section", jStr sectionStr),
    ("met", jBool c.met),
    ("last_day_for_written_notice", jStr c.lastDayForWrittenNotice.toISO),
    ("met_by_written_notice", jBool c.metByWrittenNotice),
    ("last_day_for_filing", jStr c.lastDayForFiling.toISO),
    ("met_by_filing", jBool c.metByFiling)
  ]

private def encodeFeeFields (filingFee? : Option Nat) : List (String × String) :=
  let first :=
    match filingFee? with
    | some f => [("filing_fee_cents", jNat f)]
    | none => []
  first ++ [
    ("review_application_fee_cents", jNat reviewFeeCents),
    ("leave_to_appeal_application_fee_cents", jNat leaveToAppealFeeCents)
  ]

private def encodeRepFields (repSection : String) : List (String × String) := [
  ("lawyers_may_appear", jBool false),
  ("representation_section", jStr repSection)
]

private def encodeHeader (claimType : ClaimType) (filing : YMD) (tier : VerificationTier)
    (theorems : List String) : List (String × String) :=
  let chosen := if tier == .tier3Lean4Proved then theorems else []
  [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("claim_type", jStr claimType.toSlug),
    ("filing_date", jStr filing.toISO),
    ("verification_tier", jStr tier.toSlug),
    ("lean_theorems", jArr (chosen.map jStr))
  ]

/--
  CLI:
  `hk-rules employment-tribunal <claim_type> <filing_date> <amounts|-> <roa_from|-> <roa_to|-> <relevant|-> <written_notice|-> <comm_ext|-> <abandon|-> <memo|-> <proof|->`
-/
def evalEmploymentTribunalCli (args : List String) : Except String String :=
  match args with
  | [ctStr, filingStr, amtsStr, roaFromStr, roaToStr, relStr, noticeStr, extStr, abandonStr, memoStr, proofStr] => do
    let ct ← match parseClaimType ctStr with
      | some v => .ok v
      | none => .error s!"Invalid claim_type: {ctStr}"
    let filing ← parseIsoStrict "filing_date" filingStr
    if filing.toKey < verifiedFromDate.toKey then
      throw s!"Claims filed before {verifiedFromDate.toISO} are not supported."
    let amts? ← parseOptAmountsList amtsStr
    let roaFrom? ← parseOptIsoStrict "right_of_action_from" roaFromStr
    let roaTo? ← parseOptIsoStrict "right_of_action_to" roaToStr
    let rel? ← parseOptIsoStrict "relevant_date" relStr
    let notice? ← parseOptIsoStrict "written_notice_date" noticeStr
    let ext? ← parseOptIsoStrict "commissioner_extended_to" extStr
    let abandon? ← parseOptBoolStrict "abandon_excess" abandonStr
    let memo? ← parseOptBoolStrict "memorandum_filed" memoStr
    let proof? ← parseOptBoolStrict "submitted_to_proof" proofStr
    -- Per-claim-type field allowlist checks
    match ct with
    | .contractOrOrdinance =>
      if amts?.isNone || roaFrom?.isNone then
        throw "contract_or_ordinance requires claimant_amounts_cents and right_of_action_from."
      if rel?.isSome || notice?.isSome || ext?.isSome then
        throw "Unknown or inapplicable fields for contract_or_ordinance."
    | .severancePayment =>
      if amts?.isNone || roaFrom?.isNone || rel?.isNone then
        throw "severance_payment requires claimant_amounts_cents, right_of_action_from, and relevant_date."
    | .partVia =>
      if rel?.isNone then
        throw "part_via requires relevant_date."
      if roaFrom?.isSome || roaTo?.isSome || abandon?.isSome then
        throw "Unknown or inapplicable fields for part_via."
    | .employeesCompensation =>
      if amts?.isSome || roaFrom?.isSome || roaTo?.isSome || rel?.isSome ||
          notice?.isSome || ext?.isSome || abandon?.isSome || memo?.isSome || proof?.isSome then
        throw "Unknown or inapplicable fields for employees_compensation."
    | .tort =>
      if amts?.isNone then
        throw "tort requires claimant_amounts_cents."
      if roaFrom?.isSome || roaTo?.isSome || rel?.isSome ||
          notice?.isSome || ext?.isSome || abandon?.isSome || memo?.isSome || proof?.isSome then
        throw "Unknown or inapplicable fields for tort."
    -- Shared date ordering invariants
    match roaFrom? with
    | some d => checkNotAfterFiling "right_of_action_from" d filing
    | none => pure ()
    match roaTo? with
    | some d => checkNotAfterFiling "right_of_action_to" d filing
    | none => pure ()
    match rel? with
    | some d => checkNotAfterFiling "relevant_date" d filing
    | none => pure ()
    match notice? with
    | some d => checkNotAfterFiling "written_notice_date" d filing
    | none => pure ()
    if (roaTo?.getD filing).toKey < (roaFrom?.getD filing).toKey then
      throw "right_of_action_to must not be before right_of_action_from."
    match rel? with
    | some rel =>
      if (roaFrom?.getD filing).toKey < rel.toKey then
        throw "A right to a severance payment cannot arise before relevant_date."
    | none => pure ()
    -- Dispatch per claim type
    match ct with
    | .employeesCompensation =>
      let r := evalEmployeesCompCore
      .ok (jObj (encodeHeader ct filing r.verificationTier courtLeanTheorems ++ [
        ("forum", jStr r.forum.toSlug),
        ("section", jStr r.sectionStr)
      ]))
    | .tort =>
      match amts? with
      | some [amt] =>
        let r := evalTortCore amt
        .ok (jObj (encodeHeader ct filing r.verificationTier courtLeanTheorems ++ [
          ("forum", jStr r.forum.toSlug),
          ("section", jStr r.sectionStr)
        ]))
      | _ => .error "For tort, check one claimant at a time."
    | .partVia =>
      match rel? with
      | some rel =>
        match ext? with
        | some ext => checkExtensionBounds true rel ext
        | none => pure ()
        let r := evalPartViaCore {
          filingDate := filing
          relevantDate := rel
          amounts? := amts?
          writtenNoticeDate? := notice?
          commissionerExtendedTo? := ext?
          memorandumFiled := memo?.getD false
          submittedToProof := proof?.getD false
        }
        let header := encodeHeader ct filing r.verificationTier partViaLeanTheorems
        if r.forum == .insolvencyProof then
          .ok (jObj (header ++ [
            ("forum", jStr r.forum.toSlug),
            ("section", jStr r.sectionStr)
          ]))
        else
          let jurPossible := if r.possibleWith.isEmpty then [] else [("possible_with", jArr (r.possibleWith.map jStr))]
          let jurObj := jObj ([
            ("section", jStr "Cap. 57 s. 32J(2)"),
            ("last_filing_day", jStr r.lastFilingDay.toISO),
            ("in_time", jBool r.jurisdictionInTime)
          ] ++ jurPossible)
          let feeFields := if r.hasOtherFees then encodeFeeFields r.filingFeeCents? else []
          let repFields :=
            match r.representationSection? with
            | some rs => encodeRepFields rs
            | none => []
          .ok (jObj (header ++ [
            ("forum", jStr r.forum.toSlug),
            ("section", jStr r.sectionStr),
            ("jurisdiction", jurObj),
            ("remedies_condition", encodeNoticeCondition "Cap. 57 s. 32I" r.remediesCondition)
          ] ++ feeFields ++ repFields))
      | none => .error "part_via requires relevant_date."
    | .contractOrOrdinance | .severancePayment =>
      match amts?, roaFrom? with
      | some amounts, some first =>
        let last := roaTo?.getD first
        let limits := mecabLimitsFor last
        let excess := totalExcess limits.maxCentsPerClaimant amounts
        let abandon := abandon?.getD false
        if abandon && excess == 0 then
          throw s!"abandon_excess: no claimant is above the Board's limit of {limits.maxCentsPerClaimant} cents."
        match rel?, ext? with
        | some rel, some ext => checkExtensionBounds false rel ext
        | _, _ => pure ()
        let r := evalMoneyCore {
          filingDate := filing
          amounts := amounts
          rightOfActionFrom := first
          rightOfActionTo? := roaTo?
          abandonExcess := abandon
          memorandumFiled := memo?.getD false
          relevantDate? := rel?
          writtenNoticeDate? := notice?
          commissionerExtendedTo? := ext?
          submittedToProof := proof?.getD false
        }
        let theorems := if ct == .severancePayment then severanceLeanTheorems else moneyLeanTheorems
        let header := encodeHeader ct filing r.verificationTier theorems
        if r.forum == .insolvencyProof then
          .ok (jObj (header ++ [
            ("forum", jStr r.forum.toSlug),
            ("section", jStr r.sectionStr)
          ]))
        else
          let possibleField := if r.possibleWith.isEmpty then [] else [("possible_with", jArr (r.possibleWith.map jStr))]
          let abandonFields :=
            if r.abandoned then [
              ("abandoned_cents", jNat r.abandonedCents),
              ("most_recoverable_cents", jNat r.mostRecoverableCents)
            ] else []
          let mecabObj := jObj ([
            ("max_claimants", jNat r.maxClaimants),
            ("max_cents_per_claimant", jNat r.maxCentsPerClaimant),
            ("outside_because", jArr (r.outsideBecause.map jStr))
          ] ++ possibleField ++ abandonFields ++ [
            ("last_filing_day_for_earliest_part", jStr r.boardDay1.toISO),
            ("last_filing_day_for_latest_part", jStr r.boardDay2.toISO),
            ("time_status", jStr r.boardTimeStatus.toSlug)
          ])
          let limObj := jObj [
            ("section", jStr "Cap. 347 s. 4(1)"),
            ("last_filing_day_for_earliest_part", jStr r.limitDay1.toISO),
            ("last_filing_day_for_latest_part", jStr r.limitDay2.toISO),
            ("time_status", jStr r.limitTimeStatus.toSlug)
          ]
          let sevField :=
            match r.severanceCondition? with
            | some sc => [("severance_payment_condition", encodeNoticeCondition "Cap. 57 s. 31N" sc)]
            | none => []
          let repFields :=
            match r.representationSection? with
            | some rs => encodeRepFields rs
            | none => []
          .ok (jObj (header ++ [
            ("forum", jStr r.forum.toSlug),
            ("section", jStr r.sectionStr),
            ("claimants", jNat r.claimants),
            ("total_claimed_cents", jNat r.totalClaimedCents),
            ("mecab", mecabObj),
            ("limitation", limObj)
          ] ++ sevField ++ encodeFeeFields r.filingFeeCents? ++ repFields))
      | _, _ => .error "contract_or_ordinance and severance_payment require claimant_amounts_cents and right_of_action_from."
  | _ => .error "Usage: hk-rules employment-tribunal <claim_type> <filing_date> <amounts|-> <roa_from|-> <roa_to|-> <relevant|-> <written_notice|-> <comm_ext|-> <abandon|-> <memo|-> <proof|->"

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runEmploymentTribunalCli (args : List String) : IO UInt32 :=
  runCli (evalEmploymentTribunalCli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("employment-tribunal", runEmploymentTribunalCli)
]

end HKRules.Rules.Statutes.EmploymentTribunalRouter
