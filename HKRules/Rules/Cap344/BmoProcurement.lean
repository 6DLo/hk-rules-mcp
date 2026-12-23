/-
  HKRules.Rules.Cap344.BmoProcurement
  Clean-room formalization of the Building Management Ordinance (Cap. 344) ss. 20A, 27 & Schs. 6A-6C
  procurement tiers, large-scale maintenance project (LSMP) classification, general meeting quorum,
  in-person voting floor, and CPA audit gates, mirroring `eval_cap344_bmo_procurement` in
  `hk_rules_mcp/rules/cap344_bmo_procurement.py` (issue #162):
  - Pre/post 2025-07-13 effective-date routing (`pre_2025-07-13_s20a` vs `2025-07-13_amended`)
  - 3-year average reference expenditure (post-2025, budget fallback) vs single-year budget (pre-2025)
  - Exact cross-multiplied >20% reference check (`amount * 5 * refYears > refSum`)
  - Tender tiers: 0 (<= HK$10,000), 3 (> HK$10,000..HK$200,000), 5 (> HK$200,000)
  - LSMP: post-2025, `building_maintenance_or_works`, and `amount > HK$30,000 * eligibleFlats`
  - General meeting 10% quorum `ceil(10% * totalOwners)` and LSMP in-person floor
    `min(ceil(5% * totalOwners), 100)` excluding proxies
  - s.27 CPA audit: post-2025 `auditBasis > HK$500,000`; pre-2025 `eligibleFlats > 50`

  The `covered_until` date (`2027-03-31`) lives in `facts/cap344_bmo_procurement.json`, so the Python
  plugin applies the `tier1_official_vectors` step-down past that horizon via
  `apply_schedule_coverage_guard`.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap344.BmoProcurement

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Statutory Parameters -/

/-- Commencement date of the 2024 Building Management (Amendment) Ordinance procurement regime. -/
def amendmentCommencementDate : YMD := { year := 2025, month := 7, day := 13 }

/-- HK$10,000 floor (in cents) above which 3 tenders are required. -/
def threeTenderFloorCents : Nat := 1000000

/-- Minimum tender count above HK$10,000 up to HK$200,000. -/
def threeTenderMinCount : Nat := 3

/-- HK$200,000 floor (in cents) above which 5 tenders are required. -/
def fiveTenderFloorCents : Nat := 20000000

/-- Minimum tender count above HK$200,000. -/
def fiveTenderMinCount : Nat := 5

/-- Denominator multiplier for the 20% high-value reference test (`1/5`). -/
def twentyPctDenomMult : Nat := 5

/-- Maximum lookback financial years for post-2025 average expenditure. -/
def maxLookbackYears : Nat := 3

/-- HK$30,000 per-flat threshold (in cents) for post-2025 LSMP classification. -/
def lsmpUnitCents : Nat := 3000000

/-- LSMP in-person voting percentage numerator (5%). -/
def inPersonNum : Nat := 5

/-- LSMP in-person voting percentage denominator (100). -/
def inPersonDen : Nat := 100

/-- Statutory cap on required in-person voting owners for LSMP. -/
def inPersonCapOwners : Nat := 100

/-- General meeting quorum percentage numerator (10%). -/
def quorumNum : Nat := 10

/-- General meeting quorum percentage denominator (100). -/
def quorumDen : Nat := 100

/-- Post-2025 s.27 mandatory CPA audit income/expenditure floor (HK$500,000 in cents). -/
def post2025AuditFloorCents : Nat := 50000000

/-- Pre-2025 s.27 mandatory CPA audit flats floor (50 flats). -/
def pre2025AuditFlatsFloor : Nat := 50

/-- Runtime input bounds matching `hk_rules_mcp/rules/cap344_bmo_procurement.py`. -/
def maxCentsBound : Nat := 10000000000000000
def maxFlatsBound : Nat := 100000
def maxOwnersBound : Nat := 200000

/-! ## Inputs -/

inductive ProcurementSubject where
  | buildingMaintenanceOrWorks
  | cleaningOrSecurity
  | buildingManager
  | generalSuppliesOrServices
  deriving Repr, DecidableEq

def ProcurementSubject.toSlug : ProcurementSubject → String
  | .buildingMaintenanceOrWorks => "building_maintenance_or_works"
  | .cleaningOrSecurity => "cleaning_or_security"
  | .buildingManager => "building_manager"
  | .generalSuppliesOrServices => "general_supplies_or_services"

def ProcurementSubject.all : List ProcurementSubject :=
  [.buildingMaintenanceOrWorks, .cleaningOrSecurity, .buildingManager, .generalSuppliesOrServices]

structure BmoInput where
  procurementDate : YMD
  procurementAmountCents : Nat
  procurementSubject : ProcurementSubject
  pastAnnualExpendituresCents : Option (List Nat)
  annualBudgetCents : Option Nat
  eligibleFlatsExclCarparks : Nat
  totalOwners : Nat
  ownersVotingInPerson : Nat := 0
  ownersVotingByProxy : Nat := 0
  annualIncomeOrExpenditureMaxCents : Option Nat := none
  deriving Repr, DecidableEq

/-! ## Evaluator -/

structure BmoResult where
  isPost2025 : Bool
  scheduleRegime : String
  referenceSumCents : Nat
  referenceYears : Nat
  referenceAmountFloorCents : Nat
  twentyPctReferenceFloorCents : Nat
  exceeds20pctReference : Bool
  lsmpPerFlatThresholdCents : Nat
  isLargeScaleMaintenance : Bool
  procurementCategory : String
  minTendersRequired : Nat
  ocGeneralMeetingResolutionRequired : Bool
  managementCommitteeResolutionSufficient : Bool
  generalMeeting10pctQuorumOwners : Nat
  generalMeetingQuorumMet : Bool
  requiredInPersonVotingOwners : Nat
  inPersonVotingThresholdMet : Bool
  resolutionVotingGatesMet : Bool
  auditBasisCents : Nat
  mandatoryCpaAuditRequired : Bool
  deriving Repr, DecidableEq

/-- Domain validation matching `eval_cap344_bmo_procurement` in Python. -/
def BmoInput.firstError (inp : BmoInput) : Option String :=
  if inp.procurementAmountCents > maxCentsBound then
    some s!"Field 'procurement_amount_cents' out of range (0..{maxCentsBound})."
  else
    let pastErr : Option String :=
      match inp.pastAnnualExpendituresCents with
      | none => none
      | some exps =>
        if exps.length < 1 || exps.length > maxLookbackYears then
          some s!"Field 'past_annual_expenditures_cents' must contain 1 to {maxLookbackYears} items."
        else if exps.any (fun x => decide (x > maxCentsBound)) then
          some s!"Field 'past_annual_expenditures_cents' entry out of range (0..{maxCentsBound})."
        else none
    match pastErr with
    | some e => some e
    | none =>
      if inp.annualBudgetCents.any (fun b => decide (b > maxCentsBound)) then
        some s!"Field 'annual_budget_cents' out of range (0..{maxCentsBound})."
      else if inp.pastAnnualExpendituresCents.isNone && inp.annualBudgetCents.isNone then
        some "At least one of 'past_annual_expenditures_cents' or 'annual_budget_cents' is required."
      else if inp.eligibleFlatsExclCarparks < 1 || inp.eligibleFlatsExclCarparks > maxFlatsBound then
        some s!"Field 'eligible_flats_excl_carparks' out of range (1..{maxFlatsBound})."
      else if inp.totalOwners < 1 || inp.totalOwners > maxOwnersBound then
        some s!"Field 'total_owners' out of range (1..{maxOwnersBound})."
      else if inp.ownersVotingInPerson > maxOwnersBound then
        some s!"Field 'owners_voting_in_person' out of range (0..{maxOwnersBound})."
      else if inp.ownersVotingByProxy > maxOwnersBound then
        some s!"Field 'owners_voting_by_proxy' out of range (0..{maxOwnersBound})."
      else if inp.ownersVotingInPerson + inp.ownersVotingByProxy > inp.totalOwners then
        some "owners_voting_in_person + owners_voting_by_proxy cannot exceed total_owners."
      else if inp.annualIncomeOrExpenditureMaxCents.any (fun a => decide (a > maxCentsBound)) then
        some s!"Field 'annual_income_or_expenditure_max_cents' out of range (0..{maxCentsBound})."
      else none

def computeAuditBasis (inp : BmoInput) : Nat :=
  match inp.annualIncomeOrExpenditureMaxCents with
  | some a => a
  | none =>
    match inp.pastAnnualExpendituresCents with
    | some (first :: _) => first
    | _ => inp.annualBudgetCents.getD 0

def computeReference (inp : BmoInput) (isPost2025 : Bool) : Nat × Nat :=
  if isPost2025 then
    match inp.pastAnnualExpendituresCents with
    | some exps => (exps.sum, exps.length)
    | none => (inp.annualBudgetCents.getD 0, 1)
  else
    match inp.annualBudgetCents with
    | some b => (b, 1)
    | none =>
      match inp.pastAnnualExpendituresCents with
      | some (first :: _) => (first, 1)
      | _ => (0, 1)

def computeCategory (isPost2025 exceeds20 isLsmp : Bool) (amount : Nat) : String :=
  if isLsmp then "large_scale_maintenance"
  else if exceeds20 then
    if isPost2025 then "type_2_high_value" else "pre_2025_s20a_2b_over_20pct_budget"
  else if amount > fiveTenderFloorCents then
    if isPost2025 then "type_1_high_value" else "pre_2025_s20a_over_200k"
  else if amount > threeTenderFloorCents then
    "standard_3_tender_band"
  else
    "petty_below_10k_no_tender"

def computeMinTenders (amount : Nat) : Nat :=
  if amount > fiveTenderFloorCents then fiveTenderMinCount
  else if amount > threeTenderFloorCents then threeTenderMinCount
  else 0

def computeQuorumOwners (totalOwners : Nat) : Nat :=
  (quorumNum * totalOwners + (quorumDen - 1)) / quorumDen

def computeRequiredInPerson (isLsmp : Bool) (totalOwners : Nat) : Nat :=
  if isLsmp then min ((inPersonNum * totalOwners + (inPersonDen - 1)) / inPersonDen) inPersonCapOwners
  else 0

def evalBmoUnchecked (inp : BmoInput) : BmoResult :=
  let isPost := decide (amendmentCommencementDate.toKey ≤ inp.procurementDate.toKey)
  let regime := if isPost then "2025-07-13_amended" else "pre_2025-07-13_s20a"
  let (refSum, refYears) := computeReference inp isPost
  let exceeds20 := decide (inp.procurementAmountCents * twentyPctDenomMult * refYears > refSum)
  let refFloor := refSum / refYears
  let twentyFloor := refSum / (twentyPctDenomMult * refYears)
  let lsmpThreshold := lsmpUnitCents * inp.eligibleFlatsExclCarparks
  let isLsmp :=
    isPost &&
      decide (inp.procurementSubject = .buildingMaintenanceOrWorks) &&
      decide (inp.procurementAmountCents > lsmpThreshold)
  let category := computeCategory isPost exceeds20 isLsmp inp.procurementAmountCents
  let minTenders := computeMinTenders inp.procurementAmountCents
  let gmRequired := if isPost then exceeds20 || isLsmp else exceeds20
  let quorumOwners := computeQuorumOwners inp.totalOwners
  let quorumMet := decide (inp.ownersVotingInPerson + inp.ownersVotingByProxy ≥ quorumOwners)
  let reqInPerson := computeRequiredInPerson isLsmp inp.totalOwners
  let inPersonMet := decide (inp.ownersVotingInPerson ≥ reqInPerson)
  let gatesMet := if gmRequired then quorumMet && inPersonMet else true
  let auditBasis := computeAuditBasis inp
  let auditRequired :=
    if isPost then decide (auditBasis > post2025AuditFloorCents)
    else decide (inp.eligibleFlatsExclCarparks > pre2025AuditFlatsFloor)
  {
    isPost2025 := isPost
    scheduleRegime := regime
    referenceSumCents := refSum
    referenceYears := refYears
    referenceAmountFloorCents := refFloor
    twentyPctReferenceFloorCents := twentyFloor
    exceeds20pctReference := exceeds20
    lsmpPerFlatThresholdCents := lsmpThreshold
    isLargeScaleMaintenance := isLsmp
    procurementCategory := category
    minTendersRequired := minTenders
    ocGeneralMeetingResolutionRequired := gmRequired
    managementCommitteeResolutionSufficient := !gmRequired
    generalMeeting10pctQuorumOwners := quorumOwners
    generalMeetingQuorumMet := quorumMet
    requiredInPersonVotingOwners := reqInPerson
    inPersonVotingThresholdMet := inPersonMet
    resolutionVotingGatesMet := gatesMet
    auditBasisCents := auditBasis
    mandatoryCpaAuditRequired := auditRequired
  }

/-- `hk_cap344_bmo_procurement_eval`: first domain error, or the evaluated receipt. -/
def evalBmo (inp : BmoInput) : Except String BmoResult :=
  match inp.firstError with
  | some err => .error err
  | none => .ok (evalBmoUnchecked inp)

/-! ## Helper Lemmas -/

private theorem eval_ok_iff (inp : BmoInput) (r : BmoResult) :
    evalBmo inp = .ok r ↔ inp.firstError = none ∧ evalBmoUnchecked inp = r := by
  unfold evalBmo
  cases inp.firstError <;> simp

private theorem computeReference_years_pos (inp : BmoInput) (hOk : inp.firstError = none)
    (isPost : Bool) : 1 ≤ (computeReference inp isPost).2 := by
  unfold BmoInput.firstError at hOk
  split at hOk
  · simp at hOk
  · cases hP : inp.pastAnnualExpendituresCents with
    | none =>
      cases hB : inp.annualBudgetCents with
      | none => simp [hP, hB] at hOk
      | some b =>
        cases isPost <;> simp [computeReference, hP, hB]
    | some exps =>
      cases exps with
      | nil => simp [hP] at hOk
      | cons x xs =>
        cases isPost with
        | true => simp [computeReference, hP]
        | false =>
          cases hB : inp.annualBudgetCents <;> simp [computeReference, hP, hB]

/-! ## Statutory Theorems -/

/-- Exact pre/post `2025-07-13` regime routing: commencement separates `2025-07-13_amended` from
    `pre_2025-07-13_s20a`, post-2025 uses `pastAnnualExpendituresCents` (sum / years) with budget
    fallback, pre-2025 uses `annualBudgetCents` with first-year expenditure fallback, and pre-2025
    never classifies a procurement as LSMP. -/
theorem regime_routing_at_2025_07_13 (inp : BmoInput) (r : BmoResult) (h : evalBmo inp = .ok r) :
    (r.isPost2025 = true ↔ amendmentCommencementDate.toKey ≤ inp.procurementDate.toKey) ∧
      (r.scheduleRegime =
        if amendmentCommencementDate.toKey ≤ inp.procurementDate.toKey then "2025-07-13_amended"
        else "pre_2025-07-13_s20a") ∧
      (r.isPost2025 = false → r.isLargeScaleMaintenance = false) ∧
      (r.isPost2025 = true → ∀ exps, inp.pastAnnualExpendituresCents = some exps →
        r.referenceSumCents = exps.sum ∧ r.referenceYears = exps.length) ∧
      (r.isPost2025 = false → ∀ b, inp.annualBudgetCents = some b →
        r.referenceSumCents = b ∧ r.referenceYears = 1) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  refine ⟨by simp [evalBmoUnchecked], ?_, ?_, ?_, ?_⟩
  · by_cases hd : amendmentCommencementDate.toKey ≤ inp.procurementDate.toKey <;>
      simp [evalBmoUnchecked, hd]
  · intro hPre
    simp only [evalBmoUnchecked] at hPre ⊢
    simp [hPre]
  · intro hPost exps hExps
    simp only [evalBmoUnchecked] at hPost ⊢
    simp [computeReference, hPost, hExps]
  · intro hPre b hB
    simp only [evalBmoUnchecked] at hPre ⊢
    simp [computeReference, hPre, hB]

/-- Exact zero-rounding >20% reference test (`amount * 5 * refYears > refSum`) and monotonicity in
    procurement amount (all else equal). -/
theorem exceeds_20pct_reference_exact_and_mono (inp : BmoInput) (r : BmoResult) (amt₂ : Nat)
    (r₂ : BmoResult) (h : evalBmo inp = .ok r) (hAmt : inp.procurementAmountCents ≤ amt₂)
    (h₂ : evalBmo { inp with procurementAmountCents := amt₂ } = .ok r₂) :
    (r.exceeds20pctReference = true ↔
      r.referenceSumCents < inp.procurementAmountCents * 5 * r.referenceYears) ∧
      (1 ≤ r.referenceYears) ∧
      (r.exceeds20pctReference = true → r₂.exceeds20pctReference = true) := by
  obtain ⟨hOk, rfl⟩ := (eval_ok_iff inp r).mp h
  obtain ⟨-, rfl⟩ := (eval_ok_iff _ r₂).mp h₂
  have hYPos := computeReference_years_pos inp hOk
    (decide (amendmentCommencementDate.toKey ≤ inp.procurementDate.toKey))
  refine ⟨by simp [evalBmoUnchecked, twentyPctDenomMult], ?_, ?_⟩
  · simpa [evalBmoUnchecked] using hYPos
  · intro hEx
    let isPost := decide (amendmentCommencementDate.toKey ≤ inp.procurementDate.toKey)
    have hRef : computeReference { inp with procurementAmountCents := amt₂ } isPost =
        computeReference inp isPost := by
      unfold computeReference
      cases isPost <;> rfl
    simp only [evalBmoUnchecked, decide_eq_true_eq] at hEx ⊢
    change (computeReference inp isPost).1 <
      inp.procurementAmountCents * twentyPctDenomMult * (computeReference inp isPost).2 at hEx
    change (computeReference { inp with procurementAmountCents := amt₂ } isPost).1 <
      amt₂ * twentyPctDenomMult * (computeReference { inp with procurementAmountCents := amt₂ } isPost).2
    rw [hRef]
    have hMul := Nat.mul_le_mul_right (computeReference inp isPost).2
      (Nat.mul_le_mul_right twentyPctDenomMult hAmt)
    exact Nat.lt_of_lt_of_le hEx hMul

/-- Exact tender-count bands (0 / 3 / 5) at HK$10,000 and HK$200,000, and monotonicity of both
    `minTendersRequired` and the Type 1 / high-value tender floor in procurement amount. -/
theorem tender_band_classification_and_monotonicity (inp : BmoInput) (r : BmoResult) (amt₂ : Nat)
    (r₂ : BmoResult) (h : evalBmo inp = .ok r) (hAmt : inp.procurementAmountCents ≤ amt₂)
    (h₂ : evalBmo { inp with procurementAmountCents := amt₂ } = .ok r₂) :
    (r.minTendersRequired = 0 ↔ inp.procurementAmountCents ≤ 1000000) ∧
      (r.minTendersRequired = 3 ↔ 1000000 < inp.procurementAmountCents ∧ inp.procurementAmountCents ≤ 20000000) ∧
      (r.minTendersRequired = 5 ↔ 20000000 < inp.procurementAmountCents) ∧
      r.minTendersRequired ≤ r₂.minTendersRequired := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  obtain ⟨-, rfl⟩ := (eval_ok_iff _ r₂).mp h₂
  simp only [evalBmoUnchecked, computeMinTenders, fiveTenderFloorCents, threeTenderFloorCents,
    fiveTenderMinCount, threeTenderMinCount]
  refine ⟨?_, ?_, ?_, ?_⟩
  · by_cases h1 : inp.procurementAmountCents > 20000000 <;>
      by_cases h2 : inp.procurementAmountCents > 1000000 <;> simp [h1, h2] <;> omega
  · by_cases h1 : inp.procurementAmountCents > 20000000 <;>
      by_cases h2 : inp.procurementAmountCents > 1000000 <;> simp [h1, h2] <;> omega
  · by_cases h1 : inp.procurementAmountCents > 20000000 <;>
      by_cases h2 : inp.procurementAmountCents > 1000000 <;> simp [h1, h2] <;> omega
  · by_cases h1 : inp.procurementAmountCents > 20000000 <;>
      by_cases h2 : inp.procurementAmountCents > 1000000 <;>
      by_cases h3 : amt₂ > 20000000 <;>
      by_cases h4 : amt₂ > 1000000 <;> simp [h1, h2, h3, h4] <;> omega

/-- Exact LSMP classification boundary (`> HK$30,000 * eligibleFlats`, post-2025,
    `building_maintenance_or_works`), explicit non-trigger at equality, and exclusion of other
    procurement subjects and pre-`2025-07-13` contracts. -/
theorem lsmp_threshold_boundary_and_subject_exclusion (inp : BmoInput) (r : BmoResult)
    (h : evalBmo inp = .ok r) :
    (r.isLargeScaleMaintenance = true ↔
      amendmentCommencementDate.toKey ≤ inp.procurementDate.toKey ∧
        inp.procurementSubject = .buildingMaintenanceOrWorks ∧
        3000000 * inp.eligibleFlatsExclCarparks < inp.procurementAmountCents) ∧
      (inp.procurementAmountCents = 3000000 * inp.eligibleFlatsExclCarparks →
        r.isLargeScaleMaintenance = false) ∧
      (inp.procurementSubject ≠ .buildingMaintenanceOrWorks →
        r.isLargeScaleMaintenance = false ∧ r.requiredInPersonVotingOwners = 0) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  refine ⟨?_, ?_, ?_⟩
  · simp [evalBmoUnchecked, lsmpUnitCents, Bool.and_eq_true, decide_eq_true_eq, and_assoc]
  · intro hEq
    simp [evalBmoUnchecked, lsmpUnitCents, hEq]
  · intro hSubj
    simp [evalBmoUnchecked, computeRequiredInPerson, hSubj]

/-- LSMP classification is monotone in procurement amount and antitone in eligible flat count:
    raising the contract sum or reducing flat count (all else equal) never drops LSMP status. -/
theorem lsmp_monotone_in_amount_and_antitone_in_flats (inp : BmoInput) (r : BmoResult)
    (amt₂ flats₂ : Nat) (r₂ : BmoResult) (h : evalBmo inp = .ok r)
    (hAmt : inp.procurementAmountCents ≤ amt₂) (hFlats : flats₂ ≤ inp.eligibleFlatsExclCarparks)
    (h₂ : evalBmo { inp with procurementAmountCents := amt₂, eligibleFlatsExclCarparks := flats₂ } = .ok r₂) :
    r.isLargeScaleMaintenance = true → r₂.isLargeScaleMaintenance = true := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  obtain ⟨-, rfl⟩ := (eval_ok_iff _ r₂).mp h₂
  intro hLsmp
  simp only [evalBmoUnchecked, Bool.and_eq_true, decide_eq_true_eq] at hLsmp ⊢
  refine ⟨⟨hLsmp.1.1, hLsmp.1.2⟩, ?_⟩
  have hScaled : lsmpUnitCents * flats₂ ≤ lsmpUnitCents * inp.eligibleFlatsExclCarparks :=
    Nat.mul_le_mul_left _ hFlats
  exact Nat.lt_of_le_of_lt hScaled (Nat.lt_of_lt_of_le hLsmp.2 hAmt)

/-- Proxy-exclusion invariance and 100-owner mega-estate cap on the LSMP in-person voting floor:
    changing `ownersVotingByProxy` changes neither `requiredInPersonVotingOwners` nor
    `inPersonVotingThresholdMet`; when LSMP applies the floor equals `min(ceil(5% * totalOwners), 100)`,
    is always `<= 100`, and saturates at `100` for every estate with `totalOwners >= 1981`. -/
theorem in_person_floor_proxy_invariant_and_capped_at_100 (inp : BmoInput) (r : BmoResult)
    (proxy₂ : Nat) (r₂ : BmoResult) (h : evalBmo inp = .ok r)
    (h₂ : evalBmo { inp with ownersVotingByProxy := proxy₂ } = .ok r₂) :
    r₂.requiredInPersonVotingOwners = r.requiredInPersonVotingOwners ∧
      r₂.inPersonVotingThresholdMet = r.inPersonVotingThresholdMet ∧
      r.requiredInPersonVotingOwners ≤ 100 ∧
      (r.isLargeScaleMaintenance = true →
        r.requiredInPersonVotingOwners = min ((5 * inp.totalOwners + 99) / 100) 100 ∧
          (1981 ≤ inp.totalOwners → r.requiredInPersonVotingOwners = 100)) ∧
      (r.isLargeScaleMaintenance = false → r.requiredInPersonVotingOwners = 0) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  obtain ⟨-, rfl⟩ := (eval_ok_iff _ r₂).mp h₂
  refine ⟨by simp [evalBmoUnchecked, computeReference], by simp [evalBmoUnchecked, computeReference], ?_, ?_, ?_⟩
  · simp only [evalBmoUnchecked, computeRequiredInPerson, inPersonCapOwners]
    split <;> omega
  · intro hLsmp
    simp only [evalBmoUnchecked, computeRequiredInPerson, inPersonNum, inPersonDen, inPersonCapOwners] at hLsmp ⊢
    rw [hLsmp]
    exact ⟨rfl, fun hBig => by simp; omega⟩
  · intro hNo
    simp only [evalBmoUnchecked, computeRequiredInPerson] at hNo ⊢
    rw [hNo]
    simp

/-- General meeting resolution trigger, MC sufficiency complement, 10% quorum ceiling, and
    combined voting-gate conjunction across both pre- and post-`2025-07-13` regimes. -/
theorem gm_resolution_and_voting_gates_exact (inp : BmoInput) (r : BmoResult) (h : evalBmo inp = .ok r) :
    (r.ocGeneralMeetingResolutionRequired =
      if r.isPost2025 then r.exceeds20pctReference || r.isLargeScaleMaintenance
      else r.exceeds20pctReference) ∧
      r.managementCommitteeResolutionSufficient = !r.ocGeneralMeetingResolutionRequired ∧
      r.generalMeeting10pctQuorumOwners = (10 * inp.totalOwners + 99) / 100 ∧
      (r.resolutionVotingGatesMet =
        if r.ocGeneralMeetingResolutionRequired then
          r.generalMeetingQuorumMet && r.inPersonVotingThresholdMet
        else true) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  simp [evalBmoUnchecked, computeQuorumOwners, quorumNum, quorumDen]

/-- s.27 CPA audit gating: post-`2025-07-13` requires a CPA audit iff `auditBasisCents > HK$500,000`
    (independent of flat count), while pre-`2025-07-13` requires a CPA audit iff
    `eligibleFlatsExclCarparks > 50` (independent of income/expenditure). -/
theorem s27_cpa_audit_gate_routing (inp : BmoInput) (r : BmoResult) (h : evalBmo inp = .ok r) :
    (r.isPost2025 = true →
      (r.mandatoryCpaAuditRequired = true ↔ 50000000 < r.auditBasisCents)) ∧
      (r.isPost2025 = false →
        (r.mandatoryCpaAuditRequired = true ↔ 50 < inp.eligibleFlatsExclCarparks)) ∧
      (∀ a, inp.annualIncomeOrExpenditureMaxCents = some a → r.auditBasisCents = a) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  refine ⟨?_, ?_, ?_⟩
  · intro hPost
    simp only [evalBmoUnchecked, post2025AuditFloorCents] at hPost ⊢
    rw [hPost]
    simp
  · intro hPre
    simp only [evalBmoUnchecked, pre2025AuditFlatsFloor] at hPre ⊢
    rw [hPre]
    simp
  · intro a hA
    simp [evalBmoUnchecked, computeAuditBasis, hA]

/-! ## CLI Subcommand -/

/-- Theorems cited by a Tier 3 receipt (`LEAN_THEOREMS` in the Python plugin). -/
def bmoLeanTheorems : List String := [
  "HKRules.Rules.Cap344.BmoProcurement.regime_routing_at_2025_07_13",
  "HKRules.Rules.Cap344.BmoProcurement.exceeds_20pct_reference_exact_and_mono",
  "HKRules.Rules.Cap344.BmoProcurement.tender_band_classification_and_monotonicity",
  "HKRules.Rules.Cap344.BmoProcurement.lsmp_threshold_boundary_and_subject_exclusion",
  "HKRules.Rules.Cap344.BmoProcurement.lsmp_monotone_in_amount_and_antitone_in_flats",
  "HKRules.Rules.Cap344.BmoProcurement.in_person_floor_proxy_invariant_and_capped_at_100",
  "HKRules.Rules.Cap344.BmoProcurement.gm_resolution_and_voting_gates_exact",
  "HKRules.Rules.Cap344.BmoProcurement.s27_cpa_audit_gate_routing"
]

/-- ASCII digits only: `String.toNat?` alone would also accept `1_000`. -/
private def parseNatStrict (label s : String) : Except String Nat :=
  match (if !s.isEmpty && s.all Char.isDigit then s.toNat? else none) with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

/-- Reject spaces, underscores, and non-padded dates so CLI validation matches strict ISO-8601. -/
private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => if d.toISO == s then .ok d else .error s!"{label} must use YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseSubject (s : String) : Except String ProcurementSubject :=
  match ProcurementSubject.all.find? (·.toSlug == s) with
  | some subj => .ok subj
  | none => .error s!"Invalid procurement_subject: {s}"

private def parseOptNat (label s : String) : Except String (Option Nat) :=
  if s == "none" then .ok none else (parseNatStrict label s).map some

private def parsePastExps (s : String) : Except String (Option (List Nat)) := do
  if s == "none" then
    return none
  let parts := s.splitOn ","
  if parts.length < 1 || parts.length > maxLookbackYears then
    throw s!"Field 'past_annual_expenditures_cents' must contain 1 to {maxLookbackYears} items."
  let vals ← parts.mapM (parseNatStrict "past_annual_expenditures_cents")
  return some vals

/--
  `hk-rules cap344-bmo-procurement <procurement_date> <procurement_amount_cents> <procurement_subject>
  <past_annual_expenditures_csv|none> <annual_budget_cents|none> <eligible_flats_excl_carparks>
  <total_owners> <owners_voting_in_person> <owners_voting_by_proxy>
  <annual_income_or_expenditure_max_cents|none>`.
  Python alone adds `fact_provenance`, `lean_theorem_kinds`, and `schedule_coverage_*` (stepping down
  to `tier1_official_vectors` past `covered_until`).
-/
def evalBmoCli (dateStr amountStr subjectStr pastStr budgetStr flatsStr ownersStr inPersonStr proxyStr
    auditMaxStr : String) : Except String String := do
  let inp : BmoInput := {
    procurementDate := ← parseIsoStrict "procurement_date" dateStr
    procurementAmountCents := ← parseNatStrict "procurement_amount_cents" amountStr
    procurementSubject := ← parseSubject subjectStr
    pastAnnualExpendituresCents := ← parsePastExps pastStr
    annualBudgetCents := ← parseOptNat "annual_budget_cents" budgetStr
    eligibleFlatsExclCarparks := ← parseNatStrict "eligible_flats_excl_carparks" flatsStr
    totalOwners := ← parseNatStrict "total_owners" ownersStr
    ownersVotingInPerson := ← parseNatStrict "owners_voting_in_person" inPersonStr
    ownersVotingByProxy := ← parseNatStrict "owners_voting_by_proxy" proxyStr
    annualIncomeOrExpenditureMaxCents := ← parseOptNat "annual_income_or_expenditure_max_cents" auditMaxStr
  }
  let r ← evalBmo inp
  return jObj [
    ("ok", jBool true),
    ("rule_id", jStr "had.cap344.bmo_2025_procurement_and_quorum"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("regime_applied", jStr r.scheduleRegime),
    ("schedule_regime", jStr r.scheduleRegime),
    ("procurement_date", jStr inp.procurementDate.toISO),
    ("procurement_subject", jStr inp.procurementSubject.toSlug),
    ("procurement_amount_cents", jNat inp.procurementAmountCents),
    ("reference_sum_cents", jNat r.referenceSumCents),
    ("reference_years", jNat r.referenceYears),
    ("reference_amount_floor_cents", jNat r.referenceAmountFloorCents),
    ("twenty_pct_reference_floor_cents", jNat r.twentyPctReferenceFloorCents),
    ("exceeds_20pct_reference", jBool r.exceeds20pctReference),
    ("lsmp_per_flat_threshold_cents", jNat r.lsmpPerFlatThresholdCents),
    ("is_large_scale_maintenance", jBool r.isLargeScaleMaintenance),
    ("procurement_category", jStr r.procurementCategory),
    ("min_tenders_required", jNat r.minTendersRequired),
    ("oc_general_meeting_resolution_required", jBool r.ocGeneralMeetingResolutionRequired),
    ("management_committee_resolution_sufficient", jBool r.managementCommitteeResolutionSufficient),
    ("general_meeting_10pct_quorum_owners", jNat r.generalMeeting10pctQuorumOwners),
    ("general_meeting_quorum_met", jBool r.generalMeetingQuorumMet),
    ("required_in_person_voting_owners", jNat r.requiredInPersonVotingOwners),
    ("in_person_voting_threshold_met", jBool r.inPersonVotingThresholdMet),
    ("resolution_voting_gates_met", jBool r.resolutionVotingGatesMet),
    ("audit_basis_cents", jNat r.auditBasisCents),
    ("mandatory_cpa_audit_required", jBool r.mandatoryCpaAuditRequired),
    ("lean_theorems", jArr (bmoLeanTheorems.map jStr))
  ]

private def runBmoCli (args : List String) : IO UInt32 := do
  match args with
  | [dateStr, amountStr, subjectStr, pastStr, budgetStr, flatsStr, ownersStr, inPersonStr, proxyStr,
      auditMaxStr] =>
    match evalBmoCli dateStr amountStr subjectStr pastStr budgetStr flatsStr ownersStr inPersonStr proxyStr
        auditMaxStr with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules cap344-bmo-procurement <procurement_date> <procurement_amount_cents> <procurement_subject> <past_annual_expenditures_csv|none> <annual_budget_cents|none> <eligible_flats_excl_carparks> <total_owners> <owners_voting_in_person> <owners_voting_by_proxy> <annual_income_or_expenditure_max_cents|none>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap344-bmo-procurement", runBmoCli)
]

end HKRules.Rules.Cap344.BmoProcurement
