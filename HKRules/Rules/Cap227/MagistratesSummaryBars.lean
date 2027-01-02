/-
  HKRules.Rules.Cap227.MagistratesSummaryBars
  Clean-room formalization of:
  - Magistrates Ordinance (Cap. 227):
    * s. 26: default 6-calendar-month bar for summary (non-indictable) offences vs explicit
      ordinance overrides and indictable-offence exclusion
    * s. 104(1): magistrate review (statutory "14 clear days", conservative +14d per Judiciary guidance; no extension)
    * s. 105: appeal by case stated (statutory "14 clear days", conservative +14d per Judiciary guidance; no extension)
    * ss. 113, 114(a), 114A: CFI appeal within 14 days after determination, s. 113(2) guilty-plea
      sentence-only gate, and s. 114A extension power
  - Criminal Procedure Ordinance (Cap. 221):
    * ss. 113B, 113C & Sch. 8 (Ord. No. 58 of 1994, commenced 1994-07-08): Levels 1-6 fine schedule
      (HK$2,000 / $5,000 / $10,000 / $25,000 / $50,000 / $100,000) & legacy dollar-band conversion
  - Fixed Penalty (Public Cleanliness and Obstruction) Ordinance (Cap. 570), routed by contravention_date:
    * individual_cleanliness: HK$1,500 (from 2003-06-26) -> HK$3,000 (from 2023-10-22, Ord. No. 23 of 2023)
    * shopfront_obstruction (Cap. 228 s. 4A): from 2016-09-24 (Ord. No. 4 of 2016) HK$1,500 -> HK$6,000
    * unlawful_waste_deposition (Cap. 354 s. 16A): from 2023-10-22 (Ord. No. 23 of 2023) HK$6,000
    * s. 3 (Form 1, 21d), s. 6 (Form 2, 10d), s. 9 (magistrate order: 1x additional penalty + HK$300 costs)
  - Interpretation and General Clauses Ordinance (Cap. 1) ss. 3 & 71(1)(a)-(b) calendar & rollover rules.

  Exact integer arithmetic; pure Lean 4.36.0 formalization with zero external dependencies.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap227.MagistratesSummaryBars

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum isBlockedDay rolloverDayNum)

def msbRuleId : String :=
  "statutes.cap227.magistrates_summary_bars"

def msbVerificationTier : String :=
  "tier3_lean4_proved"

def clearDaysNoteText : String :=
  "Conservative +14d deadline per Judiciary guidance (no extension jurisdiction under Cap. 227 ss. 104/105)."

def cap221Sch8Cutoff : YMD := { year := 1994, month := 7, day := 8 }
def cap570FloorCutoff : YMD := { year := 2003, month := 6, day := 26 }
def cap570ObstructionCutoff : YMD := { year := 2016, month := 9, day := 24 }
def cap570Ord23Cutoff : YMD := { year := 2023, month := 10, day := 22 }

def s26DefaultBarMonths : Nat := 6
def s104ReviewClearDays : Nat := 14
def s105CaseStatedClearDays : Nat := 14
def s114AppealDays : Nat := 14

def cap570Form1Days : Nat := 21
def cap570Form2Days : Nat := 10
def cap570Pre2023Cents : Nat := 150000
def cap570Post2023IndividualCents : Nat := 300000
def cap570Post2023ShopfrontCents : Nat := 600000
def cap570Post2023Waste16aCents : Nat := 600000
def cap570OrderCostsCents : Nat := 30000

def maxOverrideMonthsBound : Nat := 120
def maxLegacyFineCentsBound : Nat := 10000000
def maxProposedFineCentsBound : Nat := 100000000
-- Accommodates merged 1823 Gazette holiday list + up to 31 caller-supplied extra dates.
def maxHolidayDatesBound : Nat := 200
def maxWeatherDatesBound : Nat := 31
def maxRolloverFuel : Nat := 366

def theoremsSummaryBar : List String := [
  "HKRules.Rules.Cap227.MagistratesSummaryBars.s26_summary_bar_limit_and_override",
  "HKRules.Rules.Cap227.MagistratesSummaryBars.s26_indictable_never_time_barred",
  "HKRules.Rules.Cap227.MagistratesSummaryBars.add_months_clamped_valid_and_bounds",
  "HKRules.Rules.Cap227.MagistratesSummaryBars.add_months_clamped_leap_anchors",
  "HKRules.Rules.Cap227.MagistratesSummaryBars.rollover_non_regressing_and_unblocked"
]

def theoremsFineLevel : List String := [
  "HKRules.Rules.Cap227.MagistratesSummaryBars.cap221_sch8_strictly_increasing",
  "HKRules.Rules.Cap227.MagistratesSummaryBars.cap221_s113c_level_bounds_exact",
  "HKRules.Rules.Cap227.MagistratesSummaryBars.cap221_s113c_monotone",
  "HKRules.Rules.Cap227.MagistratesSummaryBars.cap221_proposed_fine_excess_zero_iff"
]

def theoremsReviewAppeal : List String := [
  "HKRules.Rules.Cap227.MagistratesSummaryBars.cap227_s104_s105_no_extension_and_s114_exact",
  "HKRules.Rules.Cap227.MagistratesSummaryBars.cap227_s113_guilty_plea_blocks_conviction",
  "HKRules.Rules.Cap227.MagistratesSummaryBars.rollover_non_regressing_and_unblocked"
]

def theoremsFixedPenalty : List String := [
  "HKRules.Rules.Cap227.MagistratesSummaryBars.cap570_escalation_doubles_plus_costs",
  "HKRules.Rules.Cap227.MagistratesSummaryBars.cap570_2023_hike_monotone",
  "HKRules.Rules.Cap227.MagistratesSummaryBars.rollover_non_regressing_and_unblocked"
]

inductive Mode where
  | summaryProsecutionBar
  | cap221FineLevel
  | reviewAppealWindow
  | fixedPenaltyEscalation
  deriving Repr, DecidableEq

def Mode.toSlug : Mode → String
  | .summaryProsecutionBar => "summary_prosecution_bar"
  | .cap221FineLevel => "cap221_fine_level"
  | .reviewAppealWindow => "review_appeal_window"
  | .fixedPenaltyEscalation => "fixed_penalty_escalation"

def Mode.theorems : Mode → List String
  | .summaryProsecutionBar => theoremsSummaryBar
  | .cap221FineLevel => theoremsFineLevel
  | .reviewAppealWindow => theoremsReviewAppeal
  | .fixedPenaltyEscalation => theoremsFixedPenalty

def parseMode (s : String) : Option Mode :=
  match s with
  | "summary_prosecution_bar" => some .summaryProsecutionBar
  | "cap221_fine_level" => some .cap221FineLevel
  | "review_appeal_window" => some .reviewAppealWindow
  | "fixed_penalty_escalation" => some .fixedPenaltyEscalation
  | _ => none

inductive OffenceCategory where
  | summary
  | indictableOrEitherWay
  deriving Repr, DecidableEq

def OffenceCategory.toSlug : OffenceCategory → String
  | .summary => "summary"
  | .indictableOrEitherWay => "indictable_or_either_way"

def parseOffenceCategory (s : String) : Option OffenceCategory :=
  match s with
  | "summary" => some .summary
  | "indictable_or_either_way" => some .indictableOrEitherWay
  | _ => none

inductive ChallengeRoute where
  | s104Review
  | s105CaseStated
  | s113s114Appeal
  deriving Repr, DecidableEq

def ChallengeRoute.toSlug : ChallengeRoute → String
  | .s104Review => "s104_review"
  | .s105CaseStated => "s105_case_stated"
  | .s113s114Appeal => "s113_s114_appeal"

def parseChallengeRoute (s : String) : Option ChallengeRoute :=
  match s with
  | "s104_review" => some .s104Review
  | "s105_case_stated" => some .s105CaseStated
  | "s113_s114_appeal" => some .s113s114Appeal
  | _ => none

inductive AppealTarget where
  | conviction
  | sentence
  | convictionAndSentence
  deriving Repr, DecidableEq

def AppealTarget.toSlug : AppealTarget → String
  | .conviction => "conviction"
  | .sentence => "sentence"
  | .convictionAndSentence => "conviction_and_sentence"

def parseAppealTarget (s : String) : Option AppealTarget :=
  match s with
  | "conviction" => some .conviction
  | "sentence" => some .sentence
  | "conviction_and_sentence" => some .convictionAndSentence
  | _ => none

inductive CleanlinessClass where
  | individualCleanliness
  | shopfrontObstruction
  | unlawfulWasteDeposition
  deriving Repr, DecidableEq

def CleanlinessClass.toSlug : CleanlinessClass → String
  | .individualCleanliness => "individual_cleanliness"
  | .shopfrontObstruction => "shopfront_obstruction"
  | .unlawfulWasteDeposition => "unlawful_waste_deposition"

def parseCleanlinessClass (s : String) : Option CleanlinessClass :=
  match s with
  | "individual_cleanliness" => some .individualCleanliness
  | "shopfront_obstruction" => some .shopfrontObstruction
  | "unlawful_waste_deposition" => some .unlawfulWasteDeposition
  | _ => none

inductive NoticeStage where
  | form1Initial
  | form2Demand
  | magistrateOrder
  deriving Repr, DecidableEq

def NoticeStage.toSlug : NoticeStage → String
  | .form1Initial => "form1_initial"
  | .form2Demand => "form2_demand"
  | .magistrateOrder => "magistrate_order"

def parseNoticeStage (s : String) : Option NoticeStage :=
  match s with
  | "form1_initial" => some .form1Initial
  | "form2_demand" => some .form2Demand
  | "magistrate_order" => some .magistrateOrder
  | _ => none

/-! ## Core Statutory Evaluators -/

/-- Cap. 1 s. 3 calendar-month addition clamping end-of-month to target month's last day. -/
def addMonthsClamped (d : YMD) (deltaMonths : Nat) : YMD :=
  let total := (d.month - 1) + deltaMonths
  let y := d.year + total / 12
  let m := (total % 12) + 1
  { year := y, month := m, day := Nat.min d.day (daysInMonth y m) }

/-- Cap. 227 s. 26 summary limitation period in calendar months (default 6 months or explicit override). -/
def summaryBarLimitMonths (overrideOpt : Option Nat) : Nat :=
  overrideOpt.getD s26DefaultBarMonths

/-- Cap. 227 s. 26 evaluation for indictable offences (no statutory limitation bar). -/
def evalIndictableBar : Bool × Bool × Nat :=
  (false, true, 0)

/-- Cap. 221 s. 113B & Schedule 8 standard fine ceiling in HK cents for Levels 1-6. -/
def levelFineCents (lvl : Nat) : Nat :=
  match lvl with
  | 1 => 200000
  | 2 => 500000
  | 3 => 1000000
  | 4 => 2500000
  | 5 => 5000000
  | 6 => 10000000
  | _ => 0

/-- Cap. 221 s. 113C(2) legacy fine conversion from HK cents to standard Levels 1-6. -/
def legacyCentsToLevel (cents : Nat) : Nat :=
  if cents ≤ 200000 then 1
  else if cents ≤ 500000 then 2
  else if cents ≤ 1000000 then 3
  else if cents ≤ 2500000 then 4
  else if cents ≤ 5000000 then 5
  else 6

def fineExcessCents (proposed maxFine : Nat) : Nat :=
  if proposed ≤ maxFine then 0 else proposed - maxFine

def routeStatutoryDays (route : ChallengeRoute) : Nat :=
  match route with
  | .s104Review => s104ReviewClearDays
  | .s105CaseStated => s105CaseStatedClearDays
  | .s113s114Appeal => s114AppealDays

def routeClearDaysApplied (route : ChallengeRoute) : Bool :=
  match route with
  | .s104Review => true
  | .s105CaseStated => true
  | .s113s114Appeal => false

def routeExtensionPermitted (route : ChallengeRoute) : Bool :=
  match route with
  | .s104Review => false
  | .s105CaseStated => false
  | .s113s114Appeal => true

/-- Conservative +14d raw deadline across ss. 104(1), 105, and 114(a) (per Judiciary guidance). -/
def rawChallengeDeadlineDayNum (route : ChallengeRoute) (detDate : YMD) : Nat :=
  toDayNum detDate + routeStatutoryDays route

def rawChallengeDeadline (route : ChallengeRoute) (detDate : YMD) : YMD :=
  fromDayNum (rawChallengeDeadlineDayNum route detDate)

/-- Cap. 227 s. 113(2): guilty plea bars appeal against conviction, leaving sentence-only appeal open. -/
def guiltyPleaBarsAppeal (pleadedGuilty : Bool) (target : AppealTarget) : Bool :=
  pleadedGuilty && match target with
    | .conviction => true
    | .convictionAndSentence => true
    | .sentence => false

/-- Cap. 570 base fixed penalty in HK cents routed strictly on `contraventionDate`. -/
def cap570BasePenaltyCents (contraventionDate : YMD) (cls : CleanlinessClass) : Nat :=
  if contraventionDate.toKey ≥ cap570Ord23Cutoff.toKey then
    match cls with
    | .individualCleanliness => cap570Post2023IndividualCents
    | .shopfrontObstruction => cap570Post2023ShopfrontCents
    | .unlawfulWasteDeposition => cap570Post2023Waste16aCents
  else
    cap570Pre2023Cents

/-- Cap. 570 total payable breakdown: `(base, additionalPenalty, courtCosts, total)`. -/
def cap570EscalationTotals (contraventionDate : YMD) (cls : CleanlinessClass) (stage : NoticeStage) :
    Nat × Nat × Nat × Nat :=
  let base := cap570BasePenaltyCents contraventionDate cls
  match stage with
  | .form1Initial => (base, 0, 0, base)
  | .form2Demand => (base, 0, 0, base)
  | .magistrateOrder => (base, base, cap570OrderCostsCents, base + base + cap570OrderCostsCents)

/-! ## Universal `general_property` & Anchor Theorems (Lean 4.36.0) -/

theorem s26_summary_bar_limit_and_override (overrideOpt : Option Nat) :
    summaryBarLimitMonths overrideOpt = overrideOpt.getD 6 ∧
    summaryBarLimitMonths none = 6 := by
  exact ⟨rfl, rfl⟩

theorem s26_indictable_never_time_barred :
    evalIndictableBar = (false, true, 0) ∧
    evalIndictableBar.1 = false ∧
    evalIndictableBar.2.1 = true ∧
    evalIndictableBar.2.2 = 0 := by
  exact ⟨rfl, rfl, rfl, rfl⟩

private theorem daysInMonth_pos (y m : Nat) (hlo : 1 ≤ m) (hhi : m ≤ 12) :
    1 ≤ daysInMonth y m := by
  have hm : m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
            m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by omega
  rcases hm with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
    simp [daysInMonth]
  split <;> omega

theorem add_months_clamped_valid_and_bounds (d : YMD) (delta : Nat) (hDay : 1 ≤ d.day) :
    let res := addMonthsClamped d delta
    d.year ≤ res.year ∧
    1 ≤ res.month ∧ res.month ≤ 12 ∧
    1 ≤ res.day ∧ res.day ≤ daysInMonth res.year res.month := by
  dsimp only [addMonthsClamped]
  have hmLo : 1 ≤ ((d.month - 1) + delta) % 12 + 1 := by omega
  have hmHi : ((d.month - 1) + delta) % 12 + 1 ≤ 12 := by omega
  have hdPos : 1 ≤ daysInMonth (d.year + ((d.month - 1) + delta) / 12) (((d.month - 1) + delta) % 12 + 1) :=
    daysInMonth_pos _ _ hmLo hmHi
  exact ⟨by omega, hmLo, hmHi, Nat.le_min.mpr ⟨hDay, hdPos⟩, Nat.min_le_right _ _⟩

theorem add_months_clamped_leap_anchors :
    addMonthsClamped { year := 2023, month := 8, day := 31 } 6 = { year := 2024, month := 2, day := 29 } ∧
    addMonthsClamped { year := 2025, month := 8, day := 31 } 6 = { year := 2026, month := 2, day := 28 } ∧
    addMonthsClamped { year := 2026, month := 1, day := 31 } 6 = { year := 2026, month := 7, day := 31 } ∧
    addMonthsClamped { year := 2026, month := 12, day := 15 } 6 = { year := 2027, month := 6, day := 15 } := by
  decide

theorem cap221_sch8_strictly_increasing (l1 l2 : Nat)
    (h1 : 1 ≤ l1) (h12 : l1 < l2) (h2 : l2 ≤ 6) :
    levelFineCents l1 < levelFineCents l2 := by
  have h1' : l1 = 1 ∨ l1 = 2 ∨ l1 = 3 ∨ l1 = 4 ∨ l1 = 5 := by omega
  have h2' : l2 = 2 ∨ l2 = 3 ∨ l2 = 4 ∨ l2 = 5 ∨ l2 = 6 := by omega
  rcases h1' with rfl | rfl | rfl | rfl | rfl <;>
    rcases h2' with rfl | rfl | rfl | rfl | rfl <;>
    simp [levelFineCents] at * <;> omega

theorem cap221_s113c_level_bounds_exact (cents : Nat) (hhi : cents ≤ 10000000) :
    1 ≤ legacyCentsToLevel cents ∧
    legacyCentsToLevel cents ≤ 6 ∧
    cents ≤ levelFineCents (legacyCentsToLevel cents) := by
  unfold legacyCentsToLevel
  by_cases h1 : cents ≤ 200000
  · simp [h1, levelFineCents]
  · by_cases h2 : cents ≤ 500000
    · simp [h1, h2, levelFineCents]
    · by_cases h3 : cents ≤ 1000000
      · simp [h1, h2, h3, levelFineCents]
      · by_cases h4 : cents ≤ 2500000
        · simp [h1, h2, h3, h4, levelFineCents]
        · by_cases h5 : cents ≤ 5000000
          · simp [h1, h2, h3, h4, h5, levelFineCents]
          · simp [h1, h2, h3, h4, h5, levelFineCents]; omega

theorem cap221_s113c_monotone (c1 c2 : Nat) (h : c1 ≤ c2) :
    legacyCentsToLevel c1 ≤ legacyCentsToLevel c2 := by
  unfold legacyCentsToLevel
  split <;> split <;> try omega
  all_goals
    repeat (first | split | omega)

theorem cap221_proposed_fine_excess_zero_iff (proposed maxFine : Nat) :
    fineExcessCents proposed maxFine = 0 ↔ proposed ≤ maxFine := by
  unfold fineExcessCents
  split <;> omega

theorem cap227_s104_s105_no_extension_and_s114_exact (detDate : YMD) :
    rawChallengeDeadlineDayNum .s104Review detDate = toDayNum detDate + 14 ∧
    rawChallengeDeadlineDayNum .s105CaseStated detDate = toDayNum detDate + 14 ∧
    rawChallengeDeadlineDayNum .s113s114Appeal detDate = toDayNum detDate + 14 ∧
    routeClearDaysApplied .s104Review = true ∧
    routeClearDaysApplied .s105CaseStated = true ∧
    routeClearDaysApplied .s113s114Appeal = false ∧
    routeExtensionPermitted .s104Review = false ∧
    routeExtensionPermitted .s105CaseStated = false ∧
    routeExtensionPermitted .s113s114Appeal = true := by
  exact ⟨rfl, rfl, rfl, rfl, rfl, rfl, rfl, rfl, rfl⟩

theorem cap227_s113_guilty_plea_blocks_conviction (pleaded : Bool) (target : AppealTarget) :
    guiltyPleaBarsAppeal pleaded .sentence = false ∧
    (guiltyPleaBarsAppeal pleaded target = true ↔
      pleaded = true ∧ (target = .conviction ∨ target = .convictionAndSentence)) := by
  cases pleaded <;> cases target <;> simp [guiltyPleaBarsAppeal]

theorem cap570_escalation_doubles_plus_costs (contraventionDate : YMD) (cls : CleanlinessClass) :
    let base := cap570BasePenaltyCents contraventionDate cls
    cap570EscalationTotals contraventionDate cls .form1Initial = (base, 0, 0, base) ∧
    cap570EscalationTotals contraventionDate cls .form2Demand = (base, 0, 0, base) ∧
    cap570EscalationTotals contraventionDate cls .magistrateOrder = (base, base, 30000, base + base + 30000) ∧
    (cap570EscalationTotals contraventionDate cls .magistrateOrder).2.2.2 >
      (cap570EscalationTotals contraventionDate cls .form1Initial).2.2.2 := by
  simp [cap570EscalationTotals, cap570OrderCostsCents]
  omega

theorem cap570_2023_hike_monotone (preDate postDate : YMD)
    (hPre : preDate.toKey < cap570Ord23Cutoff.toKey)
    (hPost : postDate.toKey ≥ cap570Ord23Cutoff.toKey)
    (cls : CleanlinessClass) :
    cap570BasePenaltyCents preDate cls = 150000 ∧
    cap570BasePenaltyCents preDate cls < cap570BasePenaltyCents postDate cls ∧
    cap570BasePenaltyCents postDate .shopfrontObstruction =
      2 * cap570BasePenaltyCents postDate .individualCleanliness ∧
    cap570BasePenaltyCents postDate .unlawfulWasteDeposition =
      2 * cap570BasePenaltyCents postDate .individualCleanliness := by
  cases cls <;>
    simp [cap570BasePenaltyCents, cap570Pre2023Cents, cap570Post2023IndividualCents,
          cap570Post2023ShopfrontCents, cap570Post2023Waste16aCents, hPost, Nat.not_le_of_gt hPre] <;>
    omega

theorem rollover_non_regressing_and_unblocked (holidays weather : List Nat) :
    ∀ (fuel cur finalDay steps : Nat),
      rolloverDayNum holidays weather fuel cur = some (finalDay, steps) →
      finalDay = cur + steps ∧ isBlockedDay holidays weather finalDay = false := by
  intro fuel
  induction fuel with
  | zero =>
    intro cur finalDay steps h
    simp [rolloverDayNum] at h
    rcases h with ⟨hnot, rfl, rfl⟩
    exact ⟨by omega, hnot⟩
  | succ f ih =>
    intro cur finalDay steps h
    simp only [rolloverDayNum] at h
    split at h
    · rename_i hblk
      cases hrec : rolloverDayNum holidays weather f (cur + 1) with
      | none => simp [hrec] at h
      | some p =>
        simp [hrec] at h
        obtain ⟨hf, hs⟩ := h
        have ⟨h1, h2⟩ := ih (cur + 1) p.1 p.2 hrec
        exact ⟨by omega, by simpa [hf] using h2⟩
    · rename_i hnot
      simp at h
      obtain ⟨hf, hs⟩ := h
      exact ⟨by omega, by simpa [hf] using hnot⟩

/-! ## Strict CLI Input Parsing (No Whitespace, No Leading Zeros, Empty-List Preservation) -/

private def isAsciiDigit (c : Char) : Bool :=
  c.val.toNat ≥ 48 && c.val.toNat ≤ 57

private def allAsciiDigits (s : String) : Bool :=
  !s.isEmpty && s.toList.all isAsciiDigit

private def parseStrictNat (s : String) : Option Nat :=
  if !allAsciiDigits s then none
  else if s.length > 1 && s.startsWith "0" then none
  else String.toNat? s

private def parseISOStrict (s : String) : Option YMD :=
  if s.length != 10 then none
  else
    match s.splitOn "-" with
    | [yStr, mStr, dStr] =>
      if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
         allAsciiDigits yStr && allAsciiDigits mStr && allAsciiDigits dStr then
        match String.toNat? yStr, String.toNat? mStr, String.toNat? dStr with
        | some y, some m, some d =>
          let maxDay := daysInMonth y m
          if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
            some { year := y, month := m, day := d }
          else none
        | _, _, _ => none
      else none
    | _ => none

private def parseIsoReq (field s : String) : Except String YMD :=
  match parseISOStrict s with
  | some d => .ok d
  | none => .error s!"{field} must be a valid canonical YYYY-MM-DD date"

private def parseIsoOpt (field s : String) : Except String (Option YMD) :=
  if s == "" then .ok none
  else match parseISOStrict s with
    | some d => .ok (some d)
    | none => .error s!"{field} must be a valid canonical YYYY-MM-DD date or empty"

private def parseNatOpt (field s : String) (lo hi : Nat) : Except String (Option Nat) :=
  if s == "" then .ok none
  else match parseStrictNat s with
    | some n => if lo ≤ n && n ≤ hi then .ok (some n) else .error s!"{field} out of range"
    | none => .error s!"{field} must be a strict non-negative integer"

private def parseBoolOpt (field s : String) : Except String (Option Bool) :=
  if s == "" then .ok none
  else match s with
    | "true" => .ok (some true)
    | "false" => .ok (some false)
    | _ => .error s!"{field} must be 'true', 'false', or empty"

/-- Distinguishes omitted (`""` -> `none`), explicit empty list (`"[]"` -> `some []`), and CSV dates. -/
private def parseDateListOpt (field s : String) (maxItems : Nat) : Except String (Option (List YMD)) :=
  if s == "" then .ok none
  else if s == "[]" then .ok (some [])
  else
    let parts := s.splitOn ","
    if parts.length > maxItems then
      .error s!"{field} exceeds maximum of {maxItems} entries"
    else
      let folded : Except String (List YMD) := parts.foldlM
        (fun acc item =>
          match parseISOStrict item with
          | some d => .ok (acc ++ [d])
          | none => .error s!"Invalid date in {field}: {item}")
        []
      match folded with
      | .ok lst => .ok (some lst)
      | .error e => .error e

private def runRollover (rawDl : YMD) (holidays weather : List YMD) : Except String (YMD × Nat) :=
  let holDays := holidays.map toDayNum
  let weathDays := weather.map toDayNum
  match rolloverDayNum holDays weathDays maxRolloverFuel (toDayNum rawDl) with
  | some (effDay, steps) => .ok (fromDayNum effDay, steps)
  | none => .error "rollover exceeded maximum 366-day bound"

/-! ## Deterministic JSON Rendering -/

private def jOptStr (o : Option String) : String :=
  match o with
  | some s => jStr s
  | none => "null"

private def jOptNat (o : Option Nat) : String :=
  match o with
  | some n => jNat n
  | none => "null"

private def jOptBool (o : Option Bool) : String :=
  match o with
  | some b => jBool b
  | none => "null"

private structure Receipt where
  mode : Mode
  regimeApplied : String
  governingDate : YMD
  statutoryCitation : String
  offenceCategory : Option String := none
  offenceDate : Option String := none
  informationLaidDate : Option String := none
  overrideMonths : Option Nat := none
  overrideApplied : Option Bool := none
  barApplicable : Option Bool := none
  applicableLimitMonths : Option Nat := none
  fineLevel : Option Nat := none
  legacyFineCents : Option Nat := none
  proposedFineCents : Option Nat := none
  maxFineCents : Option Nat := none
  fineWithinCeiling : Option Bool := none
  fineExcessCents : Option Nat := none
  challengeRoute : Option String := none
  determinationDate : Option String := none
  filingDate : Option String := none
  statutoryDays : Option Nat := none
  clearDaysApplied : Option Bool := none
  extensionPermitted : Option Bool := none
  extensionGranted : Option Bool := none
  pleadedGuilty : Option Bool := none
  appealTarget : Option String := none
  appealBarredByGuiltyPlea : Option Bool := none
  deadlineNote : Option String := none
  contraventionDate : Option String := none
  cleanlinessOffenceClass : Option String := none
  noticeStage : Option String := none
  noticeDate : Option String := none
  paymentDate : Option String := none
  baseFixedPenaltyCents : Option Nat := none
  additionalPenaltyCents : Option Nat := none
  courtCostsCents : Option Nat := none
  totalPayableCents : Option Nat := none
  rawDeadlineDate : Option String := none
  effectiveDeadlineDate : Option String := none
  rolloverDays : Option Nat := none
  withinTime : Option Bool := none
  timeBarred : Option Bool := none
  daysRemaining : Option Nat := none
  daysOverdue : Option Nat := none
  mayProceed : Option Bool := none

private def renderReceiptJson (r : Receipt) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr msbRuleId),
    ("verification_tier", jStr msbVerificationTier),
    ("regime_applied", jStr r.regimeApplied),
    ("mode", jStr r.mode.toSlug),
    ("governing_date", jStr r.governingDate.toISO),
    ("statutory_citation", jStr r.statutoryCitation),
    ("offence_category", jOptStr r.offenceCategory),
    ("offence_date", jOptStr r.offenceDate),
    ("information_laid_date", jOptStr r.informationLaidDate),
    ("override_months", jOptNat r.overrideMonths),
    ("override_applied", jOptBool r.overrideApplied),
    ("bar_applicable", jOptBool r.barApplicable),
    ("applicable_limit_months", jOptNat r.applicableLimitMonths),
    ("fine_level", jOptNat r.fineLevel),
    ("legacy_fine_cents", jOptNat r.legacyFineCents),
    ("proposed_fine_cents", jOptNat r.proposedFineCents),
    ("max_fine_cents", jOptNat r.maxFineCents),
    ("fine_within_ceiling", jOptBool r.fineWithinCeiling),
    ("fine_excess_cents", jOptNat r.fineExcessCents),
    ("challenge_route", jOptStr r.challengeRoute),
    ("determination_date", jOptStr r.determinationDate),
    ("filing_date", jOptStr r.filingDate),
    ("statutory_days", jOptNat r.statutoryDays),
    ("clear_days_applied", jOptBool r.clearDaysApplied),
    ("extension_permitted", jOptBool r.extensionPermitted),
    ("extension_granted", jOptBool r.extensionGranted),
    ("pleaded_guilty", jOptBool r.pleadedGuilty),
    ("appeal_target", jOptStr r.appealTarget),
    ("appeal_barred_by_guilty_plea", jOptBool r.appealBarredByGuiltyPlea),
    ("deadline_note", jOptStr r.deadlineNote),
    ("contravention_date", jOptStr r.contraventionDate),
    ("cleanliness_offence_class", jOptStr r.cleanlinessOffenceClass),
    ("notice_stage", jOptStr r.noticeStage),
    ("notice_date", jOptStr r.noticeDate),
    ("payment_date", jOptStr r.paymentDate),
    ("base_fixed_penalty_cents", jOptNat r.baseFixedPenaltyCents),
    ("additional_penalty_cents", jOptNat r.additionalPenaltyCents),
    ("court_costs_cents", jOptNat r.courtCostsCents),
    ("total_payable_cents", jOptNat r.totalPayableCents),
    ("raw_deadline_date", jOptStr r.rawDeadlineDate),
    ("effective_deadline_date", jOptStr r.effectiveDeadlineDate),
    ("rollover_days", jOptNat r.rolloverDays),
    ("within_time", jOptBool r.withinTime),
    ("time_barred", jOptBool r.timeBarred),
    ("days_remaining", jOptNat r.daysRemaining),
    ("days_overdue", jOptNat r.daysOverdue),
    ("may_proceed", jOptBool r.mayProceed),
    ("lean_theorems", jArr (r.mode.theorems.map jStr))
  ]

/-! ## CLI Entrypoint (22 positional args after subcommand) -/

def runMsbCli (args : List String) : IO UInt32 := do
  if h22 : args.length = 22 then
    let arr := args.toArray
    have hArr : arr.size = 22 := by simp [arr, h22]
    let modeStr := arr[0]'(by omega)
    let govStr := arr[1]'(by omega)
    let catStr := arr[2]'(by omega)
    let offDtStr := arr[3]'(by omega)
    let laidStr := arr[4]'(by omega)
    let overrideStr := arr[5]'(by omega)
    let fineLvlStr := arr[6]'(by omega)
    let legacyStr := arr[7]'(by omega)
    let proposedStr := arr[8]'(by omega)
    let routeStr := arr[9]'(by omega)
    let detStr := arr[10]'(by omega)
    let fileStr := arr[11]'(by omega)
    let pleaStr := arr[12]'(by omega)
    let targetStr := arr[13]'(by omega)
    let extStr := arr[14]'(by omega)
    let contraStr := arr[15]'(by omega)
    let clsStr := arr[16]'(by omega)
    let stageStr := arr[17]'(by omega)
    let noticeStr := arr[18]'(by omega)
    let payStr := arr[19]'(by omega)
    let holStr := arr[20]'(by omega)
    let weathStr := arr[21]'(by omega)
    let res : Except String String := do
      let mode ← match parseMode modeStr with
        | some m => .ok m
        | none => .error s!"Invalid mode: {modeStr}"
      let govDt ← parseIsoReq "governing_date" govStr
      match mode with
      | .summaryProsecutionBar =>
        for (name, val) in [
          ("fine_level", fineLvlStr),
          ("legacy_fine_cents", legacyStr),
          ("proposed_fine_cents", proposedStr),
          ("challenge_route", routeStr),
          ("determination_date", detStr),
          ("filing_date", fileStr),
          ("pleaded_guilty", pleaStr),
          ("appeal_target", targetStr),
          ("extension_granted", extStr),
          ("contravention_date", contraStr),
          ("cleanliness_offence_class", clsStr),
          ("notice_stage", stageStr),
          ("notice_date", noticeStr),
          ("payment_date", payStr)
        ] do
          if val != "" then
            .error s!"Unexpected cross-mode field: {name}"
        let cat ← match parseOffenceCategory catStr with
          | some c => .ok c
          | none => .error s!"Invalid offence_category: {catStr}"
        let offDt ← parseIsoReq "offence_date" offDtStr
        let laid? ← parseIsoOpt "information_laid_date" laidStr
        match laid? with
        | some ld =>
          if ld.toKey < offDt.toKey then .error "information_laid_date cannot precede offence_date"
        | none => pure ()
        let override? ← parseNatOpt "override_months" overrideStr 1 maxOverrideMonthsBound
        let holOpt ← parseDateListOpt "holiday_dates" holStr maxHolidayDatesBound
        let weathOpt ← parseDateListOpt "severe_weather_dates" weathStr maxWeatherDatesBound
        match cat with
        | .indictableOrEitherWay =>
          if override?.isSome then
            .error "override_months is only valid for offence_category='summary'"
          if holOpt.isSome || weathOpt.isSome then
            .error "holiday_dates and severe_weather_dates are only valid for offence_category='summary'"
          let (barApp, wtBase, overdueBase) := evalIndictableBar
          .ok (renderReceiptJson {
            mode := mode
            regimeApplied := "cap227_s26_indictable_no_bar"
            governingDate := govDt
            statutoryCitation := "Cap. 227 s. 26 (indictable exclusion)"
            offenceCategory := some cat.toSlug
            offenceDate := some offDt.toISO
            informationLaidDate := laid?.map YMD.toISO
            barApplicable := some barApp
            withinTime := laid?.map (fun _ => wtBase)
            timeBarred := laid?.map (fun _ => !wtBase)
            daysOverdue := laid?.map (fun _ => overdueBase)
            mayProceed := laid?.map (fun _ => wtBase)
          })
        | .summary =>
          let limitM := summaryBarLimitMonths override?
          let overrideApp := override?.isSome
          let rawDl := addMonthsClamped offDt limitM
          let (effDl, steps) ← runRollover rawDl (holOpt.getD []) (weathOpt.getD [])
          let effNum := toDayNum effDl
          let (wt?, tb?, rem?, ov?, mp?) :=
            match laid? with
            | some ld =>
              let ldNum := toDayNum ld
              let wt := decide (ldNum ≤ effNum)
              (some wt, some (!wt), some (if wt then effNum - ldNum else 0),
               some (if wt then 0 else ldNum - effNum), some wt)
            | none => (none, none, none, none, none)
          .ok (renderReceiptJson {
            mode := mode
            regimeApplied := if overrideApp then "cap227_s26_override" else "cap227_s26_default_6m"
            governingDate := govDt
            statutoryCitation :=
              if overrideApp then "Cap. 227 s. 26 (statutory override) & Cap. 1 ss. 3, 71"
              else "Cap. 227 s. 26 & Cap. 1 ss. 3, 71"
            offenceCategory := some cat.toSlug
            offenceDate := some offDt.toISO
            informationLaidDate := laid?.map YMD.toISO
            overrideMonths := override?
            overrideApplied := some overrideApp
            barApplicable := some true
            applicableLimitMonths := some limitM
            rawDeadlineDate := some rawDl.toISO
            effectiveDeadlineDate := some effDl.toISO
            rolloverDays := some steps
            withinTime := wt?
            timeBarred := tb?
            daysRemaining := rem?
            daysOverdue := ov?
            mayProceed := mp?
          })
      | .cap221FineLevel =>
        for (name, val) in [
          ("offence_category", catStr),
          ("offence_date", offDtStr),
          ("information_laid_date", laidStr),
          ("override_months", overrideStr),
          ("challenge_route", routeStr),
          ("determination_date", detStr),
          ("filing_date", fileStr),
          ("pleaded_guilty", pleaStr),
          ("appeal_target", targetStr),
          ("extension_granted", extStr),
          ("contravention_date", contraStr),
          ("cleanliness_offence_class", clsStr),
          ("notice_stage", stageStr),
          ("notice_date", noticeStr),
          ("payment_date", payStr),
          ("holiday_dates", holStr),
          ("severe_weather_dates", weathStr)
        ] do
          if val != "" then
            .error s!"Unexpected cross-mode field: {name}"
        if govDt.toKey < cap221Sch8Cutoff.toKey then
          .error s!"governing_date precedes {cap221Sch8Cutoff.toISO}"
        let fineLvl? ← parseNatOpt "fine_level" fineLvlStr 1 6
        let legacy? ← parseNatOpt "legacy_fine_cents" legacyStr 1 maxLegacyFineCentsBound
        let proposed? ← parseNatOpt "proposed_fine_cents" proposedStr 0 maxProposedFineCentsBound
        if fineLvl?.isSome == legacy?.isSome then
          .error "Provide exactly one of fine_level or legacy_fine_cents"
        let (resolvedLvl, citation) :=
          match legacy? with
          | some lc => (legacyCentsToLevel lc, "Cap. 221 ss. 113B, 113C & Sch. 8")
          | none => (fineLvl?.getD 0, "Cap. 221 s. 113B & Sch. 8")
        let maxFine := levelFineCents resolvedLvl
        let (within?, excess?) :=
          match proposed? with
          | some p =>
            let ex := fineExcessCents p maxFine
            (some (decide (p ≤ maxFine)), some ex)
          | none => (none, none)
        .ok (renderReceiptJson {
          mode := mode
          regimeApplied := "cap221_sch8_post_1994_07_08"
          governingDate := govDt
          statutoryCitation := citation
          fineLevel := some resolvedLvl
          legacyFineCents := legacy?
          proposedFineCents := proposed?
          maxFineCents := some maxFine
          fineWithinCeiling := within?
          fineExcessCents := excess?
        })
      | .reviewAppealWindow =>
        for (name, val) in [
          ("offence_category", catStr),
          ("offence_date", offDtStr),
          ("information_laid_date", laidStr),
          ("override_months", overrideStr),
          ("fine_level", fineLvlStr),
          ("legacy_fine_cents", legacyStr),
          ("proposed_fine_cents", proposedStr),
          ("contravention_date", contraStr),
          ("cleanliness_offence_class", clsStr),
          ("notice_stage", stageStr),
          ("notice_date", noticeStr),
          ("payment_date", payStr)
        ] do
          if val != "" then
            .error s!"Unexpected cross-mode field: {name}"
        let route ← match parseChallengeRoute routeStr with
          | some r => .ok r
          | none => .error s!"Invalid challenge_route: {routeStr}"
        let detDt ← parseIsoReq "determination_date" detStr
        let file? ← parseIsoOpt "filing_date" fileStr
        match file? with
        | some fd =>
          if fd.toKey < detDt.toKey then .error "filing_date cannot precede determination_date"
        | none => pure ()
        let plea? ← parseBoolOpt "pleaded_guilty" pleaStr
        let target? ← if targetStr == "" then .ok none
          else match parseAppealTarget targetStr with
            | some t => .ok (some t)
            | none => .error s!"Invalid appeal_target: {targetStr}"
        let ext? ← parseBoolOpt "extension_granted" extStr
        let holOpt ← parseDateListOpt "holiday_dates" holStr maxHolidayDatesBound
        let weathOpt ← parseDateListOpt "severe_weather_dates" weathStr maxWeatherDatesBound
        if route != .s113s114Appeal then
          if plea?.isSome || target?.isSome || ext?.isSome then
            .error "pleaded_guilty, appeal_target, and extension_granted only apply to s113_s114_appeal"
        else
          if plea?.isSome != target?.isSome then
            .error "Provide pleaded_guilty and appeal_target together, or omit both"
          if ext?.isSome && file?.isNone then
            .error "extension_granted requires filing_date"
        let statDays := routeStatutoryDays route
        let clearDays := routeClearDaysApplied route
        let extPerm := routeExtensionPermitted route
        let rawDl := rawChallengeDeadline route detDt
        let (effDl, steps) ← runRollover rawDl (holOpt.getD []) (weathOpt.getD [])
        let effNum := toDayNum effDl
        let barred? : Option Bool :=
          match route, plea?, target? with
          | .s113s114Appeal, some pg, some tgt => some (guiltyPleaBarsAppeal pg tgt)
          | _, _, _ => none
        let regime := match route with
          | .s104Review => "cap227_s104_review_14_clear_days"
          | .s105CaseStated => "cap227_s105_case_stated_14_clear_days"
          | .s113s114Appeal => "cap227_s113_s114_appeal_14_days"
        let citation := match route with
          | .s104Review => "Cap. 227 s. 104(1) & Cap. 1 s. 71"
          | .s105CaseStated => "Cap. 227 s. 105 & Cap. 1 s. 71"
          | .s113s114Appeal => "Cap. 227 ss. 113, 114(a), 114A & Cap. 1 s. 71"
        let dlNote := match route with
          | .s104Review | .s105CaseStated => some clearDaysNoteText
          | .s113s114Appeal => none
        let (extOut?, wt?, tb?, rem?, ov?, mp?) :=
          match file? with
          | some fd =>
            let fdNum := toDayNum fd
            let wt := decide (fdNum ≤ effNum)
            let eo := if extPerm then some (ext?.getD false) else none
            let timeOk := wt || (extPerm && eo == some true)
            let mp := timeOk && (barred? != some true)
            (eo, some wt, some (!wt), some (if wt then effNum - fdNum else 0),
             some (if wt then 0 else fdNum - effNum), some mp)
          | none => (none, none, none, none, none, none)
        .ok (renderReceiptJson {
          mode := mode
          regimeApplied := regime
          governingDate := govDt
          statutoryCitation := citation
          challengeRoute := some route.toSlug
          determinationDate := some detDt.toISO
          filingDate := file?.map YMD.toISO
          statutoryDays := some statDays
          clearDaysApplied := some clearDays
          extensionPermitted := some extPerm
          extensionGranted := extOut?
          pleadedGuilty := plea?
          appealTarget := target?.map AppealTarget.toSlug
          appealBarredByGuiltyPlea := barred?
          deadlineNote := dlNote
          rawDeadlineDate := some rawDl.toISO
          effectiveDeadlineDate := some effDl.toISO
          rolloverDays := some steps
          withinTime := wt?
          timeBarred := tb?
          daysRemaining := rem?
          daysOverdue := ov?
          mayProceed := mp?
        })
      | .fixedPenaltyEscalation =>
        for (name, val) in [
          ("offence_category", catStr),
          ("offence_date", offDtStr),
          ("information_laid_date", laidStr),
          ("override_months", overrideStr),
          ("fine_level", fineLvlStr),
          ("legacy_fine_cents", legacyStr),
          ("proposed_fine_cents", proposedStr),
          ("challenge_route", routeStr),
          ("determination_date", detStr),
          ("filing_date", fileStr),
          ("pleaded_guilty", pleaStr),
          ("appeal_target", targetStr),
          ("extension_granted", extStr)
        ] do
          if val != "" then
            .error s!"Unexpected cross-mode field: {name}"
        let contraDt ← parseIsoReq "contravention_date" contraStr
        if contraDt.toKey < cap570FloorCutoff.toKey then
          .error s!"contravention_date precedes {cap570FloorCutoff.toISO}"
        let cls ← match parseCleanlinessClass clsStr with
          | some c => .ok c
          | none => .error s!"Invalid cleanliness_offence_class: {clsStr}"
        if cls == .shopfrontObstruction && contraDt.toKey < cap570ObstructionCutoff.toKey then
          .error "shopfront_obstruction (Cap. 228 s. 4A) entered Cap. 570 on 2016-09-24 (Ord. No. 4 of 2016)"
        if cls == .unlawfulWasteDeposition && contraDt.toKey < cap570Ord23Cutoff.toKey then
          .error "unlawful_waste_deposition (Cap. 354 s. 16A) entered Cap. 570 on 2023-10-22 (Ord. No. 23 of 2023)"
        let stage ← match parseNoticeStage stageStr with
          | some s => .ok s
          | none => .error s!"Invalid notice_stage: {stageStr}"
        let notice? ← parseIsoOpt "notice_date" noticeStr
        let pay? ← parseIsoOpt "payment_date" payStr
        let holOpt ← parseDateListOpt "holiday_dates" holStr maxHolidayDatesBound
        let weathOpt ← parseDateListOpt "severe_weather_dates" weathStr maxWeatherDatesBound
        let post2023 := decide (contraDt.toKey ≥ cap570Ord23Cutoff.toKey)
        let regime := if post2023 then "cap570_ord23_2023_regime" else "cap570_pre_2023_1500_regime"
        let clsRef := match cls with
          | .individualCleanliness => ""
          | .shopfrontObstruction => " [Cap. 228 s. 4A]"
          | .unlawfulWasteDeposition => " [Cap. 354 s. 16A]"
        let suffix := if post2023 then ", Ord. No. 23 of 2023" else ""
        let (base, addPen, costs, total) := cap570EscalationTotals contraDt cls stage
        match stage with
        | .magistrateOrder =>
          if notice?.isSome || pay?.isSome || holOpt.isSome || weathOpt.isSome then
            .error "notice_date, payment_date, holiday_dates, and severe_weather_dates invalid for magistrate_order"
          .ok (renderReceiptJson {
            mode := mode
            regimeApplied := regime
            governingDate := govDt
            statutoryCitation := s!"Cap. 570 s. 9 (Magistrate order){clsRef}{suffix}"
            contraventionDate := some contraDt.toISO
            cleanlinessOffenceClass := some cls.toSlug
            noticeStage := some stage.toSlug
            baseFixedPenaltyCents := some base
            additionalPenaltyCents := some addPen
            courtCostsCents := some costs
            totalPayableCents := some total
          })
        | _ =>
          if pay?.isSome && notice?.isNone then
            .error "payment_date requires notice_date"
          match notice?, pay? with
          | some nd, some pd =>
            if nd.toKey < contraDt.toKey then .error "notice_date cannot precede contravention_date"
            if pd.toKey < nd.toKey then .error "payment_date cannot precede notice_date"
          | some nd, none =>
            if nd.toKey < contraDt.toKey then .error "notice_date cannot precede contravention_date"
          | none, _ => pure ()
          let statDays := if stage == .form1Initial then cap570Form1Days else cap570Form2Days
          let citation :=
            if stage == .form1Initial then s!"Cap. 570 s. 3 (Form 1){clsRef}{suffix}"
            else s!"Cap. 570 s. 6 (Form 2){clsRef}{suffix}"
          let (rawStr?, effStr?, steps?, wt?, tb?, rem?, ov?) ←
            match notice? with
            | some nd =>
              let rawDl := fromDayNum (toDayNum nd + statDays)
              let (effDl, steps) ← runRollover rawDl (holOpt.getD []) (weathOpt.getD [])
              let effNum := toDayNum effDl
              match pay? with
              | some pd =>
                let pdNum := toDayNum pd
                let wt := decide (pdNum ≤ effNum)
                .ok (some rawDl.toISO, some effDl.toISO, some steps, some wt, some (!wt),
                     some (if wt then effNum - pdNum else 0),
                     some (if wt then 0 else pdNum - effNum))
              | none =>
                .ok (some rawDl.toISO, some effDl.toISO, some steps, none, none, none, none)
            | none => .ok (none, none, none, none, none, none, none)
          .ok (renderReceiptJson {
            mode := mode
            regimeApplied := regime
            governingDate := govDt
            statutoryCitation := citation
            contraventionDate := some contraDt.toISO
            cleanlinessOffenceClass := some cls.toSlug
            noticeStage := some stage.toSlug
            noticeDate := notice?.map YMD.toISO
            paymentDate := pay?.map YMD.toISO
            statutoryDays := some statDays
            baseFixedPenaltyCents := some base
            additionalPenaltyCents := some addPen
            courtCostsCents := some costs
            totalPayableCents := some total
            rawDeadlineDate := rawStr?
            effectiveDeadlineDate := effStr?
            rolloverDays := steps?
            withinTime := wt?
            timeBarred := tb?
            daysRemaining := rem?
            daysOverdue := ov?
          })
    match res with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  else
    IO.eprintln "Usage: hk-rules cap227-magistrates-bars <22 positional args>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap227-magistrates-bars", runMsbCli)
]

end HKRules.Rules.Cap227.MagistratesSummaryBars
