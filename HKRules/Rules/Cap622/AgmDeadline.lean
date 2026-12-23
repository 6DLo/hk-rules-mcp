/-
  HKRules.Rules.Cap622.AgmDeadline
  Companies Ordinance (Cap. 622) ss. 5, 431, 610, 611, 612, 613 & 662
  Annual General Meeting (AGM) and financial-statement laying/circulation deadline rules:
  - Prescribed period after accounting reference period (ARP) end (s.610(1) & (4)):
    * 6 months for public companies and private companies that are subsidiaries of a public company
    * 9 months for standalone private companies and companies limited by guarantee
  - First ARP exceeding 12 months max-rule (s.610(2)):
    * max(first incorporation anniversary + prescribedMonths, ARP end + 3 months)
  - AGM exemptions vs. s.431 financial-statement circulation cutoff:
    * Dormant private company (ss. 5 & 611): AGM waived and on-time unconditionally
    * Single-member (s.612(2)(a)) or s.613 written dispensation resolution (s.612(2)(b)):
      AGM waived, but s.431 circulation deadline (`agmStatutoryDueDate`) still applies
  - Minimum 21-day AGM notice period (s.571(1)(a)) and coupled Form NAR1 return date (s.662)
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap622.AgmDeadline

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Statutory minimum notice period (in days) to call an AGM under Cap. 622 s.571(1)(a). -/
def agmMinimumNoticeDays : Nat := 21

/-- Calendar validity predicate for a Gregorian `YMD` triple. -/
def ValidYMD (d : YMD) : Prop :=
  1 ≤ d.month ∧ d.month ≤ 12 ∧ 1 ≤ d.day ∧ d.day ≤ daysInMonth d.year d.month

/--
  Add `months` calendar months to `d` with Gregorian month-end clamping
  (mirroring `_add_calendar_months_clamped` in `hk_rules_mcp/engine.py`).
-/
def addCalendarMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let month0 := (d.month - 1) + months
  let year := d.year + month0 / 12
  let month := month0 % 12 + 1
  let maxDay := daysInMonth year month
  { year := year, month := month, day := Nat.min d.day maxDay }

/-- Company classification under Cap. 622 ss. 7-12 & s.610. -/
inductive CompanyCategory where
  | «private»
  | «public»
  | guarantee
  deriving Repr, DecidableEq

abbrev CompanyCategory.privateCo : CompanyCategory := .«private»
abbrev CompanyCategory.publicCo : CompanyCategory := .«public»
abbrev CompanyCategory.guaranteeCo : CompanyCategory := .guarantee

def CompanyCategory.toSlug : CompanyCategory → String
  | .«private» => "private"
  | .«public» => "public"
  | .guarantee => "guarantee"

def parseCompanyCategory (s : String) : Option CompanyCategory :=
  match s.trimAscii.toString with
  | "private" => some .«private»
  | "public" => some .«public»
  | "guarantee" => some .guarantee
  | _ => none

/--
  Prescribed period in months under Cap. 622 s.610(1) & (4):
  6 months for public companies and private subsidiaries of public companies;
  9 months for standalone private companies and companies limited by guarantee.
-/
def prescribedMonths (cat : CompanyCategory) (isSubsidiaryOfPublicCompany : Bool) : Nat :=
  match cat with
  | .«public» => 6
  | .«private» => if isSubsidiaryOfPublicCompany then 6 else 9
  | .guarantee => 9

/-- Structured input for Cap. 622 s.610 / s.431 AGM and financial-statement laying evaluation. -/
structure AgmInput where
  companyCategory : CompanyCategory
  accountingReferenceEndDate : YMD
  proposedAgmOrCirculationDate : YMD
  isSubsidiaryOfPublicCompany : Bool := false
  isFirstAccountingPeriod : Bool := false
  incorporationDate : Option YMD := none
  isSingleMember : Bool := false
  hasS613DispensationResolution : Bool := false
  isDormant : Bool := false
  deriving Repr, DecidableEq

/-- Structured result mirroring `eval_cap622_agm` in `hk_rules_mcp/engine.py`. -/
structure AgmResult where
  prescribedMonths : Nat
  firstArpOver12m : Bool
  agmRequired : Bool
  agmExemptionReason : Option String
  agmStatutoryDueDate : YMD
  isOnTime : Bool
  minimumNoticeDays : Nat := agmMinimumNoticeDays
  coupledNar1ReturnDate : Option YMD
  regimeApplied : String
  staleWeightWarning : Option String
  deriving Repr, DecidableEq

/-- Validate domain invariants matching `eval_cap622_agm` in `hk_rules_mcp/engine.py`. -/
def validateAgmInput (inp : AgmInput) : Except String Unit := do
  if inp.isDormant && inp.companyCategory != .«private» then
    .error "Only private companies qualify for dormant status under Cap. 622 s.5."
  match inp.incorporationDate with
  | some incDt =>
    if inp.accountingReferenceEndDate.toKey < incDt.toKey then
      .error "incorporation_date cannot be after accounting_reference_end_date."
    else
      pure ()
  | none =>
    if inp.isFirstAccountingPeriod then
      .error "incorporation_date is required when is_first_accounting_period is True."
    else
      pure ()

/--
  Pure kernel evaluator for Cap. 622 s.610 AGM & s.431 financial-statement laying deadlines,
  mirroring `eval_cap622_agm` in `hk_rules_mcp/engine.py`.
-/
def evalCap622Agm (inp : AgmInput) : AgmResult :=
  let pMonths := prescribedMonths inp.companyCategory inp.isSubsidiaryOfPublicCompany
  let arpDt := inp.accountingReferenceEndDate
  let propDt := inp.proposedAgmOrCirculationDate
  let (firstArpOver12m, dueDt) :=
    match inp.isFirstAccountingPeriod, inp.incorporationDate with
    | true, some incDt =>
      let firstAnniv := addCalendarMonthsClamped incDt 12
      if YMD.le firstAnniv arpDt then
        let optAnniv := addCalendarMonthsClamped firstAnniv pMonths
        let opt3m := addCalendarMonthsClamped arpDt 3
        let maxDue := if YMD.le opt3m optAnniv then optAnniv else opt3m
        (true, maxDue)
      else
        (false, addCalendarMonthsClamped arpDt pMonths)
    | _, _ =>
      (false, addCalendarMonthsClamped arpDt pMonths)
  let isPrivateDormant := inp.isDormant && (inp.companyCategory == .«private»)
  let (agmReq, exReason, onTime) :=
    if isPrivateDormant then
      (false, some "dormant_company_s611", true)
    else if inp.isSingleMember then
      (false, some "single_member_company_s612(2)(a)", YMD.le propDt dueDt)
    else if inp.hasS613DispensationResolution then
      (false, some "written_dispensation_resolution_s612(2)(b)_s613", YMD.le propDt dueDt)
    else
      (true, none, YMD.le propDt dueDt)
  let coupledNar1 :=
    match inp.companyCategory with
    | .«public» => some (addCalendarMonthsClamped arpDt 6)
    | .guarantee => some (addCalendarMonthsClamped arpDt 9)
    | .«private» =>
      match inp.incorporationDate with
      | some incDt =>
        let yrSpan := Nat.max 1 (arpDt.year - incDt.year)
        some (addCalendarMonthsClamped incDt (yrSpan * 12))
      | none => none
  let ruleSuffix :=
    if firstArpOver12m then "first ARP >12m s.610(2) max-rule" else "from ARP end"
  let regime :=
    s!"Cap. 622 s.610 & s.431 AGM / Financial-Statement Laying Deadline ({pMonths}m {ruleSuffix})"
  let warning :=
    if inp.companyCategory == .«private» && inp.isSubsidiaryOfPublicCompany then
      some
        ("Cap. 622 s.610(1)(b) & (4) shortens the AGM deadline of a private company that was a " ++
          "subsidiary of a public company during the financial year from 9 months to 6 months.")
    else if firstArpOver12m then
      some
        (s!"Cap. 622 s.610(2) first-ARP >12m deadline is max(first incorporation anniversary + " ++
          s!"{pMonths}m, ARP end + 3m), not ARP end + {pMonths}m.")
    else
      none
  {
    prescribedMonths := pMonths
    firstArpOver12m := firstArpOver12m
    agmRequired := agmReq
    agmExemptionReason := exReason
    agmStatutoryDueDate := dueDt
    isOnTime := onTime
    minimumNoticeDays := agmMinimumNoticeDays
    coupledNar1ReturnDate := coupledNar1
    regimeApplied := regime
    staleWeightWarning := warning
  }

private theorem daysInMonth_ge_28 (y m : Nat) (hm1 : 1 ≤ m) (hm2 : m ≤ 12) :
    28 ≤ daysInMonth y m := by
  have hm :
      m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
      m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by
    omega
  rcases hm with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
  · simp [daysInMonth]
  · cases h : isLeapYear y <;> simp [daysInMonth, h]
  · simp [daysInMonth]
  · simp [daysInMonth]
  · simp [daysInMonth]
  · simp [daysInMonth]
  · simp [daysInMonth]
  · simp [daysInMonth]
  · simp [daysInMonth]
  · simp [daysInMonth]
  · simp [daysInMonth]
  · simp [daysInMonth]

private theorem daysInMonth_le_31 (y m : Nat) : daysInMonth y m ≤ 31 := by
  unfold daysInMonth
  split <;> first | omega | (cases isLeapYear y <;> simp)

private theorem addCalendarMonthsClamped_preserves_valid (d : YMD) (months : Nat)
    (hd : ValidYMD d) :
    ValidYMD (addCalendarMonthsClamped d months) := by
  rcases hd with ⟨_, _, hd1, _⟩
  unfold ValidYMD addCalendarMonthsClamped
  dsimp
  have hm1 : 1 ≤ ((d.month - 1) + months) % 12 + 1 := by omega
  have hm2 : ((d.month - 1) + months) % 12 + 1 ≤ 12 := by omega
  have h28 :
      28 ≤ daysInMonth (d.year + ((d.month - 1) + months) / 12)
        (((d.month - 1) + months) % 12 + 1) :=
    daysInMonth_ge_28 _ _ hm1 hm2
  refine ⟨hm1, hm2, ?_, ?_⟩
  · simp only [Nat.min_def]
    split <;> omega
  · simp only [Nat.min_def]
    split <;> omega

private theorem addCalendarMonthsClamped_strict_mono_months
    (d : YMD) (hd : ValidYMD d) (m1 m2 : Nat) (hlt : m1 < m2) :
    (addCalendarMonthsClamped d m1).toKey < (addCalendarMonthsClamped d m2).toKey := by
  have hv1 := addCalendarMonthsClamped_preserves_valid d m1 hd
  have hv2 := addCalendarMonthsClamped_preserves_valid d m2 hd
  rcases hv1 with ⟨_, _, hday1_lo, hday1_hi⟩
  rcases hv2 with ⟨_, _, hday2_lo, _⟩
  have hmax1 : daysInMonth (addCalendarMonthsClamped d m1).year (addCalendarMonthsClamped d m1).month ≤ 31 :=
    daysInMonth_le_31 _ _
  have hday1_31 : (addCalendarMonthsClamped d m1).day ≤ 31 := Nat.le_trans hday1_hi hmax1
  unfold YMD.toKey
  have hy1 : (addCalendarMonthsClamped d m1).year = d.year + ((d.month - 1) + m1) / 12 := rfl
  have hmo1 : (addCalendarMonthsClamped d m1).month = ((d.month - 1) + m1) % 12 + 1 := rfl
  have hy2 : (addCalendarMonthsClamped d m2).year = d.year + ((d.month - 1) + m2) / 12 := rfl
  have hmo2 : (addCalendarMonthsClamped d m2).month = ((d.month - 1) + m2) % 12 + 1 := rfl
  rw [hy1, hmo1, hy2, hmo2]
  omega

/--
  1. Gregorian validity preservation and leap/non-leap/30-day clamping verification:
  For every calendar-valid Gregorian `YMD` and any `months : Nat`, `addCalendarMonthsClamped`
  produces a calendar-valid Gregorian `YMD`, and satisfies exact month-end clamping across
  non-leap February (`2025-05-31 + 9m = 2026-02-28`), leap February (`2027-05-31 + 9m = 2028-02-29`),
  and 30-day September (`2025-12-31 + 9m = 2026-09-30`).
-/
theorem addCalendarMonthsClamped_valid_gregorian_date (d : YMD) (months : Nat)
    (hd : ValidYMD d) :
    ValidYMD (addCalendarMonthsClamped d months) ∧
      addCalendarMonthsClamped { year := 2025, month := 5, day := 31 } 9 =
        { year := 2026, month := 2, day := 28 } ∧
      addCalendarMonthsClamped { year := 2027, month := 5, day := 31 } 9 =
        { year := 2028, month := 2, day := 29 } ∧
      addCalendarMonthsClamped { year := 2025, month := 12, day := 31 } 9 =
        { year := 2026, month := 9, day := 30 } := by
  exact ⟨addCalendarMonthsClamped_preserves_valid d months hd, rfl, rfl, rfl⟩

/--
  2. Public-company subsidiary shortening trap (Cap. 622 s.610(1)(b) & (4)):
  For a private company on a non-first accounting reference period with a valid `arpEndDate`,
  setting `isSubsidiaryOfPublicCompany = true` lowers `prescribedMonths` from `9` to `6` and
  makes the statutory AGM / laying due date strictly earlier (`due6.toKey < due9.toKey`).
-/
theorem public_subsidiary_shortens_private_agm_to_6m
    (inp : AgmInput)
    (hCat : inp.companyCategory = .«private»)
    (hNotFirst : inp.isFirstAccountingPeriod = false)
    (hStandalone : inp.isSubsidiaryOfPublicCompany = false)
    (hValid : ValidYMD inp.accountingReferenceEndDate) :
    let r9 := evalCap622Agm inp
    let r6 := evalCap622Agm { inp with isSubsidiaryOfPublicCompany := true }
    r9.prescribedMonths = 9 ∧
      r6.prescribedMonths = 6 ∧
      r6.agmStatutoryDueDate.toKey < r9.agmStatutoryDueDate.toKey := by
  dsimp
  have hm9 : (evalCap622Agm inp).prescribedMonths = 9 := by
    simp [evalCap622Agm, prescribedMonths, hCat, hStandalone]
  have hm6 : (evalCap622Agm { inp with isSubsidiaryOfPublicCompany := true }).prescribedMonths = 6 := by
    simp [evalCap622Agm, prescribedMonths, hCat]
  have hdue9 :
      (evalCap622Agm inp).agmStatutoryDueDate =
        addCalendarMonthsClamped inp.accountingReferenceEndDate 9 := by
    simp [evalCap622Agm, prescribedMonths, hCat, hNotFirst, hStandalone]
  have hdue6 :
      (evalCap622Agm { inp with isSubsidiaryOfPublicCompany := true }).agmStatutoryDueDate =
        addCalendarMonthsClamped inp.accountingReferenceEndDate 6 := by
    simp [evalCap622Agm, prescribedMonths, hCat, hNotFirst]
  refine ⟨hm9, hm6, ?_⟩
  rw [hdue6, hdue9]
  exact addCalendarMonthsClamped_strict_mono_months inp.accountingReferenceEndDate hValid 6 9 (by omega)

/--
  3. First accounting reference period exceeding 12 months max-rule (Cap. 622 s.610(2)):
  Whenever `isFirstAccountingPeriod = true` and `arpEndDate` is on or after the first
  incorporation anniversary (`YMD.le (addCalendarMonthsClamped incDate 12) arpEndDate = true`),
  the statutory due date simultaneously dominates both `firstAnniv + prescribedMonths` and
  `arpEndDate + 3 months`.
-/
theorem first_arp_over_12m_s610_2_max_lower_bounds
    (inp : AgmInput) (incDate : YMD)
    (hFirst : inp.isFirstAccountingPeriod = true)
    (hInc : inp.incorporationDate = some incDate)
    (hOver12m : YMD.le (addCalendarMonthsClamped incDate 12) inp.accountingReferenceEndDate = true) :
    let r := evalCap622Agm inp
    r.firstArpOver12m = true ∧
      (addCalendarMonthsClamped (addCalendarMonthsClamped incDate 12) r.prescribedMonths).toKey ≤
        r.agmStatutoryDueDate.toKey ∧
      (addCalendarMonthsClamped inp.accountingReferenceEndDate 3).toKey ≤
        r.agmStatutoryDueDate.toKey := by
  dsimp
  unfold evalCap622Agm
  rw [hFirst, hInc]
  dsimp
  rw [hOver12m]
  dsimp
  refine ⟨rfl, ?_, ?_⟩
  · unfold YMD.le
    split
    · exact Nat.le_refl _
    · rename_i hNotLe
      simp only [decide_eq_true_eq] at hNotLe
      omega
  · unfold YMD.le
    split
    · rename_i hLe
      simp only [decide_eq_true_eq] at hLe
      exact hLe
    · exact Nat.le_refl _

/--
  4. Cap. 622 ss. 611-613 AGM waiver vs. s.431 financial-statement laying cutoff:
  Non-dormant single-member (s.612(2)(a)) and s.613 written-dispensation (s.612(2)(b))
  companies waive the physical AGM (`agmRequired = false`) while strictly preserving the
  s.431 laying/circulation cutoff (`isOnTime = YMD.le proposedDate agmStatutoryDueDate`),
  whereas dormant private companies (ss. 5 & 611) satisfy `agmRequired = false ∧ isOnTime = true`
  unconditionally.
-/
theorem s612_s613_waives_agm_but_preserves_s431_laying_cutoff
    (inp : AgmInput) :
    ((inp.isDormant = false ∧
        (inp.isSingleMember = true ∨ inp.hasS613DispensationResolution = true)) →
      (evalCap622Agm inp).agmRequired = false ∧
        (evalCap622Agm inp).isOnTime =
          YMD.le inp.proposedAgmOrCirculationDate (evalCap622Agm inp).agmStatutoryDueDate) ∧
    ((inp.companyCategory = .«private» ∧ inp.isDormant = true) →
      (evalCap622Agm inp).agmRequired = false ∧
        (evalCap622Agm inp).isOnTime = true) := by
  constructor
  · rintro ⟨hNotDormant, hSingle | hS613⟩
    · unfold evalCap622Agm
      dsimp
      simp [hNotDormant, hSingle]
    · unfold evalCap622Agm
      dsimp
      cases inp.isSingleMember
      · simp [hNotDormant, hS613]
      · simp [hNotDormant]
  · rintro ⟨hPriv, hDormant⟩
    unfold evalCap622Agm
    dsimp
    simp [hPriv, hDormant]

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def parseNatField (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseIsoField (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

/-- Canonical exported theorem list for Proof-Carrying Receipt output. -/
def agmLeanTheorems : List String := [
  "HKRules.Rules.Cap622.AgmDeadline.addCalendarMonthsClamped_valid_gregorian_date",
  "HKRules.Rules.Cap622.AgmDeadline.public_subsidiary_shortens_private_agm_to_6m",
  "HKRules.Rules.Cap622.AgmDeadline.first_arp_over_12m_s610_2_max_lower_bounds",
  "HKRules.Rules.Cap622.AgmDeadline.s612_s613_waives_agm_but_preserves_s431_laying_cutoff"
]

/--
  CLI entrypoint matching:
  `hk-rules agm <company_category> <arp_end_iso> <proposed_iso> <inc_iso_or_none> <flags_mask>`
  where `flags_mask` bits `0..4` encode:
  - bit 0 (`1`): `is_subsidiary_of_public_company`
  - bit 1 (`2`): `is_first_accounting_period`
  - bit 2 (`4`): `is_single_member`
  - bit 3 (`8`): `has_s613_dispensation_resolution`
  - bit 4 (`16`): `is_dormant`
-/
def evalAgmCli (catStr arpIso propIso incStr flagsStr : String) : Except String String := do
  let cat ←
    match parseCompanyCategory catStr with
    | some c => .ok c
    | none => .error s!"Unsupported company_category: {catStr}"
  let flags ← parseNatField "flags_mask" flagsStr
  if flags > 31 then
    .error s!"flags_mask out of range (expected 0..31): {flags}"
  let isSubPub := (flags &&& 1) != 0
  let isFirstArp := (flags &&& 2) != 0
  let isSingle := (flags &&& 4) != 0
  let hasS613 := (flags &&& 8) != 0
  let isDormant := (flags &&& 16) != 0
  if isDormant && cat != .«private» then
    .error "Only private companies qualify for dormant status under Cap. 622 s.5."
  let arpDt ← parseIsoField "accounting_reference_end_date" arpIso
  let propDt ← parseIsoField "proposed_agm_or_circulation_date" propIso
  let incTrim := incStr.trimAscii.toString
  let incOpt ←
    if incTrim.isEmpty || incTrim == "none" || incTrim == "None" || incTrim == "null" || incTrim == "-" then
      .ok none
    else
      (parseIsoField "incorporation_date" incTrim).map some
  let inp : AgmInput := {
    companyCategory := cat
    accountingReferenceEndDate := arpDt
    proposedAgmOrCirculationDate := propDt
    isSubsidiaryOfPublicCompany := isSubPub
    isFirstAccountingPeriod := isFirstArp
    incorporationDate := incOpt
    isSingleMember := isSingle
    hasS613DispensationResolution := hasS613
    isDormant := isDormant
  }
  validateAgmInput inp
  let r := evalCap622Agm inp
  let baseFields : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr "cap622.s610.agm_deadline"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr (agmLeanTheorems.map jStr)),
    ("regime_applied", jStr r.regimeApplied),
    ("company_category", jStr cat.toSlug),
    ("is_subsidiary_of_public_company", jBool isSubPub),
    ("accounting_reference_end_date", jStr arpDt.toISO),
    ("proposed_agm_or_circulation_date", jStr propDt.toISO),
    ("prescribed_months", jNat r.prescribedMonths),
    ("agm_required", jBool r.agmRequired),
    ("agm_exemption_reason", jOptStr r.agmExemptionReason),
    ("agm_statutory_due_date", jStr r.agmStatutoryDueDate.toISO),
    ("is_on_time", jBool r.isOnTime),
    ("minimum_notice_days", jNat r.minimumNoticeDays),
    ("coupled_nar1_return_date", jOptStr (r.coupledNar1ReturnDate.map YMD.toISO))
  ]
  let allFields :=
    match r.staleWeightWarning with
    | some w => baseFields ++ [("stale_weight_warning", jStr w)]
    | none => baseFields
  .ok (jObj allFields)

end HKRules.Rules.Cap622.AgmDeadline
