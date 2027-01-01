/-
  HKRules.Rules.Cap456.ConsumerProductSafety
  Clean-room formalization of the Hong Kong Consumer Goods Safety Ordinance (Cap. 456),
  Consumer Goods Safety Regulation (Cap. 456A), Toys and Children's Products Safety
  Ordinance (Cap. 424), and Additional Safety Standards or Requirements Regulation (Cap. 424C):
  - Effective-date routing:
    * Cap. 424 commenced 1993-07-01
    * Cap. 456 commenced 1995-10-20
    * Cap. 456A bilingual warning regulation commenced 1998-04-01
    * Cap. 424B identification & bilingual warning regulation (1998-04-01..2014-06-30, repealed 2014-07-01)
    * Cap. 424C identification, bilingual warning, and phthalate caps commenced 2014-07-01
  - Penalty ceilings: first conviction HK$100,000 / 12 months; repeat HK$500,000 / 24 months;
    continuing offence HK$1,000/day (Cap. 456 s. 28; Cap. 424 s. 31(1)-(2))
  - Enforcement notices: notice to warn, prohibition notice (6-month statutory cap), recall notice
  - Appeal Board 14-day notice of appeal deadline (Cap. 456 s. 13; Cap. 424 s. 14)
  - Bilingual English and Chinese safety warnings (Cap. 456A s. 2; Cap. 424C ss. 6, 11)
  - Cap. 424C identification marking with local HK address (ss. 5, 10)
  - Exact integer 0.1% (1/1000) phthalate concentration cap via cross-multiplication
    (weight_mg * 1000 > plasticized_mg) avoiding floor-ppm rounding traps
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap456.ConsumerProductSafety

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Statutory Constants -/

def cap424From : YMD := { year := 1993, month := 7, day := 1 }
def cap456From : YMD := { year := 1995, month := 10, day := 20 }
def cap456aFrom : YMD := { year := 1998, month := 4, day := 1 }
def cap424bFrom : YMD := { year := 1998, month := 4, day := 1 }
def cap424cFrom : YMD := { year := 2014, month := 7, day := 1 }
def lastAllowedDate : YMD := { year := 2099, month := 12, day := 31 }

def appealDeadlineNoteText : String :=
  "Rolled forward from Sundays and pinned HK general holidays under Cap. 1 s. 71(1)(b); " ++
  "assumes no gale (No. 8 or above) or black rainstorm warning on the deadline day " ++
  "(which would extend the period further)."

def firstFineCents : Nat := 10000000
def firstImprisonmentMonths : Nat := 12
def repeatFineCents : Nat := 50000000
def repeatImprisonmentMonths : Nat := 24
def dailyFineRateCentsConst : Nat := 100000
def appealWindowDays : Nat := 14
def prohibitionMaxMonths : Nat := 6
def phthalateCapPpm : Nat := 1000
def phthalateCapDenom : Nat := 1000

def maxContinuingDays : Nat := 36500
def maxWeightMg : Nat := 1000000000
def maxProhibitionMonthsInput : Nat := 12

def ruleId : String := "cap456_cap424.consumer_product_safety"

def class1Phthalates : List String := ["BBP", "DBP", "DEHP"]
def class2Phthalates : List String := ["DIDP", "DINP", "DNOP"]

def leanTheorems : List String := [
  "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_repeat_strictly_dominates_first",
  "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_continuing_fine_exact_and_monotone",
  "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_not_in_force_zeroes_penalties",
  "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_bilingual_warning_iff_both_and_legible",
  "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_no_warning_no_warning_breach",
  "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_identification_marking_exact",
  "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_phthalate_cap_cross_mult_exact",
  "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_phthalate_cap_monotone",
  "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_phthalate_no_floor_ppm_trap",
  "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_class2_requires_class1_applicable",
  "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_pre_2014_cap424c_inactive",
  "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_appeal_timely_iff_le_deadline",
  "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_prohibition_exceeds_6m_iff_gt_6",
  "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_overall_compliant_iff_no_breaches"
]

/-! ## Domain Types -/

inductive Regime where
  | consumerGoodsCap456
  | toyCap424
  | childrensProductCap424
  deriving Repr, DecidableEq

def Regime.toSlug : Regime → String
  | .consumerGoodsCap456 => "consumer_goods_cap456"
  | .toyCap424 => "toy_cap424"
  | .childrensProductCap424 => "childrens_product_cap424"

def Regime.parse : String → Option Regime
  | "consumer_goods_cap456" => some .consumerGoodsCap456
  | "toy_cap424" => some .toyCap424
  | "childrens_product_cap424" => some .childrensProductCap424
  | _ => none

def Regime.ordinanceCap : Regime → String
  | .consumerGoodsCap456 => "Cap. 456"
  | .toyCap424 => "Cap. 424"
  | .childrensProductCap424 => "Cap. 424"

def Regime.penaltyCite : Regime → String
  | .consumerGoodsCap456 => "Cap. 456 s. 28"
  | .toyCap424 => "Cap. 424 s. 31(1)-(2)"
  | .childrensProductCap424 => "Cap. 424 s. 31(1)-(2)"

def Regime.warningCite : Regime → String
  | .consumerGoodsCap456 => "Cap. 456A s. 2"
  | .toyCap424 => "Cap. 424C s. 6"
  | .childrensProductCap424 => "Cap. 424C s. 11"

def Regime.identificationCite? : Regime → Option String
  | .consumerGoodsCap456 => none
  | .toyCap424 => some "Cap. 424C s. 5"
  | .childrensProductCap424 => some "Cap. 424C s. 10"

def Regime.appealCite : Regime → String
  | .consumerGoodsCap456 => "Cap. 456 s. 13"
  | .toyCap424 => "Cap. 424 s. 14"
  | .childrensProductCap424 => "Cap. 424 s. 14"

inductive NoticeType where
  | none
  | noticeToWarn
  | prohibitionNotice
  | recallNotice
  deriving Repr, DecidableEq

def NoticeType.toSlug : NoticeType → String
  | .none => "none"
  | .noticeToWarn => "notice_to_warn"
  | .prohibitionNotice => "prohibition_notice"
  | .recallNotice => "recall_notice"

def NoticeType.parse : String → Option NoticeType
  | "none" => some .none
  | "notice_to_warn" => some .noticeToWarn
  | "prohibition_notice" => some .prohibitionNotice
  | "recall_notice" => some .recallNotice
  | _ => Option.none

def noticeSectionCite? (reg : Regime) (nt : NoticeType) : Option String :=
  match reg, nt with
  | _, .none => Option.none
  | .consumerGoodsCap456, .noticeToWarn => some "Cap. 456 s. 7"
  | .consumerGoodsCap456, .prohibitionNotice => some "Cap. 456 s. 8"
  | .consumerGoodsCap456, .recallNotice => some "Cap. 456 s. 9"
  | _, .noticeToWarn => some "Cap. 424 s. 10"
  | _, .prohibitionNotice => some "Cap. 424 s. 11"
  | _, .recallNotice => some "Cap. 424 s. 12"

/-! ## Exact Date Arithmetic & Phthalate Math -/

def addOneDay (d : YMD) : YMD :=
  let maxD := daysInMonth d.year d.month
  if d.day < maxD then
    { year := d.year, month := d.month, day := d.day + 1 }
  else if d.month < 12 then
    { year := d.year, month := d.month + 1, day := 1 }
  else
    { year := d.year + 1, month := 1, day := 1 }

def addDays (d : YMD) : Nat → YMD
  | 0 => d
  | n + 1 => addDays (addOneDay d) n

def toDayNum (d : YMD) : Nat :=
  let y := if d.month ≤ 2 then d.year - 1 else d.year
  let era := y / 400
  let yoe := y - era * 400
  let mp := if d.month > 2 then d.month - 3 else d.month + 9
  let doy := (153 * mp + 2) / 5 + d.day - 1
  let doe := yoe * 365 + yoe / 4 - yoe / 100 + doy
  era * 146097 + doe

def dayOfWeek (z : Nat) : Nat :=
  (z + 3) % 7

def isCap1S71bExcluded (holidays : List YMD) (d : YMD) : Bool :=
  dayOfWeek (toDayNum d) == 0 || holidays.contains d

def rollCap1S71b (holidays : List YMD) : Nat → YMD → YMD
  | 0, d => d
  | fuel + 1, d =>
    if isCap1S71bExcluded holidays d then
      rollCap1S71b holidays fuel (addOneDay d)
    else
      d

def floorPpm (weightMg totalMg : Nat) : Nat :=
  (weightMg * 1000000) / totalMg

def exceedsPhthalateCap (weightMg totalMg : Nat) : Bool :=
  decide (weightMg * phthalateCapDenom > totalMg)

/-! ## Input & Output Structures -/

structure SafetyInput where
  assessmentDate : YMD
  regime : Regime
  isRepeatConviction : Bool
  continuingOffenceDays : Nat
  hasSafetyWarning : Bool
  warningHasEnglish? : Option Bool
  warningHasChinese? : Option Bool
  warningLegibleConspicuous? : Option Bool
  hasIdentificationMarking? : Option Bool
  identificationHasHkAddress? : Option Bool
  childUnder4DesignatedProduct? : Option Bool
  plasticizedMaterialWeightMg? : Option Nat
  class1PhthalateWeightMg? : Option Nat
  class2PhthalateWeightMg? : Option Nat
  canBeMouthed? : Option Bool
  noticeType : NoticeType
  noticeDate? : Option YMD
  appealFilingDate? : Option YMD
  prohibitionDurationMonths? : Option Nat
  holidayDates : List YMD := []
  deriving Repr, DecidableEq

structure SafetyResult where
  ordinanceCap : String
  regimeInForce : Bool
  bilingualRegulationInForce : Bool
  cap424cInForce : Bool
  penaltySectionCite : String
  baseMaxFineCents : Nat
  maxImprisonmentMonths : Nat
  continuingOffenceDays : Nat
  dailyFineRateCents : Nat
  continuingFineCents : Nat
  totalMaxFineCents : Nat
  warningSectionCite? : Option String
  bilingualWarningCompliant? : Option Bool
  identificationSectionCite? : Option String
  identificationMarkingCompliant? : Option Bool
  class1PhthalateApplicable : Bool
  class1PhthalatePpm? : Option Nat
  class1PhthalateExceedsCap? : Option Bool
  class2PhthalateApplicable : Bool
  class2PhthalatePpm? : Option Nat
  class2PhthalateExceedsCap? : Option Bool
  noticeSectionCite? : Option String
  appealSectionCite? : Option String
  appealDeadline? : Option YMD
  appealDeadlineNote? : Option String
  appealTimely? : Option Bool
  prohibitionExceeds6mCap? : Option Bool
  breachesDetected : List String
  overallCompliant : Bool
  deriving Repr, DecidableEq

/-! ## Core Evaluator -/

def evalSafety (inp : SafetyInput) : SafetyResult :=
  let isCap456 := decide (inp.regime = .consumerGoodsCap456)
  let regimeInForce :=
    if isCap456 then decide (cap456From.toKey ≤ inp.assessmentDate.toKey)
    else decide (cap424From.toKey ≤ inp.assessmentDate.toKey)
  let bilingualInForce :=
    if isCap456 then decide (cap456aFrom.toKey ≤ inp.assessmentDate.toKey)
    else decide (cap424bFrom.toKey ≤ inp.assessmentDate.toKey)
  let idInForce := (!isCap456) && decide (cap424bFrom.toKey ≤ inp.assessmentDate.toKey)
  let cap424cInForce := (!isCap456) && decide (cap424cFrom.toKey ≤ inp.assessmentDate.toKey)

  let baseFine :=
    if !regimeInForce then 0
    else if inp.isRepeatConviction then repeatFineCents
    else firstFineCents
  let maxMonths :=
    if !regimeInForce then 0
    else if inp.isRepeatConviction then repeatImprisonmentMonths
    else firstImprisonmentMonths
  let dailyRate := if !regimeInForce then 0 else dailyFineRateCentsConst
  let contFine := inp.continuingOffenceDays * dailyRate
  let totalFine := baseFine + contFine

  let warnPair : Option String × Option Bool :=
    if inp.hasSafetyWarning && bilingualInForce then
      let ok :=
        (inp.warningHasEnglish?.getD false) &&
        (inp.warningHasChinese?.getD false) &&
        (inp.warningLegibleConspicuous?.getD false)
      let cite := if isCap456 || cap424cInForce then inp.regime.warningCite else "Cap. 424B (repealed 2014-07-01)"
      (some cite, some ok)
    else
      (Option.none, Option.none)
  let warnCite? := warnPair.1
  let warnCompliant? := warnPair.2
  let warnBreach : List String :=
    if warnCompliant? = some false then ["bilingual_warning_noncompliant"] else []

  let idPair : Option String × Option Bool × List String :=
    if idInForce then
      let cite := if cap424cInForce then inp.regime.identificationCite? else some "Cap. 424B (repealed 2014-07-01)"
      match inp.hasIdentificationMarking? with
      | Option.none => (cite, Option.none, [])
      | some true =>
        let ok := inp.identificationHasHkAddress?.getD false
        (cite, some ok, if ok then [] else ["identification_marking_missing_hk_address"])
      | some false =>
        (cite, some false, ["identification_marking_missing"])
    else
      (Option.none, Option.none, [])
  let idCite? := idPair.1
  let idCompliant? := idPair.2.1
  let idBreach := idPair.2.2

  let class1Applicable :=
    cap424cInForce &&
    (decide (inp.regime = .toyCap424) ||
      (decide (inp.regime = .childrensProductCap424) && (inp.childUnder4DesignatedProduct? = some true)))
  let class2Applicable := class1Applicable && (inp.canBeMouthed? = some true)

  let c1Tuple : Option Nat × Option Bool × List String :=
    if class1Applicable then
      match inp.plasticizedMaterialWeightMg?, inp.class1PhthalateWeightMg? with
      | some totalMg, some wMg =>
        let exc := exceedsPhthalateCap wMg totalMg
        (some (floorPpm wMg totalMg), some exc, if exc then ["class1_phthalate_over_0_1_pct"] else [])
      | _, _ => (Option.none, Option.none, [])
    else
      (Option.none, Option.none, [])
  let c1Ppm? := c1Tuple.1
  let c1Exceeds? := c1Tuple.2.1
  let c1Breach := c1Tuple.2.2

  let c2Tuple : Option Nat × Option Bool × List String :=
    if class2Applicable then
      match inp.plasticizedMaterialWeightMg?, inp.class2PhthalateWeightMg? with
      | some totalMg, some wMg =>
        let exc := exceedsPhthalateCap wMg totalMg
        (some (floorPpm wMg totalMg), some exc, if exc then ["class2_phthalate_over_0_1_pct"] else [])
      | _, _ => (Option.none, Option.none, [])
    else
      (Option.none, Option.none, [])
  let c2Ppm? := c2Tuple.1
  let c2Exceeds? := c2Tuple.2.1
  let c2Breach := c2Tuple.2.2

  let noticeStart := if isCap456 then cap456From else cap424From
  let noticeInForce :=
    match inp.noticeDate? with
    | some nd => (!decide (inp.noticeType = .none)) && regimeInForce && decide (noticeStart.toKey ≤ nd.toKey)
    | Option.none => false
  let noticeActive := noticeInForce
  let nCite? : Option String :=
    if noticeActive then noticeSectionCite? inp.regime inp.noticeType else Option.none
  let aCite? : Option String :=
    if noticeActive then
      match inp.noticeDate? with
      | some _ => some inp.regime.appealCite
      | Option.none => Option.none
    else Option.none
  let aDeadline? : Option YMD :=
    if noticeActive then
      match inp.noticeDate? with
      | some nd => some (rollCap1S71b inp.holidayDates 60 (addDays nd appealWindowDays))
      | Option.none => Option.none
    else Option.none
  let aDeadlineNote? : Option String :=
    if noticeActive then some appealDeadlineNoteText else Option.none
  let aTimely? : Option Bool :=
    match aDeadline?, inp.appealFilingDate? with
    | some dl, some fd => some (decide (fd.toKey ≤ dl.toKey))
    | _, _ => Option.none
  let appealBreach : List String :=
    if aTimely? = some false then ["appeal_out_of_time"] else []
  let prohibExceeds? : Option Bool :=
    if noticeActive && decide (inp.noticeType = .prohibitionNotice) then
      match inp.noticeDate?, inp.prohibitionDurationMonths? with
      | some _, some m => some (decide (m > prohibitionMaxMonths))
      | _, _ => Option.none
    else Option.none
  let prohibBreach : List String :=
    if prohibExceeds? = some true then ["prohibition_duration_over_6m"] else []

  let breaches := warnBreach ++ idBreach ++ c1Breach ++ c2Breach ++ appealBreach ++ prohibBreach

  {
    ordinanceCap := inp.regime.ordinanceCap
    regimeInForce := regimeInForce
    bilingualRegulationInForce := bilingualInForce
    cap424cInForce := cap424cInForce
    penaltySectionCite := inp.regime.penaltyCite
    baseMaxFineCents := baseFine
    maxImprisonmentMonths := maxMonths
    continuingOffenceDays := inp.continuingOffenceDays
    dailyFineRateCents := dailyRate
    continuingFineCents := contFine
    totalMaxFineCents := totalFine
    warningSectionCite? := warnCite?
    bilingualWarningCompliant? := warnCompliant?
    identificationSectionCite? := idCite?
    identificationMarkingCompliant? := idCompliant?
    class1PhthalateApplicable := class1Applicable
    class1PhthalatePpm? := c1Ppm?
    class1PhthalateExceedsCap? := c1Exceeds?
    class2PhthalateApplicable := class2Applicable
    class2PhthalatePpm? := c2Ppm?
    class2PhthalateExceedsCap? := c2Exceeds?
    noticeSectionCite? := if inp.noticeDate?.isSome then nCite? else Option.none
    appealSectionCite? := aCite?
    appealDeadline? := aDeadline?
    appealDeadlineNote? := aDeadlineNote?
    appealTimely? := aTimely?
    prohibitionExceeds6mCap? := prohibExceeds?
    breachesDetected := breaches
    overallCompliant := breaches.isEmpty
  }

/-! ## Universal Kernel-Checked Theorems -/

theorem evalSafety_repeat_strictly_dominates_first (inp : SafetyInput)
    (hin : (evalSafety inp).regimeInForce = true) :
    let rFirst := evalSafety { inp with isRepeatConviction := false }
    let rRepeat := evalSafety { inp with isRepeatConviction := true }
    rRepeat.baseMaxFineCents > rFirst.baseMaxFineCents ∧
      rRepeat.maxImprisonmentMonths > rFirst.maxImprisonmentMonths := by
  dsimp only [evalSafety] at hin ⊢
  rw [hin]
  simp [repeatFineCents, firstFineCents, repeatImprisonmentMonths, firstImprisonmentMonths]

theorem evalSafety_continuing_fine_exact_and_monotone (inp : SafetyInput) (d1 d2 : Nat)
    (hle : d1 ≤ d2) :
    let r1 := evalSafety { inp with continuingOffenceDays := d1 }
    let r2 := evalSafety { inp with continuingOffenceDays := d2 }
    r1.continuingFineCents = d1 * r1.dailyFineRateCents ∧
      r1.totalMaxFineCents = r1.baseMaxFineCents + r1.continuingFineCents ∧
      r1.totalMaxFineCents ≤ r2.totalMaxFineCents := by
  dsimp only [evalSafety]
  refine ⟨rfl, rfl, ?_⟩
  exact Nat.add_le_add_left (Nat.mul_le_mul_right _ hle) _

theorem evalSafety_not_in_force_zeroes_penalties (inp : SafetyInput)
    (hnot : (evalSafety inp).regimeInForce = false) :
    let r := evalSafety inp
    r.baseMaxFineCents = 0 ∧
      r.maxImprisonmentMonths = 0 ∧
      r.dailyFineRateCents = 0 ∧
      r.continuingFineCents = 0 ∧
      r.totalMaxFineCents = 0 := by
  dsimp only [evalSafety] at hnot ⊢
  rw [hnot]
  simp

theorem evalSafety_bilingual_warning_iff_both_and_legible (inp : SafetyInput)
    (hw : inp.hasSafetyWarning = true)
    (hbi : (evalSafety inp).bilingualRegulationInForce = true) :
    (evalSafety inp).bilingualWarningCompliant? =
      some ((inp.warningHasEnglish?.getD false) &&
            (inp.warningHasChinese?.getD false) &&
            (inp.warningLegibleConspicuous?.getD false)) := by
  dsimp only [evalSafety] at hbi ⊢
  rw [hw, hbi]
  simp

theorem evalSafety_no_warning_no_warning_breach (inp : SafetyInput)
    (hno : inp.hasSafetyWarning = false) :
    (evalSafety inp).bilingualWarningCompliant? = Option.none ∧
      "bilingual_warning_noncompliant" ∉ (evalSafety inp).breachesDetected := by
  dsimp only [evalSafety]
  rw [hno]
  constructor
  · simp
  · intro hmem
    simp only [List.mem_append] at hmem
    rcases hmem with (((((h0 | h1) | h2) | h3) | h4) | h5)
    · simp at h0
    · cases hb : (!decide (inp.regime = Regime.consumerGoodsCap456) && decide (cap424bFrom.toKey ≤ inp.assessmentDate.toKey))
      · simp [hb] at h1
      · simp [hb] at h1
        cases hid : inp.hasIdentificationMarking? with
        | none => simp [hid] at h1
        | some b => cases b <;> simp [hid] at h1
    · split at h2
      · cases hm : inp.plasticizedMaterialWeightMg? <;> cases hc : inp.class1PhthalateWeightMg? <;> simp [hm, hc] at h2
      · simp at h2
    · split at h3
      · cases hm : inp.plasticizedMaterialWeightMg? <;> cases hc : inp.class2PhthalateWeightMg? <;> simp [hm, hc] at h3
      · simp at h3
    · cases hnd : inp.noticeDate? with
      | none => simp [hnd] at h4
      | some nd => simp [hnd] at h4
    · cases hnd : inp.noticeDate? with
      | none => simp [hnd] at h5
      | some nd => simp [hnd] at h5

theorem evalSafety_identification_marking_exact (inp : SafetyInput)
    (hnot456 : inp.regime ≠ .consumerGoodsCap456)
    (h424b : cap424bFrom.toKey ≤ inp.assessmentDate.toKey)
    (hid : inp.hasIdentificationMarking? = some true) :
    (evalSafety inp).identificationMarkingCompliant? =
      some (inp.identificationHasHkAddress?.getD false) := by
  dsimp only [evalSafety]
  simp [hnot456, h424b, hid]

theorem evalSafety_phthalate_cap_cross_mult_exact (inp : SafetyInput) (totalMg wMg : Nat)
    (happ : (evalSafety inp).class1PhthalateApplicable = true)
    (htot : inp.plasticizedMaterialWeightMg? = some totalMg)
    (hw : inp.class1PhthalateWeightMg? = some wMg) :
    (evalSafety inp).class1PhthalateExceedsCap? = some true ↔ wMg * 1000 > totalMg := by
  dsimp only [evalSafety] at happ ⊢
  rw [happ, htot, hw]
  simp [exceedsPhthalateCap, phthalateCapDenom]

theorem evalSafety_phthalate_cap_monotone (w1 w2 total : Nat)
    (hle : w1 ≤ w2) (hex : exceedsPhthalateCap w1 total = true) :
    exceedsPhthalateCap w2 total = true := by
  have h1 : total < w1 * 1000 := of_decide_eq_true hex
  exact decide_eq_true (Nat.lt_of_lt_of_le h1 (Nat.mul_le_mul_right 1000 hle))

theorem evalSafety_phthalate_no_floor_ppm_trap (w total : Nat) (_hpos : total > 0) :
    (exceedsPhthalateCap w total = false → floorPpm w total ≤ 1000) ∧
      (w * 1000 > total → exceedsPhthalateCap w total = true) ∧
      (∃ w0 t0, t0 > 0 ∧ floorPpm w0 t0 = 1000 ∧ exceedsPhthalateCap w0 t0 = true) := by
  refine ⟨?_, ?_, ⟨1001, 1000001, by decide⟩⟩
  · intro hok
    have hle : w * 1000 ≤ total := Nat.le_of_not_gt (by
      intro hgt
      have ht : exceedsPhthalateCap w total = true := by
        simp [exceedsPhthalateCap, phthalateCapDenom, hgt]
      rw [ht] at hok
      contradiction)
    have hmul : w * 1000000 ≤ total * 1000 := by
      calc w * 1000000 = w * 1000 * 1000 := by rw [Nat.mul_assoc]
        _ ≤ total * 1000 := Nat.mul_le_mul_right 1000 hle
    exact Nat.div_le_of_le_mul hmul
  · intro hgt
    simp [exceedsPhthalateCap, phthalateCapDenom, hgt]

theorem evalSafety_class2_requires_class1_applicable (inp : SafetyInput)
    (hc2 : (evalSafety inp).class2PhthalateApplicable = true) :
    (evalSafety inp).class1PhthalateApplicable = true ∧ inp.canBeMouthed? = some true := by
  simp only [evalSafety, Bool.and_eq_true, decide_eq_true_eq] at hc2 ⊢
  exact hc2

theorem evalSafety_pre_2014_cap424c_inactive (inp : SafetyInput)
    (hpre : inp.assessmentDate.toKey < cap424cFrom.toKey) :
    let r := evalSafety inp
    r.cap424cInForce = false ∧
      r.class1PhthalateApplicable = false ∧
      r.class2PhthalateApplicable = false ∧
      (inp.assessmentDate.toKey < cap424bFrom.toKey → r.identificationMarkingCompliant? = Option.none) := by
  have hnot : ¬ (cap424cFrom.toKey ≤ inp.assessmentDate.toKey) := Nat.not_le_of_gt hpre
  refine ⟨by simp [evalSafety, hnot], by simp [evalSafety, hnot], by simp [evalSafety, hnot], ?_⟩
  intro hpreB
  have hnotB : ¬ (cap424bFrom.toKey ≤ inp.assessmentDate.toKey) := Nat.not_le_of_gt hpreB
  simp [evalSafety, hnotB]

theorem evalSafety_appeal_timely_iff_le_deadline (inp : SafetyInput) (dl fd : YMD)
    (hdl : (evalSafety inp).appealDeadline? = some dl)
    (hfd : inp.appealFilingDate? = some fd) :
    (evalSafety inp).appealTimely? = some true ↔ fd.toKey ≤ dl.toKey := by
  dsimp only [evalSafety] at hdl ⊢
  rw [hdl, hfd]
  simp

theorem evalSafety_prohibition_exceeds_6m_iff_gt_6 (inp : SafetyInput) (nd : YMD) (m : Nat)
    (hreg : (evalSafety inp).regimeInForce = true)
    (hnt : inp.noticeType = .prohibitionNotice)
    (hnd : inp.noticeDate? = some nd)
    (hnd_ok : (if inp.regime = .consumerGoodsCap456 then cap456From else cap424From).toKey ≤ nd.toKey)
    (hm : inp.prohibitionDurationMonths? = some m) :
    (evalSafety inp).prohibitionExceeds6mCap? = some true ↔ m > 6 := by
  dsimp only [evalSafety] at hreg ⊢
  rw [hreg, hnt, hnd, hm]
  simp [prohibitionMaxMonths, hnd_ok]

theorem evalSafety_overall_compliant_iff_no_breaches (inp : SafetyInput) :
    (evalSafety inp).overallCompliant = (evalSafety inp).breachesDetected.isEmpty := by
  rfl

/-! ## Strict CLI Parsers & JSON Encoder -/

private def isAsciiDigit (c : Char) : Bool :=
  '0' ≤ c && c ≤ '9'

private def parseStrictNat (field s : String) : Except String Nat := do
  if s.isEmpty then
    throw s!"Field '{field}' must be a non-negative integer."
  if s.length > 1 && s.startsWith "0" then
    throw s!"Field '{field}' must not have leading zeros."
  if !(s.toList.all isAsciiDigit) then
    throw s!"Field '{field}' must contain ASCII digits only."
  match s.toNat? with
  | some n => return n
  | Option.none => throw s!"Field '{field}' is not a valid natural number."

private def parseStrictISO (field s : String) : Except String YMD := do
  if s.trimAscii.toString != s || s.length != 10 then
    throw s!"Field '{field}' must be strict YYYY-MM-DD without surrounding whitespace."
  match parseISO s with
  | some d =>
    if d.toKey < cap424From.toKey || d.toKey > lastAllowedDate.toKey then
      throw s!"Field '{field}' must be within 1993-07-01..2099-12-31."
    return d
  | Option.none =>
    throw s!"Field '{field}' must be a valid calendar date YYYY-MM-DD."

private def parseOptISO (field s : String) : Except String (Option YMD) :=
  if s == "-" then .ok Option.none
  else (parseStrictISO field s).map some

private def parseStrictBool (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Field '{field}' must be 'true' or 'false'."

private def parseOptBool (field s : String) : Except String (Option Bool) :=
  if s == "-" then .ok Option.none
  else (parseStrictBool field s).map some

private def parseOptNat (field s : String) (lo hi : Nat) : Except String (Option Nat) := do
  if s == "-" then return Option.none
  let n ← parseStrictNat field s
  if n < lo || n > hi then
    throw s!"Field '{field}' must be between {lo} and {hi}."
  return some n

private def jOptStr : Option String → String
  | some s => jStr s
  | Option.none => "null"

private def jOptBool : Option Bool → String
  | some b => jBool b
  | Option.none => "null"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | Option.none => "null"

private def jOptYmd : Option YMD → String
  | some d => jStr d.toISO
  | Option.none => "null"

private def parseHolidayISO (s : String) : Except String YMD := do
  if s.trimAscii.toString != s || s.length != 10 then
    throw s!"Field 'holiday_dates' must be strict YYYY-MM-DD without surrounding whitespace."
  match parseISO s with
  | some d =>
    if d.toISO != s then
      throw s!"Field 'holiday_dates' must be a valid calendar date YYYY-MM-DD."
    return d
  | Option.none =>
    throw s!"Field 'holiday_dates' must be a valid calendar date YYYY-MM-DD."

private def parseDateListStrict (s : String) : Except String (List YMD) :=
  if s == "-" then .ok []
  else (s.splitOn ",").mapM parseHolidayISO

def evalSafetyCli
    (assessStr regimeStr repeatStr contStr hasWarnStr warnEnStr warnZhStr warnLegStr
     hasIdStr idHkStr u4ProdStr plastStr c1Str c2Str mouthStr
     noticeStr noticeDateStr appealDateStr prohibMonthsStr holidayCsvStr : String) : Except String String := do
  let assessDate ← parseStrictISO "assessment_date" assessStr
  let regime ← match Regime.parse regimeStr with
    | some r => .ok r
    | Option.none => .error s!"Invalid regime: {regimeStr}"
  let isRepeat ← parseStrictBool "is_repeat_conviction" repeatStr
  let contDays ← parseStrictNat "continuing_offence_days" contStr
  if contDays > maxContinuingDays then
    throw s!"Field 'continuing_offence_days' must be <= {maxContinuingDays}."
  let hasWarn ← parseStrictBool "has_safety_warning" hasWarnStr
  let warnEn? ← parseOptBool "warning_has_english" warnEnStr
  let warnZh? ← parseOptBool "warning_has_chinese" warnZhStr
  let warnLeg? ← parseOptBool "warning_legible_conspicuous" warnLegStr
  let hasId? ← parseOptBool "has_identification_marking" hasIdStr
  let idHk? ← parseOptBool "identification_has_hk_address" idHkStr
  let u4Prod? ← parseOptBool "child_under_4_designated_product" u4ProdStr
  let plast? ← parseOptNat "plasticized_material_weight_mg" plastStr 1 maxWeightMg
  let c1? ← parseOptNat "class1_phthalate_weight_mg" c1Str 0 maxWeightMg
  let c2? ← parseOptNat "class2_phthalate_weight_mg" c2Str 0 maxWeightMg
  let mouth? ← parseOptBool "can_be_mouthed" mouthStr
  let noticeType ← match NoticeType.parse noticeStr with
    | some nt => .ok nt
    | Option.none => .error s!"Invalid notice_type: {noticeStr}"
  let noticeDate? ← parseOptISO "notice_date" noticeDateStr
  let appealDate? ← parseOptISO "appeal_filing_date" appealDateStr
  let prohibM? ← parseOptNat "prohibition_duration_months" prohibMonthsStr 1 maxProhibitionMonthsInput
  let holidayDates ← parseDateListStrict holidayCsvStr

  if hasWarn then
    if warnEn?.isNone then throw "Field 'warning_has_english' is required when has_safety_warning is true."
    if warnZh?.isNone then throw "Field 'warning_has_chinese' is required when has_safety_warning is true."
    if warnLeg?.isNone then throw "Field 'warning_legible_conspicuous' is required when has_safety_warning is true."
  else if warnEn?.isSome || warnZh?.isSome || warnLeg?.isSome then
    throw "Warning detail fields are invalid when has_safety_warning is false."

  if regime == .consumerGoodsCap456 then
    if hasId?.isSome || idHk?.isSome || u4Prod?.isSome || plast?.isSome || c1?.isSome || c2?.isSome || mouth?.isSome then
      throw "Cap. 424C identification and phthalate fields apply only to toy_cap424 or childrens_product_cap424."

  match hasId?, idHk? with
  | some true, Option.none => throw "Field 'identification_has_hk_address' is required when has_identification_marking is true."
  | some false, some _ => throw "Field 'identification_has_hk_address' is invalid when has_identification_marking is false."
  | Option.none, some _ => throw "Field 'identification_has_hk_address' requires 'has_identification_marking'."
  | _, _ => pure ()

  if regime == .toyCap424 && u4Prod?.isSome then
    throw "Field 'child_under_4_designated_product' applies only to childrens_product_cap424."

  if (c1?.isSome || c2?.isSome) && plast?.isNone then
    throw "Field 'plasticized_material_weight_mg' is required when phthalate weights are supplied."

  if regime == .childrensProductCap424 && (plast?.isSome || c1?.isSome || c2?.isSome) && u4Prod?.isNone then
    throw "Field 'child_under_4_designated_product' is required when evaluating phthalates for childrens_product_cap424."

  if c2?.isSome && mouth?.isNone then
    throw "Field 'can_be_mouthed' is required when class2_phthalate_weight_mg is supplied."

  if let some totalMg := plast? then
    if let some w1 := c1? then
      if w1 > totalMg then throw "class1_phthalate_weight_mg cannot exceed plasticized_material_weight_mg."
    if let some w2 := c2? then
      if w2 > totalMg then throw "class2_phthalate_weight_mg cannot exceed plasticized_material_weight_mg."
    if let (some w1, some w2) := (c1?, c2?) then
      if w1 + w2 > totalMg then
        throw "Combined class1_phthalate_weight_mg and class2_phthalate_weight_mg cannot exceed plasticized_material_weight_mg."

  if noticeType == .none then
    if noticeDate?.isSome then throw "Field 'notice_date' is invalid when notice_type is 'none'."
    if appealDate?.isSome then throw "Field 'appeal_filing_date' is invalid when notice_type is 'none'."
    if prohibM?.isSome then throw "Field 'prohibition_duration_months' is invalid when notice_type is 'none'."
  else
    match noticeDate? with
    | Option.none => throw "Field 'notice_date' is required when notice_type is not 'none'."
    | some nd =>
      if nd.toKey > assessDate.toKey then throw "notice_date cannot be after assessment_date."
      if let some fd := appealDate? then
        if fd.toKey < nd.toKey then throw "appeal_filing_date cannot precede notice_date."
        if fd.toKey > assessDate.toKey then throw "appeal_filing_date cannot be after assessment_date."
    if prohibM?.isSome && noticeType != .prohibitionNotice then
      throw "Field 'prohibition_duration_months' applies only to notice_type 'prohibition_notice'."

  let r := evalSafety {
    assessmentDate := assessDate
    regime := regime
    isRepeatConviction := isRepeat
    continuingOffenceDays := contDays
    hasSafetyWarning := hasWarn
    warningHasEnglish? := warnEn?
    warningHasChinese? := warnZh?
    warningLegibleConspicuous? := warnLeg?
    hasIdentificationMarking? := hasId?
    identificationHasHkAddress? := idHk?
    childUnder4DesignatedProduct? := u4Prod?
    plasticizedMaterialWeightMg? := plast?
    class1PhthalateWeightMg? := c1?
    class2PhthalateWeightMg? := c2?
    canBeMouthed? := mouth?
    noticeType := noticeType
    noticeDate? := noticeDate?
    appealFilingDate? := appealDate?
    prohibitionDurationMonths? := prohibM?
    holidayDates := holidayDates
  }

  return jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("assessment_date", jStr assessDate.toISO),
    ("regime", jStr regime.toSlug),
    ("ordinance_cap", jStr r.ordinanceCap),
    ("regime_in_force", jBool r.regimeInForce),
    ("bilingual_regulation_in_force", jBool r.bilingualRegulationInForce),
    ("cap424c_in_force", jBool r.cap424cInForce),
    ("penalty_section_cite", jStr r.penaltySectionCite),
    ("is_repeat_conviction", jBool isRepeat),
    ("base_max_fine_cents", jNat r.baseMaxFineCents),
    ("max_imprisonment_months", jNat r.maxImprisonmentMonths),
    ("continuing_offence_days", jNat r.continuingOffenceDays),
    ("daily_fine_rate_cents", jNat r.dailyFineRateCents),
    ("continuing_fine_cents", jNat r.continuingFineCents),
    ("total_max_fine_cents", jNat r.totalMaxFineCents),
    ("has_safety_warning", jBool hasWarn),
    ("warning_section_cite", jOptStr r.warningSectionCite?),
    ("bilingual_warning_compliant", jOptBool r.bilingualWarningCompliant?),
    ("identification_section_cite", jOptStr r.identificationSectionCite?),
    ("identification_marking_compliant", jOptBool r.identificationMarkingCompliant?),
    ("phthalate_cap_ppm", jNat phthalateCapPpm),
    ("class1_phthalate_substances", jArr (class1Phthalates.map jStr)),
    ("class2_phthalate_substances", jArr (class2Phthalates.map jStr)),
    ("class1_phthalate_applicable", jBool r.class1PhthalateApplicable),
    ("class1_phthalate_ppm", jOptNat r.class1PhthalatePpm?),
    ("class1_phthalate_exceeds_cap", jOptBool r.class1PhthalateExceedsCap?),
    ("class2_phthalate_applicable", jBool r.class2PhthalateApplicable),
    ("class2_phthalate_ppm", jOptNat r.class2PhthalatePpm?),
    ("class2_phthalate_exceeds_cap", jOptBool r.class2PhthalateExceedsCap?),
    ("notice_type", jStr noticeType.toSlug),
    ("notice_section_cite", jOptStr r.noticeSectionCite?),
    ("appeal_section_cite", jOptStr r.appealSectionCite?),
    ("notice_date", jOptYmd noticeDate?),
    ("appeal_deadline", jOptYmd r.appealDeadline?),
    ("appeal_deadline_note", jOptStr r.appealDeadlineNote?),
    ("appeal_filing_date", jOptYmd appealDate?),
    ("appeal_timely", jOptBool r.appealTimely?),
    ("prohibition_duration_months", jOptNat prohibM?),
    ("prohibition_exceeds_6m_cap", jOptBool r.prohibitionExceeds6mCap?),
    ("breaches_detected", jArr (r.breachesDetected.map jStr)),
    ("overall_compliant", jBool r.overallCompliant),
    ("lean_theorems", jArr (leanTheorems.map jStr))
  ]

private def runSafetyCli (args : List String) : IO UInt32 := do
  match args with
  | [assessStr, regimeStr, repeatStr, contStr, hasWarnStr, warnEnStr, warnZhStr, warnLegStr,
     hasIdStr, idHkStr, u4ProdStr, plastStr, c1Str, c2Str, mouthStr,
     noticeStr, noticeDateStr, appealDateStr, prohibMonthsStr, holidayCsvStr] =>
    match evalSafetyCli assessStr regimeStr repeatStr contStr hasWarnStr warnEnStr warnZhStr warnLegStr
            hasIdStr idHkStr u4ProdStr plastStr c1Str c2Str mouthStr
            noticeStr noticeDateStr appealDateStr prohibMonthsStr holidayCsvStr with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.println (jObj [("ok", jBool false), ("error", jStr "Usage: hk-rules cap456-cap424-safety <20 args>")])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap456-cap424-safety", runSafetyCli)
]

end HKRules.Rules.Cap456.ConsumerProductSafety
