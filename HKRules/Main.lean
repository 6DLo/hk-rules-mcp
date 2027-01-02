/-
  HKRules.Main
  Native CLI interface (`lake exe hk-rules`) invoked by:
  1. The stateless MCP / HTTP server (`hk-rules stamp|emp468|tax|nar1|visa|dps|rates ...`)
  2. The static GitHub Pages & `llms.txt` emitter (`hk-rules sample-grid`)
  3. The 5-gate CI referee (`hk-rules version`)
-/

import HKRules
import HKRulesRegistry

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.IRD.CarriedInterest2026
open HKRules.Rules.Cap117.StampDuty
open HKRules.Rules.Cap117.StampingRollover
open HKRules.Rules.Cap57.Continuous468
open HKRules.Rules.Cap622.AnnualReturn
open HKRules.Rules.IRD.Tax2026
open HKRules.Rules.ImmD.TalentVisas
open HKRules.Rules.Cap581.DepositProtection
open HKRules.Rules.IRD.FundRoundTrip2026
open HKRules.Rules.HKEX.Ch14Notifiable
open HKRules.Rules.Cap622.Sch3Reporting
open HKRules.Rules.Cap310.BusinessRegistration
open HKRules.Rules.Cap7.SduTenancy
open HKRules.Rules.Cap338.SmallClaims
open HKRules.Rules.Cap485.MpfContribution

private def parseNatStrict (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseSignedIntStrict (label s : String) : Except String Int :=
  let t := s.trimAscii.toString
  match t.splitOn "-" with
  | ["", magStr] =>
    if magStr.isEmpty then
      .error s!"Invalid signed integer for {label}: {s}"
    else
      match String.toNat? magStr with
      | some n => .ok (-(Int.ofNat n))
      | none => .error s!"Invalid signed integer for {label}: {s}"
  | [magStr] =>
    if magStr.isEmpty then
      .error s!"Invalid signed integer for {label}: {s}"
    else
      match String.toNat? magStr with
      | some n => .ok (Int.ofNat n)
      | none => .error s!"Invalid signed integer for {label}: {s}"
  | _ => .error s!"Invalid signed integer for {label}: {s}"

private def parseBool01Strict (label s : String) : Except String Bool :=
  match s.trimAscii.toString with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"Invalid 0/1 flag for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

/-- Issue #112/#114 refusal message for instruments executed before the 2025-02-26 schedule. -/
private def stampPre2025RefusalMsg (d : YMD) : String :=
  s!"hk_stamp_duty_eval covers instruments executed on or after 2025-02-26; execution_date {d.toISO} is earlier. Pre-2025-02-26 schedules (including the 22 Feb 2023 11:00 a.m. Scale 2 change, the Part 1 of Scale 1 / Scale 2 buyer-eligibility split and the pre-2023-11-17 stock duty rate) are not modelled. Use instrument_type='scale1_part2' for the historical Part 2 of Scale 1 schedule."

private def evalStampCli (kind : String) (centsStr dateStr extraStr : String) : Except String String := do
  let cents ← parseNatStrict "cents" centsStr
  let extraNat ← parseNatStrict "extra" extraStr
  let d ← parseIsoStrict "effective_date" dateStr
  if kind != "residential" && kind != "non_residential" && kind != "scale1_part2" && kind != "stock" && kind != "lease" then
    .error s!"Invalid stamp kind: {kind}"
  else if (kind == "residential" || kind == "non_residential") && decide (d.toKey < cap117Budget2025Cutoff.toKey) then
    -- Issue #112/#114: fail closed before the 2025-02-26 schedule (historical `scale1_part2` stays available).
    -- Stock and lease refuse through the verified `evalStockTransferOn?` / `evalLeaseDutyOn?` below.
    .error (stampPre2025RefusalMsg d)
  else
  let isPost2026 := YMD.le cap117Budget2026Cutoff d
  if kind == "residential" then
    let duty := if isPost2026 then evalScale2Post2026 cents else evalScale3Post2026 cents
    let oldDuty := evalScale3Post2026 cents
    let regime :=
      if isPost2026 then
        "Cap. 117 First Schedule Part 1 of Scale 1 / Scale 2 (effective >= 2026-02-26)"
      else
        "Cap. 117 First Schedule Scale 2 (2025-02-26 to 2026-02-25)"
    let band := if isPost2026 then describeScale2Post2026Band cents else "Pre-2026-02-26 Scale 2 (capped at 4.25%)"
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr "cap117.avd.residential"),
      ("effective_date_used", jStr d.toISO),
      ("regime_applied", jStr regime),
      ("consideration_cents", jNat cents),
      ("duty_cents", jNat duty),
      ("duty_hkd", jStr (formatHKD duty)),
      ("pre_20260226_duty_cents", jNat oldDuty),
      ("band_explanation", jStr band),
      ("lean_theorems", jArr [
        jStr "HKRules.Rules.Cap117.StampDuty.scale2Post2026_monotone",
        jStr "HKRules.Rules.Cap117.StampDuty.scale2Post2026_whole_dollar",
        jStr "HKRules.Rules.Cap117.StampDuty.scale2Post2026_all_12_handoffs_no_drop"
      ])
    ])
  else if kind == "non_residential" then
    let duty := evalScale3Post2026 cents
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr "cap117.avd.scale3_non_residential"),
      ("effective_date_used", jStr d.toISO),
      ("regime_applied", jStr "Cap. 117 First Schedule Scale 3 (effective >= 2026-02-26)"),
      ("consideration_cents", jNat cents),
      ("duty_cents", jNat duty),
      ("duty_hkd", jStr (formatHKD duty)),
      ("lean_theorems", jArr [
        jStr "HKRules.Rules.Cap117.StampDuty.scale3Post2026_monotone",
        jStr "HKRules.Rules.Cap117.StampDuty.scale2_ge_scale3_post2026"
      ])
    ])
  else if kind == "scale1_part2" then
    let duty := evalScale1Part2 cents
    let s3Duty := evalScale3Post2026 cents
    let band := describeScale1Part2Band cents
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr "cap117.avd.scale1_part2"),
      ("effective_date_used", jStr d.toISO),
      ("regime_applied", jStr "Historical Cap. 117 First Schedule Head 1(1)/(1A) Part 2 of Scale 1 (1.5% to 8.5%; 2013-02-23 to 2016-11-04 residential / 2013-02-23 to 2020-11-25 non-residential; repealed 2020-11-26)"),
      ("consideration_cents", jNat cents),
      ("duty_cents", jNat duty),
      ("duty_hkd", jStr (formatHKD duty)),
      ("scale3_duty_cents", jNat s3Duty),
      ("band_explanation", jStr band),
      ("lean_theorems", jArr [
        jStr "HKRules.Rules.Cap117.StampDuty.scale1Part2_whole_dollar",
        jStr "HKRules.Rules.Cap117.StampDuty.scale1Part2_govhk_schedule_benchmarks",
        jStr "HKRules.Rules.Cap117.StampDuty.scale1Part2_legco_rounding_1hkd_anomaly",
        jStr "HKRules.Rules.Cap117.StampDuty.scale1Part2_monotone",
        jStr "HKRules.Rules.Cap117.StampDuty.scale1Part2_monotone_hk10",
        jStr "HKRules.Rules.Cap117.StampDuty.scale1Part2_ge_scale3_above_6600hkd"
      ])
    ])
  else if kind == "stock" then
    match evalStockTransferOn? d cents extraNat with
    | none => .error (stampPre2025RefusalMsg d)
    | some br =>
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr "cap117.head2.stock_transfer"),
        ("verification_tier", jStr "tier3_lean4_proved"),
        ("effective_date_used", jStr d.toISO),
        ("regime_applied", jStr "Cap. 117 First Schedule Head 2 (0.1% bought + 0.1% sold rounded up to HK$1 + HK$5 transfer)"),
        ("tax_base_cents", jNat br.taxBaseCents),
        ("buyer_note_cents", jNat br.buyerNoteCents),
        ("seller_note_cents", jNat br.sellerNoteCents),
        ("instrument_cents", jNat br.instrumentCents),
        ("duty_cents", jNat br.totalCents),
        ("duty_hkd", jStr (formatHKD br.totalCents)),
        ("lean_theorems", jArr [
          jStr "HKRules.Rules.Cap117.StampDuty.stock_duty_two_notes_on_higher_of_price_and_value_plus_hk5",
          jStr "HKRules.Rules.Cap117.StampDuty.stock_note_0_1pct_of_base_rounded_up_to_hk1000",
          jStr "HKRules.Rules.Cap117.StampDuty.stock_per_note_rounding_dominates_combined_0_2pct",
          jStr "HKRules.Rules.Cap117.StampDuty.stock_duty_monotone_in_consideration_and_value",
          jStr "HKRules.Rules.Cap117.StampDuty.stock_lease_duty_date_invariant_from_2025_02_26"
        ])
      ])
  else
    match evalLeaseDutyOn? d (leaseBandOfCode extraNat) cents with
    | none => .error (stampPre2025RefusalMsg d)
    | some duty =>
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr "cap117.head1.lease"),
        ("verification_tier", jStr "tier3_lean4_proved"),
        ("effective_date_used", jStr d.toISO),
        ("regime_applied", jStr "Cap. 117 First Schedule Head 1(2) Lease Duty (0.25% / 0.5% / 1.0% rounded up to HK$1)"),
        ("rent_basis_cents", jNat cents),
        ("duty_cents", jNat duty),
        ("duty_hkd", jStr (formatHKD duty)),
        ("lean_theorems", jArr [
          jStr "HKRules.Rules.Cap117.StampDuty.lease_duty_is_band_rate_rounded_up_to_hk1",
          jStr "HKRules.Rules.Cap117.StampDuty.lease_band_codes_route_to_statutory_rates",
          jStr "HKRules.Rules.Cap117.StampDuty.lease_duty_monotone_in_rent_key_money_and_counterparts",
          jStr "HKRules.Rules.Cap117.StampDuty.lease_12_month_step_up_strict_iff_rent_over_hk200",
          jStr "HKRules.Rules.Cap117.StampDuty.lease_36_month_step_up_strict_iff_rent_over_hk100",
          jStr "HKRules.Rules.Cap117.StampDuty.stock_lease_duty_date_invariant_from_2025_02_26"
        ])
      ])

private def parseWeekPair (tok : String) : Except String WeekRecord :=
  match tok.trimAscii.toString.splitOn ":" with
  | [dStr, tStr] => do
    let d ← parseIsoStrict "week_end_date" dStr
    let t ← parseNatStrict "hours_tenths" tStr
    return { weekEndDate := d, tenths := t }
  | _ => .error s!"Invalid week record (expected YYYY-MM-DD:tenths): {tok}"

private def eval468Cli (spec : String) (priorStr : String) (priorHoursCsv : String := "") : Except String String := do
  let priorWeeks ← parseNatStrict "prior_weeks" priorStr
  let trimmed := spec.trimAscii.toString
  let parts := if trimmed.isEmpty then [] else trimmed.splitOn ","
  let recs ← parts.mapM parseWeekPair
  let hTrim := priorHoursCsv.trimAscii.toString
  let priorHoursList ←
    if hTrim.isEmpty then
      .ok []
    else
      (hTrim.splitOn ",").mapM (fun t => parseNatStrict "prior_week_hours_tenths" t)
  let priorHours : Array Nat := priorHoursList.toArray
  let summary := evaluateSchedule recs priorWeeks priorHours
  let legacy := evaluateLegacy418 recs
  .ok (jObj [
    ("ok", jBool true),
    ("rule_id", jStr "cap57.continuous_contract.468"),
    ("regime_applied", jStr "Cap. 57 First Schedule ('468' Rule effective 2026-01-18; '418' prior)"),
    ("weeks_evaluated", jNat recs.length),
    ("prior_employment_weeks", jNat priorWeeks),
    ("week_verdicts", jArr (summary.weekVerdicts.map jBool)),
    ("longest_consecutive_streak", jNat summary.longestConsecutiveStreak),
    ("current_consecutive_streak", jNat summary.currentConsecutiveStreak),
    ("is_continuous_contract", jBool summary.isContinuousContract),
    ("legacy_418_would_qualify", jBool legacy),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.Cap57.Continuous468.legacy18h_implies_post2026_17h",
      jStr "HKRules.Rules.Cap57.Continuous468.note1_first_three_weeks_exclusion_trap",
      jStr "HKRules.Rules.Cap57.Continuous468.rule468_rescues_week4_dip",
      jStr "HKRules.Rules.Cap57.Continuous468.straddle_cutoff_jan_18_2026",
      jStr "HKRules.Rules.Cap57.Continuous468.prior_week_hours_resolve_first_week_68h_window"
    ])
  ])

private def evalCarry2026Cli
    (flagsStr scopeStr targetStr otherStr dateStr empStr opexStr mgrAllocStr empAllocStr : String) :
    Except String String := do
  let flagsMask ← parseNatStrict "flags" flagsStr
  let scope ←
    if scopeStr == "whole_fund" then .ok WaterfallScope.wholeFund
    else if scopeStr == "pod" then .ok WaterfallScope.pod
    else .error s!"Invalid waterfall_scope: {scopeStr}"
  let d ← parseIsoStrict "accrual_date" dateStr
  let targetCents ← parseSignedIntStrict "target_pod_profit_cents" targetStr
  let otherCents ← parseSignedIntStrict "other_pods_net_cents" otherStr
  let empCount ← parseNatStrict "manager_hk_qualified_employees" empStr
  let opexCents ← parseNatStrict "manager_hk_opex_cents" opexStr
  let mgrAllocCents ← parseNatStrict "manager_carry_allocation_cents" mgrAllocStr
  let empAllocCents ← parseNatStrict "employee_carry_allocation_cents" empAllocStr
  let fbit (k : Nat) : Bool := ((flagsMask >>> k) &&& 1) == 1
  let inp : Carry2026Input := {
    isQualifyingFund := fbit 0
    isQualifyingPayer := fbit 1
    waterfallScope := scope
    targetPodProfitCents := targetCents
    otherPodsNetCents := otherCents
    hasNonDiscretionarySpecifiedRight := fbit 2
    hasSignificantNonAccrualRisk := fbit 3
    isAttributableToCapitalOrMgmtFeePool := fbit 4
    accrualDate := d
    managerIsQualifyingPerson := fbit 5
    managerHkQualifiedEmployees := empCount
    managerHkOpexCents := opexCents
    managerClaimsProfitsTaxConcession := fbit 6
    employeePerformsHkImServices := fbit 7
    paidViaEmployeeOwnedEntity := fbit 8
    managerCarryAllocationCents := mgrAllocCents
    employeeCarryAllocationCents := empAllocCents
  }
  let r := evalCarriedInterest2026 inp
  let reasonJson :=
    match r.disqualificationReason with
    | some s => jStr s
    | none => "null"
  .ok (jObj [
    ("ok", jBool true),
    ("rule_id", jStr "ird.cap112.sch16d_carry_2026"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("accrual_date", jStr d.toISO),
    ("waterfall_scope", jStr (if scope == .wholeFund then "whole_fund" else "pod")),
    ("eligible_carried_interest", jBool r.eligibleCarriedInterest),
    ("relevant_reference_profit_cents", toString r.relevantReferenceProfitCents),
    ("umbrella_fund_net_profit_cents", toString r.umbrellaFundNetProfitCents),
    ("manager_substance_passed", jBool r.managerSubstancePassed),
    ("employee_qualifies_for_salaries_concession", jBool r.employeeQualifiesForSalariesConcession),
    ("manager_profits_tax_exempt_cents", jNat r.managerProfitsTaxExemptCents),
    ("manager_taxable_carry_cents", jNat r.managerTaxableCarryCents),
    ("employee_salaries_tax_excluded_cents", jNat r.employeeSalariesTaxExcludedCents),
    ("employee_taxable_salaries_cents", jNat r.employeeTaxableSalariesCents),
    ("disqualification_reason", reasonJson),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.IRD.CarriedInterest2026.pod_carry_non_tainting",
      jStr "HKRules.Rules.IRD.CarriedInterest2026.gmt_employee_salaries_delinked",
      jStr "HKRules.Rules.IRD.CarriedInterest2026.pre_april_2025_accrual_zero",
      jStr "HKRules.Rules.IRD.CarriedInterest2026.carry_allocation_conservation",
      jStr "HKRules.Rules.IRD.CarriedInterest2026.employee_holdco_preserves_salaries_exclusion"
    ])
  ])

private def evalTaxCli (kind gStr mStr dStr aStr twoTierStr : String) (yaStr : String := "2026/27") :
    Except String String := do
  let some maxReduction := taxReductionMaxPerCaseForYear? yaStr
    | throw s!"Unsupported year_of_assessment: {yaStr}"
  let gross ← parseNatStrict "gross" gStr
  let mpf ← parseNatStrict "mpf" mStr
  let ded ← parseNatStrict "ded" dStr
  let allow ← parseNatStrict "allow" aStr
  let twoTier ← parseBool01Strict "two_tier" twoTierStr
  if kind == "salaries" then
    let (assessed, prog, std) := evalSalariesTaxPayableCents gross mpf ded allow
    let payable := evalTaxAfterReductionCents assessed maxReduction
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr "ird.salaries_tax.2026_27"),
      ("regime_applied", jStr "IRD 2025/26 & 2026/27 Salaries Tax (lower of 2%-17% progressive vs 15%/16% standard)"),
      ("year_of_assessment", jStr yaStr),
      ("tax_before_reduction_cents", jNat assessed),
      ("tax_reduction_maximum_per_case_cents", jNat maxReduction),
      ("tax_reduction_cents", jNat (evalOneOffReductionCents assessed maxReduction)),
      ("tax_payable_cents", jNat payable),
      ("tax_payable_hkd", jStr (formatHKD payable)),
      ("progressive_cents", jNat prog),
      ("standard_rate_cents", jNat std),
      ("standard_rate_capped", jBool (std < prog)),
      ("lean_theorems", jArr [
        jStr "HKRules.Rules.IRD.Tax2026.salaries_tax_never_exceeds_standard_rate",
        jStr "HKRules.Rules.IRD.Tax2026.salaries_progressive_monotone",
        jStr "HKRules.Rules.IRD.Tax2026.one_off_reduction_capped_and_final_tax_monotone",
        jStr "HKRules.Rules.IRD.SalariesDeductions.vhis_per_person_no_cross_subsidy",
        jStr "HKRules.Rules.IRD.SalariesDeductions.s26x_domestic_rent_newborn_and_cotenant_ceiling",
        jStr "HKRules.Rules.IRD.SalariesDeductions.s26za_newborn_ceiling_dominates_standard",
        jStr "HKRules.Rules.IRD.SalariesDeductions.concessionary_deductions_monotone_reduce_salaries_tax"
      ])
    ])
  else if kind == "profits" || kind == "profits_corp" then
    let tax := evalCorpProfitsTaxCents gross twoTier
    let flatTax := evalCorpProfitsTaxCents gross false
    let payable := evalTaxAfterReductionCents tax maxReduction
    let flatPayable := evalTaxAfterReductionCents flatTax maxReduction
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr "ird.profits_tax.corp_two_tier"),
      ("regime_applied", jStr "IRD Corporate Two-Tiered Profits Tax (8.25% first HK$2M / 16.5% excess)"),
      ("assessable_profits_cents", jNat gross),
      ("two_tier_elected", jBool twoTier),
      ("year_of_assessment", jStr yaStr),
      ("tax_before_reduction_cents", jNat tax),
      ("tax_reduction_maximum_per_case_cents", jNat maxReduction),
      ("tax_reduction_cents", jNat (evalOneOffReductionCents tax maxReduction)),
      ("tax_payable_cents", jNat payable),
      ("tax_payable_hkd", jStr (formatHKD payable)),
      ("two_tier_savings_cents", jNat (flatPayable - payable)),
      ("lean_theorems", jArr [
        jStr "HKRules.Rules.IRD.Tax2026.corp_profits_two_tier_le_flat",
        jStr "HKRules.Rules.IRD.Tax2026.one_off_reduction_capped_and_final_tax_monotone"
      ])
    ])
  else
    .error s!"Invalid tax kind: {kind}"

private def parseSpouseSpec (label spec : String) : Except String SpouseSalariesProfile :=
  match spec.trimAscii.toString.splitOn ":" with
  | [g, m, q, t, o, a] => do
    let gross ← parseNatStrict s!"{label}.gross" g
    let mpf ← parseNatStrict s!"{label}.mpf" m
    let qdap ← parseNatStrict s!"{label}.qdap" q
    let tvc ← parseNatStrict s!"{label}.tvc" t
    let other ← parseNatStrict s!"{label}.other" o
    let extra ← parseNatStrict s!"{label}.extra" a
    return {
      grossIncomeCents := gross
      mpfPaidCents := mpf
      qdapCents := qdap
      tvcCents := tvc
      otherDeductionsCents := other
      extraAllowancesCents := extra
    }
  | _ => .error s!"Invalid spouse spec for {label} (expected 6 colon-separated fields): {spec}"

private def resolveTaxJointYa (yaStr : String) : Except String (String × Nat) :=
  if yaStr == "2025/26" then
    .ok ("2025/26", basicAllowance2025Cents)
  else if yaStr == "2026/27" then
    .ok ("2026/27", basicAllowance2026Cents)
  else
    match String.toNat? yaStr.trimAscii.toString with
    | some c =>
      let yaLabel := if c == basicAllowance2025Cents then "2025/26" else "2026/27"
      .ok (yaLabel, c)
    | none => .error s!"Invalid year_of_assessment for tax-joint: {yaStr}"

private def evalTaxJointCli (yaStr s1Spec s2Spec : String) (paStr : String := "0") : Except String String := do
  let spouseSeparatePA ← parseBool01Strict "spouse_separate_personal_assessment" paStr
  let (yaLabel, basicAllow) ← resolveTaxJointYa yaStr
  let s1 ← parseSpouseSpec "spouse1" s1Spec
  let s2 ← parseSpouseSpec "spouse2" s2Spec
  let some maxPerCase := taxReductionMaxPerCaseForYear? yaLabel
    | throw s!"Invalid year_of_assessment for tax-joint: {yaLabel}"
  let rr := evalMarriedSalariesElectionReduced basicAllow maxPerCase s1 s2 spouseSeparatePA
  let r := rr.base
  .ok (jObj [
    ("ok", jBool true),
    ("rule_id", jStr "ird.salaries_tax.joint_qdap_2026"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("year_of_assessment", jStr yaLabel),
    ("basic_allowance_cents", jNat basicAllow),
    ("married_allowance_cents", jNat (2 * basicAllow)),
    ("spouse1_capped_qdap_tvc_cents", jNat r.spouse1CappedQdapTvcCents),
    ("spouse2_capped_qdap_tvc_cents", jNat r.spouse2CappedQdapTvcCents),
    ("spouse1_separate_tax_cents", jNat r.spouse1SeparateTaxCents),
    ("spouse2_separate_tax_cents", jNat r.spouse2SeparateTaxCents),
    ("separate_total_tax_cents", jNat r.separateTotalTaxCents),
    ("joint_net_income_cents", jNat r.jointNetIncomeCents),
    ("joint_progressive_tax_cents", jNat r.jointProgressiveTaxCents),
    ("joint_standard_tax_cents", jNat r.jointStandardTaxCents),
    ("joint_total_tax_cents", jNat r.jointTotalTaxCents),
    ("tax_reduction_maximum_per_case_cents", jNat maxPerCase),
    ("spouse1_tax_reduction_cents", jNat rr.spouse1TaxReductionCents),
    ("spouse2_tax_reduction_cents", jNat rr.spouse2TaxReductionCents),
    ("joint_tax_reduction_cents", jNat rr.jointTaxReductionCents),
    ("separate_total_tax_payable_cents", jNat rr.separateTotalTaxPayableCents),
    ("joint_total_tax_payable_cents", jNat rr.jointTotalTaxPayableCents),
    ("tax_reduction_cents", jNat rr.taxReductionCents),
    ("optimal_tax_cents", jNat rr.optimalTaxCents),
    ("joint_assessment_recommended", jBool rr.jointAssessmentRecommended),
    ("election_savings_cents", jNat rr.electionSavingsCents),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.IRD.Tax2026.qdap_tvc_shared_cap_bounded",
      jStr "HKRules.Rules.IRD.Tax2026.qdap_tvc_shared_cap_monotone",
      jStr "HKRules.Rules.IRD.Tax2026.married_couple_combined_qdap_tvc_le_120k",
      jStr "HKRules.Rules.IRD.Tax2026.optimal_joint_or_separate_le_separate",
      jStr "HKRules.Rules.IRD.Tax2026.joint_net_le_sum_separate_nets",
      jStr "HKRules.Rules.IRD.Tax2026.single_earner_separate_married_allowance_example",
      jStr "HKRules.Rules.IRD.Tax2026.reduced_optimal_le_reduced_separate_and_joint"
    ])
  ])

private def evalNar1Cli (catStr bandStr : String) : Except String String := do
  let cat ←
    if catStr == "public" then .ok CompanyCategory.publicWithShareCapital
    else if catStr == "guarantee" then .ok CompanyCategory.companyLimitedByGuarantee
    else if catStr == "private" then .ok CompanyCategory.privateWithShareCapital
    else .error s!"Invalid NAR1 company category: {catStr}"
  let bandIdx ← parseNatStrict "band" bandStr
  let band ←
    match bandIdx with
    | 0 => .ok DeliveryBand.within42Days
    | 1 => .ok DeliveryBand.over42DaysTo3Months
    | 2 => .ok DeliveryBand.over3MonthsTo6Months
    | 3 => .ok DeliveryBand.over6MonthsTo9Months
    | 4 => .ok DeliveryBand.over9Months
    | _ => .error s!"Invalid NAR1 band index (expected 0..4): {bandIdx}"
  let fee := evalNar1FeeCents cat band
  .ok (jObj [
    ("ok", jBool true),
    ("rule_id", jStr "cap622k.nar1.annual_return_fee"),
    ("regime_applied", jStr "Cap. 622 s.662 & Cap. 622K Form NAR1 escalating registration fee"),
    ("fee_cents", jNat fee),
    ("fee_hkd", jStr (formatHKD fee)),
    ("saturday_deadline_extends", jBool false),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.Cap622.AnnualReturn.nar1_saturday_does_not_extend",
      jStr "HKRules.Rules.Cap622.AnnualReturn.nar1_private_fee_monotone",
      jStr "HKRules.Rules.Cap622.AnnualReturn.nar1_public_fee_monotone"
    ])
  ])

private def parseIsoCsv (label csv : String) : Except String (List YMD) :=
  let trimmed := csv.trimAscii.toString
  if trimmed.isEmpty || trimmed == "-" || trimmed == "none" then
    .ok []
  else
    (trimmed.splitOn ",").mapM (fun tok => parseIsoStrict label tok)

private def evalStamping30dCli (anchorStr subStr holCsv weatherCsv : String) : Except String String := do
  let anchor ← parseIsoStrict "anchor_date" anchorStr
  let sub ← parseIsoStrict "submission_date" subStr
  let hols ← parseIsoCsv "holidays_csv" holCsv
  let weath ← parseIsoCsv "weather_csv" weatherCsv
  match evalStamping30d? anchor sub hols weath 366 with
  | some v =>
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr "cap117.stamping.30d_time_limit"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("regime_applied", jStr "Cap. 117 s.4 / Cap. 1 s.71(1)(b) / IRD Stamping Circular No. 02/2024"),
      ("anchor_date", jStr anchor.toISO),
      ("submission_date", jStr sub.toISO),
      ("raw_30d_due_date", jStr v.rawDue.toISO),
      ("effective_due_date", jStr v.effectiveDue.toISO),
      ("rollover_days", jNat v.rolloverDays),
      ("is_on_time", jBool v.isOnTime),
      ("lean_theorems", jArr [
        jStr "HKRules.Rules.Cap117.StampingRollover.stamping_rollover_idempotent_unblocked",
        jStr "HKRules.Rules.Cap117.StampingRollover.stamping_saturday_non_holiday_does_not_roll",
        jStr "HKRules.Rules.Cap117.StampingRollover.stamping_rollover_non_regressing_and_bounded",
        jStr "HKRules.Rules.Cap117.StampingRollover.stamping_rollover_lands_on_unblocked_day",
        jStr "HKRules.Rules.Cap117.StampingRollover.ird_circular_02_2024_christmas_weather_chain",
        jStr "HKRules.Rules.Cap117.StampingRollover.stamping_effective_due_is_first_eligible_day",
        jStr "HKRules.Rules.Cap117.StampingRollover.stamping_on_time_antitone_in_submission"
      ])
    ])
  | none =>
    .error "Deadline rollover exceeded 366 days."

private def evalVisaCli (scheme aStr bStr cStr dStr : String) : Except String String := do
  let a ← parseNatStrict "a" aStr
  let b ← parseNatStrict "b" bStr
  let c ← parseNatStrict "c" cStr
  let d ← parseNatStrict "d" dStr
  if scheme == "ttps" then
    let out := evalTtps a (b == 1) (c == 1) d
    let (elig, catName, months) :=
      match out with
      | .categoryA_36Months => (true, "Category A", 36)
      | .categoryB_24Months => (true, "Category B", 24)
      | .categoryC_24MonthsQuotaSubject => (true, "Category C (annual quota applies)", 24)
      | .ineligible => (false, "Ineligible", 0)
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr "immd.ttps.eligibility"),
      ("regime_applied", jStr "ImmD Top Talent Pass Scheme (Cat A HK$2.5M 36m / Cat B & C 24m)"),
      ("eligible", jBool elig),
      ("category", jStr catName),
      ("initial_stay_months", jNat months),
      ("lean_theorems", jArr [jStr "HKRules.Rules.ImmD.TalentVisas.ttps_catA_grants_36m_without_degree"])
    ])
  else if scheme == "qmas" then
    let bit (mask k : Nat) : Bool := ((mask >>> k) &&& 1) == 1
    let q : QmasCriteria12 := {
      c1_age18To50 := bit b 0
      c2_eligibleTopUniversityMasterOrDoctor := bit b 1
      c3_eligibleTopUniversityStemFocus := bit b 2
      c4_twoLanguagesProficientWrittenAndSpoken := bit b 3
      c5_englishProficientWrittenAndSpoken := bit b 4
      c6_fiveYearsGraduateExperience := bit b 5
      c7_threeYearsMncOrListedExperience := bit b 6
      c8_threeYearsDesignatedSectorTechFinanceTrade := bit b 7
      c9_twoYearsInternationalExperience := bit b 8
      c10_annualIncomeAtLeast1MHKD := bit b 9
      c11_ownsBusinessProfitAtLeast5MHKD := bit b 10
      c12_ownsListedCompany := bit b 11
    }
    let (elig, score) := evalQmasEligible (bit a 0) (bit a 1) (bit a 2) (bit a 3) q
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr "immd.qmas.gpt12"),
      ("regime_applied", jStr "ImmD Enhanced QMAS General Points Test (6-of-12 criteria threshold)"),
      ("eligible", jBool elig),
      ("criteria_met", jNat score),
      ("criteria_required", jNat 6),
      ("lean_theorems", jArr [jStr "HKRules.Rules.ImmD.TalentVisas.qmas_score_bounded"])
    ])
  else
    .error s!"Invalid visa scheme: {scheme}"

private def parseAccountKind (s : String) : Except String AccountKind :=
  match s.trimAscii.toString with
  | "savings" => .ok .savings
  | "current" => .ok .current
  | "time_deposit" => .ok .timeDeposit
  | "structured_deposit" => .ok .structuredDeposit
  | "bearer_or_offshore" => .ok .bearerOrOffshore
  | _ => .error s!"Invalid DPS account kind: {s}"

private def parseDpsAccount (tok : String) : Except String AccountEntry :=
  match tok.trimAscii.toString.splitOn ":" with
  | [balStr, kindStr, termStr, holdersStr] => do
    let bal ← parseNatStrict "balance_cents" balStr
    let kind ← parseAccountKind kindStr
    let term ← parseNatStrict "term_months" termStr
    let holders ← parseNatStrict "joint_holders" holdersStr
    return {
      balanceCents := bal
      kind := kind
      termMonths := term
      jointHolders := holders
    }
  | _ => .error s!"Invalid DPS account spec (expected bal:kind:term:holders): {tok}"

private def evalDpsCli (memberStr dateStr spec : String) : Except String String := do
  let isMember ← parseBool01Strict "is_scheme_member_bank" memberStr
  let d ← parseIsoStrict "evaluation_date" dateStr
  let isPost2024 := YMD.le cap581Dps800kCutoff d
  let isPost2016 := YMD.le { year := 2016, month := 3, day := 24 } d
  let trimmed := spec.trimAscii.toString
  let parts := if trimmed.isEmpty || trimmed == "none" then [] else trimmed.splitOn ","
  let accounts ← parts.mapM parseDpsAccount
  let summary := evalDepositProtection isMember d accounts
  let regime :=
    if isPost2024 then
      "Cap. 581 Deposit Protection Scheme (Amendment) Ordinance 2024 (HK$800,000 limit effective >= 2024-10-01; post-2016-03-24 gross-payout approach: liabilities owed to bank are not set off)"
    else if isPost2016 then
      "Cap. 581 Deposit Protection Scheme Ordinance (pre-2024-10-01 HK$500,000 historical limit; post-2016-03-24 gross-payout approach: liabilities owed to bank are not set off)"
    else
      "Cap. 581 Deposit Protection Scheme Ordinance (2011-01-01..2016-03-23 HK$500,000 historical limit; pre-2016-03-24 net set-off rules not modeled)"
  .ok (jObj [
    ("ok", jBool true),
    ("rule_id", jStr "cap581.dps.per_bank_compensation"),
    ("regime_applied", jStr regime),
    ("evaluation_date", jStr d.toISO),
    ("is_scheme_member_bank", jBool isMember),
    ("statutory_limit_cents", jNat summary.statutoryLimitCents),
    ("statutory_limit_hkd", jStr (formatHKD summary.statutoryLimitCents)),
    ("total_eligible_cents", jNat summary.totalEligibleCents),
    ("excluded_deposit_cents", jNat summary.excludedDepositCents),
    ("protected_payout_cents", jNat summary.protectedPayoutCents),
    ("protected_payout_hkd", jStr (formatHKD summary.protectedPayoutCents)),
    ("uninsured_excess_cents", jNat summary.uninsuredExcessCents),
    ("cap_binding", jBool summary.capBinding),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.Cap581.DepositProtection.dps_payout_le_statutory_limit",
      jStr "HKRules.Rules.Cap581.DepositProtection.dps_payout_le_eligible_principal",
      jStr "HKRules.Rules.Cap581.DepositProtection.dps_joint_equal_share_conservation",
      jStr "HKRules.Rules.Cap581.DepositProtection.dps_payout_monotone_in_eligible",
      jStr "HKRules.Rules.Cap581.DepositProtection.dps_over_60m_time_deposit_excluded",
      jStr "HKRules.Rules.Cap581.DepositProtection.dps_cutoff_2024_10_01_jump"
    ])
  ])

private def parseInvestorCategory (s : String) : Except String InvestorCategory :=
  match s.trimAscii.toString with
  | "hk_natural_person" => .ok .hkNaturalPerson
  | "exempt_fund_or_spe" => .ok .exemptFundOrSpe
  | "non_resident" => .ok .nonResident
  | "hk_resident_corp_or_trust" => .ok .hkResidentCorpOrTrust
  | _ => .error s!"Invalid investor_category: {s}"

private def evalRoundtrip2026Cli
    (catStr bpsStr flagsStr loanStr metalStr otherStr : String) : Except String String := do
  let cat ← parseInvestorCategory catStr
  let bps ← parseNatStrict "beneficial_interest_bps" bpsStr
  if bps > 10000 then
    .error s!"beneficial_interest_bps out of range (expected 0..10000): {bps}"
  let flagsMask ← parseNatStrict "flags" flagsStr
  let loanCents ← parseNatStrict "fund_loan_profit_cents" loanStr
  let metalCents ← parseNatStrict "fund_precious_metal_profit_cents" metalStr
  let otherCents ← parseNatStrict "fund_other_sch16c_profit_cents" otherStr
  let fbit (k : Nat) : Bool := ((flagsMask >>> k) &&& 1) == 1
  let inp : RoundTrip2026Input := {
    investorCategory := cat
    beneficialInterestBps := bps
    isAssociateOrController := fbit 0
    carriesOnHkFiInsurerOrMoneylenderBiz := fbit 1
    carriesOnHkBullionTradingBiz := fbit 2
    fundLoanProfitCents := loanCents
    fundPreciousMetalProfitCents := metalCents
    fundOtherSch16cProfitCents := otherCents
  }
  let r := evalFundRoundTrip2026 inp
  .ok (jObj [
    ("ok", jBool true),
    ("rule_id", jStr "ird.cap112.fund_roundtrip_2026"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("excluded_from_general_s20ax", jBool r.excludedFromGeneralS20ax),
    ("general_s20ax_triggered", jBool r.generalS20axTriggered),
    ("specific_loan_triggered", jBool r.specificLoanTriggered),
    ("specific_bullion_triggered", jBool r.specificBullionTriggered),
    ("deemed_loan_profit_cents", jNat r.deemedLoanProfitCents),
    ("deemed_bullion_profit_cents", jNat r.deemedBullionProfitCents),
    ("deemed_other_profit_cents", jNat r.deemedOtherProfitCents),
    ("total_deemed_assessable_cents", jNat r.totalDeemedAssessableCents),
    ("investor_total_share_cents", jNat r.investorTotalShareCents),
    ("investor_exempt_share_cents", jNat r.investorExemptShareCents),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.IRD.FundRoundTrip2026.natural_person_fund_of_one_zero_general_deeming",
      jStr "HKRules.Rules.IRD.FundRoundTrip2026.specific_loan_20pct_isolates_non_loan_sleeves",
      jStr "HKRules.Rules.IRD.FundRoundTrip2026.roundtrip_investor_deemed_le_share",
      jStr "HKRules.Rules.IRD.FundRoundTrip2026.roundtrip_single_taxation_upper_bound"
    ])
  ])

private def jRatioEval (r : RatioEval) : String :=
  if r.applicable then
    jObj [
      ("applicable", jBool true),
      ("numerator", jNat r.numerator),
      ("denominator", jNat r.denominator),
      ("ratio_bps_floor", jNat r.ratioBpsFloor),
      ("exact_divisible_bps", jBool r.exactDivisibleBps),
      ("ge_5pct", jBool r.ge5pct),
      ("ge_25pct", jBool r.ge25pct),
      ("ge_50pct", jBool r.ge50pct),
      ("ge_75pct", jBool r.ge75pct),
      ("ge_100pct", jBool r.ge100pct)
    ]
  else
    jObj [
      ("applicable", jBool false),
      ("reason", jStr r.reason)
    ]

private def parseTxType (s : String) : Except String TxType :=
  match s.trimAscii.toString with
  | "acquisition" => .ok .acquisition
  | "disposal" => .ok .disposal
  | _ => .error s!"Invalid transaction_type: {s}"

private def evalHkexCh14Cli
    (txTypeStr dateStr sAstStr iAstStr consStr mcapStr sFvStr sRevStr iRevStr : String)
    (pModeStr sProfStr iProfStr nShStr tShStr iShStr flagsStr : String) : Except String String := do
  let txType ← parseTxType txTypeStr
  let d ← parseIsoStrict "transaction_date" dateStr
  let subjAssets ← parseNatStrict "subject_assets_cents" sAstStr
  let issAssets ← parseNatStrict "issuer_total_assets_cents" iAstStr
  let cons ← parseNatStrict "consideration_cents" consStr
  let mcap ← parseNatStrict "issuer_market_cap_5d_avg_cents" mcapStr
  let subjFv ← parseNatStrict "subject_asset_fair_value_cents" sFvStr
  let subjRev ← parseNatStrict "subject_revenue_cents" sRevStr
  let issRev ← parseNatStrict "issuer_revenue_cents" iRevStr
  let profMode ← parseNatStrict "profit_mode" pModeStr
  if profMode > 2 then
    .error s!"Invalid profit_mode (expected 0..2): {profMode}"
  let subjProfNat ← parseNatStrict "subject_profits_cents" sProfStr
  let issProfNat ← parseNatStrict "issuer_profits_cents" iProfStr
  let newSh ← parseNatStrict "consideration_shares_issued" nShStr
  let treasSh ← parseNatStrict "treasury_shares_transferred" tShStr
  let issSh ← parseNatStrict "issuer_issued_shares_excl_treasury" iShStr
  let flagsMask ← parseNatStrict "flags" flagsStr
  let fbit (k : Nat) : Bool := ((flagsMask >>> k) &&& 1) == 1
  let pState : ProfitInputState :=
    if fbit 2 then .disregardedAnomalous
    else if profMode == 0 then .notProvided
    else if profMode == 1 then .lossOrZero
    else .positive subjProfNat issProfNat
  let inp : Ch14Input := {
    txType := txType
    txDate := d
    subjectAssetsCents := subjAssets
    issuerTotalAssetsCents := issAssets
    considerationCents := cons
    issuerMarketCap5dAvgCents := mcap
    subjectAssetFairValueCents := subjFv
    hasSignificantFvDisparity := fbit 0
    subjectRevenueCents := subjRev
    issuerRevenueCents := issRev
    revenueNotApplicable := fbit 1
    profitState := pState
    considerationSharesIssued := newSh
    treasurySharesTransferred := treasSh
    issuerIssuedSharesExclTreasury := issSh
    isOrdinaryCourseRevenueNature := fbit 3
  }
  let r := evalCh14 inp
  .ok (jObj [
    ("ok", jBool true),
    ("rule_id", jStr "hkex.mb_ch14.notifiable_size_tests"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("classification", jStr r.classification.toSlug),
    ("is_notifiable", jBool r.isNotifiable),
    ("announcement_required", jBool r.announcementRequired),
    ("circular_required", jBool r.circularRequired),
    ("shareholders_approval_required", jBool r.shareholdersApprovalRequired),
    ("effective_consideration_cents", jNat r.effectiveConsiderationCents),
    ("fv_disparity_override_applied", jBool r.fvDisparityOverrideApplied),
    ("highest_applicable_ratio", jStr r.highestApplicableRatio),
    ("highest_ratio_bps_floor", jNat r.highestRatioBpsFloor),
    ("applicable_ratio_count", jNat r.applicableRatioCount),
    ("exchange_consultation_or_alt_test_note", jBool r.exchangeConsultationOrAltTestNote),
    ("ratios", jObj [
      ("assets_ratio", jRatioEval r.assetsRatio),
      ("profits_ratio", jRatioEval r.profitsRatio),
      ("revenue_ratio", jRatioEval r.revenueRatio),
      ("consideration_ratio", jRatioEval r.considerationRatio),
      ("equity_capital_ratio", jRatioEval r.equityCapitalRatio)
    ]),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.HKEX.Ch14Notifiable.ch14_ratio_threshold_monotone",
      jStr "HKRules.Rules.HKEX.Ch14Notifiable.ch14_sub5pct_rounding_immunity",
      jStr "HKRules.Rules.HKEX.Ch14Notifiable.ch14_vsd_75pct_asymmetry_below_vsa_100pct",
      jStr "HKRules.Rules.HKEX.Ch14Notifiable.ch14_treasury_shares_sub5pct_triggers_share_transaction",
      jStr "HKRules.Rules.HKEX.Ch14Notifiable.ch14_fv_disparity_consideration_monotone",
      jStr "HKRules.Rules.HKEX.Ch14Notifiable.ch14_ordinary_course_revenue_always_exempt"
    ])
  ])

private def parseSch3EntityType (s : String) : Except String Sch3EntityType :=
  match s.trimAscii.toString with
  | "private" => .ok .privateCo
  | "guarantee" => .ok .guaranteeCo
  | "public_or_other" => .ok .publicOrOther
  | _ => .error s!"Invalid entity_type: {s}"

private def parsePriorQualRoute (s : String) : Except String PriorQualRoute :=
  match s.trimAscii.toString with
  | "none" => .ok .none
  | "small_private" => .ok .smallPrivate
  | "eligible_private" => .ok .eligiblePrivate
  | "small_guarantee" => .ok .smallGuarantee
  | "unanimous_s359_1_b" => .ok .unanimousS359_1_b
  | _ => .error s!"Invalid prior_year_qualification_route: {s}"

private def evalCap622Sch3Cli
    (entStr priorRouteStr revStr astStr empStr mStr voteStr flagsStr : String) : Except String String := do
  let ent ← parseSch3EntityType entStr
  let priorRoute ← parsePriorQualRoute priorRouteStr
  let rev ← parseNatStrict "annual_revenue_cents" revStr
  let ast ← parseNatStrict "total_assets_cents" astStr
  let emp ← parseNatStrict "average_employees" empStr
  let months ← parseNatStrict "accounting_period_months" mStr
  if months == 0 || months > 18 then
    .error s!"accounting_period_months out of range (expected 1..18): {months}"
  let voteBps ← parseNatStrict "member_approval_voting_bps" voteStr
  if voteBps > 10000 then
    .error s!"member_approval_voting_bps out of range (expected 0..10000): {voteBps}"
  let flagsMask ← parseNatStrict "flags" flagsStr
  let fbit (k : Nat) : Bool := ((flagsMask >>> k) &&& 1) == 1
  let inp : Sch3Input := {
    entityType := ent
    annualRevenueCents := rev
    totalAssetsCents := ast
    averageEmployees := emp
    accountingPeriodMonths := months
    isGroup := fbit 0
    isMemberOfCorporateGroup := fbit 1
    isIneligibleRegulatedEntity := fbit 2
    memberApprovalVotingBps := voteBps
    anyMemberVotedAgainstOrObjected := fbit 3
    unanimousWrittenMemberAgreement := fbit 4
    isFirstFinancialYear := fbit 5
    -- bit 6 reserved (formerly qualifiedInPriorYear, superseded by priorYearQualificationRoute)
    priorYearQualificationRoute := priorRoute
    priorYearSizeMetSmall := fbit 7
    priorYearSizeMetEligible := fbit 8
  }
  let r := evalCap622Sch3 inp
  .ok (jObj [
    ("ok", jBool true),
    ("rule_id", jStr "cap622.sch3.reporting_exemption"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("eligible", jBool r.eligible),
    ("qualification_route", jStr r.qualificationRoute),
    ("member_approval_required", jBool r.memberApprovalRequired),
    ("revenue_prorated_to_12m", jBool r.revenueProratedTo12m),
    ("small_2of3_criteria_passed", jNat r.small2of3CriteriaPassed),
    ("eligible_2of3_criteria_passed", jNat r.eligible2of3CriteriaPassed),
    ("two_year_transition_state", jStr r.twoYearTransitionState),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.Cap622.Sch3Reporting.sch3_regulated_or_public_always_ineligible",
      jStr "HKRules.Rules.Cap622.Sch3Reporting.sch3_small_private_antitone_in_metrics",
      jStr "HKRules.Rules.Cap622.Sch3Reporting.sch3_small_size_implies_eligible_size",
      jStr "HKRules.Rules.Cap622.Sch3Reporting.sch3_s360_single_objection_blocks_eligible_route",
      jStr "HKRules.Rules.Cap622.Sch3Reporting.sch3_s359_1_b_blocked_for_group_members",
      jStr "HKRules.Rules.Cap622.Sch3Reporting.sch3_two_year_grace_retains_single_spike_year",
      jStr "HKRules.Rules.Cap622.Sch3Reporting.sch3_non_small_prior_route_requires_two_consecutive_years"
    ])
  ])

private def jInt (z : Int) : String :=
  toString z

private def jOptStr (opt : Option String) : String :=
  match opt with
  | some s => jStr s
  | none => "null"

private def evalBrCli
    (scopeStr yearsStr modeStr commStr crSubStr : String) : Except String String := do
  let scope ←
    match scopeStr.trimAscii.toString with
    | "main" => .ok CertificateScope.main
    | "branch" => .ok CertificateScope.branch
    | _ => .error s!"Unsupported certificate_scope: {scopeStr}"
  let yearsNat ← parseNatStrict "validity_years" yearsStr
  let term ←
    match yearsNat with
    | 1 => .ok ValidityTerm.oneYear
    | 3 => .ok ValidityTerm.threeYears
    | _ => .error "validity_years must be 1 or 3."
  let mode ←
    match modeStr.trimAscii.toString with
    | "renewal_or_non_cr_new" => .ok ApplicationMode.renewalOrNonCrNew
    | "simultaneous_cr_incorporation" => .ok ApplicationMode.simultaneousCrIncorporation
    | _ => .error s!"Unsupported application_mode: {modeStr}"
  let commDate ← parseIsoStrict "commencement_date" commStr
  let crSubTrim := crSubStr.trimAscii.toString
  let crSubOpt ←
    if crSubTrim == "none" || crSubTrim.isEmpty then
      .ok none
    else
      (parseIsoStrict "cr_submission_date" crSubTrim).map some
  if mode == .simultaneousCrIncorporation then
    match crSubOpt with
    | none => .error "cr_submission_date is required for simultaneous_cr_incorporation."
    | some subDate =>
      if subDate.toKey > commDate.toKey then
        .error "cr_submission_date cannot be later than commencement_date."
      else
        pure ()
  let r := evalBusinessReg scope term mode commDate crSubOpt
  if r.governingDateUsed.toKey < 20230401 then
    .error "Pinned Cap. 310 BR fee table covers governing dates >= 2023-04-01."
  let baseFields : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr "cap310.br.fee_and_levy"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("regime_applied", jStr r.regimeApplied),
    ("certificate_scope", jStr r.certificateScope.toSlug),
    ("validity_years", jNat r.validityTerm.toYears),
    ("application_mode", jStr r.applicationMode.toSlug),
    ("governing_date_used", jStr r.governingDateUsed.toISO),
    ("fee_cents", jNat r.feeCents),
    ("pwif_levy_cents", jNat r.pwifLevyCents),
    ("total_payable_cents", jNat r.totalPayableCents),
    ("total_payable_hkd", jStr (formatHKD r.totalPayableCents))
  ]
  let warnFields : List (String × String) :=
    match r.staleWeightWarning with
    | some w => [("stale_weight_warning", jStr w)]
    | none => []
  let thmFields : List (String × String) := [
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.Cap310.BusinessRegistration.br_total_payable_conservation_and_branch_le_main",
      jStr "HKRules.Rules.Cap310.BusinessRegistration.pwif_levy_restored_2026_04_01_step",
      jStr "HKRules.Rules.Cap310.BusinessRegistration.pwif_3yr_waiver_step_monotonicity",
      jStr "HKRules.Rules.Cap310.BusinessRegistration.one_stop_cr_submission_date_straddle",
      jStr "HKRules.Rules.Cap310.BusinessRegistration.three_year_certificate_strict_savings_vs_3x_one_year"
    ])
  ]
  .ok (jObj (baseFields ++ warnFields ++ thmFields))

private def evalSduCli
    (firstRentStr indexBpsStr proposedRentStr officialBillStr tenantSumStr nonPermStr commStr : String) :
    Except String String := do
  let firstRent ← parseNatStrict "first_term_monthly_rent_cents" firstRentStr
  let indexBps ← parseSignedIntStrict "rvd_rent_index_change_bps" indexBpsStr
  if decide (indexBps < -10000) || decide (indexBps > 100000) then
    .error s!"rvd_rent_index_change_bps out of range (-10000..100000): {indexBps}"
  let proposedRent ← parseNatStrict "proposed_second_term_rent_cents" proposedRentStr
  let officialBill ← parseNatStrict "official_utility_bill_cents" officialBillStr
  let tenantSum ← parseNatStrict "sum_apportioned_tenant_utility_cents" tenantSumStr
  let nonPerm ← parseNatStrict "non_permitted_charges_cents" nonPermStr
  let cTrim := commStr.trimAscii.toString
  let commOpt ←
    if cTrim.isEmpty || cTrim == "none" || cTrim == "-" then
      .ok none
    else do
      let d ← parseIsoStrict "tenancy_commencement_date" cTrim
      if decide (d.toKey < cap7PartIvaCommencement.toKey) then
        .error "Cap. 7 Part IVA regulated SDU tenancies commenced on 2022-01-22."
      else
        .ok (some d)
  let inp : SduTenancyInput := {
    firstTermMonthlyRentCents := firstRent
    rvdRentIndexChangeBps := indexBps
    proposedSecondTermRentCents := proposedRent
    officialUtilityBillCents := officialBill
    sumApportionedTenantUtilityCents := tenantSum
    nonPermittedChargesCents := nonPerm
    tenancyCommencementDate := commOpt
  }
  let r := evalSduTenancy inp
  let baseFields : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr "cap7.part_iva.sdu_tenancy_control"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("regime_applied", jStr "Cap. 7 Part IVA Regulated Subdivided Unit Tenancy Control (s.120AAZE min(RVD index, +10%) rent cap, s.120AAZL prohibited fees & s.120AAZM zero-markup utility rule)"),
    ("first_term_monthly_rent_cents", jNat firstRent),
    ("rvd_rent_index_change_bps", jInt indexBps),
    ("control_percentage_bps", jInt r.controlPercentageBps),
    ("mandatory_reduction_applies", jBool r.mandatoryReductionApplies),
    ("max_permitted_second_term_rent_cents", jNat r.maxPermittedSecondTermRentCents),
    ("max_permitted_second_term_rent_hkd", jStr (formatHKD r.maxPermittedSecondTermRentCents)),
    ("proposed_second_term_rent_cents", jNat proposedRent),
    ("is_rent_compliant", jBool r.isRentCompliant),
    ("rent_excess_cents", jNat r.rentExcessCents),
    ("is_utility_compliant", jBool r.isUtilityCompliant),
    ("utility_overcharge_cents", jNat r.utilityOverchargeCents),
    ("ar2_notice_due_date", jOptStr (r.ar2NoticeDueDate.map YMD.toISO)),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.Cap7.SduTenancy.s120aaze_second_term_rent_never_exceeds_plus_10pct",
      jStr "HKRules.Rules.Cap7.SduTenancy.s120aaze_negative_index_mandates_rent_reduction",
      jStr "HKRules.Rules.Cap7.SduTenancy.s120aaze_max_rent_monotone_in_first_rent_and_index",
      jStr "HKRules.Rules.Cap7.SduTenancy.s120aazl_s120aazm_zero_markup_utility_compliance_iff",
      jStr "HKRules.Rules.Cap7.SduTenancy.s120aazt_ar2_deadline_exact_60_days"
    ])
  ]
  let fields :=
    match r.staleWeightWarning with
    | some w => baseFields ++ [("stale_weight_warning", jStr w)]
    | none => baseFields
  .ok (jObj fields)

private def evalSctCli
    (claimStr causeStr flagsStr witnessStr : String) : Except String String := do
  let claimCents ← parseNatStrict "claim_amount_cents" claimStr
  if claimCents == 0 then
    .error "claim_amount_cents must be a positive integer."
  let cause ←
    match parseCauseOfAction causeStr with
    | some c => .ok c
    | none => .error s!"Unsupported cause_of_action: {causeStr}"
  let flags ← parseNatStrict "flags_mask" flagsStr
  let witnessCount ← parseNatStrict "witness_summons_count" witnessStr
  if witnessCount > 100 then
    .error "witness_summons_count must be in 0..100."
  let abandon := (flags &&& 1) != 0
  let isSplit := (flags &&& 2) != 0
  let r := evalSmallClaims {
    claimAmountCents := claimCents
    causeOfAction := cause
    abandonExcessTo75k := abandon
    isSplitFromLargerCause := isSplit
    witnessSummonsCount := witnessCount
  }
  let baseFields : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr "cap338.sct.jurisdiction_and_fees"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("regime_applied", jStr sctRegimeApplied),
    ("within_jurisdiction", jBool r.withinJurisdiction),
    ("disqualification_reason", jOptStr r.disqualificationReason),
    ("claim_amount_cents", jNat r.claimAmountCents),
    ("effective_claim_cents", jNat r.effectiveClaimCents),
    ("abandoned_excess_cents", jNat r.abandonedExcessCents),
    ("filing_fee_cents", jNat r.filingFeeCents),
    ("filing_fee_hkd", jStr (formatHKD r.filingFeeCents)),
    ("witness_summons_fee_cents", jNat r.witnessSummonsFeeCents),
    ("total_initial_fee_cents", jNat r.totalInitialFeeCents),
    ("total_initial_fee_hkd", jStr (formatHKD r.totalInitialFeeCents)),
    ("legal_representation_permitted", jBool r.legalRepresentationPermitted),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.Cap338.SmallClaims.sct_claim_conservation_and_75k_ceiling",
      jStr "HKRules.Rules.Cap338.SmallClaims.s8_anti_splitting_overrides_s9_abandonment",
      jStr "HKRules.Rules.Cap338.SmallClaims.cap338b_filing_fee_monotone_and_bounded",
      jStr "HKRules.Rules.Cap338.SmallClaims.s9_abandonment_rescues_over_75k_at_max_tier",
      jStr "HKRules.Rules.Cap338.SmallClaims.s19_legal_representation_unconditionally_false"
    ])
  ]
  let fields :=
    match r.staleWeightWarning with
    | some w => baseFields ++ [("stale_weight_warning", jStr w)]
    | none => baseFields
  .ok (jObj fields)

private def evalMpfCli (incomeStr periodStr startStr : String) : Except String String := do
  let incomeCents ← parseNatStrict "monthly_relevant_income_cents" incomeStr
  let periodDt ← parseIsoStrict "contribution_period_start_date" periodStr
  let trimmedStart := startStr.trimAscii.toString
  let startOpt ←
    if trimmedStart.isEmpty || trimmedStart == "none" || trimmedStart == "null" || trimmedStart == "-" then
      .ok none
    else do
      let d ← parseIsoStrict "employment_start_date" trimmedStart
      if !YMD.le (periodMonthStart d) (periodMonthStart periodDt) then
        .error "contribution_period_start_date cannot precede employment_start_date's calendar month."
      else
        .ok (some d)
  let r := evalMpf incomeCents periodDt startOpt
  let baseFields : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr "cap485.mpfso.mandatory_contribution"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("regime_applied", jStr mpfRegimeApplied),
    ("relevant_income_cents", jNat r.relevantIncomeCents),
    ("employment_start_date", jOptStr (r.employmentStartDate.map YMD.toISO)),
    ("contribution_period", jStr r.contributionPeriod.toISO),
    ("employee_contribution_holiday", jBool r.employeeContributionHoliday),
    ("employee_contributions_resume", jOptStr (r.employeeContributionsResume.map YMD.toISO)),
    ("employee_mandatory_contribution_cents", jNat r.employeeMandatoryContributionCents),
    ("employer_mandatory_contribution_cents", jNat r.employerMandatoryContributionCents),
    ("total_mandatory_contribution_cents", jNat r.totalMandatoryContributionCents),
    ("employee_mandatory_contribution_hkd", jStr (formatHKD r.employeeMandatoryContributionCents)),
    ("employer_mandatory_contribution_hkd", jStr (formatHKD r.employerMandatoryContributionCents)),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.Cap485.MpfContribution.mpf_contributions_bounded_by_1500_hkd",
      jStr "HKRules.Rules.Cap485.MpfContribution.mpf_employer_and_employee_monotone_in_income",
      jStr "HKRules.Rules.Cap485.MpfContribution.mpf_below_7100_exempts_employee_not_employer",
      jStr "HKRules.Rules.Cap485.MpfContribution.s7a7_30day_holiday_asymmetrical_employer_unaffected",
      jStr "HKRules.Rules.Cap485.MpfContribution.mpfa_jan16_vs_jan02_calendar_month_boundary"
    ])
  ]
  let allFields :=
    match r.staleWeightWarning with
    | some w => baseFields ++ [("stale_weight_warning", jStr w)]
    | none => baseFields
  .ok (jObj allFields)


private def jOptNat (opt : Option Nat) : String :=
  match opt with
  | some n => jNat n
  | none => "null"

open HKRules.Rules.IRD.FundTransition2026 in
private def evalFundTransition2026Cli
    (regimeStr yoaStr accrualStr flagsStr noticeStr evalStr empsStr opexStr : String) :
    Except String String := do
  let regime ←
    match parseTransitionRegime regimeStr with
    | some r => .ok r
    | none => .error s!"Unsupported regime: {regimeStr}"
  let (yoaStart, yoaNorm) ←
    match parseYoaStartYear yoaStr with
    | some pair => .ok pair
    | none => .error s!"Invalid year_of_assessment: {yoaStr}"
  let accrualDt ← parseIsoStrict "accrual_date" accrualStr
  let flags ← parseNatStrict "flags_mask" flagsStr
  if flags > 3 then
    .error s!"flags_mask out of range (expected 0..3): {flags}"
  let returnFiled := (flags &&& 1) != 0
  let assessmentIssued := (flags &&& 2) != 0
  if assessmentIssued && !returnFiled then
    .error "assessment_issued cannot be True when return_filed is False."
  let evalDt ← parseIsoStrict "evaluation_date" evalStr
  let nTrim := noticeStr.trimAscii.toString
  let noticeOpt ←
    if nTrim.isEmpty || nTrim == "none" || nTrim == "null" || nTrim == "-" then
      .ok none
    else
      (parseIsoStrict "assessment_notice_date" nTrim).map some
  if assessmentIssued then
    match noticeOpt with
    | none => .error "assessment_notice_date is required when assessment_issued is True."
    | some nDt =>
      if evalDt.toKey < nDt.toKey then
        .error "evaluation_date cannot precede assessment_notice_date."
      else
        pure ()
  let emps ← parseNatStrict "hk_qualified_employees" empsStr
  let opex ← parseNatStrict "hk_annual_opex_cents" opexStr
  let r := evalFundTransition2026 {
    regime := regime
    yoaStart := yoaStart
    yoaStr := yoaNorm
    accrualDate := accrualDt
    returnFiled := returnFiled
    assessmentIssued := assessmentIssued
    assessmentNoticeDate := noticeOpt
    evaluationDate := evalDt
    hkQualifiedEmployees := emps
    hkAnnualOpexCents := opex
  }
  let baseFields : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr "ird.cap112.fund_transition_2026"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.IRD.FundTransition2026.pre_april_2025_carry_accrual_excluded",
      jStr "HKRules.Rules.IRD.FundTransition2026.ufe_substance_deferred_until_yoa_2027_28",
      jStr "HKRules.Rules.IRD.FundTransition2026.carry_and_fihv_substance_active_from_yoa_2025_26",
      jStr "HKRules.Rules.IRD.FundTransition2026.s64_one_month_clamped_deadline_routing",
      jStr "HKRules.Rules.IRD.FundTransition2026.transition_action_partition_exhaustive"
    ]),
    ("regime_applied", jStr r.regimeApplied),
    ("regime", jStr r.regime.toSlug),
    ("year_of_assessment", jStr r.yearOfAssessment),
    ("accrual_date", jStr r.accrualDate.toISO),
    ("evaluation_date", jStr r.evaluationDate.toISO),
    ("pre_commencement_excluded", jBool r.preCommencementExcluded),
    ("substance_enforced_for_yoa", jBool r.substanceEnforcedForYoa),
    ("substance_satisfied", jBool r.substanceSatisfied),
    ("hk_qualified_employees", jNat r.hkQualifiedEmployees),
    ("hk_annual_opex_cents", jNat r.hkAnnualOpexCents),
    ("hk_annual_opex_hkd", jStr r.hkAnnualOpexHkd),
    ("ird_reporting_required", jBool r.irdReportingRequired),
    ("s64_objection_deadline_date", jOptStr (r.s64ObjectionDeadlineDate.map YMD.toISO)),
    ("within_s64_objection_window", jBool r.withinS64ObjectionWindow),
    ("recommended_action", jStr r.recommendedAction.toSlug)
  ]
  let allFields :=
    match r.staleWeightWarning with
    | some w => baseFields ++ [("stale_weight_warning", jStr w)]
    | none => baseFields
  .ok (jObj allFields)

open HKRules.Rules.IRD.MachineryDepreciation in
private def evalDepreciationCli
    (treatStr leasedStr fbRateStr openWdvStr additionsStr disposalStr : String) :
    Except String String := do
  let treat ←
    match parseAssetTreatment treatStr with
    | some t => .ok t
    | none => .error s!"Unsupported asset_treatment: {treatStr}"
  let leased ← parseBool01Strict "is_leased_out" leasedStr
  let fbRateNat ← parseNatStrict "fallback_pool_rate_pct" fbRateStr
  let fbRate ←
    match parsePoolRatePct fbRateNat with
    | some r => .ok r
    | none => .error "fallback_pool_rate_pct must be one of (10, 20, 30)."
  let openWdv ← parseNatStrict "opening_wdv_cents" openWdvStr
  let additions ← parseNatStrict "qualifying_additions_cents" additionsStr
  let disposal ← parseNatStrict "disposal_proceeds_cents" disposalStr
  let inp : DepreciationInput := {
    assetTreatment := treat
    isLeasedOut := leased
    fallbackPoolRate := fbRate
    openingWdvCents := openWdv
    qualifyingAdditionsCents := additions
    disposalProceedsCents := disposal
  }
  validateDepreciationInput inp
  let r := evalDepreciation inp
  let baseFields : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr "cap112.part6.machinery_depreciation"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.IRD.MachineryDepreciation.depreciation_pool_basis_conservation",
      jStr "HKRules.Rules.IRD.MachineryDepreciation.year1_reducing_balance_64_68_72_never_additive",
      jStr "HKRules.Rules.IRD.MachineryDepreciation.balancing_charge_and_closing_wdv_complementary",
      jStr "HKRules.Rules.IRD.MachineryDepreciation.s16g_s16i_leased_out_routes_to_part6_pool"
    ]),
    ("regime_applied", jStr r.regimeApplied),
    ("asset_treatment", jStr r.assetTreatment.toSlug),
    ("is_leased_out", jBool r.isLeasedOut),
    ("pool_rate_applied_pct", jOptNat r.poolRateAppliedPct),
    ("immediate_writeoff_cents", jNat r.immediateWriteoffCents),
    ("initial_allowance_cents", jNat r.initialAllowanceCents),
    ("annual_allowance_cents", jNat r.annualAllowanceCents),
    ("total_deductible_allowance_cents", jNat r.totalDeductibleAllowanceCents),
    ("total_deductible_allowance_hkd", jStr (formatHKD r.totalDeductibleAllowanceCents)),
    ("balancing_charge_cents", jNat r.balancingChargeCents),
    ("closing_wdv_cents", jNat r.closingWdvCents),
    ("closing_wdv_hkd", jStr (formatHKD r.closingWdvCents))
  ]
  let allFields :=
    match r.staleWeightWarning with
    | some w => baseFields ++ [("stale_weight_warning", jStr w)]
    | none => baseFields
  .ok (jObj allFields)

open HKRules.Rules.IRD.Fihv2026 in
private def evalFihv2026Cli
    (famBpsStr charBpsStr fihvCntStr currNavStr p1NavStr p2NavStr empsStr opexStr nonBulProfStr bulProfStr ovProfStr bulBpsStr bulAssocStr : String) :
    Except String String := do
  let famBps ← parseNatStrict "family_ownership_bps" famBpsStr
  let charBps ← parseNatStrict "s88_charity_ownership_bps" charBpsStr
  let fihvCnt ← parseNatStrict "fihv_count_under_sfo" fihvCntStr
  let currNav ← parseNatStrict "current_nav_cents" currNavStr
  let p1Nav ← parseNatStrict "prior_yr1_nav_cents" p1NavStr
  let p2Nav ← parseNatStrict "prior_yr2_nav_cents" p2NavStr
  let emps ← parseNatStrict "sfo_hk_qualified_employees" empsStr
  let opex ← parseNatStrict "sfo_hk_opex_cents" opexStr
  let nonBulProf ← parseNatStrict "hk_managed_sch16c_non_bullion_profit_cents" nonBulProfStr
  let bulProf ← parseNatStrict "hk_managed_precious_metals_profit_cents" bulProfStr
  let ovProf ← parseNatStrict "overseas_managed_sleeve_profit_cents" ovProfStr
  let bulBps ← parseNatStrict "hk_bullion_dealer_interest_bps" bulBpsStr
  let bulAssoc ← parseBool01Strict "hk_bullion_dealer_is_associate_or_controller" bulAssocStr
  let inp : Fihv2026Input := {
    familyOwnershipBps := famBps
    s88CharityOwnershipBps := charBps
    fihvCountUnderSfo := fihvCnt
    currentNavCents := currNav
    priorYr1NavCents := p1Nav
    priorYr2NavCents := p2Nav
    sfoHkQualifiedEmployees := emps
    sfoHkOpexCents := opex
    hkManagedSch16cNonBullionProfitCents := nonBulProf
    hkManagedPreciousMetalsProfitCents := bulProf
    overseasManagedSleeveProfitCents := ovProf
    hkBullionDealerInterestBps := bulBps
    hkBullionDealerIsAssociateOrController := bulAssoc
  }
  validateFihv2026Input inp
  let r := evalFihv2026 inp
  let baseFields : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr "ird.cap112.fihv_2026"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.IRD.Fihv2026.fihv_uncapped_precious_metals_and_no_5pct_taint_cliff",
      jStr "HKRules.Rules.IRD.Fihv2026.fihv_savr_3yr_lookback_rescues_drawdown",
      jStr "HKRules.Rules.IRD.Fihv2026.fihv_bullion_roundtrip_isolates_non_bullion_sleeve",
      jStr "HKRules.Rules.IRD.Fihv2026.fihv_overseas_sleeve_non_tainting",
      jStr "HKRules.Rules.IRD.Fihv2026.fihv_s88_charity_75_25_carveout_sound"
    ]),
    ("regime_applied", jStr fihvRegimeApplied),
    ("ownership_test_passed", jBool r.ownershipTestPassed),
    ("savr_240m_passed", jBool r.savr240mPassed),
    ("savr_3yr_max_nav_cents", jNat r.savr3yrMaxNavCents),
    ("sfo_substance_passed", jBool r.sfoSubstancePassed),
    ("fihv_cap_50_passed", jBool r.fihvCap50Passed),
    ("eligible", jBool r.eligible),
    ("fihv_exempt_profit_cents", jNat r.fihvExemptProfitCents),
    ("fihv_exempt_profit_hkd", jStr (formatHKD r.fihvExemptProfitCents)),
    ("overseas_non_exempt_sleeve_cents", jNat r.overseasNonExemptSleeveCents),
    ("bullion_roundtrip_attributed_cents", jNat r.bullionRoundtripAttributedCents),
    ("net_tax_free_profit_cents", jNat r.netTaxFreeProfitCents),
    ("net_tax_free_profit_hkd", jStr (formatHKD r.netTaxFreeProfitCents)),
    ("corporate_tax_saved_at_16_5pct_cents", jNat r.corporateTaxSavedAt165pctCents),
    ("corporate_tax_saved_at_16_5pct_hkd", jStr (formatHKD r.corporateTaxSavedAt165pctCents))
  ]
  let allFields :=
    match r.staleWeightWarning with
    | some w => baseFields ++ [("stale_weight_warning", jStr w)]
    | none => baseFields
  .ok (jObj allFields)

open HKRules.Rules.IRD.Ufe2026 in
private def evalUfe2026Cli
    (vehStr flagsStr yoaStr directNavStr speNavStr speBpsStr prior2yNavStr qifInvStr qifExtBpsStr origBpsStr empsStr opexStr coreProfStr commProfStr commVolStr totCommVolStr hkPropProfStr ovProfStr speProfStr : String) :
    Except String String := do
  let veh ←
    match parseVehicleType vehStr with
    | some v => .ok v
    | none => .error s!"Unsupported vehicle_type: {vehStr}"
  let flags ← parseNatStrict "flags_mask" flagsStr
  if flags > 7 then
    .error s!"flags_mask out of range (expected 0..7): {flags}"
  let invCtrl := (flags &&& 1) != 0
  let sfoMgr := (flags &&& 2) != 0
  let speCtrl := (flags &&& 4) != 0
  let (yoaStart, yoaNorm) ←
    match parseUfeYoaYear yoaStr with
    | some pair => .ok pair
    | none => .error s!"Invalid year_of_assessment: {yoaStr}"
  let directNav ← parseNatStrict "direct_sch16c_nav_cents" directNavStr
  let speNav ← parseNatStrict "spe_sch16c_nav_cents" speNavStr
  let speBps ← parseNatStrict "fund_spe_ownership_bps" speBpsStr
  let prior2yNav ← parseNatStrict "prior_2yr_max_savr_nav_cents" prior2yNavStr
  let qifInv ← parseNatStrict "perpetual_24m_investor_count" qifInvStr
  let qifExtBps ← parseNatStrict "perpetual_24m_external_commitment_bps" qifExtBpsStr
  let origBps ← parseNatStrict "originator_net_proceeds_bps" origBpsStr
  let emps ← parseNatStrict "hk_qualified_employees" empsStr
  let opex ← parseNatStrict "hk_annual_opex_cents" opexStr
  let coreProf ← parseNatStrict "hk_managed_core_sch16c_profit_cents" coreProfStr
  let commProf ← parseNatStrict "physical_commodity_profit_cents" commProfStr
  let commVol ← parseNatStrict "physical_commodity_volume_cents" commVolStr
  let totCommVol ← parseNatStrict "total_commodity_and_deriv_volume_cents" totCommVolStr
  let hkPropProf ← parseNatStrict "hk_property_trading_profit_cents" hkPropProfStr
  let ovProf ← parseNatStrict "overseas_managed_sleeve_profit_cents" ovProfStr
  let speProf ← parseNatStrict "spe_hk_sch16c_profit_cents" speProfStr
  let inp : Ufe2026Input := {
    vehicleType := veh
    investorsHaveDayToDayControl := invCtrl
    managedBySfoSpecifiedPerson := sfoMgr
    yoaStart := yoaStart
    yoaStr := yoaNorm
    directSch16cNavCents := directNav
    speSch16cNavCents := speNav
    fundSpeOwnershipBps := speBps
    prior2yrMaxSavrNavCents := prior2yNav
    perpetual24mInvestorCount := qifInv
    perpetual24mExternalCommitmentBps := qifExtBps
    originatorNetProceedsBps := origBps
    hkQualifiedEmployees := emps
    hkAnnualOpexCents := opex
    hkManagedCoreSch16cProfitCents := coreProf
    physicalCommodityProfitCents := commProf
    physicalCommodityVolumeCents := commVol
    totalCommodityAndDerivVolumeCents := totCommVol
    hkPropertyTradingProfitCents := hkPropProf
    overseasManagedSleeveProfitCents := ovProf
    speHkSch16cProfitCents := speProf
    speCoinvestorsHaveDayToDayControl := speCtrl
  }
  validateUfe2026Input inp
  let r := evalUfe2026 inp
  let baseFields : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr "ird.cap112.ufe_2026"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.IRD.Ufe2026.ufe_profit_partition_conservation",
      jStr "HKRules.Rules.IRD.Ufe2026.s20amb_fund_of_one_savr_spe_lookthrough_gate",
      jStr "HKRules.Rules.IRD.Ufe2026.s20an6_perpetual_qif_originator_30pct_cap_enforced",
      jStr "HKRules.Rules.IRD.Ufe2026.ufe_spe_100pct_exemption_without_equity_proration",
      jStr "HKRules.Rules.IRD.Ufe2026.ufe_core_sleeve_isolated_from_commodity_property_overseas"
    ]),
    ("regime_applied", jStr r.regimeApplied),
    ("vehicle_type", jStr r.vehicleType.toSlug),
    ("year_of_assessment", jStr r.yearOfAssessment),
    ("is_valid_fund", jBool r.isValidFund),
    ("is_excepted_fund", jBool r.isExceptedFund),
    ("savr_effective_nav_cents", jNat r.savrEffectiveNavCents),
    ("savr_passed", jBool r.savrPassed),
    ("substance_required", jBool r.substanceRequired),
    ("substance_passed", jBool r.substancePassed),
    ("incidental_commodity_15pct_passed", jBool r.incidentalCommodity15pctPassed),
    ("ufe_eligible", jBool r.ufeEligible),
    ("fund_exempt_profit_cents", jNat r.fundExemptProfitCents),
    ("fund_exempt_profit_hkd", jStr r.fundExemptProfitHkd),
    ("spe_exempt_profit_cents", jNat r.speExemptProfitCents),
    ("spe_exempt_profit_hkd", jStr r.speExemptProfitHkd),
    ("non_exempt_profit_cents", jNat r.nonExemptProfitCents),
    ("disqualification_reason", jOptStr (r.disqualificationReason.map UfeDisqualification.toSlug))
  ]
  let allFields :=
    match r.staleWeightWarning with
    | some w => baseFields ++ [("stale_weight_warning", jStr w)]
    | none => baseFields
  .ok (jObj allFields)

private def emitBoundaryGrid : String :=
  let pricesHKD : List Nat := [
    3000000, 4000000, 4200000, 4323780, 4500000, 4600000, 4935480,
    6000000, 6642860, 9000000, 10080000, 20000000, 21739120,
    50000000, 100000000, 105000000, 109574470, 110000000
  ]
  let rows := pricesHKD.map (fun hkdVal =>
    let c := hkd hkdVal
    let s2 := evalScale2Post2026 c
    let s3 := evalScale3Post2026 c
    jObj [
      ("price_hkd", jNat hkdVal),
      ("scale2_2026_hkd", jNat (s2 / 100)),
      ("scale3_or_pre2026_hkd", jNat (s3 / 100)),
      ("delta_2026_hkd", jNat ((s2 - s3) / 100)),
      ("band", jStr (describeScale2Post2026Band c))
    ])
  jObj [("stamp_duty_grid", jArr rows)]

private def runCliResult (res : Except String String) : IO UInt32 := do
  match res with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runUsageError (cmd : String) : IO UInt32 := do
  IO.eprintln s!"Usage: hk-rules {cmd} ..."
  return 1

private def hexDigitVal (c : Char) : Except String Nat :=
  let n := c.val.toNat
  if n >= 48 && n <= 57 then .ok (n - 48)
  else if n >= 65 && n <= 70 then .ok (n - 55)
  else if n >= 97 && n <= 102 then .ok (n - 87)
  else .error s!"Invalid hex digit in \\u escape: {c}"

private def parseJsonHex4Nat (c1 c2 c3 c4 : Char) : Except String Nat := do
  let d1 ← hexDigitVal c1
  let d2 ← hexDigitVal c2
  let d3 ← hexDigitVal c3
  let d4 ← hexDigitVal c4
  .ok ((((d1 * 16 + d2) * 16) + d3) * 16 + d4)

private def parseJsonStringAux : List Char → List Char → Except String (String × List Char)
  | [], _ => .error "Unterminated string in batch JSON"
  | '"' :: rest, acc => .ok (String.ofList acc.reverse, rest)
  | '\\' :: '"' :: rest, acc => parseJsonStringAux rest ('"' :: acc)
  | '\\' :: '\\' :: rest, acc => parseJsonStringAux rest ('\\' :: acc)
  | '\\' :: '/' :: rest, acc => parseJsonStringAux rest ('/' :: acc)
  | '\\' :: 'b' :: rest, acc => parseJsonStringAux rest (Char.ofNat 8 :: acc)
  | '\\' :: 'f' :: rest, acc => parseJsonStringAux rest (Char.ofNat 12 :: acc)
  | '\\' :: 'n' :: rest, acc => parseJsonStringAux rest ('\n' :: acc)
  | '\\' :: 'r' :: rest, acc => parseJsonStringAux rest ('\r' :: acc)
  | '\\' :: 't' :: rest, acc => parseJsonStringAux rest ('\t' :: acc)
  | '\\' :: 'u' :: c1 :: c2 :: c3 :: c4 :: rest, acc => do
    let code ← parseJsonHex4Nat c1 c2 c3 c4
    if code >= 0xD800 && code <= 0xDBFF then
      match rest with
      | '\\' :: 'u' :: l1 :: l2 :: l3 :: l4 :: rest2 =>
        let lo ← parseJsonHex4Nat l1 l2 l3 l4
        if lo >= 0xDC00 && lo <= 0xDFFF then
          let scalar := 0x10000 + (code - 0xD800) * 1024 + (lo - 0xDC00)
          parseJsonStringAux rest2 (Char.ofNat scalar :: acc)
        else
          .error "Invalid low surrogate in batch JSON string"
      | _ => .error "Unpaired high surrogate in batch JSON string"
    else if code >= 0xDC00 && code <= 0xDFFF then
      .error "Unpaired low surrogate in batch JSON string"
    else
      parseJsonStringAux rest (Char.ofNat code :: acc)
  | '\\' :: _, _ => .error "Invalid escape sequence in batch JSON string"
  | c :: rest, acc =>
    if c.val.toNat < 32 then
      .error "Unescaped control character in batch JSON string"
    else
      parseJsonStringAux rest (c :: acc)

private def skipJsonWs : List Char → List Char
  | ' ' :: rest => skipJsonWs rest
  | '\t' :: rest => skipJsonWs rest
  | '\n' :: rest => skipJsonWs rest
  | '\r' :: rest => skipJsonWs rest
  | cs => cs

private def parseJsonString (cs : List Char) : Except String (String × List Char) :=
  match cs with
  | '"' :: rest => parseJsonStringAux rest []
  | _ => .error "Expected JSON string in batch array"

private def parseJsonArrayItems : Nat → List Char → List String → Except String (List String)
  | 0, _, _ => .error "Batch JSON array exceeded parse bound"
  | fuel + 1, cs, acc => do
    let cs1 := skipJsonWs cs
    let (item, cs2) ← parseJsonString cs1
    match skipJsonWs cs2 with
    | ']' :: tail =>
      match skipJsonWs tail with
      | [] => .ok (item :: acc).reverse
      | _ => .error "Trailing characters after batch JSON array"
    | ',' :: tail => parseJsonArrayItems fuel tail (item :: acc)
    | _ => .error "Expected ',' or ']' in batch JSON array"

private def parseJsonStringArray (line : String) : Except String (List String) :=
  let cs := skipJsonWs line.toList
  match cs with
  | '[' :: rest =>
    match skipJsonWs rest with
    | ']' :: tail =>
      match skipJsonWs tail with
      | [] => .ok []
      | _ => .error "Trailing characters after batch JSON array"
    | rest1 => parseJsonArrayItems (rest1.length + 1) rest1 []
  | _ => .error "Expected JSON array of strings on batch stdin"

private def coreCommands : List (String × (List String → IO UInt32)) := [
  ("stamp", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [kind, centsStr, dateStr, extraStr] =>
      runCliResult (evalStampCli kind centsStr dateStr extraStr)
    | _ => runUsageError "stamp")),
  ("emp468", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [spec, priorStr] =>
      runCliResult (eval468Cli spec priorStr)
    | [spec, priorStr, priorHoursCsv] =>
      runCliResult (eval468Cli spec priorStr priorHoursCsv)
    | _ => runUsageError "emp468")),
  ("carry2026", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [flagsStr, scopeStr, targetStr, otherStr, dateStr, empStr, opexStr, mgrAllocStr, empAllocStr] =>
      runCliResult (evalCarry2026Cli flagsStr scopeStr targetStr otherStr dateStr empStr opexStr mgrAllocStr empAllocStr)
    | _ => runUsageError "carry2026")),
  ("tax", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [kind, gStr, mStr, dStr, aStr, twoTierStr] =>
      runCliResult (evalTaxCli kind gStr mStr dStr aStr twoTierStr)
    | [kind, gStr, mStr, dStr, aStr, twoTierStr, yaStr] =>
      runCliResult (evalTaxCli kind gStr mStr dStr aStr twoTierStr yaStr)
    | _ => runUsageError "tax")),
  ("tax-joint", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [s1Spec, s2Spec] =>
      runCliResult (evalTaxJointCli "2026/27" s1Spec s2Spec)
    | [yaStr, s1Spec, s2Spec] =>
      runCliResult (evalTaxJointCli yaStr s1Spec s2Spec)
    | [yaStr, s1Spec, s2Spec, paFlag] =>
      runCliResult (evalTaxJointCli yaStr s1Spec s2Spec paFlag)
    | _ => runUsageError "tax-joint")),
  ("nar1", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [catStr, bandStr] =>
      runCliResult (evalNar1Cli catStr bandStr)
    | _ => runUsageError "nar1")),
  ("stamping30d", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [anchorStr, subStr, holCsv, weatherCsv] =>
      runCliResult (evalStamping30dCli anchorStr subStr holCsv weatherCsv)
    | _ => runUsageError "stamping30d")),
  ("visa", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [scheme, aStr, bStr, cStr, dStr] =>
      runCliResult (evalVisaCli scheme aStr bStr cStr dStr)
    | _ => runUsageError "visa")),
  ("dps", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [memberStr, dateStr, spec] =>
      runCliResult (evalDpsCli memberStr dateStr spec)
    | _ => runUsageError "dps")),
  ("roundtrip2026", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [catStr, bpsStr, flagsStr, loanStr, metalStr, otherStr] =>
      runCliResult (evalRoundtrip2026Cli catStr bpsStr flagsStr loanStr metalStr otherStr)
    | _ => runUsageError "roundtrip2026")),
  ("hkex-ch14", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [txTypeStr, dateStr, sAst, iAst, cons, mcap, sFv, sRev, iRev, pMode, sProf, iProf, nSh, tSh, iSh, flagsStr] =>
      runCliResult (evalHkexCh14Cli txTypeStr dateStr sAst iAst cons mcap sFv sRev iRev pMode sProf iProf nSh tSh iSh flagsStr)
    | _ => runUsageError "hkex-ch14")),
  ("cap622-sch3", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [entStr, priorRouteStr, revStr, astStr, empStr, mStr, voteStr, flagsStr] =>
      runCliResult (evalCap622Sch3Cli entStr priorRouteStr revStr astStr empStr mStr voteStr flagsStr)
    | _ => runUsageError "cap622-sch3")),
  ("br", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [scopeStr, yearsStr, modeStr, commStr, crSubStr] =>
      runCliResult (evalBrCli scopeStr yearsStr modeStr commStr crSubStr)
    | _ => runUsageError "br")),
  ("sdu", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [firstRentStr, indexBpsStr, proposedRentStr, officialBillStr, tenantSumStr, nonPermStr, commStr] =>
      runCliResult (evalSduCli firstRentStr indexBpsStr proposedRentStr officialBillStr tenantSumStr nonPermStr commStr)
    | _ => runUsageError "sdu")),
  ("sct", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [claimStr, causeStr, flagsStr, witnessStr] =>
      runCliResult (evalSctCli claimStr causeStr flagsStr witnessStr)
    | _ => runUsageError "sct")),
  ("mpf", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [incomeStr, periodStr, startStr] =>
      runCliResult (evalMpfCli incomeStr periodStr startStr)
    | _ => runUsageError "mpf")),
  ("fund-transition-2026", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [regimeStr, yoaStr, accrualStr, flagsStr, noticeStr, evalStr, empsStr, opexStr] =>
      runCliResult (evalFundTransition2026Cli regimeStr yoaStr accrualStr flagsStr noticeStr evalStr empsStr opexStr)
    | _ => runUsageError "fund-transition-2026")),
  ("depreciation", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [treatStr, leasedStr, fbRateStr, openWdvStr, additionsStr, disposalStr] =>
      runCliResult (evalDepreciationCli treatStr leasedStr fbRateStr openWdvStr additionsStr disposalStr)
    | _ => runUsageError "depreciation")),
  ("fihv2026", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [famBpsStr, charBpsStr, fihvCntStr, currNavStr, p1NavStr, p2NavStr, empsStr, opexStr, nonBulProfStr, bulProfStr, ovProfStr, bulBpsStr, bulAssocStr] =>
      runCliResult (evalFihv2026Cli famBpsStr charBpsStr fihvCntStr currNavStr p1NavStr p2NavStr empsStr opexStr nonBulProfStr bulProfStr ovProfStr bulBpsStr bulAssocStr)
    | _ => runUsageError "fihv2026")),
  ("ufe2026", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [vehStr, flagsStr, yoaStr, directNavStr, speNavStr, speBpsStr, prior2yNavStr, qifInvStr, qifExtBpsStr, origBpsStr, empsStr, opexStr, coreProfStr, commProfStr, commVolStr, totCommVolStr, hkPropProfStr, ovProfStr, speProfStr] =>
      runCliResult (evalUfe2026Cli vehStr flagsStr yoaStr directNavStr speNavStr speBpsStr prior2yNavStr qifInvStr qifExtBpsStr origBpsStr empsStr opexStr coreProfStr commProfStr commVolStr totCommVolStr hkPropProfStr ovProfStr speProfStr)
    | _ => runUsageError "ufe2026")),
  ("agm", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [catStr, arpIso, propIso, incStr, flagsStr] =>
      runCliResult (HKRules.Rules.Cap622.AgmDeadline.evalAgmCli catStr arpIso propIso incStr flagsStr)
    | _ => runUsageError "agm")),
  ("housing", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [schemeStr, sizeStr, unbornStr, grossStr, mpfStr, earnersStr, assetsStr, appDateStr, flagsStr] =>
      runCliResult (HKRules.Rules.HousingAuthority.Eligibility2026.evalHousingCli schemeStr sizeStr unbornStr grossStr mpfStr earnersStr assetsStr appDateStr flagsStr)
    | _ => runUsageError "housing")),
  ("splsp", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [payTypeStr, termDateStr, commDateStr, preWageStr, termWageStr, splitSpec, ermcStr, ervcStr] =>
      runCliResult (HKRules.Rules.Cap57.SeveranceLsp.evalSplspCli payTypeStr termDateStr commDateStr preWageStr termWageStr splitSpec ermcStr ervcStr)
    | _ => runUsageError "splsp")),
  ("leave-smw", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [evalDateStr, serviceYearsStr, dutyTenthsStr, mealTenthsStr, mealCountedStr, wagesCentsStr, isMonthlyStr, wageDaysStr, exemptionStr] =>
      runCliResult (HKRules.Rules.Cap57.LeaveAndSmw.evalLeaveSmwCli evalDateStr serviceYearsStr dutyTenthsStr mealTenthsStr mealCountedStr wagesCentsStr isMonthlyStr wageDaysStr exemptionStr)
    | _ => runUsageError "leave-smw")),
  ("sfc-frr", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [rasCsv, holdsAssetsStr, type1ModeStr, paidUpStr, liquidCapSignedStr, adjLiabStr, evalDateStr] =>
      runCliResult (HKRules.Rules.SFC.FrrCapital.evalSfcFrrCli rasCsv holdsAssetsStr type1ModeStr paidUpStr liquidCapSignedStr adjLiabStr evalDateStr)
    | _ => runUsageError "sfc-frr")),
  ("ec-caps", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [accDateStr, claimTypeStr, ageStr, earningsStr, funeralStr, attnStr, bpsStr, postEarnStr, sickDaysStr, headcountStr] =>
      runCliResult (HKRules.Rules.Cap282.EmployeesComp.evalEmployeesCompCli accDateStr claimTypeStr ageStr earningsStr funeralStr attnStr bpsStr postEarnStr sickDaysStr headcountStr)
    | _ => runUsageError "ec-caps")),
  ("pi-placement", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [dateStr, invTypeStr, ownStr, reStr, famStr, assocStr, holdersStr, writtenBpsStr, ihcStr, assetsStr, flagsStr, nonPiCntStr, minSubStr, totalOfferStr] =>
      runCliResult (HKRules.Rules.SFC.PiPrivatePlacement.evalPiPlacementCli dateStr invTypeStr ownStr reStr famStr assocStr holdersStr writtenBpsStr ihcStr assetsStr flagsStr nonPiCntStr minSubStr totalOfferStr)
    | _ => runUsageError "pi-placement")),
  ("visa-uni", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [schemeStr, uniStr, unitStr, branchFlagStr, appDateStr, aStr, bStr, cStr, dStr] =>
      runCliResult (HKRules.Rules.ImmD.EligibleUniversities.evalVisaUniCli schemeStr uniStr unitStr branchFlagStr appDateStr aStr bStr cStr dStr)
    | _ => runUsageError "visa-uni")),
  ("pr7yr", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [paraModeStr, evalIso, residencesCsv, absencesCsv, expiryStr] =>
      runCliResult (HKRules.Rules.ImmD.OrdinaryResidence7Yr.evalPr7YrCli paraModeStr evalIso residencesCsv absencesCsv expiryStr)
    | _ => runUsageError "pr7yr")),
  ("tax-deductions", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [grossStr, mpfStr, otherDedStr, allowStr, qdapStr, tvcStr, vhisCsvStr, selfEduStr, rentStr, newbornStr, cotenantsStr] =>
      runCliResult (HKRules.Rules.IRD.SalariesDeductions.evalTaxDeductionsCli grossStr mpfStr otherDedStr allowStr qdapStr tvcStr vhisCsvStr selfEduStr rentStr newbornStr cotenantsStr)
    | [grossStr, mpfStr, otherDedStr, allowStr, qdapStr, tvcStr, vhisCsvStr, selfEduStr, rentStr, newbornStr, cotenantsStr, yaStr] =>
      runCliResult (HKRules.Rules.IRD.SalariesDeductions.evalTaxDeductionsCli grossStr mpfStr otherDedStr allowStr qdapStr tvcStr vhisCsvStr selfEduStr rentStr newbornStr cotenantsStr yaStr)
    | _ => runUsageError "tax-deductions")),
  ("property-tax", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [yaStr, grossRentStr, irrecRentStr, ownerRatesStr, mortIntStr, salNetStr, allowStr] =>
      runCliResult (HKRules.Rules.IRD.PropertyTax2026.evalPropertyTaxCli yaStr grossRentStr irrecRentStr ownerRatesStr mortIntStr salNetStr allowStr)
    | _ => runUsageError "property-tax")),
  ("claim-audit", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [claimsSpec] =>
      runCliResult (HKRules.Kernel.ClaimAudit.evalClaimAuditCli claimsSpec)
    | _ => runUsageError "claim-audit")),
  ("scenario-compare", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [tiersCsv, metricsSpec] =>
      runCliResult (HKRules.Kernel.ClaimAudit.evalScenarioCompareCli tiersCsv metricsSpec)
    | _ => runUsageError "scenario-compare")),
  ("demand-index", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [pillarStr, topNStr, includeLiveStr, totalCallsStr, staleFiredStr, unmappedCallsStr, liveCountsCsv, unknownCountsCsv, chaptersSpec, knownToolsCsv] =>
      runCliResult (HKRules.Rules.AgentEconomics.DemandIndex.evalDemandIndexFullCli pillarStr topNStr includeLiveStr totalCallsStr staleFiredStr unmappedCallsStr liveCountsCsv unknownCountsCsv chaptersSpec knownToolsCsv)
    | _ => runUsageError "demand-index")),
  ("hkex-ch14a", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [txDateStr, connLevelStr, flagsStr, consStr, mcapStr, subjAstStr, issAstStr, subjRevStr, issRevStr, subjProfStr, issProfStr, treasuryShStr, consShStr, issuedExclTrStr] =>
      runCliResult (HKRules.Rules.HKEX.Ch14AConnected.evalHkexCh14aCli txDateStr connLevelStr flagsStr consStr mcapStr subjAstStr issAstStr subjRevStr issRevStr subjProfStr issProfStr treasuryShStr consShStr issuedExclTrStr)
    | _ => runUsageError "hkex-ch14a")),
  ("cap622-accounting", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [fyeIso, flagsStr, realProfStr, realLossStr, unrealProfStr, unrealLossStr, shareCapStr, otherUndistStr, netAssetsSignedStr, propDivStr, req3mStr, nonExemptTxStr] =>
      runCliResult (HKRules.Rules.Cap622.ConsolidationDistributable.evalCap622AccountingCli fyeIso flagsStr realProfStr realLossStr unrealProfStr unrealLossStr shareCapStr otherUndistStr netAssetsSignedStr propDivStr req3mStr nonExemptTxStr)
    | _ => runUsageError "cap622-accounting")),
  ("hkmtt-pillar2", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [fyStartIso, rev4Csv, flagsStr, cbcrRevStr, cbcrPbtEurStr, cbcrPbtHkdStr, cbcrTaxHkdStr, globeIncHkdStr, covTaxHkdStr, payrollHkdStr, assetsHkdStr] =>
      runCliResult (HKRules.Rules.IRD.BepsHkmtt2025.evalHkmttPillar2Cli fyStartIso rev4Csv flagsStr cbcrRevStr cbcrPbtEurStr cbcrPbtHkdStr cbcrTaxHkdStr globeIncHkdStr covTaxHkdStr payrollHkdStr assetsHkdStr)
    | _ => runUsageError "hkmtt-pillar2")),
  ("pwif", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [lastDayIso, termIsoOrNone, appIso, oneMonthWagesStr, arrears4mStr, arrearsOldStr, wilonOwedStr, entTypeStr, entOwedStr, annualLeaveStr, statHolsStr] =>
      runCliResult (HKRules.Rules.Cap380.PwifExGratia.evalPwifCli lastDayIso termIsoOrNone appIso oneMonthWagesStr arrears4mStr arrearsOldStr wilonOwedStr entTypeStr entOwedStr annualLeaveStr statHolsStr)
    | _ => runUsageError "pwif")),
  ("mortgage-ltv", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [appDateIso, propTypeStr, assessBasisStr, flagsStr, propValStr, reqLoanStr, reqTenorStr, existCntStr, grossIncStr, newPmtStr, otherDebtStr] =>
      runCliResult (HKRules.Rules.HKMA.MortgageLtvDsr.evalMortgageLtvCli appDateIso propTypeStr assessBasisStr flagsStr propValStr reqLoanStr reqTenorStr existCntStr grossIncStr newPmtStr otherDebtStr)
    | _ => runUsageError "mortgage-ltv")),
  ("new-cies", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [appDateIso, holdingModeStr, whollyOwnedStr, ownNetStr, famJointStr, holdMonthsStr, finExclStr, ciesPortStr, resPriceStr, resMortStr, nonResEqStr, fihvMonthsStr, fihvFtesStr, fihvOpexStr] =>
      runCliResult (HKRules.Rules.ImmD.NewCies2026.evalNewCiesCli appDateIso holdingModeStr whollyOwnedStr ownNetStr famJointStr holdMonthsStr finExclStr ciesPortStr resPriceStr resMortStr nonResEqStr fihvMonthsStr fihvFtesStr fihvOpexStr)
    | _ => runUsageError "new-cies")),
  ("legal-aid", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [dateStr, ageStr, forumStr, slasStr, residentStr, homeStr, incomeStr, capitalStr, spouseStr, contraryStr, apartStr, spouseIncomeStr, spouseCapitalStr] =>
      runCliResult (HKRules.Rules.Cap91.LegalAidMeans.evalLegalAidCli dateStr ageStr forumStr slasStr residentStr homeStr incomeStr capitalStr spouseStr contraryStr apartStr spouseIncomeStr spouseCapitalStr)
    | _ => runUsageError "legal-aid")),
  ("sample-grid", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [] => do
      IO.println emitBoundaryGrid
      return 0
    | _ => runUsageError "sample-grid")),
  ("version", (show List String → IO UInt32 from fun (args : List String) =>
    match args with
    | [] => do
      IO.println "{\"name\": \"hk-rules-mcp\", \"version\": \"0.1.0\", \"lean\": \"4.36.0\"}"
      return 0
    | _ => runUsageError "version")),
  ("batch", (show List String → IO UInt32 from fun (_args : List String) =>
    runUsageError "batch"))
]

private def dispatchCommand (allCommands : List (String × (List String → IO UInt32))) (args : List String) : IO UInt32 := do
  match args with
  | cmd :: rest =>
    match allCommands.find? (fun entry => entry.1 == cmd) with
    | some (_, handler) => handler rest
    | none =>
      let names := String.intercalate "|" (allCommands.map Prod.fst)
      IO.eprintln s!"Usage: hk-rules <{names}> ..."
      return 1
  | [] =>
    let names := String.intercalate "|" (allCommands.map Prod.fst)
    IO.eprintln s!"Usage: hk-rules <{names}> ..."
    return 1

private def isValidBatchNonce (nonce : String) : Bool :=
  !nonce.isEmpty && nonce.toList.all (fun c => c != '\n' && c != '\r' && c != ':')

private def runBatch (allCommands : List (String × (List String → IO UInt32))) (args : List String) : IO UInt32 := do
  let nonce ←
    match args with
    | [] => pure "__HK_RULES_BATCH__"
    | [n] =>
      if isValidBatchNonce n then pure n
      else return (← runUsageError "batch")
    | _ => return (← runUsageError "batch")
  let stdin ← IO.getStdin
  let stdout ← IO.getStdout
  let stderr ← IO.getStderr
  for _ in [:1000000] do
    let line ← stdin.getLine
    if line.isEmpty then
      break
    let rc ←
      match parseJsonStringArray line with
      | .error err =>
        stdout.putStrLn (jObj [("ok", jBool false), ("error", jStr err)])
        pure 1
      | .ok ("batch" :: _) =>
        stdout.putStrLn (jObj [("ok", jBool false), ("error", jStr "Nested batch command is not allowed")])
        pure 1
      | .ok argv =>
        dispatchCommand allCommands argv
    stderr.putStrLn s!"{nonce}:ERR"
    stderr.flush
    stdout.putStrLn s!"{nonce}:OUT:{rc}"
    stdout.flush
  return 0

def main (args : List String) : IO UInt32 := do
  let allCommands := coreCommands ++ HKRulesRegistry.pluginCommands
  match args with
  | "batch" :: rest => runBatch allCommands rest
  | _ => dispatchCommand allCommands args
