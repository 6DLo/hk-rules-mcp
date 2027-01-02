/-
  HKRules.Rules.IRD.DoubleTaxCreditS50
  Clean-room formalization of Hong Kong Inland Revenue Ordinance (Cap. 112)
  double taxation relief tax credits and statutory claim/adjustment windows:
  - s. 50(1)/(2)/(3)-(5): CDTA bilateral tax credit, HK resident gate, lower-of
    foreign tax vs HK tax attributable cap, and simultaneous s. 50(5) excess
    deduction gross-down when gross foreign income & effective rate are supplied
  - s. 8(1C): disapplies s. 8(1A)(c) for ANY person (incl. non-residents) on
    employment services rendered in a CDTA territory from YA 2018/19
  - s. 16(2J) & s. 16(2L): blocks s. 16(1)(c) deduction on creditable CDTA/FSIE
    income (s. 16(2J)) and on foreign IIR/UTPR/non-qualified DMTT (s. 16(2L))
  - s. 50AA(2): minimization cap from YA 2018/19 across total eligible foreign tax
  - s. 50AAA / s. 50AAAB / s. 50AAAC / Sch. 54 (eff. 2023-01-01; non-equity
    disposal gains eff. 2024-01-01): unilateral credit and 10% underlying dividend
    relief (CDTA treaty threshold optional; s. 50AAAB applies from 2023-01-01)
  - s. 50AAAD (Ord. No. 21 of 2025, FYs from 2025-01-01): decomposes foreign
    top-up tax from ordinary foreign tax; denies IIR/UTPR/non-qualified DMTT;
    permits foreign QDMTT on PE profits (not employment services) or investee-
    company dividend profits (10%+ holding)
  - Cap. 1 s. 71(1)(b): Sunday / public-holiday / severe-weather rollover on
    s. 50(9), s. 50(10), and s. 50AA(5) deadlines
  - s. 50AA(5) / s. 80(2G) / s. 82A(1A) / s. 82A(7): no retroactive penalty
    before 2018-07-13; prosecuted=true bars s. 82A(1A) additional tax

  Exact integer arithmetic; pure Lean 4.36.0 with zero external dependencies.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.IRD.DoubleTaxCreditS50

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum rolloverDayNum)

def cap112S50RuleId : String :=
  "ird.cap112.double_tax_credit_s50"

def cap112S50VerificationTier : String :=
  "tier3_lean4_proved"

def amendment2018YaStartYear : Nat := 2018
def ord27_2018GazetteDate : YMD := { year := 2018, month := 7, day := 13 }
def fsieS50aaaStartDate : YMD := { year := 2023, month := 1, day := 1 }
def fsieDisposal2024StartDate : YMD := { year := 2024, month := 1, day := 1 }
def s50aaadMinTaxFyStartDate : YMD := { year := 2025, month := 1, day := 1 }

def legacyClaimYearsPostYa : Nat := 2
def currentClaimYearsPostYa : Nat := 6
def currentClaimMonthsPostNotice : Nat := 6
def s50_10AdjustmentMonths : Nat := 24
def s50aa_5ExcessiveNoticeMonths : Nat := 3
def underlyingDividendHoldingBps : Nat := 1000
def bpsDenominator : Nat := 10000
def s80_2gMaxFineCents : Nat := 1000000
def maxAmountCentsBound : Nat := 100000000000000
def maxWeatherDates : Nat := 62
def minSupportedYear : Nat := 1900
def maxSupportedYear : Nat := 2100

def mode1Theorems : List String := [
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_credit_bounded_by_hk_and_foreign",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_hk_tax_conservation",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_foreign_tax_conservation",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_ineligible_gets_zero_claimable_and_credit",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_s8_1c_bars_cdta_post2018_for_all_residents",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_s16_2j_blocks_cdta_and_fsie_interest",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_s16_2l_blocks_iir_utpr_nonqual_dmtt",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50aa_minimization_inactive_pre_2018",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50aa_minimization_never_increases_credit",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50aaa_unilateral_requires_fsie_cutoff",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50aaad_disallows_top_up_preserves_ordinary",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_5_gross_down_credit_within_adjusted_hk_tax"
]

def mode2Theorems : List String := [
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_9_six_year_strictly_after_two_year",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_9_effective_ge_primary",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_9_timely_iff_le_deadline",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_9_days_remaining_overdue_partition",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_9_legacy_ignores_notice_extension"
]

def mode3Theorems : List String := [
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_10_within_window_iff_le_deadline",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_10_days_remaining_overdue_partition",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s50aa_5_notice_deadline_le_s50_10_deadline",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s80_2g_zero_pre_gazette_2018",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s80_2g_and_s82a_zero_when_reasonable_excuse",
  "HKRules.Rules.IRD.DoubleTaxCreditS50.s82a_7_prosecuted_bars_additional_tax"
]

inductive EvalMode where
  | creditCapAndDeduction
  | claimWindowS50_9
  | foreignTaxAdjustment
  deriving Repr, DecidableEq

def EvalMode.toSlug : EvalMode → String
  | .creditCapAndDeduction => "credit_cap_and_deduction"
  | .claimWindowS50_9 => "claim_window_s50_9"
  | .foreignTaxAdjustment => "foreign_tax_adjustment_s50_10_s50aa_5"

def parseEvalMode (s : String) : Option EvalMode :=
  match s with
  | "credit_cap_and_deduction" => some .creditCapAndDeduction
  | "claim_window_s50_9" => some .claimWindowS50_9
  | "foreign_tax_adjustment_s50_10_s50aa_5" => some .foreignTaxAdjustment
  | _ => none

inductive ArrangementType where
  | cdtaS50
  | nonCdtaFsieS50aaa
  | nonCdtaGeneral
  deriving Repr, DecidableEq

def ArrangementType.toSlug : ArrangementType → String
  | .cdtaS50 => "cdta_s50"
  | .nonCdtaFsieS50aaa => "non_cdta_fsie_s50aaa"
  | .nonCdtaGeneral => "non_cdta_general"

def parseArrangementType (s : String) : Option ArrangementType :=
  match s with
  | "cdta_s50" => some .cdtaS50
  | "non_cdta_fsie_s50aaa" => some .nonCdtaFsieS50aaa
  | "non_cdta_general" => some .nonCdtaGeneral
  | _ => none

inductive IncomeClass where
  | businessProfits
  | employmentServices
  | interest
  | dividend
  | ipIncome
  | equityDisposalGain
  | ipDisposalGain
  | nonIpDisposalGain
  deriving Repr, DecidableEq

def IncomeClass.toSlug : IncomeClass → String
  | .businessProfits => "business_profits"
  | .employmentServices => "employment_services"
  | .interest => "interest"
  | .dividend => "dividend"
  | .ipIncome => "ip_income"
  | .equityDisposalGain => "equity_disposal_gain"
  | .ipDisposalGain => "ip_disposal_gain"
  | .nonIpDisposalGain => "non_ip_disposal_gain"

def parseIncomeClass (s : String) : Option IncomeClass :=
  match s with
  | "business_profits" => some .businessProfits
  | "employment_services" => some .employmentServices
  | "interest" => some .interest
  | "dividend" => some .dividend
  | "ip_income" => some .ipIncome
  | "equity_disposal_gain" => some .equityDisposalGain
  | "ip_disposal_gain" => some .ipDisposalGain
  | "non_ip_disposal_gain" => some .nonIpDisposalGain
  | _ => none

inductive ForeignTopUpTaxKind where
  | none
  | foreignIir
  | foreignUtpr
  | foreignQdmttPe
  | foreignQdmttInvesteeDividend
  | foreignQdmttOther
  | foreignDmttNonQualified
  deriving Repr, DecidableEq

def ForeignTopUpTaxKind.toSlug : ForeignTopUpTaxKind → String
  | .none => "none"
  | .foreignIir => "foreign_iir"
  | .foreignUtpr => "foreign_utpr"
  | .foreignQdmttPe => "foreign_qdmtt_pe"
  | .foreignQdmttInvesteeDividend => "foreign_qdmtt_investee_dividend"
  | .foreignQdmttOther => "foreign_qdmtt_other"
  | .foreignDmttNonQualified => "foreign_dmtt_non_qualified"

def parseForeignTopUpTaxKind (s : String) : Option ForeignTopUpTaxKind :=
  match s with
  | "none" => some .none
  | "foreign_iir" => some .foreignIir
  | "foreign_utpr" => some .foreignUtpr
  | "foreign_qdmtt_pe" => some .foreignQdmttPe
  | "foreign_qdmtt_investee_dividend" => some .foreignQdmttInvesteeDividend
  | "foreign_qdmtt_other" => some .foreignQdmttOther
  | "foreign_dmtt_non_qualified" => some .foreignDmttNonQualified
  | _ => none

inductive AdjustmentDirection where
  | creditExcessiveReduced
  | creditInsufficientIncreased
  deriving Repr, DecidableEq

def AdjustmentDirection.toSlug : AdjustmentDirection → String
  | .creditExcessiveReduced => "credit_excessive_foreign_tax_reduced"
  | .creditInsufficientIncreased => "credit_insufficient_foreign_tax_increased"

def parseAdjustmentDirection (s : String) : Option AdjustmentDirection :=
  match s with
  | "credit_excessive_foreign_tax_reduced" => some .creditExcessiveReduced
  | "credit_insufficient_foreign_tax_increased" => some .creditInsufficientIncreased
  | _ => none

def pad2 (n : Nat) : String :=
  if n < 10 then s!"0{n}" else toString n

def yaLabel (yaStartYear : Nat) : String :=
  s!"{yaStartYear}/{pad2 ((yaStartYear + 1) % 100)}"

def yaStartDate (yaStartYear : Nat) : YMD :=
  { year := yaStartYear, month := 4, day := 1 }

def yaEndDate (yaStartYear : Nat) : YMD :=
  { year := yaStartYear + 1, month := 3, day := 31 }

def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let totalMonths := d.year * 12 + (d.month - 1) + months
  let ny := totalMonths / 12
  let nm := (totalMonths % 12) + 1
  let maxDay := daysInMonth ny nm
  let nd := if d.day > maxDay then maxDay else d.day
  { year := ny, month := nm, day := nd }

def rolloverDate (holidayDays weatherDays : List Nat) (d : YMD) : YMD :=
  match rolloverDayNum holidayDays weatherDays 366 (toDayNum d) with
  | some (effDay, _) => fromDayNum effDay
  | none => d

def isFsie2023Class : IncomeClass → Bool
  | .interest | .dividend | .ipIncome | .equityDisposalGain => true
  | _ => false

def isFsie2024AddedClass : IncomeClass → Bool
  | .ipDisposalGain | .nonIpDisposalGain => true
  | _ => false

def s50aaadRouting (yaStartYear : Nat) (incomeDate : YMD) (fyStart? : Option YMD) : Bool × String :=
  match fyStart? with
  | some fy =>
    if decide (s50aaadMinTaxFyStartDate.toKey ≤ fy.toKey) then (true, "fiscal_year_start_date")
    else (false, "fiscal_year_start_date")
  | none =>
    if decide (yaStartYear ≥ 2025) then (true, "ya_start_year_ge_2025")
    else if decide (yaStartYear ≤ 2023) then (false, "ya_start_year_le_2023")
    else if decide (incomeDate.toKey < s50aaadMinTaxFyStartDate.toKey) then (false, "income_date_pre_2025")
    else (true, "ambiguous_ya2024_fail_closed")

def s50aaadTopUpDeniedReason
    (s50aaadInForce : Bool)
    (cls : IncomeClass)
    (holdingBps : Nat)
    (isPeIncome : Bool)
    (kind : ForeignTopUpTaxKind) : Option String :=
  match kind with
  | .none => none
  | .foreignIir =>
    if s50aaadInForce then some "s50aaad_foreign_iir_denied"
    else some "pre_2025_top_up_not_creditable"
  | .foreignUtpr =>
    if s50aaadInForce then some "s50aaad_foreign_utpr_denied"
    else some "pre_2025_top_up_not_creditable"
  | .foreignDmttNonQualified =>
    if s50aaadInForce then some "s50aaad_non_qualified_dmtt_denied"
    else some "pre_2025_top_up_not_creditable"
  | .foreignQdmttPe =>
    if !s50aaadInForce then some "pre_2025_top_up_not_creditable"
    else if cls == .employmentServices then some "s50aaad_qdmtt_outside_pe_or_dividend"
    else if cls == .businessProfits || isPeIncome then none
    else some "s50aaad_qdmtt_outside_pe_or_dividend"
  | .foreignQdmttInvesteeDividend =>
    if !s50aaadInForce then some "pre_2025_top_up_not_creditable"
    else if cls == .dividend && decide (holdingBps ≥ underlyingDividendHoldingBps) then none
    else some "s50aaad_qdmtt_outside_pe_or_dividend"
  | .foreignQdmttOther =>
    if s50aaadInForce then some "s50aaad_qdmtt_outside_pe_or_dividend"
    else some "pre_2025_top_up_not_creditable"

def isS16_2lBlockedKind : ForeignTopUpTaxKind → Bool
  | .foreignIir | .foreignUtpr | .foreignDmttNonQualified => true
  | _ => false

def baseCreditDeniedReason
    (arrangement : ArrangementType)
    (incomeClass : IncomeClass)
    (incomeDate : YMD)
    (isHkResident : Bool) : Option String :=
  if !isHkResident then some "not_hk_resident"
  else
    match arrangement with
    | .cdtaS50 => none
    | .nonCdtaFsieS50aaa =>
      if isFsie2023Class incomeClass then
        if decide (fsieS50aaaStartDate.toKey ≤ incomeDate.toKey) then none
        else some "fsie_pre_2023_commencement"
      else if isFsie2024AddedClass incomeClass then
        if decide (fsieDisposal2024StartDate.toKey ≤ incomeDate.toKey) then none
        else some "fsie_non_equity_disposal_pre_2024"
      else some "fsie_income_class_not_in_scope"
    | .nonCdtaGeneral => some "no_cdta_or_fsie_credit_basis"

def underlyingEligibility
    (baseEligible : Bool)
    (arrangement : ArrangementType)
    (incomeClass : IncomeClass)
    (incomeDate : YMD)
    (holdingBps : Nat)
    (cdtaMinHolding? : Option Nat) : Bool × String :=
  if !baseEligible || incomeClass != .dividend then (false, "none")
  else
    match arrangement with
    | .nonCdtaFsieS50aaa =>
      if decide (holdingBps ≥ underlyingDividendHoldingBps) then (true, "unilateral_s50aaa_sch54")
      else (false, "none")
    | .cdtaS50 =>
      match cdtaMinHolding? with
      | some minBps =>
        if decide (holdingBps ≥ minBps) then (true, "cdta_treaty")
        else if decide (fsieS50aaaStartDate.toKey ≤ incomeDate.toKey) && decide (holdingBps ≥ underlyingDividendHoldingBps) then
          (true, "unilateral_s50aaab_s50aaac")
        else (false, "none")
      | none =>
        if decide (fsieS50aaaStartDate.toKey ≤ incomeDate.toKey) && decide (holdingBps ≥ underlyingDividendHoldingBps) then
          (true, "unilateral_s50aaab_s50aaac")
        else (false, "none")
    | .nonCdtaGeneral => (false, "none")

def grossDownCredit (grossIncome rateBps claimable hkCap : Nat) : Nat :=
  let raw :=
    if rateBps == 0 || decide (claimable ≥ grossIncome) then 0
    else if rateBps == bpsDenominator then Nat.min claimable grossIncome
    else (rateBps * (grossIncome - claimable)) / (bpsDenominator - rateBps)
  Nat.min raw hkCap

structure CreditResult where
  regime : String
  s50aaadInForce : Bool
  s50aaadRoutingBasis : String
  topUpDeniedReason : Option String
  creditEligible : Bool
  creditChannel : String
  creditDeniedReason : Option String
  underlyingEligible : Bool
  underlyingCreditBasis : String
  eligibleUnderlyingCents : Nat
  disallowedUnderlyingCents : Nat
  eligibleTopUpCents : Nat
  disallowedTopUpCents : Nat
  s50aaMinimizationApplied : Bool
  disallowedNonMinimizedCents : Nat
  claimableForeignTaxCents : Nat
  adjustedHkTaxAttributableCents : Nat
  allowedTaxCreditCents : Nat
  uncreditedExcessForeignTaxCents : Nat
  netHkTaxPayableCents : Nat
  s50_5ExcessDeductible? : Option Nat
  s50_5GrossDownApplied : Bool
  s8_1acExemptionAvailable : Bool
  s16_1cDeductionAvailable : Bool
  s16_2jBlocksDeduction : Bool
  s16_2lBlocksTopUpDeduction : Bool
  needsStepDown : Bool
  deriving Repr, DecidableEq

private def creditTuple (baseElig : Bool) (claimable hk : Nat) (gi? rb? : Option Nat) :
    Nat × Nat × Nat × Option Nat × Bool × Bool :=
  if !baseElig then
    (0, 0, hk, some 0, false, false)
  else if !(decide (hk < claimable)) then
    (claimable, 0, hk, some 0, false, false)
  else
    match gi?, rb? with
    | some gi, some rb =>
      let c := grossDownCredit gi rb claimable hk
      let d := claimable - c
      let adj := if rb == 0 then 0 else ((gi - Nat.min d gi) * rb) / bpsDenominator
      (c, d, Nat.max adj c, some (Nat.min d gi), true, false)
    | _, _ =>
      (hk, claimable - hk, hk, none, false, true)

private theorem creditTuple_bounds (baseElig : Bool) (claimable hk : Nat) (gi? rb? : Option Nat) :
    let t := creditTuple baseElig claimable hk gi? rb?
    t.1 ≤ hk ∧ t.1 ≤ claimable := by
  cases baseElig with
  | false => simp [creditTuple]
  | true =>
    by_cases hEx : hk < claimable
    · have hd : (!(decide (hk < claimable))) = false := by simp [hEx]
      simp only [creditTuple, Bool.not_true, Bool.false_eq_true, ite_false, hd]
      cases gi? <;> cases rb?
      · exact ⟨Nat.le_refl _, Nat.le_of_lt hEx⟩
      · exact ⟨Nat.le_refl _, Nat.le_of_lt hEx⟩
      · exact ⟨Nat.le_refl _, Nat.le_of_lt hEx⟩
      · dsimp [grossDownCredit]
        exact ⟨Nat.min_le_right _ _, Nat.le_trans (Nat.min_le_right _ _) (Nat.le_of_lt hEx)⟩
    · have hd : (!(decide (hk < claimable))) = true := by simp [hEx]
      simp only [creditTuple, Bool.not_true, Bool.false_eq_true, ite_false, hd, ite_true]
      exact ⟨Nat.le_of_not_gt hEx, Nat.le_refl _⟩

private theorem creditTuple_hk_cons (baseElig : Bool) (claimable hk : Nat) (gi? rb? : Option Nat) :
    let t := creditTuple baseElig claimable hk gi? rb?
    t.1 + (t.2.2.1 - t.1) = t.2.2.1 := by
  cases baseElig with
  | false => simp [creditTuple]
  | true =>
    by_cases hEx : hk < claimable
    · have hd : (!(decide (hk < claimable))) = false := by simp [hEx]
      simp only [creditTuple, Bool.not_true, Bool.false_eq_true, ite_false, hd]
      cases gi? <;> cases rb?
      · exact Nat.add_sub_of_le (Nat.le_refl _)
      · exact Nat.add_sub_of_le (Nat.le_refl _)
      · exact Nat.add_sub_of_le (Nat.le_refl _)
      · exact Nat.add_sub_of_le (Nat.le_max_right _ _)
    · have hd : (!(decide (hk < claimable))) = true := by simp [hEx]
      simp only [creditTuple, Bool.not_true, Bool.false_eq_true, ite_false, hd, ite_true]
      exact Nat.add_sub_of_le (Nat.le_of_not_gt hEx)

private theorem creditTuple_foreign_cons (claimable hk : Nat) (gi? rb? : Option Nat) :
    let t := creditTuple true claimable hk gi? rb?
    t.1 + t.2.1 = claimable := by
  by_cases hEx : hk < claimable
  · have hd : (!(decide (hk < claimable))) = false := by simp [hEx]
    simp only [creditTuple, Bool.not_true, Bool.false_eq_true, ite_false, hd]
    cases gi? <;> cases rb?
    · exact Nat.add_sub_of_le (Nat.le_of_lt hEx)
    · exact Nat.add_sub_of_le (Nat.le_of_lt hEx)
    · exact Nat.add_sub_of_le (Nat.le_of_lt hEx)
    · dsimp [grossDownCredit]
      exact Nat.add_sub_of_le (Nat.le_trans (Nat.min_le_right _ _) (Nat.le_of_lt hEx))
  · have hd : (!(decide (hk < claimable))) = true := by simp [hEx]
    simp only [creditTuple, Bool.not_true, Bool.false_eq_true, ite_false, hd, ite_true]
    exact Nat.add_zero _

private theorem creditTuple_none_mono {p m hk : Nat} (hle : m ≤ p) :
    (creditTuple true m hk none none).1 ≤ (creditTuple true p hk none none).1 := by
  by_cases h1 : hk < m <;> by_cases h2 : hk < p
  · simp [creditTuple, h1, h2]
  · omega
  · simp [creditTuple, h1, h2]; omega
  · simp [creditTuple, h1, h2]; exact hle

def evalCreditCap
    (arrangement : ArrangementType)
    (incomeClass : IncomeClass)
    (yaStartYear : Nat)
    (incomeDate : YMD)
    (fyStart? : Option YMD)
    (isHkResident : Bool)
    (foreignTaxPaidCents : Nat)
    (underlyingForeignTaxCents : Nat)
    (dividendEquityHoldingBps : Nat)
    (cdtaMinHolding? : Option Nat)
    (minimizedForeignTaxCents? : Option Nat)
    (hkTaxAttributableCents : Nat)
    (topUpKind : ForeignTopUpTaxKind)
    (foreignTopUpTaxCents : Nat)
    (isPeIncome : Bool)
    (grossIncome? : Option Nat)
    (hkRateBps? : Option Nat) : CreditResult :=
  let post2018 := decide (yaStartYear ≥ amendment2018YaStartYear)
  let (s50aaadInForce, s50aaadBasis) := s50aaadRouting yaStartYear incomeDate fyStart?
  let baseDenied := baseCreditDeniedReason arrangement incomeClass incomeDate isHkResident
  let baseElig := baseDenied.isNone
  let topUpDenied? :=
    if baseElig then s50aaadTopUpDeniedReason s50aaadInForce incomeClass dividendEquityHoldingBps isPeIncome topUpKind
    else none
  let (undElig, undBasis) :=
    underlyingEligibility baseElig arrangement incomeClass incomeDate dividendEquityHoldingBps cdtaMinHolding?
  let eligUnd := if undElig then underlyingForeignTaxCents else 0
  let disUnd := underlyingForeignTaxCents - eligUnd
  let eligTopUp :=
    if baseElig && topUpDenied?.isNone then foreignTopUpTaxCents else 0
  let disTopUp := foreignTopUpTaxCents - eligTopUp
  let preMinClaimable :=
    if baseElig then foreignTaxPaidCents + eligUnd + eligTopUp else 0
  let capTotal :=
    if !baseElig then 0
    else if post2018 then
      match minimizedForeignTaxCents? with
      | some m => Nat.min preMinClaimable m
      | none => preMinClaimable
    else preMinClaimable
  let minApplied := baseElig && post2018 && decide (capTotal < preMinClaimable)
  let disMin := if baseElig then preMinClaimable - capTotal else 0
  let claimable := capTotal
  let (allowed, excess, adjHk, s50_5Ded?, gdApplied, gdStepDown) :=
    creditTuple baseElig claimable hkTaxAttributableCents grossIncome? hkRateBps?
  let finalDenied? : Option String :=
    match baseDenied with
    | some r => some r
    | none =>
      if decide (foreignTaxPaidCents == 0 && eligUnd == 0 && disTopUp > 0) then topUpDenied?
      else none
  let creditElig := baseElig && finalDenied?.isNone
  let channel :=
    if !creditElig then "none"
    else
      match arrangement with
      | .cdtaS50 => "cdta_s50"
      | .nonCdtaFsieS50aaa => "unilateral_s50aaa_sch54"
      | .nonCdtaGeneral => "none"
  let regime :=
    match arrangement with
    | .cdtaS50 =>
      if post2018 then "cdta_s50_post_2018_exclusive" else "cdta_s50_legacy_pre_2018"
    | .nonCdtaFsieS50aaa =>
      if decide (fsieDisposal2024StartDate.toKey ≤ incomeDate.toKey) then
        "non_cdta_fsie_s50aaa_2024_expanded"
      else if decide (fsieS50aaaStartDate.toKey ≤ incomeDate.toKey) then
        "non_cdta_fsie_s50aaa_2023"
      else
        "non_cdta_fsie_pre_2023_no_s50aaa"
    | .nonCdtaGeneral => "non_cdta_no_credit_regime"
  let netHk := adjHk - allowed
  let s8_1acAvail :=
    if incomeClass != .employmentServices then false
    else if arrangement == .cdtaS50 && post2018 then false
    else true
  let s16_2jBlocks :=
    (incomeClass == .interest) && post2018 && creditElig &&
      (arrangement == .cdtaS50 || arrangement == .nonCdtaFsieS50aaa)
  let s16_2lBlocks :=
    s50aaadInForce && (s50aaadTopUpDeniedReason true incomeClass dividendEquityHoldingBps isPeIncome topUpKind).isSome
  let s16_1cAvail :=
    if incomeClass != .interest then false
    else if s16_2jBlocks then false
    else if s16_2lBlocks && decide (foreignTaxPaidCents == 0) then false
    else true
  let ambiguousFy := (s50aaadBasis == "ambiguous_ya2024_fail_closed") && (topUpKind != .none)
  let pre2025QdmttStepDown :=
    !s50aaadInForce && (topUpKind == .foreignQdmttPe || topUpKind == .foreignQdmttInvesteeDividend)
  {
    regime := regime
    s50aaadInForce := s50aaadInForce
    s50aaadRoutingBasis := s50aaadBasis
    topUpDeniedReason := topUpDenied?
    creditEligible := creditElig
    creditChannel := channel
    creditDeniedReason := finalDenied?
    underlyingEligible := undElig
    underlyingCreditBasis := undBasis
    eligibleUnderlyingCents := eligUnd
    disallowedUnderlyingCents := disUnd
    eligibleTopUpCents := eligTopUp
    disallowedTopUpCents := disTopUp
    s50aaMinimizationApplied := minApplied
    disallowedNonMinimizedCents := disMin
    claimableForeignTaxCents := claimable
    adjustedHkTaxAttributableCents := adjHk
    allowedTaxCreditCents := allowed
    uncreditedExcessForeignTaxCents := excess
    netHkTaxPayableCents := netHk
    s50_5ExcessDeductible? := s50_5Ded?
    s50_5GrossDownApplied := gdApplied
    s8_1acExemptionAvailable := s8_1acAvail
    s16_1cDeductionAvailable := s16_1cAvail
    s16_2jBlocksDeduction := s16_2jBlocks
    s16_2lBlocksTopUpDeduction := s16_2lBlocks
    needsStepDown := gdStepDown || ambiguousFy || pre2025QdmttStepDown
  }
where
  clsPeOk (cls : IncomeClass) (pe : Bool) : Bool :=
    cls != .employmentServices && (cls == .businessProfits || pe)

/-! ## Mode 1 Universal General-Property Theorems -/

theorem s50_credit_bounded_by_hk_and_foreign
    (arr : ArrangementType) (cls : IncomeClass) (ya : Nat) (d : YMD) (fy? : Option YMD) (res : Bool)
    (ft und hold : Nat) (cdtaH? minF? : Option Nat) (hk : Nat) (top : ForeignTopUpTaxKind)
    (topC : Nat) (pe : Bool) (gi? rb? : Option Nat) :
    let r := evalCreditCap arr cls ya d fy? res ft und hold cdtaH? minF? hk top topC pe gi? rb?
    r.allowedTaxCreditCents ≤ hk ∧ r.allowedTaxCreditCents ≤ r.claimableForeignTaxCents :=
  creditTuple_bounds _ _ _ _ _

theorem s50_hk_tax_conservation
    (arr : ArrangementType) (cls : IncomeClass) (ya : Nat) (d : YMD) (fy? : Option YMD) (res : Bool)
    (ft und hold : Nat) (cdtaH? minF? : Option Nat) (hk : Nat) (top : ForeignTopUpTaxKind)
    (topC : Nat) (pe : Bool) (gi? rb? : Option Nat) :
    let r := evalCreditCap arr cls ya d fy? res ft und hold cdtaH? minF? hk top topC pe gi? rb?
    r.allowedTaxCreditCents + r.netHkTaxPayableCents = r.adjustedHkTaxAttributableCents :=
  creditTuple_hk_cons _ _ _ _ _

theorem s50_foreign_tax_conservation
    (arr : ArrangementType) (cls : IncomeClass) (ya : Nat) (d : YMD) (fy? : Option YMD) (res : Bool)
    (ft und hold : Nat) (cdtaH? minF? : Option Nat) (hk : Nat) (top : ForeignTopUpTaxKind)
    (topC : Nat) (pe : Bool) (gi? rb? : Option Nat)
    (hElig : (evalCreditCap arr cls ya d fy? res ft und hold cdtaH? minF? hk top topC pe gi? rb?).creditEligible = true) :
    let r := evalCreditCap arr cls ya d fy? res ft und hold cdtaH? minF? hk top topC pe gi? rb?
    r.allowedTaxCreditCents + r.uncreditedExcessForeignTaxCents +
      r.disallowedNonMinimizedCents + r.disallowedUnderlyingCents + r.disallowedTopUpCents =
      ft + und + topC := by
  cases hB : (baseCreditDeniedReason arr cls d res).isNone with
  | false =>
    simp [evalCreditCap, hB] at hElig
  | true =>
    simp only [evalCreditCap, hB, Bool.not_true, Bool.false_eq_true, ite_false, ite_true, Bool.true_and]
    generalize hu : (if (underlyingEligibility true arr cls d hold cdtaH?).fst = true then und else 0) = u
    generalize ht : (if (s50aaadTopUpDeniedReason (s50aaadRouting ya d fy?).fst cls hold pe top).isNone = true then topC else 0) = t
    have hUndAdd : u + (und - u) = und := by
      rw [← hu]; by_cases h : (underlyingEligibility true arr cls d hold cdtaH?).fst = true <;> simp [h]
    have hTopAdd : t + (topC - t) = topC := by
      rw [← ht]; by_cases h : (s50aaadTopUpDeniedReason (s50aaadRouting ya d fy?).fst cls hold pe top).isNone = true <;> simp [h]
    by_cases hPost : decide (ya ≥ amendment2018YaStartYear) = true
    · simp only [hPost, ite_true]
      cases minF? with
      | none =>
        have hTup := creditTuple_foreign_cons (ft + u + t) hk gi? rb?
        rcases hCT : creditTuple true (ft + u + t) hk gi? rb? with ⟨a, e, rest⟩
        simp only [hCT] at hTup ⊢
        omega
      | some m =>
        have hCapAdd : Nat.min (ft + u + t) m + ((ft + u + t) - Nat.min (ft + u + t) m) = ft + u + t :=
          Nat.add_sub_of_le (Nat.min_le_left _ m)
        have hTup := creditTuple_foreign_cons (Nat.min (ft + u + t) m) hk gi? rb?
        rcases hCT : creditTuple true (Nat.min (ft + u + t) m) hk gi? rb? with ⟨a, e, rest⟩
        simp only [hCT] at hTup ⊢
        omega
    · simp only [hPost, Bool.false_eq_true, ite_false]
      have hTup := creditTuple_foreign_cons (ft + u + t) hk gi? rb?
      rcases hCT : creditTuple true (ft + u + t) hk gi? rb? with ⟨a, e, rest⟩
      simp only [hCT] at hTup ⊢
      omega

theorem s50_ineligible_gets_zero_claimable_and_credit
    (arr : ArrangementType) (cls : IncomeClass) (ya : Nat) (d : YMD) (fy? : Option YMD) (res : Bool)
    (ft und hold : Nat) (cdtaH? minF? : Option Nat) (hk : Nat) (top : ForeignTopUpTaxKind)
    (topC : Nat) (pe : Bool) (gi? rb? : Option Nat)
    (hDenied : (baseCreditDeniedReason arr cls d res).isNone = false) :
    let r := evalCreditCap arr cls ya d fy? res ft und hold cdtaH? minF? hk top topC pe gi? rb?
    r.creditEligible = false ∧ r.claimableForeignTaxCents = 0 ∧
      r.allowedTaxCreditCents = 0 ∧ r.eligibleUnderlyingCents = 0 ∧ r.eligibleTopUpCents = 0 := by
  simp [evalCreditCap, hDenied, underlyingEligibility, creditTuple]

theorem s50_s8_1c_bars_cdta_post2018_for_all_residents
    (ya : Nat) (d : YMD) (fy? : Option YMD) (res : Bool)
    (ft und hold : Nat) (cdtaH? minF? : Option Nat) (hk : Nat) (top : ForeignTopUpTaxKind)
    (topC : Nat) (pe : Bool) (gi? rb? : Option Nat)
    (hya : ya ≥ amendment2018YaStartYear) :
    (evalCreditCap .cdtaS50 .employmentServices ya d fy? res ft und hold cdtaH? minF? hk top topC pe gi? rb?).s8_1acExemptionAvailable = false := by
  have hDec : decide (ya ≥ amendment2018YaStartYear) = true := decide_eq_true hya
  simp [evalCreditCap, hDec]

theorem s50_s16_2j_blocks_cdta_and_fsie_interest
    (arr : ArrangementType) (ya : Nat) (d : YMD) (fy? : Option YMD) (res : Bool)
    (ft und hold : Nat) (cdtaH? minF? : Option Nat) (hk : Nat) (top : ForeignTopUpTaxKind)
    (topC : Nat) (pe : Bool) (gi? rb? : Option Nat)
    (hya : ya ≥ amendment2018YaStartYear)
    (hArr : arr = .cdtaS50 ∨ arr = .nonCdtaFsieS50aaa)
    (hElig : (evalCreditCap arr .interest ya d fy? res ft und hold cdtaH? minF? hk top topC pe gi? rb?).creditEligible = true) :
    let r := evalCreditCap arr .interest ya d fy? res ft und hold cdtaH? minF? hk top topC pe gi? rb?
    r.s16_2jBlocksDeduction = true ∧ r.s16_1cDeductionAvailable = false := by
  have hDec : decide (ya ≥ amendment2018YaStartYear) = true := decide_eq_true hya
  have hArrB : (arr == .cdtaS50 || arr == .nonCdtaFsieS50aaa) = true := by
    rcases hArr with rfl | rfl <;> rfl
  have hBlocks : (evalCreditCap arr .interest ya d fy? res ft und hold cdtaH? minF? hk top topC pe gi? rb?).s16_2jBlocksDeduction = true := by
    change ((IncomeClass.interest == IncomeClass.interest) && decide (ya ≥ amendment2018YaStartYear) &&
      (evalCreditCap arr .interest ya d fy? res ft und hold cdtaH? minF? hk top topC pe gi? rb?).creditEligible &&
      (arr == .cdtaS50 || arr == .nonCdtaFsieS50aaa)) = true
    rw [beq_self_eq_true, hDec, hElig, hArrB]
    rfl
  refine ⟨hBlocks, ?_⟩
  change (if (IncomeClass.interest != IncomeClass.interest) then false
    else if (evalCreditCap arr .interest ya d fy? res ft und hold cdtaH? minF? hk top topC pe gi? rb?).s16_2jBlocksDeduction then false
    else if _ then false else true) = false
  simp [hBlocks]

theorem s50_s16_2l_blocks_iir_utpr_nonqual_dmtt
    (arr : ArrangementType) (cls : IncomeClass) (ya : Nat) (d : YMD) (fy? : Option YMD) (res : Bool)
    (und hold : Nat) (cdtaH? minF? : Option Nat) (hk : Nat) (top : ForeignTopUpTaxKind)
    (topC : Nat) (pe : Bool) (gi? rb? : Option Nat)
    (hInForce : (s50aaadRouting ya d fy?).fst = true)
    (hKind : top = .foreignIir ∨ top = .foreignUtpr ∨ top = .foreignDmttNonQualified) :
    let r := evalCreditCap arr cls ya d fy? res 0 und hold cdtaH? minF? hk top topC pe gi? rb?
    r.s16_2lBlocksTopUpDeduction = true ∧ r.s16_1cDeductionAvailable = false := by
  rcases hKind with rfl | rfl | rfl <;>
    cases cls <;> simp [evalCreditCap, hInForce, s50aaadTopUpDeniedReason]

theorem s50aa_minimization_inactive_pre_2018
    (arr : ArrangementType) (cls : IncomeClass) (ya : Nat) (d : YMD) (fy? : Option YMD) (res : Bool)
    (ft und hold : Nat) (cdtaH? : Option Nat) (m hk : Nat) (top : ForeignTopUpTaxKind)
    (topC : Nat) (pe : Bool) (gi? rb? : Option Nat)
    (hya : ya < amendment2018YaStartYear) :
    let r := evalCreditCap arr cls ya d fy? res ft und hold cdtaH? (some m) hk top topC pe gi? rb?
    r.s50aaMinimizationApplied = false ∧ r.disallowedNonMinimizedCents = 0 := by
  have hDec : decide (ya ≥ amendment2018YaStartYear) = false := decide_eq_false (Nat.not_le_of_gt hya)
  by_cases hB : (baseCreditDeniedReason arr cls d res).isNone = true <;>
    simp [evalCreditCap, hDec, hB]

theorem s50aa_minimization_never_increases_credit
    (arr : ArrangementType) (cls : IncomeClass) (ya : Nat) (d : YMD) (fy? : Option YMD) (res : Bool)
    (ft und hold m hk : Nat) (cdtaH? : Option Nat) (top : ForeignTopUpTaxKind)
    (topC : Nat) (pe : Bool) :
    (evalCreditCap arr cls ya d fy? res ft und hold cdtaH? (some m) hk top topC pe none none).allowedTaxCreditCents ≤
      (evalCreditCap arr cls ya d fy? res ft und hold cdtaH? none hk top topC pe none none).allowedTaxCreditCents := by
  dsimp [evalCreditCap]
  cases hB : (baseCreditDeniedReason arr cls d res).isNone with
  | false => simp [creditTuple]
  | true =>
    simp only [Bool.not_true, Bool.false_eq_true, ite_false, Bool.true_and]
    by_cases hPost : decide (ya ≥ amendment2018YaStartYear) = true
    · simp only [hPost, ite_true]
      exact creditTuple_none_mono (Nat.min_le_left _ m)
    · simp only [hPost, Bool.false_eq_true, ite_false]
      exact Nat.le_refl _

theorem s50aaa_unilateral_requires_fsie_cutoff
    (cls : IncomeClass) (ya : Nat) (d : YMD) (fy? : Option YMD) (res : Bool)
    (ft und hold : Nat) (cdtaH? minF? : Option Nat) (hk : Nat) (top : ForeignTopUpTaxKind)
    (topC : Nat) (pe : Bool) (gi? rb? : Option Nat)
    (hOut :
      (isFsie2023Class cls = true ∧ d.toKey < fsieS50aaaStartDate.toKey) ∨
      (isFsie2024AddedClass cls = true ∧ d.toKey < fsieDisposal2024StartDate.toKey) ∨
      (isFsie2023Class cls = false ∧ isFsie2024AddedClass cls = false)) :
    (evalCreditCap .nonCdtaFsieS50aaa cls ya d fy? res ft und hold cdtaH? minF? hk top topC pe gi? rb?).allowedTaxCreditCents = 0 := by
  have hBase : (baseCreditDeniedReason .nonCdtaFsieS50aaa cls d res).isNone = false := by
    cases res
    · simp [baseCreditDeniedReason]
    · rcases hOut with ⟨h23, hlt⟩ | ⟨h24, hlt⟩ | ⟨h23, h24⟩
      · have hnot : ¬ (fsieS50aaaStartDate.toKey ≤ d.toKey) := Nat.not_le_of_gt hlt
        simp [baseCreditDeniedReason, h23, hnot]
      · have h23f : isFsie2023Class cls = false := by
          cases cls <;> simp [isFsie2023Class, isFsie2024AddedClass] at h24 ⊢
        have hnot : ¬ (fsieDisposal2024StartDate.toKey ≤ d.toKey) := Nat.not_le_of_gt hlt
        simp [baseCreditDeniedReason, h23f, h24, hnot]
      · simp [baseCreditDeniedReason, h23, h24]
  simp [evalCreditCap, hBase, creditTuple]

theorem s50aaad_disallows_top_up_preserves_ordinary
    (arr : ArrangementType) (cls : IncomeClass) (ya : Nat) (d : YMD) (fy? : Option YMD) (res : Bool)
    (ft und hold : Nat) (cdtaH? minF? : Option Nat) (hk : Nat) (top : ForeignTopUpTaxKind)
    (topC : Nat) (pe : Bool) (gi? rb? : Option Nat)
    (hBase : (baseCreditDeniedReason arr cls d res).isNone = true)
    (hInForce : (s50aaadRouting ya d fy?).fst = true)
    (hKind : top = .foreignIir ∨ top = .foreignUtpr ∨ top = .foreignDmttNonQualified) :
    let r := evalCreditCap arr cls ya d fy? res ft und hold cdtaH? minF? hk top topC pe gi? rb?
    r.eligibleTopUpCents = 0 ∧ r.disallowedTopUpCents = topC ∧
      (ft > 0 → r.creditEligible = true) := by
  have hNone : (s50aaadTopUpDeniedReason true cls hold pe top).isNone = false := by
    rcases hKind with rfl | rfl | rfl <;> rfl
  have hBaseNone : baseCreditDeniedReason arr cls d res = none := by
    cases h : baseCreditDeniedReason arr cls d res <;> simp [h] at hBase ⊢
  simp only [evalCreditCap, hBaseNone, hInForce, Option.isNone_none, hNone, Bool.true_and,
    Bool.not_true, Bool.false_eq_true, ite_false, ite_true, Nat.sub_zero]
  refine ⟨by simp, by simp, ?_⟩
  intro hft
  have hne : (ft == 0) = false := beq_eq_false_iff_ne.mpr (Nat.ne_of_gt hft)
  simp [hne]

theorem s50_5_gross_down_credit_within_adjusted_hk_tax
    (gi rb claim hk : Nat) :
    let c := grossDownCredit gi rb claim hk
    c ≤ hk ∧ c ≤ claim ∨ claim < hk := by
  by_cases h : hk ≤ claim
  · left
    dsimp [grossDownCredit]
    exact ⟨Nat.min_le_right _ _, Nat.le_trans (Nat.min_le_right _ _) h⟩
  · right; omega

/-! ## Mode 2: s. 50(9) Claim Window + Cap. 1 s. 71(1)(b) Rollover -/

structure ClaimWindowResult where
  regime : String
  statutoryYearsPostYa : Nat
  rawPrimaryDeadline : YMD
  primaryDeadline : YMD
  extensionApplies : Bool
  rawSecondary6mDeadline : Option YMD
  secondary6mDeadline : Option YMD
  rawEffectiveDeadline : YMD
  effectiveDeadline : YMD
  rolloverApplied : Bool
  deadlineRuleUsed : String
  claimTimely : Bool
  daysRemaining : Nat
  daysOverdue : Nat
  deriving Repr, DecidableEq

def evalClaimWindow
    (yaStartYear : Nat)
    (noticeDate? : Option YMD)
    (claimDate : YMD)
    (holidayDays weatherDays : List Nat) : ClaimWindowResult :=
  let post2018 := decide (yaStartYear ≥ amendment2018YaStartYear)
  let years := if post2018 then currentClaimYearsPostYa else legacyClaimYearsPostYa
  let rawPrimary : YMD := { year := yaStartYear + 1 + years, month := 3, day := 31 }
  let primary := rolloverDate holidayDays weatherDays rawPrimary
  let rawSec? : Option YMD :=
    if post2018 then noticeDate?.map (fun nd => addMonthsClamped nd currentClaimMonthsPostNotice)
    else none
  let sec? : Option YMD := rawSec?.map (rolloverDate holidayDays weatherDays)
  let (rawEff, ruleUsed) : YMD × String :=
    match rawSec? with
    | some sd =>
      if decide (rawPrimary.toKey < sd.toKey) then (sd, "secondary_6m_post_notice")
      else (rawPrimary, "primary_6y_post_ya")
    | none =>
      (rawPrimary, if post2018 then "primary_6y_post_ya" else "primary_2y_post_ya")
  let eff := rolloverDate holidayDays weatherDays rawEff
  let effDay := toDayNum eff
  let claimDay := toDayNum claimDate
  let timely := decide (claimDate.toKey ≤ eff.toKey)
  let dRem := if claimDay ≤ effDay then effDay - claimDay else 0
  let dOver := if effDay < claimDay then claimDay - effDay else 0
  {
    regime := if post2018 then "post_2018_6y_or_6m_s50_9" else "legacy_2y_s50_9"
    statutoryYearsPostYa := years
    rawPrimaryDeadline := rawPrimary
    primaryDeadline := primary
    extensionApplies := rawSec?.isSome
    rawSecondary6mDeadline := rawSec?
    secondary6mDeadline := sec?
    rawEffectiveDeadline := rawEff
    effectiveDeadline := eff
    rolloverApplied := decide (rawEff.toKey < eff.toKey)
    deadlineRuleUsed := ruleUsed
    claimTimely := timely
    daysRemaining := dRem
    daysOverdue := dOver
  }

/-! ## Mode 2 Universal General-Property Theorems -/

theorem s50_9_six_year_strictly_after_two_year (ya : Nat) :
    let d2 : YMD := { year := ya + 1 + legacyClaimYearsPostYa, month := 3, day := 31 }
    let d6 : YMD := { year := ya + 1 + currentClaimYearsPostYa, month := 3, day := 31 }
    d2.toKey < d6.toKey := by
  dsimp [YMD.toKey, legacyClaimYearsPostYa, currentClaimYearsPostYa]
  omega

theorem s50_9_effective_ge_primary
    (ya : Nat) (notice? : Option YMD) (claimDate : YMD) (hol w : List Nat) :
    let r := evalClaimWindow ya notice? claimDate hol w
    r.rawPrimaryDeadline.toKey ≤ r.rawEffectiveDeadline.toKey := by
  dsimp [evalClaimWindow]
  by_cases hPost : ya ≥ amendment2018YaStartYear
  · have hDec : decide (ya ≥ amendment2018YaStartYear) = true := decide_eq_true hPost
    simp only [hDec, ite_true]
    cases notice? with
    | none => exact Nat.le_refl _
    | some nd =>
      simp only [Option.map_some]
      by_cases hLt : ({ year := ya + 1 + currentClaimYearsPostYa, month := 3, day := 31 : YMD }).toKey <
          (addMonthsClamped nd currentClaimMonthsPostNotice).toKey
      · have hLtDec : decide (({ year := ya + 1 + currentClaimYearsPostYa, month := 3, day := 31 : YMD }).toKey <
            (addMonthsClamped nd currentClaimMonthsPostNotice).toKey) = true := decide_eq_true hLt
        simp only [hLtDec, ite_true]
        exact Nat.le_of_lt hLt
      · have hLtDec : decide (({ year := ya + 1 + currentClaimYearsPostYa, month := 3, day := 31 : YMD }).toKey <
            (addMonthsClamped nd currentClaimMonthsPostNotice).toKey) = false := decide_eq_false hLt
        simp only [hLtDec, Bool.false_eq_true, ite_false]
        exact Nat.le_refl _
  · have hDec : decide (ya ≥ amendment2018YaStartYear) = false := decide_eq_false hPost
    simp only [hDec, Bool.false_eq_true, ite_false]
    exact Nat.le_refl _

theorem s50_9_timely_iff_le_deadline
    (ya : Nat) (notice? : Option YMD) (claimDate : YMD) (hol w : List Nat) :
    let r := evalClaimWindow ya notice? claimDate hol w
    r.claimTimely = true ↔ claimDate.toKey ≤ r.effectiveDeadline.toKey := by
  simp [evalClaimWindow]

theorem s50_9_days_remaining_overdue_partition
    (ya : Nat) (notice? : Option YMD) (claimDate : YMD) (hol w : List Nat) :
    let r := evalClaimWindow ya notice? claimDate hol w
    r.daysRemaining = 0 ∨ r.daysOverdue = 0 := by
  dsimp [evalClaimWindow]
  generalize hEff :
    rolloverDate hol w
      (match
        if decide (ya ≥ amendment2018YaStartYear) = true then
          Option.map (fun nd => addMonthsClamped nd currentClaimMonthsPostNotice) notice?
        else none with
      | some sd =>
        if decide ({ year := ya + 1 + if decide (ya ≥ amendment2018YaStartYear) = true then currentClaimYearsPostYa else legacyClaimYearsPostYa, month := 3, day := 31 : YMD }.toKey < sd.toKey) = true then
          (sd, "secondary_6m_post_notice")
        else
          ({ year := ya + 1 + if decide (ya ≥ amendment2018YaStartYear) = true then currentClaimYearsPostYa else legacyClaimYearsPostYa, month := 3, day := 31 }, "primary_6y_post_ya")
      | none =>
        ({ year := ya + 1 + if decide (ya ≥ amendment2018YaStartYear) = true then currentClaimYearsPostYa else legacyClaimYearsPostYa, month := 3, day := 31 },
          if decide (ya ≥ amendment2018YaStartYear) = true then "primary_6y_post_ya" else "primary_2y_post_ya")).fst = eff
  by_cases h : toDayNum claimDate ≤ toDayNum eff
  · right; have hn : ¬ (toDayNum eff < toDayNum claimDate) := Nat.not_lt_of_ge h; simp [hn]
  · left; simp [h]

theorem s50_9_legacy_ignores_notice_extension
    (ya : Nat) (nd claimDate : YMD) (hol w : List Nat) (hya : ya < amendment2018YaStartYear) :
    let r := evalClaimWindow ya (some nd) claimDate hol w
    r.extensionApplies = false ∧
      r.rawSecondary6mDeadline = none ∧
      r.statutoryYearsPostYa = legacyClaimYearsPostYa ∧
      r.rawEffectiveDeadline = r.rawPrimaryDeadline := by
  have hDec : decide (ya ≥ amendment2018YaStartYear) = false := decide_eq_false (Nat.not_le_of_gt hya)
  simp [evalClaimWindow, hDec]

/-! ## Mode 3: s. 50(10) 24m + s. 50AA(5) 3m + Cap. 1 s. 71(1)(b) Rollover + s. 82A(7) -/

structure AdjustmentResult where
  regime : String
  s50_10RawDeadline : YMD
  s50_10Deadline : YMD
  s50_10RolloverApplied : Bool
  s50_10WithinWindow : Bool
  s50_10DaysRemaining : Nat
  s50_10DaysOverdue : Nat
  s50aa_5NoticeRequired : Bool
  s50aa_5RawNoticeDeadline : Option YMD
  s50aa_5NoticeDeadline : Option YMD
  s50aa_5RolloverApplied : Bool
  s50aa_5NoticeTimely : Option Bool
  s50aa_5DaysRemaining : Nat
  s50aa_5DaysOverdue : Nat
  s50aa_5PreGazetteTransitionNote : Bool
  s80_2gOffenceRisk : Bool
  s80_2gMaxFineCents : Nat
  s82a_1aMaxAdditionalTaxCents : Nat
  deriving Repr, DecidableEq

def evalAdjustment
    (direction : AdjustmentDirection)
    (yaStartYear : Nat)
    (adjustmentDate : YMD)
    (actionDate : YMD)
    (excessReliefCents : Nat)
    (hasReasonableExcuse : Bool)
    (prosecuted : Bool)
    (holidayDays weatherDays : List Nat) : AdjustmentResult :=
  let post2018 := decide (yaStartYear ≥ amendment2018YaStartYear)
  let actDay := toDayNum actionDate
  let rawD10 := addMonthsClamped adjustmentDate s50_10AdjustmentMonths
  let d10 := rolloverDate holidayDays weatherDays rawD10
  let d10Day := toDayNum d10
  let in10 := decide (actionDate.toKey ≤ d10.toKey)
  let rem10 := if actDay ≤ d10Day then d10Day - actDay else 0
  let over10 := if d10Day < actDay then actDay - d10Day else 0
  let noticeBase := (direction == .creditExcessiveReduced) && post2018
  let preGazette := noticeBase && decide (adjustmentDate.toKey < ord27_2018GazetteDate.toKey)
  let noticeReq := noticeBase && !preGazette
  let rawD5? : Option YMD := if noticeReq then some (addMonthsClamped adjustmentDate s50aa_5ExcessiveNoticeMonths) else none
  let d5? : Option YMD := rawD5?.map (rolloverDate holidayDays weatherDays)
  let roll5 :=
    match rawD5?, d5? with
    | some r5, some e5 => decide (r5.toKey < e5.toKey)
    | _, _ => false
  let timely5? : Option Bool := d5?.map (fun d5 => decide (actionDate.toKey ≤ d5.toKey))
  let (rem5, over5) :=
    match d5? with
    | some d5 =>
      let d5Day := toDayNum d5
      (if actDay ≤ d5Day then d5Day - actDay else 0, if d5Day < actDay then actDay - d5Day else 0)
    | none => (0, 0)
  let offenceRisk :=
    match timely5? with
    | some false => !hasReasonableExcuse
    | _ => false
  let fine := if offenceRisk then s80_2gMaxFineCents else 0
  let addTax := if offenceRisk && !prosecuted then excessReliefCents else 0
  let regime :=
    if noticeReq then "s50_10_plus_s50aa_5_post_2018"
    else "s50_10_adjustment_only"
  {
    regime := regime
    s50_10RawDeadline := rawD10
    s50_10Deadline := d10
    s50_10RolloverApplied := decide (rawD10.toKey < d10.toKey)
    s50_10WithinWindow := in10
    s50_10DaysRemaining := rem10
    s50_10DaysOverdue := over10
    s50aa_5NoticeRequired := noticeReq
    s50aa_5RawNoticeDeadline := rawD5?
    s50aa_5NoticeDeadline := d5?
    s50aa_5RolloverApplied := roll5
    s50aa_5NoticeTimely := timely5?
    s50aa_5DaysRemaining := rem5
    s50aa_5DaysOverdue := over5
    s50aa_5PreGazetteTransitionNote := preGazette
    s80_2gOffenceRisk := offenceRisk
    s80_2gMaxFineCents := fine
    s82a_1aMaxAdditionalTaxCents := addTax
  }

/-! ## Mode 3 Universal General-Property Theorems -/

theorem s50_10_within_window_iff_le_deadline
    (dir : AdjustmentDirection) (ya : Nat) (adj act : YMD) (ex : Nat) (exc pros : Bool) (hol w : List Nat) :
    let r := evalAdjustment dir ya adj act ex exc pros hol w
    r.s50_10WithinWindow = true ↔ act.toKey ≤ r.s50_10Deadline.toKey := by
  simp [evalAdjustment]

theorem s50_10_days_remaining_overdue_partition
    (dir : AdjustmentDirection) (ya : Nat) (adj act : YMD) (ex : Nat) (exc pros : Bool) (hol w : List Nat) :
    let r := evalAdjustment dir ya adj act ex exc pros hol w
    r.s50_10DaysRemaining = 0 ∨ r.s50_10DaysOverdue = 0 := by
  dsimp [evalAdjustment]
  generalize hd10 : rolloverDate hol w (addMonthsClamped adj s50_10AdjustmentMonths) = d10
  by_cases h : toDayNum act ≤ toDayNum d10
  · right; have hn : ¬ (toDayNum d10 < toDayNum act) := Nat.not_lt_of_ge h; simp [hn]
  · left; simp [h]

private theorem key_le_of_year_lt {y1 m1 d1 y2 m2 d2 : Nat}
    (hy : y1 + 1 ≤ y2) (hm : m1 ≤ 12) (hd : d1 ≤ 31) :
    y1 * 10000 + m1 * 100 + d1 ≤ y2 * 10000 + m2 * 100 + d2 := by
  have hmul : y1 * 10000 + 10000 ≤ y2 * 10000 := by
    simpa [Nat.add_mul] using Nat.mul_le_mul_right 10000 hy
  have hlow : m1 * 100 + d1 ≤ 10000 := by
    have hm' : m1 * 100 ≤ 1200 := Nat.mul_le_mul_right 100 hm
    exact Nat.le_trans (Nat.add_le_add hm' hd) (by decide)
  calc
    y1 * 10000 + m1 * 100 + d1 = y1 * 10000 + (m1 * 100 + d1) := Nat.add_assoc _ _ _
    _ ≤ y1 * 10000 + 10000 := Nat.add_le_add_left hlow _
    _ ≤ y2 * 10000 := hmul
    _ ≤ y2 * 10000 + (m2 * 100 + d2) := Nat.le_add_right _ _
    _ = y2 * 10000 + m2 * 100 + d2 := (Nat.add_assoc _ _ _).symm

private theorem daysInMonth_le_31 (y m : Nat) (hm : 1 ≤ m ∧ m ≤ 12) : daysInMonth y m ≤ 31 := by
  have hcase : m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
               m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by omega
  rcases hcase with h | h | h | h | h | h | h | h | h | h | h | h <;>
    simp [daysInMonth, h]
  cases isLeapYear y <;> decide

theorem s50aa_5_notice_deadline_le_s50_10_deadline (d : YMD) :
    (addMonthsClamped d s50aa_5ExcessiveNoticeMonths).toKey ≤
      (addMonthsClamped d s50_10AdjustmentMonths).toKey := by
  dsimp [addMonthsClamped, YMD.toKey, s50aa_5ExcessiveNoticeMonths, s50_10AdjustmentMonths]
  have hym : (d.year * 12 + (d.month - 1) + 3) / 12 + 1 ≤ (d.year * 12 + (d.month - 1) + 24) / 12 := by
    omega
  have hm1_range :
      1 ≤ (d.year * 12 + (d.month - 1) + 3) % 12 + 1 ∧
      (d.year * 12 + (d.month - 1) + 3) % 12 + 1 ≤ 12 := by omega
  have hdays1 := daysInMonth_le_31
    ((d.year * 12 + (d.month - 1) + 3) / 12)
    ((d.year * 12 + (d.month - 1) + 3) % 12 + 1)
    hm1_range
  have hd1 :
      (if d.day > daysInMonth ((d.year * 12 + (d.month - 1) + 3) / 12) ((d.year * 12 + (d.month - 1) + 3) % 12 + 1)
       then daysInMonth ((d.year * 12 + (d.month - 1) + 3) / 12) ((d.year * 12 + (d.month - 1) + 3) % 12 + 1)
       else d.day) ≤ 31 := by
    split <;> omega
  exact key_le_of_year_lt hym hm1_range.2 hd1

theorem s80_2g_zero_pre_gazette_2018
    (dir : AdjustmentDirection) (ya : Nat) (adj act : YMD) (ex : Nat) (exc pros : Bool) (hol w : List Nat)
    (hPre : adj.toKey < ord27_2018GazetteDate.toKey) :
    let r := evalAdjustment dir ya adj act ex exc pros hol w
    r.s50aa_5NoticeRequired = false ∧ r.s80_2gOffenceRisk = false ∧
      r.s80_2gMaxFineCents = 0 ∧ r.s82a_1aMaxAdditionalTaxCents = 0 := by
  have hDec : decide (adj.toKey < ord27_2018GazetteDate.toKey) = true := decide_eq_true hPre
  cases dir <;> by_cases hP : decide (ya ≥ amendment2018YaStartYear) = true <;>
    simp [evalAdjustment, hDec, hP]

theorem s80_2g_and_s82a_zero_when_reasonable_excuse
    (dir : AdjustmentDirection) (ya : Nat) (adj act : YMD) (ex : Nat) (pros : Bool) (hol w : List Nat) :
    let r := evalAdjustment dir ya adj act ex true pros hol w
    r.s80_2gOffenceRisk = false ∧ r.s80_2gMaxFineCents = 0 ∧ r.s82a_1aMaxAdditionalTaxCents = 0 := by
  dsimp [evalAdjustment]
  cases h : ((if (((dir == .creditExcessiveReduced) && decide (ya ≥ amendment2018YaStartYear)) &&
      !((dir == .creditExcessiveReduced) && decide (ya ≥ amendment2018YaStartYear) &&
        decide (adj.toKey < ord27_2018GazetteDate.toKey))) = true then
      some (addMonthsClamped adj s50aa_5ExcessiveNoticeMonths) else none).map (rolloverDate hol w)) with
  | none => simp
  | some d5 =>
    dsimp [Option.map]
    by_cases hd : act.toKey ≤ d5.toKey <;> simp [hd]

theorem s82a_7_prosecuted_bars_additional_tax
    (dir : AdjustmentDirection) (ya : Nat) (adj act : YMD) (ex : Nat) (exc : Bool) (hol w : List Nat) :
    (evalAdjustment dir ya adj act ex exc true hol w).s82a_1aMaxAdditionalTaxCents = 0 := by
  dsimp [evalAdjustment]
  simp

/-! ## Strict CLI Parsers & JSON Formatting -/

def jNull : String := "null"

def jOptStr (o : Option String) : String :=
  match o with
  | some s => jStr s
  | none => jNull

def jOptBool (o : Option Bool) : String :=
  match o with
  | some b => jBool b
  | none => jNull

def jOptNat (o : Option Nat) : String :=
  match o with
  | some n => jNat n
  | none => jNull

def parseISOStrict (s : String) : Option YMD :=
  if s.length != 10 then none
  else
    match s.toList with
    | [y1, y2, y3, y4, '-', m1, m2, '-', d1, d2] =>
      if [y1, y2, y3, y4, m1, m2, d1, d2].all Char.isDigit then parseISO s
      else none
    | _ => none

def parseOptISOStrict (s : String) : Except String (Option YMD) :=
  if s.isEmpty then .ok none
  else
    match parseISOStrict s with
    | some d => .ok (some d)
    | none => .error s!"Invalid ISO date: {s}"

def parseDateCsv (s : String) (label : String) : Except String (List Nat) :=
  if s.isEmpty then .ok []
  else
    (s.splitOn ",").foldrM
      (fun part acc =>
        match parseISOStrict part with
        | some d => .ok (toDayNum d :: acc)
        | none => .error s!"Invalid ISO date in {label}: {part}")
      []

def parseNatStrict (s : String) : Option Nat :=
  if s.isEmpty then none
  else if s.toList.all Char.isDigit then s.toNat?
  else none

def parseNatBounded (s : String) (lo hi : Nat) (label : String) : Except String Nat :=
  match parseNatStrict s with
  | some n =>
    if n ≥ lo && n ≤ hi then .ok n
    else .error s!"Field {label} out of range ({lo}..{hi}): {s}"
  | none => .error s!"Invalid integer for {label}: {s}"

def parseOptNatBounded (s : String) (lo hi : Nat) (label : String) : Except String (Option Nat) :=
  if s.isEmpty then .ok none
  else
    match parseNatBounded s lo hi label with
    | .ok n => .ok (some n)
    | .error e => .error e

def parseBoolStrict (s : String) (label : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {label}: {s}"

def creditSectionRefs
    (arr : ArrangementType)
    (post2018 : Bool)
    (top : ForeignTopUpTaxKind)
    (s50aaadOn : Bool)
    (undBasis : String)
    (minApplied : Bool)
    (s16_2l : Bool) : List String :=
  let base :=
    match arr with
    | .cdtaS50 =>
      if post2018 then
        ["Cap. 112 s. 49", "Cap. 112 s. 50(1)/(2)/(3)-(5)", "Cap. 112 s. 8(1A)(c)", "Cap. 112 s. 8(1C)", "Cap. 112 s. 16(2J)"]
      else
        ["Cap. 112 s. 49", "Cap. 112 s. 50(1)/(2)/(3)-(5)", "Cap. 112 s. 8(1A)(c)", "Cap. 112 s. 16(1)(c)"]
    | .nonCdtaFsieS50aaa =>
      if post2018 then
        ["Cap. 112 s. 50AAA", "Cap. 112 Sch. 54", "Cap. 112 s. 15H", "Cap. 112 s. 50(3)-(5)", "Cap. 112 s. 16(2J)"]
      else
        ["Cap. 112 s. 50AAA", "Cap. 112 Sch. 54", "Cap. 112 s. 15H", "Cap. 112 s. 50(3)-(5)"]
    | .nonCdtaGeneral =>
      ["Cap. 112 s. 50", "Cap. 112 s. 8(1A)(c)", "Cap. 112 s. 16(1)(c)"]
  let withMin := if minApplied then base ++ ["Cap. 112 s. 50AA(2)"] else base
  let withUnd :=
    if undBasis == "unilateral_s50aaab_s50aaac" then
      withMin ++ ["Cap. 112 s. 50AAAB", "Cap. 112 s. 50AAAC"]
    else withMin
  let with50aaad := if s50aaadOn && top != .none then withUnd ++ ["Cap. 112 s. 50AAAD"] else withUnd
  if s16_2l then with50aaad ++ ["Cap. 112 s. 16(2L)"] else with50aaad

def evalMode1Cli (rest : List String) : Except String String :=
  match rest with
  | [arrS, clsS, yaS, incDateS, fyS, resS, ftS, undS, holdS, cdtaHS, minS, hkS, topS, topCS, peS, giS, rbS] => do
    let arr ← match parseArrangementType arrS with
      | some a => .ok a
      | none => .error s!"Invalid arrangement_type: {arrS}"
    let cls ← match parseIncomeClass clsS with
      | some c => .ok c
      | none => .error s!"Invalid income_class: {clsS}"
    let ya ← parseNatBounded yaS minSupportedYear maxSupportedYear "ya_start_year"
    let incDate ← match parseISOStrict incDateS with
      | some d => .ok d
      | none => .error s!"Invalid income_date: {incDateS}"
    let fy? ← parseOptISOStrict fyS
    let isRes ← parseBoolStrict resS "is_hk_resident"
    let ft ← parseNatBounded ftS 0 maxAmountCentsBound "foreign_tax_paid_cents"
    let und ← parseNatBounded undS 0 maxAmountCentsBound "underlying_foreign_tax_cents"
    let hold ← parseNatBounded holdS 0 bpsDenominator "dividend_equity_holding_bps"
    let cdtaH? ← parseOptNatBounded cdtaHS 0 bpsDenominator "cdta_underlying_min_holding_bps"
    let minF? ← parseOptNatBounded minS 0 maxAmountCentsBound "minimized_foreign_tax_cents"
    let hk ← parseNatBounded hkS 0 maxAmountCentsBound "hk_tax_attributable_cents"
    let top ← match parseForeignTopUpTaxKind topS with
      | some t => .ok t
      | none => .error s!"Invalid foreign_top_up_tax_kind: {topS}"
    let topC ← parseNatBounded topCS 0 maxAmountCentsBound "foreign_top_up_tax_cents"
    if top == .none && topC > 0 then
      throw "foreign_top_up_tax_cents must be 0 when foreign_top_up_tax_kind is 'none'."
    let isPe ← parseBoolStrict peS "is_pe_income"
    let gi? ← parseOptNatBounded giS 0 maxAmountCentsBound "gross_foreign_income_cents"
    let rb? ← parseOptNatBounded rbS 0 (bpsDenominator - 1) "hk_effective_rate_bps"
    if gi?.isSome != rb?.isSome then
      throw "Provide both gross_foreign_income_cents and hk_effective_rate_bps, or neither."
    match gi?, rb? with
    | some gi, some rb =>
      let expectedHk := (gi * rb) / bpsDenominator
      let diff := if hk ≥ expectedHk then hk - expectedHk else expectedHk - hk
      if diff > 1 then
        throw s!"hk_tax_attributable_cents ({hk}) does not match gross_foreign_income_cents * hk_effective_rate_bps / 10000 ({expectedHk}, tolerance 1 cent)."
    | _, _ => pure ()
    -- Cross-field basis-period check
    match fy? with
    | none =>
      if decide (incDate.toKey < (yaStartDate ya).toKey) || decide (incDate.toKey > (yaEndDate ya).toKey) then
        throw s!"income_date {incDate.toISO} falls outside YA {yaLabel ya} ({(yaStartDate ya).toISO}..{(yaEndDate ya).toISO}) without fiscal_year_start_date."
    | some fy =>
      let fyEnd := fromDayNum (toDayNum (addMonthsClamped fy 12) - 1)
      if decide (incDate.toKey < fy.toKey) || decide (incDate.toKey > fyEnd.toKey) then
        throw s!"income_date {incDate.toISO} falls outside fiscal year ({fy.toISO}..{fyEnd.toISO})."
      if decide (fyEnd.toKey < (yaStartDate ya).toKey) || decide (fyEnd.toKey > (yaEndDate ya).toKey) then
        throw s!"fiscal_year_start_date {fy.toISO} ends on {fyEnd.toISO}, outside YA {yaLabel ya}."
    let r := evalCreditCap arr cls ya incDate fy? isRes ft und hold cdtaH? minF? hk top topC isPe gi? rb?
    let post2018 := decide (ya ≥ amendment2018YaStartYear)
    let refs := creditSectionRefs arr post2018 top r.s50aaadInForce r.underlyingCreditBasis r.s50aaMinimizationApplied r.s16_2lBlocksTopUpDeduction
    let tier := if r.needsStepDown then "tier1_official_vectors" else cap112S50VerificationTier
    let thms := if r.needsStepDown then [] else mode1Theorems
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr cap112S50RuleId),
      ("mode", jStr EvalMode.creditCapAndDeduction.toSlug),
      ("ya_start_year", jNat ya),
      ("ya_label", jStr (yaLabel ya)),
      ("ya_end_date", jStr (yaEndDate ya).toISO),
      ("regime", jStr r.regime),
      ("arrangement_type", jStr arr.toSlug),
      ("income_class", jStr cls.toSlug),
      ("income_date", jStr incDate.toISO),
      ("fiscal_year_start_date", jOptStr (fy?.map YMD.toISO)),
      ("is_hk_resident", jBool isRes),
      ("is_pe_income", jBool isPe),
      ("foreign_top_up_tax_kind", jStr top.toSlug),
      ("foreign_top_up_tax_cents", jNat topC),
      ("s50aaad_in_force", jBool r.s50aaadInForce),
      ("s50aaad_routing_basis", jStr r.s50aaadRoutingBasis),
      ("top_up_denied_reason", jOptStr r.topUpDeniedReason),
      ("credit_eligible", jBool r.creditEligible),
      ("credit_channel", jStr r.creditChannel),
      ("credit_denied_reason", jOptStr r.creditDeniedReason),
      ("underlying_tax_eligible", jBool r.underlyingEligible),
      ("underlying_credit_basis", jStr r.underlyingCreditBasis),
      ("eligible_underlying_cents", jNat r.eligibleUnderlyingCents),
      ("disallowed_underlying_tax_cents", jNat r.disallowedUnderlyingCents),
      ("eligible_top_up_cents", jNat r.eligibleTopUpCents),
      ("disallowed_top_up_cents", jNat r.disallowedTopUpCents),
      ("s50aa_minimization_applied", jBool r.s50aaMinimizationApplied),
      ("disallowed_non_minimized_cents", jNat r.disallowedNonMinimizedCents),
      ("foreign_tax_paid_cents", jNat ft),
      ("underlying_foreign_tax_cents", jNat und),
      ("claimable_foreign_tax_cents", jNat r.claimableForeignTaxCents),
      ("hk_tax_attributable_cents", jNat hk),
      ("adjusted_hk_tax_attributable_cents", jNat r.adjustedHkTaxAttributableCents),
      ("allowed_tax_credit_cents", jNat r.allowedTaxCreditCents),
      ("uncredited_excess_foreign_tax_cents", jNat r.uncreditedExcessForeignTaxCents),
      ("net_hk_tax_payable_cents", jNat r.netHkTaxPayableCents),
      ("s50_5_excess_deductible_against_income_cents", jOptNat r.s50_5ExcessDeductible?),
      ("s50_5_gross_down_applied", jBool r.s50_5GrossDownApplied),
      ("credit_carryforward_allowed", jBool false),
      ("cash_refund_of_excess_allowed", jBool false),
      ("s8_1a_c_exemption_available", jBool r.s8_1acExemptionAvailable),
      ("s16_1c_deduction_available", jBool r.s16_1cDeductionAvailable),
      ("s16_2j_blocks_deduction", jBool r.s16_2jBlocksDeduction),
      ("s16_2l_blocks_top_up_deduction", jBool r.s16_2lBlocksTopUpDeduction),
      ("section_references", jArr (refs.map jStr)),
      ("verification_tier", jStr tier),
      ("lean_theorems", jArr (thms.map jStr))
    ]
  | _ => .error "Expected 17 arguments for credit_cap_and_deduction"

def evalMode2Cli (rest : List String) : Except String String :=
  match rest with
  | [arrS, yaS, noticeS, claimS, holCsv, weatherCsv] => do
    let arr ← match parseArrangementType arrS with
      | some a =>
        match a with
        | .nonCdtaGeneral => .error "claim_window_s50_9 supports cdta_s50 or non_cdta_fsie_s50aaa"
        | _ => .ok a
      | none => .error s!"Invalid arrangement_type: {arrS}"
    let ya ← parseNatBounded yaS minSupportedYear maxSupportedYear "ya_start_year"
    if arr == .nonCdtaFsieS50aaa && ya < 2022 then
      throw "non_cdta_fsie_s50aaa s. 50AAA unilateral credit commenced 2023-01-01 (earliest YA 2022/23)."
    let notice? ← parseOptISOStrict noticeS
    match notice? with
    | some nd =>
      if decide (nd.toKey < (yaStartDate ya).toKey) then
        throw s!"hk_assessment_notice_date {nd.toISO} cannot precede start of YA {yaLabel ya} ({(yaStartDate ya).toISO})."
    | none => pure ()
    let claimDate ← match parseISOStrict claimS with
      | some d => .ok d
      | none => .error s!"Invalid claim_date: {claimS}"
    if decide (claimDate.toKey < (yaStartDate ya).toKey) then
      throw s!"claim_date {claimDate.toISO} cannot precede start of YA {yaLabel ya} ({(yaStartDate ya).toISO})."
    let holDays ← parseDateCsv holCsv "holidays"
    let wDays ← parseDateCsv weatherCsv "severe_weather_dates"
    if wDays.length > maxWeatherDates then
      throw s!"severe_weather_dates exceeds maxItems ({maxWeatherDates})."
    let r := evalClaimWindow ya notice? claimDate holDays wDays
    let refs :=
      match arr with
      | .cdtaS50 => ["Cap. 112 s. 50(9)", "Ord. No. 27 of 2018", "Cap. 1 s. 71(1)(b)"]
      | _ => ["Cap. 112 s. 50(9)", "Cap. 112 s. 50AAA", "Cap. 112 Sch. 54", "Cap. 1 s. 71(1)(b)"]
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr cap112S50RuleId),
      ("mode", jStr EvalMode.claimWindowS50_9.toSlug),
      ("ya_start_year", jNat ya),
      ("ya_label", jStr (yaLabel ya)),
      ("ya_end_date", jStr (yaEndDate ya).toISO),
      ("regime", jStr r.regime),
      ("arrangement_type", jStr arr.toSlug),
      ("hk_assessment_notice_date", jOptStr (notice?.map YMD.toISO)),
      ("claim_date", jStr claimDate.toISO),
      ("statutory_years_post_ya", jNat r.statutoryYearsPostYa),
      ("raw_primary_deadline", jStr r.rawPrimaryDeadline.toISO),
      ("primary_deadline", jStr r.primaryDeadline.toISO),
      ("assessment_notice_extension_applies", jBool r.extensionApplies),
      ("raw_secondary_6m_deadline", jOptStr (r.rawSecondary6mDeadline.map YMD.toISO)),
      ("secondary_6m_deadline", jOptStr (r.secondary6mDeadline.map YMD.toISO)),
      ("raw_effective_deadline", jStr r.rawEffectiveDeadline.toISO),
      ("effective_deadline", jStr r.effectiveDeadline.toISO),
      ("rollover_applied", jBool r.rolloverApplied),
      ("deadline_rule_used", jStr r.deadlineRuleUsed),
      ("claim_timely", jBool r.claimTimely),
      ("days_remaining_to_claim", jNat r.daysRemaining),
      ("days_overdue_to_claim", jNat r.daysOverdue),
      ("section_references", jArr (refs.map jStr)),
      ("verification_tier", jStr cap112S50VerificationTier),
      ("lean_theorems", jArr (mode2Theorems.map jStr))
    ]
  | _ => .error "Expected 6 arguments for claim_window_s50_9"

def evalMode3Cli (rest : List String) : Except String String :=
  match rest with
  | [dirS, yaS, adjS, actS, exS, excS, prosS, holCsv, weatherCsv] => do
    let dir ← match parseAdjustmentDirection dirS with
      | some d => .ok d
      | none => .error s!"Invalid adjustment_direction: {dirS}"
    let ya ← parseNatBounded yaS minSupportedYear maxSupportedYear "ya_start_year"
    let adjDate ← match parseISOStrict adjS with
      | some d => .ok d
      | none => .error s!"Invalid adjustment_date: {adjS}"
    let actDate ← match parseISOStrict actS with
      | some d => .ok d
      | none => .error s!"Invalid action_date: {actS}"
    if decide (actDate.toKey < adjDate.toKey) then
      throw s!"action_date {actDate.toISO} cannot precede adjustment_date {adjDate.toISO}."
    let ex ← parseNatBounded exS 0 maxAmountCentsBound "excess_relief_cents"
    if dir == .creditInsufficientIncreased && ex > 0 then
      throw "excess_relief_cents must be 0 when adjustment_direction is credit_insufficient_foreign_tax_increased."
    let exc ← parseBoolStrict excS "has_reasonable_excuse"
    let pros ← parseBoolStrict prosS "prosecuted"
    let holDays ← parseDateCsv holCsv "holidays"
    let wDays ← parseDateCsv weatherCsv "severe_weather_dates"
    if wDays.length > maxWeatherDates then
      throw s!"severe_weather_dates exceeds maxItems ({maxWeatherDates})."
    let r := evalAdjustment dir ya adjDate actDate ex exc pros holDays wDays
    let refs :=
      if r.s50aa_5NoticeRequired then
        ["Cap. 112 s. 50(10)", "Cap. 112 s. 50AA(5)", "Cap. 112 s. 80(2G)", "Cap. 112 s. 82A(1A)", "Cap. 112 s. 82A(7)", "Cap. 221 Sch. 8", "Cap. 1 s. 71(1)(b)"]
      else
        ["Cap. 112 s. 50(10)", "Cap. 1 s. 71(1)(b)"]
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr cap112S50RuleId),
      ("mode", jStr EvalMode.foreignTaxAdjustment.toSlug),
      ("ya_start_year", jNat ya),
      ("ya_label", jStr (yaLabel ya)),
      ("ya_end_date", jStr (yaEndDate ya).toISO),
      ("regime", jStr r.regime),
      ("adjustment_direction", jStr dir.toSlug),
      ("adjustment_date", jStr adjDate.toISO),
      ("action_date", jStr actDate.toISO),
      ("excess_relief_cents", jNat ex),
      ("has_reasonable_excuse", jBool exc),
      ("prosecuted", jBool pros),
      ("s50_10_raw_deadline", jStr r.s50_10RawDeadline.toISO),
      ("s50_10_deadline", jStr r.s50_10Deadline.toISO),
      ("s50_10_rollover_applied", jBool r.s50_10RolloverApplied),
      ("s50_10_within_window", jBool r.s50_10WithinWindow),
      ("s50_10_days_remaining", jNat r.s50_10DaysRemaining),
      ("s50_10_days_overdue", jNat r.s50_10DaysOverdue),
      ("s50aa_5_notice_required", jBool r.s50aa_5NoticeRequired),
      ("s50aa_5_raw_notice_deadline", jOptStr (r.s50aa_5RawNoticeDeadline.map YMD.toISO)),
      ("s50aa_5_notice_deadline", jOptStr (r.s50aa_5NoticeDeadline.map YMD.toISO)),
      ("s50aa_5_rollover_applied", jBool r.s50aa_5RolloverApplied),
      ("s50aa_5_notice_timely", jOptBool r.s50aa_5NoticeTimely),
      ("s50aa_5_days_remaining", jNat r.s50aa_5DaysRemaining),
      ("s50aa_5_days_overdue", jNat r.s50aa_5DaysOverdue),
      ("s50aa_5_pre_gazette_transition_note", jBool r.s50aa_5PreGazetteTransitionNote),
      ("s80_2g_offence_risk", jBool r.s80_2gOffenceRisk),
      ("s80_2g_max_fine_cents", jNat r.s80_2gMaxFineCents),
      ("s82a_1a_max_additional_tax_cents", jNat r.s82a_1aMaxAdditionalTaxCents),
      ("section_references", jArr (refs.map jStr)),
      ("verification_tier", jStr cap112S50VerificationTier),
      ("lean_theorems", jArr (mode3Theorems.map jStr))
    ]
  | _ => .error "Expected 9 arguments for foreign_tax_adjustment_s50_10_s50aa_5"

def evalCap112S50Cli (args : List String) : Except String String :=
  match args with
  | modeS :: rest =>
    match parseEvalMode modeS with
    | some .creditCapAndDeduction => evalMode1Cli rest
    | some .claimWindowS50_9 => evalMode2Cli rest
    | some .foreignTaxAdjustment => evalMode3Cli rest
    | none => .error s!"Invalid mode: {modeS}"
  | [] => .error "Missing mode argument"

def runCap112S50Cli (args : List String) : IO UInt32 := do
  match evalCap112S50Cli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap112-double-tax-credit", runCap112S50Cli)
]

end HKRules.Rules.IRD.DoubleTaxCreditS50
