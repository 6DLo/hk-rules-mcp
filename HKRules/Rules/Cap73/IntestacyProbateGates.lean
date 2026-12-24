/-
  HKRules.Rules.Cap73.IntestacyProbateGates
  Clean-room formalization of both modes of `hk_intestacy_probate_eval` in
  `hk_rules_mcp/rules/cap73_intestacy_probate_gates.py` (issue #298):

  - `distribution`: Cap. 73 ss. 4-5 intestate distribution waterfall
    - Spouse statutory legacy: HK$500,000 (with issue, s. 4(3)) vs HK$1,000,000
      (with parents or whole-blood siblings / their issue, s. 4(4)).
    - No issue, parents, or whole-blood siblings: spouse takes entire estate (s. 4(2)).
    - Priority order without spouse (s. 4(5)-(9)): issue, parents, whole-blood
      siblings, half-blood siblings, grandparents, whole-blood uncles/aunts,
      half-blood uncles/aunts, government (bona vacantia).
    - Per-stirpes statutory trusts (s. 5(1)(a)) and hotchpot lifetime gifts (s. 5(1)(c)).
    - Exact whole-cent rounding convention (floor each share, allocate remainder
      cents one each to fractional shares in output order).
    - Tier 1 step-down honesty when a share has not vested (minor/unmarried) or
      when a child's lifetime gift exceeds an equal share (over-advanced hotchpot).
  - `small_estate`: Cap. 10 ss. 15 and 60K small-estate probate gates
    - Confirmation notice (s. 60K): death >= 2006-02-11, money only, value <= HK$50,000,
      did not hold property for others.
    - Summary administration (s. 15): value <= HK$150,000 (no money-only or date gate).

  Pure Lean 4.36.0 (zero Mathlib, exact integer arithmetic, zero unproven declarations).
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Kernel.Money

namespace HKRules.Rules.Cap73.IntestacyProbateGates

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Kernel.Money

/-! ## Statutory Parameters & Input Guards -/

def ruleIdDistribution : String := "cap73.intestate_distribution"
def ruleIdSmallEstate : String := "cap10.small_estate"

def verifiedFromDate : YMD := { year := 1997, month := 6, day := 30 }
def confirmationNoticeFromDate : YMD := { year := 2006, month := 2, day := 11 }

def netSumWithIssueCents : Cents := hkd 500000
def netSumWithoutIssueCents : Cents := hkd 1000000
def confirmationNoticeMaxCents : Cents := hkd 50000
def summaryAdministrationMaxCents : Cents := hkd 150000

def maxCents : Nat := 1000000000000000
def maxRelativeId : Nat := 1000000
def maxRelatives : Nat := 200
def maxGenerations : Nat := 10

def distributionLeanTheorems : List String := [
  "HKRules.Rules.Cap73.IntestacyProbateGates.spouse_only_takes_whole_estate",
  "HKRules.Rules.Cap73.IntestacyProbateGates.spouse_legacy_priority_values",
  "HKRules.Rules.Cap73.IntestacyProbateGates.spouse_total_exact_formula",
  "HKRules.Rules.Cap73.IntestacyProbateGates.spouse_takes_all_within_chattels_and_legacy",
  "HKRules.Rules.Cap73.IntestacyProbateGates.spouse_total_monotone_in_estate",
  "HKRules.Rules.Cap73.IntestacyProbateGates.spouse_total_monotone_in_chattels",
  "HKRules.Rules.Cap73.IntestacyProbateGates.spouse_without_issue_ge_with_issue",
  "HKRules.Rules.Cap73.IntestacyProbateGates.roundShares_sum_eq_total",
  "HKRules.Rules.Cap73.IntestacyProbateGates.hotchpot_exact_fund_conservation",
  "HKRules.Rules.Cap73.IntestacyProbateGates.divide_exact_share_conservation",
  "HKRules.Rules.Cap73.IntestacyProbateGates.beneficiary_group_priority_order",
  "HKRules.Rules.Cap73.IntestacyProbateGates.distribution_tier_honesty_iff_no_notes"
]

def smallEstateLeanTheorems : List String := [
  "HKRules.Rules.Cap73.IntestacyProbateGates.small_estate_confirmation_notice_iff",
  "HKRules.Rules.Cap73.IntestacyProbateGates.small_estate_barred_by_empty_iff",
  "HKRules.Rules.Cap73.IntestacyProbateGates.small_estate_summary_admin_iff",
  "HKRules.Rules.Cap73.IntestacyProbateGates.small_estate_confirmation_implies_summary",
  "HKRules.Rules.Cap73.IntestacyProbateGates.small_estate_gates_antitone_in_value"
]

/-! ## Exact Unreduced Rational Shares & Whole-Cent Rounding -/

/-- Exact rational cent amount `(numerator, denominator)` with `denominator > 0`. -/
abbrev Share := Nat × Nat

/-- Rational sum of two unreduced shares. -/
def shareAdd (a b : Share) : Share :=
  (a.1 * b.2 + b.1 * a.2, a.2 * b.2)

/-- Cross-multiplied rational equality. -/
def ShareEq (a b : Share) : Prop :=
  a.1 * b.2 = b.1 * a.2

/-- Exact sum of a list of shares as an unreduced `(num, den)`. -/
def shareSum : List Share → Share
  | [] => (0, 1)
  | s :: ss => shareAdd s (shareSum ss)

/-- Number of shares that are not exact whole cents. -/
def nonIntCount : List Share → Nat
  | [] => 0
  | s :: ss => (if s.1 % s.2 != 0 then 1 else 0) + nonIntCount ss

/-- Allocate `left` leftover cents, one each, to entries whose exact share has a non-zero remainder. -/
def distributeLeftover : Nat → List Share → List Nat → List Nat
  | _, [], _ => []
  | _, _, [] => []
  | left, p :: ps, a :: as =>
    if left > 0 && p.1 % p.2 != 0 then
      (a + 1) :: distributeLeftover (left - 1) ps as
    else
      a :: distributeLeftover left ps as

/-- Round each share down to a whole cent, then give leftover cents one each in list order. -/
def roundShares (total : Nat) (parts : List Share) : List Nat :=
  let floors := parts.map (fun p => p.1 / p.2)
  let left := total - floors.sum
  distributeLeftover left parts floors

theorem distributeLeftover_sum (left : Nat) (parts : List Share) (floors : List Nat)
    (hLen : parts.length = floors.length) :
    (distributeLeftover left parts floors).sum = floors.sum + min left (nonIntCount parts) := by
  induction parts generalizing left floors with
  | nil =>
    cases floors with
    | nil => simp [distributeLeftover, nonIntCount]
    | cons _ _ => simp at hLen
  | cons p ps ih =>
    cases floors with
    | nil => simp at hLen
    | cons a as =>
      have hTail : ps.length = as.length := by simpa using hLen
      simp only [distributeLeftover, nonIntCount, List.sum_cons]
      by_cases hRem : p.1 % p.2 != 0
      · by_cases hPos : left > 0
        · have hCond : (left > 0 && p.1 % p.2 != 0) = true := by
            simp [hPos, hRem]
          rw [hCond]
          simp only [↓reduceIte, List.sum_cons, hRem]
          have hIh := ih (left - 1) as hTail
          rw [hIh]
          omega
        · have hCond : (left > 0 && p.1 % p.2 != 0) = false := by
            simp [hPos]
          rw [hCond]
          simp only [Bool.false_eq_true, ↓reduceIte, List.sum_cons, hRem]
          have hIh := ih left as hTail
          rw [hIh]
          omega
      · have hCond : (left > 0 && p.1 % p.2 != 0) = false := by
          simp [hRem]
        rw [hCond]
        simp only [Bool.false_eq_true, ↓reduceIte, List.sum_cons, hRem]
        have hIh := ih left as hTail
        rw [hIh]
        omega

/-- Exact cent conservation: when the sum of floors brackets `total` within `nonIntCount`,
    `roundShares` conserves `total` to the exact cent. -/
theorem roundShares_sum_eq_total (total : Nat) (parts : List Share)
    (hLo : (parts.map (fun p => p.1 / p.2)).sum ≤ total)
    (hHi : total ≤ (parts.map (fun p => p.1 / p.2)).sum + nonIntCount parts) :
    (roundShares total parts).sum = total := by
  unfold roundShares
  have hLen : parts.length = (parts.map (fun p => p.1 / p.2)).length := by simp
  rw [distributeLeftover_sum (total - (parts.map (fun p => p.1 / p.2)).sum) parts _ hLen]
  omega

theorem roundShares_length (total : Nat) (parts : List Share) :
    (roundShares total parts).length = parts.length := by
  unfold roundShares
  have hDist : ∀ (l : Nat) (ps : List Share) (fs : List Nat),
      ps.length = fs.length → (distributeLeftover l ps fs).length = ps.length := by
    intro l ps fs
    induction ps generalizing l fs with
    | nil =>
      intro h; cases fs <;> simp [distributeLeftover] at *
    | cons p ps ih =>
      intro h; cases fs with
      | nil => simp at h
      | cons f fs =>
        simp only [distributeLeftover]
        split <;> simp [ih _ fs (by simpa using h)]
  exact hDist _ _ _ (by simp)

/-! ## Hotchpot & Per-Stirpes Exact Conservation Theorems -/

/-- Exact rational sum of unreduced shares equals `target` when `shareSum` is cross-multiplied. -/
theorem shareAdd_eq_scale (n1 n2 d : Nat) :
    ShareEq (shareAdd (n1, d) (n2, d)) (n1 + n2, d) := by
  unfold ShareEq shareAdd
  dsimp
  calc
    (n1 * d + n2 * d) * d = (n1 + n2) * d * d := by rw [← Nat.add_mul]
    _ = (n1 + n2) * (d * d) := Nat.mul_assoc _ _ _

/-- Helper: exact sum of `(total - g * parts, parts)` over a list of gifts `gs` (all `g * parts ≤ total`)
    equals `(gs.length * total - gs.sum * parts, parts)`. -/
def hotchpotShares (total parts : Nat) (gs : List Nat) : List Share :=
  gs.map (fun g => (total - g * parts, parts))

theorem shareSum_same_den_num (ns : List Nat) (d : Nat) (_hd : d > 0) :
    ShareEq (shareSum (ns.map (fun n => (n, d)))) (ns.sum, d) := by
  induction ns with
  | nil =>
    simp [shareSum, ShareEq]
  | cons n ns ih =>
    simp only [List.map_cons, shareSum, List.sum_cons, ShareEq, shareAdd] at ih ⊢
    calc
      (n * (shareSum (ns.map (fun n => (n, d)))).2 + (shareSum (ns.map (fun n => (n, d)))).1 * d) * d
          = n * (shareSum (ns.map (fun n => (n, d)))).2 * d +
              (shareSum (ns.map (fun n => (n, d)))).1 * d * d := Nat.add_mul _ _ _
      _ = n * (d * (shareSum (ns.map (fun n => (n, d)))).2) +
              (ns.sum * (shareSum (ns.map (fun n => (n, d)))).2) * d := by
            rw [ih]
            congr 1
            rw [Nat.mul_assoc, Nat.mul_comm (shareSum (ns.map (fun n => (n, d)))).2 d]
      _ = n * (d * (shareSum (ns.map (fun n => (n, d)))).2) +
              ns.sum * (d * (shareSum (ns.map (fun n => (n, d)))).2) := by
            congr 1
            rw [Nat.mul_assoc, Nat.mul_comm (shareSum (ns.map (fun n => (n, d)))).2 d]
      _ = (n + ns.sum) * (d * (shareSum (ns.map (fun n => (n, d)))).2) := (Nat.add_mul _ _ _).symm

/-- Helper: sum of `(total - g * parts)` over `gs` when each `g * parts ≤ total`. -/
private theorem hotchpot_num_sum (total parts : Nat) (xs : List Nat)
    (hB : ∀ g ∈ xs, g * parts ≤ total) :
    (xs.map (fun g => total - g * parts)).sum = xs.length * total - xs.sum * parts ∧
      xs.sum * parts ≤ xs.length * total := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    have hx : x * parts ≤ total := hB x (by simp)
    have ⟨hRest, hBound⟩ := ih (fun y hy => hB y (by simp [hy]))
    simp only [List.map_cons, List.sum_cons, List.length_cons]
    rw [hRest, Nat.add_mul, Nat.add_mul]
    simp only [Nat.one_mul]
    exact ⟨by omega, by omega⟩

/-- Exact hotchpot fund conservation (Cap. 73 s. 5(1)(c)): for any non-empty counted set of
    children whose lifetime gifts `gs` each do not exceed the equal share `(fund.1 + fund.2 * gs.sum) / (fund.2 * gs.length)`,
    the exact shares `(total - g * parts) / parts` sum strictly back to `fund`. -/
theorem hotchpot_exact_fund_conservation (fund : Share) (gs : List Nat)
    (hNonEmpty : gs.length > 0) (hDen : fund.2 > 0)
    (hBounded : ∀ g ∈ gs, g * (fund.2 * gs.length) ≤ fund.1 + fund.2 * gs.sum) :
    let parts := fund.2 * gs.length
    let total := fund.1 + fund.2 * gs.sum
    ShareEq (shareSum (hotchpotShares total parts gs)) fund := by
  intro parts total
  have hPartsPos : parts > 0 := Nat.mul_pos hDen hNonEmpty
  have hEq : hotchpotShares total parts gs =
      (gs.map (fun g => total - g * parts)).map (fun n => (n, parts)) := by
    simp [hotchpotShares, List.map_map, Function.comp]
  rw [hEq]
  have hSame := shareSum_same_den_num (gs.map (fun g => total - g * parts)) parts hPartsPos
  have hSumEq := (hotchpot_num_sum total parts gs hBounded).1
  have hPartsMul : (gs.map (fun g => total - g * parts)).sum = fund.1 * gs.length := by
    rw [hSumEq]
    have h1 : gs.length * total = fund.1 * gs.length + gs.sum * parts := by
      dsimp [total, parts]
      rw [Nat.mul_add]
      congr 1
      · exact Nat.mul_comm _ _
      · calc
          gs.length * (fund.2 * gs.sum) = (gs.length * fund.2) * gs.sum := (Nat.mul_assoc _ _ _).symm
          _ = gs.sum * (gs.length * fund.2) := Nat.mul_comm _ _
          _ = gs.sum * (fund.2 * gs.length) := by rw [Nat.mul_comm gs.length fund.2]
    omega
  rw [hPartsMul] at hSame
  unfold ShareEq at hSame ⊢
  have hSwap :
      (shareSum ((gs.map (fun g => total - g * parts)).map (fun n => (n, parts)))).1 * fund.2 * gs.length =
      fund.1 * (shareSum ((gs.map (fun g => total - g * parts)).map (fun n => (n, parts)))).2 * gs.length := by
    calc
      (shareSum ((gs.map (fun g => total - g * parts)).map (fun n => (n, parts)))).1 * fund.2 * gs.length
          = (shareSum ((gs.map (fun g => total - g * parts)).map (fun n => (n, parts)))).1 * parts :=
              Nat.mul_assoc _ _ _
      _ = fund.1 * gs.length *
            (shareSum ((gs.map (fun g => total - g * parts)).map (fun n => (n, parts)))).2 := hSame
      _ = fund.1 * (gs.length *
            (shareSum ((gs.map (fun g => total - g * parts)).map (fun n => (n, parts)))).2) :=
              Nat.mul_assoc _ _ _
      _ = fund.1 *
            ((shareSum ((gs.map (fun g => total - g * parts)).map (fun n => (n, parts)))).2 * gs.length) := by
            rw [Nat.mul_comm gs.length _]
      _ = fund.1 *
            (shareSum ((gs.map (fun g => total - g * parts)).map (fun n => (n, parts)))).2 * gs.length :=
              (Nat.mul_assoc _ _ _).symm
  exact Nat.eq_of_mul_eq_mul_right hNonEmpty hSwap

/-- Per-stirpes conservation: splitting a share `s` equally into `k > 0` branch shares
    `(s.1, s.2 * k)` conserves `s` exactly. -/
theorem divide_exact_share_conservation (s : Share) (k : Nat) (hk : k > 0) (hd : s.2 > 0) :
    ShareEq (shareSum (List.replicate k (s.1, s.2 * k))) s := by
  have hDenPos : s.2 * k > 0 := Nat.mul_pos hd hk
  have hMap : List.replicate k (s.1, s.2 * k) =
      (List.replicate k s.1).map (fun n => (n, s.2 * k)) := by
    simp [List.map_replicate]
  rw [hMap]
  have hSame := shareSum_same_den_num (List.replicate k s.1) (s.2 * k) hDenPos
  have hSumRep : (List.replicate k s.1).sum = k * s.1 := by
    induction k with
    | zero => simp
    | succ m ih =>
      simp [List.replicate_succ, List.sum_cons, Nat.succ_mul]
      omega
  rw [hSumRep] at hSame
  unfold ShareEq at hSame ⊢
  have hLeft :
      (shareSum ((List.replicate k s.1).map (fun n => (n, s.2 * k)))).1 * s.2 * k =
      s.1 * (shareSum ((List.replicate k s.1).map (fun n => (n, s.2 * k)))).2 * k := by
    calc
      (shareSum ((List.replicate k s.1).map (fun n => (n, s.2 * k)))).1 * s.2 * k
          = (shareSum ((List.replicate k s.1).map (fun n => (n, s.2 * k)))).1 * (s.2 * k) :=
              Nat.mul_assoc _ _ _
      _ = k * s.1 * (shareSum ((List.replicate k s.1).map (fun n => (n, s.2 * k)))).2 := hSame
      _ = s.1 * k * (shareSum ((List.replicate k s.1).map (fun n => (n, s.2 * k)))).2 := by
            rw [Nat.mul_comm k s.1]
      _ = s.1 * (k * (shareSum ((List.replicate k s.1).map (fun n => (n, s.2 * k)))).2) :=
              Nat.mul_assoc _ _ _
      _ = s.1 * ((shareSum ((List.replicate k s.1).map (fun n => (n, s.2 * k)))).2 * k) := by
            rw [Nat.mul_comm k _]
      _ = s.1 * (shareSum ((List.replicate k s.1).map (fun n => (n, s.2 * k)))).2 * k :=
              (Nat.mul_assoc _ _ _).symm
  exact Nat.eq_of_mul_eq_mul_right hk hLeft

/-! ## Cap. 73 s. 4 Spouse Statutory Legacy & Priority Waterfall -/

inductive Relation where
  | child
  | wholeBloodSibling
  | halfBloodSibling
  | wholeBloodUncleAunt
  | halfBloodUncleAunt
  deriving Repr, DecidableEq

def Relation.all : List Relation := [
  .child, .wholeBloodSibling, .halfBloodSibling, .wholeBloodUncleAunt, .halfBloodUncleAunt
]

def Relation.toSlug : Relation → String
  | .child => "child"
  | .wholeBloodSibling => "whole_blood_sibling"
  | .halfBloodSibling => "half_blood_sibling"
  | .wholeBloodUncleAunt => "whole_blood_uncle_aunt"
  | .halfBloodUncleAunt => "half_blood_uncle_aunt"

inductive Group where
  | issue
  | parents
  | wholeBloodSiblings
  | halfBloodSiblings
  | grandparents
  | wholeBloodUnclesAunts
  | halfBloodUnclesAunts
  | government
  deriving Repr, DecidableEq

def Group.toSlug : Group → String
  | .issue => "issue"
  | .parents => "parents"
  | .wholeBloodSiblings => "whole_blood_siblings"
  | .halfBloodSiblings => "half_blood_siblings"
  | .grandparents => "grandparents"
  | .wholeBloodUnclesAunts => "whole_blood_uncles_aunts"
  | .halfBloodUnclesAunts => "half_blood_uncles_aunts"
  | .government => "government"

/-- Net statutory legacy sum for a surviving spouse sharing with `g`. -/
def spouseNetSumFor (g : Group) : Cents :=
  if g = .issue then netSumWithIssueCents else netSumWithoutIssueCents

/-- Core spouse statutory legacy calculation (Cap. 73 ss. 4(2)-(4)). -/
structure SpouseOutcome where
  totalCents : Cents
  chattelsCents : Cents
  netSumCents : Cents
  balanceShareCents : Cents
  fundNumerator : Cents
  fundDenominator : Nat
  deriving Repr, DecidableEq

def computeSpouseOutcome (estate chattels : Cents) (group? : Option Group) : SpouseOutcome :=
  match group? with
  | none =>
    { totalCents := estate
      chattelsCents := chattels
      netSumCents := 0
      balanceShareCents := estate - chattels
      fundNumerator := 0
      fundDenominator := 1 }
  | some g =>
    let netSum := spouseNetSumFor g
    let legacy := min netSum (estate - chattels)
    let balance := estate - chattels - legacy
    let spouseShare : Share := (estate * 2 - balance, 2)
    let spouseFloor := spouseShare.1 / spouseShare.2
    let spouseRem := spouseShare.1 % spouseShare.2
    let total := if spouseRem != 0 then spouseFloor + 1 else spouseFloor
    { totalCents := total
      chattelsCents := chattels
      netSumCents := legacy
      balanceShareCents := total - chattels - legacy
      fundNumerator := balance
      fundDenominator := 2 }

/-- s. 4(2): without issue, parents, or whole-blood siblings (or their issue),
    the surviving spouse takes the entire residuary estate. -/
theorem spouse_only_takes_whole_estate (estate chattels : Cents) :
    (computeSpouseOutcome estate chattels none).totalCents = estate ∧
      (computeSpouseOutcome estate chattels none).netSumCents = 0 ∧
      (computeSpouseOutcome estate chattels none).fundNumerator = 0 := by
  simp [computeSpouseOutcome]

/-- ss. 4(3)-(4): statutory legacy is HK$500,000 with issue and HK$1,000,000 without issue. -/
theorem spouse_legacy_priority_values (g : Group) :
    (g = .issue → spouseNetSumFor g = 50000000) ∧
      (g ≠ .issue → spouseNetSumFor g = 100000000) ∧
      spouseNetSumFor .issue < spouseNetSumFor .parents := by
  unfold spouseNetSumFor netSumWithIssueCents netSumWithoutIssueCents hkd
  refine ⟨fun h => by simp [h], fun h => by simp [h], by decide⟩

/-- Exact closed form for the spouse's total share when sharing with `g` (since the spouse
    is listed first and receives the odd cent whenever `balance` is odd). -/
theorem spouse_total_exact_formula (estate chattels : Nat) (g : Group) (hCh : chattels ≤ estate) :
    (computeSpouseOutcome estate chattels (some g)).totalCents =
        chattels + min (spouseNetSumFor g) (estate - chattels) +
          (estate - chattels - min (spouseNetSumFor g) (estate - chattels) + 1) / 2 ∧
      (computeSpouseOutcome estate chattels (some g)).netSumCents =
        min (spouseNetSumFor g) (estate - chattels) ∧
      (computeSpouseOutcome estate chattels (some g)).balanceShareCents =
        (estate - chattels - min (spouseNetSumFor g) (estate - chattels) + 1) / 2 := by
  dsimp only [computeSpouseOutcome]
  generalize spouseNetSumFor g = ns
  have hTotal :
      (if (estate * 2 - (estate - chattels - min ns (estate - chattels))) % 2 != 0 then
          (estate * 2 - (estate - chattels - min ns (estate - chattels))) / 2 + 1
       else (estate * 2 - (estate - chattels - min ns (estate - chattels))) / 2) =
        chattels + min ns (estate - chattels) +
          (estate - chattels - min ns (estate - chattels) + 1) / 2 := by
    by_cases hOdd : (estate - chattels - min ns (estate - chattels)) % 2 = 0
    · have hM : (estate * 2 - (estate - chattels - min ns (estate - chattels))) % 2 = 0 := by omega
      simp [hM]
      omega
    · have hM : (estate * 2 - (estate - chattels - min ns (estate - chattels))) % 2 = 1 := by omega
      simp [hM]
      omega
  refine ⟨hTotal, rfl, ?_⟩
  change (if (estate * 2 - (estate - chattels - min ns (estate - chattels))) % 2 != 0 then
            (estate * 2 - (estate - chattels - min ns (estate - chattels))) / 2 + 1
          else (estate * 2 - (estate - chattels - min ns (estate - chattels))) / 2) -
            chattels - min ns (estate - chattels) =
          (estate - chattels - min ns (estate - chattels) + 1) / 2
  rw [hTotal]
  omega

/-- If the estate net of chattels does not exceed the statutory legacy, the spouse takes the
    entire estate and the other beneficiaries receive 0. -/
theorem spouse_takes_all_within_chattels_and_legacy (estate chattels : Nat) (g : Group)
    (hCh : chattels ≤ estate) (hLe : estate - chattels ≤ spouseNetSumFor g) :
    (computeSpouseOutcome estate chattels (some g)).totalCents = estate ∧
      (computeSpouseOutcome estate chattels (some g)).balanceShareCents = 0 ∧
      (computeSpouseOutcome estate chattels (some g)).fundNumerator = 0 := by
  have hF := spouse_total_exact_formula estate chattels g hCh
  have hMin : min (spouseNetSumFor g) (estate - chattels) = estate - chattels :=
    Nat.min_eq_right hLe
  refine ⟨?_, ?_, ?_⟩
  · rw [hF.1, hMin, Nat.sub_self]
    simp only [Nat.zero_add, show (1 : Nat) / 2 = 0 by decide, Nat.add_zero]
    exact Nat.add_sub_of_le hCh
  · rw [hF.2.2, hMin, Nat.sub_self]
  · dsimp only [computeSpouseOutcome]
    rw [hMin, Nat.sub_self]

/-- Helper: `avail ↦ min n avail + (avail - min n avail + 1) / 2` is monotone in `avail`. -/
private theorem spouse_avail_mono (n a1 a2 : Nat) (h : a1 ≤ a2) :
    min n a1 + (a1 - min n a1 + 1) / 2 ≤ min n a2 + (a2 - min n a2 + 1) / 2 := by
  by_cases h1 : a1 ≤ n
  · by_cases h2 : a2 ≤ n
    · rw [Nat.min_eq_right h1, Nat.min_eq_right h2, Nat.sub_self, Nat.sub_self]
      simpa using h
    · rw [Nat.min_eq_right h1, Nat.min_eq_left (Nat.le_of_not_le h2), Nat.sub_self]
      have : a1 ≤ n := h1
      exact Nat.le_trans this (Nat.le_add_right _ _)
  · have h2 : n ≤ a2 := Nat.le_trans (Nat.le_of_not_le h1) h
    rw [Nat.min_eq_left (Nat.le_of_not_le h1), Nat.min_eq_left h2]
    exact Nat.add_le_add_left (Nat.div_le_div_right (Nat.add_le_add_right (Nat.sub_le_sub_right h n) 1)) n

/-- Helper: `x ↦ x + (avail - x + 1) / 2` is monotone in `x` for `x ≤ avail`. -/
private theorem spouse_legacy_mono (avail x1 x2 : Nat) (h : x1 ≤ x2) (hMax : x2 ≤ avail) :
    x1 + (avail - x1 + 1) / 2 ≤ x2 + (avail - x2 + 1) / 2 := by
  have hd : x2 - x1 ≤ avail - x1 := Nat.sub_le_sub_right hMax x1
  have hEq : avail - x1 = (x2 - x1) + (avail - x2) := by
    have h1 : (x2 - x1) + (avail - x2) + x1 = avail := by
      rw [Nat.add_assoc, Nat.add_comm (avail - x2) x1, ← Nat.add_assoc,
          Nat.sub_add_cancel h, Nat.add_comm, Nat.sub_add_cancel hMax]
    exact (Nat.eq_sub_of_add_eq h1).symm
  rw [hEq]
  have hStep : ((x2 - x1) + (avail - x2) + 1) / 2 ≤ (x2 - x1) + (avail - x2 + 1) / 2 := by
    have hGe : (x2 - x1) + (avail - x2) + 1 ≤ 2 * (x2 - x1) + (avail - x2 + 1) := by
      rw [Nat.two_mul]
      exact Nat.add_le_add_right (Nat.add_le_add_right (Nat.le_add_right _ _) _) _
    have hDiv := Nat.div_le_div_right (c := 2) hGe
    rw [Nat.mul_add_div (by decide : 0 < 2)] at hDiv
    exact hDiv
  have hAdd := Nat.add_le_add_left hStep x1
  rw [← Nat.add_assoc, Nat.add_sub_of_le h] at hAdd
  exact hAdd

/-- Spouse total is monotone non-decreasing in `residuary_estate_cents`. -/
theorem spouse_total_monotone_in_estate (e1 e2 chattels : Nat) (group? : Option Group)
    (hCh : chattels ≤ e1) (hLe : e1 ≤ e2) :
    (computeSpouseOutcome e1 chattels group?).totalCents ≤
      (computeSpouseOutcome e2 chattels group?).totalCents := by
  cases group? with
  | none =>
    simp [computeSpouseOutcome, hLe]
  | some g =>
    have h1 := (spouse_total_exact_formula e1 chattels g hCh).1
    have h2 := (spouse_total_exact_formula e2 chattels g (Nat.le_trans hCh hLe)).1
    rw [h1, h2, Nat.add_assoc, Nat.add_assoc]
    exact Nat.add_le_add_left (spouse_avail_mono (spouseNetSumFor g) (e1 - chattels) (e2 - chattels) (Nat.sub_le_sub_right hLe chattels)) chattels

/-- Spouse total is monotone non-decreasing in `personal_chattels_cents` (since chattels are taken
    off the top before the statutory legacy and 50/50 balance split). -/
theorem spouse_total_monotone_in_chattels (estate c1 c2 : Nat) (group? : Option Group)
    (hLe : c1 ≤ c2) (hMax : c2 ≤ estate) :
    (computeSpouseOutcome estate c1 group?).totalCents ≤
      (computeSpouseOutcome estate c2 group?).totalCents := by
  cases group? with
  | none =>
    simp [computeSpouseOutcome]
  | some g =>
    have h1 := (spouse_total_exact_formula estate c1 g (Nat.le_trans hLe hMax)).1
    have h2 := (spouse_total_exact_formula estate c2 g hMax).1
    rw [h1, h2]
    have hAvailEq : estate - c1 = (c2 - c1) + (estate - c2) := by
      have : (c2 - c1) + (estate - c2) + c1 = estate := by
        rw [Nat.add_assoc, Nat.add_comm (estate - c2) c1, ← Nat.add_assoc,
            Nat.sub_add_cancel hLe, Nat.add_comm, Nat.sub_add_cancel hMax]
      exact (Nat.eq_sub_of_add_eq this).symm
    have hLegGe : min (spouseNetSumFor g) (estate - c1) ≤ (c2 - c1) + min (spouseNetSumFor g) (estate - c2) := by
      by_cases hA : estate - c2 ≤ spouseNetSumFor g
      · rw [Nat.min_eq_right hA, ← hAvailEq]
        exact Nat.min_le_right _ _
      · rw [Nat.min_eq_left (Nat.le_of_not_le hA)]
        exact Nat.le_trans (Nat.min_le_left _ _) (Nat.le_add_left _ _)
    have hSum1 : c1 + min (spouseNetSumFor g) (estate - c1) ≤ c2 + min (spouseNetSumFor g) (estate - c2) := by
      have := Nat.add_le_add_left hLegGe c1
      rw [← Nat.add_assoc, Nat.add_sub_of_le hLe] at this
      exact this
    have hSumMax : c2 + min (spouseNetSumFor g) (estate - c2) ≤ estate := by
      have := Nat.add_le_add_left (Nat.min_le_right (spouseNetSumFor g) (estate - c2)) c2
      rwa [Nat.add_sub_of_le hMax] at this
    have hLhs : c1 + min (spouseNetSumFor g) (estate - c1) + (estate - c1 - min (spouseNetSumFor g) (estate - c1) + 1) / 2 =
        (c1 + min (spouseNetSumFor g) (estate - c1)) + (estate - (c1 + min (spouseNetSumFor g) (estate - c1)) + 1) / 2 := by
      rw [Nat.sub_sub]
    have hRhs : c2 + min (spouseNetSumFor g) (estate - c2) + (estate - c2 - min (spouseNetSumFor g) (estate - c2) + 1) / 2 =
        (c2 + min (spouseNetSumFor g) (estate - c2)) + (estate - (c2 + min (spouseNetSumFor g) (estate - c2)) + 1) / 2 := by
      rw [Nat.sub_sub]
    rw [hLhs, hRhs]
    exact spouse_legacy_mono estate _ _ hSum1 hSumMax

/-- For any fixed `(estate, chattels)`, a spouse sharing with parents or whole-blood siblings
    (HK$1M net sum) receives at least as much as a spouse sharing with issue (HK$500k net sum). -/
theorem spouse_without_issue_ge_with_issue (estate chattels : Nat) (g : Group)
    (hCh : chattels ≤ estate) (hNoIssue : g ≠ .issue) :
    (computeSpouseOutcome estate chattels (some .issue)).totalCents ≤
      (computeSpouseOutcome estate chattels (some g)).totalCents := by
  have h1 := (spouse_total_exact_formula estate chattels .issue hCh).1
  have h2 := (spouse_total_exact_formula estate chattels g hCh).1
  have hNet : spouseNetSumFor .issue ≤ spouseNetSumFor g := by
    have hI := (spouse_legacy_priority_values .issue).1 rfl
    have hG := (spouse_legacy_priority_values g).2.1 hNoIssue
    rw [hI, hG]
    decide
  rw [h1, h2, Nat.add_assoc, Nat.add_assoc]
  have hMinLe : min (spouseNetSumFor .issue) (estate - chattels) ≤ min (spouseNetSumFor g) (estate - chattels) := by
    by_cases hA : spouseNetSumFor g ≤ estate - chattels
    · rw [Nat.min_eq_left hA, Nat.min_eq_left (Nat.le_trans hNet hA)]
      exact hNet
    · rw [Nat.min_eq_right (Nat.le_of_not_le hA)]
      exact Nat.min_le_right _ _
  exact Nat.add_le_add_left (spouse_legacy_mono (estate - chattels) _ _ hMinLe (Nat.min_le_right _ _)) chattels

/-- Pure priority router matching Cap. 73 s. 4(2)-(9). -/
def selectGroup (spouse : Bool) (topRelation? : Option Relation) (parents : Nat)
    (grandparents? : Option Nat) : Except String (Option Group) :=
  if topRelation? = some .child then .ok (some .issue)
  else if parents > 0 then .ok (some .parents)
  else if topRelation? = some .wholeBloodSibling then .ok (some .wholeBloodSiblings)
  else if spouse then .ok none
  else if topRelation? = some .halfBloodSibling then .ok (some .halfBloodSiblings)
  else
    match grandparents? with
    | none => .error "Supply surviving_grandparents: no spouse, issue, parent, sibling or issue of a sibling takes."
    | some gp =>
      if gp > 0 then .ok (some .grandparents)
      else match topRelation? with
        | some .wholeBloodUncleAunt => .ok (some .wholeBloodUnclesAunts)
        | some .halfBloodUncleAunt => .ok (some .halfBloodUnclesAunts)
        | _ => .ok (some .government)

/-- Exact statutory class priority order under Cap. 73 s. 4(2)-(9). -/
theorem beneficiary_group_priority_order (spouse : Bool) (topRel? : Option Relation)
    (parents : Nat) (gp? : Option Nat) :
    (topRel? = some .child → selectGroup spouse topRel? parents gp? = .ok (some .issue)) ∧
      (topRel? ≠ some .child → parents > 0 →
        selectGroup spouse topRel? parents gp? = .ok (some .parents)) ∧
      (topRel? = some .wholeBloodSibling → parents = 0 →
        selectGroup spouse topRel? parents gp? = .ok (some .wholeBloodSiblings)) ∧
      (spouse = true → topRel? ≠ some .child → parents = 0 → topRel? ≠ some .wholeBloodSibling →
        selectGroup spouse topRel? parents gp? = .ok none) ∧
      (spouse = false → topRel? = some .halfBloodSibling → parents = 0 →
        selectGroup spouse topRel? parents gp? = .ok (some .halfBloodSiblings)) ∧
      (spouse = false → topRel? = some .wholeBloodUncleAunt → parents = 0 → gp? = some 0 →
        selectGroup spouse topRel? parents gp? = .ok (some .wholeBloodUnclesAunts)) ∧
      (spouse = false → topRel? = some .halfBloodUncleAunt → parents = 0 → gp? = some 0 →
        selectGroup spouse topRel? parents gp? = .ok (some .halfBloodUnclesAunts)) ∧
      (spouse = false → topRel? = none → parents = 0 → gp? = some 0 →
        selectGroup spouse topRel? parents gp? = .ok (some .government)) := by
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
  · intro h; simp [selectGroup, h]
  · intro h1 h2; simp [selectGroup, h1, h2]
  · intro h1 h2; simp [selectGroup, h1, h2]
  · intro hSp h1 h2 h3; simp [selectGroup, hSp, h1, h2, h3]
  · intro hSp h1 h2; simp [selectGroup, hSp, h1, h2]
  · intro hSp h1 h2 h3; simp [selectGroup, hSp, h1, h2, h3]
  · intro hSp h1 h2 h3; simp [selectGroup, hSp, h1, h2, h3]
  · intro hSp h1 h2 h3; simp [selectGroup, hSp, h1, h2, h3]

/-- Dynamic verification tier selection preserving Tier 1 step-downs for unproved notes
    (unvested minor shares and over-advanced hotchpot gifts). -/
def verificationTierForNotes (notes : List String) : String :=
  if notes.isEmpty then "tier3_lean4_proved" else "tier1_official_vectors"

theorem distribution_tier_honesty_iff_no_notes (notes : List String) :
    (verificationTierForNotes notes = "tier3_lean4_proved" ↔ notes = []) ∧
      (verificationTierForNotes notes = "tier1_official_vectors" ↔ notes ≠ []) := by
  cases notes with
  | nil => simp [verificationTierForNotes]
  | cons n ns => simp [verificationTierForNotes]

/-! ## Cap. 10 Small-Estate Gates (ss. 15 and 60K) -/

structure SmallEstateInput where
  deathDate : YMD
  estateValueCents : Cents
  moneyOnly : Bool
  heldPropertyForOthers : Bool
  deriving Repr, DecidableEq

structure SmallEstateResult where
  deathDate : YMD
  estateValueCents : Cents
  confirmationNoticePossible : Bool
  confirmationNoticeBarredBy : List String
  summaryAdministrationPossible : Bool
  deriving Repr, DecidableEq

def confirmationNoticeReasons (inp : SmallEstateInput) : List String :=
  (if inp.deathDate.toKey < confirmationNoticeFromDate.toKey then ["died_before_2006_02_11"] else []) ++
    (if !inp.moneyOnly then ["not_money_only"] else []) ++
    (if inp.estateValueCents > confirmationNoticeMaxCents then ["over_50000"] else []) ++
    (if inp.heldPropertyForOthers then ["held_property_for_others"] else [])

def computeSmallEstate (inp : SmallEstateInput) : SmallEstateResult :=
  let reasons := confirmationNoticeReasons inp
  { deathDate := inp.deathDate
    estateValueCents := inp.estateValueCents
    confirmationNoticePossible := reasons.isEmpty
    confirmationNoticeBarredBy := reasons
    summaryAdministrationPossible := decide (inp.estateValueCents ≤ summaryAdministrationMaxCents) }

def evalSmallEstate (inp : SmallEstateInput) : Except String SmallEstateResult := do
  if inp.deathDate.toKey < verifiedFromDate.toKey then
    throw "Deaths before 1997-06-30 are not supported."
  if inp.estateValueCents > maxCents then
    throw "estate_value_cents out of range."
  return computeSmallEstate inp

/-- Cap. 10 s. 60K: confirmation notice is possible iff death >= 2006-02-11, money only,
    estate value <= HK$50,000, and deceased did not hold property for others. -/
theorem small_estate_confirmation_notice_iff (inp : SmallEstateInput) :
    (computeSmallEstate inp).confirmationNoticePossible = true ↔
      confirmationNoticeFromDate.toKey ≤ inp.deathDate.toKey ∧
        inp.moneyOnly = true ∧
        inp.estateValueCents ≤ confirmationNoticeMaxCents ∧
        inp.heldPropertyForOthers = false := by
  unfold computeSmallEstate confirmationNoticeReasons
  cases hM : inp.moneyOnly <;> cases hF : inp.heldPropertyForOthers <;>
    by_cases hD : inp.deathDate.toKey < confirmationNoticeFromDate.toKey <;>
    by_cases hV : inp.estateValueCents > confirmationNoticeMaxCents <;>
    simp [hD, hV]
  exact ⟨Nat.le_of_not_lt hD, Nat.le_of_not_gt hV⟩

theorem small_estate_barred_by_empty_iff (inp : SmallEstateInput) :
    (computeSmallEstate inp).confirmationNoticeBarredBy = [] ↔
      (computeSmallEstate inp).confirmationNoticePossible = true := by
  unfold computeSmallEstate
  simp [List.isEmpty_iff]

/-- Cap. 10 s. 15: summary administration is possible iff estate value <= HK$150,000. -/
theorem small_estate_summary_admin_iff (inp : SmallEstateInput) :
    (computeSmallEstate inp).summaryAdministrationPossible = true ↔
      inp.estateValueCents ≤ summaryAdministrationMaxCents := by
  simp [computeSmallEstate]

/-- Whenever s. 60K confirmation notice is possible, s. 15 summary administration is also possible
    (HK$50,000 <= HK$150,000 and s. 15 imposes no other condition). -/
theorem small_estate_confirmation_implies_summary (inp : SmallEstateInput)
    (h : (computeSmallEstate inp).confirmationNoticePossible = true) :
    (computeSmallEstate inp).summaryAdministrationPossible = true := by
  have hCN := (small_estate_confirmation_notice_iff inp).mp h
  apply (small_estate_summary_admin_iff inp).mpr
  have hV := hCN.2.2.1
  exact Nat.le_trans hV (by decide)

/-- Both Cap. 10 small-estate gates are antitone in estate value. -/
theorem small_estate_gates_antitone_in_value (d : YMD) (v1 v2 : Cents) (m f : Bool)
    (hLe : v1 ≤ v2) :
    let r1 := computeSmallEstate { deathDate := d, estateValueCents := v1, moneyOnly := m, heldPropertyForOthers := f }
    let r2 := computeSmallEstate { deathDate := d, estateValueCents := v2, moneyOnly := m, heldPropertyForOthers := f }
    (r2.confirmationNoticePossible = true → r1.confirmationNoticePossible = true) ∧
      (r2.summaryAdministrationPossible = true → r1.summaryAdministrationPossible = true) := by
  intro r1 r2
  refine ⟨?_, ?_⟩
  · intro h2
    have c2 := (small_estate_confirmation_notice_iff _).mp h2
    exact (small_estate_confirmation_notice_iff _).mpr ⟨c2.1, c2.2.1, Nat.le_trans hLe c2.2.2.1, c2.2.2.2⟩
  · intro h2
    have s2 := (small_estate_summary_admin_iff _).mp h2
    exact (small_estate_summary_admin_iff _).mpr (Nat.le_trans hLe s2)

/-! ## Family Tree & Statutory Trusts Evaluator -/

structure Relative where
  id : Nat
  relation? : Option Relation
  childOf? : Option Nat
  survived : Bool
  vested : Bool
  advancement : Cents
  deriving Repr, DecidableEq

structure DistributionInput where
  deathDate : YMD
  residuaryEstateCents : Cents
  inheritsOutsideHk : Bool
  spouseOrIssueUnderWill : Bool
  survivingSpouse : Bool
  personalChattelsCents? : Option Cents
  survivingParents : Nat
  survivingGrandparents? : Option Nat
  relatives : List Relative
  deriving Repr, DecidableEq

private def findRelative (rels : List Relative) (key : Nat) : Option Relative :=
  rels.find? (fun r => r.id == key)

private def issueOf (rels : List Relative) (parentId : Nat) : List Nat :=
  rels.filterMap (fun r => if r.childOf? == some parentId then some r.id else none)

private def validateAncestors (rels : List Relative) (key : Nat) : Nat → Except String Unit
  | 0 => .error s!"relatives must not form a circle or cover more than {maxGenerations} generations."
  | fuel + 1 =>
    match findRelative rels key with
    | none => .error s!"child_of refers to an id that is not in relatives: {key}."
    | some p =>
      match p.childOf? with
      | none => .ok ()
      | some parentId =>
        if (findRelative rels parentId).isNone then
          .error s!"child_of refers to an id that is not in relatives: {parentId}."
        else
          validateAncestors rels parentId fuel

private def checkUniqueIds (seen : List Nat) : List Relative → Except String Unit
  | [] => .ok ()
  | r :: rs =>
    if seen.contains r.id then
      .error s!"Duplicate id in relatives: {r.id}."
    else
      checkUniqueIds (r.id :: seen) rs

private def validateFamily (rels : List Relative) : Except String Unit := do
  if rels.length > maxRelatives then
    throw s!"relatives must be a list of at most {maxRelatives} people."
  for r in rels do
    if r.id < 1 || r.id > maxRelativeId then
      throw s!"Relative id out of range: {r.id}."
    if r.relation?.isSome == r.childOf?.isSome then
      throw "Each relative needs relation or child_of, not both."
    if r.advancement > maxCents then
      throw "advancement_cents out of range."
    if r.advancement > 0 && r.relation? != some .child then
      throw "advancement_cents is only for a child of the deceased (s. 5(1)(c) and (3))."
  checkUniqueIds [] rels
  for r in rels do
    validateAncestors rels r.id maxGenerations

private def takesStock (rels : List Relative) : Nat → Nat → Bool
  | 0, _ => false
  | fuel + 1, key =>
    match findRelative rels key with
    | none => false
    | some p =>
      if p.survived then true
      else (issueOf rels key).any (fun k => takesStock rels fuel k)

private def stocksOf (rels : List Relative) (rel : Relation) : List Nat :=
  rels.filterMap (fun r =>
    if r.relation? == some rel && takesStock rels maxGenerations r.id then some r.id else none)

private def divideStock (rels : List Relative) : Nat → Nat → Share → List (Nat × Share)
  | 0, _, _ => []
  | fuel + 1, key, share =>
    match findRelative rels key with
    | none => []
    | some p =>
      if p.survived then [(key, share)]
      else
        let kids := (issueOf rels key).filter (fun k => takesStock rels maxGenerations k)
        let part : Share := (share.1, share.2 * kids.length)
        kids.foldl (fun acc k => acc ++ divideStock rels fuel k part) []

private def giftOf (rels : List Relative) (key : Nat) : Cents :=
  match findRelative rels key with
  | some p => p.advancement
  | none => 0

private def hotchpotLoop (rels : List Relative) (fund : Share) : Nat → List Nat → List Nat
  | 0, counted => counted
  | fuel + 1, counted =>
    let total := fund.1 + fund.2 * (counted.map (giftOf rels)).sum
    let parts := fund.2 * counted.length
    let remaining := counted.filter (fun k => giftOf rels k * parts <= total)
    if remaining == counted then counted
    else hotchpotLoop rels fund fuel remaining

private def statutoryTrusts (rels : List Relative) (rel : Relation) (fund : Share) :
    List (Nat × Share) × Bool :=
  let stocks := stocksOf rels rel
  let counted := hotchpotLoop rels fund (stocks.length + 1) stocks
  let total := fund.1 + fund.2 * (counted.map (giftOf rels)).sum
  let parts := fund.2 * counted.length
  let shares := stocks.foldl (fun acc k =>
    let headShare : Share :=
      if counted.contains k then (total - giftOf rels k * parts, parts)
      else (0, parts)
    acc ++ divideStock rels maxGenerations k headShare) []
  let overAdvanced := fund.1 > 0 && counted != stocks
  (shares, overAdvanced)

private def lookupShare (shares : List (Nat × Share)) (key : Nat) : Option Share :=
  match shares.find? (fun (k, _) => k == key) with
  | some (_, s) => some s
  | none => none

private def isVested (rels : List Relative) (key : Nat) : Bool :=
  match findRelative rels key with
  | some p => p.vested
  | none => false

inductive EntitledEntry where
  | spouse (share : Share)
  | parent (share : Share)
  | grandparent (share : Share)
  | government (share : Share)
  | relative (id : Nat) (vested : Bool) (share : Share)
  deriving Repr, DecidableEq

def EntitledEntry.share : EntitledEntry → Share
  | .spouse s | .parent s | .grandparent s | .government s | .relative _ _ s => s

def EntitledEntry.relativeId? : EntitledEntry → Option Nat
  | .relative id _ _ => some id
  | _ => none

def EntitledEntry.beneficiary : EntitledEntry → String
  | .spouse _ => "spouse"
  | .parent _ => "parent"
  | .grandparent _ => "grandparent"
  | .government _ => "government"
  | .relative _ _ _ => "relative"

structure DistributionResult where
  sectionText : String
  resultSlug : String
  deathDate : YMD
  residuaryEstateCents : Cents
  spouseOutcome? : Option SpouseOutcome
  interestNote? : Option String
  shares : List (EntitledEntry × Cents)
  relativesNotTaking : List Nat
  notes : List String
  deriving Repr, DecidableEq

private def sectionFor (group? : Option Group) (spouse : Bool) (parents : Nat) : String :=
  match group? with
  | some .issue => if spouse then "4(3)" else "4(5)"
  | some .parents => if spouse then "4(4)" else if parents == 2 then "4(6)" else "4(7)"
  | some .wholeBloodSiblings => if spouse then "4(4)" else "4(8)"
  | some .government => if spouse then "" else "4(9)"
  | none => if spouse then "4(2)" else ""
  | _ => if spouse then "" else "4(8)"

private def formatWithCommas (n : Nat) : String :=
  if n == 500000 then "500,000"
  else if n == 1000000 then "1,000,000"
  else toString n

private def findTopRelation (rels : List Relative) : Option Relation :=
  Relation.all.find? (fun r => !(stocksOf rels r).isEmpty)

def evalDistribution (inp : DistributionInput) : Except String DistributionResult := do
  if inp.deathDate.toKey < verifiedFromDate.toKey then
    throw "Deaths before 1997-06-30 are not supported."
  if inp.inheritsOutsideHk then
    throw ("Not supported: someone also inherits under the intestacy law of another place. Its value at the death comes off the " ++
      "spouse's net sum, or counts towards the share of anyone else (s. 8A(2) and (3)), and may need a valuer (s. 8A(5)).")
  if inp.spouseOrIssueUnderWill then
    throw ("Not supported: the spouse or issue also take under a will. What the spouse takes comes off the net sum, and what " ++
      "issue take counts towards their share (s. 8(1)(a) and (b)).")
  if inp.residuaryEstateCents > maxCents then
    throw "residuary_estate_cents out of range."
  if inp.survivingSpouse != inp.personalChattelsCents?.isSome then
    throw "Supply personal_chattels_cents exactly if there is a surviving spouse. Use 0 if there are none."
  let chattels := inp.personalChattelsCents?.getD 0
  if chattels > maxCents then
    throw "personal_chattels_cents out of range."
  if chattels > inp.residuaryEstateCents then
    throw "personal_chattels_cents is part of residuary_estate_cents and cannot exceed it."
  if inp.survivingParents > 2 then
    throw "surviving_parents out of range."
  if let some gp := inp.survivingGrandparents? then
    if gp > 4 then
      throw "surviving_grandparents out of range."
  validateFamily inp.relatives

  let topRel? := findTopRelation inp.relatives
  let group? ← selectGroup inp.survivingSpouse topRel? inp.survivingParents inp.survivingGrandparents?
  let spouseOut? :=
    if inp.survivingSpouse then some (computeSpouseOutcome inp.residuaryEstateCents chattels group?)
    else none
  let fund : Share :=
    match spouseOut? with
    | some so => (so.fundNumerator, so.fundDenominator)
    | none => (inp.residuaryEstateCents, 1)

  let mut notes : List String := []
  let mut entitled : List EntitledEntry := []
  if inp.survivingSpouse then
    entitled := [.spouse (inp.residuaryEstateCents * fund.2 - fund.1, fund.2)]
  match group?, topRel? with
  | some .parents, _ =>
    let count := inp.survivingParents
    entitled := entitled ++ List.replicate count (.parent (fund.1, fund.2 * count))
  | some .grandparents, _ =>
    let count := inp.survivingGrandparents?.getD 0
    entitled := entitled ++ List.replicate count (.grandparent (fund.1, fund.2 * count))
  | some .government, _ =>
    entitled := entitled ++ [.government fund]
  | some _, some rel =>
    let (dfsShares, overAdvanced) := statutoryTrusts inp.relatives rel fund
    -- Entitled entries follow input `relatives` order.
    let relEntries := inp.relatives.filterMap (fun r =>
      match lookupShare dfsShares r.id with
      | some sh => some (.relative r.id r.vested sh)
      | none => none)
    entitled := entitled ++ relEntries
    if overAdvanced then
      notes := notes ++ ["A child's lifetime gifts are worth more than an equal share. This gives that child nothing more and " ++
        "leaves the child out when the rest is divided. s. 5(1)(c) does not spell that out."]
    -- Minors list follows `dfsShares` insertion order (matching Python's dict order).
    let minors := dfsShares.filterMap (fun (k, sh) =>
      if sh.1 > 0 && !isVested inp.relatives k then some (toString k) else none)
    if !minors.isEmpty then
      notes := notes ++ ["These relatives are under 18 and unmarried, so their shares have not vested (s. 5): " ++
        String.intercalate ", " minors ++ ". If one dies before that, the estate is divided as if they had not " ++
        "survived the deceased, which can also change what the spouse takes (s. 5(2) and (4))."]
  | _, _ => pure ()

  let amounts := roundShares inp.residuaryEstateCents (entitled.map EntitledEntry.share)
  let pairs := entitled.zip amounts
  let spouseOutUpdated? :=
    match spouseOut?, amounts with
    | some so, spAmt :: _ =>
      some { so with
        totalCents := spAmt
        balanceShareCents := spAmt - so.chattelsCents - so.netSumCents }
    | _, _ => spouseOut?
  let takingIds := entitled.filterMap EntitledEntry.relativeId?
  let notTaking := inp.relatives.filterMap (fun r => if takingIds.contains r.id then none else some r.id)
  let resultSlug :=
    match inp.survivingSpouse, group? with
    | true, some g => "spouse_and_" ++ g.toSlug
    | true, none => "spouse_only"
    | false, some g => g.toSlug
    | false, none => "government"
  let interestNote? :=
    match inp.survivingSpouse, group? with
    | true, some g =>
      let ns := spouseNetSumFor g
      some ("Not included: interest on the net sum of HK$" ++ formatWithCommas (ns / 100) ++
        " from the death until it is paid, at the rate set for s. 49(1)(b) of Cap. 4. " ++
        "It is paid before the balance is divided, primarily out of income (s. 4(12)).")
    | _, _ => none

  return {
    sectionText := sectionFor group? inp.survivingSpouse inp.survivingParents
    resultSlug := resultSlug
    deathDate := inp.deathDate
    residuaryEstateCents := inp.residuaryEstateCents
    spouseOutcome? := spouseOutUpdated?
    interestNote? := interestNote?
    shares := pairs
    relativesNotTaking := notTaking
    notes := notes
  }

/-! ## Strict CLI Parsers & JSON Output -/

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => if d.toISO == s then .ok d else .error s!"{label} must use YYYY-MM-DD."
  | none => .error s!"{label} must use YYYY-MM-DD."

private def parseNatStrict (label s : String) : Except String Nat :=
  if s.isEmpty || !s.toList.all (fun c => '0' ≤ c && c ≤ '9') then
    .error s!"Invalid integer for {label}: {s}"
  else
    match String.toNat? s with
    | some n => .ok n
    | none => .error s!"Invalid integer for {label}: {s}"

private def parseFlag (label s : String) : Except String Bool :=
  match s with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"Invalid 0/1 flag for {label}: {s}"

private def parseOpt {α : Type} (p : String → Except String α) (s : String) : Except String (Option α) :=
  if s == "-" then .ok none else some <$> p s

private def parseRelation (s : String) : Except String Relation :=
  match Relation.all.find? (fun r => r.toSlug == s) with
  | some r => .ok r
  | none => .error s!"Invalid relation: {s}"

/-- Parse a single relative encoded as `id:r|p:rel_or_parent:survived:adult_or_dash:adv_or_dash`. -/
private def parseRelative (s : String) : Except String Relative := do
  match s.splitOn ":" with
  | [idStr, kind, linkStr, survStr, adultStr, advStr] =>
    let rid ← parseNatStrict "id" idStr
    let (rel?, parent?) ←
      match kind with
      | "r" => pure (some (← parseRelation linkStr), none)
      | "p" => pure (none, some (← parseNatStrict "child_of" linkStr))
      | _ => throw s!"Invalid relative link kind: {kind}"
    let survived ← parseFlag "survived" survStr
    let adult? ← parseOpt (parseFlag "adult_or_married") adultStr
    if survived != adult?.isSome then
      throw "Give adult_or_married exactly for the relatives who survived."
    let adv? ← parseOpt (parseNatStrict "advancement_cents") advStr
    if adv?.isSome && rel? != some .child then
      throw "advancement_cents is only for a child of the deceased (s. 5(1)(c) and (3))."
    return {
      id := rid
      relation? := rel?
      childOf? := parent?
      survived := survived
      vested := adult?.getD false
      advancement := adv?.getD 0
    }
  | _ => throw s!"Invalid relative encoding: {s}"

private def parseRelatives (s : String) : Except String (List Relative) := do
  if s == "-" then return []
  (s.splitOn ";").mapM parseRelative

private def shareToJson (pair : EntitledEntry × Cents) : String :=
  let (e, amt) := pair
  let fields :=
    [("beneficiary", jStr e.beneficiary)] ++
    (match e with
      | .relative id vested _ => [("id", jNat id), ("vested", jBool vested)]
      | _ => []) ++
    [("amount_cents", jNat amt)]
  jObj fields

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/--
  `hk-rules cap73-distribution <death_date> <residuary_estate_cents> <inherits_outside_hk>
  <spouse_or_issue_under_will> <surviving_spouse> <personal_chattels_cents|-> <surviving_parents>
  <surviving_grandparents|-> <relatives|->`.
-/
def evalDistributionCli (args : List String) : Except String String := do
  match args with
  | [deathStr, estateStr, extStr, willStr, spouseStr, chattelsStr, parentsStr, gpStr, relsStr] =>
    let inp : DistributionInput := {
      deathDate := ← parseIsoStrict "death_date" deathStr
      residuaryEstateCents := ← parseNatStrict "residuary_estate_cents" estateStr
      inheritsOutsideHk := ← parseFlag "inherits_under_law_outside_hong_kong" extStr
      spouseOrIssueUnderWill := ← parseFlag "spouse_or_issue_takes_under_will" willStr
      survivingSpouse := ← parseFlag "surviving_spouse" spouseStr
      personalChattelsCents? := ← parseOpt (parseNatStrict "personal_chattels_cents") chattelsStr
      survivingParents := ← parseNatStrict "surviving_parents" parentsStr
      survivingGrandparents? := ← parseOpt (parseNatStrict "surviving_grandparents") gpStr
      relatives := ← parseRelatives relsStr
    }
    let r ← evalDistribution inp
    let tier := verificationTierForNotes r.notes
    let theoremFields :=
      if r.notes.isEmpty then [("lean_theorems", jArr (distributionLeanTheorems.map jStr))]
      else []
    let noteFields :=
      if r.notes.isEmpty then []
      else [("verification_scope_note", jStr (String.intercalate " " r.notes))]
    let spouseFields :=
      match r.spouseOutcome? with
      | none => []
      | some so =>
        [ ("spouse_total_cents", jNat so.totalCents),
          ("spouse_personal_chattels_cents", jNat so.chattelsCents),
          ("spouse_net_sum_cents", jNat so.netSumCents),
          ("spouse_share_of_balance_cents", jNat so.balanceShareCents) ] ++
        (match r.interestNote? with
          | some n => [("interest_note", jStr n)]
          | none => [])
    return jObj ([
      ("ok", jBool true),
      ("mode", jStr "distribution"),
      ("verification_tier", jStr tier)] ++
      theoremFields ++
      noteFields ++ [
      ("rule_id", jStr ruleIdDistribution),
      ("section", jStr r.sectionText),
      ("death_date", jStr r.deathDate.toISO),
      ("result", jStr r.resultSlug),
      ("residuary_estate_cents", jNat r.residuaryEstateCents)] ++
      spouseFields ++ [
      ("shares", jArr (r.shares.map shareToJson)),
      ("relatives_not_taking", jArr (r.relativesNotTaking.map jNat)),
      ("rounding_note", jStr "Shares are rounded down to a cent. Cents left over go one each, in the order listed. A convention."),
      ("scope_note", jStr ("Correct only if nobody also inherits under the intestacy law of another place (s. 8A), and neither the spouse nor issue " ++
        "take under a will (s. 8), as entered. If there is a will, its terms come first. Not covered: movables if the deceased was " ++
        "domiciled elsewhere, land outside Hong Kong, claims under Cap. 481, and the spouse's right to acquire the home (Sch. 2)."))])
  | _ => .error "Usage: hk-rules cap73-distribution <death_date> <estate_cents> <outside_hk> <under_will> <spouse> <chattels|-> <parents> <grandparents|-> <relatives|->"

/--
  `hk-rules cap10-small-estate <death_date> <estate_value_cents> <money_only> <held_property_for_others>`.
-/
def evalSmallEstateCli (args : List String) : Except String String := do
  match args with
  | [deathStr, valueStr, moneyStr, heldStr] =>
    let inp : SmallEstateInput := {
      deathDate := ← parseIsoStrict "death_date" deathStr
      estateValueCents := ← parseNatStrict "estate_value_cents" valueStr
      moneyOnly := ← parseFlag "money_only" moneyStr
      heldPropertyForOthers := ← parseFlag "held_property_for_others" heldStr
    }
    let r ← evalSmallEstate inp
    return jObj [
      ("ok", jBool true),
      ("mode", jStr "small_estate"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (smallEstateLeanTheorems.map jStr)),
      ("rule_id", jStr ruleIdSmallEstate),
      ("section", jStr "15 and 60K"),
      ("death_date", jStr r.deathDate.toISO),
      ("estate_value_cents", jNat r.estateValueCents),
      ("confirmation_notice_possible", jBool r.confirmationNoticePossible),
      ("confirmation_notice_barred_by", jArr (r.confirmationNoticeBarredBy.map jStr)),
      ("summary_administration_possible", jBool r.summaryAdministrationPossible),
      ("confirmation_notice_note", jStr "s. 60K. The Secretary for Home and Youth Affairs may issue it on an affidavit by the executor or the person with the first right to administer the estate."),
      ("summary_administration_note", jStr "s. 15. The Official Administrator may act if, in their opinion, the whole estate does not exceed HK$150,000. The section does not limit this to money."),
      ("scope_note", jStr "Both are discretionary. If neither is used, a grant of representation is normally needed.")
    ]
  | _ => .error "Usage: hk-rules cap10-small-estate <death_date> <estate_value_cents> <money_only> <held_property_for_others>"

private def runDistributionCli (args : List String) : IO UInt32 :=
  runCli (evalDistributionCli args)

private def runSmallEstateCli (args : List String) : IO UInt32 :=
  runCli (evalSmallEstateCli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap73-distribution", runDistributionCli),
  ("cap10-small-estate", runSmallEstateCli)
]

end HKRules.Rules.Cap73.IntestacyProbateGates
