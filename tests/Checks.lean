/-
  Kernel axiom audit for HKRules exported statutory theorems.
  Verified during `scripts/check.sh` to ensure pure constructive Lean kernel proofs
  with zero unproven assumptions or non-kernel reductions.
-/

import HKRules

#print axioms HKRules.Kernel.Money.ceilToDollarCents_monotone
#print axioms HKRules.Kernel.Money.mulRatioCeilDollar_monotone
#print axioms HKRules.Kernel.Money.mulRatioCeilDollar_whole_dollar
#print axioms HKRules.Rules.IRD.CarriedInterest2026.pod_carry_non_tainting
#print axioms HKRules.Rules.IRD.CarriedInterest2026.gmt_employee_salaries_delinked
#print axioms HKRules.Rules.IRD.CarriedInterest2026.pre_april_2025_accrual_zero
#print axioms HKRules.Rules.IRD.CarriedInterest2026.carry_allocation_conservation
#print axioms HKRules.Rules.IRD.CarriedInterest2026.employee_holdco_preserves_salaries_exclusion
#print axioms HKRules.Rules.Cap117.StampDuty.scale2Post2026_whole_dollar
#print axioms HKRules.Rules.Cap117.StampDuty.legco_2026_brief_benchmarks
#print axioms HKRules.Rules.Cap117.StampDuty.scale2Post2026_all_12_handoffs_no_drop
#print axioms HKRules.Rules.Cap117.StampDuty.scale2Post2026_monotone
#print axioms HKRules.Rules.Cap117.StampDuty.scale3Post2026_monotone
#print axioms HKRules.Rules.Cap117.StampDuty.scale2_ge_scale3_post2026
#print axioms HKRules.Rules.Cap117.StampDuty.scale1Part2_whole_dollar
#print axioms HKRules.Rules.Cap117.StampDuty.scale1Part2_govhk_schedule_benchmarks
#print axioms HKRules.Rules.Cap117.StampDuty.scale1Part2_legco_rounding_1hkd_anomaly
#print axioms HKRules.Rules.Cap117.StampDuty.scale1Part2_monotone
#print axioms HKRules.Rules.Cap117.StampDuty.scale1Part2_monotone_hk10
#print axioms HKRules.Rules.Cap117.StampDuty.scale1Part2_ge_scale3_above_6600hkd
#print axioms HKRules.Rules.Cap57.Continuous468.legacy18h_implies_post2026_17h
#print axioms HKRules.Rules.Cap57.Continuous468.note1_first_three_weeks_exclusion_trap
#print axioms HKRules.Rules.Cap57.Continuous468.rule468_rescues_week4_dip
#print axioms HKRules.Rules.Cap57.Continuous468.straddle_cutoff_jan_18_2026
#print axioms HKRules.Rules.Cap57.Continuous468.prior_week_hours_resolve_first_week_68h_window
#print axioms HKRules.Rules.Cap622.AnnualReturn.nar1_saturday_does_not_extend
#print axioms HKRules.Rules.Cap622.AnnualReturn.nar1_private_fee_monotone
#print axioms HKRules.Rules.Cap622.AnnualReturn.nar1_public_fee_monotone
#print axioms HKRules.Rules.Cap117.StampingRollover.stamping_rollover_idempotent_unblocked
#print axioms HKRules.Rules.Cap117.StampingRollover.stamping_saturday_non_holiday_does_not_roll
#print axioms HKRules.Rules.Cap117.StampingRollover.stamping_rollover_non_regressing_and_bounded
#print axioms HKRules.Rules.Cap117.StampingRollover.stamping_rollover_lands_on_unblocked_day
#print axioms HKRules.Rules.Cap117.StampingRollover.ird_circular_02_2024_christmas_weather_chain
#print axioms HKRules.Rules.IRD.Tax2026.salaries_tax_never_exceeds_standard_rate
#print axioms HKRules.Rules.IRD.Tax2026.salaries_progressive_monotone
#print axioms HKRules.Rules.IRD.Tax2026.corp_profits_two_tier_le_flat
#print axioms HKRules.Rules.IRD.Tax2026.qdap_tvc_shared_cap_bounded
#print axioms HKRules.Rules.IRD.Tax2026.qdap_tvc_shared_cap_monotone
#print axioms HKRules.Rules.IRD.Tax2026.married_couple_combined_qdap_tvc_le_120k
#print axioms HKRules.Rules.IRD.Tax2026.optimal_joint_or_separate_le_separate
#print axioms HKRules.Rules.IRD.Tax2026.joint_net_le_sum_separate_nets
#print axioms HKRules.Rules.IRD.Tax2026.single_earner_separate_married_allowance_example
#print axioms HKRules.Rules.IRD.Tax2026.reduced_optimal_le_reduced_separate_and_joint
#print axioms HKRules.Rules.ImmD.TalentVisas.qmas_score_bounded
#print axioms HKRules.Rules.ImmD.TalentVisas.ttps_catA_grants_36m_without_degree
#print axioms HKRules.Rules.Cap581.DepositProtection.dps_payout_le_statutory_limit
#print axioms HKRules.Rules.Cap581.DepositProtection.dps_payout_le_eligible_principal
#print axioms HKRules.Rules.Cap581.DepositProtection.dps_joint_equal_share_conservation
#print axioms HKRules.Rules.Cap581.DepositProtection.dps_payout_monotone_in_eligible
#print axioms HKRules.Rules.Cap581.DepositProtection.dps_over_60m_time_deposit_excluded
#print axioms HKRules.Rules.Cap581.DepositProtection.dps_cutoff_2024_10_01_jump
#print axioms HKRules.Rules.IRD.FundRoundTrip2026.natural_person_fund_of_one_zero_general_deeming
#print axioms HKRules.Rules.IRD.FundRoundTrip2026.specific_loan_20pct_isolates_non_loan_sleeves
#print axioms HKRules.Rules.IRD.FundRoundTrip2026.roundtrip_investor_deemed_le_share
#print axioms HKRules.Rules.IRD.FundRoundTrip2026.roundtrip_single_taxation_upper_bound
#print axioms HKRules.Rules.HKEX.Ch14Notifiable.ch14_ratio_threshold_monotone
#print axioms HKRules.Rules.HKEX.Ch14Notifiable.ch14_sub5pct_rounding_immunity
#print axioms HKRules.Rules.HKEX.Ch14Notifiable.ch14_vsd_75pct_asymmetry_below_vsa_100pct
#print axioms HKRules.Rules.HKEX.Ch14Notifiable.ch14_treasury_shares_sub5pct_triggers_share_transaction
#print axioms HKRules.Rules.HKEX.Ch14Notifiable.ch14_fv_disparity_consideration_monotone
#print axioms HKRules.Rules.HKEX.Ch14Notifiable.ch14_ordinary_course_revenue_always_exempt
#print axioms HKRules.Rules.Cap622.Sch3Reporting.sch3_regulated_or_public_always_ineligible
#print axioms HKRules.Rules.Cap622.Sch3Reporting.sch3_small_private_antitone_in_metrics
#print axioms HKRules.Rules.Cap622.Sch3Reporting.sch3_small_size_implies_eligible_size
#print axioms HKRules.Rules.Cap622.Sch3Reporting.sch3_s360_single_objection_blocks_eligible_route
#print axioms HKRules.Rules.Cap622.Sch3Reporting.sch3_s359_1_b_blocked_for_group_members
#print axioms HKRules.Rules.Cap622.Sch3Reporting.sch3_two_year_grace_retains_single_spike_year
#print axioms HKRules.Rules.Cap622.Sch3Reporting.sch3_non_small_prior_route_requires_two_consecutive_years
