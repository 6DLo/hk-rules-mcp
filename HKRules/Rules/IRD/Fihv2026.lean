/-
  HKRules.Rules.IRD.Fihv2026
  Inland Revenue Ordinance (Cap. 112) ss.40AV-40AW and Schedule 16E as amended on
  9 December 2026 (retroactive to 1 April 2025 / Year of Assessment 2025/26):
  - Family-owned Investment Holding Vehicle (FIHV) and Family-owned Special Purpose Entity (FSPE)
    0% Profits Tax concession across 21 Schedule 16C qualifying asset classes
  - >= 95% (`9500` bps) standard family beneficial ownership gate vs. Cap. 112 s.88 tax-exempt
    charity carve-out (`0 < charity <= 25%`, `family >= 75%`, `family + charity >= 95%`)
  - HK$240,000,000 (`24,000,000,000` cents) Schedule 16C minimum NAV (SAVR) tested across
    the current or either of the 2 immediately preceding basis periods, across up to 50 FIHVs
  - Eligible Single Family Office (SFO) Hong Kong substance (`>= 2` qualified FTEs and
    `>= HK$2,000,000` annual Hong Kong operating expenditure)
  - 9 Dec 2026 Committee Stage Amendments: uncapped HK-managed precious metals, abolition of
    the 5% incidental income taint cliff, non-tainting isolation of overseas-managed sleeves,
    and specific `>= 20%` (`2000` bps) or associate/controller HK bullion-dealer round-tripping
    attribution isolated strictly to the precious-metals profit sleeve
-/

import HKRules.Kernel.Money

namespace HKRules.Rules.IRD.Fihv2026

open HKRules.Kernel.Money

def fihvStandardFamilyMinBps : Nat := 9500
def fihvCharityFamilyMinBps : Nat := 7500
def fihvCharityS88MaxBps : Nat := 2500
def fihvCharityCombinedMinBps : Nat := 9500
def savrMinNavCents : Cents := 24000000000
def sfoMinEmployees : Nat := 2
def sfoMinOpexCents : Cents := 200000000
def fihvMaxVehiclesUnderSfo : Nat := 50
def bullionRoundtripThresholdBps : Nat := 2000
def corporateStandardProfitsTaxBps : Nat := 1650
def fullBps : Nat := 10000

def fihvRegimeApplied : String :=
  "Cap. 112 ss.40AV-40AW & Schedule 16E FIHV/FSPE 0% Profits Tax Concession (9 Dec 2026 Amendment Ordinance: 21 Schedule 16C classes, uncapped precious metals, 5% incidental cap abolished, 20% HK bullion round-tripping attribution)"

def fihvBullionRoundtripWarning : String :=
  "While the 9 Dec 2026 CSA removed the 20% portfolio cap on FIHV precious metals, the specific anti-round-tripping provision attributes the precious-metal profit share back to an HK bullion-trading family member (>=20% interest or associate/controller)."

def fihvUncappedMetalsWarning : String :=
  "9 Dec 2026 Committee Stage Amendments deleted the June 2026 Bill's draft 20% precious-metals cap and abolished the 5% incidental interest cap for Schedule 16E FIHVs from YoA 2025/26."

def fihvSavrLookbackWarning : String :=
  "Schedule 16E tests the HK$240M minimum NAV requirement across the current or either of the 2 immediately preceding basis periods, preserving eligibility through temporary drawdowns."

structure Fihv2026Input where
  familyOwnershipBps : Nat
  s88CharityOwnershipBps : Nat := 0
  fihvCountUnderSfo : Nat := 1
  currentNavCents : Cents
  priorYr1NavCents : Cents := 0
  priorYr2NavCents : Cents := 0
  sfoHkQualifiedEmployees : Nat
  sfoHkOpexCents : Cents
  hkManagedSch16cNonBullionProfitCents : Cents
  hkManagedPreciousMetalsProfitCents : Cents := 0
  overseasManagedSleeveProfitCents : Cents := 0
  hkBullionDealerInterestBps : Nat := 0
  hkBullionDealerIsAssociateOrController : Bool := false
  deriving Repr, DecidableEq

structure Fihv2026Result where
  ownershipTestPassed : Bool
  savr240mPassed : Bool
  savr3yrMaxNavCents : Cents
  sfoSubstancePassed : Bool
  fihvCap50Passed : Bool
  eligible : Bool
  fihvExemptProfitCents : Cents
  overseasNonExemptSleeveCents : Cents
  bullionRoundtripAttributedCents : Cents
  netTaxFreeProfitCents : Cents
  corporateTaxSavedAt165pctCents : Cents
  staleWeightWarning : Option String
  deriving Repr, DecidableEq

/-- Validate CLI and API input domain invariants matching `cap112_fihv_2026.py`. -/
def validateFihv2026Input (inp : Fihv2026Input) : Except String Unit :=
  if inp.familyOwnershipBps > fullBps || inp.s88CharityOwnershipBps > fullBps then
    .error "Ownership basis points must be in 0..10000."
  else if inp.familyOwnershipBps + inp.s88CharityOwnershipBps > fullBps then
    .error "family_ownership_bps + s88_charity_ownership_bps cannot exceed 10000 bps (100%)."
  else if inp.hkBullionDealerInterestBps > fullBps then
    .error "hk_bullion_dealer_interest_bps must be in 0..10000."
  else if inp.fihvCountUnderSfo < 1 then
    .error "fihv_count_under_sfo must be >= 1."
  else
    .ok ()

/-- Binary maximum on `Nat` avoiding deep WHNF unfolding of large constants. -/
def max2Nat (a b : Nat) : Nat :=
  if a ≤ b then b else a

/-- Three-period maximum Schedule 16C NAV across current and two immediately preceding basis periods. -/
def evalSavr3yrMaxNavCents (curr p1 p2 : Cents) : Cents :=
  max2Nat curr (max2Nat p1 p2)

/-- Schedule 16E family ownership test (`>= 95%` standard or `75%/25%` s.88 charity split). -/
def evalOwnershipTestPassed (familyBps charityBps : Nat) : Bool :=
  decide (fihvStandardFamilyMinBps ≤ familyBps) ||
    (decide (0 < charityBps) &&
      (decide (charityBps ≤ fihvCharityS88MaxBps) &&
        (decide (fihvCharityFamilyMinBps ≤ familyBps) &&
          decide (fihvCharityCombinedMinBps ≤ familyBps + charityBps))))

/-- Schedule 16E 3-year HK$240M SAVR minimum NAV look-back test. -/
def evalSavr240mPassed (curr p1 p2 : Cents) : Bool :=
  decide (savrMinNavCents ≤ evalSavr3yrMaxNavCents curr p1 p2)

/-- Eligible Single Family Office Hong Kong substance gate (`>= 2` FTEs and `>= HK$2M` OPEX). -/
def evalSfoSubstancePassed (employees : Nat) (opexCents : Cents) : Bool :=
  decide (sfoMinEmployees ≤ employees) && decide (sfoMinOpexCents ≤ opexCents)

/-- Schedule 16E 50-vehicle cap across FIHVs managed by the same Single Family Office. -/
def evalFihvCap50Passed (fihvCount : Nat) : Bool :=
  decide (fihvCount ≤ fihvMaxVehiclesUnderSfo)

/-- Aggregate Schedule 16E FIHV eligibility predicate. -/
def evalFihvEligible (inp : Fihv2026Input) : Bool :=
  evalOwnershipTestPassed inp.familyOwnershipBps inp.s88CharityOwnershipBps &&
    evalSavr240mPassed inp.currentNavCents inp.priorYr1NavCents inp.priorYr2NavCents &&
    evalSfoSubstancePassed inp.sfoHkQualifiedEmployees inp.sfoHkOpexCents &&
    evalFihvCap50Passed inp.fihvCountUnderSfo

/-- Specific 2026 HK bullion-dealer round-tripping trigger (`>= 20%` interest or associate/controller with `> 0` bps). -/
def evalBullionRoundtripTriggered (dealerBps : Nat) (isAssoc : Bool) : Bool :=
  decide (bullionRoundtripThresholdBps ≤ dealerBps) ||
    (isAssoc && decide (0 < dealerBps))

/-- Evaluate Cap. 112 ss.40AV-40AW & Schedule 16E FIHV/FSPE 0% Profits Tax concession (2026 reform). -/
def evalFihv2026 (inp : Fihv2026Input) : Fihv2026Result :=
  let ownershipOk := evalOwnershipTestPassed inp.familyOwnershipBps inp.s88CharityOwnershipBps
  let max3yrNav := evalSavr3yrMaxNavCents inp.currentNavCents inp.priorYr1NavCents inp.priorYr2NavCents
  let savrOk := evalSavr240mPassed inp.currentNavCents inp.priorYr1NavCents inp.priorYr2NavCents
  let substanceOk := evalSfoSubstancePassed inp.sfoHkQualifiedEmployees inp.sfoHkOpexCents
  let cap50Ok := evalFihvCap50Passed inp.fihvCountUnderSfo
  let elig := evalFihvEligible inp
  let fihvExempt :=
    if elig then
      inp.hkManagedSch16cNonBullionProfitCents + inp.hkManagedPreciousMetalsProfitCents
    else
      0
  let bullionTrig := evalBullionRoundtripTriggered inp.hkBullionDealerInterestBps inp.hkBullionDealerIsAssociateOrController
  let bullionAttributed :=
    if elig then
      if bullionTrig then
        (inp.hkManagedPreciousMetalsProfitCents * inp.hkBullionDealerInterestBps) / fullBps
      else
        0
    else
      0
  let netTaxFree :=
    if elig then
      fihvExempt - bullionAttributed
    else
      0
  let corpTaxSaved :=
    if elig then
      (netTaxFree * corporateStandardProfitsTaxBps) / fullBps
    else
      0
  let warning :=
    if elig && decide (0 < bullionAttributed) then
      some fihvBullionRoundtripWarning
    else if elig && decide (fihvExempt < inp.hkManagedPreciousMetalsProfitCents * 5) then
      some fihvUncappedMetalsWarning
    else if elig && decide (inp.currentNavCents < savrMinNavCents) && decide (savrMinNavCents ≤ max3yrNav) then
      some fihvSavrLookbackWarning
    else
      none
  {
    ownershipTestPassed := ownershipOk
    savr240mPassed := savrOk
    savr3yrMaxNavCents := max3yrNav
    sfoSubstancePassed := substanceOk
    fihvCap50Passed := cap50Ok
    eligible := elig
    fihvExemptProfitCents := fihvExempt
    overseasNonExemptSleeveCents := inp.overseasManagedSleeveProfitCents
    bullionRoundtripAttributedCents := bullionAttributed
    netTaxFreeProfitCents := netTaxFree
    corporateTaxSavedAt165pctCents := corpTaxSaved
    staleWeightWarning := warning
  }

private theorem le_max2Nat_iff (k x y : Nat) :
    k ≤ max2Nat x y ↔ k ≤ x ∨ k ≤ y := by
  unfold max2Nat
  by_cases h : x ≤ y
  · simp only [h, ↓reduceIte]
    constructor
    · intro hky
      exact Or.inr hky
    · intro hOr
      cases hOr with
      | inl hkx => exact Nat.le_trans hkx h
      | inr hky => exact hky
  · simp only [h, ↓reduceIte]
    have hyx : y ≤ x := Nat.le_of_not_le h
    constructor
    · intro hkx
      exact Or.inl hkx
    · intro hOr
      cases hOr with
      | inl hkx => exact hkx
      | inr hky => exact Nat.le_trans hky hyx

private theorem mul_div_le_left_of_le (m bps d : Nat) (hd : 0 < d) (hBps : bps ≤ d) :
    (m * bps) / d ≤ m := by
  have hMul : m * bps ≤ m * d := Nat.mul_le_mul_left m hBps
  have hDiv : (m * bps) / d ≤ (m * d) / d := Nat.div_le_div_right hMul
  rw [Nat.mul_div_left m hd] at hDiv
  exact hDiv

private theorem le_add_sub_of_le (a b c : Nat) (h : c ≤ b) :
    a ≤ (a + b) - c := by
  have h2 : (a + (b - c)) + c = a + b := by
    rw [Nat.add_assoc, Nat.sub_add_cancel h]
  rw [← h2, Nat.add_sub_cancel]
  exact Nat.le_add_right a (b - c)

private theorem bullion_triggered_zero_bps (isAssoc : Bool) :
    evalBullionRoundtripTriggered 0 isAssoc = false := by
  unfold evalBullionRoundtripTriggered bullionRoundtripThresholdBps
  cases isAssoc <;> decide

/--
  Theorem 1 (`fihv_uncapped_precious_metals_and_no_5pct_taint_cliff`):
  When an FIHV satisfies the Schedule 16E eligibility gates and has zero HK bullion-dealer
  beneficial ownership (`hkBullionDealerInterestBps = 0`), 100% of HK-managed Schedule 16C
  non-bullion profits plus 100% of uncapped HK-managed precious-metals profits are exempt
  with zero bullion round-tripping clawback and no 5% taint cliff.
-/
theorem fihv_uncapped_precious_metals_and_no_5pct_taint_cliff
    (inp : Fihv2026Input)
    (hElig : (evalFihv2026 inp).eligible = true)
    (hZeroDealer : inp.hkBullionDealerInterestBps = 0) :
    (evalFihv2026 inp).fihvExemptProfitCents =
        inp.hkManagedSch16cNonBullionProfitCents + inp.hkManagedPreciousMetalsProfitCents ∧
      (evalFihv2026 inp).bullionRoundtripAttributedCents = 0 ∧
      (evalFihv2026 inp).netTaxFreeProfitCents =
        inp.hkManagedSch16cNonBullionProfitCents + inp.hkManagedPreciousMetalsProfitCents := by
  have hE : evalFihvEligible inp = true := hElig
  have hTrig :
      evalBullionRoundtripTriggered inp.hkBullionDealerInterestBps inp.hkBullionDealerIsAssociateOrController =
        false := by
    rw [hZeroDealer]
    exact bullion_triggered_zero_bps inp.hkBullionDealerIsAssociateOrController
  dsimp [evalFihv2026]
  rw [hE, hTrig]
  dsimp
  exact ⟨rfl, rfl, Nat.sub_zero _⟩

/--
  Theorem 2 (`fihv_savr_3yr_lookback_rescues_drawdown`):
  Schedule 16E HK$240M minimum NAV (`savr240mPassed`) passes if and only if at least one of
  the current basis period or either of the two immediately preceding basis periods meets or
  exceeds `savrMinNavCents`.
-/
theorem fihv_savr_3yr_lookback_rescues_drawdown (inp : Fihv2026Input) :
    (evalFihv2026 inp).savr240mPassed = true ↔
      (savrMinNavCents ≤ inp.currentNavCents ∨
        savrMinNavCents ≤ inp.priorYr1NavCents ∨
        savrMinNavCents ≤ inp.priorYr2NavCents) := by
  dsimp [evalFihv2026]
  unfold evalSavr240mPassed
  rw [decide_eq_true_eq]
  unfold evalSavr3yrMaxNavCents
  rw [le_max2Nat_iff, le_max2Nat_iff]

/--
  Theorem 3 (`fihv_bullion_roundtrip_isolates_non_bullion_sleeve`):
  Whenever `hkBullionDealerInterestBps <= 10000`, specific HK bullion-dealer round-tripping
  attribution never exceeds the precious-metals profit sleeve, and for any eligible FIHV
  the entire non-bullion Schedule 16C profit sleeve remains protected inside `netTaxFreeProfitCents`.
-/
theorem fihv_bullion_roundtrip_isolates_non_bullion_sleeve
    (inp : Fihv2026Input)
    (hBps : inp.hkBullionDealerInterestBps ≤ fullBps) :
    (evalFihv2026 inp).bullionRoundtripAttributedCents ≤ inp.hkManagedPreciousMetalsProfitCents ∧
      ((evalFihv2026 inp).eligible = true →
        inp.hkManagedSch16cNonBullionProfitCents ≤ (evalFihv2026 inp).netTaxFreeProfitCents) := by
  have hd : 0 < fullBps := by unfold fullBps; decide
  have hShare :
      (inp.hkManagedPreciousMetalsProfitCents * inp.hkBullionDealerInterestBps) / fullBps ≤
        inp.hkManagedPreciousMetalsProfitCents :=
    mul_div_le_left_of_le inp.hkManagedPreciousMetalsProfitCents inp.hkBullionDealerInterestBps fullBps hd hBps
  dsimp [evalFihv2026]
  cases hE : evalFihvEligible inp
  · dsimp
    constructor
    · exact Nat.zero_le _
    · intro hFalse
      cases hFalse
  · dsimp
    cases evalBullionRoundtripTriggered inp.hkBullionDealerInterestBps inp.hkBullionDealerIsAssociateOrController
    · dsimp
      constructor
      · exact Nat.zero_le _
      · intro _
        exact le_add_sub_of_le
          inp.hkManagedSch16cNonBullionProfitCents
          inp.hkManagedPreciousMetalsProfitCents
          0
          (Nat.zero_le _)
    · dsimp
      constructor
      · exact hShare
      · intro _
        exact le_add_sub_of_le
          inp.hkManagedSch16cNonBullionProfitCents
          inp.hkManagedPreciousMetalsProfitCents
          ((inp.hkManagedPreciousMetalsProfitCents * inp.hkBullionDealerInterestBps) / fullBps)
          hShare

/--
  Theorem 4 (`fihv_overseas_sleeve_non_tainting`):
  Under the 2026 asset-level HK sleeve isolation rule, varying `overseasManagedSleeveProfitCents`
  leaves FIHV eligibility, HK exempt profits, bullion round-tripping attribution, net tax-free
  profits, and 16.5% corporate Profits Tax savings strictly invariant.
-/
theorem fihv_overseas_sleeve_non_tainting (inp : Fihv2026Input) (ov : Cents) :
    let r1 := evalFihv2026 inp
    let r2 := evalFihv2026 { inp with overseasManagedSleeveProfitCents := ov }
    r2.eligible = r1.eligible ∧
      r2.fihvExemptProfitCents = r1.fihvExemptProfitCents ∧
      r2.bullionRoundtripAttributedCents = r1.bullionRoundtripAttributedCents ∧
      r2.netTaxFreeProfitCents = r1.netTaxFreeProfitCents ∧
      r2.corporateTaxSavedAt165pctCents = r1.corporateTaxSavedAt165pctCents := by
  exact ⟨rfl, rfl, rfl, rfl, rfl⟩

/--
  Theorem 5 (`fihv_s88_charity_75_25_carveout_sound`):
  `ownershipTestPassed` holds if and only if either standard `>= 95%` (`9500` bps) family
  ownership is satisfied or the Cap. 112 s.88 charity carve-out (`0 < charity <= 2500` bps,
  `family >= 7500` bps, and `family + charity >= 9500` bps) is satisfied.
-/
theorem fihv_s88_charity_75_25_carveout_sound (inp : Fihv2026Input) :
    (evalFihv2026 inp).ownershipTestPassed = true ↔
      (fihvStandardFamilyMinBps ≤ inp.familyOwnershipBps ∨
        (0 < inp.s88CharityOwnershipBps ∧
          inp.s88CharityOwnershipBps ≤ fihvCharityS88MaxBps ∧
          fihvCharityFamilyMinBps ≤ inp.familyOwnershipBps ∧
          fihvCharityCombinedMinBps ≤ inp.familyOwnershipBps + inp.s88CharityOwnershipBps)) := by
  dsimp [evalFihv2026, evalOwnershipTestPassed]
  rw [
    Bool.or_eq_true,
    Bool.and_eq_true,
    Bool.and_eq_true,
    Bool.and_eq_true,
    decide_eq_true_eq,
    decide_eq_true_eq,
    decide_eq_true_eq,
    decide_eq_true_eq,
    decide_eq_true_eq
  ]

end HKRules.Rules.IRD.Fihv2026
