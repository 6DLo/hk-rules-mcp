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

/-- Head 2 receipt: the bought and sold contract notes plus the instrument of transfer, in HK cents. -/
structure StockDutyBreakdown where
  taxBaseCents : Nat
  buyerNoteCents : Nat
  sellerNoteCents : Nat
  instrumentCents : Nat
  totalCents : Nat
  deriving Repr, DecidableEq

/--
  Hong Kong stock transfer duty (Cap. 117 First Schedule Head 2) in exact HK cents.
  The tax base is the higher of the consideration and the value of the stock. The bought note and
  the sold note each pay 0.1% (the rate from 17 November 2023) of the tax base rounded up to the
  nearest HK$1,000, which is the same as 0.1% rounded up to the nearest HK$1
  (`ceilDivDollar base 100000`). The instrument of transfer adds a fixed HK$5.
-/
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

/--
  Head 1(2) lease term bands. The rent basis is the total rent payable over the term for a term of
  1 year or less, and the yearly or average yearly rent otherwise.
-/
inductive LeaseTermBand where
  /-- Term not defined or uncertain: 0.25% of the yearly or average yearly rent. -/
  | uncertain
  /-- Term of 1 year (12 months) or less: 0.25% of the total rent payable over the term. -/
  | upTo1Year
  /-- Term over 1 year and up to 3 years (36 months): 0.5% of the yearly or average yearly rent. -/
  | over1To3Years
  /-- Term over 3 years: 1% of the yearly or average yearly rent. -/
  | over3Years
  deriving Repr, DecidableEq

/--
  `hk_stamp_duty_eval` lease band codes (`secondary_cents_or_band`), as in `hk_rules_mcp/engine.py`:
  `0` uncertain, `1` up to 1 year, `2` over 1 to 3 years, `3` or more over 3 years.
-/
def leaseBandOfCode : Nat → LeaseTermBand
  | 0 => .uncertain
  | 1 => .upTo1Year
  | 2 => .over1To3Years
  | _ => .over3Years

/-- Head 1(2) rate on the rent basis, in basis points. -/
def leaseRateBps : LeaseTermBand → Nat
  | .uncertain => 25
  | .upTo1Year => 25
  | .over1To3Years => 50
  | .over3Years => 100

/--
  Lease duty (Cap. 117 First Schedule Head 1(2)) in exact HK cents: the band rate on the rent basis
  rounded up to the nearest HK$1, plus the optional key money component and HK$5 for each duplicate
  or counterpart. `hk_stamp_duty_eval` exposes only the rent basis and the band, so it always passes
  no key money and no counterparts.
-/
def evalLeaseDuty (band : LeaseTermBand) (rentBasisCents : Nat) (keyMoneyCents : Nat := 0)
    (counterparts : Nat := 0) : Nat :=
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

/--
  Fail-closed execution-date guard for stock transfers (issue #112): like every `hk_stamp_duty_eval`
  instrument type except `scale1_part2`, instruments executed before 26 February 2025 are refused
  (`none`). Earlier schedules, including the pre-17 November 2023 stock rate, are not modelled.
  From that date on the Head 2 rate does not change.
-/
def evalStockTransferOn? (d : YMD) (dealPriceCents netAssetValueCents : Nat) :
    Option StockDutyBreakdown :=
  if d.toKey < cap117Budget2025Cutoff.toKey then none
  else some (evalStockTransfer dealPriceCents netAssetValueCents)

/-- Fail-closed execution-date guard for leases (issue #112), as for `evalStockTransferOn?`. -/
def evalLeaseDutyOn? (d : YMD) (band : LeaseTermBand) (rentBasisCents : Nat) : Option Nat :=
  if d.toKey < cap117Budget2025Cutoff.toKey then none
  else some (evalLeaseDuty band rentBasisCents)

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

/-- Exact cent thresholds for historical Cap. 117 First Schedule Head 1(1)/(1A) Part 2 of Scale 1 (2013-02-23 to 2016-11-04 residential / 2013-02-23 to 2020-11-25 non-residential; repealed 2020-11-26). -/
def s1p2_2M         : Nat := 200000000
def s1p2_2_17647M   : Nat := 217647000
def s1p2_3M         : Nat := 300000000
def s1p2_3_29033M   : Nat := 329033000
def s1p2_4M         : Nat := 400000000
def s1p2_4_42858M   : Nat := 442858000
def s1p2_6M         : Nat := 600000000
def s1p2_6_72M      : Nat := 672000000
def s1p2_20M        : Nat := 2000000000
def s1p2_21_73913M  : Nat := 2173913000

/--
  Historical Cap. 117 First Schedule Head 1(1) & Head 1(1A) Part 2 of Scale 1
  Ad Valorem Stamp Duty rates (1.5% to 8.5%; in force 2013-02-23 to 2016-11-04
  for residential property [replaced 2016-11-05, aligned to Scale 2 since 2024-02-28]
  and 2013-02-23 to 2020-11-25 for non-residential property; repealed 2020-11-26).
  Input `p` and output are in exact HK cents, rounded up to nearest HK$1 (`100` cents):
  - Up to HK$2,000,000: `1.5%` -> `3 * p / 20000` dollars
  - HK$2,000,001 to HK$2,176,470: `HK$30,000 + 20%` of excess over `HK$2,000,000`
  - HK$2,176,471 to HK$3,000,000: `3.0%` -> `3 * p / 10000` dollars
  - HK$3,000,001 to HK$3,290,330: `HK$90,000 + 20%` of excess over `HK$3,000,000`
  - HK$3,290,331 to HK$4,000,000: `4.5%` -> `9 * p / 20000` dollars
  - HK$4,000,001 to HK$4,428,580: `HK$180,000 + 20%` of excess over `HK$4,000,000`
  - HK$4,428,581 to HK$6,000,000: `6.0%` -> `3 * p / 5000` dollars
  - HK$6,000,001 to HK$6,720,000: `HK$360,000 + 20%` of excess over `HK$6,000,000`
  - HK$6,720,001 to HK$20,000,000: `7.5%` -> `3 * p / 4000` dollars
  - HK$20,000,001 to HK$21,739,130: `HK$1,500,000 + 20%` of excess over `HK$20,000,000`
  - Above HK$21,739,130: `8.5%` -> `17 * p / 20000` dollars
-/
def evalScale1Part2 (p : Nat) : Nat :=
  if p ≤ s1p2_2M then
    ceilDivDollar (p * 3) 20000
  else if p ≤ s1p2_2_17647M then
    3000000 + ceilDivDollar (p - s1p2_2M) 500
  else if p ≤ s1p2_3M then
    ceilDivDollar (p * 3) 10000
  else if p ≤ s1p2_3_29033M then
    9000000 + ceilDivDollar (p - s1p2_3M) 500
  else if p ≤ s1p2_4M then
    ceilDivDollar (p * 9) 20000
  else if p ≤ s1p2_4_42858M then
    18000000 + ceilDivDollar (p - s1p2_4M) 500
  else if p ≤ s1p2_6M then
    ceilDivDollar (p * 3) 5000
  else if p ≤ s1p2_6_72M then
    36000000 + ceilDivDollar (p - s1p2_6M) 500
  else if p ≤ s1p2_20M then
    ceilDivDollar (p * 3) 4000
  else if p ≤ s1p2_21_73913M then
    150000000 + ceilDivDollar (p - s1p2_20M) 500
  else
    ceilDivDollar (p * 17) 20000

def describeScale1Part2Band (p : Nat) : String :=
  if p ≤ s1p2_2M then
    "Up to HK$2,000,000: 1.5% rounded up to nearest HK$1"
  else if p ≤ s1p2_2_17647M then
    "Marginal relief HK$2,000,001 to HK$2,176,470: HK$30,000 + 20% of excess over HK$2,000,000"
  else if p ≤ s1p2_3M then
    "HK$2,176,471 to HK$3,000,000: 3.0% rounded up to nearest HK$1"
  else if p ≤ s1p2_3_29033M then
    "Marginal relief HK$3,000,001 to HK$3,290,330: HK$90,000 + 20% of excess over HK$3,000,000"
  else if p ≤ s1p2_4M then
    "HK$3,290,331 to HK$4,000,000: 4.5% rounded up to nearest HK$1"
  else if p ≤ s1p2_4_42858M then
    "Marginal relief HK$4,000,001 to HK$4,428,580: HK$180,000 + 20% of excess over HK$4,000,000"
  else if p ≤ s1p2_6M then
    "HK$4,428,581 to HK$6,000,000: 6.0% rounded up to nearest HK$1"
  else if p ≤ s1p2_6_72M then
    "Marginal relief HK$6,000,001 to HK$6,720,000: HK$360,000 + 20% of excess over HK$6,000,000"
  else if p ≤ s1p2_20M then
    "HK$6,720,001 to HK$20,000,000: 7.5% rounded up to nearest HK$1"
  else if p ≤ s1p2_21_73913M then
    "Marginal relief HK$20,000,001 to HK$21,739,130: HK$1,500,000 + 20% of excess over HK$20,000,000"
  else
    "Above HK$21,739,130: 8.5% rounded up to nearest HK$1"

/-! ### Historical Part 2 of Scale 1 (2013-02-23 to 2020-11-25, repealed 2020-11-26) Formal Verification Theorems -/

theorem scale1Part2_whole_dollar (p : Nat) :
    evalScale1Part2 p % 100 = 0 := by
  by_cases c1 : p ≤ s1p2_2M
  · simp only [evalScale1Part2, c1, ↓reduceIte]; exact ceilDivDollar_mod_100 _ _
  · by_cases c2 : p ≤ s1p2_2_17647M
    · simp only [evalScale1Part2, c1, c2, ↓reduceIte]; exact add_mod_100_zero (by decide) (ceilDivDollar_mod_100 _ _)
    · by_cases c3 : p ≤ s1p2_3M
      · simp only [evalScale1Part2, c1, c2, c3, ↓reduceIte]; exact ceilDivDollar_mod_100 _ _
      · by_cases c4 : p ≤ s1p2_3_29033M
        · simp only [evalScale1Part2, c1, c2, c3, c4, ↓reduceIte]; exact add_mod_100_zero (by decide) (ceilDivDollar_mod_100 _ _)
        · by_cases c5 : p ≤ s1p2_4M
          · simp only [evalScale1Part2, c1, c2, c3, c4, c5, ↓reduceIte]; exact ceilDivDollar_mod_100 _ _
          · by_cases c6 : p ≤ s1p2_4_42858M
            · simp only [evalScale1Part2, c1, c2, c3, c4, c5, c6, ↓reduceIte]; exact add_mod_100_zero (by decide) (ceilDivDollar_mod_100 _ _)
            · by_cases c7 : p ≤ s1p2_6M
              · simp only [evalScale1Part2, c1, c2, c3, c4, c5, c6, c7, ↓reduceIte]; exact ceilDivDollar_mod_100 _ _
              · by_cases c8 : p ≤ s1p2_6_72M
                · simp only [evalScale1Part2, c1, c2, c3, c4, c5, c6, c7, c8, ↓reduceIte]; exact add_mod_100_zero (by decide) (ceilDivDollar_mod_100 _ _)
                · by_cases c9 : p ≤ s1p2_20M
                  · simp only [evalScale1Part2, c1, c2, c3, c4, c5, c6, c7, c8, c9, ↓reduceIte]; exact ceilDivDollar_mod_100 _ _
                  · by_cases c10 : p ≤ s1p2_21_73913M
                    · simp only [evalScale1Part2, c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, ↓reduceIte]; exact add_mod_100_zero (by decide) (ceilDivDollar_mod_100 _ _)
                    · simp only [evalScale1Part2, c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, ↓reduceIte]; exact ceilDivDollar_mod_100 _ _

theorem scale1Part2_govhk_schedule_benchmarks :
    evalScale1Part2 0 = 0 ∧
    evalScale1Part2 (hkd 2000000) = hkd 30000 ∧
    evalScale1Part2 (hkd 2100000) = hkd 50000 ∧
    evalScale1Part2 (hkd 2176470) = hkd 65294 ∧
    evalScale1Part2 (hkd 3000000) = hkd 90000 ∧
    evalScale1Part2 (hkd 3100000) = hkd 110000 ∧
    evalScale1Part2 (hkd 4000000) = hkd 180000 ∧
    evalScale1Part2 (hkd 4200000) = hkd 220000 ∧
    evalScale1Part2 (hkd 6000000) = hkd 360000 ∧
    evalScale1Part2 (hkd 6500000) = hkd 460000 ∧
    evalScale1Part2 (hkd 20000000) = hkd 1500000 ∧
    evalScale1Part2 (hkd 21000000) = hkd 1700000 ∧
    evalScale1Part2 (hkd 21739130) = hkd 1847826 ∧
    evalScale1Part2 (hkd 30000000) = hkd 2550000 := by
  decide

theorem scale1Part2_legco_rounding_1hkd_anomaly :
    evalScale1Part2 329033000 = 14806600 ∧
    evalScale1Part2 329033001 = 14806500 ∧
    evalScale1Part2 329033333 = 14806500 ∧
    evalScale1Part2 329033334 = 14806600 ∧
    evalScale1Part2 442858000 = 26571600 ∧
    evalScale1Part2 442858001 = 26571500 ∧
    evalScale1Part2 442858333 = 26571500 ∧
    evalScale1Part2 442858334 = 26571600 ∧
    evalScale1Part2 s1p2_2M ≤ evalScale1Part2 (s1p2_2M + 1) ∧
    evalScale1Part2 s1p2_2_17647M ≤ evalScale1Part2 (s1p2_2_17647M + 1) ∧
    evalScale1Part2 s1p2_3M ≤ evalScale1Part2 (s1p2_3M + 1) ∧
    evalScale1Part2 s1p2_4M ≤ evalScale1Part2 (s1p2_4M + 1) ∧
    evalScale1Part2 s1p2_6M ≤ evalScale1Part2 (s1p2_6M + 1) ∧
    evalScale1Part2 s1p2_6_72M ≤ evalScale1Part2 (s1p2_6_72M + 1) ∧
    evalScale1Part2 s1p2_20M ≤ evalScale1Part2 (s1p2_20M + 1) ∧
    evalScale1Part2 s1p2_21_73913M ≤ evalScale1Part2 (s1p2_21_73913M + 1) := by
  decide

private def s1p2_3_29033333M : Nat := 329033333
private def s1p2_4_42858333M : Nat := 442858333

private def evalScale1Part2Envelope (p : Cents) : Cents :=
  if p ≤ s1p2_2M then
    ceilDivDollar (p * 3) 20000
  else if p ≤ s1p2_2_17647M then
    3000000 + ceilDivDollar (p - s1p2_2M) 500
  else if p ≤ s1p2_3M then
    ceilDivDollar (p * 3) 10000
  else if p ≤ s1p2_3_29033M then
    9000000 + ceilDivDollar (p - s1p2_3M) 500
  else if p ≤ s1p2_3_29033333M then
    14806600
  else if p ≤ s1p2_4M then
    ceilDivDollar (p * 9) 20000
  else if p ≤ s1p2_4_42858M then
    18000000 + ceilDivDollar (p - s1p2_4M) 500
  else if p ≤ s1p2_4_42858333M then
    26571600
  else if p ≤ s1p2_6M then
    ceilDivDollar (p * 3) 5000
  else if p ≤ s1p2_6_72M then
    36000000 + ceilDivDollar (p - s1p2_6M) 500
  else if p ≤ s1p2_20M then
    ceilDivDollar (p * 3) 4000
  else if p ≤ s1p2_21_73913M then
    150000000 + ceilDivDollar (p - s1p2_20M) 500
  else
    ceilDivDollar (p * 17) 20000

private theorem scale1Part2_le_envelope (p : Nat) :
    evalScale1Part2 p ≤ evalScale1Part2Envelope p := by
  by_cases c1 : p ≤ s1p2_2M
  · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, ↓reduceIte]; exact Nat.le_refl _
  · by_cases c2 : p ≤ s1p2_2_17647M
    · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, ↓reduceIte]; exact Nat.le_refl _
    · by_cases c3 : p ≤ s1p2_3M
      · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, ↓reduceIte]; exact Nat.le_refl _
      · by_cases c4 : p ≤ s1p2_3_29033M
        · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, ↓reduceIte]; exact Nat.le_refl _
        · by_cases c4p : p ≤ s1p2_3_29033333M
          · have c5 : p ≤ s1p2_4M := Nat.le_trans c4p (by decide)
            simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, ↓reduceIte]
            have hUpper : ceilDivDollar (p * 9) 20000 ≤ ceilDivDollar (s1p2_3_29033333M * 9) 20000 :=
              ceilDivDollar_monotone 20000 (Nat.mul_le_mul_right 9 c4p)
            exact Nat.le_trans hUpper (by decide)
          · by_cases c5 : p ≤ s1p2_4M
            · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, ↓reduceIte]; exact Nat.le_refl _
            · by_cases c6 : p ≤ s1p2_4_42858M
              · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, ↓reduceIte]; exact Nat.le_refl _
              · by_cases c6p : p ≤ s1p2_4_42858333M
                · have c7 : p ≤ s1p2_6M := Nat.le_trans c6p (by decide)
                  simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, ↓reduceIte]
                  have hUpper : ceilDivDollar (p * 3) 5000 ≤ ceilDivDollar (s1p2_4_42858333M * 3) 5000 :=
                    ceilDivDollar_monotone 5000 (Nat.mul_le_mul_right 3 c6p)
                  exact Nat.le_trans hUpper (by decide)
                · by_cases c7 : p ≤ s1p2_6M
                  · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, ↓reduceIte]; exact Nat.le_refl _
                  · by_cases c8 : p ≤ s1p2_6_72M
                    · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, c8, ↓reduceIte]; exact Nat.le_refl _
                    · by_cases c9 : p ≤ s1p2_20M
                      · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, c8, c9, ↓reduceIte]; exact Nat.le_refl _
                      · by_cases c10 : p ≤ s1p2_21_73913M
                        · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, c8, c9, c10, ↓reduceIte]; exact Nat.le_refl _
                        · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, c8, c9, c10, ↓reduceIte]; exact Nat.le_refl _

private theorem envelope_le_scale1Part2_add_100 (p : Nat) :
    evalScale1Part2Envelope p ≤ evalScale1Part2 p + 100 := by
  by_cases c1 : p ≤ s1p2_2M
  · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, ↓reduceIte]; exact Nat.le_add_right _ 100
  · by_cases c2 : p ≤ s1p2_2_17647M
    · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, ↓reduceIte]; exact Nat.le_add_right _ 100
    · by_cases c3 : p ≤ s1p2_3M
      · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, ↓reduceIte]; exact Nat.le_add_right _ 100
      · by_cases c4 : p ≤ s1p2_3_29033M
        · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, ↓reduceIte]; exact Nat.le_add_right _ 100
        · by_cases c4p : p ≤ s1p2_3_29033333M
          · have c5 : p ≤ s1p2_4M := Nat.le_trans c4p (by decide)
            simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, ↓reduceIte]
            have hp1 : s1p2_3_29033M + 1 ≤ p := Nat.succ_le_of_lt (Nat.lt_of_not_ge c4)
            have hLower : ceilDivDollar ((s1p2_3_29033M + 1) * 9) 20000 ≤ ceilDivDollar (p * 9) 20000 :=
              ceilDivDollar_monotone 20000 (Nat.mul_le_mul_right 9 hp1)
            exact Nat.add_le_add_right (Nat.le_trans (by decide : 14806500 ≤ ceilDivDollar ((s1p2_3_29033M + 1) * 9) 20000) hLower) 100
          · by_cases c5 : p ≤ s1p2_4M
            · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, ↓reduceIte]; exact Nat.le_add_right _ 100
            · by_cases c6 : p ≤ s1p2_4_42858M
              · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, ↓reduceIte]; exact Nat.le_add_right _ 100
              · by_cases c6p : p ≤ s1p2_4_42858333M
                · have c7 : p ≤ s1p2_6M := Nat.le_trans c6p (by decide)
                  simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, ↓reduceIte]
                  have hp1 : s1p2_4_42858M + 1 ≤ p := Nat.succ_le_of_lt (Nat.lt_of_not_ge c6)
                  have hLower : ceilDivDollar ((s1p2_4_42858M + 1) * 3) 5000 ≤ ceilDivDollar (p * 3) 5000 :=
                    ceilDivDollar_monotone 5000 (Nat.mul_le_mul_right 3 hp1)
                  exact Nat.add_le_add_right (Nat.le_trans (by decide : 26571500 ≤ ceilDivDollar ((s1p2_4_42858M + 1) * 3) 5000) hLower) 100
                · by_cases c7 : p ≤ s1p2_6M
                  · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, ↓reduceIte]; exact Nat.le_add_right _ 100
                  · by_cases c8 : p ≤ s1p2_6_72M
                    · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, c8, ↓reduceIte]; exact Nat.le_add_right _ 100
                    · by_cases c9 : p ≤ s1p2_20M
                      · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, c8, c9, ↓reduceIte]; exact Nat.le_add_right _ 100
                      · by_cases c10 : p ≤ s1p2_21_73913M
                        · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, c8, c9, c10, ↓reduceIte]; exact Nat.le_add_right _ 100
                        · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, c8, c9, c10, ↓reduceIte]; exact Nat.le_add_right _ 100

private theorem scale1Part2Envelope_step (p : Nat) :
    evalScale1Part2Envelope p ≤ evalScale1Part2Envelope (p + 1) := by
  by_cases c1 : p ≤ s1p2_2M
  · by_cases c1' : p + 1 ≤ s1p2_2M
    · simp only [evalScale1Part2Envelope, c1, c1', ↓reduceIte]; exact rate_step _ _ _
    · have hp := eq_of_crossing c1 c1'; subst hp; decide
  · have c1' : ¬(p + 1 ≤ s1p2_2M) := fun h => c1 (Nat.le_trans (Nat.le_succ p) h)
    by_cases c2 : p ≤ s1p2_2_17647M
    · by_cases c2' : p + 1 ≤ s1p2_2_17647M
      · simp only [evalScale1Part2Envelope, c1, c1', c2, c2', ↓reduceIte]; exact notch1_step _ _ _ _
      · have hp := eq_of_crossing c2 c2'; subst hp; decide
    · have c2' : ¬(p + 1 ≤ s1p2_2_17647M) := fun h => c2 (Nat.le_trans (Nat.le_succ p) h)
      by_cases c3 : p ≤ s1p2_3M
      · by_cases c3' : p + 1 ≤ s1p2_3M
        · simp only [evalScale1Part2Envelope, c1, c1', c2, c2', c3, c3', ↓reduceIte]; exact rate_step _ _ _
        · have hp := eq_of_crossing c3 c3'; subst hp; decide
      · have c3' : ¬(p + 1 ≤ s1p2_3M) := fun h => c3 (Nat.le_trans (Nat.le_succ p) h)
        by_cases c4 : p ≤ s1p2_3_29033M
        · by_cases c4' : p + 1 ≤ s1p2_3_29033M
          · simp only [evalScale1Part2Envelope, c1, c1', c2, c2', c3, c3', c4, c4', ↓reduceIte]; exact notch1_step _ _ _ _
          · have hp := eq_of_crossing c4 c4'; subst hp; decide
        · have c4' : ¬(p + 1 ≤ s1p2_3_29033M) := fun h => c4 (Nat.le_trans (Nat.le_succ p) h)
          by_cases c4p : p ≤ s1p2_3_29033333M
          · by_cases c4p' : p + 1 ≤ s1p2_3_29033333M
            · simp only [evalScale1Part2Envelope, c1, c1', c2, c2', c3, c3', c4, c4', c4p, c4p', ↓reduceIte]; exact Nat.le_refl _
            · have hp := eq_of_crossing c4p c4p'; subst hp; decide
          · have c4p' : ¬(p + 1 ≤ s1p2_3_29033333M) := fun h => c4p (Nat.le_trans (Nat.le_succ p) h)
            by_cases c5 : p ≤ s1p2_4M
            · by_cases c5' : p + 1 ≤ s1p2_4M
              · simp only [evalScale1Part2Envelope, c1, c1', c2, c2', c3, c3', c4, c4', c4p, c4p', c5, c5', ↓reduceIte]; exact rate_step _ _ _
              · have hp := eq_of_crossing c5 c5'; subst hp; decide
            · have c5' : ¬(p + 1 ≤ s1p2_4M) := fun h => c5 (Nat.le_trans (Nat.le_succ p) h)
              by_cases c6 : p ≤ s1p2_4_42858M
              · by_cases c6' : p + 1 ≤ s1p2_4_42858M
                · simp only [evalScale1Part2Envelope, c1, c1', c2, c2', c3, c3', c4, c4', c4p, c4p', c5, c5', c6, c6', ↓reduceIte]; exact notch1_step _ _ _ _
                · have hp := eq_of_crossing c6 c6'; subst hp; decide
              · have c6' : ¬(p + 1 ≤ s1p2_4_42858M) := fun h => c6 (Nat.le_trans (Nat.le_succ p) h)
                by_cases c6p : p ≤ s1p2_4_42858333M
                · by_cases c6p' : p + 1 ≤ s1p2_4_42858333M
                  · simp only [evalScale1Part2Envelope, c1, c1', c2, c2', c3, c3', c4, c4', c4p, c4p', c5, c5', c6, c6', c6p, c6p', ↓reduceIte]; exact Nat.le_refl _
                  · have hp := eq_of_crossing c6p c6p'; subst hp; decide
                · have c6p' : ¬(p + 1 ≤ s1p2_4_42858333M) := fun h => c6p (Nat.le_trans (Nat.le_succ p) h)
                  by_cases c7 : p ≤ s1p2_6M
                  · by_cases c7' : p + 1 ≤ s1p2_6M
                    · simp only [evalScale1Part2Envelope, c1, c1', c2, c2', c3, c3', c4, c4', c4p, c4p', c5, c5', c6, c6', c6p, c6p', c7, c7', ↓reduceIte]; exact rate_step _ _ _
                    · have hp := eq_of_crossing c7 c7'; subst hp; decide
                  · have c7' : ¬(p + 1 ≤ s1p2_6M) := fun h => c7 (Nat.le_trans (Nat.le_succ p) h)
                    by_cases c8 : p ≤ s1p2_6_72M
                    · by_cases c8' : p + 1 ≤ s1p2_6_72M
                      · simp only [evalScale1Part2Envelope, c1, c1', c2, c2', c3, c3', c4, c4', c4p, c4p', c5, c5', c6, c6', c6p, c6p', c7, c7', c8, c8', ↓reduceIte]; exact notch1_step _ _ _ _
                      · have hp := eq_of_crossing c8 c8'; subst hp; decide
                    · have c8' : ¬(p + 1 ≤ s1p2_6_72M) := fun h => c8 (Nat.le_trans (Nat.le_succ p) h)
                      by_cases c9 : p ≤ s1p2_20M
                      · by_cases c9' : p + 1 ≤ s1p2_20M
                        · simp only [evalScale1Part2Envelope, c1, c1', c2, c2', c3, c3', c4, c4', c4p, c4p', c5, c5', c6, c6', c6p, c6p', c7, c7', c8, c8', c9, c9', ↓reduceIte]; exact rate_step _ _ _
                        · have hp := eq_of_crossing c9 c9'; subst hp; decide
                      · have c9' : ¬(p + 1 ≤ s1p2_20M) := fun h => c9 (Nat.le_trans (Nat.le_succ p) h)
                        by_cases c10 : p ≤ s1p2_21_73913M
                        · by_cases c10' : p + 1 ≤ s1p2_21_73913M
                          · simp only [evalScale1Part2Envelope, c1, c1', c2, c2', c3, c3', c4, c4', c4p, c4p', c5, c5', c6, c6', c6p, c6p', c7, c7', c8, c8', c9, c9', c10, c10', ↓reduceIte]; exact notch1_step _ _ _ _
                          · have hp := eq_of_crossing c10 c10'; subst hp; decide
                        · have c10' : ¬(p + 1 ≤ s1p2_21_73913M) := fun h => c10 (Nat.le_trans (Nat.le_succ p) h)
                          simp only [evalScale1Part2Envelope, c1, c1', c2, c2', c3, c3', c4, c4', c4p, c4p', c5, c5', c6, c6', c6p, c6p', c7, c7', c8, c8', c9, c9', c10, c10', ↓reduceIte]
                          exact rate_step _ _ _

private theorem scale1Part2Envelope_monotone {p1 p2 : Nat} (h : p1 ≤ p2) :
    evalScale1Part2Envelope p1 ≤ evalScale1Part2Envelope p2 :=
  mono_of_step evalScale1Part2Envelope scale1Part2Envelope_step h

theorem scale1Part2_monotone {p1 p2 : Nat} (h : p1 ≤ p2) :
    evalScale1Part2 p1 ≤ evalScale1Part2 p2 + 100 :=
  Nat.le_trans (scale1Part2_le_envelope p1)
    (Nat.le_trans (scale1Part2Envelope_monotone h) (envelope_le_scale1Part2_add_100 p2))

private theorem scale1Part2_eq_envelope_mul_1000 (k : Nat) :
    evalScale1Part2 (k * 1000) = evalScale1Part2Envelope (k * 1000) := by
  by_cases c1 : k * 1000 ≤ s1p2_2M
  · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, ↓reduceIte]
  · by_cases c2 : k * 1000 ≤ s1p2_2_17647M
    · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, ↓reduceIte]
    · by_cases c3 : k * 1000 ≤ s1p2_3M
      · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, ↓reduceIte]
      · by_cases c4 : k * 1000 ≤ s1p2_3_29033M
        · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, ↓reduceIte]
        · have c4p : ¬(k * 1000 ≤ s1p2_3_29033333M) := by
            unfold s1p2_3_29033M at c4
            unfold s1p2_3_29033333M
            omega
          by_cases c5 : k * 1000 ≤ s1p2_4M
          · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, ↓reduceIte]
          · by_cases c6 : k * 1000 ≤ s1p2_4_42858M
            · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, ↓reduceIte]
            · have c6p : ¬(k * 1000 ≤ s1p2_4_42858333M) := by
                unfold s1p2_4_42858M at c6
                unfold s1p2_4_42858333M
                omega
              by_cases c7 : k * 1000 ≤ s1p2_6M
              · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, ↓reduceIte]
              · by_cases c8 : k * 1000 ≤ s1p2_6_72M
                · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, c8, ↓reduceIte]
                · by_cases c9 : k * 1000 ≤ s1p2_20M
                  · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, c8, c9, ↓reduceIte]
                  · by_cases c10 : k * 1000 ≤ s1p2_21_73913M
                    · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, c8, c9, c10, ↓reduceIte]
                    · simp only [evalScale1Part2, evalScale1Part2Envelope, c1, c2, c3, c4, c4p, c5, c6, c6p, c7, c8, c9, c10, ↓reduceIte]

theorem scale1Part2_monotone_hk10 {k1 k2 : Nat} (h : k1 ≤ k2) :
    evalScale1Part2 (k1 * 1000) ≤ evalScale1Part2 (k2 * 1000) := by
  rw [scale1Part2_eq_envelope_mul_1000 k1, scale1Part2_eq_envelope_mul_1000 k2]
  exact scale1Part2Envelope_monotone (Nat.mul_le_mul_right 1000 h)

theorem scale1Part2_ge_scale3_above_6600hkd {p : Nat} (hp : 660001 ≤ p) :
    evalScale3Post2026 p ≤ evalScale1Part2 p := by
  by_cases h2m : p ≤ 200000000
  · have hb4 : p ≤ b4M := by unfold b4M; omega
    have hs1 : p ≤ s1p2_2M := h2m
    simp only [evalScale3Post2026, evalScale1Part2, hb4, hs1, ↓reduceIte]
    have hLow : ceilDivDollar (660001 * 3) 20000 ≤ ceilDivDollar (p * 3) 20000 :=
      ceilDivDollar_monotone 20000 (Nat.mul_le_mul_right 3 hp)
    exact Nat.le_trans (by decide : 10000 ≤ ceilDivDollar (660001 * 3) 20000) hLow
  · by_cases h4m : p ≤ 400000000
    · have hs3 : evalScale3Post2026 p ≤ evalScale3Post2026 400000000 := scale3Post2026_monotone h4m
      have hs3v : evalScale3Post2026 400000000 = 10000 := by decide
      have hs1 : evalScale1Part2 200000000 ≤ evalScale1Part2 p + 100 :=
        scale1Part2_monotone (by omega : 200000000 ≤ p)
      have hs1v : evalScale1Part2 200000000 = 3000000 := by decide
      omega
    · by_cases h6m : p ≤ 600000000
      · have hs3 : evalScale3Post2026 p ≤ evalScale3Post2026 600000000 := scale3Post2026_monotone h6m
        have hs3v : evalScale3Post2026 600000000 = 13500000 := by decide
        have hs1 : evalScale1Part2 400000000 ≤ evalScale1Part2 p + 100 :=
          scale1Part2_monotone (by omega : 400000000 ≤ p)
        have hs1v : evalScale1Part2 400000000 = 18000000 := by decide
        omega
      · by_cases h9m : p ≤ 900000000
        · have hs3 : evalScale3Post2026 p ≤ evalScale3Post2026 900000000 := scale3Post2026_monotone h9m
          have hs3v : evalScale3Post2026 900000000 = 27000000 := by decide
          have hs1 : evalScale1Part2 600000000 ≤ evalScale1Part2 p + 100 :=
            scale1Part2_monotone (by omega : 600000000 ≤ p)
          have hs1v : evalScale1Part2 600000000 = 36000000 := by decide
          omega
        · by_cases h16m : p ≤ 1600000000
          · have hs3 : evalScale3Post2026 p ≤ evalScale3Post2026 1600000000 := scale3Post2026_monotone h16m
            have hs3v : evalScale3Post2026 1600000000 = 60000000 := by decide
            have hs1 : evalScale1Part2 900000000 ≤ evalScale1Part2 p + 100 :=
              scale1Part2_monotone (by omega : 900000000 ≤ p)
            have hs1v : evalScale1Part2 900000000 = 67500000 := by decide
            omega
          · by_cases h21m : p ≤ 2173913000
            · have hs3 : evalScale3Post2026 p ≤ evalScale3Post2026 2173913000 := scale3Post2026_monotone h21m
              have hs3v : evalScale3Post2026 2173913000 = 92391400 := by decide
              have hs1 : evalScale1Part2 1600000000 ≤ evalScale1Part2 p + 100 :=
                scale1Part2_monotone (by omega : 1600000000 ≤ p)
              have hs1v : evalScale1Part2 1600000000 = 120000000 := by decide
              omega
            · have hpTop : 2173913000 < p := Nat.lt_of_not_ge h21m
              have b1 : ¬(p ≤ b4M) := by unfold b4M; omega
              have b2 : ¬(p ≤ b4_32378M) := by unfold b4_32378M; omega
              have b3 : ¬(p ≤ b4_5M) := by unfold b4_5M; omega
              have b4 : ¬(p ≤ b4_93548M) := by unfold b4_93548M; omega
              have b5 : ¬(p ≤ b6M) := by unfold b6M; omega
              have b6 : ¬(p ≤ b6_64286M) := by unfold b6_64286M; omega
              have b7 : ¬(p ≤ b9M) := by unfold b9M; omega
              have b8 : ¬(p ≤ b10_08M) := by unfold b10_08M; omega
              have b9 : ¬(p ≤ b20M) := by unfold b20M; omega
              have b10 : ¬(p ≤ b21_73912M) := by unfold b21_73912M; omega
              have s1 : ¬(p ≤ s1p2_2M) := by unfold s1p2_2M; omega
              have s2 : ¬(p ≤ s1p2_2_17647M) := by unfold s1p2_2_17647M; omega
              have s3 : ¬(p ≤ s1p2_3M) := by unfold s1p2_3M; omega
              have s4 : ¬(p ≤ s1p2_3_29033M) := by unfold s1p2_3_29033M; omega
              have s5 : ¬(p ≤ s1p2_4M) := by unfold s1p2_4M; omega
              have s6 : ¬(p ≤ s1p2_4_42858M) := by unfold s1p2_4_42858M; omega
              have s7 : ¬(p ≤ s1p2_6M) := by unfold s1p2_6M; omega
              have s8 : ¬(p ≤ s1p2_6_72M) := by unfold s1p2_6_72M; omega
              have s9 : ¬(p ≤ s1p2_20M) := by unfold s1p2_20M; omega
              have s10 : ¬(p ≤ s1p2_21_73913M) := by unfold s1p2_21_73913M; omega
              simp only [evalScale3Post2026, evalScale1Part2, b1, b2, b3, b4, b5, b6, b7, b8, b9, b10,
                s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, ↓reduceIte]
              unfold ceilDivDollar
              apply Nat.mul_le_mul_right
              have h2 : (p * 17 + 19999) / 20000 = ((p * 17 + 19999) * 2) / 40000 := by
                have hd : (40000 : Nat) = 20000 * 2 := by decide
                rw [hd, Nat.mul_div_mul_right _ _ (by decide)]
              rw [h2]
              apply Nat.div_le_div_right
              omega

/-! ### Head 2 stock transfers and Head 1(2) leases (issue #144) -/

/--
  Head 2 receipt structure: the tax base is the higher of the consideration and the value of the
  stock, the bought and sold notes pay the same duty, and the instrument of transfer adds HK$5.
-/
theorem stock_duty_two_notes_on_higher_of_price_and_value_plus_hk5
    (dealPriceCents netAssetValueCents : Nat) :
    let br := evalStockTransfer dealPriceCents netAssetValueCents
    br.taxBaseCents = max dealPriceCents netAssetValueCents ∧
    br.buyerNoteCents = br.sellerNoteCents ∧
    br.instrumentCents = 500 ∧
    br.totalCents = br.buyerNoteCents + br.sellerNoteCents + 500 := by
  simp only [evalStockTransfer, beq_iff_eq, Nat.max_def, ↓reduceIte, and_true]
  repeat' split
  all_goals omega

/--
  Each contract note is 0.1% of the tax base rounded up to the nearest HK$1,000 (the IRD
  computation). Equivalently, it is the least whole-dollar amount that is at least 0.1% of the
  tax base.
-/
theorem stock_note_0_1pct_of_base_rounded_up_to_hk1000
    (dealPriceCents netAssetValueCents : Nat) (includeInstrument : Bool) :
    let br := evalStockTransfer dealPriceCents netAssetValueCents includeInstrument
    br.buyerNoteCents * 1000 = (br.taxBaseCents + 99999) / 100000 * 100000 ∧
    br.buyerNoteCents % 100 = 0 ∧
    br.taxBaseCents ≤ br.buyerNoteCents * 1000 ∧
    br.buyerNoteCents * 1000 < br.taxBaseCents + 100000 := by
  simp only [evalStockTransfer, ceilDivDollar, beq_iff_eq]
  repeat' split
  all_goals omega

/--
  Rounding each note up separately never costs less than rounding the combined 0.2% once, and
  costs at most HK$1 more (`2 * ceil(0.1% * C) >= ceil(0.2% * C)`).
-/
theorem stock_per_note_rounding_dominates_combined_0_2pct
    (dealPriceCents netAssetValueCents : Nat) (includeInstrument : Bool) :
    let br := evalStockTransfer dealPriceCents netAssetValueCents includeInstrument
    ceilDivDollar br.taxBaseCents 50000 ≤ br.buyerNoteCents + br.sellerNoteCents ∧
    br.buyerNoteCents + br.sellerNoteCents ≤ ceilDivDollar br.taxBaseCents 50000 + 100 := by
  simp only [evalStockTransfer, ceilDivDollar, beq_iff_eq]
  repeat' split
  all_goals omega

/-- Total stock duty never falls when the consideration or the value of the stock rises. -/
theorem stock_duty_monotone_in_consideration_and_value {c1 c2 v1 v2 : Nat}
    (hc : c1 ≤ c2) (hv : v1 ≤ v2) (includeInstrument : Bool) :
    (evalStockTransfer c1 v1 includeInstrument).totalCents ≤
      (evalStockTransfer c2 v2 includeInstrument).totalCents := by
  simp only [evalStockTransfer, ceilDivDollar, beq_iff_eq]
  repeat' split
  all_goals omega

/--
  Lease duty without key money or counterparts is the band rate on the rent basis rounded up to
  the nearest HK$1. It equals the IRD computation, which first rounds the rent basis up to the
  nearest HK$100 and then rounds the duty up to the nearest HK$1.
-/
theorem lease_duty_is_band_rate_rounded_up_to_hk1 (band : LeaseTermBand) (rentBasisCents : Nat) :
    evalLeaseDuty band rentBasisCents % 100 = 0 ∧
    rentBasisCents * leaseRateBps band ≤ evalLeaseDuty band rentBasisCents * 10000 ∧
    evalLeaseDuty band rentBasisCents * 10000 < rentBasisCents * leaseRateBps band + 1000000 ∧
    evalLeaseDuty band rentBasisCents =
      ceilDivDollar ((rentBasisCents + 9999) / 10000 * 10000 * leaseRateBps band) 1000000 := by
  cases band <;> simp only [evalLeaseDuty, leaseRateBps, ceilDivDollar, beq_iff_eq] <;> repeat' split
  all_goals omega

/--
  `hk_stamp_duty_eval` band codes `0` and `1` charge 0.25%, code `2` charges 0.5% and codes `3` and
  above charge 1%, as the band table in `hk_rules_mcp/engine.py` does.
-/
theorem lease_band_codes_route_to_statutory_rates (rentBasisCents : Nat) :
    evalLeaseDuty (leaseBandOfCode 0) rentBasisCents = ceilDivDollar rentBasisCents 40000 ∧
    evalLeaseDuty (leaseBandOfCode 1) rentBasisCents = ceilDivDollar rentBasisCents 40000 ∧
    evalLeaseDuty (leaseBandOfCode 2) rentBasisCents = ceilDivDollar rentBasisCents 20000 ∧
    ∀ code : Nat, 3 ≤ code →
      evalLeaseDuty (leaseBandOfCode code) rentBasisCents = ceilDivDollar rentBasisCents 10000 := by
  refine ⟨?_, ?_, ?_, fun code hc => ?_⟩
  · simp only [leaseBandOfCode, evalLeaseDuty, ceilDivDollar, beq_iff_eq]
    repeat' split
    all_goals omega
  · simp only [leaseBandOfCode, evalLeaseDuty, ceilDivDollar, beq_iff_eq]
    repeat' split
    all_goals omega
  · simp only [leaseBandOfCode, evalLeaseDuty, ceilDivDollar, beq_iff_eq]
    repeat' split
    all_goals omega
  · obtain ⟨k, rfl⟩ : ∃ k, code = k + 3 := ⟨code - 3, by omega⟩
    simp only [leaseBandOfCode, evalLeaseDuty, ceilDivDollar, beq_iff_eq]
    repeat' split
    all_goals omega

/-- Lease duty never falls when the rent basis, the key money or the number of counterparts rises. -/
theorem lease_duty_monotone_in_rent_key_money_and_counterparts (band : LeaseTermBand)
    {r1 r2 k1 k2 n1 n2 : Nat} (hr : r1 ≤ r2) (hk : k1 ≤ k2) (hn : n1 ≤ n2) :
    evalLeaseDuty band r1 k1 n1 ≤ evalLeaseDuty band r2 k2 n2 := by
  cases band <;> simp only [evalLeaseDuty, ceilDivDollar, beq_iff_eq] <;> repeat' split
  all_goals omega

/--
  Crossing the 12-month boundary (a term of up to 1 year to a term over 1 year) on the same rent
  basis never lowers the duty. It raises the duty exactly when the rent basis is over HK$200;
  at or below that, both bands round up to the same whole dollar.
-/
theorem lease_12_month_step_up_strict_iff_rent_over_hk200
    (rentBasisCents keyMoneyCents counterparts : Nat) :
    evalLeaseDuty .upTo1Year rentBasisCents keyMoneyCents counterparts ≤
      evalLeaseDuty .over1To3Years rentBasisCents keyMoneyCents counterparts ∧
    (evalLeaseDuty .upTo1Year rentBasisCents keyMoneyCents counterparts <
        evalLeaseDuty .over1To3Years rentBasisCents keyMoneyCents counterparts ↔
      20000 < rentBasisCents) := by
  simp only [evalLeaseDuty, ceilDivDollar, beq_iff_eq]
  repeat' split
  all_goals omega

/--
  Crossing the 36-month boundary (a term of up to 3 years to a term over 3 years) on the same rent
  basis never lowers the duty. It raises the duty exactly when the rent basis is over HK$100.
-/
theorem lease_36_month_step_up_strict_iff_rent_over_hk100
    (rentBasisCents keyMoneyCents counterparts : Nat) :
    evalLeaseDuty .over1To3Years rentBasisCents keyMoneyCents counterparts ≤
      evalLeaseDuty .over3Years rentBasisCents keyMoneyCents counterparts ∧
    (evalLeaseDuty .over1To3Years rentBasisCents keyMoneyCents counterparts <
        evalLeaseDuty .over3Years rentBasisCents keyMoneyCents counterparts ↔
      10000 < rentBasisCents) := by
  simp only [evalLeaseDuty, ceilDivDollar, beq_iff_eq]
  repeat' split
  all_goals omega

/-- Each duplicate or counterpart adds exactly HK$5, whatever the band, rent and key money. -/
theorem lease_counterpart_fees_additive_hk5_each (band : LeaseTermBand)
    (rentBasisCents keyMoneyCents n1 n2 : Nat) :
    evalLeaseDuty band rentBasisCents keyMoneyCents (n1 + n2) =
      evalLeaseDuty band rentBasisCents keyMoneyCents n1 + 500 * n2 := by
  simp only [evalLeaseDuty]
  omega

/-- Both date-guarded evaluators refuse exactly the instruments executed before 26 February 2025. -/
theorem stock_lease_fail_closed_before_2025_02_26 (d : YMD)
    (dealPriceCents netAssetValueCents : Nat) (band : LeaseTermBand) (rentBasisCents : Nat) :
    (evalStockTransferOn? d dealPriceCents netAssetValueCents = none ↔
      d.toKey < cap117Budget2025Cutoff.toKey) ∧
    (evalLeaseDutyOn? d band rentBasisCents = none ↔ d.toKey < cap117Budget2025Cutoff.toKey) := by
  unfold evalStockTransferOn? evalLeaseDutyOn?
  by_cases h : d.toKey < cap117Budget2025Cutoff.toKey <;> simp [h]

/--
  From 26 February 2025 on, the execution date does not change stock or lease duty: the
  26 February 2026 Scale 2 / Scale 3 change leaves Head 2 and Head 1(2) as they were.
-/
theorem stock_lease_duty_date_invariant_from_2025_02_26 {d : YMD}
    (hd : cap117Budget2025Cutoff.toKey ≤ d.toKey) (dealPriceCents netAssetValueCents : Nat)
    (band : LeaseTermBand) (rentBasisCents : Nat) :
    evalStockTransferOn? d dealPriceCents netAssetValueCents =
      some (evalStockTransfer dealPriceCents netAssetValueCents) ∧
    evalLeaseDutyOn? d band rentBasisCents = some (evalLeaseDuty band rentBasisCents) := by
  have h : ¬ d.toKey < cap117Budget2025Cutoff.toKey := Nat.not_lt_of_ge hd
  simp [evalStockTransferOn?, evalLeaseDutyOn?, h]

/--
  Kernel-checked benchmarks: the official vector `cap117_stock_transfer_minimum_7hkd`, the HK$1,000
  step of a contract note, a HK$120,000 yearly rent in every term band, the HK$100 rent rounding
  step, and the HK$200 point where the 12-month step-up becomes strict.
-/
theorem stock_lease_official_vector_and_boundary_benchmarks :
    (evalStockTransfer 10000 50000).totalCents = 700 ∧
    (evalStockTransfer 100000 0).buyerNoteCents = 100 ∧
    (evalStockTransfer 100001 0).buyerNoteCents = 200 ∧
    evalLeaseDuty .upTo1Year 12000000 = 30000 ∧
    evalLeaseDuty .over1To3Years 12000000 = 60000 ∧
    evalLeaseDuty .over3Years 12000000 = 120000 ∧
    evalLeaseDuty .upTo1Year 1000001 = 2600 ∧
    evalLeaseDuty .upTo1Year 20001 = 100 ∧
    evalLeaseDuty .over1To3Years 20001 = 200 := by
  decide

end HKRules.Rules.Cap117.StampDuty
