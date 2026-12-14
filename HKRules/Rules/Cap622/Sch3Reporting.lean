/-
  HKRules.Rules.Cap622.Sch3Reporting
  Clean-room formalization of Companies Ordinance (Cap. 622) ss. 359-366A & Schedule 3
  reporting-exemption eligibility gates:
  - Small Private 2-of-3 (HK$100M revenue pro-rated to 12m, HK$100M assets, 100 employees)
  - Eligible Private s.360 2-of-3 (HK$200M / HK$200M / 100 + >= 75% voting rights & 0 objection)
  - Standalone Private s.359(1)(b) 100% written member agreement (blocked for corporate groups)
  - Small Guarantee (HK$25M revenue pro-rated to 12m)
  - s.359(4) banking / SFC-licensed / insurer / deposit-taking exclusions
  - Two-consecutive-financial-year entry and one-year grace retention state machine (ss. 361-366)
-/

import HKRules.Kernel.Money

namespace HKRules.Rules.Cap622.Sch3Reporting

open HKRules.Kernel.Money

def smallPrivateRevMaxCents : Cents := hkd 100000000
def smallPrivateAssetsMaxCents : Cents := hkd 100000000
def smallPrivateEmployeesMax : Nat := 100
def eligiblePrivateRevMaxCents : Cents := hkd 200000000
def eligiblePrivateAssetsMaxCents : Cents := hkd 200000000
def eligiblePrivateEmployeesMax : Nat := 100
def eligibleMinVotingBps : Nat := 7500
def smallGuaranteeRevMaxCents : Cents := hkd 25000000
def standardFyMonths : Nat := 12

inductive Sch3EntityType where
  | privateCo
  | guaranteeCo
  | publicOrOther
  deriving Repr, DecidableEq

def Sch3EntityType.toSlug : Sch3EntityType → String
  | .privateCo => "private"
  | .guaranteeCo => "guarantee"
  | .publicOrOther => "public_or_other"

inductive PriorQualRoute where
  | none
  | smallPrivate
  | eligiblePrivate
  | smallGuarantee
  | unanimousS359_1_b
  deriving Repr, DecidableEq

def priorRouteQualifiesSmall : PriorQualRoute → Bool
  | .smallPrivate => true
  | _ => false

def priorRouteQualifiesEligible : PriorQualRoute → Bool
  | .eligiblePrivate => true
  | _ => false

def priorRouteQualifiesGuarantee : PriorQualRoute → Bool
  | .smallGuarantee => true
  | _ => false

def twoYearSizeGate (isFirstYear qualifiedPrior priorMet currMet : Bool) : Bool × String :=
  if isFirstYear then
    (currMet, if currMet then "first_year_pass" else "first_year_fail")
  else if qualifiedPrior then
    if currMet then
      (true, "continuing_size_met")
    else if priorMet then
      (true, "retained_under_one_year_grace")
    else
      (false, "exited_after_two_consecutive_failures")
  else if currMet && priorMet then
    (true, "entered_after_two_consecutive_passes")
  else if currMet && (!priorMet) then
    (false, "blocked_pending_second_consecutive_qualifying_year")
  else
    (false, "size_not_met")

def b2n (b : Bool) : Nat := if b then 1 else 0

def smallPassedCount (revCents astCents emp months : Nat) : Nat :=
  b2n (decide (revCents * standardFyMonths ≤ smallPrivateRevMaxCents * months)) +
    b2n (decide (astCents ≤ smallPrivateAssetsMaxCents)) +
    b2n (decide (emp ≤ smallPrivateEmployeesMax))

def eligiblePassedCount (revCents astCents emp months : Nat) : Nat :=
  b2n (decide (revCents * standardFyMonths ≤ eligiblePrivateRevMaxCents * months)) +
    b2n (decide (astCents ≤ eligiblePrivateAssetsMaxCents)) +
    b2n (decide (emp ≤ eligiblePrivateEmployeesMax))

structure Sch3Input where
  entityType : Sch3EntityType
  annualRevenueCents : Cents
  totalAssetsCents : Cents := 0
  averageEmployees : Nat := 0
  accountingPeriodMonths : Nat := 12
  isGroup : Bool := false
  isMemberOfCorporateGroup : Bool := false
  isIneligibleRegulatedEntity : Bool := false
  memberApprovalVotingBps : Nat := 0
  anyMemberVotedAgainstOrObjected : Bool := false
  unanimousWrittenMemberAgreement : Bool := false
  isFirstFinancialYear : Bool := true
  priorYearQualificationRoute : PriorQualRoute := .none
  priorYearSizeMetSmall : Bool := false
  priorYearSizeMetEligible : Bool := false
  deriving Repr, DecidableEq

structure Sch3Result where
  eligible : Bool
  qualificationRoute : String
  memberApprovalRequired : Bool
  revenueProratedTo12m : Bool
  small2of3CriteriaPassed : Nat
  eligible2of3CriteriaPassed : Nat
  rev100mOk : Bool
  ast100mOk : Bool
  emp100mOk : Bool
  rev200mOk : Bool
  ast200mOk : Bool
  s360VoteOk : Bool
  twoYearTransitionState : String
  deriving Repr, DecidableEq

def evalCap622Sch3 (inp : Sch3Input) : Sch3Result :=
  let months := inp.accountingPeriodMonths
  let prorated := decide (months != standardFyMonths)
  let inCorpGroup := inp.isGroup || inp.isMemberOfCorporateGroup
  let priorElig := inp.priorYearSizeMetSmall || inp.priorYearSizeMetEligible
  if inp.isIneligibleRegulatedEntity || inp.entityType == .publicOrOther then
    {
      eligible := false
      qualificationRoute := "disqualified"
      memberApprovalRequired := false
      revenueProratedTo12m := prorated
      small2of3CriteriaPassed := 0
      eligible2of3CriteriaPassed := 0
      rev100mOk := false
      ast100mOk := false
      emp100mOk := false
      rev200mOk := false
      ast200mOk := false
      s360VoteOk := false
      twoYearTransitionState := "disqualified"
    }
  else
    match inp.entityType with
    | .publicOrOther =>
      {
        eligible := false
        qualificationRoute := "disqualified"
        memberApprovalRequired := false
        revenueProratedTo12m := prorated
        small2of3CriteriaPassed := 0
        eligible2of3CriteriaPassed := 0
        rev100mOk := false
        ast100mOk := false
        emp100mOk := false
        rev200mOk := false
        ast200mOk := false
        s360VoteOk := false
        twoYearTransitionState := "disqualified"
      }
    | .guaranteeCo =>
      let currGuarOk := decide (inp.annualRevenueCents * standardFyMonths ≤ smallGuaranteeRevMaxCents * months)
      let (gateOk, transState) :=
        twoYearSizeGate inp.isFirstFinancialYear (priorRouteQualifiesGuarantee inp.priorYearQualificationRoute) inp.priorYearSizeMetSmall currGuarOk
      let route :=
        if gateOk && inp.isGroup then "small_guarantee_group"
        else if gateOk then "small_guarantee_company"
        else "disqualified"
      {
        eligible := gateOk
        qualificationRoute := route
        memberApprovalRequired := false
        revenueProratedTo12m := prorated
        small2of3CriteriaPassed := 0
        eligible2of3CriteriaPassed := 0
        rev100mOk := currGuarOk
        ast100mOk := true
        emp100mOk := true
        rev200mOk := currGuarOk
        ast200mOk := true
        s360VoteOk := false
        twoYearTransitionState := transState
      }
    | .privateCo =>
      let rev100Ok := decide (inp.annualRevenueCents * standardFyMonths ≤ smallPrivateRevMaxCents * months)
      let ast100Ok := decide (inp.totalAssetsCents ≤ smallPrivateAssetsMaxCents)
      let emp100Ok := decide (inp.averageEmployees ≤ smallPrivateEmployeesMax)
      let sCount := smallPassedCount inp.annualRevenueCents inp.totalAssetsCents inp.averageEmployees months
      let currSmallOk := decide (sCount ≥ 2)
      let rev200Ok := decide (inp.annualRevenueCents * standardFyMonths ≤ eligiblePrivateRevMaxCents * months)
      let ast200Ok := decide (inp.totalAssetsCents ≤ eligiblePrivateAssetsMaxCents)
      let eCount := eligiblePassedCount inp.annualRevenueCents inp.totalAssetsCents inp.averageEmployees months
      let currEligOk := decide (eCount ≥ 2)
      let (smallGateOk, smallTrans) :=
        twoYearSizeGate inp.isFirstFinancialYear (priorRouteQualifiesSmall inp.priorYearQualificationRoute) inp.priorYearSizeMetSmall currSmallOk
      let (eligGateOk, eligTrans) :=
        twoYearSizeGate inp.isFirstFinancialYear (priorRouteQualifiesEligible inp.priorYearQualificationRoute) priorElig currEligOk
      let s360Ok := decide (inp.memberApprovalVotingBps ≥ eligibleMinVotingBps) && (!inp.anyMemberVotedAgainstOrObjected)
      let s359_1_bOk := inp.unanimousWrittenMemberAgreement && (!inCorpGroup)
      if smallGateOk then
        {
          eligible := true
          qualificationRoute := if inp.isGroup then "small_private_group" else "small_private_company"
          memberApprovalRequired := false
          revenueProratedTo12m := prorated
          small2of3CriteriaPassed := sCount
          eligible2of3CriteriaPassed := eCount
          rev100mOk := rev100Ok
          ast100mOk := ast100Ok
          emp100mOk := emp100Ok
          rev200mOk := rev200Ok
          ast200mOk := ast200Ok
          s360VoteOk := s360Ok
          twoYearTransitionState := smallTrans
        }
      else if eligGateOk && s360Ok then
        {
          eligible := true
          qualificationRoute := if inp.isGroup then "eligible_private_group_s360" else "eligible_private_company_s360"
          memberApprovalRequired := true
          revenueProratedTo12m := prorated
          small2of3CriteriaPassed := sCount
          eligible2of3CriteriaPassed := eCount
          rev100mOk := rev100Ok
          ast100mOk := ast100Ok
          emp100mOk := emp100Ok
          rev200mOk := rev200Ok
          ast200mOk := ast200Ok
          s360VoteOk := s360Ok
          twoYearTransitionState := eligTrans
        }
      else if s359_1_bOk then
        {
          eligible := true
          qualificationRoute := "standalone_private_unanimous_s359_1_b"
          memberApprovalRequired := true
          revenueProratedTo12m := prorated
          small2of3CriteriaPassed := sCount
          eligible2of3CriteriaPassed := eCount
          rev100mOk := rev100Ok
          ast100mOk := ast100Ok
          emp100mOk := emp100Ok
          rev200mOk := rev200Ok
          ast200mOk := ast200Ok
          s360VoteOk := s360Ok
          twoYearTransitionState := "annual_unanimous_written_agreement"
        }
      else
        {
          eligible := false
          qualificationRoute := "disqualified"
          memberApprovalRequired := !smallGateOk
          revenueProratedTo12m := prorated
          small2of3CriteriaPassed := sCount
          eligible2of3CriteriaPassed := eCount
          rev100mOk := rev100Ok
          ast100mOk := ast100Ok
          emp100mOk := emp100Ok
          rev200mOk := rev200Ok
          ast200mOk := ast200Ok
          s360VoteOk := s360Ok
          twoYearTransitionState := if currEligOk && s360Ok then eligTrans else smallTrans
        }

private theorem b2n_le_of_imp (p q : Prop) [Decidable p] [Decidable q] (h : p → q) :
    b2n (decide p) ≤ b2n (decide q) := by
  by_cases hp : p
  · have hq : q := h hp
    simp [b2n, hp, hq]
  · simp [b2n, hp]

/--
  Cap. 622 s.359(4) regulated and public-company exclusion theorem:
  Any banking institution, SFC-licensed corporation, insurer, deposit-taker,
  or public company is ineligible for the reporting exemption regardless of size or member votes.
-/
theorem sch3_regulated_or_public_always_ineligible
    (inp : Sch3Input)
    (hExcl : inp.isIneligibleRegulatedEntity = true ∨ inp.entityType = .publicOrOther) :
    (evalCap622Sch3 inp).eligible = false := by
  unfold evalCap622Sch3
  rcases hExcl with hReg | hPub
  · simp [hReg]
  · simp [hPub]

/--
  Small Private 2-of-3 metric antitonicity theorem:
  Lower or equal revenue, assets, and employee headcount never reduce `smallPassedCount`.
-/
theorem sch3_small_private_antitone_in_metrics
    (rev1 rev2 ast1 ast2 emp1 emp2 months : Nat)
    (hRev : rev1 ≤ rev2)
    (hAst : ast1 ≤ ast2)
    (hEmp : emp1 ≤ emp2) :
    smallPassedCount rev2 ast2 emp2 months ≤ smallPassedCount rev1 ast1 emp1 months := by
  unfold smallPassedCount
  have h1 : b2n (decide (rev2 * standardFyMonths ≤ smallPrivateRevMaxCents * months)) ≤
      b2n (decide (rev1 * standardFyMonths ≤ smallPrivateRevMaxCents * months)) := by
    apply b2n_le_of_imp
    intro h2
    exact Nat.le_trans (Nat.mul_le_mul_right standardFyMonths hRev) h2
  have h2 : b2n (decide (ast2 ≤ smallPrivateAssetsMaxCents)) ≤
      b2n (decide (ast1 ≤ smallPrivateAssetsMaxCents)) := by
    apply b2n_le_of_imp
    intro h2
    exact Nat.le_trans hAst h2
  have h3 : b2n (decide (emp2 ≤ smallPrivateEmployeesMax)) ≤
      b2n (decide (emp1 ≤ smallPrivateEmployeesMax)) := by
    apply b2n_le_of_imp
    intro h2
    exact Nat.le_trans hEmp h2
  exact Nat.add_le_add (Nat.add_le_add h1 h2) h3

/--
  Small Private (`HK$100M`) implies Eligible Private (`HK$200M`) size-test dominance theorem:
  For any financial metrics and accounting period length, `smallPassedCount ≤ eligiblePassedCount`.
-/
theorem sch3_small_size_implies_eligible_size
    (rev ast emp months : Nat) :
    smallPassedCount rev ast emp months ≤ eligiblePassedCount rev ast emp months := by
  unfold smallPassedCount eligiblePassedCount
  have hCapRev : smallPrivateRevMaxCents ≤ eligiblePrivateRevMaxCents := by
    simp [smallPrivateRevMaxCents, eligiblePrivateRevMaxCents, hkd]
  have hCapAst : smallPrivateAssetsMaxCents ≤ eligiblePrivateAssetsMaxCents := by
    simp [smallPrivateAssetsMaxCents, eligiblePrivateAssetsMaxCents, hkd]
  have h1 : b2n (decide (rev * standardFyMonths ≤ smallPrivateRevMaxCents * months)) ≤
      b2n (decide (rev * standardFyMonths ≤ eligiblePrivateRevMaxCents * months)) := by
    apply b2n_le_of_imp
    intro hSmall
    exact Nat.le_trans hSmall (Nat.mul_le_mul_right months hCapRev)
  have h2 : b2n (decide (ast ≤ smallPrivateAssetsMaxCents)) ≤
      b2n (decide (ast ≤ eligiblePrivateAssetsMaxCents)) := by
    apply b2n_le_of_imp
    intro hSmall
    exact Nat.le_trans hSmall hCapAst
  have h3 : b2n (decide (emp ≤ smallPrivateEmployeesMax)) ≤
      b2n (decide (emp ≤ eligiblePrivateEmployeesMax)) := by
    unfold smallPrivateEmployeesMax eligiblePrivateEmployeesMax
    exact Nat.le_refl _
  exact Nat.add_le_add (Nat.add_le_add h1 h2) h3

/--
  Cap. 622 s.360 zero-objection veto theorem:
  Even with `100%` (`10000` bps) voting approval in favour, a single member voting against
  or lodging a statutory objection (`anyMemberVotedAgainstOrObjected = true`) forces `s360VoteOk = false`
  and blocks both `eligible_private_company_s360` and `eligible_private_group_s360`.
-/
theorem sch3_s360_single_objection_blocks_eligible_route
    (inp : Sch3Input)
    (hObj : inp.anyMemberVotedAgainstOrObjected = true) :
    let r := evalCap622Sch3 inp
    r.s360VoteOk = false ∧
      r.qualificationRoute ≠ "eligible_private_company_s360" ∧
      r.qualificationRoute ≠ "eligible_private_group_s360" := by
  unfold evalCap622Sch3
  dsimp
  split
  · simp
  · cases inp.entityType
    · dsimp
      simp [hObj]
      split
      · split <;> simp
      · split <;> simp
    · dsimp
      split
      · simp
      · split <;> simp
    · simp

/--
  Cap. 622 s.359(1)(b) corporate-group boundary theorem:
  Unanimous written member agreement cannot qualify a company that is a holding company
  or subsidiary in any corporate group (`isGroup = true ∨ isMemberOfCorporateGroup = true`).
-/
theorem sch3_s359_1_b_blocked_for_group_members
    (inp : Sch3Input)
    (hGrp : inp.isGroup = true ∨ inp.isMemberOfCorporateGroup = true) :
    (evalCap622Sch3 inp).qualificationRoute ≠ "standalone_private_unanimous_s359_1_b" := by
  have hInGrp : (inp.isGroup || inp.isMemberOfCorporateGroup) = true := by
    rcases hGrp with h1 | h2
    · simp [h1]
    · simp [h2]
  unfold evalCap622Sch3
  dsimp
  split
  · simp
  · cases inp.entityType
    · dsimp
      simp [hInGrp]
      split
      · split <;> simp
      · split
        · split <;> simp
        · simp
    · dsimp
      split
      · simp
      · split <;> simp
    · simp

/--
  Cap. 622 ss. 361-366 one-year grace retention theorem:
  A company that qualified in the prior financial year and met the size test in that prior year
  retains size qualification in the current year regardless of a single-year revenue/asset/headcount spike.
-/
theorem sch3_two_year_grace_retains_single_spike_year (currMet : Bool) :
    (twoYearSizeGate false true true currMet).1 = true := by
  cases currMet <;> rfl

/--
  Cap. 622 ss. 361-366 route-specific prior qualification theorem:
  A private company that did not qualify under the Small Private route in the prior year
  cannot enter the Small Private route in year 1 of meeting HK$100M size (`priorYearSizeMetSmall = false`).
-/
theorem sch3_non_small_prior_route_requires_two_consecutive_years
    (route : PriorQualRoute) (currMet : Bool)
    (hNotSmall : route ≠ .smallPrivate) :
    (twoYearSizeGate false (priorRouteQualifiesSmall route) false currMet).1 = false := by
  cases route <;> cases currMet <;> simp_all [priorRouteQualifiesSmall, twoYearSizeGate]

end HKRules.Rules.Cap622.Sch3Reporting
