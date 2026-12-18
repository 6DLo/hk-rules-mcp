/-
  HKRules.Rules.Cap338.SmallClaims
  Clean-room formalization of Small Claims Tribunal Ordinance (Cap. 338) ss.5, 8, 9, 19 & Schedule
  and Small Claims Tribunal (Fees) Rules (Cap. 338B) Schedule:
  - HK$75,000 (`7500000` cents) monetary jurisdiction ceiling
  - Excluded subject-matter causes (`labour_dispute`, `land_possession`, `maintenance_alimony`, `defamation`)
  - s.8 anti-splitting prohibition overriding s.9 excess abandonment
  - Cap. 338B 4-tier filing fees (`<=5k: HK$20`; `>5k..25k: HK$40`; `>25k..50k: HK$70`; `>50k..75k: HK$120`)
    and linear HK$33 (`3300` cents) witness summons fee additivity
  - s.19 unconditional bar on legal representation
-/

import HKRules.Kernel.Money

namespace HKRules.Rules.Cap338.SmallClaims

open HKRules.Kernel.Money

def sctCeilingCents : Nat := 7500000
def witnessSummonsUnitFeeCents : Nat := 3300

inductive CauseOfAction where
  | debt
  | serviceCharge
  | propertyDamage
  | goodsSold
  | consumerClaim
  | labourDispute
  | landPossession
  | maintenanceAlimony
  | defamation
  deriving Repr, DecidableEq

def CauseOfAction.toSlug : CauseOfAction → String
  | .debt => "debt"
  | .serviceCharge => "service_charge"
  | .propertyDamage => "property_damage"
  | .goodsSold => "goods_sold"
  | .consumerClaim => "consumer_claim"
  | .labourDispute => "labour_dispute"
  | .landPossession => "land_possession"
  | .maintenanceAlimony => "maintenance_alimony"
  | .defamation => "defamation"

def parseCauseOfAction (s : String) : Option CauseOfAction :=
  match s.trimAscii.toString with
  | "debt" => some .debt
  | "service_charge" => some .serviceCharge
  | "property_damage" => some .propertyDamage
  | "goods_sold" => some .goodsSold
  | "consumer_claim" => some .consumerClaim
  | "labour_dispute" => some .labourDispute
  | "land_possession" => some .landPossession
  | "maintenance_alimony" => some .maintenanceAlimony
  | "defamation" => some .defamation
  | _ => none

def CauseOfAction.isExcluded : CauseOfAction → Bool
  | .labourDispute | .landPossession | .maintenanceAlimony | .defamation => true
  | _ => false

/-- Cap. 338B Schedule 4-tier filing fee in exact HK cents (`1 ≤ effectiveCents ≤ 7500000`). -/
def evalFilingFeeCents (effectiveCents : Nat) : Nat :=
  if effectiveCents ≤ 500000 then
    2000
  else if effectiveCents ≤ 2500000 then
    4000
  else if effectiveCents ≤ 5000000 then
    7000
  else
    12000

structure SmallClaimsInput where
  claimAmountCents : Nat
  causeOfAction : CauseOfAction
  abandonExcessTo75k : Bool := false
  isSplitFromLargerCause : Bool := false
  witnessSummonsCount : Nat := 0
  deriving Repr, DecidableEq

structure SmallClaimsResult where
  withinJurisdiction : Bool
  disqualificationReason : Option String
  claimAmountCents : Nat
  effectiveClaimCents : Nat
  abandonedExcessCents : Nat
  filingFeeCents : Nat
  witnessSummonsFeeCents : Nat
  totalInitialFeeCents : Nat
  legalRepresentationPermitted : Bool
  staleWeightWarning : Option String
  deriving Repr, DecidableEq

def sctRegimeApplied : String :=
  "Cap. 338 Small Claims Tribunal HK$75,000 Jurisdiction & Cap. 338B 4-Tier Filing Fees (5k / 25k / 50k / 75k -> HK$20 / HK$40 / HK$70 / HK$120)"

def sctRepealedBracketWarning : String :=
  "Current Cap. 338 / Cap. 338B brackets are HK$5,000 / HK$25,000 / HK$50,000 / HK$75,000 (HK$20 / HK$40 / HK$70 / HK$120), replacing repealed pre-2018 3k/17k/33k/50k cutoffs."

def evalWithinJurisdiction (inp : SmallClaimsInput) : Bool :=
  if inp.causeOfAction.isExcluded then
    false
  else if inp.isSplitFromLargerCause then
    false
  else if decide (inp.claimAmountCents > sctCeilingCents) && (!inp.abandonExcessTo75k) then
    false
  else
    true

def evalDisqualificationReason (inp : SmallClaimsInput) : Option String :=
  if inp.causeOfAction.isExcluded then
    some s!"excluded_cause_of_action:{inp.causeOfAction.toSlug}"
  else if inp.isSplitFromLargerCause then
    some "prohibited_claim_splitting_s8"
  else if decide (inp.claimAmountCents > sctCeilingCents) && (!inp.abandonExcessTo75k) then
    some "exceeds_75k_ceiling_without_s9_abandonment"
  else
    none

def evalEffectiveClaimCents (withinJur : Bool) (claimAmountCents : Nat) : Nat :=
  if withinJur then
    if claimAmountCents ≤ sctCeilingCents then claimAmountCents else sctCeilingCents
  else
    0

def evalAbandonedExcessCents (withinJur : Bool) (claimAmountCents : Nat) : Nat :=
  if withinJur then
    claimAmountCents - sctCeilingCents
  else
    0

def evalSctFilingFeeFor (inp : SmallClaimsInput) : Nat :=
  let w := evalWithinJurisdiction inp
  if w then evalFilingFeeCents (evalEffectiveClaimCents w inp.claimAmountCents) else 0

def evalSctWitnessFeeFor (inp : SmallClaimsInput) : Nat :=
  if evalWithinJurisdiction inp then inp.witnessSummonsCount * witnessSummonsUnitFeeCents else 0

def evalSctTotalFeeFor (inp : SmallClaimsInput) : Nat :=
  if evalWithinJurisdiction inp then evalSctFilingFeeFor inp + evalSctWitnessFeeFor inp else 0

def evalSctWarningFor (inp : SmallClaimsInput) : Option String :=
  let w := evalWithinJurisdiction inp
  let eff := evalEffectiveClaimCents w inp.claimAmountCents
  let hits : Bool :=
    w &&
      (decide (300000 < eff && eff ≤ 500000) ||
        decide (1700000 < eff && eff ≤ 2500000) ||
        decide (3300000 < eff && eff ≤ 5000000) ||
        decide (eff > 5000000))
  if hits then some sctRepealedBracketWarning else none

def evalSmallClaims (inp : SmallClaimsInput) : SmallClaimsResult :=
  {
    withinJurisdiction := evalWithinJurisdiction inp
    disqualificationReason := evalDisqualificationReason inp
    claimAmountCents := inp.claimAmountCents
    effectiveClaimCents := evalEffectiveClaimCents (evalWithinJurisdiction inp) inp.claimAmountCents
    abandonedExcessCents := evalAbandonedExcessCents (evalWithinJurisdiction inp) inp.claimAmountCents
    filingFeeCents := evalSctFilingFeeFor inp
    witnessSummonsFeeCents := evalSctWitnessFeeFor inp
    totalInitialFeeCents := evalSctTotalFeeFor inp
    legalRepresentationPermitted := false
    staleWeightWarning := evalSctWarningFor inp
  }

/--
  Theorem 1 (Principal-claim conservation & HK$75,000 ceiling):
  Whenever `withinJurisdiction = true`, `effectiveClaimCents ≤ 7500000` and
  `effectiveClaimCents + abandonedExcessCents = claimAmountCents`.
-/
theorem sct_claim_conservation_and_75k_ceiling
    (inp : SmallClaimsInput)
    (hJur : (evalSmallClaims inp).withinJurisdiction = true) :
    let r := evalSmallClaims inp
    r.effectiveClaimCents ≤ 7500000 ∧
      r.effectiveClaimCents + r.abandonedExcessCents = r.claimAmountCents := by
  have hW : evalWithinJurisdiction inp = true := hJur
  dsimp [evalSmallClaims]
  rw [hW]
  unfold evalEffectiveClaimCents evalAbandonedExcessCents
  simp only [↓reduceIte]
  by_cases hLe : inp.claimAmountCents ≤ sctCeilingCents
  · rw [ite_eq_left hLe, Nat.sub_eq_zero_of_le hLe, Nat.add_zero]
    exact ⟨hLe, rfl⟩
  · rw [ite_eq_right hLe]
    have hGe : sctCeilingCents ≤ inp.claimAmountCents := Nat.le_of_not_le hLe
    exact ⟨Nat.le_refl sctCeilingCents, Nat.add_sub_of_le hGe⟩

/--
  Theorem 2 (Cap. 338 s.8 anti-splitting overrides s.9 abandonment; excluded causes take precedence):
  For any permitted cause of action (`isExcluded = false`), `isSplitFromLargerCause = true` forces
  `withinJurisdiction = false`, `disqualificationReason = some "prohibited_claim_splitting_s8"`,
  and `totalInitialFeeCents = 0` regardless of `claimAmountCents` or `abandonExcessTo75k`; while
  an excluded cause of action overrides `s.8` with `excluded_cause_of_action:<cause>`.
-/
theorem s8_anti_splitting_overrides_s9_abandonment
    (inp : SmallClaimsInput) :
    (inp.causeOfAction.isExcluded = false →
      inp.isSplitFromLargerCause = true →
        let r := evalSmallClaims inp
        r.withinJurisdiction = false ∧
          r.disqualificationReason = some "prohibited_claim_splitting_s8" ∧
          r.totalInitialFeeCents = 0) ∧
    (inp.causeOfAction.isExcluded = true →
      let r := evalSmallClaims inp
      r.withinJurisdiction = false ∧
        r.disqualificationReason = some s!"excluded_cause_of_action:{inp.causeOfAction.toSlug}" ∧
        r.totalInitialFeeCents = 0) := by
  constructor
  · intro hPerm hSplit
    have hW : evalWithinJurisdiction inp = false := by
      unfold evalWithinJurisdiction
      simp [hPerm, hSplit]
    have hD : evalDisqualificationReason inp = some "prohibited_claim_splitting_s8" := by
      unfold evalDisqualificationReason
      simp [hPerm, hSplit]
    refine ⟨hW, hD, ?_⟩
    dsimp [evalSmallClaims, evalSctTotalFeeFor]
    rw [hW]
    rfl
  · intro hExcl
    have hW : evalWithinJurisdiction inp = false := by
      unfold evalWithinJurisdiction
      simp [hExcl]
    have hD : evalDisqualificationReason inp = some s!"excluded_cause_of_action:{inp.causeOfAction.toSlug}" := by
      unfold evalDisqualificationReason
      simp [hExcl]
    refine ⟨hW, hD, ?_⟩
    dsimp [evalSmallClaims, evalSctTotalFeeFor]
    rw [hW]
    rfl

/--
  Theorem 3 (Cap. 338B 4-tier filing fee monotonicity, whole-dollar bounds & witness-summons additivity):
  For `1 ≤ c1 ≤ c2 ≤ 7500000`, `2000 ≤ evalFilingFeeCents c1 ≤ evalFilingFeeCents c2 ≤ 12000` and
  `evalFilingFeeCents c1 % 100 = 0`; and whenever `withinJurisdiction = true`,
  `totalInitialFeeCents = filingFeeCents + witnessSummonsCount * 3300`.
-/
theorem cap338b_filing_fee_monotone_and_bounded
    (c1 c2 : Nat)
    (h1 : 1 ≤ c1) (h12 : c1 ≤ c2) (h2 : c2 ≤ 7500000)
    (inp : SmallClaimsInput) :
    2000 ≤ evalFilingFeeCents c1 ∧
      evalFilingFeeCents c1 ≤ evalFilingFeeCents c2 ∧
      evalFilingFeeCents c2 ≤ 12000 ∧
      evalFilingFeeCents c1 % 100 = 0 ∧
      ((evalSmallClaims inp).withinJurisdiction = true →
        (evalSmallClaims inp).totalInitialFeeCents =
          (evalSmallClaims inp).filingFeeCents + inp.witnessSummonsCount * 3300) := by
  have _ : 1 ≤ c1 ∧ c2 ≤ 7500000 := ⟨h1, h2⟩
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · unfold evalFilingFeeCents
    by_cases hA : c1 ≤ 500000
    · simp [hA]
    · by_cases hB : c1 ≤ 2500000
      · simp [hA, hB]
      · by_cases hC : c1 ≤ 5000000 <;> simp [hA, hB, hC]
  · unfold evalFilingFeeCents
    by_cases hA1 : c1 ≤ 500000
    · by_cases hA2 : c2 ≤ 500000
      · simp [hA1, hA2]
      · by_cases hB2 : c2 ≤ 2500000
        · simp [hA1, hA2, hB2]
        · by_cases hC2 : c2 ≤ 5000000 <;> simp [hA1, hA2, hB2, hC2]
    · have hA2 : ¬ (c2 ≤ 500000) := by omega
      by_cases hB1 : c1 ≤ 2500000
      · by_cases hB2 : c2 ≤ 2500000
        · simp [hA1, hA2, hB1, hB2]
        · by_cases hC2 : c2 ≤ 5000000 <;> simp [hA1, hA2, hB1, hB2, hC2]
      · have hB2 : ¬ (c2 ≤ 2500000) := by omega
        by_cases hC1 : c1 ≤ 5000000
        · by_cases hC2 : c2 ≤ 5000000 <;> simp [hA1, hA2, hB1, hB2, hC1, hC2]
        · have hC2 : ¬ (c2 ≤ 5000000) := by omega
          simp [hA1, hA2, hB1, hB2, hC1, hC2]
  · unfold evalFilingFeeCents
    by_cases hA : c2 ≤ 500000
    · simp [hA]
    · by_cases hB : c2 ≤ 2500000
      · simp [hA, hB]
      · by_cases hC : c2 ≤ 5000000 <;> simp [hA, hB, hC]
  · unfold evalFilingFeeCents
    by_cases hA : c1 ≤ 500000
    · simp [hA]
    · by_cases hB : c1 ≤ 2500000
      · simp [hA, hB]
      · by_cases hC : c1 ≤ 5000000 <;> simp [hA, hB, hC]
  · intro hJur
    have hW : evalWithinJurisdiction inp = true := hJur
    dsimp [evalSmallClaims, evalSctTotalFeeFor, evalSctWitnessFeeFor]
    rw [hW]
    simp [witnessSummonsUnitFeeCents]

/--
  Theorem 4 (Cap. 338 s.9 excess abandonment rescue at HK$75,000 max tier):
  For any permitted, non-split claim with `claimAmountCents > 7500000`,
  `withinJurisdiction = abandonExcessTo75k`, and when `abandonExcessTo75k = true`,
  `effectiveClaimCents = 7500000` and `filingFeeCents = 12000` (`HK$120`).
-/
theorem s9_abandonment_rescues_over_75k_at_max_tier
    (inp : SmallClaimsInput)
    (hPerm : inp.causeOfAction.isExcluded = false)
    (hNoSplit : inp.isSplitFromLargerCause = false)
    (hOver : inp.claimAmountCents > sctCeilingCents) :
    let r := evalSmallClaims inp
    r.withinJurisdiction = inp.abandonExcessTo75k ∧
      (inp.abandonExcessTo75k = true →
        r.effectiveClaimCents = 7500000 ∧
          r.filingFeeCents = 12000) := by
  have hGt : decide (inp.claimAmountCents > sctCeilingCents) = true :=
    decide_eq_true hOver
  have hW : evalWithinJurisdiction inp = inp.abandonExcessTo75k := by
    unfold evalWithinJurisdiction
    rw [hPerm, hNoSplit, hGt]
    cases inp.abandonExcessTo75k <;> rfl
  refine ⟨hW, ?_⟩
  intro hAb
  have hWTrue : evalWithinJurisdiction inp = true := by rw [hW, hAb]
  have hNotLe : ¬ (inp.claimAmountCents ≤ sctCeilingCents) :=
    Nat.not_le_of_gt hOver
  have hEff : evalEffectiveClaimCents (evalWithinJurisdiction inp) inp.claimAmountCents = 7500000 := by
    rw [hWTrue]
    unfold evalEffectiveClaimCents
    simp only [↓reduceIte, ite_eq_right hNotLe]
    rfl
  refine ⟨hEff, ?_⟩
  dsimp only [evalSmallClaims, evalSctFilingFeeFor]
  rw [hEff, hWTrue]
  decide

/--
  Theorem 5 (Cap. 338 s.19 unconditional bar on legal representation):
  `legalRepresentationPermitted` is unconditionally `false` for all inputs.
-/
theorem s19_legal_representation_unconditionally_false (inp : SmallClaimsInput) :
    (evalSmallClaims inp).legalRepresentationPermitted = false := by
  rfl

end HKRules.Rules.Cap338.SmallClaims
