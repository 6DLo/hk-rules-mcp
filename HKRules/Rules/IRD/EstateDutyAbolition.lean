/-
  HKRules.Rules.IRD.EstateDutyAbolition
  Clean-room formalization of the Hong Kong Estate Duty Ordinance (Cap. 111)
  s. 2 commencement (1916-01-01) and abolition cutoff (2006-02-11),
  transitional Schedule 1 Part 25 flat HK$100 nominal duty (no s. 32 relief;
  s. 16(1) doubles to HK$200 per Ord. No. 21 of 2005 s. 9), legacy Schedule 1
  Parts 22-24 slab scales with s. 32 marginal relief, s. 12(6) unpaid-duty
  interest, and s. 31 quick succession relief:
  - s. 2 window: 1916-01-01 <= date_of_death < 2006-02-11
  - Abolition cutoff: 2006-02-11 (Ord. No. 21 of 2005; L.N. 210 of 2005)
    * Post-abolition probate route: Cap. 10 Pt. VA (ss. 60B-60E)
  - Schedule 1 Part 25 (2005-07-15..2006-02-10): exempt <= HK$7.5M,
    flat HK$100 nominal duty above HK$7.5M (s. 20A; s. 32 unamended and does
    not apply; s. 16(1) "or amount" doubles HK$100 to HK$200 when delayed)
  - Schedule 1 Part 24 (1998-04-01..2005-07-14): 0/5/10/15% slab + s. 32
  - Schedule 1 Part 23 (1997-04-01..1998-03-31): 0/6/12/18% slab + s. 32
  - Schedule 1 Part 22 (1996-04-01..1997-03-31): 0/6/12/18% slab + s. 32
  - 1916-01-01..1996-03-31 steps down honestly to tier1_official_vectors
    (s. 16 deadline computed when affidavit supplied; out-of-scope booleans null)
  - s. 12(6) simple interest (actual/365): 4% p.a. first 6 months, 8% after
    (zero pre-1916-01-01 and post-abolition; pre-1996-04-01 steps down)
  - s. 31 quick succession relief (leasehold or unincorporated business only):
    50/40/30/20/10% within 1/2/3/4/5 years; denied if first death < 1916-01-01

  Pure Lean 4.36.0 formalization with zero external dependencies and exact Nat arithmetic.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.IRD.EstateDutyAbolition

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

def edRuleId : String :=
  "tax.cap111.estate_duty_abolition"

def edTierProved : String :=
  "tier3_lean4_proved"

def edTierStepDown : String :=
  "tier1_official_vectors"

def commencementDate : YMD := { year := 1916, month := 1, day := 1 }
def part22Start : YMD := { year := 1996, month := 4, day := 1 }
def part23Start : YMD := { year := 1997, month := 4, day := 1 }
def part24Start : YMD := { year := 1998, month := 4, day := 1 }
def part25Start : YMD := { year := 2005, month := 7, day := 15 }
def abolitionDate : YMD := { year := 2006, month := 2, day := 11 }

def nominalPart25Cents : Nat := 10000
def part25ExemptFloorCents : Nat := 750000000

def edDutyTheorems : List String := [
  "HKRules.Rules.IRD.EstateDutyAbolition.pre_commencement_always_zero_duty",
  "HKRules.Rules.IRD.EstateDutyAbolition.post_abolition_always_zero_duty",
  "HKRules.Rules.IRD.EstateDutyAbolition.pre_abolition_exempt_at_or_below_floor",
  "HKRules.Rules.IRD.EstateDutyAbolition.s32_marginal_relief_never_exceeds_raw",
  "HKRules.Rules.IRD.EstateDutyAbolition.s32_marginal_relief_never_exceeds_cap",
  "HKRules.Rules.IRD.EstateDutyAbolition.part25_transitional_bounded_by_hk100",
  "HKRules.Rules.IRD.EstateDutyAbolition.part25_exact_hk100_above_floor",
  "HKRules.Rules.IRD.EstateDutyAbolition.estate_duty_monotone_within_part",
  "HKRules.Rules.IRD.EstateDutyAbolition.s16_double_duty_exact_two_times",
  "HKRules.Rules.IRD.EstateDutyAbolition.s16_doubles_part25_nominal_when_delayed",
  "HKRules.Rules.IRD.EstateDutyAbolition.s16_foreign_grant_gives_longer_window",
  "HKRules.Rules.IRD.EstateDutyAbolition.s16_abolished_never_penalizes"
]

def edInterestTheorems : List String := [
  "HKRules.Rules.IRD.EstateDutyAbolition.s12_6_pre_commencement_always_zero_interest",
  "HKRules.Rules.IRD.EstateDutyAbolition.s12_6_abolished_always_zero_interest",
  "HKRules.Rules.IRD.EstateDutyAbolition.s12_6_interest_zero_when_unpaid_zero",
  "HKRules.Rules.IRD.EstateDutyAbolition.s12_6_phase_days_partition_total"
]

def edQsrTheorems : List String := [
  "HKRules.Rules.IRD.EstateDutyAbolition.s31_pre_commencement_first_death_never_relieved",
  "HKRules.Rules.IRD.EstateDutyAbolition.s31_abolished_second_death_zero_duty",
  "HKRules.Rules.IRD.EstateDutyAbolition.s31_company_shares_never_relieved",
  "HKRules.Rules.IRD.EstateDutyAbolition.s31_relief_bounded_by_50pct",
  "HKRules.Rules.IRD.EstateDutyAbolition.s31_relief_pct_antitone_in_window"
]

/-- Modes supported by the Cap. 111 Estate Duty plugin. -/
inductive Mode where
  | estateDutyEval
  | interestCheck
  | quickSuccessionRelief
  deriving Repr, DecidableEq

def Mode.toSlug : Mode → String
  | .estateDutyEval => "estate_duty_eval"
  | .interestCheck => "interest_check"
  | .quickSuccessionRelief => "quick_succession_relief"

def parseMode (s : String) : Option Mode :=
  match s with
  | "estate_duty_eval" => some .estateDutyEval
  | "interest_check" => some .interestCheck
  | "quick_succession_relief" => some .quickSuccessionRelief
  | _ => none

/-- Historical Schedule 1 Parts covered by this module. -/
inductive SchedulePart where
  | part22
  | part23
  | part24
  | part25
  deriving Repr, DecidableEq

def SchedulePart.regimeSlug : SchedulePart → String
  | .part22 => "legacy_part22_1996_1997"
  | .part23 => "legacy_part23_1997_1998"
  | .part24 => "legacy_part24_1998_2005"
  | .part25 => "transitional_part25_2005_2006"

def SchedulePart.citation : SchedulePart → String
  | .part22 => "Cap. 111 Sch. 1 Pt. 22 & s. 32; Ord. No. 27 of 1996"
  | .part23 => "Cap. 111 Sch. 1 Pt. 23 & s. 32; Ord. No. 44 of 1997"
  | .part24 => "Cap. 111 Sch. 1 Pt. 24 & s. 32"
  | .part25 => "Cap. 111 Sch. 1 Pt. 25, s. 20A & s. 16(1); Ord. No. 21 of 2005 s. 9; L.N. 210 of 2005"

def SchedulePart.exemptFloorCents : SchedulePart → Nat
  | .part22 => 650000000
  | .part23 => 700000000
  | .part24 => 750000000
  | .part25 => 750000000

/-- Property categories for Cap. 111 s. 31 quick succession relief. -/
inductive PropertyKind where
  | leaseholdProperty
  | unincorporatedBusiness
  | companySharesOrOther
  deriving Repr, DecidableEq

def PropertyKind.toSlug : PropertyKind → String
  | .leaseholdProperty => "leasehold_property"
  | .unincorporatedBusiness => "unincorporated_business"
  | .companySharesOrOther => "company_shares_or_other"

def parsePropertyKind (s : String) : Option PropertyKind :=
  match s with
  | "leasehold_property" => some .leaseholdProperty
  | "unincorporated_business" => some .unincorporatedBusiness
  | "company_shares_or_other" => some .companySharesOrOther
  | _ => none

def PropertyKind.eligibleS31 : PropertyKind → Bool
  | .leaseholdProperty => true
  | .unincorporatedBusiness => true
  | .companySharesOrOther => false

/-- Cap. 111 s. 2 lower boundary: Ordinance applies only on/after 1916-01-01. -/
def isPreCommencement (d : YMD) : Bool :=
  decide (d.toKey < commencementDate.toKey)

/-- Strict abolition check: Cap. 111 does not apply to deaths on/after 2006-02-11. -/
def isAbolished (d : YMD) : Bool :=
  decide (abolitionDate.toKey ≤ d.toKey)

/-- Map date of death into Schedule 1 Parts 22..25 (none if pre-1996-04-01 or abolished). -/
def partOfDate (d : YMD) : Option SchedulePart :=
  let k := d.toKey
  if k ≥ abolitionDate.toKey then none
  else if k ≥ part25Start.toKey then some .part25
  else if k ≥ part24Start.toKey then some .part24
  else if k ≥ part23Start.toKey then some .part23
  else if k ≥ part22Start.toKey then some .part22
  else none

/-- Exact slab parameters `(ratePct, lowerCents, lowerMaxDutyCents)` for a Part 22..25 value. -/
structure SlabEval where
  bandRatePct : Nat
  rawDutyCents : Nat
  marginalCapCents : Nat
  dutyCents : Nat
  s32Applied : Bool
  s32SavingCents : Nat
  deriving Repr, DecidableEq

private def evalThreeBand (v f b1 b2 r1 r2 r3 m1 m2 : Nat) : SlabEval :=
  if v ≤ f then
    { bandRatePct := 0
      rawDutyCents := 0
      marginalCapCents := 0
      dutyCents := 0
      s32Applied := false
      s32SavingCents := 0 }
  else if v ≤ b1 then
    let raw := (v * r1) / 100
    let cap := v - f
    if cap < raw then
      { bandRatePct := r1, rawDutyCents := raw, marginalCapCents := cap,
        dutyCents := cap, s32Applied := true, s32SavingCents := raw - cap }
    else
      { bandRatePct := r1, rawDutyCents := raw, marginalCapCents := cap,
        dutyCents := raw, s32Applied := false, s32SavingCents := 0 }
  else if v ≤ b2 then
    let raw := (v * r2) / 100
    let cap := m1 + (v - b1)
    if cap < raw then
      { bandRatePct := r2, rawDutyCents := raw, marginalCapCents := cap,
        dutyCents := cap, s32Applied := true, s32SavingCents := raw - cap }
    else
      { bandRatePct := r2, rawDutyCents := raw, marginalCapCents := cap,
        dutyCents := raw, s32Applied := false, s32SavingCents := 0 }
  else
    let raw := (v * r3) / 100
    let cap := m2 + (v - b2)
    if cap < raw then
      { bandRatePct := r3, rawDutyCents := raw, marginalCapCents := cap,
        dutyCents := cap, s32Applied := true, s32SavingCents := raw - cap }
    else
      { bandRatePct := r3, rawDutyCents := raw, marginalCapCents := cap,
        dutyCents := raw, s32Applied := false, s32SavingCents := 0 }

/-- Evaluate Schedule 1 Parts 22..24 (with s. 32 relief) and Part 25 (flat HK$100, no s. 32). -/
def evalPartDuty (p : SchedulePart) (v : Nat) : SlabEval :=
  match p with
  | .part22 => evalThreeBand v 650000000 800000000 950000000 6 12 18 48000000 114000000
  | .part23 => evalThreeBand v 700000000 850000000 1000000000 6 12 18 51000000 120000000
  | .part24 => evalThreeBand v 750000000 900000000 1050000000 5 10 15 45000000 105000000
  | .part25 =>
    if v ≤ part25ExemptFloorCents then
      { bandRatePct := 0
        rawDutyCents := 0
        marginalCapCents := 0
        dutyCents := 0
        s32Applied := false
        s32SavingCents := 0 }
    else
      { bandRatePct := 0
        rawDutyCents := nominalPart25Cents
        marginalCapCents := nominalPart25Cents
        dutyCents := nominalPart25Cents
        s32Applied := false
        s32SavingCents := 0 }

/-- Core s. 2 / abolition-routed duty cents (0 pre-1916-01-01, post-2006-02-11, or out-of-scope). -/
def evalCoreDutyCents (d : YMD) (v : Nat) : Nat :=
  if isPreCommencement d || isAbolished d then 0
  else
    match partOfDate d with
    | some p => (evalPartDuty p v).dutyCents
    | none => 0

/-- Cap. 111 s. 16(1) statutory affidavit lodgment window in calendar months. -/
def s16LimitMonths (foreignGrantObtained : Bool) : Nat :=
  if foreignGrantObtained then 18 else 12

def doubleDuty (dutyCents : Nat) : Nat :=
  2 * dutyCents

/-- s. 16(1) doubling applies across Parts 22..25 (incl. Pt. 25 via Ord. No. 21 of 2005 s. 9). -/
def s16Applies (d : YMD) (delayed : Bool) (baseDutyCents : Nat) : Bool :=
  if isPreCommencement d || isAbolished d then false
  else
    match partOfDate d with
    | some _ => delayed && (baseDutyCents > 0)
    | none => false

/-- Exact proleptic Gregorian day number shifted so 1900-01-01 is positive in Nat. -/
def civilDayNat (d : YMD) : Nat :=
  let y := if d.month ≤ 2 then d.year - 1 else d.year
  let era := y / 400
  let yoe := y - era * 400
  let mp := if d.month > 2 then d.month - 3 else d.month + 9
  let doy := (153 * mp + 2) / 5 + d.day - 1
  let doe := yoe * 365 + yoe / 4 - yoe / 100 + doy
  era * 146097 + doe

def daysBetween (a b : YMD) : Nat :=
  if b.toKey ≥ a.toKey then civilDayNat b - civilDayNat a else 0

/-- Add `months` calendar months to `d`, clamping day-of-month to target month length. -/
def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let totalM := (d.year * 12 + (d.month - 1)) + months
  let ny := totalM / 12
  let nm := (totalM % 12) + 1
  let nd := Nat.min d.day (daysInMonth ny nm)
  { year := ny, month := nm, day := nd }

/-- Result of Cap. 111 s. 12(6) interest evaluation (actual/365 simple interest). -/
structure InterestResult where
  preCommencement : Bool
  abolished : Bool
  totalDays : Nat
  phase1Days : Nat
  phase2Days : Nat
  phase1InterestCents : Nat
  phase2InterestCents : Nat
  totalInterestCents : Nat
  totalPayableCents : Nat
  deriving Repr, DecidableEq

def evalInterest (dod pay : YMD) (unpaidCents : Nat) : InterestResult :=
  if isPreCommencement dod then
    { preCommencement := true
      abolished := false
      totalDays := 0
      phase1Days := 0
      phase2Days := 0
      phase1InterestCents := 0
      phase2InterestCents := 0
      totalInterestCents := 0
      totalPayableCents := 0 }
  else if isAbolished dod then
    { preCommencement := false
      abolished := true
      totalDays := 0
      phase1Days := 0
      phase2Days := 0
      phase1InterestCents := 0
      phase2InterestCents := 0
      totalInterestCents := 0
      totalPayableCents := 0 }
  else
    let sixMonth := addMonthsClamped dod 6
    let total := daysBetween dod pay
    let sixMonthDays := daysBetween dod sixMonth
    let p1Days := Nat.min total sixMonthDays
    let p2Days := total - p1Days
    let p1Int := (unpaidCents * 4 * p1Days) / (100 * 365)
    let p2Int := (unpaidCents * 8 * p2Days) / (100 * 365)
    let totInt := p1Int + p2Int
    { preCommencement := false
      abolished := false
      totalDays := total
      phase1Days := p1Days
      phase2Days := p2Days
      phase1InterestCents := p1Int
      phase2InterestCents := p2Int
      totalInterestCents := totInt
      totalPayableCents := unpaidCents + totInt }

/-- Year-band index `1..5` (or `6` if beyond 5 years) for Cap. 111 s. 31 relief. -/
def s31BandIndex (d1 d2 : YMD) : Nat :=
  let k := d2.toKey
  if k ≤ (addMonthsClamped d1 12).toKey then 1
  else if k ≤ (addMonthsClamped d1 24).toKey then 2
  else if k ≤ (addMonthsClamped d1 36).toKey then 3
  else if k ≤ (addMonthsClamped d1 48).toKey then 4
  else if k ≤ (addMonthsClamped d1 60).toKey then 5
  else 6

def s31BandPct (band : Nat) : Nat :=
  match band with
  | 1 => 50
  | 2 => 40
  | 3 => 30
  | 4 => 20
  | 5 => 10
  | _ => 0

structure QsrResult where
  abolished : Bool
  estateDutyApplies : Bool
  eligible : Bool
  bandIndex : Nat
  reliefPct : Nat
  reliefCents : Nat
  netDutyCents : Nat
  denialReason : Option String
  deriving Repr, DecidableEq

def evalQsr (d1 d2 : YMD) (pk : PropertyKind) (dutyCents : Nat) : QsrResult :=
  if isAbolished d2 then
    { abolished := true
      estateDutyApplies := false
      eligible := false
      bandIndex := 0
      reliefPct := 0
      reliefCents := 0
      netDutyCents := 0
      denialReason := none }
  else if isPreCommencement d1 then
    let d2Applies := !(isPreCommencement d2)
    { abolished := false
      estateDutyApplies := d2Applies
      eligible := false
      bandIndex := 0
      reliefPct := 0
      reliefCents := 0
      netDutyCents := if d2Applies then dutyCents else 0
      denialReason := some "first_death_pre_cap111_commencement_s2" }
  else if !pk.eligibleS31 then
    { abolished := false
      estateDutyApplies := true
      eligible := false
      bandIndex := 0
      reliefPct := 0
      reliefCents := 0
      netDutyCents := dutyCents
      denialReason := some "property_not_leasehold_or_business_s31" }
  else
    let band := s31BandIndex d1 d2
    let pct := s31BandPct band
    if pct == 0 then
      { abolished := false
        estateDutyApplies := true
        eligible := false
        bandIndex := band
        reliefPct := 0
        reliefCents := 0
        netDutyCents := dutyCents
        denialReason := some "exceeds_5_year_window_s31" }
    else
      let relief := (dutyCents * pct) / 100
      { abolished := false
        estateDutyApplies := true
        eligible := true
        bandIndex := band
        reliefPct := pct
        reliefCents := relief
        netDutyCents := dutyCents - relief
        denialReason := none }

/-! ## Universal General-Property Theorems -/

private theorem evalThreeBand_le_raw (v f b1 b2 r1 r2 r3 m1 m2 : Nat) :
    (evalThreeBand v f b1 b2 r1 r2 r3 m1 m2).dutyCents ≤
      (evalThreeBand v f b1 b2 r1 r2 r3 m1 m2).rawDutyCents := by
  unfold evalThreeBand
  by_cases hf : v ≤ f
  · simp [hf]
  · by_cases h1 : v ≤ b1
    · simp only [hf, h1, ↓reduceIte]
      by_cases hc : v - f < v * r1 / 100 <;> simp [hc] <;> omega
    · by_cases h2 : v ≤ b2
      · simp only [hf, h1, h2, ↓reduceIte]
        by_cases hc : m1 + (v - b1) < v * r2 / 100 <;> simp [hc] <;> omega
      · simp only [hf, h1, h2, ↓reduceIte]
        by_cases hc : m2 + (v - b2) < v * r3 / 100 <;> simp [hc] <;> omega

private theorem evalThreeBand_le_cap (v f b1 b2 r1 r2 r3 m1 m2 : Nat) :
    (evalThreeBand v f b1 b2 r1 r2 r3 m1 m2).dutyCents ≤
      (evalThreeBand v f b1 b2 r1 r2 r3 m1 m2).marginalCapCents := by
  unfold evalThreeBand
  by_cases hf : v ≤ f
  · simp [hf]
  · by_cases h1 : v ≤ b1
    · simp only [hf, h1, ↓reduceIte]
      by_cases hc : v - f < v * r1 / 100 <;> simp [hc] <;> omega
    · by_cases h2 : v ≤ b2
      · simp only [hf, h1, h2, ↓reduceIte]
        by_cases hc : m1 + (v - b1) < v * r2 / 100 <;> simp [hc] <;> omega
      · simp only [hf, h1, h2, ↓reduceIte]
        by_cases hc : m2 + (v - b2) < v * r3 / 100 <;> simp [hc] <;> omega

private theorem evalThreeBand_zero_le_floor (v f b1 b2 r1 r2 r3 m1 m2 : Nat) (h : v ≤ f) :
    (evalThreeBand v f b1 b2 r1 r2 r3 m1 m2).dutyCents = 0 := by
  unfold evalThreeBand
  simp [h]

private theorem evalThreeBand_mono_aux
    (v1 v2 f b1 b2 r1 r2 r3 m1 m2 : Nat)
    (hb1b2 : b1 ≤ b2)
    (h1 : b1 * r1 / 100 = m1)
    (h2 : b2 * r2 / 100 = m2)
    (hcap1 : m1 ≤ b1 * r2 / 100)
    (hcap2 : m2 ≤ b2 * r3 / 100)
    (h12 : v1 ≤ v2) :
    (evalThreeBand v1 f b1 b2 r1 r2 r3 m1 m2).dutyCents ≤
      (evalThreeBand v2 f b1 b2 r1 r2 r3 m1 m2).dutyCents := by
  have hd1 : ∀ v, v ≤ f → (evalThreeBand v f b1 b2 r1 r2 r3 m1 m2).dutyCents = 0 := by
    intro v hv; unfold evalThreeBand; simp [hv]
  have hd_b1 : ∀ v, ¬(v ≤ f) → v ≤ b1 →
      (evalThreeBand v f b1 b2 r1 r2 r3 m1 m2).dutyCents = Nat.min (v * r1 / 100) (v - f) := by
    intro v hvf hvb1; unfold evalThreeBand; simp only [hvf, hvb1, ↓reduceIte]
    by_cases hc : v - f < v * r1 / 100
    · simp only [hc, ↓reduceIte]; exact (Nat.min_eq_right (Nat.le_of_lt hc)).symm
    · simp only [hc, ↓reduceIte]; exact (Nat.min_eq_left (Nat.le_of_not_gt hc)).symm
  have hd_b2 : ∀ v, ¬(v ≤ f) → ¬(v ≤ b1) → v ≤ b2 →
      (evalThreeBand v f b1 b2 r1 r2 r3 m1 m2).dutyCents = Nat.min (v * r2 / 100) (m1 + (v - b1)) := by
    intro v hvf hvb1 hvb2; unfold evalThreeBand; simp only [hvf, hvb1, hvb2, ↓reduceIte]
    by_cases hc : m1 + (v - b1) < v * r2 / 100
    · simp only [hc, ↓reduceIte]; exact (Nat.min_eq_right (Nat.le_of_lt hc)).symm
    · simp only [hc, ↓reduceIte]; exact (Nat.min_eq_left (Nat.le_of_not_gt hc)).symm
  have hd_b3 : ∀ v, ¬(v ≤ f) → ¬(v ≤ b1) → ¬(v ≤ b2) →
      (evalThreeBand v f b1 b2 r1 r2 r3 m1 m2).dutyCents = Nat.min (v * r3 / 100) (m2 + (v - b2)) := by
    intro v hvf hvb1 hvb2; unfold evalThreeBand; simp only [hvf, hvb1, hvb2, ↓reduceIte]
    by_cases hc : m2 + (v - b2) < v * r3 / 100
    · simp only [hc, ↓reduceIte]; exact (Nat.min_eq_right (Nat.le_of_lt hc)).symm
    · simp only [hc, ↓reduceIte]; exact (Nat.min_eq_left (Nat.le_of_not_gt hc)).symm
  by_cases hv1f : v1 ≤ f
  · rw [hd1 v1 hv1f]; exact Nat.zero_le _
  · have hv2f : ¬(v2 ≤ f) := by omega
    by_cases hv1b1 : v1 ≤ b1
    · rw [hd_b1 v1 hv1f hv1b1]
      by_cases hv2b1 : v2 ≤ b1
      · rw [hd_b1 v2 hv2f hv2b1]
        have hm : v1 * r1 / 100 ≤ v2 * r1 / 100 :=
          Nat.div_le_div_right (Nat.mul_le_mul_right r1 h12)
        have hmin1 := Nat.min_le_left (v1 * r1 / 100) (v1 - f)
        have hmin2 := Nat.min_le_right (v1 * r1 / 100) (v1 - f)
        exact Nat.le_min.mpr ⟨Nat.le_trans hmin1 hm, Nat.le_trans hmin2 (by omega)⟩
      · have h_v1_le_m1 : v1 * r1 / 100 ≤ m1 := by
          rw [← h1]
          exact Nat.div_le_div_right (Nat.mul_le_mul_right r1 hv1b1)
        have h_v1_le_b1r2 : v1 * r1 / 100 ≤ v2 * r2 / 100 := by
          have : b1 * r2 / 100 ≤ v2 * r2 / 100 :=
            Nat.div_le_div_right (Nat.mul_le_mul_right r2 (by omega))
          exact Nat.le_trans h_v1_le_m1 (Nat.le_trans hcap1 this)
        have hmin1 := Nat.min_le_left (v1 * r1 / 100) (v1 - f)
        by_cases hv2b2 : v2 ≤ b2
        · rw [hd_b2 v2 hv2f hv2b1 hv2b2]
          exact Nat.le_min.mpr ⟨Nat.le_trans hmin1 h_v1_le_b1r2, Nat.le_trans hmin1 (by omega)⟩
        · rw [hd_b3 v2 hv2f hv2b1 hv2b2]
          have h_m1_le_m2 : m1 ≤ m2 := by
            rw [← h2]
            have : b1 * r2 / 100 ≤ b2 * r2 / 100 :=
              Nat.div_le_div_right (Nat.mul_le_mul_right r2 hb1b2)
            exact Nat.le_trans hcap1 this
          have h_v1_le_v2r3 : v1 * r1 / 100 ≤ v2 * r3 / 100 := by
            have : b2 * r3 / 100 ≤ v2 * r3 / 100 :=
              Nat.div_le_div_right (Nat.mul_le_mul_right r3 (by omega))
            exact Nat.le_trans h_v1_le_m1 (Nat.le_trans h_m1_le_m2 (Nat.le_trans hcap2 this))
          exact Nat.le_min.mpr ⟨Nat.le_trans hmin1 h_v1_le_v2r3, Nat.le_trans hmin1 (by omega)⟩
    · have hv2b1 : ¬(v2 ≤ b1) := by omega
      by_cases hv1b2 : v1 ≤ b2
      · rw [hd_b2 v1 hv1f hv1b1 hv1b2]
        have hmin1 := Nat.min_le_left (v1 * r2 / 100) (m1 + (v1 - b1))
        have hmin2 := Nat.min_le_right (v1 * r2 / 100) (m1 + (v1 - b1))
        by_cases hv2b2 : v2 ≤ b2
        · rw [hd_b2 v2 hv2f hv2b1 hv2b2]
          have hm : v1 * r2 / 100 ≤ v2 * r2 / 100 :=
            Nat.div_le_div_right (Nat.mul_le_mul_right r2 h12)
          exact Nat.le_min.mpr ⟨Nat.le_trans hmin1 hm, Nat.le_trans hmin2 (by omega)⟩
        · rw [hd_b3 v2 hv2f hv2b1 hv2b2]
          have h_v1_le_m2 : v1 * r2 / 100 ≤ m2 := by
            rw [← h2]
            exact Nat.div_le_div_right (Nat.mul_le_mul_right r2 hv1b2)
          have h_v1_le_v2r3 : v1 * r2 / 100 ≤ v2 * r3 / 100 := by
            have : b2 * r3 / 100 ≤ v2 * r3 / 100 :=
              Nat.div_le_div_right (Nat.mul_le_mul_right r3 (by omega))
            exact Nat.le_trans h_v1_le_m2 (Nat.le_trans hcap2 this)
          exact Nat.le_min.mpr ⟨Nat.le_trans hmin1 h_v1_le_v2r3, Nat.le_trans hmin1 (by omega)⟩
      · have hv2b2 : ¬(v2 ≤ b2) := by omega
        rw [hd_b3 v1 hv1f hv1b1 hv1b2, hd_b3 v2 hv2f hv2b1 hv2b2]
        have hm : v1 * r3 / 100 ≤ v2 * r3 / 100 :=
          Nat.div_le_div_right (Nat.mul_le_mul_right r3 h12)
        have hmin1 := Nat.min_le_left (v1 * r3 / 100) (m2 + (v1 - b2))
        have hmin2 := Nat.min_le_right (v1 * r3 / 100) (m2 + (v1 - b2))
        exact Nat.le_min.mpr ⟨Nat.le_trans hmin1 hm, Nat.le_trans hmin2 (by omega)⟩

/-- Deaths strictly before Cap. 111 s. 2 commencement (1916-01-01) always incur zero duty. -/
theorem pre_commencement_always_zero_duty (d : YMD) (v : Nat) (h : isPreCommencement d = true) :
    evalCoreDutyCents d v = 0 := by
  simp [evalCoreDutyCents, h]

/-- Post-abolition deaths (on or after 2006-02-11) always incur zero estate duty. -/
theorem post_abolition_always_zero_duty (d : YMD) (v : Nat) (h : isAbolished d = true) :
    evalCoreDutyCents d v = 0 := by
  simp [evalCoreDutyCents, h]

/-- Within Schedule 1 Parts 22..25, estates at or below the exemption floor pay zero duty. -/
theorem pre_abolition_exempt_at_or_below_floor (p : SchedulePart) (v : Nat)
    (h : v ≤ p.exemptFloorCents) :
    (evalPartDuty p v).dutyCents = 0 := by
  cases p with
  | part22 => exact evalThreeBand_zero_le_floor _ _ _ _ _ _ _ _ _ h
  | part23 => exact evalThreeBand_zero_le_floor _ _ _ _ _ _ _ _ _ h
  | part24 => exact evalThreeBand_zero_le_floor _ _ _ _ _ _ _ _ _ h
  | part25 =>
    dsimp only [SchedulePart.exemptFloorCents] at h
    unfold evalPartDuty part25ExemptFloorCents
    simp [h]

/-- Schedule 1 duty never exceeds raw Schedule 1 amount (s. 32 only reduces or preserves duty). -/
theorem s32_marginal_relief_never_exceeds_raw (p : SchedulePart) (v : Nat) :
    (evalPartDuty p v).dutyCents ≤ (evalPartDuty p v).rawDutyCents := by
  cases p with
  | part22 => exact evalThreeBand_le_raw _ _ _ _ _ _ _ _ _
  | part23 => exact evalThreeBand_le_raw _ _ _ _ _ _ _ _ _
  | part24 => exact evalThreeBand_le_raw _ _ _ _ _ _ _ _ _
  | part25 =>
    unfold evalPartDuty nominalPart25Cents part25ExemptFloorCents
    by_cases hf : v ≤ 750000000 <;> simp [hf]

/-- On Parts 22..24 (where s. 32 applies), duty never exceeds the lower-band max plus excess. -/
theorem s32_marginal_relief_never_exceeds_cap (p : SchedulePart) (v : Nat)
    (hp : p ≠ .part25) :
    (evalPartDuty p v).dutyCents ≤ (evalPartDuty p v).marginalCapCents := by
  cases p with
  | part22 => exact evalThreeBand_le_cap _ _ _ _ _ _ _ _ _
  | part23 => exact evalThreeBand_le_cap _ _ _ _ _ _ _ _ _
  | part24 => exact evalThreeBand_le_cap _ _ _ _ _ _ _ _ _
  | part25 => exact absurd rfl hp

/-- Schedule 1 Part 25 transitional estate duty before s. 16 never exceeds HK$100 (10,000 cents). -/
theorem part25_transitional_bounded_by_hk100 (v : Nat) :
    (evalPartDuty .part25 v).dutyCents ≤ 10000 := by
  unfold evalPartDuty nominalPart25Cents part25ExemptFloorCents
  by_cases hf : v ≤ 750000000 <;> simp [hf]

/-- Above HK$7,500,000, Part 25 duty before s. 16 equals flat nominal HK$100 (no s. 32 relief). -/
theorem part25_exact_hk100_above_floor (v : Nat) (h : v > 750000000) :
    (evalPartDuty .part25 v).dutyCents = 10000 ∧
      (evalPartDuty .part25 v).s32Applied = false := by
  unfold evalPartDuty nominalPart25Cents part25ExemptFloorCents
  have h1 : ¬(v ≤ 750000000) := by omega
  simp [h1]

/-- Within every Schedule 1 Part 22..25, duty is monotone non-decreasing in principal value. -/
theorem estate_duty_monotone_within_part (p : SchedulePart) (v1 v2 : Nat) (h : v1 ≤ v2) :
    (evalPartDuty p v1).dutyCents ≤ (evalPartDuty p v2).dutyCents := by
  cases p with
  | part22 =>
    exact evalThreeBand_mono_aux v1 v2 650000000 800000000 950000000 6 12 18 48000000 114000000
      (by decide) (by decide) (by decide) (by decide) (by decide) h
  | part23 =>
    exact evalThreeBand_mono_aux v1 v2 700000000 850000000 1000000000 6 12 18 51000000 120000000
      (by decide) (by decide) (by decide) (by decide) (by decide) h
  | part24 =>
    exact evalThreeBand_mono_aux v1 v2 750000000 900000000 1050000000 5 10 15 45000000 105000000
      (by decide) (by decide) (by decide) (by decide) (by decide) h
  | part25 =>
    unfold evalPartDuty nominalPart25Cents part25ExemptFloorCents
    by_cases h1 : v1 ≤ 750000000
    · simp [h1]
    · have h2 : ¬(v2 ≤ 750000000) := by omega
      simp [h1, h2]

/-- Cap. 111 s. 16(1) late-affidavit penalty exactly doubles base estate duty or nominal amount. -/
theorem s16_double_duty_exact_two_times (dutyCents : Nat) :
    doubleDuty dutyCents = dutyCents + dutyCents := by
  unfold doubleDuty
  omega

/-- Under Ord. No. 21 of 2005 s. 9 ("or amount"), late Part 25 affidavits double HK$100 to HK$200. -/
theorem s16_doubles_part25_nominal_when_delayed (d : YMD) (v : Nat)
    (hp : partOfDate d = some .part25)
    (hpre : isPreCommencement d = false)
    (habol : isAbolished d = false)
    (hv : v > 750000000) :
    s16Applies d true (evalPartDuty .part25 v).dutyCents = true ∧
      doubleDuty (evalPartDuty .part25 v).dutyCents = 20000 := by
  have hd := (part25_exact_hk100_above_floor v hv).1
  simp [s16Applies, hpre, habol, hp, hd, doubleDuty]

/-- Obtaining a foreign grant strictly extends the Cap. 111 s. 16 lodgment window (12m -> 18m). -/
theorem s16_foreign_grant_gives_longer_window :
    s16LimitMonths false < s16LimitMonths true := by
  decide

/-- Post-abolition deaths never trigger Cap. 111 s. 16(1) double-duty penalty. -/
theorem s16_abolished_never_penalizes (d : YMD) (delayed : Bool) (baseDutyCents : Nat)
    (h : isAbolished d = true) :
    s16Applies d delayed baseDutyCents = false := by
  simp [s16Applies, h]

/-- Pre-1916-01-01 deaths always incur zero Cap. 111 s. 12(6) interest. -/
theorem s12_6_pre_commencement_always_zero_interest (dod pay : YMD) (unpaidCents : Nat)
    (h : isPreCommencement dod = true) :
    (evalInterest dod pay unpaidCents).totalInterestCents = 0 := by
  simp [evalInterest, h]

/-- Post-abolition deaths always incur zero Cap. 111 s. 12(6) interest. -/
theorem s12_6_abolished_always_zero_interest (dod pay : YMD) (unpaidCents : Nat)
    (h : isAbolished dod = true) :
    (evalInterest dod pay unpaidCents).totalInterestCents = 0 := by
  unfold evalInterest
  by_cases hp : isPreCommencement dod = true <;> simp [hp, h]

/-- Zero unpaid estate duty always accrues zero Cap. 111 s. 12(6) interest. -/
theorem s12_6_interest_zero_when_unpaid_zero (dod pay : YMD) :
    (evalInterest dod pay 0).totalInterestCents = 0 := by
  unfold evalInterest
  by_cases hp : isPreCommencement dod = true
  · simp [hp]
  · by_cases ha : isAbolished dod = true <;> simp [hp, ha]

/-- Within the Cap. 111 s. 2 window, s. 12(6) phase 1 (4%) and phase 2 (8%) days sum to total days. -/
theorem s12_6_phase_days_partition_total (dod pay : YMD) (unpaidCents : Nat)
    (hPre : isPreCommencement dod = false)
    (hAbol : isAbolished dod = false) :
    (evalInterest dod pay unpaidCents).phase1Days +
      (evalInterest dod pay unpaidCents).phase2Days =
      (evalInterest dod pay unpaidCents).totalDays := by
  simp only [evalInterest, hPre, hAbol, Bool.false_eq_true, ↓reduceIte]
  exact Nat.add_sub_of_le (Nat.min_le_left _ _)

/-- If the first death predates Cap. 111 s. 2 (1916-01-01), no s. 31 relief is granted. -/
theorem s31_pre_commencement_first_death_never_relieved
    (d1 d2 : YMD) (pk : PropertyKind) (dutyCents : Nat)
    (h : isPreCommencement d1 = true) :
    (evalQsr d1 d2 pk dutyCents).reliefPct = 0 ∧
      (evalQsr d1 d2 pk dutyCents).eligible = false := by
  unfold evalQsr
  by_cases ha : isAbolished d2 = true <;> simp [ha, h]

/-- Post-abolition second deaths owe zero estate duty regardless of first death date. -/
theorem s31_abolished_second_death_zero_duty
    (d1 d2 : YMD) (pk : PropertyKind) (dutyCents : Nat)
    (h : isAbolished d2 = true) :
    (evalQsr d1 d2 pk dutyCents).netDutyCents = 0 := by
  simp [evalQsr, h]

/-- Corporate shares / incorporated businesses never qualify for Cap. 111 s. 31 relief. -/
theorem s31_company_shares_never_relieved (d1 d2 : YMD) (dutyCents : Nat) :
    (evalQsr d1 d2 .companySharesOrOther dutyCents).reliefPct = 0 := by
  unfold evalQsr PropertyKind.eligibleS31
  by_cases ha : isAbolished d2 = true
  · simp [ha]
  · by_cases hp : isPreCommencement d1 = true <;> simp [ha, hp]

/-- Cap. 111 s. 31 quick succession relief never exceeds 50% or the property duty itself. -/
theorem s31_relief_bounded_by_50pct (d1 d2 : YMD) (pk : PropertyKind) (dutyCents : Nat) :
    (evalQsr d1 d2 pk dutyCents).reliefPct ≤ 50 ∧
      (evalQsr d1 d2 pk dutyCents).netDutyCents ≤ dutyCents := by
  have hband : ∀ b, s31BandPct b ≤ 50 := by
    intro b
    cases b with
    | zero => decide
    | succ b1 =>
      cases b1 with
      | zero => decide
      | succ b2 =>
        cases b2 with
        | zero => decide
        | succ b3 =>
          cases b3 with
          | zero => decide
          | succ b4 =>
            cases b4 with
            | zero => decide
            | succ b5 =>
              cases b5 with
              | zero => decide
              | succ _ => simp [s31BandPct]
  unfold evalQsr
  by_cases ha : isAbolished d2 = true
  · simp [ha]
  · by_cases hpre : isPreCommencement d1 = true
    · simp only [ha, hpre, Bool.false_eq_true, ↓reduceIte]
      split <;> simp
    · by_cases he : pk.eligibleS31 = true
      · simp only [ha, hpre, Bool.false_eq_true, ↓reduceIte, he, Bool.not_true]
        by_cases hp0 : (s31BandPct (s31BandIndex d1 d2) == 0) = true
        · simp [hp0]
        · simp only [hp0, Bool.false_eq_true, ↓reduceIte]
          exact ⟨hband _, Nat.sub_le _ _⟩
      · simp [ha, hpre, he]

/-- Later quick-succession year bands (1..6) never grant a higher Cap. 111 s. 31 relief rate. -/
theorem s31_relief_pct_antitone_in_window (b1 b2 : Nat) (hb1 : 1 ≤ b1) (h : b1 ≤ b2) :
    s31BandPct b2 ≤ s31BandPct b1 := by
  have hge6 : ∀ n, n ≥ 6 → s31BandPct n = 0 := by
    intro n hn
    cases n with
    | zero => omega
    | succ n1 =>
      cases n1 with
      | zero => omega
      | succ n2 =>
        cases n2 with
        | zero => omega
        | succ n3 =>
          cases n3 with
          | zero => omega
          | succ n4 =>
            cases n4 with
            | zero => omega
            | succ n5 =>
              cases n5 with
              | zero => omega
              | succ _ => rfl
  by_cases h2 : b2 ≥ 6
  · rw [hge6 b2 h2]; exact Nat.zero_le _
  · by_cases c1 : b1 = 1
    · subst c1
      by_cases d1 : b2 = 1
      · subst d1; decide
      · by_cases d2 : b2 = 2
        · subst d2; decide
        · by_cases d3 : b2 = 3
          · subst d3; decide
          · by_cases d4 : b2 = 4
            · subst d4; decide
            · have d5 : b2 = 5 := by omega
              subst d5; decide
    · by_cases c2 : b1 = 2
      · subst c2
        by_cases d2 : b2 = 2
        · subst d2; decide
        · by_cases d3 : b2 = 3
          · subst d3; decide
          · by_cases d4 : b2 = 4
            · subst d4; decide
            · have d5 : b2 = 5 := by omega
              subst d5; decide
      · by_cases c3 : b1 = 3
        · subst c3
          by_cases d3 : b2 = 3
          · subst d3; decide
          · by_cases d4 : b2 = 4
            · subst d4; decide
            · have d5 : b2 = 5 := by omega
              subst d5; decide
        · by_cases c4 : b1 = 4
          · subst c4
            by_cases d4 : b2 = 4
            · subst d4; decide
            · have d5 : b2 = 5 := by omega
              subst d5; decide
          · have c5 : b1 = 5 := by omega
            have d5 : b2 = 5 := by omega
            subst c5; subst d5; decide

/-! ## Strict ISO Parsing & CLI -/

private def isAsciiDigit (c : Char) : Bool :=
  c.val.toNat ≥ 48 && c.val.toNat ≤ 57

private def allDigits (s : String) : Bool :=
  !s.isEmpty && s.toList.all isAsciiDigit

private def parseIsoStrict (s : String) : Option YMD :=
  if s.length != 10 then none
  else
    match s.splitOn "-" with
    | [yStr, mStr, dStr] =>
      if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
         allDigits yStr && allDigits mStr && allDigits dStr then
        match String.toNat? yStr, String.toNat? mStr, String.toNat? dStr with
        | some y, some m, some d =>
          if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ daysInMonth y m then
            some { year := y, month := m, day := d }
          else none
        | _, _, _ => none
      else none
    | _ => none

private def parseNatStrict (label : String) (raw : String) : Except String Nat :=
  if raw.isEmpty || !(allDigits raw) then
    .error s!"Invalid integer for {label}: {raw}"
  else
    match String.toNat? raw with
    | some n =>
      if n ≤ 1000000000000000 then .ok n
      else .error s!"{label} exceeds maximum supported value (10^15 cents)."
    | none => .error s!"Invalid integer for {label}: {raw}"

private def parseBoolStrict (label : String) (raw : String) : Except String Bool :=
  match raw with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {label}: {raw}"

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

private def jStrList (xs : List String) : String :=
  jArr (xs.map jStr)

private def formatDate (d : YMD) : String :=
  let pad (n : Nat) := if n < 10 then s!"0{n}" else toString n
  s!"{d.year}-{pad d.month}-{pad d.day}"

/--
  CLI contract:
  `hk-rules cap111-estate-duty <mode> <date1> <date2_or_empty> <principal_or_amount> <foreign_grant_or_empty> <property_kind_or_empty>`
-/
def runEstateDutyCli (args : List String) : IO UInt32 := do
  match args with
  | [modeStr, date1Str, date2Str, amountStr, fgStr, pkStr] =>
    let res : Except String String := do
      let mode ← match parseMode modeStr with
        | some m => .ok m
        | none => .error s!"Invalid mode: {modeStr}"
      let d1 ← match parseIsoStrict date1Str with
        | some d => .ok d
        | none => .error s!"Invalid strict ISO date: {date1Str}"
      let amount ← parseNatStrict "amount_cents" amountStr
      match mode with
      | .estateDutyEval =>
        if !pkStr.isEmpty then
          throw "property_kind is not allowed for mode='estate_duty_eval'"
        let hasDate2 := !date2Str.isEmpty
        let hasFg := !fgStr.isEmpty
        if hasDate2 != hasFg then
          throw "affidavit_delivered_date and foreign_grant_obtained must be supplied together"
        let affOpt ← if hasDate2 then
          let ad ← match parseIsoStrict date2Str with
            | some d => .ok d
            | none => .error s!"Invalid strict ISO date: {date2Str}"
          if ad.toKey < d1.toKey then
            throw "affidavit_delivered_date must be >= date_of_death"
          let fg ← parseBoolStrict "foreign_grant_obtained" fgStr
          .ok (some (ad, fg))
        else
          .ok none
        if isPreCommencement d1 then
          .ok (jObj [
            ("ok", jBool true),
            ("rule_id", jStr edRuleId),
            ("mode", jStr mode.toSlug),
            ("verification_tier", jStr edTierProved),
            ("date_of_death", jStr (formatDate d1)),
            ("principal_value_cents", jNat amount),
            ("regime_applied", jStr "pre_commencement_pre_1916_01_01"),
            ("estate_duty_applies", jBool false),
            ("schedule_in_scope", jBool true),
            ("cap10_probate_route", jBool false),
            ("affidavit_required", jBool false),
            ("band_rate_pct", jOptNat none),
            ("raw_schedule_duty_cents", jNat 0),
            ("marginal_cap_cents", jOptNat none),
            ("s32_marginal_relief_applied", jBool false),
            ("s32_saving_cents", jNat 0),
            ("duty_before_s16_cents", jNat 0),
            ("s16_limit_months", jOptNat none),
            ("s16_deadline_date", jOptStr none),
            ("s16_double_duty_applied", jBool false),
            ("duty_cents", jNat 0),
            ("statutory_citation", jStr "Cap. 111 s. 2 (applies only to deaths on/after 1916-01-01 and before 2006-02-11)"),
            ("lean_theorems", jStrList edDutyTheorems)
          ])
        else if isAbolished d1 then
          .ok (jObj [
            ("ok", jBool true),
            ("rule_id", jStr edRuleId),
            ("mode", jStr mode.toSlug),
            ("verification_tier", jStr edTierProved),
            ("date_of_death", jStr (formatDate d1)),
            ("principal_value_cents", jNat amount),
            ("regime_applied", jStr "abolished_post_2006_02_11"),
            ("estate_duty_applies", jBool false),
            ("schedule_in_scope", jBool true),
            ("cap10_probate_route", jBool true),
            ("affidavit_required", jBool false),
            ("band_rate_pct", jOptNat none),
            ("raw_schedule_duty_cents", jNat 0),
            ("marginal_cap_cents", jOptNat none),
            ("s32_marginal_relief_applied", jBool false),
            ("s32_saving_cents", jNat 0),
            ("duty_before_s16_cents", jNat 0),
            ("s16_limit_months", jOptNat none),
            ("s16_deadline_date", jOptStr none),
            ("s16_double_duty_applied", jBool false),
            ("duty_cents", jNat 0),
            ("statutory_citation", jStr "Ord. No. 21 of 2005; L.N. 210 of 2005; Cap. 10 Pt. VA (ss. 60B-60E)"),
            ("lean_theorems", jStrList edDutyTheorems)
          ])
        else
          match partOfDate d1 with
          | none =>
            let (limOpt, ddlOpt) :=
              match affOpt with
              | none => (none, none)
              | some (_, fg) =>
                let lim := s16LimitMonths fg
                (some lim, some (formatDate (addMonthsClamped d1 lim)))
            .ok (jObj [
              ("ok", jBool true),
              ("rule_id", jStr edRuleId),
              ("mode", jStr mode.toSlug),
              ("verification_tier", jStr edTierStepDown),
              ("date_of_death", jStr (formatDate d1)),
              ("principal_value_cents", jNat amount),
              ("regime_applied", jStr "pre_1996_schedule_out_of_scope"),
              ("estate_duty_applies", jBool true),
              ("schedule_in_scope", jBool false),
              ("cap10_probate_route", jBool false),
              ("affidavit_required", jBool true),
              ("band_rate_pct", jOptNat none),
              ("raw_schedule_duty_cents", jOptNat none),
              ("marginal_cap_cents", jOptNat none),
              ("s32_marginal_relief_applied", jOptBool none),
              ("s32_saving_cents", jOptNat none),
              ("duty_before_s16_cents", jOptNat none),
              ("s16_limit_months", jOptNat limOpt),
              ("s16_deadline_date", jOptStr ddlOpt),
              ("s16_double_duty_applied", jOptBool none),
              ("duty_cents", jOptNat none),
              ("statutory_citation", jStr "Cap. 111 Sch. 1 (pre-Part 22 schedules outside scope)"),
              ("lean_theorems", jStrList [])
            ])
          | some p =>
            let ev := evalPartDuty p amount
            let (limOpt, ddlOpt, s16Applied, finalDuty, cite) :=
              match affOpt with
              | none => (none, none, false, ev.dutyCents, p.citation)
              | some (ad, fg) =>
                let lim := s16LimitMonths fg
                let ddl := addMonthsClamped d1 lim
                let delayed := ad.toKey > ddl.toKey
                let pen := s16Applies d1 delayed ev.dutyCents
                let tot := if pen then doubleDuty ev.dutyCents else ev.dutyCents
                let c := if pen then p.citation ++ "; Cap. 111 ss. 16(1) & 27; Ord. No. 21 of 2005 s. 9" else p.citation
                (some lim, some (formatDate ddl), pen, tot, c)
            let margCapOpt := if p == .part25 || amount ≤ p.exemptFloorCents then none else some ev.marginalCapCents
            .ok (jObj [
              ("ok", jBool true),
              ("rule_id", jStr edRuleId),
              ("mode", jStr mode.toSlug),
              ("verification_tier", jStr edTierProved),
              ("date_of_death", jStr (formatDate d1)),
              ("principal_value_cents", jNat amount),
              ("regime_applied", jStr p.regimeSlug),
              ("estate_duty_applies", jBool true),
              ("schedule_in_scope", jBool true),
              ("cap10_probate_route", jBool false),
              ("affidavit_required", jBool true),
              ("band_rate_pct", jOptNat (if p == .part25 then none else some ev.bandRatePct)),
              ("raw_schedule_duty_cents", jNat ev.rawDutyCents),
              ("marginal_cap_cents", jOptNat margCapOpt),
              ("s32_marginal_relief_applied", jBool ev.s32Applied),
              ("s32_saving_cents", jNat ev.s32SavingCents),
              ("duty_before_s16_cents", jNat ev.dutyCents),
              ("s16_limit_months", jOptNat limOpt),
              ("s16_deadline_date", jOptStr ddlOpt),
              ("s16_double_duty_applied", jBool s16Applied),
              ("duty_cents", jNat finalDuty),
              ("statutory_citation", jStr cite),
              ("lean_theorems", jStrList edDutyTheorems)
            ])
      | .interestCheck =>
        if !fgStr.isEmpty || !pkStr.isEmpty then
          throw "foreign_grant_obtained and property_kind are not allowed for mode='interest_check'"
        let d2 ← match parseIsoStrict date2Str with
          | some d => .ok d
          | none => .error s!"Invalid strict ISO date: {date2Str}"
        if d2.toKey < d1.toKey then
          throw "payment_date must be >= date_of_death"
        let ir := evalInterest d1 d2 amount
        let sixM := addMonthsClamped d1 6
        let inHorizon := d1.toKey ≥ part22Start.toKey
        let regime :=
          if ir.preCommencement then "pre_commencement_pre_1916_01_01"
          else if ir.abolished then "abolished_post_2006_02_11"
          else "legacy_s12_6_interest"
        let tier :=
          if ir.preCommencement || ir.abolished || inHorizon then edTierProved
          else edTierStepDown
        let theorems :=
          if ir.preCommencement || ir.abolished || inHorizon then edInterestTheorems
          else []
        let cite :=
          if ir.preCommencement then
            "Cap. 111 s. 2 (applies only to deaths on/after 1916-01-01 and before 2006-02-11)"
          else if ir.abolished then
            "Ord. No. 21 of 2005; L.N. 210 of 2005; Cap. 10 Pt. VA (ss. 60B-60E)"
          else if inHorizon then
            "Cap. 111 s. 12(6)"
          else
            "Cap. 111 s. 12(6) (pre-1996-04-01 historical rate outside verification horizon)"
        .ok (jObj [
          ("ok", jBool true),
          ("rule_id", jStr edRuleId),
          ("mode", jStr mode.toSlug),
          ("verification_tier", jStr tier),
          ("date_of_death", jStr (formatDate d1)),
          ("payment_date", jStr (formatDate d2)),
          ("unpaid_duty_cents", jNat amount),
          ("regime_applied", jStr regime),
          ("estate_duty_applies", jBool (!(ir.preCommencement || ir.abolished))),
          ("cap10_probate_route", jBool ir.abolished),
          ("six_month_cutoff_date", jOptStr (if ir.preCommencement || ir.abolished then none else some (formatDate sixM))),
          ("total_days", jNat ir.totalDays),
          ("phase1_days_at_4pct", jNat ir.phase1Days),
          ("phase2_days_at_8pct", jNat ir.phase2Days),
          ("phase1_interest_cents", jNat ir.phase1InterestCents),
          ("phase2_interest_cents", jNat ir.phase2InterestCents),
          ("total_interest_cents", jNat ir.totalInterestCents),
          ("total_payable_cents", jNat ir.totalPayableCents),
          ("day_count_basis_days", jNat 365),
          ("statutory_citation", jStr cite),
          ("lean_theorems", jStrList theorems)
        ])
      | .quickSuccessionRelief =>
        if !fgStr.isEmpty then
          throw "foreign_grant_obtained is not allowed for mode='quick_succession_relief'"
        let d2 ← match parseIsoStrict date2Str with
          | some d => .ok d
          | none => .error s!"Invalid strict ISO date: {date2Str}"
        if d2.toKey < d1.toKey then
          throw "second_death_date must be >= first_death_date"
        let pk ← match parsePropertyKind pkStr with
          | some k => .ok k
          | none => .error s!"Invalid property_kind: {pkStr}"
        let qr := evalQsr d1 d2 pk amount
        let cite :=
          if qr.abolished then
            "Ord. No. 21 of 2005; L.N. 210 of 2005; Cap. 10 Pt. VA (ss. 60B-60E)"
          else if isPreCommencement d1 then
            "Cap. 111 s. 2 (applies only to deaths on/after 1916-01-01 and before 2006-02-11)"
          else
            "Cap. 111 s. 31"
        .ok (jObj [
          ("ok", jBool true),
          ("rule_id", jStr edRuleId),
          ("mode", jStr mode.toSlug),
          ("verification_tier", jStr edTierProved),
          ("first_death_date", jStr (formatDate d1)),
          ("second_death_date", jStr (formatDate d2)),
          ("property_kind", jStr pk.toSlug),
          ("second_death_property_duty_cents", jNat amount),
          ("regime_applied", jStr (if qr.abolished then "abolished_post_2006_02_11" else "legacy_s31_quick_succession")),
          ("estate_duty_applies", jBool qr.estateDutyApplies),
          ("cap10_probate_route", jBool qr.abolished),
          ("s31_eligible", jBool qr.eligible),
          ("relief_pct", jNat qr.reliefPct),
          ("relief_cents", jNat qr.reliefCents),
          ("net_duty_cents", jNat qr.netDutyCents),
          ("denial_reason", jOptStr qr.denialReason),
          ("statutory_citation", jStr cite),
          ("lean_theorems", jStrList edQsrTheorems)
        ])
    match res with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.println (jObj [("ok", jBool false), ("error", jStr "Usage: hk-rules cap111-estate-duty <mode> <date1> <date2> <amount> <foreign_grant> <property_kind>")])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap111-estate-duty", runEstateDutyCli)
]

end HKRules.Rules.IRD.EstateDutyAbolition
