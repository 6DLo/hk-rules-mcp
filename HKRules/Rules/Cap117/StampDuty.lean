/-
  HKRules.Rules.Cap117.StampDuty
  Hong Kong Stamp Duty Ordinance (Cap. 117) First Schedule formalization.
  Covers:
  - Part 1 of Scale 1 & Scale 2 (residential property on or after 26 February 2026, up to 6.5%)
  - Scale 3 (non-residential property on or after 26 February 2026, up to 4.25%)
  - Prior Scale 2 (26 February 2025 to 25 February 2026, capped at 4.25%)
  - Hong Kong Stock contract notes & transfer instruments (Head 2)
  - Immovable property leases (Head 1(2))
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate

namespace HKRules.Rules.Cap117.StampDuty

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate

/-- Exact cent thresholds for 26 February 2026 Scale 1 Part 1 / Scale 2 / Scale 3. -/
def b4M         : Nat := 400000000
def b4_32378M   : Nat := 432378000
def b4_5M       : Nat := 450000000
def b4_93548M   : Nat := 493548000
def b6M         : Nat := 600000000
def b6_64286M   : Nat := 664286000
def b9M         : Nat := 900000000
def b10_08M     : Nat := 1008000000
def b20M        : Nat := 2000000000
def b21_73912M  : Nat := 2173912000
def b100M       : Nat := 10000000000
def b109_57447M : Nat := 10957447000

/-- Closed-form HK$1 ceiling division `((n + (d - 1)) / d) * 100` where `d > 0`. -/
def ceilDivDollar (n d : Nat) : Nat :=
  ((n + (d - 1)) / d) * 100

theorem ceilDivDollar_mod_100 (n d : Nat) :
    ceilDivDollar n d % 100 = 0 := by
  unfold ceilDivDollar
  exact Nat.mul_mod_left _ 100

theorem ceilDivDollar_monotone {n1 n2 : Nat} (d : Nat) (h : n1 ≤ n2) :
    ceilDivDollar n1 d ≤ ceilDivDollar n2 d := by
  unfold ceilDivDollar
  have h1 : n1 + (d - 1) ≤ n2 + (d - 1) := Nat.add_le_add_right h (d - 1)
  have h2 : (n1 + (d - 1)) / d ≤ (n2 + (d - 1)) / d := Nat.div_le_div_right h1
  exact Nat.mul_le_mul_right 100 h2

/--
  Residential property Ad Valorem Stamp Duty (Part 1 of Scale 1 & Scale 2)
  for instruments executed on or after 26 February 2026.
  Input `p` and output are in exact HK cents, rounded up to nearest HK$1 (`100` cents):
  - `20%` excess -> `(p - base) / 500` dollars (`1 / 5` cents / 100)
  - `1.5%` -> `3 * p / 20000` dollars
  - `10%` excess -> `(p - base) / 1000` dollars
  - `2.25%` -> `9 * p / 40000` dollars
  - `3.0%` -> `3 * p / 10000` dollars
  - `3.75%` -> `3 * p / 8000` dollars
  - `4.25%` -> `17 * p / 40000` dollars
  - `30%` excess -> `3 * (p - base) / 1000` dollars
  - `6.5%` -> `13 * p / 20000` dollars
-/
def evalScale2Post2026 (p : Nat) : Nat :=
  if p ≤ b4M then
    10000
  else if p ≤ b4_32378M then
    10000 + ceilDivDollar (p - b4M) 500
  else if p ≤ b4_5M then
    ceilDivDollar (p * 3) 20000
  else if p ≤ b4_93548M then
    6750000 + ceilDivDollar (p - b4_5M) 1000
  else if p ≤ b6M then
    ceilDivDollar (p * 9) 40000
  else if p ≤ b6_64286M then
    13500000 + ceilDivDollar (p - b6M) 1000
  else if p ≤ b9M then
    ceilDivDollar (p * 3) 10000
  else if p ≤ b10_08M then
    27000000 + ceilDivDollar (p - b9M) 1000
  else if p ≤ b20M then
    ceilDivDollar (p * 3) 8000
  else if p ≤ b21_73912M then
    75000000 + ceilDivDollar (p - b20M) 1000
  else if p ≤ b100M then
    ceilDivDollar (p * 17) 40000
  else if p ≤ b109_57447M then
    425000000 + ceilDivDollar ((p - b100M) * 3) 1000
  else
    ceilDivDollar (p * 13) 20000

/--
  Non-residential property Ad Valorem Stamp Duty (Scale 3) on or after 26 February 2026,
  also equal to Residential Scale 2 between 26 February 2025 and 25 February 2026.
-/
def evalScale3Post2026 (p : Nat) : Nat :=
  if p ≤ b4M then
    10000
  else if p ≤ b4_32378M then
    10000 + ceilDivDollar (p - b4M) 500
  else if p ≤ b4_5M then
    ceilDivDollar (p * 3) 20000
  else if p ≤ b4_93548M then
    6750000 + ceilDivDollar (p - b4_5M) 1000
  else if p ≤ b6M then
    ceilDivDollar (p * 9) 40000
  else if p ≤ b6_64286M then
    13500000 + ceilDivDollar (p - b6M) 1000
  else if p ≤ b9M then
    ceilDivDollar (p * 3) 10000
  else if p ≤ b10_08M then
    27000000 + ceilDivDollar (p - b9M) 1000
  else if p ≤ b20M then
    ceilDivDollar (p * 3) 8000
  else if p ≤ b21_73912M then
    75000000 + ceilDivDollar (p - b20M) 1000
  else
    ceilDivDollar (p * 17) 40000

def describeScale2Post2026Band (p : Nat) : String :=
  if p ≤ b4M then
    "Up to HK$4,000,000: fixed HK$100"
  else if p ≤ b4_32378M then
    "Marginal relief HK$4,000,001 to HK$4,323,780: HK$100 + 20% of excess over HK$4,000,000"
  else if p ≤ b4_5M then
    "HK$4,323,781 to HK$4,500,000: 1.5% rounded up to nearest HK$1"
  else if p ≤ b4_93548M then
    "Marginal relief HK$4,500,001 to HK$4,935,480: HK$67,500 + 10% of excess over HK$4,500,000"
  else if p ≤ b6M then
    "HK$4,935,481 to HK$6,000,000: 2.25% rounded up to nearest HK$1"
  else if p ≤ b6_64286M then
    "Marginal relief HK$6,000,001 to HK$6,642,860: HK$135,000 + 10% of excess over HK$6,000,000"
  else if p ≤ b9M then
    "HK$6,642,861 to HK$9,000,000: 3.0% rounded up to nearest HK$1"
  else if p ≤ b10_08M then
    "Marginal relief HK$9,000,001 to HK$10,080,000: HK$270,000 + 10% of excess over HK$9,000,000"
  else if p ≤ b20M then
    "HK$10,080,001 to HK$20,000,000: 3.75% rounded up to nearest HK$1"
  else if p ≤ b21_73912M then
    "Marginal relief HK$20,000,001 to HK$21,739,120: HK$750,000 + 10% of excess over HK$20,000,000"
  else if p ≤ b100M then
    "HK$21,739,121 to HK$100,000,000: 4.25% rounded up to nearest HK$1"
  else if p ≤ b109_57447M then
    "Marginal relief HK$100,000,001 to HK$109,574,470: HK$4,250,000 + 30% of excess over HK$100,000,000"
  else
    "Above HK$109,574,470: 6.5% rounded up to nearest HK$1"

structure StockDutyBreakdown where
  taxBaseCents : Nat
  buyerNoteCents : Nat
  sellerNoteCents : Nat
  instrumentCents : Nat
  totalCents : Nat
  deriving Repr, DecidableEq

def evalStockTransfer (dealPriceCents netAssetValueCents : Nat) (includeInstrument : Bool := true) :
    StockDutyBreakdown :=
  let base := if dealPriceCents ≥ netAssetValueCents then dealPriceCents else netAssetValueCents
  let perSide := if base == 0 then 0 else ceilDivDollar base 100000
  let inst := if includeInstrument then 500 else 0
  {
    taxBaseCents := base
    buyerNoteCents := perSide
    sellerNoteCents := perSide
    instrumentCents := inst
    totalCents := perSide + perSide + inst
  }

inductive LeaseTermBand where
  | uncertain
  | upTo1Year
  | over1To3Years
  | over3Years
  deriving Repr, DecidableEq

def evalLeaseDuty (band : LeaseTermBand) (rentBasisCents keyMoneyCents : Nat) (counterparts : Nat := 0) :
    Nat :=
  let rentDuty :=
    if rentBasisCents == 0 then 0
    else
      match band with
      | .uncertain => ceilDivDollar rentBasisCents 40000
      | .upTo1Year => ceilDivDollar rentBasisCents 40000
      | .over1To3Years => ceilDivDollar rentBasisCents 20000
      | .over3Years => ceilDivDollar rentBasisCents 10000
  let keyDuty := if keyMoneyCents == 0 then 0 else ceilDivDollar (keyMoneyCents * 17) 40000
  rentDuty + keyDuty + counterparts * 500

/-! ### Formal Verification Theorems (0 unproven assumptions) -/

private theorem add_mod_100_zero {a b : Nat} (ha : a % 100 = 0) (hb : b % 100 = 0) :
    (a + b) % 100 = 0 := by
  rw [Nat.add_mod, ha, hb]

theorem scale2Post2026_whole_dollar (p : Nat) :
    evalScale2Post2026 p % 100 = 0 := by
  by_cases c1 : p ≤ b4M
  · simp [evalScale2Post2026, c1]
  · by_cases c2 : p ≤ b4_32378M
    · simp only [evalScale2Post2026, c1, c2, ↓reduceIte]; exact add_mod_100_zero (by decide) (ceilDivDollar_mod_100 _ _)
    · by_cases c3 : p ≤ b4_5M
      · simp only [evalScale2Post2026, c1, c2, c3, ↓reduceIte]; exact ceilDivDollar_mod_100 _ _
      · by_cases c4 : p ≤ b4_93548M
        · simp only [evalScale2Post2026, c1, c2, c3, c4, ↓reduceIte]; exact add_mod_100_zero (by decide) (ceilDivDollar_mod_100 _ _)
        · by_cases c5 : p ≤ b6M
          · simp only [evalScale2Post2026, c1, c2, c3, c4, c5, ↓reduceIte]; exact ceilDivDollar_mod_100 _ _
          · by_cases c6 : p ≤ b6_64286M
            · simp only [evalScale2Post2026, c1, c2, c3, c4, c5, c6, ↓reduceIte]; exact add_mod_100_zero (by decide) (ceilDivDollar_mod_100 _ _)
            · by_cases c7 : p ≤ b9M
              · simp only [evalScale2Post2026, c1, c2, c3, c4, c5, c6, c7, ↓reduceIte]; exact ceilDivDollar_mod_100 _ _
              · by_cases c8 : p ≤ b10_08M
                · simp only [evalScale2Post2026, c1, c2, c3, c4, c5, c6, c7, c8, ↓reduceIte]; exact add_mod_100_zero (by decide) (ceilDivDollar_mod_100 _ _)
                · by_cases c9 : p ≤ b20M
                  · simp only [evalScale2Post2026, c1, c2, c3, c4, c5, c6, c7, c8, c9, ↓reduceIte]; exact ceilDivDollar_mod_100 _ _
                  · by_cases c10 : p ≤ b21_73912M
                    · simp only [evalScale2Post2026, c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, ↓reduceIte]; exact add_mod_100_zero (by decide) (ceilDivDollar_mod_100 _ _)
                    · by_cases c11 : p ≤ b100M
                      · simp only [evalScale2Post2026, c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, c11, ↓reduceIte]; exact ceilDivDollar_mod_100 _ _
                      · by_cases c12 : p ≤ b109_57447M
                        · simp only [evalScale2Post2026, c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, c11, c12, ↓reduceIte]; exact add_mod_100_zero (by decide) (ceilDivDollar_mod_100 _ _)
                        · simp only [evalScale2Post2026, c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, c11, c12, ↓reduceIte]; exact ceilDivDollar_mod_100 _ _

theorem legco_2026_brief_benchmarks :
    evalScale2Post2026 (hkd 100000000) = hkd 4250000 ∧
    evalScale2Post2026 (hkd 105000000) = hkd 5750000 ∧
    evalScale2Post2026 (hkd 110000000) = hkd 7150000 ∧
    evalScale3Post2026 (hkd 105000000) = hkd 4462500 ∧
    evalScale3Post2026 (hkd 110000000) = hkd 4675000 := by
  decide

theorem scale2Post2026_all_12_handoffs_no_drop :
    evalScale2Post2026 b4M ≤ evalScale2Post2026 (b4M + 1) ∧
    evalScale2Post2026 b4_32378M ≤ evalScale2Post2026 (b4_32378M + 1) ∧
    evalScale2Post2026 b4_5M ≤ evalScale2Post2026 (b4_5M + 1) ∧
    evalScale2Post2026 b4_93548M ≤ evalScale2Post2026 (b4_93548M + 1) ∧
    evalScale2Post2026 b6M ≤ evalScale2Post2026 (b6M + 1) ∧
    evalScale2Post2026 b6_64286M ≤ evalScale2Post2026 (b6_64286M + 1) ∧
    evalScale2Post2026 b9M ≤ evalScale2Post2026 (b9M + 1) ∧
    evalScale2Post2026 b10_08M ≤ evalScale2Post2026 (b10_08M + 1) ∧
    evalScale2Post2026 b20M ≤ evalScale2Post2026 (b20M + 1) ∧
    evalScale2Post2026 b21_73912M ≤ evalScale2Post2026 (b21_73912M + 1) ∧
    evalScale2Post2026 b100M ≤ evalScale2Post2026 (b100M + 1) ∧
    evalScale2Post2026 b109_57447M ≤ evalScale2Post2026 (b109_57447M + 1) := by
  decide

private theorem mono_of_step (f : Nat → Nat) (hStep : ∀ n : Nat, f n ≤ f (n + 1)) :
    ∀ {a b : Nat}, a ≤ b → f a ≤ f b := by
  intro a b hab
  induction b with
  | zero =>
    have ha : a = 0 := Nat.eq_zero_of_le_zero hab
    subst ha
    exact Nat.le_refl (f 0)
  | succ k ih =>
    cases Nat.eq_or_lt_of_le hab with
    | inl heq =>
      subst heq
      exact Nat.le_refl (f (k + 1))
    | inr hlt =>
      exact Nat.le_trans (ih (Nat.le_of_lt_succ hlt)) (hStep k)

private theorem eq_of_crossing {p B : Nat} (h1 : p ≤ B) (h2 : ¬(p + 1 ≤ B)) : p = B :=
  Nat.le_antisymm h1 (Nat.le_of_lt_succ (Nat.lt_of_not_ge h2))

private theorem notch_step (base sub k d p : Nat) :
    base + ceilDivDollar ((p - sub) * k) d ≤ base + ceilDivDollar ((p + 1 - sub) * k) d := by
  have h1 : p - sub ≤ p + 1 - sub := Nat.sub_le_sub_right (Nat.le_succ p) sub
  have h2 : (p - sub) * k ≤ (p + 1 - sub) * k := Nat.mul_le_mul_right k h1
  exact Nat.add_le_add_left (ceilDivDollar_monotone d h2) base

private theorem notch1_step (base sub d p : Nat) :
    base + ceilDivDollar (p - sub) d ≤ base + ceilDivDollar (p + 1 - sub) d := by
  have h1 : p - sub ≤ p + 1 - sub := Nat.sub_le_sub_right (Nat.le_succ p) sub
  exact Nat.add_le_add_left (ceilDivDollar_monotone d h1) base

private theorem rate_step (k d p : Nat) :
    ceilDivDollar (p * k) d ≤ ceilDivDollar ((p + 1) * k) d :=
  ceilDivDollar_monotone d (Nat.mul_le_mul_right k (Nat.le_succ p))

private theorem scale2Post2026_step (p : Nat) :
    evalScale2Post2026 p ≤ evalScale2Post2026 (p + 1) := by
  by_cases c1 : p ≤ b4M
  · by_cases c1' : p + 1 ≤ b4M
    · simp only [evalScale2Post2026, c1, c1', ↓reduceIte]; exact Nat.le_refl _
    · have hp := eq_of_crossing c1 c1'; subst hp; decide
  · have c1' : ¬(p + 1 ≤ b4M) := fun h => c1 (Nat.le_trans (Nat.le_succ p) h)
    by_cases c2 : p ≤ b4_32378M
    · by_cases c2' : p + 1 ≤ b4_32378M
      · simp only [evalScale2Post2026, c1, c1', c2, c2', ↓reduceIte]; exact notch1_step _ _ _ _
      · have hp := eq_of_crossing c2 c2'; subst hp; decide
    · have c2' : ¬(p + 1 ≤ b4_32378M) := fun h => c2 (Nat.le_trans (Nat.le_succ p) h)
      by_cases c3 : p ≤ b4_5M
      · by_cases c3' : p + 1 ≤ b4_5M
        · simp only [evalScale2Post2026, c1, c1', c2, c2', c3, c3', ↓reduceIte]; exact rate_step _ _ _
        · have hp := eq_of_crossing c3 c3'; subst hp; decide
      · have c3' : ¬(p + 1 ≤ b4_5M) := fun h => c3 (Nat.le_trans (Nat.le_succ p) h)
        by_cases c4 : p ≤ b4_93548M
        · by_cases c4' : p + 1 ≤ b4_93548M
          · simp only [evalScale2Post2026, c1, c1', c2, c2', c3, c3', c4, c4', ↓reduceIte]; exact notch1_step _ _ _ _
          · have hp := eq_of_crossing c4 c4'; subst hp; decide
        · have c4' : ¬(p + 1 ≤ b4_93548M) := fun h => c4 (Nat.le_trans (Nat.le_succ p) h)
          by_cases c5 : p ≤ b6M
          · by_cases c5' : p + 1 ≤ b6M
            · simp only [evalScale2Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', ↓reduceIte]; exact rate_step _ _ _
            · have hp := eq_of_crossing c5 c5'; subst hp; decide
          · have c5' : ¬(p + 1 ≤ b6M) := fun h => c5 (Nat.le_trans (Nat.le_succ p) h)
            by_cases c6 : p ≤ b6_64286M
            · by_cases c6' : p + 1 ≤ b6_64286M
              · simp only [evalScale2Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', c6, c6', ↓reduceIte]; exact notch1_step _ _ _ _
              · have hp := eq_of_crossing c6 c6'; subst hp; decide
            · have c6' : ¬(p + 1 ≤ b6_64286M) := fun h => c6 (Nat.le_trans (Nat.le_succ p) h)
              by_cases c7 : p ≤ b9M
              · by_cases c7' : p + 1 ≤ b9M
                · simp only [evalScale2Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', c6, c6', c7, c7', ↓reduceIte]; exact rate_step _ _ _
                · have hp := eq_of_crossing c7 c7'; subst hp; decide
              · have c7' : ¬(p + 1 ≤ b9M) := fun h => c7 (Nat.le_trans (Nat.le_succ p) h)
                by_cases c8 : p ≤ b10_08M
                · by_cases c8' : p + 1 ≤ b10_08M
                  · simp only [evalScale2Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', c6, c6', c7, c7', c8, c8', ↓reduceIte]; exact notch1_step _ _ _ _
                  · have hp := eq_of_crossing c8 c8'; subst hp; decide
                · have c8' : ¬(p + 1 ≤ b10_08M) := fun h => c8 (Nat.le_trans (Nat.le_succ p) h)
                  by_cases c9 : p ≤ b20M
                  · by_cases c9' : p + 1 ≤ b20M
                    · simp only [evalScale2Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', c6, c6', c7, c7', c8, c8', c9, c9', ↓reduceIte]; exact rate_step _ _ _
                    · have hp := eq_of_crossing c9 c9'; subst hp; decide
                  · have c9' : ¬(p + 1 ≤ b20M) := fun h => c9 (Nat.le_trans (Nat.le_succ p) h)
                    by_cases c10 : p ≤ b21_73912M
                    · by_cases c10' : p + 1 ≤ b21_73912M
                      · simp only [evalScale2Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', c6, c6', c7, c7', c8, c8', c9, c9', c10, c10', ↓reduceIte]; exact notch1_step _ _ _ _
                      · have hp := eq_of_crossing c10 c10'; subst hp; decide
                    · have c10' : ¬(p + 1 ≤ b21_73912M) := fun h => c10 (Nat.le_trans (Nat.le_succ p) h)
                      by_cases c11 : p ≤ b100M
                      · by_cases c11' : p + 1 ≤ b100M
                        · simp only [evalScale2Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', c6, c6', c7, c7', c8, c8', c9, c9', c10, c10', c11, c11', ↓reduceIte]; exact rate_step _ _ _
                        · have hp := eq_of_crossing c11 c11'; subst hp; decide
                      · have c11' : ¬(p + 1 ≤ b100M) := fun h => c11 (Nat.le_trans (Nat.le_succ p) h)
                        by_cases c12 : p ≤ b109_57447M
                        · by_cases c12' : p + 1 ≤ b109_57447M
                          · simp only [evalScale2Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', c6, c6', c7, c7', c8, c8', c9, c9', c10, c10', c11, c11', c12, c12', ↓reduceIte]; exact notch_step _ _ _ _ _
                          · have hp := eq_of_crossing c12 c12'; subst hp; decide
                        · have c12' : ¬(p + 1 ≤ b109_57447M) := fun h => c12 (Nat.le_trans (Nat.le_succ p) h)
                          simp only [evalScale2Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', c6, c6', c7, c7', c8, c8', c9, c9', c10, c10', c11, c11', c12, c12', ↓reduceIte]
                          exact rate_step _ _ _

theorem scale2Post2026_monotone {p1 p2 : Nat} (h : p1 ≤ p2) :
    evalScale2Post2026 p1 ≤ evalScale2Post2026 p2 :=
  mono_of_step evalScale2Post2026 scale2Post2026_step h

private theorem scale3Post2026_step (p : Nat) :
    evalScale3Post2026 p ≤ evalScale3Post2026 (p + 1) := by
  by_cases c1 : p ≤ b4M
  · by_cases c1' : p + 1 ≤ b4M
    · simp only [evalScale3Post2026, c1, c1', ↓reduceIte]; exact Nat.le_refl _
    · have hp := eq_of_crossing c1 c1'; subst hp; decide
  · have c1' : ¬(p + 1 ≤ b4M) := fun h => c1 (Nat.le_trans (Nat.le_succ p) h)
    by_cases c2 : p ≤ b4_32378M
    · by_cases c2' : p + 1 ≤ b4_32378M
      · simp only [evalScale3Post2026, c1, c1', c2, c2', ↓reduceIte]; exact notch1_step _ _ _ _
      · have hp := eq_of_crossing c2 c2'; subst hp; decide
    · have c2' : ¬(p + 1 ≤ b4_32378M) := fun h => c2 (Nat.le_trans (Nat.le_succ p) h)
      by_cases c3 : p ≤ b4_5M
      · by_cases c3' : p + 1 ≤ b4_5M
        · simp only [evalScale3Post2026, c1, c1', c2, c2', c3, c3', ↓reduceIte]; exact rate_step _ _ _
        · have hp := eq_of_crossing c3 c3'; subst hp; decide
      · have c3' : ¬(p + 1 ≤ b4_5M) := fun h => c3 (Nat.le_trans (Nat.le_succ p) h)
        by_cases c4 : p ≤ b4_93548M
        · by_cases c4' : p + 1 ≤ b4_93548M
          · simp only [evalScale3Post2026, c1, c1', c2, c2', c3, c3', c4, c4', ↓reduceIte]; exact notch1_step _ _ _ _
          · have hp := eq_of_crossing c4 c4'; subst hp; decide
        · have c4' : ¬(p + 1 ≤ b4_93548M) := fun h => c4 (Nat.le_trans (Nat.le_succ p) h)
          by_cases c5 : p ≤ b6M
          · by_cases c5' : p + 1 ≤ b6M
            · simp only [evalScale3Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', ↓reduceIte]; exact rate_step _ _ _
            · have hp := eq_of_crossing c5 c5'; subst hp; decide
          · have c5' : ¬(p + 1 ≤ b6M) := fun h => c5 (Nat.le_trans (Nat.le_succ p) h)
            by_cases c6 : p ≤ b6_64286M
            · by_cases c6' : p + 1 ≤ b6_64286M
              · simp only [evalScale3Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', c6, c6', ↓reduceIte]; exact notch1_step _ _ _ _
              · have hp := eq_of_crossing c6 c6'; subst hp; decide
            · have c6' : ¬(p + 1 ≤ b6_64286M) := fun h => c6 (Nat.le_trans (Nat.le_succ p) h)
              by_cases c7 : p ≤ b9M
              · by_cases c7' : p + 1 ≤ b9M
                · simp only [evalScale3Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', c6, c6', c7, c7', ↓reduceIte]; exact rate_step _ _ _
                · have hp := eq_of_crossing c7 c7'; subst hp; decide
              · have c7' : ¬(p + 1 ≤ b9M) := fun h => c7 (Nat.le_trans (Nat.le_succ p) h)
                by_cases c8 : p ≤ b10_08M
                · by_cases c8' : p + 1 ≤ b10_08M
                  · simp only [evalScale3Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', c6, c6', c7, c7', c8, c8', ↓reduceIte]; exact notch1_step _ _ _ _
                  · have hp := eq_of_crossing c8 c8'; subst hp; decide
                · have c8' : ¬(p + 1 ≤ b10_08M) := fun h => c8 (Nat.le_trans (Nat.le_succ p) h)
                  by_cases c9 : p ≤ b20M
                  · by_cases c9' : p + 1 ≤ b20M
                    · simp only [evalScale3Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', c6, c6', c7, c7', c8, c8', c9, c9', ↓reduceIte]; exact rate_step _ _ _
                    · have hp := eq_of_crossing c9 c9'; subst hp; decide
                  · have c9' : ¬(p + 1 ≤ b20M) := fun h => c9 (Nat.le_trans (Nat.le_succ p) h)
                    by_cases c10 : p ≤ b21_73912M
                    · by_cases c10' : p + 1 ≤ b21_73912M
                      · simp only [evalScale3Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', c6, c6', c7, c7', c8, c8', c9, c9', c10, c10', ↓reduceIte]; exact notch1_step _ _ _ _
                      · have hp := eq_of_crossing c10 c10'; subst hp; decide
                    · have c10' : ¬(p + 1 ≤ b21_73912M) := fun h => c10 (Nat.le_trans (Nat.le_succ p) h)
                      simp only [evalScale3Post2026, c1, c1', c2, c2', c3, c3', c4, c4', c5, c5', c6, c6', c7, c7', c8, c8', c9, c9', c10, c10', ↓reduceIte]
                      exact rate_step _ _ _

theorem scale3Post2026_monotone {p1 p2 : Nat} (h : p1 ≤ p2) :
    evalScale3Post2026 p1 ≤ evalScale3Post2026 p2 :=
  mono_of_step evalScale3Post2026 scale3Post2026_step h

theorem scale2_ge_scale3_post2026 (p : Nat) :
    evalScale3Post2026 p ≤ evalScale2Post2026 p := by
  by_cases h100 : p ≤ b100M
  · by_cases c1 : p ≤ b4M
    · simp [evalScale2Post2026, evalScale3Post2026, c1]
    · by_cases c2 : p ≤ b4_32378M
      · simp [evalScale2Post2026, evalScale3Post2026, c1, c2]
      · by_cases c3 : p ≤ b4_5M
        · simp [evalScale2Post2026, evalScale3Post2026, c1, c2, c3]
        · by_cases c4 : p ≤ b4_93548M
          · simp [evalScale2Post2026, evalScale3Post2026, c1, c2, c3, c4]
          · by_cases c5 : p ≤ b6M
            · simp [evalScale2Post2026, evalScale3Post2026, c1, c2, c3, c4, c5]
            · by_cases c6 : p ≤ b6_64286M
              · simp [evalScale2Post2026, evalScale3Post2026, c1, c2, c3, c4, c5, c6]
              · by_cases c7 : p ≤ b9M
                · simp [evalScale2Post2026, evalScale3Post2026, c1, c2, c3, c4, c5, c6, c7]
                · by_cases c8 : p ≤ b10_08M
                  · simp [evalScale2Post2026, evalScale3Post2026, c1, c2, c3, c4, c5, c6, c7, c8]
                  · by_cases c9 : p ≤ b20M
                    · simp [evalScale2Post2026, evalScale3Post2026, c1, c2, c3, c4, c5, c6, c7, c8, c9]
                    · by_cases c10 : p ≤ b21_73912M
                      · simp [evalScale2Post2026, evalScale3Post2026, c1, c2, c3, c4, c5, c6, c7, c8, c9, c10]
                      · simp [evalScale2Post2026, evalScale3Post2026, c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, h100]
  · have hp : b100M < p := Nat.lt_of_not_ge h100
    have c1 : ¬(p ≤ b4M) := Nat.not_le_of_gt (Nat.lt_trans (by decide) hp)
    have c2 : ¬(p ≤ b4_32378M) := Nat.not_le_of_gt (Nat.lt_trans (by decide) hp)
    have c3 : ¬(p ≤ b4_5M) := Nat.not_le_of_gt (Nat.lt_trans (by decide) hp)
    have c4 : ¬(p ≤ b4_93548M) := Nat.not_le_of_gt (Nat.lt_trans (by decide) hp)
    have c5 : ¬(p ≤ b6M) := Nat.not_le_of_gt (Nat.lt_trans (by decide) hp)
    have c6 : ¬(p ≤ b6_64286M) := Nat.not_le_of_gt (Nat.lt_trans (by decide) hp)
    have c7 : ¬(p ≤ b9M) := Nat.not_le_of_gt (Nat.lt_trans (by decide) hp)
    have c8 : ¬(p ≤ b10_08M) := Nat.not_le_of_gt (Nat.lt_trans (by decide) hp)
    have c9 : ¬(p ≤ b20M) := Nat.not_le_of_gt (Nat.lt_trans (by decide) hp)
    have c10 : ¬(p ≤ b21_73912M) := Nat.not_le_of_gt (Nat.lt_trans (by decide) hp)
    by_cases c12 : p ≤ b109_57447M
    · simp only [evalScale2Post2026, evalScale3Post2026, c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, h100, c12, ↓reduceIte]
      -- Show ceil(17*p / 40000)*100 <= 425000000 + ceil(3*(p - b100M) / 1000)*100
      have hSplit : p = b100M + (p - b100M) := (Nat.add_sub_of_le (Nat.le_of_lt hp)).symm
      have hL : ceilDivDollar (p * 17) 40000 = 425000000 + ceilDivDollar ((p - b100M) * 17) 40000 := by
        unfold ceilDivDollar b100M at *
        have hm : p * 17 = 40000 * 4250000 + (p - 10000000000) * 17 := by
          conv => lhs; rw [hSplit]; simp [b100M, Nat.add_mul]
        rw [hm, Nat.add_assoc, Nat.mul_add_div (by decide : 40000 > 0), Nat.add_mul]
      rw [hL]
      apply Nat.add_le_add_left
      unfold ceilDivDollar
      apply Nat.mul_le_mul_right
      -- ((e * 17 + 39999) / 40000) <= ((e * 3 + 999) / 1000) since 17/40000 <= 120/40000 = 3/1000
      have h40 : ((p - b100M) * 3 + 999) / 1000 = (((p - b100M) * 3 + 999) * 40) / 40000 := by
        have hd : (40000 : Nat) = 1000 * 40 := by decide
        rw [hd, Nat.mul_div_mul_right _ _ (by decide)]
      rw [h40]
      apply Nat.div_le_div_right
      have he : 1 ≤ p - b100M := Nat.sub_pos_of_lt hp
      have hLin : (p - b100M) * 17 + 39999 ≤ ((p - b100M) * 3 + 999) * 40 := by
        have h1 : (p - b100M) * 17 + 39 ≤ (p - b100M) * 17 + (p - b100M) * 103 :=
          Nat.add_le_add_left (Nat.le_trans (by decide : 39 ≤ 1 * 103) (Nat.mul_le_mul_right 103 he)) _
        have h2 : (p - b100M) * 17 + (p - b100M) * 103 = (p - b100M) * 120 := by
          rw [← Nat.mul_add]
        have h3 : (p - b100M) * 17 + 39999 = ((p - b100M) * 17 + 39) + 39960 := by
          rw [Nat.add_assoc]
        have h4 : ((p - b100M) * 3 + 999) * 40 = (p - b100M) * 120 + 39960 := by
          rw [Nat.add_mul, Nat.mul_assoc]
        rw [h3, h4, ← h2]
        exact Nat.add_le_add_right h1 39960
      exact hLin
    · simp only [evalScale2Post2026, evalScale3Post2026, c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, h100, c12, ↓reduceIte]
      unfold ceilDivDollar
      apply Nat.mul_le_mul_right
      have h2 : (p * 13 + 19999) / 20000 = ((p * 13 + 19999) * 2) / 40000 := by
        have hd : (40000 : Nat) = 20000 * 2 := by decide
        rw [hd, Nat.mul_div_mul_right _ _ (by decide)]
      rw [h2]
      apply Nat.div_le_div_right
      have hp1 : 1 ≤ p := Nat.le_trans (by decide : 1 ≤ b100M) (Nat.le_of_lt hp)
      have h1 : p * 17 + 1 ≤ p * 17 + p * 9 :=
        Nat.add_le_add_left (Nat.le_trans (by decide : 1 ≤ 1 * 9) (Nat.mul_le_mul_right 9 hp1)) _
      have h2' : p * 17 + p * 9 = p * 26 := by rw [← Nat.mul_add]
      have h3 : p * 17 + (40000 - 1) = (p * 17 + 1) + 39998 := by rw [Nat.add_assoc]
      have h4 : (p * 13 + 19999) * 2 = p * 26 + 39998 := by rw [Nat.add_mul, Nat.mul_assoc]
      rw [h3, h4, ← h2']
      exact Nat.add_le_add_right h1 39998

end HKRules.Rules.Cap117.StampDuty
