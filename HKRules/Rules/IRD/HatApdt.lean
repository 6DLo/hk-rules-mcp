/-
  HKRules.Rules.IRD.HatApdt
  Clean-room formalization of all three modes of `hk_hat_apdt_eval` in
  `hk_rules_mcp/rules/cap348_cap140_hat_apdt.py` (issue #292):

  - `hotel_stay` (Hotel Accommodation Tax Ordinance, Cap. 348 ss. 3, 6 & Schedule):
    0% rate from 2008-07-01 through 2024-12-31, 3% (300 bps) from 2025-01-01;
    nightly rounding half a cent up; exemptions for fewer than 10 rooms (s. 6(1)(c)),
    non-profit society (s. 6(1)(b)), nightly charges under HK$15 (s. 6(1)(a)), and
    stays of 28 or more consecutive nights (IRD published practice); quarter grouping.
  - `hotel_return` (Cap. 348 ss. 5, 6 & Cap. 1 s. 71):
    quarterly return required iff rate > 0 and no hotel-level exemption; nearest-cent
    total rounding half a cent up; 14-day filing/payment deadline rolling over Sundays,
    gazetted public holidays and severe weather days; level 4 maximum fine (HK$25,000)
    on late payment or filing.
  - `departure` (Air Passenger Departure Tax Ordinance, Cap. 140 ss. 3, 12, 14, Schs. 1 & 2):
    HK$120 vs HK$200 rate by ticket purchase date (cutoff 2025-10-01); under-12 exemption
    (Sch. 2 para. 11); air transfer (para. 2A) and land/sea transfer (para. 2B) exemptions
    with the 2025-10-01 wider-transfer cutoff; airside transit, restricted-area transfer,
    and other listed class exemptions; did-not-depart operator refund (s. 14(1));
    refund source routing (2025-10-01 and 2026-11-03 cutoffs).

  Pure Lean 4.36.0 using exact integer arithmetic only.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Kernel.Money
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.IRD.HatApdt

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Kernel.Money
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum addDays isBlockedDay rolloverDayNum)

/-! ## Parameters (matching `facts/cap348_cap140_hat_apdt*.json`) -/

def hotelTaxStart : YMD := { year := 2008, month := 7, day := 1 }
def hotelTax3PctCutoff : YMD := { year := 2025, month := 1, day := 1 }
def hotelMinDailyChargeCents : Cents := 1500
def hotelMinRooms : Nat := 10
def hotelLongTermNights : Nat := 28
def hotelReturnDays : Nat := 14
def hotelMaxFineCents : Cents := 2500000

def departureMinBought : YMD := { year := 2004, month := 1, day := 9 }
def departureCutoff200 : YMD := { year := 2025, month := 10, day := 1 }
def departureSch2From : YMD := { year := 2022, month := 7, day := 22 }
def widerTransferFrom : YMD := { year := 2025, month := 10, day := 1 }
def refundPlatformFrom : YMD := { year := 2025, month := 10, day := 1 }
def refundPlatformRestrictedAreaFrom : YMD := { year := 2026, month := 11, day := 3 }
def departureRate120Cents : Cents := 12000
def departureRate200Cents : Cents := 20000
def transferDays : Nat := 1
def taxableAgeYears : Nat := 12
def refundDays : Nat := 28

/-! ## Input Guards -/

def maxNights : Nat := 366
def maxRooms : Nat := 1000
def maxNightlyCents : Nat := 1000000000000
def maxReturnChargesCents : Nat := 1000000000000000
def maxHotelRoomCount : Nat := 100000
def maxWeatherDates : Nat := 16
def maxAgeYears : Nat := 130
def rolloverFuel : Nat := 366

/-! ## Exported Theorem Lists -/

def hotelStayLeanTheorems : List String := [
  "HKRules.Rules.IRD.HatApdt.nearestCent_within_half",
  "HKRules.Rules.IRD.HatApdt.nearestCent_monotone",
  "HKRules.Rules.IRD.HatApdt.hotelRateBps_cutoff_routing",
  "HKRules.Rules.IRD.HatApdt.hotelStay_exempt_tax_zero",
  "HKRules.Rules.IRD.HatApdt.nightTaxCents_below_min_is_zero",
  "HKRules.Rules.IRD.HatApdt.nightTaxCents_monotone_in_charge",
  "HKRules.Rules.IRD.HatApdt.nightTaxCents_linear_in_rooms",
  "HKRules.Rules.IRD.HatApdt.hotelStay_quarter_totals_conservation"
]

def hotelReturnLeanTheorems : List String := [
  "HKRules.Rules.IRD.HatApdt.nearestCent_within_half",
  "HKRules.Rules.IRD.HatApdt.nearestCent_monotone",
  "HKRules.Rules.IRD.HatApdt.hotelRateBps_cutoff_routing",
  "HKRules.Rules.IRD.HatApdt.hotelReturn_zero_when_exempt_or_zero_rate",
  "HKRules.Rules.IRD.HatApdt.hotelReturn_tax_monotone",
  "HKRules.Rules.IRD.HatApdt.hotelReturn_due_date_ge_day14_and_unblocked",
  "HKRules.Rules.IRD.HatApdt.hotelReturn_late_flag_agrees_with_due_date"
]

def departureLeanTheorems : List String := [
  "HKRules.Rules.IRD.HatApdt.departureRateCents_cutoff_routing",
  "HKRules.Rules.IRD.HatApdt.departure_under_12_always_exempt",
  "HKRules.Rules.IRD.HatApdt.departure_by_air_transfer_equivalence",
  "HKRules.Rules.IRD.HatApdt.departure_by_land_or_sea_transfer_equivalence",
  "HKRules.Rules.IRD.HatApdt.departure_did_not_depart_refund",
  "HKRules.Rules.IRD.HatApdt.departure_tax_plus_refund_equals_rate",
  "HKRules.Rules.IRD.HatApdt.departure_tax_zero_iff_exempt_or_stayed",
  "HKRules.Rules.IRD.HatApdt.departure_refund_platform_routing",
  "HKRules.Rules.IRD.HatApdt.departure_schedule_1_mismatch_iff_straddles_cutoff"
]

/-! ## Shared Rounding -/

/-- Exact integer nearest-cent rounding, half a cent up (`(2 * numerator + denominator) / (2 * denominator)`). -/
def nearestCent (numerator denominator : Nat) : Cents :=
  if denominator == 0 then 0
  else (2 * numerator + denominator) / (2 * denominator)

theorem nearestCent_zero (d : Nat) : nearestCent 0 d = 0 := by
  unfold nearestCent
  split
  · rfl
  · rename_i h
    have hd : 0 < d := Nat.pos_of_ne_zero (by intro hz; exact h (by simp [hz]))
    simp only [Nat.mul_zero, Nat.zero_add]
    exact Nat.div_eq_of_lt (by omega)

theorem nearestCent_monotone {a b : Nat} (d : Nat) (h : a ≤ b) :
    nearestCent a d ≤ nearestCent b d := by
  unfold nearestCent
  split
  · exact Nat.le_refl 0
  · exact Nat.div_le_div_right (by omega)

theorem nearestCent_within_half (n d : Nat) (hd : 0 < d) :
    2 * d * nearestCent n d ≤ 2 * n + d ∧
      2 * n < 2 * d * nearestCent n d + d := by
  unfold nearestCent
  have hne : (d == 0) = false := by
    cases d with
    | zero => omega
    | succ k => rfl
  simp only [hne, Bool.false_eq_true, ↓reduceIte]
  have h2d : 0 < 2 * d := by omega
  have hLow : 2 * d * ((2 * n + d) / (2 * d)) ≤ 2 * n + d := Nat.mul_div_le (2 * n + d) (2 * d)
  have hRem : (2 * n + d) % (2 * d) < 2 * d := Nat.mod_lt (2 * n + d) h2d
  have hDivMod : 2 * d * ((2 * n + d) / (2 * d)) + (2 * n + d) % (2 * d) = 2 * n + d :=
    Nat.div_add_mod (2 * n + d) (2 * d)
  exact ⟨hLow, by omega⟩

theorem nearestCent_exact_half_rounds_up (k d : Nat) (hd : 0 < d) :
    nearestCent (k * d + d / 2) d = if d % 2 = 0 then k + 1 else k := by
  unfold nearestCent
  have hne : (d == 0) = false := by
    cases d with
    | zero => omega
    | succ m => rfl
  simp only [hne, Bool.false_eq_true, ↓reduceIte]
  split
  · rename_i heven
    have hd2 : d = 2 * (d / 2) := by omega
    have hnum : 2 * (k * d + d / 2) + d = (k + 1) * (2 * d) := by
      calc 2 * (k * d + d / 2) + d
          = 2 * (k * d) + (2 * (d / 2) + d) := by omega
        _ = 2 * (k * d) + 2 * d := by omega
        _ = k * (2 * d) + 1 * (2 * d) := by rw [Nat.one_mul, Nat.mul_left_comm]
        _ = (k + 1) * (2 * d) := (Nat.add_mul k 1 (2 * d)).symm
    rw [hnum, Nat.mul_div_cancel _ (by omega)]
  · rename_i hodd
    have hlt : 2 * (k * d + d / 2) + d = (2 * d - 1) + (2 * d) * k := by
      calc 2 * (k * d + d / 2) + d
          = 2 * (k * d) + (2 * (d / 2) + d) := by omega
        _ = 2 * (k * d) + (2 * d - 1) := by omega
        _ = (2 * d - 1) + 2 * (k * d) := Nat.add_comm _ _
        _ = (2 * d - 1) + k * (2 * d) := by rw [Nat.mul_left_comm]
        _ = (2 * d - 1) + (2 * d) * k := by rw [Nat.mul_comm k (2 * d)]
    rw [hlt, Nat.add_mul_div_left _ _ (by omega)]
    have hzero : (2 * d - 1) / (2 * d) = 0 := Nat.div_eq_of_lt (by omega)
    rw [hzero, Nat.zero_add]

/-! ## Cap. 348 Hotel Accommodation Tax (HAT) -/

/-- Partial statutory rate lookup by night (`none` before `2008-07-01`). -/
def hotelRateBps? (d : YMD) : Option Nat :=
  if hotelTax3PctCutoff.toKey ≤ d.toKey then some 300
  else if hotelTaxStart.toKey ≤ d.toKey then some 0
  else none

/-- Total statutory rate lookup (`0` before `2025-01-01`, `300` bps from `2025-01-01`). -/
def hotelRateBps (d : YMD) : Nat :=
  if hotelTax3PctCutoff.toKey ≤ d.toKey then 300 else 0

theorem hotelRateBps_cutoff_routing (d : YMD) :
    (d.toKey < hotelTaxStart.toKey → hotelRateBps? d = none) ∧
    (hotelTaxStart.toKey ≤ d.toKey → d.toKey < hotelTax3PctCutoff.toKey → hotelRateBps? d = some 0) ∧
    (hotelTax3PctCutoff.toKey ≤ d.toKey → hotelRateBps? d = some 300) := by
  unfold hotelRateBps?
  have hOrder : hotelTaxStart.toKey < hotelTax3PctCutoff.toKey := by decide
  refine ⟨?_, ?_, ?_⟩
  · intro h1
    have hNot3 : ¬ (hotelTax3PctCutoff.toKey ≤ d.toKey) := by omega
    have hNot0 : ¬ (hotelTaxStart.toKey ≤ d.toKey) := by omega
    simp [hNot3, hNot0]
  · intro h1 h2
    have hNot3 : ¬ (hotelTax3PctCutoff.toKey ≤ d.toKey) := by omega
    simp [hNot3, h1]
  · intro h1
    simp [h1]

/-- Quarter-end date matching Python `_quarter_end`. -/
def quarterEnd (d : YMD) : YMD :=
  let lastMonth := (d.month + 2) / 3 * 3
  { year := d.year, month := lastMonth, day := if lastMonth == 3 || lastMonth == 12 then 31 else 30 }

/-- Hotel-level exemptions (Cap. 348 s. 6(1)(b) and (c)). -/
def hotelBaseExemptions (roomCount : Option Nat) (nonProfit : Bool) : List String :=
  (match roomCount with
   | some r => if r < hotelMinRooms then ["fewer_than_10_rooms"] else []
   | none => []) ++
  (if nonProfit then ["non_profit_society"] else [])

/-- Stay-level exemptions (adds IRD 28-night published practice). -/
def hotelStayExemptions (roomCount : Option Nat) (nonProfit : Bool) (nights : Nat) : List String :=
  hotelBaseExemptions roomCount nonProfit ++
  (if hotelLongTermNights ≤ nights then ["long_term_stay"] else [])

/-- Tax on a single room-night batch (ignoring hotel/stay-level exemptions). -/
def nightTaxCents (night : YMD) (charge : Cents) (rooms : Nat) : Cents :=
  let rate := hotelRateBps night
  if charge < hotelMinDailyChargeCents || rate == 0 then 0
  else nearestCent (charge * rate) 10000 * rooms

theorem nightTaxCents_below_min_is_zero (night : YMD) (charge rooms : Nat)
    (h : charge < hotelMinDailyChargeCents) :
    nightTaxCents night charge rooms = 0 := by
  unfold nightTaxCents
  simp [h]

theorem nightTaxCents_monotone_in_charge (night : YMD) {a b : Cents} (rooms : Nat) (h : a ≤ b) :
    nightTaxCents night a rooms ≤ nightTaxCents night b rooms := by
  unfold nightTaxCents
  dsimp only
  split
  · exact Nat.zero_le _
  · split
    · rename_i h1 h2
      simp only [Bool.or_eq_true, decide_eq_true_eq, beq_iff_eq, not_or] at h1 h2
      rcases h2 with hlt | hz
      · exact absurd (Nat.lt_of_le_of_lt h hlt) h1.1
      · exact absurd hz h1.2
    · rename_i _ _
      exact Nat.mul_le_mul_right rooms (nearestCent_monotone 10000 (Nat.mul_le_mul_right _ h))

theorem nightTaxCents_linear_in_rooms (night : YMD) (charge rooms : Nat) :
    nightTaxCents night charge rooms = nightTaxCents night charge 1 * rooms := by
  unfold nightTaxCents
  dsimp only
  split <;> simp

structure QuarterRow where
  quarterEndDate : YMD
  nights : Nat
  rateBps : Nat
  taxableChargesCents : Cents
  taxCents : Cents
  deriving Repr, DecidableEq

/-- Insert or accumulate a single night into the quarter table, preserving first-seen order. -/
def insertQuarterNight (rows : List QuarterRow) (qEnd : YMD) (rate : Nat)
    (taxable : Cents) (tax : Cents) : List QuarterRow :=
  match rows with
  | [] => [{ quarterEndDate := qEnd, nights := 1, rateBps := rate,
             taxableChargesCents := taxable, taxCents := tax }]
  | row :: rest =>
    if row.quarterEndDate == qEnd then
      { row with
        nights := row.nights + 1
        taxableChargesCents := row.taxableChargesCents + taxable
        taxCents := row.taxCents + tax } :: rest
    else
      row :: insertQuarterNight rest qEnd rate taxable tax

def sumQuarterNights (rows : List QuarterRow) : Nat :=
  rows.foldr (fun r acc => r.nights + acc) 0

def sumQuarterTaxable (rows : List QuarterRow) : Cents :=
  rows.foldr (fun r acc => r.taxableChargesCents + acc) 0

def sumQuarterTax (rows : List QuarterRow) : Cents :=
  rows.foldr (fun r acc => r.taxCents + acc) 0

theorem sumQuarterNights_insert (rows : List QuarterRow) (qEnd : YMD) (rate taxable tax : Nat) :
    sumQuarterNights (insertQuarterNight rows qEnd rate taxable tax) = sumQuarterNights rows + 1 := by
  induction rows with
  | nil => simp [insertQuarterNight, sumQuarterNights]
  | cons row rest ih =>
    unfold insertQuarterNight
    split
    · simp only [sumQuarterNights, List.foldr_cons]; omega
    · simp only [sumQuarterNights, List.foldr_cons] at ih ⊢; omega

theorem sumQuarterTaxable_insert (rows : List QuarterRow) (qEnd : YMD) (rate taxable tax : Nat) :
    sumQuarterTaxable (insertQuarterNight rows qEnd rate taxable tax) = sumQuarterTaxable rows + taxable := by
  induction rows with
  | nil => simp [insertQuarterNight, sumQuarterTaxable]
  | cons row rest ih =>
    unfold insertQuarterNight
    split
    · change (row.taxableChargesCents + taxable) + sumQuarterTaxable rest = (row.taxableChargesCents + sumQuarterTaxable rest) + taxable
      exact Nat.add_right_comm _ _ _
    · change row.taxableChargesCents + sumQuarterTaxable (insertQuarterNight rest qEnd rate taxable tax) =
        (row.taxableChargesCents + sumQuarterTaxable rest) + taxable
      rw [ih, Nat.add_assoc]

theorem sumQuarterTax_insert (rows : List QuarterRow) (qEnd : YMD) (rate taxable tax : Nat) :
    sumQuarterTax (insertQuarterNight rows qEnd rate taxable tax) = sumQuarterTax rows + tax := by
  induction rows with
  | nil => simp [insertQuarterNight, sumQuarterTax]
  | cons row rest ih =>
    unfold insertQuarterNight
    split
    · change (row.taxCents + tax) + sumQuarterTax rest = (row.taxCents + sumQuarterTax rest) + tax
      exact Nat.add_right_comm _ _ _
    · change row.taxCents + sumQuarterTax (insertQuarterNight rest qEnd rate taxable tax) =
        (row.taxCents + sumQuarterTax rest) + tax
      rw [ih, Nat.add_assoc]

structure HotelStayInput where
  checkInDate : YMD
  charges : List Cents
  roomsBooked : Nat := 1
  hotelRoomCount : Option Nat := none
  nonProfitSociety : Bool := false
  deriving Repr, DecidableEq

structure HotelStayResult where
  checkOutDate : YMD
  nights : Nat
  roomsBooked : Nat
  exemptions : List String
  nightsUnderMinCharge : Nat
  totalChargesCents : Cents
  taxableChargesCents : Cents
  taxCents : Cents
  quarters : List QuarterRow
  deriving Repr, DecidableEq

/-- Chronological fold preserving first-seen quarter order (matches Python loop). -/
def processStayNightsFwd (checkIn : YMD) (rooms : Nat) (exempt : Bool) :
    List Cents → Nat → Nat → Cents → Cents → Cents → List QuarterRow →
    (Nat × Cents × Cents × Cents × List QuarterRow)
  | [], _, lowCnt, tot, taxab, taxAcc, rows => (lowCnt, tot, taxab, taxAcc, rows)
  | charge :: rest, offset, lowCnt, tot, taxab, taxAcc, rows =>
    let night := addDays checkIn offset
    let rate := hotelRateBps night
    let qEnd := quarterEnd night
    let low := charge < hotelMinDailyChargeCents
    let taxable := if !low && !exempt && rate > 0 then charge * rooms else 0
    let tax := if !low && !exempt && rate > 0 then nearestCent (charge * rate) 10000 * rooms else 0
    let rows' := insertQuarterNight rows qEnd rate taxable tax
    processStayNightsFwd checkIn rooms exempt rest (offset + 1)
      (lowCnt + if low then 1 else 0) (tot + charge * rooms) (taxab + taxable) (taxAcc + tax) rows'

theorem processStayNightsFwd_conservation (checkIn : YMD) (rooms : Nat) (exempt : Bool)
    (charges : List Cents) (offset offsetSeen lowCnt tot taxab taxAcc : Nat) (rows : List QuarterRow)
    (hNights : sumQuarterNights rows = offsetSeen)
    (hTaxab : sumQuarterTaxable rows = taxab)
    (hTax : sumQuarterTax rows = taxAcc)
    (hBound : taxab ≤ tot) :
    sumQuarterNights (processStayNightsFwd checkIn rooms exempt charges offset lowCnt tot taxab taxAcc rows).2.2.2.2 =
      offsetSeen + charges.length ∧
    sumQuarterTaxable (processStayNightsFwd checkIn rooms exempt charges offset lowCnt tot taxab taxAcc rows).2.2.2.2 =
      (processStayNightsFwd checkIn rooms exempt charges offset lowCnt tot taxab taxAcc rows).2.2.1 ∧
    sumQuarterTax (processStayNightsFwd checkIn rooms exempt charges offset lowCnt tot taxab taxAcc rows).2.2.2.2 =
      (processStayNightsFwd checkIn rooms exempt charges offset lowCnt tot taxab taxAcc rows).2.2.2.1 ∧
    (processStayNightsFwd checkIn rooms exempt charges offset lowCnt tot taxab taxAcc rows).2.2.1 ≤
      (processStayNightsFwd checkIn rooms exempt charges offset lowCnt tot taxab taxAcc rows).2.1 := by
  induction charges generalizing offset offsetSeen lowCnt tot taxab taxAcc rows with
  | nil =>
    simp [processStayNightsFwd, hNights, hTaxab, hTax, hBound]
  | cons charge rest ih =>
    unfold processStayNightsFwd
    dsimp only
    have hNext := ih (offset + 1) (offsetSeen + 1)
      (lowCnt + if charge < hotelMinDailyChargeCents then 1 else 0)
      (tot + charge * rooms)
      (taxab + if !decide (charge < hotelMinDailyChargeCents) && !exempt &&
          decide (hotelRateBps (addDays checkIn offset) > 0) then charge * rooms else 0)
      (taxAcc + if !decide (charge < hotelMinDailyChargeCents) && !exempt &&
          decide (hotelRateBps (addDays checkIn offset) > 0)
          then nearestCent (charge * hotelRateBps (addDays checkIn offset)) 10000 * rooms else 0)
      (insertQuarterNight rows (quarterEnd (addDays checkIn offset)) (hotelRateBps (addDays checkIn offset))
        (if !decide (charge < hotelMinDailyChargeCents) && !exempt &&
            decide (hotelRateBps (addDays checkIn offset) > 0) then charge * rooms else 0)
        (if !decide (charge < hotelMinDailyChargeCents) && !exempt &&
            decide (hotelRateBps (addDays checkIn offset) > 0)
            then nearestCent (charge * hotelRateBps (addDays checkIn offset)) 10000 * rooms else 0))
      (by rw [sumQuarterNights_insert, hNights])
      (by rw [sumQuarterTaxable_insert, hTaxab])
      (by rw [sumQuarterTax_insert, hTax])
      (by split <;> omega)
    simpa [List.length_cons, Nat.add_assoc, Nat.add_comm, Nat.add_left_comm] using hNext

theorem processStayNightsFwd_exempt_zero (checkIn : YMD) (rooms : Nat)
    (charges : List Cents) (offset lowCnt tot : Nat) (rows : List QuarterRow) :
    (processStayNightsFwd checkIn rooms true charges offset lowCnt tot 0 0 rows).2.2.2.1 = 0 ∧
    (processStayNightsFwd checkIn rooms true charges offset lowCnt tot 0 0 rows).2.2.1 = 0 := by
  induction charges generalizing offset lowCnt tot rows with
  | nil =>
    simp [processStayNightsFwd]
  | cons charge rest ih =>
    unfold processStayNightsFwd
    dsimp only
    simp only [Bool.not_true, Bool.and_false, Bool.false_and, Bool.false_eq_true, ↓reduceIte,
      Nat.add_zero]
    exact ih (offset + 1) _ _ _

def evalHotelStayCore (inp : HotelStayInput) : HotelStayResult :=
  let exemptions := hotelStayExemptions inp.hotelRoomCount inp.nonProfitSociety inp.charges.length
  let exempt := !exemptions.isEmpty
  let (lowCnt, tot, taxab, tax, rows) :=
    processStayNightsFwd inp.checkInDate inp.roomsBooked exempt inp.charges 0 0 0 0 0 []
  { checkOutDate := addDays inp.checkInDate inp.charges.length
    nights := inp.charges.length
    roomsBooked := inp.roomsBooked
    exemptions := exemptions
    nightsUnderMinCharge := lowCnt
    totalChargesCents := tot
    taxableChargesCents := taxab
    taxCents := tax
    quarters := rows }

theorem hotelStay_quarter_totals_conservation (inp : HotelStayInput) :
    let r := evalHotelStayCore inp
    sumQuarterNights r.quarters = inp.charges.length ∧
    sumQuarterTaxable r.quarters = r.taxableChargesCents ∧
    sumQuarterTax r.quarters = r.taxCents ∧
    r.taxableChargesCents ≤ r.totalChargesCents := by
  unfold evalHotelStayCore
  have h := processStayNightsFwd_conservation inp.checkInDate inp.roomsBooked
    (!(hotelStayExemptions inp.hotelRoomCount inp.nonProfitSociety inp.charges.length).isEmpty)
    inp.charges 0 0 0 0 0 0 [] rfl rfl rfl (Nat.le_refl 0)
  simpa using h

theorem hotelStay_exempt_tax_zero (inp : HotelStayInput)
    (h : (∃ rc, inp.hotelRoomCount = some rc ∧ rc < hotelMinRooms) ∨
         inp.nonProfitSociety = true ∨
         hotelLongTermNights ≤ inp.charges.length) :
    (evalHotelStayCore inp).taxCents = 0 ∧ (evalHotelStayCore inp).taxableChargesCents = 0 := by
  unfold evalHotelStayCore
  dsimp only
  have hNonEmpty : (hotelStayExemptions inp.hotelRoomCount inp.nonProfitSociety inp.charges.length).isEmpty = false := by
    unfold hotelStayExemptions hotelBaseExemptions
    rcases h with ⟨rc, hrc, hlt⟩ | hnp | hlong
    · simp [hrc, hlt]
    · simp [hnp]
    · simp [hlong]
  rw [hNonEmpty]
  simp only [Bool.not_false]
  exact processStayNightsFwd_exempt_zero inp.checkInDate inp.roomsBooked inp.charges 0 0 0 []

/-! ## Cap. 348 Quarterly Return -/

def hotelReturnTax (rateBps : Nat) (charges : Cents) : Cents :=
  nearestCent (charges * rateBps) 10000

theorem hotelReturn_tax_monotone (rateBps : Nat) {a b : Cents} (h : a ≤ b) :
    hotelReturnTax rateBps a ≤ hotelReturnTax rateBps b :=
  nearestCent_monotone 10000 (Nat.mul_le_mul_right rateBps h)

structure HotelReturnInput where
  quarterEndDate : YMD
  taxableChargesCents : Cents
  hotelRoomCount : Option Nat := none
  nonProfitSociety : Bool := false
  paidDate : Option YMD := none
  returnSentDate : Option YMD := none
  severeWeatherDates : List YMD := []
  deriving Repr, DecidableEq

structure HotelReturnResult where
  rateBps : Nat
  exemptions : List String
  returnRequired : Bool
  taxCents : Cents
  day14 : Option YMD
  dueDate : Option YMD
  paidOnTime : Option Bool
  returnSentOnTime : Option Bool
  maximumFineCents : Option Cents
  steppedDown : Bool
  deriving Repr, DecidableEq

def isOnTime (submitted due : Nat) : Bool :=
  decide (submitted ≤ due)

theorem hotelReturn_late_flag_agrees_with_due_date (submitted due : Nat) :
    isOnTime submitted due = true ↔ submitted ≤ due := by
  unfold isOnTime
  simp

private theorem rolloverDayNum_spec (hols weath : List Nat) (fuel cur due steps : Nat)
    (h : rolloverDayNum hols weath fuel cur = some (due, steps)) :
    due = cur + steps ∧ isBlockedDay hols weath due = false := by
  induction fuel generalizing cur due steps with
  | zero =>
    unfold rolloverDayNum at h
    split at h
    · cases h
    · rename_i hUnb
      cases h
      exact ⟨by omega, Bool.eq_false_iff.mpr hUnb⟩
  | succ n ih =>
    unfold rolloverDayNum at h
    split at h
    · cases hRec : rolloverDayNum hols weath n (cur + 1) with
      | none => simp [hRec] at h
      | some pair =>
        rcases pair with ⟨f, s⟩
        simp [hRec] at h
        rcases h with ⟨hf, hs⟩
        have ⟨heq, hunb⟩ := ih (cur + 1) f s hRec
        exact ⟨by omega, hf ▸ hunb⟩
    · rename_i hUnb
      cases h
      exact ⟨by omega, Bool.eq_false_iff.mpr hUnb⟩

theorem hotelReturn_due_date_ge_day14_and_unblocked (endDay : YMD)
    (hols weath : List Nat) (fuel due steps : Nat)
    (h : rolloverDayNum hols weath fuel (toDayNum endDay + hotelReturnDays) = some (due, steps)) :
    toDayNum endDay + hotelReturnDays ≤ due ∧
    due = toDayNum endDay + hotelReturnDays + steps ∧
    isBlockedDay hols weath due = false := by
  have ⟨heq, hunb⟩ := rolloverDayNum_spec hols weath fuel (toDayNum endDay + hotelReturnDays) due steps h
  exact ⟨by omega, heq, hunb⟩

def evalHotelReturnCore (inp : HotelReturnInput) (holidayDays : List Nat) :
    Except String HotelReturnResult := do
  let rate := hotelRateBps inp.quarterEndDate
  let exemptions := hotelBaseExemptions inp.hotelRoomCount inp.nonProfitSociety
  let required := rate > 0 && exemptions.isEmpty
  let tax := if required then hotelReturnTax rate inp.taxableChargesCents else 0
  if !required then
    return {
      rateBps := rate, exemptions := exemptions, returnRequired := false, taxCents := 0,
      day14 := none, dueDate := none, paidOnTime := none, returnSentOnTime := none,
      maximumFineCents := none, steppedDown := false }
  let nominalDay := toDayNum inp.quarterEndDate + hotelReturnDays
  let weatherDays := inp.severeWeatherDates.map toDayNum
  let (dueDay, _) ← match rolloverDayNum holidayDays weatherDays rolloverFuel nominalDay with
    | some p => .ok p
    | none => .error "Rollover exceeded fuel."
  let paidOk := inp.paidDate.map fun d => isOnTime (toDayNum d) dueDay
  let sentOk := inp.returnSentDate.map fun d => isOnTime (toDayNum d) dueDay
  let anyLate := (paidOk == some false) || (sentOk == some false)
  return {
    rateBps := rate
    exemptions := exemptions
    returnRequired := true
    taxCents := tax
    day14 := some (fromDayNum nominalDay)
    dueDate := some (fromDayNum dueDay)
    paidOnTime := paidOk
    returnSentOnTime := sentOk
    maximumFineCents := if anyLate then some hotelMaxFineCents else none
    steppedDown := dueDay != nominalDay }

theorem hotelReturn_zero_when_exempt_or_zero_rate (inp : HotelReturnInput) (hols : List Nat)
    (h : hotelRateBps inp.quarterEndDate = 0 ∨
         hotelBaseExemptions inp.hotelRoomCount inp.nonProfitSociety ≠ []) :
    ∃ r, evalHotelReturnCore inp hols = .ok r ∧ r.returnRequired = false ∧ r.taxCents = 0 := by
  unfold evalHotelReturnCore
  have hReqFalse : (hotelRateBps inp.quarterEndDate > 0 &&
      (hotelBaseExemptions inp.hotelRoomCount inp.nonProfitSociety).isEmpty) = false := by
    rcases h with h0 | hne
    · simp [h0]
    · cases hEx : hotelBaseExemptions inp.hotelRoomCount inp.nonProfitSociety with
      | nil => exact absurd hEx hne
      | cons hd tl => simp
  simp only [hReqFalse, Bool.not_false, ↓reduceIte]
  exact ⟨_, rfl, rfl, rfl⟩

/-! ## Cap. 140 Air Passenger Departure Tax (APDT) -/

inductive ArrivalRoute where
  | none
  | airsideTransit
  | byAir
  | byLandOrSea
  | restrictedAreaTransfer
  | otherListedClass
  deriving Repr, DecidableEq

def ArrivalRoute.toSlug : ArrivalRoute → String
  | .none => "none"
  | .airsideTransit => "airside_transit"
  | .byAir => "by_air"
  | .byLandOrSea => "by_land_or_sea"
  | .restrictedAreaTransfer => "restricted_area_transfer"
  | .otherListedClass => "other_listed_class"

def ArrivalRoute.all : List ArrivalRoute :=
  [.none, .airsideTransit, .byAir, .byLandOrSea, .restrictedAreaTransfer, .otherListedClass]

def departureRateCents (d : YMD) : Cents :=
  if departureCutoff200.toKey ≤ d.toKey then departureRate200Cents else departureRate120Cents

theorem departureRateCents_cutoff_routing (d : YMD) :
    (d.toKey < departureCutoff200.toKey → departureRateCents d = departureRate120Cents) ∧
    (departureCutoff200.toKey ≤ d.toKey → departureRateCents d = departureRate200Cents) := by
  unfold departureRateCents
  constructor
  · intro h
    have hNot : ¬ (departureCutoff200.toKey ≤ d.toKey) := by omega
    simp [hNot]
  · intro h
    simp [h]

structure DepartureInput where
  ticketPurchaseDate : YMD
  departureDate : YMD
  ageYears : Nat
  arrivalRoute : ArrivalRoute
  arrivalDate : Option YMD := none
  leftByLandOrSea : Option Bool := none
  didNotDepart : Bool := false
  deriving Repr, DecidableEq

structure DepartureResult where
  rateCents : Cents
  exempt : Bool
  exemptionParagraphs : List String
  transferNotExemptReason : Option String
  taxCents : Cents
  refundableIfPaidCents : Cents
  refundFrom : Option String
  refundDaysFromDeparture : Option Nat
  schedule1OnDepartureCents : Option Cents
  steppedDown : Bool
  deriving Repr, DecidableEq

def evalDepartureExemptions (inp : DepartureInput) : List String × Option String :=
  let ageEx := if inp.ageYears < taxableAgeYears then ["Sch. 2 para. 11"] else []
  let (routeEx, why) :=
    match inp.arrivalRoute with
    | .byAir =>
      match inp.arrivalDate with
      | none => ([], none)
      | some arr =>
        let days := toDayNum inp.departureDate - toDayNum arr
        let wider := widerTransferFrom.toKey ≤ arr.toKey
        if days ≤ (if wider then transferDays else 0) then
          (["Sch. 2 para. 2A"], none)
        else
          ([], some (if wider then "departs_too_long_after_arrival"
                     else "arrived_before_2025_10_01_and_left_on_another_day"))
    | .byLandOrSea =>
      match inp.arrivalDate, inp.leftByLandOrSea with
      | some arr, some left =>
        let days := toDayNum inp.departureDate - toDayNum arr
        let wider := widerTransferFrom.toKey ≤ arr.toKey
        if !wider then ([], some "entered_before_2025_10_01")
        else if transferDays < days then ([], some "departs_too_long_after_arrival")
        else if left then ([], some "left_by_land_or_sea_on_departure_day_or_day_before")
        else (["Sch. 2 para. 2B"], none)
      | _, _ => ([], none)
    | .airsideTransit => (["Sch. 2 para. 1 or 2"], none)
    | .restrictedAreaTransfer => (["Sch. 2 para. 12"], none)
    | .otherListedClass => (["Sch. 2 paras. 3-8 or 10"], none)
    | .none => ([], none)
  (ageEx ++ routeEx, why)

def departureRefundSource (route : ArrivalRoute) (departure : YMD) : String :=
  let opened := if route == .restrictedAreaTransfer then refundPlatformRestrictedAreaFrom else refundPlatformFrom
  if opened.toKey ≤ departure.toKey then "airport_authority_platform"
  else if refundPlatformFrom.toKey ≤ departure.toKey then "airport_authority"
  else "airport_authority_or_civil_aviation_department"

def evalDepartureCore (inp : DepartureInput) : DepartureResult :=
  let (exemptions, why) := evalDepartureExemptions inp
  let amount := departureRateCents inp.ticketPurchaseDate
  let onDep := departureRateCents inp.departureDate
  let exempt := !exemptions.isEmpty
  let payable := if exempt || inp.didNotDepart then 0 else amount
  let refundFrom :=
    if inp.didNotDepart then some "airline_or_agent"
    else if exempt then some (departureRefundSource inp.arrivalRoute inp.departureDate)
    else none
  let refundDaysOpt := if !inp.didNotDepart && exempt then some refundDays else none
  let mismatch := amount != onDep
  { rateCents := amount
    exempt := exempt
    exemptionParagraphs := exemptions
    transferNotExemptReason := why
    taxCents := payable
    refundableIfPaidCents := amount - payable
    refundFrom := refundFrom
    refundDaysFromDeparture := refundDaysOpt
    schedule1OnDepartureCents := if mismatch then some onDep else none
    steppedDown := mismatch }

theorem departure_under_12_always_exempt (inp : DepartureInput) (hAge : inp.ageYears < taxableAgeYears) :
    "Sch. 2 para. 11" ∈ (evalDepartureCore inp).exemptionParagraphs ∧
    (evalDepartureCore inp).exempt = true ∧
    (evalDepartureCore inp).taxCents = 0 ∧
    (evalDepartureCore inp).refundableIfPaidCents = departureRateCents inp.ticketPurchaseDate := by
  unfold evalDepartureCore evalDepartureExemptions
  simp [hAge]

theorem departure_by_air_transfer_equivalence (inp : DepartureInput) (arr : YMD)
    (hRoute : inp.arrivalRoute = .byAir) (hArr : inp.arrivalDate = some arr) :
    "Sch. 2 para. 2A" ∈ (evalDepartureCore inp).exemptionParagraphs ↔
      toDayNum inp.departureDate - toDayNum arr ≤
        if widerTransferFrom.toKey ≤ arr.toKey then transferDays else 0 := by
  unfold evalDepartureCore evalDepartureExemptions
  rw [hRoute, hArr]
  dsimp only
  constructor
  · intro hMem
    simp only [List.mem_append] at hMem
    rcases hMem with hAge | hRouteMem
    · split at hAge <;> simp at hAge
    · by_cases hw : widerTransferFrom.toKey ≤ arr.toKey
      · simp only [hw, ↓reduceIte] at hRouteMem ⊢
        split at hRouteMem
        · assumption
        · simp at hRouteMem
      · simp only [hw, ↓reduceIte] at hRouteMem ⊢
        split at hRouteMem
        · omega
        · simp at hRouteMem
  · intro hLe
    simp [hLe]

theorem departure_by_land_or_sea_transfer_equivalence (inp : DepartureInput) (arr : YMD) (left : Bool)
    (hRoute : inp.arrivalRoute = .byLandOrSea)
    (hArr : inp.arrivalDate = some arr)
    (hLeft : inp.leftByLandOrSea = some left) :
    "Sch. 2 para. 2B" ∈ (evalDepartureCore inp).exemptionParagraphs ↔
      widerTransferFrom.toKey ≤ arr.toKey ∧
      toDayNum inp.departureDate - toDayNum arr ≤ transferDays ∧
      left = false := by
  unfold evalDepartureCore evalDepartureExemptions
  rw [hRoute, hArr, hLeft]
  dsimp only
  by_cases hw : widerTransferFrom.toKey ≤ arr.toKey
  · by_cases hd : transferDays < toDayNum inp.departureDate - toDayNum arr
    · have hNotLe : ¬ (toDayNum inp.departureDate - toDayNum arr ≤ transferDays) := by omega
      simp [hw, hd, hNotLe]
    · have hLe : toDayNum inp.departureDate - toDayNum arr ≤ transferDays := by omega
      cases left <;> simp [hw, hd, hLe]
  · simp [hw]

theorem departure_did_not_depart_refund (inp : DepartureInput) (hStayed : inp.didNotDepart = true) :
    (evalDepartureCore inp).taxCents = 0 ∧
    (evalDepartureCore inp).refundableIfPaidCents = (evalDepartureCore inp).rateCents ∧
    (evalDepartureCore inp).refundFrom = some "airline_or_agent" ∧
    (evalDepartureCore inp).refundDaysFromDeparture = none := by
  unfold evalDepartureCore
  simp [hStayed]

theorem departure_tax_plus_refund_equals_rate (inp : DepartureInput) :
    (evalDepartureCore inp).taxCents + (evalDepartureCore inp).refundableIfPaidCents =
      (evalDepartureCore inp).rateCents := by
  unfold evalDepartureCore
  dsimp only
  split
  · simp
  · simp

theorem departure_tax_zero_iff_exempt_or_stayed (inp : DepartureInput) :
    (evalDepartureCore inp).taxCents = 0 ↔
      (evalDepartureCore inp).exempt = true ∨ inp.didNotDepart = true := by
  unfold evalDepartureCore
  dsimp only
  have hPos : 0 < departureRateCents inp.ticketPurchaseDate := by
    unfold departureRateCents
    split <;> decide
  cases hEx : !(evalDepartureExemptions inp).1.isEmpty <;> cases hSt : inp.didNotDepart <;> simp [Nat.ne_of_gt hPos]

theorem departure_refund_platform_routing (inp : DepartureInput)
    (hStayed : inp.didNotDepart = false) (hExempt : (evalDepartureCore inp).exempt = true) :
    (evalDepartureCore inp).refundDaysFromDeparture = some refundDays ∧
    (evalDepartureCore inp).refundFrom = some (departureRefundSource inp.arrivalRoute inp.departureDate) := by
  unfold evalDepartureCore at hExempt ⊢
  dsimp only at hExempt ⊢
  simp [hStayed, hExempt]

theorem departure_schedule_1_mismatch_iff_straddles_cutoff (inp : DepartureInput)
    (hOrd : inp.ticketPurchaseDate.toKey ≤ inp.departureDate.toKey) :
    departureRateCents inp.ticketPurchaseDate ≠ departureRateCents inp.departureDate ↔
      inp.ticketPurchaseDate.toKey < departureCutoff200.toKey ∧
      departureCutoff200.toKey ≤ inp.departureDate.toKey := by
  unfold departureRateCents departureRate120Cents departureRate200Cents
  by_cases hB : departureCutoff200.toKey ≤ inp.ticketPurchaseDate.toKey
  · have hD : departureCutoff200.toKey ≤ inp.departureDate.toKey := by omega
    simp [hB, hD]
  · by_cases hD : departureCutoff200.toKey ≤ inp.departureDate.toKey
    · simp [hB, hD]; omega
    · simp [hB, hD]

/-! ## Strict CLI Parsers -/

private def parseNatStrict (field s : String) : Except String Nat :=
  if s.isEmpty || !s.toList.all Char.isDigit then
    .error s!"Invalid integer for {field}."
  else
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"Invalid integer for {field}."

private def parseIsoStrict (field s : String) : Except String YMD :=
  match parseISO s with
  | some d => if d.toISO == s then .ok d else .error s!"{field} must use YYYY-MM-DD."
  | none => .error s!"Invalid date for {field}."

private def parseFlag (field s : String) : Except String Bool :=
  match s with
  | "0" | "false" => .ok false
  | "1" | "true" => .ok true
  | _ => .error s!"Invalid boolean for {field}."

private def parseOpt {α : Type} (p : String → Except String α) (s : String) : Except String (Option α) :=
  if s == "none" then .ok none else some <$> p s

private def parseNatCsv (field s : String) : Except String (List Nat) :=
  if s.isEmpty then .error s!"Empty list for {field}."
  else (s.splitOn ",").mapM (parseNatStrict field)

private def parseDateCsvOpt (field s : String) : Except String (List YMD) :=
  if s == "none" || s.isEmpty then .ok []
  else (s.splitOn ",").mapM (parseIsoStrict field)

private def parseRoute (s : String) : Except String ArrivalRoute :=
  match ArrivalRoute.all.find? fun r => r.toSlug == s with
  | some r => .ok r
  | none => .error s!"Invalid arrival_route: {s}."

private def optField {α : Type} (k : String) (f : α → String) : Option α → List (String × String)
  | some v => [(k, f v)]
  | none => []

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-! ## CLI: hotel_stay -/

def evalHotelStayCli (checkInStr chargesStr roomsStr hotelRoomsStr nonProfitStr : String) :
    Except String String := do
  let checkIn ← parseIsoStrict "check_in_date" checkInStr
  if checkIn.toKey < hotelTaxStart.toKey then
    throw s!"Hotel tax rates are covered from {hotelTaxStart.toISO}."
  let charges ← parseNatCsv "nightly_charges_cents" chargesStr
  if charges.isEmpty || maxNights < charges.length then
    throw s!"nightly_charges_cents must list 1 to {maxNights} nights."
  if charges.any fun c => maxNightlyCents < c then
    throw s!"nightly_charges_cents out of range (0..{maxNightlyCents})."
  let roomsOpt ← parseOpt (parseNatStrict "rooms_booked") roomsStr
  let rooms := roomsOpt.getD 1
  if rooms < 1 || maxRooms < rooms then
    throw s!"rooms_booked out of range (1..{maxRooms})."
  let hotelRooms ← parseOpt (parseNatStrict "hotel_room_count") hotelRoomsStr
  match hotelRooms with
  | some rc => if maxHotelRoomCount < rc then throw s!"hotel_room_count out of range (0..{maxHotelRoomCount})."
  | none => pure ()
  let nonProfit ← parseFlag "non_profit_society" nonProfitStr
  let r := evalHotelStayCore {
    checkInDate := checkIn
    charges := charges
    roomsBooked := rooms
    hotelRoomCount := hotelRooms
    nonProfitSociety := nonProfit
  }
  let qJson := r.quarters.map fun q =>
    jObj [
      ("quarter_end_date", jStr q.quarterEndDate.toISO),
      ("nights", jNat q.nights),
      ("rate_bps", jNat q.rateBps),
      ("taxable_charges_cents", jNat q.taxableChargesCents),
      ("tax_cents", jNat q.taxCents)
    ]
  return jObj [
    ("ok", jBool true),
    ("mode", jStr "hotel_stay"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr (hotelStayLeanTheorems.map jStr)),
    ("rule_id", jStr "cap348.hotel_accommodation_tax"),
    ("check_in_date", jStr checkIn.toISO),
    ("check_out_date", jStr r.checkOutDate.toISO),
    ("nights", jNat r.nights),
    ("rooms_booked", jNat r.roomsBooked),
    ("exemptions", jArr (r.exemptions.map jStr)),
    ("nights_under_minimum_charge", jNat r.nightsUnderMinCharge),
    ("total_charges_cents", jNat r.totalChargesCents),
    ("taxable_charges_cents", jNat r.taxableChargesCents),
    ("tax_cents", jNat r.taxCents),
    ("quarters", jArr qJson)
  ]

private def runHotelStayCli : List String → IO UInt32
  | [checkIn, charges, rooms, hotelRooms, nonProfit] =>
    runCli (evalHotelStayCli checkIn charges rooms hotelRooms nonProfit)
  | _ => do
    IO.eprintln "Usage: hk-rules hat-stay <check_in_date> <nightly_charges_csv> <rooms_booked|none> <hotel_room_count|none> <non_profit_society>"
    return 1

/-! ## CLI: hotel_return -/

def evalHotelReturnCli (qEndStr chargesStr hotelRoomsStr nonProfitStr paidStr sentStr weatherStr holsStr : String) :
    Except String String := do
  let qEnd ← parseIsoStrict "quarter_end_date" qEndStr
  if qEnd != quarterEnd qEnd then
    throw "quarter_end_date must be 31 March, 30 June, 30 September or 31 December."
  if qEnd.toKey < hotelTaxStart.toKey then
    throw s!"Hotel tax rates are covered from {hotelTaxStart.toISO}."
  let charges ← parseNatStrict "taxable_charges_cents" chargesStr
  if maxReturnChargesCents < charges then
    throw s!"taxable_charges_cents out of range (0..{maxReturnChargesCents})."
  let hotelRooms ← parseOpt (parseNatStrict "hotel_room_count") hotelRoomsStr
  match hotelRooms with
  | some rc => if maxHotelRoomCount < rc then throw s!"hotel_room_count out of range (0..{maxHotelRoomCount})."
  | none => pure ()
  let nonProfit ← parseFlag "non_profit_society" nonProfitStr
  let paid ← parseOpt (parseIsoStrict "paid_date") paidStr
  let sent ← parseOpt (parseIsoStrict "return_sent_date") sentStr
  match paid with
  | some d => if d.toKey ≤ qEnd.toKey then throw "paid_date and return_sent_date must be after the quarter ends."
  | none => pure ()
  match sent with
  | some d => if d.toKey ≤ qEnd.toKey then throw "paid_date and return_sent_date must be after the quarter ends."
  | none => pure ()
  let weather ← parseDateCsvOpt "severe_weather_dates" weatherStr
  if maxWeatherDates < weather.length then
    throw s!"severe_weather_dates must list at most {maxWeatherDates} dates."
  let hols ← parseDateCsvOpt "holidays" holsStr
  let r ← evalHotelReturnCore {
    quarterEndDate := qEnd
    taxableChargesCents := charges
    hotelRoomCount := hotelRooms
    nonProfitSociety := nonProfit
    paidDate := paid
    returnSentDate := sent
    severeWeatherDates := weather
  } (hols.map toDayNum)
  let tier := if r.steppedDown then "tier1_official_vectors" else "tier3_lean4_proved"
  let thms := if r.steppedDown then [] else hotelReturnLeanTheorems
  return jObj ([
    ("ok", jBool true),
    ("mode", jStr "hotel_return"),
    ("verification_tier", jStr tier),
    ("lean_theorems", jArr (thms.map jStr)),
    ("rule_id", jStr "cap348.quarterly_return"),
    ("quarter_end_date", jStr qEnd.toISO),
    ("rate_bps", jNat r.rateBps),
    ("exemptions", jArr (r.exemptions.map jStr)),
    ("return_required", jBool r.returnRequired),
    ("tax_cents", jNat r.taxCents)] ++
    optField "day_14" (fun d => jStr d.toISO) r.day14 ++
    optField "due_date" (fun d => jStr d.toISO) r.dueDate ++
    optField "paid_on_time" jBool r.paidOnTime ++
    optField "return_sent_on_time" jBool r.returnSentOnTime ++
    optField "maximum_fine_cents" jNat r.maximumFineCents)

private def runHotelReturnCli : List String → IO UInt32
  | [qEnd, charges, hotelRooms, nonProfit, paid, sent, weather, hols] =>
    runCli (evalHotelReturnCli qEnd charges hotelRooms nonProfit paid sent weather hols)
  | _ => do
    IO.eprintln "Usage: hk-rules hat-return <quarter_end_date> <taxable_charges_cents> <hotel_room_count|none> <non_profit_society> <paid_date|none> <return_sent_date|none> <severe_weather_csv|none> <holidays_csv|none>"
    return 1

/-! ## CLI: departure -/

def evalDepartureCli (boughtStr depStr ageStr routeStr arrStr leftStr stayedStr : String) :
    Except String String := do
  let bought ← parseIsoStrict "ticket_purchase_date" boughtStr
  let dep ← parseIsoStrict "departure_date" depStr
  if bought.toKey < departureMinBought.toKey || dep.toKey < departureSch2From.toKey then
    throw s!"Covers tickets bought from {departureMinBought.toISO} for departures from {departureSch2From.toISO}."
  if dep.toKey < bought.toKey then
    throw "ticket_purchase_date cannot be after departure_date."
  let age ← parseNatStrict "age_years" ageStr
  if maxAgeYears < age then
    throw s!"age_years out of range (0..{maxAgeYears})."
  let route ← parseRoute routeStr
  let arr ← parseOpt (parseIsoStrict "arrival_date") arrStr
  let left ← parseOpt (parseFlag "left_by_land_or_sea") leftStr
  let stayed ← parseFlag "did_not_depart" stayedStr
  if route == .byAir || route == .byLandOrSea then
    match arr with
    | none => throw s!"arrival_date is required for {route.toSlug}."
    | some a => if dep.toKey < a.toKey then throw "arrival_date cannot be after departure_date."
    if route == .byLandOrSea && left.isNone then
      throw "left_by_land_or_sea is required for by_land_or_sea."
  else if arr.isSome then
    throw "arrival_date is only for by_air and by_land_or_sea."
  if route != .byLandOrSea && left.isSome then
    throw "left_by_land_or_sea is only for by_land_or_sea."
  let r := evalDepartureCore {
    ticketPurchaseDate := bought
    departureDate := dep
    ageYears := age
    arrivalRoute := route
    arrivalDate := arr
    leftByLandOrSea := left
    didNotDepart := stayed
  }
  let tier := if r.steppedDown then "tier1_official_vectors" else "tier3_lean4_proved"
  let thms := if r.steppedDown then [] else departureLeanTheorems
  let whyJson := match r.transferNotExemptReason with | some s => jStr s | none => "null"
  return jObj ([
    ("ok", jBool true),
    ("mode", jStr "departure"),
    ("verification_tier", jStr tier),
    ("lean_theorems", jArr (thms.map jStr)),
    ("rule_id", jStr "cap140.air_passenger_departure_tax"),
    ("ticket_purchase_date", jStr bought.toISO),
    ("departure_date", jStr dep.toISO),
    ("rate_cents", jNat r.rateCents),
    ("exempt", jBool r.exempt),
    ("exemption_paragraphs", jArr (r.exemptionParagraphs.map jStr)),
    ("transfer_not_exempt_reason", whyJson),
    ("tax_cents", jNat r.taxCents),
    ("refundable_if_paid_cents", jNat r.refundableIfPaidCents)] ++
    optField "refund_from" jStr r.refundFrom ++
    optField "refund_days_from_departure" jNat r.refundDaysFromDeparture ++
    optField "schedule_1_amount_on_departure_cents" jNat r.schedule1OnDepartureCents)

private def runDepartureCli : List String → IO UInt32
  | [bought, dep, age, route, arr, left, stayed] =>
    runCli (evalDepartureCli bought dep age route arr left stayed)
  | _ => do
    IO.eprintln "Usage: hk-rules apdt-departure <ticket_purchase_date> <departure_date> <age_years> <arrival_route> <arrival_date|none> <left_by_land_or_sea|none> <did_not_depart>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("hat-stay", runHotelStayCli),
  ("hat-return", runHotelReturnCli),
  ("apdt-departure", runDepartureCli)
]

end HKRules.Rules.IRD.HatApdt
