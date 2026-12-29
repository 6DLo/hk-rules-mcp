/-
  HKRules.Rules.Cap201.PoboBriberyAdvantages
  Clean-room formalization of Hong Kong Cap. 201 Prevention of Bribery Ordinance
  (ss. 3, 4, 5, 6, 9, 10, 12) penalty ceilings and Acceptance of Advantages
  (Chief Executive's Permission) Notice 2010 (G.N. 1967, effective 2010-04-09):
  - Offence penalty ceilings in integer HK cents and imprisonment months
  - Single s. 12(2) ceiling for s. 3 (HK$100,000 / 1 year)
  - s. 12(1) indictment 10-year ceiling for ss. 5 & 6 vs 7-year ceiling for ss. 4 & 9
  - s. 12(1) & s. 12(3) ceiling for s. 10 (HK$1M / 10y indictment, HK$500k / 3y summary)
  - AAN 2010 restricted vs unrestricted categories, relation & public-terms rules,
    close personal friend (HK$3,000 / HK$500 / 30d loan) vs other person
    (HK$1,500 / HK$250 / 30d loan), solicitation bar for gifts/passages,
    pre-2010-04-09 Tier 1 step-down, and corrupt-purpose s. 4 risk independence
  - Strict CLI parser rejecting whitespace, leading zeros, `-0`, and invalid dates
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap201.PoboBriberyAdvantages

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json

/-! ## Statutory Constants -/

def ruleId : String := "cap201.pobo_bribery_advantages"
def aan2010Cutoff : YMD := { year := 2010, month := 4, day := 9 }
def firstAllowedDate : YMD := { year := 1900, month := 1, day := 1 }
def lastAllowedDate : YMD := { year := 2100, month := 12, day := 31 }
def maxAmountCents : Nat := 100000000000000
def maxLoanDaysInput : Nat := 3650

def friendSpecialLimitCents : Nat := 300000
def friendOtherLimitCents : Nat := 50000
def friendLoanLimitCents : Nat := 300000
def otherSpecialLimitCents : Nat := 150000
def otherOtherLimitCents : Nat := 25000
def otherLoanLimitCents : Nat := 150000
def loanMaxRepaymentDays : Nat := 30

def cap201LeanTheorems : List String := [
  "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_s3_single_ceiling_exact",
  "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_s4_s9_indictment_and_summary_exact",
  "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_s5_s6_indictment_ten_years",
  "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_s10_highest_ceiling_and_s12_3",
  "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_indictment_ge_summary",
  "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_restitution_partition_exact",
  "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_pre_aan_2010_steps_down_tier1",
  "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_unrestricted_or_relation_granted_post_2010",
  "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_friend_gift_limit_exact",
  "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_other_gift_limit_exact",
  "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_loan_30_day_and_amount_gate",
  "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_solicited_gift_or_passage_denied",
  "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_official_dealings_or_subordinate_denied",
  "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_s4_bribery_risk_never_shielded_by_aan",
  "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_permission_and_s3_risk_exact"
]

/-! ## Domain Types -/

inductive OffenceSection where
  | s3
  | s4
  | s5
  | s6
  | s9
  | s10
  deriving Repr, DecidableEq

def OffenceSection.toSlug : OffenceSection → String
  | .s3 => "s3"
  | .s4 => "s4"
  | .s5 => "s5"
  | .s6 => "s6"
  | .s9 => "s9"
  | .s10 => "s10"

def parseOffenceSection : String → Option OffenceSection
  | "s3" => some .s3
  | "s4" => some .s4
  | "s5" => some .s5
  | "s6" => some .s6
  | "s9" => some .s9
  | "s10" => some .s10
  | _ => none

inductive TrialMode where
  | indictment
  | summary
  deriving Repr, DecidableEq

def TrialMode.toSlug : TrialMode → String
  | .indictment => "indictment"
  | .summary => "summary"

def parseTrialMode : String → Option TrialMode
  | "indictment" => some .indictment
  | "summary" => some .summary
  | _ => none

inductive AdvantageCategory where
  | gift
  | discount
  | loanOfMoney
  | passage
  | otherUnrestricted
  deriving Repr, DecidableEq

def AdvantageCategory.toSlug : AdvantageCategory → String
  | .gift => "gift"
  | .discount => "discount"
  | .loanOfMoney => "loan_of_money"
  | .passage => "passage"
  | .otherUnrestricted => "other_unrestricted"

def AdvantageCategory.isRestricted : AdvantageCategory → Bool
  | .otherUnrestricted => false
  | _ => true

def parseAdvantageCategory : String → Option AdvantageCategory
  | "gift" => some .gift
  | "discount" => some .discount
  | "loan_of_money" => some .loanOfMoney
  | "passage" => some .passage
  | "other_unrestricted" => some .otherUnrestricted
  | _ => none

inductive OfferorRelationship where
  | relation
  | tradesmanCompanyPublicTerms
  | closePersonalFriend
  | otherPerson
  deriving Repr, DecidableEq

def OfferorRelationship.toSlug : OfferorRelationship → String
  | .relation => "relation"
  | .tradesmanCompanyPublicTerms => "tradesman_company_public_terms"
  | .closePersonalFriend => "close_personal_friend"
  | .otherPerson => "other_person"

def parseOfferorRelationship : String → Option OfferorRelationship
  | "relation" => some .relation
  | "tradesman_company_public_terms" => some .tradesmanCompanyPublicTerms
  | "close_personal_friend" => some .closePersonalFriend
  | "other_person" => some .otherPerson
  | _ => none

inductive OccasionType where
  | specialOccasion
  | otherOccasion
  deriving Repr, DecidableEq

def OccasionType.toSlug : OccasionType → String
  | .specialOccasion => "special_occasion"
  | .otherOccasion => "other_occasion"

def parseOccasionType : String → Option OccasionType
  | "special_occasion" => some .specialOccasion
  | "other_occasion" => some .otherOccasion
  | _ => none

/-! ## Penalty Spec & Evaluator -/

structure PenaltySpec where
  provision : String
  sectorScope : String
  trialModeApplies : Bool
  maxFineCents : Nat
  maxImprisonmentMonths : Nat
  mandatoryRestitutionCents : Nat
  maxUnexplainedOrderCents : Nat
  deriving Repr, DecidableEq

def evalPenaltySpec (sec : OffenceSection) (tm : TrialMode) (valueCents : Nat) : PenaltySpec :=
  match sec, tm with
  | .s3, _ =>
    { provision := "s. 12(2)"
      sectorScope := "prescribed_officer_s3"
      trialModeApplies := false
      maxFineCents := 10000000
      maxImprisonmentMonths := 12
      mandatoryRestitutionCents := valueCents
      maxUnexplainedOrderCents := 0 }
  | .s4, .indictment =>
    { provision := "s. 12(1)"
      sectorScope := "public_sector_s4"
      trialModeApplies := true
      maxFineCents := 50000000
      maxImprisonmentMonths := 84
      mandatoryRestitutionCents := valueCents
      maxUnexplainedOrderCents := 0 }
  | .s4, .summary =>
    { provision := "s. 12(1)"
      sectorScope := "public_sector_s4"
      trialModeApplies := true
      maxFineCents := 10000000
      maxImprisonmentMonths := 36
      mandatoryRestitutionCents := valueCents
      maxUnexplainedOrderCents := 0 }
  | .s5, .indictment =>
    { provision := "s. 12(1)"
      sectorScope := "public_contracts_s5"
      trialModeApplies := true
      maxFineCents := 50000000
      maxImprisonmentMonths := 120
      mandatoryRestitutionCents := valueCents
      maxUnexplainedOrderCents := 0 }
  | .s5, .summary =>
    { provision := "s. 12(1)"
      sectorScope := "public_contracts_s5"
      trialModeApplies := true
      maxFineCents := 10000000
      maxImprisonmentMonths := 36
      mandatoryRestitutionCents := valueCents
      maxUnexplainedOrderCents := 0 }
  | .s6, .indictment =>
    { provision := "s. 12(1)"
      sectorScope := "public_tenders_s6"
      trialModeApplies := true
      maxFineCents := 50000000
      maxImprisonmentMonths := 120
      mandatoryRestitutionCents := valueCents
      maxUnexplainedOrderCents := 0 }
  | .s6, .summary =>
    { provision := "s. 12(1)"
      sectorScope := "public_tenders_s6"
      trialModeApplies := true
      maxFineCents := 10000000
      maxImprisonmentMonths := 36
      mandatoryRestitutionCents := valueCents
      maxUnexplainedOrderCents := 0 }
  | .s9, .indictment =>
    { provision := "s. 12(1)"
      sectorScope := "private_sector_agent_s9"
      trialModeApplies := true
      maxFineCents := 50000000
      maxImprisonmentMonths := 84
      mandatoryRestitutionCents := valueCents
      maxUnexplainedOrderCents := 0 }
  | .s9, .summary =>
    { provision := "s. 12(1)"
      sectorScope := "private_sector_agent_s9"
      trialModeApplies := true
      maxFineCents := 10000000
      maxImprisonmentMonths := 36
      mandatoryRestitutionCents := valueCents
      maxUnexplainedOrderCents := 0 }
  | .s10, .indictment =>
    { provision := "s. 12(1) & s. 12(3)"
      sectorScope := "unexplained_property_s10"
      trialModeApplies := true
      maxFineCents := 100000000
      maxImprisonmentMonths := 120
      mandatoryRestitutionCents := 0
      maxUnexplainedOrderCents := valueCents }
  | .s10, .summary =>
    { provision := "s. 12(1) & s. 12(3)"
      sectorScope := "unexplained_property_s10"
      trialModeApplies := true
      maxFineCents := 50000000
      maxImprisonmentMonths := 36
      mandatoryRestitutionCents := 0
      maxUnexplainedOrderCents := valueCents }

/-! ## AAN 2010 Evaluator -/

structure AdvantageInput where
  asOfDate : YMD
  category : AdvantageCategory
  relationship : OfferorRelationship
  occasion : OccasionType
  valueCents : Nat
  isSolicited : Bool
  privateCapacity : Bool
  hasOfficialDealings : Bool
  isSubordinate : Bool
  equalPublicTerms : Bool
  loanRepaymentDays : Nat
  hasSpecialPermission : Bool
  corruptPurposePresent : Bool
  deriving Repr, DecidableEq

structure AdvantageResult where
  asOfDate : YMD
  aan2010Effective : Bool
  category : AdvantageCategory
  isRestricted : Bool
  relationship : OfferorRelationship
  occasion : OccasionType
  valueCents : Nat
  applicableLimitCents : Option Nat
  exceedsMonetaryLimit : Bool
  loanRepaymentDaysLimit : Option Nat
  loanRepaymentExceedsLimit : Bool
  generalPermissionGranted : Bool
  specialPermissionRequired : Bool
  s3OffenceRisk : Bool
  s4BriberyRisk : Bool
  denialReasons : List String
  tier : VerificationTier
  deriving Repr, DecidableEq

private def insertSorted (s : String) : List String → List String
  | [] => [s]
  | h :: t => if s ≤ h then s :: h :: t else h :: insertSorted s t

private def sortStrings : List String → List String
  | [] => []
  | h :: t => insertSorted h (sortStrings t)

def giftOrPassageLimit (rel : OfferorRelationship) (occ : OccasionType) : Option Nat :=
  match rel, occ with
  | .closePersonalFriend, .specialOccasion => some friendSpecialLimitCents
  | .closePersonalFriend, .otherOccasion => some friendOtherLimitCents
  | .otherPerson, .specialOccasion => some otherSpecialLimitCents
  | .otherPerson, .otherOccasion => some otherOtherLimitCents
  | _, _ => none

def loanLimit (rel : OfferorRelationship) : Option Nat :=
  match rel with
  | .closePersonalFriend => some friendLoanLimitCents
  | .otherPerson => some otherLoanLimitCents
  | _ => none

def evalAdvantage (inp : AdvantageInput) : AdvantageResult :=
  let aanEffective := decide (inp.asOfDate.toKey ≥ aan2010Cutoff.toKey)
  let isRestricted := inp.category.isRestricted
  let (reasonsRaw, appLimit, exceedsLimit, loanLimitDays, loanExceeds, tier) :=
    if !aanEffective then
      (["pre_aan_2010_notice_cutoff"], none, false, none, false, VerificationTier.tier1OfficialVectors)
    else if !isRestricted then
      ([], none, false, none, false, VerificationTier.tier3Lean4Proved)
    else match inp.relationship with
    | .relation =>
      ([], none, false, none, false, VerificationTier.tier3Lean4Proved)
    | .tradesmanCompanyPublicTerms =>
      let r1 := if !inp.privateCapacity then ["not_private_capacity"] else []
      let r2 := if inp.hasOfficialDealings then ["official_dealings_present"] else []
      let r3 := if !inp.equalPublicTerms then ["not_equal_public_terms"] else []
      (r1 ++ r2 ++ r3, none, false, none, false, VerificationTier.tier3Lean4Proved)
    | rel =>
      let r1 := if !inp.privateCapacity then ["not_private_capacity"] else []
      let r2 := if inp.hasOfficialDealings then ["official_dealings_present"] else []
      let r3 := if inp.isSubordinate then ["subordinate_offeror"] else []
      let base := r1 ++ r2 ++ r3
      match inp.category with
      | .discount =>
        (base ++ ["discount_not_covered_by_friend_or_other_permission"], none, false, none, false, VerificationTier.tier3Lean4Proved)
      | .gift | .passage =>
        let rSol := if inp.isSolicited then ["solicited_gift_or_passage_barred"] else []
        let lim := giftOrPassageLimit rel inp.occasion
        let exc := match lim with
          | some l => decide (inp.valueCents > l)
          | none => false
        let rLim := if exc then ["exceeds_monetary_limit"] else []
        (base ++ rSol ++ rLim, lim, exc, none, false, VerificationTier.tier3Lean4Proved)
      | .loanOfMoney =>
        let lim := loanLimit rel
        let exc := match lim with
          | some l => decide (inp.valueCents > l)
          | none => false
        let lExc := decide (inp.loanRepaymentDays > loanMaxRepaymentDays)
        let rLim := if exc then ["exceeds_monetary_limit"] else []
        let rDays := if lExc then ["loan_repayment_exceeds_30_days"] else []
        (base ++ rLim ++ rDays, lim, exc, some loanMaxRepaymentDays, lExc, VerificationTier.tier3Lean4Proved)
      | .otherUnrestricted =>
        (base, none, false, none, false, VerificationTier.tier3Lean4Proved)
  let reasons := sortStrings reasonsRaw
  let granted := reasons.isEmpty
  let specialReq := !granted
  let s3Risk := !granted && !inp.hasSpecialPermission
  let s4Risk := inp.corruptPurposePresent
  { asOfDate := inp.asOfDate
    aan2010Effective := aanEffective
    category := inp.category
    isRestricted := isRestricted
    relationship := inp.relationship
    occasion := inp.occasion
    valueCents := inp.valueCents
    applicableLimitCents := appLimit
    exceedsMonetaryLimit := exceedsLimit
    loanRepaymentDaysLimit := loanLimitDays
    loanRepaymentExceedsLimit := loanExceeds
    generalPermissionGranted := granted
    specialPermissionRequired := specialReq
    s3OffenceRisk := s3Risk
    s4BriberyRisk := s4Risk
    denialReasons := reasons
    tier := tier }

/-! ## Universal General-Property Theorems -/

private theorem sortStrings_isEmpty_iff (xs : List String) :
    (sortStrings xs).isEmpty = xs.isEmpty := by
  induction xs with
  | nil => rfl
  | cons h t ih =>
    simp only [sortStrings, List.isEmpty_cons]
    cases hst : sortStrings t with
    | nil => simp [insertSorted]
    | cons a b =>
      simp only [insertSorted]
      split <;> rfl

/-- 1. Cap. 201 s. 3 carries one statutory ceiling under s. 12(2): HK$100,000 and 12 months. -/
theorem cap201_s3_single_ceiling_exact (tm : TrialMode) (v : Nat) :
    let r := evalPenaltySpec .s3 tm v
    r.provision = "s. 12(2)" ∧
    r.trialModeApplies = false ∧
    r.maxFineCents = 10000000 ∧
    r.maxImprisonmentMonths = 12 ∧
    r.mandatoryRestitutionCents = v ∧
    r.maxUnexplainedOrderCents = 0 := by
  cases tm <;> simp [evalPenaltySpec]

/-- 2. Cap. 201 ss. 4 & 9 carry HK$500k / 7y indictment and HK$100k / 3y summary under s. 12(1). -/
theorem cap201_s4_s9_indictment_and_summary_exact (sec : OffenceSection) (v : Nat)
    (h : sec = .s4 ∨ sec = .s9) :
    (evalPenaltySpec sec .indictment v).maxFineCents = 50000000 ∧
    (evalPenaltySpec sec .indictment v).maxImprisonmentMonths = 84 ∧
    (evalPenaltySpec sec .summary v).maxFineCents = 10000000 ∧
    (evalPenaltySpec sec .summary v).maxImprisonmentMonths = 36 ∧
    (evalPenaltySpec sec .indictment v).trialModeApplies = true := by
  rcases h with rfl | rfl <;> simp [evalPenaltySpec]

/-- 3. Cap. 201 ss. 5 & 6 carry 10 years' (120 months) imprisonment on indictment under s. 12(1). -/
theorem cap201_s5_s6_indictment_ten_years (sec : OffenceSection) (v : Nat)
    (h : sec = .s5 ∨ sec = .s6) :
    (evalPenaltySpec sec .indictment v).maxFineCents = 50000000 ∧
    (evalPenaltySpec sec .indictment v).maxImprisonmentMonths = 120 ∧
    (evalPenaltySpec sec .summary v).maxFineCents = 10000000 ∧
    (evalPenaltySpec sec .summary v).maxImprisonmentMonths = 36 := by
  rcases h with rfl | rfl <;> simp [evalPenaltySpec]

/-- 4. Cap. 201 s. 10 carries HK$1M / 10y indictment, HK$500k / 3y summary, and s. 12(3) order. -/
theorem cap201_s10_highest_ceiling_and_s12_3 (v : Nat) :
    (evalPenaltySpec .s10 .indictment v).maxFineCents = 100000000 ∧
    (evalPenaltySpec .s10 .indictment v).maxImprisonmentMonths = 120 ∧
    (evalPenaltySpec .s10 .summary v).maxFineCents = 50000000 ∧
    (evalPenaltySpec .s10 .summary v).maxImprisonmentMonths = 36 ∧
    (evalPenaltySpec .s10 .indictment v).mandatoryRestitutionCents = 0 ∧
    (evalPenaltySpec .s10 .indictment v).maxUnexplainedOrderCents = v := by
  simp [evalPenaltySpec]

/-- 5. Across every Cap. 201 section, indictment ceilings dominate summary ceilings. -/
theorem cap201_indictment_ge_summary (sec : OffenceSection) (v : Nat) :
    (evalPenaltySpec sec .indictment v).maxFineCents ≥ (evalPenaltySpec sec .summary v).maxFineCents ∧
    (evalPenaltySpec sec .indictment v).maxImprisonmentMonths ≥ (evalPenaltySpec sec .summary v).maxImprisonmentMonths := by
  cases sec <;> simp [evalPenaltySpec]

/-- 6. Mandatory s. 12(1)/(2) restitution and discretionary s. 12(3) order partition `valueCents`. -/
theorem cap201_restitution_partition_exact (sec : OffenceSection) (tm : TrialMode) (v : Nat) :
    (evalPenaltySpec sec tm v).mandatoryRestitutionCents +
      (evalPenaltySpec sec tm v).maxUnexplainedOrderCents = v := by
  cases sec <;> cases tm <;> simp [evalPenaltySpec]

/-- 7. Pre-2010-04-09 advantage queries deny general permission and step down to Tier 1. -/
theorem cap201_pre_aan_2010_steps_down_tier1 (inp : AdvantageInput)
    (hPre : inp.asOfDate.toKey < aan2010Cutoff.toKey) :
    let r := evalAdvantage inp
    r.aan2010Effective = false ∧
    r.generalPermissionGranted = false ∧
    r.tier = .tier1OfficialVectors ∧
    r.denialReasons = ["pre_aan_2010_notice_cutoff"] := by
  have hDec : decide (inp.asOfDate.toKey ≥ aan2010Cutoff.toKey) = false := by
    simp [decide_eq_false_iff_not]; omega
  simp [evalAdvantage, hDec, sortStrings, insertSorted]

/-- 8. Post-2010-04-09, unrestricted categories or defined relations are granted with no cap. -/
theorem cap201_unrestricted_or_relation_granted_post_2010 (inp : AdvantageInput)
    (hPost : inp.asOfDate.toKey ≥ aan2010Cutoff.toKey)
    (hCase : inp.category = .otherUnrestricted ∨ inp.relationship = .relation) :
    let r := evalAdvantage inp
    r.generalPermissionGranted = true ∧
    r.applicableLimitCents = none ∧
    r.tier = .tier3Lean4Proved := by
  have hDec : decide (inp.asOfDate.toKey ≥ aan2010Cutoff.toKey) = true := decide_eq_true hPost
  rcases hCase with hCat | hRel
  · simp [evalAdvantage, hDec, hCat, AdvantageCategory.isRestricted, sortStrings]
  · cases hC : inp.category <;> simp [evalAdvantage, hDec, hC, hRel, AdvantageCategory.isRestricted, sortStrings]

/-- 9. Close personal friend gift/passage limit is HK$3,000 special vs HK$500 other. -/
theorem cap201_friend_gift_limit_exact (inp : AdvantageInput)
    (hPost : inp.asOfDate.toKey ≥ aan2010Cutoff.toKey)
    (hCat : inp.category = .gift ∨ inp.category = .passage)
    (hRel : inp.relationship = .closePersonalFriend) :
    (evalAdvantage inp).applicableLimitCents =
      some (if inp.occasion = .specialOccasion then 300000 else 50000) ∧
    (evalAdvantage inp).exceedsMonetaryLimit =
      decide (inp.valueCents > if inp.occasion = .specialOccasion then 300000 else 50000) := by
  have hDec : decide (inp.asOfDate.toKey ≥ aan2010Cutoff.toKey) = true := decide_eq_true hPost
  rcases hCat with hC | hC <;> cases hO : inp.occasion <;>
    simp [evalAdvantage, hDec, hC, hRel, hO, AdvantageCategory.isRestricted, giftOrPassageLimit,
      friendSpecialLimitCents, friendOtherLimitCents]

/-- 10. Other person gift/passage limit is HK$1,500 special vs HK$250 other. -/
theorem cap201_other_gift_limit_exact (inp : AdvantageInput)
    (hPost : inp.asOfDate.toKey ≥ aan2010Cutoff.toKey)
    (hCat : inp.category = .gift ∨ inp.category = .passage)
    (hRel : inp.relationship = .otherPerson) :
    (evalAdvantage inp).applicableLimitCents =
      some (if inp.occasion = .specialOccasion then 150000 else 25000) ∧
    (evalAdvantage inp).exceedsMonetaryLimit =
      decide (inp.valueCents > if inp.occasion = .specialOccasion then 150000 else 25000) := by
  have hDec : decide (inp.asOfDate.toKey ≥ aan2010Cutoff.toKey) = true := decide_eq_true hPost
  rcases hCat with hC | hC <;> cases hO : inp.occasion <;>
    simp [evalAdvantage, hDec, hC, hRel, hO, AdvantageCategory.isRestricted, giftOrPassageLimit,
      otherSpecialLimitCents, otherOtherLimitCents]

/-- 11. Friend/other loans require value <= cap and repayment <= 30 days (solicitation permitted). -/
theorem cap201_loan_30_day_and_amount_gate (inp : AdvantageInput)
    (hPost : inp.asOfDate.toKey ≥ aan2010Cutoff.toKey)
    (hCat : inp.category = .loanOfMoney)
    (hRel : inp.relationship = .closePersonalFriend ∨ inp.relationship = .otherPerson)
    (hPriv : inp.privateCapacity = true)
    (hNoOff : inp.hasOfficialDealings = false)
    (hNotSub : inp.isSubordinate = false) :
    (evalAdvantage inp).generalPermissionGranted =
      (decide (inp.valueCents ≤ if inp.relationship = .closePersonalFriend then 300000 else 150000) &&
       decide (inp.loanRepaymentDays ≤ 30)) := by
  have hDec : decide (inp.asOfDate.toKey ≥ aan2010Cutoff.toKey) = true := decide_eq_true hPost
  rcases hRel with hR | hR <;>
    simp [evalAdvantage, hDec, hCat, hR, hPriv, hNoOff, hNotSub, AdvantageCategory.isRestricted,
      loanLimit, friendLoanLimitCents, otherLoanLimitCents, loanMaxRepaymentDays,
      sortStrings_isEmpty_iff]
  · by_cases hv : 300000 < inp.valueCents <;> by_cases hd : 30 < inp.loanRepaymentDays <;>
      simp [hv, hd] <;> omega
  · by_cases hv : 150000 < inp.valueCents <;> by_cases hd : 30 < inp.loanRepaymentDays <;>
      simp [hv, hd] <;> omega

/-- 12. Solicited gifts or passages from friends or other persons are always denied. -/
theorem cap201_solicited_gift_or_passage_denied (inp : AdvantageInput)
    (hPost : inp.asOfDate.toKey ≥ aan2010Cutoff.toKey)
    (hCat : inp.category = .gift ∨ inp.category = .passage)
    (hRel : inp.relationship = .closePersonalFriend ∨ inp.relationship = .otherPerson)
    (hSol : inp.isSolicited = true) :
    (evalAdvantage inp).generalPermissionGranted = false := by
  have hDec : decide (inp.asOfDate.toKey ≥ aan2010Cutoff.toKey) = true := decide_eq_true hPost
  rcases hCat with hC | hC <;> rcases hRel with hR | hR <;>
    simp [evalAdvantage, hDec, hC, hR, hSol, AdvantageCategory.isRestricted, sortStrings_isEmpty_iff]

/-- 13. Official dealings or subordinate offeror always deny general permission for restricted non-relation offers. -/
theorem cap201_official_dealings_or_subordinate_denied (inp : AdvantageInput)
    (hPost : inp.asOfDate.toKey ≥ aan2010Cutoff.toKey)
    (hRestr : inp.category.isRestricted = true)
    (hRel : inp.relationship = .closePersonalFriend ∨ inp.relationship = .otherPerson)
    (hBad : inp.hasOfficialDealings = true ∨ inp.isSubordinate = true) :
    (evalAdvantage inp).generalPermissionGranted = false := by
  have hDec : decide (inp.asOfDate.toKey ≥ aan2010Cutoff.toKey) = true := decide_eq_true hPost
  rcases hRel with hR | hR <;> rcases hBad with hOff | hSub <;>
    cases hC : inp.category <;>
    simp_all [evalAdvantage, AdvantageCategory.isRestricted, sortStrings_isEmpty_iff]

/-- 14. Corrupt purpose always flags s. 4 bribery risk regardless of AAN 2010 general permission. -/
theorem cap201_s4_bribery_risk_never_shielded_by_aan (inp : AdvantageInput) :
    (evalAdvantage inp).s4BriberyRisk = inp.corruptPurposePresent := by
  simp [evalAdvantage]

/-- 15. General permission, special permission required, and s. 3 offence risk obey exact Boolean identities. -/
theorem cap201_permission_and_s3_risk_exact (inp : AdvantageInput) :
    (evalAdvantage inp).specialPermissionRequired = !(evalAdvantage inp).generalPermissionGranted ∧
    (evalAdvantage inp).s3OffenceRisk =
      (!(evalAdvantage inp).generalPermissionGranted && !inp.hasSpecialPermission) := by
  simp [evalAdvantage]

/-! ## Strict CLI Parser & JSON Serialization -/

private def isAsciiDigit (c : Char) : Bool :=
  '0' ≤ c && c ≤ '9'

private def parseNatStrict (field : String) (s : String) : Except String Nat :=
  if s.isEmpty then
    .error s!"{field} must be a non-empty canonical non-negative integer."
  else if s == "0" then
    .ok 0
  else if s.startsWith "0" then
    .error s!"{field} must not have leading zeros."
  else if !s.toList.all isAsciiDigit then
    .error s!"{field} must contain ASCII digits only."
  else
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"{field} is not a valid integer."

private def parseNatBounded (field : String) (s : String) (minVal maxVal : Nat) : Except String Nat := do
  let n ← parseNatStrict field s
  if n < minVal || n > maxVal then
    throw s!"{field} out of range [{minVal}, {maxVal}]."
  return n

private def parseBoolStrict (field : String) (s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"{field} must be 'true' or 'false'."

private def parseIsoStrict (field : String) (s : String) : Except String YMD :=
  match s.splitOn "-" with
  | [yStr, mStr, dStr] =>
    if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
       yStr.toList.all isAsciiDigit && mStr.toList.all isAsciiDigit && dStr.toList.all isAsciiDigit then
      match yStr.toNat?, mStr.toNat?, dStr.toNat? with
      | some y, some m, some d =>
        let maxDay := daysInMonth y m
        if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
          let ymd : YMD := { year := y, month := m, day := d }
          if ymd.toISO == s then .ok ymd else .error s!"{field} must match canonical YYYY-MM-DD."
        else
          .error s!"{field} is out of valid calendar bounds."
      | _, _, _ => .error s!"{field} must be a valid YYYY-MM-DD date."
    else
      .error s!"{field} must be a strict YYYY-MM-DD date."
  | _ => .error s!"{field} must be a strict YYYY-MM-DD date."

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def penaltyToJson (asOf : YMD) (sec : OffenceSection) (tm : TrialMode) (valueCents : Nat) : String :=
  let sp := evalPenaltySpec sec tm valueCents
  let aanEff := decide (asOf.toKey ≥ aan2010Cutoff.toKey)
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("mode", jStr "offence_penalty"),
    ("as_of_date", jStr asOf.toISO),
    ("aan_2010_effective", jBool aanEff),
    ("offence_section", jStr sec.toSlug),
    ("trial_mode", jStr tm.toSlug),
    ("penalty_provision", jStr sp.provision),
    ("sector_scope", jStr sp.sectorScope),
    ("trial_mode_applies", jBool sp.trialModeApplies),
    ("max_fine_cents", jNat sp.maxFineCents),
    ("max_imprisonment_months", jNat sp.maxImprisonmentMonths),
    ("advantage_value_cents", jNat valueCents),
    ("mandatory_restitution_cents", jNat sp.mandatoryRestitutionCents),
    ("max_unexplained_property_order_cents", jNat sp.maxUnexplainedOrderCents),
    ("advantage_category", "null"),
    ("is_restricted_category", "null"),
    ("offeror_relationship", "null"),
    ("occasion_type", "null"),
    ("applicable_limit_cents", "null"),
    ("exceeds_monetary_limit", "null"),
    ("loan_repayment_days_limit", "null"),
    ("loan_repayment_exceeds_limit", "null"),
    ("general_permission_granted", "null"),
    ("special_permission_required", "null"),
    ("s3_offence_risk", "null"),
    ("s4_bribery_risk", "null"),
    ("denial_reasons", jArr []),
    ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
    ("lean_theorems", jArr (cap201LeanTheorems.map jStr))
  ]

private def advantageToJson (r : AdvantageResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("mode", jStr "advantage_permission"),
    ("as_of_date", jStr r.asOfDate.toISO),
    ("aan_2010_effective", jBool r.aan2010Effective),
    ("offence_section", "null"),
    ("trial_mode", "null"),
    ("penalty_provision", "null"),
    ("sector_scope", "null"),
    ("trial_mode_applies", "null"),
    ("max_fine_cents", "null"),
    ("max_imprisonment_months", "null"),
    ("advantage_value_cents", jNat r.valueCents),
    ("mandatory_restitution_cents", jNat 0),
    ("max_unexplained_property_order_cents", jNat 0),
    ("advantage_category", jStr r.category.toSlug),
    ("is_restricted_category", jBool r.isRestricted),
    ("offeror_relationship", jStr r.relationship.toSlug),
    ("occasion_type", jStr r.occasion.toSlug),
    ("applicable_limit_cents", jOptNat r.applicableLimitCents),
    ("exceeds_monetary_limit", jBool r.exceedsMonetaryLimit),
    ("loan_repayment_days_limit", jOptNat r.loanRepaymentDaysLimit),
    ("loan_repayment_exceeds_limit", jBool r.loanRepaymentExceedsLimit),
    ("general_permission_granted", jBool r.generalPermissionGranted),
    ("special_permission_required", jBool r.specialPermissionRequired),
    ("s3_offence_risk", jBool r.s3OffenceRisk),
    ("s4_bribery_risk", jBool r.s4BriberyRisk),
    ("denial_reasons", jArr (r.denialReasons.map jStr)),
    ("verification_tier", jStr r.tier.toSlug),
    ("lean_theorems", jArr (cap201LeanTheorems.map jStr))
  ]

def evalCap201Cli (args : List String) : Except String String :=
  match args with
  | ["offence_penalty", asOfStr, secStr, tmStr, valStr] => do
    let asOf ← parseIsoStrict "as_of_date" asOfStr
    let sec ← match parseOffenceSection secStr with
      | some s => .ok s
      | none => .error s!"Invalid offence_section: {secStr}"
    let tm ← match parseTrialMode tmStr with
      | some t => .ok t
      | none => .error s!"Invalid trial_mode: {tmStr}"
    let val ← parseNatBounded "advantage_value_cents" valStr 0 maxAmountCents
    return penaltyToJson asOf sec tm val
  | ["advantage_permission", asOfStr, catStr, relStr, occStr, valStr, solStr, privStr, offStr, subStr, eqStr, daysStr, specStr, corrStr] => do
    let asOf ← parseIsoStrict "as_of_date" asOfStr
    let cat ← match parseAdvantageCategory catStr with
      | some c => .ok c
      | none => .error s!"Invalid advantage_category: {catStr}"
    let rel ← match parseOfferorRelationship relStr with
      | some r => .ok r
      | none => .error s!"Invalid offeror_relationship: {relStr}"
    let occ ← match parseOccasionType occStr with
      | some o => .ok o
      | none => .error s!"Invalid occasion_type: {occStr}"
    let val ← parseNatBounded "advantage_value_cents" valStr 0 maxAmountCents
    let sol ← parseBoolStrict "is_solicited" solStr
    let priv ← parseBoolStrict "private_capacity" privStr
    let off ← parseBoolStrict "has_official_dealings" offStr
    let sub ← parseBoolStrict "is_subordinate" subStr
    let eqTerms ← parseBoolStrict "equal_public_terms" eqStr
    let days ← parseNatBounded "loan_repayment_days" daysStr 0 maxLoanDaysInput
    let spec ← parseBoolStrict "has_special_permission" specStr
    let corr ← parseBoolStrict "corrupt_purpose_present" corrStr
    let res := evalAdvantage {
      asOfDate := asOf
      category := cat
      relationship := rel
      occasion := occ
      valueCents := val
      isSolicited := sol
      privateCapacity := priv
      hasOfficialDealings := off
      isSubordinate := sub
      equalPublicTerms := eqTerms
      loanRepaymentDays := days
      hasSpecialPermission := spec
      corruptPurposePresent := corr
    }
    return advantageToJson res
  | _ =>
    .error "Usage: hk-rules cap201-pobo offence_penalty <as_of_date> <section> <trial_mode> <value_cents> | advantage_permission <as_of_date> <category> <relationship> <occasion> <value_cents> <is_solicited> <private_capacity> <official_dealings> <is_subordinate> <equal_public_terms> <loan_days> <special_permission> <corrupt_purpose>"

private def runCap201Cli (args : List String) : IO UInt32 := do
  match evalCap201Cli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap201-pobo", runCap201Cli)
]

end HKRules.Rules.Cap201.PoboBriberyAdvantages
