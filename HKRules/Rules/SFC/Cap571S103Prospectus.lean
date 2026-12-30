/-
  HKRules.Rules.SFC.Cap571S103Prospectus
  Clean-room formalization of Hong Kong public-offer investment marketing and prospectus gates:
  - Securities and Futures Ordinance (Cap. 571, commenced 2003-04-01) Part IV s.103:
      unauthorized advertisement/invitation ban (s.103(1)),
      exemptions (s.105 authorization, s.103(3)(k) PI-only, s.103(3)(j) outside-HK-only,
      s.103(2)(a) Type 1/4/6 intermediary for securities only, s.103(2)(ga) Cap. 32 Sch. 17 bridge),
      criminal penalty ceilings under s.103(4)(a) indictment (HK$500k + HK$20k/day + 36m)
      and s.103(4)(b) summary Level 6 (Cap. 221 Sch. 8: HK$100k + HK$10k/day + 6m).
  - Companies (Winding Up and Miscellaneous Provisions) Ordinance (Cap. 32)
      Seventeenth Schedule Part 1 ss.1-4 (commenced 2004-12-03):
      PI-only (s.1, no 18th Sch. Pt. 3 warning required),
      <= 50 non-PI offerees 12m aggregated (s.2),
      <= HK$5M total consideration 12m aggregated (s.3),
      >= HK$500k minimum denomination/consideration (s.4),
      and Cap. 32 Eighteenth Schedule Part 3 warning statement gate for ss.2-4.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.SFC.Cap571S103Prospectus

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Canonical rule identifier matching `hk_rules_mcp/rules/cap571_s103_offers_investments_prospectus.py`. -/
def s103RuleId : String := "securities.cap571_s103_cap32_sch17"

/-- Cap. 571 Securities and Futures Ordinance commencement date: 1 April 2003. -/
def s103CommencementDate : YMD := { year := 2003, month := 4, day := 1 }

/-- Cap. 32 Seventeenth Schedule & Cap. 571 s.103(2)(ga) commencement: 3 December 2004. -/
def sch17CommencementDate : YMD := { year := 2004, month := 12, day := 3 }

/-- Structured Products Amendment Ordinance 2011 commencement: 13 May 2011. -/
def structuredProductsCommencementDate : YMD := { year := 2011, month := 5, day := 13 }

def sch17MaxNonPiOfferees12m : Nat := 50
def sch17MinDenominationCents : Nat := 50000000
def sch17MaxTotalConsideration12mCents : Nat := 500000000

def indictmentBaseFineCents : Nat := 50000000
def indictmentDailyFineCents : Nat := 2000000
def indictmentMaxImprisonmentMonths : Nat := 36

def summaryBaseFineCents : Nat := 10000000
def summaryDailyFineCents : Nat := 1000000
def summaryMaxImprisonmentMonths : Nat := 6

/-- Discriminated evaluation modes. -/
inductive EvalMode where
  | s103AuthCheck
  | sch17HarbourCheck
  | penaltyCeilingCalc
  deriving Repr, DecidableEq

def EvalMode.toSlug : EvalMode → String
  | .s103AuthCheck => "s103_authorization_check"
  | .sch17HarbourCheck => "sch17_safe_harbour_check"
  | .penaltyCeilingCalc => "penalty_ceiling_calc"

def parseEvalMode (s : String) : Option EvalMode :=
  match s with
  | "s103_authorization_check" => some .s103AuthCheck
  | "sch17_safe_harbour_check" => some .sch17HarbourCheck
  | "penalty_ceiling_calc" => some .penaltyCeilingCalc
  | _ => none

/-- Investment product categories under Cap. 571 Part IV. -/
inductive ProductType where
  | sharesOrDebentures
  | collectiveInvestmentScheme
  | structuredProduct
  | regulatedInvestmentAgreement
  deriving Repr, DecidableEq

def ProductType.toSlug : ProductType → String
  | .sharesOrDebentures => "shares_or_debentures"
  | .collectiveInvestmentScheme => "collective_investment_scheme"
  | .structuredProduct => "structured_product"
  | .regulatedInvestmentAgreement => "regulated_investment_agreement"

def parseProductType (s : String) : Option ProductType :=
  match s with
  | "shares_or_debentures" => some .sharesOrDebentures
  | "collective_investment_scheme" => some .collectiveInvestmentScheme
  | "structured_product" => some .structuredProduct
  | "regulated_investment_agreement" => some .regulatedInvestmentAgreement
  | _ => none

/-- Statutory Cap. 571 s.103 exemption bases. -/
inductive ExemptionBasis where
  | none
  | sfcAuthorizedS105
  | piOnlyS1033k
  | outsideHkOnlyS1033j
  | licensedIntermediaryS1032a
  deriving Repr, DecidableEq

def ExemptionBasis.toSlug : ExemptionBasis → String
  | .none => "none"
  | .sfcAuthorizedS105 => "sfc_authorized_s105"
  | .piOnlyS1033k => "pi_only_s103_3_k"
  | .outsideHkOnlyS1033j => "outside_hk_only_s103_3_j"
  | .licensedIntermediaryS1032a => "licensed_intermediary_s103_2_a"

def parseExemptionBasis (s : String) : Option ExemptionBasis :=
  match s with
  | "none" => some .none
  | "sfc_authorized_s105" => some .sfcAuthorizedS105
  | "pi_only_s103_3_k" => some .piOnlyS1033k
  | "outside_hk_only_s103_3_j" => some .outsideHkOnlyS1033j
  | "licensed_intermediary_s103_2_a" => some .licensedIntermediaryS1032a
  | _ => none

/-- Criminal conviction tracks under Cap. 571 s.103(4). -/
inductive ConvictionTrack where
  | indictment
  | summary
  deriving Repr, DecidableEq

def ConvictionTrack.toSlug : ConvictionTrack → String
  | .indictment => "indictment"
  | .summary => "summary"

def parseConvictionTrack (s : String) : Option ConvictionTrack :=
  match s with
  | "indictment" => some .indictment
  | "summary" => some .summary
  | _ => none

/-- Input for `s103_authorization_check`. -/
structure S103AuthInput where
  assessmentDate : YMD
  productType : ProductType
  exemptionBasis : ExemptionBasis
  intendedPublicInHk : Bool
  continuingOffenceDays : Nat
  deriving Repr, DecidableEq

/-- Input for `sch17_safe_harbour_check`. -/
structure Sch17HarbourInput where
  assessmentDate : YMD
  offerDate : YMD
  productType : ProductType
  prior12mSameClassOfferees : Nat
  currentNonPiOfferees : Nat
  allOffereesArePi : Bool
  minDenominationCents : Nat
  prior12mSameClassConsiderationCents : Nat
  currentOfferConsiderationCents : Nat
  hasEighteenthSchPart3Warning : Bool
  continuingOffenceDays : Nat
  deriving Repr, DecidableEq

/-- Input for `penalty_ceiling_calc`. -/
structure PenaltyCalcInput where
  assessmentDate : YMD
  convictionTrack : ConvictionTrack
  continuingOffenceDays : Nat
  deriving Repr, DecidableEq

/-- Unified receipt matching the Python plugin schema. -/
structure OffersProspectusResult where
  evaluationMode : EvalMode
  assessmentDate : YMD
  offerDate? : Option YMD
  productType? : Option ProductType
  exemptionBasis? : Option ExemptionBasis
  convictionTrack? : Option ConvictionTrack
  sch17RegimeActive? : Option Bool
  s103Triggered : Bool
  s103ExemptOrAuthorized : Bool
  s1032gaBridgeApplies : Bool
  prospectusExempt : Bool
  matchedSch17Harbours : List String
  aggregatedNonPiOfferees12m? : Option Nat
  aggregatedConsideration12mCents? : Option Nat
  eighteenthSchWarningSatisfied? : Option Bool
  offenceCommitted : Bool
  outcomeCode : String
  continuingOffenceDays : Nat
  indictmentBaseFineCents : Nat
  indictmentDailyFineCents : Nat
  indictmentMaxFineCents : Nat
  indictmentMaxImprisonmentMonths : Nat
  summaryBaseFineCents : Nat
  summaryDailyFineCents : Nat
  summaryMaxFineCents : Nat
  summaryMaxImprisonmentMonths : Nat
  selectedMaxFineCents? : Option Nat
  selectedMaxImprisonmentMonths? : Option Nat
  statutoryRefs : List String
  scopeNote : String
  deriving Repr, DecidableEq

def s103AuthScopeNote : String :=
  "Evaluates Cap. 571 s.103(1) public-offer marketing scope and selected s.103(2)/(3)/s.105 authorization or exemption basis (Cap. 571 s.103(4) ceilings apply if unauthorized)."

def sch17ScopeNote : String :=
  "Evaluates whether Cap. 32 Sch. 17 bridges Cap. 571 s.103(2)(ga), assuming no separate s.105 or s.103(3)(j)/(k) exemption applies. Before 2004-12-03 or for non-share/debenture products, Sch. 17 is inapplicable (offence_committed=false here; check s.105 or s.103(3)(j)/(k) via s103_authorization_check). Differs from hk_pi_private_placement_eval (which covers post-2018-07-13 Cap. 571D PI attribution with simplified Sch. 17 checks without 12m prior aggregation or the 18th Sch. Pt. 3 warning gate)."

def penaltyScopeNote : String :=
  "Computes statutory maximum fine and imprisonment ceilings under Cap. 571 s.103(4) assuming a proven offence on the selected conviction track."

def s103LeanTheorems : List String := [
  "HKRules.Rules.SFC.Cap571S103Prospectus.s103_outside_hk_public_scope_no_offence",
  "HKRules.Rules.SFC.Cap571S103Prospectus.s103_unauthorized_public_offer_is_offence",
  "HKRules.Rules.SFC.Cap571S103Prospectus.s103_sfc_authorized_always_exempt",
  "HKRules.Rules.SFC.Cap571S103Prospectus.s103_pi_and_outside_hk_cover_all_products",
  "HKRules.Rules.SFC.Cap571S103Prospectus.s103_intermediary_only_shares_or_debentures",
  "HKRules.Rules.SFC.Cap571S103Prospectus.sch17_before_cutoff_has_no_harbours",
  "HKRules.Rules.SFC.Cap571S103Prospectus.sch17_non_corporate_products_excluded",
  "HKRules.Rules.SFC.Cap571S103Prospectus.sch17_pi_only_does_not_require_warning",
  "HKRules.Rules.SFC.Cap571S103Prospectus.sch17_capped_harbours_require_18th_sch_warning",
  "HKRules.Rules.SFC.Cap571S103Prospectus.sch17_50_offeree_and_5m_aggregation_exact",
  "HKRules.Rules.SFC.Cap571S103Prospectus.sch17_bridge_and_offence_iff",
  "HKRules.Rules.SFC.Cap571S103Prospectus.sch17_threshold_cliffs",
  "HKRules.Rules.SFC.Cap571S103Prospectus.penalty_ceiling_exact_and_monotone",
  "HKRules.Rules.SFC.Cap571S103Prospectus.penalty_indictment_strictly_dominates_summary",
  "HKRules.Rules.SFC.Cap571S103Prospectus.offence_iff_positive_exposure"
]

def isPiOrOutsideHkEligible (p : ProductType) : Bool :=
  match p with
  | .sharesOrDebentures => true
  | .collectiveInvestmentScheme => true
  | .structuredProduct => true
  | .regulatedInvestmentAgreement => true

def isIntermediaryS1032aEligible (p : ProductType) : Bool :=
  match p with
  | .sharesOrDebentures => true
  | _ => false

def computeIndictmentMaxFine (days : Nat) : Nat :=
  indictmentBaseFineCents + days * indictmentDailyFineCents

def computeSummaryMaxFine (days : Nat) : Nat :=
  summaryBaseFineCents + days * summaryDailyFineCents

/-- Mode 1 evaluator: Cap. 571 s.103 authorization / exemption check. -/
def evalS103Auth (inp : S103AuthInput) : OffersProspectusResult :=
  let (triggered, exempt, offence, code, refs) :=
    if !inp.intendedPublicInHk then
      (false, false, false, "outside_s103_public_scope", ["Cap. 571 s.103(1)"])
    else
      match inp.exemptionBasis with
      | .sfcAuthorizedS105 =>
        (true, true, false, "exempt_sfc_authorized_s105",
          ["Cap. 571 s.103(1)", "Cap. 571 s.105"])
      | .piOnlyS1033k =>
        if isPiOrOutsideHkEligible inp.productType then
          (true, true, false, "exempt_pi_only_s103_3_k",
            ["Cap. 571 s.103(1)", "Cap. 571 s.103(3)(k)"])
        else
          (true, false, true, "unauthorized_public_offer",
            ["Cap. 571 s.103(1)", "Cap. 571 s.103(4)(a)", "Cap. 571 s.103(4)(b)", "Cap. 221 Sch. 8 Level 6"])
      | .outsideHkOnlyS1033j =>
        if isPiOrOutsideHkEligible inp.productType then
          (true, true, false, "exempt_outside_hk_only_s103_3_j",
            ["Cap. 571 s.103(1)", "Cap. 571 s.103(3)(j)"])
        else
          (true, false, true, "unauthorized_public_offer",
            ["Cap. 571 s.103(1)", "Cap. 571 s.103(4)(a)", "Cap. 571 s.103(4)(b)", "Cap. 221 Sch. 8 Level 6"])
      | .licensedIntermediaryS1032a =>
        if isIntermediaryS1032aEligible inp.productType then
          (true, true, false, "exempt_intermediary_s103_2_a",
            ["Cap. 571 s.103(1)", "Cap. 571 s.103(2)(a)"])
        else
          (true, false, true, "unauthorized_public_offer",
            ["Cap. 571 s.103(1)", "Cap. 571 s.103(4)(a)", "Cap. 571 s.103(4)(b)", "Cap. 221 Sch. 8 Level 6"])
      | .none =>
        (true, false, true, "unauthorized_public_offer",
          ["Cap. 571 s.103(1)", "Cap. 571 s.103(4)(a)", "Cap. 571 s.103(4)(b)", "Cap. 221 Sch. 8 Level 6"])
  {
    evaluationMode := .s103AuthCheck
    assessmentDate := inp.assessmentDate
    offerDate? := none
    productType? := some inp.productType
    exemptionBasis? := some inp.exemptionBasis
    convictionTrack? := none
    sch17RegimeActive? := none
    s103Triggered := triggered
    s103ExemptOrAuthorized := exempt
    s1032gaBridgeApplies := false
    prospectusExempt := false
    matchedSch17Harbours := []
    aggregatedNonPiOfferees12m? := none
    aggregatedConsideration12mCents? := none
    eighteenthSchWarningSatisfied? := none
    offenceCommitted := offence
    outcomeCode := code
    continuingOffenceDays := inp.continuingOffenceDays
    indictmentBaseFineCents := if offence then indictmentBaseFineCents else 0
    indictmentDailyFineCents := if offence then indictmentDailyFineCents else 0
    indictmentMaxFineCents := if offence then computeIndictmentMaxFine inp.continuingOffenceDays else 0
    indictmentMaxImprisonmentMonths := if offence then indictmentMaxImprisonmentMonths else 0
    summaryBaseFineCents := if offence then summaryBaseFineCents else 0
    summaryDailyFineCents := if offence then summaryDailyFineCents else 0
    summaryMaxFineCents := if offence then computeSummaryMaxFine inp.continuingOffenceDays else 0
    summaryMaxImprisonmentMonths := if offence then summaryMaxImprisonmentMonths else 0
    selectedMaxFineCents? := none
    selectedMaxImprisonmentMonths? := none
    statutoryRefs := refs
    scopeNote := s103AuthScopeNote
  }

/-- Mode 2 evaluator: Cap. 32 Seventeenth Schedule safe harbours bridged via Cap. 571 s.103(2)(ga). -/
def evalSch17Harbour (inp : Sch17HarbourInput) : OffersProspectusResult :=
  let regimeActive := decide (sch17CommencementDate.toKey ≤ inp.offerDate.toKey)
  let aggOfferees := inp.prior12mSameClassOfferees + inp.currentNonPiOfferees
  let aggConsideration := inp.prior12mSameClassConsiderationCents + inp.currentOfferConsiderationCents
  let (harbours, exempt, offence, code, refs) :=
    if !regimeActive then
      ([], false, false, "sch17_before_2004_12_03",
        ["Cap. 571 s.103(1)"])
    else if inp.productType != .sharesOrDebentures then
      ([], false, false, "sch17_ineligible_product_type",
        ["Cap. 571 s.103(1)", "Cap. 571 s.103(2)(ga)"])
    else
      let rawPiOnly := inp.allOffereesArePi && (inp.currentNonPiOfferees == 0)
      let rawMax50 := !inp.allOffereesArePi && decide (0 < inp.currentNonPiOfferees ∧ aggOfferees ≤ sch17MaxNonPiOfferees12m)
      let rawMax5m := !inp.allOffereesArePi && decide (0 < inp.currentOfferConsiderationCents ∧ aggConsideration ≤ sch17MaxTotalConsideration12mCents)
      let rawMin500k := !inp.allOffereesArePi && decide (sch17MinDenominationCents ≤ inp.minDenominationCents)
      let w := inp.hasEighteenthSchPart3Warning
      let h1 := if rawPiOnly then ["pi_only_s1"] else []
      let h2 := if w && rawMax50 then ["max_50_offerees_s2"] else []
      let h3 := if w && rawMax5m then ["max_5m_consideration_s3"] else []
      let h4 := if w && rawMin500k then ["min_500k_denomination_s4"] else []
      let matched := h1 ++ h2 ++ h3 ++ h4
      if !matched.isEmpty then
        let baseRefs := ["Cap. 571 s.103(1)", "Cap. 571 s.103(2)(ga)", "Cap. 32 Sch. 17 Pt. 1 ss.1-4"]
        let finalRefs :=
          if matched.any (fun h => h != "pi_only_s1") then
            baseRefs ++ ["Cap. 32 Sch. 18 Pt. 3"]
          else
            baseRefs
        (matched, true, false, "sch17_safe_harbour_exempt", finalRefs)
      else if (rawMax50 || rawMax5m || rawMin500k) && !w then
        ([], false, true, "sch17_warning_statement_missing",
          ["Cap. 571 s.103(1)", "Cap. 571 s.103(2)(ga)", "Cap. 32 Sch. 17 Pt. 1 ss.1-4",
           "Cap. 32 Sch. 18 Pt. 3", "Cap. 571 s.103(4)(a)", "Cap. 571 s.103(4)(b)",
           "Cap. 221 Sch. 8 Level 6"])
      else
        ([], false, true, "sch17_no_harbour_matched",
          ["Cap. 571 s.103(1)", "Cap. 571 s.103(2)(ga)", "Cap. 32 Sch. 17 Pt. 1 ss.1-4",
           "Cap. 571 s.103(4)(a)", "Cap. 571 s.103(4)(b)", "Cap. 221 Sch. 8 Level 6"])
  {
    evaluationMode := .sch17HarbourCheck
    assessmentDate := inp.assessmentDate
    offerDate? := some inp.offerDate
    productType? := some inp.productType
    exemptionBasis? := none
    convictionTrack? := none
    sch17RegimeActive? := some regimeActive
    s103Triggered := true
    s103ExemptOrAuthorized := exempt
    s1032gaBridgeApplies := exempt
    prospectusExempt := exempt
    matchedSch17Harbours := harbours
    aggregatedNonPiOfferees12m? := some aggOfferees
    aggregatedConsideration12mCents? := some aggConsideration
    eighteenthSchWarningSatisfied? := some inp.hasEighteenthSchPart3Warning
    offenceCommitted := offence
    outcomeCode := code
    continuingOffenceDays := inp.continuingOffenceDays
    indictmentBaseFineCents := if offence then indictmentBaseFineCents else 0
    indictmentDailyFineCents := if offence then indictmentDailyFineCents else 0
    indictmentMaxFineCents := if offence then computeIndictmentMaxFine inp.continuingOffenceDays else 0
    indictmentMaxImprisonmentMonths := if offence then indictmentMaxImprisonmentMonths else 0
    summaryBaseFineCents := if offence then summaryBaseFineCents else 0
    summaryDailyFineCents := if offence then summaryDailyFineCents else 0
    summaryMaxFineCents := if offence then computeSummaryMaxFine inp.continuingOffenceDays else 0
    summaryMaxImprisonmentMonths := if offence then summaryMaxImprisonmentMonths else 0
    selectedMaxFineCents? := none
    selectedMaxImprisonmentMonths? := none
    statutoryRefs := refs
    scopeNote := sch17ScopeNote
  }

/-- Mode 3 evaluator: Cap. 571 s.103(4) criminal penalty ceiling calculation. -/
def evalPenaltyCalc (inp : PenaltyCalcInput) : OffersProspectusResult :=
  let indMax := computeIndictmentMaxFine inp.continuingOffenceDays
  let sumMax := computeSummaryMaxFine inp.continuingOffenceDays
  let (code, selFine, selMonths, refs) :=
    match inp.convictionTrack with
    | .indictment =>
      ("penalty_indictment_s103_4_a", indMax, indictmentMaxImprisonmentMonths,
        ["Cap. 571 s.103(4)(a)"])
    | .summary =>
      ("penalty_summary_s103_4_b", sumMax, summaryMaxImprisonmentMonths,
        ["Cap. 571 s.103(4)(b)", "Cap. 221 Sch. 8 Level 6"])
  {
    evaluationMode := .penaltyCeilingCalc
    assessmentDate := inp.assessmentDate
    offerDate? := none
    productType? := none
    exemptionBasis? := none
    convictionTrack? := some inp.convictionTrack
    sch17RegimeActive? := none
    s103Triggered := true
    s103ExemptOrAuthorized := false
    s1032gaBridgeApplies := false
    prospectusExempt := false
    matchedSch17Harbours := []
    aggregatedNonPiOfferees12m? := none
    aggregatedConsideration12mCents? := none
    eighteenthSchWarningSatisfied? := none
    offenceCommitted := true
    outcomeCode := code
    continuingOffenceDays := inp.continuingOffenceDays
    indictmentBaseFineCents := indictmentBaseFineCents
    indictmentDailyFineCents := indictmentDailyFineCents
    indictmentMaxFineCents := indMax
    indictmentMaxImprisonmentMonths := indictmentMaxImprisonmentMonths
    summaryBaseFineCents := summaryBaseFineCents
    summaryDailyFineCents := summaryDailyFineCents
    summaryMaxFineCents := sumMax
    summaryMaxImprisonmentMonths := summaryMaxImprisonmentMonths
    selectedMaxFineCents? := some selFine
    selectedMaxImprisonmentMonths? := some selMonths
    statutoryRefs := refs
    scopeNote := penaltyScopeNote
  }

/-! ## Universal Kernel-Checked Theorems (`general_property`) -/

theorem s103_outside_hk_public_scope_no_offence (inp : S103AuthInput)
    (h : inp.intendedPublicInHk = false) :
    (evalS103Auth inp).s103Triggered = false ∧
      (evalS103Auth inp).offenceCommitted = false ∧
      (evalS103Auth inp).outcomeCode = "outside_s103_public_scope" ∧
      (evalS103Auth inp).indictmentMaxFineCents = 0 ∧
      (evalS103Auth inp).summaryMaxFineCents = 0 := by
  simp [evalS103Auth, h]

theorem s103_unauthorized_public_offer_is_offence (inp : S103AuthInput)
    (hPub : inp.intendedPublicInHk = true)
    (hNone : inp.exemptionBasis = .none) :
    (evalS103Auth inp).s103Triggered = true ∧
      (evalS103Auth inp).s103ExemptOrAuthorized = false ∧
      (evalS103Auth inp).offenceCommitted = true ∧
      (evalS103Auth inp).outcomeCode = "unauthorized_public_offer" := by
  simp [evalS103Auth, hPub, hNone]

theorem s103_sfc_authorized_always_exempt (inp : S103AuthInput)
    (hPub : inp.intendedPublicInHk = true)
    (hAuth : inp.exemptionBasis = .sfcAuthorizedS105) :
    (evalS103Auth inp).s103ExemptOrAuthorized = true ∧
      (evalS103Auth inp).offenceCommitted = false ∧
      (evalS103Auth inp).outcomeCode = "exempt_sfc_authorized_s105" := by
  simp [evalS103Auth, hPub, hAuth]

theorem s103_pi_and_outside_hk_cover_all_products (inp : S103AuthInput)
    (hPub : inp.intendedPublicInHk = true)
    (hEx : inp.exemptionBasis = .piOnlyS1033k ∨ inp.exemptionBasis = .outsideHkOnlyS1033j) :
    (evalS103Auth inp).s103ExemptOrAuthorized = true ∧
      (evalS103Auth inp).offenceCommitted = false := by
  rcases hEx with hk | hj
  · cases hP : inp.productType <;> simp [evalS103Auth, isPiOrOutsideHkEligible, hPub, hP, hk]
  · cases hP : inp.productType <;> simp [evalS103Auth, isPiOrOutsideHkEligible, hPub, hP, hj]

theorem s103_intermediary_only_shares_or_debentures (inp : S103AuthInput)
    (hPub : inp.intendedPublicInHk = true)
    (hInt : inp.exemptionBasis = .licensedIntermediaryS1032a) :
    (evalS103Auth inp).s103ExemptOrAuthorized = decide (inp.productType = .sharesOrDebentures) := by
  cases hP : inp.productType <;> simp [evalS103Auth, isIntermediaryS1032aEligible, hPub, hInt, hP]

theorem sch17_before_cutoff_has_no_harbours (inp : Sch17HarbourInput)
    (hBefore : inp.offerDate.toKey < sch17CommencementDate.toKey) :
    (evalSch17Harbour inp).sch17RegimeActive? = some false ∧
      (evalSch17Harbour inp).matchedSch17Harbours = [] ∧
      (evalSch17Harbour inp).s1032gaBridgeApplies = false ∧
      (evalSch17Harbour inp).offenceCommitted = false ∧
      (evalSch17Harbour inp).indictmentMaxFineCents = 0 ∧
      "Cap. 571 s.103(2)(ga)" ∉ (evalSch17Harbour inp).statutoryRefs ∧
      (evalSch17Harbour inp).outcomeCode = "sch17_before_2004_12_03" := by
  have hnot : ¬ (sch17CommencementDate.toKey ≤ inp.offerDate.toKey) := Nat.not_le.mpr hBefore
  simp [evalSch17Harbour, hnot]

theorem sch17_non_corporate_products_excluded (inp : Sch17HarbourInput)
    (hActive : sch17CommencementDate.toKey ≤ inp.offerDate.toKey)
    (hProd : inp.productType ≠ .sharesOrDebentures) :
    (evalSch17Harbour inp).matchedSch17Harbours = [] ∧
      (evalSch17Harbour inp).s1032gaBridgeApplies = false ∧
      (evalSch17Harbour inp).offenceCommitted = false ∧
      (evalSch17Harbour inp).indictmentMaxFineCents = 0 ∧
      (evalSch17Harbour inp).outcomeCode = "sch17_ineligible_product_type" := by
  cases h : inp.productType with
  | sharesOrDebentures => exact absurd h hProd
  | collectiveInvestmentScheme => simp [evalSch17Harbour, hActive, h]
  | structuredProduct => simp [evalSch17Harbour, hActive, h]
  | regulatedInvestmentAgreement => simp [evalSch17Harbour, hActive, h]

theorem sch17_pi_only_does_not_require_warning (inp : Sch17HarbourInput)
    (hActive : sch17CommencementDate.toKey ≤ inp.offerDate.toKey)
    (hProd : inp.productType = .sharesOrDebentures)
    (hPi : inp.allOffereesArePi = true)
    (hZeroNonPi : inp.currentNonPiOfferees = 0) :
    (evalSch17Harbour inp).matchedSch17Harbours = ["pi_only_s1"] ∧
      (evalSch17Harbour inp).prospectusExempt = true ∧
      (evalSch17Harbour inp).s1032gaBridgeApplies = true ∧
      (evalSch17Harbour inp).offenceCommitted = false := by
  simp [evalSch17Harbour, hActive, hProd, hPi, hZeroNonPi]

theorem sch17_capped_harbours_require_18th_sch_warning (inp : Sch17HarbourInput)
    (hActive : sch17CommencementDate.toKey ≤ inp.offerDate.toKey)
    (hProd : inp.productType = .sharesOrDebentures)
    (hNotPi : inp.allOffereesArePi = false)
    (hNoWarn : inp.hasEighteenthSchPart3Warning = false) :
    (evalSch17Harbour inp).matchedSch17Harbours = [] ∧
      (evalSch17Harbour inp).prospectusExempt = false ∧
      (evalSch17Harbour inp).offenceCommitted = true := by
  simp [evalSch17Harbour, hActive, hProd, hNotPi, hNoWarn]
  split <;> simp

theorem sch17_50_offeree_and_5m_aggregation_exact (inp : Sch17HarbourInput) :
    (evalSch17Harbour inp).aggregatedNonPiOfferees12m? =
      some (inp.prior12mSameClassOfferees + inp.currentNonPiOfferees) ∧
    (evalSch17Harbour inp).aggregatedConsideration12mCents? =
      some (inp.prior12mSameClassConsiderationCents + inp.currentOfferConsiderationCents) := by
  simp [evalSch17Harbour]

theorem sch17_bridge_and_offence_iff (inp : Sch17HarbourInput)
    (hActive : sch17CommencementDate.toKey ≤ inp.offerDate.toKey)
    (hProd : inp.productType = .sharesOrDebentures) :
    ((evalSch17Harbour inp).s1032gaBridgeApplies = true ↔
        (evalSch17Harbour inp).prospectusExempt = true) ∧
      ((evalSch17Harbour inp).prospectusExempt = true ↔
        (evalSch17Harbour inp).matchedSch17Harbours.isEmpty = false) ∧
      ((evalSch17Harbour inp).matchedSch17Harbours.isEmpty = false ↔
        (evalSch17Harbour inp).offenceCommitted = false) := by
  have helper : ∀ (m : List String) (c : Bool) (r1 r2 r3 : List String),
      let t := if !m.isEmpty then (m, true, false, "sch17_safe_harbour_exempt", r1)
               else if c then ([], false, true, "sch17_warning_statement_missing", r2)
               else ([], false, true, "sch17_no_harbour_matched", r3)
      (t.2.1 = true ↔ t.1.isEmpty = false) ∧ (t.1.isEmpty = false ↔ t.2.2.1 = false) := by
    intro m c r1 r2 r3
    cases hm : m.isEmpty <;> cases c <;> simp [hm]
  simp only [evalSch17Harbour, hActive, decide_true, Bool.not_true, Bool.false_eq_true, ↓reduceIte,
    hProd, bne_self_eq_false]
  exact ⟨trivial, helper _ _ _ _ _⟩

theorem sch17_threshold_cliffs (inp : Sch17HarbourInput)
    (hActive : sch17CommencementDate.toKey ≤ inp.offerDate.toKey)
    (hProd : inp.productType = .sharesOrDebentures)
    (hNotPi : inp.allOffereesArePi = false)
    (hWarn : inp.hasEighteenthSchPart3Warning = true) :
    ("max_50_offerees_s2" ∈ (evalSch17Harbour inp).matchedSch17Harbours ↔
        0 < inp.currentNonPiOfferees ∧
          inp.prior12mSameClassOfferees + inp.currentNonPiOfferees ≤ 50) ∧
    ("max_5m_consideration_s3" ∈ (evalSch17Harbour inp).matchedSch17Harbours ↔
        0 < inp.currentOfferConsiderationCents ∧
          inp.prior12mSameClassConsiderationCents + inp.currentOfferConsiderationCents ≤ 500000000) ∧
    ("min_500k_denomination_s4" ∈ (evalSch17Harbour inp).matchedSch17Harbours ↔
        50000000 ≤ inp.minDenominationCents) := by
  by_cases h1 : 0 < inp.currentNonPiOfferees ∧
      inp.prior12mSameClassOfferees + inp.currentNonPiOfferees ≤ 50 <;>
  by_cases h2 : 0 < inp.currentOfferConsiderationCents ∧
      inp.prior12mSameClassConsiderationCents + inp.currentOfferConsiderationCents ≤ 500000000 <;>
  by_cases h3 : 50000000 ≤ inp.minDenominationCents <;>
  simp [evalSch17Harbour, sch17MaxNonPiOfferees12m, sch17MaxTotalConsideration12mCents,
    sch17MinDenominationCents, hActive, hProd, hNotPi, hWarn, h1, h2, h3]

theorem penalty_ceiling_exact_and_monotone (d1 d2 : Nat) (h : d1 ≤ d2) :
    computeIndictmentMaxFine d1 = indictmentBaseFineCents + d1 * indictmentDailyFineCents ∧
      computeSummaryMaxFine d1 = summaryBaseFineCents + d1 * summaryDailyFineCents ∧
      computeIndictmentMaxFine d1 ≤ computeIndictmentMaxFine d2 ∧
      computeSummaryMaxFine d1 ≤ computeSummaryMaxFine d2 := by
  refine ⟨rfl, rfl, ?_, ?_⟩
  · exact Nat.add_le_add_left (Nat.mul_le_mul_right indictmentDailyFineCents h) _
  · exact Nat.add_le_add_left (Nat.mul_le_mul_right summaryDailyFineCents h) _

theorem penalty_indictment_strictly_dominates_summary (days : Nat) :
    computeSummaryMaxFine days < computeIndictmentMaxFine days ∧
      summaryMaxImprisonmentMonths < indictmentMaxImprisonmentMonths := by
  constructor
  · simp [computeSummaryMaxFine, computeIndictmentMaxFine,
      summaryBaseFineCents, indictmentBaseFineCents,
      summaryDailyFineCents, indictmentDailyFineCents]
    omega
  · decide

theorem offence_iff_positive_exposure (inp : S103AuthInput) :
    (evalS103Auth inp).offenceCommitted = true ↔
      0 < (evalS103Auth inp).indictmentMaxFineCents ∧
        0 < (evalS103Auth inp).summaryMaxFineCents := by
  cases hPub : inp.intendedPublicInHk <;>
    cases hEx : inp.exemptionBasis <;>
    cases hProd : inp.productType <;>
    simp [evalS103Auth, isPiOrOutsideHkEligible, isIntermediaryS1032aEligible,
      computeIndictmentMaxFine, computeSummaryMaxFine,
      indictmentBaseFineCents, summaryBaseFineCents, hPub, hEx, hProd] <;>
    exact ⟨by omega, by omega⟩

/-! ## Strict CLI Input Parsing & Auto-Registered `cliCommands` -/

private def hasWhitespaceChar (s : String) : Bool :=
  s.toList.any (fun c => c.isWhitespace || c.val.toNat == 0xA0)

def maxIntBound : Nat := 1000000000000000

private def parseStrictNat (label s : String) : Except String Nat :=
  if s.isEmpty then
    .error s!"Empty integer for {label}"
  else if hasWhitespaceChar s then
    .error s!"Whitespace not allowed in {label}: {s}"
  else if s.startsWith "0" && s.length > 1 then
    .error s!"Leading zero not allowed in {label}: {s}"
  else if !s.toList.all Char.isDigit then
    .error s!"Invalid unsigned integer for {label}: {s}"
  else
    match String.toNat? s with
    | some n =>
      if maxIntBound < n then
        .error s!"Integer out of range (0..{maxIntBound}) for {label}: {s}"
      else
        .ok n
    | none => .error s!"Failed to parse integer for {label}: {s}"

private def parseBoolStrict (label s : String) : Except String Bool :=
  if hasWhitespaceChar s then
    .error s!"Whitespace not allowed in {label}: {s}"
  else
    match s with
    | "true" => .ok true
    | "false" => .ok false
    | _ => .error s!"Invalid boolean for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  if hasWhitespaceChar s then
    .error s!"Whitespace not allowed in {label}: {s}"
  else
    match parseISO s with
    | some d => .ok d
    | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

def renderOffersProspectusJson (r : OffersProspectusResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr s103RuleId),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr (s103LeanTheorems.map jStr)),
    ("evaluation_mode", jStr r.evaluationMode.toSlug),
    ("assessment_date", jStr r.assessmentDate.toISO),
    ("offer_date", jOptStr (r.offerDate?.map YMD.toISO)),
    ("product_type", jOptStr (r.productType?.map ProductType.toSlug)),
    ("exemption_basis", jOptStr (r.exemptionBasis?.map ExemptionBasis.toSlug)),
    ("conviction_track", jOptStr (r.convictionTrack?.map ConvictionTrack.toSlug)),
    ("sch17_regime_active", jOptBool r.sch17RegimeActive?),
    ("s103_triggered", jBool r.s103Triggered),
    ("s103_exempt_or_authorized", jBool r.s103ExemptOrAuthorized),
    ("s103_2_ga_bridge_applies", jBool r.s1032gaBridgeApplies),
    ("prospectus_exempt", jBool r.prospectusExempt),
    ("matched_sch17_harbours", jArr (r.matchedSch17Harbours.map jStr)),
    ("aggregated_non_pi_offerees_12m", jOptNat r.aggregatedNonPiOfferees12m?),
    ("aggregated_consideration_12m_cents", jOptNat r.aggregatedConsideration12mCents?),
    ("eighteenth_sch_warning_satisfied", jOptBool r.eighteenthSchWarningSatisfied?),
    ("offence_committed", jBool r.offenceCommitted),
    ("outcome_code", jStr r.outcomeCode),
    ("continuing_offence_days", jNat r.continuingOffenceDays),
    ("indictment_base_fine_cents", jNat r.indictmentBaseFineCents),
    ("indictment_daily_fine_cents", jNat r.indictmentDailyFineCents),
    ("indictment_max_fine_cents", jNat r.indictmentMaxFineCents),
    ("indictment_max_imprisonment_months", jNat r.indictmentMaxImprisonmentMonths),
    ("summary_base_fine_cents", jNat r.summaryBaseFineCents),
    ("summary_daily_fine_cents", jNat r.summaryDailyFineCents),
    ("summary_max_fine_cents", jNat r.summaryMaxFineCents),
    ("summary_max_imprisonment_months", jNat r.summaryMaxImprisonmentMonths),
    ("selected_max_fine_cents", jOptNat r.selectedMaxFineCents?),
    ("selected_max_imprisonment_months", jOptNat r.selectedMaxImprisonmentMonths?),
    ("statutory_refs", jArr (r.statutoryRefs.map jStr)),
    ("scope_note", jStr r.scopeNote)
  ]

private def validateAssessmentDate (d : YMD) : Except String Unit :=
  if d.toKey < s103CommencementDate.toKey then
    .error s!"assessment_date {d.toISO} predates Cap. 571 s.103 commencement ({s103CommencementDate.toISO})"
  else
    .ok ()

/--
  CLI handler for `hk-rules cap571-s103-prospectus <mode> ...`:
  - `s103_authorization_check <assessment_date> <product_type> <exemption_basis> <intended_public_in_hk> <continuing_offence_days>`
  - `sch17_safe_harbour_check <assessment_date> <offer_date> <product_type> <prior_offerees> <current_non_pi_offerees> <all_pi> <min_denom_cents> <prior_consid_cents> <current_consid_cents> <has_warning> <continuing_offence_days>`
  - `penalty_ceiling_calc <assessment_date> <conviction_track> <continuing_offence_days>`
-/
def runCap571S103Cli (args : List String) : IO UInt32 := do
  let res : Except String String :=
    match args with
    | ["s103_authorization_check", dtStr, prodStr, exStr, pubStr, daysStr] => do
      let dt ← parseIsoStrict "assessment_date" dtStr
      validateAssessmentDate dt
      let prod ←
        match parseProductType prodStr with
        | some p => .ok p
        | none => .error s!"Unsupported product_type: {prodStr}"
      if prod == .structuredProduct && dt.toKey < structuredProductsCommencementDate.toKey then
        .error "product_type='structured_product' requires assessment_date >= 2011-05-13 (Structured Products Amendment Ordinance 2011 commencement)."
      else
        let ex ←
          match parseExemptionBasis exStr with
          | some e => .ok e
          | none => .error s!"Unsupported exemption_basis: {exStr}"
        let pub ← parseBoolStrict "intended_public_in_hk" pubStr
        let days ← parseStrictNat "continuing_offence_days" daysStr
        .ok (renderOffersProspectusJson (evalS103Auth {
          assessmentDate := dt
          productType := prod
          exemptionBasis := ex
          intendedPublicInHk := pub
          continuingOffenceDays := days
        }))
    | ["sch17_safe_harbour_check", dtStr, offDtStr, prodStr, pOffStr, cOffStr, allPiStr,
       minDenStr, pConStr, cConStr, warnStr, daysStr] => do
      let dt ← parseIsoStrict "assessment_date" dtStr
      validateAssessmentDate dt
      let offDt ← parseIsoStrict "offer_date" offDtStr
      if offDt.toKey < s103CommencementDate.toKey then
        .error s!"offer_date {offDt.toISO} predates Cap. 571 s.103 commencement ({s103CommencementDate.toISO})"
      else if offDt.toKey > dt.toKey then
        .error s!"offer_date {offDt.toISO} must not be later than assessment_date {dt.toISO}"
      else
        let prod ←
          match parseProductType prodStr with
          | some p => .ok p
          | none => .error s!"Unsupported product_type: {prodStr}"
        if prod == .structuredProduct && offDt.toKey < structuredProductsCommencementDate.toKey then
          .error "product_type='structured_product' requires offer_date >= 2011-05-13 (Structured Products Amendment Ordinance 2011 commencement)."
        else
          let pOff ← parseStrictNat "prior_12m_same_class_offerees" pOffStr
          let cOff ← parseStrictNat "current_non_pi_offerees" cOffStr
          let allPi ← parseBoolStrict "all_offerees_are_pi" allPiStr
          if allPi && cOff > 0 then
            .error "Contradictory inputs: all_offerees_are_pi=true requires current_non_pi_offerees=0"
          else
            let minDen ← parseStrictNat "min_denomination_cents" minDenStr
            let pCon ← parseStrictNat "prior_12m_same_class_consideration_cents" pConStr
            let cCon ← parseStrictNat "current_offer_consideration_cents" cConStr
            let warn ← parseBoolStrict "has_eighteenth_sch_part3_warning" warnStr
            let days ← parseStrictNat "continuing_offence_days" daysStr
            .ok (renderOffersProspectusJson (evalSch17Harbour {
              assessmentDate := dt
              offerDate := offDt
              productType := prod
              prior12mSameClassOfferees := pOff
              currentNonPiOfferees := cOff
              allOffereesArePi := allPi
              minDenominationCents := minDen
              prior12mSameClassConsiderationCents := pCon
              currentOfferConsiderationCents := cCon
              hasEighteenthSchPart3Warning := warn
              continuingOffenceDays := days
            }))
    | ["penalty_ceiling_calc", dtStr, trackStr, daysStr] => do
      let dt ← parseIsoStrict "assessment_date" dtStr
      validateAssessmentDate dt
      let track ←
        match parseConvictionTrack trackStr with
        | some t => .ok t
        | none => .error s!"Unsupported conviction_track: {trackStr}"
      let days ← parseStrictNat "continuing_offence_days" daysStr
      .ok (renderOffersProspectusJson (evalPenaltyCalc {
        assessmentDate := dt
        convictionTrack := track
        continuingOffenceDays := days
      }))
    | _ =>
      .error "Usage: hk-rules cap571-s103-prospectus <mode> <args...>"
  match res with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap571-s103-prospectus", runCap571S103Cli)
]

end HKRules.Rules.SFC.Cap571S103Prospectus
