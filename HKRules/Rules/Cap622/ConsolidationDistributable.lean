/-
  HKRules.Rules.Cap622.ConsolidationDistributable
  Clean-room formalization of Hong Kong Companies Ordinance (Cap. 622):
  - Part 6 Distributable Profits (`ss. 290-303`):
    * `s.297` general realized-profit ceiling (`max(0, realized_profits - realized_losses)`)
      applicable to all companies
    * `s.298` listed-company net-asset ceiling (`max(0, net_assets - called_up_share_capital -
      undistributable_reserves)`) where net unrealized profits (`max(0, unrealized_profits -
      unrealized_losses)`) enter statutory undistributable reserves (`s.298(2)(c)`)
    * Post-distribution solvency confirmation gate
  - Part 9 `s.379(3)(a)-(c)` intermediate holding-company consolidation exemptions:
    * `s.379(3)(a)` wholly-owned subsidiary of another body corporate
    * `s.379(3)(b)` 6-month written notice to members with zero remaining written requests at 3m before FYE
    * `s.379(3)(c)` 100% unanimous written member agreement on or before FYE (effective for FYE >= `2019-02-01`,
      with no Schedule 3 SME size cap)
  - Part 1 `s.5` & Part 9 `s.447` dormant private-company-limited-by-shares audit dispensation
    (excluding listed companies, non-private/guarantee companies, `s.5(7)` financial/regulated institutions,
    missing CR special resolution, or non-zero non-exempt accounting transactions)
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap622.ConsolidationDistributable

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Canonical rule identifier matching `hk_rules_mcp/rules/cap622_consolidation_distributable.py`. -/
def cap622AccountingRuleId : String :=
  "companies.cap622.distributable_and_consolidation_gates"

/-- Verification tier emitted by the Lean 4 proved engine. -/
def cap622AccountingVerificationTier : String :=
  "tier3_lean4_proved"

/-- Statutory regime label matching `eval_cap622_accounting_gates`. -/
def cap622AccountingRegimeApplied : String :=
  "Companies Ordinance (Cap. 622) Part 6 (ss. 290-303), s.379(3) & s.447"

/-- Companies Ordinance (Cap. 622) commencement date: `2014-03-03`. -/
def cap622CommencementCutoff : YMD :=
  { year := 2014, month := 3, day := 3 }

/-- Cap. 622 `s.379(3)(c)` unanimous written consent consolidation exemption effective date: `2019-02-01`. -/
def cap622S379_3_cCutoff : YMD :=
  { year := 2019, month := 2, day := 1 }

/-- Upper bound (`10^16` cents) for non-negative cent fields in `eval_cap622_accounting_gates`. -/
def signedNetAssetsBoundNat : Nat := 10000000000000000

/-- Symmetric signed bound (`10^16` cents) for `netAssetsCents` in `eval_cap622_accounting_gates`. -/
def signedNetAssetsBoundInt : Int := 10000000000000000

/-- Upper bound (`10^9`) for member request and non-exempt transaction counts. -/
def maxCountBound : Nat := 1000000000

/-- Warning emitted when `s.298` listed-company net-asset ceiling restricts distributable profits below `s.297`. -/
def s298HaircutWarning : String :=
  "Cap. 622 s.298 listed-company net-asset ceiling restricts distributable dividend below the s.297 realized-profit pool."

/-- Warning emitted when post-`2019-02-01` `s.379(3)(c)` unanimous written agreement exempts consolidation. -/
def s379_3_cActiveWarning : String :=
  "Cap. 622 s.379(3)(c) (effective 2019-02-01) exempts intermediate holding companies by 100% written member agreement with no Schedule 3 size cap."

/-- Warning emitted when pre-`2019-02-01` FYE bars `s.379(3)(c)` unanimous written agreement exemption. -/
def s379_3_cPreCutoffWarning : String :=
  "Cap. 622 s.379(3)(c) unanimous written agreement consolidation exemption commenced on 2019-02-01 and is unavailable for earlier financial year ends."

/-- Structured input for Cap. 622 Part 6 distributable profits, `s.379(3)` consolidation, and `s.447` dormancy. -/
structure Cap622AccountingInput where
  fyeDate : YMD
  isListedCompany : Bool
  accumulatedRealizedProfitsCents : Nat
  accumulatedRealizedLossesCents : Nat
  accumulatedUnrealizedProfitsCents : Nat := 0
  accumulatedUnrealizedLossesCents : Nat := 0
  calledUpShareCapitalCents : Nat
  otherStatutoryUndistributableReservesCents : Nat := 0
  netAssetsCents : Int
  proposedDividendCents : Nat := 0
  postDistributionSolvencyConfirmed : Bool := true
  hasSubsidiaries : Bool := false
  parentIsBodyCorporate : Bool := false
  isWhollyOwnedSubsidiary : Bool := false
  writtenNotice6m : Bool := false
  memberRequests3m : Nat := 0
  allMembersAgreed : Bool := false
  dormantSpecialResolutionDelivered : Bool := false
  nonExemptTransactionsCount : Nat := 0
  isS5_7ExcludedInstitution : Bool := false
  isPrivateCompanyLimitedByShares : Bool := true
  deriving Repr, DecidableEq

/-- Structured output mirroring `eval_cap622_accounting_gates` in `hk_rules_mcp/rules/cap622_consolidation_distributable.py`. -/
structure Cap622AccountingResult where
  fyeDate : YMD
  isListedCompany : Bool
  s297RealizedPoolCents : Nat
  s298Applies : Bool
  undistributableReservesCents : Nat
  s298NetAssetHeadroomCents : Option Nat
  maxDistributableDividendCents : Nat
  governingDistributionConstraint : String
  proposedDividendCents : Nat
  postDistributionSolvencyConfirmed : Bool
  proposedDividendLawful : Bool
  dividendExcessOverCapCents : Nat
  hasSubsidiaries : Bool
  s379_3_cInForce : Bool
  s379_3ConsolidationExempt : Bool
  s379_3ExemptionBasis : String
  consolidationRequired : Bool
  isPrivateCompanyLimitedByShares : Bool
  s447DormantAuditExempt : Bool
  staleWeightWarning : Option String
  deriving Repr, DecidableEq

/-- Compute `max(0, net_assets - share_cap - undistributable_reserves)` in exact integer HKD cents. -/
def s298NetAssetHeadroomNat (netAssetsCents : Int) (shareCapCents undistReservesCents : Nat) : Nat :=
  (netAssetsCents - (shareCapCents : Int) - (undistReservesCents : Int)).toNat

/-- Validate statutory commencement date and numeric bounds matching `eval_cap622_accounting_gates`. -/
def validateCap622AccountingInput (inp : Cap622AccountingInput) : Except String Unit :=
  if inp.fyeDate.toKey < cap622CommencementCutoff.toKey then
    .error s!"Field 'financial_year_end_date' ({inp.fyeDate.toISO}) precedes Cap. 622 commencement ({cap622CommencementCutoff.toISO})."
  else if inp.accumulatedRealizedProfitsCents > signedNetAssetsBoundNat then
    .error s!"Field 'accumulated_realized_profits_cents' must be an integer in 0..{signedNetAssetsBoundNat}."
  else if inp.accumulatedRealizedLossesCents > signedNetAssetsBoundNat then
    .error s!"Field 'accumulated_realized_losses_cents' must be an integer in 0..{signedNetAssetsBoundNat}."
  else if inp.accumulatedUnrealizedProfitsCents > signedNetAssetsBoundNat then
    .error s!"Field 'accumulated_unrealized_profits_cents' must be an integer in 0..{signedNetAssetsBoundNat}."
  else if inp.accumulatedUnrealizedLossesCents > signedNetAssetsBoundNat then
    .error s!"Field 'accumulated_unrealized_losses_cents' must be an integer in 0..{signedNetAssetsBoundNat}."
  else if inp.calledUpShareCapitalCents > signedNetAssetsBoundNat then
    .error s!"Field 'called_up_share_capital_cents' must be an integer in 0..{signedNetAssetsBoundNat}."
  else if inp.otherStatutoryUndistributableReservesCents > signedNetAssetsBoundNat then
    .error s!"Field 'other_statutory_undistributable_reserves_cents' must be an integer in 0..{signedNetAssetsBoundNat}."
  else if decide (inp.netAssetsCents < -signedNetAssetsBoundInt) ||
      decide (inp.netAssetsCents > signedNetAssetsBoundInt) then
    .error s!"Field 'net_assets_cents' must be a signed integer in {-signedNetAssetsBoundInt}..{signedNetAssetsBoundInt}."
  else if inp.proposedDividendCents > signedNetAssetsBoundNat then
    .error s!"Field 'proposed_dividend_cents' must be an integer in 0..{signedNetAssetsBoundNat}."
  else if inp.memberRequests3m > maxCountBound then
    .error s!"Field 'member_consolidation_requests_at_3m_before_fye' must be an integer in 0..{maxCountBound}."
  else if inp.nonExemptTransactionsCount > maxCountBound then
    .error s!"Field 'non_exempt_accounting_transactions_count' must be an integer in 0..{maxCountBound}."
  else
    .ok ()

/--
  Pure kernel evaluator for Cap. 622 Part 6 distributable profits (`ss. 297-298`),
  `s.379(3)` intermediate holding-company consolidation exemptions, and `ss. 5 / 447`
  dormant private-company audit dispensation, mirroring `eval_cap622_accounting_gates`.
-/
def evalCap622Accounting (inp : Cap622AccountingInput) : Cap622AccountingResult :=
  let s297Pool : Nat :=
    inp.accumulatedRealizedProfitsCents - inp.accumulatedRealizedLossesCents
  let s298Applies : Bool := inp.isListedCompany
  let undistReserves : Nat :=
    (inp.accumulatedUnrealizedProfitsCents - inp.accumulatedUnrealizedLossesCents) +
      inp.otherStatutoryUndistributableReservesCents
  let headroomNat : Nat :=
    s298NetAssetHeadroomNat inp.netAssetsCents inp.calledUpShareCapitalCents undistReserves
  let s298Headroom : Option Nat :=
    if inp.isListedCompany then some headroomNat else none
  let maxDist : Nat :=
    if !inp.postDistributionSolvencyConfirmed then
      0
    else if inp.isListedCompany && decide (headroomNat < s297Pool) then
      headroomNat
    else
      s297Pool
  let govConstraint : String :=
    if !inp.postDistributionSolvencyConfirmed then
      "solvency_block"
    else if inp.isListedCompany && decide (headroomNat < s297Pool) then
      "s298_listed_net_assets"
    else
      "s297_realized_profits"
  let distWarnings : List String :=
    if inp.postDistributionSolvencyConfirmed && inp.isListedCompany && decide (headroomNat < s297Pool) then
      [s298HaircutWarning]
    else
      []
  let propLawful : Bool :=
    inp.postDistributionSolvencyConfirmed && decide (inp.proposedDividendCents ≤ maxDist)
  let divExcess : Nat :=
    inp.proposedDividendCents - maxDist
  let s379_3_cInForce : Bool :=
    decide (inp.fyeDate.toKey ≥ 20190201)
  let s379Exempt : Bool :=
    if !inp.hasSubsidiaries then
      false
    else if inp.parentIsBodyCorporate && inp.isWhollyOwnedSubsidiary then
      true
    else if inp.parentIsBodyCorporate && inp.writtenNotice6m && (inp.memberRequests3m == 0) then
      true
    else if inp.parentIsBodyCorporate && s379_3_cInForce && inp.allMembersAgreed then
      true
    else
      false
  let s379Basis : String :=
    if !inp.hasSubsidiaries then
      "not_holding_company"
    else if inp.parentIsBodyCorporate && inp.isWhollyOwnedSubsidiary then
      "s379_3_a_wholly_owned"
    else if inp.parentIsBodyCorporate && inp.writtenNotice6m && (inp.memberRequests3m == 0) then
      "s379_3_b_6m_notice_zero_objection"
    else if inp.parentIsBodyCorporate && s379_3_cInForce && inp.allMembersAgreed then
      "s379_3_c_unanimous_written_agreement"
    else
      "none"
  let consReq : Bool :=
    if !inp.hasSubsidiaries then false else !s379Exempt
  let consWarnings : List String :=
    if !inp.hasSubsidiaries then
      []
    else if inp.parentIsBodyCorporate && inp.isWhollyOwnedSubsidiary then
      []
    else if inp.parentIsBodyCorporate && inp.writtenNotice6m && (inp.memberRequests3m == 0) then
      []
    else if inp.parentIsBodyCorporate && s379_3_cInForce && inp.allMembersAgreed then
      [s379_3_cActiveWarning]
    else if inp.parentIsBodyCorporate && (!s379_3_cInForce) && inp.allMembersAgreed then
      [s379_3_cPreCutoffWarning]
    else
      []
  let s447Exempt : Bool :=
    (!inp.isListedCompany) &&
      inp.isPrivateCompanyLimitedByShares &&
      (!inp.isS5_7ExcludedInstitution) &&
      inp.dormantSpecialResolutionDelivered &&
      (inp.nonExemptTransactionsCount == 0)
  let allWarnings : List String := distWarnings ++ consWarnings
  let warningOpt : Option String :=
    match allWarnings with
    | [] => none
    | _ => some (String.intercalate " | " allWarnings)
  {
    fyeDate := inp.fyeDate
    isListedCompany := inp.isListedCompany
    s297RealizedPoolCents := s297Pool
    s298Applies := s298Applies
    undistributableReservesCents := undistReserves
    s298NetAssetHeadroomCents := s298Headroom
    maxDistributableDividendCents := maxDist
    governingDistributionConstraint := govConstraint
    proposedDividendCents := inp.proposedDividendCents
    postDistributionSolvencyConfirmed := inp.postDistributionSolvencyConfirmed
    proposedDividendLawful := propLawful
    dividendExcessOverCapCents := divExcess
    hasSubsidiaries := inp.hasSubsidiaries
    s379_3_cInForce := s379_3_cInForce
    s379_3ConsolidationExempt := s379Exempt
    s379_3ExemptionBasis := s379Basis
    consolidationRequired := consReq
    isPrivateCompanyLimitedByShares := inp.isPrivateCompanyLimitedByShares
    s447DormantAuditExempt := s447Exempt
    staleWeightWarning := warningOpt
  }

/-! ## Private Helper Lemmas -/

private theorem s298NetAssetHeadroomNat_antitone_undist
    (netAssets : Int) (shareCap u1 u2 : Nat)
    (hU : u1 ≤ u2) :
    s298NetAssetHeadroomNat netAssets shareCap u2 ≤
      s298NetAssetHeadroomNat netAssets shareCap u1 := by
  unfold s298NetAssetHeadroomNat
  omega

private theorem listed_cap_mono_headroom
    (h1 h2 pool : Nat)
    (hLe : h2 ≤ h1) :
    (if decide (h2 < pool) then h2 else pool) ≤
      (if decide (h1 < pool) then h1 else pool) := by
  split <;> split <;> rename_i hc2 hc1
  · exact hLe
  · simp only [decide_eq_true_eq] at hc1 hc2
    omega
  · simp only [decide_eq_true_eq] at hc1 hc2
    omega
  · exact Nat.le_refl pool

/-! ## Public Statutory Theorems (Exact 5 Theorem Surface) -/

/--
  1. Cap. 622 ss. 297 & 298 listed haircut ceiling theorem:
  For every company input, `maxDistributableDividendCents` never exceeds `s297RealizedPoolCents`,
  and toggling `isListedCompany := true` (triggering the `s.298` net-asset and undistributable-reserve
  haircut) never permits a larger dividend than `isListedCompany := false` on identical accounts.
-/
theorem s298_listed_haircut_never_exceeds_s297_realized_pool
    (inp : Cap622AccountingInput) :
    (evalCap622Accounting inp).maxDistributableDividendCents ≤
      (evalCap622Accounting inp).s297RealizedPoolCents ∧
    (evalCap622Accounting { inp with isListedCompany := true }).maxDistributableDividendCents ≤
      (evalCap622Accounting { inp with isListedCompany := false }).maxDistributableDividendCents := by
  constructor
  · unfold evalCap622Accounting
    cases inp.postDistributionSolvencyConfirmed
    · simp
    · cases inp.isListedCompany
      · simp
      · dsimp
        split
        · rename_i hLt
          simp only [Bool.true_and, decide_eq_true_eq] at hLt
          exact Nat.le_of_lt hLt
        · exact Nat.le_refl _
  · unfold evalCap622Accounting
    cases inp.postDistributionSolvencyConfirmed
    · simp
    · dsimp
      split
      · rename_i hLt
        simp only [Bool.true_and, decide_eq_true_eq] at hLt
        exact Nat.le_of_lt hLt
      · exact Nat.le_refl _

/--
  2. Post-distribution solvency gate and dividend excess conservation theorem:
  Unconfirmed post-distribution solvency forces `maxDistributableDividendCents = 0` and blocks any
  proposed dividend (`proposedDividendLawful = false`); when solvency is confirmed, a proposed dividend
  is lawful if and only if `dividendExcessOverCapCents = 0`.
-/
theorem solvency_gate_blocks_all_distributions_and_excess_conservation
    (inp : Cap622AccountingInput) :
    (inp.postDistributionSolvencyConfirmed = false →
      (evalCap622Accounting inp).maxDistributableDividendCents = 0 ∧
        (evalCap622Accounting inp).proposedDividendLawful = false) ∧
    (inp.postDistributionSolvencyConfirmed = true →
      ((evalCap622Accounting inp).proposedDividendLawful = true ↔
        (evalCap622Accounting inp).dividendExcessOverCapCents = 0)) := by
  constructor
  · intro hNoSolv
    unfold evalCap622Accounting
    simp [hNoSolv]
  · intro hSolv
    unfold evalCap622Accounting
    dsimp
    rw [hSolv]
    simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte, Bool.true_and, decide_eq_true_eq]
    omega

/--
  3. Cap. 622 s.298(2)(c) unrealized-profit netting isolation theorem:
  For a listed company (`isListedCompany = true`) with fixed `netAssetsCents` and realized accounts,
  increasing `accumulatedUnrealizedProfitsCents` (`up1 ≤ up2`) monotonically increases
  `undistributableReservesCents` and monotonically restricts (never inflates)
  `maxDistributableDividendCents`.
-/
theorem s298_unrealized_profit_netting_isolates_distributable_headroom
    (inp : Cap622AccountingInput)
    (hListed : inp.isListedCompany = true)
    (up1 up2 : Nat)
    (hUp : up1 ≤ up2) :
    let r1 := evalCap622Accounting { inp with accumulatedUnrealizedProfitsCents := up1 }
    let r2 := evalCap622Accounting { inp with accumulatedUnrealizedProfitsCents := up2 }
    r1.undistributableReservesCents ≤ r2.undistributableReservesCents ∧
      r2.maxDistributableDividendCents ≤ r1.maxDistributableDividendCents := by
  dsimp
  have hUndist :
      (up1 - inp.accumulatedUnrealizedLossesCents) + inp.otherStatutoryUndistributableReservesCents ≤
        (up2 - inp.accumulatedUnrealizedLossesCents) + inp.otherStatutoryUndistributableReservesCents := by
    omega
  refine ⟨?_, ?_⟩
  · unfold evalCap622Accounting
    exact hUndist
  · have hHead :
        s298NetAssetHeadroomNat inp.netAssetsCents inp.calledUpShareCapitalCents
          ((up2 - inp.accumulatedUnrealizedLossesCents) + inp.otherStatutoryUndistributableReservesCents) ≤
        s298NetAssetHeadroomNat inp.netAssetsCents inp.calledUpShareCapitalCents
          ((up1 - inp.accumulatedUnrealizedLossesCents) + inp.otherStatutoryUndistributableReservesCents) :=
      s298NetAssetHeadroomNat_antitone_undist inp.netAssetsCents inp.calledUpShareCapitalCents _ _ hUndist
    unfold evalCap622Accounting
    dsimp
    rw [hListed]
    cases inp.postDistributionSolvencyConfirmed
    · simp
    · simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte, Bool.true_and]
      exact listed_cap_mono_headroom _ _ _ hHead

/--
  4. Cap. 622 s.379(3)(b)-(c) `2019-02-01` commencement cutoff and single-objection veto theorem:
  For a non-wholly-owned intermediate holding company whose parent is a body corporate:
  - Even one remaining member request at 3 months before FYE (`memberRequests3m ≥ 1`) without
    unanimous written agreement (`allMembersAgreed = false`) vetoes `s.379(3)(b)` and forces
    `consolidationRequired = true`.
  - When `s.379(3)(b)` does not apply (`¬(writtenNotice6m = true ∧ memberRequests3m = 0)`) and
    `allMembersAgreed = true`, `s379_3ConsolidationExempt = true` holds if and only if
    `fyeDate.toKey ≥ 20190201`.
-/
theorem s379_3_c_2019_02_01_cutoff_and_single_objection_veto
    (inp : Cap622AccountingInput)
    (hSub : inp.hasSubsidiaries = true)
    (hParent : inp.parentIsBodyCorporate = true)
    (hNotWholly : inp.isWhollyOwnedSubsidiary = false) :
    ((inp.memberRequests3m ≥ 1 ∧ inp.allMembersAgreed = false) →
      (evalCap622Accounting inp).s379_3ConsolidationExempt = false ∧
        (evalCap622Accounting inp).consolidationRequired = true) ∧
    ((¬(inp.writtenNotice6m = true ∧ inp.memberRequests3m = 0) ∧
        inp.allMembersAgreed = true) →
      ((evalCap622Accounting inp).s379_3ConsolidationExempt = true ↔
        inp.fyeDate.toKey ≥ 20190201)) := by
  constructor
  · rintro ⟨hReq, hNoUnan⟩
    have hReqNeZero : (inp.memberRequests3m == 0) = false := by
      cases h : inp.memberRequests3m
      · omega
      · rfl
    unfold evalCap622Accounting
    simp [hSub, hParent, hNotWholly, hReqNeZero, hNoUnan]
  · rintro ⟨hNo3b, hUnan⟩
    have h3bFalse : (inp.writtenNotice6m && (inp.memberRequests3m == 0)) = false := by
      cases hN : inp.writtenNotice6m
      · rfl
      · simp only [Bool.true_and]
        cases hM : inp.memberRequests3m
        · exfalso
          exact hNo3b ⟨hN, hM⟩
        · rfl
    unfold evalCap622Accounting
    dsimp
    simp only [hSub, Bool.not_true, Bool.false_eq_true, ↓reduceIte, hParent, hNotWholly,
      Bool.and_false, Bool.true_and, h3bFalse, hUnan, Bool.and_true]
    by_cases hKey : inp.fyeDate.toKey ≥ 20190201
    · simp [hKey]
    · simp [hKey]

/--
  5. Cap. 622 ss. 5 & 447 dormant audit dispensation exact characterization theorem:
  `s447DormantAuditExempt = true` holds if and only if the company is unlisted, a private company
  limited by shares, not an `s.5(7)` excluded financial/regulated institution, has delivered its
  `s.5(2)` dormancy special resolution to the Companies Registry, and has zero non-exempt
  accounting transactions.
-/
theorem s447_dormancy_strictly_private_shares_zero_tx_and_non_s5_7
    (inp : Cap622AccountingInput) :
    (evalCap622Accounting inp).s447DormantAuditExempt = true ↔
      (inp.isListedCompany = false ∧
        inp.isPrivateCompanyLimitedByShares = true ∧
        inp.isS5_7ExcludedInstitution = false ∧
        inp.dormantSpecialResolutionDelivered = true ∧
        inp.nonExemptTransactionsCount = 0) := by
  unfold evalCap622Accounting
  dsimp
  simp only [Bool.and_eq_true, Bool.not_eq_true', beq_iff_eq, and_assoc]

/-! ## CLI & JSON Proof-Carrying Receipt Serializer -/

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def parseNatCli (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseSignedIntCli (label s : String) : Except String Int :=
  let t := s.trimAscii.toString
  match t.splitOn "-" with
  | ["", magStr] =>
    if magStr.isEmpty then
      .error s!"Invalid signed integer for {label}: {s}"
    else
      match String.toNat? magStr with
      | some n => .ok (-(Int.ofNat n))
      | none => .error s!"Invalid signed integer for {label}: {s}"
  | [magStr] =>
    if magStr.isEmpty then
      .error s!"Invalid signed integer for {label}: {s}"
    else
      match String.toNat? magStr with
      | some n => .ok (Int.ofNat n)
      | none => .error s!"Invalid signed integer for {label}: {s}"
  | _ => .error s!"Invalid signed integer for {label}: {s}"

private def parseIsoCli (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

/-- Canonical list of the 5 proved theorems exported by `HKRules.Rules.Cap622.ConsolidationDistributable`. -/
def cap622AccountingLeanTheorems : List String := [
  "HKRules.Rules.Cap622.ConsolidationDistributable.s298_listed_haircut_never_exceeds_s297_realized_pool",
  "HKRules.Rules.Cap622.ConsolidationDistributable.solvency_gate_blocks_all_distributions_and_excess_conservation",
  "HKRules.Rules.Cap622.ConsolidationDistributable.s298_unrealized_profit_netting_isolates_distributable_headroom",
  "HKRules.Rules.Cap622.ConsolidationDistributable.s379_3_c_2019_02_01_cutoff_and_single_objection_veto",
  "HKRules.Rules.Cap622.ConsolidationDistributable.s447_dormancy_strictly_private_shares_zero_tx_and_non_s5_7"
]

/--
  CLI entry evaluator for Cap. 622 Part 6 distributable profits, `s.379(3)` consolidation exemptions,
  and `s.447` dormant-company audit dispensation where `flagsStr` is a 10-bit `Nat` mask (`0..1023`):
  - bit 0 (`1`): `is_listed_company`
  - bit 1 (`2`): `post_distribution_solvency_confirmed`
  - bit 2 (`4`): `has_subsidiaries`
  - bit 3 (`8`): `parent_is_body_corporate`
  - bit 4 (`16`): `is_wholly_owned_subsidiary`
  - bit 5 (`32`): `written_notice_at_least_6m_before_fye`
  - bit 6 (`64`): `all_members_agreed_in_writing_on_or_before_fye`
  - bit 7 (`128`): `dormant_special_resolution_delivered_to_cr`
  - bit 8 (`256`): `is_s5_7_excluded_institution`
  - bit 9 (`512`): `is_private_company_limited_by_shares`
-/
def evalCap622AccountingCli
    (fyeIso flagsStr realProfStr realLossStr unrealProfStr unrealLossStr shareCapStr otherUndistStr netAssetsSignedStr propDivStr req3mStr nonExemptTxStr : String) :
    Except String String := do
  let fyeDt ← parseIsoCli "financial_year_end_date" fyeIso
  let flags ← parseNatCli "flags_mask" flagsStr
  if flags > 1023 then
    .error s!"flags_mask out of range (expected 0..1023): {flags}"
  let realProf ← parseNatCli "accumulated_realized_profits_cents" realProfStr
  let realLoss ← parseNatCli "accumulated_realized_losses_cents" realLossStr
  let unrealProf ← parseNatCli "accumulated_unrealized_profits_cents" unrealProfStr
  let unrealLoss ← parseNatCli "accumulated_unrealized_losses_cents" unrealLossStr
  let shareCap ← parseNatCli "called_up_share_capital_cents" shareCapStr
  let otherUndist ← parseNatCli "other_statutory_undistributable_reserves_cents" otherUndistStr
  let netAssets ← parseSignedIntCli "net_assets_cents" netAssetsSignedStr
  let propDiv ← parseNatCli "proposed_dividend_cents" propDivStr
  let req3m ← parseNatCli "member_consolidation_requests_at_3m_before_fye" req3mStr
  let nonExemptTx ← parseNatCli "non_exempt_accounting_transactions_count" nonExemptTxStr
  let inp : Cap622AccountingInput := {
    fyeDate := fyeDt
    isListedCompany := (flags &&& 1) != 0
    accumulatedRealizedProfitsCents := realProf
    accumulatedRealizedLossesCents := realLoss
    accumulatedUnrealizedProfitsCents := unrealProf
    accumulatedUnrealizedLossesCents := unrealLoss
    calledUpShareCapitalCents := shareCap
    otherStatutoryUndistributableReservesCents := otherUndist
    netAssetsCents := netAssets
    proposedDividendCents := propDiv
    postDistributionSolvencyConfirmed := (flags &&& 2) != 0
    hasSubsidiaries := (flags &&& 4) != 0
    parentIsBodyCorporate := (flags &&& 8) != 0
    isWhollyOwnedSubsidiary := (flags &&& 16) != 0
    writtenNotice6m := (flags &&& 32) != 0
    memberRequests3m := req3m
    allMembersAgreed := (flags &&& 64) != 0
    dormantSpecialResolutionDelivered := (flags &&& 128) != 0
    nonExemptTransactionsCount := nonExemptTx
    isS5_7ExcludedInstitution := (flags &&& 256) != 0
    isPrivateCompanyLimitedByShares := (flags &&& 512) != 0
  }
  validateCap622AccountingInput inp
  let r := evalCap622Accounting inp
  let baseFields : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr cap622AccountingRuleId),
    ("verification_tier", jStr cap622AccountingVerificationTier),
    ("lean_theorems", jArr (cap622AccountingLeanTheorems.map jStr)),
    ("regime_applied", jStr cap622AccountingRegimeApplied),
    ("financial_year_end_date", jStr r.fyeDate.toISO),
    ("is_listed_company", jBool r.isListedCompany),
    ("s297_realized_pool_cents", jNat r.s297RealizedPoolCents),
    ("s298_applies", jBool r.s298Applies),
    ("undistributable_reserves_cents", jNat r.undistributableReservesCents),
    ("s298_net_asset_headroom_cents", jOptNat r.s298NetAssetHeadroomCents),
    ("max_distributable_dividend_cents", jNat r.maxDistributableDividendCents),
    ("governing_distribution_constraint", jStr r.governingDistributionConstraint),
    ("proposed_dividend_cents", jNat r.proposedDividendCents),
    ("post_distribution_solvency_confirmed", jBool r.postDistributionSolvencyConfirmed),
    ("proposed_dividend_lawful", jBool r.proposedDividendLawful),
    ("dividend_excess_over_cap_cents", jNat r.dividendExcessOverCapCents),
    ("has_subsidiaries", jBool r.hasSubsidiaries),
    ("s379_3_c_in_force", jBool r.s379_3_cInForce),
    ("s379_3_consolidation_exempt", jBool r.s379_3ConsolidationExempt),
    ("s379_3_exemption_basis", jStr r.s379_3ExemptionBasis),
    ("consolidation_required", jBool r.consolidationRequired),
    ("is_private_company_limited_by_shares", jBool r.isPrivateCompanyLimitedByShares),
    ("s447_dormant_audit_exempt", jBool r.s447DormantAuditExempt)
  ]
  let allFields :=
    match r.staleWeightWarning with
    | some w => baseFields ++ [("stale_weight_warning", jStr w)]
    | none => baseFields
  .ok (jObj allFields)

end HKRules.Rules.Cap622.ConsolidationDistributable
