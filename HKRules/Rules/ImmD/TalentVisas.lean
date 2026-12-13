/-
  HKRules.Rules.ImmD.TalentVisas
  Immigration Department (ImmD) deterministic eligibility evaluators:
  - Quality Migrant Admission Scheme (QMAS) enhanced 12-criterion General Points Test (6-of-12 gate)
  - Top Talent Pass Scheme (TTPS) Categories A, B, and C
-/

import HKRules.Kernel.Money

namespace HKRules.Rules.ImmD.TalentVisas

open HKRules.Kernel.Money

structure QmasCriteria12 where
  c1_age18To50 : Bool
  c2_eligibleTopUniversityMasterOrDoctor : Bool
  c3_eligibleTopUniversityStemFocus : Bool
  c4_twoLanguagesProficientWrittenAndSpoken : Bool
  c5_englishProficientWrittenAndSpoken : Bool
  c6_fiveYearsGraduateExperience : Bool
  c7_threeYearsMncOrListedExperience : Bool
  c8_threeYearsDesignatedSectorTechFinanceTrade : Bool
  c9_twoYearsInternationalExperience : Bool
  c10_annualIncomeAtLeast1MHKD : Bool
  c11_ownsBusinessProfitAtLeast5MHKD : Bool
  c12_ownsListedCompany : Bool
  deriving Repr, DecidableEq

private def b2n (b : Bool) : Nat :=
  if b then 1 else 0

private theorem b2n_le_one (b : Bool) : b2n b ≤ 1 := by
  cases b <;> decide

def QmasCriteria12.metCount (q : QmasCriteria12) : Nat :=
  b2n q.c1_age18To50 +
  b2n q.c2_eligibleTopUniversityMasterOrDoctor +
  b2n q.c3_eligibleTopUniversityStemFocus +
  b2n q.c4_twoLanguagesProficientWrittenAndSpoken +
  b2n q.c5_englishProficientWrittenAndSpoken +
  b2n q.c6_fiveYearsGraduateExperience +
  b2n q.c7_threeYearsMncOrListedExperience +
  b2n q.c8_threeYearsDesignatedSectorTechFinanceTrade +
  b2n q.c9_twoYearsInternationalExperience +
  b2n q.c10_annualIncomeAtLeast1MHKD +
  b2n q.c11_ownsBusinessProfitAtLeast5MHKD +
  b2n q.c12_ownsListedCompany

def evalQmasEligible (isAgeAtLeast18 hasBachelorOrAbove noAdverseRecord canSelfSupport : Bool)
    (q : QmasCriteria12) : Bool × Nat :=
  let prereqs := isAgeAtLeast18 && hasBachelorOrAbove && noAdverseRecord && canSelfSupport
  let score := q.metCount
  (prereqs && decide (score ≥ 6), score)

inductive TtpsOutcome where
  | categoryA_36Months
  | categoryB_24Months
  | categoryC_24MonthsQuotaSubject
  | ineligible
  deriving Repr, DecidableEq

def evalTtps (annualIncomeCents : Cents) (hasEligibleUniBachelor : Bool)
    (graduatedWithin5Years : Bool) (workExpYears : Nat) : TtpsOutcome :=
  if annualIncomeCents ≥ 250000000 then
    .categoryA_36Months
  else if hasEligibleUniBachelor && workExpYears ≥ 3 then
    .categoryB_24Months
  else if hasEligibleUniBachelor && graduatedWithin5Years then
    .categoryC_24MonthsQuotaSubject
  else
    .ineligible

theorem qmas_score_bounded (q : QmasCriteria12) :
    q.metCount ≤ 12 := by
  unfold QmasCriteria12.metCount
  have h1 := b2n_le_one q.c1_age18To50
  have h2 := b2n_le_one q.c2_eligibleTopUniversityMasterOrDoctor
  have h3 := b2n_le_one q.c3_eligibleTopUniversityStemFocus
  have h4 := b2n_le_one q.c4_twoLanguagesProficientWrittenAndSpoken
  have h5 := b2n_le_one q.c5_englishProficientWrittenAndSpoken
  have h6 := b2n_le_one q.c6_fiveYearsGraduateExperience
  have h7 := b2n_le_one q.c7_threeYearsMncOrListedExperience
  have h8 := b2n_le_one q.c8_threeYearsDesignatedSectorTechFinanceTrade
  have h9 := b2n_le_one q.c9_twoYearsInternationalExperience
  have h10 := b2n_le_one q.c10_annualIncomeAtLeast1MHKD
  have h11 := b2n_le_one q.c11_ownsBusinessProfitAtLeast5MHKD
  have h12 := b2n_le_one q.c12_ownsListedCompany
  omega

theorem ttps_catA_grants_36m_without_degree (inc : Cents) (h : inc ≥ 250000000) :
    evalTtps inc false false 0 = .categoryA_36Months := by
  unfold evalTtps
  simp [h]

end HKRules.Rules.ImmD.TalentVisas
