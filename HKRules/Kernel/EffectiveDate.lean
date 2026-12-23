/-
  HKRules.Kernel.EffectiveDate
  Deterministic ISO-8601 date representation, statutory regime cutoffs, and
  declarative dated-schedule coverage tier step-down invariants (Issue #166).
-/

import HKRules.Kernel.ClaimAudit

namespace HKRules.Kernel.EffectiveDate

/-- Calendar date in Gregorian YYYY-MM-DD order. -/
structure YMD where
  year : Nat
  month : Nat
  day : Nat
  deriving Repr, DecidableEq

/-- Monotone integer date key `YYYYMMDD` for exact chronological ordering. -/
def YMD.toKey (d : YMD) : Nat :=
  d.year * 10000 + d.month * 100 + d.day

def YMD.le (a b : YMD) : Bool :=
  decide (a.toKey ≤ b.toKey)

private def pad2 (n : Nat) : String :=
  if n < 10 then s!"0{n}" else toString n

def YMD.toISO (d : YMD) : String :=
  s!"{d.year}-{pad2 d.month}-{pad2 d.day}"

/-- Leap year rule in the proleptic Gregorian calendar. -/
def isLeapYear (y : Nat) : Bool :=
  (y % 4 == 0 && y % 100 != 0) || (y % 400 == 0)

/-- Exact calendar day count for month `m` in year `y`. -/
def daysInMonth (y m : Nat) : Nat :=
  match m with
  | 1 | 3 | 5 | 7 | 8 | 10 | 12 => 31
  | 4 | 6 | 9 | 11 => 30
  | 2 => if isLeapYear y then 29 else 28
  | _ => 0

/-- Parse strict `YYYY-MM-DD` (calendar-valid, 1900..2100) into `Option YMD`. -/
def parseISO (s : String) : Option YMD :=
  match s.trimAscii.toString.splitOn "-" with
  | [yStr, mStr, dStr] =>
    if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 then
      match String.toNat? yStr, String.toNat? mStr, String.toNat? dStr with
      | some y, some m, some d =>
        let maxDay := daysInMonth y m
        if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
          some { year := y, month := m, day := d }
        else
          none
      | _, _, _ => none
    else
      none
  | _ => none

/-- Employment (Amendment) Ordinance 2025 ("468" rule) effective cutoff: 18 January 2026. -/
def cap57Rule468Cutoff : YMD :=
  { year := 2026, month := 1, day := 18 }

/-- Stamp Duty (Amendment) 2026-27 Budget Scale 1/2 & Scale 3 cutoff: 26 February 2026. -/
def cap117Budget2026Cutoff : YMD :=
  { year := 2026, month := 2, day := 26 }

/-- Prior Stamp Duty HK$4M HK$100 band cutoff: 26 February 2025. -/
def cap117Budget2025Cutoff : YMD :=
  { year := 2025, month := 2, day := 26 }

theorem cutoff_order_2025_2026 :
    cap117Budget2025Cutoff.toKey < cap57Rule468Cutoff.toKey ∧
      cap57Rule468Cutoff.toKey < cap117Budget2026Cutoff.toKey := by
  decide

/-- Deposit Protection Scheme (Amendment) Ordinance 2024 HK$800,000 limit cutoff: 1 October 2024. -/
def cap581Dps800kCutoff : YMD :=
  { year := 2024, month := 10, day := 1 }

/-! ## Declarative Dated-Schedule Coverage Guards (Issue #166) -/

/-- Why a pinned statutory or regulatory schedule's coverage ends at `coveredUntil`. -/
inductive CoverageKind where
  | finitePublishedTable
  | annualReview
  deriving Repr, DecidableEq

def CoverageKind.toSlug : CoverageKind → String
  | .finitePublishedTable => "finite_published_table"
  | .annualReview => "annual_review"

/-- Declarative coverage window for a time-bounded schedule matching `facts/*.json` metadata. -/
structure DatedSchedule where
  coveredFrom? : Option YMD := none
  coveredUntil : YMD
  coverageKind : CoverageKind
  deriving Repr, DecidableEq

/-- True iff `q` strictly precedes a pinned `coveredFrom?` lower bound. -/
def DatedSchedule.beforeStart (s : DatedSchedule) (q : YMD) : Bool :=
  match s.coveredFrom? with
  | none => false
  | some lo => decide (q.toKey < lo.toKey)

/-- True iff `q` strictly follows the pinned `coveredUntil` upper bound. -/
def DatedSchedule.afterEnd (s : DatedSchedule) (q : YMD) : Bool :=
  decide (s.coveredUntil.toKey < q.toKey)

/-- True iff `q` falls within `[coveredFrom, coveredUntil]` (or `≤ coveredUntil` when unbounded below). -/
def DatedSchedule.inCoverage (s : DatedSchedule) (q : YMD) : Bool :=
  !(s.beforeStart q) && !(s.afterEnd q)

/-- Step a receipt's verification tier down to Tier 1 when `q` falls outside `s`'s coverage. -/
def stepDownIfPast
    (s : DatedSchedule)
    (q : YMD)
    (baseTier : HKRules.Kernel.ClaimAudit.VerificationTier) :
    HKRules.Kernel.ClaimAudit.VerificationTier :=
  if s.inCoverage q then baseTier else .tier1OfficialVectors

/-- Fold `stepDownIfPast` across a batch of `(schedule, queryDate, baseTier)` entries using `ClaimAudit.minBatchTier`. -/
def applyBatchScheduleCoverage
    (entries : List (DatedSchedule × YMD × HKRules.Kernel.ClaimAudit.VerificationTier)) :
    HKRules.Kernel.ClaimAudit.VerificationTier :=
  HKRules.Kernel.ClaimAudit.minBatchTier (entries.map (fun e => stepDownIfPast e.1 e.2.1 e.2.2))

/-- `stepDownIfPast` never upgrades a receipt's base verification tier. -/
theorem stepDownIfPast_never_upgrades
    (s : DatedSchedule) (q : YMD) (baseTier : HKRules.Kernel.ClaimAudit.VerificationTier) :
    (stepDownIfPast s q baseTier).rank ≤ baseTier.rank := by
  unfold stepDownIfPast
  cases s.inCoverage q <;> cases baseTier <;> decide

/-- Within `[coveredFrom, coveredUntil]`, `stepDownIfPast` preserves the base verification tier. -/
theorem stepDownIfPast_preserves_in_coverage
    (s : DatedSchedule)
    (q : YMD)
    (baseTier : HKRules.Kernel.ClaimAudit.VerificationTier)
    (hFrom : ∀ lo, s.coveredFrom? = some lo → lo.toKey ≤ q.toKey)
    (hUntil : q.toKey ≤ s.coveredUntil.toKey) :
    stepDownIfPast s q baseTier = baseTier := by
  have hBefore : s.beforeStart q = false := by
    unfold DatedSchedule.beforeStart
    cases h : s.coveredFrom? with
    | none => rfl
    | some lo =>
      have hLe := hFrom lo h
      simp only [decide_eq_false_iff_not]
      omega
  have hAfter : s.afterEnd q = false := by
    unfold DatedSchedule.afterEnd
    simp only [decide_eq_false_iff_not]
    omega
  simp [stepDownIfPast, DatedSchedule.inCoverage, hBefore, hAfter]

/-- Outside coverage, `stepDownIfPast` always steps down to `tier1OfficialVectors`. -/
theorem stepDownIfPast_tier1_when_outside_coverage
    (s : DatedSchedule)
    (q : YMD)
    (baseTier : HKRules.Kernel.ClaimAudit.VerificationTier)
    (hOut : s.coveredUntil.toKey < q.toKey ∨ ∃ lo, s.coveredFrom? = some lo ∧ q.toKey < lo.toKey) :
    stepDownIfPast s q baseTier = .tier1OfficialVectors := by
  unfold stepDownIfPast DatedSchedule.inCoverage
  rcases hOut with hPast | ⟨lo, hLo, hEarly⟩
  · have hAfter : s.afterEnd q = true := by
      unfold DatedSchedule.afterEnd
      exact decide_eq_true hPast
    simp [hAfter]
  · have hBefore : s.beforeStart q = true := by
      unfold DatedSchedule.beforeStart
      simp only [hLo]
      exact decide_eq_true hEarly
    simp [hBefore]

/-- Moving forward in time (once past `coveredFrom?`) never increases the guarded verification tier. -/
theorem stepDownIfPast_monotone_past_end
    (s : DatedSchedule)
    (q₁ q₂ : YMD)
    (baseTier : HKRules.Kernel.ClaimAudit.VerificationTier)
    (hNotEarly : s.beforeStart q₁ = false)
    (hOrd : q₁.toKey ≤ q₂.toKey) :
    (stepDownIfPast s q₂ baseTier).rank ≤ (stepDownIfPast s q₁ baseTier).rank := by
  have hNotEarly2 : s.beforeStart q₂ = false := by
    unfold DatedSchedule.beforeStart at hNotEarly ⊢
    cases h : s.coveredFrom? with
    | none => rfl
    | some lo =>
      simp only [h, decide_eq_false_iff_not] at hNotEarly ⊢
      omega
  unfold stepDownIfPast DatedSchedule.inCoverage
  rw [hNotEarly, hNotEarly2]
  by_cases h1 : s.afterEnd q₁ = true
  · have h2 : s.afterEnd q₂ = true := by
      unfold DatedSchedule.afterEnd at h1 ⊢
      have hLt : s.coveredUntil.toKey < q₁.toKey := of_decide_eq_true h1
      exact decide_eq_true (by omega)
    simp [h1, h2]
  · have h1f : s.afterEnd q₁ = false := by
      cases h : s.afterEnd q₁ <;> simp_all
    simp only [h1f, Bool.not_false, Bool.and_true, ↓reduceIte]
    cases s.afterEnd q₂ with
    | false => exact Nat.le_refl _
    | true => cases baseTier <;> decide

/-- Moving earlier in time (when not past `coveredUntil`) never increases the guarded verification tier. -/
theorem stepDownIfPast_monotone_before_start
    (s : DatedSchedule)
    (q₁ q₂ : YMD)
    (baseTier : HKRules.Kernel.ClaimAudit.VerificationTier)
    (hNotPast : s.afterEnd q₁ = false)
    (hOrd : q₂.toKey ≤ q₁.toKey) :
    (stepDownIfPast s q₂ baseTier).rank ≤ (stepDownIfPast s q₁ baseTier).rank := by
  have hNotPast2 : s.afterEnd q₂ = false := by
    unfold DatedSchedule.afterEnd at hNotPast ⊢
    simp only [decide_eq_false_iff_not] at hNotPast ⊢
    omega
  unfold stepDownIfPast DatedSchedule.inCoverage
  rw [hNotPast, hNotPast2]
  by_cases h1 : s.beforeStart q₁ = true
  · have h2 : s.beforeStart q₂ = true := by
      unfold DatedSchedule.beforeStart at h1 ⊢
      cases h : s.coveredFrom? with
      | none => simp [h] at h1
      | some lo =>
        simp only [h] at h1 ⊢
        have hLt : q₁.toKey < lo.toKey := of_decide_eq_true h1
        exact decide_eq_true (by omega)
    simp [h1, h2]
  · have h1f : s.beforeStart q₁ = false := by
      cases h : s.beforeStart q₁ <;> simp_all
    simp only [h1f, Bool.not_false, Bool.and_true, ↓reduceIte]
    cases s.beforeStart q₂ with
    | false => exact Nat.le_refl _
    | true => cases baseTier <;> decide

/-- If any constituent entry in a non-empty `ClaimAudit` batch is outside coverage, the batch tier steps down to Tier 1. -/
theorem applyBatchScheduleCoverage_tier1_if_any_outside
    (e : DatedSchedule × YMD × HKRules.Kernel.ClaimAudit.VerificationTier)
    (es : List (DatedSchedule × YMD × HKRules.Kernel.ClaimAudit.VerificationTier))
    (hAny : ∃ x ∈ (e :: es), x.1.inCoverage x.2.1 = false) :
    applyBatchScheduleCoverage (e :: es) = .tier1OfficialVectors := by
  obtain ⟨x, hxMem, hxOut⟩ := hAny
  have hxTier : stepDownIfPast x.1 x.2.1 x.2.2 = .tier1OfficialVectors := by
    simp [stepDownIfPast, hxOut]
  have hInMapped :
      HKRules.Kernel.ClaimAudit.VerificationTier.tier1OfficialVectors ∈
        (e :: es).map (fun y => stepDownIfPast y.1 y.2.1 y.2.2) := by
    exact List.mem_map.mpr ⟨x, hxMem, hxTier⟩
  have hBound :=
    HKRules.Kernel.ClaimAudit.batch_verification_tier_monotone_le_constituents
      (stepDownIfPast e.1 e.2.1 e.2.2)
      (es.map (fun y => stepDownIfPast y.1 y.2.1 y.2.2))
  have hLe : (applyBatchScheduleCoverage (e :: es)).rank ≤ 1 := by
    have hMin := hBound.2 .tier1OfficialVectors hInMapped
    simpa [applyBatchScheduleCoverage, List.map, HKRules.Kernel.ClaimAudit.VerificationTier.rank] using hMin
  cases hRes : applyBatchScheduleCoverage (e :: es) with
  | tier1OfficialVectors => rfl
  | tier2BoundarySwept =>
    simp [hRes, HKRules.Kernel.ClaimAudit.VerificationTier.rank] at hLe
  | tier3Lean4Proved =>
    simp [hRes, HKRules.Kernel.ClaimAudit.VerificationTier.rank] at hLe

end HKRules.Kernel.EffectiveDate
