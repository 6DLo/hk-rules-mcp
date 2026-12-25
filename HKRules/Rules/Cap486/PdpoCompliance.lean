/-
  HKRules.Rules.Cap486.PdpoCompliance
  Clean-room formalization of Hong Kong Personal Data (Privacy) Ordinance (Cap. 486):
  - Data access requests (ss. 19-21, 27, 64A) with Cap. 1 s. 71(1) rollover
  - Data access & correction fees (s. 28)
  - Direct marketing consent, exemptions & penalties (Part 6A, Divs. 2-3)
  - Doxxing offences (s. 64(1), (3A), (3C); Ord. No. 32 of 2021, effective 2021-10-08)
  - Cessation notices (ss. 66M-66O) & enforcement notices (ss. 50-50A)
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap486.PdpoCompliance

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover

/-! ## Statutory Constants -/

def lawFrom : YMD := { year := 2021, month := 10, day := 8 }
def lastDate : YMD := { year := 2099, month := 12, day := 31 }

def maxCents : Nat := 100000000000
def maxDays : Nat := 36500
def maxWeatherDates : Nat := 30
def rolloverFuel : Nat := 366

def accessRequestDays : Nat := 40
def oralConsentConfirmationDays : Nat := 14
def appealDays : Nat := 14
def accessBreachMaxFineCents : Cents := 1000000

def marketingStandardMaxFineCents : Cents := 50000000
def marketingStandardMaxYears : Nat := 3
def marketingForGainMaxFineCents : Cents := 100000000
def marketingForGainMaxYears : Nat := 5

def doxxing64_1MaxFineCents : Cents := 100000000
def doxxing64_1MaxYears : Nat := 5
def doxxing64_3aMaxFineCents : Cents := 10000000
def doxxing64_3aMaxYears : Nat := 2
def doxxing64_3cMaxFineCents : Cents := 100000000
def doxxing64_3cMaxYears : Nat := 5

def noticeFirstMaxFineCents : Cents := 5000000
def noticeFirstMaxYears : Nat := 2
def noticeFirstDailyFineCents : Cents := 100000
def noticeLaterMaxFineCents : Cents := 10000000
def noticeLaterMaxYears : Nat := 2
def noticeLaterDailyFineCents : Cents := 200000

def accessRequestLeanTheorems : List String := [
  "HKRules.Rules.Cap486.PdpoCompliance.dar_rollover_non_regressing_and_unblocked",
  "HKRules.Rules.Cap486.PdpoCompliance.dar_on_time_antitone_in_response",
  "HKRules.Rules.Cap486.PdpoCompliance.dar_non_holiday_saturday_does_not_roll",
  "HKRules.Rules.Cap486.PdpoCompliance.dar_refusal_mandatory_vs_discretionary"
]

def accessFeeLeanTheorems : List String := [
  "HKRules.Rules.Cap486.PdpoCompliance.access_fee_cap_and_excess_conservation",
  "HKRules.Rules.Cap486.PdpoCompliance.access_fee_other_form_ceiling"
]

def directMarketingLeanTheorems : List String := [
  "HKRules.Rules.Cap486.PdpoCompliance.dm_for_gain_strictly_dominates_standard_penalty",
  "HKRules.Rules.Cap486.PdpoCompliance.dm_oral_consent_requires_timely_prior_confirmation",
  "HKRules.Rules.Cap486.PdpoCompliance.dm_provide_to_others_rejects_oral_consent",
  "HKRules.Rules.Cap486.PdpoCompliance.dm_exemption_scope_35b_vs_35d_vs_35l7"
]

def doxxingLeanTheorems : List String := [
  "HKRules.Rules.Cap486.PdpoCompliance.doxxing_two_tier_dominance_and_consent_gate"
]

def noticeLeanTheorems : List String := [
  "HKRules.Rules.Cap486.PdpoCompliance.notice_cessation_never_suspended",
  "HKRules.Rules.Cap486.PdpoCompliance.notice_enforcement_suspension_iff",
  "HKRules.Rules.Cap486.PdpoCompliance.notice_later_conviction_penalty_dominates_and_monotone"
]

/-! ## Common Calendar Helpers -/

def computeDeadline? (start : YMD) (days : Nat) (holidays severeWeather : List YMD)
    (fuel : Nat := rolloverFuel) : Option (YMD × YMD) :=
  let holDays := holidays.map toDayNum
  let weathDays := severeWeather.map toDayNum
  let rawDay := toDayNum start + days
  match rolloverDayNum holDays weathDays fuel rawDay with
  | some (effDay, _) => some (fromDayNum rawDay, fromDayNum effDay)
  | none => none

def computeDaysLate (respDay lastDay : YMD) : Nat :=
  let g := toDayNum respDay
  let l := toDayNum lastDay
  if g > l then g - l else 0

/-! ## Mode 1: Data Access Requests (ss. 19-21, 27, 64A) -/

inductive DarResponse where
  | complied
  | toldUnable
  | refused
  deriving Repr, DecidableEq

def DarResponse.toStatus : DarResponse → String
  | .complied => "complied"
  | .toldUnable => "must_still_comply"
  | .refused => "refused"

def parseDarResponse (s : String) : Option DarResponse :=
  match s with
  | "complied" => some .complied
  | "told_unable" => some .toldUnable
  | "refused" => some .refused
  | _ => none

inductive RefusalGround where
  | identityNotShown
  | namesAnotherPerson
  | prohibitedByLaw
  | notWrittenInChineseOrEnglish
  | cannotLocateData
  | repeatedRequest
  | controlledByAnotherDataUser
  | notOnSpecifiedForm
  | entitledByLaw
  | exemption
  | feeUnpaid
  deriving Repr, DecidableEq

def RefusalGround.section : RefusalGround → String
  | .identityNotShown => "20(1)(a)"
  | .namesAnotherPerson => "20(1)(b)"
  | .prohibitedByLaw => "20(1)(c)"
  | .notWrittenInChineseOrEnglish => "20(3)(a)"
  | .cannotLocateData => "20(3)(b)"
  | .repeatedRequest => "20(3)(c)"
  | .controlledByAnotherDataUser => "20(3)(d)"
  | .notOnSpecifiedForm => "20(3)(e)"
  | .entitledByLaw => "20(3)(ea)"
  | .exemption => "20(3)(f)"
  | .feeUnpaid => "20(3)(ea) and 28(5)"

def RefusalGround.isMandatory : RefusalGround → Bool
  | .identityNotShown | .namesAnotherPerson | .prohibitedByLaw => true
  | _ => false

def RefusalGround.dataUserDuty (g : RefusalGround) : String :=
  if g.isMandatory then "must_refuse" else "may_refuse"

def parseRefusalGround (s : String) : Option RefusalGround :=
  match s with
  | "identity_not_shown" => some .identityNotShown
  | "names_another_person" => some .namesAnotherPerson
  | "prohibited_by_law" => some .prohibitedByLaw
  | "not_written_in_chinese_or_english" => some .notWrittenInChineseOrEnglish
  | "cannot_locate_data" => some .cannotLocateData
  | "repeated_request" => some .repeatedRequest
  | "controlled_by_another_data_user" => some .controlledByAnotherDataUser
  | "not_on_specified_form" => some .notOnSpecifiedForm
  | "entitled_by_law" => some .entitledByLaw
  | "exemption" => some .exemption
  | "fee_unpaid" => some .feeUnpaid
  | _ => none

def evalDarOnTime (respDay lastDay : YMD) : Bool :=
  decide (toDayNum respDay ≤ toDayNum lastDay)

theorem dar_rollover_non_regressing_and_unblocked
    (hols weath : List Nat) (fuel : Nat) (received : YMD) (eff steps : Nat)
    (hRoll : rolloverDayNum hols weath fuel (toDayNum received + accessRequestDays) = some (eff, steps)) :
    eff = toDayNum received + accessRequestDays + steps ∧
      toDayNum received + accessRequestDays ≤ eff ∧
      steps ≤ fuel ∧
      isSundayDay eff = false ∧
      hols.contains eff = false ∧
      weath.contains eff = false := by
  have h1 := stamping_rollover_non_regressing_and_bounded hols weath fuel
    (toDayNum received + accessRequestDays) eff steps hRoll
  have h2 := stamping_rollover_lands_on_unblocked_day hols weath fuel
    (toDayNum received + accessRequestDays) eff steps hRoll
  exact ⟨h1.1, h1.2.1, h1.2.2, h2.2.1, h2.2.2.1, h2.2.2.2⟩

theorem dar_on_time_antitone_in_response
    (r₁ r₂ last : YMD)
    (hOrd : toDayNum r₁ ≤ toDayNum r₂) :
    (evalDarOnTime r₂ last = true → evalDarOnTime r₁ last = true) ∧
      computeDaysLate r₁ last ≤ computeDaysLate r₂ last := by
  constructor
  · intro h₂
    unfold evalDarOnTime at h₂ ⊢
    have hLe : toDayNum r₂ ≤ toDayNum last := of_decide_eq_true h₂
    exact decide_eq_true (Nat.le_trans hOrd hLe)
  · unfold computeDaysLate
    dsimp only
    split <;> split <;> omega

theorem dar_non_holiday_saturday_does_not_roll
    (hols weath : List Nat) (fuel z : Nat)
    (hSat : isSaturdayDay z = true)
    (hNotHol : hols.contains z = false)
    (hNotWeath : weath.contains z = false) :
    rolloverDayNum hols weath fuel z = some (z, 0) := by
  have hDow : dayOfWeek z = 6 := Nat.eq_of_beq_eq_true hSat
  have hNotSun : isSundayDay z = false := by
    unfold isSundayDay
    rw [hDow]
    rfl
  have hUnblocked : isBlockedDay hols weath z = false := by
    unfold isBlockedDay
    rw [hNotSun, hNotHol, hNotWeath]
    rfl
  exact stamping_rollover_idempotent_unblocked hols weath fuel z hUnblocked

theorem dar_refusal_mandatory_vs_discretionary (g : RefusalGround) :
    g.isMandatory = true ↔
      (g = .identityNotShown ∨ g = .namesAnotherPerson ∨ g = .prohibitedByLaw) := by
  cases g <;> decide

/-! ## Mode 2: Access & Correction Fees (s. 28) -/

inductive FeeKind where
  | accessCopy
  | furtherCopy
  | refusal
  | correctionRequest
  deriving Repr, DecidableEq

def FeeKind.toSlug : FeeKind → String
  | .accessCopy => "access_copy"
  | .furtherCopy => "further_copy"
  | .refusal => "refusal"
  | .correctionRequest => "correction_request"

def FeeKind.section : FeeKind → String
  | .accessCopy => "28(2)-(5)"
  | .furtherCopy => "28(6)"
  | .refusal => "28(1)"
  | .correctionRequest => "28(1)"

def FeeKind.canCharge : FeeKind → Bool
  | .accessCopy | .furtherCopy => true
  | .refusal | .correctionRequest => false

def parseFeeKind (s : String) : Option FeeKind :=
  match s with
  | "access_copy" => some .accessCopy
  | "further_copy" => some .furtherCopy
  | "refusal" => some .refusal
  | "correction_request" => some .correctionRequest
  | _ => none

structure AccessFeeResult where
  feeCanBeCharged : Bool
  maxFeeCents : Cents
  withinLimit : Bool
  excessCents : Cents
  canWaitForPayment : Bool
  deriving Repr, DecidableEq

def evalAccessFee (kind : FeeKind) (feeCents : Cents) (costCents : Cents)
    (otherFormCents? : Option Cents) : AccessFeeResult :=
  let maxFee :=
    match kind with
    | .accessCopy =>
      match otherFormCents? with
      | some o => Nat.min costCents o
      | none => costCents
    | .furtherCopy => costCents
    | .refusal | .correctionRequest => 0
  let within := decide (feeCents ≤ maxFee)
  {
    feeCanBeCharged := kind.canCharge
    maxFeeCents := maxFee
    withinLimit := within
    excessCents := feeCents - maxFee
    canWaitForPayment := (kind == .accessCopy) && within
  }

theorem access_fee_cap_and_excess_conservation
    (kind : FeeKind) (fee cost : Cents) (other? : Option Cents) :
    let r := evalAccessFee kind fee cost other?
    (r.excessCents = 0 ↔ r.withinLimit = true) ∧
      (fee > r.maxFeeCents → r.maxFeeCents + r.excessCents = fee) ∧
      ((kind = .refusal ∨ kind = .correctionRequest) →
        r.feeCanBeCharged = false ∧ r.maxFeeCents = 0 ∧ r.canWaitForPayment = false) := by
  dsimp only
  have hEx : ∀ m : Nat, (fee - m = 0 ↔ decide (fee ≤ m) = true) ∧ (fee > m → m + (fee - m) = fee) := by
    intro m
    exact ⟨by rw [decide_eq_true_iff]; exact Nat.sub_eq_zero_iff_le,
           fun hGt => Nat.add_sub_of_le (Nat.le_of_lt hGt)⟩
  refine ⟨?_, ?_, ?_⟩
  · unfold evalAccessFee
    exact (hEx _).1
  · unfold evalAccessFee
    exact (hEx _).2
  · intro hNoFee
    rcases hNoFee with rfl | rfl <;> simp [evalAccessFee, FeeKind.canCharge]

theorem access_fee_other_form_ceiling
    (fee cost other : Cents) :
    let r := evalAccessFee .accessCopy fee cost (some other)
    r.maxFeeCents ≤ cost ∧ r.maxFeeCents ≤ other ∧
      (r.canWaitForPayment = true → fee ≤ cost ∧ fee ≤ other) := by
  unfold evalAccessFee
  dsimp only
  refine ⟨Nat.min_le_left cost other, Nat.min_le_right cost other, ?_⟩
  intro hWait
  have hLe : fee ≤ Nat.min cost other := of_decide_eq_true (by simpa using hWait)
  exact ⟨Nat.le_trans hLe (Nat.min_le_left cost other), Nat.le_trans hLe (Nat.min_le_right cost other)⟩

/-! ## Mode 3: Direct Marketing (Part 6A, Divs. 2-3) -/

inductive DmActivity where
  | ownUse
  | provideToOthers
  deriving Repr, DecidableEq

def DmActivity.section : DmActivity → String
  | .ownUse => "Part 6A, Division 2"
  | .provideToOthers => "Part 6A, Division 3"

def parseDmActivity (s : String) : Option DmActivity :=
  match s with
  | "own_use" => some .ownUse
  | "provide_to_others" => some .provideToOthers
  | _ => none

inductive DmConsent where
  | none
  | oral
  | written
  deriving Repr, DecidableEq

def parseDmConsent (s : String) : Option DmConsent :=
  match s with
  | "none" => some .none
  | "oral" => some .oral
  | "written" => some .written
  | _ => none

inductive DmStop where
  | none
  | dataSubject
  | supplier
  deriving Repr, DecidableEq

def parseDmStop (s : String) : Option DmStop :=
  match s with
  | "none" => some .none
  | "data_subject" => some .dataSubject
  | "supplier" => some .supplier
  | _ => none

inductive DmExemption where
  | socialOrHealthServices
  | ownAgent
  | usedBeforeApril2013
  | supplierConfirmedConsent
  deriving Repr, DecidableEq

def DmExemption.sectionFor (act : DmActivity) (ex : DmExemption) : Option String :=
  match act, ex with
  | .ownUse, .socialOrHealthServices => some "35B"
  | .provideToOthers, .socialOrHealthServices => some "35I(1)"
  | .provideToOthers, .ownAgent => some "35I(2)"
  | .ownUse, .usedBeforeApril2013 => some "35D(1)"
  | .ownUse, .supplierConfirmedConsent => some "35D(2)"
  | _, _ => none

def DmExemption.outsideDivision : DmExemption → Bool
  | .socialOrHealthServices | .ownAgent => true
  | .usedBeforeApril2013 | .supplierConfirmedConsent => false

def parseDmExemption (s : String) : Option DmExemption :=
  match s with
  | "social_or_health_services" => some .socialOrHealthServices
  | "own_agent" => some .ownAgent
  | "used_before_april_2013" => some .usedBeforeApril2013
  | "supplier_confirmed_consent" => some .supplierConfirmedConsent
  | _ => none

structure Penalty where
  maxFineCents : Cents
  maxYears : Nat
  deriving Repr, DecidableEq

def dmPenalty (forGain : Bool) : Penalty :=
  if forGain then
    { maxFineCents := marketingForGainMaxFineCents, maxYears := marketingForGainMaxYears }
  else
    { maxFineCents := marketingStandardMaxFineCents, maxYears := marketingStandardMaxYears }

structure DmBreach where
  sec : String
  penalty : Penalty
  deriving Repr, DecidableEq

structure DmInput where
  activity : DmActivity
  forGain : Bool
  exemption? : Option DmExemption
  informed : Bool
  consent : DmConsent
  withinConsent : Bool
  oralConfirmationMissing : Bool
  oralConfirmationLate : Bool
  usedBeforeConfirmation : Bool
  toldOfRightToStop : Bool
  stopRequest : DmStop
  deriving Repr, DecidableEq

def evalDirectMarketing (inp : DmInput) : List DmBreach :=
  let own := inp.activity == .ownUse
  let pen := dmPenalty inp.forGain
  let stdPen := dmPenalty false
  let hasExempt := inp.exemption?.isSome
  let outside :=
    match inp.exemption? with
    | some ex => ex.outsideDivision
    | none => false
  let hasConsentProblem :=
    (!hasExempt) && (
      inp.consent == .none ||
      !inp.withinConsent ||
      (inp.consent == .oral && !own) ||
      (own && inp.consent == .oral &&
        (inp.oralConfirmationMissing || inp.oralConfirmationLate || inp.usedBeforeConfirmation))
    )
  let b1 : List DmBreach :=
    if !hasExempt && !inp.informed then
      [{ sec := if own then "35C(5)" else "35J(5)", penalty := pen }]
    else if hasConsentProblem then
      [{ sec := if own then "35E(4)" else "35K(4)", penalty := pen }]
    else
      []
  let b2 : List DmBreach :=
    if !outside && !inp.toldOfRightToStop then
      [{ sec := "35F(3)", penalty := pen }]
    else
      []
  let b3 : List DmBreach :=
    if !outside && inp.stopRequest == .dataSubject && (own || inp.informed) then
      [{ sec := if own then "35G(4)" else "35L(6)", penalty := pen }]
    else
      []
  let b4 : List DmBreach :=
    if inp.stopRequest == .supplier then
      [{ sec := "35L(7)", penalty := stdPen }]
    else
      []
  b1 ++ b2 ++ b3 ++ b4

theorem dm_for_gain_strictly_dominates_standard_penalty (forGain : Bool) :
    (dmPenalty true).maxFineCents > (dmPenalty false).maxFineCents ∧
      (dmPenalty true).maxYears > (dmPenalty false).maxYears ∧
      (dmPenalty forGain).maxFineCents ≥ (dmPenalty false).maxFineCents ∧
      (dmPenalty forGain).maxYears ≥ (dmPenalty false).maxYears := by
  cases forGain <;> decide

theorem dm_oral_consent_requires_timely_prior_confirmation
    (inp : DmInput)
    (hOwn : inp.activity = .ownUse)
    (hNoEx : inp.exemption? = none)
    (hInf : inp.informed = true)
    (hOral : inp.consent = .oral)
    (hBad : inp.oralConfirmationMissing = true ∨ inp.oralConfirmationLate = true ∨ inp.usedBeforeConfirmation = true) :
    (evalDirectMarketing inp).isEmpty = false ∧
      ∃ b ∈ evalDirectMarketing inp, b.sec = "35E(4)" := by
  cases inp with
  | mk act gain ex inf cons within miss late before told stopReq =>
    cases hOwn; cases hNoEx; cases hInf; cases hOral
    rcases hBad with hM | hL | hB
    · subst hM
      refine ⟨by simp [evalDirectMarketing], ?_⟩
      exact ⟨{ sec := "35E(4)", penalty := dmPenalty gain }, by simp [evalDirectMarketing], rfl⟩
    · subst hL
      refine ⟨by simp [evalDirectMarketing], ?_⟩
      exact ⟨{ sec := "35E(4)", penalty := dmPenalty gain }, by simp [evalDirectMarketing], rfl⟩
    · subst hB
      refine ⟨by simp [evalDirectMarketing], ?_⟩
      exact ⟨{ sec := "35E(4)", penalty := dmPenalty gain }, by simp [evalDirectMarketing], rfl⟩

theorem dm_provide_to_others_rejects_oral_consent
    (inp : DmInput)
    (hProv : inp.activity = .provideToOthers)
    (hNoEx : inp.exemption? = none)
    (hInf : inp.informed = true)
    (hOral : inp.consent = .oral) :
    (evalDirectMarketing inp).isEmpty = false ∧
      ∃ b ∈ evalDirectMarketing inp, b.sec = "35K(4)" := by
  cases inp with
  | mk act gain ex inf cons within miss late before told stopReq =>
    cases hProv; cases hNoEx; cases hInf; cases hOral
    refine ⟨by simp [evalDirectMarketing], ?_⟩
    exact ⟨{ sec := "35K(4)", penalty := dmPenalty gain }, by simp [evalDirectMarketing], rfl⟩

theorem dm_exemption_scope_35b_vs_35d_vs_35l7
    (inp : DmInput)
    (hOwn : inp.activity = .ownUse) :
    (inp.exemption? = some .socialOrHealthServices →
      (∀ b ∈ evalDirectMarketing inp, b.sec ≠ "35F(3)" ∧ b.sec ≠ "35G(4)") ∧
      (inp.stopRequest = .supplier →
        ∃ b ∈ evalDirectMarketing inp, b.sec = "35L(7)" ∧ b.penalty = dmPenalty false)) ∧
    ((inp.exemption? = some .usedBeforeApril2013 ∨ inp.exemption? = some .supplierConfirmedConsent) →
      (∀ b ∈ evalDirectMarketing inp, b.sec ≠ "35C(5)" ∧ b.sec ≠ "35E(4)") ∧
      (inp.toldOfRightToStop = false → ∃ b ∈ evalDirectMarketing inp, b.sec = "35F(3)") ∧
      (inp.stopRequest = .dataSubject → ∃ b ∈ evalDirectMarketing inp, b.sec = "35G(4)")) := by
  cases inp with
  | mk act gain ex inf cons within miss late before told stopReq =>
    cases hOwn
    constructor
    · intro hEx
      subst hEx
      constructor
      · intro b hb
        simp only [evalDirectMarketing, DmExemption.outsideDivision, Option.isSome_some] at hb
        cases stopReq <;> simp at hb
        · subst hb; decide
      · intro hStop
        subst hStop
        exact ⟨{ sec := "35L(7)", penalty := dmPenalty false }, by simp [evalDirectMarketing], rfl, rfl⟩
    · intro hEx
      rcases hEx with hD1 | hD2
      · subst hD1
        refine ⟨?_, ?_, ?_⟩
        · intro b hb
          simp only [evalDirectMarketing, DmExemption.outsideDivision, Option.isSome_some] at hb
          cases told <;> cases stopReq <;> simp at hb
          · subst hb; dsimp only; exact ⟨by decide, by decide⟩
          · rcases hb with rfl | rfl <;> (dsimp only; exact ⟨by decide, by decide⟩)
          · rcases hb with rfl | rfl <;> (dsimp only; exact ⟨by decide, by decide⟩)
          · subst hb; dsimp only; exact ⟨by decide, by decide⟩
          · subst hb; dsimp only; exact ⟨by decide, by decide⟩
        · intro hTold
          subst hTold
          exact ⟨{ sec := "35F(3)", penalty := dmPenalty gain },
            by simp [evalDirectMarketing, DmExemption.outsideDivision], rfl⟩
        · intro hStop
          subst hStop
          exact ⟨{ sec := "35G(4)", penalty := dmPenalty gain },
            by simp [evalDirectMarketing, DmExemption.outsideDivision], rfl⟩
      · subst hD2
        refine ⟨?_, ?_, ?_⟩
        · intro b hb
          simp only [evalDirectMarketing, DmExemption.outsideDivision, Option.isSome_some] at hb
          cases told <;> cases stopReq <;> simp at hb
          · subst hb; dsimp only; exact ⟨by decide, by decide⟩
          · rcases hb with rfl | rfl <;> (dsimp only; exact ⟨by decide, by decide⟩)
          · rcases hb with rfl | rfl <;> (dsimp only; exact ⟨by decide, by decide⟩)
          · subst hb; dsimp only; exact ⟨by decide, by decide⟩
          · subst hb; dsimp only; exact ⟨by decide, by decide⟩
        · intro hTold
          subst hTold
          exact ⟨{ sec := "35F(3)", penalty := dmPenalty gain },
            by simp [evalDirectMarketing, DmExemption.outsideDivision], rfl⟩
        · intro hStop
          subst hStop
          exact ⟨{ sec := "35G(4)", penalty := dmPenalty gain },
            by simp [evalDirectMarketing, DmExemption.outsideDivision], rfl⟩

/-! ## Mode 4: Doxxing Offences (s. 64) -/

inductive StateOfMind where
  | intent
  | reckless
  | neither
  deriving Repr, DecidableEq

def parseStateOfMind (s : String) : Option StateOfMind :=
  match s with
  | "intent" => some .intent
  | "reckless" => some .reckless
  | "neither" => some .neither
  | _ => none

structure DoxxingOffence where
  sec : String
  maxFineCents : Cents
  maxYears : Nat
  trial? : Option String
  deriving Repr, DecidableEq

def evalDoxxing (consent : Bool) (mind : StateOfMind) (harm : Bool)
    (takenForGainOrLoss : Bool) : List DoxxingOffence :=
  let tierOff : List DoxxingOffence :=
    if !consent && mind != .neither then
      if harm then
        [{ sec := "64(3C)", maxFineCents := doxxing64_3cMaxFineCents,
           maxYears := doxxing64_3cMaxYears, trial? := some "on indictment" }]
      else
        [{ sec := "64(3A)", maxFineCents := doxxing64_3aMaxFineCents,
           maxYears := doxxing64_3aMaxYears, trial? := some "summary" }]
    else
      []
  let gainOff : List DoxxingOffence :=
    if takenForGainOrLoss then
      [{ sec := "64(1)", maxFineCents := doxxing64_1MaxFineCents,
         maxYears := doxxing64_1MaxYears, trial? := none }]
    else
      []
  tierOff ++ gainOff

theorem doxxing_two_tier_dominance_and_consent_gate
    (consent harm gain : Bool) (mind : StateOfMind) :
    doxxing64_3cMaxFineCents > doxxing64_3aMaxFineCents ∧
      doxxing64_3cMaxYears > doxxing64_3aMaxYears ∧
      ((consent = true ∨ mind = .neither) →
        ∀ o ∈ evalDoxxing consent mind harm gain, o.sec ≠ "64(3A)" ∧ o.sec ≠ "64(3C)") ∧
      ((∃ o ∈ evalDoxxing consent mind harm gain, o.sec = "64(1)") ↔ gain = true) := by
  refine ⟨by decide, by decide, ?_, ?_⟩
  · intro hGate o ho
    rcases hGate with rfl | rfl
    · simp only [evalDoxxing] at ho
      cases gain <;> simp at ho
      subst ho; decide
    · simp only [evalDoxxing] at ho
      cases consent <;> cases gain <;> simp at ho <;> (subst ho; decide)
  · cases consent <;> cases mind <;> cases harm <;> cases gain <;> simp [evalDoxxing]

/-! ## Mode 5: Cessation Notices (ss. 66M-66O) & Enforcement Notices (ss. 50-50A) -/

inductive NoticeKind where
  | cessationNotice
  | enforcementNotice
  deriving Repr, DecidableEq

def parseNoticeKind (s : String) : Option NoticeKind :=
  match s with
  | "cessation_notice" => some .cessationNotice
  | "enforcement_notice" => some .enforcementNotice
  | _ => none

structure NoticeAppealResult where
  appealSuspendsNotice : Bool
  mustComplyByDateInNotice : Bool
  deriving Repr, DecidableEq

def evalNoticeAppeal (kind : NoticeKind) (urgent : Bool) (inTime? : Option Bool) : NoticeAppealResult :=
  let cessation := kind == .cessationNotice
  let suspends := !cessation && !urgent && (inTime? != some false)
  let mustComply := !(suspends && (inTime? == some true))
  { appealSuspendsNotice := suspends, mustComplyByDateInNotice := mustComply }

def noticeFirstTotalFine (offenceDays : Nat) : Cents :=
  noticeFirstMaxFineCents + offenceDays * noticeFirstDailyFineCents

def noticeLaterTotalFine (offenceDays : Nat) : Cents :=
  noticeLaterMaxFineCents + offenceDays * noticeLaterDailyFineCents

theorem notice_cessation_never_suspended (urgent : Bool) (inTime? : Option Bool) :
    (evalNoticeAppeal .cessationNotice urgent inTime?).appealSuspendsNotice = false ∧
      (evalNoticeAppeal .cessationNotice urgent inTime?).mustComplyByDateInNotice = true := by
  simp [evalNoticeAppeal]

theorem notice_enforcement_suspension_iff (urgent : Bool) (inTime? : Option Bool) :
    ((evalNoticeAppeal .enforcementNotice urgent inTime?).mustComplyByDateInNotice = false ↔
      (urgent = false ∧ inTime? = some true)) ∧
    (urgent = true → (evalNoticeAppeal .enforcementNotice urgent inTime?).appealSuspendsNotice = false) := by
  cases urgent <;> cases inTime? with
  | none => simp [evalNoticeAppeal]
  | some b => cases b <;> simp [evalNoticeAppeal]

theorem notice_later_conviction_penalty_dominates_and_monotone (d₁ d₂ : Nat) :
    noticeLaterTotalFine d₁ > noticeFirstTotalFine d₁ ∧
      (d₁ < d₂ →
        noticeFirstTotalFine d₁ < noticeFirstTotalFine d₂ ∧
        noticeLaterTotalFine d₁ < noticeLaterTotalFine d₂) := by
  unfold noticeLaterTotalFine noticeFirstTotalFine
    noticeLaterMaxFineCents noticeLaterDailyFineCents
    noticeFirstMaxFineCents noticeFirstDailyFineCents
  constructor
  · have hMul : d₁ * 100000 ≤ d₁ * 200000 := Nat.mul_le_mul_left d₁ (by decide)
    exact Nat.add_lt_add_of_lt_of_le (by decide) hMul
  · intro hLt
    constructor
    · exact Nat.add_lt_add_left (Nat.mul_lt_mul_of_pos_right hLt (by decide)) 5000000
    · exact Nat.add_lt_add_left (Nat.mul_lt_mul_of_pos_right hLt (by decide)) 10000000

/-! ## Strict CLI Input Parsing & JSON Formatting -/

private def parseNatBounded (label : String) (s : String) (maxVal : Nat) : Except String Nat := do
  if s.isEmpty then
    throw s!"Invalid {label}: empty integer"
  if s.toList.any (fun c => !c.isDigit) then
    throw s!"Invalid {label}: {s}"
  match s.toNat? with
  | some n =>
    if n ≤ maxVal then return n
    else throw s!"{label} exceeds maximum {maxVal}"
  | none => throw s!"Invalid {label}: {s}"

private def parseFlag (label : String) (s : String) : Except String Bool :=
  match s with
  | "1" => .ok true
  | "0" => .ok false
  | _ => .error s!"Invalid boolean for {label}: {s} (expected 0 or 1)"

private def parseOptFlag (label : String) (s : String) : Except String (Option Bool) :=
  if s == "-" then .ok none else parseFlag label s |>.map some

private def parseIsoPdpo (label : String) (s : String) : Except String YMD :=
  match parseISO s with
  | some d =>
    if d.toISO != s then
      .error s!"{label} must use canonical YYYY-MM-DD: {s}"
    else if d.toKey < lawFrom.toKey then
      .error s!"{label} must be on or after 2021-10-08: {s}"
    else if d.toKey > lastDate.toKey then
      .error s!"{label} must be no later than 2099-12-31: {s}"
    else
      .ok d
  | none => .error s!"Invalid ISO date for {label}: {s}"

private def parseIsoAny (label : String) (s : String) : Except String YMD :=
  match parseISO s with
  | some d =>
    if d.toISO != s then
      .error s!"{label} must use canonical YYYY-MM-DD: {s}"
    else
      .ok d
  | none => .error s!"Invalid ISO date for {label}: {s}"

private def parseOptIsoPdpo (label : String) (s : String) : Except String (Option YMD) :=
  if s == "-" then .ok none else parseIsoPdpo label s |>.map some

private def parseDateCsv (label : String) (s : String) (enforcePdpoBounds : Bool)
    (maxLen? : Option Nat) : Except String (List YMD) := do
  if s == "-" || s == "empty" then
    return []
  let parts := s.splitOn ","
  match maxLen? with
  | some m =>
    if parts.length > m then
      throw s!"{label} must contain at most {m} dates"
  | none => pure ()
  parts.mapM (fun part => if enforcePdpoBounds then parseIsoPdpo label part else parseIsoAny label part)

private def jOptStr (o : Option String) : String :=
  match o with
  | some s => jStr s
  | none => "null"

private def jOptBool (o : Option Bool) : String :=
  match o with
  | some b => jBool b
  | none => "null"

private def jOptNat (o : Option Nat) : String :=
  match o with
  | some n => jNat n
  | none => "null"

private def parseOptNatBounded (label : String) (s : String) (maxVal : Nat) : Except String (Option Nat) :=
  if s == "-" then .ok none else parseNatBounded label s maxVal |>.map some

private def requireSome {α : Type} (msg : String) (o : Option α) : Except String α :=
  match o with
  | some v => .ok v
  | none => .error msg

/-! ## Mode CLI Evaluators -/

private def evalAccessRequestCli (args : List String) : Except String String := do
  match args with
  | [recvStr, respStr, respDateStr, groundStr, weatherStr, holidaysStr] =>
    let received ← parseIsoPdpo "received_date" recvStr
    let resp? ←
      if respStr == "-" then .ok none
      else
        match parseDarResponse respStr with
        | some r => .ok (some r)
        | none => .error s!"Unsupported response: {respStr}"
    let respDate? ← parseOptIsoPdpo "response_date" respDateStr
    let ground? ←
      if groundStr == "-" then .ok none
      else
        match parseRefusalGround groundStr with
        | some g => .ok (some g)
        | none => .error s!"Unsupported refusal_ground: {groundStr}"
    if resp?.isSome != respDate?.isSome then
      throw "Supply response_date with response, and only then."
    if (resp? == some .refused) != ground?.isSome then
      throw "Supply refusal_ground with a response of refused, and only then."
    let weather ← parseDateCsv "severe_weather_dates" weatherStr true (some maxWeatherDates)
    let holidays ← parseDateCsv "holidays" holidaysStr false none
    let (day40, last) ←
      requireSome "Rollover exceeded fuel limit" (computeDeadline? received accessRequestDays holidays weather)
    let (status, onTime?, daysLate?, refusalJson) ←
      match resp?, respDate? with
      | none, none =>
        .ok ("awaiting_response", none, none, "null")
      | some r, some given =>
        if given.toKey < received.toKey then
          throw "response_date is before received_date."
        let onTime := evalDarOnTime given last
        let late := computeDaysLate given last
        let refJson :=
          match r, ground? with
          | .refused, some g => jObj [("section", jStr g.section), ("data_user", jStr g.dataUserDuty)]
          | _, _ => "null"
        .ok (r.toStatus, some onTime, some late, refJson)
      | _, _ => throw "response/response_date mismatch"
    return jObj [
      ("ok", jBool true),
      ("mode", jStr "access_request"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (accessRequestLeanTheorems.map jStr)),
      ("rule_id", jStr "cap486.access_request"),
      ("section", jStr "19, 20 and 21"),
      ("received_date", jStr received.toISO),
      ("day_40", jStr day40.toISO),
      ("last_date", jStr last.toISO),
      ("status", jStr status),
      ("on_time", jOptBool onTime?),
      ("days_late", jOptNat daysLate?),
      ("refusal", refusalJson),
      ("breach_max_fine_cents", jNat accessBreachMaxFineCents)
    ]
  | _ => .error "Usage: hk-rules cap486-pdpo access_request <received> <response|-> <response_date|-> <ground|-> <weather_csv|-> <holidays_csv|->"

private def evalAccessFeeCli (args : List String) : Except String String := do
  match args with
  | [kindStr, feeStr, costStr, otherStr] =>
    let kind ← requireSome s!"Unsupported fee_for: {kindStr}" (parseFeeKind kindStr)
    let fee ← parseNatBounded "fee_cents" feeStr maxCents
    let cost? ← parseOptNatBounded "cost_cents" costStr maxCents
    let other? ← parseOptNatBounded "lowest_fee_in_other_form_cents" otherStr maxCents
    let needsCost := kind == .accessCopy || kind == .furtherCopy
    if needsCost != cost?.isSome then
      throw "Supply cost_cents for access_copy or further_copy, and only then."
    if other?.isSome && kind != .accessCopy then
      throw "lowest_fee_in_other_form_cents applies only to access_copy."
    let cost := cost?.getD 0
    let r := evalAccessFee kind fee cost other?
    return jObj [
      ("ok", jBool true),
      ("mode", jStr "access_fee"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (accessFeeLeanTheorems.map jStr)),
      ("rule_id", jStr "cap486.access_fee"),
      ("section", jStr kind.section),
      ("fee_for", jStr kind.toSlug),
      ("fee_can_be_charged", jBool r.feeCanBeCharged),
      ("max_fee_cents", jNat r.maxFeeCents),
      ("within_limit", jBool r.withinLimit),
      ("excess_cents", jNat r.excessCents),
      ("can_wait_for_payment", jBool r.canWaitForPayment),
      ("breach_max_fine_cents", jNat accessBreachMaxFineCents)
    ]
  | _ => .error "Usage: hk-rules cap486-pdpo access_fee <fee_for> <fee_cents> <cost_cents|-> <other_form_cents|->"

private def evalDirectMarketingCli (args : List String) : Except String String := do
  match args with
  | [actStr, gainStr, exStr, infStr, consStr, withinStr, consDateStr, sentDateStr, useDateStr, toldStr, stopStr, weatherStr, holidaysStr] =>
    let act ← requireSome s!"Unsupported activity: {actStr}" (parseDmActivity actStr)
    let own := act == .ownUse
    let gain? ← parseOptFlag "for_gain" gainStr
    if (!own) != gain?.isSome then
      throw "Supply for_gain for provide_to_others, and only then."
    let gain := gain?.getD false
    let stopReq ← requireSome s!"Unsupported stop_request: {stopStr}" (parseDmStop stopStr)
    if stopReq == .supplier && !own then
      throw "A stop_request from the supplier applies only to own_use."
    let told? ← parseOptFlag "told_of_right_to_stop" toldStr
    if own != told?.isSome then
      throw "Supply told_of_right_to_stop for own_use, and only then."
    let told := told?.getD true
    let ex? ←
      if exStr == "-" then .ok none
      else
        match parseDmExemption exStr with
        | some e => .ok (some e)
        | none => .error s!"Unsupported exemption: {exStr}"
    let exemptUnder? ←
      match ex? with
      | none => .ok none
      | some ex =>
        let sec ← requireSome s!"The exemption {exStr} does not apply to this activity." (ex.sectionFor act)
        if ex == .socialOrHealthServices && gain then
          throw "s. 35I(1) covers social and health services only if the data is not provided for gain."
        .ok (some sec)
    let inf? ← parseOptFlag "informed" infStr
    let cons? ←
      if consStr == "-" then .ok none
      else
        match parseDmConsent consStr with
        | some c => .ok (some c)
        | none => .error s!"Unsupported consent: {consStr}"
    if exemptUnder?.isNone != inf?.isSome then
      throw "Supply informed unless an exemption applies, and only then."
    if exemptUnder?.isNone != cons?.isSome then
      throw "Supply consent unless an exemption applies, and only then."
    let informed := inf?.getD false
    let consent := cons?.getD .none
    let within? ← parseOptFlag "within_consent" withinStr
    if (consent != .none) != within?.isSome then
      throw "Supply within_consent if there was consent, and only then."
    let within := within?.getD false
    let oral := own && consent == .oral
    let consDate? ← parseOptIsoPdpo "consent_date" consDateStr
    let useDate? ← parseOptIsoPdpo "use_date" useDateStr
    if oral != consDate?.isSome then
      throw "Supply consent_date for own_use with oral consent, and only then."
    if oral != useDate?.isSome then
      throw "Supply use_date for own_use with oral consent, and only then."
    let sentDate? ← parseOptIsoPdpo "confirmation_sent_date" sentDateStr
    let hasWeatherArg := weatherStr != "-"
    if !oral && (sentDate?.isSome || hasWeatherArg) then
      throw "confirmation_sent_date and severe_weather_dates apply only to own_use with oral consent."
    let mut oralMissing := false
    let mut oralLate := false
    let mut usedBefore := false
    let mut confirmBy? : Option YMD := none
    if oral then
      let given ← requireSome "Missing consent_date" consDate?
      let used ← requireSome "Missing use_date" useDate?
      let weather ← parseDateCsv "severe_weather_dates" weatherStr true (some maxWeatherDates)
      let holidays ← parseDateCsv "holidays" holidaysStr false none
      let (_, last) ←
        requireSome "Rollover exceeded fuel limit" (computeDeadline? given oralConsentConfirmationDays holidays weather)
      confirmBy? := some last
      if used.toKey < given.toKey then
        throw "use_date is before consent_date."
      match sentDate? with
      | none =>
        oralMissing := true
      | some sent =>
        if sent.toKey < given.toKey then
          throw "confirmation_sent_date is before consent_date."
        if sent.toKey > last.toKey then
          oralLate := true
        if used.toKey < sent.toKey then
          usedBefore := true
    let breaches := evalDirectMarketing {
      activity := act
      forGain := gain
      exemption? := ex?
      informed := informed
      consent := consent
      withinConsent := within
      oralConfirmationMissing := oralMissing
      oralConfirmationLate := oralLate
      usedBeforeConfirmation := usedBefore
      toldOfRightToStop := told
      stopRequest := stopReq
    }
    let breachJson := breaches.map (fun b =>
      jObj [
        ("section", jStr b.sec),
        ("max_fine_cents", jNat b.penalty.maxFineCents),
        ("max_imprisonment_years", jNat b.penalty.maxYears)
      ])
    let baseFields : List (String × String) := [
      ("ok", jBool true),
      ("mode", jStr "direct_marketing"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (directMarketingLeanTheorems.map jStr)),
      ("rule_id", jStr "cap486.direct_marketing"),
      ("section", jStr act.section),
      ("allowed", jBool breaches.isEmpty),
      ("exempt_under", jOptStr exemptUnder?),
      ("breaches", jArr breachJson)
    ]
    let fields :=
      match confirmBy? with
      | some d => baseFields ++ [("confirm_consent_by", jStr d.toISO)]
      | none => baseFields
    return jObj fields
  | _ => .error "Usage: hk-rules cap486-pdpo direct_marketing <activity> <for_gain|-> <exemption|-> <informed|-> <consent|-> <within|-> <consent_date|-> <sent_date|-> <use_date|-> <told|-> <stop> <weather_csv|-> <holidays_csv|->"

private def evalDoxxingCli (args : List String) : Except String String := do
  match args with
  | [dateStr, consentStr, mindStr, harmStr, gainStr] =>
    let disc ← parseIsoPdpo "disclosure_date" dateStr
    let consent ← parseFlag "relevant_consent" consentStr
    let mind ← requireSome s!"Unsupported state_of_mind: {mindStr}" (parseStateOfMind mindStr)
    let harm ← parseFlag "harm_caused" harmStr
    let gain? ← parseOptFlag "taken_from_data_user_for_gain_or_loss" gainStr
    let offences := evalDoxxing consent mind harm (gain?.getD false)
    let offJson := offences.map (fun o =>
      let base := [
        ("section", jStr o.sec),
        ("max_fine_cents", jNat o.maxFineCents),
        ("max_imprisonment_years", jNat o.maxYears)
      ]
      match o.trial? with
      | some t => jObj (base ++ [("trial", jStr t)])
      | none => jObj base)
    return jObj [
      ("ok", jBool true),
      ("mode", jStr "doxxing"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (doxxingLeanTheorems.map jStr)),
      ("rule_id", jStr "cap486.doxxing"),
      ("section", jStr "64"),
      ("disclosure_date", jStr disc.toISO),
      ("offences", jArr offJson)
    ]
  | _ => .error "Usage: hk-rules cap486-pdpo doxxing <disclosure_date> <consent> <mind> <harm> <gain_or_loss|->"

private def evalNoticeCli (args : List String) : Except String String := do
  match args with
  | [kindStr, servedStr, urgentStr, appealStr, daysStr, weatherStr, holidaysStr] =>
    let kind ← requireSome s!"Unsupported notice_kind: {kindStr}" (parseNoticeKind kindStr)
    let cessation := kind == .cessationNotice
    let served ← parseIsoPdpo "served_date" servedStr
    let urgent? ← parseOptFlag "urgent" urgentStr
    if (!cessation) != urgent?.isSome then
      throw "Supply urgent for an enforcement_notice, and only then."
    let urgent := urgent?.getD false
    let appeal? ← parseOptIsoPdpo "appeal_date" appealStr
    let days? ← parseOptNatBounded "offence_days" daysStr maxDays
    let weather ← parseDateCsv "severe_weather_dates" weatherStr true (some maxWeatherDates)
    let holidays ← parseDateCsv "holidays" holidaysStr false none
    let (_, last) ←
      requireSome "Rollover exceeded fuel limit" (computeDeadline? served appealDays holidays weather)
    let inTime? ←
      match appeal? with
      | none => .ok none
      | some lodged =>
        if lodged.toKey < served.toKey then
          throw "appeal_date is before served_date."
        .ok (some (decide (lodged.toKey ≤ last.toKey)))
    let res := evalNoticeAppeal kind urgent inTime?
    let firstFields := [
      ("max_fine_cents", jNat noticeFirstMaxFineCents),
      ("max_imprisonment_years", jNat noticeFirstMaxYears),
      ("daily_fine_cents", jNat noticeFirstDailyFineCents)
    ] ++ (match days? with | some d => [("max_total_fine_cents", jNat (noticeFirstTotalFine d))] | none => [])
    let laterFields := [
      ("max_fine_cents", jNat noticeLaterMaxFineCents),
      ("max_imprisonment_years", jNat noticeLaterMaxYears),
      ("daily_fine_cents", jNat noticeLaterDailyFineCents)
    ] ++ (match days? with | some d => [("max_total_fine_cents", jNat (noticeLaterTotalFine d))] | none => [])
    return jObj [
      ("ok", jBool true),
      ("mode", jStr "notice"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (noticeLeanTheorems.map jStr)),
      ("rule_id", jStr (if cessation then "cap486.cessation_notice" else "cap486.enforcement_notice")),
      ("section", jStr (if cessation then "66M, 66N and 66O" else "50 and 50A")),
      ("served_date", jStr served.toISO),
      ("appeal_by", jStr last.toISO),
      ("appeal_in_time", jOptBool inTime?),
      ("appeal_suspends_notice", jBool res.appealSuspendsNotice),
      ("must_comply_by_date_in_notice", jBool res.mustComplyByDateInNotice),
      ("penalties", jObj [
        ("first_conviction", jObj firstFields),
        ("later_conviction", jObj laterFields)
      ])
    ]
  | _ => .error "Usage: hk-rules cap486-pdpo notice <notice_kind> <served_date> <urgent|-> <appeal_date|-> <offence_days|-> <weather_csv|-> <holidays_csv|->"

def evalPdpoCli (args : List String) : Except String String :=
  match args with
  | "access_request" :: rest => evalAccessRequestCli rest
  | "access_fee" :: rest => evalAccessFeeCli rest
  | "direct_marketing" :: rest => evalDirectMarketingCli rest
  | "doxxing" :: rest => evalDoxxingCli rest
  | "notice" :: rest => evalNoticeCli rest
  | _ => .error "Usage: hk-rules cap486-pdpo <access_request|access_fee|direct_marketing|doxxing|notice> ..."

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runPdpoCli (args : List String) : IO UInt32 :=
  runCli (evalPdpoCli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap486-pdpo", runPdpoCli)
]

end HKRules.Rules.Cap486.PdpoCompliance
