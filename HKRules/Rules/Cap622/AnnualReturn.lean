/-
  HKRules.Rules.Cap622.AnnualReturn
  Companies Ordinance (Cap. 622 s.662) and Companies (Fees) Regulation (Cap. 622K)
  Form NAR1 Annual Return escalating registration fee tiers and Saturday vs. Public Holiday rollover rules.
-/

import HKRules.Kernel.Money

namespace HKRules.Rules.Cap622.AnnualReturn

open HKRules.Kernel.Money

inductive CompanyCategory where
  | privateWithShareCapital
  | companyLimitedByGuarantee
  | publicWithShareCapital
  deriving Repr, DecidableEq

/-- Delivery delay tier relative to the company's return date (`@`, `#`, or `*`). -/
inductive DeliveryBand where
  | within42Days
  | over42DaysTo3Months
  | over3MonthsTo6Months
  | over6MonthsTo9Months
  | over9Months
  deriving Repr, DecidableEq

def DeliveryBand.rank : DeliveryBand → Nat
  | .within42Days => 0
  | .over42DaysTo3Months => 1
  | .over3MonthsTo6Months => 2
  | .over6MonthsTo9Months => 3
  | .over9Months => 4

/-- Exact Cap. 622K Form NAR1 annual registration fee in cents. -/
def evalNar1FeeCents (cat : CompanyCategory) (band : DeliveryBand) : Cents :=
  match cat with
  | .privateWithShareCapital | .companyLimitedByGuarantee =>
    match band with
    | .within42Days => hkd 105
    | .over42DaysTo3Months => hkd 870
    | .over3MonthsTo6Months => hkd 1740
    | .over6MonthsTo9Months => hkd 2610
    | .over9Months => hkd 3480
  | .publicWithShareCapital =>
    match band with
    | .within42Days => hkd 140
    | .over42DaysTo3Months => hkd 1200
    | .over3MonthsTo6Months => hkd 2400
    | .over6MonthsTo9Months => hkd 3600
    | .over9Months => hkd 4800

/--
  Statutory cutoff rollover distinguisher:
  - Companies Registry Form NAR1 explicit rule (`cr.gov.hk`):
    If the 42nd day falls on a Saturday (not a public holiday), the deadline DOES NOT extend (`false`).
  - Cap. 1 s.71(1)(b) / IRD Stamping Circular No. 02/2024:
    Public holidays (including Sundays) and Gale Warning (T8+) / Black Rainstorm days extend statutory
    stamping limits to the next following day not being a public holiday or severe weather day (`true`).
-/
inductive FilingRegime where
  | cap622Nar1
  | cap117Stamping
  deriving Repr, DecidableEq

def extendsOnDay (regime : FilingRegime) (isSaturday isPublicHolidayOrSunday isGaleOrBlackRain : Bool) : Bool :=
  match regime with
  | .cap622Nar1 =>
    -- Saturday alone never extends NAR1 42-day prescribed period
    isPublicHolidayOrSunday || isGaleOrBlackRain
  | .cap117Stamping =>
    isPublicHolidayOrSunday || isGaleOrBlackRain || (isSaturday && false)

theorem nar1_saturday_does_not_extend :
    extendsOnDay .cap622Nar1 true false false = false ∧
      extendsOnDay .cap622Nar1 true true false = true := by
  decide

theorem nar1_private_fee_monotone (b1 b2 : DeliveryBand) (h : b1.rank ≤ b2.rank) :
    evalNar1FeeCents .privateWithShareCapital b1 ≤ evalNar1FeeCents .privateWithShareCapital b2 := by
  cases b1 <;> cases b2 <;> simp [DeliveryBand.rank, evalNar1FeeCents, hkd] at * <;> omega

theorem nar1_public_fee_monotone (b1 b2 : DeliveryBand) (h : b1.rank ≤ b2.rank) :
    evalNar1FeeCents .publicWithShareCapital b1 ≤ evalNar1FeeCents .publicWithShareCapital b2 := by
  cases b1 <;> cases b2 <;> simp [DeliveryBand.rank, evalNar1FeeCents, hkd] at * <;> omega

/-- Companies limited by guarantee pay the private-company fee for each band, so their fee is monotone too (#143). -/
theorem nar1_guarantee_fee_monotone (b1 b2 : DeliveryBand) (h : b1.rank ≤ b2.rank) :
    evalNar1FeeCents .companyLimitedByGuarantee b1 ≤ evalNar1FeeCents .companyLimitedByGuarantee b2 := by
  cases b1 <;> cases b2 <;> simp [DeliveryBand.rank, evalNar1FeeCents, hkd] at * <;> omega

end HKRules.Rules.Cap622.AnnualReturn
