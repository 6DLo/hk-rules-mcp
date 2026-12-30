/-
  HKRules.Rules.HKEX.Ch17ShareSchemes2023
  Clean-room formalization of HKEX Main Board Listing Rules Chapter 17
  (eff. 2023-01-01; treasury share regime eff. 2024-06-11):
  - MB LR 17.03B / 17.03C: 10% scheme mandate limit, service provider sublimit,
    3-year refreshment cycle, pro-rata exception, controlling vs non-controlling abstention
  - MB LR 17.03D: 1% individual rolling 12-month cap
  - MB LR 17.04 / 17.06A-17.06B: 0.1% connected participant caps, removal of legacy
    HK$5,000,000 de minimis threshold on 2023-01-01, and 0.1% named disclosure
  - MB LR 17.03F: 12-month minimum vesting period, employee-only exceptions,
    and remuneration committee view disclosure for directors/senior management

  Every exported theorem is stated directly about the evaluator functions called by
  the `hk-rules hkex-ch17-share-schemes` CLI command.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.HKEX.Ch17ShareSchemes2023

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Constants -/

def ch17Cutoff2023 : YMD := { year := 2023, month := 1, day := 1 }
def treasuryCutoff2024 : YMD := { year := 2024, month := 6, day := 11 }
def firstDate : YMD := { year := 1990, month := 1, day := 1 }
def lastDate : YMD := { year := 2099, month := 12, day := 31 }

def bpsScale : Nat := 10000
def mandateLimitBps : Nat := 1000
def refreshIntervalYears : Nat := 3
def general12mBps : Nat := 100
def connected12mBps : Nat := 10
def legacyHk5mCents : Nat := 500000000
def minVestingMonths : Nat := 12

def maxShares : Nat := 1000000000000000
def maxValueCents : Nat := 10000000000000000
def maxVestingMonths : Nat := 600

/-! ## Helper Functions -/

def addYears (d : YMD) (years : Nat) : YMD :=
  let y := d.year + years
  let maxD := daysInMonth y d.month
  { year := y, month := d.month, day := Nat.min d.day maxD }

def inValidRange (d : YMD) : Bool :=
  decide (firstDate.toKey ≤ d.toKey ∧ d.toKey ≤ lastDate.toKey)

def isCh17Active (grantDate : YMD) : Bool :=
  decide (ch17Cutoff2023.toKey ≤ grantDate.toKey)

def isTreasuryActive (grantDate : YMD) : Bool :=
  decide (treasuryCutoff2024.toKey ≤ grantDate.toKey)

def effectiveDenom (grantDate : YMD) (issuedShares treasuryShares : Nat) : Nat :=
  if isTreasuryActive grantDate then issuedShares - treasuryShares else issuedShares

def bpsFloor (num denom : Nat) : Nat :=
  (num * bpsScale) / denom

def exactRatioBps (num denom : Nat) : Bool :=
  decide ((num * bpsScale) % denom == 0)

def validateCommon (grantDate : YMD) (issuedShares treasuryShares : Nat) : Except String Nat :=
  if !inValidRange grantDate then
    .error "grant_date must be between 1990-01-01 and 2099-12-31."
  else if issuedShares < 1 || issuedShares > maxShares then
    .error "issued_shares out of range."
  else if treasuryShares > maxShares then
    .error "treasury_shares out of range."
  else if !isTreasuryActive grantDate && treasuryShares > 0 then
    .error "treasury_shares must be 0 before 2024-06-11."
  else if treasuryShares ≥ issuedShares then
    .error "treasury_shares must be strictly less than issued_shares."
  else
    .ok (effectiveDenom grantDate issuedShares treasuryShares)

/-! ## Enums -/

inductive InstrumentType where
  | shareOption
  | shareAward
  deriving Repr, DecidableEq

def InstrumentType.toSlug : InstrumentType → String
  | .shareOption => "share_option"
  | .shareAward => "share_award"

inductive GranteeRole where
  | executiveOrNedDirectorOrCeo
  | ined
  | substantialShareholder
  | relatedEntityParticipant
  | serviceProvider
  deriving Repr, DecidableEq

def GranteeRole.toSlug : GranteeRole → String
  | .executiveOrNedDirectorOrCeo => "executive_or_ned_director_or_ceo"
  | .ined => "ined"
  | .substantialShareholder => "substantial_shareholder"
  | .relatedEntityParticipant => "related_entity_participant"
  | .serviceProvider => "service_provider"

def GranteeRole.isDirectorOrSubstantial : GranteeRole → Bool
  | .executiveOrNedDirectorOrCeo | .ined | .substantialShareholder => true
  | .relatedEntityParticipant | .serviceProvider => false

def GranteeRole.isInedOrSubstantial : GranteeRole → Bool
  | .ined | .substantialShareholder => true
  | _ => false

inductive GranteeCategory where
  | employeeParticipant
  | relatedEntityParticipant
  | serviceProvider
  deriving Repr, DecidableEq

def GranteeCategory.toSlug : GranteeCategory → String
  | .employeeParticipant => "employee_participant"
  | .relatedEntityParticipant => "related_entity_participant"
  | .serviceProvider => "service_provider"

inductive VestingException where
  | none
  | makeWholeNewJoiner
  | terminationDeathDisabilityOutOfControl
  | performanceBasedInLieuOfTime
  | adminOrComplianceBatch
  | mixedOrAcceleratedEven12m
  | totalVestingPlusHoldingGt12m
  deriving Repr, DecidableEq

def VestingException.toSlug : VestingException → String
  | .none => "none"
  | .makeWholeNewJoiner => "make_whole_new_joiner"
  | .terminationDeathDisabilityOutOfControl => "termination_death_disability_out_of_control"
  | .performanceBasedInLieuOfTime => "performance_based_in_lieu_of_time"
  | .adminOrComplianceBatch => "admin_or_compliance_batch"
  | .mixedOrAcceleratedEven12m => "mixed_or_accelerated_even_12m"
  | .totalVestingPlusHoldingGt12m => "total_vesting_plus_holding_gt_12m"

/-! ## Mode 1: scheme_mandate (MB LR 17.03B / 17.03C) -/

structure MandateInput where
  grantDate : YMD
  issuedShares : Nat
  treasuryShares : Nat
  existingSchemeSharesUsed : Nat
  proposedGrantShares : Nat
  isServiceProviderGrant : Bool
  serviceProviderSublimitShares : Nat := 0
  serviceProviderSharesUsed : Nat := 0
  isRefreshment : Bool
  lastMandateDate : YMD := ch17Cutoff2023
  proRataIssueUnchangedPct : Bool := false
  hasControllingShareholder : Bool := false
  deriving Repr, DecidableEq

structure MandateResult where
  grantDate : YMD
  ch172023RegimeActive : Bool
  treasuryRegimeActive : Bool
  issuedShares : Nat
  treasuryShares : Nat
  effectiveDenominator : Nat
  existingSchemeSharesUsed : Nat
  proposedGrantShares : Nat
  totalSchemeSharesAfterGrant : Nat
  mandateCapSharesFloor : Nat
  usedBpsFloor : Nat
  exactRatioBps : Bool
  exceedsSchemeMandate : Bool
  isServiceProviderGrant : Bool
  serviceProviderSublimitShares : Nat
  serviceProviderSharesUsed : Nat
  serviceProviderTotalAfterGrant : Nat
  serviceProviderSublimitExceedsMandate : Bool
  exceedsServiceProviderSublimit : Bool
  isRefreshment : Bool
  refresh3yrRuleActive : Bool
  nextOrdinaryRefreshDate : String
  within3yrCycle : Bool
  proRataIssueUnchangedPct : Bool
  refreshRequiresIndependentApproval : Bool
  refreshApprovalPath : String
  refreshAbstainingParties : String
  grantWithinLimits : Bool
  deriving Repr, DecidableEq

def computeMandate (inp : MandateInput) (denom : Nat) : MandateResult :=
  let ch17 := isCh17Active inp.grantDate
  let treas := isTreasuryActive inp.grantDate
  let totalUsed := inp.existingSchemeSharesUsed + inp.proposedGrantShares
  let capFloor := (denom * mandateLimitBps) / bpsScale
  let exceedsMandate := decide (totalUsed * bpsScale > mandateLimitBps * denom)
  let usedFloor := bpsFloor totalUsed denom
  let exact := exactRatioBps totalUsed denom
  let spSub := if inp.isServiceProviderGrant then inp.serviceProviderSublimitShares else 0
  let spUsed := if inp.isServiceProviderGrant then inp.serviceProviderSharesUsed else 0
  let spTotal := if inp.isServiceProviderGrant then inp.serviceProviderSharesUsed + inp.proposedGrantShares else 0
  let spSubExceeds := inp.isServiceProviderGrant && decide (inp.serviceProviderSublimitShares * bpsScale > mandateLimitBps * denom)
  let spExceeds := inp.isServiceProviderGrant && decide (spTotal > inp.serviceProviderSublimitShares)
  let refresh3yr := inp.isRefreshment && ch17
  let nextDt := addYears inp.lastMandateDate refreshIntervalYears
  let within3yr := refresh3yr && decide (inp.grantDate.toKey < nextDt.toKey)
  let proRata := refresh3yr && inp.proRataIssueUnchangedPct
  let reqIndep := within3yr && !inp.proRataIssueUnchangedPct
  let refreshPath :=
    if !inp.isRefreshment then "not_applicable"
    else if !ch17 then "pre_2023_ordinary_approval_30pct_cap_applies"
    else if reqIndep then "independent_shareholders_approval"
    else if within3yr then "ordinary_shareholders_pro_rata_exception"
    else "ordinary_shareholders_approval"
  let abstaining :=
    if !reqIndep then "none"
    else if inp.hasControllingShareholder then "controlling_shareholders_and_associates"
    else "directors_excl_ineds_ceo_and_associates"
  {
    grantDate := inp.grantDate
    ch172023RegimeActive := ch17
    treasuryRegimeActive := treas
    issuedShares := inp.issuedShares
    treasuryShares := inp.treasuryShares
    effectiveDenominator := denom
    existingSchemeSharesUsed := inp.existingSchemeSharesUsed
    proposedGrantShares := inp.proposedGrantShares
    totalSchemeSharesAfterGrant := totalUsed
    mandateCapSharesFloor := capFloor
    usedBpsFloor := usedFloor
    exactRatioBps := exact
    exceedsSchemeMandate := exceedsMandate
    isServiceProviderGrant := inp.isServiceProviderGrant
    serviceProviderSublimitShares := spSub
    serviceProviderSharesUsed := spUsed
    serviceProviderTotalAfterGrant := spTotal
    serviceProviderSublimitExceedsMandate := spSubExceeds
    exceedsServiceProviderSublimit := spExceeds
    isRefreshment := inp.isRefreshment
    refresh3yrRuleActive := refresh3yr
    nextOrdinaryRefreshDate := if refresh3yr then nextDt.toISO else ""
    within3yrCycle := within3yr
    proRataIssueUnchangedPct := proRata
    refreshRequiresIndependentApproval := reqIndep
    refreshApprovalPath := refreshPath
    refreshAbstainingParties := abstaining
    grantWithinLimits := (!exceedsMandate) && (!spSubExceeds) && (!spExceeds)
  }

def evalSchemeMandate (inp : MandateInput) : Except String MandateResult :=
  match validateCommon inp.grantDate inp.issuedShares inp.treasuryShares with
  | .error e => .error e
  | .ok denom =>
    if inp.existingSchemeSharesUsed > maxShares || inp.proposedGrantShares > maxShares then
      .error "scheme share counts out of range."
    else if inp.isServiceProviderGrant && !isCh17Active inp.grantDate then
      .error "Service provider sublimit applies on or after 2023-01-01."
    else if inp.isServiceProviderGrant && (inp.serviceProviderSublimitShares > maxShares || inp.serviceProviderSharesUsed > maxShares) then
      .error "service provider share counts out of range."
    else if inp.isServiceProviderGrant && inp.serviceProviderSharesUsed > inp.existingSchemeSharesUsed then
      .error "service_provider_shares_used must not exceed existing_scheme_shares_used."
    else if inp.isRefreshment && !inValidRange inp.lastMandateDate then
      .error "last_mandate_date out of range."
    else if inp.isRefreshment && inp.lastMandateDate.toKey > inp.grantDate.toKey then
      .error "last_mandate_date must not be after grant_date."
    else
      .ok (computeMandate inp denom)

/-! ## Mode 2: individual_cap_12m (MB LR 17.03D) -/

structure IndividualCapInput where
  grantDate : YMD
  issuedShares : Nat
  treasuryShares : Nat
  trailing12mSharesGranted : Nat
  proposedGrantShares : Nat
  deriving Repr, DecidableEq

structure IndividualCapResult where
  grantDate : YMD
  ch172023RegimeActive : Bool
  treasuryRegimeActive : Bool
  issuedShares : Nat
  treasuryShares : Nat
  effectiveDenominator : Nat
  trailing12mSharesGranted : Nat
  proposedGrantShares : Nat
  total12mShares : Nat
  capSharesFloor : Nat
  individual12mBpsFloor : Nat
  exactRatioBps : Bool
  exceeds1pctCap : Bool
  requiresShareholderApproval : Bool
  abstainingParties : String
  deriving Repr, DecidableEq

def computeIndividualCap (inp : IndividualCapInput) (denom : Nat) : IndividualCapResult :=
  let total := inp.trailing12mSharesGranted + inp.proposedGrantShares
  let exceeds := decide (total * bpsScale > general12mBps * denom)
  {
    grantDate := inp.grantDate
    ch172023RegimeActive := isCh17Active inp.grantDate
    treasuryRegimeActive := isTreasuryActive inp.grantDate
    issuedShares := inp.issuedShares
    treasuryShares := inp.treasuryShares
    effectiveDenominator := denom
    trailing12mSharesGranted := inp.trailing12mSharesGranted
    proposedGrantShares := inp.proposedGrantShares
    total12mShares := total
    capSharesFloor := (denom * general12mBps) / bpsScale
    individual12mBpsFloor := bpsFloor total denom
    exactRatioBps := exactRatioBps total denom
    exceeds1pctCap := exceeds
    requiresShareholderApproval := exceeds
    abstainingParties := if exceeds then "grantee_and_close_associates" else "none"
  }

def evalIndividualCap12m (inp : IndividualCapInput) : Except String IndividualCapResult := do
  let denom ← validateCommon inp.grantDate inp.issuedShares inp.treasuryShares
  if inp.trailing12mSharesGranted > maxShares || inp.proposedGrantShares > maxShares then
    .error "individual share counts out of range."
  .ok (computeIndividualCap inp denom)

/-! ## Mode 3: connected_grant_17_04 (MB LR 17.04 / 17.06A-B) -/

structure ConnectedGrantInput where
  grantDate : YMD
  issuedShares : Nat
  treasuryShares : Nat
  granteeRole : GranteeRole
  instrumentType : InstrumentType
  trailing12mSharesGranted : Nat
  trailing12mShareAwardsGranted : Nat := 0
  proposedGrantShares : Nat
  aggregate12mValueCents : Nat := 0
  deriving Repr, DecidableEq

structure ConnectedGrantResult where
  grantDate : YMD
  ch172023RegimeActive : Bool
  treasuryRegimeActive : Bool
  issuedShares : Nat
  treasuryShares : Nat
  effectiveDenominator : Nat
  granteeRole : GranteeRole
  instrumentType : InstrumentType
  trailing12mSharesGranted : Nat
  trailing12mShareAwardsGranted : Nat
  proposedGrantShares : Nat
  total12mShares : Nat
  total12mAwardsShares : Nat
  grant12mBpsFloor : Nat
  exactRatioBps : Bool
  exceeds01pctCap : Bool
  exceeds1pctCap : Bool
  aggregate12mValueCents : Nat
  legacyHk5mThresholdRemoved : Bool
  legacyHk5mExemptionApplied : Bool
  requiresInedApproval : Bool
  requiresNamedDisclosureInAnnouncement : Bool
  requiresShareholderApproval : Bool
  approvalTrigger : String
  abstainingParties : String
  deriving Repr, DecidableEq

def computeConnectedGrant (inp : ConnectedGrantInput) (denom : Nat) : ConnectedGrantResult :=
  let ch17 := isCh17Active inp.grantDate
  let needsAwardSplit :=
    ch17 && inp.granteeRole == .executiveOrNedDirectorOrCeo && inp.instrumentType == .shareAward
  let trailingAwards := if needsAwardSplit then inp.trailing12mShareAwardsGranted else 0
  let total := inp.trailing12mSharesGranted + inp.proposedGrantShares
  let totalAwards := if needsAwardSplit then inp.trailing12mShareAwardsGranted + inp.proposedGrantShares else 0
  let cap01Total := if needsAwardSplit then totalAwards else total
  let ex01 := decide (cap01Total * bpsScale > connected12mBps * denom)
  let ex1 := decide (total * bpsScale > general12mBps * denom)
  let reqIned := inp.granteeRole.isDirectorOrSubstantial
  let namedDisc := reqIned || ex1 || (ch17 && ex01)
  let aggVal :=
    if !ch17 && inp.instrumentType == .shareOption && inp.granteeRole.isInedOrSubstantial then
      inp.aggregate12mValueCents
    else 0
  let outcomes : Bool × String × String × Bool :=
    if ch17 then
      match inp.granteeRole with
      | .executiveOrNedDirectorOrCeo =>
        if inp.instrumentType == .shareAward && ex01 then
          (true, "mb_lr_17_04_2", "grantee_associates_and_core_connected_persons", false)
        else if ex1 then
          (true, "mb_lr_17_03d", "grantee_and_close_associates", false)
        else
          (false, "none", "none", false)
      | .ined | .substantialShareholder =>
        if ex01 then
          (true, "mb_lr_17_04_3", "grantee_associates_and_core_connected_persons", false)
        else
          (false, "none", "none", false)
      | .relatedEntityParticipant | .serviceProvider =>
        if ex1 then
          (true, "mb_lr_17_03d", "grantee_and_close_associates", false)
        else
          (false, "none", "none", false)
    else
      if inp.granteeRole.isInedOrSubstantial then
        if ex01 && decide (aggVal > legacyHk5mCents) then
          (true, "legacy_17_04_1_dual_test", "grantee_associates_and_core_connected_persons", false)
        else if ex1 then
          (true, "mb_lr_17_03d", "grantee_and_close_associates", false)
        else if ex01 then
          (false, "none", "none", true)
        else
          (false, "none", "none", false)
      else
        if ex1 then
          (true, "mb_lr_17_03d", "grantee_and_close_associates", false)
        else
          (false, "none", "none", false)
  let (reqSh, trigger, abstain, legacyExempt) := outcomes
  {
    grantDate := inp.grantDate
    ch172023RegimeActive := ch17
    treasuryRegimeActive := isTreasuryActive inp.grantDate
    issuedShares := inp.issuedShares
    treasuryShares := inp.treasuryShares
    effectiveDenominator := denom
    granteeRole := inp.granteeRole
    instrumentType := inp.instrumentType
    trailing12mSharesGranted := inp.trailing12mSharesGranted
    trailing12mShareAwardsGranted := trailingAwards
    proposedGrantShares := inp.proposedGrantShares
    total12mShares := total
    total12mAwardsShares := totalAwards
    grant12mBpsFloor := bpsFloor total denom
    exactRatioBps := exactRatioBps total denom
    exceeds01pctCap := ex01
    exceeds1pctCap := ex1
    aggregate12mValueCents := aggVal
    legacyHk5mThresholdRemoved := ch17
    legacyHk5mExemptionApplied := legacyExempt
    requiresInedApproval := reqIned
    requiresNamedDisclosureInAnnouncement := namedDisc
    requiresShareholderApproval := reqSh
    approvalTrigger := trigger
    abstainingParties := abstain
  }

def evalConnectedGrant1704 (inp : ConnectedGrantInput) : Except String ConnectedGrantResult := do
  let denom ← validateCommon inp.grantDate inp.issuedShares inp.treasuryShares
  if !isCh17Active inp.grantDate && inp.instrumentType == .shareAward then
    .error "Pre-2023-01-01 Chapter 17 applied to share options only."
  if inp.trailing12mSharesGranted > maxShares || inp.proposedGrantShares > maxShares || inp.trailing12mShareAwardsGranted > maxShares then
    .error "connected grant share counts out of range."
  if isCh17Active inp.grantDate && inp.granteeRole == .executiveOrNedDirectorOrCeo && inp.instrumentType == .shareAward then
    if inp.trailing12mShareAwardsGranted > inp.trailing12mSharesGranted then
      .error "trailing_12m_share_awards_granted must not exceed trailing_12m_shares_granted."
  if !isCh17Active inp.grantDate && inp.instrumentType == .shareOption && inp.granteeRole.isInedOrSubstantial then
    if inp.aggregate12mValueCents > maxValueCents then
      .error "aggregate_12m_value_cents out of range."
  .ok (computeConnectedGrant inp denom)

/-! ## Mode 4: vesting_period (MB LR 17.03F / 17.06B) -/

structure VestingInput where
  grantDate : YMD
  issuedShares : Nat
  treasuryShares : Nat
  instrumentType : InstrumentType
  granteeCategory : GranteeCategory
  isDirectorOrSeniorManagement : Bool
  vestingMonths : Nat
  vestingException : VestingException
  schemeDocumentPermitsException : Bool
  remunerationCommitteeViewDisclosed : Bool := false
  deriving Repr, DecidableEq

structure VestingResult where
  grantDate : YMD
  ch172023RegimeActive : Bool
  treasuryRegimeActive : Bool
  issuedShares : Nat
  treasuryShares : Nat
  effectiveDenominator : Nat
  instrumentType : InstrumentType
  granteeCategory : GranteeCategory
  isDirectorOrSeniorManagement : Bool
  vestingMonths : Nat
  vestingException : VestingException
  schemeDocumentPermitsException : Bool
  remunerationCommitteeViewRequired : Bool
  remunerationCommitteeViewDisclosed : Bool
  minVestingRuleApplicable : Bool
  minVestingMonthsRequired : Nat
  exceptionUsed : Bool
  vestingCompliant : Bool
  violationReason : String
  deriving Repr, DecidableEq

def computeVesting (inp : VestingInput) (denom : Nat) : VestingResult :=
  let ch17 := isCh17Active inp.grantDate
  let needsRemcom :=
    ch17 &&
    decide (inp.vestingMonths < minVestingMonths) &&
    (inp.granteeCategory == .employeeParticipant) &&
    (inp.vestingException != .none) &&
    inp.schemeDocumentPermitsException &&
    inp.isDirectorOrSeniorManagement
  let remcomDisc := if needsRemcom then inp.remunerationCommitteeViewDisclosed else false
  let (minReq, excUsed, compliant, reason) : Nat × Bool × Bool × String :=
    if !ch17 then
      (0, false, true, "none")
    else if inp.vestingMonths ≥ minVestingMonths then
      (minVestingMonths, false, true, "none")
    else if inp.granteeCategory != .employeeParticipant then
      (minVestingMonths, false, false, "shorter_vesting_only_for_employee_participants")
    else if inp.vestingException == .none then
      (minVestingMonths, false, false, "missing_permitted_vesting_exception")
    else if !inp.schemeDocumentPermitsException then
      (minVestingMonths, false, false, "scheme_document_does_not_permit_exception")
    else if inp.isDirectorOrSeniorManagement && !remcomDisc then
      (minVestingMonths, false, false, "missing_remuneration_committee_view_disclosure")
    else
      (minVestingMonths, true, true, "none")
  {
    grantDate := inp.grantDate
    ch172023RegimeActive := ch17
    treasuryRegimeActive := isTreasuryActive inp.grantDate
    issuedShares := inp.issuedShares
    treasuryShares := inp.treasuryShares
    effectiveDenominator := denom
    instrumentType := inp.instrumentType
    granteeCategory := inp.granteeCategory
    isDirectorOrSeniorManagement := inp.isDirectorOrSeniorManagement
    vestingMonths := inp.vestingMonths
    vestingException := inp.vestingException
    schemeDocumentPermitsException := inp.schemeDocumentPermitsException
    remunerationCommitteeViewRequired := needsRemcom
    remunerationCommitteeViewDisclosed := remcomDisc
    minVestingRuleApplicable := ch17
    minVestingMonthsRequired := minReq
    exceptionUsed := excUsed
    vestingCompliant := compliant
    violationReason := reason
  }

def evalVestingPeriod (inp : VestingInput) : Except String VestingResult := do
  let denom ← validateCommon inp.grantDate inp.issuedShares inp.treasuryShares
  if inp.vestingMonths > maxVestingMonths then
    .error "vesting_months out of range."
  .ok (computeVesting inp denom)

/-! ## General Property Theorems on Evaluator Functions -/

private theorem validateCommon_ok_denom
    (d : YMD) (issued treasury denom : Nat)
    (h : validateCommon d issued treasury = .ok denom) :
    denom = effectiveDenom d issued treasury ∧
      (isTreasuryActive d = false → treasury = 0) ∧
      treasury < issued := by
  unfold validateCommon at h
  simp only [Bool.not_eq_true', Bool.or_eq_true, Bool.and_eq_true, decide_eq_true_eq,
    ge_iff_le] at h
  repeat (split at h; · cases h)
  cases h
  refine ⟨rfl, ?_, by omega⟩
  intro hFalse
  rename_i hNotTr _
  simp_all

private theorem evalSchemeMandate_ok_eq
    (inp : MandateInput) (r : MandateResult)
    (h : evalSchemeMandate inp = .ok r) :
    r = computeMandate inp (effectiveDenom inp.grantDate inp.issuedShares inp.treasuryShares) ∧
      (isTreasuryActive inp.grantDate = false → inp.treasuryShares = 0) ∧
      inp.treasuryShares < inp.issuedShares := by
  unfold evalSchemeMandate at h
  cases hv : validateCommon inp.grantDate inp.issuedShares inp.treasuryShares with
  | error e => simp [hv] at h
  | ok denom =>
    obtain ⟨hDen, hTreasZero, hLt⟩ := validateCommon_ok_denom _ _ _ _ hv
    simp only [hv] at h
    split at h <;> try cases h
    split at h <;> try cases h
    split at h <;> try cases h
    split at h <;> try cases h
    split at h <;> try cases h
    split at h <;> try cases h
    exact ⟨by simp [hDen], hTreasZero, hLt⟩

/-- Theorem 1: Excluding treasury shares never increases the effective denominator,
    and strictly decreases it when treasury shares are positive. -/
theorem mandate_treasury_denominator_le
    (inp : MandateInput) (r : MandateResult)
    (h : evalSchemeMandate inp = .ok r) :
    r.effectiveDenominator ≤ inp.issuedShares ∧
      (0 < inp.treasuryShares → r.effectiveDenominator < inp.issuedShares) := by
  obtain ⟨rfl, hTreasZero, hLt⟩ := evalSchemeMandate_ok_eq inp r h
  simp only [computeMandate, effectiveDenom]
  cases hAct : isTreasuryActive inp.grantDate
  · have hz := hTreasZero hAct
    simp [hz]
  · simp only [↓reduceIte]
    exact ⟨Nat.sub_le _ _, fun hPos => by omega⟩

/-- Theorem 2: Increasing `proposedGrantShares` never flips `exceedsSchemeMandate` from true to false. -/
theorem mandate_proposed_monotone
    (inp1 inp2 : MandateInput) (r1 r2 : MandateResult)
    (h1 : evalSchemeMandate inp1 = .ok r1)
    (h2 : evalSchemeMandate inp2 = .ok r2)
    (hDate : inp1.grantDate = inp2.grantDate)
    (hIss : inp1.issuedShares = inp2.issuedShares)
    (hTr : inp1.treasuryShares = inp2.treasuryShares)
    (hEx : inp1.existingSchemeSharesUsed = inp2.existingSchemeSharesUsed)
    (hLe : inp1.proposedGrantShares ≤ inp2.proposedGrantShares)
    (hBreach : r1.exceedsSchemeMandate = true) :
    r2.exceedsSchemeMandate = true := by
  obtain ⟨rfl, _, _⟩ := evalSchemeMandate_ok_eq inp1 r1 h1
  obtain ⟨rfl, _, _⟩ := evalSchemeMandate_ok_eq inp2 r2 h2
  simp only [computeMandate, decide_eq_true_eq] at hBreach ⊢
  rw [← hDate, ← hIss, ← hTr, ← hEx]
  have hMul : (inp1.existingSchemeSharesUsed + inp1.proposedGrantShares) * bpsScale ≤
      (inp1.existingSchemeSharesUsed + inp2.proposedGrantShares) * bpsScale := by
    exact Nat.mul_le_mul_right bpsScale (Nat.add_le_add_left hLe _)
  omega

/-- Theorem 3: For any refreshment on/after the 3-year anniversary OR under the pro-rata exception,
    independent shareholder approval is not required and abstaining parties are `"none"`. -/
theorem mandate_refresh_3y_vs_pro_rata_no_indep
    (inp : MandateInput) (denom : Nat)
    (hRef : inp.isRefreshment = true)
    (hCond : (addYears inp.lastMandateDate refreshIntervalYears).toKey ≤ inp.grantDate.toKey ∨
      inp.proRataIssueUnchangedPct = true) :
    let r := computeMandate inp denom
    r.refreshRequiresIndependentApproval = false ∧ r.refreshAbstainingParties = "none" := by
  dsimp only
  unfold computeMandate
  rcases hCond with hAge | hPro
  · have hNotLt : ¬ (inp.grantDate.toKey < (addYears inp.lastMandateDate refreshIntervalYears).toKey) := by omega
    simp [hRef, hNotLt]
  · simp [hRef, hPro]

/-- Theorem 4: For any post-2023 refreshment within 3 years without the pro-rata exception,
    independent shareholder approval is required. -/
theorem mandate_refresh_early_non_prorata_requires_indep
    (inp : MandateInput) (denom : Nat)
    (hRef : inp.isRefreshment = true)
    (h2023 : isCh17Active inp.grantDate = true)
    (hEarly : inp.grantDate.toKey < (addYears inp.lastMandateDate refreshIntervalYears).toKey)
    (hNoPro : inp.proRataIssueUnchangedPct = false) :
    let r := computeMandate inp denom
    r.refreshRequiresIndependentApproval = true ∧
      r.refreshApprovalPath = "independent_shareholders_approval" := by
  dsimp only
  unfold computeMandate
  simp [hRef, h2023, hEarly, hNoPro]

/-- Theorem 5: Service provider sublimit exceeds the 10% scheme mandate iff
    `serviceProviderSublimitShares * 10000 > 1000 * effectiveDenominator`. -/
theorem mandate_sp_sublimit_within_mandate
    (inp : MandateInput) (denom : Nat)
    (hSp : inp.isServiceProviderGrant = true) :
    let r := computeMandate inp denom
    r.serviceProviderSublimitExceedsMandate = true ↔
      inp.serviceProviderSublimitShares * bpsScale > mandateLimitBps * denom := by
  dsimp only
  unfold computeMandate
  simp [hSp]

/-- Theorem 6: Individual 1% cap holds by exact integer cross-multiplication and is monotone. -/
theorem individual_cap_1pct_exact_and_monotone
    (inp : IndividualCapInput) (denom extra : Nat) :
    let r := computeIndividualCap inp denom
    let r2 := computeIndividualCap { inp with proposedGrantShares := inp.proposedGrantShares + extra } denom
    (r.exceeds1pctCap = true ↔ (inp.trailing12mSharesGranted + inp.proposedGrantShares) * bpsScale > general12mBps * denom) ∧
      r.requiresShareholderApproval = r.exceeds1pctCap ∧
      (r.exceeds1pctCap = true → r2.exceeds1pctCap = true) := by
  dsimp only
  unfold computeIndividualCap
  refine ⟨by simp, rfl, ?_⟩
  intro h
  simp only [decide_eq_true_eq] at h ⊢
  have hLe : inp.trailing12mSharesGranted + inp.proposedGrantShares ≤
      inp.trailing12mSharesGranted + (inp.proposedGrantShares + extra) := by omega
  have hMul := Nat.mul_le_mul_right bpsScale hLe
  omega

/-- Theorem 7: From 2023-01-01 onward, the legacy HK$5M exemption is removed for INED and
    substantial shareholder grants, so shareholder approval turns strictly on `> 0.1%`. -/
theorem connected_2023_removes_hk5m_exemption
    (inp : ConnectedGrantInput) (denom : Nat)
    (h2023 : isCh17Active inp.grantDate = true)
    (hRole : inp.granteeRole = .ined ∨ inp.granteeRole = .substantialShareholder) :
    let r := computeConnectedGrant inp denom
    r.legacyHk5mThresholdRemoved = true ∧
      r.legacyHk5mExemptionApplied = false ∧
      (r.requiresShareholderApproval = true ↔
        (inp.trailing12mSharesGranted + inp.proposedGrantShares) * bpsScale > connected12mBps * denom) := by
  dsimp only
  unfold computeConnectedGrant
  rcases hRole with hR | hR <;> (simp only [h2023, hR]; by_cases hEx : connected12mBps * denom < (inp.trailing12mSharesGranted + inp.proposedGrantShares) * bpsScale <;> simp [hEx])

/-- Theorem 8: Before 2023-01-01, legacy HK$5M de minimis exempts INED/substantial shareholder
    option grants above 0.1% (and at/below 1%) when aggregate 12-month value <= HK$5,000,000. -/
theorem connected_legacy_hk5m_conjunctive
    (inp : ConnectedGrantInput) (denom : Nat)
    (hPre : isCh17Active inp.grantDate = false)
    (hOpt : inp.instrumentType = .shareOption)
    (hRole : inp.granteeRole = .ined ∨ inp.granteeRole = .substantialShareholder)
    (hEx01 : (inp.trailing12mSharesGranted + inp.proposedGrantShares) * bpsScale > connected12mBps * denom)
    (hNoEx1 : ¬ ((inp.trailing12mSharesGranted + inp.proposedGrantShares) * bpsScale > general12mBps * denom))
    (hValLe : inp.aggregate12mValueCents ≤ legacyHk5mCents) :
    let r := computeConnectedGrant inp denom
    r.legacyHk5mThresholdRemoved = false ∧
      r.requiresShareholderApproval = false ∧
      r.legacyHk5mExemptionApplied = true := by
  dsimp only
  unfold computeConnectedGrant
  have hNotGt : ¬ (inp.aggregate12mValueCents > legacyHk5mCents) := by omega
  rcases hRole with hR | hR <;> simp [hPre, hOpt, hR, hEx01, hNoEx1, hNotGt, GranteeRole.isInedOrSubstantial]

/-- Theorem 8b (MB LR 17.06A(2) / 17.06B(1)): Named individual disclosure in grant announcements
    is mandatory for all directors/CEO/INEDs/substantial shareholders (regardless of 0.1%),
    for any grant exceeding the 1% individual cap, and post-2023 for any related-entity or
    service-provider grant exceeding 0.1%. -/
theorem connected_named_disclosure_mandatory
    (inp : ConnectedGrantInput) (denom : Nat) :
    let r := computeConnectedGrant inp denom
    (inp.granteeRole.isDirectorOrSubstantial = true → r.requiresNamedDisclosureInAnnouncement = true) ∧
      (r.exceeds1pctCap = true → r.requiresNamedDisclosureInAnnouncement = true) ∧
      (isCh17Active inp.grantDate = true → inp.granteeRole.isDirectorOrSubstantial = false →
        (r.requiresNamedDisclosureInAnnouncement = true ↔
          r.exceeds01pctCap = true ∨ r.exceeds1pctCap = true)) := by
  dsimp only
  unfold computeConnectedGrant
  refine ⟨?_, ?_, ?_⟩
  · intro hDir
    simp [hDir]
  · intro hEx1
    simp_all
  · intro h2023 hNonDir
    cases hR : inp.granteeRole <;> simp [h2023, hR, GranteeRole.isDirectorOrSubstantial] at hNonDir ⊢
    all_goals exact Or.comm

/-- Theorem 8c (MB LR 17.04(2) vs 17.03D): Post-2023 for executive/NED directors or CEO receiving
    share awards, the 0.1% cap evaluates awards-only while the 1% cap evaluates combined options+awards. -/
theorem connected_ed_award_split_01pct_vs_1pct
    (inp : ConnectedGrantInput) (denom : Nat)
    (h2023 : isCh17Active inp.grantDate = true)
    (hRole : inp.granteeRole = .executiveOrNedDirectorOrCeo)
    (hAward : inp.instrumentType = .shareAward) :
    let r := computeConnectedGrant inp denom
    (r.exceeds01pctCap = true ↔
      (inp.trailing12mShareAwardsGranted + inp.proposedGrantShares) * bpsScale > connected12mBps * denom) ∧
      (r.exceeds1pctCap = true ↔
        (inp.trailing12mSharesGranted + inp.proposedGrantShares) * bpsScale > general12mBps * denom) ∧
      (r.exceeds01pctCap = false → r.exceeds1pctCap = true →
        r.requiresShareholderApproval = true ∧
          r.approvalTrigger = "mb_lr_17_03d" ∧
          r.abstainingParties = "grantee_and_close_associates") ∧
      (r.exceeds01pctCap = true →
        r.requiresShareholderApproval = true ∧
          r.approvalTrigger = "mb_lr_17_04_2" ∧
          r.abstainingParties = "grantee_associates_and_core_connected_persons") := by
  dsimp only
  unfold computeConnectedGrant
  simp only [h2023, hRole, hAward, beq_self_eq_true, Bool.true_and, ↓reduceIte]
  refine ⟨by simp, by simp, ?_, ?_⟩
  · intro hNo01 hEx1
    simp [hNo01, hEx1]
  · intro hEx01
    simp [hEx01]

/-- Theorem 9: Post-2023, vesting >= 12 months always complies, and non-employee participants
    can never use a shorter-vesting exception under MB LR 17.03F. -/
theorem vesting_12m_floor_and_non_employee_no_exception
    (inp : VestingInput) (denom : Nat)
    (h2023 : isCh17Active inp.grantDate = true) :
    let r := computeVesting inp denom
    (inp.vestingMonths ≥ minVestingMonths → r.vestingCompliant = true) ∧
      (inp.vestingMonths < minVestingMonths → inp.granteeCategory ≠ .employeeParticipant →
        r.vestingCompliant = false) := by
  dsimp only
  unfold computeVesting
  constructor
  · intro hGe
    simp [h2023, hGe]
  · intro hLt hNonEmp
    have hNotGe : ¬ (inp.vestingMonths ≥ minVestingMonths) := by omega
    cases hCat : inp.granteeCategory
    · exact absurd hCat hNonEmp
    · simp [h2023, hNotGe]
    · simp [h2023, hNotGe]

/-- Theorem 10: Post-2023, a shorter-vesting grant to a director or senior manager fails
    compliance when remuneration committee view disclosure is absent. -/
theorem vesting_shorter_director_requires_remcom_view
    (inp : VestingInput) (denom : Nat)
    (h2023 : isCh17Active inp.grantDate = true)
    (hLt : inp.vestingMonths < minVestingMonths)
    (hEmp : inp.granteeCategory = .employeeParticipant)
    (hDir : inp.isDirectorOrSeniorManagement = true)
    (hNoRemcom : inp.remunerationCommitteeViewDisclosed = false) :
    (computeVesting inp denom).vestingCompliant = false := by
  unfold computeVesting
  have hNotGe : ¬ (inp.vestingMonths ≥ minVestingMonths) := by omega
  cases hExc : inp.vestingException <;> cases hDoc : inp.schemeDocumentPermitsException <;>
    simp [h2023, hNotGe, hEmp, hDir, hNoRemcom]

/-! ## CLI -/

private def mandateTheorems : List String := [
  "HKRules.Rules.HKEX.Ch17ShareSchemes2023.mandate_treasury_denominator_le",
  "HKRules.Rules.HKEX.Ch17ShareSchemes2023.mandate_proposed_monotone",
  "HKRules.Rules.HKEX.Ch17ShareSchemes2023.mandate_refresh_3y_vs_pro_rata_no_indep",
  "HKRules.Rules.HKEX.Ch17ShareSchemes2023.mandate_refresh_early_non_prorata_requires_indep",
  "HKRules.Rules.HKEX.Ch17ShareSchemes2023.mandate_sp_sublimit_within_mandate"
]

private def individualTheorems : List String := [
  "HKRules.Rules.HKEX.Ch17ShareSchemes2023.individual_cap_1pct_exact_and_monotone"
]

private def connectedTheorems : List String := [
  "HKRules.Rules.HKEX.Ch17ShareSchemes2023.connected_2023_removes_hk5m_exemption",
  "HKRules.Rules.HKEX.Ch17ShareSchemes2023.connected_legacy_hk5m_conjunctive",
  "HKRules.Rules.HKEX.Ch17ShareSchemes2023.connected_named_disclosure_mandatory",
  "HKRules.Rules.HKEX.Ch17ShareSchemes2023.connected_ed_award_split_01pct_vs_1pct"
]

private def vestingTheorems : List String := [
  "HKRules.Rules.HKEX.Ch17ShareSchemes2023.vesting_12m_floor_and_non_employee_no_exception",
  "HKRules.Rules.HKEX.Ch17ShareSchemes2023.vesting_shorter_director_requires_remcom_view"
]

private def parseNatStrict (label s : String) : Except String Nat :=
  if s.isEmpty || !(s.all Char.isDigit) || (s.length > 1 && s.startsWith "0") then
    .error s!"Invalid strict non-negative integer for {label}: {s}"
  else
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseBoolStrict (label s : String) : Except String Bool :=
  if s == "true" then .ok true
  else if s == "false" then .ok false
  else .error s!"Invalid boolean for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d =>
    if d.toISO == s then .ok d else .error s!"{label} must use canonical YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseInstrument (s : String) : Except String InstrumentType :=
  if s == "share_option" then .ok .shareOption
  else if s == "share_award" then .ok .shareAward
  else .error s!"Invalid instrument_type: {s}"

private def parseRole (s : String) : Except String GranteeRole :=
  if s == "executive_or_ned_director_or_ceo" then .ok .executiveOrNedDirectorOrCeo
  else if s == "ined" then .ok .ined
  else if s == "substantial_shareholder" then .ok .substantialShareholder
  else if s == "related_entity_participant" then .ok .relatedEntityParticipant
  else if s == "service_provider" then .ok .serviceProvider
  else .error s!"Invalid grantee_role: {s}"

private def parseCategory (s : String) : Except String GranteeCategory :=
  if s == "employee_participant" then .ok .employeeParticipant
  else if s == "related_entity_participant" then .ok .relatedEntityParticipant
  else if s == "service_provider" then .ok .serviceProvider
  else .error s!"Invalid grantee_category: {s}"

private def parseException (s : String) : Except String VestingException :=
  if s == "none" then .ok .none
  else if s == "make_whole_new_joiner" then .ok .makeWholeNewJoiner
  else if s == "termination_death_disability_out_of_control" then .ok .terminationDeathDisabilityOutOfControl
  else if s == "performance_based_in_lieu_of_time" then .ok .performanceBasedInLieuOfTime
  else if s == "admin_or_compliance_batch" then .ok .adminOrComplianceBatch
  else if s == "mixed_or_accelerated_even_12m" then .ok .mixedOrAcceleratedEven12m
  else if s == "total_vesting_plus_holding_gt_12m" then .ok .totalVestingPlusHoldingGt12m
  else .error s!"Invalid vesting_exception: {s}"

private def evalCli (args : List String) : Except String String :=
  match args with
  | ["scheme_mandate", dateStr, issStr, trStr, usedStr, propStr, isSpStr, spSubStr, spUsedStr, isRefStr, lastDtStr, proRataStr, ctrlStr] => do
    let gd ← parseIsoStrict "grant_date" dateStr
    let isRef ← parseBoolStrict "is_refreshment" isRefStr
    let lastDt ← parseIsoStrict "last_mandate_date" lastDtStr
    let r ← evalSchemeMandate {
      grantDate := gd
      issuedShares := ← parseNatStrict "issued_shares" issStr
      treasuryShares := ← parseNatStrict "treasury_shares" trStr
      existingSchemeSharesUsed := ← parseNatStrict "existing_scheme_shares_used" usedStr
      proposedGrantShares := ← parseNatStrict "proposed_grant_shares" propStr
      isServiceProviderGrant := ← parseBoolStrict "is_service_provider_grant" isSpStr
      serviceProviderSublimitShares := ← parseNatStrict "service_provider_sublimit_shares" spSubStr
      serviceProviderSharesUsed := ← parseNatStrict "service_provider_shares_used" spUsedStr
      isRefreshment := isRef
      lastMandateDate := lastDt
      proRataIssueUnchangedPct := ← parseBoolStrict "pro_rata_issue_unchanged_pct" proRataStr
      hasControllingShareholder := ← parseBoolStrict "has_controlling_shareholder" ctrlStr
    }
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr "hkex.ch17_share_schemes_2023"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("mode", jStr "scheme_mandate"),
      ("grant_date", jStr r.grantDate.toISO),
      ("ch17_2023_regime_active", jBool r.ch172023RegimeActive),
      ("treasury_regime_active", jBool r.treasuryRegimeActive),
      ("issued_shares", jNat r.issuedShares),
      ("treasury_shares", jNat r.treasuryShares),
      ("effective_denominator", jNat r.effectiveDenominator),
      ("existing_scheme_shares_used", jNat r.existingSchemeSharesUsed),
      ("proposed_grant_shares", jNat r.proposedGrantShares),
      ("total_scheme_shares_after_grant", jNat r.totalSchemeSharesAfterGrant),
      ("mandate_limit_bps", jNat mandateLimitBps),
      ("mandate_cap_shares_floor", jNat r.mandateCapSharesFloor),
      ("used_bps_floor", jNat r.usedBpsFloor),
      ("exact_ratio_bps", jBool r.exactRatioBps),
      ("exceeds_scheme_mandate", jBool r.exceedsSchemeMandate),
      ("is_service_provider_grant", jBool r.isServiceProviderGrant),
      ("service_provider_sublimit_shares", jNat r.serviceProviderSublimitShares),
      ("service_provider_shares_used", jNat r.serviceProviderSharesUsed),
      ("service_provider_total_after_grant", jNat r.serviceProviderTotalAfterGrant),
      ("service_provider_sublimit_exceeds_mandate", jBool r.serviceProviderSublimitExceedsMandate),
      ("exceeds_service_provider_sublimit", jBool r.exceedsServiceProviderSublimit),
      ("is_refreshment", jBool r.isRefreshment),
      ("refresh_3yr_rule_active", jBool r.refresh3yrRuleActive),
      ("next_ordinary_refresh_date", jStr r.nextOrdinaryRefreshDate),
      ("within_3yr_cycle", jBool r.within3yrCycle),
      ("pro_rata_issue_unchanged_pct", jBool r.proRataIssueUnchangedPct),
      ("refresh_requires_independent_approval", jBool r.refreshRequiresIndependentApproval),
      ("refresh_approval_path", jStr r.refreshApprovalPath),
      ("refresh_abstaining_parties", jStr r.refreshAbstainingParties),
      ("grant_within_limits", jBool r.grantWithinLimits),
      ("lean_theorems", jArr (mandateTheorems.map jStr))
    ]
  | ["individual_cap_12m", dateStr, issStr, trStr, trailStr, propStr] => do
    let r ← evalIndividualCap12m {
      grantDate := ← parseIsoStrict "grant_date" dateStr
      issuedShares := ← parseNatStrict "issued_shares" issStr
      treasuryShares := ← parseNatStrict "treasury_shares" trStr
      trailing12mSharesGranted := ← parseNatStrict "trailing_12m_shares_granted" trailStr
      proposedGrantShares := ← parseNatStrict "proposed_grant_shares" propStr
    }
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr "hkex.ch17_share_schemes_2023"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("mode", jStr "individual_cap_12m"),
      ("grant_date", jStr r.grantDate.toISO),
      ("ch17_2023_regime_active", jBool r.ch172023RegimeActive),
      ("treasury_regime_active", jBool r.treasuryRegimeActive),
      ("issued_shares", jNat r.issuedShares),
      ("treasury_shares", jNat r.treasuryShares),
      ("effective_denominator", jNat r.effectiveDenominator),
      ("trailing_12m_shares_granted", jNat r.trailing12mSharesGranted),
      ("proposed_grant_shares", jNat r.proposedGrantShares),
      ("total_12m_shares", jNat r.total12mShares),
      ("cap_bps", jNat general12mBps),
      ("cap_shares_floor", jNat r.capSharesFloor),
      ("individual_12m_bps_floor", jNat r.individual12mBpsFloor),
      ("exact_ratio_bps", jBool r.exactRatioBps),
      ("exceeds_1pct_cap", jBool r.exceeds1pctCap),
      ("requires_shareholder_approval", jBool r.requiresShareholderApproval),
      ("abstaining_parties", jStr r.abstainingParties),
      ("lean_theorems", jArr (individualTheorems.map jStr))
    ]
  | ["connected_grant_17_04", dateStr, issStr, trStr, roleStr, instStr, trailStr, trailAwardsStr, propStr, valStr] => do
    let r ← evalConnectedGrant1704 {
      grantDate := ← parseIsoStrict "grant_date" dateStr
      issuedShares := ← parseNatStrict "issued_shares" issStr
      treasuryShares := ← parseNatStrict "treasury_shares" trStr
      granteeRole := ← parseRole roleStr
      instrumentType := ← parseInstrument instStr
      trailing12mSharesGranted := ← parseNatStrict "trailing_12m_shares_granted" trailStr
      trailing12mShareAwardsGranted := ← parseNatStrict "trailing_12m_share_awards_granted" trailAwardsStr
      proposedGrantShares := ← parseNatStrict "proposed_grant_shares" propStr
      aggregate12mValueCents := ← parseNatStrict "aggregate_12m_value_cents" valStr
    }
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr "hkex.ch17_share_schemes_2023"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("mode", jStr "connected_grant_17_04"),
      ("grant_date", jStr r.grantDate.toISO),
      ("ch17_2023_regime_active", jBool r.ch172023RegimeActive),
      ("treasury_regime_active", jBool r.treasuryRegimeActive),
      ("issued_shares", jNat r.issuedShares),
      ("treasury_shares", jNat r.treasuryShares),
      ("effective_denominator", jNat r.effectiveDenominator),
      ("grantee_role", jStr r.granteeRole.toSlug),
      ("instrument_type", jStr r.instrumentType.toSlug),
      ("trailing_12m_shares_granted", jNat r.trailing12mSharesGranted),
      ("trailing_12m_share_awards_granted", jNat r.trailing12mShareAwardsGranted),
      ("proposed_grant_shares", jNat r.proposedGrantShares),
      ("total_12m_shares", jNat r.total12mShares),
      ("total_12m_awards_shares", jNat r.total12mAwardsShares),
      ("connected_cap_bps", jNat connected12mBps),
      ("general_cap_bps", jNat general12mBps),
      ("grant_12m_bps_floor", jNat r.grant12mBpsFloor),
      ("exact_ratio_bps", jBool r.exactRatioBps),
      ("exceeds_0_1pct_cap", jBool r.exceeds01pctCap),
      ("exceeds_1pct_cap", jBool r.exceeds1pctCap),
      ("aggregate_12m_value_cents", jNat r.aggregate12mValueCents),
      ("legacy_hk5m_threshold_cents", jNat legacyHk5mCents),
      ("legacy_hk5m_threshold_removed", jBool r.legacyHk5mThresholdRemoved),
      ("legacy_hk5m_exemption_applied", jBool r.legacyHk5mExemptionApplied),
      ("requires_ined_approval", jBool r.requiresInedApproval),
      ("requires_named_disclosure_in_announcement", jBool r.requiresNamedDisclosureInAnnouncement),
      ("requires_shareholder_approval", jBool r.requiresShareholderApproval),
      ("approval_trigger", jStr r.approvalTrigger),
      ("abstaining_parties", jStr r.abstainingParties),
      ("lean_theorems", jArr (connectedTheorems.map jStr))
    ]
  | ["vesting_period", dateStr, issStr, trStr, instStr, catStr, dirStr, monthsStr, excStr, docStr, remcomStr] => do
    let r ← evalVestingPeriod {
      grantDate := ← parseIsoStrict "grant_date" dateStr
      issuedShares := ← parseNatStrict "issued_shares" issStr
      treasuryShares := ← parseNatStrict "treasury_shares" trStr
      instrumentType := ← parseInstrument instStr
      granteeCategory := ← parseCategory catStr
      isDirectorOrSeniorManagement := ← parseBoolStrict "is_director_or_senior_management" dirStr
      vestingMonths := ← parseNatStrict "vesting_months" monthsStr
      vestingException := ← parseException excStr
      schemeDocumentPermitsException := ← parseBoolStrict "scheme_document_permits_exception" docStr
      remunerationCommitteeViewDisclosed := ← parseBoolStrict "remuneration_committee_view_disclosed" remcomStr
    }
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr "hkex.ch17_share_schemes_2023"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("mode", jStr "vesting_period"),
      ("grant_date", jStr r.grantDate.toISO),
      ("ch17_2023_regime_active", jBool r.ch172023RegimeActive),
      ("treasury_regime_active", jBool r.treasuryRegimeActive),
      ("issued_shares", jNat r.issuedShares),
      ("treasury_shares", jNat r.treasuryShares),
      ("effective_denominator", jNat r.effectiveDenominator),
      ("instrument_type", jStr r.instrumentType.toSlug),
      ("grantee_category", jStr r.granteeCategory.toSlug),
      ("is_director_or_senior_management", jBool r.isDirectorOrSeniorManagement),
      ("vesting_months", jNat r.vestingMonths),
      ("vesting_exception", jStr r.vestingException.toSlug),
      ("scheme_document_permits_exception", jBool r.schemeDocumentPermitsException),
      ("remuneration_committee_view_required", jBool r.remunerationCommitteeViewRequired),
      ("remuneration_committee_view_disclosed", jBool r.remunerationCommitteeViewDisclosed),
      ("min_vesting_rule_applicable", jBool r.minVestingRuleApplicable),
      ("min_vesting_months_required", jNat r.minVestingMonthsRequired),
      ("exception_used", jBool r.exceptionUsed),
      ("vesting_compliant", jBool r.vestingCompliant),
      ("violation_reason", jStr r.violationReason),
      ("lean_theorems", jArr (vestingTheorems.map jStr))
    ]
  | _ =>
    .error "Invalid arguments for hkex-ch17-share-schemes."

private def runCli (args : List String) : IO UInt32 := do
  match evalCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("hkex-ch17-share-schemes", runCli)
]

end HKRules.Rules.HKEX.Ch17ShareSchemes2023
