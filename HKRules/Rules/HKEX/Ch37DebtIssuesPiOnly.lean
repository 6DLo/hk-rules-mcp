/-
  HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly
  Clean-room formalization of HKEX Main Board Listing Rules Chapter 37
  (Debt Issues to Professional Investors Only: MB LR 37.03-37.10, Rule 1.01),
  mirroring `hk_hkex_ch37_debt_eval` in `hk_rules_mcp/rules/hkex_ch37_debt_issues_pi_only.py`:
  - 2020-11-01 overhaul cutoff routing:
    * pre-2020-11-01: HK$100M net assets (MB LR 37.05), no min issue size, regional State corp exempt
    * post-2020-11-01: HK$1B net assets (MB LR 37.05), HK$100M min issue size (MB LR 37.09A,
      exempt for tap issues and unlisted issuances under a listed MTN programme), regional State corp non-exempt
  - HK$500k minimum denomination & free transferability (MB LR 37.09)
  - 2-year audited accounts (MB LR 37.06) and due authorization (MB LR 37.10)
  - State, Supranational, central State corp, HKEX equity-listed, ABS SPV (37.07), HKEX-listed REIT recourse exemptions
  - MB LR 37.08 guaranteed issue qualification (wholly-owned subsidiary + unconditional guarantee)
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Parameters -/

def overhaul2020Cutoff : YMD := { year := 2020, month := 11, day := 1 }

def preMinNetAssetsCents : Nat := 10000000000
def postMinNetAssetsCents : Nat := 100000000000
def preMinIssueSizeCents : Nat := 0
def postMinIssueSizeCents : Nat := 10000000000
def minDenominationCents : Nat := 50000000
def minAuditedYears : Nat := 2

def maxAmountCents : Nat := 10000000000000000
def maxAuditedYears : Nat := 100

/-! ## Domain Types -/

inductive EntityType where
  | state
  | supranational
  | centralStateCorp
  | regionalStateCorp
  | equityListedHkex
  | absSpv
  | hkexListedReitRecourse
  | corporate
  deriving Repr, DecidableEq

def EntityType.toSlug : EntityType → String
  | .state => "state"
  | .supranational => "supranational"
  | .centralStateCorp => "central_state_corp"
  | .regionalStateCorp => "regional_state_corp"
  | .equityListedHkex => "equity_listed_hkex"
  | .absSpv => "abs_spv"
  | .hkexListedReitRecourse => "hkex_listed_reit_recourse"
  | .corporate => "corporate"

def allEntityTypes : List EntityType := [
  .state,
  .supranational,
  .centralStateCorp,
  .regionalStateCorp,
  .equityListedHkex,
  .absSpv,
  .hkexListedReitRecourse,
  .corporate
]

def EntityType.allowedAsGuaranteedIssuer : EntityType → Bool
  | .state => false
  | .supranational => false
  | _ => true

def EntityType.allowedAsGuarantor : EntityType → Bool
  | .absSpv => false
  | _ => true

inductive IssueStructure where
  | standalone
  | guaranteed
  deriving Repr, DecidableEq

def IssueStructure.toSlug : IssueStructure → String
  | .standalone => "standalone"
  | .guaranteed => "guaranteed"

inductive IssueKind where
  | standardListed
  | tapIssue
  | unlistedMtnDrawdown
  deriving Repr, DecidableEq

def IssueKind.toSlug : IssueKind → String
  | .standardListed => "standard_listed"
  | .tapIssue => "tap_issue"
  | .unlistedMtnDrawdown => "unlisted_mtn_drawdown"

def overhaulInForce (d : YMD) : Bool :=
  decide (overhaul2020Cutoff.toKey ≤ d.toKey)

def isExemptEntity (e : EntityType) (overhaul : Bool) : Bool :=
  match e with
  | .state => true
  | .supranational => true
  | .centralStateCorp => true
  | .equityListedHkex => true
  | .absSpv => true
  | .hkexListedReitRecourse => true
  | .regionalStateCorp => !overhaul
  | .corporate => false

structure Ch37Input where
  listingDate : YMD
  entityType : EntityType
  issueStructure : IssueStructure
  issueKind : IssueKind
  issueSizeCents : Nat
  minDenominationInputCents : Nat
  freelyTransferable : Bool
  dulyAuthorized : Bool
  professionalInvestorsOnly : Bool
  latestAuditedFyEndDate : Option YMD := none
  issuerNetAssetsCents : Option Nat := none
  issuerAuditedYears : Option Nat := none
  guarantorEntityType : Option EntityType := none
  guarantorWhollyOwnsIssuer : Option Bool := none
  guarantorUnconditionalGuarantee : Option Bool := none
  guarantorNetAssetsCents : Option Nat := none
  guarantorAuditedYears : Option Nat := none
  deriving Repr, DecidableEq

structure Ch37Result where
  listingDate : YMD
  regime : String
  overhaul2020InForce : Bool
  entityType : EntityType
  issueStructure : IssueStructure
  issueKind : IssueKind
  latestAuditedFyEndDate : Option YMD
  minNetAssetsCents : Nat
  minIssueSizeCents : Nat
  minDenominationCents : Nat
  minAuditedYears : Nat
  issueSizeCents : Nat
  minDenominationInputCents : Nat
  freelyTransferable : Bool
  dulyAuthorized : Bool
  professionalInvestorsOnly : Bool
  issuerExemptFromFinancialTests : Bool
  issuerNetAssetsCents : Option Nat
  issuerAuditedYears : Option Nat
  issuerNetAssetsMet : Option Bool
  issuerAuditedYearsMet : Option Bool
  guarantorEntityType : Option EntityType
  guarantorWhollyOwnsIssuer : Option Bool
  guarantorUnconditionalGuarantee : Option Bool
  guarantorExemptFromFinancialTests : Option Bool
  guarantorNetAssetsCents : Option Nat
  guarantorAuditedYears : Option Nat
  guarantorNetAssetsMet : Option Bool
  guarantorAuditedYearsMet : Option Bool
  financialTestsApplicable : Bool
  financialTestsMet : Bool
  guarantee3708Met : Option Bool
  denominationMet : Bool
  issueSizeExempt : Bool
  issueSizeMet : Bool
  eligible : Bool
  eligibilityPath : String
  failureReasons : List String
  appliedRuleRefs : List String
  deriving Repr, DecidableEq

/-! ## Validation & Evaluator -/

private def checkOptNat (label : String) (v : Option Nat) (hi : Nat) : Option String :=
  match v with
  | none => none
  | some n => if hi < n then some s!"Field '{label}' out of range (0..{hi})." else none

def Ch37Input.firstError (inp : Ch37Input) : Option String :=
  if maxAmountCents < inp.issueSizeCents then
    some s!"Field 'issue_size_cents' out of range (0..{maxAmountCents})."
  else if maxAmountCents < inp.minDenominationInputCents then
    some s!"Field 'min_denomination_cents' out of range (0..{maxAmountCents})."
  else
    match inp.latestAuditedFyEndDate with
    | some fy =>
      if inp.listingDate.toKey < fy.toKey then
        some "latest_audited_fy_end_date must be on or before listing_date."
      else
        checkModeError inp
    | none =>
      checkModeError inp
where
  checkModeError (i : Ch37Input) : Option String :=
    let overhaul := overhaulInForce i.listingDate
    match i.issueStructure with
    | .standalone =>
      if i.guarantorEntityType.isSome || i.guarantorWhollyOwnsIssuer.isSome ||
          i.guarantorUnconditionalGuarantee.isSome || i.guarantorNetAssetsCents.isSome ||
          i.guarantorAuditedYears.isSome then
        some "Guarantor field(s) not allowed in 'standalone' mode."
      else
        match checkOptNat "issuer_net_assets_cents" i.issuerNetAssetsCents maxAmountCents with
        | some e => some e
        | none =>
          match checkOptNat "issuer_audited_years" i.issuerAuditedYears maxAuditedYears with
          | some e => some e
          | none =>
            if !isExemptEntity i.entityType overhaul then
              if i.issuerNetAssetsCents.isNone then
                some "issuer_net_assets_cents is required for non-exempt standalone issuers."
              else if i.issuerAuditedYears.isNone then
                some "issuer_audited_years is required for non-exempt standalone issuers."
              else
                none
            else
              none
    | .guaranteed =>
      if i.issuerNetAssetsCents.isSome || i.issuerAuditedYears.isSome then
        some "Issuer financial field(s) not allowed in 'guaranteed' mode."
      else if !i.entityType.allowedAsGuaranteedIssuer then
        some "entity_type cannot be 'state' or 'supranational' in 'guaranteed' mode (MB LR 37.08)."
      else
        match i.guarantorEntityType, i.guarantorWhollyOwnsIssuer, i.guarantorUnconditionalGuarantee with
        | some gType, some _, some _ =>
          if !gType.allowedAsGuarantor then
            some "Invalid guarantor_entity_type: abs_spv"
          else
            match checkOptNat "guarantor_net_assets_cents" i.guarantorNetAssetsCents maxAmountCents with
            | some e => some e
            | none =>
              match checkOptNat "guarantor_audited_years" i.guarantorAuditedYears maxAuditedYears with
              | some e => some e
              | none =>
                if !isExemptEntity gType overhaul then
                  if i.guarantorNetAssetsCents.isNone then
                    some "guarantor_net_assets_cents is required for non-exempt guarantors."
                  else if i.guarantorAuditedYears.isNone then
                    some "guarantor_audited_years is required for non-exempt guarantors."
                  else
                    none
                else
                  none
        | none, _, _ => some "guarantor_entity_type is required in 'guaranteed' mode."
        | some _, none, _ => some "Missing required boolean field 'guarantor_wholly_owns_issuer'."
        | some _, some _, none => some "Missing required boolean field 'guarantor_unconditional_guarantee'."

def Ch37Input.receipt (inp : Ch37Input) : Ch37Result :=
  let overhaul := overhaulInForce inp.listingDate
  let regime := if overhaul then "post_2020_11_01" else "pre_2020_11_01"
  let minNa := if overhaul then postMinNetAssetsCents else preMinNetAssetsCents
  let baseMinSz := if overhaul then postMinIssueSizeCents else preMinIssueSizeCents
  let szExempt := !overhaul || (inp.issueKind != .standardListed)
  let effMinSz := if szExempt then 0 else baseMinSz
  let szMet := szExempt || decide (effMinSz ≤ inp.issueSizeCents)
  let denomMet := decide (minDenominationCents ≤ inp.minDenominationInputCents)
  let issuerExempt := isExemptEntity inp.entityType overhaul
  let baseFailures : List String :=
    (if inp.professionalInvestorsOnly then [] else ["not_professional_investors_only"]) ++
    (if inp.freelyTransferable then [] else ["not_freely_transferable"]) ++
    (if inp.dulyAuthorized then [] else ["not_duly_authorized"]) ++
    (if denomMet then [] else ["denomination_below_500k"]) ++
    (if szMet then [] else ["issue_size_below_minimum"])
  let (iNa, iYrs, iNaMet, iYrsMet, gType, gWo, gUncond, gEx, gNa, gYrs, gNaMet, gYrsMet, finApp, finMet, g3708, extraFailures) :=
    match inp.issueStructure with
    | .standalone =>
      let naMet := inp.issuerNetAssetsCents.map (fun n => decide (minNa ≤ n))
      let yrsMet := inp.issuerAuditedYears.map (fun y => decide (minAuditedYears ≤ y))
      let app := !issuerExempt
      let (fm, ef) :=
        if app then
          let okNa := naMet.getD false
          let okYrs := yrsMet.getD false
          (okNa && okYrs,
            (if okNa then [] else ["issuer_net_assets_below_minimum"]) ++
            (if okYrs then [] else ["issuer_audited_years_below_minimum"]))
        else
          (true, [])
      (inp.issuerNetAssetsCents, inp.issuerAuditedYears, naMet, yrsMet,
        none, none, none, none, none, none, none, none, app, fm, none, ef)
    | .guaranteed =>
      let gt := inp.guarantorEntityType
      let wo := inp.guarantorWhollyOwnsIssuer.getD false
      let uc := inp.guarantorUnconditionalGuarantee.getD false
      let ge := match gt with | some t => isExemptEntity t overhaul | none => false
      let naMet := inp.guarantorNetAssetsCents.map (fun n => decide (minNa ≤ n))
      let yrsMet := inp.guarantorAuditedYears.map (fun y => decide (minAuditedYears ≤ y))
      let app := !ge
      let (fm, finFails) :=
        if app then
          let okNa := naMet.getD false
          let okYrs := yrsMet.getD false
          (okNa && okYrs,
            (if okNa then [] else ["guarantor_net_assets_below_minimum"]) ++
            (if okYrs then [] else ["guarantor_audited_years_below_minimum"]))
        else
          (true, [])
      let ef :=
        (if wo then [] else ["guarantor_not_wholly_owning"]) ++
        (if uc then [] else ["guarantee_not_unconditional"]) ++
        finFails
      (none, none, none, none,
        gt, inp.guarantorWhollyOwnsIssuer, inp.guarantorUnconditionalGuarantee,
        some ge, inp.guarantorNetAssetsCents, inp.guarantorAuditedYears, naMet, yrsMet,
        app, fm, some (wo && uc && fm), ef)
  let failures := baseFailures ++ extraFailures
  let elig := failures.isEmpty
  let path :=
    if !elig then "ineligible"
    else match inp.issueStructure with
      | .standalone => if issuerExempt then "exempt_entity_standalone" else "financial_tests_standalone"
      | .guaranteed => if gEx.getD false then "guaranteed_exempt_guarantor" else "guaranteed_financial_tests"
  let refs : List String :=
    ["MB LR 37.05", "MB LR 37.06"] ++
    (if inp.entityType == .absSpv then ["MB LR 37.07"] else []) ++
    (if inp.issueStructure == .guaranteed then ["MB LR 37.08"] else []) ++
    ["MB LR 37.09"] ++
    (if overhaul then ["MB LR 37.09A"] else []) ++
    ["MB LR 37.10"]
  {
    listingDate := inp.listingDate
    regime := regime
    overhaul2020InForce := overhaul
    entityType := inp.entityType
    issueStructure := inp.issueStructure
    issueKind := inp.issueKind
    latestAuditedFyEndDate := inp.latestAuditedFyEndDate
    minNetAssetsCents := minNa
    minIssueSizeCents := effMinSz
    minDenominationCents := minDenominationCents
    minAuditedYears := minAuditedYears
    issueSizeCents := inp.issueSizeCents
    minDenominationInputCents := inp.minDenominationInputCents
    freelyTransferable := inp.freelyTransferable
    dulyAuthorized := inp.dulyAuthorized
    professionalInvestorsOnly := inp.professionalInvestorsOnly
    issuerExemptFromFinancialTests := issuerExempt
    issuerNetAssetsCents := iNa
    issuerAuditedYears := iYrs
    issuerNetAssetsMet := iNaMet
    issuerAuditedYearsMet := iYrsMet
    guarantorEntityType := gType
    guarantorWhollyOwnsIssuer := gWo
    guarantorUnconditionalGuarantee := gUncond
    guarantorExemptFromFinancialTests := gEx
    guarantorNetAssetsCents := gNa
    guarantorAuditedYears := gYrs
    guarantorNetAssetsMet := gNaMet
    guarantorAuditedYearsMet := gYrsMet
    financialTestsApplicable := finApp
    financialTestsMet := finMet
    guarantee3708Met := g3708
    denominationMet := denomMet
    issueSizeExempt := szExempt
    issueSizeMet := szMet
    eligible := elig
    eligibilityPath := path
    failureReasons := failures
    appliedRuleRefs := refs
  }

def evalCh37 (inp : Ch37Input) : Except String Ch37Result :=
  match inp.firstError with
  | some msg => .error msg
  | none => .ok inp.receipt

/-! ## Helper Lemmas -/

private theorem eval_ok_iff (inp : Ch37Input) (r : Ch37Result) :
    evalCh37 inp = .ok r ↔ inp.firstError = none ∧ inp.receipt = r := by
  unfold evalCh37
  cases inp.firstError <;> simp

/-! ## Exported Theorems -/

theorem pre_overhaul_has_zero_min_issue_size
    (inp : Ch37Input) (r : Ch37Result)
    (h : evalCh37 inp = .ok r)
    (hPre : inp.listingDate.toKey < overhaul2020Cutoff.toKey) :
    r.minIssueSizeCents = 0 ∧ r.issueSizeExempt = true ∧ r.issueSizeMet = true := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  have hNot : ¬ (overhaul2020Cutoff.toKey ≤ inp.listingDate.toKey) := by omega
  simp [Ch37Input.receipt, overhaulInForce, hNot]

theorem post_overhaul_standard_enforces_100m_issue_size
    (inp : Ch37Input) (r : Ch37Result)
    (h : evalCh37 inp = .ok r)
    (hPost : overhaul2020Cutoff.toKey ≤ inp.listingDate.toKey)
    (hStd : inp.issueKind = .standardListed) :
    r.minIssueSizeCents = postMinIssueSizeCents ∧
      r.issueSizeExempt = false ∧
      (r.issueSizeMet = true ↔ postMinIssueSizeCents ≤ inp.issueSizeCents) := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  simp [Ch37Input.receipt, overhaulInForce, hPost, hStd]

theorem tap_and_unlisted_mtn_exempt_from_issue_size
    (inp : Ch37Input) (r : Ch37Result)
    (h : evalCh37 inp = .ok r)
    (hKind : inp.issueKind = .tapIssue ∨ inp.issueKind = .unlistedMtnDrawdown) :
    r.minIssueSizeCents = 0 ∧ r.issueSizeExempt = true ∧ r.issueSizeMet = true := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  rcases hKind with hTap | hMtn
  · simp [Ch37Input.receipt, hTap]
  · simp [Ch37Input.receipt, hMtn]

theorem regional_state_corp_exempt_iff_pre_overhaul (d : YMD) :
    isExemptEntity .regionalStateCorp (overhaulInForce d) = true ↔
      d.toKey < overhaul2020Cutoff.toKey := by
  simp only [isExemptEntity, overhaulInForce, Bool.not_eq_true', decide_eq_false_iff_not]
  omega

theorem always_exempt_entities_exempt_across_regimes (e : EntityType) (overhaul : Bool)
    (hEnt : e = .state ∨ e = .supranational ∨ e = .centralStateCorp ∨
            e = .equityListedHkex ∨ e = .absSpv ∨ e = .hkexListedReitRecourse) :
    isExemptEntity e overhaul = true := by
  rcases hEnt with rfl | rfl | rfl | rfl | rfl | rfl <;> rfl

theorem post_overhaul_raises_min_net_assets_10x
    (inp : Ch37Input) (r : Ch37Result)
    (h : evalCh37 inp = .ok r)
    (hPost : overhaul2020Cutoff.toKey ≤ inp.listingDate.toKey) :
    r.minNetAssetsCents = 10 * preMinNetAssetsCents ∧
      preMinNetAssetsCents < r.minNetAssetsCents := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  simp only [Ch37Input.receipt, overhaulInForce, hPost, decide_true, ite_true]
  decide

theorem denomination_below_500k_always_ineligible
    (inp : Ch37Input) (r : Ch37Result)
    (h : evalCh37 inp = .ok r)
    (hLow : inp.minDenominationInputCents < minDenominationCents) :
    r.denominationMet = false ∧ r.eligible = false := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  have hNotDenom : ¬ (minDenominationCents ≤ inp.minDenominationInputCents) := by omega
  simp [Ch37Input.receipt, hNotDenom]

theorem ineligible_if_not_pi_or_transferable_or_authorized
    (inp : Ch37Input) (r : Ch37Result)
    (h : evalCh37 inp = .ok r)
    (hFail : inp.professionalInvestorsOnly = false ∨
             inp.freelyTransferable = false ∨
             inp.dulyAuthorized = false) :
    r.eligible = false := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  rcases hFail with hPi | hTr | hAu
  · simp [Ch37Input.receipt, hPi]
  · simp [Ch37Input.receipt, hTr]
  · simp [Ch37Input.receipt, hAu]

theorem guaranteed_requires_wholly_owned_and_unconditional
    (inp : Ch37Input) (r : Ch37Result)
    (h : evalCh37 inp = .ok r)
    (hGuar : inp.issueStructure = .guaranteed)
    (hElig : r.eligible = true) :
    inp.guarantorWhollyOwnsIssuer = some true ∧
      inp.guarantorUnconditionalGuarantee = some true := by
  obtain ⟨hErr, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold Ch37Input.firstError at hErr
  have hMode : Ch37Input.firstError.checkModeError inp = none := by
    split at hErr
    · exact absurd hErr (by simp)
    · split at hErr
      · exact absurd hErr (by simp)
      · split at hErr
        · split at hErr
          · exact absurd hErr (by simp)
          · exact hErr
        · exact hErr
  unfold Ch37Input.firstError.checkModeError at hMode
  simp only [hGuar] at hMode
  split at hMode
  · exact absurd hMode (by simp)
  · split at hMode
    · exact absurd hMode (by simp)
    · cases hGt : inp.guarantorEntityType with
      | none => simp [hGt] at hMode
      | some gt =>
        cases hWo : inp.guarantorWhollyOwnsIssuer with
        | none => simp [hGt, hWo] at hMode
        | some wo =>
          cases hUc : inp.guarantorUnconditionalGuarantee with
          | none => simp [hGt, hWo, hUc] at hMode
          | some uc =>
            cases wo <;> cases uc
            · simp [Ch37Input.receipt, hGuar, hWo, hUc] at hElig
            · simp [Ch37Input.receipt, hGuar, hWo, hUc] at hElig
            · simp [Ch37Input.receipt, hGuar, hWo, hUc] at hElig
            · exact ⟨rfl, rfl⟩

theorem eligible_iff_failure_reasons_empty
    (inp : Ch37Input) (r : Ch37Result)
    (h : evalCh37 inp = .ok r) :
    r.eligible = true ↔ r.failureReasons.isEmpty = true := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  simp [Ch37Input.receipt]

/-! ## CLI -/

def ch37LeanTheorems : List String := [
  "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.pre_overhaul_has_zero_min_issue_size",
  "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.post_overhaul_standard_enforces_100m_issue_size",
  "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.tap_and_unlisted_mtn_exempt_from_issue_size",
  "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.regional_state_corp_exempt_iff_pre_overhaul",
  "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.always_exempt_entities_exempt_across_regimes",
  "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.post_overhaul_raises_min_net_assets_10x",
  "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.denomination_below_500k_always_ineligible",
  "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.ineligible_if_not_pi_or_transferable_or_authorized",
  "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.guaranteed_requires_wholly_owned_and_unconditional",
  "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.eligible_iff_failure_reasons_empty"
]

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def parseStrictNat (label s : String) : Except String Nat :=
  if s.isEmpty || !(s.all Char.isDigit) then
    .error s!"Invalid non-negative integer for {label}: {s}"
  else if s.length > 1 && s.startsWith "0" then
    .error s!"Leading zero not allowed for {label}: {s}"
  else
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseOptNat (label s : String) : Except String (Option Nat) :=
  if s == "-" then .ok none
  else (parseStrictNat label s).map some

private def parseStrictBool (label s : String) : Except String Bool :=
  if s == "true" then .ok true
  else if s == "false" then .ok false
  else .error s!"Invalid boolean for {label}: {s}"

private def parseOptBool (label s : String) : Except String (Option Bool) :=
  if s == "-" then .ok none
  else (parseStrictBool label s).map some

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => if d.toISO == s then .ok d else .error s!"{label} must use canonical YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseOptIso (label s : String) : Except String (Option YMD) :=
  if s == "-" then .ok none
  else (parseIsoStrict label s).map some

private def parseEntityType (s : String) : Except String EntityType :=
  match allEntityTypes.find? (·.toSlug == s) with
  | some e => .ok e
  | none => .error s!"Invalid entity_type: {s}"

private def parseOptEntityType (s : String) : Except String (Option EntityType) :=
  if s == "-" then .ok none
  else (parseEntityType s).map some

private def parseIssueStructure (s : String) : Except String IssueStructure :=
  if s == "standalone" then .ok .standalone
  else if s == "guaranteed" then .ok .guaranteed
  else .error s!"Invalid issue_structure: {s}"

private def parseIssueKind (s : String) : Except String IssueKind :=
  if s == "standard_listed" then .ok .standardListed
  else if s == "tap_issue" then .ok .tapIssue
  else if s == "unlisted_mtn_drawdown" then .ok .unlistedMtnDrawdown
  else .error s!"Invalid issue_kind: {s}"

def evalCh37Cli (args : List String) : Except String String := do
  match args with
  | [dateStr, entStr, structStr, kindStr, sizeStr, denomStr,
     transStr, authStr, piStr, fyStr,
     iNaStr, iYrsStr,
     gTypeStr, gWoStr, gUcStr, gNaStr, gYrsStr] =>
    let inp : Ch37Input := {
      listingDate := ← parseIsoStrict "listing_date" dateStr
      entityType := ← parseEntityType entStr
      issueStructure := ← parseIssueStructure structStr
      issueKind := ← parseIssueKind kindStr
      issueSizeCents := ← parseStrictNat "issue_size_cents" sizeStr
      minDenominationInputCents := ← parseStrictNat "min_denomination_cents" denomStr
      freelyTransferable := ← parseStrictBool "freely_transferable" transStr
      dulyAuthorized := ← parseStrictBool "duly_authorized" authStr
      professionalInvestorsOnly := ← parseStrictBool "professional_investors_only" piStr
      latestAuditedFyEndDate := ← parseOptIso "latest_audited_fy_end_date" fyStr
      issuerNetAssetsCents := ← parseOptNat "issuer_net_assets_cents" iNaStr
      issuerAuditedYears := ← parseOptNat "issuer_audited_years" iYrsStr
      guarantorEntityType := ← parseOptEntityType gTypeStr
      guarantorWhollyOwnsIssuer := ← parseOptBool "guarantor_wholly_owns_issuer" gWoStr
      guarantorUnconditionalGuarantee := ← parseOptBool "guarantor_unconditional_guarantee" gUcStr
      guarantorNetAssetsCents := ← parseOptNat "guarantor_net_assets_cents" gNaStr
      guarantorAuditedYears := ← parseOptNat "guarantor_audited_years" gYrsStr
    }
    let r ← evalCh37 inp
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr "hkex.mb_lr_ch37_debt_issues_pi_only"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("listing_date", jStr r.listingDate.toISO),
      ("regime", jStr r.regime),
      ("overhaul_2020_in_force", jBool r.overhaul2020InForce),
      ("entity_type", jStr r.entityType.toSlug),
      ("issue_structure", jStr r.issueStructure.toSlug),
      ("issue_kind", jStr r.issueKind.toSlug),
      ("latest_audited_fy_end_date", jOptStr (r.latestAuditedFyEndDate.map YMD.toISO)),
      ("min_net_assets_cents", jNat r.minNetAssetsCents),
      ("min_issue_size_cents", jNat r.minIssueSizeCents),
      ("min_denomination_cents", jNat r.minDenominationCents),
      ("min_audited_years", jNat r.minAuditedYears),
      ("issue_size_cents", jNat r.issueSizeCents),
      ("min_denomination_input_cents", jNat r.minDenominationInputCents),
      ("freely_transferable", jBool r.freelyTransferable),
      ("duly_authorized", jBool r.dulyAuthorized),
      ("professional_investors_only", jBool r.professionalInvestorsOnly),
      ("issuer_exempt_from_financial_tests", jBool r.issuerExemptFromFinancialTests),
      ("issuer_net_assets_cents", jOptNat r.issuerNetAssetsCents),
      ("issuer_audited_years", jOptNat r.issuerAuditedYears),
      ("issuer_net_assets_met", jOptBool r.issuerNetAssetsMet),
      ("issuer_audited_years_met", jOptBool r.issuerAuditedYearsMet),
      ("guarantor_entity_type", jOptStr (r.guarantorEntityType.map EntityType.toSlug)),
      ("guarantor_wholly_owns_issuer", jOptBool r.guarantorWhollyOwnsIssuer),
      ("guarantor_unconditional_guarantee", jOptBool r.guarantorUnconditionalGuarantee),
      ("guarantor_exempt_from_financial_tests", jOptBool r.guarantorExemptFromFinancialTests),
      ("guarantor_net_assets_cents", jOptNat r.guarantorNetAssetsCents),
      ("guarantor_audited_years", jOptNat r.guarantorAuditedYears),
      ("guarantor_net_assets_met", jOptBool r.guarantorNetAssetsMet),
      ("guarantor_audited_years_met", jOptBool r.guarantorAuditedYearsMet),
      ("financial_tests_applicable", jBool r.financialTestsApplicable),
      ("financial_tests_met", jBool r.financialTestsMet),
      ("guarantee_37_08_met", jOptBool r.guarantee3708Met),
      ("denomination_met", jBool r.denominationMet),
      ("issue_size_exempt", jBool r.issueSizeExempt),
      ("issue_size_met", jBool r.issueSizeMet),
      ("eligible", jBool r.eligible),
      ("eligibility_path", jStr r.eligibilityPath),
      ("failure_reasons", jArr (r.failureReasons.map jStr)),
      ("applied_rule_refs", jArr (r.appliedRuleRefs.map jStr)),
      ("lean_theorems", jArr (ch37LeanTheorems.map jStr))
    ]
  | _ =>
    .error "Usage: hk-rules hkex-ch37-debt <listing_date> <entity_type> <issue_structure> <issue_kind> <issue_size_cents> <min_denomination_cents> <freely_transferable> <duly_authorized> <professional_investors_only> <latest_audited_fy_end_date|-> <issuer_net_assets_cents|-> <issuer_audited_years|-> <guarantor_entity_type|-> <guarantor_wholly_owns|-> <guarantor_unconditional|-> <guarantor_net_assets_cents|-> <guarantor_audited_years|->"

private def runCh37Cli (args : List String) : IO UInt32 := do
  match evalCh37Cli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("hkex-ch37-debt", runCh37Cli)
]

end HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly
