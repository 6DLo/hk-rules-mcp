/-
  HKRules.Rules.SFC.MarketMisconductInsideInfo
  Clean-room formalization of Hong Kong Cap. 571 Securities and Futures Ordinance:
  - Parts XIII & XIV dual-track Market Misconduct Tribunal (civil) vs. criminal
    prosecution (ss. 270/291, 274-278/295-299, criminal-only s. 300),
    s. 303(1)(a)/(b) penalty ceilings (HK$10M/10y indictment, HK$1M/3y summary),
    and s. 283 / s. 307 mutual exclusivity bars
  - Part XIVA inside-information disclosure obligation (s. 307B, eff. 2013-01-01),
    s. 307D(1) / s. 307D(2)(c)(i)-(iv) (incl. s. 307E(1) waiver; assumes s. 307E(2)
    waiver-condition compliance) safe harbours, and s. 307N HK$8M regulatory fine
    ceiling (listed corporation, director, or chief executive)
  - s. 303(2) criminal disgorgement power gated on 2015-07-10 commencement
    (Securities and Futures (Amendment) Ordinance 2014, Ord. No. 6 of 2014, Part 5;
    L.N. 95 of 2015)
  - s. 170 naked short-selling ban on recognized stock markets, s. 170(3)(a)/(e)
    statutory exemptions, and s. 170(4) Level 6 (HK$100,000) / 2y penalty
  - Strict CLI parser rejecting leading zeros, ASCII/Unicode whitespace, and invalid dates
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json

namespace HKRules.Rules.SFC.MarketMisconductInsideInfo

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json

/-! ## Statutory Constants -/

def ruleId : String := "sfo.cap571.market_misconduct_inside_info"
def sfoCutoff : YMD := { year := 2003, month := 4, day := 1 }
def partXivaCutoff : YMD := { year := 2013, month := 1, day := 1 }
def criminalDisgorgementCutoff : YMD := { year := 2015, month := 7, day := 10 }
def firstAllowedDate : YMD := { year := 1900, month := 1, day := 1 }
def lastAllowedDate : YMD := { year := 2100, month := 12, day := 31 }
def maxAmountCents : Nat := 100000000000000

def s303IndictmentFineCents : Nat := 1000000000
def s303IndictmentMonths : Nat := 120
def s303SummaryFineCents : Nat := 100000000
def s303SummaryMonths : Nat := 36
def maxDisqualificationYears : Nat := 5
def maxColdShoulderYears : Nat := 5

def s307nMaxFineCents : Nat := 800000000
def s170MaxFineCents : Nat := 10000000
def s170MaxMonths : Nat := 24

def marketMisconductLeanTheorems : List String := [
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.dual_track_simultaneous_never_permitted",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.pre_sfo_commencement_bars_dual_track_and_s170",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.s283_bars_mmt_after_criminal",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.s307_bars_criminal_after_mmt",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.s300_fraudulent_device_criminal_only",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.s303_indictment_strictly_exceeds_summary",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.s303_disgorgement_capped_at_gain_and_no_mmt_fine",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.pre_2015_s300_no_disgorgement",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.part_xiva_pre_2013_not_in_force",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.s307d_2_safe_harbour_requires_both_confidentiality_limbs",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.s307d_1_enactment_order_independent_of_confidentiality",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.s307e_waiver_requires_grant",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.s307n_fine_never_exceeds_8m_and_zero_imprisonment",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.s307n_non_director_officer_exempt_from_regulatory_fine",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.s307n_listed_corp_no_personal_disqualification_or_cold_shoulder",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.s170_otc_or_covered_or_exempt_not_prohibited",
  "HKRules.Rules.SFC.MarketMisconductInsideInfo.s170_naked_penalty_exact"
]

/-! ## Domain Types -/

inductive EvalMode where
  | dualTrackMisconduct
  | insideInfoPartXiva
  | shortSellingS170
  deriving Repr, DecidableEq

def EvalMode.toSlug : EvalMode → String
  | .dualTrackMisconduct => "dual_track_misconduct"
  | .insideInfoPartXiva => "inside_info_part_xiva"
  | .shortSellingS170 => "short_selling_s170"

def parseEvalMode : String → Option EvalMode
  | "dual_track_misconduct" => some .dualTrackMisconduct
  | "inside_info_part_xiva" => some .insideInfoPartXiva
  | "short_selling_s170" => some .shortSellingS170
  | _ => none

inductive OffenceType where
  | insiderDealing
  | falseTrading
  | priceRigging
  | disclosureProhibitedTransactions
  | disclosureFalseMisleadingInfo
  | stockMarketManipulation
  | fraudulentDeceptiveDevice
  deriving Repr, DecidableEq

def OffenceType.civilSection : OffenceType → Option String
  | .insiderDealing => some "s.270"
  | .falseTrading => some "s.274"
  | .priceRigging => some "s.275"
  | .disclosureProhibitedTransactions => some "s.276"
  | .disclosureFalseMisleadingInfo => some "s.277"
  | .stockMarketManipulation => some "s.278"
  | .fraudulentDeceptiveDevice => none

def OffenceType.criminalSection : OffenceType → String
  | .insiderDealing => "s.291"
  | .falseTrading => "s.295"
  | .priceRigging => "s.296"
  | .disclosureProhibitedTransactions => "s.297"
  | .disclosureFalseMisleadingInfo => "s.298"
  | .stockMarketManipulation => "s.299"
  | .fraudulentDeceptiveDevice => "s.300"

def parseOffenceType : String → Option OffenceType
  | "insider_dealing" => some .insiderDealing
  | "false_trading" => some .falseTrading
  | "price_rigging" => some .priceRigging
  | "disclosure_prohibited_transactions" => some .disclosureProhibitedTransactions
  | "disclosure_false_misleading_info" => some .disclosureFalseMisleadingInfo
  | "stock_market_manipulation" => some .stockMarketManipulation
  | "fraudulent_deceptive_device" => some .fraudulentDeceptiveDevice
  | _ => none

inductive PriorProceeding where
  | none
  | partXiiiMmt
  | partXivCriminal
  deriving Repr, DecidableEq

def parsePriorProceeding : String → Option PriorProceeding
  | "none" => some .none
  | "part_xiii_mmt" => some .partXiiiMmt
  | "part_xiv_criminal" => some .partXivCriminal
  | _ => Option.none

inductive ConvictionMode where
  | indictment
  | summary
  deriving Repr, DecidableEq

def parseConvictionMode : String → Option ConvictionMode
  | "indictment" => some .indictment
  | "summary" => some .summary
  | _ => Option.none

inductive SafeHarbourClaim where
  | none
  | enactmentOrCourtOrder
  | incompleteProposal
  | tradeSecret
  | liquiditySupport
  | sfcWaiver
  deriving Repr, DecidableEq

def SafeHarbourClaim.requiresConfidentiality : SafeHarbourClaim → Bool
  | .incompleteProposal => true
  | .tradeSecret => true
  | .liquiditySupport => true
  | .sfcWaiver => true
  | _ => false

def SafeHarbourClaim.section : SafeHarbourClaim → Option String
  | .none => Option.none
  | .enactmentOrCourtOrder => some "s.307D(1)"
  | .incompleteProposal => some "s.307D(2)(c)(i)"
  | .tradeSecret => some "s.307D(2)(c)(ii)"
  | .liquiditySupport => some "s.307D(2)(c)(iii)"
  | .sfcWaiver => some "s.307D(2)(c)(iv)/s.307E"

def parseSafeHarbourClaim : String → Option SafeHarbourClaim
  | "none" => some .none
  | "enactment_or_court_order_s307d_1" => some .enactmentOrCourtOrder
  | "incomplete_proposal_s307d_2c_i" => some .incompleteProposal
  | "trade_secret_s307d_2c_ii" => some .tradeSecret
  | "liquidity_support_s307d_2c_iii" => some .liquiditySupport
  | "sfc_waiver_s307e" => some .sfcWaiver
  | _ => Option.none

inductive RespondentRole where
  | listedCorporation
  | director
  | chiefExecutive
  | nonDirectorOfficer
  deriving Repr, DecidableEq

def parseRespondentRole : String → Option RespondentRole
  | "listed_corporation" => some .listedCorporation
  | "director" => some .director
  | "chief_executive" => some .chiefExecutive
  | "non_director_officer" => some .nonDirectorOfficer
  | _ => Option.none

inductive S170Exemption where
  | none
  | goodFaithBelief
  | prescribedRuleExemption
  deriving Repr, DecidableEq

def S170Exemption.section : S170Exemption → Option String
  | .none => Option.none
  | .goodFaithBelief => some "s.170(3)(a)"
  | .prescribedRuleExemption => some "s.170(3)(e)"

def parseS170Exemption : String → Option S170Exemption
  | "none" => some .none
  | "good_faith_belief_s170_3a" => some .goodFaithBelief
  | "prescribed_rule_exemption_s170_3e" => some .prescribedRuleExemption
  | _ => Option.none

/-! ## Input & Output Structures -/

structure EvalInput where
  mode : EvalMode
  eventDate : YMD
  offenceType : OffenceType := .insiderDealing
  priorProceeding : PriorProceeding := .none
  convictionMode : ConvictionMode := .indictment
  estimatedGainOrLossAvoidedCents : Nat := 0
  isInsideInformation : Bool := true
  safeHarbourClaim : SafeHarbourClaim := .none
  reasonablePrecautionsTaken : Bool := false
  confidentialityPreserved : Bool := false
  sfcWaiverGranted : Bool := false
  respondentRole : RespondentRole := .listedCorporation
  onRecognizedStockMarket : Bool := true
  hasPresentlyExercisableRight : Bool := false
  s170ExemptionClaim : S170Exemption := .none
  deriving Repr, DecidableEq

structure EvalResult where
  mode : EvalMode
  eventDate : YMD
  sfoInForce : Bool
  partXivaInForce : Bool
  mmtCivilTrackExists : Bool
  s283BarsMmt : Bool
  s307BarsCriminal : Bool
  doubleJeopardyBarSection : Option String
  canInstituteMmtCivil : Bool
  canInstituteCriminal : Bool
  criminalDisgorgementAvailable : Bool
  dualTrackSimultaneousPermitted : Bool
  civilSection : Option String
  criminalSection : Option String
  safeHarbourRequiresConfidentiality : Bool
  safeHarbourValid : Bool
  safeHarbourSection : Option String
  s307bDisclosureRequired : Bool
  regulatoryFineEligible : Bool
  s170Applies : Bool
  s170Exempt : Bool
  s170ExemptionSection : Option String
  nakedShortSaleProhibited : Bool
  maxCriminalFineCents : Nat
  maxImprisonmentMonths : Nat
  maxMmtRegulatoryFineCents : Nat
  maxDisgorgementCents : Nat
  maxDisqualificationYears : Nat
  maxColdShoulderYears : Nat
  penaltySection : Option String
  deriving Repr, DecidableEq

/-! ## Core Evaluator -/

def evalCore (inp : EvalInput) : EvalResult :=
  let sfoInForce := decide (inp.eventDate.toKey ≥ sfoCutoff.toKey)
  let partXivaInForce := decide (inp.eventDate.toKey ≥ partXivaCutoff.toKey)
  match inp.mode with
  | .dualTrackMisconduct =>
    let civSec := inp.offenceType.civilSection
    let crimSec := some inp.offenceType.criminalSection
    let mmtExists := sfoInForce && civSec.isSome
    let s283Bar := sfoInForce && (inp.priorProceeding == .partXivCriminal)
    let s307Bar := sfoInForce && (inp.priorProceeding == .partXiiiMmt)
    let djSec :=
      if s283Bar then some "s.283"
      else if s307Bar then some "s.307"
      else Option.none
    let canMmt := mmtExists && (inp.priorProceeding == .none)
    let canCrim := sfoInForce && (inp.priorProceeding == .none)
    let canEither := canMmt || canCrim
    let crimDisgAvail := canCrim && decide (inp.eventDate.toKey ≥ criminalDisgorgementCutoff.toKey)
    let disgAvail := canMmt || crimDisgAvail
    let crimFine :=
      if canCrim then
        match inp.convictionMode with
        | .indictment => s303IndictmentFineCents
        | .summary => s303SummaryFineCents
      else 0
    let crimMonths :=
      if canCrim then
        match inp.convictionMode with
        | .indictment => s303IndictmentMonths
        | .summary => s303SummaryMonths
      else 0
    let penSec :=
      if canCrim then
        match inp.convictionMode with
        | .indictment => some "s.303(1)(a)"
        | .summary => some "s.303(1)(b)"
      else Option.none
    {
      mode := .dualTrackMisconduct
      eventDate := inp.eventDate
      sfoInForce := sfoInForce
      partXivaInForce := partXivaInForce
      mmtCivilTrackExists := mmtExists
      s283BarsMmt := s283Bar
      s307BarsCriminal := s307Bar
      doubleJeopardyBarSection := djSec
      canInstituteMmtCivil := canMmt
      canInstituteCriminal := canCrim
      criminalDisgorgementAvailable := crimDisgAvail
      dualTrackSimultaneousPermitted := false
      civilSection := civSec
      criminalSection := crimSec
      safeHarbourRequiresConfidentiality := false
      safeHarbourValid := false
      safeHarbourSection := Option.none
      s307bDisclosureRequired := false
      regulatoryFineEligible := false
      s170Applies := false
      s170Exempt := false
      s170ExemptionSection := Option.none
      nakedShortSaleProhibited := false
      maxCriminalFineCents := crimFine
      maxImprisonmentMonths := crimMonths
      maxMmtRegulatoryFineCents := 0
      maxDisgorgementCents := if disgAvail then inp.estimatedGainOrLossAvoidedCents else 0
      maxDisqualificationYears := if canEither then maxDisqualificationYears else 0
      maxColdShoulderYears := if canEither then maxColdShoulderYears else 0
      penaltySection := penSec
    }
  | .insideInfoPartXiva =>
    let reqConf := inp.safeHarbourClaim.requiresConfidentiality
    let shValid :=
      if !partXivaInForce then false
      else
        match inp.safeHarbourClaim with
        | .none => false
        | .enactmentOrCourtOrder => true
        | .incompleteProposal | .tradeSecret | .liquiditySupport =>
          inp.reasonablePrecautionsTaken && inp.confidentialityPreserved
        | .sfcWaiver =>
          inp.reasonablePrecautionsTaken && inp.confidentialityPreserved && inp.sfcWaiverGranted
    let shSec := if shValid then inp.safeHarbourClaim.section else Option.none
    let discReq := partXivaInForce && inp.isInsideInformation && !shValid
    let fineElig := discReq && (inp.respondentRole != .nonDirectorOfficer)
    let isIndividual := inp.respondentRole != .listedCorporation
    let personalOrder := discReq && isIndividual
    {
      mode := .insideInfoPartXiva
      eventDate := inp.eventDate
      sfoInForce := sfoInForce
      partXivaInForce := partXivaInForce
      mmtCivilTrackExists := false
      s283BarsMmt := false
      s307BarsCriminal := false
      doubleJeopardyBarSection := Option.none
      canInstituteMmtCivil := false
      canInstituteCriminal := false
      criminalDisgorgementAvailable := false
      dualTrackSimultaneousPermitted := false
      civilSection := Option.none
      criminalSection := Option.none
      safeHarbourRequiresConfidentiality := reqConf
      safeHarbourValid := shValid
      safeHarbourSection := shSec
      s307bDisclosureRequired := discReq
      regulatoryFineEligible := fineElig
      s170Applies := false
      s170Exempt := false
      s170ExemptionSection := Option.none
      nakedShortSaleProhibited := false
      maxCriminalFineCents := 0
      maxImprisonmentMonths := 0
      maxMmtRegulatoryFineCents := if fineElig then s307nMaxFineCents else 0
      maxDisgorgementCents := 0
      maxDisqualificationYears := if personalOrder then maxDisqualificationYears else 0
      maxColdShoulderYears := if personalOrder then maxColdShoulderYears else 0
      penaltySection := if discReq then some "s.307N" else Option.none
    }
  | .shortSellingS170 =>
    let applies := sfoInForce && inp.onRecognizedStockMarket
    let exempt := applies && (inp.s170ExemptionClaim != .none)
    let exSec := if exempt then inp.s170ExemptionClaim.section else Option.none
    let prohibited := applies && !inp.hasPresentlyExercisableRight && !exempt
    {
      mode := .shortSellingS170
      eventDate := inp.eventDate
      sfoInForce := sfoInForce
      partXivaInForce := partXivaInForce
      mmtCivilTrackExists := false
      s283BarsMmt := false
      s307BarsCriminal := false
      doubleJeopardyBarSection := Option.none
      canInstituteMmtCivil := false
      canInstituteCriminal := false
      criminalDisgorgementAvailable := false
      dualTrackSimultaneousPermitted := false
      civilSection := Option.none
      criminalSection := Option.none
      safeHarbourRequiresConfidentiality := false
      safeHarbourValid := false
      safeHarbourSection := Option.none
      s307bDisclosureRequired := false
      regulatoryFineEligible := false
      s170Applies := applies
      s170Exempt := exempt
      s170ExemptionSection := exSec
      nakedShortSaleProhibited := prohibited
      maxCriminalFineCents := if prohibited then s170MaxFineCents else 0
      maxImprisonmentMonths := if prohibited then s170MaxMonths else 0
      maxMmtRegulatoryFineCents := 0
      maxDisgorgementCents := 0
      maxDisqualificationYears := 0
      maxColdShoulderYears := 0
      penaltySection := if prohibited then some "s.170(4)" else Option.none
    }

/-! ## Universal General-Property Theorems -/

theorem dual_track_simultaneous_never_permitted (inp : EvalInput) :
    (evalCore inp).dualTrackSimultaneousPermitted = false := by
  cases hM : inp.mode <;> simp [evalCore, hM]

theorem pre_sfo_commencement_bars_dual_track_and_s170 (inp : EvalInput)
    (hPre : inp.eventDate.toKey < sfoCutoff.toKey) :
    (evalCore inp).sfoInForce = false ∧
      (evalCore inp).canInstituteMmtCivil = false ∧
      (evalCore inp).canInstituteCriminal = false ∧
      (evalCore inp).s170Applies = false ∧
      (evalCore inp).nakedShortSaleProhibited = false ∧
      (evalCore inp).maxCriminalFineCents = 0 ∧
      (evalCore inp).maxImprisonmentMonths = 0 := by
  have hNotGe : ¬(inp.eventDate.toKey ≥ sfoCutoff.toKey) := by omega
  cases hM : inp.mode <;> simp [evalCore, hM, hNotGe]

theorem s283_bars_mmt_after_criminal (inp : EvalInput)
    (hM : inp.mode = .dualTrackMisconduct)
    (hSfo : inp.eventDate.toKey ≥ sfoCutoff.toKey)
    (hPrior : inp.priorProceeding = .partXivCriminal) :
    (evalCore inp).s283BarsMmt = true ∧
      (evalCore inp).canInstituteMmtCivil = false ∧
      (evalCore inp).canInstituteCriminal = false ∧
      (evalCore inp).doubleJeopardyBarSection = some "s.283" := by
  simp [evalCore, hM, hSfo, hPrior]

theorem s307_bars_criminal_after_mmt (inp : EvalInput)
    (hM : inp.mode = .dualTrackMisconduct)
    (hSfo : inp.eventDate.toKey ≥ sfoCutoff.toKey)
    (hPrior : inp.priorProceeding = .partXiiiMmt) :
    (evalCore inp).s307BarsCriminal = true ∧
      (evalCore inp).canInstituteCriminal = false ∧
      (evalCore inp).canInstituteMmtCivil = false ∧
      (evalCore inp).doubleJeopardyBarSection = some "s.307" := by
  simp [evalCore, hM, hSfo, hPrior]

theorem s300_fraudulent_device_criminal_only (inp : EvalInput)
    (hM : inp.mode = .dualTrackMisconduct)
    (hOff : inp.offenceType = .fraudulentDeceptiveDevice) :
    (evalCore inp).mmtCivilTrackExists = false ∧
      (evalCore inp).canInstituteMmtCivil = false ∧
      (evalCore inp).criminalSection = some "s.300" := by
  simp [evalCore, hM, hOff, OffenceType.civilSection, OffenceType.criminalSection]

theorem s303_indictment_strictly_exceeds_summary (inp : EvalInput)
    (hM : inp.mode = .dualTrackMisconduct)
    (hSfo : inp.eventDate.toKey ≥ sfoCutoff.toKey)
    (hPrior : inp.priorProceeding = .none) :
    (evalCore { inp with convictionMode := .indictment }).maxCriminalFineCents >
        (evalCore { inp with convictionMode := .summary }).maxCriminalFineCents ∧
      (evalCore { inp with convictionMode := .indictment }).maxImprisonmentMonths >
        (evalCore { inp with convictionMode := .summary }).maxImprisonmentMonths := by
  simp [evalCore, hM, hSfo, hPrior, s303IndictmentFineCents, s303SummaryFineCents,
    s303IndictmentMonths, s303SummaryMonths]

theorem s303_disgorgement_capped_at_gain_and_no_mmt_fine (inp : EvalInput)
    (hM : inp.mode = .dualTrackMisconduct) :
    (evalCore inp).maxMmtRegulatoryFineCents = 0 ∧
      (evalCore inp).maxDisgorgementCents ≤ inp.estimatedGainOrLossAvoidedCents := by
  simp only [evalCore, hM]
  constructor
  · simp
  · split <;> omega

theorem pre_2015_s300_no_disgorgement (inp : EvalInput)
    (hM : inp.mode = .dualTrackMisconduct)
    (hOff : inp.offenceType = .fraudulentDeceptiveDevice)
    (hPre : inp.eventDate.toKey < criminalDisgorgementCutoff.toKey) :
    (evalCore inp).criminalDisgorgementAvailable = false ∧
      (evalCore inp).maxDisgorgementCents = 0 := by
  have hNotGe : ¬(inp.eventDate.toKey ≥ criminalDisgorgementCutoff.toKey) := by omega
  simp [evalCore, hM, hOff, OffenceType.civilSection, hNotGe]

theorem part_xiva_pre_2013_not_in_force (inp : EvalInput)
    (hPre : inp.eventDate.toKey < partXivaCutoff.toKey) :
    (evalCore inp).partXivaInForce = false ∧
      (evalCore inp).s307bDisclosureRequired = false ∧
      (evalCore inp).maxMmtRegulatoryFineCents = 0 := by
  have hNotGe : ¬(inp.eventDate.toKey ≥ partXivaCutoff.toKey) := by omega
  cases hM : inp.mode <;> simp [evalCore, hM, hNotGe]

theorem s307d_2_safe_harbour_requires_both_confidentiality_limbs (inp : EvalInput)
    (hM : inp.mode = .insideInfoPartXiva)
    (hSh : inp.safeHarbourClaim = .incompleteProposal ∨
      inp.safeHarbourClaim = .tradeSecret ∨
      inp.safeHarbourClaim = .liquiditySupport ∨
      inp.safeHarbourClaim = .sfcWaiver)
    (hLeak : inp.reasonablePrecautionsTaken = false ∨ inp.confidentialityPreserved = false) :
    (evalCore inp).safeHarbourValid = false := by
  rcases hSh with hSh | hSh | hSh | hSh <;> rcases hLeak with hL | hL <;>
    simp [evalCore, hM, hSh, hL]

theorem s307d_1_enactment_order_independent_of_confidentiality (inp : EvalInput)
    (hM : inp.mode = .insideInfoPartXiva)
    (hIn : inp.eventDate.toKey ≥ partXivaCutoff.toKey)
    (hSh : inp.safeHarbourClaim = .enactmentOrCourtOrder) :
    (evalCore inp).safeHarbourValid = true ∧
      (evalCore inp).s307bDisclosureRequired = false := by
  simp [evalCore, hM, hIn, hSh]

theorem s307e_waiver_requires_grant (inp : EvalInput)
    (hM : inp.mode = .insideInfoPartXiva)
    (hIn : inp.eventDate.toKey ≥ partXivaCutoff.toKey)
    (hSh : inp.safeHarbourClaim = .sfcWaiver)
    (hPrec : inp.reasonablePrecautionsTaken = true)
    (hConf : inp.confidentialityPreserved = true) :
    (evalCore inp).safeHarbourValid = inp.sfcWaiverGranted := by
  simp [evalCore, hM, hIn, hSh, hPrec, hConf]

theorem s307n_fine_never_exceeds_8m_and_zero_imprisonment (inp : EvalInput)
    (hM : inp.mode = .insideInfoPartXiva) :
    (evalCore inp).maxMmtRegulatoryFineCents ≤ s307nMaxFineCents ∧
      (evalCore inp).maxImprisonmentMonths = 0 ∧
      (evalCore inp).maxCriminalFineCents = 0 := by
  simp only [evalCore, hM]
  refine ⟨?_, by simp, by simp⟩
  split
  · split <;> omega
  · split <;> split <;> omega

theorem s307n_non_director_officer_exempt_from_regulatory_fine (inp : EvalInput)
    (hM : inp.mode = .insideInfoPartXiva)
    (hRole : inp.respondentRole = .nonDirectorOfficer) :
    (evalCore inp).regulatoryFineEligible = false ∧
      (evalCore inp).maxMmtRegulatoryFineCents = 0 := by
  simp [evalCore, hM, hRole]

theorem s307n_listed_corp_no_personal_disqualification_or_cold_shoulder (inp : EvalInput)
    (hM : inp.mode = .insideInfoPartXiva)
    (hRole : inp.respondentRole = .listedCorporation) :
    (evalCore inp).maxDisqualificationYears = 0 ∧
      (evalCore inp).maxColdShoulderYears = 0 := by
  simp [evalCore, hM, hRole]

theorem s170_otc_or_covered_or_exempt_not_prohibited (inp : EvalInput)
    (hM : inp.mode = .shortSellingS170)
    (hSafe : inp.onRecognizedStockMarket = false ∨
      inp.hasPresentlyExercisableRight = true ∨
      inp.s170ExemptionClaim ≠ .none) :
    (evalCore inp).nakedShortSaleProhibited = false ∧
      (evalCore inp).maxCriminalFineCents = 0 ∧
      (evalCore inp).maxImprisonmentMonths = 0 := by
  rcases hSafe with hOtc | hCov | hEx
  · simp [evalCore, hM, hOtc]
  · simp [evalCore, hM, hCov]
  · cases hC : inp.s170ExemptionClaim with
    | none => contradiction
    | goodFaithBelief =>
      cases hS : decide (inp.eventDate.toKey ≥ sfoCutoff.toKey) <;>
        cases hK : inp.onRecognizedStockMarket <;>
        simp [evalCore, hM, hC, hS, hK]
    | prescribedRuleExemption =>
      cases hS : decide (inp.eventDate.toKey ≥ sfoCutoff.toKey) <;>
        cases hK : inp.onRecognizedStockMarket <;>
        simp [evalCore, hM, hC, hS, hK]

theorem s170_naked_penalty_exact (inp : EvalInput)
    (hM : inp.mode = .shortSellingS170)
    (hSfo : inp.eventDate.toKey ≥ sfoCutoff.toKey)
    (hMkt : inp.onRecognizedStockMarket = true)
    (hNoRight : inp.hasPresentlyExercisableRight = false)
    (hNoEx : inp.s170ExemptionClaim = .none) :
    (evalCore inp).nakedShortSaleProhibited = true ∧
      (evalCore inp).maxCriminalFineCents = s170MaxFineCents ∧
      (evalCore inp).maxImprisonmentMonths = s170MaxMonths ∧
      (evalCore inp).penaltySection = some "s.170(4)" := by
  simp [evalCore, hM, hSfo, hMkt, hNoRight, hNoEx]

/-! ## Strict CLI Parsers & JSON Serialization -/

private def isAsciiDigit (c : Char) : Bool :=
  c ≥ '0' && c ≤ '9'

private def parseNatStrict (field : String) (s : String) : Except String Nat := do
  if s.isEmpty then
    throw s!"{field} cannot be empty."
  if s.startsWith "0" && s.length > 1 then
    throw s!"{field} cannot have leading zeros."
  if !(s.toList.all isAsciiDigit) then
    throw s!"{field} must contain ASCII digits only."
  match s.toNat? with
  | some n => return n
  | none => throw s!"Invalid natural number for {field}."

private def parseOptNatBounded (field : String) (s : String) (lo hi fallback : Nat) : Except String Nat :=
  if s == "-" then .ok fallback else do
    let n ← parseNatStrict field s
    if n < lo || n > hi then
      throw s!"{field} out of range [{lo}, {hi}]."
    return n

private def parseOptBoolStrict (field : String) (s : String) (fallback : Bool) : Except String Bool :=
  match s with
  | "-" => .ok fallback
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"{field} must be 'true', 'false', or '-'."

private def parseIsoStrict (field : String) (s : String) : Except String YMD := do
  match s.splitOn "-" with
  | [yStr, mStr, dStr] =>
    if yStr.length != 4 || mStr.length != 2 || dStr.length != 2 then
      throw s!"{field} must use strict YYYY-MM-DD."
    if !(yStr.toList.all isAsciiDigit) || !(mStr.toList.all isAsciiDigit) || !(dStr.toList.all isAsciiDigit) then
      throw s!"{field} must contain digits only."
    match yStr.toNat?, mStr.toNat?, dStr.toNat? with
    | some y, some m, some d =>
      let maxDay := daysInMonth y m
      if y < 1900 || y > 2100 || m < 1 || m > 12 || d < 1 || d > maxDay then
        throw s!"{field} is not a valid date in 1900..2100."
      let parsed : YMD := { year := y, month := m, day := d }
      if parsed.toISO != s then
        throw s!"{field} must use canonical YYYY-MM-DD."
      return parsed
    | _, _, _ => throw s!"{field} could not be parsed."
  | _ => throw s!"{field} must use strict YYYY-MM-DD."

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

def resultToJson (r : EvalResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("mode", jStr r.mode.toSlug),
    ("event_date", jStr r.eventDate.toISO),
    ("sfo_in_force", jBool r.sfoInForce),
    ("part_xiva_in_force", jBool r.partXivaInForce),
    ("mmt_civil_track_exists", jBool r.mmtCivilTrackExists),
    ("s283_bars_mmt", jBool r.s283BarsMmt),
    ("s307_bars_criminal", jBool r.s307BarsCriminal),
    ("double_jeopardy_bar_section", jOptStr r.doubleJeopardyBarSection),
    ("can_institute_mmt_civil", jBool r.canInstituteMmtCivil),
    ("can_institute_criminal", jBool r.canInstituteCriminal),
    ("criminal_disgorgement_available", jBool r.criminalDisgorgementAvailable),
    ("dual_track_simultaneous_permitted", jBool r.dualTrackSimultaneousPermitted),
    ("civil_section", jOptStr r.civilSection),
    ("criminal_section", jOptStr r.criminalSection),
    ("safe_harbour_requires_confidentiality", jBool r.safeHarbourRequiresConfidentiality),
    ("safe_harbour_valid", jBool r.safeHarbourValid),
    ("safe_harbour_section", jOptStr r.safeHarbourSection),
    ("s307b_disclosure_required", jBool r.s307bDisclosureRequired),
    ("regulatory_fine_eligible", jBool r.regulatoryFineEligible),
    ("s170_applies", jBool r.s170Applies),
    ("s170_exempt", jBool r.s170Exempt),
    ("s170_exemption_section", jOptStr r.s170ExemptionSection),
    ("naked_short_sale_prohibited", jBool r.nakedShortSaleProhibited),
    ("max_criminal_fine_cents", jNat r.maxCriminalFineCents),
    ("max_imprisonment_months", jNat r.maxImprisonmentMonths),
    ("max_mmt_regulatory_fine_cents", jNat r.maxMmtRegulatoryFineCents),
    ("max_disgorgement_cents", jNat r.maxDisgorgementCents),
    ("max_disqualification_years", jNat r.maxDisqualificationYears),
    ("max_cold_shoulder_years", jNat r.maxColdShoulderYears),
    ("penalty_section", jOptStr r.penaltySection),
    ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
    ("lean_theorems", jArr (marketMisconductLeanTheorems.map jStr))
  ]

def evalCap571MarketMisconductCli (args : List String) : Except String String :=
  match args with
  | [modeStr, dateStr, offStr, priorStr, convStr, gainStr,
     insideStr, shStr, precStr, confStr, waiverStr, roleStr,
     mktStr, rightStr, exStr] => do
    let mode ← match parseEvalMode modeStr with
      | some m => .ok m
      | none => .error s!"Invalid mode: {modeStr}"
    let eventDate ← parseIsoStrict "event_date" dateStr
    let off ← if offStr == "-" then .ok .insiderDealing
      else match parseOffenceType offStr with
        | some o => .ok o
        | none => .error s!"Invalid offence_type: {offStr}"
    let prior ← if priorStr == "-" then .ok .none
      else match parsePriorProceeding priorStr with
        | some p => .ok p
        | none => .error s!"Invalid prior_proceeding: {priorStr}"
    let conv ← if convStr == "-" then .ok .indictment
      else match parseConvictionMode convStr with
        | some c => .ok c
        | none => .error s!"Invalid conviction_mode: {convStr}"
    let gain ← parseOptNatBounded "estimated_gain_or_loss_avoided_cents" gainStr 0 maxAmountCents 0
    let insideInfo ← parseOptBoolStrict "is_inside_information" insideStr true
    let sh ← if shStr == "-" then .ok .none
      else match parseSafeHarbourClaim shStr with
        | some s => .ok s
        | none => .error s!"Invalid safe_harbour_claim: {shStr}"
    let prec ← parseOptBoolStrict "reasonable_precautions_taken" precStr false
    let conf ← parseOptBoolStrict "confidentiality_preserved" confStr false
    let waiver ← parseOptBoolStrict "sfc_waiver_granted" waiverStr false
    let role ← if roleStr == "-" then .ok .listedCorporation
      else match parseRespondentRole roleStr with
        | some r => .ok r
        | none => .error s!"Invalid respondent_role: {roleStr}"
    let onMkt ← parseOptBoolStrict "on_recognized_stock_market" mktStr true
    let hasRight ← parseOptBoolStrict "has_presently_exercisable_right" rightStr false
    let s170Ex ← if exStr == "-" then .ok .none
      else match parseS170Exemption exStr with
        | some e => .ok e
        | none => .error s!"Invalid s170_exemption_claim: {exStr}"
    let dualActive := offStr != "-" || priorStr != "-" || convStr != "-" || gainStr != "-"
    let xivaActive := insideStr != "-" || shStr != "-" || precStr != "-" || confStr != "-" || waiverStr != "-" || roleStr != "-"
    let s170Active := mktStr != "-" || rightStr != "-" || exStr != "-"
    match mode with
    | .dualTrackMisconduct =>
      if offStr == "-" then throw "offence_type is required for mode=dual_track_misconduct."
      if xivaActive || s170Active then throw "Unexpected non-dual-track arguments for mode=dual_track_misconduct."
    | .insideInfoPartXiva =>
      if dualActive || s170Active then throw "Unexpected non-Part-XIVA arguments for mode=inside_info_part_xiva."
    | .shortSellingS170 =>
      if dualActive || xivaActive then throw "Unexpected non-s170 arguments for mode=short_selling_s170."
    let r := evalCore {
      mode := mode
      eventDate := eventDate
      offenceType := off
      priorProceeding := prior
      convictionMode := conv
      estimatedGainOrLossAvoidedCents := gain
      isInsideInformation := insideInfo
      safeHarbourClaim := sh
      reasonablePrecautionsTaken := prec
      confidentialityPreserved := conf
      sfcWaiverGranted := waiver
      respondentRole := role
      onRecognizedStockMarket := onMkt
      hasPresentlyExercisableRight := hasRight
      s170ExemptionClaim := s170Ex
    }
    return resultToJson r
  | _ =>
    .error "Usage: hk-rules cap571-market-misconduct <mode> <event_date> <offence_type|-> <prior_proceeding|-> <conviction_mode|-> <gain_cents|-> <is_inside_info|-> <safe_harbour_claim|-> <precautions|-> <confidentiality|-> <sfc_waiver_granted|-> <respondent_role|-> <on_recognized_market|-> <has_right|-> <s170_exemption|->"

private def runCap571MarketMisconductCli (args : List String) : IO UInt32 := do
  match evalCap571MarketMisconductCli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap571-market-misconduct", runCap571MarketMisconductCli)
]

end HKRules.Rules.SFC.MarketMisconductInsideInfo
