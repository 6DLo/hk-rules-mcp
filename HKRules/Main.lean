/-
  HKRules.Main
  Native CLI interface (`lake exe hk-rules`) invoked by:
  1. The stateless MCP / HTTP server (`hk-rules stamp|emp468|tax|nar1|visa|dps ...`)
  2. The static GitHub Pages & `llms.txt` emitter (`hk-rules sample-grid`)
  3. The 5-gate CI referee (`hk-rules version`)
-/

import HKRules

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

private def evalStampCli (kind : String) (cents : Nat) (dateStr : String) (extraNat : Nat) : String :=
  let d := (parseISO dateStr).getD cap117Budget2026Cutoff
  let isPost2026 := YMD.le cap117Budget2026Cutoff d
  -- Issue #112: fail closed before the 2025-02-26 schedule (historical `scale1_part2` stays available).
  if kind != "scale1_part2" && decide (d.toKey < cap117Budget2025Cutoff.toKey) then
    jObj [
      ("ok", jBool false),
      ("error", jStr s!"hk_stamp_duty_eval covers instruments executed on or after 2025-02-26; execution_date {d.toISO} is earlier. Pre-2025-02-26 schedules (including the 22 Feb 2023 11:00 a.m. Scale 2 change, the Part 1 of Scale 1 / Scale 2 buyer-eligibility split and the pre-2023-11-17 stock duty rate) are not modelled. Use instrument_type='scale1_part2' for the historical Part 2 of Scale 1 schedule.")
    ]
  else if kind == "residential" then
    let duty := if isPost2026 then evalScale2Post2026 cents else evalScale3Post2026 cents
    let oldDuty := evalScale3Post2026 cents
    let regime :=
      if isPost2026 then
        "Cap. 117 First Schedule Part 1 of Scale 1 / Scale 2 (effective >= 2026-02-26)"
      else
        "Cap. 117 First Schedule Scale 2 (2025-02-26 to 2026-02-25)"
    let band := if isPost2026 then describeScale2Post2026Band cents else "Pre-2026-02-26 Scale 2 (capped at 4.25%)"
    jObj [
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
    ]
  else if kind == "non_residential" then
    let duty := evalScale3Post2026 cents
    jObj [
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
    ]
  else if kind == "scale1_part2" then
    let duty := evalScale1Part2 cents
    let s3Duty := evalScale3Post2026 cents
    let band := describeScale1Part2Band cents
    jObj [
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
    ]
  else if kind == "stock" then
    let br := evalStockTransfer cents extraNat true
    jObj [
      ("ok", jBool true),
      ("rule_id", jStr "cap117.head2.stock_transfer"),
      ("effective_date_used", jStr d.toISO),
      ("regime_applied", jStr "Cap. 117 First Schedule Head 2 (0.1% bought + 0.1% sold rounded up to HK$1 + HK$5 transfer)"),
      ("tax_base_cents", jNat br.taxBaseCents),
      ("buyer_note_cents", jNat br.buyerNoteCents),
      ("seller_note_cents", jNat br.sellerNoteCents),
      ("instrument_cents", jNat br.instrumentCents),
      ("duty_cents", jNat br.totalCents),
      ("duty_hkd", jStr (formatHKD br.totalCents)),
      ("lean_theorems", jArr [jStr "HKRules.Kernel.Money.mulRatioCeilDollar_whole_dollar"])
    ]
  else
    let band :=
      match extraNat with
      | 0 => LeaseTermBand.uncertain
      | 1 => LeaseTermBand.upTo1Year
      | 2 => LeaseTermBand.over1To3Years
      | _ => LeaseTermBand.over3Years
    let duty := evalLeaseDuty band cents 0 0
    jObj [
      ("ok", jBool true),
      ("rule_id", jStr "cap117.head1.lease"),
      ("effective_date_used", jStr d.toISO),
      ("regime_applied", jStr "Cap. 117 First Schedule Head 1(2) Lease Duty (0.25% / 0.5% / 1.0% rounded up to HK$1)"),
      ("rent_basis_cents", jNat cents),
      ("duty_cents", jNat duty),
      ("duty_hkd", jStr (formatHKD duty)),
      ("lean_theorems", jArr [jStr "HKRules.Kernel.Money.mulRatioCeilDollar_whole_dollar"])
    ]

private def parseWeekPair (tok : String) : Option WeekRecord :=
  match tok.splitOn ":" with
  | [dStr, tStr] =>
    match parseISO dStr, String.toNat? tStr with
    | some d, some t => some { weekEndDate := d, tenths := t }
    | _, _ => none
  | _ => none

private def eval468Cli (spec : String) (priorWeeks : Nat) (priorHoursCsv : String := "") : String :=
  let trimmed := spec.trimAscii.toString
  let parts := if trimmed.isEmpty then [] else trimmed.splitOn ","
  let recs := parts.filterMap parseWeekPair
  let hTrim := priorHoursCsv.trimAscii.toString
  let priorHours : Array Nat :=
    (if hTrim.isEmpty then [] else (hTrim.splitOn ",").filterMap (fun t => String.toNat? t.trimAscii.toString)).toArray
  let summary := evaluateSchedule recs priorWeeks priorHours
  let legacy := evaluateLegacy418 recs
  jObj [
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
  ]

private def parseSignedInt (s : String) : Int :=
  match s.trimAscii.toString.splitOn "-" with
  | ["", magStr] =>
    match String.toNat? magStr with
    | some n => - (Int.ofNat n)
    | none => 0
  | [magStr] =>
    Int.ofNat ((String.toNat? magStr).getD 0)
  | _ => 0

private def evalCarry2026Cli
    (flagsMask : Nat) (scopeStr targetStr otherStr dateStr empStr opexStr mgrAllocStr empAllocStr : String) :
    String :=
  let fbit (k : Nat) : Bool := ((flagsMask >>> k) &&& 1) == 1
  let scope := if scopeStr == "whole_fund" then WaterfallScope.wholeFund else WaterfallScope.pod
  let d := (parseISO dateStr).getD cap112CarryReform2026Cutoff
  let inp : Carry2026Input := {
    isQualifyingFund := fbit 0
    isQualifyingPayer := fbit 1
    waterfallScope := scope
    targetPodProfitCents := parseSignedInt targetStr
    otherPodsNetCents := parseSignedInt otherStr
    hasNonDiscretionarySpecifiedRight := fbit 2
    hasSignificantNonAccrualRisk := fbit 3
    isAttributableToCapitalOrMgmtFeePool := fbit 4
    accrualDate := d
    managerIsQualifyingPerson := fbit 5
    managerHkQualifiedEmployees := (String.toNat? empStr).getD 0
    managerHkOpexCents := (String.toNat? opexStr).getD 0
    managerClaimsProfitsTaxConcession := fbit 6
    employeePerformsHkImServices := fbit 7
    paidViaEmployeeOwnedEntity := fbit 8
    managerCarryAllocationCents := (String.toNat? mgrAllocStr).getD 0
    employeeCarryAllocationCents := (String.toNat? empAllocStr).getD 0
  }
  let r := evalCarriedInterest2026 inp
  let reasonJson :=
    match r.disqualificationReason with
    | some s => jStr s
    | none => "null"
  jObj [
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
  ]

private def evalTaxCli (kind : String) (gross mpf ded allow : Nat) (twoTier : Bool) : String :=
  if kind == "salaries" then
    let (payable, prog, std) := evalSalariesTaxPayableCents gross mpf ded allow
    jObj [
      ("ok", jBool true),
      ("rule_id", jStr "ird.salaries_tax.2026_27"),
      ("regime_applied", jStr "IRD 2025/26 & 2026/27 Salaries Tax (lower of 2%-17% progressive vs 15%/16% standard)"),
      ("tax_payable_cents", jNat payable),
      ("tax_payable_hkd", jStr (formatHKD payable)),
      ("progressive_cents", jNat prog),
      ("standard_rate_cents", jNat std),
      ("standard_rate_capped", jBool (std < prog)),
      ("lean_theorems", jArr [
        jStr "HKRules.Rules.IRD.Tax2026.salaries_tax_never_exceeds_standard_rate",
        jStr "HKRules.Rules.IRD.Tax2026.salaries_progressive_monotone"
      ])
    ]
  else
    let tax := evalCorpProfitsTaxCents gross twoTier
    let flatTax := evalCorpProfitsTaxCents gross false
    jObj [
      ("ok", jBool true),
      ("rule_id", jStr "ird.profits_tax.corp_two_tier"),
      ("regime_applied", jStr "IRD Corporate Two-Tiered Profits Tax (8.25% first HK$2M / 16.5% excess)"),
      ("assessable_profits_cents", jNat gross),
      ("two_tier_elected", jBool twoTier),
      ("tax_payable_cents", jNat tax),
      ("tax_payable_hkd", jStr (formatHKD tax)),
      ("two_tier_savings_cents", jNat (flatTax - tax)),
      ("lean_theorems", jArr [jStr "HKRules.Rules.IRD.Tax2026.corp_profits_two_tier_le_flat"])
    ]

private def parseSpouseSpec (spec : String) : SpouseSalariesProfile :=
  match spec.trimAscii.toString.splitOn ":" with
  | [g, m, q, t, o, a] => {
      grossIncomeCents := (String.toNat? g).getD 0
      mpfPaidCents := (String.toNat? m).getD 0
      qdapCents := (String.toNat? q).getD 0
      tvcCents := (String.toNat? t).getD 0
      otherDeductionsCents := (String.toNat? o).getD 0
      extraAllowancesCents := (String.toNat? a).getD 0
    }
  | _ => { grossIncomeCents := 0 }

private def resolveTaxJointYa (yaStr : String) : String × Nat :=
  if yaStr == "2025/26" then
    ("2025/26", basicAllowance2025Cents)
  else if yaStr == "2026/27" then
    ("2026/27", basicAllowance2026Cents)
  else
    match String.toNat? yaStr with
    | some c =>
      let yaLabel := if c == basicAllowance2025Cents then "2025/26" else "2026/27"
      (yaLabel, c)
    | none => ("2026/27", basicAllowance2026Cents)

private def evalTaxJointCli (yaStr s1Spec s2Spec : String) (spouseSeparatePA : Bool := false) : String :=
  let (yaLabel, basicAllow) := resolveTaxJointYa yaStr
  let s1 := parseSpouseSpec s1Spec
  let s2 := parseSpouseSpec s2Spec
  let r := evalMarriedSalariesElection basicAllow s1 s2 spouseSeparatePA
  jObj [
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
    ("optimal_tax_cents", jNat r.optimalTaxCents),
    ("joint_assessment_recommended", jBool r.jointAssessmentRecommended),
    ("election_savings_cents", jNat r.electionSavingsCents),
    ("lean_theorems", jArr [
      jStr "HKRules.Rules.IRD.Tax2026.qdap_tvc_shared_cap_bounded",
      jStr "HKRules.Rules.IRD.Tax2026.qdap_tvc_shared_cap_monotone",
      jStr "HKRules.Rules.IRD.Tax2026.married_couple_combined_qdap_tvc_le_120k",
      jStr "HKRules.Rules.IRD.Tax2026.optimal_joint_or_separate_le_separate",
      jStr "HKRules.Rules.IRD.Tax2026.joint_net_le_sum_separate_nets",
      jStr "HKRules.Rules.IRD.Tax2026.single_earner_separate_married_allowance_example"
    ])
  ]

private def evalNar1Cli (catStr : String) (bandIdx : Nat) : String :=
  let cat :=
    if catStr == "public" then CompanyCategory.publicWithShareCapital
    else if catStr == "guarantee" then CompanyCategory.companyLimitedByGuarantee
    else CompanyCategory.privateWithShareCapital
  let band :=
    match bandIdx with
    | 0 => DeliveryBand.within42Days
    | 1 => DeliveryBand.over42DaysTo3Months
    | 2 => DeliveryBand.over3MonthsTo6Months
    | 3 => DeliveryBand.over6MonthsTo9Months
    | _ => DeliveryBand.over9Months
  let fee := evalNar1FeeCents cat band
  jObj [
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
  ]

private def parseIsoCsv (csv : String) : List YMD :=
  let trimmed := csv.trimAscii.toString
  if trimmed.isEmpty || trimmed == "-" || trimmed == "none" then
    []
  else
    (trimmed.splitOn ",").filterMap parseISO

private def evalStamping30dCli (anchorStr subStr holCsv weatherCsv : String) : String :=
  match parseISO anchorStr, parseISO subStr with
  | some anchor, some sub =>
    let hols := parseIsoCsv holCsv
    let weath := parseIsoCsv weatherCsv
    match evalStamping30d? anchor sub hols weath 366 with
    | some v =>
      jObj [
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
          jStr "HKRules.Rules.Cap117.StampingRollover.ird_circular_02_2024_christmas_weather_chain"
        ])
      ]
    | none =>
      jObj [("ok", jBool false), ("error", jStr "Deadline rollover exceeded 366 days.")]
  | _, _ =>
    jObj [("ok", jBool false), ("error", jStr "Invalid anchor_date or submission_date ISO format.")]

private def evalVisaCli (scheme : String) (a b c d : Nat) : String :=
  if scheme == "ttps" then
    let out := evalTtps a (b == 1) (c == 1) d
    let (elig, catName, months) :=
      match out with
      | .categoryA_36Months => (true, "Category A", 36)
      | .categoryB_24Months => (true, "Category B", 24)
      | .categoryC_24MonthsQuotaSubject => (true, "Category C (annual quota applies)", 24)
      | .ineligible => (false, "Ineligible", 0)
    jObj [
      ("ok", jBool true),
      ("rule_id", jStr "immd.ttps.eligibility"),
      ("regime_applied", jStr "ImmD Top Talent Pass Scheme (Cat A HK$2.5M 36m / Cat B & C 24m)"),
      ("eligible", jBool elig),
      ("category", jStr catName),
      ("initial_stay_months", jNat months),
      ("lean_theorems", jArr [jStr "HKRules.Rules.ImmD.TalentVisas.ttps_catA_grants_36m_without_degree"])
    ]
  else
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
    jObj [
      ("ok", jBool true),
      ("rule_id", jStr "immd.qmas.gpt12"),
      ("regime_applied", jStr "ImmD Enhanced QMAS General Points Test (6-of-12 criteria threshold)"),
      ("eligible", jBool elig),
      ("criteria_met", jNat score),
      ("criteria_required", jNat 6),
      ("lean_theorems", jArr [jStr "HKRules.Rules.ImmD.TalentVisas.qmas_score_bounded"])
    ]

private def parseAccountKind (s : String) : AccountKind :=
  if s == "current" then .current
  else if s == "time_deposit" then .timeDeposit
  else if s == "structured_deposit" then .structuredDeposit
  else if s == "bearer_or_offshore" then .bearerOrOffshore
  else .savings

private def parseDpsAccount (tok : String) : Option AccountEntry :=
  match tok.splitOn ":" with
  | [balStr, kindStr, termStr, holdersStr] =>
    match String.toNat? balStr, String.toNat? termStr, String.toNat? holdersStr with
    | some bal, some term, some holders =>
      some {
        balanceCents := bal
        kind := parseAccountKind kindStr
        termMonths := term
        jointHolders := holders
      }
    | _, _, _ => none
  | _ => none

private def evalDpsCli (memberStr : String) (dateStr : String) (spec : String) : String :=
  let isMember := memberStr == "1"
  let d := (parseISO dateStr).getD cap581Dps800kCutoff
  let isPost2024 := YMD.le cap581Dps800kCutoff d
  let isPost2016 := YMD.le { year := 2016, month := 3, day := 24 } d
  let trimmed := spec.trimAscii.toString
  let parts := if trimmed.isEmpty || trimmed == "none" then [] else trimmed.splitOn ","
  let accounts := parts.filterMap parseDpsAccount
  let summary := evalDepositProtection isMember d accounts
  let regime :=
    if isPost2024 then
      "Cap. 581 Deposit Protection Scheme (Amendment) Ordinance 2024 (HK$800,000 limit effective >= 2024-10-01; post-2016-03-24 gross-payout approach: liabilities owed to bank are not set off)"
    else if isPost2016 then
      "Cap. 581 Deposit Protection Scheme Ordinance (pre-2024-10-01 HK$500,000 historical limit; post-2016-03-24 gross-payout approach: liabilities owed to bank are not set off)"
    else
      "Cap. 581 Deposit Protection Scheme Ordinance (2011-01-01..2016-03-23 HK$500,000 historical limit; pre-2016-03-24 net set-off rules not modeled)"
  jObj [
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
  ]

private def parseInvestorCategory (s : String) : InvestorCategory :=
  if s == "hk_natural_person" then .hkNaturalPerson
  else if s == "exempt_fund_or_spe" then .exemptFundOrSpe
  else if s == "non_resident" then .nonResident
  else .hkResidentCorpOrTrust

private def evalRoundtrip2026Cli
    (catStr : String) (bps flagsMask loanCents metalCents otherCents : Nat) : String :=
  let fbit (k : Nat) : Bool := ((flagsMask >>> k) &&& 1) == 1
  let inp : RoundTrip2026Input := {
    investorCategory := parseInvestorCategory catStr
    beneficialInterestBps := bps
    isAssociateOrController := fbit 0
    carriesOnHkFiInsurerOrMoneylenderBiz := fbit 1
    carriesOnHkBullionTradingBiz := fbit 2
    fundLoanProfitCents := loanCents
    fundPreciousMetalProfitCents := metalCents
    fundOtherSch16cProfitCents := otherCents
  }
  let r := evalFundRoundTrip2026 inp
  jObj [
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
  ]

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

private def evalHkexCh14Cli
    (txTypeStr dateStr : String)
    (subjAssets issAssets cons mcap subjFv subjRev issRev : Nat)
    (profMode subjProfNat issProfNat newSh treasSh issSh flagsMask : Nat) : String :=
  let fbit (k : Nat) : Bool := ((flagsMask >>> k) &&& 1) == 1
  let txType : TxType := if txTypeStr == "disposal" then .disposal else .acquisition
  let d := (parseISO dateStr).getD treasurySharesCutoff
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
  jObj [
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
  ]

private def evalCap622Sch3Cli
    (entStr priorRouteStr : String)
    (rev ast emp months voteBps flagsMask : Nat) : String :=
  let fbit (k : Nat) : Bool := ((flagsMask >>> k) &&& 1) == 1
  let ent : Sch3EntityType :=
    if entStr == "private" then .privateCo
    else if entStr == "guarantee" then .guaranteeCo
    else .publicOrOther
  let priorRoute : PriorQualRoute :=
    match priorRouteStr with
    | "small_private" => .smallPrivate
    | "eligible_private" => .eligiblePrivate
    | "small_guarantee" => .smallGuarantee
    | "unanimous_s359_1_b" => .unanimousS359_1_b
    | _ => .none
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
  jObj [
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
  ]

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

def main (args : List String) : IO UInt32 := do
  match args with
  | ["stamp", kind, centsStr, dateStr, extraStr] =>
    let cents := (String.toNat? centsStr).getD 0
    let extra := (String.toNat? extraStr).getD 0
    IO.println (evalStampCli kind cents dateStr extra)
    return 0
  | ["emp468", spec, priorStr] =>
    let prior := (String.toNat? priorStr).getD 0
    IO.println (eval468Cli spec prior)
    return 0
  | ["emp468", spec, priorStr, priorHoursCsv] =>
    let prior := (String.toNat? priorStr).getD 0
    IO.println (eval468Cli spec prior priorHoursCsv)
    return 0
  | ["carry2026", flagsStr, scopeStr, targetStr, otherStr, dateStr, empStr, opexStr, mgrAllocStr, empAllocStr] =>
    IO.println (evalCarry2026Cli ((String.toNat? flagsStr).getD 0) scopeStr targetStr otherStr dateStr empStr opexStr mgrAllocStr empAllocStr)
    return 0
  | ["tax", kind, gStr, mStr, dStr, aStr, twoTierStr] =>
    IO.println (evalTaxCli kind ((String.toNat? gStr).getD 0) ((String.toNat? mStr).getD 0) ((String.toNat? dStr).getD 0) ((String.toNat? aStr).getD 0) (twoTierStr == "1"))
    return 0
  | ["tax-joint", s1Spec, s2Spec] =>
    IO.println (evalTaxJointCli "2026/27" s1Spec s2Spec)
    return 0
  | ["tax-joint", yaStr, s1Spec, s2Spec] =>
    IO.println (evalTaxJointCli yaStr s1Spec s2Spec)
    return 0
  | ["tax-joint", yaStr, s1Spec, s2Spec, paFlag] =>
    IO.println (evalTaxJointCli yaStr s1Spec s2Spec (paFlag == "1"))
    return 0
  | ["nar1", catStr, bandStr] =>
    IO.println (evalNar1Cli catStr ((String.toNat? bandStr).getD 0))
    return 0
  | ["stamping30d", anchorStr, subStr, holCsv, weatherCsv] =>
    IO.println (evalStamping30dCli anchorStr subStr holCsv weatherCsv)
    return 0
  | ["visa", scheme, aStr, bStr, cStr, dStr] =>
    IO.println (evalVisaCli scheme ((String.toNat? aStr).getD 0) ((String.toNat? bStr).getD 0) ((String.toNat? cStr).getD 0) ((String.toNat? dStr).getD 0))
    return 0
  | ["dps", memberStr, dateStr, spec] =>
    IO.println (evalDpsCli memberStr dateStr spec)
    return 0
  | ["roundtrip2026", catStr, bpsStr, flagsStr, loanStr, metalStr, otherStr] =>
    IO.println (evalRoundtrip2026Cli catStr ((String.toNat? bpsStr).getD 0) ((String.toNat? flagsStr).getD 0) ((String.toNat? loanStr).getD 0) ((String.toNat? metalStr).getD 0) ((String.toNat? otherStr).getD 0))
    return 0
  | ["hkex-ch14", txTypeStr, dateStr, sAst, iAst, cons, mcap, sFv, sRev, iRev, pMode, sProf, iProf, nSh, tSh, iSh, flagsStr] =>
    IO.println (evalHkexCh14Cli
      txTypeStr dateStr
      ((String.toNat? sAst).getD 0)
      ((String.toNat? iAst).getD 1)
      ((String.toNat? cons).getD 0)
      ((String.toNat? mcap).getD 1)
      ((String.toNat? sFv).getD 0)
      ((String.toNat? sRev).getD 0)
      ((String.toNat? iRev).getD 0)
      ((String.toNat? pMode).getD 0)
      ((String.toNat? sProf).getD 0)
      ((String.toNat? iProf).getD 0)
      ((String.toNat? nSh).getD 0)
      ((String.toNat? tSh).getD 0)
      ((String.toNat? iSh).getD 0)
      ((String.toNat? flagsStr).getD 0))
    return 0
  | ["cap622-sch3", entStr, priorRouteStr, revStr, astStr, empStr, mStr, voteStr, flagsStr] =>
    IO.println (evalCap622Sch3Cli
      entStr
      priorRouteStr
      ((String.toNat? revStr).getD 0)
      ((String.toNat? astStr).getD 0)
      ((String.toNat? empStr).getD 0)
      ((String.toNat? mStr).getD 12)
      ((String.toNat? voteStr).getD 0)
      ((String.toNat? flagsStr).getD 0))
    return 0
  | ["sample-grid"] =>
    IO.println emitBoundaryGrid
    return 0
  | ["version"] =>
    IO.println "{\"name\": \"hk-rules-mcp\", \"version\": \"0.1.0\", \"lean\": \"4.36.0\"}"
    return 0
  | _ =>
    IO.eprintln "Usage: hk-rules <stamp|emp468|carry2026|tax|tax-joint|nar1|stamping30d|visa|dps|roundtrip2026|hkex-ch14|cap622-sch3|sample-grid|version> ..."
    return 1
