/-
  HKRules.Rules.IRD.CarriedInterest2026
  Inland Revenue Ordinance (Cap. 112) ss.40AC-40AD and Schedule 16D as amended on
  9 December 2026 (retroactive to 1 April 2025 / Year of Assessment 2025/26):
  - Multi-strategy hedge fund pod / sub-portfolio non-discretionary performance waterfalls
  - Abolition of HKMA certification and hurdle-rate preconditions
  - BEPS 2.0 Pillar Two Global Minimum Tax (GMT) delinking of employee 100% Salaries Tax
    exclusion from the corporate manager's 0% Profits Tax concession election
  - Strict pre-1 April 2025 accrual cutoff and 2-FTE / HK$2,000,000 manager substance gate
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate

namespace HKRules.Rules.IRD.CarriedInterest2026

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate

/-- Enhanced Schedule 16D carried interest retroactive commencement date: 1 April 2025. -/
def cap112CarryReform2026Cutoff : YMD :=
  { year := 2025, month := 4, day := 1 }

/-- Minimum full-time qualified Hong Kong investment management employees under Schedule 16D. -/
def carryMinQualifiedEmployees : Nat := 2

/-- Minimum annual Hong Kong operating expenditure (`HK$2,000,000` = `200,000,000` cents). -/
def carryMinHkOpexCents : Cents := hkd 2000000

inductive WaterfallScope where
  | pod
  | wholeFund
  deriving Repr, DecidableEq

structure Carry2026Input where
  isQualifyingFund : Bool := true
  isQualifyingPayer : Bool := true
  waterfallScope : WaterfallScope := .pod
  targetPodProfitCents : Int
  otherPodsNetCents : Int := 0
  hasNonDiscretionarySpecifiedRight : Bool := true
  hasSignificantNonAccrualRisk : Bool := true
  isAttributableToCapitalOrMgmtFeePool : Bool := false
  accrualDate : YMD
  managerIsQualifyingPerson : Bool := true
  managerHkQualifiedEmployees : Nat
  managerHkOpexCents : Cents
  managerClaimsProfitsTaxConcession : Bool := true
  employeePerformsHkImServices : Bool := true
  paidViaEmployeeOwnedEntity : Bool := false
  managerCarryAllocationCents : Cents
  employeeCarryAllocationCents : Cents
  deriving Repr, DecidableEq

structure Carry2026Result where
  eligibleCarriedInterest : Bool
  relevantReferenceProfitCents : Int
  umbrellaFundNetProfitCents : Int
  managerSubstancePassed : Bool
  employeeQualifiesForSalariesConcession : Bool
  managerProfitsTaxExemptCents : Cents
  managerTaxableCarryCents : Cents
  employeeSalariesTaxExcludedCents : Cents
  employeeTaxableSalariesCents : Cents
  disqualificationReason : Option String
  deriving Repr, DecidableEq

/-- Reference portfolio profit governing the performance right (pod vs. whole-fund waterfall). -/
def relevantReferenceProfitCents (scope : WaterfallScope) (targetPod otherPods : Int) : Int :=
  match scope with
  | .pod => targetPod
  | .wholeFund => targetPod + otherPods

/-- Schedule 16D average substantial activities test (`>= 2` FTEs and `>= HK$2,000,000` HK OPEX). -/
def evalManagerSubstancePassed (employees : Nat) (opexCents : Cents) : Bool :=
  decide (employees ≥ carryMinQualifiedEmployees) && decide (opexCents ≥ carryMinHkOpexCents)

/-- Priority-ordered statutory Schedule 16D disqualification check (`none` iff eligible). -/
def evalCarryDisqualification (inp : Carry2026Input) : Option String :=
  let refProfit := relevantReferenceProfitCents inp.waterfallScope inp.targetPodProfitCents inp.otherPodsNetCents
  let subOk := evalManagerSubstancePassed inp.managerHkQualifiedEmployees inp.managerHkOpexCents
  if !(YMD.le cap112CarryReform2026Cutoff inp.accrualDate) then
    some "accrued_before_2025_04_01"
  else if !inp.isQualifyingFund then
    some "not_a_qualifying_fund_or_prop_trading"
  else if !inp.isQualifyingPayer then
    some "not_a_qualifying_payer"
  else if inp.isAttributableToCapitalOrMgmtFeePool then
    some "attributable_to_capital_or_mgmt_fee_pool"
  else if !inp.hasNonDiscretionarySpecifiedRight then
    some "missing_non_discretionary_specified_right"
  else if !inp.hasSignificantNonAccrualRisk then
    some "missing_significant_non_accrual_risk"
  else if decide (refProfit ≤ 0) then
    some "non_positive_reference_portfolio_profit"
  else if !inp.managerIsQualifyingPerson then
    some "not_a_qualifying_person_manager"
  else if !subOk then
    some "manager_substance_shortfall"
  else
    none

/-- Evaluate 2026 Cap. 112 Schedule 16D carried interest Profits Tax and Salaries Tax treatment. -/
def evalCarriedInterest2026 (inp : Carry2026Input) : Carry2026Result :=
  let refProfit := relevantReferenceProfitCents inp.waterfallScope inp.targetPodProfitCents inp.otherPodsNetCents
  let umbrellaNet := inp.targetPodProfitCents + inp.otherPodsNetCents
  let subOk := evalManagerSubstancePassed inp.managerHkQualifiedEmployees inp.managerHkOpexCents
  let reason := evalCarryDisqualification inp
  let elig := reason.isNone
  let mgrExempt :=
    if elig && inp.managerClaimsProfitsTaxConcession then
      inp.managerCarryAllocationCents
    else
      0
  let mgrTaxable := inp.managerCarryAllocationCents - mgrExempt
  let empQual := elig && inp.employeePerformsHkImServices
  let empExcl :=
    if empQual then
      inp.employeeCarryAllocationCents
    else
      0
  let empTaxable := inp.employeeCarryAllocationCents - empExcl
  {
    eligibleCarriedInterest := elig
    relevantReferenceProfitCents := refProfit
    umbrellaFundNetProfitCents := umbrellaNet
    managerSubstancePassed := subOk
    employeeQualifiesForSalariesConcession := empQual
    managerProfitsTaxExemptCents := mgrExempt
    managerTaxableCarryCents := mgrTaxable
    employeeSalariesTaxExcludedCents := empExcl
    employeeTaxableSalariesCents := empTaxable
    disqualificationReason := reason
  }

/--
  9 Dec 2026 CSA pod waterfall non-tainting theorem:
  Under a pod-scoped (`waterfallScope = .pod`) non-discretionary performance waterfall,
  varying sibling pods' net P&L (`otherPodsNetCents`)—including arbitrarily deep aggregate
  umbrella-fund losses—leaves eligibility, disqualification status, manager 0% Profits Tax
  exemption, and employee 100% Salaries Tax exclusion strictly invariant.
-/
theorem pod_carry_non_tainting
    (inp : Carry2026Input) (hPod : inp.waterfallScope = .pod) (siblingNet1 siblingNet2 : Int) :
    let r1 := evalCarriedInterest2026 { inp with otherPodsNetCents := siblingNet1 }
    let r2 := evalCarriedInterest2026 { inp with otherPodsNetCents := siblingNet2 }
    r1.eligibleCarriedInterest = r2.eligibleCarriedInterest ∧
      r1.relevantReferenceProfitCents = r2.relevantReferenceProfitCents ∧
      r1.disqualificationReason = r2.disqualificationReason ∧
      r1.managerProfitsTaxExemptCents = r2.managerProfitsTaxExemptCents ∧
      r1.employeeSalariesTaxExcludedCents = r2.employeeSalariesTaxExcludedCents := by
  have hRef1 : relevantReferenceProfitCents inp.waterfallScope inp.targetPodProfitCents siblingNet1 = inp.targetPodProfitCents := by
    rw [hPod]; rfl
  have hRef2 : relevantReferenceProfitCents inp.waterfallScope inp.targetPodProfitCents siblingNet2 = inp.targetPodProfitCents := by
    rw [hPod]; rfl
  have hDisq :
      evalCarryDisqualification { inp with otherPodsNetCents := siblingNet1 } =
        evalCarryDisqualification { inp with otherPodsNetCents := siblingNet2 } := by
    unfold evalCarryDisqualification
    dsimp
    rw [hRef1, hRef2]
  dsimp [evalCarriedInterest2026]
  rw [hRef1, hRef2, hDisq]
  exact ⟨rfl, rfl, rfl, rfl, rfl⟩

/--
  BEPS 2.0 Pillar Two Global Minimum Tax (GMT) employee Salaries Tax delinking theorem:
  Whether the qualifying corporate manager elects (`true`) or foregoes (`false`) the 0%
  Profits Tax concession, the employee's Schedule 16D eligibility and 100% Salaries Tax
  exclusion remain identical.
-/
theorem gmt_employee_salaries_delinked (inp : Carry2026Input) :
    let rClaim := evalCarriedInterest2026 { inp with managerClaimsProfitsTaxConcession := true }
    let rSkip := evalCarriedInterest2026 { inp with managerClaimsProfitsTaxConcession := false }
    rSkip.eligibleCarriedInterest = rClaim.eligibleCarriedInterest ∧
      rSkip.employeeQualifiesForSalariesConcession = rClaim.employeeQualifiesForSalariesConcession ∧
      rSkip.employeeSalariesTaxExcludedCents = rClaim.employeeSalariesTaxExcludedCents ∧
      rSkip.employeeTaxableSalariesCents = rClaim.employeeTaxableSalariesCents := by
  exact ⟨rfl, rfl, rfl, rfl⟩

/--
  Retroactive transitional boundary theorem:
  Carried interest accrued strictly before `2025-04-01` receives zero enhanced Schedule 16D
  Profits Tax exemption and zero Salaries Tax exclusion.
-/
theorem pre_april_2025_accrual_zero
    (inp : Carry2026Input)
    (hPre : YMD.le cap112CarryReform2026Cutoff inp.accrualDate = false) :
    let r := evalCarriedInterest2026 inp
    r.eligibleCarriedInterest = false ∧
      r.disqualificationReason = some "accrued_before_2025_04_01" ∧
      r.managerProfitsTaxExemptCents = 0 ∧
      r.employeeSalariesTaxExcludedCents = 0 := by
  unfold evalCarriedInterest2026 evalCarryDisqualification
  simp [hPre]

/--
  Exact cent conservation across exempt/excluded and taxable carry allocations
  for both the corporate manager and the investment management employee.
-/
theorem carry_allocation_conservation (inp : Carry2026Input) :
    let r := evalCarriedInterest2026 inp
    r.managerProfitsTaxExemptCents + r.managerTaxableCarryCents = inp.managerCarryAllocationCents ∧
      r.employeeSalariesTaxExcludedCents + r.employeeTaxableSalariesCents = inp.employeeCarryAllocationCents := by
  unfold evalCarriedInterest2026 Cents
  dsimp
  cases (evalCarryDisqualification inp).isNone <;>
    cases inp.managerClaimsProfitsTaxConcession <;>
    cases inp.employeePerformsHkImServices <;>
    simp

/--
  Employee-owned carry vehicle equivalence theorem:
  Routing an eligible carry distribution through an entity wholly owned by qualifying
  employees (`paidViaEmployeeOwnedEntity = true`) preserves 100% Salaries Tax exclusion.
-/
theorem employee_holdco_preserves_salaries_exclusion (inp : Carry2026Input) :
    (evalCarriedInterest2026 { inp with paidViaEmployeeOwnedEntity := true }).employeeSalariesTaxExcludedCents =
      (evalCarriedInterest2026 { inp with paidViaEmployeeOwnedEntity := false }).employeeSalariesTaxExcludedCents := by
  rfl

end HKRules.Rules.IRD.CarriedInterest2026
