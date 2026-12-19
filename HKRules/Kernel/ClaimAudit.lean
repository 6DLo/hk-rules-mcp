/-
  HKRules.Kernel.ClaimAudit
  Formal reconciliation kernel and scenario delta ranking proofs for
  `hk_rules_audit_draft` and `hk_rules_compare` (Issue #72).
  Pure integer arithmetic; zero non-integer numeric types.
-/

import HKRules.Kernel.Json

namespace HKRules.Kernel.ClaimAudit

open HKRules.Kernel.Json

/-! ## 1. Verification Tier Lattice -/

inductive VerificationTier where
  | tier1OfficialVectors
  | tier2BoundarySwept
  | tier3Lean4Proved
  deriving Repr, DecidableEq

def VerificationTier.rank : VerificationTier → Nat
  | .tier1OfficialVectors => 1
  | .tier2BoundarySwept => 2
  | .tier3Lean4Proved => 3

def VerificationTier.toSlug : VerificationTier → String
  | .tier1OfficialVectors => "tier1_official_vectors"
  | .tier2BoundarySwept => "tier2_boundary_swept"
  | .tier3Lean4Proved => "tier3_lean4_proved"

def parseVerificationTier (s : String) : Option VerificationTier :=
  match s.trimAscii.toString with
  | "tier1_official_vectors" => some .tier1OfficialVectors
  | "tier2_boundary_swept" => some .tier2BoundarySwept
  | "tier3_lean4_proved" => some .tier3Lean4Proved
  | _ => none

def minTier (a b : VerificationTier) : VerificationTier :=
  if a.rank ≤ b.rank then a else b

def minBatchTier : List VerificationTier → VerificationTier
  | [] => .tier1OfficialVectors
  | t :: ts => ts.foldl minTier t

/-! ## 2. Draft Claim Reconciliation Kernel (`hk_rules_audit_draft`) -/

inductive ValueScale where
  | scale1
  | scale100
  deriving Repr, DecidableEq

def ValueScale.factor : ValueScale → Int
  | .scale1 => 1
  | .scale100 => 100

def ValueScale.toNat : ValueScale → Nat
  | .scale1 => 1
  | .scale100 => 100

inductive ClaimedValue where
  | boolVal (b : Bool)
  | intVal (n : Int)
  | strVal (s : String)
  deriving Repr, DecidableEq

inductive ActualFieldValue where
  | notFound
  | otherVal
  | boolVal (b : Bool)
  | intVal (n : Int)
  | strVal (s : String)
  deriving Repr, DecidableEq

inductive AuditFindingStatus where
  | pass
  | mismatch
  | fieldNotFound
  deriving Repr, DecidableEq

def AuditFindingStatus.toSlug : AuditFindingStatus → String
  | .pass => "pass"
  | .mismatch => "mismatch"
  | .fieldNotFound => "field_not_found"

structure AuditClaimSpec where
  claimId : String
  isCentField : Bool
  claimed : ClaimedValue
  actual : ActualFieldValue
  toleranceCents : Nat := 0
  valueScale : ValueScale := .scale1
  constituentTier : VerificationTier := .tier3Lean4Proved
  deriving Repr, DecidableEq

structure AuditClaimFinding where
  claimId : String
  status : AuditFindingStatus
  passed : Bool
  driftCents : Option Nat
  driftUnits : Option Nat
  valueScale : ValueScale
  constituentTier : VerificationTier
  deriving Repr, DecidableEq

def evalSingleClaim (c : AuditClaimSpec) : AuditClaimFinding :=
  match c.actual with
  | .notFound =>
    { claimId := c.claimId
      status := .fieldNotFound
      passed := false
      driftCents := none
      driftUnits := none
      valueScale := c.valueScale
      constituentTier := c.constituentTier }
  | .otherVal =>
    { claimId := c.claimId
      status := .mismatch
      passed := false
      driftCents := none
      driftUnits := none
      valueScale := c.valueScale
      constituentTier := c.constituentTier }
  | .boolVal ab =>
    match c.claimed with
    | .boolVal cb =>
      let ok := (ab == cb)
      { claimId := c.claimId
        status := if ok then .pass else .mismatch
        passed := ok
        driftCents := none
        driftUnits := none
        valueScale := c.valueScale
        constituentTier := c.constituentTier }
    | _ =>
      { claimId := c.claimId
        status := .mismatch
        passed := false
        driftCents := none
        driftUnits := none
        valueScale := c.valueScale
        constituentTier := c.constituentTier }
  | .strVal as_ =>
    match c.claimed with
    | .strVal cs =>
      let ok := (as_ == cs)
      { claimId := c.claimId
        status := if ok then .pass else .mismatch
        passed := ok
        driftCents := none
        driftUnits := none
        valueScale := c.valueScale
        constituentTier := c.constituentTier }
    | _ =>
      { claimId := c.claimId
        status := .mismatch
        passed := false
        driftCents := none
        driftUnits := none
        valueScale := c.valueScale
        constituentTier := c.constituentTier }
  | .intVal ai =>
    match c.claimed with
    | .intVal ci =>
      let scaled : Int := ci * c.valueScale.factor
      let absDiff : Nat := Int.natAbs (ai - scaled)
      let ok : Bool := decide (absDiff ≤ c.toleranceCents)
      let st : AuditFindingStatus := if ok then .pass else .mismatch
      if c.isCentField then
        { claimId := c.claimId
          status := st
          passed := ok
          driftCents := some absDiff
          driftUnits := none
          valueScale := c.valueScale
          constituentTier := c.constituentTier }
      else
        { claimId := c.claimId
          status := st
          passed := ok
          driftCents := none
          driftUnits := some absDiff
          valueScale := c.valueScale
          constituentTier := c.constituentTier }
    | _ =>
      { claimId := c.claimId
        status := .mismatch
        passed := false
        driftCents := none
        driftUnits := none
        valueScale := c.valueScale
        constituentTier := c.constituentTier }

def failedFindingDriftCents (f : AuditClaimFinding) : Nat :=
  if f.passed then 0 else f.driftCents.getD 0

def sumFailedDriftCents : List AuditClaimFinding → Nat
  | [] => 0
  | f :: fs => failedFindingDriftCents f + sumFailedDriftCents fs

structure BatchAuditResult where
  verificationTier : VerificationTier
  claimsChecked : Nat
  passedCount : Nat
  failedCount : Nat
  allPassed : Bool
  totalAbsDriftCents : Nat
  findings : List AuditClaimFinding
  deriving Repr, DecidableEq

def evalClaimAuditBatch (claims : List AuditClaimSpec) : BatchAuditResult :=
  let findings := claims.map evalSingleClaim
  let passedCount := (findings.filter (·.passed)).length
  let failedCount := (findings.filter (fun f => !f.passed)).length
  { verificationTier := minBatchTier (claims.map (·.constituentTier))
    claimsChecked := findings.length
    passedCount := passedCount
    failedCount := failedCount
    allPassed := (failedCount == 0)
    totalAbsDriftCents := sumFailedDriftCents findings
    findings := findings }

/-! ## 3. Scenario Comparison & Delta Ranking Kernel (`hk_rules_compare`) -/

structure ScenarioMetricSummary where
  minCents : Int
  maxCents : Int
  spreadCents : Nat
  lowestLabel : String
  highestLabel : String
  deriving Repr, DecidableEq

def stepScenarioMin (cur cand : String × Int) : String × Int :=
  if cand.2 < cur.2 then cand else cur

def stepScenarioMax (cur cand : String × Int) : String × Int :=
  if cur.2 < cand.2 then cand else cur

def summarizeScenarioMetric (first : String × Int) (rest : List (String × Int)) :
    ScenarioMetricSummary :=
  let minPair := rest.foldl stepScenarioMin first
  let maxPair := rest.foldl stepScenarioMax first
  { minCents := minPair.2
    maxCents := maxPair.2
    spreadCents := Int.toNat (maxPair.2 - minPair.2)
    lowestLabel := minPair.1
    highestLabel := maxPair.1 }

def deltaFromMinCents (v minVal : Int) : Int :=
  v - minVal

/-! ## 4. Private Constructive Helper Lemmas -/

private theorem filter_passed_partition (fs : List AuditClaimFinding) :
    (fs.filter (·.passed)).length + (fs.filter (fun f => !f.passed)).length = fs.length := by
  induction fs with
  | nil => rfl
  | cons f rest ih =>
    cases h : f.passed <;> simp [List.filter, h] <;> omega

private theorem non_cent_claim_zero_failed_drift
    (c : AuditClaimSpec) (hNonCent : c.isCentField = false) :
    failedFindingDriftCents (evalSingleClaim c) = 0 := by
  unfold failedFindingDriftCents evalSingleClaim
  cases c.actual with
  | notFound => rfl
  | otherVal => rfl
  | boolVal ab =>
    cases c.claimed <;> dsimp <;> split <;> rfl
  | strVal as_ =>
    cases c.claimed <;> dsimp <;> split <;> rfl
  | intVal ai =>
    cases c.claimed with
    | boolVal _ => rfl
    | strVal _ => rfl
    | intVal ci =>
      simp [hNonCent]

private theorem sumFailedDriftCents_append (fs1 fs2 : List AuditClaimFinding) :
    sumFailedDriftCents (fs1 ++ fs2) = sumFailedDriftCents fs1 + sumFailedDriftCents fs2 := by
  induction fs1 with
  | nil => simp [sumFailedDriftCents]
  | cons f rest ih =>
    simp [sumFailedDriftCents, ih]
    omega

private theorem all_non_cent_total_drift_zero
    (claims : List AuditClaimSpec)
    (hAll : ∀ c ∈ claims, c.isCentField = false) :
    sumFailedDriftCents (claims.map evalSingleClaim) = 0 := by
  induction claims with
  | nil => rfl
  | cons c rest ih =>
    have hc : c.isCentField = false := hAll c (by simp)
    have hRest : ∀ x ∈ rest, x.isCentField = false := by
      intro x hx
      exact hAll x (by simp [hx])
    simp [List.map, sumFailedDriftCents, non_cent_claim_zero_failed_drift c hc, ih hRest]

private theorem single_zero_tol_cent_drift_zero_iff
    (c : AuditClaimSpec)
    (hHyp : c.isCentField = true →
      ∃ ci ai, c.claimed = .intVal ci ∧ c.actual = .intVal ai ∧ c.toleranceCents = 0) :
    failedFindingDriftCents (evalSingleClaim c) = 0 ↔
      (c.isCentField = true →
        (evalSingleClaim c).passed = true ∧ (evalSingleClaim c).driftCents = some 0) := by
  cases hCent : c.isCentField with
  | false =>
    simp [non_cent_claim_zero_failed_drift c hCent]
  | true =>
    obtain ⟨ci, ai, hClm, hAct, hTol⟩ := hHyp hCent
    unfold failedFindingDriftCents evalSingleClaim
    simp only [hAct, hClm, hTol, hCent, ↓reduceIte]
    cases hDiff : Int.natAbs (ai - ci * c.valueScale.factor) with
    | zero => simp
    | succ n => simp

private theorem batch_zero_tol_cent_drift_zero_iff
    (claims : List AuditClaimSpec)
    (hHyp : ∀ c ∈ claims, c.isCentField = true →
      ∃ ci ai, c.claimed = .intVal ci ∧ c.actual = .intVal ai ∧ c.toleranceCents = 0) :
    sumFailedDriftCents (claims.map evalSingleClaim) = 0 ↔
      ∀ c ∈ claims, c.isCentField = true →
        (evalSingleClaim c).passed = true ∧ (evalSingleClaim c).driftCents = some 0 := by
  induction claims with
  | nil =>
    simp [sumFailedDriftCents]
  | cons c rest ih =>
    have hcHyp : c.isCentField = true →
        ∃ ci ai, c.claimed = .intVal ci ∧ c.actual = .intVal ai ∧ c.toleranceCents = 0 :=
      hHyp c (by simp)
    have hRestHyp : ∀ x ∈ rest, x.isCentField = true →
        ∃ ci ai, x.claimed = .intVal ci ∧ x.actual = .intVal ai ∧ x.toleranceCents = 0 := by
      intro x hx
      exact hHyp x (by simp [hx])
    have hHead := single_zero_tol_cent_drift_zero_iff c hcHyp
    have hTail := ih hRestHyp
    simp only [List.map, sumFailedDriftCents, Nat.add_eq_zero_iff, hHead, hTail,
      List.mem_cons, forall_eq_or_imp]

private theorem foldl_stepScenarioMin_spec
    (init : String × Int) (xs : List (String × Int)) :
    (xs.foldl stepScenarioMin init ∈ init :: xs) ∧
      (xs.foldl stepScenarioMin init).2 ≤ init.2 ∧
      (∀ p ∈ xs, (xs.foldl stepScenarioMin init).2 ≤ p.2) := by
  induction xs generalizing init with
  | nil =>
    refine ⟨by simp, Int.le_refl _, ?_⟩
    intro p hp
    cases hp
  | cons x rest ih =>
    simp only [List.foldl]
    have hStep :
        (stepScenarioMin init x = init ∨ stepScenarioMin init x = x) ∧
          (stepScenarioMin init x).2 ≤ init.2 ∧
          (stepScenarioMin init x).2 ≤ x.2 := by
      unfold stepScenarioMin
      split
      · refine ⟨Or.inr rfl, ?_, Int.le_refl _⟩
        omega
      · refine ⟨Or.inl rfl, Int.le_refl _, ?_⟩
        omega
    obtain ⟨hMemNext, hLeInit, hLeX⟩ := hStep
    obtain ⟨ihMem, ihLeStep, ihAll⟩ := ih (stepScenarioMin init x)
    refine ⟨?_, ?_, ?_⟩
    · simp only [List.mem_cons] at ihMem ⊢
      rcases ihMem with hEq | hInRest
      · rcases hMemNext with h1 | h2
        · exact Or.inl (hEq.trans h1)
        · exact Or.inr (Or.inl (hEq.trans h2))
      · exact Or.inr (Or.inr hInRest)
    · omega
    · intro p hp
      simp only [List.mem_cons] at hp
      rcases hp with rfl | hInRest
      · omega
      · exact ihAll p hInRest

private theorem foldl_stepScenarioMax_spec
    (init : String × Int) (xs : List (String × Int)) :
    (xs.foldl stepScenarioMax init ∈ init :: xs) ∧
      init.2 ≤ (xs.foldl stepScenarioMax init).2 ∧
      (∀ p ∈ xs, p.2 ≤ (xs.foldl stepScenarioMax init).2) := by
  induction xs generalizing init with
  | nil =>
    refine ⟨by simp, Int.le_refl _, ?_⟩
    intro p hp
    cases hp
  | cons x rest ih =>
    simp only [List.foldl]
    have hStep :
        (stepScenarioMax init x = init ∨ stepScenarioMax init x = x) ∧
          init.2 ≤ (stepScenarioMax init x).2 ∧
          x.2 ≤ (stepScenarioMax init x).2 := by
      unfold stepScenarioMax
      split
      · refine ⟨Or.inr rfl, ?_, Int.le_refl _⟩
        omega
      · refine ⟨Or.inl rfl, Int.le_refl _, ?_⟩
        omega
    obtain ⟨hMemNext, hGeInit, hGeX⟩ := hStep
    obtain ⟨ihMem, ihGeStep, ihAll⟩ := ih (stepScenarioMax init x)
    refine ⟨?_, ?_, ?_⟩
    · simp only [List.mem_cons] at ihMem ⊢
      rcases ihMem with hEq | hInRest
      · rcases hMemNext with h1 | h2
        · exact Or.inl (hEq.trans h1)
        · exact Or.inr (Or.inl (hEq.trans h2))
      · exact Or.inr (Or.inr hInRest)
    · omega
    · intro p hp
      simp only [List.mem_cons] at hp
      rcases hp with rfl | hInRest
      · omega
      · exact ihAll p hInRest

private theorem foldl_minTier_spec
    (init : VerificationTier) (xs : List VerificationTier) :
    (xs.foldl minTier init ∈ init :: xs) ∧
      (xs.foldl minTier init).rank ≤ init.rank ∧
      (∀ c ∈ xs, (xs.foldl minTier init).rank ≤ c.rank) := by
  induction xs generalizing init with
  | nil =>
    refine ⟨by simp, Nat.le_refl _, ?_⟩
    intro c hc
    cases hc
  | cons x rest ih =>
    simp only [List.foldl]
    have hStep :
        (minTier init x = init ∨ minTier init x = x) ∧
          (minTier init x).rank ≤ init.rank ∧
          (minTier init x).rank ≤ x.rank := by
      unfold minTier
      split
      · exact ⟨Or.inl rfl, Nat.le_refl _, by assumption⟩
      · refine ⟨Or.inr rfl, ?_, Nat.le_refl _⟩
        omega
    obtain ⟨hMemNext, hLeInit, hLeX⟩ := hStep
    obtain ⟨ihMem, ihLeStep, ihAll⟩ := ih (minTier init x)
    refine ⟨?_, ?_, ?_⟩
    · simp only [List.mem_cons] at ihMem ⊢
      rcases ihMem with hEq | hInRest
      · rcases hMemNext with h1 | h2
        · exact Or.inl (hEq.trans h1)
        · exact Or.inr (Or.inl (hEq.trans h2))
      · exact Or.inr (Or.inr hInRest)
    · omega
    · intro c hc
      simp only [List.mem_cons] at hc
      rcases hc with rfl | hInRest
      · omega
      · exact ihAll c hInRest

/-! ## 5. Exported Public Constructive Theorems -/

/--
  1. Whole-HKD Scale Soundness (`hk_rules_audit_draft`):
     Under `value_scale = 100` (`tolerance_cents = 0`), `|actual_cents - claimed_hkd * 100| ≤ 0`
     holds iff `actual_cents % 100 = 0` and `actual_cents / 100 = claimed_hkd`.
     Sub-dollar statutory remainders can never falsely pass a rounded whole-HKD claim.
-/
theorem whole_hkd_scale100_exact_iff (actualCents claimedHkd : Nat) :
    Int.natAbs ((actualCents : Int) - (claimedHkd : Int) * 100) ≤ 0 ↔
      actualCents % 100 = 0 ∧ actualCents / 100 = claimedHkd := by
  omega

/--
  2. Unit-Separated Additive Drift Invariant (`hk_rules_audit_draft`):
     - `passedCount + failedCount = claimsChecked`;
     - Non-cent unit/boolean/string claims (`isCentField = false`) contribute `0` to
       `failedFindingDriftCents`, yield `totalAbsDriftCents = 0` on all-non-cent batches,
       and leave `totalAbsDriftCents` invariant under prepending or appending;
     - When every cent-denominated claim has `toleranceCents = 0` and integer values,
       `totalAbsDriftCents = 0` iff every cent claim passes with exact `some 0` cent drift.
-/
theorem unit_separated_additive_drift_sound (claims : List AuditClaimSpec) :
    (evalClaimAuditBatch claims).passedCount + (evalClaimAuditBatch claims).failedCount =
        (evalClaimAuditBatch claims).claimsChecked ∧
      (∀ c ∈ claims, c.isCentField = false → failedFindingDriftCents (evalSingleClaim c) = 0) ∧
      ((∀ c ∈ claims, c.isCentField = false) → (evalClaimAuditBatch claims).totalAbsDriftCents = 0) ∧
      (∀ c : AuditClaimSpec,
        c.isCentField = false →
          (evalClaimAuditBatch (c :: claims)).totalAbsDriftCents =
              (evalClaimAuditBatch claims).totalAbsDriftCents ∧
            (evalClaimAuditBatch (claims ++ [c])).totalAbsDriftCents =
              (evalClaimAuditBatch claims).totalAbsDriftCents) ∧
      ((∀ c ∈ claims,
          c.isCentField = true →
            ∃ ci ai, c.claimed = .intVal ci ∧ c.actual = .intVal ai ∧ c.toleranceCents = 0) →
        ((evalClaimAuditBatch claims).totalAbsDriftCents = 0 ↔
          ∀ c ∈ claims,
            c.isCentField = true →
              (evalSingleClaim c).passed = true ∧ (evalSingleClaim c).driftCents = some 0)) := by
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · unfold evalClaimAuditBatch
    exact filter_passed_partition (claims.map evalSingleClaim)
  · intro c _ hNonCent
    exact non_cent_claim_zero_failed_drift c hNonCent
  · intro hAll
    unfold evalClaimAuditBatch
    exact all_non_cent_total_drift_zero claims hAll
  · intro c hNonCent
    have hZero : failedFindingDriftCents (evalSingleClaim c) = 0 :=
      non_cent_claim_zero_failed_drift c hNonCent
    constructor
    · unfold evalClaimAuditBatch
      simp [List.map, sumFailedDriftCents, hZero]
    · unfold evalClaimAuditBatch
      simp [List.map_append, sumFailedDriftCents_append, sumFailedDriftCents, hZero]
  · intro hHyp
    unfold evalClaimAuditBatch
    exact batch_zero_tol_cent_drift_zero_iff claims hHyp

/--
  3. Scenario Delta & Ranking Soundness (`hk_rules_compare`):
     For any non-empty scenario metric sequence `first :: rest`, `minCents ≤ maxCents`,
     `spreadCents = maxCents - minCents`, the witnessing lowest and highest `(label, value)`
     pairs belong to `first :: rest`, and every scenario satisfies
     `minCents ≤ p.2 ≤ maxCents` with non-negative `deltaFromMinCents`.
-/
theorem scenario_delta_and_ranking_sound (first : String × Int) (rest : List (String × Int)) :
    let s := summarizeScenarioMetric first rest
    s.minCents ≤ s.maxCents ∧
      (s.spreadCents : Int) = s.maxCents - s.minCents ∧
      (s.lowestLabel, s.minCents) ∈ (first :: rest) ∧
      (s.highestLabel, s.maxCents) ∈ (first :: rest) ∧
      (∀ p ∈ (first :: rest),
        s.minCents ≤ p.2 ∧ p.2 ≤ s.maxCents ∧ 0 ≤ deltaFromMinCents p.2 s.minCents) := by
  dsimp only [summarizeScenarioMetric]
  obtain ⟨hMinMem, hMinLeFirst, hMinLeRest⟩ := foldl_stepScenarioMin_spec first rest
  obtain ⟨hMaxMem, hFirstLeMax, hRestLeMax⟩ := foldl_stepScenarioMax_spec first rest
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · omega
  · omega
  · simpa [Prod.eta] using hMinMem
  · simpa [Prod.eta] using hMaxMem
  · intro p hp
    simp only [List.mem_cons] at hp
    rcases hp with rfl | hInRest
    · unfold deltaFromMinCents
      omega
    · have h1 := hMinLeRest p hInRest
      have h2 := hRestLeMax p hInRest
      unfold deltaFromMinCents
      omega

/--
  4. Batch Verification Tier Monotonicity (`hk_rules_audit_draft` & `hk_rules_compare`):
     The aggregate batch tier belongs to `t :: ts` and never exceeds the rank of any
     constituent receipt tier in `t :: ts`.
-/
theorem batch_verification_tier_monotone_le_constituents
    (t : VerificationTier) (ts : List VerificationTier) :
    (minBatchTier (t :: ts) ∈ (t :: ts)) ∧
      (∀ c ∈ (t :: ts), (minBatchTier (t :: ts)).rank ≤ c.rank) := by
  unfold minBatchTier
  obtain ⟨hMem, hLeHead, hLeTail⟩ := foldl_minTier_spec t ts
  refine ⟨hMem, ?_⟩
  intro c hc
  simp only [List.mem_cons] at hc
  rcases hc with rfl | hInTail
  · exact hLeHead
  · exact hLeTail c hInTail

/-! ## 6. Theorem Metadata & CLI Entry Points -/

def claimAuditDraftLeanTheorems : List String :=
  [ "HKRules.Kernel.ClaimAudit.whole_hkd_scale100_exact_iff",
    "HKRules.Kernel.ClaimAudit.unit_separated_additive_drift_sound",
    "HKRules.Kernel.ClaimAudit.batch_verification_tier_monotone_le_constituents" ]

def claimAuditCompareLeanTheorems : List String :=
  [ "HKRules.Kernel.ClaimAudit.scenario_delta_and_ranking_sound",
    "HKRules.Kernel.ClaimAudit.batch_verification_tier_monotone_le_constituents" ]

def jInt (z : Int) : String :=
  toString z

private def parseNatField (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseIntField (label s : String) : Except String Int :=
  match String.toInt? s.trimAscii.toString with
  | some z => .ok z
  | none => .error s!"Invalid signed integer for {label}: {s}"

private def parseBool01Field (label s : String) : Except String Bool :=
  match s.trimAscii.toString with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"Invalid 0/1 flag for {label}: {s}"

private def parseBoolClaimField (label s : String) : Except String Bool :=
  match s.trimAscii.toString with
  | "0" | "false" => .ok false
  | "1" | "true" => .ok true
  | _ => .error s!"Invalid boolean value for {label}: {s}"

private def parseScaleField (s : String) : Except String ValueScale :=
  match s.trimAscii.toString with
  | "1" => .ok .scale1
  | "100" => .ok .scale100
  | _ => .error s!"Invalid value_scale (expected 1 or 100): {s}"

private def parseTierField (s : String) : Except String VerificationTier :=
  match parseVerificationTier s with
  | some t => .ok t
  | none => .error s!"Invalid verification_tier slug: {s}"

private def parseClaimedValue (kind rawVal : String) : Except String ClaimedValue := do
  match kind.trimAscii.toString with
  | "int" =>
    let z ← parseIntField "claimed_val" rawVal
    .ok (.intVal z)
  | "bool" =>
    let b ← parseBoolClaimField "claimed_val" rawVal
    .ok (.boolVal b)
  | "str" =>
    .ok (.strVal rawVal)
  | _ =>
    .error s!"Invalid claimed_kind (expected int, bool, or str): {kind}"

private def parseActualValue (kind rawVal : String) : Except String ActualFieldValue := do
  match kind.trimAscii.toString with
  | "missing" =>
    .ok .notFound
  | "null" | "other" =>
    .ok .otherVal
  | "int" =>
    let z ← parseIntField "actual_val" rawVal
    .ok (.intVal z)
  | "bool" =>
    let b ← parseBoolClaimField "actual_val" rawVal
    .ok (.boolVal b)
  | "str" =>
    .ok (.strVal rawVal)
  | _ =>
    .error s!"Invalid actual_kind (expected missing, null, other, int, bool, or str): {kind}"

private def parseSingleClaimSpec (rawItem : String) : Except String AuditClaimSpec := do
  match rawItem.splitOn "|" with
  | [claimIdRaw, isCentRaw, claimedKindRaw, claimedValRaw,
     actualKindRaw, actualValRaw, tolRaw, scaleRaw, tierRaw] =>
    let claimId := claimIdRaw.trimAscii.toString
    if claimId.isEmpty then
      .error "claim_id must be non-empty"
    else
      let isCent ← parseBool01Field "is_cent" isCentRaw
      let claimed ← parseClaimedValue claimedKindRaw claimedValRaw
      let actual ← parseActualValue actualKindRaw actualValRaw
      let tol ← parseNatField "tol_cents" tolRaw
      let scale ← parseScaleField scaleRaw
      let tier ← parseTierField tierRaw
      match scale, isCent, claimed with
      | .scale100, false, _ =>
        .error "value_scale=100 is only valid for '*_cents' fields"
      | .scale100, true, .boolVal _ | .scale100, true, .strVal _ =>
        .error "value_scale=100 is only valid for integer claims"
      | _, _, _ =>
        .ok {
          claimId := claimId
          isCentField := isCent
          claimed := claimed
          actual := actual
          toleranceCents := tol
          valueScale := scale
          constituentTier := tier
        }
  | parts =>
    .error s!"Expected 9 '|'-separated fields in claim spec, got {parts.length}: {rawItem}"

private def renderAuditFindingJson (f : AuditClaimFinding) : String :=
  let baseFields : List (String × String) :=
    [ ("claim_id", jStr f.claimId),
      ("status", jStr f.status.toSlug),
      ("passed", jBool f.passed),
      ("verification_tier", jStr f.constituentTier.toSlug) ]
  let withDriftCents :=
    match f.driftCents with
    | some d => baseFields ++ [("drift_cents", jNat d)]
    | none => baseFields
  let withDriftUnits :=
    match f.driftUnits with
    | some u => withDriftCents ++ [("drift_units", jNat u)]
    | none => withDriftCents
  let withScale :=
    if f.valueScale == .scale100 then
      withDriftUnits ++ [("value_scale", jNat 100)]
    else
      withDriftUnits
  jObj withScale

def evalClaimAuditCli (claimsSpec : String) : Except String String := do
  if claimsSpec.trimAscii.isEmpty then
    .error "claimsSpec must contain 1..20 ';'-separated claim items"
  else
    let rawItems := claimsSpec.splitOn ";"
    if rawItems.isEmpty || rawItems.length > 20 then
      .error s!"claimsSpec must contain 1..20 claim items, got {rawItems.length}"
    else
      let claims ← rawItems.mapM parseSingleClaimSpec
      let res := evalClaimAuditBatch claims
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr "hk_rules.audit_draft"),
        ("regime_applied", jStr "hk_rules_batch_draft_audit"),
        ("verification_tier", jStr res.verificationTier.toSlug),
        ("claims_checked", jNat res.claimsChecked),
        ("passed_count", jNat res.passedCount),
        ("failed_count", jNat res.failedCount),
        ("all_passed", jBool res.allPassed),
        ("total_abs_drift_cents", jNat res.totalAbsDriftCents),
        ("findings", jArr (res.findings.map renderAuditFindingJson)),
        ("lean_theorems", jArr (claimAuditDraftLeanTheorems.map jStr))
      ])

private def parseLabelValuePair (rawPair : String) : Except String (String × Int) := do
  let parts := rawPair.splitOn ":"
  match parts.reverse with
  | valRaw :: revLblParts =>
    if revLblParts.isEmpty then
      .error s!"Expected label:value pair in metricsSpec: {rawPair}"
    else
      let lbl := String.intercalate ":" revLblParts.reverse
      if lbl.isEmpty then
        .error s!"Scenario label must be non-empty in metricsSpec: {rawPair}"
      else
        let z ← parseIntField s!"metric value for {lbl}" valRaw
        .ok (lbl, z)
  | [] =>
    .error s!"Invalid empty pair in metricsSpec: {rawPair}"

private def renderScenarioSummaryJson (s : ScenarioMetricSummary) : String :=
  jObj [
    ("min_cents", jInt s.minCents),
    ("max_cents", jInt s.maxCents),
    ("spread_cents", jNat s.spreadCents),
    ("lowest_label", jStr s.lowestLabel),
    ("highest_label", jStr s.highestLabel)
  ]

private def parseMetricEntry (rawEntry : String) : Except String (Option (String × String)) := do
  match rawEntry.splitOn "=" with
  | [] | [_] =>
    .error s!"Expected '<ckey>=<lbl1:val1,lbl2:val2,...>' in metricsSpec: {rawEntry}"
  | ckeyRaw :: rhsParts =>
    let ckey := ckeyRaw.trimAscii.toString
    if ckey.isEmpty then
      .error s!"Metric key must be non-empty in metricsSpec: {rawEntry}"
    else
      let rhs := String.intercalate "=" rhsParts
      if rhs.trimAscii.isEmpty then
        .ok none
      else
        let pairs ← (rhs.splitOn ",").mapM parseLabelValuePair
        match pairs with
        | p1 :: p2 :: ps =>
          let summary := summarizeScenarioMetric p1 (p2 :: ps)
          .ok (some (ckey, renderScenarioSummaryJson summary))
        | _ =>
          .ok none

def evalScenarioCompareCli (tiersCsv metricsSpec : String) : Except String String := do
  if tiersCsv.trimAscii.isEmpty then
    .error "tiersCsv must contain 2..8 ','-separated tier slugs"
  else
    let rawTiers := tiersCsv.splitOn ","
    if rawTiers.length < 2 || rawTiers.length > 8 then
      .error s!"tiersCsv must contain 2..8 tier slugs, got {rawTiers.length}"
    else
      let tiers ← rawTiers.mapM parseTierField
      let trimmedMetrics := metricsSpec.trimAscii.toString
      let summaryFields ←
        if trimmedMetrics.isEmpty || trimmedMetrics == "none" || trimmedMetrics == "-" then
          .ok []
        else
          let parsedEntries ← (metricsSpec.splitOn ";").mapM parseMetricEntry
          .ok (parsedEntries.filterMap id)
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr "hk_rules.compare"),
        ("regime_applied", jStr "hk_rules_side_by_side_comparison"),
        ("verification_tier", jStr (minBatchTier tiers).toSlug),
        ("scenarios_compared", jNat tiers.length),
        ("comparison_summary", jObj summaryFields),
        ("lean_theorems", jArr (claimAuditCompareLeanTheorems.map jStr))
      ])

end HKRules.Kernel.ClaimAudit
