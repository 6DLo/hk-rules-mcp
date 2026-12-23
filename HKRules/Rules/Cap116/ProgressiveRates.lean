/-
  HKRules.Rules.Cap116.ProgressiveRates
  Clean-room formalization of the Rating Ordinance (Cap. 116) as amended by the
  Rating (Amendment) Ordinance 2024, mirroring `server/rules/cap116_rates.py`
  (`eval_property_rates`):
  - Progressive domestic general rates from 2025-01-01
    (5% on the first HK$550,000 RV, 8% on the next HK$250,000, 12% above HK$800,000)
  - Flat 5% for non-domestic tenements, exempted domestic categories and pre-2025 quarters
  - Half-up integer-cent annual rounding `(x + 50) / 100` and quarterly split `(annual + 2) / 4`
  - RVD FY 2024/25–2026/27 quarterly rates concession ceilings (`facts/cap116_rates.json`),
    clamped to the gross quarterly rates
  - Separate 3% Government rent that rates concessions never offset

  The exported theorems are stated about `evalRates`, the function the `hk-rules rates`
  CLI calls (the band hand-off theorem is about `progressiveAnnualCents`, which `evalRates`
  uses), so the proofs cover the values the parity test compares.
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate

namespace HKRules.Rules.Cap116.ProgressiveRates

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate

/-- Upper bound of the 5% band: HK$550,000 annual rateable value. -/
def band1UpperCents : Nat := 55000000

/-- Upper bound of the 8% band: HK$800,000 annual rateable value. -/
def band2UpperCents : Nat := 80000000

/-- Rating (Amendment) Ordinance 2024 progressive domestic scale commencement: 1 January 2025. -/
def progressiveEffective : YMD := { year := 2025, month := 1, day := 1 }

/-- Earliest quarter covered by the pinned concession schedule: 1 April 2024. -/
def scheduleStart : YMD := { year := 2024, month := 4, day := 1 }

inductive TenementType where
  | domestic
  | nonDomestic
  deriving Repr, DecidableEq

inductive DomesticExemption where
  | none
  | publicRentalHousing
  | lightOrTransitionalHousing
  | qualifiedSharedDormitory
  deriving Repr, DecidableEq

def TenementType.toSlug : TenementType → String
  | .domestic => "domestic"
  | .nonDomestic => "non_domestic"

def DomesticExemption.toSlug : DomesticExemption → String
  | .none => "none"
  | .publicRentalHousing => "public_rental_housing"
  | .lightOrTransitionalHousing => "light_or_transitional_housing"
  | .qualifiedSharedDormitory => "qualified_shared_dormitory"

def TenementType.ofSlug? : String → Option TenementType
  | "domestic" => some .domestic
  | "non_domestic" => some .nonDomestic
  | _ => Option.none

def DomesticExemption.ofSlug? : String → Option DomesticExemption
  | "none" => some .none
  | "public_rental_housing" => some .publicRentalHousing
  | "light_or_transitional_housing" => some .lightOrTransitionalHousing
  | "qualified_shared_dormitory" => some .qualifiedSharedDormitory
  | _ => Option.none

/-- Flat 5% annual general rates with half-up cent rounding. -/
def flatAnnualCents (rv : Nat) : Nat :=
  (rv * 5 + 50) / 100

/-- Rateable value falling in the 5% band. -/
def band1Cents (rv : Nat) : Nat :=
  min rv band1UpperCents

/-- Rateable value falling in the 8% band (natural subtraction truncates at zero). -/
def band2Cents (rv : Nat) : Nat :=
  min (rv - band1UpperCents) (band2UpperCents - band1UpperCents)

/-- Rateable value falling in the 12% band. -/
def band3Cents (rv : Nat) : Nat :=
  rv - band2UpperCents

/-- Progressive 5% / 8% / 12% annual domestic rates with half-up cent rounding. -/
def progressiveAnnualCents (rv : Nat) : Nat :=
  (band1Cents rv * 5 + band2Cents rv * 8 + band3Cents rv * 12 + 50) / 100

/-- Quarterly share of an annual amount, rounded half-up to the cent. -/
def quarterlyCents (annual : Nat) : Nat :=
  (annual + 2) / 4

/-- Quarterly 3% Government rent. -/
def govRentQuarterlyCents (rv : Nat) : Nat :=
  quarterlyCents ((rv * 3 + 50) / 100)

structure ConcessionRow where
  startKey : Nat
  endKey : Nat
  ceilingCents : Nat
  deriving Repr, DecidableEq

/-- RVD FY 2024/25–2026/27 quarterly rates concession ceilings, as pinned in `facts/cap116_rates.json`. -/
def concessionSchedule : List ConcessionRow := [
  { startKey := 20240401, endKey := 20240630, ceilingCents := 100000 },
  { startKey := 20240701, endKey := 20250331, ceilingCents := 0 },
  { startKey := 20250401, endKey := 20250630, ceilingCents := 50000 },
  { startKey := 20250701, endKey := 20260331, ceilingCents := 0 },
  { startKey := 20260401, endKey := 20260630, ceilingCents := 50000 },
  { startKey := 20260701, endKey := 20260930, ceilingCents := 50000 },
  { startKey := 20261001, endKey := 20270331, ceilingCents := 0 }
]

/-- Ceiling of the first schedule row covering the quarter date; `0` outside the schedule. -/
def concessionCeilingCents (q : YMD) : Nat :=
  match concessionSchedule.find? (fun r => decide (r.startKey ≤ q.toKey ∧ q.toKey ≤ r.endKey)) with
  | some r => r.ceilingCents
  | Option.none => 0

structure RatesInput where
  tenementType : TenementType
  rvCents : Nat
  quarterDate : YMD
  exemption : DomesticExemption := .none
  includeGovRent : Bool := false
  deriving Repr, DecidableEq

structure RatesResult where
  usesProgressive : Bool
  grossAnnualCents : Nat
  grossQuarterlyCents : Nat
  concessionCeilingCents : Nat
  concessionAppliedCents : Nat
  netQuarterlyCents : Nat
  govRentQuarterlyCents : Nat
  totalQuarterlyDemandCents : Nat
  deriving Repr, DecidableEq

/-- The progressive scale applies only to non-exempt domestic tenements from 2025-01-01. -/
def usesProgressiveScale (inp : RatesInput) : Bool :=
  inp.tenementType == .domestic &&
    inp.exemption == .none &&
    decide (progressiveEffective.toKey ≤ inp.quarterDate.toKey)

/-- Gross annual rates as a function of the scale choice and the rateable value. -/
def grossAnnualFor : Bool → Nat → Nat
  | true, rv => progressiveAnnualCents rv
  | false, rv => flatAnnualCents rv

def evalRates (inp : RatesInput) : RatesResult :=
  let prog := usesProgressiveScale inp
  let grossAnnual := grossAnnualFor prog inp.rvCents
  let grossQuarterly := quarterlyCents grossAnnual
  let ceiling := concessionCeilingCents inp.quarterDate
  let applied := min grossQuarterly ceiling
  let net := grossQuarterly - applied
  let govRent := if inp.includeGovRent then govRentQuarterlyCents inp.rvCents else 0
  {
    usesProgressive := prog
    grossAnnualCents := grossAnnual
    grossQuarterlyCents := grossQuarterly
    concessionCeilingCents := ceiling
    concessionAppliedCents := applied
    netQuarterlyCents := net
    govRentQuarterlyCents := govRent
    totalQuarterlyDemandCents := net + govRent
  }

/-! ## CLI input parsing and labels (no theorems depend on these) -/

private def allAsciiDigits (s : String) : Bool :=
  !s.isEmpty && s.all Char.isDigit

/-- Strict non-negative integer: ASCII digits only (no sign, underscore or blank). -/
def parseStrictNat? (s : String) : Option Nat :=
  if allAsciiDigits s then s.toNat? else Option.none

/-- `regime_applied` label, in the same branch order as `eval_property_rates`. -/
def regimeLabel (inp : RatesInput) : String :=
  if usesProgressiveScale inp then
    "Cap. 116 Progressive Domestic Rating Scale (5% first HK$550k / 8% next HK$250k / 12% above HK$800k, effective >= 2025-01-01)"
  else if inp.tenementType == .domestic && inp.exemption != .none then
    s!"Cap. 116 Exempted Domestic Tenement ({inp.exemption.toSlug}: flat 5% general rates)"
  else if inp.tenementType == .domestic then
    "Cap. 116 Pre-2025-01-01 Flat 5% Domestic Rating Scale"
  else
    "Cap. 116 Non-Domestic Tenement Flat 5% Rating Scale"

/-! ## Arithmetic lemmas -/

/-- Unrounded progressive amount (hundredths of a cent of rates per cent of RV). -/
def progressiveNumerator (rv : Nat) : Nat :=
  band1Cents rv * 5 + band2Cents rv * 8 + band3Cents rv * 12

private theorem progressiveAnnualCents_eq (rv : Nat) :
    progressiveAnnualCents rv = (progressiveNumerator rv + 50) / 100 := rfl

private theorem progressiveNumerator_monotone {a b : Nat} (h : a ≤ b) :
    progressiveNumerator a ≤ progressiveNumerator b := by
  unfold progressiveNumerator band1Cents band2Cents band3Cents band1UpperCents band2UpperCents
  omega

/-- One extra cent of rateable value adds between 0 and 12 hundredths of a cent of rates. -/
private theorem progressiveNumerator_step (rv : Nat) :
    progressiveNumerator rv ≤ progressiveNumerator (rv + 1) ∧
      progressiveNumerator (rv + 1) ≤ progressiveNumerator rv + 12 := by
  unfold progressiveNumerator band1Cents band2Cents band3Cents band1UpperCents band2UpperCents
  omega

private theorem progressiveNumerator_ge_flat (rv : Nat) :
    rv * 5 ≤ progressiveNumerator rv ∧
      (rv ≤ band1UpperCents → progressiveNumerator rv = rv * 5) := by
  unfold progressiveNumerator band1Cents band2Cents band3Cents band1UpperCents band2UpperCents
  omega

private theorem progressiveAnnualCents_monotone {a b : Nat} (h : a ≤ b) :
    progressiveAnnualCents a ≤ progressiveAnnualCents b := by
  have := progressiveNumerator_monotone h
  simp only [progressiveAnnualCents_eq]
  omega

private theorem flatAnnualCents_monotone {a b : Nat} (h : a ≤ b) :
    flatAnnualCents a ≤ flatAnnualCents b := by
  unfold flatAnnualCents
  omega

private theorem govRentQuarterlyCents_monotone {a b : Nat} (h : a ≤ b) :
    govRentQuarterlyCents a ≤ govRentQuarterlyCents b := by
  unfold govRentQuarterlyCents quarterlyCents
  omega

/-- Changing only the rateable value does not change which scale applies. -/
private theorem usesProgressiveScale_with_rv (inp : RatesInput) (rv : Nat) :
    usesProgressiveScale { inp with rvCents := rv } = usesProgressiveScale inp := rfl

private theorem evalRates_grossAnnual (inp : RatesInput) :
    (evalRates inp).grossAnnualCents = grossAnnualFor (usesProgressiveScale inp) inp.rvCents := rfl

private theorem evalRates_total (inp : RatesInput) :
    (evalRates inp).totalQuarterlyDemandCents =
      (quarterlyCents (grossAnnualFor (usesProgressiveScale inp) inp.rvCents) -
          min (quarterlyCents (grossAnnualFor (usesProgressiveScale inp) inp.rvCents))
            (concessionCeilingCents inp.quarterDate)) +
        (if inp.includeGovRent then govRentQuarterlyCents inp.rvCents else 0) := rfl

private theorem grossAnnualFor_monotone (prog : Bool) {a b : Nat} (h : a ≤ b) :
    grossAnnualFor prog a ≤ grossAnnualFor prog b := by
  cases prog
  · exact flatAnnualCents_monotone h
  · exact progressiveAnnualCents_monotone h

/-! ## Exported statutory theorems (cited by `hk_property_rates_eval`) -/

/--
  Monotonicity in rateable value: for any tenement, exemption, quarter and Government-rent
  choice, raising the annual rateable value never lowers the gross annual rates or the total
  quarterly demand.
-/
theorem progressive_domestic_rates_monotone (inp : RatesInput) {rv1 rv2 : Nat} (h : rv1 ≤ rv2) :
    (evalRates { inp with rvCents := rv1 }).grossAnnualCents ≤
        (evalRates { inp with rvCents := rv2 }).grossAnnualCents ∧
      (evalRates { inp with rvCents := rv1 }).totalQuarterlyDemandCents ≤
        (evalRates { inp with rvCents := rv2 }).totalQuarterlyDemandCents := by
  have hGross := grossAnnualFor_monotone (usesProgressiveScale inp) h
  have hGov := govRentQuarterlyCents_monotone h
  simp only [evalRates_grossAnnual, evalRates_total, usesProgressiveScale_with_rv]
  refine ⟨hGross, ?_⟩
  unfold quarterlyCents
  cases inp.includeGovRent <;> simp only [Bool.false_eq_true, ite_false, ite_true] <;> omega

/--
  The progressive scale never charges less than flat 5% general rates, and charges exactly
  flat 5% whenever the annual rateable value is at most HK$550,000.
-/
theorem progressive_domestic_ge_flat_5pct (inp : RatesInput) :
    flatAnnualCents inp.rvCents ≤ (evalRates inp).grossAnnualCents ∧
      (inp.rvCents ≤ band1UpperCents →
        (evalRates inp).grossAnnualCents = flatAnnualCents inp.rvCents) := by
  have hNum := progressiveNumerator_ge_flat inp.rvCents
  rw [evalRates_grossAnnual]
  unfold grossAnnualFor
  cases usesProgressiveScale inp
  · exact ⟨Nat.le_refl _, fun _ => rfl⟩
  · simp only [progressiveAnnualCents_eq, flatAnnualCents]
    omega

/--
  Band hand-offs are continuous: one extra cent of rateable value never lowers the
  progressive annual rates and never raises them by more than one cent (the 12% top marginal
  rate is 0.12 cent per cent of RV), so there is no notch at HK$550,000 or HK$800,000.
  At the boundaries the scale charges exactly HK$27,500 and HK$47,500 a year.
-/
theorem progressive_band_handoffs_continuous_550k_800k (rv : Nat) :
    progressiveAnnualCents rv ≤ progressiveAnnualCents (rv + 1) ∧
      progressiveAnnualCents (rv + 1) ≤ progressiveAnnualCents rv + 1 ∧
      progressiveAnnualCents band1UpperCents = 2750000 ∧
      progressiveAnnualCents band2UpperCents = 4750000 := by
  have hStep := progressiveNumerator_step rv
  refine ⟨?_, ?_, by decide, by decide⟩ <;> simp only [progressiveAnnualCents_eq] <;> omega

/--
  The concession is capped by both the pinned quarterly ceiling and the gross quarterly rates,
  and it never reduces the 3% Government rent: the demand is the net rates plus the
  Government rent, which depends only on the rateable value and the opt-in flag.
-/
theorem concession_clamped_and_gov_rent_isolated (inp : RatesInput) :
    let r := evalRates inp
    r.concessionAppliedCents ≤ r.concessionCeilingCents ∧
      r.concessionAppliedCents ≤ r.grossQuarterlyCents ∧
      r.netQuarterlyCents + r.concessionAppliedCents = r.grossQuarterlyCents ∧
      r.totalQuarterlyDemandCents =
        (r.grossQuarterlyCents - r.concessionAppliedCents) + r.govRentQuarterlyCents ∧
      r.govRentQuarterlyCents =
        (if inp.includeGovRent then govRentQuarterlyCents inp.rvCents else 0) := by
  intro r
  refine ⟨Nat.min_le_right _ _, Nat.min_le_left _ _, ?_, rfl, rfl⟩
  show r.grossQuarterlyCents - min r.grossQuarterlyCents r.concessionCeilingCents +
      min r.grossQuarterlyCents r.concessionCeilingCents = r.grossQuarterlyCents
  omega

/--
  Quarters before 2025-01-01, non-domestic tenements and exempted domestic categories are
  charged flat 5% general rates.
-/
theorem pre_2025_or_exempt_domestic_uses_flat_5pct (inp : RatesInput)
    (h : inp.quarterDate.toKey < progressiveEffective.toKey ∨
      inp.tenementType = .nonDomestic ∨
      inp.exemption ≠ .none) :
    (evalRates inp).grossAnnualCents = flatAnnualCents inp.rvCents ∧
      (evalRates inp).usesProgressive = false := by
  have hNot : usesProgressiveScale inp = false := by
    unfold usesProgressiveScale
    rcases h with hDate | hType | hEx
    · have : ¬ (progressiveEffective.toKey ≤ inp.quarterDate.toKey) := Nat.not_le.mpr hDate
      simp [this]
    · simp [hType]
    · simp [hEx]
  rw [evalRates_grossAnnual]
  exact ⟨by simp [grossAnnualFor, hNot], hNot⟩

/--
  Conversely, a non-exempt domestic tenement in a quarter from 2025-01-01 is charged on the
  progressive scale.
-/
theorem post_2025_nonexempt_domestic_uses_progressive (inp : RatesInput)
    (hType : inp.tenementType = .domestic)
    (hEx : inp.exemption = .none)
    (hDate : progressiveEffective.toKey ≤ inp.quarterDate.toKey) :
    (evalRates inp).grossAnnualCents = progressiveAnnualCents inp.rvCents ∧
      (evalRates inp).usesProgressive = true := by
  have hYes : usesProgressiveScale inp = true := by
    unfold usesProgressiveScale
    simp [hType, hEx, hDate]
  rw [evalRates_grossAnnual]
  exact ⟨by simp [grossAnnualFor, hYes], hYes⟩

end HKRules.Rules.Cap116.ProgressiveRates
