/-
  HKRules.Kernel.Money
  Exact integer Hong Kong cent arithmetic and statutory rounding primitives.
  Zero floating-point types are permitted anywhere in HKRules.
-/

namespace HKRules.Kernel.Money

/-- Monetary amounts are represented in exact integer Hong Kong cents (`1 HKD = 100 cents`). -/
abbrev Cents := Nat

/-- Convert whole Hong Kong dollars into exact cents. -/
def hkd (dollars : Nat) : Cents :=
  dollars * 100

/--
  Cap. 117 First Schedule statutory rounding rule:
  "Where the stamp duty calculated includes a fraction of $1, round up the duty to the nearest $1."
-/
def ceilToDollarCents (c : Cents) : Cents :=
  ((c + 99) / 100) * 100

/--
  Compute `ceil_to_HK$1(amountCents * num / den)` without intermediate truncation loss.
  For integer `amountCents`, `num`, and `den > 0`:
  `ceil((amountCents * num / den) / 100) * 100 = ((amountCents * num + 100 * den - 1) / (100 * den)) * 100`
  when `amountCents * num > 0`, and `0` when `amountCents * num = 0`.
-/
def mulRatioCeilDollar (amountCents num den : Nat) : Cents :=
  let prod := amountCents * num
  let step := 100 * den
  if step == 0 then
    0
  else
    ((prod + step - 1) / step) * 100

/--
  Compute `ceil_to_HK$1(baseCents + (excessCents * num) / den)` where `baseCents` is an exact cent figure.
-/
def basePlusRatioCeilDollar (baseCents excessCents num den : Nat) : Cents :=
  let totalNum := baseCents * den + excessCents * num
  let step := 100 * den
  if step == 0 then
    baseCents
  else
    ((totalNum + step - 1) / step) * 100

/-- Format exact cents as `HK$X` when whole dollars, or `HK$X.YY` otherwise. -/
def formatHKD (c : Cents) : String :=
  let dollars := c / 100
  let rem := c % 100
  if rem == 0 then
    s!"HK${dollars}"
  else if rem < 10 then
    s!"HK${dollars}.0{rem}"
  else
    s!"HK${dollars}.{rem}"

theorem ceilToDollarCents_mod_100 (c : Cents) :
    ceilToDollarCents c % 100 = 0 := by
  unfold ceilToDollarCents
  exact Nat.mul_mod_left ((c + 99) / 100) 100

theorem ceilToDollarCents_monotone {a b : Cents} (h : a ≤ b) :
    ceilToDollarCents a ≤ ceilToDollarCents b := by
  unfold ceilToDollarCents
  have h1 : a + 99 ≤ b + 99 := Nat.add_le_add_right h 99
  have h2 : (a + 99) / 100 ≤ (b + 99) / 100 := Nat.div_le_div_right h1
  exact Nat.mul_le_mul_right 100 h2

theorem mulRatioCeilDollar_whole_dollar (amount num den : Nat) :
    mulRatioCeilDollar amount num den % 100 = 0 := by
  unfold mulRatioCeilDollar
  dsimp
  split
  · decide
  · exact Nat.mul_mod_left _ 100

theorem basePlusRatioCeilDollar_whole_dollar (base excess num den : Nat) (hBase : base % 100 = 0) :
    basePlusRatioCeilDollar base excess num den % 100 = 0 := by
  unfold basePlusRatioCeilDollar
  dsimp
  split
  · exact hBase
  · exact Nat.mul_mod_left _ 100

theorem mulRatioCeilDollar_monotone {a b : Nat} (num den : Nat) (h : a ≤ b) :
    mulRatioCeilDollar a num den ≤ mulRatioCeilDollar b num den := by
  unfold mulRatioCeilDollar
  dsimp
  split
  · exact Nat.le_refl 0
  · have hMul : a * num ≤ b * num := Nat.mul_le_mul_right num h
    have hAdd : a * num + 100 * den - 1 ≤ b * num + 100 * den - 1 := by
      omega
    have hDiv : (a * num + 100 * den - 1) / (100 * den) ≤ (b * num + 100 * den - 1) / (100 * den) :=
      Nat.div_le_div_right hAdd
    exact Nat.mul_le_mul_right 100 hDiv

theorem basePlusRatioCeilDollar_monotone (base : Nat) {e1 e2 : Nat} (num den : Nat) (h : e1 ≤ e2) :
    basePlusRatioCeilDollar base e1 num den ≤ basePlusRatioCeilDollar base e2 num den := by
  unfold basePlusRatioCeilDollar
  dsimp
  split
  · exact Nat.le_refl base
  · have hMul : e1 * num ≤ e2 * num := Nat.mul_le_mul_right num h
    have hAdd : base * den + e1 * num + 100 * den - 1 ≤ base * den + e2 * num + 100 * den - 1 := by
      omega
    have hDiv :
        (base * den + e1 * num + 100 * den - 1) / (100 * den) ≤
          (base * den + e2 * num + 100 * den - 1) / (100 * den) :=
      Nat.div_le_div_right hAdd
    exact Nat.mul_le_mul_right 100 hDiv

end HKRules.Kernel.Money
