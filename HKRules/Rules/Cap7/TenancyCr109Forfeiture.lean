/-
  HKRules.Rules.Cap7.TenancyCr109Forfeiture
  Clean-room formalization of `hk_tenancy_cr109_eval` in
  `hk_rules_mcp/rules/cap7_tenancy_cr109_forfeiture.py` (issue #176):

  - Landlord and Tenant (Consolidation) Ordinance (Cap. 7):
    - Part IV domestic tenancies (s. 119L): Form CR109 1-calendar-month free window
      from `agreement_date` vs HK$310 (`31000` cents) late fee; unendorsed CR109 never
      voids the lease and bars maintaining an action to recover rent until endorsed.
    - Part IVA regulated SDU tenancies (ss. 120AAZT-120AAZU, eff. 2022-01-22): Form AR2
      60-day window from `term_commencement_date`; zero filing fee; criminal offence
      exposure (Level 3 HK$10,000 fine plus HK$200/day) if overdue without reasonable excuse.
    - s. 117(3) (eff. 2002-12-27): implied 15-day rent-default forfeiture covenant for
      post-reform domestic agreements and minimum relief period routing (7 days
      post-2002-12-27 vs 28 days pre-2002-12-27 under Cap. 4 s. 21F(3) / Cap. 336 s. 69(3)).
  - Disjoint forum router:
    - Possession / forfeiture -> Lands Tribunal (Cap. 17 s. 8).
    - Monetary-only claim <= HK$75,000 -> Small Claims Tribunal (Cap. 338 Sch.).
    - Monetary-only claim HK$75,000..HK$3,000,000 -> District Court (Cap. 336 s. 32).
    - Monetary-only claim > HK$3,000,000 -> Court of First Instance (Cap. 4).

  Pure Lean 4.36.0 using exact integer arithmetic only.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap7.TenancyCr109Forfeiture

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum addDays)

/-! ## Statutory Constants (matching `facts/cap7_tenancy_cr109_forfeiture.json`) -/

def ruleId : String := "cap7.tenancy_cr109_forfeiture"
def partIvaEffectiveDate : YMD := { year := 2022, month := 1, day := 22 }
def s117_3EffectiveDate : YMD := { year := 2002, month := 12, day := 27 }

def cr109LateFeeCents : Nat := 31000
def ar2DeadlineDays : Nat := 60
def ar2Level3MaxFineCents : Nat := 1000000
def ar2ContinuingDailyFineCents : Nat := 20000

def impliedForfeitureDays : Nat := 15
def reliefDaysPost2002 : Nat := 7
def reliefDaysPre2002 : Nat := 28

def sctMaxClaimCents : Nat := 7500000
def dcMaxClaimCents : Nat := 300000000

def maxClaimCents : Nat := 1000000000000
def maxOverdueDays : Nat := 36500

/-! ## Exported Theorem List -/

def leanTheorems : List String := [
  "HKRules.Rules.Cap7.TenancyCr109Forfeiture.addOneCalendarMonth_valid",
  "HKRules.Rules.Cap7.TenancyCr109Forfeiture.addOneCalendarMonth_strictly_later",
  "HKRules.Rules.Cap7.TenancyCr109Forfeiture.form_routing_part_iv_vs_part_iva",
  "HKRules.Rules.Cap7.TenancyCr109Forfeiture.cr109_binary_fee_gating",
  "HKRules.Rules.Cap7.TenancyCr109Forfeiture.unendorsed_notice_bars_rent_action_never_voids_lease",
  "HKRules.Rules.Cap7.TenancyCr109Forfeiture.part_iva_ar2_criminal_offence_gating",
  "HKRules.Rules.Cap7.TenancyCr109Forfeiture.s117_3_implied_forfeiture_and_15day_threshold",
  "HKRules.Rules.Cap7.TenancyCr109Forfeiture.forfeiture_relief_period_cutoff_7_vs_28",
  "HKRules.Rules.Cap7.TenancyCr109Forfeiture.forfeiture_triggered_monotone_in_overdue_days",
  "HKRules.Rules.Cap7.TenancyCr109Forfeiture.forum_routing_exhaustive_and_disjoint",
  "HKRules.Rules.Cap7.TenancyCr109Forfeiture.possession_always_routes_to_lands_tribunal",
  "HKRules.Rules.Cap7.TenancyCr109Forfeiture.monetary_only_forum_monotone_in_claim",
  "HKRules.Rules.Cap7.TenancyCr109Forfeiture.notice_overdue_days_zero_iff_not_overdue"
]

/-! ## Types -/

inductive TenancyRegime where
  | partIvDomestic
  | partIvaSdu
  deriving Repr, DecidableEq

def TenancyRegime.toSlug : TenancyRegime → String
  | .partIvDomestic => "part_iv_domestic"
  | .partIvaSdu => "part_iva_sdu"

inductive Forum where
  | landsTribunal
  | smallClaimsTribunal
  | districtCourt
  | courtOfFirstInstance
  deriving Repr, DecidableEq

def Forum.toSlug : Forum → String
  | .landsTribunal => "lands_tribunal"
  | .smallClaimsTribunal => "small_claims_tribunal"
  | .districtCourt => "district_court"
  | .courtOfFirstInstance => "court_of_first_instance"

def Forum.statutoryBasis : Forum → String
  | .landsTribunal => "Cap. 17 s. 8"
  | .smallClaimsTribunal => "Cap. 338 Schedule (eff. 2018-12-03)"
  | .districtCourt => "Cap. 336 s. 32 (eff. 2018-12-03)"
  | .courtOfFirstInstance => "Cap. 4"

def Forum.monetaryRank : Forum → Nat
  | .smallClaimsTribunal => 0
  | .districtCourt => 1
  | .courtOfFirstInstance => 2
  | .landsTribunal => 3

structure Cr109Input where
  regime : TenancyRegime
  agreementDate : YMD
  termCommencementDate : YMD
  claimAmountCents : Nat
  noticeLodgementDate : Option YMD := none
  evaluationDate : Option YMD := none
  noticeEndorsed : Bool := false
  rentOverdueDays : Nat := 0
  hasExpressForfeitureClause : Bool := false
  seeksPossessionOrForfeiture : Bool := false
  firstForfeitureReliefClaimed : Bool := false
  hasReasonableExcuseForLateAr2 : Bool := false
  deriving Repr, DecidableEq

structure Cr109Result where
  requiredForm : String
  noticeStatutoryBasis : String
  deadlineAnchor : String
  freeDeadlineDate : YMD
  noticeStatus : String
  noticeOverdueDays : Nat
  noticeFeeCents : Nat
  curableLateFeeCents : Nat
  criminalOffenceRisk : Bool
  maxCriminalFineCents : Nat
  continuingDailyFineCents : Nat
  noticeEndorsed : Bool
  canMaintainRentAction : Bool
  rentActionBarApplies : Bool
  leaseVoidForUnendorsedNotice : Bool
  s117_3Regime : String
  impliedForfeitureApplies : Bool
  forfeitureCovenantActive : Bool
  rentOverdueDays : Nat
  forfeitureThresholdDays : Nat
  forfeitureRightTriggered : Bool
  reliefMinPeriodDays : Nat
  reliefOnceOnlyWarning : Bool
  forum : Forum
  deriving Repr, DecidableEq

/-! ## Calendar Helper -/

def addOneCalendarMonth (d : YMD) : YMD :=
  let ny := if d.month = 12 then d.year + 1 else d.year
  let nm := if d.month = 12 then 1 else d.month + 1
  let nd := min d.day (daysInMonth ny nm)
  { year := ny, month := nm, day := nd }

def isValidCalendarDate (d : YMD) : Prop :=
  1 ≤ d.year ∧ 1 ≤ d.month ∧ d.month ≤ 12 ∧ 1 ≤ d.day ∧ d.day ≤ daysInMonth d.year d.month

private theorem daysInMonth_pos (y m : Nat) (h1 : 1 ≤ m) (h2 : m ≤ 12) :
    1 ≤ daysInMonth y m := by
  have hCases :
      m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
      m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by omega
  rcases hCases with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
  all_goals simp only [daysInMonth]
  all_goals first | omega | (cases isLeapYear y <;> simp)

theorem addOneCalendarMonth_valid (d : YMD) (hv : isValidCalendarDate d) :
    isValidCalendarDate (addOneCalendarMonth d) := by
  rcases hv with ⟨hy1, hm1, hm2, hd1, _⟩
  unfold addOneCalendarMonth isValidCalendarDate
  by_cases hDec : d.month = 12
  · simp only [hDec, ↓reduceIte]
    have hPos : 1 ≤ daysInMonth (d.year + 1) 1 := by simp [daysInMonth]
    exact ⟨by omega, by omega, by omega, by omega, Nat.min_le_right _ _⟩
  · simp only [hDec, ↓reduceIte]
    have hPos : 1 ≤ daysInMonth d.year (d.month + 1) := daysInMonth_pos d.year (d.month + 1) (by omega) (by omega)
    exact ⟨by omega, by omega, by omega, by omega, Nat.min_le_right _ _⟩

theorem addOneCalendarMonth_strictly_later (d : YMD) (hv : isValidCalendarDate d) :
    d.toKey < (addOneCalendarMonth d).toKey := by
  rcases hv with ⟨hy1, hm1, hm2, hd1, hd2⟩
  unfold addOneCalendarMonth YMD.toKey
  by_cases hDec : d.month = 12
  · simp only [hDec, ↓reduceIte] at hd2 ⊢
    have hDim : daysInMonth (d.year + 1) 1 = 31 := by simp [daysInMonth]
    have hDimOld : daysInMonth d.year 12 = 31 := by simp [daysInMonth]
    rw [hDimOld] at hd2
    have hMin : 1 ≤ min d.day (daysInMonth (d.year + 1) 1) := by omega
    omega
  · simp only [hDec, ↓reduceIte]
    have hPos : 1 ≤ daysInMonth d.year (d.month + 1) := daysInMonth_pos d.year (d.month + 1) (by omega) (by omega)
    have hOldLe : daysInMonth d.year d.month ≤ 31 := by
      have hCases :
          d.month = 1 ∨ d.month = 2 ∨ d.month = 3 ∨ d.month = 4 ∨ d.month = 5 ∨ d.month = 6 ∨
          d.month = 7 ∨ d.month = 8 ∨ d.month = 9 ∨ d.month = 10 ∨ d.month = 11 := by omega
      rcases hCases with h | h | h | h | h | h | h | h | h | h | h
      all_goals simp only [h, daysInMonth]
      all_goals first | omega | (cases isLeapYear d.year <;> simp)
    have hMinPos : 1 ≤ min d.day (daysInMonth d.year (d.month + 1)) := by omega
    omega

/-! ## Core Pure Evaluators -/

def evalFreeDeadline (regime : TenancyRegime) (agreementDate termCommencementDate : YMD) : YMD :=
  match regime with
  | .partIvDomestic => addOneCalendarMonth agreementDate
  | .partIvaSdu => addDays termCommencementDate ar2DeadlineDays

def evalNoticeStatus (deadline : YMD) (lodgement evaluation : Option YMD) : String × Nat :=
  let deadNum := toDayNum deadline
  match lodgement with
  | some d =>
    let dNum := toDayNum d
    if d.toKey ≤ deadline.toKey then
      ("on_time", 0)
    else
      ("late", dNum - deadNum)
  | none =>
    match evaluation with
    | some e =>
      let eNum := toDayNum e
      if e.toKey ≤ deadline.toKey then
        ("pending_within_window", 0)
      else
        ("overdue_unlodged", eNum - deadNum)
    | none => ("not_lodged", 0)

def isOverdueStatus (status : String) : Bool :=
  status == "late" || status == "overdue_unlodged"

def routeForum (seeksPossession : Bool) (claimAmountCents : Nat) : Forum :=
  if seeksPossession then
    .landsTribunal
  else if claimAmountCents ≤ sctMaxClaimCents then
    .smallClaimsTribunal
  else if claimAmountCents ≤ dcMaxClaimCents then
    .districtCourt
  else
    .courtOfFirstInstance

def evalCr109 (inp : Cr109Input) : Cr109Result :=
  let freeDeadline := evalFreeDeadline inp.regime inp.agreementDate inp.termCommencementDate
  let (noticeStatus, overdueDays) := evalNoticeStatus freeDeadline inp.noticeLodgementDate inp.evaluationDate
  let overdue := isOverdueStatus noticeStatus
  let (reqForm, noticeBasis, anchor, curableFee, noticeFee, crimRisk, maxFine, dailyFine) :=
    match inp.regime with
    | .partIvDomestic =>
      let fee := if overdue then cr109LateFeeCents else 0
      ("CR109", "Cap. 7 s. 119L", "agreement_date", cr109LateFeeCents, fee, false, 0, 0)
    | .partIvaSdu =>
      let risk := overdue && !inp.hasReasonableExcuseForLateAr2
      let mf := if risk then ar2Level3MaxFineCents else 0
      let df := if risk then ar2ContinuingDailyFineCents else 0
      ("AR2", "Cap. 7 s. 120AAZT", "term_commencement_date", 0, 0, risk, mf, df)
  let isPost2002 := decide (s117_3EffectiveDate.toKey ≤ inp.agreementDate.toKey)
  let s117Regime := if isPost2002 then "post_2002_12_27" else "pre_2002_12_27"
  let impliedForf := isPost2002
  let covActive := inp.hasExpressForfeitureClause || impliedForf
  let forfTriggered := covActive && decide (impliedForfeitureDays ≤ inp.rentOverdueDays)
  let reliefDays := if isPost2002 then reliefDaysPost2002 else reliefDaysPre2002
  let forum := routeForum inp.seeksPossessionOrForfeiture inp.claimAmountCents
  {
    requiredForm := reqForm
    noticeStatutoryBasis := noticeBasis
    deadlineAnchor := anchor
    freeDeadlineDate := freeDeadline
    noticeStatus := noticeStatus
    noticeOverdueDays := overdueDays
    noticeFeeCents := noticeFee
    curableLateFeeCents := curableFee
    criminalOffenceRisk := crimRisk
    maxCriminalFineCents := maxFine
    continuingDailyFineCents := dailyFine
    noticeEndorsed := inp.noticeEndorsed
    canMaintainRentAction := inp.noticeEndorsed
    rentActionBarApplies := !inp.noticeEndorsed
    leaseVoidForUnendorsedNotice := false
    s117_3Regime := s117Regime
    impliedForfeitureApplies := impliedForf
    forfeitureCovenantActive := covActive
    rentOverdueDays := inp.rentOverdueDays
    forfeitureThresholdDays := impliedForfeitureDays
    forfeitureRightTriggered := forfTriggered
    reliefMinPeriodDays := reliefDays
    reliefOnceOnlyWarning := inp.firstForfeitureReliefClaimed
    forum := forum
  }

/-! ## General-Property Theorems -/

theorem form_routing_part_iv_vs_part_iva (inp : Cr109Input) :
    (inp.regime = .partIvDomestic →
      (evalCr109 inp).requiredForm = "CR109" ∧
      (evalCr109 inp).deadlineAnchor = "agreement_date" ∧
      (evalCr109 inp).freeDeadlineDate = addOneCalendarMonth inp.agreementDate ∧
      (evalCr109 inp).criminalOffenceRisk = false ∧
      (evalCr109 inp).maxCriminalFineCents = 0) ∧
    (inp.regime = .partIvaSdu →
      (evalCr109 inp).requiredForm = "AR2" ∧
      (evalCr109 inp).deadlineAnchor = "term_commencement_date" ∧
      (evalCr109 inp).freeDeadlineDate = addDays inp.termCommencementDate ar2DeadlineDays ∧
      (evalCr109 inp).noticeFeeCents = 0 ∧
      (evalCr109 inp).curableLateFeeCents = 0) := by
  constructor
  · intro h
    cases inp
    simp_all [evalCr109, evalFreeDeadline]
  · intro h
    cases inp
    simp_all [evalCr109, evalFreeDeadline]

theorem cr109_binary_fee_gating (inp : Cr109Input) (h : inp.regime = .partIvDomestic) :
    ((evalCr109 inp).noticeFeeCents = cr109LateFeeCents ↔ isOverdueStatus (evalCr109 inp).noticeStatus = true) ∧
    ((evalCr109 inp).noticeFeeCents = 0 ↔ isOverdueStatus (evalCr109 inp).noticeStatus = false) ∧
    ((evalCr109 inp).noticeFeeCents = 0 ∨ (evalCr109 inp).noticeFeeCents = cr109LateFeeCents) := by
  cases inp
  simp only at h
  subst h
  simp only [evalCr109]
  cases hOv : isOverdueStatus (evalNoticeStatus (evalFreeDeadline .partIvDomestic _ _) _ _).1
  · simp [cr109LateFeeCents]
  · simp [cr109LateFeeCents]

theorem unendorsed_notice_bars_rent_action_never_voids_lease (inp : Cr109Input) :
    (evalCr109 inp).leaseVoidForUnendorsedNotice = false ∧
    (evalCr109 inp).canMaintainRentAction = inp.noticeEndorsed ∧
    (evalCr109 inp).rentActionBarApplies = !inp.noticeEndorsed := by
  unfold evalCr109
  cases inp.regime <;> simp

theorem part_iva_ar2_criminal_offence_gating (inp : Cr109Input) (h : inp.regime = .partIvaSdu) :
    (evalCr109 inp).noticeFeeCents = 0 ∧
    ((evalCr109 inp).criminalOffenceRisk = true ↔
      isOverdueStatus (evalCr109 inp).noticeStatus = true ∧ inp.hasReasonableExcuseForLateAr2 = false) ∧
    (evalCr109 inp).maxCriminalFineCents =
      (if (evalCr109 inp).criminalOffenceRisk then ar2Level3MaxFineCents else 0) ∧
    (evalCr109 inp).continuingDailyFineCents =
      (if (evalCr109 inp).criminalOffenceRisk then ar2ContinuingDailyFineCents else 0) := by
  cases inp
  simp only at h
  subst h
  simp only [evalCr109, Bool.and_eq_true, Bool.not_eq_true', and_self]

theorem s117_3_implied_forfeiture_and_15day_threshold (inp : Cr109Input) :
    ((evalCr109 inp).impliedForfeitureApplies = true ↔ s117_3EffectiveDate.toKey ≤ inp.agreementDate.toKey) ∧
    ((evalCr109 inp).forfeitureRightTriggered = true ↔
      (inp.hasExpressForfeitureClause = true ∨ s117_3EffectiveDate.toKey ≤ inp.agreementDate.toKey) ∧
      impliedForfeitureDays ≤ inp.rentOverdueDays) ∧
    (inp.rentOverdueDays < impliedForfeitureDays → (evalCr109 inp).forfeitureRightTriggered = false) := by
  unfold evalCr109
  cases inp.regime
  all_goals
    simp only [decide_eq_true_eq, Bool.and_eq_true, Bool.or_eq_true, true_and]
    intro hLt
    have hDec : decide (impliedForfeitureDays ≤ inp.rentOverdueDays) = false :=
      decide_eq_false (by omega)
    simp [hDec]

theorem forfeiture_relief_period_cutoff_7_vs_28 (inp : Cr109Input) :
    (s117_3EffectiveDate.toKey ≤ inp.agreementDate.toKey →
      (evalCr109 inp).reliefMinPeriodDays = reliefDaysPost2002) ∧
    (inp.agreementDate.toKey < s117_3EffectiveDate.toKey →
      (evalCr109 inp).reliefMinPeriodDays = reliefDaysPre2002) ∧
    (evalCr109 inp).reliefMinPeriodDays ≤ reliefDaysPre2002 := by
  unfold evalCr109
  cases inp.regime
  all_goals
    by_cases h : s117_3EffectiveDate.toKey ≤ inp.agreementDate.toKey
    · refine ⟨by simp [h], fun hLt => absurd h (by omega), by simp [h, reliefDaysPost2002, reliefDaysPre2002]⟩
    · refine ⟨fun hGe => absurd hGe h, by simp [h], by simp [h, reliefDaysPre2002]⟩

theorem forfeiture_triggered_monotone_in_overdue_days
    (inp : Cr109Input) (d : Nat) (hLe : inp.rentOverdueDays ≤ d)
    (hTrig : (evalCr109 inp).forfeitureRightTriggered = true) :
    (evalCr109 { inp with rentOverdueDays := d }).forfeitureRightTriggered = true := by
  have h1 := (s117_3_implied_forfeiture_and_15day_threshold inp).2.1.mp hTrig
  apply (s117_3_implied_forfeiture_and_15day_threshold { inp with rentOverdueDays := d }).2.1.mpr
  exact ⟨h1.1, Nat.le_trans h1.2 hLe⟩

theorem forum_routing_exhaustive_and_disjoint (seeksPossession : Bool) (claim : Nat) :
    (routeForum seeksPossession claim = .landsTribunal ↔ seeksPossession = true) ∧
    (routeForum seeksPossession claim = .smallClaimsTribunal ↔
      seeksPossession = false ∧ claim ≤ sctMaxClaimCents) ∧
    (routeForum seeksPossession claim = .districtCourt ↔
      seeksPossession = false ∧ sctMaxClaimCents < claim ∧ claim ≤ dcMaxClaimCents) ∧
    (routeForum seeksPossession claim = .courtOfFirstInstance ↔
      seeksPossession = false ∧ dcMaxClaimCents < claim) := by
  unfold routeForum
  cases seeksPossession
  · simp only [Bool.false_eq_true, ↓reduceIte]
    by_cases h1 : claim ≤ sctMaxClaimCents
    · simp only [h1, ↓reduceIte]
      have hNotGt1 : ¬ (sctMaxClaimCents < claim) := by omega
      have hNotGt2 : ¬ (dcMaxClaimCents < claim) := by unfold sctMaxClaimCents dcMaxClaimCents at *; omega
      simp [hNotGt1, hNotGt2]
    · simp only [h1, ↓reduceIte]
      by_cases h2 : claim ≤ dcMaxClaimCents
      · simp only [h2, ↓reduceIte]
        have hGt1 : sctMaxClaimCents < claim := by omega
        have hNotGt2 : ¬ (dcMaxClaimCents < claim) := by omega
        simp [hGt1, hNotGt2]
      · simp only [h2, ↓reduceIte]
        have hGt2 : dcMaxClaimCents < claim := by omega
        simp [hGt2]
  · simp

theorem possession_always_routes_to_lands_tribunal (inp : Cr109Input)
    (h : inp.seeksPossessionOrForfeiture = true) :
    (evalCr109 inp).forum = .landsTribunal := by
  unfold evalCr109 routeForum
  cases inp.regime <;> simp [h]

theorem monetary_only_forum_monotone_in_claim {c1 c2 : Nat} (h : c1 ≤ c2) :
    (routeForum false c1).monetaryRank ≤ (routeForum false c2).monetaryRank := by
  unfold routeForum
  simp only [Bool.false_eq_true, ↓reduceIte]
  unfold sctMaxClaimCents dcMaxClaimCents at *
  by_cases h1 : c1 ≤ 7500000
  · simp only [h1, ↓reduceIte]
    by_cases h2 : c2 ≤ 7500000
    · simp [h2, Forum.monetaryRank]
    · by_cases h3 : c2 ≤ 300000000 <;> simp [h2, h3, Forum.monetaryRank]
  · simp only [h1, ↓reduceIte]
    have h2 : ¬ (c2 ≤ 7500000) := by omega
    simp only [h2, ↓reduceIte]
    by_cases h3 : c1 ≤ 300000000
    · by_cases h4 : c2 ≤ 300000000 <;> simp [h3, h4, Forum.monetaryRank]
    · have h4 : ¬ (c2 ≤ 300000000) := by omega
      simp [h3, h4, Forum.monetaryRank]

private def yDays (y : Nat) : Nat :=
  let era := y / 400
  let yoe := y - era * 400
  era * 146097 + yoe * 365 + yoe / 4 - yoe / 100

private theorem yDays_succ (y : Nat) :
    yDays (y + 1) = yDays y + (if isLeapYear (y + 1) then 366 else 365) := by
  unfold yDays isLeapYear
  by_cases h399 : y % 400 = 399
  · have hDiv : (y + 1) / 400 = y / 400 + 1 := by omega
    have hL : (((y + 1) % 4 == 0 && (y + 1) % 100 != 0) || (y + 1) % 400 == 0) = true := by
      have : (y + 1) % 400 = 0 := by omega
      simp [this]
    simp only [hL, ↓reduceIte]
    omega
  · have hDiv : (y + 1) / 400 = y / 400 := by omega
    have hNot400 : ((y + 1) % 400 == 0) = false := by
      have : (y + 1) % 400 ≠ 0 := by omega
      exact beq_false_of_ne this
    by_cases h4 : (y + 1) % 4 = 0
    · by_cases h100 : (y + 1) % 100 = 0
      · have hL : (((y + 1) % 4 == 0 && (y + 1) % 100 != 0) || (y + 1) % 400 == 0) = false := by
          simp [h4, h100, hNot400]
        simp only [hL, Bool.false_eq_true, ↓reduceIte]
        omega
      · have hL : (((y + 1) % 4 == 0 && (y + 1) % 100 != 0) || (y + 1) % 400 == 0) = true := by
          have hB : ((y + 1) % 100 != 0) = true := bne_iff_ne.mpr h100
          simp [h4, hB]
        simp only [hL, ↓reduceIte]
        omega
    · have hL : (((y + 1) % 4 == 0 && (y + 1) % 100 != 0) || (y + 1) % 400 == 0) = false := by
        have hB : ((y + 1) % 4 == 0) = false := beq_false_of_ne h4
        simp [hB, hNot400]
      simp only [hL, Bool.false_eq_true, ↓reduceIte]
      omega

private theorem yDays_mono {a b : Nat} (h : a ≤ b) : yDays a ≤ yDays b := by
  induction h with
  | refl => exact Nat.le_refl _
  | @step m _ ih =>
    rw [yDays_succ m]
    split <;> omega

private theorem yDays_strict_mono {a b : Nat} (h : a < b) : yDays a + 365 ≤ yDays b := by
  have h1 : yDays (a + 1) = yDays a + (if isLeapYear (a + 1) then 366 else 365) := yDays_succ a
  have h2 : yDays (a + 1) ≤ yDays b := yDays_mono h
  split at h1 <;> omega

private theorem toDayNum_eq_yDays (d : YMD) :
    let sy := if d.month ≤ 2 then d.year - 1 else d.year
    let mp := if d.month > 2 then d.month - 3 else d.month + 9
    toDayNum d = yDays sy + ((153 * mp + 2) / 5 + d.day - 1) := by
  unfold toDayNum yDays
  dsimp only
  omega

private def shiftedMonth (m : Nat) : Nat :=
  if m > 2 then m - 3 else m + 9

private def shiftedMonthStart (mp : Nat) : Nat :=
  (153 * mp + 2) / 5

private def shiftedMonthLen (mp : Nat) : Nat :=
  match mp with
  | 0 | 2 | 4 | 5 | 7 | 9 | 10 => 31
  | _ => 30

private theorem shiftedMonthStart_step (mp : Nat) (h : mp < 11) :
    shiftedMonthStart mp + shiftedMonthLen mp = shiftedMonthStart (mp + 1) := by
  have hCases :
      mp = 0 ∨ mp = 1 ∨ mp = 2 ∨ mp = 3 ∨ mp = 4 ∨ mp = 5 ∨
      mp = 6 ∨ mp = 7 ∨ mp = 8 ∨ mp = 9 ∨ mp = 10 := by omega
  rcases hCases with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> decide

private theorem shiftedMonthStart_mono {a b : Nat} (hab : a ≤ b) (hb : b ≤ 11) :
    shiftedMonthStart a ≤ shiftedMonthStart b := by
  induction hab with
  | refl => exact Nat.le_refl _
  | @step k hk ih =>
    have hk11 : k < 11 := by omega
    have hst := shiftedMonthStart_step k hk11
    have : shiftedMonthStart k ≤ shiftedMonthStart (k + 1) := by omega
    exact Nat.le_trans (ih (by omega)) this

private theorem daysInMonth_le_31 (y m : Nat) (hm1 : 1 ≤ m) (hm2 : m ≤ 12) :
    daysInMonth y m ≤ 31 := by
  have hCases :
      m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
      m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by omega
  rcases hCases with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
  all_goals simp only [daysInMonth]
  all_goals first | decide | (cases isLeapYear y <;> decide)

private theorem shiftedMonth_le_11 (m : Nat) (h1 : 1 ≤ m) (h2 : m ≤ 12) :
    shiftedMonth m ≤ 11 := by
  unfold shiftedMonth
  split <;> omega

private theorem shiftedDoy_lt_next_month (y m1 d1 m2 d2 : Nat)
    (hm1_lo : 1 ≤ m1) (hm1_hi : m1 ≤ 12) (hd1_lo : 1 ≤ d1) (hd1_hi : d1 ≤ daysInMonth y m1)
    (hm2_lo : 1 ≤ m2) (hm2_hi : m2 ≤ 12) (hd2_lo : 1 ≤ d2)
    (hLt : shiftedMonth m1 < shiftedMonth m2) :
    shiftedMonthStart (shiftedMonth m1) + d1 - 1 < shiftedMonthStart (shiftedMonth m2) + d2 - 1 := by
  have hDimEq : daysInMonth y m1 ≤ shiftedMonthLen (shiftedMonth m1) := by
    have hCases :
        m1 = 1 ∨ m1 = 2 ∨ m1 = 3 ∨ m1 = 4 ∨ m1 = 5 ∨ m1 = 6 ∨
        m1 = 7 ∨ m1 = 8 ∨ m1 = 9 ∨ m1 = 10 ∨ m1 = 11 ∨ m1 = 12 := by omega
    rcases hCases with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
    all_goals simp only [daysInMonth, shiftedMonth, shiftedMonthLen]
    all_goals first | decide | (cases isLeapYear y <;> decide)
  have hMp2Le : shiftedMonth m2 ≤ 11 := shiftedMonth_le_11 m2 hm2_lo hm2_hi
  have hMp1Lt : shiftedMonth m1 < 11 := Nat.lt_of_lt_of_le hLt hMp2Le
  have hNext : shiftedMonthStart (shiftedMonth m1) + shiftedMonthLen (shiftedMonth m1) =
      shiftedMonthStart (shiftedMonth m1 + 1) :=
    shiftedMonthStart_step (shiftedMonth m1) hMp1Lt
  have hTail : shiftedMonthStart (shiftedMonth m1 + 1) ≤ shiftedMonthStart (shiftedMonth m2) :=
    shiftedMonthStart_mono (Nat.succ_le_of_lt hLt) hMp2Le
  omega

private theorem doy_bound_le (y m day : Nat) (hm1 : 1 ≤ m) (hm2 : m ≤ 12)
    (hd1 : 1 ≤ day) (hd2 : day ≤ daysInMonth y m) :
    shiftedMonthStart (shiftedMonth m) + day - 1 ≤ (if m = 2 ∧ isLeapYear y = true then 365 else 364) := by
  have hCases :
      m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
      m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by omega
  rcases hCases with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
  · simp only [daysInMonth] at hd2; have : shiftedMonthStart (shiftedMonth 1) = 306 := by decide
    simp [this]; omega
  · simp only [daysInMonth] at hd2; have : shiftedMonthStart (shiftedMonth 2) = 337 := by decide
    cases hL : isLeapYear y <;> simp [hL, this] at hd2 ⊢ <;> omega
  · simp only [daysInMonth] at hd2; have : shiftedMonthStart (shiftedMonth 3) = 0 := by decide
    simp [this]; omega
  · simp only [daysInMonth] at hd2; have : shiftedMonthStart (shiftedMonth 4) = 31 := by decide
    simp [this]; omega
  · simp only [daysInMonth] at hd2; have : shiftedMonthStart (shiftedMonth 5) = 61 := by decide
    simp [this]; omega
  · simp only [daysInMonth] at hd2; have : shiftedMonthStart (shiftedMonth 6) = 92 := by decide
    simp [this]; omega
  · simp only [daysInMonth] at hd2; have : shiftedMonthStart (shiftedMonth 7) = 122 := by decide
    simp [this]; omega
  · simp only [daysInMonth] at hd2; have : shiftedMonthStart (shiftedMonth 8) = 153 := by decide
    simp [this]; omega
  · simp only [daysInMonth] at hd2; have : shiftedMonthStart (shiftedMonth 9) = 184 := by decide
    simp [this]; omega
  · simp only [daysInMonth] at hd2; have : shiftedMonthStart (shiftedMonth 10) = 214 := by decide
    simp [this]; omega
  · simp only [daysInMonth] at hd2; have : shiftedMonthStart (shiftedMonth 11) = 245 := by decide
    simp [this]; omega
  · simp only [daysInMonth] at hd2; have : shiftedMonthStart (shiftedMonth 12) = 275 := by decide
    simp [this]; omega

private theorem toDayNum_eq_shifted (d : YMD) :
    toDayNum d = yDays (if d.month ≤ 2 then d.year - 1 else d.year) + (shiftedMonthStart (shiftedMonth d.month) + d.day - 1) := by
  simpa only [shiftedMonthStart, shiftedMonth] using toDayNum_eq_yDays d

private theorem toDayNum_lt_of_toKey_lt (a b : YMD)
    (ha : isValidCalendarDate a) (hb : isValidCalendarDate b)
    (hLt : a.toKey < b.toKey) :
    toDayNum a < toDayNum b := by
  rcases ha with ⟨hay1, ham1, ham2, had1, had2⟩
  rcases hb with ⟨hby1, hbm1, hbm2, hbd1, hbd2⟩
  rw [toDayNum_eq_shifted a, toDayNum_eq_shifted b]
  unfold YMD.toKey at hLt
  let syA := if a.month ≤ 2 then a.year - 1 else a.year
  let syB := if b.month ≤ 2 then b.year - 1 else b.year
  change yDays syA + (shiftedMonthStart (shiftedMonth a.month) + a.day - 1) <
    yDays syB + (shiftedMonthStart (shiftedMonth b.month) + b.day - 1)
  have hAD31 : a.day ≤ 31 := Nat.le_trans had2 (daysInMonth_le_31 a.year a.month ham1 ham2)
  have hBD31 : b.day ≤ 31 := Nat.le_trans hbd2 (daysInMonth_le_31 b.year b.month hbm1 hbm2)
  have hSameOrLt :
      (syA = syB ∧ (shiftedMonth a.month < shiftedMonth b.month ∨ (shiftedMonth a.month = shiftedMonth b.month ∧ a.day < b.day))) ∨
      syA < syB := by
    by_cases hA2 : a.month ≤ 2 <;> by_cases hB2 : b.month ≤ 2
    · have hSA : syA = a.year - 1 := ite_eq_left hA2
      have hSB : syB = b.year - 1 := ite_eq_left hB2
      have hShA : shiftedMonth a.month = a.month + 9 := by unfold shiftedMonth; exact ite_eq_right (by omega)
      have hShB : shiftedMonth b.month = b.month + 9 := by unfold shiftedMonth; exact ite_eq_right (by omega)
      by_cases hYr : a.year = b.year
      · left
        refine ⟨by rw [hSA, hSB, hYr], ?_⟩
        by_cases hMo : a.month = b.month
        · right; refine ⟨by rw [hMo], by rw [hYr, hMo] at hLt; omega⟩
        · left; rw [hShA, hShB]; omega
      · right; rw [hSA, hSB]; omega
    · have hSA : syA = a.year - 1 := ite_eq_left hA2
      have hSB : syB = b.year := ite_eq_right hB2
      right; rw [hSA, hSB]; omega
    · have hSA : syA = a.year := ite_eq_right hA2
      have hSB : syB = b.year - 1 := ite_eq_left hB2
      have hShA : shiftedMonth a.month = a.month - 3 := by unfold shiftedMonth; exact ite_eq_left (by omega)
      have hShB : shiftedMonth b.month = b.month + 9 := by unfold shiftedMonth; exact ite_eq_right (by omega)
      by_cases hGap : b.year = a.year + 1
      · left
        refine ⟨by rw [hSA, hSB]; omega, Or.inl (by rw [hShA, hShB]; omega)⟩
      · right; rw [hSA, hSB]; omega
    · have hSA : syA = a.year := ite_eq_right hA2
      have hSB : syB = b.year := ite_eq_right hB2
      have hShA : shiftedMonth a.month = a.month - 3 := by unfold shiftedMonth; exact ite_eq_left (by omega)
      have hShB : shiftedMonth b.month = b.month - 3 := by unfold shiftedMonth; exact ite_eq_left (by omega)
      by_cases hYr : a.year = b.year
      · left
        refine ⟨by rw [hSA, hSB, hYr], ?_⟩
        by_cases hMo : a.month = b.month
        · right; refine ⟨by rw [hMo], by rw [hYr, hMo] at hLt; omega⟩
        · left; rw [hShA, hShB]; omega
      · right; rw [hSA, hSB]; omega
  rcases hSameOrLt with ⟨hSy, hMoLt | ⟨hMoEq, hDayLt⟩⟩ | hSyLt
  · rw [hSy]
    have hD := shiftedDoy_lt_next_month a.year a.month a.day b.month b.day ham1 ham2 had1 had2 hbm1 hbm2 hbd1 hMoLt
    omega
  · rw [hSy, hMoEq]
    omega
  · have hDoy := doy_bound_le a.year a.month a.day ham1 ham2 had1 had2
    by_cases hLeapFeb : a.month = 2 ∧ isLeapYear a.year = true
    · rcases hLeapFeb with ⟨hM2, hLeap⟩
      have hSyA : syA = a.year - 1 := ite_eq_left (by omega)
      have hSucc : syA + 1 = a.year := by omega
      have hY1 : yDays (syA + 1) = yDays syA + 366 := by
        have hS := yDays_succ syA
        rw [hSucc, hLeap] at hS
        simp only [↓reduceIte] at hS
        rw [hSucc]
        exact hS
      have hY2 : yDays (syA + 1) ≤ yDays syB := yDays_mono (Nat.succ_le_of_lt hSyLt)
      have hDoy365 : shiftedMonthStart (shiftedMonth a.month) + a.day - 1 ≤ 365 := by
        rw [ite_eq_left ⟨hM2, hLeap⟩] at hDoy
        exact hDoy
      omega
    · have hYStep : yDays syA + 365 ≤ yDays syB := yDays_strict_mono hSyLt
      have hDoy364 : shiftedMonthStart (shiftedMonth a.month) + a.day - 1 ≤ 364 := by
        rw [ite_eq_right hLeapFeb] at hDoy
        exact hDoy
      omega

theorem notice_overdue_days_zero_iff_not_overdue (deadline : YMD) (lodgement evaluation : Option YMD)
    (hDead : isValidCalendarDate deadline)
    (hLodge : ∀ d, lodgement = some d → isValidCalendarDate d)
    (hEval : ∀ e, evaluation = some e → isValidCalendarDate e) :
    (evalNoticeStatus deadline lodgement evaluation).2 = 0 ↔
      isOverdueStatus (evalNoticeStatus deadline lodgement evaluation).1 = false := by
  unfold evalNoticeStatus isOverdueStatus
  cases lodgement with
  | some d =>
    dsimp only
    by_cases hLe : d.toKey ≤ deadline.toKey
    · simp [hLe]
    · have hLt : deadline.toKey < d.toKey := by omega
      have hDayLt : toDayNum deadline < toDayNum d :=
        toDayNum_lt_of_toKey_lt deadline d hDead (hLodge d rfl) hLt
      simp [hLe]
      omega
  | none =>
    cases evaluation with
    | some e =>
      dsimp only
      by_cases hLe : e.toKey ≤ deadline.toKey
      · simp [hLe]
      · have hLt : deadline.toKey < e.toKey := by omega
        have hDayLt : toDayNum deadline < toDayNum e :=
          toDayNum_lt_of_toKey_lt deadline e hDead (hEval e rfl) hLt
        simp [hLe]
        omega
    | none =>
      simp

/-! ## CLI Interface & Strict Input Validation -/

private def parseIsoStrict (field : String) (s : String) : Except String YMD :=
  match parseISO s with
  | some d =>
    if d.toISO == s then .ok d
    else .error s!"{field} must use YYYY-MM-DD."
  | none => .error s!"{field} must be a valid YYYY-MM-DD date between 1900-01-01 and 2100-12-31."

private def parseOptIso (field : String) (s : String) : Except String (Option YMD) :=
  if s == "-" || s == "none" then .ok none
  else (parseIsoStrict field s).map some

private def parseNatBounded (field : String) (s : String) (maxVal : Nat) : Except String Nat :=
  match s.toNat? with
  | some n =>
    if toString n == s && n ≤ maxVal then .ok n
    else .error s!"{field} must be an integer between 0 and {maxVal}."
  | none => .error s!"{field} must be a non-negative integer."

private def parseFlag (field : String) (s : String) : Except String Bool :=
  match s with
  | "0" | "false" => .ok false
  | "1" | "true" => .ok true
  | _ => .error s!"{field} must be 0/1 or true/false."

private def parseRegime (s : String) : Except String TenancyRegime :=
  match s with
  | "part_iv_domestic" => .ok .partIvDomestic
  | "part_iva_sdu" => .ok .partIvaSdu
  | _ => .error "tenancy_regime must be part_iv_domestic or part_iva_sdu."

/--
  `hk-rules cap7-cr109 <regime> <agreement_date> <term_commencement_date> <claim_amount_cents>
  <notice_lodgement_date|none> <evaluation_date|none> <notice_endorsed> <rent_overdue_days>
  <has_express_forfeiture> <seeks_possession> <first_relief_claimed> <reasonable_excuse_ar2>`.
-/
def evalCr109Cli (args : List String) : Except String String := do
  match args with
  | [regStr, agStr, termStr, claimStr, lodgeStr, evalStr, endStr, ovStr, exprStr, possStr, relStr, excStr] =>
    let regime ← parseRegime regStr
    let agreementDate ← parseIsoStrict "agreement_date" agStr
    let termDate ← parseIsoStrict "term_commencement_date" termStr
    let claimCents ← parseNatBounded "claim_amount_cents" claimStr maxClaimCents
    let lodgeDate ← parseOptIso "notice_lodgement_date" lodgeStr
    let evalDate ← parseOptIso "evaluation_date" evalStr
    let endorsed ← parseFlag "notice_endorsed" endStr
    let overdueDays ← parseNatBounded "rent_overdue_days" ovStr maxOverdueDays
    let hasExpr ← parseFlag "has_express_forfeiture_clause" exprStr
    let seeksPoss ← parseFlag "seeks_possession_or_forfeiture" possStr
    let firstRel ← parseFlag "first_forfeiture_relief_claimed" relStr
    let excAr2 ← parseFlag "has_reasonable_excuse_for_late_ar2" excStr

    if regime == .partIvaSdu && termDate.toKey < partIvaEffectiveDate.toKey then
      throw "Cap. 7 Part IVA regulated SDU tenancies commenced on 2022-01-22."
    if endorsed && lodgeDate.isNone then
      throw "notice_endorsed requires notice_lodgement_date."
    if let some ld := lodgeDate then
      if regime == .partIvDomestic && ld.toKey < agreementDate.toKey then
        throw "notice_lodgement_date cannot precede agreement_date for Part IV Form CR109."
      if regime == .partIvaSdu && ld.toKey < termDate.toKey then
        throw "notice_lodgement_date cannot precede term_commencement_date for Part IVA Form AR2."
    if let some ed := evalDate then
      if regime == .partIvDomestic && ed.toKey < agreementDate.toKey then
        throw "evaluation_date cannot precede agreement_date for Part IV Form CR109."
      if regime == .partIvaSdu && ed.toKey < termDate.toKey then
        throw "evaluation_date cannot precede term_commencement_date for Part IVA Form AR2."

    let inp : Cr109Input := {
      regime := regime
      agreementDate := agreementDate
      termCommencementDate := termDate
      claimAmountCents := claimCents
      noticeLodgementDate := lodgeDate
      evaluationDate := evalDate
      noticeEndorsed := endorsed
      rentOverdueDays := overdueDays
      hasExpressForfeitureClause := hasExpr
      seeksPossessionOrForfeiture := seeksPoss
      firstForfeitureReliefClaimed := firstRel
      hasReasonableExcuseForLateAr2 := excAr2
    }
    let r := evalCr109 inp
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (leanTheorems.map jStr)),
      ("tenancy_regime", jStr inp.regime.toSlug),
      ("agreement_date", jStr inp.agreementDate.toISO),
      ("term_commencement_date", jStr inp.termCommencementDate.toISO),
      ("required_form", jStr r.requiredForm),
      ("notice_statutory_basis", jStr r.noticeStatutoryBasis),
      ("deadline_anchor", jStr r.deadlineAnchor),
      ("free_deadline_date", jStr r.freeDeadlineDate.toISO),
      ("notice_status", jStr r.noticeStatus),
      ("notice_overdue_days", jNat r.noticeOverdueDays),
      ("notice_fee_cents", jNat r.noticeFeeCents),
      ("curable_late_fee_cents", jNat r.curableLateFeeCents),
      ("criminal_offence_risk", jBool r.criminalOffenceRisk),
      ("max_criminal_fine_cents", jNat r.maxCriminalFineCents),
      ("continuing_daily_fine_cents", jNat r.continuingDailyFineCents),
      ("notice_endorsed", jBool r.noticeEndorsed),
      ("can_maintain_rent_action", jBool r.canMaintainRentAction),
      ("rent_action_bar_applies", jBool r.rentActionBarApplies),
      ("lease_void_for_unendorsed_notice", jBool r.leaseVoidForUnendorsedNotice),
      ("s117_3_regime", jStr r.s117_3Regime),
      ("implied_forfeiture_applies", jBool r.impliedForfeitureApplies),
      ("forfeiture_covenant_active", jBool r.forfeitureCovenantActive),
      ("rent_overdue_days", jNat r.rentOverdueDays),
      ("forfeiture_threshold_days", jNat r.forfeitureThresholdDays),
      ("forfeiture_right_triggered", jBool r.forfeitureRightTriggered),
      ("relief_min_period_days", jNat r.reliefMinPeriodDays),
      ("relief_statutory_basis", jStr "Cap. 4 s. 21F(3) / Cap. 336 s. 69(3)"),
      ("relief_once_only_warning", jBool r.reliefOnceOnlyWarning),
      ("seeks_possession_or_forfeiture", jBool inp.seeksPossessionOrForfeiture),
      ("claim_amount_cents", jNat inp.claimAmountCents),
      ("forum", jStr r.forum.toSlug),
      ("forum_statutory_basis", jStr r.forum.statutoryBasis),
      ("sct_bars_possession_claim", jBool true)
    ]
  | _ => .error "Usage: hk-rules cap7-cr109 <regime> <agreement_date> <term_commencement_date> <claim_amount_cents> <lodgement_date|none> <eval_date|none> <endorsed> <overdue_days> <express_forfeiture> <seeks_possession> <first_relief_claimed> <reasonable_excuse_ar2>"

private def runCr109Cli (args : List String) : IO UInt32 := do
  match evalCr109Cli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap7-cr109", runCr109Cli)
]

end HKRules.Rules.Cap7.TenancyCr109Forfeiture
