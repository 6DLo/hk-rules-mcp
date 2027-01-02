/-
  HKRules.Rules.Cap29.TrusteeOrdinance2013
  Clean-room formalization of the Hong Kong Trustee Ordinance (Cap. 29) and
  Perpetuities and Accumulations Ordinance (Cap. 257) as amended by the
  Trust Law (Amendment) Ordinance 2013 (Ord. No. 13 of 2013, eff. 2013-12-01)
  and Companies (Amendment) (No. 2) Ordinance 2025 (Ord. No. 14 of 2025 s. 99,
  eff. 2025-05-23):
  - Mode `exemption_clause_s41w`: Cap. 29 s. 41W(1)-(7) exemption/indemnity
    controls on remunerated professional trustees (s. 41R(1)), MPF registered
    scheme carve-out (s. 41W(2)), fraud/wilful misconduct/gross negligence
    invalidation (s. 41W(3)-(4)), common-law fraud irreducible core, and
    1-year transitional grace period for pre-2013-12-01 trusts (s. 41W(6),
    effective 2014-12-01).
  - Mode `duty_of_care_s3a_sch2`: Cap. 29 s. 3A(1)-(4) & Schedule 3 statutory
    duty of care (higher objective professional standard, retrospective to
    trusts whenever created for acts >= 2013-12-01, s. 3A(3) instrument opt-out,
    s. 3A(4) pre-2013 deed opt-out) + Schedule 2 para. 1(a) & para. 7A listed
    equity authorized investment gate (HK$10B & 5/5 cash pre-2013 vs HK$5B,
    3/5 cash/in-kind & Cap. 571 structured-product exclusion post-2013).
  - Mode `reserved_powers_forced_heirship_s41x_s41y`: Cap. 29 Part 4D s. 41X
    settlor reserved investment/asset management powers (and s. 41X(3)
    non-revival of pre-2013 court-invalidated trusts) and s. 41Y anti-forced
    heirship firewall (incl. s. 41Y(1)(b)(iia) re-domiciled company cutoff
    2025-05-23 and s. 41Y(4) renvoi exclusion).
  - Mode `perpetuities_accumulations_cap257`: Cap. 257 ss. 3(1A), 3(2), 3(2A),
    3A, 3B, 3C, 6(1)-(2), 8 & 17 across 1970-03-13 and 2013-12-01 cutoffs,
    including pre-2013 will & special-power transitional carve-outs, s. 6(1)
    80y fixed cap & s. 6(2) special-power rule, s. 8 wait-and-see, s. 3C
    non-charitable purpose trust limits, and s. 3B charitable 21y accumulation
    cap with court-order and settlor-death exceptions.

  Pure Lean 4.36.0 formalization with zero external dependencies and exact Nat arithmetic.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap29.TrusteeOrdinance2013

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

def cap29RuleId : String :=
  "corporate.cap29.trustee_ordinance_2013_powers"

def cap29VerificationTier : String :=
  "tier3_lean4_proved"

def cap29TierStepDown : String :=
  "tier1_official_vectors"

def cap257Orig1970DateStr : String := "1970-03-13"
def cap257Orig1970Date : YMD := { year := 1970, month := 3, day := 13 }

def reform2013DateStr : String := "2013-12-01"
def reform2013Date : YMD := { year := 2013, month := 12, day := 1 }

def s41wGraceExpiryDateStr : String := "2014-12-01"
def s41wGraceExpiryDate : YMD := { year := 2014, month := 12, day := 1 }

def ord14Redom2025DateStr : String := "2025-05-23"
def ord14Redom2025Date : YMD := { year := 2025, month := 5, day := 23 }

def maxAmountCents : Nat := 1000000000000000
def pre2013GraceYears : Nat := 1
def pre2013MinMcapCents : Nat := 1000000000000
def post2013MinMcapCents : Nat := 500000000000
def pre2013MinDivYears : Nat := 5
def post2013MinDivYears : Nat := 3
def maxDivYearsWindow : Nat := 5
def commonLawTailYears : Nat := 21
def legacyS6MaxFixedYears : Nat := 80
def charitableS3bMaxAccumYears : Nat := 21
def legacyS17PeriodCount : Nat := 6
def maxYearsBound : Nat := 999

def s41wTheorems : List String := [
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_mpf_scheme_always_excluded",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_mpf_wilful_misconduct_void_under_cap485_s26b",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_mpf_gross_negligence_unparameterized_steps_down",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_pre2013_trust_grace_period_immune",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_post2013_trust_immediate_on_or_after_commencement",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_requires_both_professional_and_remunerated",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_ordinary_negligence_never_invalidated_by_s41w",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_fraud_always_invalid_overall"
]

def s3aTheorems : List String := [
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s3a_pre2013_act_never_triggers_statutory_duty",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s3a_non_schedule3_power_never_triggers_statutory_duty",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s3a4_deed_only_effective_for_pre2013_trusts",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.sch2_post2013_structured_product_always_excluded",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.sch2_post2013_equity_monotone_in_market_cap_and_dividends"
]

def s41xyTheorems : List String := [
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41x3_pre2013_invalid_trust_never_revived",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41x_beyond_investment_scope_outside_safe_harbour",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41y_immovable_or_testamentary_never_protected",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41y_redomiciled_company_requires_2025_commencement",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41y_requires_hk_law_and_capacity"
]

def cap257Theorems : List String := [
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_pre2013_will_stays_in_part3_even_if_effective_post2013",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_pre2013_special_power_stays_in_part3_even_if_exercised_post2013",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_s3c_non_charitable_purpose_trust_never_unlimited",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_charitable_trust_always_permits_unlimited_duration",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_part3_fixed_period_over_80y_invalid",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_s6_2_special_power_cannot_specify_fresh_fixed_period",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_charitable_s3b_caps_accumulation_at_21y_unless_exempt",
  "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_pre1970_inter_vivos_no_21y_accumulation_in_gross"
]

/-! ## Strict Date & Formatting Helpers -/

def prevDay (d : YMD) : YMD :=
  if d.day > 1 then
    { year := d.year, month := d.month, day := d.day - 1 }
  else if d.month > 1 then
    let pm := d.month - 1
    { year := d.year, month := pm, day := daysInMonth d.year pm }
  else
    { year := d.year - 1, month := 12, day := 31 }

/-- Last inclusive day of a period of `years` beginning on `d` (e.g. 2014-01-01 + 21y -> 2034-12-31). -/
def inclusiveYearsEnd (d : YMD) (years : Nat) : YMD :=
  let ty := d.year + years
  if d.month == 2 && d.day == 29 && !(isLeapYear ty) then
    { year := ty, month := 2, day := 28 }
  else
    prevDay { year := ty, month := d.month, day := d.day }

private def pad4 (n : Nat) : String :=
  if n < 10 then s!"000{n}"
  else if n < 100 then s!"00{n}"
  else if n < 1000 then s!"0{n}"
  else toString n

private def pad2 (n : Nat) : String :=
  if n < 10 then s!"0{n}" else toString n

def formatDate (d : YMD) : String :=
  s!"{pad4 d.year}-{pad2 d.month}-{pad2 d.day}"

private def isAsciiDigit (c : Char) : Bool :=
  c.val ≥ 48 && c.val ≤ 57

def parseNatStrict (s : String) : Option Nat :=
  let cs := s.toList
  if cs.isEmpty then
    none
  else if cs.all isAsciiDigit then
    cs.foldl (fun acc c => acc * 10 + (c.val.toNat - 48)) 0 |> some
  else
    none

def parseIsoStrict (s : String) : Option YMD :=
  let cs := s.toList
  if cs.length != 10 then
    none
  else
    match cs with
    | [y1, y2, y3, y4, d1, m1, m2, d2, a1, a2] =>
      if d1 == '-' && d2 == '-' &&
         [y1, y2, y3, y4, m1, m2, a1, a2].all isAsciiDigit then
        let y := (y1.val.toNat - 48) * 1000 + (y2.val.toNat - 48) * 100 +
                 (y3.val.toNat - 48) * 10 + (y4.val.toNat - 48)
        let m := (m1.val.toNat - 48) * 10 + (m2.val.toNat - 48)
        let d := (a1.val.toNat - 48) * 10 + (a2.val.toNat - 48)
        let maxD := daysInMonth y m
        if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxD then
          some { year := y, month := m, day := d }
        else
          none
      else
        none
    | _ => none

def parseBoolStrict (s : String) : Option Bool :=
  match s with
  | "true" => some true
  | "false" => some false
  | _ => none

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

private def jStrList (xs : List String) : String :=
  jArr (xs.map jStr)

/-! ## Domain Enumerations -/

inductive FaultLevel where
  | fraud
  | wilfulMisconduct
  | grossNegligence
  | ordinaryNegligenceOrInnocentBreach
  deriving Repr, DecidableEq

def FaultLevel.toSlug : FaultLevel → String
  | .fraud => "fraud"
  | .wilfulMisconduct => "wilful_misconduct"
  | .grossNegligence => "gross_negligence"
  | .ordinaryNegligenceOrInnocentBreach => "ordinary_negligence_or_innocent_breach"

def parseFaultLevel (s : String) : Option FaultLevel :=
  match s with
  | "fraud" => some .fraud
  | "wilful_misconduct" => some .wilfulMisconduct
  | "gross_negligence" => some .grossNegligence
  | "ordinary_negligence_or_innocent_breach" => some .ordinaryNegligenceOrInnocentBreach
  | _ => none

inductive ClauseType where
  | exemptionExoneration
  | indemnityOutOfTrustProperty
  | bothExemptionAndIndemnity
  deriving Repr, DecidableEq

def ClauseType.toSlug : ClauseType → String
  | .exemptionExoneration => "exemption_exoneration"
  | .indemnityOutOfTrustProperty => "indemnity_out_of_trust_property"
  | .bothExemptionAndIndemnity => "both_exemption_and_indemnity"

def parseClauseType (s : String) : Option ClauseType :=
  match s with
  | "exemption_exoneration" => some .exemptionExoneration
  | "indemnity_out_of_trust_property" => some .indemnityOutOfTrustProperty
  | "both_exemption_and_indemnity" => some .bothExemptionAndIndemnity
  | _ => none

inductive PowerCategory where
  | investmentS4
  | agentsNomineesCustodians
  | trustPropertyPowersS16
  | insuranceS21
  | reversionaryValuationsAuditS24
  | otherNonSchedule3Power
  deriving Repr, DecidableEq

def PowerCategory.toSlug : PowerCategory → String
  | .investmentS4 => "investment_s4_s5_s7_s11_s12_s41i"
  | .agentsNomineesCustodians => "agents_nominees_custodians_s41b_g_h_m_n_f"
  | .trustPropertyPowersS16 => "trust_property_powers_s16"
  | .insuranceS21 => "insurance_s21"
  | .reversionaryValuationsAuditS24 => "reversionary_valuations_audit_s24"
  | .otherNonSchedule3Power => "other_non_schedule3_power"

def parsePowerCategory (s : String) : Option PowerCategory :=
  match s with
  | "investment_s4_s5_s7_s11_s12_s41i" => some .investmentS4
  | "agents_nominees_custodians_s41b_g_h_m_n_f" => some .agentsNomineesCustodians
  | "trust_property_powers_s16" => some .trustPropertyPowersS16
  | "insurance_s21" => some .insuranceS21
  | "reversionary_valuations_audit_s24" => some .reversionaryValuationsAuditS24
  | "other_non_schedule3_power" => some .otherNonSchedule3Power
  | _ => none

inductive ReservedPowerScope where
  | none
  | investmentOrAssetManagementOnly
  | beyondInvestmentOrAssetManagement
  deriving Repr, DecidableEq

def ReservedPowerScope.toSlug : ReservedPowerScope → String
  | .none => "none"
  | .investmentOrAssetManagementOnly => "investment_or_asset_management_only"
  | .beyondInvestmentOrAssetManagement => "beyond_investment_or_asset_management"

def parseReservedPowerScope (s : String) : Option ReservedPowerScope :=
  match s with
  | "none" => some .none
  | "investment_or_asset_management_only" => some .investmentOrAssetManagementOnly
  | "beyond_investment_or_asset_management" => some .beyondInvestmentOrAssetManagement
  | _ => none

inductive S41yTrusteeStatus where
  | hkOrdinarilyResidentIndividual
  | hkIncorporatedOrEstablishedBodyCorporate
  | redomiciledCompanyCap622Part17a
  | nonHkBodyCorporateCmcInHk
  | nonQualifyingTrusteePresent
  deriving Repr, DecidableEq

def parseS41yTrusteeStatus (s : String) : Option S41yTrusteeStatus :=
  match s with
  | "hk_ordinarily_resident_individual" => some .hkOrdinarilyResidentIndividual
  | "hk_incorporated_or_established_body_corporate" => some .hkIncorporatedOrEstablishedBodyCorporate
  | "redomiciled_company_cap622_part17a" => some .redomiciledCompanyCap622Part17a
  | "non_hk_body_corporate_cmc_in_hk" => some .nonHkBodyCorporateCmcInHk
  | "non_qualifying_trustee_present" => some .nonQualifyingTrusteePresent
  | _ => none

inductive TransferTiming where
  | lifetimeInterVivos
  | testamentaryOnDeath
  deriving Repr, DecidableEq

def parseTransferTiming (s : String) : Option TransferTiming :=
  match s with
  | "lifetime_inter_vivos" => some .lifetimeInterVivos
  | "testamentary_on_death" => some .testamentaryOnDeath
  | _ => none

inductive PropertyKind where
  | movable
  | immovable
  deriving Repr, DecidableEq

def parsePropertyKind (s : String) : Option PropertyKind :=
  match s with
  | "movable" => some .movable
  | "immovable" => some .immovable
  | _ => none

inductive InstrumentKind where
  | interVivosTrustInstrument
  | will
  | specialPowerAppointment
  deriving Repr, DecidableEq

def InstrumentKind.toSlug : InstrumentKind → String
  | .interVivosTrustInstrument => "inter_vivos_trust_instrument"
  | .will => "will"
  | .specialPowerAppointment => "special_power_appointment"

def parseInstrumentKind (s : String) : Option InstrumentKind :=
  match s with
  | "inter_vivos_trust_instrument" => some .interVivosTrustInstrument
  | "will" => some .will
  | "special_power_appointment" => some .specialPowerAppointment
  | _ => none

inductive TrustCategory where
  | nonCharitableBeneficiaryTrust
  | charitableTrust
  | nonCharitablePurposeTrust
  deriving Repr, DecidableEq

def TrustCategory.toSlug : TrustCategory → String
  | .nonCharitableBeneficiaryTrust => "non_charitable_beneficiary_trust"
  | .charitableTrust => "charitable_trust"
  | .nonCharitablePurposeTrust => "non_charitable_purpose_trust"

def parseTrustCategory (s : String) : Option TrustCategory :=
  match s with
  | "non_charitable_beneficiary_trust" => some .nonCharitableBeneficiaryTrust
  | "charitable_trust" => some .charitableTrust
  | "non_charitable_purpose_trust" => some .nonCharitablePurposeTrust
  | _ => none

/-! ## Mode 1: Cap. 29 s. 41W Control of Trustee Exemption Clauses -/

structure S41wResult where
  s41wEffectiveDate : YMD
  temporalRegime : String
  s41wTemporallyInForce : Bool
  mpfCarveOutApplies : Bool
  mpfS26bRecklessnessUnparameterized : Bool
  trusteeInS41wScope : Bool
  faultProhibitedByS41w : Bool
  s41wApplies : Bool
  clauseInvalidUnderS41w : Bool
  clauseInvalidUnderCommonLawFraudCore : Bool
  clauseInvalidOverall : Option Bool
  reasonCode : String
  citation : String
  deriving Repr, DecidableEq

def isFaultProhibitedByS41w : FaultLevel → Bool
  | .fraud => true
  | .wilfulMisconduct => true
  | .grossNegligence => true
  | .ordinaryNegligenceOrInnocentBreach => false

def evalExemptionClauseS41w
    (trustCreated actionDate : YMD)
    (prof remun isMpf : Bool)
    (fault : FaultLevel) : S41wResult :=
  let postReformTrust := decide (reform2013Date.toKey ≤ trustCreated.toKey)
  let effDate := if postReformTrust then reform2013Date else s41wGraceExpiryDate
  let temporallyInForce := decide (effDate.toKey ≤ actionDate.toKey)
  let preComm := decide (actionDate.toKey < reform2013Date.toKey)
  let inGrace := (!postReformTrust) && decide (actionDate.toKey < s41wGraceExpiryDate.toKey)
  let temporalRegime :=
    if preComm then "pre_2013_commencement"
    else if inGrace then "pre_2013_trust_one_year_grace_period"
    else if !postReformTrust then "pre_2013_trust_post_grace_s41w_active"
    else "post_2013_trust_s41w_immediate"
  let inScope := (!isMpf) && prof && remun
  let s41wApplies := temporallyInForce && inScope
  let faultProh := isFaultProhibitedByS41w fault
  let invS41w := s41wApplies && faultProh
  let invClFraud := decide (fault = .fraud)
  let mpfRecklessUnparam := isMpf && decide (fault = .grossNegligence)
  let invOverall : Option Bool :=
    if isMpf then
      match fault with
      | .fraud => some true
      | .wilfulMisconduct => some true
      | .grossNegligence => none
      | .ordinaryNegligenceOrInnocentBreach => some false
    else
      some (invS41w || invClFraud)
  let (reasonCode, citation) :=
    if isMpf then
      let rc :=
        match fault with
        | .fraud => "excluded_s41w2_void_under_cap485_s26"
        | .wilfulMisconduct => "excluded_s41w2_void_under_cap485_s26"
        | .grossNegligence => "excluded_s41w2_cap485_s26b_recklessness_boundary_unparameterized"
        | .ordinaryNegligenceOrInnocentBreach => "excluded_s41w2_permitted_under_cap485_s26"
      (rc,
       "Cap. 29 s. 41W(2) (MPF registered scheme excluded from s. 41W); Cap. 485 s. 26(a)-(b) (voids exemption/indemnity for dishonesty or intentional/reckless failure to exercise reasonable care)")
    else if preComm then
      ("pre_2013_commencement_s41w_not_in_force",
       "Cap. 29 Sch. 4 s. 4 (Ord. No. 13 of 2013 commenced 2013-12-01; pre-commencement acts unaffected); common law irreducible core")
    else if inGrace then
      ("pre_2013_trust_within_1y_grace_period_s41w_6b",
       "Cap. 29 s. 41W(6)(a)-(b) (pre-2013-12-01 trust: 1-year transitional grace period until 2014-12-01; acts within period unaffected)")
    else if !inScope then
      ("outside_s41w_not_remunerated_professional_trustee",
       "Cap. 29 s. 41W(1), (7) & s. 41R(1) (applies only to remunerated trustee acting in a professional capacity)")
    else if invS41w then
      ("invalid_under_s41w_3_4",
       "Cap. 29 s. 41W(1), (3)-(7) & s. 41R(1) (Ord. No. 13 of 2013, eff. 2013-12-01)")
    else
      ("permitted_under_s41w_ordinary_negligence_not_prohibited",
       "Cap. 29 s. 41W(1), (3)-(7) & s. 41R(1) (Ord. No. 13 of 2013, eff. 2013-12-01)")
  { s41wEffectiveDate := effDate
    temporalRegime := temporalRegime
    s41wTemporallyInForce := temporallyInForce
    mpfCarveOutApplies := isMpf
    mpfS26bRecklessnessUnparameterized := mpfRecklessUnparam
    trusteeInS41wScope := inScope
    faultProhibitedByS41w := faultProh
    s41wApplies := s41wApplies
    clauseInvalidUnderS41w := invS41w
    clauseInvalidUnderCommonLawFraudCore := invClFraud
    clauseInvalidOverall := invOverall
    reasonCode := reasonCode
    citation := citation }

/-! ## Mode 2: Cap. 29 s. 3A & Schedule 3 Statutory Duty of Care + Schedule 2 Listed Equity -/

structure Sch2EquityInput where
  marketCapCents : Nat
  dividendYearsInLast5 : Nat
  dividendsAllCash : Bool
  listedOnExchange : Bool
  isStructuredProduct : Bool
  deriving Repr, DecidableEq

structure DutyOfCareResult where
  powerInSchedule3 : Bool
  pre2013Trust : Bool
  postCommencementAct : Bool
  s3a4DeedEffective : Bool
  s3aApplies : Bool
  dutyOfCareStatus : String
  standardOfCareTier : String
  sch2MinMcapCents : Option Nat
  sch2MinDivYears : Option Nat
  sch2CashOnlyRequired : Option Bool
  sch2Para7aInForce : Option Bool
  sch2Authorized : Option Bool
  sch2FailureReason : Option String
  sch3S2StillRequired : Option Bool
  citation : String
  deriving Repr, DecidableEq

def evalDutyOfCareS3aSch2
    (trustCreated actionDate : YMD)
    (powerCat : PowerCategory)
    (businessOrProf specialKnowledge exclInstrument exclS3a4Deed : Bool)
    (sch2Opt : Option Sch2EquityInput) : DutyOfCareResult :=
  let postComm := decide (reform2013Date.toKey ≤ actionDate.toKey)
  let pre2013 := decide (trustCreated.toKey < reform2013Date.toKey)
  let inSch3 := decide (powerCat ≠ .otherNonSchedule3Power)
  let deedEff := pre2013 && exclS3a4Deed
  let exclValid := exclInstrument || deedEff
  let s3aApplies := postComm && inSch3 && (!exclValid)
  let stdTier :=
    if businessOrProf then "professional_objective_plus_held_out"
    else if specialKnowledge then "lay_subjective_special_knowledge"
    else "lay_ordinary_prudent_person"
  let status :=
    if !postComm then "pre_2013_commencement_common_law_applies"
    else if !inSch3 then "outside_schedule3_common_law_applies"
    else if exclInstrument then "excluded_by_trust_instrument_or_enactment_s3a3"
    else if deedEff then "excluded_by_pre2013_deed_s3a4"
    else "statutory_duty_of_care_applies_s3a"
  let minMcap := if postComm then post2013MinMcapCents else pre2013MinMcapCents
  let minDiv := if postComm then post2013MinDivYears else pre2013MinDivYears
  let cashOnly := !postComm
  let para7a := postComm
  let (outMcap, outDiv, outCash, outPara7a, outAuth, outFail, outSch3S2) :=
    match sch2Opt with
    | none => (none, none, none, none, none, none, none)
    | some eq =>
      let (auth, failR) :=
        if para7a && eq.isStructuredProduct then
          (false, some "excluded_structured_product_sch2_para7a")
        else if !eq.listedOnExchange then
          (false, some "not_listed_on_recognized_or_specified_exchange")
        else if eq.marketCapCents < minMcap then
          (false, some "below_min_market_cap_threshold")
        else if eq.dividendYearsInLast5 < minDiv then
          (false, some "insufficient_dividend_years_in_last_5")
        else if cashOnly && (!eq.dividendsAllCash) then
          (false, some "pre2013_cash_only_dividend_required")
        else
          (true, none)
      (some minMcap, some minDiv, some cashOnly, some para7a, some auth, failR, some s3aApplies)
  let citation :=
    match sch2Opt with
    | some _ =>
      if postComm then
        "Cap. 29 ss. 3A, 4(1), Sch. 2 paras. 1(a), 7A & Sch. 3 ss. 1-2 (Ord. No. 13 of 2013, eff. 2013-12-01)"
      else
        "Cap. 29 s. 4(1), pre-2013 Sch. 2 para. 1(a) (HK$10B market cap, 5/5 cash dividend) & Sch. 4 s. 4 (s. 3A not yet commenced)"
    | none =>
      if !postComm then
        "Cap. 29 Sch. 4 s. 4 (s. 3A commenced 2013-12-01; common law / equitable duty of care governs pre-2013-12-01 acts)"
      else if !inSch3 then
        "Cap. 29 s. 3A(1)-(2) & Sch. 3 (power outside Schedule 3; common law / equitable fiduciary and care duties apply)"
      else
        "Cap. 29 ss. 3(1), 3A(1)-(4) & Sch. 3 (Ord. No. 13 of 2013, eff. 2013-12-01)"
  { powerInSchedule3 := inSch3
    pre2013Trust := pre2013
    postCommencementAct := postComm
    s3a4DeedEffective := deedEff
    s3aApplies := s3aApplies
    dutyOfCareStatus := status
    standardOfCareTier := stdTier
    sch2MinMcapCents := outMcap
    sch2MinDivYears := outDiv
    sch2CashOnlyRequired := outCash
    sch2Para7aInForce := outPara7a
    sch2Authorized := outAuth
    sch2FailureReason := outFail
    sch3S2StillRequired := outSch3S2
    citation := citation }

/-! ## Mode 3: Cap. 29 Part 4D s. 41X Reserved Powers & s. 41Y Anti-Forced Heirship -/

structure S41yInput where
  expresslyHkLaw : Bool
  trusteeStatus : S41yTrusteeStatus
  transferTiming : TransferTiming
  propertyKind : PropertyKind
  capHkLaw : Bool
  capDomOrNat : Bool
  capProperLaw : Bool
  deriving Repr, DecidableEq

structure Part4dResult where
  part4dInForce : Bool
  redom2025InForce : Bool
  s41xRevivalBarred : Bool
  s41xSafeHarbourApplies : Bool
  s41xTrusteeProtected : Bool
  s41xStatus : String
  s41yTrusteeQualifies : Option Bool
  s41yHasCapacity : Option Bool
  s41yRenvoiExcluded : Option Bool
  s41yFirewallApplies : Option Bool
  s41yFailureReason : Option String
  citation : String
  deriving Repr, DecidableEq

def trusteeQualifiesS41y (status : S41yTrusteeStatus) (redom2025InForce : Bool) : Bool :=
  match status with
  | .hkOrdinarilyResidentIndividual => true
  | .hkIncorporatedOrEstablishedBodyCorporate => true
  | .nonHkBodyCorporateCmcInHk => true
  | .redomiciledCompanyCap622Part17a => redom2025InForce
  | .nonQualifyingTrusteePresent => false

def evalReservedPowersForcedHeirship
    (evalDate : YMD)
    (scope : ReservedPowerScope)
    (declaredInvalidPre2013 actedInAccordance : Bool)
    (s41yOpt : Option S41yInput) : Part4dResult :=
  let part4d := decide (reform2013Date.toKey ≤ evalDate.toKey)
  let redom := decide (ord14Redom2025Date.toKey ≤ evalDate.toKey)
  let revivalBarred := part4d && declaredInvalidPre2013
  let safeHarbour :=
    part4d && decide (scope = .investmentOrAssetManagementOnly) && (!declaredInvalidPre2013)
  let trusteeProt := safeHarbour && actedInAccordance
  let s41xStatus :=
    if !part4d then "pre_2013_commencement_part4d_not_in_force"
    else if declaredInvalidPre2013 then "revival_barred_by_s41x3_pre2013_court_invalidity"
    else
      match scope with
      | .none => "no_reserved_powers_s41x_not_engaged"
      | .investmentOrAssetManagementOnly => "protected_investment_asset_management_s41x1"
      | .beyondInvestmentOrAssetManagement => "outside_s41x1_scope_beyond_investment_asset_management"
  let (outQual, outCap, outRenvoi, outFw, outFail) :=
    match s41yOpt with
    | none => (none, none, none, none, none)
    | some y =>
      let qual := trusteeQualifiesS41y y.trusteeStatus redom
      let hasCap := y.capHkLaw || y.capDomOrNat || y.capProperLaw
      let fw :=
        part4d && y.expresslyHkLaw && qual &&
        decide (y.transferTiming = TransferTiming.lifetimeInterVivos) &&
        decide (y.propertyKind = PropertyKind.movable) && hasCap
      let failR :=
        if !part4d then
          some "pre_2013_commencement_s41y_not_in_force"
        else if !y.expresslyHkLaw then
          some "not_expressly_governed_by_hk_law_s41y1a"
        else if !qual then
          match y.trusteeStatus with
          | .redomiciledCompanyCap622Part17a =>
            some "redomiciled_company_requires_ord14_2025_commencement"
          | _ =>
            some "non_qualifying_trustee_s41y1b"
        else if y.transferTiming != TransferTiming.lifetimeInterVivos then
          some "testamentary_transfer_excluded_s41y2"
        else if y.propertyKind != PropertyKind.movable then
          some "immovable_property_excluded_s41y2_3"
        else if !hasCap then
          some "no_transferor_capacity_under_s41y2"
        else
          none
      (some qual, some hasCap, some part4d, some fw, failR)
  let citation :=
    if !part4d then
      "Cap. 29 Part 4D ss. 41X-41Y & Sch. 4 s. 4 (commenced 2013-12-01; not in force on pre-commencement evaluation date)"
    else
      match s41yOpt with
      | some _ =>
        "Cap. 29 ss. 41X(1)-(4), 41Y(1)-(4) (Ord. No. 13 of 2013, eff. 2013-12-01; s. 41Y(1)(b)(iia) added by Ord. No. 14 of 2025 s. 99, eff. 2025-05-23)"
      | none =>
        "Cap. 29 s. 41X(1)-(4) (Ord. No. 13 of 2013, eff. 2013-12-01)"
  { part4dInForce := part4d
    redom2025InForce := redom
    s41xRevivalBarred := revivalBarred
    s41xSafeHarbourApplies := safeHarbour
    s41xTrusteeProtected := trusteeProt
    s41xStatus := s41xStatus
    s41yTrusteeQualifies := outQual
    s41yHasCapacity := outCap
    s41yRenvoiExcluded := outRenvoi
    s41yFirewallApplies := outFw
    s41yFailureReason := outFail
    citation := citation }

/-! ## Mode 4: Cap. 257 Perpetuities and Accumulations Ordinance -/

inductive Cap257Regime where
  | pre1970CommonLaw
  | part3Legacy1970To2013
  | part3LegacyCarveoutPre2013Will
  | part3LegacyCarveoutPre2013SpecialPower
  | part2Post2013Reform
  deriving Repr, DecidableEq

def Cap257Regime.toSlug : Cap257Regime → String
  | .pre1970CommonLaw => "pre_1970_common_law"
  | .part3Legacy1970To2013 => "part3_legacy_1970_to_2013"
  | .part3LegacyCarveoutPre2013Will => "part3_legacy_carveout_pre2013_will"
  | .part3LegacyCarveoutPre2013SpecialPower => "part3_legacy_carveout_pre2013_special_power"
  | .part2Post2013Reform => "part2_post_2013_reform"

structure Cap257Result where
  regime : Cap257Regime
  part2Applies : Bool
  part3Applies : Bool
  rapAbolished : Bool
  unlimitedDurationPermitted : Bool
  charitablePerpetualDurationExempt : Bool
  purposeLimitRetained : Bool
  waitAndSeeS8Applies : Bool
  s6Fixed80yOptionAvailable : Bool
  specifiedPerpetuityValid : Option Bool
  perpetuityPeriodStatus : String
  perpetuityPeriodEndDate : Option YMD
  reaAbolished : Bool
  charitableS3b21yCapApplies : Bool
  effectiveAccumulationCapYears : Option Nat
  accumulationTruncatedAt21y : Bool
  charitableS3bEndDate : Option YMD
  accumulationStatus : String
  citation : String
  deriving Repr, DecidableEq

def classifyCap257Regime
    (effDate : YMD)
    (instKind : InstrumentKind)
    (willExecOpt powerCreatedOpt : Option YMD) : Cap257Regime :=
  if effDate.toKey < cap257Orig1970Date.toKey then
    .pre1970CommonLaw
  else if effDate.toKey < reform2013Date.toKey then
    .part3Legacy1970To2013
  else
    match instKind, willExecOpt, powerCreatedOpt with
    | .will, some w, _ =>
      if w.toKey < reform2013Date.toKey then .part3LegacyCarveoutPre2013Will
      else .part2Post2013Reform
    | .specialPowerAppointment, _, some pc =>
      if pc.toKey < reform2013Date.toKey then .part3LegacyCarveoutPre2013SpecialPower
      else .part2Post2013Reform
    | _, _, _ => .part2Post2013Reform

def evalCap257
    (effDate : YMD)
    (instKind : InstrumentKind)
    (willExecOpt powerCreatedOpt : Option YMD)
    (trustCat : TrustCategory)
    (specPerpOpt creatingPerpOpt : Option Nat)
    (hasAccum : Bool)
    (accumStartOpt : Option YMD)
    (proposedAccumOpt : Option Nat)
    (ceasesSettlorDeath byCourtOrder : Bool) : Cap257Result :=
  let regime := classifyCap257Regime effDate instKind willExecOpt powerCreatedOpt
  let part2 := decide (regime = .part2Post2013Reform)
  let part3 :=
    match regime with
    | .part3Legacy1970To2013 => true
    | .part3LegacyCarveoutPre2013Will => true
    | .part3LegacyCarveoutPre2013SpecialPower => true
    | _ => false
  let isPurpose := decide (trustCat = .nonCharitablePurposeTrust)
  let isCharitable := decide (trustCat = .charitableTrust)
  let rapAbolished := part2 && (!isPurpose)
  let unlimDur := (!isPurpose) && (isCharitable || part2)
  let waitAndSee := part3 && (!isPurpose)
  let s6OptAvail := part3 && (!isPurpose) && decide (instKind ≠ .specialPowerAppointment)
  let (perpValid, perpStatus, perpEnd) :=
    if isPurpose then
      (none, "non_charitable_purpose_trust_s3c_common_law_limits_apply", none)
    else if part2 then
      let endOpt := specPerpOpt.map (inclusiveYearsEnd effDate)
      (some true, "valid_unlimited_or_instrument_defined_s3a", endOpt)
    else if isCharitable then
      let endOpt :=
        match instKind, powerCreatedOpt, specPerpOpt, creatingPerpOpt with
        | .specialPowerAppointment, some pc, none, some cy => some (inclusiveYearsEnd pc cy)
        | .specialPowerAppointment, _, _, _ => none
        | _, _, some y, _ => some (inclusiveYearsEnd effDate y)
        | _, _, none, _ => none
      (some true, "charitable_endowment_exempt_from_duration_cap_pre2013_remote_vesting_rap_applies", endOpt)
    else if part3 then
      match instKind, powerCreatedOpt with
      | .specialPowerAppointment, some pc =>
        match specPerpOpt with
        | some _ =>
          (some false, "invalid_fresh_s6_period_on_special_power_s6_2", none)
        | none =>
          match creatingPerpOpt with
          | some cy =>
            let pcPost1970 := decide (cap257Orig1970Date.toKey ≤ pc.toKey)
            let maxC := if pcPost1970 then legacyS6MaxFixedYears else commonLawTailYears
            if cy ≤ maxC then
              (some true,
               if pcPost1970 then "valid_inherited_s6_fixed_period_s6_2"
               else "valid_inherited_pre1970_gross_period",
               some (inclusiveYearsEnd pc cy))
            else
              (some false,
               if pcPost1970 then "creating_instrument_exceeds_s6_80y_cap"
               else "creating_instrument_pre1970_exceeds_21y_gross",
               none)
          | none =>
            (some true, "valid_common_law_life_plus_21y_with_s8_wait_and_see", none)
      | _, _ =>
        match specPerpOpt with
        | none =>
          (some true, "valid_common_law_life_plus_21y_with_s8_wait_and_see", none)
        | some y =>
          if y ≤ legacyS6MaxFixedYears then
            (some true, "valid_s6_fixed_period_within_80y", some (inclusiveYearsEnd effDate y))
          else
            (some false, "exceeds_s6_80y_fixed_perpetuity_cap", none)
    else
      -- pre_1970_common_law
      match instKind, powerCreatedOpt with
      | .specialPowerAppointment, some pc =>
        match specPerpOpt with
        | some _ =>
          (some false, "pre_1970_special_power_cannot_reset_perpetuity_period", none)
        | none =>
          match creatingPerpOpt with
          | some cy =>
            if cy ≤ commonLawTailYears then
              (some true, "valid_inherited_pre1970_gross_period", some (inclusiveYearsEnd pc cy))
            else
              (some false, "creating_instrument_pre1970_exceeds_21y_gross", none)
          | none =>
            (some true, "pre_1970_common_law_life_plus_21y_no_s8_wait_and_see", none)
      | _, _ =>
        match specPerpOpt with
        | none =>
          (some true, "pre_1970_common_law_life_plus_21y_no_s8_wait_and_see", none)
        | some y =>
          if y ≤ commonLawTailYears then
            (some true, "pre_1970_common_law_gross_period_within_21y", some (inclusiveYearsEnd effDate y))
          else
            (some false, "pre_1970_exceeds_common_law_21y_in_gross_no_s6_80y_option", none)
  let reaAbolished := part2 && decide (trustCat = .nonCharitableBeneficiaryTrust)
  let s3bCap := part2 && isCharitable && hasAccum && (!byCourtOrder) && (!ceasesSettlorDeath)
  let (effCap, s3bEnd, trunc, accumStatus) :=
    if !hasAccum then
      (none, none, false, "no_accumulation_clause")
    else if isPurpose then
      (none, none, false, "non_charitable_purpose_trust_s3c_common_law_limits_apply")
    else if part2 && (!isCharitable) then
      (none, none, false, "unlimited_accumulation_abolished_s3a")
    else if part2 && isCharitable then
      if byCourtOrder then
        (none, none, false, "charitable_exempt_court_order_s3b_1")
      else if ceasesSettlorDeath then
        (none, none, false, "charitable_exempt_settlor_death_s3b_3")
      else
        let endOpt := accumStartOpt.map (fun d => inclusiveYearsEnd d charitableS3bMaxAccumYears)
        let isTrunc :=
          match proposedAccumOpt with
          | some py => decide (charitableS3bMaxAccumYears < py)
          | none => false
        (some charitableS3bMaxAccumYears,
         endOpt,
         isTrunc,
         if isTrunc then "charitable_truncated_to_21y_s3b_2" else "charitable_valid_within_21y_s3b_2")
    else if part3 then
      (if ceasesSettlorDeath then none else some commonLawTailYears,
       none, false, "legacy_part3_s17_six_periods_apply")
    else
      match instKind with
      | .will => (some commonLawTailYears, none, false, "pre_1970_thellusson_will_21y_from_death_or_minority")
      | _ =>
        if ceasesSettlorDeath then
          (none, none, false, "pre_1970_thellusson_settlor_life_permitted")
        else
          (none, none, false, "pre_1970_thellusson_no_21y_inter_vivos_in_gross")
  let citation :=
    if regime == .pre1970CommonLaw then
      "Cap. 257 s. 3(2) (pre-1970-03-13: common law RAP, charitable duration exempt, Accumulations Act 1800 / Jagger v Jagger no 21y inter vivos accumulation in gross)"
    else if part3 then
      "Cap. 257 ss. 3(2), 3(2A), 6(1)-(2), 8 & 17(1)-(4) (Part 3: <=80y fixed period, wait-and-see, 6 accumulation periods incl. minorities/debts; charitable duration exempt)"
    else if isPurpose then
      "Cap. 257 ss. 3(1A), 3C (Ord. No. 13 of 2013, eff. 2013-12-01: Part 2 does not affect rules of law limiting non-charitable purpose trust duration)"
    else if isCharitable then
      "Cap. 257 ss. 3(1A), 3A(1)-(2), 3B(1)-(5) (Ord. No. 13 of 2013, eff. 2013-12-01: charitable accumulation capped at 21y unless court order or settlor death)"
    else
      "Cap. 257 ss. 3(1A), 3A(1)-(2) (Ord. No. 13 of 2013, eff. 2013-12-01: RAP & REA abolished; unlimited duration permitted)"
  { regime := regime
    part2Applies := part2
    part3Applies := part3
    rapAbolished := rapAbolished
    unlimitedDurationPermitted := unlimDur
    charitablePerpetualDurationExempt := isCharitable
    purposeLimitRetained := isPurpose
    waitAndSeeS8Applies := waitAndSee
    s6Fixed80yOptionAvailable := s6OptAvail
    specifiedPerpetuityValid := perpValid
    perpetuityPeriodStatus := perpStatus
    perpetuityPeriodEndDate := perpEnd
    reaAbolished := reaAbolished
    charitableS3b21yCapApplies := s3bCap
    effectiveAccumulationCapYears := effCap
    accumulationTruncatedAt21y := trunc
    charitableS3bEndDate := s3bEnd
    accumulationStatus := accumStatus
    citation := citation }

/-! ## Universal General-Property Kernel Theorems (Tier 3) -/

/-- Cap. 29 s. 41W(2): approved trustees of MPF registered schemes are always excluded from s. 41W. -/
theorem s41w_mpf_scheme_always_excluded
    (trustCreated actionDate : YMD) (prof remun : Bool) (fault : FaultLevel) :
    let r := evalExemptionClauseS41w trustCreated actionDate prof remun true fault
    r.s41wApplies = false ∧ r.clauseInvalidUnderS41w = false ∧ r.mpfCarveOutApplies = true := by
  simp [evalExemptionClauseS41w]

/-- Cap. 485 s. 26(b): under an MPF registered scheme, wilful misconduct exemption/indemnity is void overall despite s. 41W(2). -/
theorem s41w_mpf_wilful_misconduct_void_under_cap485_s26b
    (trustCreated actionDate : YMD) (prof remun : Bool) :
    let r := evalExemptionClauseS41w trustCreated actionDate prof remun true .wilfulMisconduct
    r.clauseInvalidUnderS41w = false ∧ r.clauseInvalidOverall = some true := by
  simp [evalExemptionClauseS41w]

/-- Cap. 485 s. 26(b): MPF gross negligence depends on unparameterized recklessness, returning `none` and triggering tier step-down. -/
theorem s41w_mpf_gross_negligence_unparameterized_steps_down
    (trustCreated actionDate : YMD) (prof remun : Bool) :
    let r := evalExemptionClauseS41w trustCreated actionDate prof remun true .grossNegligence
    r.clauseInvalidUnderS41w = false ∧ r.clauseInvalidOverall = none ∧
      r.mpfS26bRecklessnessUnparameterized = true := by
  simp [evalExemptionClauseS41w]

/-- Cap. 29 s. 41W(6)(a)-(b): pre-2013-12-01 trusts enjoy a 1-year grace period until 2014-12-01. -/
theorem s41w_pre2013_trust_grace_period_immune
    (trustCreated actionDate : YMD) (prof remun isMpf : Bool) (fault : FaultLevel)
    (hPreTrust : trustCreated.toKey < reform2013Date.toKey)
    (hPreGrace : actionDate.toKey < s41wGraceExpiryDate.toKey) :
    let r := evalExemptionClauseS41w trustCreated actionDate prof remun isMpf fault
    r.s41wTemporallyInForce = false ∧ r.clauseInvalidUnderS41w = false := by
  have hNotPost : ¬(reform2013Date.toKey ≤ trustCreated.toKey) := Nat.not_le.mpr hPreTrust
  have hNotInForce : ¬(s41wGraceExpiryDate.toKey ≤ actionDate.toKey) := Nat.not_le.mpr hPreGrace
  simp [evalExemptionClauseS41w, hNotPost, hNotInForce]

/-- Cap. 29 s. 41W(5): trusts created on or after 2013-12-01 are immediately subject to s. 41W. -/
theorem s41w_post2013_trust_immediate_on_or_after_commencement
    (trustCreated actionDate : YMD) (prof remun isMpf : Bool) (fault : FaultLevel)
    (hPostTrust : reform2013Date.toKey ≤ trustCreated.toKey)
    (hPostAct : reform2013Date.toKey ≤ actionDate.toKey) :
    let r := evalExemptionClauseS41w trustCreated actionDate prof remun isMpf fault
    r.s41wTemporallyInForce = true ∧ r.s41wEffectiveDate = reform2013Date := by
  simp [evalExemptionClauseS41w, hPostTrust, hPostAct]

/-- Cap. 29 s. 41W(1), (7) & s. 41R(1): s. 41W applies only when trustee is both professional and remunerated. -/
theorem s41w_requires_both_professional_and_remunerated
    (trustCreated actionDate : YMD) (prof remun isMpf : Bool) (fault : FaultLevel)
    (hMissing : prof = false ∨ remun = false) :
    let r := evalExemptionClauseS41w trustCreated actionDate prof remun isMpf fault
    r.s41wApplies = false ∧ r.clauseInvalidUnderS41w = false := by
  rcases hMissing with hP | hR
  · simp [evalExemptionClauseS41w, hP]
  · simp [evalExemptionClauseS41w, hR]

/-- Cap. 29 s. 41W(3)-(4) & Cap. 485 s. 26: ordinary negligence or innocent breach is never invalidated. -/
theorem s41w_ordinary_negligence_never_invalidated_by_s41w
    (trustCreated actionDate : YMD) (prof remun isMpf : Bool) :
    let r := evalExemptionClauseS41w trustCreated actionDate prof remun isMpf .ordinaryNegligenceOrInnocentBreach
    r.clauseInvalidUnderS41w = false ∧ r.clauseInvalidOverall = some false := by
  cases isMpf <;> simp [evalExemptionClauseS41w, isFaultProhibitedByS41w]

/-- Common law irreducible core & Cap. 485 s. 26(a): exemption for trustee's own fraud is always invalid overall. -/
theorem s41w_fraud_always_invalid_overall
    (trustCreated actionDate : YMD) (prof remun isMpf : Bool) :
    let r := evalExemptionClauseS41w trustCreated actionDate prof remun isMpf .fraud
    r.clauseInvalidUnderCommonLawFraudCore = true ∧ r.clauseInvalidOverall = some true := by
  cases isMpf <;> simp [evalExemptionClauseS41w]

/-- Cap. 29 Sch. 4 s. 4: acts done before 2013-12-01 never trigger the s. 3A statutory duty of care. -/
theorem s3a_pre2013_act_never_triggers_statutory_duty
    (trustCreated actionDate : YMD) (powerCat : PowerCategory)
    (businessOrProf specialKnowledge exclInstrument exclS3a4Deed : Bool)
    (sch2Opt : Option Sch2EquityInput)
    (hPreAct : actionDate.toKey < reform2013Date.toKey) :
    (evalDutyOfCareS3aSch2 trustCreated actionDate powerCat businessOrProf specialKnowledge
      exclInstrument exclS3a4Deed sch2Opt).s3aApplies = false := by
  have hNotPost : ¬(reform2013Date.toKey ≤ actionDate.toKey) := Nat.not_le.mpr hPreAct
  simp [evalDutyOfCareS3aSch2, hNotPost]

/-- Cap. 29 s. 3A(1) & Sch. 3: powers outside Schedule 3 never trigger the statutory duty of care. -/
theorem s3a_non_schedule3_power_never_triggers_statutory_duty
    (trustCreated actionDate : YMD)
    (businessOrProf specialKnowledge exclInstrument exclS3a4Deed : Bool)
    (sch2Opt : Option Sch2EquityInput) :
    (evalDutyOfCareS3aSch2 trustCreated actionDate .otherNonSchedule3Power businessOrProf
      specialKnowledge exclInstrument exclS3a4Deed sch2Opt).s3aApplies = false := by
  simp [evalDutyOfCareS3aSch2]

/-- Cap. 29 s. 3A(4): statutory opt-out by deed is available only for trusts created before 2013-12-01. -/
theorem s3a4_deed_only_effective_for_pre2013_trusts
    (trustCreated actionDate : YMD) (powerCat : PowerCategory)
    (businessOrProf specialKnowledge exclInstrument exclS3a4Deed : Bool)
    (sch2Opt : Option Sch2EquityInput)
    (hPostTrust : reform2013Date.toKey ≤ trustCreated.toKey) :
    (evalDutyOfCareS3aSch2 trustCreated actionDate powerCat businessOrProf specialKnowledge
      exclInstrument exclS3a4Deed sch2Opt).s3a4DeedEffective = false := by
  have hNotPre : ¬(trustCreated.toKey < reform2013Date.toKey) := Nat.not_lt.mpr hPostTrust
  simp [evalDutyOfCareS3aSch2, hNotPre]

/-- Cap. 29 Sch. 2 para. 7A: on or after 2013-12-01, Cap. 571 structured products are never authorized. -/
theorem sch2_post2013_structured_product_always_excluded
    (trustCreated actionDate : YMD) (powerCat : PowerCategory)
    (businessOrProf specialKnowledge exclInstrument exclS3a4Deed : Bool)
    (mcap divYears : Nat) (divCash listed : Bool)
    (hPostAct : reform2013Date.toKey ≤ actionDate.toKey) :
    (evalDutyOfCareS3aSch2 trustCreated actionDate powerCat businessOrProf specialKnowledge
      exclInstrument exclS3a4Deed
      (some { marketCapCents := mcap, dividendYearsInLast5 := divYears,
              dividendsAllCash := divCash, listedOnExchange := listed,
              isStructuredProduct := true })).sch2Authorized = some false := by
  simp [evalDutyOfCareS3aSch2, hPostAct]

/-- Cap. 29 Sch. 2 para. 1(a): post-2013 listed equity authorization is monotone in market cap and dividend years. -/
theorem sch2_post2013_equity_monotone_in_market_cap_and_dividends
    (trustCreated actionDate : YMD) (powerCat : PowerCategory)
    (businessOrProf specialKnowledge exclInstrument exclS3a4Deed : Bool)
    (mcap1 mcap2 div1 div2 : Nat) (divCash listed isStruct : Bool)
    (hPostAct : reform2013Date.toKey ≤ actionDate.toKey)
    (hMcap : mcap1 ≤ mcap2) (hDiv : div1 ≤ div2)
    (hPass : (evalDutyOfCareS3aSch2 trustCreated actionDate powerCat businessOrProf specialKnowledge
      exclInstrument exclS3a4Deed
      (some { marketCapCents := mcap1, dividendYearsInLast5 := div1,
              dividendsAllCash := divCash, listedOnExchange := listed,
              isStructuredProduct := isStruct })).sch2Authorized = some true) :
    (evalDutyOfCareS3aSch2 trustCreated actionDate powerCat businessOrProf specialKnowledge
      exclInstrument exclS3a4Deed
      (some { marketCapCents := mcap2, dividendYearsInLast5 := div2,
              dividendsAllCash := divCash, listedOnExchange := listed,
              isStructuredProduct := isStruct })).sch2Authorized = some true := by
  simp only [evalDutyOfCareS3aSch2, hPostAct, decide_true, Bool.not_true, Bool.false_and,
    Bool.true_and, ite_true] at hPass ⊢
  cases isStruct
  · cases listed
    · simp at hPass
    · simp only [Bool.not_true] at hPass ⊢
      by_cases hM1 : mcap1 < post2013MinMcapCents
      · simp [hM1] at hPass
      · have hM2 : ¬(mcap2 < post2013MinMcapCents) := by omega
        by_cases hD1 : div1 < post2013MinDivYears
        · simp [hM1, hD1] at hPass
        · have hD2 : ¬(div2 < post2013MinDivYears) := by omega
          simp [hM2, hD2]
  · simp at hPass

/-- Cap. 29 s. 41X(3): a trust declared invalid by a court before 2013-12-01 is never revived by s. 41X. -/
theorem s41x3_pre2013_invalid_trust_never_revived
    (evalDate : YMD) (scope : ReservedPowerScope) (acted : Bool) (s41yOpt : Option S41yInput) :
    let r := evalReservedPowersForcedHeirship evalDate scope true acted s41yOpt
    r.s41xSafeHarbourApplies = false ∧ r.s41xTrusteeProtected = false := by
  simp [evalReservedPowersForcedHeirship]

/-- Cap. 29 s. 41X(1): reserved powers beyond investment or asset management fall outside the s. 41X safe harbour. -/
theorem s41x_beyond_investment_scope_outside_safe_harbour
    (evalDate : YMD) (invalidPre acted : Bool) (s41yOpt : Option S41yInput) :
    let r := evalReservedPowersForcedHeirship evalDate .beyondInvestmentOrAssetManagement invalidPre acted s41yOpt
    r.s41xSafeHarbourApplies = false ∧ r.s41xTrusteeProtected = false := by
  simp [evalReservedPowersForcedHeirship]

/-- Cap. 29 s. 41Y(2)-(3): immovable property or testamentary transfers are never shielded by s. 41Y. -/
theorem s41y_immovable_or_testamentary_never_protected
    (evalDate : YMD) (scope : ReservedPowerScope) (invalidPre acted : Bool) (y : S41yInput)
    (hExcl : y.propertyKind = .immovable ∨ y.transferTiming = .testamentaryOnDeath) :
    (evalReservedPowersForcedHeirship evalDate scope invalidPre acted (some y)).s41yFirewallApplies = some false := by
  rcases hExcl with hProp | hTim
  · simp [evalReservedPowersForcedHeirship, hProp]
  · simp [evalReservedPowersForcedHeirship, hTim]

/-- Cap. 29 s. 41Y(1)(b)(iia) (Ord. No. 14 of 2025 s. 99): re-domiciled company status requires evaluation >= 2025-05-23. -/
theorem s41y_redomiciled_company_requires_2025_commencement
    (evalDate : YMD) (scope : ReservedPowerScope) (invalidPre acted : Bool) (y : S41yInput)
    (hPre2025 : evalDate.toKey < ord14Redom2025Date.toKey)
    (hRedom : y.trusteeStatus = .redomiciledCompanyCap622Part17a) :
    (evalReservedPowersForcedHeirship evalDate scope invalidPre acted (some y)).s41yFirewallApplies = some false := by
  have hNotRedom : ¬(ord14Redom2025Date.toKey ≤ evalDate.toKey) := Nat.not_le.mpr hPre2025
  simp [evalReservedPowersForcedHeirship, trusteeQualifiesS41y, hNotRedom, hRedom]

/-- Cap. 29 s. 41Y(1)(a) & (2): absence of express HK governing law or transferor capacity bars s. 41Y protection. -/
theorem s41y_requires_hk_law_and_capacity
    (evalDate : YMD) (scope : ReservedPowerScope) (invalidPre acted : Bool) (y : S41yInput)
    (hFail : y.expresslyHkLaw = false ∨ (y.capHkLaw = false ∧ y.capDomOrNat = false ∧ y.capProperLaw = false)) :
    (evalReservedPowersForcedHeirship evalDate scope invalidPre acted (some y)).s41yFirewallApplies = some false := by
  rcases hFail with hLaw | ⟨h1, h2, h3⟩
  · simp [evalReservedPowersForcedHeirship, hLaw]
  · simp [evalReservedPowersForcedHeirship, h1, h2, h3]

private theorem cap257Orig_lt_reform : cap257Orig1970Date.toKey < reform2013Date.toKey := by
  decide

/-- Cap. 257 s. 3(1A)(a) & s. 3(2A)(a): a will executed before 2013-12-01 remains in Part 3 even if effective post-2013. -/
theorem cap257_pre2013_will_stays_in_part3_even_if_effective_post2013
    (effDate willExec : YMD) (trustCat : TrustCategory)
    (specPerp creatingPerp : Option Nat) (hasAccum : Bool)
    (accumStart : Option YMD) (proposedAccum : Option Nat)
    (ceasesDeath byCourt : Bool)
    (hEffPost : reform2013Date.toKey ≤ effDate.toKey)
    (hWillPre : willExec.toKey < reform2013Date.toKey) :
    let r := evalCap257 effDate .will (some willExec) none trustCat specPerp creatingPerp
               hasAccum accumStart proposedAccum ceasesDeath byCourt
    r.part2Applies = false ∧ r.part3Applies = true ∧ r.rapAbolished = false := by
  have hOrigLt := cap257Orig_lt_reform
  have hNotPre1970 : ¬(effDate.toKey < cap257Orig1970Date.toKey) := by omega
  have hNotPre2013 : ¬(effDate.toKey < reform2013Date.toKey) := Nat.not_lt.mpr hEffPost
  have hReg : classifyCap257Regime effDate .will (some willExec) none = .part3LegacyCarveoutPre2013Will := by
    unfold classifyCap257Regime
    simp only [hNotPre1970, hNotPre2013, hWillPre, ite_false, ite_true]
  dsimp only [evalCap257]
  rw [hReg]
  simp

/-- Cap. 257 s. 3(1A)(b) & s. 3(2A)(b): exercising a pre-2013 special power stays in Part 3 even post-2013. -/
theorem cap257_pre2013_special_power_stays_in_part3_even_if_exercised_post2013
    (effDate powerCreated : YMD) (trustCat : TrustCategory)
    (specPerp creatingPerp : Option Nat) (hasAccum : Bool)
    (accumStart : Option YMD) (proposedAccum : Option Nat)
    (ceasesDeath byCourt : Bool)
    (hEffPost : reform2013Date.toKey ≤ effDate.toKey)
    (hPowerPre : powerCreated.toKey < reform2013Date.toKey) :
    let r := evalCap257 effDate .specialPowerAppointment none (some powerCreated) trustCat
               specPerp creatingPerp hasAccum accumStart proposedAccum ceasesDeath byCourt
    r.part2Applies = false ∧ r.part3Applies = true ∧ r.rapAbolished = false := by
  have hOrigLt := cap257Orig_lt_reform
  have hNotPre1970 : ¬(effDate.toKey < cap257Orig1970Date.toKey) := by omega
  have hNotPre2013 : ¬(effDate.toKey < reform2013Date.toKey) := Nat.not_lt.mpr hEffPost
  have hReg : classifyCap257Regime effDate .specialPowerAppointment none (some powerCreated) =
      .part3LegacyCarveoutPre2013SpecialPower := by
    unfold classifyCap257Regime
    simp only [hNotPre1970, hNotPre2013, hPowerPre, ite_false, ite_true]
  dsimp only [evalCap257]
  rw [hReg]
  simp

/-- Cap. 257 s. 3C: Part 2 never grants unlimited duration or RAP abolition to non-charitable purpose trusts. -/
theorem cap257_s3c_non_charitable_purpose_trust_never_unlimited
    (effDate : YMD) (instKind : InstrumentKind)
    (willExec powerCreated : Option YMD)
    (specPerp creatingPerp : Option Nat) (hasAccum : Bool)
    (accumStart : Option YMD) (proposedAccum : Option Nat)
    (ceasesDeath byCourt : Bool) :
    let r := evalCap257 effDate instKind willExec powerCreated .nonCharitablePurposeTrust
               specPerp creatingPerp hasAccum accumStart proposedAccum ceasesDeath byCourt
    r.unlimitedDurationPermitted = false ∧ r.rapAbolished = false ∧
      r.purposeLimitRetained = true ∧ r.specifiedPerpetuityValid = none := by
  dsimp only [evalCap257]
  simp

/-- Hong Kong equity & Cap. 257: exclusively charitable trusts are exempt from perpetual-duration caps across all eras. -/
theorem cap257_charitable_trust_always_permits_unlimited_duration
    (effDate : YMD) (instKind : InstrumentKind)
    (willExec powerCreated : Option YMD)
    (specPerp creatingPerp : Option Nat) (hasAccum : Bool)
    (accumStart : Option YMD) (proposedAccum : Option Nat)
    (ceasesDeath byCourt : Bool) :
    let r := evalCap257 effDate instKind willExec powerCreated .charitableTrust
               specPerp creatingPerp hasAccum accumStart proposedAccum ceasesDeath byCourt
    r.unlimitedDurationPermitted = true ∧ r.charitablePerpetualDurationExempt = true ∧
      r.specifiedPerpetuityValid = some true := by
  dsimp only [evalCap257]
  cases hReg : classifyCap257Regime effDate instKind willExec powerCreated <;> simp

/-- Cap. 257 s. 6(1): under Part 3, specifying a fixed perpetuity period exceeding 80 years for a non-charitable beneficiary trust is invalid. -/
theorem cap257_part3_fixed_period_over_80y_invalid
    (effDate : YMD) (y : Nat)
    (hasAccum : Bool) (accumStart : Option YMD) (proposedAccum : Option Nat)
    (ceasesDeath byCourt : Bool)
    (hPost1970 : cap257Orig1970Date.toKey ≤ effDate.toKey)
    (hPre2013 : effDate.toKey < reform2013Date.toKey)
    (hOver80 : legacyS6MaxFixedYears < y) :
    (evalCap257 effDate .interVivosTrustInstrument none none .nonCharitableBeneficiaryTrust (some y) none
      hasAccum accumStart proposedAccum ceasesDeath byCourt).specifiedPerpetuityValid = some false := by
  have hNotPre1970 : ¬(effDate.toKey < cap257Orig1970Date.toKey) := Nat.not_lt.mpr hPost1970
  have hNotLe80 : ¬(y ≤ legacyS6MaxFixedYears) := Nat.not_le.mpr hOver80
  have hReg : classifyCap257Regime effDate .interVivosTrustInstrument none none = .part3Legacy1970To2013 := by
    unfold classifyCap257Regime
    simp only [hNotPre1970, hPre2013, ite_false, ite_true]
  dsimp only [evalCap257]
  rw [hReg]
  simp [hNotLe80]

/-- Cap. 257 s. 6(2): an appointment exercising a Part 3 special power for a non-charitable beneficiary trust cannot specify a fresh s. 6(1) fixed period. -/
theorem cap257_s6_2_special_power_cannot_specify_fresh_fixed_period
    (effDate powerCreated : YMD) (y : Nat)
    (creatingPerp : Option Nat) (hasAccum : Bool)
    (accumStart : Option YMD) (proposedAccum : Option Nat)
    (ceasesDeath byCourt : Bool)
    (hPost1970 : cap257Orig1970Date.toKey ≤ effDate.toKey)
    (hPowerPre : powerCreated.toKey < reform2013Date.toKey) :
    (evalCap257 effDate .specialPowerAppointment none (some powerCreated) .nonCharitableBeneficiaryTrust
      (some y) creatingPerp hasAccum accumStart proposedAccum ceasesDeath byCourt).specifiedPerpetuityValid = some false := by
  have hNotPre1970 : ¬(effDate.toKey < cap257Orig1970Date.toKey) := Nat.not_lt.mpr hPost1970
  by_cases hPre2013 : effDate.toKey < reform2013Date.toKey
  · have hReg : classifyCap257Regime effDate .specialPowerAppointment none (some powerCreated) =
        .part3Legacy1970To2013 := by
      unfold classifyCap257Regime
      simp only [hNotPre1970, hPre2013, ite_false, ite_true]
    dsimp only [evalCap257]
    rw [hReg]
    simp
  · have hReg : classifyCap257Regime effDate .specialPowerAppointment none (some powerCreated) =
        .part3LegacyCarveoutPre2013SpecialPower := by
      unfold classifyCap257Regime
      simp only [hNotPre1970, hPre2013, hPowerPre, ite_false, ite_true]
    dsimp only [evalCap257]
    rw [hReg]
    simp

/-- Cap. 257 s. 3B(1)-(3): Part 2 charitable trust accumulations are capped at 21y unless court-ordered or tied to settlor's death. -/
theorem cap257_charitable_s3b_caps_accumulation_at_21y_unless_exempt
    (effDate : YMD) (specPerp : Option Nat) (accumStart : Option YMD) (py : Nat)
    (hPost2013 : reform2013Date.toKey ≤ effDate.toKey)
    (hOver21 : charitableS3bMaxAccumYears < py) :
    let r := evalCap257 effDate .interVivosTrustInstrument none none .charitableTrust
               specPerp none true accumStart (some py) false false
    r.charitableS3b21yCapApplies = true ∧
      r.effectiveAccumulationCapYears = some 21 ∧
      r.accumulationTruncatedAt21y = true := by
  have hOrigLt := cap257Orig_lt_reform
  have hNotPre1970 : ¬(effDate.toKey < cap257Orig1970Date.toKey) := by omega
  have hNotPre2013 : ¬(effDate.toKey < reform2013Date.toKey) := Nat.not_lt.mpr hPost2013
  have hReg : classifyCap257Regime effDate .interVivosTrustInstrument none none = .part2Post2013Reform := by
    unfold classifyCap257Regime
    simp only [hNotPre1970, hNotPre2013, ite_false]
  have h21 : 21 < py := hOver21
  dsimp only [evalCap257]
  rw [hReg]
  simp [charitableS3bMaxAccumYears, h21]

/-- Accumulations Act 1800 / Jagger v Jagger: pre-1970-03-13 inter vivos settlements had no 21-year fixed accumulation period in gross. -/
theorem cap257_pre1970_inter_vivos_no_21y_accumulation_in_gross
    (effDate : YMD) (trustCat : TrustCategory)
    (specPerp : Option Nat) (accumStart : Option YMD) (proposedAccum : Option Nat)
    (byCourt : Bool)
    (hPre1970 : effDate.toKey < cap257Orig1970Date.toKey)
    (hNotPurpose : trustCat ≠ .nonCharitablePurposeTrust) :
    let r := evalCap257 effDate .interVivosTrustInstrument none none trustCat
               specPerp none true accumStart proposedAccum false byCourt
    r.effectiveAccumulationCapYears = none ∧
      r.accumulationStatus = "pre_1970_thellusson_no_21y_inter_vivos_in_gross" := by
  have hReg : classifyCap257Regime effDate .interVivosTrustInstrument none none = .pre1970CommonLaw := by
    unfold classifyCap257Regime
    simp only [hPre1970, ite_true]
  dsimp only [evalCap257]
  rw [hReg]
  simp [hNotPurpose]

/-! ## CLI Entry Point & Auto-Registered Plugin Table -/

private def parseOptIso (s : String) (field : String) : Except String (Option YMD) :=
  if s.isEmpty then .ok none
  else
    match parseIsoStrict s with
    | some d => .ok (some d)
    | none => .error s!"Invalid strict ISO {field}: {s}"

private def parseOptNatRange (s : String) (field : String) (lo hi : Nat) : Except String (Option Nat) :=
  if s.isEmpty then .ok none
  else
    match parseNatStrict s with
    | some n =>
      if n ≥ lo && n ≤ hi then .ok (some n)
      else .error s!"{field} out of bounds [{lo}, {hi}]: {s}"
    | none => .error s!"Invalid {field}: {s}"

def runCap29Cli (args : List String) : IO UInt32 := do
  let res : Except String String :=
    match args with
    | ["exemption_clause_s41w", createdStr, actionStr, profStr, remunStr, mpfStr, faultStr, clauseStr] => do
      let created ← match parseIsoStrict createdStr with
        | some d => .ok d
        | none => .error s!"Invalid strict ISO trust_created_date: {createdStr}"
      let actionDate ← match parseIsoStrict actionStr with
        | some d => .ok d
        | none => .error s!"Invalid strict ISO breach_or_action_date: {actionStr}"
      if actionDate.toKey < created.toKey then
        throw s!"breach_or_action_date {actionStr} cannot precede trust_created_date {createdStr}"
      let prof ← match parseBoolStrict profStr with
        | some b => .ok b
        | none => .error s!"Invalid trustee_professional_capacity: {profStr}"
      let remun ← match parseBoolStrict remunStr with
        | some b => .ok b
        | none => .error s!"Invalid trustee_remunerated: {remunStr}"
      let isMpf ← match parseBoolStrict mpfStr with
        | some b => .ok b
        | none => .error s!"Invalid is_mpf_registered_scheme: {mpfStr}"
      let fault ← match parseFaultLevel faultStr with
        | some f => .ok f
        | none => .error s!"Invalid breach_fault_level: {faultStr}"
      let clause ← match parseClauseType clauseStr with
        | some c => .ok c
        | none => .error s!"Invalid clause_type: {clauseStr}"
      let r := evalExemptionClauseS41w created actionDate prof remun isMpf fault
      let tier := if r.mpfS26bRecklessnessUnparameterized then cap29TierStepDown else cap29VerificationTier
      let thms := if r.mpfS26bRecklessnessUnparameterized then [] else s41wTheorems
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr cap29RuleId),
        ("mode", jStr "exemption_clause_s41w"),
        ("verification_tier", jStr tier),
        ("trust_created_date", jStr (formatDate created)),
        ("breach_or_action_date", jStr (formatDate actionDate)),
        ("reform_commencement_date", jStr reform2013DateStr),
        ("pre2013_grace_period_years", jNat pre2013GraceYears),
        ("s41w_effective_date_for_trust", jStr (formatDate r.s41wEffectiveDate)),
        ("temporal_regime", jStr r.temporalRegime),
        ("s41w_temporally_in_force", jBool r.s41wTemporallyInForce),
        ("trustee_professional_capacity", jBool prof),
        ("trustee_remunerated", jBool remun),
        ("is_mpf_registered_scheme", jBool isMpf),
        ("mpf_carve_out_applies_s41w2", jBool r.mpfCarveOutApplies),
        ("cap485_s26_separate_regime_flag", jBool r.mpfCarveOutApplies),
        ("mpf_s26b_recklessness_unparameterized", jBool r.mpfS26bRecklessnessUnparameterized),
        ("trustee_in_s41w_scope", jBool r.trusteeInS41wScope),
        ("breach_fault_level", jStr fault.toSlug),
        ("clause_type", jStr clause.toSlug),
        ("fault_prohibited_by_s41w", jBool r.faultProhibitedByS41w),
        ("s41w_applies", jBool r.s41wApplies),
        ("clause_invalid_under_s41w", jBool r.clauseInvalidUnderS41w),
        ("clause_invalid_under_common_law_fraud_core", jBool r.clauseInvalidUnderCommonLawFraudCore),
        ("clause_invalid_overall", jOptBool r.clauseInvalidOverall),
        ("reason_code", jStr r.reasonCode),
        ("statutory_citation", jStr r.citation),
        ("lean_theorems", jStrList thms)
      ])
    | ["duty_of_care_s3a_sch2", createdStr, actionStr, powerStr, busStr, specStr, exclInstStr,
       exclDeedStr, checkSch2Str, mcapStr, divYStr, divCashStr, listedStr, structStr] => do
      let created ← match parseIsoStrict createdStr with
        | some d => .ok d
        | none => .error s!"Invalid strict ISO trust_created_date: {createdStr}"
      let actionDate ← match parseIsoStrict actionStr with
        | some d => .ok d
        | none => .error s!"Invalid strict ISO action_date: {actionStr}"
      if actionDate.toKey < created.toKey then
        throw s!"action_date {actionStr} cannot precede trust_created_date {createdStr}"
      let power ← match parsePowerCategory powerStr with
        | some p => .ok p
        | none => .error s!"Invalid power_category: {powerStr}"
      let bus ← match parseBoolStrict busStr with
        | some b => .ok b
        | none => .error s!"Invalid acting_in_course_of_business_or_profession: {busStr}"
      let spec ← match parseBoolStrict specStr with
        | some b => .ok b
        | none => .error s!"Invalid has_or_holds_out_special_knowledge: {specStr}"
      let exclInst ← match parseBoolStrict exclInstStr with
        | some b => .ok b
        | none => .error s!"Invalid excluded_by_trust_instrument_or_enactment: {exclInstStr}"
      let exclDeed ← match parseBoolStrict exclDeedStr with
        | some b => .ok b
        | none => .error s!"Invalid excluded_by_s3a4_deed: {exclDeedStr}"
      let checkSch2 ← match parseBoolStrict checkSch2Str with
        | some b => .ok b
        | none => .error s!"Invalid check_schedule2_listed_equity: {checkSch2Str}"
      let sch2Opt ←
        if checkSch2 then do
          if power != .investmentS4 then
            throw "check_schedule2_listed_equity=true requires power_category='investment_s4_s5_s7_s11_s12_s41i'"
          let mcap ← match parseNatStrict mcapStr with
            | some n => if n ≤ maxAmountCents then .ok n else .error s!"issuer_market_cap_cents exceeds bound: {mcapStr}"
            | none => .error s!"Invalid issuer_market_cap_cents: {mcapStr}"
          let divY ← match parseNatStrict divYStr with
            | some n => if n ≤ maxDivYearsWindow then .ok n else .error s!"dividend_years_in_last_5 exceeds 5: {divYStr}"
            | none => .error s!"Invalid dividend_years_in_last_5: {divYStr}"
          let divCash ← match parseBoolStrict divCashStr with
            | some b => .ok b
            | none => .error s!"Invalid dividends_all_cash: {divCashStr}"
          let listed ← match parseBoolStrict listedStr with
            | some b => .ok b
            | none => .error s!"Invalid listed_on_recognized_or_specified_exchange: {listedStr}"
          let isStruct ← match parseBoolStrict structStr with
            | some b => .ok b
            | none => .error s!"Invalid is_structured_product_cap571: {structStr}"
          .ok (some { marketCapCents := mcap, dividendYearsInLast5 := divY,
                      dividendsAllCash := divCash, listedOnExchange := listed,
                      isStructuredProduct := isStruct })
        else do
          if !mcapStr.isEmpty || !divYStr.isEmpty || !divCashStr.isEmpty ||
             !listedStr.isEmpty || !structStr.isEmpty then
            throw "Schedule 2 equity fields require check_schedule2_listed_equity=true"
          .ok none
      let r := evalDutyOfCareS3aSch2 created actionDate power bus spec exclInst exclDeed sch2Opt
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr cap29RuleId),
        ("mode", jStr "duty_of_care_s3a_sch2"),
        ("verification_tier", jStr cap29VerificationTier),
        ("trust_created_date", jStr (formatDate created)),
        ("action_date", jStr (formatDate actionDate)),
        ("reform_commencement_date", jStr reform2013DateStr),
        ("power_category", jStr power.toSlug),
        ("power_in_schedule3", jBool r.powerInSchedule3),
        ("pre2013_trust", jBool r.pre2013Trust),
        ("post_commencement_act", jBool r.postCommencementAct),
        ("excluded_by_trust_instrument_or_enactment", jBool exclInst),
        ("excluded_by_s3a4_deed_requested", jBool exclDeed),
        ("s3a4_deed_effective", jBool r.s3a4DeedEffective),
        ("statutory_duty_of_care_applies", jBool r.s3aApplies),
        ("replaces_common_law_duty_s3a2", jBool r.s3aApplies),
        ("duty_of_care_status", jStr r.dutyOfCareStatus),
        ("standard_of_care_tier", jStr r.standardOfCareTier),
        ("check_schedule2_listed_equity", jBool checkSch2),
        ("sch2_min_market_cap_cents", jOptNat r.sch2MinMcapCents),
        ("sch2_min_dividend_years_of_5", jOptNat r.sch2MinDivYears),
        ("sch2_cash_only_dividend_required", jOptBool r.sch2CashOnlyRequired),
        ("sch2_para7a_structured_product_exclusion_in_force", jOptBool r.sch2Para7aInForce),
        ("sch2_listed_equity_authorized", jOptBool r.sch2Authorized),
        ("sch2_failure_reason", jOptStr r.sch2FailureReason),
        ("sch3_s2_s3a_still_required_alongside_sch2", jOptBool r.sch3S2StillRequired),
        ("statutory_citation", jStr r.citation),
        ("lean_theorems", jStrList s3aTheorems)
      ])
    | ["reserved_powers_forced_heirship_s41x_s41y", createdStr, evalStr, scopeStr, invPreStr,
       actedStr, evalYStr, hkLawStr, tStatStr, timingStr, propStr, capHkStr, capDomStr, capPropStr] => do
      let created ← match parseIsoStrict createdStr with
        | some d => .ok d
        | none => .error s!"Invalid strict ISO trust_created_date: {createdStr}"
      let evalDate ← match parseIsoStrict evalStr with
        | some d => .ok d
        | none => .error s!"Invalid strict ISO evaluation_date: {evalStr}"
      if evalDate.toKey < created.toKey then
        throw s!"evaluation_date {evalStr} cannot precede trust_created_date {createdStr}"
      let scope ← match parseReservedPowerScope scopeStr with
        | some s => .ok s
        | none => .error s!"Invalid settlor_reserved_power_scope: {scopeStr}"
      let invPre ← match parseBoolStrict invPreStr with
        | some b => .ok b
        | none => .error s!"Invalid declared_invalid_by_court_pre_2013: {invPreStr}"
      if invPre && created.toKey ≥ reform2013Date.toKey then
        throw s!"declared_invalid_by_court_pre_2013=true impossible when trust_created_date {createdStr} >= {reform2013DateStr}"
      let acted ← match parseBoolStrict actedStr with
        | some b => .ok b
        | none => .error s!"Invalid trustee_acted_in_accordance_with_reserved_power: {actedStr}"
      if acted && scope == .none then
        throw "trustee_acted_in_accordance_with_reserved_power=true incompatible with settlor_reserved_power_scope='none'"
      let evalY ← match parseBoolStrict evalYStr with
        | some b => .ok b
        | none => .error s!"Invalid evaluate_s41y_forced_heirship: {evalYStr}"
      let s41yOpt ←
        if evalY then do
          let hkLaw ← match parseBoolStrict hkLawStr with
            | some b => .ok b
            | none => .error s!"Invalid expressly_governed_by_hk_law: {hkLawStr}"
          let tStat ← match parseS41yTrusteeStatus tStatStr with
            | some t => .ok t
            | none => .error s!"Invalid all_trustees_qualifying_status: {tStatStr}"
          let timing ← match parseTransferTiming timingStr with
            | some t => .ok t
            | none => .error s!"Invalid transfer_timing: {timingStr}"
          let propK ← match parsePropertyKind propStr with
            | some p => .ok p
            | none => .error s!"Invalid property_kind: {propStr}"
          let capHk ← match parseBoolStrict capHkStr with
            | some b => .ok b
            | none => .error s!"Invalid capacity_under_hk_law: {capHkStr}"
          let capDom ← match parseBoolStrict capDomStr with
            | some b => .ok b
            | none => .error s!"Invalid capacity_under_domicile_or_nationality_law: {capDomStr}"
          let capProp ← match parseBoolStrict capPropStr with
            | some b => .ok b
            | none => .error s!"Invalid capacity_under_proper_law_of_transfer: {capPropStr}"
          .ok (some { expresslyHkLaw := hkLaw, trusteeStatus := tStat, transferTiming := timing,
                      propertyKind := propK, capHkLaw := capHk, capDomOrNat := capDom,
                      capProperLaw := capProp })
        else do
          if !hkLawStr.isEmpty || !tStatStr.isEmpty || !timingStr.isEmpty || !propStr.isEmpty ||
             !capHkStr.isEmpty || !capDomStr.isEmpty || !capPropStr.isEmpty then
            throw "s. 41Y fields require evaluate_s41y_forced_heirship=true"
          .ok none
      let r := evalReservedPowersForcedHeirship evalDate scope invPre acted s41yOpt
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr cap29RuleId),
        ("mode", jStr "reserved_powers_forced_heirship_s41x_s41y"),
        ("verification_tier", jStr cap29VerificationTier),
        ("trust_created_date", jStr (formatDate created)),
        ("evaluation_date", jStr (formatDate evalDate)),
        ("reform_commencement_date", jStr reform2013DateStr),
        ("redomiciliation_2025_commencement_date", jStr ord14Redom2025DateStr),
        ("part4d_in_force", jBool r.part4dInForce),
        ("redomiciliation_2025_in_force", jBool r.redom2025InForce),
        ("settlor_reserved_power_scope", jStr scope.toSlug),
        ("declared_invalid_by_court_pre_2013", jBool invPre),
        ("s41x_revival_barred_by_s41x3", jBool r.s41xRevivalBarred),
        ("s41x_safe_harbour_applies", jBool r.s41xSafeHarbourApplies),
        ("s41x_trustee_protected_from_breach", jBool r.s41xTrusteeProtected),
        ("s41x_status", jStr r.s41xStatus),
        ("evaluate_s41y_forced_heirship", jBool evalY),
        ("s41y_trustee_qualifies", jOptBool r.s41yTrusteeQualifies),
        ("s41y_has_capacity", jOptBool r.s41yHasCapacity),
        ("s41y_renvoi_excluded_s41y4", jOptBool r.s41yRenvoiExcluded),
        ("s41y_firewall_applies", jOptBool r.s41yFirewallApplies),
        ("s41y_failure_reason", jOptStr r.s41yFailureReason),
        ("statutory_citation", jStr r.citation),
        ("lean_theorems", jStrList s41xyTheorems)
      ])
    | ["perpetuities_accumulations_cap257", effStr, kindStr, willStr, powerStr, catStr,
       specPerpStr, creatingPerpStr, hasAccumStr, accumStartStr, propAccumStr,
       ceasesStr, courtStr] => do
      let effDate ← match parseIsoStrict effStr with
        | some d => .ok d
        | none => .error s!"Invalid strict ISO instrument_effective_date: {effStr}"
      let instKind ← match parseInstrumentKind kindStr with
        | some k => .ok k
        | none => .error s!"Invalid instrument_kind: {kindStr}"
      let trustCat ← match parseTrustCategory catStr with
        | some c => .ok c
        | none => .error s!"Invalid trust_category: {catStr}"
      let willOpt ← parseOptIso willStr "will_execution_date"
      let powerOpt ← parseOptIso powerStr "power_creating_instrument_effective_date"
      let specPerpOpt ← parseOptNatRange specPerpStr "specified_perpetuity_years" 1 maxYearsBound
      let creatingPerpOpt ← parseOptNatRange creatingPerpStr "creating_instrument_perpetuity_years" 1 maxYearsBound
      match instKind with
      | .will =>
        if powerOpt.isSome || creatingPerpOpt.isSome then
          throw "Special-power fields not permitted when instrument_kind='will'"
        match willOpt with
        | none => throw "will_execution_date is required when instrument_kind='will'"
        | some w =>
          if w.toKey > effDate.toKey then
            throw s!"will_execution_date {willStr} cannot follow instrument_effective_date {effStr}"
      | .specialPowerAppointment =>
        if willOpt.isSome then
          throw "will_execution_date not permitted when instrument_kind='special_power_appointment'"
        match powerOpt with
        | none => throw "power_creating_instrument_effective_date is required when instrument_kind='special_power_appointment'"
        | some pc =>
          if pc.toKey > effDate.toKey then
            throw s!"power_creating_instrument_effective_date {powerStr} cannot follow instrument_effective_date {effStr}"
      | .interVivosTrustInstrument =>
        if willOpt.isSome || powerOpt.isSome || creatingPerpOpt.isSome then
          throw "will/special-power fields not permitted when instrument_kind='inter_vivos_trust_instrument'"
      let hasAccum ← match parseBoolStrict hasAccumStr with
        | some b => .ok b
        | none => .error s!"Invalid has_income_accumulation_clause: {hasAccumStr}"
      let accumStartOpt ← parseOptIso accumStartStr "accumulation_start_date"
      let propAccumOpt ← parseOptNatRange propAccumStr "proposed_accumulation_years" 1 maxYearsBound
      let ceases ← match parseBoolStrict ceasesStr with
        | some b => .ok b
        | none => .error s!"Invalid accumulation_ceases_on_settlor_death: {ceasesStr}"
      let byCourt ← match parseBoolStrict courtStr with
        | some b => .ok b
        | none => .error s!"Invalid accumulation_by_court_order: {courtStr}"
      if hasAccum then
        if instKind == .will && ceases then
          throw "accumulation_ceases_on_settlor_death=true is incoherent for instrument_kind='will'"
        match accumStartOpt with
        | some a =>
          if a.toKey < effDate.toKey then
            throw s!"accumulation_start_date {accumStartStr} cannot precede instrument_effective_date {effStr}"
        | none => pure ()
      else
        if accumStartOpt.isSome || propAccumOpt.isSome || ceases || byCourt then
          throw "Accumulation detail fields require has_income_accumulation_clause=true"
      let r := evalCap257 effDate instKind willOpt powerOpt trustCat specPerpOpt creatingPerpOpt
                 hasAccum accumStartOpt propAccumOpt ceases byCourt
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr cap29RuleId),
        ("mode", jStr "perpetuities_accumulations_cap257"),
        ("verification_tier", jStr cap29VerificationTier),
        ("instrument_effective_date", jStr (formatDate effDate)),
        ("instrument_kind", jStr instKind.toSlug),
        ("will_execution_date", jOptStr (willOpt.map formatDate)),
        ("power_creating_instrument_effective_date", jOptStr (powerOpt.map formatDate)),
        ("trust_category", jStr trustCat.toSlug),
        ("cap257_original_commencement_date", jStr cap257Orig1970DateStr),
        ("reform_commencement_date", jStr reform2013DateStr),
        ("cap257_regime", jStr r.regime.toSlug),
        ("part2_applies", jBool r.part2Applies),
        ("part3_applies", jBool r.part3Applies),
        ("rule_against_perpetuities_abolished", jBool r.rapAbolished),
        ("unlimited_duration_permitted", jBool r.unlimitedDurationPermitted),
        ("charitable_perpetual_duration_exempt", jBool r.charitablePerpetualDurationExempt),
        ("non_charitable_purpose_trust_s3c_limit_retained", jBool r.purposeLimitRetained),
        ("wait_and_see_s8_applies", jBool r.waitAndSeeS8Applies),
        ("s6_fixed_80y_option_available", jBool r.s6Fixed80yOptionAvailable),
        ("common_law_tail_years", jNat commonLawTailYears),
        ("legacy_s6_max_fixed_years", jNat legacyS6MaxFixedYears),
        ("specified_perpetuity_years", jOptNat specPerpOpt),
        ("creating_instrument_perpetuity_years", jOptNat creatingPerpOpt),
        ("specified_perpetuity_valid", jOptBool r.specifiedPerpetuityValid),
        ("perpetuity_period_status", jStr r.perpetuityPeriodStatus),
        ("perpetuity_period_end_date", jOptStr (r.perpetuityPeriodEndDate.map formatDate)),
        ("excessive_accumulations_abolished", jBool r.reaAbolished),
        ("has_income_accumulation_clause", jBool hasAccum),
        ("charitable_s3b_max_accumulation_years", jNat charitableS3bMaxAccumYears),
        ("legacy_s17_statutory_period_count", jNat legacyS17PeriodCount),
        ("charitable_s3b_21y_cap_applies", jBool r.charitableS3b21yCapApplies),
        ("effective_accumulation_cap_years", jOptNat r.effectiveAccumulationCapYears),
        ("accumulation_truncated_at_21y_s3b", jBool r.accumulationTruncatedAt21y),
        ("charitable_s3b_accumulation_end_date", jOptStr (r.charitableS3bEndDate.map formatDate)),
        ("accumulation_status", jStr r.accumulationStatus),
        ("statutory_citation", jStr r.citation),
        ("lean_theorems", jStrList cap257Theorems)
      ])
    | _ =>
      .error "Usage: hk-rules cap29-trustee <exemption_clause_s41w|duty_of_care_s3a_sch2|reserved_powers_forced_heirship_s41x_s41y|perpetuities_accumulations_cap257> <args...>"
  match res with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap29-trustee", runCap29Cli)
]

end HKRules.Rules.Cap29.TrusteeOrdinance2013
