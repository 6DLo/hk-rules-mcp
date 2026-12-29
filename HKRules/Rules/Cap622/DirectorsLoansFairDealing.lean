/-
  HKRules.Rules.Cap622.DirectorsLoansFairDealing
  Clean-room formalization of Hong Kong Companies Ordinance (Cap. 622) Part 11
  (Fair Dealing by Directors, effective 2014-03-03) and legacy Cap. 32 s. 157HA:
  - Division 2 (ss. 500-505): 5% net-assets / called-up share capital de minimis exemption.
  - Division 2 (ss. 509-510, s. 498): home loan & leasing 10% total-exposure exemptions under
    Cap. 622 (legacy Cap. 32 s. 157HA 80% property-value cap and 5% net-assets cap removed).
  - Division 3 (ss. 518, 521, 525, 527): HK$100,000 aggregate loss-of-office small-payment ceiling.
  - Division 4 (ss. 532, 534, 535): >36-month guaranteed director service contract approval gate,
    s. 534(4) >6-month early-renewal aggregation, and s. 535 void/reasonable-notice consequence.

  Exact integer arithmetic; pure Lean 4.36.0 kernel formalization with zero external dependencies.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap622.DirectorsLoansFairDealing

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Statutory Constants -/

def ruleId : String :=
  "companies.cap622.directors_loans_fair_dealing"

def verificationTier : String :=
  "tier3_lean4_proved"

def cap622Part11Cutoff : YMD :=
  { year := 2014, month := 3, day := 3 }

def denomBps : Nat := 10000
def s505ThresholdBps : Nat := 500
def s505ThresholdPct : Nat := 5
def s509CurrentCapBps : Nat := 1000
def s509CurrentCapPct : Nat := 10
def s509LegacyCapBps : Nat := 500
def s509LegacyCapPct : Nat := 5
def s509LegacyPropCapBps : Nat := 8000
def s525SmallPaymentCents : Nat := 10000000
def s534MaxTermMonths : Nat := 36
def s534EarlyRenewalMonths : Nat := 6

def maxAmountCents : Nat := 10000000000000000
def maxTermMonths : Nat := 1200

/-! ## Domain Types -/

inductive Mode where
  | directorLoanDeMinimisS505
  | homeLoanOrLeaseS509S510
  | lossOfOfficeS521S525
  | serviceContractS534S535
  deriving Repr, DecidableEq

def Mode.toSlug : Mode → String
  | .directorLoanDeMinimisS505 => "director_loan_de_minimis_s505"
  | .homeLoanOrLeaseS509S510 => "home_loan_or_lease_s509_s510"
  | .lossOfOfficeS521S525 => "loss_of_office_s521_s525"
  | .serviceContractS534S535 => "service_contract_s534_s535"

inductive CompanyType where
  | privateCo
  | specified
  deriving Repr, DecidableEq

def CompanyType.toSlug : CompanyType → String
  | .privateCo => "private"
  | .specified => "specified"

inductive TransactionKind where
  | loan
  | quasiLoan
  | creditTransaction
  deriving Repr, DecidableEq

def TransactionKind.toSlug : TransactionKind → String
  | .loan => "loan"
  | .quasiLoan => "quasi_loan"
  | .creditTransaction => "credit_transaction"

inductive RecipientKind where
  | director
  | controlledBodyCorporate
  | connectedEntity
  deriving Repr, DecidableEq

def RecipientKind.toSlug : RecipientKind → String
  | .director => "director"
  | .controlledBodyCorporate => "controlled_body_corporate"
  | .connectedEntity => "connected_entity"

inductive ExceptionType where
  | homeLoanS509
  | leasingS510
  deriving Repr, DecidableEq

def ExceptionType.toSlug : ExceptionType → String
  | .homeLoanS509 => "home_loan_s509"
  | .leasingS510 => "leasing_s510"

structure EvalInput where
  mode : Mode
  txDate : YMD
  companyType : CompanyType := .specified
  transactionKind : TransactionKind := .loan
  recipientKind : RecipientKind := .director
  exceptionType : ExceptionType := .homeLoanS509
  transactionAmountCents : Nat := 0
  existingRelevantCents : Nat := 0
  hasRelevantFinancialStatements : Bool := true
  netAssetsCents : Nat := 0
  calledUpShareCapitalCents : Nat := 0
  propertyValueCents : Nat := 0
  guaranteedTermMonths : Nat := 0
  isFurtherContract : Bool := false
  existingUnexpiredMonths : Nat := 0
  monthsBeforeExpiry : Nat := 0
  pursuantToExistingRight : Bool := false
  priorMemberApproval : Bool := false
  deriving Repr, DecidableEq

structure EvalResult where
  mode : Mode
  regime : String
  txDate : YMD
  companyType : String
  transactionKind : String
  recipientKind : String
  exceptionType : String
  statutorySection : String
  prohibitedWithoutException : Bool
  referenceBaseCents : Nat
  aggregateAmountCents : Nat
  thresholdBps : Nat
  thresholdPct : Nat
  maxExemptCents : Nat
  propertyValueCapApplies : Bool
  propertyValueCapCents : Nat
  withinPropertyValueCap : Bool
  earlyRenewalAggregationApplied : Bool
  effectiveGuaranteedMonths : Nat
  maxExemptMonths : Nat
  withinExemption : Bool
  memberApprovalRequired : Bool
  compliant : Bool
  civilConsequence : String
  criminalOffence : Bool
  deriving Repr, DecidableEq

/-! ## Core Pure Evaluators -/

def isLegacyDate (d : YMD) : Bool :=
  decide (d.toKey < cap622Part11Cutoff.toKey)

def referenceBase (hasFs : Bool) (netAssets calledUp : Nat) : Nat :=
  if hasFs then netAssets else calledUp

def floorBpsCap (base bps : Nat) : Nat :=
  (base * bps) / denomBps

def withinBpsCap (amt base bps : Nat) : Bool :=
  decide (amt * denomBps ≤ base * bps)

def s505Prohibited (co : CompanyType) (tk : TransactionKind) (rk : RecipientKind) : Bool :=
  match co with
  | .specified => true
  | .privateCo =>
    match tk, rk with
    | .loan, .director => true
    | .loan, .controlledBodyCorporate => true
    | _, _ => false

def s509S510Prohibited (co : CompanyType) (ex : ExceptionType) : Bool :=
  match co, ex with
  | .specified, _ => true
  | .privateCo, .homeLoanS509 => true
  | .privateCo, .leasingS510 => false

def s534EarlyRenewalApplies (isFurther pursuantRight : Bool) (monthsBefore : Nat) : Bool :=
  isFurther && !pursuantRight && decide (s534EarlyRenewalMonths < monthsBefore)

def s534EffectiveMonths (baseMonths existingUnexpired : Nat) (isFurther pursuantRight : Bool) (monthsBefore : Nat) : Nat :=
  baseMonths + (if s534EarlyRenewalApplies isFurther pursuantRight monthsBefore then existingUnexpired else 0)

def evalFairDealing (inp : EvalInput) : EvalResult :=
  let legacy := isLegacyDate inp.txDate
  let regime := if legacy then "cap32_legacy" else "cap622_current"
  match inp.mode with
  | .directorLoanDeMinimisS505 =>
    let prohibited := s505Prohibited inp.companyType inp.transactionKind inp.recipientKind
    let base := referenceBase inp.hasRelevantFinancialStatements inp.netAssetsCents inp.calledUpShareCapitalCents
    let agg := inp.transactionAmountCents + inp.existingRelevantCents
    let bps := s505ThresholdBps
    let pct := s505ThresholdPct
    let maxCap := floorBpsCap base bps
    let within := withinBpsCap agg base bps
    let approvalReq := prohibited && !within
    let comp := !approvalReq || inp.priorMemberApproval
    let baseSec := if legacy then "Cap. 32 ss. 157H-157HA (pre-2014-03-03)" else "Cap. 622 ss. 500-505, 513-514"
    let scopeNote := if legacy then "private company outside legacy quasi-loan/credit scope" else "private company outside ss. 501-503"
    let sec := if prohibited then baseSec else baseSec ++ " (" ++ scopeNote ++ ")"
    let civil := if comp then "none" else if legacy then "voidable_cap32_legacy" else "voidable_s513"
    let crim := !comp && legacy
    {
      mode := .directorLoanDeMinimisS505
      regime := regime
      txDate := inp.txDate
      companyType := inp.companyType.toSlug
      transactionKind := inp.transactionKind.toSlug
      recipientKind := inp.recipientKind.toSlug
      exceptionType := "not_applicable"
      statutorySection := sec
      prohibitedWithoutException := prohibited
      referenceBaseCents := base
      aggregateAmountCents := agg
      thresholdBps := bps
      thresholdPct := pct
      maxExemptCents := maxCap
      propertyValueCapApplies := false
      propertyValueCapCents := 0
      withinPropertyValueCap := true
      earlyRenewalAggregationApplied := false
      effectiveGuaranteedMonths := 0
      maxExemptMonths := 0
      withinExemption := within
      memberApprovalRequired := approvalReq
      compliant := comp
      civilConsequence := civil
      criminalOffence := crim
    }
  | .homeLoanOrLeaseS509S510 =>
    let base := referenceBase inp.hasRelevantFinancialStatements inp.netAssetsCents inp.calledUpShareCapitalCents
    let agg := inp.transactionAmountCents + inp.existingRelevantCents
    let bps := if legacy then s509LegacyCapBps else s509CurrentCapBps
    let pct := if legacy then s509LegacyCapPct else s509CurrentCapPct
    let propCapApplies := legacy && (inp.exceptionType == .homeLoanS509)
    let propCapCents := if propCapApplies then floorBpsCap inp.propertyValueCents s509LegacyPropCapBps else 0
    let withinProp := if propCapApplies then withinBpsCap agg inp.propertyValueCents s509LegacyPropCapBps else true
    let maxCap := floorBpsCap base bps
    let withinExp := withinBpsCap agg base bps
    let within := withinExp && withinProp
    let prohibited := s509S510Prohibited inp.companyType inp.exceptionType
    let approvalReq := prohibited && !within
    let comp := !approvalReq || inp.priorMemberApproval
    let baseSec :=
      match legacy, inp.exceptionType with
      | true, _ => "Cap. 32 s. 157HA (pre-2014-03-03)"
      | false, .homeLoanS509 => "Cap. 622 s. 509 (with s. 498 total exposure)"
      | false, .leasingS510 => "Cap. 622 s. 510 (with s. 498 total exposure)"
    let scopeNote := if legacy then "private company outside legacy credit scope" else "private company outside s. 503"
    let sec := if prohibited then baseSec else baseSec ++ " (" ++ scopeNote ++ ")"
    let civil := if comp then "none" else if legacy then "voidable_cap32_legacy" else "voidable_s513"
    let crim := !comp && legacy
    {
      mode := .homeLoanOrLeaseS509S510
      regime := regime
      txDate := inp.txDate
      companyType := inp.companyType.toSlug
      transactionKind := "not_applicable"
      recipientKind := "not_applicable"
      exceptionType := inp.exceptionType.toSlug
      statutorySection := sec
      prohibitedWithoutException := prohibited
      referenceBaseCents := base
      aggregateAmountCents := agg
      thresholdBps := bps
      thresholdPct := pct
      maxExemptCents := maxCap
      propertyValueCapApplies := propCapApplies
      propertyValueCapCents := propCapCents
      withinPropertyValueCap := withinProp
      earlyRenewalAggregationApplied := false
      effectiveGuaranteedMonths := 0
      maxExemptMonths := 0
      withinExemption := within
      memberApprovalRequired := approvalReq
      compliant := comp
      civilConsequence := civil
      criminalOffence := crim
    }
  | .lossOfOfficeS521S525 =>
    let agg := inp.transactionAmountCents + inp.existingRelevantCents
    let within := decide (agg ≤ s525SmallPaymentCents)
    let approvalReq := !within
    let comp := within || inp.priorMemberApproval
    let civil := if comp then "none" else "held_on_trust_and_indemnity_s527"
    {
      mode := .lossOfOfficeS521S525
      regime := regime
      txDate := inp.txDate
      companyType := "not_applicable"
      transactionKind := "not_applicable"
      recipientKind := "not_applicable"
      exceptionType := "not_applicable"
      statutorySection := "Cap. 622 ss. 518, 521, 525, 527"
      prohibitedWithoutException := true
      referenceBaseCents := 0
      aggregateAmountCents := agg
      thresholdBps := 0
      thresholdPct := 0
      maxExemptCents := s525SmallPaymentCents
      propertyValueCapApplies := false
      propertyValueCapCents := 0
      withinPropertyValueCap := true
      earlyRenewalAggregationApplied := false
      effectiveGuaranteedMonths := 0
      maxExemptMonths := 0
      withinExemption := within
      memberApprovalRequired := approvalReq
      compliant := comp
      civilConsequence := civil
      criminalOffence := false
    }
  | .serviceContractS534S535 =>
    let earlyApp := s534EarlyRenewalApplies inp.isFurtherContract inp.pursuantToExistingRight inp.monthsBeforeExpiry
    let effMonths := s534EffectiveMonths inp.guaranteedTermMonths inp.existingUnexpiredMonths inp.isFurtherContract inp.pursuantToExistingRight inp.monthsBeforeExpiry
    let within := decide (effMonths ≤ s534MaxTermMonths)
    let approvalReq := !within
    let comp := within || inp.priorMemberApproval
    let civil := if comp then "none" else "void_exceeding_term_reasonable_notice_s535"
    {
      mode := .serviceContractS534S535
      regime := regime
      txDate := inp.txDate
      companyType := "not_applicable"
      transactionKind := "not_applicable"
      recipientKind := "not_applicable"
      exceptionType := "not_applicable"
      statutorySection := "Cap. 622 ss. 532, 534, 535"
      prohibitedWithoutException := true
      referenceBaseCents := 0
      aggregateAmountCents := 0
      thresholdBps := 0
      thresholdPct := 0
      maxExemptCents := 0
      propertyValueCapApplies := false
      propertyValueCapCents := 0
      withinPropertyValueCap := true
      earlyRenewalAggregationApplied := earlyApp
      effectiveGuaranteedMonths := effMonths
      maxExemptMonths := s534MaxTermMonths
      withinExemption := within
      memberApprovalRequired := approvalReq
      compliant := comp
      civilConsequence := civil
      criminalOffence := false
    }

/-! ## Universal Kernel-Proved Theorems -/

/-- Exact equivalence between cross-multiplied bps test and floor-divided cent cap. -/
theorem withinBpsCap_iff_le_floorBpsCap (amt base bps : Nat) :
    withinBpsCap amt base bps = true ↔ amt ≤ floorBpsCap base bps := by
  unfold withinBpsCap floorBpsCap denomBps
  simp only [decide_eq_true_eq]
  exact (Nat.le_div_iff_mul_le (by omega : 0 < 10000)).symm

/-- Theorem 1: s. 505 5% exemption holds iff aggregate cents ≤ floor(base * 500 / 10000). -/
theorem s505_within_iff_floor_cap (amt base : Nat) :
    withinBpsCap amt base s505ThresholdBps = true ↔ amt ≤ floorBpsCap base s505ThresholdBps :=
  withinBpsCap_iff_le_floorBpsCap amt base s505ThresholdBps

/-- Theorem 2: s. 505 exemption is antitone in transaction amount (exceeding stays exceeding). -/
theorem s505_monotone_in_amount (a1 a2 base : Nat) (h : a1 ≤ a2) :
    withinBpsCap a2 base s505ThresholdBps = true → withinBpsCap a1 base s505ThresholdBps = true := by
  intro hw
  rw [withinBpsCap_iff_le_floorBpsCap] at hw ⊢
  exact Nat.le_trans h hw

/-- Theorem 3: For private companies, quasi-loans, credit transactions, and connected-entity
    transactions are outside ss. 500-503 scope and always compliant. -/
theorem s505_private_non_loan_outside_scope
    (d : YMD) (amt ex na cu : Nat) (hasFs appr : Bool) (rk : RecipientKind) :
    let r1 := evalFairDealing {
      mode := .directorLoanDeMinimisS505, txDate := d, companyType := .privateCo,
      transactionKind := .quasiLoan, recipientKind := rk, transactionAmountCents := amt,
      existingRelevantCents := ex, hasRelevantFinancialStatements := hasFs,
      netAssetsCents := na, calledUpShareCapitalCents := cu, priorMemberApproval := appr
    }
    let r2 := evalFairDealing {
      mode := .directorLoanDeMinimisS505, txDate := d, companyType := .privateCo,
      transactionKind := .creditTransaction, recipientKind := rk, transactionAmountCents := amt,
      existingRelevantCents := ex, hasRelevantFinancialStatements := hasFs,
      netAssetsCents := na, calledUpShareCapitalCents := cu, priorMemberApproval := appr
    }
    r1.prohibitedWithoutException = false ∧ r1.compliant = true ∧
    r2.prohibitedWithoutException = false ∧ r2.compliant = true := by
  cases rk <;> simp [evalFairDealing, s505Prohibited]

/-- Theorem 4: Under Cap. 622 (≥ 2014-03-03), s. 509 home loan removes the legacy 80% property-value cap. -/
theorem s509_current_removes_80pct_property_cap
    (inp : EvalInput)
    (hMode : inp.mode = .homeLoanOrLeaseS509S510)
    (hDate : isLegacyDate inp.txDate = false) :
    let r := evalFairDealing inp
    r.propertyValueCapApplies = false ∧ r.withinPropertyValueCap = true ∧ r.criminalOffence = false := by
  simp [evalFairDealing, hMode, hDate]

/-- Theorem 5: Under legacy Cap. 32 (< 2014-03-03), home loans enforce both 80% property-value cap and 5% net-assets cap. -/
theorem s509_legacy_enforces_80pct_and_5pct
    (inp : EvalInput)
    (hMode : inp.mode = .homeLoanOrLeaseS509S510)
    (hDate : isLegacyDate inp.txDate = true)
    (hEx : inp.exceptionType = .homeLoanS509) :
    let r := evalFairDealing inp
    let base := referenceBase inp.hasRelevantFinancialStatements inp.netAssetsCents inp.calledUpShareCapitalCents
    let agg := inp.transactionAmountCents + inp.existingRelevantCents
    r.propertyValueCapApplies = true ∧
    r.thresholdBps = 500 ∧
    (r.withinExemption = true ↔
      agg ≤ floorBpsCap base 500 ∧ agg ≤ floorBpsCap inp.propertyValueCents 8000) := by
  simp [evalFairDealing, hMode, hDate, hEx, s509LegacyCapBps, s509LegacyPropCapBps, withinBpsCap_iff_le_floorBpsCap]

/-- Theorem 6: Cap. 622 s. 509/s. 510 10% cap is always ≥ legacy Cap. 32 5% cap for every reference base. -/
theorem s509_s510_current_cap_10pct_ge_legacy_5pct (base : Nat) :
    floorBpsCap base s509LegacyCapBps ≤ floorBpsCap base s509CurrentCapBps := by
  unfold floorBpsCap s509LegacyCapBps s509CurrentCapBps denomBps
  exact Nat.div_le_div_right (by omega)

/-- Theorem 7: s. 525 small-payment exemption holds iff aggregate loss-of-office payment ≤ HK$100,000 (10,000,000 cents). -/
theorem s525_within_iff_le_100k_hkd (d : YMD) (amt ex : Nat) (appr : Bool) :
    (evalFairDealing {
      mode := .lossOfOfficeS521S525, txDate := d,
      transactionAmountCents := amt, existingRelevantCents := ex, priorMemberApproval := appr
    }).withinExemption = true ↔ amt + ex ≤ 10000000 := by
  simp only [evalFairDealing, s525SmallPaymentCents]
  exact ⟨of_decide_eq_true, decide_eq_true⟩

/-- Theorem 8: s. 525 exemption is antitone in aggregate payment amount. -/
theorem s525_monotone_in_aggregate (d : YMD) (a1 a2 : Nat) (h : a1 ≤ a2) :
    (evalFairDealing {
      mode := .lossOfOfficeS521S525, txDate := d, transactionAmountCents := a2
    }).withinExemption = true →
    (evalFairDealing {
      mode := .lossOfOfficeS521S525, txDate := d, transactionAmountCents := a1
    }).withinExemption = true := by
  intro hw
  rw [s525_within_iff_le_100k_hkd] at hw ⊢
  omega

/-- Theorem 9: Unauthorized loss-of-office payment > HK$100,000 triggers s. 527 trust & indemnity consequence (no criminal offence). -/
theorem s527_breach_consequence_exact (d : YMD) (amt ex : Nat) (hOver : 10000000 < amt + ex) :
    let r := evalFairDealing {
      mode := .lossOfOfficeS521S525, txDate := d,
      transactionAmountCents := amt, existingRelevantCents := ex, priorMemberApproval := false
    }
    r.compliant = false ∧ r.civilConsequence = "held_on_trust_and_indemnity_s527" ∧ r.criminalOffence = false := by
  have hNot : ¬(amt + ex ≤ 10000000) := by omega
  simp [evalFairDealing, s525SmallPaymentCents, hNot]

/-- Theorem 10: s. 534 exemption holds iff effective guaranteed term ≤ 36 months. -/
theorem s534_within_iff_le_36_months
    (d : YMD) (term ex : Nat) (isFurther pursuantRight appr : Bool) (monthsBefore : Nat) :
    (evalFairDealing {
      mode := .serviceContractS534S535, txDate := d, guaranteedTermMonths := term,
      isFurtherContract := isFurther, existingUnexpiredMonths := ex,
      monthsBeforeExpiry := monthsBefore, pursuantToExistingRight := pursuantRight,
      priorMemberApproval := appr
    }).withinExemption = true ↔
    s534EffectiveMonths term ex isFurther pursuantRight monthsBefore ≤ 36 := by
  simp only [evalFairDealing, s534MaxTermMonths]
  exact ⟨of_decide_eq_true, decide_eq_true⟩

/-- Theorem 11: s. 534(4) early-renewal aggregation triggers iff further contract, not pursuant to existing right, and > 6 months before expiry. -/
theorem s534_early_renewal_iff_gt_6_months (isFurther pursuantRight : Bool) (monthsBefore : Nat) :
    s534EarlyRenewalApplies isFurther pursuantRight monthsBefore = true ↔
    isFurther = true ∧ pursuantRight = false ∧ 6 < monthsBefore := by
  cases isFurther <;> cases pursuantRight <;> simp [s534EarlyRenewalApplies, s534EarlyRenewalMonths]
  exact ⟨of_decide_eq_true, decide_eq_true⟩

/-- Theorem 12: Unauthorized service contract > 36 months triggers s. 535 void/reasonable-notice consequence (no criminal offence). -/
theorem s535_breach_consequence_exact (d : YMD) (term : Nat) (hOver : 36 < term) :
    let r := evalFairDealing {
      mode := .serviceContractS534S535, txDate := d,
      guaranteedTermMonths := term, priorMemberApproval := false
    }
    r.compliant = false ∧
    r.civilConsequence = "void_exceeding_term_reasonable_notice_s535" ∧
    r.criminalOffence = false := by
  have hNot : ¬(term ≤ 36) := by omega
  simp [evalFairDealing, s534EffectiveMonths, s534EarlyRenewalApplies, s534MaxTermMonths, hNot]

/-- Theorem 13: Prior prescribed member approval renders every Part 11 mode compliant with no civil consequence. -/
theorem prior_approval_always_compliant (inp : EvalInput) (hAppr : inp.priorMemberApproval = true) :
    let r := evalFairDealing inp
    r.compliant = true ∧ r.civilConsequence = "none" ∧ r.criminalOffence = false := by
  cases h : inp.mode <;> simp [evalFairDealing, h, hAppr]

/-! ## Strict Canonical CLI Parsers & JSON Renderer -/

private def isAsciiDigit (c : Char) : Bool :=
  c ≥ '0' && c ≤ '9'

private def allAsciiDigits (s : String) : Bool :=
  !s.isEmpty && s.toList.all isAsciiDigit

private def parseStrictIsoDate (label s : String) : Except String YMD := do
  if s.length != 10 then
    .error s!"{label} must match strict canonical YYYY-MM-DD"
  match s.splitOn "-" with
  | [yStr, mStr, dStr] =>
    if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
        allAsciiDigits yStr && allAsciiDigits mStr && allAsciiDigits dStr then
      match String.toNat? yStr, String.toNat? mStr, String.toNat? dStr with
      | some y, some m, some d =>
        let maxDay := daysInMonth y m
        if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
          .ok { year := y, month := m, day := d }
        else
          .error s!"{label} is out of valid calendar range"
      | _, _, _ => .error s!"{label} contains invalid digits"
    else
      .error s!"{label} must contain ASCII digits only in YYYY-MM-DD"
  | _ => .error s!"{label} must match strict canonical YYYY-MM-DD"

private def parseStrictNat (label s : String) (maxVal : Nat) : Except String Nat := do
  if !allAsciiDigits s then
    .error s!"{label} must be a non-negative ASCII integer"
  if s.length > 1 && s.startsWith "0" then
    .error s!"{label} must not have leading zeros"
  match String.toNat? s with
  | some n =>
    if n ≤ maxVal then .ok n else .error s!"{label} exceeds maximum {maxVal}"
  | none => .error s!"{label} is not a valid integer"

private def parseStrictBool (label s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"{label} must be 'true' or 'false'"

private def parseStrictMode (s : String) : Except String Mode :=
  match s with
  | "director_loan_de_minimis_s505" => .ok .directorLoanDeMinimisS505
  | "home_loan_or_lease_s509_s510" => .ok .homeLoanOrLeaseS509S510
  | "loss_of_office_s521_s525" => .ok .lossOfOfficeS521S525
  | "service_contract_s534_s535" => .ok .serviceContractS534S535
  | _ => .error s!"unknown mode: {s}"

private def parseStrictCompanyType (s : String) : Except String CompanyType :=
  match s with
  | "private" => .ok .privateCo
  | "specified" => .ok .specified
  | _ => .error s!"unknown company_type: {s}"

private def parseStrictTxKind (s : String) : Except String TransactionKind :=
  match s with
  | "loan" => .ok .loan
  | "quasi_loan" => .ok .quasiLoan
  | "credit_transaction" => .ok .creditTransaction
  | _ => .error s!"unknown transaction_kind: {s}"

private def parseStrictRecipient (s : String) : Except String RecipientKind :=
  match s with
  | "director" => .ok .director
  | "controlled_body_corporate" => .ok .controlledBodyCorporate
  | "connected_entity" => .ok .connectedEntity
  | _ => .error s!"unknown recipient_kind: {s}"

private def parseStrictException (s : String) : Except String ExceptionType :=
  match s with
  | "home_loan_s509" => .ok .homeLoanS509
  | "leasing_s510" => .ok .leasingS510
  | _ => .error s!"unknown exception_type: {s}"

private def leanTheoremsJson : String :=
  jArr [
    jStr "HKRules.Rules.Cap622.DirectorsLoansFairDealing.withinBpsCap_iff_le_floorBpsCap",
    jStr "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s505_within_iff_floor_cap",
    jStr "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s505_monotone_in_amount",
    jStr "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s505_private_non_loan_outside_scope",
    jStr "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s509_current_removes_80pct_property_cap",
    jStr "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s509_legacy_enforces_80pct_and_5pct",
    jStr "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s509_s510_current_cap_10pct_ge_legacy_5pct",
    jStr "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s525_within_iff_le_100k_hkd",
    jStr "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s525_monotone_in_aggregate",
    jStr "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s527_breach_consequence_exact",
    jStr "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s534_within_iff_le_36_months",
    jStr "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s534_early_renewal_iff_gt_6_months",
    jStr "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s535_breach_consequence_exact",
    jStr "HKRules.Rules.Cap622.DirectorsLoansFairDealing.prior_approval_always_compliant"
  ]

private def renderResultJson (r : EvalResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("verification_tier", jStr verificationTier),
    ("mode", jStr r.mode.toSlug),
    ("regime", jStr r.regime),
    ("transaction_date", jStr r.txDate.toISO),
    ("company_type", jStr r.companyType),
    ("transaction_kind", jStr r.transactionKind),
    ("recipient_kind", jStr r.recipientKind),
    ("exception_type", jStr r.exceptionType),
    ("statutory_section", jStr r.statutorySection),
    ("prohibited_without_exception", jBool r.prohibitedWithoutException),
    ("reference_base_cents", jNat r.referenceBaseCents),
    ("aggregate_amount_cents", jNat r.aggregateAmountCents),
    ("threshold_bps", jNat r.thresholdBps),
    ("threshold_pct", jNat r.thresholdPct),
    ("max_exempt_cents", jNat r.maxExemptCents),
    ("property_value_cap_applies", jBool r.propertyValueCapApplies),
    ("property_value_cap_cents", jNat r.propertyValueCapCents),
    ("within_property_value_cap", jBool r.withinPropertyValueCap),
    ("early_renewal_aggregation_applied", jBool r.earlyRenewalAggregationApplied),
    ("effective_guaranteed_months", jNat r.effectiveGuaranteedMonths),
    ("max_exempt_months", jNat r.maxExemptMonths),
    ("within_exemption", jBool r.withinExemption),
    ("member_approval_required", jBool r.memberApprovalRequired),
    ("compliant", jBool r.compliant),
    ("civil_consequence", jStr r.civilConsequence),
    ("criminal_offence", jBool r.criminalOffence),
    ("lean_theorems", leanTheoremsJson)
  ]

private def runFairDealingCli (args : List String) : IO UInt32 := do
  match args with
  | [modeStr, dateStr, coStr, txKindStr, recipStr, exStr, txAmtStr, existStr,
     hasFsStr, naStr, cuStr, propStr, termStr, isFurStr, exUnexpStr, monthsBefStr,
     pursuantStr, apprStr] =>
    let res : Except String String := do
      let mode ← parseStrictMode modeStr
      let txDate ← parseStrictIsoDate "transaction_date" dateStr
      if isLegacyDate txDate && (mode == .lossOfOfficeS521S525 || mode == .serviceContractS534S535) then
        .error s!"transaction_date must be >= {cap622Part11Cutoff.toISO} for Cap. 622 mode {mode.toSlug}"
      let co ← parseStrictCompanyType coStr
      let txKind ← parseStrictTxKind txKindStr
      let recip ← parseStrictRecipient recipStr
      let exType ← parseStrictException exStr
      let txAmt ← parseStrictNat "transaction_amount_cents" txAmtStr maxAmountCents
      let existAmt ← parseStrictNat "existing_relevant_cents" existStr maxAmountCents
      let hasFs ← parseStrictBool "has_relevant_financial_statements" hasFsStr
      let na ← parseStrictNat "net_assets_cents" naStr maxAmountCents
      let cu ← parseStrictNat "called_up_share_capital_cents" cuStr maxAmountCents
      let propVal ← parseStrictNat "property_value_cents" propStr maxAmountCents
      let termM ← parseStrictNat "guaranteed_term_months" termStr maxTermMonths
      let isFur ← parseStrictBool "is_further_contract" isFurStr
      let exUnexp ← parseStrictNat "existing_unexpired_months" exUnexpStr maxTermMonths
      let monthsBef ← parseStrictNat "months_before_expiry" monthsBefStr maxTermMonths
      let pursuant ← parseStrictBool "pursuant_to_existing_right" pursuantStr
      let appr ← parseStrictBool "prior_member_approval" apprStr
      let inp : EvalInput := {
        mode := mode
        txDate := txDate
        companyType := co
        transactionKind := txKind
        recipientKind := recip
        exceptionType := exType
        transactionAmountCents := txAmt
        existingRelevantCents := existAmt
        hasRelevantFinancialStatements := hasFs
        netAssetsCents := na
        calledUpShareCapitalCents := cu
        propertyValueCents := propVal
        guaranteedTermMonths := termM
        isFurtherContract := isFur
        existingUnexpiredMonths := exUnexp
        monthsBeforeExpiry := monthsBef
        pursuantToExistingRight := pursuant
        priorMemberApproval := appr
      }
      .ok (renderResultJson (evalFairDealing inp))
    match res with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules cap622-directors-loans-fair-dealing <18 args>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap622-directors-loans-fair-dealing", runFairDealingCli)
]

end HKRules.Rules.Cap622.DirectorsLoansFairDealing
