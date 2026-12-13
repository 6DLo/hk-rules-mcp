/-
  HKRules.Rules.IRD.Tax2026
  Clean-room formalization of published Hong Kong Inland Revenue Department (IRD)
  2025/26 & 2026/27 Salaries Tax and Two-Tiered Profits Tax rate tables.
-/

import HKRules.Kernel.Money

namespace HKRules.Rules.IRD.Tax2026

open HKRules.Kernel.Money

def mpfAnnualDeductionCapCents : Nat := 1800000
def sB1 : Nat := 5000000
def sB2 : Nat := 10000000
def sB3 : Nat := 15000000
def sB4 : Nat := 20000000
def corpCap : Nat := 200000000
def halfCorpCap : Nat := 100000000
def baseCorpTax : Nat := 16500000

def evalSalariesProgressiveCents (nci : Nat) : Nat :=
  if nci ≤ sB1 then
    (nci * 2) / 100
  else if nci ≤ sB2 then
    100000 + ((nci - sB1) * 6) / 100
  else if nci ≤ sB3 then
    400000 + ((nci - sB2) * 10) / 100
  else if nci ≤ sB4 then
    900000 + ((nci - sB3) * 14) / 100
  else
    1600000 + ((nci - sB4) * 17) / 100

def evalSalariesStandardCents (netIncome : Nat) : Nat :=
  if netIncome ≤ 500000000 then
    (netIncome * 15) / 100
  else
    75000000 + ((netIncome - 500000000) * 16) / 100

def evalSalariesTaxPayableCents (grossIncomeCents mpfPaidCents otherDeductionsCents allowancesCents : Nat) :
    Nat × Nat × Nat :=
  let mpfDed := if mpfPaidCents ≤ mpfAnnualDeductionCapCents then mpfPaidCents else mpfAnnualDeductionCapCents
  let netIncome := grossIncomeCents - (mpfDed + otherDeductionsCents)
  let nci := netIncome - allowancesCents
  let prog := evalSalariesProgressiveCents nci
  let std := evalSalariesStandardCents netIncome
  let chosen := if prog ≤ std then prog else std
  (chosen, prog, std)

def evalCorpProfitsTaxCents (assessableProfitsCents : Nat) (twoTierElected : Bool := true) : Nat :=
  if !twoTierElected then
    (assessableProfitsCents * 165) / 1000
  else if assessableProfitsCents ≤ corpCap then
    (assessableProfitsCents * 825) / 10000
  else
    baseCorpTax + ((assessableProfitsCents - corpCap) * 165) / 1000

private theorem min_le_right_nat (a b : Nat) : (if a ≤ b then a else b) ≤ b := by
  by_cases h : a ≤ b
  · simp [h]
  · simp [h]

theorem salaries_tax_never_exceeds_standard_rate (g m d a : Nat) :
    (evalSalariesTaxPayableCents g m d a).1 ≤ (evalSalariesTaxPayableCents g m d a).2.2 := by
  unfold evalSalariesTaxPayableCents
  exact min_le_right_nat _ _

private theorem mono_of_step_tax (f : Nat → Nat) (hStep : ∀ n : Nat, f n ≤ f (n + 1)) :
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

private theorem eq_of_le_not_succ_le {n B : Nat} (h1 : n ≤ B) (h2 : ¬(n + 1 ≤ B)) : n = B :=
  Nat.le_antisymm h1 (Nat.le_of_lt_succ (Nat.lt_of_not_ge h2))

private theorem add_mul_div_mono {base sub k d n : Nat} :
    base + ((n - sub) * k) / d ≤ base + ((n + 1 - sub) * k) / d := by
  have hSub : n - sub ≤ n + 1 - sub := Nat.sub_le_sub_right (Nat.le_succ n) sub
  have hMul : (n - sub) * k ≤ (n + 1 - sub) * k := Nat.mul_le_mul_right k hSub
  exact Nat.add_le_add_left (Nat.div_le_div_right hMul) base

private theorem salaries_prog_step (n : Nat) :
    evalSalariesProgressiveCents n ≤ evalSalariesProgressiveCents (n + 1) := by
  by_cases h1 : n ≤ sB1
  · by_cases h1' : n + 1 ≤ sB1
    · simp only [evalSalariesProgressiveCents, h1, h1', ↓reduceIte]
      exact Nat.div_le_div_right (Nat.mul_le_mul_right 2 (Nat.le_succ n))
    · have hn := eq_of_le_not_succ_le h1 h1'
      subst hn; decide
  · have h1' : ¬(n + 1 ≤ sB1) := fun hc => h1 (Nat.le_trans (Nat.le_succ n) hc)
    by_cases h2 : n ≤ sB2
    · by_cases h2' : n + 1 ≤ sB2
      · simp only [evalSalariesProgressiveCents, h1, h1', h2, h2', ↓reduceIte]; exact add_mul_div_mono
      · have hn := eq_of_le_not_succ_le h2 h2'
        subst hn; decide
    · have h2' : ¬(n + 1 ≤ sB2) := fun hc => h2 (Nat.le_trans (Nat.le_succ n) hc)
      by_cases h3 : n ≤ sB3
      · by_cases h3' : n + 1 ≤ sB3
        · simp only [evalSalariesProgressiveCents, h1, h1', h2, h2', h3, h3', ↓reduceIte]; exact add_mul_div_mono
        · have hn := eq_of_le_not_succ_le h3 h3'
          subst hn; decide
      · have h3' : ¬(n + 1 ≤ sB3) := fun hc => h3 (Nat.le_trans (Nat.le_succ n) hc)
        by_cases h4 : n ≤ sB4
        · by_cases h4' : n + 1 ≤ sB4
          · simp only [evalSalariesProgressiveCents, h1, h1', h2, h2', h3, h3', h4, h4', ↓reduceIte]; exact add_mul_div_mono
          · have hn := eq_of_le_not_succ_le h4 h4'
            subst hn; decide
        · have h4' : ¬(n + 1 ≤ sB4) := fun hc => h4 (Nat.le_trans (Nat.le_succ n) hc)
          simp only [evalSalariesProgressiveCents, h1, h1', h2, h2', h3, h3', h4, h4', ↓reduceIte]; exact add_mul_div_mono

theorem salaries_progressive_monotone {a b : Nat} (h : a ≤ b) :
    evalSalariesProgressiveCents a ≤ evalSalariesProgressiveCents b :=
  mono_of_step_tax evalSalariesProgressiveCents salaries_prog_step h

theorem corp_profits_two_tier_le_flat (p : Nat) :
    evalCorpProfitsTaxCents p true ≤ evalCorpProfitsTaxCents p false := by
  by_cases hCap : p ≤ corpCap
  · simp [evalCorpProfitsTaxCents, hCap]
    have hMul : p * 825 ≤ p * (165 * 10) := Nat.mul_le_mul_left p (by decide)
    rw [← Nat.mul_assoc] at hMul
    have hDiv := Nat.div_le_div_right (c := 10000) hMul
    have h10 : (10000 : Nat) = 1000 * 10 := by decide
    rw [h10, Nat.mul_div_mul_right _ _ (by decide)] at hDiv
    exact hDiv
  · simp [evalCorpProfitsTaxCents, hCap]
    have hp : corpCap ≤ p := Nat.le_of_not_ge hCap
    have h1 : baseCorpTax + ((p - corpCap) * 165) / 1000 = (1000 * baseCorpTax + (p - corpCap) * 165) / 1000 := by
      rw [Nat.mul_add_div (by decide : 1000 > 0)]
    rw [h1]
    apply Nat.div_le_div_right
    have h2 : 1000 * baseCorpTax = halfCorpCap * 165 := by decide
    rw [h2, ← Nat.add_mul]
    apply Nat.mul_le_mul_right
    have h3 : halfCorpCap + (p - corpCap) ≤ corpCap + (p - corpCap) :=
      Nat.add_le_add_right (by decide : halfCorpCap ≤ corpCap) _
    rw [Nat.add_sub_of_le hp] at h3
    exact h3

end HKRules.Rules.IRD.Tax2026
