/-
  HKRules.Rules.Cap219.ConveyancingTitleRoot15yr
  Clean-room formalization of Hong Kong Conveyancing and Property Ordinance (Cap. 219):
  - s. 13 proof of title (25-year regime eff. 1984-11-01; 15-year good root eff. 1988-06-03)
  - s. 3(1)-(2) written land-contract bar, equitable part-performance / court-sale saving,
    s. 6(2) parol short-lease saving & non-contract s. 4(2) dispositions
  - s. 4(1)-(2) deed requirement vs <=36-month short lease & other statutory carve-outs
  - ss. 23 & 23A (eff. 2003-05-09; s. 23A(3) sale-contract scope) rebuttable & 15-year conclusive execution presumptions
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap219.ConveyancingTitleRoot15yr

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Statutory Constants -/

def cpoCommencement : YMD := { year := 1984, month := 11, day := 1 }
def s13FifteenYrAmendment : YMD := { year := 1988, month := 6, day := 3 }
def s23aCommencement : YMD := { year := 2003, month := 5, day := 9 }

def s13InitialProofYears : Nat := 25
def s13CurrentProofYears : Nat := 15
def s42dShortLeaseMaxMonths : Nat := 36
def s42dMaxPremiumCents : Nat := 0
def s23aConclusiveYears : Nat := 15

def maxLeaseMonths : Nat := 12000
def maxPremiumCents : Nat := 1000000000000000

def ruleId : String := "cap219.conveyancing_title_root_15yr"

def cap219LeanTheorems : List String := [
  "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s13_regime_routing",
  "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s13_young_gov_lease_requires_lease_root",
  "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s13_good_root_requires_unbroken_chain",
  "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s3_writing_and_part_performance",
  "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s4_short_lease_carveout_exact",
  "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s4_deed_monotone",
  "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s23a_2_conclusive_overrides_contrary_proof",
  "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s23_rebuttable_fails_on_contrary_proof",
  "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_overall_compliant_decomposition"
]

/-! ## Domain Types -/

inductive RootDocType where
  | governmentLease
  | assignment
  | mortgageByAssignment
  | legalCharge
  | confirmatoryAssignment
  | assent
  | other
  deriving Repr, DecidableEq

def RootDocType.isIntermediateValid : RootDocType → Bool
  | .governmentLease | .assignment | .mortgageByAssignment | .legalCharge => true
  | .confirmatoryAssignment | .assent | .other => false

inductive DispositionKind where
  | assignmentLegalEstate
  | lease
  | assentPr
  | insolvencyDisclaimer
  | surrenderOperationOfLaw
  | receiptNoSeal
  | vestingOrder
  | operationOfLaw
  deriving Repr, DecidableEq

def DispositionKind.isOtherS42Exempt : DispositionKind → Bool
  | .assentPr | .insolvencyDisclaimer | .surrenderOperationOfLaw
  | .receiptNoSeal | .vestingOrder | .operationOfLaw => true
  | .assignmentLegalEstate | .lease => false

structure TitleRootInput where
  contractDate : YMD
  governmentLeaseDate : YMD
  rootDocDate : YMD
  rootDocType : RootDocType
  rootDealsWithWholeEstate : Bool
  chainUnbroken : Bool
  contractInWriting : Bool
  contractSignedByPartyCharged : Bool
  partPerformanceOrCourtSale : Bool
  dispositionKind : DispositionKind
  instrumentExecutedByDeed : Bool
  leaseTermMonths : Nat
  leaseInPossession : Bool
  leaseAtBestRent : Bool
  leasePremiumCents : Nat
  executionDocDate : YMD
  executedByCorporation : Bool
  appearsDulyExecuted : Bool
  attestedByPotentialOfficers : Bool
  contraryProofExists : Bool
  deriving Repr, DecidableEq

structure TitleRootResult where
  contractDate : YMD
  s13Regime : String
  s13RequiredYears : Nat
  s13CutoffDate : YMD
  govLeaseYoungerThanPeriod : Bool
  rootTypeValid : Bool
  rootMeetsAgeRequirement : Bool
  rootWholeEstateSatisfied : Bool
  daysShortOfS13Cutoff : Nat
  s13GoodRootSatisfied : Bool
  s3WritingSatisfied : Bool
  s3Enforceable : Bool
  s3Basis : String
  s42dLeaseExempt : Bool
  s4OtherExempt : Bool
  s4DeedExempt : Bool
  s4DeedRequired : Bool
  s4FormalitiesSatisfied : Bool
  s4Basis : String
  s23aInForce : Bool
  s23aCutoffDate : YMD
  execDocMeets15yrAge : Bool
  s23a2ConclusivePresumption : Bool
  s23a1RebuttablePresumption : Bool
  s23GeneralPresumption : Bool
  executionPresumedValid : Bool
  executionPresumptionBasis : String
  overallCompliant : Bool
  deriving Repr, DecidableEq

/-! ## Pure Calendar Arithmetic -/

def subtractYears (d : YMD) (years : Nat) : YMD :=
  let targetYear := d.year - years
  { year := targetYear, month := d.month, day := min d.day (daysInMonth targetYear d.month) }

def toDayNum (d : YMD) : Nat :=
  let y := d.year - (if d.month ≤ 2 then 1 else 0)
  let era := y / 400
  let yoe := y - era * 400
  let mp := if d.month ≤ 2 then d.month + 9 else d.month - 3
  let doy := (153 * mp + 2) / 5 + d.day - 1
  let doe := yoe * 365 + yoe / 4 - yoe / 100 + doy
  era * 146097 + doe

/-! ## Pure Core Evaluator -/

def evalTitleRootPure (inp : TitleRootInput) : TitleRootResult :=
  let is15yr := s13FifteenYrAmendment.toKey ≤ inp.contractDate.toKey
  let s13Years := if is15yr then s13CurrentProofYears else s13InitialProofYears
  let s13Regime := if is15yr then "cap219_s13_15yr" else "cap219_s13_25yr"
  let s13Cutoff := subtractYears inp.contractDate s13Years
  let govYounger := decide (s13Cutoff.toKey < inp.governmentLeaseDate.toKey)
  let rootIsGov := decide (inp.rootDocType = .governmentLease)
  let rootDateEqGov := decide (inp.rootDocDate.toKey = inp.governmentLeaseDate.toKey)
  let rootDateLeCutoff := decide (inp.rootDocDate.toKey ≤ s13Cutoff.toKey)
  let rootTypeValid := if govYounger then rootIsGov else inp.rootDocType.isIntermediateValid
  let rootMeetsAge := if govYounger then (rootIsGov && rootDateEqGov) else rootDateLeCutoff
  let daysShort := if govYounger || rootDateLeCutoff then 0 else (toDayNum inp.rootDocDate - toDayNum s13Cutoff)
  let rootWhole := if rootIsGov then true else inp.rootDealsWithWholeEstate
  let s13Satisfied := rootMeetsAge && rootTypeValid && rootWhole && inp.chainUnbroken

  let s42dLease :=
    decide (inp.dispositionKind = .lease) &&
    decide (inp.leaseTermMonths ≤ s42dShortLeaseMaxMonths) &&
    inp.leaseInPossession &&
    inp.leaseAtBestRent &&
    decide (inp.leasePremiumCents ≤ s42dMaxPremiumCents)
  let s4Other := inp.dispositionKind.isOtherS42Exempt
  let s4Exempt := s42dLease || s4Other
  let s4Required := !s4Exempt
  let s4Satisfied := s4Exempt || inp.instrumentExecutedByDeed
  let s4Basis :=
    if s42dLease then "s4_2d_short_lease_exempt"
    else if s4Other then "s4_2_statutory_exempt"
    else if inp.instrumentExecutedByDeed then "s4_1_deed_executed"
    else "s4_1_deed_missing"

  let s3Writing := inp.contractInWriting && inp.contractSignedByPartyCharged
  let s3Enforceable := s3Writing || inp.partPerformanceOrCourtSale || s42dLease || s4Other
  let s3Basis :=
    if s3Writing then "s3_1_signed_writing"
    else if inp.partPerformanceOrCourtSale then "s3_2_part_performance_or_court_sale"
    else if s42dLease then "s6_2_parol_short_lease"
    else if s4Other then "s3_1_not_applicable_non_contract_disposition"
    else "unenforceable_no_writing"

  let s23aInForce := decide (s23aCommencement.toKey ≤ inp.contractDate.toKey)
  let s23aEligibleDisp := decide (inp.dispositionKind = .assignmentLegalEstate)
  let s23aCutoff := subtractYears inp.contractDate s23aConclusiveYears
  let execMeets15 := decide (inp.executionDocDate.toKey ≤ s23aCutoff.toKey)
  let execPre2003 := decide (inp.executionDocDate.toKey < s23aCommencement.toKey)
  let s23a2Conclusive := s23aInForce && s23aEligibleDisp && inp.executedByCorporation && execMeets15
  let s23a1Rebuttable :=
    s23aInForce && s23aEligibleDisp && inp.executedByCorporation && execPre2003 &&
    inp.attestedByPotentialOfficers && (!inp.contraryProofExists)
  let s23General := inp.appearsDulyExecuted && (!inp.contraryProofExists)
  let execValid := s23a2Conclusive || s23a1Rebuttable || s23General
  let execBasis :=
    if s23a2Conclusive then "s23a_2_conclusive_15yr_corporate"
    else if s23a1Rebuttable then "s23a_1_rebuttable_pre_2003_corporate"
    else if s23General then "s23_general_rebuttable"
    else if inp.contraryProofExists &&
            (inp.appearsDulyExecuted ||
             (s23aInForce && s23aEligibleDisp && inp.executedByCorporation && execPre2003 && inp.attestedByPotentialOfficers))
    then "rebutted_by_contrary_proof"
    else "no_statutory_presumption"

  let overall := s13Satisfied && s3Enforceable && s4Satisfied && execValid
  {
    contractDate := inp.contractDate
    s13Regime := s13Regime
    s13RequiredYears := s13Years
    s13CutoffDate := s13Cutoff
    govLeaseYoungerThanPeriod := govYounger
    rootTypeValid := rootTypeValid
    rootMeetsAgeRequirement := rootMeetsAge
    rootWholeEstateSatisfied := rootWhole
    daysShortOfS13Cutoff := daysShort
    s13GoodRootSatisfied := s13Satisfied
    s3WritingSatisfied := s3Writing
    s3Enforceable := s3Enforceable
    s3Basis := s3Basis
    s42dLeaseExempt := s42dLease
    s4OtherExempt := s4Other
    s4DeedExempt := s4Exempt
    s4DeedRequired := s4Required
    s4FormalitiesSatisfied := s4Satisfied
    s4Basis := s4Basis
    s23aInForce := s23aInForce
    s23aCutoffDate := s23aCutoff
    execDocMeets15yrAge := execMeets15
    s23a2ConclusivePresumption := s23a2Conclusive
    s23a1RebuttablePresumption := s23a1Rebuttable
    s23GeneralPresumption := s23General
    executionPresumedValid := execValid
    executionPresumptionBasis := execBasis
    overallCompliant := overall
  }

def evalTitleRoot (inp : TitleRootInput) : Except String TitleRootResult := do
  if inp.leaseTermMonths > maxLeaseMonths then
    throw "lease_term_months exceeds maximum."
  if inp.leasePremiumCents > maxPremiumCents then
    throw "lease_premium_cents exceeds maximum."
  if inp.contractDate.toKey < cpoCommencement.toKey then
    throw "contract_date must be on or after Cap. 219 commencement (1984-11-01)."
  if inp.governmentLeaseDate.toKey > inp.contractDate.toKey then
    throw "government_lease_date cannot be after contract_date."
  if inp.rootDocDate.toKey < inp.governmentLeaseDate.toKey then
    throw "root_doc_date cannot be before government_lease_date."
  if inp.rootDocDate.toKey > inp.contractDate.toKey then
    throw "root_doc_date cannot be after contract_date."
  if inp.executionDocDate.toKey < inp.governmentLeaseDate.toKey then
    throw "execution_doc_date cannot be before government_lease_date."
  if inp.executionDocDate.toKey > inp.contractDate.toKey then
    throw "execution_doc_date cannot be after contract_date."
  if inp.rootDocType == .governmentLease && inp.rootDocDate.toKey != inp.governmentLeaseDate.toKey then
    throw "root_doc_date must equal government_lease_date when root_doc_type is government_lease."
  if inp.dispositionKind == .lease && inp.leaseTermMonths < 1 then
    throw "lease_term_months must be >= 1 when disposition_kind is lease."
  if inp.dispositionKind != .lease &&
     (inp.leaseTermMonths != 0 || inp.leaseInPossession || inp.leaseAtBestRent || inp.leasePremiumCents != 0) then
    throw "Lease-specific fields must be 0/false for non-lease dispositions."
  return evalTitleRootPure inp

/-! ## Universal General-Property Theorems -/

theorem cap219_s13_regime_routing (inp : TitleRootInput) :
    (s13FifteenYrAmendment.toKey ≤ inp.contractDate.toKey →
      (evalTitleRootPure inp).s13RequiredYears = 15 ∧
      (evalTitleRootPure inp).s13Regime = "cap219_s13_15yr" ∧
      (evalTitleRootPure inp).s13CutoffDate = subtractYears inp.contractDate 15) ∧
    (inp.contractDate.toKey < s13FifteenYrAmendment.toKey →
      (evalTitleRootPure inp).s13RequiredYears = 25 ∧
      (evalTitleRootPure inp).s13Regime = "cap219_s13_25yr" ∧
      (evalTitleRootPure inp).s13CutoffDate = subtractYears inp.contractDate 25) := by
  constructor
  · intro h
    simp [evalTitleRootPure, h, s13CurrentProofYears]
  · intro h
    have hnot : ¬ (s13FifteenYrAmendment.toKey ≤ inp.contractDate.toKey) := by omega
    simp [evalTitleRootPure, hnot, s13InitialProofYears]

theorem cap219_s13_young_gov_lease_requires_lease_root (inp : TitleRootInput)
    (hyoung : (evalTitleRootPure inp).govLeaseYoungerThanPeriod = true)
    (hgood : (evalTitleRootPure inp).s13GoodRootSatisfied = true) :
    inp.rootDocType = .governmentLease ∧ inp.rootDocDate.toKey = inp.governmentLeaseDate.toKey := by
  unfold evalTitleRootPure at hyoung hgood
  dsimp only at hyoung hgood
  rw [hyoung] at hgood
  simp only [Bool.and_eq_true, decide_eq_true_eq, ite_true] at hgood
  exact ⟨hgood.1.1.1.1, hgood.1.1.1.2⟩

theorem cap219_s13_good_root_requires_unbroken_chain (inp : TitleRootInput)
    (hgood : (evalTitleRootPure inp).s13GoodRootSatisfied = true) :
    inp.chainUnbroken = true ∧ (evalTitleRootPure inp).daysShortOfS13Cutoff = 0 := by
  unfold evalTitleRootPure at hgood ⊢
  dsimp only at hgood ⊢
  simp only [Bool.and_eq_true] at hgood
  refine ⟨hgood.2, ?_⟩
  have hage_branch := hgood.1.1.1
  split at hage_branch
  · rename_i hg
    simp only [hg, ite_true]
    by_cases hl : (subtractYears inp.contractDate s13CurrentProofYears).toKey < inp.governmentLeaseDate.toKey
    · simp [hl]
    · simp [hl] at hage_branch
      simp [hl, hage_branch]
  · rename_i hg
    simp only [hg, ite_false]
    by_cases hl : (subtractYears inp.contractDate s13InitialProofYears).toKey < inp.governmentLeaseDate.toKey
    · simp [hl]
    · simp [hl] at hage_branch
      simp [hl, hage_branch]

theorem cap219_s3_writing_and_part_performance (inp : TitleRootInput) :
    (evalTitleRootPure inp).s3Enforceable =
      ((inp.contractInWriting && inp.contractSignedByPartyCharged) ||
       inp.partPerformanceOrCourtSale ||
       (evalTitleRootPure inp).s42dLeaseExempt ||
       (evalTitleRootPure inp).s4OtherExempt) ∧
    ((evalTitleRootPure inp).s3WritingSatisfied = true →
      (evalTitleRootPure inp).s3Basis = "s3_1_signed_writing") := by
  constructor
  · rfl
  · intro hw
    unfold evalTitleRootPure at hw ⊢
    dsimp only at hw ⊢
    simp [hw]

theorem cap219_s4_short_lease_carveout_exact (inp : TitleRootInput)
    (hlease : inp.dispositionKind = .lease) :
    ((evalTitleRootPure inp).s42dLeaseExempt = true ↔
      inp.leaseTermMonths ≤ 36 ∧ inp.leaseInPossession = true ∧
      inp.leaseAtBestRent = true ∧ inp.leasePremiumCents = 0) ∧
    (evalTitleRootPure inp).s4DeedRequired = !(evalTitleRootPure inp).s4DeedExempt := by
  constructor
  · unfold evalTitleRootPure
    dsimp only
    simp [hlease, s42dShortLeaseMaxMonths, s42dMaxPremiumCents, Bool.and_eq_true]
    constructor
    · rintro ⟨⟨⟨h1, h2⟩, h3⟩, h4⟩
      exact ⟨of_decide_eq_true h1, h2, h3, h4⟩
    · rintro ⟨h1, h2, h3, h4⟩
      exact ⟨⟨⟨decide_eq_true h1, h2⟩, h3⟩, h4⟩
  · simp [evalTitleRootPure]

theorem cap219_s4_deed_monotone (inp : TitleRootInput)
    (_h : (evalTitleRootPure inp).s4FormalitiesSatisfied = true) :
    (evalTitleRootPure { inp with instrumentExecutedByDeed := true }).s4FormalitiesSatisfied = true := by
  unfold evalTitleRootPure
  dsimp only
  simp [Bool.or_true]

theorem cap219_s23a_2_conclusive_overrides_contrary_proof (inp : TitleRootInput)
    (hin : s23aCommencement.toKey ≤ inp.contractDate.toKey)
    (hassign : inp.dispositionKind = .assignmentLegalEstate)
    (hcorp : inp.executedByCorporation = true)
    (hage : inp.executionDocDate.toKey ≤ (subtractYears inp.contractDate 15).toKey) :
    (evalTitleRootPure inp).s23a2ConclusivePresumption = true ∧
    (evalTitleRootPure inp).executionPresumedValid = true ∧
    (evalTitleRootPure inp).executionPresumptionBasis = "s23a_2_conclusive_15yr_corporate" := by
  unfold evalTitleRootPure
  dsimp only
  simp [s23aConclusiveYears, hin, hassign, hcorp, hage]

theorem cap219_s23_rebuttable_fails_on_contrary_proof (inp : TitleRootInput)
    (hnoconcl : (evalTitleRootPure inp).s23a2ConclusivePresumption = false)
    (hcontra : inp.contraryProofExists = true) :
    (evalTitleRootPure inp).executionPresumedValid = false := by
  unfold evalTitleRootPure at hnoconcl ⊢
  dsimp only at hnoconcl ⊢
  simp [hcontra]
  intro h1 h2 h3
  by_cases hle : inp.executionDocDate.toKey ≤ (subtractYears inp.contractDate s23aConclusiveYears).toKey
  · simp [h1, h2, h3, hle] at hnoconcl
  · omega

theorem cap219_overall_compliant_decomposition (inp : TitleRootInput) :
    (evalTitleRootPure inp).overallCompliant =
      ((evalTitleRootPure inp).s13GoodRootSatisfied &&
       (evalTitleRootPure inp).s3Enforceable &&
       (evalTitleRootPure inp).s4FormalitiesSatisfied &&
       (evalTitleRootPure inp).executionPresumedValid) := by
  simp only [evalTitleRootPure]

/-! ## Strict CLI Parsers & Command Entry Point -/

private def parseNatStrict (label s : String) : Except String Nat :=
  if s.isEmpty || !(s.all Char.isDigit) || (s.length > 1 && s.startsWith "0") then
    .error s!"Invalid non-negative integer for {label}: {s}"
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
  | some d => if d.toISO == s then .ok d else .error s!"{label} must use YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseRootDocType (s : String) : Except String RootDocType :=
  if s == "government_lease" then .ok .governmentLease
  else if s == "assignment" then .ok .assignment
  else if s == "mortgage_by_assignment" then .ok .mortgageByAssignment
  else if s == "legal_charge" then .ok .legalCharge
  else if s == "confirmatory_assignment" then .ok .confirmatoryAssignment
  else if s == "assent" then .ok .assent
  else if s == "other" then .ok .other
  else .error s!"Unsupported root_doc_type: {s}"

private def parseDispositionKind (s : String) : Except String DispositionKind :=
  if s == "assignment_legal_estate" then .ok .assignmentLegalEstate
  else if s == "lease" then .ok .lease
  else if s == "assent_pr" then .ok .assentPr
  else if s == "insolvency_disclaimer" then .ok .insolvencyDisclaimer
  else if s == "surrender_operation_of_law" then .ok .surrenderOperationOfLaw
  else if s == "receipt_no_seal" then .ok .receiptNoSeal
  else if s == "vesting_order" then .ok .vestingOrder
  else if s == "operation_of_law" then .ok .operationOfLaw
  else .error s!"Unsupported disposition_kind: {s}"

def evalTitleRootCli (args : List String) : Except String String := do
  match args with
  | [contractStr, govStr, rootDateStr, rootTypeStr, wholeStr, chainStr,
     writingStr, signedStr, partPerfStr, dispStr, deedStr, termStr,
     possStr, bestRentStr, premStr, execDateStr, corpStr, appearsStr,
     attestedStr, contraStr] =>
    let inp : TitleRootInput := {
      contractDate := ← parseIsoStrict "contract_date" contractStr
      governmentLeaseDate := ← parseIsoStrict "government_lease_date" govStr
      rootDocDate := ← parseIsoStrict "root_doc_date" rootDateStr
      rootDocType := ← parseRootDocType rootTypeStr
      rootDealsWithWholeEstate := ← parseBoolStrict "root_deals_with_whole_estate" wholeStr
      chainUnbroken := ← parseBoolStrict "chain_unbroken" chainStr
      contractInWriting := ← parseBoolStrict "contract_in_writing" writingStr
      contractSignedByPartyCharged := ← parseBoolStrict "contract_signed_by_party_charged" signedStr
      partPerformanceOrCourtSale := ← parseBoolStrict "part_performance_or_court_sale" partPerfStr
      dispositionKind := ← parseDispositionKind dispStr
      instrumentExecutedByDeed := ← parseBoolStrict "instrument_executed_by_deed" deedStr
      leaseTermMonths := ← parseNatStrict "lease_term_months" termStr
      leaseInPossession := ← parseBoolStrict "lease_in_possession" possStr
      leaseAtBestRent := ← parseBoolStrict "lease_at_best_rent" bestRentStr
      leasePremiumCents := ← parseNatStrict "lease_premium_cents" premStr
      executionDocDate := ← parseIsoStrict "execution_doc_date" execDateStr
      executedByCorporation := ← parseBoolStrict "executed_by_corporation" corpStr
      appearsDulyExecuted := ← parseBoolStrict "appears_duly_executed" appearsStr
      attestedByPotentialOfficers := ← parseBoolStrict "attested_by_potential_officers" attestedStr
      contraryProofExists := ← parseBoolStrict "contrary_proof_exists" contraStr
    }
    let r ← evalTitleRoot inp
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("contract_date", jStr r.contractDate.toISO),
      ("s13_regime", jStr r.s13Regime),
      ("s13_required_years", jNat r.s13RequiredYears),
      ("s13_cutoff_date", jStr r.s13CutoffDate.toISO),
      ("gov_lease_younger_than_period", jBool r.govLeaseYoungerThanPeriod),
      ("root_type_valid", jBool r.rootTypeValid),
      ("root_meets_age_requirement", jBool r.rootMeetsAgeRequirement),
      ("root_whole_estate_satisfied", jBool r.rootWholeEstateSatisfied),
      ("days_short_of_s13_cutoff", jNat r.daysShortOfS13Cutoff),
      ("s13_good_root_satisfied", jBool r.s13GoodRootSatisfied),
      ("s3_writing_satisfied", jBool r.s3WritingSatisfied),
      ("s3_enforceable", jBool r.s3Enforceable),
      ("s3_basis", jStr r.s3Basis),
      ("s4_2d_lease_exempt", jBool r.s42dLeaseExempt),
      ("s4_other_exempt", jBool r.s4OtherExempt),
      ("s4_deed_exempt", jBool r.s4DeedExempt),
      ("s4_deed_required", jBool r.s4DeedRequired),
      ("s4_formalities_satisfied", jBool r.s4FormalitiesSatisfied),
      ("s4_basis", jStr r.s4Basis),
      ("s23a_in_force", jBool r.s23aInForce),
      ("s23a_cutoff_date", jStr r.s23aCutoffDate.toISO),
      ("exec_doc_meets_15yr_age", jBool r.execDocMeets15yrAge),
      ("s23a_2_conclusive_presumption", jBool r.s23a2ConclusivePresumption),
      ("s23a_1_rebuttable_presumption", jBool r.s23a1RebuttablePresumption),
      ("s23_general_presumption", jBool r.s23GeneralPresumption),
      ("execution_presumed_valid", jBool r.executionPresumedValid),
      ("execution_presumption_basis", jStr r.executionPresumptionBasis),
      ("overall_compliant", jBool r.overallCompliant),
      ("lean_theorems", jArr (cap219LeanTheorems.map jStr))
    ]
  | _ => .error "expected 20 arguments"

private def runTitleRootCli (args : List String) : IO UInt32 := do
  if args.length != 20 then
    IO.eprintln "Usage: hk-rules cap219-title-root <contract_date> <government_lease_date> <root_doc_date> <root_doc_type> <root_deals_with_whole_estate> <chain_unbroken> <contract_in_writing> <contract_signed_by_party_charged> <part_performance_or_court_sale> <disposition_kind> <instrument_executed_by_deed> <lease_term_months> <lease_in_possession> <lease_at_best_rent> <lease_premium_cents> <execution_doc_date> <executed_by_corporation> <appears_duly_executed> <attested_by_potential_officers> <contrary_proof_exists>"
    return 1
  match evalTitleRootCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap219-title-root", runTitleRootCli)
]

end HKRules.Rules.Cap219.ConveyancingTitleRoot15yr
