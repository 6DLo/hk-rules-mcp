/-
  HKRules.Rules.IRD.Ufe2026
  Clean-room formalization of Inland Revenue Ordinance (Cap. 112) ss.20AM-20AY
  (including s.20AMB HK$240M Specified Assets Value Rule) and Schedule 16C Unified
  Fund Exemption (UFR) as amended on 9 December 2026 (retroactive from YoA 2025/26):
  - Multi-strategy hedge funds, OFCs, CIS, pension/endowment/sovereign, perpetual QIFs,
    and HK$240M SAVR single-investor funds-of-one with proportionate SPE look-through
  - Cap. 112 s.20AN(6) 30% originator net-proceeds cap and 24-month perpetual QIF gate
  - 15% incidental non-precious-metal physical commodity volume cap without tainting core sleeves
  - 100% co-investment SPE exemption regardless of fund equity percentage
  - Deferred YoA 2027/28 fund-level HK substance gate (>= 2 FTEs and >= HK$2,000,000 OPEX)
-/

import HKRules.Kernel.Money

namespace HKRules.Rules.IRD.Ufe2026

open HKRules.Kernel.Money

/-- Cap. 112 s.20AMB Specified Assets Value Rule threshold (`HK$240,000,000` = `24,000,000,000` cents). -/
def savrMinNavCents : Cents := 24000000000

/-- Minimum full-time qualified Hong Kong employees required from YoA 2027/28. -/
def substanceMinEmployees : Nat := 2

/-- Minimum annual Hong Kong operating expenditure from YoA 2027/28 (`HK$2,000,000` = `200,000,000` cents). -/
def substanceMinOpexCents : Cents := 200000000

/-- Schedule 16C incidental non-precious-metal physical commodity trading volume cap (`15%` = `1500` bps). -/
def incidentalCommodityVolumeCapBps : Nat := 1500

/-- Minimum investor count within 24 months for a perpetual QIF (`5` investors). -/
def perpetualQifMinInvestors : Nat := 5

/-- External non-originator capital commitment floor (`> 90%` = `> 9000` bps) within 24 months for a perpetual QIF. -/
def perpetualQifExternalCommitmentGtBps : Nat := 9000

/-- Cap. 112 s.20AN(6) maximum originator and associates net proceeds share (`30%` = `3000` bps). -/
def qifMaxOriginatorNetProceedsBps : Nat := 3000

/-- Basis-point denominator representing `100%` (`10000` bps). -/
def fullBps : Nat := 10000

/-- Exact statutory regime description matching `cap112_ufe_2026.py`. -/
def ufeRegimeApplied : String :=
  "Cap. 112 ss.20AM-20AY (s.20AMB HK$240M SAVR) & Schedule 16C Unified Fund Exemption (9 Dec 2026 Amendment Ordinance, retroactive from YoA 2025/26; 100% SPE exemption; fund-level substance from YoA 2027/28)"

/-- Fund or trading structure classification under Cap. 112 s.20AM. -/
inductive VehicleType where
  | collectiveInvestmentScheme
  | ofc
  | fundOfOne
  | pensionOrEndowmentOrSovereign
  | perpetualQif
  | proprietaryTrading
  deriving Repr, DecidableEq

def VehicleType.toSlug : VehicleType → String
  | .collectiveInvestmentScheme => "collective_investment_scheme"
  | .ofc => "ofc"
  | .fundOfOne => "fund_of_one"
  | .pensionOrEndowmentOrSovereign => "pension_or_endowment_or_sovereign"
  | .perpetualQif => "perpetual_qif"
  | .proprietaryTrading => "proprietary_trading"

def parseVehicleType (s : String) : Option VehicleType :=
  match s.trimAscii.toString with
  | "collective_investment_scheme" => some .collectiveInvestmentScheme
  | "ofc" => some .ofc
  | "fund_of_one" => some .fundOfOne
  | "pension_or_endowment_or_sovereign" => some .pensionOrEndowmentOrSovereign
  | "perpetual_qif" => some .perpetualQif
  | "proprietary_trading" => some .proprietaryTrading
  | _ => none

/-- Priority-ordered statutory Cap. 112 ss.20AM-20AY disqualification categories. -/
inductive UfeDisqualification where
  | notAFundPropCapitalOrDayToDayControl
  | fundOfOneBelow240mSavr
  | neitherSfoSpecifiedPersonNorExceptedFund
  | fundSubstanceShortfallFrom202728
  deriving Repr, DecidableEq

def UfeDisqualification.toSlug : UfeDisqualification → String
  | .notAFundPropCapitalOrDayToDayControl => "not_a_fund_prop_capital_or_day_to_day_control"
  | .fundOfOneBelow240mSavr => "fund_of_one_below_240m_savr"
  | .neitherSfoSpecifiedPersonNorExceptedFund => "neither_sfo_specified_person_nor_excepted_fund"
  | .fundSubstanceShortfallFrom202728 => "fund_substance_shortfall_from_2027_28"

private def isAsciiDigit (c : Char) : Bool :=
  decide ('0' ≤ c && c ≤ '9')

/--
  Parse Hong Kong Year of Assessment in `'YYYY/YY'` format (`2025 ≤ y ≤ 2100`,
  ASCII digits, `yy == (y + 1) % 100`), mirroring `_parse_yoa_year` in `cap112_ufe_2026.py`.
-/
def parseUfeYoaYear (s : String) : Option (Nat × String) :=
  let cleaned := s.trimAscii.toString
  match cleaned.splitOn "/" with
  | [yStr, yyStr] =>
    if yStr.length == 4 && yyStr.length == 2 &&
        yStr.all isAsciiDigit && yyStr.all isAsciiDigit then
      match String.toNat? yStr, String.toNat? yyStr with
      | some y, some yy =>
        if y ≥ 2025 && y ≤ 2100 && yy == (y + 1) % 100 then
          some (y, cleaned)
        else
          none
      | _, _ => none
    else
      none
  | _ => none

/-- Full input bundle for the 2026 Cap. 112 Unified Fund Exemption evaluator. -/
structure Ufe2026Input where
  vehicleType : VehicleType
  investorsHaveDayToDayControl : Bool
  managedBySfoSpecifiedPerson : Bool
  yoaStart : Nat
  yoaStr : String := "2025/26"
  directSch16cNavCents : Cents := 0
  speSch16cNavCents : Cents := 0
  fundSpeOwnershipBps : Nat := 10000
  prior2yrMaxSavrNavCents : Cents := 0
  perpetual24mInvestorCount : Nat := 0
  perpetual24mExternalCommitmentBps : Nat := 0
  originatorNetProceedsBps : Nat := 0
  hkQualifiedEmployees : Nat := 0
  hkAnnualOpexCents : Cents := 0
  hkManagedCoreSch16cProfitCents : Cents := 0
  physicalCommodityProfitCents : Cents := 0
  physicalCommodityVolumeCents : Cents := 0
  totalCommodityAndDerivVolumeCents : Cents := 0
  hkPropertyTradingProfitCents : Cents := 0
  overseasManagedSleeveProfitCents : Cents := 0
  speHkSch16cProfitCents : Cents := 0
  speCoinvestorsHaveDayToDayControl : Bool := false
  deriving Repr, DecidableEq

/-- Validate domain invariants on basis-point ceilings (`0..10000`) and commodity volume bounds. -/
def validateUfe2026Input (inp : Ufe2026Input) : Except String Unit :=
  if inp.fundSpeOwnershipBps > fullBps ||
      inp.perpetual24mExternalCommitmentBps > fullBps ||
      inp.originatorNetProceedsBps > fullBps then
    .error "Basis-point fields must be in 0..10000."
  else if inp.physicalCommodityVolumeCents > inp.totalCommodityAndDerivVolumeCents then
    .error "physical_commodity_volume_cents cannot exceed total_commodity_and_deriv_volume_cents."
  else
    .ok ()

/-- Full deterministic evaluation result matching `eval_ufe_fund` in `cap112_ufe_2026.py`. -/
structure Ufe2026Result where
  regimeApplied : String
  vehicleType : VehicleType
  yearOfAssessment : String
  isValidFund : Bool
  isExceptedFund : Bool
  savrEffectiveNavCents : Cents
  savrPassed : Bool
  substanceRequired : Bool
  substancePassed : Bool
  incidentalCommodity15pctPassed : Bool
  ufeEligible : Bool
  fundExemptProfitCents : Cents
  fundExemptProfitHkd : String
  speExemptProfitCents : Cents
  speExemptProfitHkd : String
  nonExemptProfitCents : Cents
  disqualificationReason : Option UfeDisqualification
  staleWeightWarning : Option String
  deriving Repr, DecidableEq

def fundOfOneSavrWarning : String :=
  "Under 2026 Cap. 112 s.20AM & s.20AMB, passive single-investor funds-of-one qualify " ++
    "for UFR via the HK$240M Schedule 16C SAVR test (including proportionate SPE look-through) " ++
    "even without CIS pooling or an SFC-licensed specified person."

def spe100PctExemptionWarning : String :=
  "9 Dec 2026 Cap. 112 amendments abolished percentage-proportional SPE pro-rating: " ++
    "qualifying SPEs receive 100% Profits Tax exemption regardless of the fund's equity %."

def commodityOver15PctWarning : String :=
  "Non-precious-metal physical commodities exceeding 15% of total commodity + derivative " ++
    "trading volume lose Schedule 16C eligibility on the commodity slice without tainting core sleeves."

/-- Current basis-period Schedule 16C NAV including proportionate SPE look-through. -/
def evalSavrCurrentNavCents (inp : Ufe2026Input) : Cents :=
  inp.directSch16cNavCents + (inp.speSch16cNavCents * inp.fundSpeOwnershipBps) / fullBps

/-- Effective Schedule 16C SAVR NAV across current basis period and 2-year lookback. -/
def evalSavrEffectiveNavCents (inp : Ufe2026Input) : Cents :=
  Nat.max (evalSavrCurrentNavCents inp) inp.prior2yrMaxSavrNavCents

/-- Perpetual QIF 24-month investor/external-commitment test and s.20AN(6) 30% originator cap. -/
def evalPerpetualQifPassed (inp : Ufe2026Input) : Bool :=
  decide (perpetualQifMinInvestors ≤ inp.perpetual24mInvestorCount) &&
    decide (perpetualQifExternalCommitmentGtBps < inp.perpetual24mExternalCommitmentBps) &&
    decide (inp.originatorNetProceedsBps ≤ qifMaxOriginatorNetProceedsBps)

/-- 15% incidental non-precious-metal physical commodity trading volume test. -/
def evalIncidentalCommodity15pctPassed (inp : Ufe2026Input) : Bool :=
  if inp.physicalCommodityProfitCents == 0 && inp.physicalCommodityVolumeCents == 0 then
    true
  else
    decide (0 < inp.totalCommodityAndDerivVolumeCents) &&
      decide (inp.physicalCommodityVolumeCents * fullBps ≤
        inp.totalCommodityAndDerivVolumeCents * incidentalCommodityVolumeCapBps)

/-- Cap. 112 s.20AM valid fund status gate. -/
def evalIsValidFund (inp : Ufe2026Input) (savrPassed : Bool) : Bool :=
  if inp.vehicleType == .proprietaryTrading || inp.investorsHaveDayToDayControl then
    false
  else if inp.vehicleType == .fundOfOne && (!savrPassed) then
    false
  else
    true

/-- Cap. 112 s.20AN excepted fund status (SAVR fund-of-one, pension/endowment/sovereign, or qualifying perpetual QIF). -/
def evalIsExceptedFund (inp : Ufe2026Input) (savrPassed perpetualQifPassed : Bool) : Bool :=
  if inp.vehicleType == .proprietaryTrading || inp.investorsHaveDayToDayControl then
    false
  else if inp.vehicleType == .fundOfOne && (!savrPassed) then
    false
  else
    (inp.vehicleType == .fundOfOne && savrPassed) ||
      (inp.vehicleType == .pensionOrEndowmentOrSovereign) ||
      (inp.vehicleType == .perpetualQif && perpetualQifPassed)

/-- Priority-ordered statutory disqualification check (`none` iff UFR-eligible). -/
def evalDisqualificationReason
    (inp : Ufe2026Input)
    (savrPassed isExceptedFund substancePassed : Bool) : Option UfeDisqualification :=
  if inp.vehicleType == .proprietaryTrading || inp.investorsHaveDayToDayControl then
    some .notAFundPropCapitalOrDayToDayControl
  else if inp.vehicleType == .fundOfOne && (!savrPassed) then
    some .fundOfOneBelow240mSavr
  else if !(inp.managedBySfoSpecifiedPerson || isExceptedFund) then
    some .neitherSfoSpecifiedPersonNorExceptedFund
  else if !substancePassed then
    some .fundSubstanceShortfallFrom202728
  else
    none

/-- Fund-level Schedule 16C exempt profits (core sleeves + qualifying incidental physical commodities). -/
def evalFundExemptProfitCents (inp : Ufe2026Input) (ufeEligible commPassed : Bool) : Cents :=
  if ufeEligible then
    inp.hkManagedCoreSch16cProfitCents +
      (if commPassed then inp.physicalCommodityProfitCents else 0)
  else
    0

/-- SPE-level Schedule 16C exempt profits (100% exemption without equity pro-ration when eligible). -/
def evalSpeExemptProfitCents (inp : Ufe2026Input) (ufeEligible speQualifies : Bool) : Cents :=
  if ufeEligible then
    if speQualifies then inp.speHkSch16cProfitCents else 0
  else
    0

/-- Non-exempt profits (isolated non-qualifying sleeves or total profits when disqualified). -/
def evalNonExemptProfitCents
    (inp : Ufe2026Input) (ufeEligible commPassed speQualifies : Bool) : Cents :=
  if ufeEligible then
    (if commPassed then 0 else inp.physicalCommodityProfitCents) +
      inp.hkPropertyTradingProfitCents +
      inp.overseasManagedSleeveProfitCents +
      (if speQualifies then 0 else inp.speHkSch16cProfitCents)
  else
    inp.hkManagedCoreSch16cProfitCents +
      inp.physicalCommodityProfitCents +
      inp.hkPropertyTradingProfitCents +
      inp.overseasManagedSleeveProfitCents +
      inp.speHkSch16cProfitCents

/-- Evaluate 2026 Cap. 112 ss.20AM-20AY & Schedule 16C Unified Fund Exemption treatment. -/
def evalUfe2026 (inp : Ufe2026Input) : Ufe2026Result :=
  let savrEffective := evalSavrEffectiveNavCents inp
  let savrPassed := decide (savrMinNavCents ≤ savrEffective)
  let perpetualQifPassed := evalPerpetualQifPassed inp
  let substanceRequired := decide (2027 ≤ inp.yoaStart)
  let substancePassed :=
    (!substanceRequired) ||
      (decide (substanceMinEmployees ≤ inp.hkQualifiedEmployees) &&
        decide (substanceMinOpexCents ≤ inp.hkAnnualOpexCents))
  let commPassed := evalIncidentalCommodity15pctPassed inp
  let isValidFund := evalIsValidFund inp savrPassed
  let isExceptedFund := evalIsExceptedFund inp savrPassed perpetualQifPassed
  let disqReason := evalDisqualificationReason inp savrPassed isExceptedFund substancePassed
  let ufeEligible := disqReason.isNone
  let speQualifies :=
    decide (0 < inp.fundSpeOwnershipBps) && (!inp.speCoinvestorsHaveDayToDayControl)
  let fundExempt := evalFundExemptProfitCents inp ufeEligible commPassed
  let speExempt := evalSpeExemptProfitCents inp ufeEligible speQualifies
  let nonExempt := evalNonExemptProfitCents inp ufeEligible commPassed speQualifies
  let warning : Option String :=
    if ufeEligible && inp.vehicleType == .fundOfOne then
      some fundOfOneSavrWarning
    else if ufeEligible && decide (0 < speExempt) && decide (inp.fundSpeOwnershipBps < fullBps) then
      some spe100PctExemptionWarning
    else if ufeEligible && (!commPassed) then
      some commodityOver15PctWarning
    else
      none
  {
    regimeApplied := ufeRegimeApplied
    vehicleType := inp.vehicleType
    yearOfAssessment := inp.yoaStr
    isValidFund := isValidFund
    isExceptedFund := isExceptedFund
    savrEffectiveNavCents := savrEffective
    savrPassed := savrPassed
    substanceRequired := substanceRequired
    substancePassed := substancePassed
    incidentalCommodity15pctPassed := commPassed
    ufeEligible := ufeEligible
    fundExemptProfitCents := fundExempt
    fundExemptProfitHkd := formatHKD fundExempt
    speExemptProfitCents := speExempt
    speExemptProfitHkd := formatHKD speExempt
    nonExemptProfitCents := nonExempt
    disqualificationReason := disqReason
    staleWeightWarning := warning
  }

private theorem profit_partition_aux
    (core comm prop overseas spe : Nat)
    (elig commOk speOk : Bool) :
    (if elig then core + (if commOk then comm else 0) else 0) +
      (if elig then (if speOk then spe else 0) else 0) +
      (if elig then
        (if commOk then 0 else comm) + prop + overseas + (if speOk then 0 else spe)
      else
        core + comm + prop + overseas + spe) =
      core + comm + prop + overseas + spe := by
  cases elig
  · exact Nat.zero_add _
  · cases commOk <;> cases speOk <;> dsimp <;> ac_rfl

/--
  Theorem 1 (Exact cent partition conservation):
  Across every fund configuration, eligibility state, incidental commodity cap outcome,
  and SPE qualification state, `fundExemptProfitCents + speExemptProfitCents + nonExemptProfitCents`
  equals the exact sum of the five fund and SPE profit sleeves.
-/
theorem ufe_profit_partition_conservation (inp : Ufe2026Input) :
    let r := evalUfe2026 inp
    r.fundExemptProfitCents + r.speExemptProfitCents + r.nonExemptProfitCents =
      inp.hkManagedCoreSch16cProfitCents +
        inp.physicalCommodityProfitCents +
        inp.hkPropertyTradingProfitCents +
        inp.overseasManagedSleeveProfitCents +
        inp.speHkSch16cProfitCents := by
  dsimp [evalUfe2026, evalFundExemptProfitCents, evalSpeExemptProfitCents, evalNonExemptProfitCents]
  exact profit_partition_aux
    inp.hkManagedCoreSch16cProfitCents
    inp.physicalCommodityProfitCents
    inp.hkPropertyTradingProfitCents
    inp.overseasManagedSleeveProfitCents
    inp.speHkSch16cProfitCents
    _
    _
    _

/--
  Theorem 2 (Cap. 112 s.20AMB HK$240M SAVR & proportionate SPE look-through gate):
  For a passive single-investor fund-of-one (`vehicleType = .fundOfOne` and
  `investorsHaveDayToDayControl = false`), excepted-fund status holds if and only if
  the effective SAVR NAV (maximum of current direct + proportionate SPE Schedule 16C NAV
  and 2-year lookback SAVR NAV) reaches `savrMinNavCents` (`HK$240,000,000`).
-/
theorem s20amb_fund_of_one_savr_spe_lookthrough_gate
    (inp : Ufe2026Input)
    (hVeh : inp.vehicleType = .fundOfOne)
    (hNoCtrl : inp.investorsHaveDayToDayControl = false) :
    (evalUfe2026 inp).isExceptedFund = true ↔
      savrMinNavCents ≤
        Nat.max
          (inp.directSch16cNavCents +
            (inp.speSch16cNavCents * inp.fundSpeOwnershipBps) / fullBps)
          inp.prior2yrMaxSavrNavCents := by
  dsimp [evalUfe2026, evalIsExceptedFund, evalSavrEffectiveNavCents, evalSavrCurrentNavCents]
  rw [hVeh, hNoCtrl]
  have hSimp :
      ∀ (b q : Bool),
        (if (VehicleType.fundOfOne == VehicleType.proprietaryTrading || false) = true then false
        else if (VehicleType.fundOfOne == VehicleType.fundOfOne && !b) = true then false
        else
          ((VehicleType.fundOfOne == VehicleType.fundOfOne && b) ||
            (VehicleType.fundOfOne == VehicleType.pensionOrEndowmentOrSovereign) ||
            (VehicleType.fundOfOne == VehicleType.perpetualQif && q))) = b := by
    intro b q
    cases b <;> cases q <;> rfl
  rw [hSimp]
  exact decide_eq_true_iff

private theorem perpetual_qif_failed_of_disj
    (inp : Ufe2026Input)
    (hFail :
      qifMaxOriginatorNetProceedsBps < inp.originatorNetProceedsBps ∨
        inp.perpetual24mInvestorCount < perpetualQifMinInvestors ∨
        inp.perpetual24mExternalCommitmentBps ≤ perpetualQifExternalCommitmentGtBps) :
    evalPerpetualQifPassed inp = false := by
  unfold evalPerpetualQifPassed
  rcases hFail with hOrig | hInv | hExt
  · have hF : decide (inp.originatorNetProceedsBps ≤ qifMaxOriginatorNetProceedsBps) = false :=
      decide_eq_false (Nat.not_le_of_gt hOrig)
    rw [hF, Bool.and_false]
  · have hF : decide (perpetualQifMinInvestors ≤ inp.perpetual24mInvestorCount) = false :=
      decide_eq_false (Nat.not_le_of_gt hInv)
    rw [hF]
    rfl
  · have hF : decide (perpetualQifExternalCommitmentGtBps < inp.perpetual24mExternalCommitmentBps) = false :=
      decide_eq_false (Nat.not_lt.mpr hExt)
    rw [hF, Bool.and_false]
    rfl

/--
  Theorem 3 (Cap. 112 s.20AN(6) 30% originator net-proceeds cap & 24-month perpetual QIF gate):
  A perpetual QIF fails excepted-fund qualification whenever originator net proceeds exceed
  `30%` (`3000` bps), 24-month investor count is below `5`, or 24-month external capital
  commitments do not strictly exceed `90%` (`9000` bps).
-/
theorem s20an6_perpetual_qif_originator_30pct_cap_enforced
    (inp : Ufe2026Input)
    (hVeh : inp.vehicleType = .perpetualQif)
    (hFail :
      qifMaxOriginatorNetProceedsBps < inp.originatorNetProceedsBps ∨
        inp.perpetual24mInvestorCount < perpetualQifMinInvestors ∨
        inp.perpetual24mExternalCommitmentBps ≤ perpetualQifExternalCommitmentGtBps) :
    (evalUfe2026 inp).isExceptedFund = false := by
  have hQif : evalPerpetualQifPassed inp = false := perpetual_qif_failed_of_disj inp hFail
  dsimp [evalUfe2026, evalIsExceptedFund]
  rw [hVeh, hQif]
  cases inp.investorsHaveDayToDayControl <;>
    cases decide (savrMinNavCents ≤ evalSavrEffectiveNavCents inp) <;>
    rfl

/--
  Theorem 4 (9 Dec 2026 100% SPE exemption without equity pro-ration):
  When the parent fund is UFR-eligible, holds any positive equity stake (`0 < fundSpeOwnershipBps`)
  in the SPE, and SPE co-investors do not exercise day-to-day operational control,
  100% of the SPE's qualifying Schedule 16C profits are exempt regardless of equity percentage.
-/
theorem ufe_spe_100pct_exemption_without_equity_proration
    (inp : Ufe2026Input)
    (hElig : (evalUfe2026 inp).ufeEligible = true)
    (hOwn : 0 < inp.fundSpeOwnershipBps)
    (hNoSpeCtrl : inp.speCoinvestorsHaveDayToDayControl = false) :
    (evalUfe2026 inp).speExemptProfitCents = inp.speHkSch16cProfitCents := by
  have hOwnB : decide (0 < inp.fundSpeOwnershipBps) = true := decide_eq_true hOwn
  change evalSpeExemptProfitCents inp (evalUfe2026 inp).ufeEligible
    (decide (0 < inp.fundSpeOwnershipBps) && (!inp.speCoinvestorsHaveDayToDayControl)) =
    inp.speHkSch16cProfitCents
  rw [hElig, hOwnB, hNoSpeCtrl]
  rfl

/--
  Theorem 5 (Core Schedule 16C sleeve isolation & YoA 2027/28 deferred substance boundary):
  (1) Whenever a fund is UFR-eligible, HK-managed core Schedule 16C profits are always exempted
      in full (`hkManagedCoreSch16cProfitCents ≤ fundExemptProfitCents`), isolated from physical
      commodity volume cap breaches, HK property trading, and overseas-managed sleeves.
  (2) Fund-level HK substance is not required prior to YoA 2027/28 (`yoaStart < 2027`) and is
      strictly required from YoA 2027/28 onwards (`2027 ≤ yoaStart`).
-/
theorem ufe_core_sleeve_isolated_from_commodity_property_overseas (inp : Ufe2026Input) :
    let r := evalUfe2026 inp
    (r.ufeEligible = true → inp.hkManagedCoreSch16cProfitCents ≤ r.fundExemptProfitCents) ∧
      ((inp.yoaStart < 2027 → r.substanceRequired = false) ∧
        (2027 ≤ inp.yoaStart → r.substanceRequired = true)) := by
  refine ⟨?_, ?_, ?_⟩
  · intro hElig
    change inp.hkManagedCoreSch16cProfitCents ≤
      evalFundExemptProfitCents inp (evalUfe2026 inp).ufeEligible (evalIncidentalCommodity15pctPassed inp)
    rw [hElig]
    dsimp [evalFundExemptProfitCents]
    exact Nat.le_add_right _ _
  · intro hLt
    dsimp [evalUfe2026]
    exact decide_eq_false (Nat.not_le_of_gt hLt)
  · intro hGe
    dsimp [evalUfe2026]
    exact decide_eq_true hGe

end HKRules.Rules.IRD.Ufe2026
