/-
  HKRules.Invariants.Continuity
  Cross-scale piecewise Lipschitz and 1-cent jump bounds for Cap. 117 Stamp Duty schedules
  (Issue #167). Proves constructive general-property bounds in pure Lean 4.36.0 (zero Mathlib,
  integer arithmetic only, zero unproven axioms):
  - `evalScale2Post2026`: peak marginal-relief slope 30% (`3/10`) + HK$1 (`100` cents) rounding
  - `evalScale3Post2026`: peak marginal-relief slope 20% (`2/10`) + HK$1 (`100` cents) rounding
  - `evalScale1Part2`:   peak marginal-relief slope 20% (`2/10`) + HK$1 (`100` cents) rounding
                         (and bounded downward drop of at most HK$1 from historical rounding)
-/

import HKRules.Rules.Cap117.StampDuty

namespace HKRules.Invariants.Continuity

open HKRules.Rules.Cap117.StampDuty

/-! ### Generic `ceilDivDollar` and Piecewise Lipschitz Helpers -/

private theorem ceilDivDollar_lower (n d : Nat) (hd : 0 < d) :
    100 * n ≤ d * ceilDivDollar n d := by
  unfold ceilDivDollar
  have hq : n ≤ d * ((n + (d - 1)) / d) := by
    have hdiv := Nat.div_add_mod (n + (d - 1)) d
    have hmod := Nat.mod_lt (n + (d - 1)) hd
    omega
  calc
    100 * n ≤ 100 * (d * ((n + (d - 1)) / d)) := Nat.mul_le_mul_left 100 hq
    _ = d * (((n + (d - 1)) / d) * 100) := by
      rw [Nat.mul_comm 100 _, Nat.mul_assoc]

private theorem ceilDivDollar_upper (n d : Nat) :
    d * ceilDivDollar n d ≤ 100 * n + 100 * (d - 1) := by
  unfold ceilDivDollar
  have hq : d * ((n + (d - 1)) / d) ≤ n + (d - 1) := Nat.mul_div_le (n + (d - 1)) d
  calc
    d * (((n + (d - 1)) / d) * 100) = (d * ((n + (d - 1)) / d)) * 100 := (Nat.mul_assoc _ _ _).symm
    _ = 100 * (d * ((n + (d - 1)) / d)) := Nat.mul_comm _ 100
    _ ≤ 100 * (n + (d - 1)) := Nat.mul_le_mul_left 100 hq
    _ = 100 * n + 100 * (d - 1) := Nat.mul_add 100 n (d - 1)

/-- Within a flat-rate piece `ceilDivDollar (p * a) d` with `100 * a * D ≤ N * d`. -/
private theorem lipLe_flat_same (a d N D p1 p2 : Nat)
    (hd : 0 < d) (hp : p1 ≤ p2) (hslope : 100 * a * D ≤ N * d) :
    D * ceilDivDollar (p2 * a) d ≤ D * ceilDivDollar (p1 * a) d + N * (p2 - p1) + 100 * D := by
  have hLo := ceilDivDollar_lower (p1 * a) d hd
  have hHi := ceilDivDollar_upper (p2 * a) d
  have hSub : p2 * a = p1 * a + (p2 - p1) * a := by
    rw [← Nat.add_mul, Nat.add_sub_of_le hp]
  have hMul : d * (D * ceilDivDollar (p2 * a) d) ≤
      d * (D * ceilDivDollar (p1 * a) d + N * (p2 - p1) + 100 * D) := by
    have hL : d * (D * ceilDivDollar (p2 * a) d) = D * (d * ceilDivDollar (p2 * a) d) :=
      Nat.mul_left_comm d D _
    have h1 : D * (d * ceilDivDollar (p2 * a) d) ≤ D * (100 * (p2 * a) + 100 * (d - 1)) :=
      Nat.mul_le_mul_left D hHi
    have h2 : D * (100 * (p2 * a) + 100 * (d - 1)) =
        D * (100 * (p1 * a)) + (100 * a * D) * (p2 - p1) + D * (100 * (d - 1)) := by
      rw [hSub, Nat.mul_add 100, Nat.mul_add D, Nat.mul_add D]
      have ha1 : D * (100 * ((p2 - p1) * a)) = (100 * a * D) * (p2 - p1) := by
        simp only [Nat.mul_comm, Nat.mul_left_comm, Nat.mul_assoc]
      rw [ha1]
    have h3 : D * (100 * (p1 * a)) ≤ D * (d * ceilDivDollar (p1 * a) d) :=
      Nat.mul_le_mul_left D hLo
    have h4 : (100 * a * D) * (p2 - p1) ≤ (N * d) * (p2 - p1) :=
      Nat.mul_le_mul_right (p2 - p1) hslope
    have h5 : D * (100 * (d - 1)) ≤ D * (100 * d) :=
      Nat.mul_le_mul_left D (Nat.mul_le_mul_left 100 (Nat.sub_le d 1))
    have hR : d * (D * ceilDivDollar (p1 * a) d + N * (p2 - p1) + 100 * D) =
        D * (d * ceilDivDollar (p1 * a) d) + (N * d) * (p2 - p1) + D * (100 * d) := by
      rw [Nat.mul_add d, Nat.mul_add d]
      have hb1 : d * (D * ceilDivDollar (p1 * a) d) = D * (d * ceilDivDollar (p1 * a) d) :=
        Nat.mul_left_comm d D _
      have hb2 : d * (N * (p2 - p1)) = (N * d) * (p2 - p1) := by
        simp only [Nat.mul_comm, Nat.mul_assoc]
      have hb3 : d * (100 * D) = D * (100 * d) := by
        simp only [Nat.mul_comm, Nat.mul_left_comm]
      rw [hb1, hb2, hb3]
    rw [hL, hR]
    exact Nat.le_trans h1 (by rw [h2]; exact Nat.add_le_add (Nat.add_le_add h3 h4) h5)
  exact Nat.le_of_mul_le_mul_left hMul hd

/-- Within a marginal-relief piece `base + ceilDivDollar ((p - sub) * a) d` with `100 * a * D ≤ N * d`. -/
private theorem lipLe_relief_same (base sub a d N D p1 p2 : Nat)
    (hd : 0 < d) (hsub : sub ≤ p1) (hp : p1 ≤ p2) (hslope : 100 * a * D ≤ N * d) :
    D * (base + ceilDivDollar ((p2 - sub) * a) d) ≤
      D * (base + ceilDivDollar ((p1 - sub) * a) d) + N * (p2 - p1) + 100 * D := by
  have hFlat := lipLe_flat_same a d N D (p1 - sub) (p2 - sub) hd (Nat.sub_le_sub_right hp sub) hslope
  have hDiff : p2 - sub - (p1 - sub) = p2 - p1 := by omega
  rw [hDiff] at hFlat
  simp only [Nat.mul_add]
  omega

/-- From a flat-rate point `p` up to an exact whole-dollar right endpoint `R`. -/
private theorem lipExact_flat_to_right (a d N D p R vR : Nat)
    (hd : 0 < d) (hp : p ≤ R) (hslope : 100 * a * D ≤ N * d)
    (hexact : d * vR = 100 * (R * a)) :
    D * vR ≤ D * ceilDivDollar (p * a) d + N * (R - p) := by
  have hLo := ceilDivDollar_lower (p * a) d hd
  have hSub : R * a = p * a + (R - p) * a := by
    rw [← Nat.add_mul, Nat.add_sub_of_le hp]
  have hMul : d * (D * vR) ≤ d * (D * ceilDivDollar (p * a) d + N * (R - p)) := by
    have hL : d * (D * vR) = D * (100 * (p * a)) + (100 * a * D) * (R - p) := by
      rw [Nat.mul_left_comm d D vR, hexact, hSub, Nat.mul_add 100, Nat.mul_add D]
      have ha1 : D * (100 * ((R - p) * a)) = (100 * a * D) * (R - p) := by
        simp only [Nat.mul_comm, Nat.mul_left_comm, Nat.mul_assoc]
      rw [ha1]
    have hR : d * (D * ceilDivDollar (p * a) d + N * (R - p)) =
        D * (d * ceilDivDollar (p * a) d) + (N * d) * (R - p) := by
      rw [Nat.mul_add d]
      have hb1 : d * (D * ceilDivDollar (p * a) d) = D * (d * ceilDivDollar (p * a) d) :=
        Nat.mul_left_comm d D _
      have hb2 : d * (N * (R - p)) = (N * d) * (R - p) := by
        simp only [Nat.mul_comm, Nat.mul_assoc]
      rw [hb1, hb2]
    have h1 : D * (100 * (p * a)) ≤ D * (d * ceilDivDollar (p * a) d) :=
      Nat.mul_le_mul_left D hLo
    have h2 : (100 * a * D) * (R - p) ≤ (N * d) * (R - p) :=
      Nat.mul_le_mul_right (R - p) hslope
    rw [hL, hR]
    exact Nat.add_le_add h1 h2
  exact Nat.le_of_mul_le_mul_left hMul hd

/-- From a marginal-relief point `p` up to an exact whole-dollar right endpoint `R`. -/
private theorem lipExact_relief_to_right (base sub a d N D p R vR : Nat)
    (hd : 0 < d) (hsub : sub ≤ p) (hp : p ≤ R) (hslope : 100 * a * D ≤ N * d)
    (hexact : d * (vR - base) = 100 * ((R - sub) * a)) (hbase : base ≤ vR) :
    D * vR ≤ D * (base + ceilDivDollar ((p - sub) * a) d) + N * (R - p) := by
  have hFlat := lipExact_flat_to_right a d N D (p - sub) (R - sub) (vR - base) hd
    (Nat.sub_le_sub_right hp sub) hslope hexact
  have hDiff : R - sub - (p - sub) = R - p := by omega
  rw [hDiff] at hFlat
  have hEq : D * vR = D * base + D * (vR - base) := by
    rw [← Nat.mul_add, Nat.add_sub_of_le hbase]
  rw [hEq, Nat.mul_add]
  omega

/-- From an exact flat→relief anchor `L` (with `vL = base`) into the relief piece `p ≥ L`. -/
private theorem lipLe_relief_from_left (base a d N D L p : Nat)
    (hd : 0 < d) (hslope : 100 * a * D ≤ N * d) :
    D * (base + ceilDivDollar ((p - L) * a) d) ≤ D * base + N * (p - L) + 100 * D := by
  have hHi := ceilDivDollar_upper ((p - L) * a) d
  have hMul : d * (D * ceilDivDollar ((p - L) * a) d) ≤
      d * (N * (p - L) + 100 * D) := by
    have hL : d * (D * ceilDivDollar ((p - L) * a) d) = D * (d * ceilDivDollar ((p - L) * a) d) :=
      Nat.mul_left_comm d D _
    have h1 : D * (d * ceilDivDollar ((p - L) * a) d) ≤ D * (100 * ((p - L) * a) + 100 * (d - 1)) :=
      Nat.mul_le_mul_left D hHi
    have h2 : D * (100 * ((p - L) * a) + 100 * (d - 1)) =
        (100 * a * D) * (p - L) + D * (100 * (d - 1)) := by
      rw [Nat.mul_add D]
      have ha1 : D * (100 * ((p - L) * a)) = (100 * a * D) * (p - L) := by
        simp only [Nat.mul_comm, Nat.mul_left_comm, Nat.mul_assoc]
      rw [ha1]
    have h3 : (100 * a * D) * (p - L) ≤ (N * d) * (p - L) :=
      Nat.mul_le_mul_right (p - L) hslope
    have h4 : D * (100 * (d - 1)) ≤ D * (100 * d) :=
      Nat.mul_le_mul_left D (Nat.mul_le_mul_left 100 (Nat.sub_le d 1))
    have hR : d * (N * (p - L) + 100 * D) = (N * d) * (p - L) + D * (100 * d) := by
      rw [Nat.mul_add d]
      have hb1 : d * (N * (p - L)) = (N * d) * (p - L) := by
        simp only [Nat.mul_comm, Nat.mul_assoc]
      have hb2 : d * (100 * D) = D * (100 * d) := by
        simp only [Nat.mul_comm, Nat.mul_left_comm]
      rw [hb1, hb2]
    rw [hL, hR]
    exact Nat.le_trans h1 (by rw [h2]; exact Nat.add_le_add h3 h4)
  have hDiv := Nat.le_of_mul_le_mul_left hMul hd
  rw [Nat.mul_add]
  omega

/--
  From a relief→flat cutoff `L` (with left-hand value `vL`) into the flat piece `ceilDivDollar (p * a) d`:
  handles both the small overshoot window `p ≤ L + t` (where duty rises by at most HK$1) and
  the tail `p > L + t` (where the slope margin `N/D - a/d` absorbs the rounding gap).
-/
private theorem lipLe_flat_from_left_jump (a d N D L vL p t : Nat)
    (hd : 0 < d) (hp : L ≤ p) (hslope : 100 * a * D ≤ N * d)
    (hwin : ceilDivDollar ((L + t) * a) d ≤ vL + 100)
    (hgap : D * (100 * (L * a)) ≤ D * (d * vL) + (N * d - 100 * a * D) * t) :
    D * ceilDivDollar (p * a) d ≤ D * vL + N * (p - L) + 100 * D := by
  by_cases hw : p ≤ L + t
  · have hMono : ceilDivDollar (p * a) d ≤ ceilDivDollar ((L + t) * a) d :=
      ceilDivDollar_monotone d (Nat.mul_le_mul_right a hw)
    have hLe : ceilDivDollar (p * a) d ≤ vL + 100 := Nat.le_trans hMono hwin
    have hMul := Nat.mul_le_mul_left D hLe
    rw [Nat.mul_add, Nat.mul_comm D 100] at hMul
    omega
  · have ht_le : t ≤ p - L := by omega
    have hHi := ceilDivDollar_upper (p * a) d
    have hSub : p * a = L * a + (p - L) * a := by
      rw [← Nat.add_mul, Nat.add_sub_of_le hp]
    have hMargin : (N * d - 100 * a * D) * t ≤ (N * d - 100 * a * D) * (p - L) :=
      Nat.mul_le_mul_left (N * d - 100 * a * D) ht_le
    have hStep : (100 * a * D) * (p - L) + (N * d - 100 * a * D) * (p - L) = (N * d) * (p - L) := by
      rw [← Nat.add_mul, Nat.add_sub_of_le hslope]
    have hMul : d * (D * ceilDivDollar (p * a) d) ≤
        d * (D * vL + N * (p - L) + 100 * D) := by
      have hL : d * (D * ceilDivDollar (p * a) d) = D * (d * ceilDivDollar (p * a) d) :=
        Nat.mul_left_comm d D _
      have h1 : D * (d * ceilDivDollar (p * a) d) ≤ D * (100 * (p * a) + 100 * (d - 1)) :=
        Nat.mul_le_mul_left D hHi
      have h2 : D * (100 * (p * a) + 100 * (d - 1)) =
          D * (100 * (L * a)) + (100 * a * D) * (p - L) + D * (100 * (d - 1)) := by
        rw [hSub, Nat.mul_add 100, Nat.mul_add D, Nat.mul_add D]
        have ha1 : D * (100 * ((p - L) * a)) = (100 * a * D) * (p - L) := by
          simp only [Nat.mul_comm, Nat.mul_left_comm, Nat.mul_assoc]
        rw [ha1]
      have h3 : D * (100 * (d - 1)) ≤ D * (100 * d) :=
        Nat.mul_le_mul_left D (Nat.mul_le_mul_left 100 (Nat.sub_le d 1))
      have hR : d * (D * vL + N * (p - L) + 100 * D) =
          D * (d * vL) + (N * d) * (p - L) + D * (100 * d) := by
        rw [Nat.mul_add d, Nat.mul_add d]
        have hb1 : d * (D * vL) = D * (d * vL) := Nat.mul_left_comm d D vL
        have hb2 : d * (N * (p - L)) = (N * d) * (p - L) := by
          simp only [Nat.mul_comm, Nat.mul_assoc]
        have hb3 : d * (100 * D) = D * (100 * d) := by
          simp only [Nat.mul_comm, Nat.mul_left_comm]
        rw [hb1, hb2, hb3]
      rw [hL, hR]
      calc
        D * (d * ceilDivDollar (p * a) d)
            ≤ D * (100 * (L * a)) + (100 * a * D) * (p - L) + D * (100 * (d - 1)) := by
              rw [← h2]; exact h1
        _ ≤ (D * (d * vL) + (N * d - 100 * a * D) * t) + (100 * a * D) * (p - L) + D * (100 * d) :=
              Nat.add_le_add (Nat.add_le_add_right hgap _) h3
        _ ≤ (D * (d * vL) + (N * d - 100 * a * D) * (p - L)) + (100 * a * D) * (p - L) + D * (100 * d) :=
              Nat.add_le_add_right (Nat.add_le_add_right (Nat.add_le_add_left hMargin _) _) _
        _ = D * (d * vL) + ((100 * a * D) * (p - L) + (N * d - 100 * a * D) * (p - L)) + D * (100 * d) := by
              omega
        _ = D * (d * vL) + (N * d) * (p - L) + D * (100 * d) := by rw [hStep]
    exact Nat.le_of_mul_le_mul_left hMul hd

private theorem chain_exact {N D : Nat} {f : Nat → Nat} {a b c : Nat}
    (hab : a ≤ b) (hbc : b ≤ c)
    (h1 : D * f b ≤ D * f a + N * (b - a))
    (h2 : D * f c ≤ D * f b + N * (c - b)) :
    D * f c ≤ D * f a + N * (c - a) := by
  have hd : (b - a) + (c - b) = c - a := by omega
  have hn : N * (b - a) + N * (c - b) = N * (c - a) := by
    rw [← Nat.mul_add, hd]
  omega

private theorem chain_lip {N D : Nat} {f : Nat → Nat} {a b c : Nat}
    (hab : a ≤ b) (hbc : b ≤ c)
    (h1 : D * f b ≤ D * f a + N * (b - a))
    (h2 : D * f c ≤ D * f b + N * (c - b) + 100 * D) :
    D * f c ≤ D * f a + N * (c - a) + 100 * D := by
  have hd : (b - a) + (c - b) = c - a := by omega
  have hn : N * (b - a) + N * (c - b) = N * (c - a) := by
    rw [← Nat.mul_add, hd]
  omega

/-! ### Generic Cutoff-Indexed Piecewise Framework -/

private theorem cutoff_mono_chain (b : Nat → Nat) (m : Nat)
    (hmono : ∀ i, i < m → b i ≤ b (i + 1)) :
    ∀ {i j}, i ≤ j → j ≤ m → b i ≤ b j := by
  intro i j hij hjm
  induction j with
  | zero =>
    have hi : i = 0 := Nat.eq_zero_of_le_zero hij
    subst hi; exact Nat.le_refl _
  | succ k ih =>
    cases Nat.eq_or_lt_of_le hij with
    | inl heq => subst heq; exact Nat.le_refl _
    | inr hlt =>
      have hk : k < m := Nat.lt_of_succ_le hjm
      exact Nat.le_trans (ih (Nat.le_of_lt_succ hlt) (Nat.le_of_lt hk)) (hmono k hk)

/-- Exact Lipschitz inequality `D * f b ≤ D * f a + N * (b - a)` across cutoff indices `i ≤ j`. -/
private theorem cutoff_exact_chain (N D : Nat) (f : Nat → Nat) (b : Nat → Nat) (m : Nat)
    (hmono : ∀ i, i < m → b i ≤ b (i + 1))
    (hstep : ∀ i, i < m → D * f (b (i + 1)) ≤ D * f (b i) + N * (b (i + 1) - b i)) :
    ∀ {i j}, i ≤ j → j ≤ m → D * f (b j) ≤ D * f (b i) + N * (b j - b i) := by
  intro i j hij hjm
  induction j with
  | zero =>
    have hi : i = 0 := Nat.eq_zero_of_le_zero hij
    subst hi; omega
  | succ k ih =>
    cases Nat.eq_or_lt_of_le hij with
    | inl heq => subst heq; omega
    | inr hlt =>
      have hk : k < m := Nat.lt_of_succ_le hjm
      have hbi_k : b i ≤ b k := cutoff_mono_chain b m hmono (Nat.le_of_lt_succ hlt) (Nat.le_of_lt hk)
      exact chain_exact hbi_k (hmono k hk) (ih (Nat.le_of_lt_succ hlt) (Nat.le_of_lt hk)) (hstep k hk)

/-- Master piecewise Lipschitz combiner across `m + 1` bands separated by `m` ordered cutoffs. -/
private theorem piecewise_lipschitz (N D : Nat) (f : Nat → Nat) (b : Nat → Nat) (band : Nat → Nat)
    (m : Nat)
    (hband_le : ∀ p, band p ≤ m)
    (hband_mono : ∀ {p1 p2}, p1 ≤ p2 → band p1 ≤ band p2)
    (hleft : ∀ p, 0 < band p → b (band p - 1) ≤ p)
    (hright : ∀ p, band p < m → p ≤ b (band p))
    (hb_mono : ∀ i, i + 1 < m → b i ≤ b (i + 1))
    (hb_step : ∀ i, i + 1 < m → D * f (b (i + 1)) ≤ D * f (b i) + N * (b (i + 1) - b i))
    (hsame : ∀ {p1 p2}, p1 ≤ p2 → band p1 = band p2 →
      D * f p2 ≤ D * f p1 + N * (p2 - p1) + 100 * D)
    (hto_right : ∀ p, band p < m → D * f (b (band p)) ≤ D * f p + N * (b (band p) - p))
    (hfrom_left : ∀ p, 0 < band p →
      D * f p ≤ D * f (b (band p - 1)) + N * (p - b (band p - 1)) + 100 * D)
    {p1 p2 : Nat} (hp : p1 ≤ p2) :
    D * f p2 ≤ D * f p1 + N * (p2 - p1) + 100 * D := by
  have hi_le_j : band p1 ≤ band p2 := hband_mono hp
  cases Nat.eq_or_lt_of_le hi_le_j with
  | inl heq => exact hsame hp heq
  | inr hlt =>
    have hi_lt_m : band p1 < m := Nat.lt_of_lt_of_le hlt (hband_le p2)
    have hj_pos : 0 < band p2 := Nat.lt_of_le_of_lt (Nat.zero_le _) hlt
    have hi_le_jm1 : band p1 ≤ band p2 - 1 := by omega
    have hjm1_le : band p2 - 1 ≤ m - 1 := by
      have := hband_le p2
      omega
    have hcut_step : ∀ k, k < m - 1 → D * f (b (k + 1)) ≤ D * f (b k) + N * (b (k + 1) - b k) :=
      fun k hk => hb_step k (by omega)
    have hcut_mono : ∀ k, k < m - 1 → b k ≤ b (k + 1) :=
      fun k hk => hb_mono k (by omega)
    have hmid : D * f (b (band p2 - 1)) ≤
        D * f (b (band p1)) + N * (b (band p2 - 1) - b (band p1)) :=
      cutoff_exact_chain N D f b (m - 1) hcut_mono hcut_step hi_le_jm1 hjm1_le
    have hbi_le_bjm1 : b (band p1) ≤ b (band p2 - 1) :=
      cutoff_mono_chain b (m - 1) hcut_mono hi_le_jm1 hjm1_le
    have h1 := hto_right p1 hi_lt_m
    have h2 := hfrom_left p2 hj_pos
    have hp1_bi : p1 ≤ b (band p1) := hright p1 hi_lt_m
    have hbjm1_p2 : b (band p2 - 1) ≤ p2 := hleft p2 hj_pos
    have h12 := chain_exact hp1_bi hbi_le_bjm1 h1 hmid
    exact chain_lip (Nat.le_trans hp1_bi hbi_le_bjm1) hbjm1_p2 h12 h2

/-! ### 1. Cap. 117 Scale 2 Post-2026 (Peak Marginal-Relief Slope: 30% = `3/10`) -/

private def s2Cutoff : Nat → Nat
  | 0 => b4M
  | 1 => b4_32378M
  | 2 => b4_5M
  | 3 => b4_93548M
  | 4 => b6M
  | 5 => b6_64286M
  | 6 => b9M
  | 7 => b10_08M
  | 8 => b20M
  | 9 => b21_73912M
  | 10 => b100M
  | _ => b109_57447M

private def s2Band (p : Nat) : Nat :=
  if p ≤ b4M then 0
  else if p ≤ b4_32378M then 1
  else if p ≤ b4_5M then 2
  else if p ≤ b4_93548M then 3
  else if p ≤ b6M then 4
  else if p ≤ b6_64286M then 5
  else if p ≤ b9M then 6
  else if p ≤ b10_08M then 7
  else if p ≤ b20M then 8
  else if p ≤ b21_73912M then 9
  else if p ≤ b100M then 10
  else if p ≤ b109_57447M then 11
  else 12

private theorem s2Band_le (p : Nat) : s2Band p ≤ 12 := by
  unfold s2Band
  repeat' (first | omega | split)

private theorem s2Band_mono {p1 p2 : Nat} (h : p1 ≤ p2) : s2Band p1 ≤ s2Band p2 := by
  have step : ∀ {x : Nat}, x ≤ p2 → s2Band x ≤ s2Band p2 := by
    intro x hx
    unfold s2Band
    by_cases a0 : p2 ≤ b4M
    · simp only [a0, Nat.le_trans hx a0, ↓reduceIte]; omega
    · by_cases a1 : p2 ≤ b4_32378M
      · simp only [a0, a1, ↓reduceIte]; by_cases b0 : x ≤ b4M <;> simp only [b0, ↓reduceIte]
        · omega
        · simp only [Nat.le_trans hx a1, ↓reduceIte]; omega
      · by_cases a2 : p2 ≤ b4_5M
        · simp only [a0, a1, a2, ↓reduceIte]
          by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
          by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
          simp only [b0, b1, Nat.le_trans hx a2, ↓reduceIte]; omega
        · by_cases a3 : p2 ≤ b4_93548M
          · simp only [a0, a1, a2, a3, ↓reduceIte]
            by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
            by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
            by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
            simp only [b0, b1, b2, Nat.le_trans hx a3, ↓reduceIte]; omega
          · by_cases a4 : p2 ≤ b6M
            · simp only [a0, a1, a2, a3, a4, ↓reduceIte]
              by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
              by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
              by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
              by_cases b3 : x ≤ b4_93548M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
              simp only [b0, b1, b2, b3, Nat.le_trans hx a4, ↓reduceIte]; omega
            · by_cases a5 : p2 ≤ b6_64286M
              · simp only [a0, a1, a2, a3, a4, a5, ↓reduceIte]
                by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
                by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
                by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                by_cases b3 : x ≤ b4_93548M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                by_cases b4 : x ≤ b6M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                simp only [b0, b1, b2, b3, b4, Nat.le_trans hx a5, ↓reduceIte]; omega
              · by_cases a6 : p2 ≤ b9M
                · simp only [a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]
                  by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
                  by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
                  by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                  by_cases b3 : x ≤ b4_93548M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                  by_cases b4 : x ≤ b6M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                  by_cases b5 : x ≤ b6_64286M; · simp only [b0, b1, b2, b3, b4, b5, ↓reduceIte]; omega
                  simp only [b0, b1, b2, b3, b4, b5, Nat.le_trans hx a6, ↓reduceIte]; omega
                · by_cases a7 : p2 ≤ b10_08M
                  · simp only [a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                    by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
                    by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
                    by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                    by_cases b3 : x ≤ b4_93548M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                    by_cases b4 : x ≤ b6M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                    by_cases b5 : x ≤ b6_64286M; · simp only [b0, b1, b2, b3, b4, b5, ↓reduceIte]; omega
                    by_cases b6 : x ≤ b9M; · simp only [b0, b1, b2, b3, b4, b5, b6, ↓reduceIte]; omega
                    simp only [b0, b1, b2, b3, b4, b5, b6, Nat.le_trans hx a7, ↓reduceIte]; omega
                  · by_cases a8 : p2 ≤ b20M
                    · simp only [a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]
                      by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
                      by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
                      by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                      by_cases b3 : x ≤ b4_93548M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                      by_cases b4 : x ≤ b6M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                      by_cases b5 : x ≤ b6_64286M; · simp only [b0, b1, b2, b3, b4, b5, ↓reduceIte]; omega
                      by_cases b6 : x ≤ b9M; · simp only [b0, b1, b2, b3, b4, b5, b6, ↓reduceIte]; omega
                      by_cases b7 : x ≤ b10_08M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, ↓reduceIte]; omega
                      simp only [b0, b1, b2, b3, b4, b5, b6, b7, Nat.le_trans hx a8, ↓reduceIte]; omega
                    · by_cases a9 : p2 ≤ b21_73912M
                      · simp only [a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                        by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
                        by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
                        by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                        by_cases b3 : x ≤ b4_93548M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                        by_cases b4 : x ≤ b6M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                        by_cases b5 : x ≤ b6_64286M; · simp only [b0, b1, b2, b3, b4, b5, ↓reduceIte]; omega
                        by_cases b6 : x ≤ b9M; · simp only [b0, b1, b2, b3, b4, b5, b6, ↓reduceIte]; omega
                        by_cases b7 : x ≤ b10_08M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, ↓reduceIte]; omega
                        by_cases b8 : x ≤ b20M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, b8, ↓reduceIte]; omega
                        simp only [b0, b1, b2, b3, b4, b5, b6, b7, b8, Nat.le_trans hx a9, ↓reduceIte]; omega
                      · by_cases a10 : p2 ≤ b100M
                        · simp only [a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, ↓reduceIte]
                          by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
                          by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
                          by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                          by_cases b3 : x ≤ b4_93548M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                          by_cases b4 : x ≤ b6M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                          by_cases b5 : x ≤ b6_64286M; · simp only [b0, b1, b2, b3, b4, b5, ↓reduceIte]; omega
                          by_cases b6 : x ≤ b9M; · simp only [b0, b1, b2, b3, b4, b5, b6, ↓reduceIte]; omega
                          by_cases b7 : x ≤ b10_08M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, ↓reduceIte]; omega
                          by_cases b8 : x ≤ b20M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, b8, ↓reduceIte]; omega
                          by_cases b9 : x ≤ b21_73912M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, ↓reduceIte]; omega
                          simp only [b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, Nat.le_trans hx a10, ↓reduceIte]; omega
                        · by_cases a11 : p2 ≤ b109_57447M
                          · simp only [a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, ↓reduceIte]
                            by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
                            by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
                            by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                            by_cases b3 : x ≤ b4_93548M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                            by_cases b4 : x ≤ b6M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                            by_cases b5 : x ≤ b6_64286M; · simp only [b0, b1, b2, b3, b4, b5, ↓reduceIte]; omega
                            by_cases b6 : x ≤ b9M; · simp only [b0, b1, b2, b3, b4, b5, b6, ↓reduceIte]; omega
                            by_cases b7 : x ≤ b10_08M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, ↓reduceIte]; omega
                            by_cases b8 : x ≤ b20M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, b8, ↓reduceIte]; omega
                            by_cases b9 : x ≤ b21_73912M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, ↓reduceIte]; omega
                            by_cases b10 : x ≤ b100M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, b10, ↓reduceIte]; omega
                            simp only [b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, b10, Nat.le_trans hx a11, ↓reduceIte]; omega
                          · simp only [a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, ↓reduceIte]
                            exact s2Band_le x
  exact step h

private theorem s2_left (p : Nat) (h : 0 < s2Band p) : s2Cutoff (s2Band p - 1) ≤ p := by
  by_cases a0 : p ≤ b4M
  · simp [s2Band, a0] at h
  · by_cases a1 : p ≤ b4_32378M
    · simp only [s2Band, s2Cutoff, a0, a1, ↓reduceIte]; omega
    · by_cases a2 : p ≤ b4_5M
      · simp only [s2Band, s2Cutoff, a0, a1, a2, ↓reduceIte]; omega
      · by_cases a3 : p ≤ b4_93548M
        · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, ↓reduceIte]; omega
        · by_cases a4 : p ≤ b6M
          · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, ↓reduceIte]; omega
          · by_cases a5 : p ≤ b6_64286M
            · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, ↓reduceIte]; omega
            · by_cases a6 : p ≤ b9M
              · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]; omega
              · by_cases a7 : p ≤ b10_08M
                · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]; omega
                · by_cases a8 : p ≤ b20M
                  · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]; omega
                  · by_cases a9 : p ≤ b21_73912M
                    · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]; omega
                    · by_cases a10 : p ≤ b100M
                      · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, ↓reduceIte]; omega
                      · by_cases a11 : p ≤ b109_57447M
                        · simp only [s2Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, ↓reduceIte]
                          change b100M ≤ p; omega
                        · simp only [s2Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, ↓reduceIte]
                          change b109_57447M ≤ p; omega

private theorem s2_right (p : Nat) (h : s2Band p < 12) : p ≤ s2Cutoff (s2Band p) := by
  by_cases a0 : p ≤ b4M
  · simp only [s2Band, s2Cutoff, a0, ↓reduceIte]
  · by_cases a1 : p ≤ b4_32378M
    · simp only [s2Band, s2Cutoff, a0, a1, ↓reduceIte]
    · by_cases a2 : p ≤ b4_5M
      · simp only [s2Band, s2Cutoff, a0, a1, a2, ↓reduceIte]
      · by_cases a3 : p ≤ b4_93548M
        · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, ↓reduceIte]
        · by_cases a4 : p ≤ b6M
          · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, ↓reduceIte]
          · by_cases a5 : p ≤ b6_64286M
            · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, ↓reduceIte]
            · by_cases a6 : p ≤ b9M
              · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]
              · by_cases a7 : p ≤ b10_08M
                · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                · by_cases a8 : p ≤ b20M
                  · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]
                  · by_cases a9 : p ≤ b21_73912M
                    · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                    · by_cases a10 : p ≤ b100M
                      · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, ↓reduceIte]
                      · by_cases a11 : p ≤ b109_57447M
                        · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, ↓reduceIte]
                        · simp [s2Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11] at h

private theorem s2_b_mono (i : Nat) (hi : i + 1 < 12) : s2Cutoff i ≤ s2Cutoff (i + 1) := by
  match i with
  | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 => decide
  | n + 11 => omega

private theorem s2_b_step (i : Nat) (hi : i + 1 < 12) :
    10 * evalScale2Post2026 (s2Cutoff (i + 1)) ≤
      10 * evalScale2Post2026 (s2Cutoff i) + 3 * (s2Cutoff (i + 1) - s2Cutoff i) := by
  match i with
  | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 => decide
  | n + 11 => omega

private theorem s2_same {p1 p2 : Nat} (hp : p1 ≤ p2) (heq : s2Band p1 = s2Band p2) :
    10 * evalScale2Post2026 p2 ≤ 10 * evalScale2Post2026 p1 + 3 * (p2 - p1) + 1000 := by
  by_cases a0 : p2 ≤ b4M
  · have b0 : p1 ≤ b4M := Nat.le_trans hp a0
    simp only [evalScale2Post2026, a0, b0, ↓reduceIte]; omega
  · by_cases a1 : p2 ≤ b4_32378M
    · have : s2Band p2 = 1 := by simp [s2Band, a0, a1]
      rw [this] at heq
      have b0 : ¬ p1 ≤ b4M := by intro h; simp [s2Band, h] at heq
      have b1 : p1 ≤ b4_32378M := Nat.le_trans hp a1
      simp only [evalScale2Post2026, a0, a1, b0, b1, ↓reduceIte]
      have h := lipLe_relief_same 10000 b4M 1 500 3 10 p1 p2 (by decide) (by omega) hp (by decide)
      simpa only [Nat.mul_one] using h
    · by_cases a2 : p2 ≤ b4_5M
      · have : s2Band p2 = 2 := by simp [s2Band, a0, a1, a2]
        rw [this] at heq
        have b0 : ¬ p1 ≤ b4M := by intro h; simp [s2Band, h] at heq
        have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s2Band, b0, h] at heq
        have b2 : p1 ≤ b4_5M := Nat.le_trans hp a2
        simp only [evalScale2Post2026, a0, a1, a2, b0, b1, b2, ↓reduceIte]
        exact lipLe_flat_same 3 20000 3 10 p1 p2 (by decide) hp (by decide)
      · by_cases a3 : p2 ≤ b4_93548M
        · have : s2Band p2 = 3 := by simp [s2Band, a0, a1, a2, a3]
          rw [this] at heq
          have b0 : ¬ p1 ≤ b4M := by intro h; simp [s2Band, h] at heq
          have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s2Band, b0, h] at heq
          have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s2Band, b0, b1, h] at heq
          have b3 : p1 ≤ b4_93548M := Nat.le_trans hp a3
          simp only [evalScale2Post2026, a0, a1, a2, a3, b0, b1, b2, b3, ↓reduceIte]
          have h := lipLe_relief_same 6750000 b4_5M 1 1000 3 10 p1 p2 (by decide) (by omega) hp (by decide)
          simpa only [Nat.mul_one] using h
        · by_cases a4 : p2 ≤ b6M
          · have : s2Band p2 = 4 := by simp [s2Band, a0, a1, a2, a3, a4]
            rw [this] at heq
            have b0 : ¬ p1 ≤ b4M := by intro h; simp [s2Band, h] at heq
            have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s2Band, b0, h] at heq
            have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s2Band, b0, b1, h] at heq
            have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s2Band, b0, b1, b2, h] at heq
            have b4 : p1 ≤ b6M := Nat.le_trans hp a4
            simp only [evalScale2Post2026, a0, a1, a2, a3, a4, b0, b1, b2, b3, b4, ↓reduceIte]
            exact lipLe_flat_same 9 40000 3 10 p1 p2 (by decide) hp (by decide)
          · by_cases a5 : p2 ≤ b6_64286M
            · have : s2Band p2 = 5 := by simp [s2Band, a0, a1, a2, a3, a4, a5]
              rw [this] at heq
              have b0 : ¬ p1 ≤ b4M := by intro h; simp [s2Band, h] at heq
              have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s2Band, b0, h] at heq
              have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s2Band, b0, b1, h] at heq
              have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s2Band, b0, b1, b2, h] at heq
              have b4 : ¬ p1 ≤ b6M := by intro h; simp [s2Band, b0, b1, b2, b3, h] at heq
              have b5 : p1 ≤ b6_64286M := Nat.le_trans hp a5
              simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, b0, b1, b2, b3, b4, b5, ↓reduceIte]
              have h := lipLe_relief_same 13500000 b6M 1 1000 3 10 p1 p2 (by decide) (by omega) hp (by decide)
              simpa only [Nat.mul_one] using h
            · by_cases a6 : p2 ≤ b9M
              · have : s2Band p2 = 6 := by simp [s2Band, a0, a1, a2, a3, a4, a5, a6]
                rw [this] at heq
                have b0 : ¬ p1 ≤ b4M := by intro h; simp [s2Band, h] at heq
                have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s2Band, b0, h] at heq
                have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s2Band, b0, b1, h] at heq
                have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s2Band, b0, b1, b2, h] at heq
                have b4 : ¬ p1 ≤ b6M := by intro h; simp [s2Band, b0, b1, b2, b3, h] at heq
                have b5 : ¬ p1 ≤ b6_64286M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, h] at heq
                have b6 : p1 ≤ b9M := Nat.le_trans hp a6
                simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, b0, b1, b2, b3, b4, b5, b6, ↓reduceIte]
                exact lipLe_flat_same 3 10000 3 10 p1 p2 (by decide) hp (by decide)
              · by_cases a7 : p2 ≤ b10_08M
                · have : s2Band p2 = 7 := by simp [s2Band, a0, a1, a2, a3, a4, a5, a6, a7]
                  rw [this] at heq
                  have b0 : ¬ p1 ≤ b4M := by intro h; simp [s2Band, h] at heq
                  have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s2Band, b0, h] at heq
                  have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s2Band, b0, b1, h] at heq
                  have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s2Band, b0, b1, b2, h] at heq
                  have b4 : ¬ p1 ≤ b6M := by intro h; simp [s2Band, b0, b1, b2, b3, h] at heq
                  have b5 : ¬ p1 ≤ b6_64286M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, h] at heq
                  have b6 : ¬ p1 ≤ b9M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, h] at heq
                  have b7 : p1 ≤ b10_08M := Nat.le_trans hp a7
                  simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, b0, b1, b2, b3, b4, b5, b6, b7, ↓reduceIte]
                  have h := lipLe_relief_same 27000000 b9M 1 1000 3 10 p1 p2 (by decide) (by omega) hp (by decide)
                  simpa only [Nat.mul_one] using h
                · by_cases a8 : p2 ≤ b20M
                  · have : s2Band p2 = 8 := by simp [s2Band, a0, a1, a2, a3, a4, a5, a6, a7, a8]
                    rw [this] at heq
                    have b0 : ¬ p1 ≤ b4M := by intro h; simp [s2Band, h] at heq
                    have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s2Band, b0, h] at heq
                    have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s2Band, b0, b1, h] at heq
                    have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s2Band, b0, b1, b2, h] at heq
                    have b4 : ¬ p1 ≤ b6M := by intro h; simp [s2Band, b0, b1, b2, b3, h] at heq
                    have b5 : ¬ p1 ≤ b6_64286M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, h] at heq
                    have b6 : ¬ p1 ≤ b9M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, h] at heq
                    have b7 : ¬ p1 ≤ b10_08M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, b6, h] at heq
                    have b8 : p1 ≤ b20M := Nat.le_trans hp a8
                    simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, b0, b1, b2, b3, b4, b5, b6, b7, b8, ↓reduceIte]
                    exact lipLe_flat_same 3 8000 3 10 p1 p2 (by decide) hp (by decide)
                  · by_cases a9 : p2 ≤ b21_73912M
                    · have : s2Band p2 = 9 := by simp [s2Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9]
                      rw [this] at heq
                      have b0 : ¬ p1 ≤ b4M := by intro h; simp [s2Band, h] at heq
                      have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s2Band, b0, h] at heq
                      have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s2Band, b0, b1, h] at heq
                      have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s2Band, b0, b1, b2, h] at heq
                      have b4 : ¬ p1 ≤ b6M := by intro h; simp [s2Band, b0, b1, b2, b3, h] at heq
                      have b5 : ¬ p1 ≤ b6_64286M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, h] at heq
                      have b6 : ¬ p1 ≤ b9M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, h] at heq
                      have b7 : ¬ p1 ≤ b10_08M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, b6, h] at heq
                      have b8 : ¬ p1 ≤ b20M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, b6, b7, h] at heq
                      have b9 : p1 ≤ b21_73912M := Nat.le_trans hp a9
                      simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, ↓reduceIte]
                      have h := lipLe_relief_same 75000000 b20M 1 1000 3 10 p1 p2 (by decide) (by omega) hp (by decide)
                      simpa only [Nat.mul_one] using h
                    · by_cases a10 : p2 ≤ b100M
                      · have : s2Band p2 = 10 := by simp [s2Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10]
                        rw [this] at heq
                        have b0 : ¬ p1 ≤ b4M := by intro h; simp [s2Band, h] at heq
                        have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s2Band, b0, h] at heq
                        have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s2Band, b0, b1, h] at heq
                        have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s2Band, b0, b1, b2, h] at heq
                        have b4 : ¬ p1 ≤ b6M := by intro h; simp [s2Band, b0, b1, b2, b3, h] at heq
                        have b5 : ¬ p1 ≤ b6_64286M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, h] at heq
                        have b6 : ¬ p1 ≤ b9M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, h] at heq
                        have b7 : ¬ p1 ≤ b10_08M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, b6, h] at heq
                        have b8 : ¬ p1 ≤ b20M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, b6, b7, h] at heq
                        have b9 : ¬ p1 ≤ b21_73912M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, b6, b7, b8, h] at heq
                        have b10 : p1 ≤ b100M := Nat.le_trans hp a10
                        simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, b10, ↓reduceIte]
                        exact lipLe_flat_same 17 40000 3 10 p1 p2 (by decide) hp (by decide)
                      · by_cases a11 : p2 ≤ b109_57447M
                        · have : s2Band p2 = 11 := by simp [s2Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11]
                          rw [this] at heq
                          have b0 : ¬ p1 ≤ b4M := by intro h; simp [s2Band, h] at heq
                          have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s2Band, b0, h] at heq
                          have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s2Band, b0, b1, h] at heq
                          have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s2Band, b0, b1, b2, h] at heq
                          have b4 : ¬ p1 ≤ b6M := by intro h; simp [s2Band, b0, b1, b2, b3, h] at heq
                          have b5 : ¬ p1 ≤ b6_64286M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, h] at heq
                          have b6 : ¬ p1 ≤ b9M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, h] at heq
                          have b7 : ¬ p1 ≤ b10_08M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, b6, h] at heq
                          have b8 : ¬ p1 ≤ b20M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, b6, b7, h] at heq
                          have b9 : ¬ p1 ≤ b21_73912M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, b6, b7, b8, h] at heq
                          have b10 : ¬ p1 ≤ b100M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, h] at heq
                          have b11 : p1 ≤ b109_57447M := Nat.le_trans hp a11
                          simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, b10, b11, ↓reduceIte]
                          exact lipLe_relief_same 425000000 b100M 3 1000 3 10 p1 p2 (by decide) (by omega) hp (by decide)
                        · have : s2Band p2 = 12 := by simp [s2Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11]
                          rw [this] at heq
                          have b0 : ¬ p1 ≤ b4M := by intro h; simp [s2Band, h] at heq
                          have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s2Band, b0, h] at heq
                          have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s2Band, b0, b1, h] at heq
                          have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s2Band, b0, b1, b2, h] at heq
                          have b4 : ¬ p1 ≤ b6M := by intro h; simp [s2Band, b0, b1, b2, b3, h] at heq
                          have b5 : ¬ p1 ≤ b6_64286M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, h] at heq
                          have b6 : ¬ p1 ≤ b9M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, h] at heq
                          have b7 : ¬ p1 ≤ b10_08M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, b6, h] at heq
                          have b8 : ¬ p1 ≤ b20M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, b6, b7, h] at heq
                          have b9 : ¬ p1 ≤ b21_73912M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, b6, b7, b8, h] at heq
                          have b10 : ¬ p1 ≤ b100M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, h] at heq
                          have b11 : ¬ p1 ≤ b109_57447M := by intro h; simp [s2Band, b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, b10, h] at heq
                          simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, b10, b11, ↓reduceIte]
                          exact lipLe_flat_same 13 20000 3 10 p1 p2 (by decide) hp (by decide)

private theorem s2_to_right (p : Nat) (h : s2Band p < 12) :
    10 * evalScale2Post2026 (s2Cutoff (s2Band p)) ≤
      10 * evalScale2Post2026 p + 3 * (s2Cutoff (s2Band p) - p) := by
  by_cases a0 : p ≤ b4M
  · simp only [s2Band, s2Cutoff, a0, ↓reduceIte]
    rw [show evalScale2Post2026 b4M = 10000 by decide]
    simp only [evalScale2Post2026, a0, ↓reduceIte]; omega
  · by_cases a1 : p ≤ b4_32378M
    · simp only [s2Band, s2Cutoff, a0, a1, ↓reduceIte]
      rw [show evalScale2Post2026 b4_32378M = 6485600 by decide]
      have h' := lipExact_relief_to_right 10000 b4M 1 500 3 10 p b4_32378M 6485600
        (by decide) (by omega) a1 (by decide) (by decide) (by decide)
      simp only [evalScale2Post2026, a0, a1, ↓reduceIte]
      simpa only [Nat.mul_one] using h'
    · by_cases a2 : p ≤ b4_5M
      · simp only [s2Band, s2Cutoff, a0, a1, a2, ↓reduceIte]
        rw [show evalScale2Post2026 b4_5M = 6750000 by decide]
        have h' := lipExact_flat_to_right 3 20000 3 10 p b4_5M 6750000
          (by decide) a2 (by decide) (by decide)
        simp only [evalScale2Post2026, a0, a1, a2, ↓reduceIte]; exact h'
      · by_cases a3 : p ≤ b4_93548M
        · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, ↓reduceIte]
          rw [show evalScale2Post2026 b4_93548M = 11104800 by decide]
          have h' := lipExact_relief_to_right 6750000 b4_5M 1 1000 3 10 p b4_93548M 11104800
            (by decide) (by omega) a3 (by decide) (by decide) (by decide)
          simp only [evalScale2Post2026, a0, a1, a2, a3, ↓reduceIte]
          simpa only [Nat.mul_one] using h'
        · by_cases a4 : p ≤ b6M
          · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, ↓reduceIte]
            rw [show evalScale2Post2026 b6M = 13500000 by decide]
            have h' := lipExact_flat_to_right 9 40000 3 10 p b6M 13500000
              (by decide) a4 (by decide) (by decide)
            simp only [evalScale2Post2026, a0, a1, a2, a3, a4, ↓reduceIte]; exact h'
          · by_cases a5 : p ≤ b6_64286M
            · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, ↓reduceIte]
              rw [show evalScale2Post2026 b6_64286M = 19928600 by decide]
              have h' := lipExact_relief_to_right 13500000 b6M 1 1000 3 10 p b6_64286M 19928600
                (by decide) (by omega) a5 (by decide) (by decide) (by decide)
              simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, ↓reduceIte]
              simpa only [Nat.mul_one] using h'
            · by_cases a6 : p ≤ b9M
              · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]
                rw [show evalScale2Post2026 b9M = 27000000 by decide]
                have h' := lipExact_flat_to_right 3 10000 3 10 p b9M 27000000
                  (by decide) a6 (by decide) (by decide)
                simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]; exact h'
              · by_cases a7 : p ≤ b10_08M
                · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                  rw [show evalScale2Post2026 b10_08M = 37800000 by decide]
                  have h' := lipExact_relief_to_right 27000000 b9M 1 1000 3 10 p b10_08M 37800000
                    (by decide) (by omega) a7 (by decide) (by decide) (by decide)
                  simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                  simpa only [Nat.mul_one] using h'
                · by_cases a8 : p ≤ b20M
                  · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]
                    rw [show evalScale2Post2026 b20M = 75000000 by decide]
                    have h' := lipExact_flat_to_right 3 8000 3 10 p b20M 75000000
                      (by decide) a8 (by decide) (by decide)
                    simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]; exact h'
                  · by_cases a9 : p ≤ b21_73912M
                    · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      rw [show evalScale2Post2026 b21_73912M = 92391200 by decide]
                      have h' := lipExact_relief_to_right 75000000 b20M 1 1000 3 10 p b21_73912M 92391200
                        (by decide) (by omega) a9 (by decide) (by decide) (by decide)
                      simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      simpa only [Nat.mul_one] using h'
                    · by_cases a10 : p ≤ b100M
                      · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, ↓reduceIte]
                        rw [show evalScale2Post2026 b100M = 425000000 by decide]
                        have h' := lipExact_flat_to_right 17 40000 3 10 p b100M 425000000
                          (by decide) a10 (by decide) (by decide)
                        simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, ↓reduceIte]; exact h'
                      · by_cases a11 : p ≤ b109_57447M
                        · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, ↓reduceIte]
                          rw [show evalScale2Post2026 b109_57447M = 712234100 by decide]
                          have h' := lipExact_relief_to_right 425000000 b100M 3 1000 3 10 p b109_57447M 712234100
                            (by decide) (by omega) a11 (by decide) (by decide) (by decide)
                          simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, ↓reduceIte]; exact h'
                        · simp [s2Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11] at h

private theorem s2_from_left (p : Nat) (h : 0 < s2Band p) :
    10 * evalScale2Post2026 p ≤
      10 * evalScale2Post2026 (s2Cutoff (s2Band p - 1)) +
        3 * (p - s2Cutoff (s2Band p - 1)) + 1000 := by
  by_cases a0 : p ≤ b4M
  · simp [s2Band, a0] at h
  · by_cases a1 : p ≤ b4_32378M
    · simp only [s2Band, s2Cutoff, a0, a1, ↓reduceIte]
      rw [show evalScale2Post2026 b4M = 10000 by decide]
      simp only [evalScale2Post2026, a0, a1, ↓reduceIte]
      simpa only [Nat.mul_one] using lipLe_relief_from_left 10000 1 500 3 10 b4M p (by decide) (by decide)
    · by_cases a2 : p ≤ b4_5M
      · simp only [s2Band, s2Cutoff, a0, a1, a2, ↓reduceIte]
        have h' := lipLe_flat_from_left_jump 3 20000 3 10 b4_32378M (evalScale2Post2026 b4_32378M) p 250
          (by decide) (by omega) (by decide) (by decide) (by decide)
        simp only [evalScale2Post2026, a0, a1, a2, ↓reduceIte]; exact h'
      · by_cases a3 : p ≤ b4_93548M
        · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, ↓reduceIte]
          rw [show evalScale2Post2026 b4_5M = 6750000 by decide]
          simp only [evalScale2Post2026, a0, a1, a2, a3, ↓reduceIte]
          simpa only [Nat.mul_one] using lipLe_relief_from_left 6750000 1 1000 3 10 b4_5M p (by decide) (by decide)
        · by_cases a4 : p ≤ b6M
          · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, ↓reduceIte]
            have h' := lipLe_flat_from_left_jump 9 40000 3 10 b4_93548M (evalScale2Post2026 b4_93548M) p 150
              (by decide) (by omega) (by decide) (by decide) (by decide)
            simp only [evalScale2Post2026, a0, a1, a2, a3, a4, ↓reduceIte]; exact h'
          · by_cases a5 : p ≤ b6_64286M
            · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, ↓reduceIte]
              rw [show evalScale2Post2026 b6M = 13500000 by decide]
              simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, ↓reduceIte]
              simpa only [Nat.mul_one] using lipLe_relief_from_left 13500000 1 1000 3 10 b6M p (by decide) (by decide)
            · by_cases a6 : p ≤ b9M
              · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]
                have h' := lipLe_flat_from_left_jump 3 10000 3 10 b6_64286M (evalScale2Post2026 b6_64286M) p 0
                  (by decide) (by omega) (by decide) (by decide) (by decide)
                simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]; exact h'
              · by_cases a7 : p ≤ b10_08M
                · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                  rw [show evalScale2Post2026 b9M = 27000000 by decide]
                  simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                  simpa only [Nat.mul_one] using lipLe_relief_from_left 27000000 1 1000 3 10 b9M p (by decide) (by decide)
                · by_cases a8 : p ≤ b20M
                  · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]
                    have h' := lipLe_flat_from_left_jump 3 8000 3 10 b10_08M (evalScale2Post2026 b10_08M) p 0
                      (by decide) (by omega) (by decide) (by decide) (by decide)
                    simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]; exact h'
                  · by_cases a9 : p ≤ b21_73912M
                    · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      rw [show evalScale2Post2026 b20M = 75000000 by decide]
                      simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      simpa only [Nat.mul_one] using lipLe_relief_from_left 75000000 1 1000 3 10 b20M p (by decide) (by decide)
                    · by_cases a10 : p ≤ b100M
                      · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, ↓reduceIte]
                        have h' := lipLe_flat_from_left_jump 17 40000 3 10 b21_73912M (evalScale2Post2026 b21_73912M) p 250
                          (by decide) (by omega) (by decide) (by decide) (by decide)
                        simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, ↓reduceIte]; exact h'
                      · by_cases a11 : p ≤ b109_57447M
                        · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, ↓reduceIte]
                          rw [show evalScale2Post2026 b100M = 425000000 by decide]
                          simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, ↓reduceIte]
                          exact lipLe_relief_from_left 425000000 3 1000 3 10 b100M p (by decide) (by decide)
                        · simp only [s2Band, s2Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, ↓reduceIte]
                          have h' := lipLe_flat_from_left_jump 13 20000 3 10 b109_57447M (evalScale2Post2026 b109_57447M) p 0
                            (by decide) (by omega) (by decide) (by decide) (by decide)
                          simp only [evalScale2Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, ↓reduceIte]; exact h'

/--
  Cap. 117 Scale 2 (post 26 Feb 2026) global piecewise Lipschitz bound:
  across any `p1 ≤ p2`, duty increases by at most the peak 30% marginal-relief slope
  plus HK$1 (`100` cents) ceiling rounding.
-/
theorem scale2Post2026_lipschitz_30pct {p1 p2 : Nat} (h : p1 ≤ p2) :
    10 * (evalScale2Post2026 p2 - evalScale2Post2026 p1) ≤ 3 * (p2 - p1) + 1000 := by
  have hL := piecewise_lipschitz 3 10 evalScale2Post2026 s2Cutoff s2Band 12
    s2Band_le s2Band_mono s2_left s2_right s2_b_mono s2_b_step s2_same s2_to_right s2_from_left h
  omega

/-- Every 1-cent increase in consideration raises post-2026 Scale 2 duty by at most HK$1. -/
theorem scale2Post2026_one_cent_step_le_hk1 (p : Nat) :
    evalScale2Post2026 (p + 1) - evalScale2Post2026 p ≤ 100 := by
  have h := scale2Post2026_lipschitz_30pct (Nat.le_add_right p 1)
  omega

/-! ### 2. Cap. 117 Scale 3 Post-2026 (Peak Marginal-Relief Slope: 20% = `2/10`) -/

private def s3Cutoff : Nat → Nat
  | 0 => b4M
  | 1 => b4_32378M
  | 2 => b4_5M
  | 3 => b4_93548M
  | 4 => b6M
  | 5 => b6_64286M
  | 6 => b9M
  | 7 => b10_08M
  | 8 => b20M
  | _ => b21_73912M

private def s3Band (p : Nat) : Nat :=
  if p ≤ b4M then 0
  else if p ≤ b4_32378M then 1
  else if p ≤ b4_5M then 2
  else if p ≤ b4_93548M then 3
  else if p ≤ b6M then 4
  else if p ≤ b6_64286M then 5
  else if p ≤ b9M then 6
  else if p ≤ b10_08M then 7
  else if p ≤ b20M then 8
  else if p ≤ b21_73912M then 9
  else 10

private theorem s3Band_le (p : Nat) : s3Band p ≤ 10 := by
  unfold s3Band
  repeat' (first | omega | split)

private theorem s3Band_mono {p1 p2 : Nat} (h : p1 ≤ p2) : s3Band p1 ≤ s3Band p2 := by
  have step : ∀ {x : Nat}, x ≤ p2 → s3Band x ≤ s3Band p2 := by
    intro x hx
    unfold s3Band
    by_cases a0 : p2 ≤ b4M
    · simp only [a0, Nat.le_trans hx a0, ↓reduceIte]; omega
    · by_cases a1 : p2 ≤ b4_32378M
      · simp only [a0, a1, ↓reduceIte]; by_cases b0 : x ≤ b4M <;> simp only [b0, ↓reduceIte]
        · omega
        · simp only [Nat.le_trans hx a1, ↓reduceIte]; omega
      · by_cases a2 : p2 ≤ b4_5M
        · simp only [a0, a1, a2, ↓reduceIte]
          by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
          by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
          simp only [b0, b1, Nat.le_trans hx a2, ↓reduceIte]; omega
        · by_cases a3 : p2 ≤ b4_93548M
          · simp only [a0, a1, a2, a3, ↓reduceIte]
            by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
            by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
            by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
            simp only [b0, b1, b2, Nat.le_trans hx a3, ↓reduceIte]; omega
          · by_cases a4 : p2 ≤ b6M
            · simp only [a0, a1, a2, a3, a4, ↓reduceIte]
              by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
              by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
              by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
              by_cases b3 : x ≤ b4_93548M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
              simp only [b0, b1, b2, b3, Nat.le_trans hx a4, ↓reduceIte]; omega
            · by_cases a5 : p2 ≤ b6_64286M
              · simp only [a0, a1, a2, a3, a4, a5, ↓reduceIte]
                by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
                by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
                by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                by_cases b3 : x ≤ b4_93548M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                by_cases b4 : x ≤ b6M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                simp only [b0, b1, b2, b3, b4, Nat.le_trans hx a5, ↓reduceIte]; omega
              · by_cases a6 : p2 ≤ b9M
                · simp only [a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]
                  by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
                  by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
                  by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                  by_cases b3 : x ≤ b4_93548M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                  by_cases b4 : x ≤ b6M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                  by_cases b5 : x ≤ b6_64286M; · simp only [b0, b1, b2, b3, b4, b5, ↓reduceIte]; omega
                  simp only [b0, b1, b2, b3, b4, b5, Nat.le_trans hx a6, ↓reduceIte]; omega
                · by_cases a7 : p2 ≤ b10_08M
                  · simp only [a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                    by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
                    by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
                    by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                    by_cases b3 : x ≤ b4_93548M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                    by_cases b4 : x ≤ b6M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                    by_cases b5 : x ≤ b6_64286M; · simp only [b0, b1, b2, b3, b4, b5, ↓reduceIte]; omega
                    by_cases b6 : x ≤ b9M; · simp only [b0, b1, b2, b3, b4, b5, b6, ↓reduceIte]; omega
                    simp only [b0, b1, b2, b3, b4, b5, b6, Nat.le_trans hx a7, ↓reduceIte]; omega
                  · by_cases a8 : p2 ≤ b20M
                    · simp only [a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]
                      by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
                      by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
                      by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                      by_cases b3 : x ≤ b4_93548M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                      by_cases b4 : x ≤ b6M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                      by_cases b5 : x ≤ b6_64286M; · simp only [b0, b1, b2, b3, b4, b5, ↓reduceIte]; omega
                      by_cases b6 : x ≤ b9M; · simp only [b0, b1, b2, b3, b4, b5, b6, ↓reduceIte]; omega
                      by_cases b7 : x ≤ b10_08M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, ↓reduceIte]; omega
                      simp only [b0, b1, b2, b3, b4, b5, b6, b7, Nat.le_trans hx a8, ↓reduceIte]; omega
                    · by_cases a9 : p2 ≤ b21_73912M
                      · simp only [a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                        by_cases b0 : x ≤ b4M; · simp only [b0, ↓reduceIte]; omega
                        by_cases b1 : x ≤ b4_32378M; · simp only [b0, b1, ↓reduceIte]; omega
                        by_cases b2 : x ≤ b4_5M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                        by_cases b3 : x ≤ b4_93548M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                        by_cases b4 : x ≤ b6M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                        by_cases b5 : x ≤ b6_64286M; · simp only [b0, b1, b2, b3, b4, b5, ↓reduceIte]; omega
                        by_cases b6 : x ≤ b9M; · simp only [b0, b1, b2, b3, b4, b5, b6, ↓reduceIte]; omega
                        by_cases b7 : x ≤ b10_08M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, ↓reduceIte]; omega
                        by_cases b8 : x ≤ b20M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, b8, ↓reduceIte]; omega
                        simp only [b0, b1, b2, b3, b4, b5, b6, b7, b8, Nat.le_trans hx a9, ↓reduceIte]; omega
                      · simp only [a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                        exact s3Band_le x
  exact step h

private theorem s3_left (p : Nat) (h : 0 < s3Band p) : s3Cutoff (s3Band p - 1) ≤ p := by
  by_cases a0 : p ≤ b4M
  · simp [s3Band, a0] at h
  · by_cases a1 : p ≤ b4_32378M
    · simp only [s3Band, s3Cutoff, a0, a1, ↓reduceIte]; omega
    · by_cases a2 : p ≤ b4_5M
      · simp only [s3Band, s3Cutoff, a0, a1, a2, ↓reduceIte]; omega
      · by_cases a3 : p ≤ b4_93548M
        · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, ↓reduceIte]; omega
        · by_cases a4 : p ≤ b6M
          · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, ↓reduceIte]; omega
          · by_cases a5 : p ≤ b6_64286M
            · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, ↓reduceIte]; omega
            · by_cases a6 : p ≤ b9M
              · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]; omega
              · by_cases a7 : p ≤ b10_08M
                · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]; omega
                · by_cases a8 : p ≤ b20M
                  · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]; omega
                  · by_cases a9 : p ≤ b21_73912M
                    · simp only [s3Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      change b20M ≤ p; omega
                    · simp only [s3Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      change b21_73912M ≤ p; omega

private theorem s3_right (p : Nat) (h : s3Band p < 10) : p ≤ s3Cutoff (s3Band p) := by
  by_cases a0 : p ≤ b4M
  · simp only [s3Band, s3Cutoff, a0, ↓reduceIte]
  · by_cases a1 : p ≤ b4_32378M
    · simp only [s3Band, s3Cutoff, a0, a1, ↓reduceIte]
    · by_cases a2 : p ≤ b4_5M
      · simp only [s3Band, s3Cutoff, a0, a1, a2, ↓reduceIte]
      · by_cases a3 : p ≤ b4_93548M
        · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, ↓reduceIte]
        · by_cases a4 : p ≤ b6M
          · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, ↓reduceIte]
          · by_cases a5 : p ≤ b6_64286M
            · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, ↓reduceIte]
            · by_cases a6 : p ≤ b9M
              · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]
              · by_cases a7 : p ≤ b10_08M
                · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                · by_cases a8 : p ≤ b20M
                  · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]
                  · by_cases a9 : p ≤ b21_73912M
                    · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                    · simp [s3Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9] at h

private theorem s3_b_mono (i : Nat) (hi : i + 1 < 10) : s3Cutoff i ≤ s3Cutoff (i + 1) := by
  match i with
  | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 => decide
  | n + 9 => omega

private theorem s3_b_step (i : Nat) (hi : i + 1 < 10) :
    10 * evalScale3Post2026 (s3Cutoff (i + 1)) ≤
      10 * evalScale3Post2026 (s3Cutoff i) + 2 * (s3Cutoff (i + 1) - s3Cutoff i) := by
  match i with
  | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 => decide
  | n + 9 => omega

private theorem s3_same {p1 p2 : Nat} (hp : p1 ≤ p2) (heq : s3Band p1 = s3Band p2) :
    10 * evalScale3Post2026 p2 ≤ 10 * evalScale3Post2026 p1 + 2 * (p2 - p1) + 1000 := by
  by_cases a0 : p2 ≤ b4M
  · have b0 : p1 ≤ b4M := Nat.le_trans hp a0
    simp only [evalScale3Post2026, a0, b0, ↓reduceIte]; omega
  · by_cases a1 : p2 ≤ b4_32378M
    · have : s3Band p2 = 1 := by simp [s3Band, a0, a1]
      rw [this] at heq
      have b0 : ¬ p1 ≤ b4M := by intro h; simp [s3Band, h] at heq
      have b1 : p1 ≤ b4_32378M := Nat.le_trans hp a1
      simp only [evalScale3Post2026, a0, a1, b0, b1, ↓reduceIte]
      have h := lipLe_relief_same 10000 b4M 1 500 2 10 p1 p2 (by decide) (by omega) hp (by decide)
      simpa only [Nat.mul_one] using h
    · by_cases a2 : p2 ≤ b4_5M
      · have : s3Band p2 = 2 := by simp [s3Band, a0, a1, a2]
        rw [this] at heq
        have b0 : ¬ p1 ≤ b4M := by intro h; simp [s3Band, h] at heq
        have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s3Band, b0, h] at heq
        have b2 : p1 ≤ b4_5M := Nat.le_trans hp a2
        simp only [evalScale3Post2026, a0, a1, a2, b0, b1, b2, ↓reduceIte]
        exact lipLe_flat_same 3 20000 2 10 p1 p2 (by decide) hp (by decide)
      · by_cases a3 : p2 ≤ b4_93548M
        · have : s3Band p2 = 3 := by simp [s3Band, a0, a1, a2, a3]
          rw [this] at heq
          have b0 : ¬ p1 ≤ b4M := by intro h; simp [s3Band, h] at heq
          have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s3Band, b0, h] at heq
          have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s3Band, b0, b1, h] at heq
          have b3 : p1 ≤ b4_93548M := Nat.le_trans hp a3
          simp only [evalScale3Post2026, a0, a1, a2, a3, b0, b1, b2, b3, ↓reduceIte]
          have h := lipLe_relief_same 6750000 b4_5M 1 1000 2 10 p1 p2 (by decide) (by omega) hp (by decide)
          simpa only [Nat.mul_one] using h
        · by_cases a4 : p2 ≤ b6M
          · have : s3Band p2 = 4 := by simp [s3Band, a0, a1, a2, a3, a4]
            rw [this] at heq
            have b0 : ¬ p1 ≤ b4M := by intro h; simp [s3Band, h] at heq
            have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s3Band, b0, h] at heq
            have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s3Band, b0, b1, h] at heq
            have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s3Band, b0, b1, b2, h] at heq
            have b4 : p1 ≤ b6M := Nat.le_trans hp a4
            simp only [evalScale3Post2026, a0, a1, a2, a3, a4, b0, b1, b2, b3, b4, ↓reduceIte]
            exact lipLe_flat_same 9 40000 2 10 p1 p2 (by decide) hp (by decide)
          · by_cases a5 : p2 ≤ b6_64286M
            · have : s3Band p2 = 5 := by simp [s3Band, a0, a1, a2, a3, a4, a5]
              rw [this] at heq
              have b0 : ¬ p1 ≤ b4M := by intro h; simp [s3Band, h] at heq
              have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s3Band, b0, h] at heq
              have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s3Band, b0, b1, h] at heq
              have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s3Band, b0, b1, b2, h] at heq
              have b4 : ¬ p1 ≤ b6M := by intro h; simp [s3Band, b0, b1, b2, b3, h] at heq
              have b5 : p1 ≤ b6_64286M := Nat.le_trans hp a5
              simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, b0, b1, b2, b3, b4, b5, ↓reduceIte]
              have h := lipLe_relief_same 13500000 b6M 1 1000 2 10 p1 p2 (by decide) (by omega) hp (by decide)
              simpa only [Nat.mul_one] using h
            · by_cases a6 : p2 ≤ b9M
              · have : s3Band p2 = 6 := by simp [s3Band, a0, a1, a2, a3, a4, a5, a6]
                rw [this] at heq
                have b0 : ¬ p1 ≤ b4M := by intro h; simp [s3Band, h] at heq
                have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s3Band, b0, h] at heq
                have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s3Band, b0, b1, h] at heq
                have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s3Band, b0, b1, b2, h] at heq
                have b4 : ¬ p1 ≤ b6M := by intro h; simp [s3Band, b0, b1, b2, b3, h] at heq
                have b5 : ¬ p1 ≤ b6_64286M := by intro h; simp [s3Band, b0, b1, b2, b3, b4, h] at heq
                have b6 : p1 ≤ b9M := Nat.le_trans hp a6
                simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, a6, b0, b1, b2, b3, b4, b5, b6, ↓reduceIte]
                exact lipLe_flat_same 3 10000 2 10 p1 p2 (by decide) hp (by decide)
              · by_cases a7 : p2 ≤ b10_08M
                · have : s3Band p2 = 7 := by simp [s3Band, a0, a1, a2, a3, a4, a5, a6, a7]
                  rw [this] at heq
                  have b0 : ¬ p1 ≤ b4M := by intro h; simp [s3Band, h] at heq
                  have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s3Band, b0, h] at heq
                  have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s3Band, b0, b1, h] at heq
                  have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s3Band, b0, b1, b2, h] at heq
                  have b4 : ¬ p1 ≤ b6M := by intro h; simp [s3Band, b0, b1, b2, b3, h] at heq
                  have b5 : ¬ p1 ≤ b6_64286M := by intro h; simp [s3Band, b0, b1, b2, b3, b4, h] at heq
                  have b6 : ¬ p1 ≤ b9M := by intro h; simp [s3Band, b0, b1, b2, b3, b4, b5, h] at heq
                  have b7 : p1 ≤ b10_08M := Nat.le_trans hp a7
                  simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, a6, a7, b0, b1, b2, b3, b4, b5, b6, b7, ↓reduceIte]
                  have h := lipLe_relief_same 27000000 b9M 1 1000 2 10 p1 p2 (by decide) (by omega) hp (by decide)
                  simpa only [Nat.mul_one] using h
                · by_cases a8 : p2 ≤ b20M
                  · have : s3Band p2 = 8 := by simp [s3Band, a0, a1, a2, a3, a4, a5, a6, a7, a8]
                    rw [this] at heq
                    have b0 : ¬ p1 ≤ b4M := by intro h; simp [s3Band, h] at heq
                    have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s3Band, b0, h] at heq
                    have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s3Band, b0, b1, h] at heq
                    have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s3Band, b0, b1, b2, h] at heq
                    have b4 : ¬ p1 ≤ b6M := by intro h; simp [s3Band, b0, b1, b2, b3, h] at heq
                    have b5 : ¬ p1 ≤ b6_64286M := by intro h; simp [s3Band, b0, b1, b2, b3, b4, h] at heq
                    have b6 : ¬ p1 ≤ b9M := by intro h; simp [s3Band, b0, b1, b2, b3, b4, b5, h] at heq
                    have b7 : ¬ p1 ≤ b10_08M := by intro h; simp [s3Band, b0, b1, b2, b3, b4, b5, b6, h] at heq
                    have b8 : p1 ≤ b20M := Nat.le_trans hp a8
                    simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, b0, b1, b2, b3, b4, b5, b6, b7, b8, ↓reduceIte]
                    exact lipLe_flat_same 3 8000 2 10 p1 p2 (by decide) hp (by decide)
                  · by_cases a9 : p2 ≤ b21_73912M
                    · have : s3Band p2 = 9 := by simp [s3Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9]
                      rw [this] at heq
                      have b0 : ¬ p1 ≤ b4M := by intro h; simp [s3Band, h] at heq
                      have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s3Band, b0, h] at heq
                      have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s3Band, b0, b1, h] at heq
                      have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s3Band, b0, b1, b2, h] at heq
                      have b4 : ¬ p1 ≤ b6M := by intro h; simp [s3Band, b0, b1, b2, b3, h] at heq
                      have b5 : ¬ p1 ≤ b6_64286M := by intro h; simp [s3Band, b0, b1, b2, b3, b4, h] at heq
                      have b6 : ¬ p1 ≤ b9M := by intro h; simp [s3Band, b0, b1, b2, b3, b4, b5, h] at heq
                      have b7 : ¬ p1 ≤ b10_08M := by intro h; simp [s3Band, b0, b1, b2, b3, b4, b5, b6, h] at heq
                      have b8 : ¬ p1 ≤ b20M := by intro h; simp [s3Band, b0, b1, b2, b3, b4, b5, b6, b7, h] at heq
                      have b9 : p1 ≤ b21_73912M := Nat.le_trans hp a9
                      simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, ↓reduceIte]
                      have h := lipLe_relief_same 75000000 b20M 1 1000 2 10 p1 p2 (by decide) (by omega) hp (by decide)
                      simpa only [Nat.mul_one] using h
                    · have : s3Band p2 = 10 := by simp [s3Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9]
                      rw [this] at heq
                      have b0 : ¬ p1 ≤ b4M := by intro h; simp [s3Band, h] at heq
                      have b1 : ¬ p1 ≤ b4_32378M := by intro h; simp [s3Band, b0, h] at heq
                      have b2 : ¬ p1 ≤ b4_5M := by intro h; simp [s3Band, b0, b1, h] at heq
                      have b3 : ¬ p1 ≤ b4_93548M := by intro h; simp [s3Band, b0, b1, b2, h] at heq
                      have b4 : ¬ p1 ≤ b6M := by intro h; simp [s3Band, b0, b1, b2, b3, h] at heq
                      have b5 : ¬ p1 ≤ b6_64286M := by intro h; simp [s3Band, b0, b1, b2, b3, b4, h] at heq
                      have b6 : ¬ p1 ≤ b9M := by intro h; simp [s3Band, b0, b1, b2, b3, b4, b5, h] at heq
                      have b7 : ¬ p1 ≤ b10_08M := by intro h; simp [s3Band, b0, b1, b2, b3, b4, b5, b6, h] at heq
                      have b8 : ¬ p1 ≤ b20M := by intro h; simp [s3Band, b0, b1, b2, b3, b4, b5, b6, b7, h] at heq
                      have b9 : ¬ p1 ≤ b21_73912M := by intro h; simp [s3Band, b0, b1, b2, b3, b4, b5, b6, b7, b8, h] at heq
                      simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, ↓reduceIte]
                      exact lipLe_flat_same 17 40000 2 10 p1 p2 (by decide) hp (by decide)

private theorem s3_to_right (p : Nat) (h : s3Band p < 10) :
    10 * evalScale3Post2026 (s3Cutoff (s3Band p)) ≤
      10 * evalScale3Post2026 p + 2 * (s3Cutoff (s3Band p) - p) := by
  by_cases a0 : p ≤ b4M
  · simp only [s3Band, s3Cutoff, a0, ↓reduceIte]
    rw [show evalScale3Post2026 b4M = 10000 by decide]
    simp only [evalScale3Post2026, a0, ↓reduceIte]; omega
  · by_cases a1 : p ≤ b4_32378M
    · simp only [s3Band, s3Cutoff, a0, a1, ↓reduceIte]
      rw [show evalScale3Post2026 b4_32378M = 6485600 by decide]
      have h' := lipExact_relief_to_right 10000 b4M 1 500 2 10 p b4_32378M 6485600
        (by decide) (by omega) a1 (by decide) (by decide) (by decide)
      simp only [evalScale3Post2026, a0, a1, ↓reduceIte]
      simpa only [Nat.mul_one] using h'
    · by_cases a2 : p ≤ b4_5M
      · simp only [s3Band, s3Cutoff, a0, a1, a2, ↓reduceIte]
        rw [show evalScale3Post2026 b4_5M = 6750000 by decide]
        have h' := lipExact_flat_to_right 3 20000 2 10 p b4_5M 6750000
          (by decide) a2 (by decide) (by decide)
        simp only [evalScale3Post2026, a0, a1, a2, ↓reduceIte]; exact h'
      · by_cases a3 : p ≤ b4_93548M
        · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, ↓reduceIte]
          rw [show evalScale3Post2026 b4_93548M = 11104800 by decide]
          have h' := lipExact_relief_to_right 6750000 b4_5M 1 1000 2 10 p b4_93548M 11104800
            (by decide) (by omega) a3 (by decide) (by decide) (by decide)
          simp only [evalScale3Post2026, a0, a1, a2, a3, ↓reduceIte]
          simpa only [Nat.mul_one] using h'
        · by_cases a4 : p ≤ b6M
          · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, ↓reduceIte]
            rw [show evalScale3Post2026 b6M = 13500000 by decide]
            have h' := lipExact_flat_to_right 9 40000 2 10 p b6M 13500000
              (by decide) a4 (by decide) (by decide)
            simp only [evalScale3Post2026, a0, a1, a2, a3, a4, ↓reduceIte]; exact h'
          · by_cases a5 : p ≤ b6_64286M
            · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, ↓reduceIte]
              rw [show evalScale3Post2026 b6_64286M = 19928600 by decide]
              have h' := lipExact_relief_to_right 13500000 b6M 1 1000 2 10 p b6_64286M 19928600
                (by decide) (by omega) a5 (by decide) (by decide) (by decide)
              simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, ↓reduceIte]
              simpa only [Nat.mul_one] using h'
            · by_cases a6 : p ≤ b9M
              · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]
                rw [show evalScale3Post2026 b9M = 27000000 by decide]
                have h' := lipExact_flat_to_right 3 10000 2 10 p b9M 27000000
                  (by decide) a6 (by decide) (by decide)
                simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]; exact h'
              · by_cases a7 : p ≤ b10_08M
                · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                  rw [show evalScale3Post2026 b10_08M = 37800000 by decide]
                  have h' := lipExact_relief_to_right 27000000 b9M 1 1000 2 10 p b10_08M 37800000
                    (by decide) (by omega) a7 (by decide) (by decide) (by decide)
                  simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                  simpa only [Nat.mul_one] using h'
                · by_cases a8 : p ≤ b20M
                  · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]
                    rw [show evalScale3Post2026 b20M = 75000000 by decide]
                    have h' := lipExact_flat_to_right 3 8000 2 10 p b20M 75000000
                      (by decide) a8 (by decide) (by decide)
                    simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]; exact h'
                  · by_cases a9 : p ≤ b21_73912M
                    · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      rw [show evalScale3Post2026 b21_73912M = 92391200 by decide]
                      have h' := lipExact_relief_to_right 75000000 b20M 1 1000 2 10 p b21_73912M 92391200
                        (by decide) (by omega) a9 (by decide) (by decide) (by decide)
                      simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      simpa only [Nat.mul_one] using h'
                    · simp [s3Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9] at h

private theorem s3_from_left (p : Nat) (h : 0 < s3Band p) :
    10 * evalScale3Post2026 p ≤
      10 * evalScale3Post2026 (s3Cutoff (s3Band p - 1)) +
        2 * (p - s3Cutoff (s3Band p - 1)) + 1000 := by
  by_cases a0 : p ≤ b4M
  · simp [s3Band, a0] at h
  · by_cases a1 : p ≤ b4_32378M
    · simp only [s3Band, s3Cutoff, a0, a1, ↓reduceIte]
      rw [show evalScale3Post2026 b4M = 10000 by decide]
      simp only [evalScale3Post2026, a0, a1, ↓reduceIte]
      simpa only [Nat.mul_one] using lipLe_relief_from_left 10000 1 500 2 10 b4M p (by decide) (by decide)
    · by_cases a2 : p ≤ b4_5M
      · simp only [s3Band, s3Cutoff, a0, a1, a2, ↓reduceIte]
        have h' := lipLe_flat_from_left_jump 3 20000 2 10 b4_32378M (evalScale3Post2026 b4_32378M) p 400
          (by decide) (by omega) (by decide) (by decide) (by decide)
        simp only [evalScale3Post2026, a0, a1, a2, ↓reduceIte]; exact h'
      · by_cases a3 : p ≤ b4_93548M
        · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, ↓reduceIte]
          rw [show evalScale3Post2026 b4_5M = 6750000 by decide]
          simp only [evalScale3Post2026, a0, a1, a2, a3, ↓reduceIte]
          simpa only [Nat.mul_one] using lipLe_relief_from_left 6750000 1 1000 2 10 b4_5M p (by decide) (by decide)
        · by_cases a4 : p ≤ b6M
          · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, ↓reduceIte]
            have h' := lipLe_flat_from_left_jump 9 40000 2 10 b4_93548M (evalScale3Post2026 b4_93548M) p 200
              (by decide) (by omega) (by decide) (by decide) (by decide)
            simp only [evalScale3Post2026, a0, a1, a2, a3, a4, ↓reduceIte]; exact h'
          · by_cases a5 : p ≤ b6_64286M
            · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, ↓reduceIte]
              rw [show evalScale3Post2026 b6M = 13500000 by decide]
              simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, ↓reduceIte]
              simpa only [Nat.mul_one] using lipLe_relief_from_left 13500000 1 1000 2 10 b6M p (by decide) (by decide)
            · by_cases a6 : p ≤ b9M
              · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]
                have h' := lipLe_flat_from_left_jump 3 10000 2 10 b6_64286M (evalScale3Post2026 b6_64286M) p 0
                  (by decide) (by omega) (by decide) (by decide) (by decide)
                simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]; exact h'
              · by_cases a7 : p ≤ b10_08M
                · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                  rw [show evalScale3Post2026 b9M = 27000000 by decide]
                  simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                  simpa only [Nat.mul_one] using lipLe_relief_from_left 27000000 1 1000 2 10 b9M p (by decide) (by decide)
                · by_cases a8 : p ≤ b20M
                  · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]
                    have h' := lipLe_flat_from_left_jump 3 8000 2 10 b10_08M (evalScale3Post2026 b10_08M) p 0
                      (by decide) (by omega) (by decide) (by decide) (by decide)
                    simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]; exact h'
                  · by_cases a9 : p ≤ b21_73912M
                    · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      rw [show evalScale3Post2026 b20M = 75000000 by decide]
                      simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      simpa only [Nat.mul_one] using lipLe_relief_from_left 75000000 1 1000 2 10 b20M p (by decide) (by decide)
                    · simp only [s3Band, s3Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      have h' := lipLe_flat_from_left_jump 17 40000 2 10 b21_73912M (evalScale3Post2026 b21_73912M) p 400
                        (by decide) (by omega) (by decide) (by decide) (by decide)
                      simp only [evalScale3Post2026, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]; exact h'

/--
  Cap. 117 Scale 3 (post 26 Feb 2026, and Scale 2 between 26 Feb 2025 and 25 Feb 2026) global
  piecewise Lipschitz bound: across any `p1 ≤ p2`, duty increases by at most the peak 20%
  marginal-relief slope plus HK$1 (`100` cents) ceiling rounding.
-/
theorem scale3Post2026_lipschitz_20pct {p1 p2 : Nat} (h : p1 ≤ p2) :
    10 * (evalScale3Post2026 p2 - evalScale3Post2026 p1) ≤ 2 * (p2 - p1) + 1000 := by
  have hL := piecewise_lipschitz 2 10 evalScale3Post2026 s3Cutoff s3Band 10
    s3Band_le s3Band_mono s3_left s3_right s3_b_mono s3_b_step s3_same s3_to_right s3_from_left h
  omega

/-- Every 1-cent increase in consideration raises post-2026 Scale 3 duty by at most HK$1. -/
theorem scale3Post2026_one_cent_step_le_hk1 (p : Nat) :
    evalScale3Post2026 (p + 1) - evalScale3Post2026 p ≤ 100 := by
  have h := scale3Post2026_lipschitz_20pct (Nat.le_add_right p 1)
  omega

/-! ### 3. Cap. 117 Historical Part 2 of Scale 1 (Peak Marginal-Relief Slope: 20% = `2/10`) -/

private def s1Cutoff : Nat → Nat
  | 0 => s1p2_2M
  | 1 => s1p2_2_17647M
  | 2 => s1p2_3M
  | 3 => s1p2_3_29033M
  | 4 => s1p2_4M
  | 5 => s1p2_4_42858M
  | 6 => s1p2_6M
  | 7 => s1p2_6_72M
  | 8 => s1p2_20M
  | _ => s1p2_21_73913M

private def s1Band (p : Nat) : Nat :=
  if p ≤ s1p2_2M then 0
  else if p ≤ s1p2_2_17647M then 1
  else if p ≤ s1p2_3M then 2
  else if p ≤ s1p2_3_29033M then 3
  else if p ≤ s1p2_4M then 4
  else if p ≤ s1p2_4_42858M then 5
  else if p ≤ s1p2_6M then 6
  else if p ≤ s1p2_6_72M then 7
  else if p ≤ s1p2_20M then 8
  else if p ≤ s1p2_21_73913M then 9
  else 10

private theorem s1Band_le (p : Nat) : s1Band p ≤ 10 := by
  unfold s1Band
  repeat' (first | omega | split)

private theorem s1Band_mono {p1 p2 : Nat} (h : p1 ≤ p2) : s1Band p1 ≤ s1Band p2 := by
  have step : ∀ {x : Nat}, x ≤ p2 → s1Band x ≤ s1Band p2 := by
    intro x hx
    unfold s1Band
    by_cases a0 : p2 ≤ s1p2_2M
    · simp only [a0, Nat.le_trans hx a0, ↓reduceIte]; omega
    · by_cases a1 : p2 ≤ s1p2_2_17647M
      · simp only [a0, a1, ↓reduceIte]; by_cases b0 : x ≤ s1p2_2M <;> simp only [b0, ↓reduceIte]
        · omega
        · simp only [Nat.le_trans hx a1, ↓reduceIte]; omega
      · by_cases a2 : p2 ≤ s1p2_3M
        · simp only [a0, a1, a2, ↓reduceIte]
          by_cases b0 : x ≤ s1p2_2M; · simp only [b0, ↓reduceIte]; omega
          by_cases b1 : x ≤ s1p2_2_17647M; · simp only [b0, b1, ↓reduceIte]; omega
          simp only [b0, b1, Nat.le_trans hx a2, ↓reduceIte]; omega
        · by_cases a3 : p2 ≤ s1p2_3_29033M
          · simp only [a0, a1, a2, a3, ↓reduceIte]
            by_cases b0 : x ≤ s1p2_2M; · simp only [b0, ↓reduceIte]; omega
            by_cases b1 : x ≤ s1p2_2_17647M; · simp only [b0, b1, ↓reduceIte]; omega
            by_cases b2 : x ≤ s1p2_3M; · simp only [b0, b1, b2, ↓reduceIte]; omega
            simp only [b0, b1, b2, Nat.le_trans hx a3, ↓reduceIte]; omega
          · by_cases a4 : p2 ≤ s1p2_4M
            · simp only [a0, a1, a2, a3, a4, ↓reduceIte]
              by_cases b0 : x ≤ s1p2_2M; · simp only [b0, ↓reduceIte]; omega
              by_cases b1 : x ≤ s1p2_2_17647M; · simp only [b0, b1, ↓reduceIte]; omega
              by_cases b2 : x ≤ s1p2_3M; · simp only [b0, b1, b2, ↓reduceIte]; omega
              by_cases b3 : x ≤ s1p2_3_29033M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
              simp only [b0, b1, b2, b3, Nat.le_trans hx a4, ↓reduceIte]; omega
            · by_cases a5 : p2 ≤ s1p2_4_42858M
              · simp only [a0, a1, a2, a3, a4, a5, ↓reduceIte]
                by_cases b0 : x ≤ s1p2_2M; · simp only [b0, ↓reduceIte]; omega
                by_cases b1 : x ≤ s1p2_2_17647M; · simp only [b0, b1, ↓reduceIte]; omega
                by_cases b2 : x ≤ s1p2_3M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                by_cases b3 : x ≤ s1p2_3_29033M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                by_cases b4 : x ≤ s1p2_4M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                simp only [b0, b1, b2, b3, b4, Nat.le_trans hx a5, ↓reduceIte]; omega
              · by_cases a6 : p2 ≤ s1p2_6M
                · simp only [a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]
                  by_cases b0 : x ≤ s1p2_2M; · simp only [b0, ↓reduceIte]; omega
                  by_cases b1 : x ≤ s1p2_2_17647M; · simp only [b0, b1, ↓reduceIte]; omega
                  by_cases b2 : x ≤ s1p2_3M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                  by_cases b3 : x ≤ s1p2_3_29033M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                  by_cases b4 : x ≤ s1p2_4M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                  by_cases b5 : x ≤ s1p2_4_42858M; · simp only [b0, b1, b2, b3, b4, b5, ↓reduceIte]; omega
                  simp only [b0, b1, b2, b3, b4, b5, Nat.le_trans hx a6, ↓reduceIte]; omega
                · by_cases a7 : p2 ≤ s1p2_6_72M
                  · simp only [a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                    by_cases b0 : x ≤ s1p2_2M; · simp only [b0, ↓reduceIte]; omega
                    by_cases b1 : x ≤ s1p2_2_17647M; · simp only [b0, b1, ↓reduceIte]; omega
                    by_cases b2 : x ≤ s1p2_3M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                    by_cases b3 : x ≤ s1p2_3_29033M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                    by_cases b4 : x ≤ s1p2_4M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                    by_cases b5 : x ≤ s1p2_4_42858M; · simp only [b0, b1, b2, b3, b4, b5, ↓reduceIte]; omega
                    by_cases b6 : x ≤ s1p2_6M; · simp only [b0, b1, b2, b3, b4, b5, b6, ↓reduceIte]; omega
                    simp only [b0, b1, b2, b3, b4, b5, b6, Nat.le_trans hx a7, ↓reduceIte]; omega
                  · by_cases a8 : p2 ≤ s1p2_20M
                    · simp only [a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]
                      by_cases b0 : x ≤ s1p2_2M; · simp only [b0, ↓reduceIte]; omega
                      by_cases b1 : x ≤ s1p2_2_17647M; · simp only [b0, b1, ↓reduceIte]; omega
                      by_cases b2 : x ≤ s1p2_3M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                      by_cases b3 : x ≤ s1p2_3_29033M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                      by_cases b4 : x ≤ s1p2_4M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                      by_cases b5 : x ≤ s1p2_4_42858M; · simp only [b0, b1, b2, b3, b4, b5, ↓reduceIte]; omega
                      by_cases b6 : x ≤ s1p2_6M; · simp only [b0, b1, b2, b3, b4, b5, b6, ↓reduceIte]; omega
                      by_cases b7 : x ≤ s1p2_6_72M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, ↓reduceIte]; omega
                      simp only [b0, b1, b2, b3, b4, b5, b6, b7, Nat.le_trans hx a8, ↓reduceIte]; omega
                    · by_cases a9 : p2 ≤ s1p2_21_73913M
                      · simp only [a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                        by_cases b0 : x ≤ s1p2_2M; · simp only [b0, ↓reduceIte]; omega
                        by_cases b1 : x ≤ s1p2_2_17647M; · simp only [b0, b1, ↓reduceIte]; omega
                        by_cases b2 : x ≤ s1p2_3M; · simp only [b0, b1, b2, ↓reduceIte]; omega
                        by_cases b3 : x ≤ s1p2_3_29033M; · simp only [b0, b1, b2, b3, ↓reduceIte]; omega
                        by_cases b4 : x ≤ s1p2_4M; · simp only [b0, b1, b2, b3, b4, ↓reduceIte]; omega
                        by_cases b5 : x ≤ s1p2_4_42858M; · simp only [b0, b1, b2, b3, b4, b5, ↓reduceIte]; omega
                        by_cases b6 : x ≤ s1p2_6M; · simp only [b0, b1, b2, b3, b4, b5, b6, ↓reduceIte]; omega
                        by_cases b7 : x ≤ s1p2_6_72M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, ↓reduceIte]; omega
                        by_cases b8 : x ≤ s1p2_20M; · simp only [b0, b1, b2, b3, b4, b5, b6, b7, b8, ↓reduceIte]; omega
                        simp only [b0, b1, b2, b3, b4, b5, b6, b7, b8, Nat.le_trans hx a9, ↓reduceIte]; omega
                      · simp only [a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                        exact s1Band_le x
  exact step h

private theorem s1_left (p : Nat) (h : 0 < s1Band p) : s1Cutoff (s1Band p - 1) ≤ p := by
  by_cases a0 : p ≤ s1p2_2M
  · simp [s1Band, a0] at h
  · by_cases a1 : p ≤ s1p2_2_17647M
    · simp only [s1Band, s1Cutoff, a0, a1, ↓reduceIte]; omega
    · by_cases a2 : p ≤ s1p2_3M
      · simp only [s1Band, s1Cutoff, a0, a1, a2, ↓reduceIte]; omega
      · by_cases a3 : p ≤ s1p2_3_29033M
        · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, ↓reduceIte]; omega
        · by_cases a4 : p ≤ s1p2_4M
          · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, ↓reduceIte]; omega
          · by_cases a5 : p ≤ s1p2_4_42858M
            · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, ↓reduceIte]; omega
            · by_cases a6 : p ≤ s1p2_6M
              · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]; omega
              · by_cases a7 : p ≤ s1p2_6_72M
                · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]; omega
                · by_cases a8 : p ≤ s1p2_20M
                  · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]; omega
                  · by_cases a9 : p ≤ s1p2_21_73913M
                    · simp only [s1Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      change s1p2_20M ≤ p; omega
                    · simp only [s1Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      change s1p2_21_73913M ≤ p; omega

private theorem s1_right (p : Nat) (h : s1Band p < 10) : p ≤ s1Cutoff (s1Band p) := by
  by_cases a0 : p ≤ s1p2_2M
  · simp only [s1Band, s1Cutoff, a0, ↓reduceIte]
  · by_cases a1 : p ≤ s1p2_2_17647M
    · simp only [s1Band, s1Cutoff, a0, a1, ↓reduceIte]
    · by_cases a2 : p ≤ s1p2_3M
      · simp only [s1Band, s1Cutoff, a0, a1, a2, ↓reduceIte]
      · by_cases a3 : p ≤ s1p2_3_29033M
        · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, ↓reduceIte]
        · by_cases a4 : p ≤ s1p2_4M
          · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, ↓reduceIte]
          · by_cases a5 : p ≤ s1p2_4_42858M
            · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, ↓reduceIte]
            · by_cases a6 : p ≤ s1p2_6M
              · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]
              · by_cases a7 : p ≤ s1p2_6_72M
                · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                · by_cases a8 : p ≤ s1p2_20M
                  · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]
                  · by_cases a9 : p ≤ s1p2_21_73913M
                    · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                    · simp [s1Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9] at h

private theorem s1_b_mono (i : Nat) (hi : i + 1 < 10) : s1Cutoff i ≤ s1Cutoff (i + 1) := by
  match i with
  | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 => decide
  | n + 9 => omega

private theorem s1_b_step (i : Nat) (hi : i + 1 < 10) :
    10 * evalScale1Part2 (s1Cutoff (i + 1)) ≤
      10 * evalScale1Part2 (s1Cutoff i) + 2 * (s1Cutoff (i + 1) - s1Cutoff i) := by
  match i with
  | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 => decide
  | n + 9 => omega

private theorem s1_same {p1 p2 : Nat} (hp : p1 ≤ p2) (heq : s1Band p1 = s1Band p2) :
    10 * evalScale1Part2 p2 ≤ 10 * evalScale1Part2 p1 + 2 * (p2 - p1) + 1000 := by
  by_cases a0 : p2 ≤ s1p2_2M
  · have b0 : p1 ≤ s1p2_2M := Nat.le_trans hp a0
    simp only [evalScale1Part2, a0, b0, ↓reduceIte]
    exact lipLe_flat_same 3 20000 2 10 p1 p2 (by decide) hp (by decide)
  · by_cases a1 : p2 ≤ s1p2_2_17647M
    · have : s1Band p2 = 1 := by simp [s1Band, a0, a1]
      rw [this] at heq
      have b0 : ¬ p1 ≤ s1p2_2M := by intro h; simp [s1Band, h] at heq
      have b1 : p1 ≤ s1p2_2_17647M := Nat.le_trans hp a1
      simp only [evalScale1Part2, a0, a1, b0, b1, ↓reduceIte]
      have h := lipLe_relief_same 3000000 s1p2_2M 1 500 2 10 p1 p2 (by decide) (by omega) hp (by decide)
      simpa only [Nat.mul_one] using h
    · by_cases a2 : p2 ≤ s1p2_3M
      · have : s1Band p2 = 2 := by simp [s1Band, a0, a1, a2]
        rw [this] at heq
        have b0 : ¬ p1 ≤ s1p2_2M := by intro h; simp [s1Band, h] at heq
        have b1 : ¬ p1 ≤ s1p2_2_17647M := by intro h; simp [s1Band, b0, h] at heq
        have b2 : p1 ≤ s1p2_3M := Nat.le_trans hp a2
        simp only [evalScale1Part2, a0, a1, a2, b0, b1, b2, ↓reduceIte]
        exact lipLe_flat_same 3 10000 2 10 p1 p2 (by decide) hp (by decide)
      · by_cases a3 : p2 ≤ s1p2_3_29033M
        · have : s1Band p2 = 3 := by simp [s1Band, a0, a1, a2, a3]
          rw [this] at heq
          have b0 : ¬ p1 ≤ s1p2_2M := by intro h; simp [s1Band, h] at heq
          have b1 : ¬ p1 ≤ s1p2_2_17647M := by intro h; simp [s1Band, b0, h] at heq
          have b2 : ¬ p1 ≤ s1p2_3M := by intro h; simp [s1Band, b0, b1, h] at heq
          have b3 : p1 ≤ s1p2_3_29033M := Nat.le_trans hp a3
          simp only [evalScale1Part2, a0, a1, a2, a3, b0, b1, b2, b3, ↓reduceIte]
          have h := lipLe_relief_same 9000000 s1p2_3M 1 500 2 10 p1 p2 (by decide) (by omega) hp (by decide)
          simpa only [Nat.mul_one] using h
        · by_cases a4 : p2 ≤ s1p2_4M
          · have : s1Band p2 = 4 := by simp [s1Band, a0, a1, a2, a3, a4]
            rw [this] at heq
            have b0 : ¬ p1 ≤ s1p2_2M := by intro h; simp [s1Band, h] at heq
            have b1 : ¬ p1 ≤ s1p2_2_17647M := by intro h; simp [s1Band, b0, h] at heq
            have b2 : ¬ p1 ≤ s1p2_3M := by intro h; simp [s1Band, b0, b1, h] at heq
            have b3 : ¬ p1 ≤ s1p2_3_29033M := by intro h; simp [s1Band, b0, b1, b2, h] at heq
            have b4 : p1 ≤ s1p2_4M := Nat.le_trans hp a4
            simp only [evalScale1Part2, a0, a1, a2, a3, a4, b0, b1, b2, b3, b4, ↓reduceIte]
            exact lipLe_flat_same 9 20000 2 10 p1 p2 (by decide) hp (by decide)
          · by_cases a5 : p2 ≤ s1p2_4_42858M
            · have : s1Band p2 = 5 := by simp [s1Band, a0, a1, a2, a3, a4, a5]
              rw [this] at heq
              have b0 : ¬ p1 ≤ s1p2_2M := by intro h; simp [s1Band, h] at heq
              have b1 : ¬ p1 ≤ s1p2_2_17647M := by intro h; simp [s1Band, b0, h] at heq
              have b2 : ¬ p1 ≤ s1p2_3M := by intro h; simp [s1Band, b0, b1, h] at heq
              have b3 : ¬ p1 ≤ s1p2_3_29033M := by intro h; simp [s1Band, b0, b1, b2, h] at heq
              have b4 : ¬ p1 ≤ s1p2_4M := by intro h; simp [s1Band, b0, b1, b2, b3, h] at heq
              have b5 : p1 ≤ s1p2_4_42858M := Nat.le_trans hp a5
              simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, b0, b1, b2, b3, b4, b5, ↓reduceIte]
              have h := lipLe_relief_same 18000000 s1p2_4M 1 500 2 10 p1 p2 (by decide) (by omega) hp (by decide)
              simpa only [Nat.mul_one] using h
            · by_cases a6 : p2 ≤ s1p2_6M
              · have : s1Band p2 = 6 := by simp [s1Band, a0, a1, a2, a3, a4, a5, a6]
                rw [this] at heq
                have b0 : ¬ p1 ≤ s1p2_2M := by intro h; simp [s1Band, h] at heq
                have b1 : ¬ p1 ≤ s1p2_2_17647M := by intro h; simp [s1Band, b0, h] at heq
                have b2 : ¬ p1 ≤ s1p2_3M := by intro h; simp [s1Band, b0, b1, h] at heq
                have b3 : ¬ p1 ≤ s1p2_3_29033M := by intro h; simp [s1Band, b0, b1, b2, h] at heq
                have b4 : ¬ p1 ≤ s1p2_4M := by intro h; simp [s1Band, b0, b1, b2, b3, h] at heq
                have b5 : ¬ p1 ≤ s1p2_4_42858M := by intro h; simp [s1Band, b0, b1, b2, b3, b4, h] at heq
                have b6 : p1 ≤ s1p2_6M := Nat.le_trans hp a6
                simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, a6, b0, b1, b2, b3, b4, b5, b6, ↓reduceIte]
                exact lipLe_flat_same 3 5000 2 10 p1 p2 (by decide) hp (by decide)
              · by_cases a7 : p2 ≤ s1p2_6_72M
                · have : s1Band p2 = 7 := by simp [s1Band, a0, a1, a2, a3, a4, a5, a6, a7]
                  rw [this] at heq
                  have b0 : ¬ p1 ≤ s1p2_2M := by intro h; simp [s1Band, h] at heq
                  have b1 : ¬ p1 ≤ s1p2_2_17647M := by intro h; simp [s1Band, b0, h] at heq
                  have b2 : ¬ p1 ≤ s1p2_3M := by intro h; simp [s1Band, b0, b1, h] at heq
                  have b3 : ¬ p1 ≤ s1p2_3_29033M := by intro h; simp [s1Band, b0, b1, b2, h] at heq
                  have b4 : ¬ p1 ≤ s1p2_4M := by intro h; simp [s1Band, b0, b1, b2, b3, h] at heq
                  have b5 : ¬ p1 ≤ s1p2_4_42858M := by intro h; simp [s1Band, b0, b1, b2, b3, b4, h] at heq
                  have b6 : ¬ p1 ≤ s1p2_6M := by intro h; simp [s1Band, b0, b1, b2, b3, b4, b5, h] at heq
                  have b7 : p1 ≤ s1p2_6_72M := Nat.le_trans hp a7
                  simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, a6, a7, b0, b1, b2, b3, b4, b5, b6, b7, ↓reduceIte]
                  have h := lipLe_relief_same 36000000 s1p2_6M 1 500 2 10 p1 p2 (by decide) (by omega) hp (by decide)
                  simpa only [Nat.mul_one] using h
                · by_cases a8 : p2 ≤ s1p2_20M
                  · have : s1Band p2 = 8 := by simp [s1Band, a0, a1, a2, a3, a4, a5, a6, a7, a8]
                    rw [this] at heq
                    have b0 : ¬ p1 ≤ s1p2_2M := by intro h; simp [s1Band, h] at heq
                    have b1 : ¬ p1 ≤ s1p2_2_17647M := by intro h; simp [s1Band, b0, h] at heq
                    have b2 : ¬ p1 ≤ s1p2_3M := by intro h; simp [s1Band, b0, b1, h] at heq
                    have b3 : ¬ p1 ≤ s1p2_3_29033M := by intro h; simp [s1Band, b0, b1, b2, h] at heq
                    have b4 : ¬ p1 ≤ s1p2_4M := by intro h; simp [s1Band, b0, b1, b2, b3, h] at heq
                    have b5 : ¬ p1 ≤ s1p2_4_42858M := by intro h; simp [s1Band, b0, b1, b2, b3, b4, h] at heq
                    have b6 : ¬ p1 ≤ s1p2_6M := by intro h; simp [s1Band, b0, b1, b2, b3, b4, b5, h] at heq
                    have b7 : ¬ p1 ≤ s1p2_6_72M := by intro h; simp [s1Band, b0, b1, b2, b3, b4, b5, b6, h] at heq
                    have b8 : p1 ≤ s1p2_20M := Nat.le_trans hp a8
                    simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, a6, a7, a8, b0, b1, b2, b3, b4, b5, b6, b7, b8, ↓reduceIte]
                    exact lipLe_flat_same 3 4000 2 10 p1 p2 (by decide) hp (by decide)
                  · by_cases a9 : p2 ≤ s1p2_21_73913M
                    · have : s1Band p2 = 9 := by simp [s1Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9]
                      rw [this] at heq
                      have b0 : ¬ p1 ≤ s1p2_2M := by intro h; simp [s1Band, h] at heq
                      have b1 : ¬ p1 ≤ s1p2_2_17647M := by intro h; simp [s1Band, b0, h] at heq
                      have b2 : ¬ p1 ≤ s1p2_3M := by intro h; simp [s1Band, b0, b1, h] at heq
                      have b3 : ¬ p1 ≤ s1p2_3_29033M := by intro h; simp [s1Band, b0, b1, b2, h] at heq
                      have b4 : ¬ p1 ≤ s1p2_4M := by intro h; simp [s1Band, b0, b1, b2, b3, h] at heq
                      have b5 : ¬ p1 ≤ s1p2_4_42858M := by intro h; simp [s1Band, b0, b1, b2, b3, b4, h] at heq
                      have b6 : ¬ p1 ≤ s1p2_6M := by intro h; simp [s1Band, b0, b1, b2, b3, b4, b5, h] at heq
                      have b7 : ¬ p1 ≤ s1p2_6_72M := by intro h; simp [s1Band, b0, b1, b2, b3, b4, b5, b6, h] at heq
                      have b8 : ¬ p1 ≤ s1p2_20M := by intro h; simp [s1Band, b0, b1, b2, b3, b4, b5, b6, b7, h] at heq
                      have b9 : p1 ≤ s1p2_21_73913M := Nat.le_trans hp a9
                      simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, ↓reduceIte]
                      have h := lipLe_relief_same 150000000 s1p2_20M 1 500 2 10 p1 p2 (by decide) (by omega) hp (by decide)
                      simpa only [Nat.mul_one] using h
                    · have : s1Band p2 = 10 := by simp [s1Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9]
                      rw [this] at heq
                      have b0 : ¬ p1 ≤ s1p2_2M := by intro h; simp [s1Band, h] at heq
                      have b1 : ¬ p1 ≤ s1p2_2_17647M := by intro h; simp [s1Band, b0, h] at heq
                      have b2 : ¬ p1 ≤ s1p2_3M := by intro h; simp [s1Band, b0, b1, h] at heq
                      have b3 : ¬ p1 ≤ s1p2_3_29033M := by intro h; simp [s1Band, b0, b1, b2, h] at heq
                      have b4 : ¬ p1 ≤ s1p2_4M := by intro h; simp [s1Band, b0, b1, b2, b3, h] at heq
                      have b5 : ¬ p1 ≤ s1p2_4_42858M := by intro h; simp [s1Band, b0, b1, b2, b3, b4, h] at heq
                      have b6 : ¬ p1 ≤ s1p2_6M := by intro h; simp [s1Band, b0, b1, b2, b3, b4, b5, h] at heq
                      have b7 : ¬ p1 ≤ s1p2_6_72M := by intro h; simp [s1Band, b0, b1, b2, b3, b4, b5, b6, h] at heq
                      have b8 : ¬ p1 ≤ s1p2_20M := by intro h; simp [s1Band, b0, b1, b2, b3, b4, b5, b6, b7, h] at heq
                      have b9 : ¬ p1 ≤ s1p2_21_73913M := by intro h; simp [s1Band, b0, b1, b2, b3, b4, b5, b6, b7, b8, h] at heq
                      simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, ↓reduceIte]
                      exact lipLe_flat_same 17 20000 2 10 p1 p2 (by decide) hp (by decide)

private theorem s1_to_right (p : Nat) (h : s1Band p < 10) :
    10 * evalScale1Part2 (s1Cutoff (s1Band p)) ≤
      10 * evalScale1Part2 p + 2 * (s1Cutoff (s1Band p) - p) := by
  by_cases a0 : p ≤ s1p2_2M
  · simp only [s1Band, s1Cutoff, a0, ↓reduceIte]
    rw [show evalScale1Part2 s1p2_2M = 3000000 by decide]
    have h' := lipExact_flat_to_right 3 20000 2 10 p s1p2_2M 3000000
      (by decide) a0 (by decide) (by decide)
    simp only [evalScale1Part2, a0, ↓reduceIte]; exact h'
  · by_cases a1 : p ≤ s1p2_2_17647M
    · simp only [s1Band, s1Cutoff, a0, a1, ↓reduceIte]
      rw [show evalScale1Part2 s1p2_2_17647M = 6529400 by decide]
      have h' := lipExact_relief_to_right 3000000 s1p2_2M 1 500 2 10 p s1p2_2_17647M 6529400
        (by decide) (by omega) a1 (by decide) (by decide) (by decide)
      simp only [evalScale1Part2, a0, a1, ↓reduceIte]
      simpa only [Nat.mul_one] using h'
    · by_cases a2 : p ≤ s1p2_3M
      · simp only [s1Band, s1Cutoff, a0, a1, a2, ↓reduceIte]
        rw [show evalScale1Part2 s1p2_3M = 9000000 by decide]
        have h' := lipExact_flat_to_right 3 10000 2 10 p s1p2_3M 9000000
          (by decide) a2 (by decide) (by decide)
        simp only [evalScale1Part2, a0, a1, a2, ↓reduceIte]; exact h'
      · by_cases a3 : p ≤ s1p2_3_29033M
        · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, ↓reduceIte]
          rw [show evalScale1Part2 s1p2_3_29033M = 14806600 by decide]
          have h' := lipExact_relief_to_right 9000000 s1p2_3M 1 500 2 10 p s1p2_3_29033M 14806600
            (by decide) (by omega) a3 (by decide) (by decide) (by decide)
          simp only [evalScale1Part2, a0, a1, a2, a3, ↓reduceIte]
          simpa only [Nat.mul_one] using h'
        · by_cases a4 : p ≤ s1p2_4M
          · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, ↓reduceIte]
            rw [show evalScale1Part2 s1p2_4M = 18000000 by decide]
            have h' := lipExact_flat_to_right 9 20000 2 10 p s1p2_4M 18000000
              (by decide) a4 (by decide) (by decide)
            simp only [evalScale1Part2, a0, a1, a2, a3, a4, ↓reduceIte]; exact h'
          · by_cases a5 : p ≤ s1p2_4_42858M
            · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, ↓reduceIte]
              rw [show evalScale1Part2 s1p2_4_42858M = 26571600 by decide]
              have h' := lipExact_relief_to_right 18000000 s1p2_4M 1 500 2 10 p s1p2_4_42858M 26571600
                (by decide) (by omega) a5 (by decide) (by decide) (by decide)
              simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, ↓reduceIte]
              simpa only [Nat.mul_one] using h'
            · by_cases a6 : p ≤ s1p2_6M
              · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]
                rw [show evalScale1Part2 s1p2_6M = 36000000 by decide]
                have h' := lipExact_flat_to_right 3 5000 2 10 p s1p2_6M 36000000
                  (by decide) a6 (by decide) (by decide)
                simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]; exact h'
              · by_cases a7 : p ≤ s1p2_6_72M
                · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                  rw [show evalScale1Part2 s1p2_6_72M = 50400000 by decide]
                  have h' := lipExact_relief_to_right 36000000 s1p2_6M 1 500 2 10 p s1p2_6_72M 50400000
                    (by decide) (by omega) a7 (by decide) (by decide) (by decide)
                  simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                  simpa only [Nat.mul_one] using h'
                · by_cases a8 : p ≤ s1p2_20M
                  · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]
                    rw [show evalScale1Part2 s1p2_20M = 150000000 by decide]
                    have h' := lipExact_flat_to_right 3 4000 2 10 p s1p2_20M 150000000
                      (by decide) a8 (by decide) (by decide)
                    simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]; exact h'
                  · by_cases a9 : p ≤ s1p2_21_73913M
                    · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      rw [show evalScale1Part2 s1p2_21_73913M = 184782600 by decide]
                      have h' := lipExact_relief_to_right 150000000 s1p2_20M 1 500 2 10 p s1p2_21_73913M 184782600
                        (by decide) (by omega) a9 (by decide) (by decide) (by decide)
                      simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      simpa only [Nat.mul_one] using h'
                    · simp [s1Band, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9] at h

private theorem s1_from_left (p : Nat) (h : 0 < s1Band p) :
    10 * evalScale1Part2 p ≤
      10 * evalScale1Part2 (s1Cutoff (s1Band p - 1)) +
        2 * (p - s1Cutoff (s1Band p - 1)) + 1000 := by
  by_cases a0 : p ≤ s1p2_2M
  · simp [s1Band, a0] at h
  · by_cases a1 : p ≤ s1p2_2_17647M
    · simp only [s1Band, s1Cutoff, a0, a1, ↓reduceIte]
      rw [show evalScale1Part2 s1p2_2M = 3000000 by decide]
      simp only [evalScale1Part2, a0, a1, ↓reduceIte]
      simpa only [Nat.mul_one] using lipLe_relief_from_left 3000000 1 500 2 10 s1p2_2M p (by decide) (by decide)
    · by_cases a2 : p ≤ s1p2_3M
      · simp only [s1Band, s1Cutoff, a0, a1, a2, ↓reduceIte]
        have h' := lipLe_flat_from_left_jump 3 10000 2 10 s1p2_2_17647M (evalScale1Part2 s1p2_2_17647M) p 100
          (by decide) (by omega) (by decide) (by decide) (by decide)
        simp only [evalScale1Part2, a0, a1, a2, ↓reduceIte]; exact h'
      · by_cases a3 : p ≤ s1p2_3_29033M
        · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, ↓reduceIte]
          rw [show evalScale1Part2 s1p2_3M = 9000000 by decide]
          simp only [evalScale1Part2, a0, a1, a2, a3, ↓reduceIte]
          simpa only [Nat.mul_one] using lipLe_relief_from_left 9000000 1 500 2 10 s1p2_3M p (by decide) (by decide)
        · by_cases a4 : p ≤ s1p2_4M
          · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, ↓reduceIte]
            have h' := lipLe_flat_from_left_jump 9 20000 2 10 s1p2_3_29033M (evalScale1Part2 s1p2_3_29033M) p 0
              (by decide) (by omega) (by decide) (by decide) (by decide)
            simp only [evalScale1Part2, a0, a1, a2, a3, a4, ↓reduceIte]; exact h'
          · by_cases a5 : p ≤ s1p2_4_42858M
            · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, ↓reduceIte]
              rw [show evalScale1Part2 s1p2_4M = 18000000 by decide]
              simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, ↓reduceIte]
              simpa only [Nat.mul_one] using lipLe_relief_from_left 18000000 1 500 2 10 s1p2_4M p (by decide) (by decide)
            · by_cases a6 : p ≤ s1p2_6M
              · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]
                have h' := lipLe_flat_from_left_jump 3 5000 2 10 s1p2_4_42858M (evalScale1Part2 s1p2_4_42858M) p 0
                  (by decide) (by omega) (by decide) (by decide) (by decide)
                simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, a6, ↓reduceIte]; exact h'
              · by_cases a7 : p ≤ s1p2_6_72M
                · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                  rw [show evalScale1Part2 s1p2_6M = 36000000 by decide]
                  simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, a6, a7, ↓reduceIte]
                  simpa only [Nat.mul_one] using lipLe_relief_from_left 36000000 1 500 2 10 s1p2_6M p (by decide) (by decide)
                · by_cases a8 : p ≤ s1p2_20M
                  · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]
                    have h' := lipLe_flat_from_left_jump 3 4000 2 10 s1p2_6_72M (evalScale1Part2 s1p2_6_72M) p 0
                      (by decide) (by omega) (by decide) (by decide) (by decide)
                    simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, a6, a7, a8, ↓reduceIte]; exact h'
                  · by_cases a9 : p ≤ s1p2_21_73913M
                    · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      rw [show evalScale1Part2 s1p2_20M = 150000000 by decide]
                      simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      simpa only [Nat.mul_one] using lipLe_relief_from_left 150000000 1 500 2 10 s1p2_20M p (by decide) (by decide)
                    · simp only [s1Band, s1Cutoff, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]
                      have h' := lipLe_flat_from_left_jump 17 20000 2 10 s1p2_21_73913M (evalScale1Part2 s1p2_21_73913M) p 100
                        (by decide) (by omega) (by decide) (by decide) (by decide)
                      simp only [evalScale1Part2, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, ↓reduceIte]; exact h'

/--
  Cap. 117 historical Part 2 of Scale 1 global piecewise Lipschitz bound:
  across any `p1 ≤ p2`, duty increases by at most the peak 20% marginal-relief slope
  plus HK$1 (`100` cents) ceiling rounding.
-/
theorem scale1Part2_lipschitz_20pct {p1 p2 : Nat} (h : p1 ≤ p2) :
    10 * (evalScale1Part2 p2 - evalScale1Part2 p1) ≤ 2 * (p2 - p1) + 1000 := by
  have hL := piecewise_lipschitz 2 10 evalScale1Part2 s1Cutoff s1Band 10
    s1Band_le s1Band_mono s1_left s1_right s1_b_mono s1_b_step s1_same s1_to_right s1_from_left h
  omega

/--
  Historical Part 2 of Scale 1 never drops by more than HK$1 (`100` cents) across any `p1 ≤ p2`,
  capturing the two rounding anomalies at HK$3,290,330 and HK$4,428,580.
-/
theorem scale1Part2_bounded_drop_1hkd {p1 p2 : Nat} (h : p1 ≤ p2) :
    evalScale1Part2 p1 - evalScale1Part2 p2 ≤ 100 := by
  have hm := scale1Part2_monotone h
  omega

/-- Every 1-cent increase in consideration moves historical Scale 1 Part 2 duty by at most HK$1 either way. -/
theorem scale1Part2_one_cent_jump_le_hk1 (p : Nat) :
    evalScale1Part2 (p + 1) - evalScale1Part2 p ≤ 100 ∧
      evalScale1Part2 p - evalScale1Part2 (p + 1) ≤ 100 := by
  have hu := scale1Part2_lipschitz_20pct (Nat.le_add_right p 1)
  have hd := scale1Part2_bounded_drop_1hkd (Nat.le_add_right p 1)
  omega

end HKRules.Invariants.Continuity
