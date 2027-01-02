/-
  HKRules.Rules.Cap623.ContractsThirdPartyRights
  Clean-room formalization of the Contracts (Rights of Third Parties) Ordinance (Cap. 623):
  - s. 3(1) commencement cutoff: 2016-01-01 (Ord. No. 17 of 2014; L.N. 118 of 2015)
  - s. 3(2)(a)-(h) excluded contract classes, including:
    * (a) bills of exchange, promissory notes & negotiable instruments (Cap. 19 ss. 3 & 89)
    * (b) deeds of mutual covenant (Cap. 344 s. 2)
    * (c) covenants relating to land
    * (d) sea carriage contracts (Cap. 440), subject to s. 3(3) exclusion/limitation carve-out
    * (e) air carriage of goods contracts (Cap. 500; no s. 3(3) carve-out)
    * (f) letters of credit
    * (g) company articles under seal (Cap. 622 s. 86)
    * (h) OFC instrument of incorporation (Cap. 571 s. 112L; from 2018-07-30, L.N. 96 of 2018)
  - s. 3(4) employment contract exclusion (Cap. 57 s. 2(1)): bars enforcement against employee
  - s. 4 enforceability conditions:
    * s. 4(1)(a) express provision vs s. 4(1)(b) purported benefit
    * s. 4(2) express identification by name, class, or description
    * s. 4(3) construction rebuttal (applies only to s. 4(1)(b), not s. 4(1)(a))
    * s. 4(4) subject to other contract terms
    * s. 4(5) consideration not required
    * s. 4(6) existence at formation not required
  - s. 5 remedy parity when enforceable

  Pure Lean 4.36.0 formalization with zero external dependencies and exact Boolean/integer logic.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap623.ContractsThirdPartyRights

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

def tprRuleId : String :=
  "contracts.cap623.third_party_rights"

def tprVerificationTier : String :=
  "tier3_lean4_proved"

def commencementCutoff : YMD := { year := 2016, month := 1, day := 1 }
def ofcS32hCutoff : YMD := { year := 2018, month := 7, day := 30 }

def tprLeanTheorems : List String := [
  "HKRules.Rules.Cap623.ContractsThirdPartyRights.s3_1_pre_commencement_always_barred",
  "HKRules.Rules.Cap623.ContractsThirdPartyRights.s3_2_unconditional_exclusions_always_barred",
  "HKRules.Rules.Cap623.ContractsThirdPartyRights.s3_3_sea_carriage_asymmetry",
  "HKRules.Rules.Cap623.ContractsThirdPartyRights.s3_2_e_air_carriage_no_s3_3_carveout",
  "HKRules.Rules.Cap623.ContractsThirdPartyRights.s3_4_employment_target_asymmetry",
  "HKRules.Rules.Cap623.ContractsThirdPartyRights.s3_2_h_ofc_date_cutoff",
  "HKRules.Rules.Cap623.ContractsThirdPartyRights.s4_3_rebuttal_cannot_block_express_limb_a",
  "HKRules.Rules.Cap623.ContractsThirdPartyRights.s4_5_s4_6_consideration_and_existence_immaterial",
  "HKRules.Rules.Cap623.ContractsThirdPartyRights.s4_2_unidentified_always_denied",
  "HKRules.Rules.Cap623.ContractsThirdPartyRights.s4_4_other_term_bar_always_denied"
]

inductive Mode where
  | enforceabilityEval
  | exclusionScheduleCheck
  deriving Repr, DecidableEq

def Mode.toSlug : Mode → String
  | .enforceabilityEval => "enforceability_eval"
  | .exclusionScheduleCheck => "exclusion_schedule_check"

def parseMode (s : String) : Option Mode :=
  match s with
  | "enforceability_eval" => some .enforceabilityEval
  | "exclusion_schedule_check" => some .exclusionScheduleCheck
  | _ => none

inductive ContractClass where
  | negotiableInstrument
  | deedOfMutualCovenant
  | landCovenant
  | seaCarriageCap440
  | airCarriageCap500
  | letterOfCredit
  | companyArticlesCap622S86
  | ofcInstrumentCap571S112l
  | employmentContract
  | generalCommercial
  deriving Repr, DecidableEq

def ContractClass.toSlug : ContractClass → String
  | .negotiableInstrument => "negotiable_instrument"
  | .deedOfMutualCovenant => "deed_of_mutual_covenant"
  | .landCovenant => "land_covenant"
  | .seaCarriageCap440 => "sea_carriage_cap440"
  | .airCarriageCap500 => "air_carriage_cap500"
  | .letterOfCredit => "letter_of_credit"
  | .companyArticlesCap622S86 => "company_articles_cap622_s86"
  | .ofcInstrumentCap571S112l => "ofc_instrument_cap571_s112l"
  | .employmentContract => "employment_contract"
  | .generalCommercial => "general_commercial"

def parseContractClass (s : String) : Option ContractClass :=
  match s with
  | "negotiable_instrument" => some .negotiableInstrument
  | "deed_of_mutual_covenant" => some .deedOfMutualCovenant
  | "land_covenant" => some .landCovenant
  | "sea_carriage_cap440" => some .seaCarriageCap440
  | "air_carriage_cap500" => some .airCarriageCap500
  | "letter_of_credit" => some .letterOfCredit
  | "company_articles_cap622_s86" => some .companyArticlesCap622S86
  | "ofc_instrument_cap571_s112l" => some .ofcInstrumentCap571S112l
  | "employment_contract" => some .employmentContract
  | "general_commercial" => some .generalCommercial
  | _ => none

def classCitation : ContractClass → String
  | .negotiableInstrument => "Cap. 623 s. 3(2)(a), (5); Cap. 19 ss. 3 & 89"
  | .deedOfMutualCovenant => "Cap. 623 s. 3(2)(b); Cap. 344 s. 2"
  | .landCovenant => "Cap. 623 s. 3(2)(c)"
  | .seaCarriageCap440 => "Cap. 623 s. 3(2)(d); Cap. 440"
  | .airCarriageCap500 => "Cap. 623 s. 3(2)(e); Cap. 500"
  | .letterOfCredit => "Cap. 623 s. 3(2)(f)"
  | .companyArticlesCap622S86 => "Cap. 623 s. 3(2)(g); Cap. 622 s. 86"
  | .ofcInstrumentCap571S112l => "Cap. 623 s. 3(2)(h); Cap. 571 s. 112L; L.N. 96 of 2018"
  | .employmentContract => "Cap. 623 s. 3(4), (5); Cap. 57 s. 2(1)"
  | .generalCommercial => "Cap. 623 ss. 3(1) & 4"

inductive TermKind where
  | positiveBenefit
  | exclusionOrLimitation
  deriving Repr, DecidableEq

def TermKind.toSlug : TermKind → String
  | .positiveBenefit => "positive_benefit"
  | .exclusionOrLimitation => "exclusion_or_limitation"

def parseTermKind (s : String) : Option TermKind :=
  match s with
  | "positive_benefit" => some .positiveBenefit
  | "exclusion_or_limitation" => some .exclusionOrLimitation
  | _ => none

inductive EnforcementTarget where
  | employee
  | employer
  deriving Repr, DecidableEq

def EnforcementTarget.toSlug : EnforcementTarget → String
  | .employee => "employee"
  | .employer => "employer"

def parseEnforcementTarget (s : String) : Option EnforcementTarget :=
  match s with
  | "employee" => some .employee
  | "employer" => some .employer
  | _ => none

inductive IdentifiedBy where
  | name
  | cls
  | description
  | notIdentified
  deriving Repr, DecidableEq

def IdentifiedBy.toSlug : IdentifiedBy → String
  | .name => "name"
  | .cls => "class"
  | .description => "description"
  | .notIdentified => "not_identified"

def parseIdentifiedBy (s : String) : Option IdentifiedBy :=
  match s with
  | "name" => some .name
  | "class" => some .cls
  | "description" => some .description
  | "not_identified" => some .notIdentified
  | _ => none

structure Section3Outcome where
  regimeApplied : String
  ofcInForce : Bool
  cap623Applies : Bool
  excluded : Bool
  s33Carveout : Bool
  denialReason : Option String
  citation : String
  deriving Repr, DecidableEq

/-- Domain validity guard: Cap. 571 Pt. IVA (s. 112L OFC) & Cap. 623 s. 3(2)(h) commenced simultaneously on 2018-07-30 (L.N. 96 of 2018). -/
def isValidOfcDate (entered : YMD) (c : ContractClass) : Bool :=
  match c with
  | .ofcInstrumentCap571S112l => decide (entered.toKey ≥ ofcS32hCutoff.toKey)
  | _ => true

/-- Exact Cap. 623 s. 3 routing (commencement, s. 3(2)(a)-(h), s. 3(3), s. 3(4)). -/
def routeSection3
    (entered : YMD)
    (c : ContractClass)
    (tk : Option TermKind)
    (tgt : Option EnforcementTarget) : Section3Outcome :=
  let ofcInForce := decide (entered.toKey ≥ ofcS32hCutoff.toKey)
  if !isValidOfcDate entered c then
    { regimeApplied := "invalid_pre_2018_ofc_commencement"
      ofcInForce := false
      cap623Applies := false
      excluded := false
      s33Carveout := false
      denialReason := some "invalid_pre_2018_ofc_commencement"
      citation := classCitation c }
  else if entered.toKey < commencementCutoff.toKey then
    { regimeApplied := "pre_cap623_common_law_privity"
      ofcInForce := ofcInForce
      cap623Applies := false
      excluded := false
      s33Carveout := false
      denialReason := some "pre_commencement_common_law_privity"
      citation := "Cap. 623 s. 3(1); L.N. 118 of 2015" }
  else
    let regime := if ofcInForce then "cap623_post_2018_07_30" else "cap623_2016_to_2018_pre_ofc"
    match c with
    | .negotiableInstrument =>
      { regimeApplied := regime, ofcInForce := ofcInForce, cap623Applies := false, excluded := true,
        s33Carveout := false, denialReason := some "excluded_negotiable_instrument", citation := classCitation c }
    | .deedOfMutualCovenant =>
      { regimeApplied := regime, ofcInForce := ofcInForce, cap623Applies := false, excluded := true,
        s33Carveout := false, denialReason := some "excluded_deed_of_mutual_covenant", citation := classCitation c }
    | .landCovenant =>
      { regimeApplied := regime, ofcInForce := ofcInForce, cap623Applies := false, excluded := true,
        s33Carveout := false, denialReason := some "excluded_land_covenant", citation := classCitation c }
    | .airCarriageCap500 =>
      { regimeApplied := regime, ofcInForce := ofcInForce, cap623Applies := false, excluded := true,
        s33Carveout := false, denialReason := some "excluded_air_carriage_cap500", citation := classCitation c }
    | .letterOfCredit =>
      { regimeApplied := regime, ofcInForce := ofcInForce, cap623Applies := false, excluded := true,
        s33Carveout := false, denialReason := some "excluded_letter_of_credit", citation := classCitation c }
    | .companyArticlesCap622S86 =>
      { regimeApplied := regime, ofcInForce := ofcInForce, cap623Applies := false, excluded := true,
        s33Carveout := false, denialReason := some "excluded_company_articles_cap622_s86", citation := classCitation c }
    | .seaCarriageCap440 =>
      match tk with
      | some .exclusionOrLimitation =>
        { regimeApplied := regime, ofcInForce := ofcInForce, cap623Applies := true, excluded := false,
          s33Carveout := true, denialReason := none, citation := "Cap. 623 ss. 3(2)(d), 3(3) & 4; Cap. 440" }
      | _ =>
        { regimeApplied := regime, ofcInForce := ofcInForce, cap623Applies := false, excluded := true,
          s33Carveout := false, denialReason := some "excluded_sea_carriage_positive_benefit", citation := classCitation c }
    | .ofcInstrumentCap571S112l =>
      { regimeApplied := regime, ofcInForce := ofcInForce, cap623Applies := false, excluded := true,
        s33Carveout := false, denialReason := some "excluded_ofc_instrument_cap571_s112l", citation := classCitation c }
    | .employmentContract =>
      match tgt with
      | some .employee =>
        { regimeApplied := regime, ofcInForce := ofcInForce, cap623Applies := false, excluded := true,
          s33Carveout := false, denialReason := some "excluded_employment_against_employee", citation := classCitation c }
      | _ =>
        { regimeApplied := regime, ofcInForce := ofcInForce, cap623Applies := true, excluded := false,
          s33Carveout := false, denialReason := none, citation := "Cap. 623 ss. 3(4) & 4; Cap. 57 s. 2(1)" }
    | .generalCommercial =>
      { regimeApplied := regime, ofcInForce := ofcInForce, cap623Applies := true, excluded := false,
        s33Carveout := false, denialReason := none, citation := classCitation c }

structure Section4Outcome where
  s41aSatisfied : Bool
  s41bSatisfied : Bool
  s42Identified : Bool
  s43RebuttalApplied : Bool
  s44Barred : Bool
  permitted : Bool
  basis : Option String
  denialReason : Option String
  citation : String
  deriving Repr, DecidableEq

/-- Exact Cap. 623 s. 4 evaluation when s. 3 admits the contract.
    Consideration (`gaveCons`) and existence at formation (`existed`) are intentionally immaterial per ss. 4(5)-(6). -/
def evalSection4
    (c : ContractClass)
    (_ofcInForce : Bool)
    (s3Citation : String)
    (expresslyAllows : Bool)
    (purportsBenefit : Bool)
    (idBy : IdentifiedBy)
    (intentRebutted : Bool)
    (barredOther : Bool)
    (_gaveCons : Bool)
    (_existed : Bool) : Section4Outcome :=
  let s41a := expresslyAllows
  let s43 := purportsBenefit && intentRebutted
  let s41b := purportsBenefit && (!intentRebutted)
  let s42 := decide (idBy != .notIdentified)
  let preserveS3Cite :=
    c == .seaCarriageCap440 || c == .employmentContract
  if !s41a && !purportsBenefit then
    { s41aSatisfied := s41a, s41bSatisfied := s41b, s42Identified := s42, s43RebuttalApplied := s43,
      s44Barred := barredOther, permitted := false, basis := none,
      denialReason := some "s4_1_neither_express_nor_benefit", citation := "Cap. 623 s. 4(1)" }
  else if !s41a && s43 then
    { s41aSatisfied := s41a, s41bSatisfied := s41b, s42Identified := s42, s43RebuttalApplied := s43,
      s44Barred := barredOther, permitted := false, basis := none,
      denialReason := some "s4_3_rebutted_by_construction", citation := "Cap. 623 s. 4(3)" }
  else if !s42 then
    { s41aSatisfied := s41a, s41bSatisfied := s41b, s42Identified := s42, s43RebuttalApplied := s43,
      s44Barred := barredOther, permitted := false, basis := none,
      denialReason := some "s4_2_third_party_not_expressly_identified", citation := "Cap. 623 s. 4(2)" }
  else if barredOther then
    { s41aSatisfied := s41a, s41bSatisfied := s41b, s42Identified := s42, s43RebuttalApplied := s43,
      s44Barred := barredOther, permitted := false, basis := none,
      denialReason := some "s4_4_barred_by_other_contract_term", citation := "Cap. 623 s. 4(4)" }
  else
    let basisStr := if s41a then "s4_1_a_express" else "s4_1_b_purported_benefit"
    let cite :=
      if preserveS3Cite then s3Citation
      else if s41a then "Cap. 623 ss. 4(1)(a), (2), (4)-(6) & 5"
      else "Cap. 623 ss. 4(1)(b), (2)-(6) & 5"
    { s41aSatisfied := s41a, s41bSatisfied := s41b, s42Identified := s42, s43RebuttalApplied := s43,
      s44Barred := barredOther, permitted := true, basis := some basisStr,
      denialReason := none, citation := cite }

def evalFullPermitted
    (entered : YMD)
    (c : ContractClass)
    (tk : Option TermKind)
    (tgt : Option EnforcementTarget)
    (expresslyAllows : Bool)
    (purportsBenefit : Bool)
    (idBy : IdentifiedBy)
    (intentRebutted : Bool)
    (barredOther : Bool)
    (gaveCons : Bool)
    (existed : Bool) : Bool :=
  let s3 := routeSection3 entered c tk tgt
  if !s3.cap623Applies then false
  else (evalSection4 c s3.ofcInForce s3.citation expresslyAllows purportsBenefit idBy intentRebutted barredOther gaveCons existed).permitted

/-! ## Universal `general_property` Theorems (Lean 4.36.0) -/

theorem s3_1_pre_commencement_always_barred
    (entered : YMD)
    (c : ContractClass)
    (tk : Option TermKind)
    (tgt : Option EnforcementTarget)
    (expr purp reb barred cons existed : Bool)
    (idBy : IdentifiedBy)
    (hValid : isValidOfcDate entered c = true)
    (hPre : entered.toKey < commencementCutoff.toKey) :
    let s3 := routeSection3 entered c tk tgt
    s3.cap623Applies = false ∧
    s3.excluded = false ∧
    s3.denialReason = some "pre_commencement_common_law_privity" ∧
    evalFullPermitted entered c tk tgt expr purp idBy reb barred cons existed = false := by
  simp [routeSection3, hValid, evalFullPermitted, hPre]

theorem s3_2_unconditional_exclusions_always_barred
    (entered : YMD)
    (c : ContractClass)
    (tk : Option TermKind)
    (tgt : Option EnforcementTarget)
    (expr purp reb barred cons existed : Bool)
    (idBy : IdentifiedBy)
    (hUncond :
      c = .negotiableInstrument ∨
      c = .deedOfMutualCovenant ∨
      c = .landCovenant ∨
      c = .airCarriageCap500 ∨
      c = .letterOfCredit ∨
      c = .companyArticlesCap622S86) :
    let s3 := routeSection3 entered c tk tgt
    s3.cap623Applies = false ∧
    s3.s33Carveout = false ∧
    s3.excluded = decide (entered.toKey ≥ commencementCutoff.toKey) ∧
    evalFullPermitted entered c tk tgt expr purp idBy reb barred cons existed = false := by
  rcases hUncond with rfl | rfl | rfl | rfl | rfl | rfl <;>
    by_cases h : entered.toKey < commencementCutoff.toKey <;>
    simp [routeSection3, isValidOfcDate, evalFullPermitted, h] <;>
    omega

theorem s3_3_sea_carriage_asymmetry
    (entered : YMD)
    (tgt : Option EnforcementTarget)
    (hPost : entered.toKey ≥ commencementCutoff.toKey) :
    let ex := routeSection3 entered .seaCarriageCap440 (some .exclusionOrLimitation) tgt
    let pos := routeSection3 entered .seaCarriageCap440 (some .positiveBenefit) tgt
    ex.cap623Applies = true ∧ ex.excluded = false ∧ ex.s33Carveout = true ∧
    pos.cap623Applies = false ∧ pos.excluded = true ∧ pos.s33Carveout = false := by
  have hNotLt : ¬ entered.toKey < commencementCutoff.toKey := by omega
  simp [routeSection3, isValidOfcDate, hNotLt]

theorem s3_2_e_air_carriage_no_s3_3_carveout
    (entered : YMD)
    (tk : Option TermKind)
    (tgt : Option EnforcementTarget) :
    let s3 := routeSection3 entered .airCarriageCap500 tk tgt
    s3.s33Carveout = false ∧
    s3.cap623Applies = false ∧
    (entered.toKey ≥ commencementCutoff.toKey → s3.excluded = true) := by
  by_cases h : entered.toKey < commencementCutoff.toKey <;>
    simp [routeSection3, isValidOfcDate, h] <;>
    omega

theorem s3_4_employment_target_asymmetry
    (entered : YMD)
    (tk : Option TermKind)
    (hPost : entered.toKey ≥ commencementCutoff.toKey) :
    let vsEe := routeSection3 entered .employmentContract tk (some .employee)
    let vsEr := routeSection3 entered .employmentContract tk (some .employer)
    vsEe.cap623Applies = false ∧ vsEe.excluded = true ∧
    vsEr.cap623Applies = true ∧ vsEr.excluded = false := by
  have hNotLt : ¬ entered.toKey < commencementCutoff.toKey := by omega
  simp [routeSection3, isValidOfcDate, hNotLt]

theorem s3_2_h_ofc_date_cutoff
    (entered : YMD)
    (tk : Option TermKind)
    (tgt : Option EnforcementTarget)
    (expr purp reb barred cons existed : Bool)
    (idBy : IdentifiedBy) :
    let s3 := routeSection3 entered .ofcInstrumentCap571S112l tk tgt
    (entered.toKey < ofcS32hCutoff.toKey →
      isValidOfcDate entered .ofcInstrumentCap571S112l = false ∧
      s3.cap623Applies = false ∧
      s3.excluded = false ∧
      evalFullPermitted entered .ofcInstrumentCap571S112l tk tgt expr purp idBy reb barred cons existed = false) ∧
    (entered.toKey ≥ ofcS32hCutoff.toKey →
      isValidOfcDate entered .ofcInstrumentCap571S112l = true ∧
      s3.cap623Applies = false ∧
      s3.excluded = true ∧
      s3.ofcInForce = true ∧
      evalFullPermitted entered .ofcInstrumentCap571S112l tk tgt expr purp idBy reb barred cons existed = false) := by
  refine ⟨?_, ?_⟩
  · intro hPreOfc
    have hNotGe : ¬ entered.toKey ≥ ofcS32hCutoff.toKey := by omega
    simp [routeSection3, isValidOfcDate, evalFullPermitted, hNotGe]
  · intro hOfc
    have hCut : commencementCutoff.toKey < ofcS32hCutoff.toKey := by decide
    have hNotLt : ¬ entered.toKey < commencementCutoff.toKey := by omega
    simp [routeSection3, isValidOfcDate, evalFullPermitted, hOfc, hNotLt]

theorem s4_3_rebuttal_cannot_block_express_limb_a
    (c : ContractClass)
    (ofcInForce : Bool)
    (cite : String)
    (purp : Bool)
    (idBy : IdentifiedBy)
    (barred cons existed : Bool) :
    let rFalse := evalSection4 c ofcInForce cite true purp idBy false barred cons existed
    let rTrue := evalSection4 c ofcInForce cite true purp idBy true barred cons existed
    rFalse.permitted = rTrue.permitted ∧
    rFalse.basis = rTrue.basis ∧
    rFalse.denialReason = rTrue.denialReason := by
  cases idBy <;> cases barred <;> simp [evalSection4]

theorem s4_5_s4_6_consideration_and_existence_immaterial
    (c : ContractClass)
    (ofcInForce : Bool)
    (cite : String)
    (expr purp reb barred : Bool)
    (idBy : IdentifiedBy)
    (c1 c2 e1 e2 : Bool) :
    let r1 := evalSection4 c ofcInForce cite expr purp idBy reb barred c1 e1
    let r2 := evalSection4 c ofcInForce cite expr purp idBy reb barred c2 e2
    r1 = r2 := by
  simp [evalSection4]

theorem s4_2_unidentified_always_denied
    (c : ContractClass)
    (ofcInForce : Bool)
    (cite : String)
    (expr purp reb barred cons existed : Bool) :
    (evalSection4 c ofcInForce cite expr purp .notIdentified reb barred cons existed).permitted = false := by
  cases expr <;> cases purp <;> cases reb <;> cases barred <;> simp [evalSection4]

theorem s4_4_other_term_bar_always_denied
    (c : ContractClass)
    (ofcInForce : Bool)
    (cite : String)
    (expr purp reb cons existed : Bool)
    (idBy : IdentifiedBy) :
    (evalSection4 c ofcInForce cite expr purp idBy reb true cons existed).permitted = false := by
  cases expr <;> cases purp <;> cases reb <;> cases idBy <;> simp [evalSection4]

/-! ## Strict CLI Input Parsing (No Whitespace, No Leading Zeros) -/

private def isAsciiDigit (c : Char) : Bool :=
  c.val.toNat ≥ 48 && c.val.toNat ≤ 57

private def allAsciiDigits (s : String) : Bool :=
  !s.isEmpty && s.toList.all isAsciiDigit

private def parseISOStrict (s : String) : Option YMD :=
  if s.length != 10 then none
  else
    match s.splitOn "-" with
    | [yStr, mStr, dStr] =>
      if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
         allAsciiDigits yStr && allAsciiDigits mStr && allAsciiDigits dStr then
        match String.toNat? yStr, String.toNat? mStr, String.toNat? dStr with
        | some y, some m, some d =>
          let maxDay := daysInMonth y m
          if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
            some { year := y, month := m, day := d }
          else none
        | _, _, _ => none
      else none
    | _ => none

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"{field} must be 'true' or 'false'"

/-! ## Deterministic JSON Rendering -/

private def jOptStr (o : Option String) : String :=
  match o with
  | some s => jStr s
  | none => "null"

private def jOptBool (o : Option Bool) : String :=
  match o with
  | some b => jBool b
  | none => "null"

private structure Receipt where
  mode : Mode
  regimeApplied : String
  enteredDate : YMD
  contractClass : ContractClass
  termKind : Option TermKind
  enforcementTarget : Option EnforcementTarget
  statutoryCitation : String
  cap623Applies : Bool
  statutoryExclusionApplies : Bool
  s33CarveoutApplied : Bool
  ofcS32hInForce : Bool
  s41aSatisfied : Option Bool := none
  s41bSatisfied : Option Bool := none
  s42Identified : Option Bool := none
  s43RebuttalApplied : Option Bool := none
  s44Barred : Option Bool := none
  considerationRequired : Option Bool := none
  existenceAtFormationRequired : Option Bool := none
  thirdPartyGaveConsideration : Option Bool := none
  thirdPartyExistedAtFormation : Option Bool := none
  enforcementPermitted : Option Bool := none
  enforcementBasis : Option String := none
  denialReason : Option String := none
  remedyParityS5 : Option Bool := none

private def renderReceiptJson (r : Receipt) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr tprRuleId),
    ("verification_tier", jStr tprVerificationTier),
    ("regime_applied", jStr r.regimeApplied),
    ("mode", jStr r.mode.toSlug),
    ("contract_entered_date", jStr r.enteredDate.toISO),
    ("contract_class", jStr r.contractClass.toSlug),
    ("term_kind", jOptStr (r.termKind.map TermKind.toSlug)),
    ("enforcement_target", jOptStr (r.enforcementTarget.map EnforcementTarget.toSlug)),
    ("statutory_citation", jStr r.statutoryCitation),
    ("cap623_applies", jBool r.cap623Applies),
    ("statutory_exclusion_applies", jBool r.statutoryExclusionApplies),
    ("s3_3_carveout_applied", jBool r.s33CarveoutApplied),
    ("ofc_s3_2_h_in_force", jBool r.ofcS32hInForce),
    ("s4_1_a_satisfied", jOptBool r.s41aSatisfied),
    ("s4_1_b_satisfied", jOptBool r.s41bSatisfied),
    ("s4_2_identified", jOptBool r.s42Identified),
    ("s4_3_rebuttal_applied", jOptBool r.s43RebuttalApplied),
    ("s4_4_barred", jOptBool r.s44Barred),
    ("consideration_required", jOptBool r.considerationRequired),
    ("existence_at_formation_required", jOptBool r.existenceAtFormationRequired),
    ("third_party_gave_consideration", jOptBool r.thirdPartyGaveConsideration),
    ("third_party_existed_at_formation", jOptBool r.thirdPartyExistedAtFormation),
    ("enforcement_permitted", jOptBool r.enforcementPermitted),
    ("enforcement_basis", jOptStr r.enforcementBasis),
    ("denial_reason", jOptStr r.denialReason),
    ("remedy_parity_s5", jOptBool r.remedyParityS5),
    ("lean_theorems", jArr (tprLeanTheorems.map jStr))
  ]

/-! ## CLI Entrypoint (12 positional args after subcommand) -/

def runTprCli (args : List String) : IO UInt32 := do
  if h12 : args.length = 12 then
    let arr := args.toArray
    have hArr : arr.size = 12 := by simp [arr, h12]
    let modeStr := arr[0]'(by omega)
    let enteredStr := arr[1]'(by omega)
    let classStr := arr[2]'(by omega)
    let termKindStr := arr[3]'(by omega)
    let targetStr := arr[4]'(by omega)
    let exprStr := arr[5]'(by omega)
    let purpStr := arr[6]'(by omega)
    let idByStr := arr[7]'(by omega)
    let rebStr := arr[8]'(by omega)
    let barredStr := arr[9]'(by omega)
    let consStr := arr[10]'(by omega)
    let existedStr := arr[11]'(by omega)
    let res : Except String String := do
      let mode ← match parseMode modeStr with
        | some m => .ok m
        | none => .error s!"Invalid mode: {modeStr}"
      let entered ← match parseISOStrict enteredStr with
        | some d => .ok d
        | none => .error s!"contract_entered_date must be a valid canonical YYYY-MM-DD date"
      let c ← match parseContractClass classStr with
        | some cc => .ok cc
        | none => .error s!"Invalid contract_class: {classStr}"
      let tgt : Option EnforcementTarget ←
        match c with
        | .employmentContract =>
          match parseEnforcementTarget targetStr with
          | some t => .ok (some t)
          | none => .error s!"enforcement_target is required for employment_contract: {targetStr}"
        | _ =>
          if targetStr != "" then
            .error "enforcement_target is only valid for employment_contract"
          else .ok none
      let tk : Option TermKind ←
        if mode == .enforceabilityEval || c == .seaCarriageCap440 || termKindStr != "" then
          match parseTermKind termKindStr with
          | some t => .ok (some t)
          | none => .error s!"Invalid or missing term_kind: {termKindStr}"
        else .ok none
      if !isValidOfcDate entered c then
        .error s!"contract_entered_date must be >= {ofcS32hCutoff.toISO} (Cap. 571 Pt. IVA s. 112L OFC & Cap. 623 s. 3(2)(h) commenced simultaneously via L.N. 96 of 2018)"
      let s3 := routeSection3 entered c tk tgt
      match mode with
      | .exclusionScheduleCheck =>
        for (name, val) in [
          ("expressly_allows_enforcement", exprStr),
          ("purports_to_confer_benefit", purpStr),
          ("third_party_identified_by", idByStr),
          ("intent_rebutted_by_construction", rebStr),
          ("barred_by_other_term", barredStr),
          ("third_party_gave_consideration", consStr),
          ("third_party_existed_at_formation", existedStr)
        ] do
          if val != "" then
            .error s!"Unexpected cross-mode field: {name}"
        .ok (renderReceiptJson {
          mode := mode
          regimeApplied := s3.regimeApplied
          enteredDate := entered
          contractClass := c
          termKind := tk
          enforcementTarget := tgt
          statutoryCitation := s3.citation
          cap623Applies := s3.cap623Applies
          statutoryExclusionApplies := s3.excluded
          s33CarveoutApplied := s3.s33Carveout
          ofcS32hInForce := s3.ofcInForce
          denialReason := s3.denialReason
        })
      | .enforceabilityEval =>
        let expr ← parseBoolStrict "expressly_allows_enforcement" exprStr
        let purp ← parseBoolStrict "purports_to_confer_benefit" purpStr
        let idBy ← match parseIdentifiedBy idByStr with
          | some i => .ok i
          | none => .error s!"Invalid third_party_identified_by: {idByStr}"
        let reb ← parseBoolStrict "intent_rebutted_by_construction" rebStr
        let barred ← parseBoolStrict "barred_by_other_term" barredStr
        let cons ← parseBoolStrict "third_party_gave_consideration" consStr
        let existed ← parseBoolStrict "third_party_existed_at_formation" existedStr
        if !s3.cap623Applies then
          .ok (renderReceiptJson {
            mode := mode
            regimeApplied := s3.regimeApplied
            enteredDate := entered
            contractClass := c
            termKind := tk
            enforcementTarget := tgt
            statutoryCitation := s3.citation
            cap623Applies := false
            statutoryExclusionApplies := s3.excluded
            s33CarveoutApplied := s3.s33Carveout
            ofcS32hInForce := s3.ofcInForce
            thirdPartyGaveConsideration := some cons
            thirdPartyExistedAtFormation := some existed
            enforcementPermitted := some false
            denialReason := s3.denialReason
            remedyParityS5 := some false
          })
        else
          let s4 := evalSection4 c s3.ofcInForce s3.citation expr purp idBy reb barred cons existed
          .ok (renderReceiptJson {
            mode := mode
            regimeApplied := s3.regimeApplied
            enteredDate := entered
            contractClass := c
            termKind := tk
            enforcementTarget := tgt
            statutoryCitation := s4.citation
            cap623Applies := true
            statutoryExclusionApplies := false
            s33CarveoutApplied := s3.s33Carveout
            ofcS32hInForce := s3.ofcInForce
            s41aSatisfied := some s4.s41aSatisfied
            s41bSatisfied := some s4.s41bSatisfied
            s42Identified := some s4.s42Identified
            s43RebuttalApplied := some s4.s43RebuttalApplied
            s44Barred := some s4.s44Barred
            considerationRequired := some false
            existenceAtFormationRequired := some false
            thirdPartyGaveConsideration := some cons
            thirdPartyExistedAtFormation := some existed
            enforcementPermitted := some s4.permitted
            enforcementBasis := s4.basis
            denialReason := s4.denialReason
            remedyParityS5 := some s4.permitted
          })
    match res with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  else
    IO.eprintln "Usage: hk-rules cap623-third-party-rights <12 positional args>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap623-third-party-rights", runTprCli)
]

end HKRules.Rules.Cap623.ContractsThirdPartyRights
