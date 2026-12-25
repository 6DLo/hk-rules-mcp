/-
  HKRules.Rules.Cap237.TrafficPenalties
  Clean-room Lean 4.36.0 formalization of Hong Kong traffic fixed penalties (Cap. 237,
  Cap. 283C, Cap. 240 Sch. and L.N. 186 / L.N. 187 of 2025), driving-offence points
  (Cap. 375), probationary driving licences (Cap. 374B), and Cap. 1 s. 71(1) payment
  deadline rollover.

  Zero Mathlib, zero floating-point types, zero unproven axioms.
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap237.TrafficPenalties

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (
  toDayNum fromDayNum addDays isSundayDay isBlockedDay rolloverDayNum
  stamping_rollover_non_regressing_and_bounded
  stamping_rollover_lands_on_unblocked_day
  stamping_rollover_idempotent_unblocked
)

/-! ## Statutory Constants (`facts/cap237_240_375_traffic_penalties.json`) -/

def verifiedFrom : YMD := { year := 2018, month := 6, day := 1 }
def licenceIssueMinDate : YMD := { year := 2009, month := 2, day := 9 }
def newPenaltiesFrom : YMD := { year := 2026, month := 1, day := 1 }

def parkingCentsBefore : Cents := 32000
def parkingCentsFrom : Cents := 40000
def paymentDays : Nat := 21
def unpaidMinCostsCents : Cents := 8000
def unpaidMaxCostsCents : Cents := 150000

def pointsWindowMonths : Nat := 24
def disqualificationPoints : Nat := 15
def firstDisqualificationMonths : Nat := 3
def repeatDisqualificationMonths : Nat := 6
def compulsoryCoursePoints : Nat := 10
def courseDeductionPoints : Nat := 3
def seriousOffencePoints : Nat := 10

def probationaryBaseMonths : Nat := 12
def probationaryExtensionMonths : Nat := 6

def maxOffences : Nat := 100
def maxWeatherDates : Nat := 31
def maxSpeedOverLimit : Nat := 400

def ruleIdCap237 : String := "cap237.fixed_penalty"
def ruleIdCap240 : String := "cap240.fixed_penalty"
def ruleIdCap375 : String := "cap375.driving_offence_points"
def ruleIdCap374b : String := "cap374b.probationary_licence"

def fixedPenaltyLeanTheorems : List String := [
  "HKRules.Rules.Cap237.TrafficPenalties.amended_cap240_items_exact_50pct_hike",
  "HKRules.Rules.Cap237.TrafficPenalties.parking_penalty_25pct_hike_and_monotone",
  "HKRules.Rules.Cap237.TrafficPenalties.cap240_fixed_penalty_monotone_in_date",
  "HKRules.Rules.Cap237.TrafficPenalties.speeding_item_partition_and_points_monotone",
  "HKRules.Rules.Cap237.TrafficPenalties.fixed_penalty_unpaid_order_doubles_and_costs",
  "HKRules.Rules.Cap237.TrafficPenalties.probationary_class_consistent_with_points",
  "HKRules.Rules.Cap237.TrafficPenalties.last_day_to_pay_ge_21_and_unblocked_fixed",
  "HKRules.Rules.Cap237.TrafficPenalties.last_day_to_pay_rollover_non_regressing_and_unblocked"
]

def drivingPointsLeanTheorems : List String := [
  "HKRules.Rules.Cap237.TrafficPenalties.mergeSameAct_preserves_length_le",
  "HKRules.Rules.Cap237.TrafficPenalties.driving_points_same_act_max_and_count_le",
  "HKRules.Rules.Cap237.TrafficPenalties.driving_points_disqualification_and_duration",
  "HKRules.Rules.Cap237.TrafficPenalties.driving_points_deduction_bounded_by_3",
  "HKRules.Rules.Cap237.TrafficPenalties.driving_points_course_after_disqualification",
  "HKRules.Rules.Cap237.TrafficPenalties.last_day_of_period_24m_valid"
]

def probationaryLeanTheorems : List String := [
  "HKRules.Rules.Cap237.TrafficPenalties.probation_result_monotone_in_convictions",
  "HKRules.Rules.Cap237.TrafficPenalties.probation_fixed_penalty_exclusion_conservative",
  "HKRules.Rules.Cap237.TrafficPenalties.probation_months_exact_values"
]

/-! ## Calendar Helpers -/

def addMonthsYM (y m delta : Nat) : Nat × Nat :=
  let idx := y * 12 + (m - 1) + delta
  (idx / 12, idx % 12 + 1)

/-- Last day of a period of `months` calendar months starting on `start` (inclusive). -/
def lastDayOfMonths (start : YMD) (months : Nat) : YMD :=
  let (y, m) := addMonthsYM start.year start.month months
  let len := daysInMonth y m
  if start.day ≤ len then
    fromDayNum (toDayNum { year := y, month := m, day := start.day } - 1)
  else
    { year := y, month := m, day := len }

def moveOnDayNum (closed : List Nat) (raw : Nat) : Nat :=
  match rolloverDayNum closed [] (2 * closed.length + 2) raw with
  | some (eff, _) => eff
  | none => raw

def lastDayToPay (closed : List Nat) (start : YMD) : YMD :=
  fromDayNum (moveOnDayNum closed (toDayNum (addDays start paymentDays)))

private theorem daysInMonth_pos (y m : Nat) (hm1 : 1 ≤ m) (hm2 : m ≤ 12) :
    1 ≤ daysInMonth y m := by
  have hm :
      m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
      m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by omega
  rcases hm with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
    first | decide | (unfold daysInMonth; cases isLeapYear y <;> decide)

/-! ## Mode 1: Fixed Penalties (Cap. 237, Cap. 283C, Cap. 240) -/

inductive ProbationClass where
  | none
  | minor
  | serious
  deriving Repr, DecidableEq

def ProbationClass.toSlug : ProbationClass → String
  | .none => "none"
  | .minor => "minor"
  | .serious => "serious"

inductive TrafficItem where
  | parking
  | housingEstateParking
  | c1 | c2 | c2A | c2B | c3 | c4 | c5 | c6 | c7 | c8 | c9 | c9A
  | c10 | c11 | c12 | c13 | c14 | c15 | c16 | c17 | c18 | c18A | c19
  | c20 | c21 | c22 | c22A | c23 | c24 | c25 | c26 | c27 | c28 | c29
  | c30 | c31 | c32 | c33 | c33A | c33B | c34 | c35 | c36 | c37 | c38 | c39
  | c40 | c41 | c42 | c43 | c44 | c45 | c45A | c46 | c47 | c48 | c49
  | c50 | c51 | c52 | c53 | c54 | c55 | c55A | c55B | c56 | c58 | c59
  | c60 | c61 | c62
  deriving Repr, DecidableEq

def TrafficItem.isParking : TrafficItem → Bool
  | .parking => true
  | .housingEstateParking => true
  | _ => false

def TrafficItem.toSlug : TrafficItem → String
  | .parking => "parking"
  | .housingEstateParking => "housing_estate_parking"
  | .c1 => "1" | .c2 => "2" | .c2A => "2A" | .c2B => "2B"
  | .c3 => "3" | .c4 => "4" | .c5 => "5" | .c6 => "6"
  | .c7 => "7" | .c8 => "8" | .c9 => "9" | .c9A => "9A"
  | .c10 => "10" | .c11 => "11" | .c12 => "12" | .c13 => "13"
  | .c14 => "14" | .c15 => "15" | .c16 => "16" | .c17 => "17"
  | .c18 => "18" | .c18A => "18A" | .c19 => "19" | .c20 => "20"
  | .c21 => "21" | .c22 => "22" | .c22A => "22A" | .c23 => "23"
  | .c24 => "24" | .c25 => "25" | .c26 => "26" | .c27 => "27"
  | .c28 => "28" | .c29 => "29" | .c30 => "30" | .c31 => "31"
  | .c32 => "32" | .c33 => "33" | .c33A => "33A" | .c33B => "33B"
  | .c34 => "34" | .c35 => "35" | .c36 => "36" | .c37 => "37"
  | .c38 => "38" | .c39 => "39" | .c40 => "40" | .c41 => "41"
  | .c42 => "42" | .c43 => "43" | .c44 => "44" | .c45 => "45"
  | .c45A => "45A" | .c46 => "46" | .c47 => "47" | .c48 => "48"
  | .c49 => "49" | .c50 => "50" | .c51 => "51" | .c52 => "52"
  | .c53 => "53" | .c54 => "54" | .c55 => "55" | .c55A => "55A"
  | .c55B => "55B" | .c56 => "56" | .c58 => "58" | .c59 => "59"
  | .c60 => "60" | .c61 => "61" | .c62 => "62"

def parseTrafficItem (s : String) : Option TrafficItem :=
  match s with
  | "parking" => some .parking
  | "housing_estate_parking" => some .housingEstateParking
  | "1" => some .c1 | "2" => some .c2 | "2A" => some .c2A | "2B" => some .c2B
  | "3" => some .c3 | "4" => some .c4 | "5" => some .c5 | "6" => some .c6
  | "7" => some .c7 | "8" => some .c8 | "9" => some .c9 | "9A" => some .c9A
  | "10" => some .c10 | "11" => some .c11 | "12" => some .c12 | "13" => some .c13
  | "14" => some .c14 | "15" => some .c15 | "16" => some .c16 | "17" => some .c17
  | "18" => some .c18 | "18A" => some .c18A | "19" => some .c19 | "20" => some .c20
  | "21" => some .c21 | "22" => some .c22 | "22A" => some .c22A | "23" => some .c23
  | "24" => some .c24 | "25" => some .c25 | "26" => some .c26 | "27" => some .c27
  | "28" => some .c28 | "29" => some .c29 | "30" => some .c30 | "31" => some .c31
  | "32" => some .c32 | "33" => some .c33 | "33A" => some .c33A | "33B" => some .c33B
  | "34" => some .c34 | "35" => some .c35 | "36" => some .c36 | "37" => some .c37
  | "38" => some .c38 | "39" => some .c39 | "40" => some .c40 | "41" => some .c41
  | "42" => some .c42 | "43" => some .c43 | "44" => some .c44 | "45" => some .c45
  | "45A" => some .c45A | "46" => some .c46 | "47" => some .c47 | "48" => some .c48
  | "49" => some .c49 | "50" => some .c50 | "51" => some .c51 | "52" => some .c52
  | "53" => some .c53 | "54" => some .c54 | "55" => some .c55 | "55A" => some .c55A
  | "55B" => some .c55B | "56" => some .c56 | "58" => some .c58 | "59" => some .c59
  | "60" => some .c60 | "61" => some .c61 | "62" => some .c62
  | _ => none

/-- The 19 Cap. 240 Schedule items increased by 50% under L.N. 187 of 2025. -/
def TrafficItem.isAmendedCap240 : TrafficItem → Bool
  | .c1 | .c2 | .c2A | .c2B | .c6 | .c9 | .c9A | .c10 | .c12 | .c13
  | .c14 | .c16 | .c17 | .c18 | .c18A | .c20 | .c26 | .c27 | .c48 => true
  | _ => false

def TrafficItem.centsBefore : TrafficItem → Cents
  | .parking | .housingEstateParking => parkingCentsBefore
  | .c1 | .c3 | .c4 | .c5 | .c7 | .c9A | .c15 | .c19
  | .c21 | .c22 | .c22A | .c28 | .c30 | .c31 | .c32 | .c33
  | .c34 | .c37 | .c38 | .c40 | .c41 | .c42 | .c43 | .c44
  | .c45 | .c45A | .c46 | .c47 | .c49 | .c50 | .c51 | .c52 => 32000
  | .c9 | .c18 | .c20 | .c48 => 40000
  | .c2 | .c6 | .c8 | .c10 | .c11 | .c13 | .c16 | .c17 | .c18A
  | .c23 | .c25 | .c26 | .c27 | .c33A | .c33B | .c35 | .c36
  | .c56 | .c58 | .c59 | .c60 | .c61 | .c62 => 45000
  | .c12 => 56000
  | .c2A | .c14 => 60000
  | .c2B | .c24 | .c29 => 100000
  | .c39 | .c53 | .c54 | .c55 | .c55A | .c55B => 23000

def TrafficItem.centsFrom : TrafficItem → Cents
  | .parking | .housingEstateParking => parkingCentsFrom
  | .c1 | .c9A => 48000
  | .c2 | .c6 | .c10 | .c13 | .c16 | .c17 | .c18A | .c26 | .c27 => 67500
  | .c2A | .c14 => 90000
  | .c2B => 150000
  | .c9 | .c18 | .c20 | .c48 => 60000
  | .c12 => 84000
  | other => other.centsBefore

def TrafficItem.points : TrafficItem → Nat
  | .c2 | .c10 | .c16 | .c17 => 3
  | .c2A | .c14 => 5
  | .c2B => 10
  | _ => 0

def TrafficItem.isMinorWithoutPoints : TrafficItem → Bool
  | .c33A | .c33B | .c56 => true
  | _ => false

def TrafficItem.probationaryClass (item : TrafficItem) : ProbationClass :=
  let pts := item.points
  if pts ≥ seriousOffencePoints then .serious
  else if pts > 0 || item.isMinorWithoutPoints then .minor
  else .none

def TrafficItem.section : TrafficItem → String
  | .parking => "Cap. 237 s. 13"
  | .housingEstateParking => "Cap. 283C s. 6 and Cap. 237 s. 13"
  | other => s!"Cap. 240 Sch. item {other.toSlug}"

def TrafficItem.unpaidSection : TrafficItem → String
  | .parking => "Cap. 237 ss. 16(2) and 22(2)(a)"
  | .housingEstateParking => "Cap. 283C ss. 11(2) and 20(2)(a)"
  | _ => "Cap. 240 s. 3A(1)"

def speedingItem (overKmh : Nat) : TrafficItem :=
  if overKmh > 45 then .c2B
  else if overKmh > 30 then .c2A
  else if overKmh > 15 then .c2
  else .c1

def fixedPenaltyCents (item : TrafficItem) (contraventionDate : YMD) : Cents :=
  if contraventionDate.toKey ≥ newPenaltiesFrom.toKey then item.centsFrom else item.centsBefore

def unpaidOrderPenaltyCents (amount : Cents) : Cents :=
  2 * amount

def unpaidCostsCompulsory (item : TrafficItem) : Bool :=
  !item.isParking

/-! ## Mode 1 Theorems -/

theorem amended_cap240_items_exact_50pct_hike (item : TrafficItem) :
    item.isParking = false →
      (item.isAmendedCap240 = true → item.centsFrom * 2 = item.centsBefore * 3) ∧
      (item.isAmendedCap240 = false → item.centsFrom = item.centsBefore) := by
  intro hNotPark
  cases item <;> simp [TrafficItem.isParking] at hNotPark <;> decide

theorem parking_penalty_25pct_hike_and_monotone (p : TrafficItem) (d1 d2 : YMD) :
    p.isParking = true →
      parkingCentsFrom * 4 = parkingCentsBefore * 5 ∧
      (d1.toKey < newPenaltiesFrom.toKey → fixedPenaltyCents p d1 = parkingCentsBefore) ∧
      (newPenaltiesFrom.toKey ≤ d1.toKey → fixedPenaltyCents p d1 = parkingCentsFrom) ∧
      (d1.toKey ≤ d2.toKey → fixedPenaltyCents p d1 ≤ fixedPenaltyCents p d2) := by
  intro hPark
  cases p <;> simp [TrafficItem.isParking] at hPark
  all_goals
    refine ⟨by decide, ?_, ?_, ?_⟩
    · intro hLt
      unfold fixedPenaltyCents
      have hNot : ¬(d1.toKey ≥ newPenaltiesFrom.toKey) := by omega
      simp [hNot, TrafficItem.centsBefore]
    · intro hGe
      unfold fixedPenaltyCents
      simp [hGe, TrafficItem.centsFrom]
    · intro hOrd
      unfold fixedPenaltyCents
      by_cases h1 : d1.toKey ≥ newPenaltiesFrom.toKey
      · have h2 : d2.toKey ≥ newPenaltiesFrom.toKey := by omega
        simp [h1, h2]
      · by_cases h2 : d2.toKey ≥ newPenaltiesFrom.toKey
        · simp [h1, h2, TrafficItem.centsBefore, TrafficItem.centsFrom, parkingCentsBefore, parkingCentsFrom]
        · simp [h1, h2]

theorem cap240_fixed_penalty_monotone_in_date (item : TrafficItem) (d1 d2 : YMD) :
    d1.toKey ≤ d2.toKey → fixedPenaltyCents item d1 ≤ fixedPenaltyCents item d2 := by
  intro hOrd
  have hLe : item.centsBefore ≤ item.centsFrom := by cases item <;> decide
  unfold fixedPenaltyCents
  by_cases h1 : d1.toKey ≥ newPenaltiesFrom.toKey
  · have h2 : d2.toKey ≥ newPenaltiesFrom.toKey := by omega
    simp [h1, h2]
  · by_cases h2 : d2.toKey ≥ newPenaltiesFrom.toKey
    · simp [h1, h2, hLe]
    · simp [h1, h2]

theorem speeding_item_partition_and_points_monotone (over1 over2 : Nat) :
    (over1 ≤ 15 → speedingItem over1 = .c1) ∧
    (16 ≤ over1 ∧ over1 ≤ 30 → speedingItem over1 = .c2) ∧
    (31 ≤ over1 ∧ over1 ≤ 45 → speedingItem over1 = .c2A) ∧
    (46 ≤ over1 → speedingItem over1 = .c2B) ∧
    (over1 ≤ over2 → (speedingItem over1).points ≤ (speedingItem over2).points) := by
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · intro h
    simp [speedingItem, show ¬(over1 > 45) by omega, show ¬(over1 > 30) by omega, show ¬(over1 > 15) by omega]
  · intro ⟨h1, h2⟩
    simp [speedingItem, show ¬(over1 > 45) by omega, show ¬(over1 > 30) by omega, show over1 > 15 by omega]
  · intro ⟨h1, h2⟩
    simp [speedingItem, show ¬(over1 > 45) by omega, show over1 > 30 by omega]
  · intro h
    simp [speedingItem, show over1 > 45 by omega]
  · intro hOrd
    unfold speedingItem
    by_cases h1a : over1 > 45
    · have h2a : over2 > 45 := by omega
      simp [h1a, h2a]
    · by_cases h1b : over1 > 30
      · by_cases h2a : over2 > 45
        · simp [h1a, h1b, h2a]; decide
        · have h2b : over2 > 30 := by omega
          simp [h1a, h1b, h2a, h2b]
      · by_cases h1c : over1 > 15
        · by_cases h2a : over2 > 45
          · simp [h1a, h1b, h1c, h2a]; decide
          · by_cases h2b : over2 > 30
            · simp [h1a, h1b, h1c, h2a, h2b]; decide
            · have h2c : over2 > 15 := by omega
              simp [h1a, h1b, h1c, h2a, h2b, h2c]
        · simp [h1a, h1b, h1c]
          by_cases h2a : over2 > 45
          · simp [h2a]; decide
          · by_cases h2b : over2 > 30
            · simp [h2a, h2b]; decide
            · by_cases h2c : over2 > 15
              · simp [h2a, h2b, h2c]; decide
              · simp [h2a, h2b, h2c]

theorem fixed_penalty_unpaid_order_doubles_and_costs (item : TrafficItem) (d : YMD) :
    unpaidOrderPenaltyCents (fixedPenaltyCents item d) = 2 * fixedPenaltyCents item d ∧
    unpaidCostsCompulsory item = !item.isParking ∧
    unpaidMinCostsCents < unpaidMaxCostsCents := by
  exact ⟨rfl, rfl, by decide⟩

theorem probationary_class_consistent_with_points (item : TrafficItem) :
    (item.probationaryClass = .serious ↔ item.points ≥ seriousOffencePoints) ∧
    (item.probationaryClass = .minor ↔
      item.points < seriousOffencePoints ∧ (item.points > 0 ∨ item.isMinorWithoutPoints = true)) := by
  cases item <;> decide

theorem last_day_to_pay_ge_21_and_unblocked_fixed (closed : List Nat) (start : YMD)
    (hUnblocked : isBlockedDay closed [] (toDayNum (addDays start paymentDays)) = false) :
    toDayNum (addDays start paymentDays) ≤ moveOnDayNum closed (toDayNum (addDays start paymentDays)) ∧
    lastDayToPay closed start = fromDayNum (toDayNum (addDays start paymentDays)) := by
  have hFix : moveOnDayNum closed (toDayNum (addDays start paymentDays)) = toDayNum (addDays start paymentDays) := by
    unfold moveOnDayNum
    rw [stamping_rollover_idempotent_unblocked closed [] (2 * closed.length + 2)
      (toDayNum (addDays start paymentDays)) hUnblocked]
  refine ⟨by rw [hFix]; exact Nat.le_refl _, ?_⟩
  unfold lastDayToPay
  rw [hFix]

theorem last_day_to_pay_rollover_non_regressing_and_unblocked
    (closed : List Nat) (raw eff steps : Nat)
    (hRoll : rolloverDayNum closed [] (2 * closed.length + 2) raw = some (eff, steps)) :
    raw ≤ eff ∧
    isSundayDay eff = false ∧
    closed.contains eff = false := by
  have h1 := stamping_rollover_non_regressing_and_bounded closed [] (2 * closed.length + 2) raw eff steps hRoll
  have h2 := stamping_rollover_lands_on_unblocked_day closed [] (2 * closed.length + 2) raw eff steps hRoll
  exact ⟨h1.2.1, h2.2.1, h2.2.2.1⟩

/-! ## Mode 2: Driving-Offence Points (Cap. 375) -/

structure OffenceRow where
  date : YMD
  points : Nat
  courtOrderedCourse : Bool
  deriving Repr, DecidableEq

def offenceLt (a b : OffenceRow) : Bool :=
  if a.date.toKey ≠ b.date.toKey then decide (a.date.toKey < b.date.toKey)
  else if a.points ≠ b.points then decide (a.points < b.points)
  else !a.courtOrderedCourse && b.courtOrderedCourse

def insertOffence (row : OffenceRow) : List OffenceRow → List OffenceRow
  | [] => [row]
  | hd :: tl => if offenceLt hd row then hd :: insertOffence row tl else row :: hd :: tl

def sortOffences (rows : List OffenceRow) : List OffenceRow :=
  rows.foldr insertOffence []

/-- Keep only the highest-point offence for each `act` number (Cap. 375 s. 8A). -/
def mergeSameAct (acc : List (Nat × OffenceRow)) (act : Nat) (row : OffenceRow) :
    Except String (List (Nat × OffenceRow)) :=
  match acc with
  | [] => .ok [(act, row)]
  | (a, prev) :: tl =>
    if a == act then
      if prev.date != row.date || prev.courtOrderedCourse != row.courtOrderedCourse then
        .error "Offences with the same act number must have the same date and court_ordered_course."
      else
        let best := if row.points > prev.points then row else prev
        .ok ((a, best) :: tl)
    else
      match mergeSameAct tl act row with
      | .error e => .error e
      | .ok rest => .ok ((a, prev) :: rest)

def maxPointsForFirst (offences : List OffenceRow) (first : YMD)
    (course? : Option YMD) (deduction : Nat) : Nat × YMD × YMD :=
  let endDay := lastDayOfMonths first pointsWindowMonths
  let inside := offences.filter (fun r => first.toKey ≤ r.date.toKey && r.date.toKey ≤ endDay.toKey)
  let rawTotal := inside.foldl (fun acc r => acc + r.points) 0
  let total :=
    match course? with
    | some c => if first.toKey ≤ c.toKey then rawTotal - deduction else rawTotal
    | none => rawTotal
  let lastDt :=
    match inside.getLast? with
    | some r => r.date
    | none => first
  (total, first, lastDt)

def mostPoints (offences : List OffenceRow) (course? : Option YMD) (deduction : Nat) :
    Option (Nat × YMD × YMD) :=
  offences.foldl
    (fun best row =>
      let cand := maxPointsForFirst offences row.date course? deduction
      match best with
      | none => some cand
      | some prev => if cand.1 > prev.1 then some cand else some prev)
    none

def courseNeeded (offences : List OffenceRow) : Bool :=
  match mostPoints offences none 0 with
  | some (total, _, _) => decide (total ≥ compulsoryCoursePoints)
  | none => false

def laterYmd (a b : Option YMD) : Option YMD :=
  match a, b with
  | none, y => y
  | x, none => x
  | some da, some db => some (if db.toKey > da.toKey then db else da)

def isDisqualified (total : Nat) : Bool :=
  decide (total ≥ disqualificationPoints)

def disqualificationMonths (previous : Bool) : Nat :=
  if previous then repeatDisqualificationMonths else firstDisqualificationMonths

def pointsLeftBeforeDisq (total : Nat) : Nat :=
  disqualificationPoints - total

structure PointsResult where
  mostPointsWithin2Years : Nat
  periodFirstOffence : YMD
  periodLastOffence : YMD
  offencesCounted : Nat
  liableToDisqualification : Bool
  disqualificationMonths? : Option Nat
  pointsLeft? : Option Nat
  compulsoryCourse : Bool
  hasScopeNote : Bool
  deriving Repr, DecidableEq

def evalDrivingPoints (sortedRows : List OffenceRow) (previous : Bool)
    (course? completed? : Option YMD) : Option PointsResult :=
  match mostPoints sortedRows course? courseDeductionPoints, mostPoints sortedRows none 0 with
  | some (total, first, last), some (rawTotal, _, _) =>
    let liable := isDisqualified total
    let rawLiable := isDisqualified rawTotal
    let deductionFlips := course?.isSome && (rawLiable != liable)
    let countable := sortedRows.filter (fun r => !r.courtOrderedCourse)
    let lastCourse := laterYmd course? completed?
    let later :=
      match lastCourse with
      | none => countable
      | some c => countable.filter (fun r => r.date.toKey ≥ c.toKey)
    let mustAttend := courseNeeded later
    let courseFlips := courseNeeded countable != mustAttend
    some {
      mostPointsWithin2Years := total
      periodFirstOffence := first
      periodLastOffence := last
      offencesCounted := sortedRows.length
      liableToDisqualification := liable
      disqualificationMonths? := if liable then some (disqualificationMonths previous) else none
      pointsLeft? := if liable then none else some (pointsLeftBeforeDisq total)
      compulsoryCourse := mustAttend
      hasScopeNote := deductionFlips || courseFlips
    }
  | _, _ => none

/-! ## Mode 2 Theorems -/

theorem mergeSameAct_preserves_length_le (acc : List (Nat × OffenceRow)) (act : Nat)
    (row : OffenceRow) (out : List (Nat × OffenceRow))
    (hOk : mergeSameAct acc act row = .ok out) :
    out.length ≤ acc.length + 1 := by
  induction acc generalizing out with
  | nil =>
    simp [mergeSameAct] at hOk
    subst hOk
    simp
  | cons hd tl ih =>
    rcases hd with ⟨a, prev⟩
    unfold mergeSameAct at hOk
    by_cases hEq : (a == act) = true
    · simp only [hEq, ↓reduceIte] at hOk
      by_cases hBad : (prev.date != row.date || prev.courtOrderedCourse != row.courtOrderedCourse) = true
      · simp [hBad] at hOk
      · simp only [hBad, Bool.false_eq_true, ↓reduceIte, Except.ok.injEq] at hOk
        subst hOk
        simp
    · simp only [hEq, Bool.false_eq_true, ↓reduceIte] at hOk
      cases hRec : mergeSameAct tl act row with
      | error e => simp [hRec] at hOk
      | ok rest =>
        simp [hRec] at hOk
        subst hOk
        have hSub := ih rest hRec
        simp only [List.length_cons]
        omega

theorem driving_points_same_act_max_and_count_le (prev row : OffenceRow) (act : Nat)
    (hDate : prev.date = row.date) (hOrd : prev.courtOrderedCourse = row.courtOrderedCourse) :
    ∃ out, mergeSameAct [(act, prev)] act row = .ok out ∧
      out.length = 1 ∧
      ∀ p, out = [(act, p)] → p.points = Nat.max prev.points row.points := by
  refine ⟨[(act, if row.points > prev.points then row else prev)], ?_, rfl, ?_⟩
  · simp [mergeSameAct, hDate, hOrd]
  · intro p hEq
    simp only [List.cons.injEq, Prod.mk.injEq, and_true, true_and] at hEq
    subst hEq
    by_cases hGt : row.points > prev.points
    · simp only [hGt, ↓reduceIte]; exact (Nat.max_eq_right (Nat.le_of_lt hGt)).symm
    · simp only [hGt, ↓reduceIte]; exact (Nat.max_eq_left (Nat.le_of_not_lt hGt)).symm

theorem driving_points_disqualification_and_duration (total : Nat) (previous : Bool) :
    (isDisqualified total = true ↔ total ≥ disqualificationPoints) ∧
    (disqualificationMonths previous = if previous then 6 else 3) ∧
    (disqualificationMonths false < disqualificationMonths true) ∧
    (total < disqualificationPoints → total + pointsLeftBeforeDisq total = disqualificationPoints) := by
  refine ⟨?_, ?_, by decide, ?_⟩
  · unfold isDisqualified
    exact ⟨of_decide_eq_true, decide_eq_true⟩
  · cases previous <;> decide
  · intro hLt
    unfold disqualificationPoints at hLt
    unfold pointsLeftBeforeDisq disqualificationPoints
    omega

theorem driving_points_deduction_bounded_by_3 (offences : List OffenceRow) (first : YMD)
    (course? : Option YMD) :
    let ded := (maxPointsForFirst offences first course? courseDeductionPoints).1
    let raw := (maxPointsForFirst offences first none 0).1
    ded ≤ raw ∧ raw ≤ ded + courseDeductionPoints := by
  dsimp [maxPointsForFirst]
  cases course? with
  | none =>
    simp [courseDeductionPoints]
  | some c =>
    by_cases h : first.toKey ≤ c.toKey
    · simp only [h, ↓reduceIte, courseDeductionPoints]
      omega
    · simp only [h, ↓reduceIte, courseDeductionPoints]
      omega

theorem driving_points_course_after_disqualification (total : Nat) :
    isDisqualified total = true → total ≥ compulsoryCoursePoints := by
  intro h
  have hGe : total ≥ disqualificationPoints := of_decide_eq_true h
  unfold disqualificationPoints at hGe
  unfold compulsoryCoursePoints
  omega

private theorem era_year_bounds (doe yoe : Nat) (h : doe < 146097)
    (hy : (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365 = yoe) :
    yoe ≤ 399 ∧ 365 * yoe + yoe / 4 - yoe / 100 ≤ doe ∧ doe - (365 * yoe + yoe / 4 - yoe / 100) ≤ 365 ∧
      (doe - (365 * yoe + yoe / 4 - yoe / 100) = 365 → yoe % 4 = 3 ∧ (yoe % 100 ≠ 99 ∨ yoe = 399)) := by
  by_cases hLast : doe = 146096
  · subst hLast
    subst hy
    decide
  · have hf : doe / 146096 = 0 := by omega
    rw [hf] at hy
    obtain ⟨q, hq⟩ : ∃ q, doe / 1460 = q := ⟨_, rfl⟩
    obtain ⟨c, hc⟩ : ∃ c, doe / 36524 = c := ⟨_, rfl⟩
    rw [hq, hc] at hy
    have hk : yoe + 1 = 4 * q ∨ yoe = 4 * q ∨ yoe = 4 * q + 1 ∨ yoe = 4 * q + 2 ∨ yoe = 4 * q + 3 := by omega
    have hC : yoe / 100 = c := by omega
    have hQ : yoe / 4 = q ∨ yoe / 4 + 1 = q := by omega
    rw [hC]
    rcases hk with hk | hk | hk | hk | hk <;>
      exact ⟨by omega, by omega, by omega, fun h365 => ⟨by omega, by omega⟩⟩

private theorem fromDayNum_valid (z : Nat) :
    let d := fromDayNum z
    1 ≤ d.month ∧ d.month ≤ 12 ∧ 1 ≤ d.day ∧ d.day ≤ daysInMonth d.year d.month := by
  obtain ⟨era, hEra⟩ : ∃ era, z / 146097 = era := ⟨_, rfl⟩
  obtain ⟨doe, hDoe⟩ : ∃ doe, z - era * 146097 = doe := ⟨_, rfl⟩
  obtain ⟨yoe, hYoe⟩ : ∃ yoe, (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365 = yoe := ⟨_, rfl⟩
  obtain ⟨h1, h2, h3, h4⟩ := era_year_bounds doe yoe (by omega) hYoe
  obtain ⟨doy, hDoy⟩ : ∃ doy, doe - (365 * yoe + yoe / 4 - yoe / 100) = doy := ⟨_, rfl⟩
  rw [hDoy] at h3 h4
  obtain ⟨mp, hEq⟩ : ∃ mp, (5 * doy + 2) / 153 = mp := ⟨_, rfl⟩
  have hMp : mp ≤ 11 := by omega
  dsimp only
  unfold fromDayNum
  simp only [hEra, hDoe, hYoe, hDoy, hEq]
  have hc : mp = 0 ∨ mp = 1 ∨ mp = 2 ∨ mp = 3 ∨ mp = 4 ∨ mp = 5 ∨
            mp = 6 ∨ mp = 7 ∨ mp = 8 ∨ mp = 9 ∨ mp = 10 ∨ mp = 11 := by omega
  rcases hc with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
  case inr.inr.inr.inr.inr.inr.inr.inr.inr.inr.inr =>
    have hFeb : daysInMonth (yoe + era * 400 + 1) 2 = if isLeapYear (yoe + era * 400 + 1) then 29 else 28 := rfl
    simp only [show ¬(11 < 10) by omega, ite_false, show 11 - 9 = 2 by omega, show (2 : Nat) ≤ 2 by decide, ite_true, hFeb]
    refine ⟨by omega, by omega, by omega, ?_⟩
    by_cases h365 : doy = 365
    · have hl : isLeapYear (yoe + era * 400 + 1) = true := by
        have := h4 h365
        simp only [isLeapYear, Bool.or_eq_true, Bool.and_eq_true, beq_iff_eq, bne_iff_ne, ne_eq]
        clear h4 hFeb hEq h365
        omega
      rw [hl]
      simp only [ite_true]
      omega
    · split <;> omega
  all_goals
    simp [daysInMonth]
    omega

theorem last_day_of_period_24m_valid (d : YMD) :
    let endD := lastDayOfMonths d pointsWindowMonths
    1 ≤ endD.month ∧ endD.month ≤ 12 ∧ 1 ≤ endD.day ∧ endD.day ≤ daysInMonth endD.year endD.month := by
  dsimp only [lastDayOfMonths]
  obtain ⟨ym, hYm⟩ : ∃ ym, addMonthsYM d.year d.month pointsWindowMonths = ym := ⟨_, rfl⟩
  rw [hYm]
  have hym1 : 1 ≤ ym.2 := by
    have : ym = addMonthsYM d.year d.month pointsWindowMonths := hYm.symm
    subst this
    unfold addMonthsYM
    dsimp only
    omega
  have hym2 : ym.2 ≤ 12 := by
    have : ym = addMonthsYM d.year d.month pointsWindowMonths := hYm.symm
    subst this
    unfold addMonthsYM
    dsimp only
    omega
  by_cases hLe : d.day ≤ daysInMonth ym.1 ym.2
  · simp only [hLe, ↓reduceIte]
    exact fromDayNum_valid (toDayNum { year := ym.1, month := ym.2, day := d.day } - 1)
  · simp only [hLe, ↓reduceIte]
    exact ⟨hym1, hym2, daysInMonth_pos ym.1 ym.2 hym1 hym2, Nat.le_refl _⟩

/-! ## Mode 3: Probationary Licences (Cap. 374B) -/

inductive ProbationResult where
  | noChange
  | extended6Months
  | probationaryLicenceCancelled
  | fullLicenceCancelled
  | fullLicenceCancelledReissuePossible
  deriving Repr, DecidableEq

def ProbationResult.toSlug : ProbationResult → String
  | .noChange => "no_change"
  | .extended6Months => "extended_6_months"
  | .probationaryLicenceCancelled => "probationary_licence_cancelled"
  | .fullLicenceCancelled => "full_licence_cancelled"
  | .fullLicenceCancelledReissuePossible => "full_licence_cancelled_reissue_possible"

def ProbationResult.section : ProbationResult → String
  | .noChange => "Cap. 374B reg. 12F"
  | .extended6Months => "Cap. 374B reg. 12F(2)(b)"
  | .probationaryLicenceCancelled => "Cap. 374B reg. 12I"
  | .fullLicenceCancelled => "Cap. 374B reg. 12L"
  | .fullLicenceCancelledReissuePossible => "Cap. 374B regs. 12L and 12M"

def ProbationResult.severity : ProbationResult → Nat
  | .noChange => 0
  | .extended6Months => 1
  | .fullLicenceCancelledReissuePossible => 1
  | .probationaryLicenceCancelled => 2
  | .fullLicenceCancelled => 2

def ProbationResult.isCancelled : ProbationResult → Bool
  | .probationaryLicenceCancelled | .fullLicenceCancelled | .fullLicenceCancelledReissuePossible => true
  | _ => false

def ProbationResult.isExtended : ProbationResult → Bool
  | .extended6Months | .fullLicenceCancelledReissuePossible => true
  | _ => false

def evalProbationResult (minor serious : Nat) (full : Bool) : ProbationResult :=
  if serious > 0 || minor > 1 then
    if full then .fullLicenceCancelled else .probationaryLicenceCancelled
  else if minor > 0 then
    if full then .fullLicenceCancelledReissuePossible else .extended6Months
  else
    .noChange

def probationMonths? (res : ProbationResult) : Option Nat :=
  let base := probationaryBaseMonths + if res.isExtended then probationaryExtensionMonths else 0
  if !res.isCancelled || res.isExtended then some base else none

/-! ## Mode 3 Theorems -/

theorem probation_result_monotone_in_convictions (m1 m2 s1 s2 : Nat) (full : Bool) :
    m1 ≤ m2 → s1 ≤ s2 →
      (evalProbationResult m1 s1 full).severity ≤ (evalProbationResult m2 s2 full).severity := by
  intro hm hs
  unfold evalProbationResult
  by_cases h1 : (s1 > 0 || m1 > 1) = true
  · have h2 : (s2 > 0 || m2 > 1) = true := by
      simp only [Bool.or_eq_true, decide_eq_true_eq] at h1 ⊢
      omega
    simp [h1, h2]
  · by_cases h2 : (s2 > 0 || m2 > 1) = true
    · simp only [h1, h2, Bool.false_eq_true, ↓reduceIte]
      cases full <;> by_cases hm1 : m1 > 0 <;> simp [hm1, ProbationResult.severity]
    · simp only [h1, h2, Bool.false_eq_true, ↓reduceIte]
      by_cases hm1 : m1 > 0
      · have hm2 : m2 > 0 := by omega
        simp [hm1, hm2]
      · simp only [hm1, ↓reduceIte]
        cases full <;> by_cases hm2 : m2 > 0 <;> simp [hm2, ProbationResult.severity]

theorem probation_fixed_penalty_exclusion_conservative
    (minor serious minorPaid seriousPaid : Nat) (full : Bool) :
    (evalProbationResult minor serious full).severity ≤
      (evalProbationResult (minor + minorPaid) (serious + seriousPaid) full).severity := by
  exact probation_result_monotone_in_convictions minor (minor + minorPaid) serious (serious + seriousPaid) full
    (Nat.le_add_right minor minorPaid) (Nat.le_add_right serious seriousPaid)

theorem probation_months_exact_values (res : ProbationResult) :
    (res = .noChange → probationMonths? res = some 12) ∧
    (res = .extended6Months ∨ res = .fullLicenceCancelledReissuePossible → probationMonths? res = some 18) ∧
    (res = .probationaryLicenceCancelled ∨ res = .fullLicenceCancelled → probationMonths? res = none) := by
  cases res <;> decide

/-! ## CLI JSON Formatting & Strict Input Parsing -/

private def isAsciiDigits (s : String) : Bool :=
  !s.isEmpty && s.toList.all (fun c => '0' ≤ c && c ≤ '9')

private def parseNatBounded (label : String) (s : String) (minVal maxVal : Nat) : Except String Nat :=
  if !isAsciiDigits s then
    .error s!"Invalid integer for {label}: {s}"
  else
    match s.toNat? with
    | none => .error s!"Invalid integer for {label}: {s}"
    | some n =>
      if n < minVal || n > maxVal then
        .error s!"{label} out of range [{minVal}, {maxVal}]: {n}"
      else
        .ok n

private def parseFlag (label : String) (s : String) : Except String Bool :=
  match s with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"Invalid boolean flag for {label}: {s}"

private def parseIsoStrict (label : String) (s : String) (earliest : YMD) : Except String YMD :=
  match parseISO s with
  | none => .error s!"Invalid YYYY-MM-DD for {label}: {s}"
  | some d =>
    if d.toISO != s then .error s!"{label} must use YYYY-MM-DD."
    else if d.toKey < earliest.toKey then .error s!"{label} must not be before {earliest.toISO}."
    else .ok d

private def parseIsoList (label : String) (s : String) (earliest : YMD) (maxLen : Nat) :
    Except String (List YMD) := do
  if s == "none" then return []
  let parts := s.splitOn ","
  if parts.length > maxLen then
    .error s!"{label} must contain at most {maxLen} dates."
  let mut acc : List YMD := []
  for p in parts do
    let d ← parseIsoStrict label p earliest
    acc := d :: acc
  return acc.reverse

private def parseHolidayList (s : String) : Except String (List YMD) := do
  if s == "-" || s == "none" then return []
  let parts := s.splitOn ","
  let mut acc : List YMD := []
  for p in parts do
    match parseISO p with
    | some d => acc := d :: acc
    | none => throw s!"Invalid holiday date: {p}"
  return acc.reverse

private def parseOffencesCli (s : String) : Except String (List OffenceRow) := do
  if s.isEmpty || s == "-" then
    throw s!"offences must list 1 to {maxOffences} offences."
  let parts := s.splitOn ";"
  if parts.isEmpty || parts.length > maxOffences then
    throw s!"offences must list 1 to {maxOffences} offences."
  let mut unacted : List OffenceRow := []
  let mut acts : List (Nat × OffenceRow) := []
  for entry in parts do
    match entry.splitOn "," with
    | [dateStr, ptsStr, actStr, orderedStr] =>
      let day ← parseIsoStrict "date" dateStr verifiedFrom
      let pts ← parseNatBounded "points" ptsStr 1 100
      if pts != 3 && pts != 5 && pts != 10 then
        throw "points must be 3, 5 or 10. Offences without points do not count."
      let ordered ← parseFlag "court_ordered_course" orderedStr
      let row : OffenceRow := { date := day, points := pts, courtOrderedCourse := ordered }
      if actStr == "-" then
        unacted := row :: unacted
      else
        let act ← parseNatBounded "act" actStr 1 maxOffences
        acts ← mergeSameAct acts act row
    | _ => throw s!"Invalid offence tuple: {entry}"
  let combined := unacted ++ acts.map Prod.snd
  return sortOffences combined

private def evalFixedPenaltyCli (args : List String) : Except String String := do
  match args with
  | [dateStr, itemStr, speedStr, noticeStr, weatherStr, holidaysStr] =>
    let day ← parseIsoStrict "contravention_date" dateStr verifiedFrom
    let hasItem := itemStr != "-"
    let hasSpeed := speedStr != "-"
    if hasItem == hasSpeed then
      throw "Give item or speed_over_limit_kmh, not both."
    let item ←
      if hasItem then
        match parseTrafficItem itemStr with
        | some i => .ok i
        | none => .error s!"Unsupported item: {itemStr}"
      else do
        let over ← parseNatBounded "speed_over_limit_kmh" speedStr 1 maxSpeedOverLimit
        .ok (speedingItem over)
    let parking := item.isParking
    if parking && noticeStr != "-" then
      throw "notice_date does not apply to parking. The 21 days run from the contravention."
    let start? ←
      if parking then
        .ok (some day)
      else if noticeStr != "-" then do
        let nd ← parseIsoStrict "notice_date" noticeStr verifiedFrom
        if nd.toKey < day.toKey then
          throw "notice_date must not be before contravention_date."
        .ok (some nd)
      else
        .ok none
    if !parking && noticeStr == "-" && weatherStr != "-" then
      throw "severe_weather_dates needs notice_date."
    let weatherDates ←
      if weatherStr == "-" then .ok []
      else parseIsoList "severe_weather_dates" weatherStr verifiedFrom maxWeatherDates
    let holidays ← parseHolidayList holidaysStr
    let amount := fixedPenaltyCents item day
    let closed := (holidays ++ weatherDates).map toDayNum
    let lastDay? := start?.map (lastDayToPay closed)
    let unpaidObj := jObj [
      ("section", jStr item.unpaidSection),
      ("fixed_plus_additional_penalty_cents", jNat (unpaidOrderPenaltyCents amount)),
      ("costs_compulsory", jBool (unpaidCostsCompulsory item)),
      ("costs_min_cents", jNat unpaidMinCostsCents),
      ("costs_max_cents", jNat unpaidMaxCostsCents)
    ]
    let baseFields : List (String × String) := [
      ("ok", jBool true),
      ("mode", jStr "fixed_penalty"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (fixedPenaltyLeanTheorems.map jStr)),
      ("rule_id", jStr (if parking then ruleIdCap237 else ruleIdCap240)),
      ("section", jStr item.section),
      ("contravention_date", jStr day.toISO),
      ("item", jStr item.toSlug),
      ("fixed_penalty_cents", jNat amount),
      ("driving_offence_points", jNat item.points),
      ("probationary_offence", jStr item.probationaryClass.toSlug)
    ]
    let withDate :=
      match lastDay? with
      | some ld => baseFields ++ [("last_day_to_pay", jStr ld.toISO)]
      | none => baseFields
    return jObj (withDate ++ [("if_ordered_after_no_reply", unpaidObj)])
  | _ => .error "Usage: hk-rules cap237-240-375-traffic-penalties fixed_penalty <date> <item|-> <speed|-> <notice|-> <weather|-> <holidays|->"

private def evalDrivingPointsCli (args : List String) : Except String String := do
  match args with
  | [offencesStr, prevStr, courseStr, completedStr] =>
    let rows ← parseOffencesCli offencesStr
    let previous ← parseFlag "previously_disqualified_under_cap375" prevStr
    let firstDate :=
      match rows.head? with
      | some r => r.date
      | none => verifiedFrom
    let course? ←
      if courseStr == "-" then .ok none
      else do
        let c ← parseIsoStrict "points_deducted_on" courseStr verifiedFrom
        if c.toKey < firstDate.toKey then
          throw "points_deducted_on is before every listed offence."
        .ok (some c)
    let completed? ←
      if completedStr == "-" then .ok none
      else some <$> parseIsoStrict "course_completed_on" completedStr verifiedFrom
    match evalDrivingPoints rows previous course? completed? with
    | none => .error "No offences provided."
    | some r =>
      let tier := if r.hasScopeNote then "tier1_official_vectors" else "tier3_lean4_proved"
      let tierFields : List (String × String) :=
        if r.hasScopeNote then
          [("verification_tier", jStr tier)]
        else
          [("verification_tier", jStr tier), ("lean_theorems", jArr (drivingPointsLeanTheorems.map jStr))]
      let baseFields : List (String × String) := [
        ("ok", jBool true),
        ("mode", jStr "driving_points")
      ] ++ tierFields ++ [
        ("rule_id", jStr ruleIdCap375),
        ("section", jStr "Cap. 375 s. 8"),
        ("most_points_within_2_years", jNat r.mostPointsWithin2Years),
        ("period_first_offence", jStr r.periodFirstOffence.toISO),
        ("period_last_offence", jStr r.periodLastOffence.toISO),
        ("offences_counted", jNat r.offencesCounted),
        ("liable_to_disqualification", jBool r.liableToDisqualification)
      ]
      let disqFields : List (String × String) :=
        match r.disqualificationMonths?, r.pointsLeft? with
        | some m, _ => [("disqualification_months", jNat m)]
        | _, some left => [("points_left_before_disqualification", jNat left)]
        | none, none => []
      return jObj (baseFields ++ disqFields ++ [("compulsory_course", jBool r.compulsoryCourse)])
  | _ => .error "Usage: hk-rules cap237-240-375-traffic-penalties driving_points <offences> <prev_disq> <course|-> <completed|->"

private def evalProbationaryCli (args : List String) : Except String String := do
  match args with
  | [minorStr, seriousStr, minorFpStr, seriousFpStr, fullStr, issueStr] =>
    let minor ← parseNatBounded "minor_convictions" minorStr 0 maxOffences
    let serious ← parseNatBounded "serious_convictions" seriousStr 0 maxOffences
    let minorFp ← parseNatBounded "minor_fixed_penalties_paid" minorFpStr 0 maxOffences
    let seriousFp ← parseNatBounded "serious_fixed_penalties_paid" seriousFpStr 0 maxOffences
    let full ← parseFlag "full_licence_issued" fullStr
    let issue? ←
      if issueStr == "-" then .ok none
      else some <$> parseIsoStrict "licence_issue_date" issueStr licenceIssueMinDate
    let res := evalProbationResult minor serious full
    let ifCounted := evalProbationResult (minor + minorFp) (serious + seriousFp) full
    let hasNote := ifCounted != res
    let tier := if hasNote then "tier1_official_vectors" else "tier3_lean4_proved"
    let tierFields : List (String × String) :=
      if hasNote then
        [("verification_tier", jStr tier)]
      else
        [("verification_tier", jStr tier), ("lean_theorems", jArr (probationaryLeanTheorems.map jStr))]
    let baseFields : List (String × String) := [
      ("ok", jBool true),
      ("mode", jStr "probationary_licence")
    ] ++ tierFields ++ [
      ("rule_id", jStr ruleIdCap374b),
      ("section", jStr res.section),
      ("result", jStr res.toSlug)
    ]
    let withIf :=
      if hasNote then baseFields ++ [("result_if_fixed_penalties_count", jStr ifCounted.toSlug)]
      else baseFields
    let withMonths :=
      match probationMonths? res with
      | some m => withIf ++ [("probationary_months", jNat m)]
      | none => withIf
    let withEnd :=
      match issue?, probationMonths? res with
      | some start, some m =>
        if !res.isCancelled then
          withMonths ++ [("earliest_last_day", jStr (lastDayOfMonths start m).toISO)]
        else
          withMonths
      | _, _ => withMonths
    return jObj withEnd
  | _ => .error "Usage: hk-rules cap237-240-375-traffic-penalties probationary_licence <minor> <serious> <minor_fp> <serious_fp> <full> <issue|->"

def evalTrafficPenaltiesCli (args : List String) : Except String String :=
  match args with
  | "fixed_penalty" :: rest => evalFixedPenaltyCli rest
  | "driving_points" :: rest => evalDrivingPointsCli rest
  | "probationary_licence" :: rest => evalProbationaryCli rest
  | _ => .error "Usage: hk-rules cap237-240-375-traffic-penalties <fixed_penalty|driving_points|probationary_licence> ..."

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runTrafficPenaltiesCli (args : List String) : IO UInt32 :=
  runCli (evalTrafficPenaltiesCli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap237-240-375-traffic-penalties", runTrafficPenaltiesCli)
]

end HKRules.Rules.Cap237.TrafficPenalties
