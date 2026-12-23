/-
  HKRules.Rules.Cap652.CispoPaymentSecurity
  Clean-room formalization of the Construction Industry Security of Payment Ordinance (Cap. 652),
  effective 28 August 2025, mirroring `eval_cap652_cispo` in
  `hk_rules_mcp/rules/cap652_cispo_payment_security.py`:
  - s. 7 & Schedule 4 commencement (2025-08-28) & main-contract cascade
    (>= HK$5,000,000 construction works; >= HK$500,000 supply of related goods/services only)
  - s. 9 exclusions: employment contracts, non-value-referenced consideration, and private-sector
    existing-building carve-out (inapplicable to Government / Schedule 3 specified public bodies)
  - s. 17 prohibition of conditional payment clauses ("pay-when-paid" / "pay-if-paid"), void even
    under upper-tier insolvency or bankruptcy
  - s. 19 progress payment deadline `min(contract_payment_days, 60)` calendar days
  - s. 20 payment response deadline `min(contract_response_days, payment_deadline_days, 30)`
    calendar days; untimely/unserved response bars set-offs in adjudication
  - ss. 23-24, 42 adjudication timeline (28 calendar days initiation, 7 working days ANB
    appointment, 55 + extension working days determination)
  - s. 43 (30 calendar days adjudicated payment), s. 48 (14 calendar days court set-aside)
  - ss. 57-61 right to suspend/slow work after >= 5 working days' written notice to both paying
    party and site owner

  Every exported theorem is stated about `evalCispo` (or its exact helper definitions), the
  function called by the `hk-rules cap652-cispo` CLI.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap652.CispoPaymentSecurity

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum dayOfWeek)

/-! ## Parameters -/

def cispoRuleId : String := "hk_statutes.cap652.cispo_payment_security"

/-- Cap. 652 commencement date: 28 August 2025. -/
def commencementDate : YMD := { year := 2025, month := 8, day := 28 }

/-- Input guards matching Python constants. -/
def maxAmountCents : Nat := 1000000000000000
def maxContractDays : Nat := 365
def maxExtensionWorkingDays : Nat := 180

def mainContractWorksThresholdCents : Nat := 500000000
def mainContractSupplyThresholdCents : Nat := 50000000

def progressPaymentMaxDays : Nat := 60
def paymentResponseMaxDays : Nat := 30
def adjudicationInitiationDays : Nat := 28
def anbAppointmentWorkingDays : Nat := 7
def baseDeterminationWorkingDays : Nat := 55
def adjudicatedPaymentDays : Nat := 30
def setAsideApplicationDays : Nat := 14
def suspensionNoticeMinWorkingDays : Nat := 5

/-! ## Types -/

inductive MainContractCategory where
  | constructionWorks
  | supplyRelatedGoodsOrServices
  deriving Repr, DecidableEq

def MainContractCategory.toSlug : MainContractCategory → String
  | .constructionWorks => "construction_works"
  | .supplyRelatedGoodsOrServices => "supply_related_goods_or_services"

def mainContractThreshold (cat : MainContractCategory) : Nat :=
  match cat with
  | .constructionWorks => mainContractWorksThresholdCents
  | .supplyRelatedGoodsOrServices => mainContractSupplyThresholdCents

inductive OwnerType where
  | publicOrSch3Specified
  | privateSector
  deriving Repr, DecidableEq

def OwnerType.toSlug : OwnerType → String
  | .publicOrSch3Specified => "public_or_sch3_specified"
  | .privateSector => "private_sector"

inductive SiteWorkExclusion where
  | none
  | existingResidentialUnit
  | commonPartsExistingResidential
  | minorNonResidentialNoBaApproval
  deriving Repr, DecidableEq

def SiteWorkExclusion.toSlug : SiteWorkExclusion → String
  | .none => "none"
  | .existingResidentialUnit => "existing_residential_unit"
  | .commonPartsExistingResidential => "common_parts_existing_residential"
  | .minorNonResidentialNoBaApproval => "minor_non_residential_no_ba_approval"

structure CispoInput where
  mainContractDate : YMD
  mainContractCategory : MainContractCategory
  mainContractValueCents : Nat
  isSubcontract : Bool := false
  subcontractValueCents : Nat := 0
  ownerType : OwnerType := .publicOrSch3Specified
  siteWorkExclusion : SiteWorkExclusion := .none
  isEmploymentContract : Bool := false
  isNonValueReferencedConsideration : Bool := false
  hasConditionalPaymentClause : Bool := false
  upstreamPartyInsolvent : Bool := false
  paymentClaimDate : YMD
  contractPaymentDays : Nat := 60
  contractResponseDays : Nat := 30
  paymentResponseServed : Bool := true
  paymentResponseDate? : Option YMD := Option.none
  adjudicationNoticeDate? : Option YMD := Option.none
  agreedExtensionWorkingDays : Nat := 0
  adjudicationDeterminationDate? : Option YMD := Option.none
  suspensionNoticeDate? : Option YMD := Option.none
  suspensionNoticeToPayingParty : Bool := true
  suspensionNoticeToSiteOwner : Bool := true
  deriving Repr, DecidableEq

structure CispoResult where
  mainContractThresholdCents : Nat
  meetsMainContractThreshold : Bool
  cascadeCovered : Bool
  exclusionReasons : List String
  cap652Applies : Bool
  conditionalPaymentClauseVoid : Bool
  conditionalPaymentClauseEnforceable : Bool
  paymentDeadlineDays : Nat
  paymentDeadlineDay : Nat
  paymentResponseDeadlineDays : Nat
  paymentResponseDeadlineDay : Nat
  paymentResponseTimely : Bool
  setoffPermittedInAdjudication : Bool
  adjudicationInitiationDeadlineDay : Nat
  adjudicationAnchorDay : Nat
  anbAppointmentDeadlineDay : Nat
  anbSkippedDays : List Nat
  determinationWorkingDays : Nat
  determinationDeadlineDay : Nat
  determinationSkippedDays : List Nat
  determinationAnchorDay : Nat
  adjudicatedPaymentDeadlineDay : Nat
  setAsideDeadlineDay : Nat
  suspensionAnchorDay : Nat
  suspensionNoticeValid : Bool
  earliestSuspensionDay : Nat
  suspensionSkippedDays : List Nat
  deriving Repr, DecidableEq

/-! ## Calendar & Working-Day Walk -/

/-- Monday through Friday (`dayOfWeek` returns `0 = Sunday`, `6 = Saturday`). -/
def isWeekday (z : Nat) : Bool :=
  let dow := dayOfWeek z
  dow != 0 && dow != 6

/-- A Hong Kong working day under Cap. 652 is a weekday not in the gazetted public holiday list. -/
def isWorkingDay (holDays : List Nat) (z : Nat) : Bool :=
  isWeekday z && !(holDays.contains z)

/-- Advance `rem` working days strictly after `cur`, recording skipped non-working days. -/
def advanceWorkingDaysFuel (holDays : List Nat) :
    Nat → Nat → Nat → List Nat → Option (Nat × List Nat)
  | _, cur, 0, skippedRev => some (cur, skippedRev.reverse)
  | 0, _, _ + 1, _ => Option.none
  | fuel + 1, cur, rem + 1, skippedRev =>
    let next := cur + 1
    if isWorkingDay holDays next then
      advanceWorkingDaysFuel holDays fuel next rem skippedRev
    else
      advanceWorkingDaysFuel holDays fuel next (rem + 1) (next :: skippedRev)

/-- Sufficient fuel for any `holDays : List Nat` and `target : Nat` (proven total below). -/
def defaultWorkingDayFuel (holDays : List Nat) (target : Nat) : Nat :=
  target * (7 * holDays.length + 3)

/-- Total working-day advancement function matching the Python `while` loop identically. -/
def advanceWorkingDays (holDays : List Nat) (start target : Nat) : Nat × List Nat :=
  match advanceWorkingDaysFuel holDays (defaultWorkingDayFuel holDays target) start target [] with
  | some pair => pair
  | Option.none => (start, [])

/-! ## Evaluator -/

def computeExclusionReasons (inp : CispoInput) : List String :=
  let threshold := mainContractThreshold inp.mainContractCategory
  let meetsThreshold := decide (inp.mainContractValueCents ≥ threshold)
  (if inp.mainContractDate.toKey < commencementDate.toKey then ["pre_commencement_main_contract"] else []) ++
  (if !meetsThreshold then ["main_contract_below_threshold"] else []) ++
  (if inp.isEmploymentContract then ["employment_contract_exclusion"] else []) ++
  (if inp.isNonValueReferencedConsideration then ["non_value_referenced_consideration_exclusion"] else []) ++
  (if inp.ownerType == .privateSector && inp.siteWorkExclusion != .none then
    ["private_sector_existing_building_exclusion"] else [])

def evalCispo (inp : CispoInput) (holidayDays : List Nat) : CispoResult :=
  let threshold := mainContractThreshold inp.mainContractCategory
  let meetsThreshold := decide (inp.mainContractValueCents ≥ threshold)
  let excl := computeExclusionReasons inp
  let applies := excl.isEmpty
  let cascade := inp.isSubcontract && applies
  let condVoid := applies && inp.hasConditionalPaymentClause
  let condEnf := inp.hasConditionalPaymentClause && !applies

  let claimDay := toDayNum inp.paymentClaimDate
  let payDays := Nat.min inp.contractPaymentDays progressPaymentMaxDays
  let payDueDay := claimDay + payDays
  let respDays := Nat.min (Nat.min inp.contractResponseDays payDays) paymentResponseMaxDays
  let respDueDay := claimDay + respDays

  let respTimely :=
    if !inp.paymentResponseServed then false
    else
      match inp.paymentResponseDate? with
      | some d => decide (toDayNum d ≤ respDueDay)
      | Option.none => true
  let setoffPerm := if !applies then true else respTimely

  let adjInitDueDay := payDueDay + adjudicationInitiationDays
  let adjAnchorDay :=
    match inp.adjudicationNoticeDate? with
    | some d => toDayNum d
    | Option.none => adjInitDueDay

  let (anbDueDay, anbSkipped) := advanceWorkingDays holidayDays adjAnchorDay anbAppointmentWorkingDays
  let detWorkDays := baseDeterminationWorkingDays + inp.agreedExtensionWorkingDays
  let (detDueDay, detSkipped) := advanceWorkingDays holidayDays anbDueDay detWorkDays

  let detAnchorDay :=
    match inp.adjudicationDeterminationDate? with
    | some d => toDayNum d
    | Option.none => detDueDay
  let adjPayDueDay := detAnchorDay + adjudicatedPaymentDays
  let setAsideDueDay := detAnchorDay + setAsideApplicationDays

  let suspAnchorDay :=
    match inp.suspensionNoticeDate? with
    | some d => toDayNum d
    | Option.none => payDueDay
  let suspNoticeValid := applies && inp.suspensionNoticeToPayingParty && inp.suspensionNoticeToSiteOwner
  let (suspDay, suspSkipped) := advanceWorkingDays holidayDays suspAnchorDay suspensionNoticeMinWorkingDays
  {
    mainContractThresholdCents := threshold
    meetsMainContractThreshold := meetsThreshold
    cascadeCovered := cascade
    exclusionReasons := excl
    cap652Applies := applies
    conditionalPaymentClauseVoid := condVoid
    conditionalPaymentClauseEnforceable := condEnf
    paymentDeadlineDays := payDays
    paymentDeadlineDay := payDueDay
    paymentResponseDeadlineDays := respDays
    paymentResponseDeadlineDay := respDueDay
    paymentResponseTimely := respTimely
    setoffPermittedInAdjudication := setoffPerm
    adjudicationInitiationDeadlineDay := adjInitDueDay
    adjudicationAnchorDay := adjAnchorDay
    anbAppointmentDeadlineDay := anbDueDay
    anbSkippedDays := anbSkipped
    determinationWorkingDays := detWorkDays
    determinationDeadlineDay := detDueDay
    determinationSkippedDays := detSkipped
    determinationAnchorDay := detAnchorDay
    adjudicatedPaymentDeadlineDay := adjPayDueDay
    setAsideDeadlineDay := setAsideDueDay
    suspensionAnchorDay := suspAnchorDay
    suspensionNoticeValid := suspNoticeValid
    earliestSuspensionDay := suspDay
    suspensionSkippedDays := suspSkipped
  }

/-! ## Working-Day Totality & Calendar Lemmas -/

private theorem length_le_of_nodup_subset : ∀ {l ys : List Nat},
    l.Nodup → (∀ x ∈ l, x ∈ ys) → l.length ≤ ys.length
  | [], _, _, _ => Nat.zero_le _
  | a :: t, ys, hNodup, hSub => by
    have ⟨hNotMem, hNodupT⟩ := List.nodup_cons.mp hNodup
    have hMem : a ∈ ys := hSub a List.mem_cons_self
    have hSubErase : ∀ x ∈ t, x ∈ ys.erase a := by
      intro x hx
      have hne : x ≠ a := fun hEq => hNotMem (hEq ▸ hx)
      exact List.mem_erase_of_ne hne |>.mpr (hSub x (List.mem_cons_of_mem a hx))
    have hLenT := length_le_of_nodup_subset hNodupT hSubErase
    have hEraseLen : (ys.erase a).length + 1 = ys.length := by
      exact List.length_erase_of_mem hMem ▸ Nat.sub_add_cancel (List.length_pos_of_mem hMem)
    simp only [List.length_cons]
    omega

private theorem exists_not_mem_of_nodup_longer {l ys : List Nat}
    (hNodup : l.Nodup) (hLen : ys.length < l.length) :
    ∃ x ∈ l, x ∉ ys := by
  by_cases hAll : ∀ x ∈ l, x ∈ ys
  · exfalso
    have := length_le_of_nodup_subset hNodup hAll
    omega
  · exact Classical.not_forall.mp hAll |> fun ⟨x, hx⟩ =>
      ⟨x, Classical.not_imp.mp hx |>.1, Classical.not_imp.mp hx |>.2⟩

private theorem dayOfWeek_add_seven (z i : Nat) :
    dayOfWeek (z + 7 * i) = dayOfWeek z := by
  unfold dayOfWeek
  omega

private theorem isWeekday_add_seven (z i : Nat) :
    isWeekday (z + 7 * i) = isWeekday z := by
  unfold isWeekday
  rw [dayOfWeek_add_seven]

private def firstWeekdayOffset (z : Nat) : Nat :=
  let dow := dayOfWeek z
  if dow = 0 then 1
  else if dow = 6 then 2
  else 0

private theorem firstWeekdayOffset_le_two (z : Nat) : firstWeekdayOffset z ≤ 2 := by
  unfold firstWeekdayOffset
  dsimp only
  split
  · omega
  · split <;> omega

private theorem isWeekday_firstWeekdayOffset (z : Nat) :
    isWeekday (z + firstWeekdayOffset z) = true := by
  unfold firstWeekdayOffset isWeekday dayOfWeek
  dsimp only
  have hMod : (z + 3) % 7 < 7 := Nat.mod_lt _ (by omega)
  split
  · rename_i h0
    have : (z + 1 + 3) % 7 = 1 := by omega
    simp [this]
  · rename_i h0
    split
    · rename_i h6
      have : (z + 2 + 3) % 7 = 1 := by omega
      simp [this]
    · rename_i h6
      have h1 : (z + 3) % 7 ≠ 0 := h0
      have h2 : (z + 3) % 7 ≠ 6 := h6
      simp [h1, h2]

private theorem map_linear_nodup (w : Nat) : ∀ n : Nat,
    ((List.range n).map (fun i => w + 7 * i)).Nodup := by
  intro n
  exact List.Pairwise.map (fun i => w + 7 * i) (fun {a b} hne hEq => hne (by omega)) List.nodup_range

private theorem exists_working_day_within (holDays : List Nat) (start : Nat) :
    ∃ k, k ≤ 7 * holDays.length + 2 ∧ isWorkingDay holDays (start + k) = true := by
  let off := firstWeekdayOffset start
  let w := start + off
  let candidates := (List.range (holDays.length + 1)).map (fun i => w + 7 * i)
  have hNodup : candidates.Nodup := map_linear_nodup w (holDays.length + 1)
  have hLen : holDays.length < candidates.length := by
    simp [candidates]
  obtain ⟨x, hxMem, hxNotIn⟩ := exists_not_mem_of_nodup_longer hNodup hLen
  simp only [candidates, List.mem_map, List.mem_range] at hxMem
  obtain ⟨i, hiLt, rfl⟩ := hxMem
  have hOff : off ≤ 2 := firstWeekdayOffset_le_two start
  have hWk : isWeekday (w + 7 * i) = true := by
    rw [isWeekday_add_seven]
    exact isWeekday_firstWeekdayOffset start
  have hNotHol : holDays.contains (w + 7 * i) = false := by
    cases hC : holDays.contains (w + 7 * i) with
    | false => rfl
    | true => exact absurd (List.contains_iff_mem.mp hC) hxNotIn
  refine ⟨off + 7 * i, by omega, ?_⟩
  unfold isWorkingDay
  have hEq : start + (off + 7 * i) = w + 7 * i := by omega
  rw [hEq, hWk, hNotHol]
  rfl

private theorem advance_fuel_mono (holDays : List Nat) :
    ∀ {f1 f2 c r acc p},
      f1 ≤ f2 →
      advanceWorkingDaysFuel holDays f1 c r acc = some p →
      advanceWorkingDaysFuel holDays f2 c r acc = some p
  | 0, f2, c, 0, acc, p, _, h => by
    cases f2 <;> simpa [advanceWorkingDaysFuel] using h
  | 0, _, _, _ + 1, _, _, _, h => by simp [advanceWorkingDaysFuel] at h
  | _ + 1, 0, _, _, _, _, hLe, _ => by omega
  | f1 + 1, f2 + 1, c, 0, acc, p, _, h => by
    simpa [advanceWorkingDaysFuel] using h
  | f1 + 1, f2 + 1, c, r + 1, acc, p, hLe, h => by
    unfold advanceWorkingDaysFuel at h ⊢
    dsimp only at h ⊢
    split at h <;> simp_all
    · exact advance_fuel_mono holDays (by omega) h
    · exact advance_fuel_mono holDays (by omega) h

private theorem advance_find_next_or_done (holDays : List Nat) :
    ∀ (k f cur rem remFuel : Nat) (skippedRev : List Nat),
      isWorkingDay holDays (cur + 1 + k) = true →
      (∀ c' acc', ∃ p, advanceWorkingDaysFuel holDays remFuel c' rem acc' = some p) →
      k + 1 + remFuel ≤ f →
      ∃ p, advanceWorkingDaysFuel holDays f cur (rem + 1) skippedRev = some p
  | 0, f, cur, rem, remFuel, skippedRev, hWk, hRem, hBound => by
    cases f with
    | zero => omega
    | succ f' =>
      have hW : isWorkingDay holDays (cur + 1) = true := by simpa using hWk
      unfold advanceWorkingDaysFuel
      dsimp only
      rw [ite_eq_left hW]
      obtain ⟨p, hP⟩ := hRem (cur + 1) skippedRev
      exact ⟨p, advance_fuel_mono holDays (by omega) hP⟩
  | k' + 1, f, cur, rem, remFuel, skippedRev, hWk, hRem, hBound => by
    cases f with
    | zero => omega
    | succ f' =>
      unfold advanceWorkingDaysFuel
      dsimp only
      cases hW : isWorkingDay holDays (cur + 1) with
      | true =>
        obtain ⟨p, hP⟩ := hRem (cur + 1) skippedRev
        exact ⟨p, advance_fuel_mono holDays (by omega) hP⟩
      | false =>
        have hWk' : isWorkingDay holDays (cur + 1 + 1 + k') = true := by
          have : cur + 1 + 1 + k' = cur + 1 + (k' + 1) := by omega
          rw [this]
          exact hWk
        exact advance_find_next_or_done holDays k' f' (cur + 1) rem remFuel ((cur + 1) :: skippedRev)
          hWk' hRem (by omega)

private theorem advanceWorkingDaysFuel_total (holDays : List Nat) :
    ∀ (rem cur : Nat) (skippedRev : List Nat),
      ∃ p, advanceWorkingDaysFuel holDays (defaultWorkingDayFuel holDays rem) cur rem skippedRev = some p
  | 0, cur, skippedRev => ⟨(cur, skippedRev.reverse), by simp [advanceWorkingDaysFuel, defaultWorkingDayFuel]⟩
  | rem + 1, cur, skippedRev => by
    obtain ⟨k, hkLe, hWk⟩ := exists_working_day_within holDays (cur + 1)
    have hRem : ∀ c' acc',
        ∃ p, advanceWorkingDaysFuel holDays (defaultWorkingDayFuel holDays rem) c' rem acc' = some p :=
      fun c' acc' => advanceWorkingDaysFuel_total holDays rem c' acc'
    have hBound : k + 1 + defaultWorkingDayFuel holDays rem ≤ defaultWorkingDayFuel holDays (rem + 1) := by
      unfold defaultWorkingDayFuel
      rw [Nat.add_mul, Nat.one_mul]
      omega
    exact advance_find_next_or_done holDays k (defaultWorkingDayFuel holDays (rem + 1)) cur rem
      (defaultWorkingDayFuel holDays rem) skippedRev hWk hRem hBound

private theorem advance_fuel_spec (holDays : List Nat) :
    ∀ {f cur rem skippedRev finalDay finalSkipped},
      advanceWorkingDaysFuel holDays f cur rem skippedRev = some (finalDay, finalSkipped) →
      (∀ z ∈ skippedRev, isWorkingDay holDays z = false) →
      finalDay + skippedRev.length = cur + rem + finalSkipped.length ∧
      (∀ z ∈ finalSkipped, isWorkingDay holDays z = false) ∧
      (0 < rem → cur < finalDay ∧ isWorkingDay holDays finalDay = true)
  | _, cur, 0, skippedRev, finalDay, finalSkipped, h, hInv => by
    simp [advanceWorkingDaysFuel] at h
    rcases h with ⟨rfl, rfl⟩
    refine ⟨by simp, ?_, ?_⟩
    · intro z hz
      exact hInv z (List.mem_reverse.mp hz)
    · intro hPos; omega
  | 0, _, _ + 1, _, _, _, h, _ => by simp [advanceWorkingDaysFuel] at h
  | f + 1, cur, rem + 1, skippedRev, finalDay, finalSkipped, h, hInv => by
    unfold advanceWorkingDaysFuel at h
    dsimp only at h
    cases hW : isWorkingDay holDays (cur + 1) with
    | true =>
      rw [ite_eq_left hW] at h
      have ⟨hEq, hAll, hPos⟩ := advance_fuel_spec holDays h hInv
      refine ⟨by omega, hAll, fun _ => ?_⟩
      cases rem with
      | zero =>
        simp [advanceWorkingDaysFuel] at h
        rcases h with ⟨rfl, rfl⟩
        exact ⟨by omega, hW⟩
      | succ rem' =>
        have ⟨hLt, hFin⟩ := hPos (Nat.succ_pos rem')
        exact ⟨by omega, hFin⟩
    | false =>
      rw [ite_eq_right (by simp [hW])] at h
      have hInv' : ∀ z ∈ ((cur + 1) :: skippedRev), isWorkingDay holDays z = false := by
        intro z hz
        rcases List.mem_cons.mp hz with rfl | hz'
        · exact hW
        · exact hInv z hz'
      have ⟨hEq, hAll, hPos⟩ := advance_fuel_spec holDays h hInv'
      have ⟨hLt, hFin⟩ := hPos (Nat.succ_pos rem)
      simp only [List.length_cons] at hEq
      exact ⟨by omega, hAll, fun _ => ⟨by omega, hFin⟩⟩

private theorem advance_fuel_pos (holDays : List Nat) :
    ∀ {f cur rem skippedRev finalDay finalSkipped},
      advanceWorkingDaysFuel holDays f cur rem skippedRev = some (finalDay, finalSkipped) →
      0 < rem → cur < finalDay
  | 0, _, _ + 1, _, _, _, h, _ => by simp [advanceWorkingDaysFuel] at h
  | f + 1, cur, rem + 1, skippedRev, finalDay, finalSkipped, h, _ => by
    unfold advanceWorkingDaysFuel at h
    dsimp only at h
    cases hW : isWorkingDay holDays (cur + 1) with
    | true =>
      rw [ite_eq_left hW] at h
      cases rem with
      | zero =>
        simp [advanceWorkingDaysFuel] at h
        omega
      | succ rem' =>
        have hLt := advance_fuel_pos holDays h (Nat.succ_pos rem')
        omega
    | false =>
      rw [ite_eq_right (by simp [hW])] at h
      have hLt := advance_fuel_pos holDays h (Nat.succ_pos rem)
      omega

private theorem advance_fuel_add (holDays : List Nat) :
    ∀ {f cur rem1 rem2 skippedRev d2 s2},
      advanceWorkingDaysFuel holDays f cur (rem1 + rem2) skippedRev = some (d2, s2) →
      ∃ d1 s1,
        advanceWorkingDaysFuel holDays f cur rem1 skippedRev = some (d1, s1) ∧
        (0 < rem2 → d1 < d2)
  | _, cur, 0, rem2, skippedRev, d2, s2, h =>
    ⟨cur, skippedRev.reverse, by unfold advanceWorkingDaysFuel; rfl, fun hPos =>
      advance_fuel_pos holDays h (by omega)⟩
  | 0, _, rem1 + 1, rem2, _, _, _, h => by
    rw [show rem1 + 1 + rem2 = (rem1 + rem2) + 1 by omega] at h
    simp [advanceWorkingDaysFuel] at h
  | f + 1, cur, rem1 + 1, rem2, skippedRev, d2, s2, h => by
    have hAdd : rem1 + 1 + rem2 = (rem1 + rem2) + 1 := by omega
    rw [hAdd] at h
    unfold advanceWorkingDaysFuel at h ⊢
    dsimp only at h ⊢
    cases hW : isWorkingDay holDays (cur + 1) with
    | true =>
      simp only [hW, ↓reduceIte] at h ⊢
      exact advance_fuel_add holDays h
    | false =>
      simp only [hW, Bool.false_eq_true, ↓reduceIte] at h ⊢
      have hAdd' : (rem1 + rem2) + 1 = (rem1 + 1) + rem2 := by omega
      rw [hAdd'] at h
      exact advance_fuel_add holDays h

private theorem advanceWorkingDays_spec (holDays : List Nat) (start target : Nat) (hPos : 0 < target) :
    let pair := advanceWorkingDays holDays start target
    start < pair.1 ∧
      isWorkingDay holDays pair.1 = true ∧
      (∀ z ∈ pair.2, isWorkingDay holDays z = false) ∧
      pair.1 = start + target + pair.2.length := by
  obtain ⟨⟨d, s⟩, hRun⟩ := advanceWorkingDaysFuel_total holDays target start []
  have hSpec := advance_fuel_spec holDays hRun (fun z hz => nomatch hz)
  have ⟨hLt, hWk⟩ := hSpec.2.2 hPos
  have hEqAdv : advanceWorkingDays holDays start target = (d, s) := by
    unfold advanceWorkingDays
    rw [hRun]
  rw [hEqAdv]
  refine ⟨hLt, hWk, hSpec.2.1, ?_⟩
  have hEq := hSpec.1
  simp only [List.length_nil, Nat.add_zero] at hEq
  exact hEq

private theorem advanceWorkingDays_mono (holDays : List Nat) (start w1 w2 : Nat) (hLe : w1 ≤ w2) :
    (advanceWorkingDays holDays start w1).1 ≤ (advanceWorkingDays holDays start w2).1 := by
  by_cases hEq : w1 = w2
  · subst hEq; exact Nat.le_refl _
  · have hLt : w1 < w2 := Nat.lt_of_le_of_ne hLe hEq
    let diff := w2 - w1
    have hAdd : w2 = w1 + diff := by omega
    obtain ⟨⟨d2, s2⟩, hRun2⟩ := advanceWorkingDaysFuel_total holDays w2 start []
    rw [hAdd] at hRun2
    obtain ⟨d1, s1, hRun1, hLtFn⟩ := advance_fuel_add holDays hRun2
    obtain ⟨⟨d1Def, s1Def⟩, hRun1Def⟩ := advanceWorkingDaysFuel_total holDays w1 start []
    have hFuelLe : defaultWorkingDayFuel holDays w1 ≤ defaultWorkingDayFuel holDays w2 := by
      unfold defaultWorkingDayFuel
      exact Nat.mul_le_mul_right _ (by omega)
    have hRun1Same : advanceWorkingDaysFuel holDays (defaultWorkingDayFuel holDays w2) start w1 [] = some (d1Def, s1Def) :=
      advance_fuel_mono holDays hFuelLe hRun1Def
    have hEq1 : d1Def = d1 := by
      rw [← hAdd] at hRun1
      rw [hRun1Same] at hRun1
      exact congrArg Prod.fst (Option.some.inj hRun1)
    have hAdv1 : (advanceWorkingDays holDays start w1).1 = d1Def := by
      unfold advanceWorkingDays
      rw [hRun1Def]
    have hAdv2 : (advanceWorkingDays holDays start w2).1 = d2 := by
      unfold advanceWorkingDays
      rw [hAdd, hRun2]
    have hStrict : d1 < d2 := hLtFn (by omega)
    rw [hAdv1, hAdv2, hEq1]
    omega

/-! ## Public Theorems (Cap. 652 CISPO) -/

/-- Main-contract cascade invariance: changing `isSubcontract` or `subcontractValueCents` never
    alters coverage, exclusion reasons, threshold checks, s. 17 voiding, response/payment caps,
    set-off bars, or any statutory deadline clock. -/
theorem cispo_subcontract_cascade_invariance
    (inp : CispoInput) (hols : List Nat) (isSub' : Bool) (subVal' : Nat) :
    let inp' := { inp with isSubcontract := isSub', subcontractValueCents := subVal' }
    let r := evalCispo inp hols
    let r' := evalCispo inp' hols
    r'.mainContractThresholdCents = r.mainContractThresholdCents ∧
      r'.meetsMainContractThreshold = r.meetsMainContractThreshold ∧
      r'.exclusionReasons = r.exclusionReasons ∧
      r'.cap652Applies = r.cap652Applies ∧
      r'.conditionalPaymentClauseVoid = r.conditionalPaymentClauseVoid ∧
      r'.conditionalPaymentClauseEnforceable = r.conditionalPaymentClauseEnforceable ∧
      r'.paymentDeadlineDays = r.paymentDeadlineDays ∧
      r'.paymentDeadlineDay = r.paymentDeadlineDay ∧
      r'.paymentResponseDeadlineDays = r.paymentResponseDeadlineDays ∧
      r'.paymentResponseDeadlineDay = r.paymentResponseDeadlineDay ∧
      r'.paymentResponseTimely = r.paymentResponseTimely ∧
      r'.setoffPermittedInAdjudication = r.setoffPermittedInAdjudication ∧
      r'.adjudicationInitiationDeadlineDay = r.adjudicationInitiationDeadlineDay ∧
      r'.anbAppointmentDeadlineDay = r.anbAppointmentDeadlineDay ∧
      r'.determinationDeadlineDay = r.determinationDeadlineDay ∧
      r'.adjudicatedPaymentDeadlineDay = r.adjudicatedPaymentDeadlineDay ∧
      r'.setAsideDeadlineDay = r.setAsideDeadlineDay ∧
      r'.suspensionNoticeValid = r.suspensionNoticeValid ∧
      r'.earliestSuspensionDay = r.earliestSuspensionDay := by
  simp [evalCispo, computeExclusionReasons]

/-- Statutory payment and response ceilings: progress payment deadline is always <= 60 calendar
    days, payment response deadline is always <= 30 calendar days and <= payment deadline, and
    adjudication initiation falls 28 calendar days after the payment deadline. -/
theorem cispo_response_deadline_le_30d_and_payment_deadline (inp : CispoInput) (hols : List Nat) :
    let r := evalCispo inp hols
    r.paymentDeadlineDays ≤ progressPaymentMaxDays ∧
      r.paymentResponseDeadlineDays ≤ paymentResponseMaxDays ∧
      r.paymentResponseDeadlineDays ≤ r.paymentDeadlineDays ∧
      r.paymentResponseDeadlineDay ≤ r.paymentDeadlineDay ∧
      r.adjudicationInitiationDeadlineDay = r.paymentDeadlineDay + adjudicationInitiationDays := by
  simp only [evalCispo]
  have hPay : Nat.min inp.contractPaymentDays progressPaymentMaxDays ≤ progressPaymentMaxDays :=
    Nat.min_le_right _ _
  have hResp30 :
      Nat.min (Nat.min inp.contractResponseDays (Nat.min inp.contractPaymentDays progressPaymentMaxDays))
        paymentResponseMaxDays ≤ paymentResponseMaxDays :=
    Nat.min_le_right _ _
  have hRespPay :
      Nat.min (Nat.min inp.contractResponseDays (Nat.min inp.contractPaymentDays progressPaymentMaxDays))
        paymentResponseMaxDays ≤ Nat.min inp.contractPaymentDays progressPaymentMaxDays :=
    Nat.le_trans (Nat.min_le_left _ _) (Nat.min_le_right _ _)
  exact ⟨hPay, hResp30, hRespPay, Nat.add_le_add_left hRespPay _, trivial⟩

/-- s. 17 prohibition of conditional payment clauses: in any covered contract containing a
    pay-when-paid / pay-if-paid clause, the clause is void and unenforceable regardless of whether
    the upstream party is insolvent or bankrupt. -/
theorem cispo_pay_when_paid_void_under_insolvency
    (inp : CispoInput) (hols : List Nat) (insolvent' : Bool)
    (hApplies : (evalCispo inp hols).cap652Applies = true)
    (hClause : inp.hasConditionalPaymentClause = true) :
    let r := evalCispo { inp with upstreamPartyInsolvent := insolvent' } hols
    r.cap652Applies = true ∧
      r.conditionalPaymentClauseVoid = true ∧
      r.conditionalPaymentClauseEnforceable = false := by
  have hEmpty : (computeExclusionReasons inp).isEmpty = true := by
    simpa [evalCispo] using hApplies
  have hExcl' : computeExclusionReasons { inp with upstreamPartyInsolvent := insolvent' } =
      computeExclusionReasons inp := by
    simp [computeExclusionReasons]
  have hNil : computeExclusionReasons inp = [] := List.isEmpty_iff.mp hEmpty
  simp only [evalCispo]
  rw [hExcl', hNil, hClause]
  simp

/-- s. 20 bar on set-offs: whenever Cap. 652 applies and no payment response is served (or any
    response is untimely), `paymentResponseTimely = false` and `setoffPermittedInAdjudication = false`. -/
theorem cispo_no_response_bars_setoff (inp : CispoInput) (hols : List Nat)
    (hApplies : (evalCispo inp hols).cap652Applies = true) :
    let r := evalCispo inp hols
    (inp.paymentResponseServed = false →
      r.paymentResponseTimely = false ∧ r.setoffPermittedInAdjudication = false) ∧
    (r.paymentResponseTimely = false →
      r.setoffPermittedInAdjudication = false) := by
  simp only [evalCispo] at hApplies ⊢
  constructor
  · intro hNotServed
    simp [hApplies, hNotServed]
  · intro hUntimely
    simp [hApplies] at hUntimely ⊢
    exact hUntimely

/-- Exact working-day clock accounting: ANB appointment (7wd from adjudication anchor), adjudication
    determination (55wd + agreed extension from ANB appointment deadline), and suspension notice
    (5wd from suspension anchor) each strictly advance past their anchor day, land on a HK working
    day, skip only non-working days, and satisfy
    `deadlineDay = anchorDay + windowWorkingDays + skippedDays.length`. -/
theorem cispo_working_day_clock_accounting (inp : CispoInput) (hols : List Nat) :
    let r := evalCispo inp hols
    (r.adjudicationAnchorDay < r.anbAppointmentDeadlineDay ∧
      isWorkingDay hols r.anbAppointmentDeadlineDay = true ∧
      (∀ z ∈ r.anbSkippedDays, isWorkingDay hols z = false) ∧
      r.anbAppointmentDeadlineDay = r.adjudicationAnchorDay + anbAppointmentWorkingDays + r.anbSkippedDays.length) ∧
    (r.anbAppointmentDeadlineDay < r.determinationDeadlineDay ∧
      isWorkingDay hols r.determinationDeadlineDay = true ∧
      (∀ z ∈ r.determinationSkippedDays, isWorkingDay hols z = false) ∧
      r.determinationDeadlineDay = r.anbAppointmentDeadlineDay + r.determinationWorkingDays + r.determinationSkippedDays.length) ∧
    (r.suspensionAnchorDay < r.earliestSuspensionDay ∧
      isWorkingDay hols r.earliestSuspensionDay = true ∧
      (∀ z ∈ r.suspensionSkippedDays, isWorkingDay hols z = false) ∧
      r.earliestSuspensionDay = r.suspensionAnchorDay + suspensionNoticeMinWorkingDays + r.suspensionSkippedDays.length) := by
  simp only [evalCispo]
  refine ⟨?_, ?_, ?_⟩
  · exact advanceWorkingDays_spec hols _ anbAppointmentWorkingDays (by unfold anbAppointmentWorkingDays; omega)
  · exact advanceWorkingDays_spec hols _ (baseDeterminationWorkingDays + inp.agreedExtensionWorkingDays)
      (by unfold baseDeterminationWorkingDays; omega)
  · exact advanceWorkingDays_spec hols _ suspensionNoticeMinWorkingDays (by unfold suspensionNoticeMinWorkingDays; omega)

/-- Monotonicity of agreed s. 42 determination extensions: increasing `agreedExtensionWorkingDays`
    never moves the adjudication determination deadline earlier. -/
theorem cispo_working_day_extension_monotone
    (inp : CispoInput) (hols : List Nat) (ext1 ext2 : Nat) (hLe : ext1 ≤ ext2) :
    (evalCispo { inp with agreedExtensionWorkingDays := ext1 } hols).determinationDeadlineDay ≤
      (evalCispo { inp with agreedExtensionWorkingDays := ext2 } hols).determinationDeadlineDay := by
  simp only [evalCispo]
  exact advanceWorkingDays_mono hols _ (baseDeterminationWorkingDays + ext1)
    (baseDeterminationWorkingDays + ext2) (by omega)

/-- Private-sector existing-building carve-out vs. public / Sch. 3 bodies: any existing-building
    exclusion carves out private-sector contracts, while public / Sch. 3 specified bodies remain
    completely unaffected by `siteWorkExclusion`. -/
theorem cispo_private_existing_residential_excluded_public_unaffected
    (inp : CispoInput) (hols : List Nat) (excl' : SiteWorkExclusion) :
    (inp.ownerType = .privateSector → inp.siteWorkExclusion ≠ .none →
      let r := evalCispo inp hols
      r.cap652Applies = false ∧ "private_sector_existing_building_exclusion" ∈ r.exclusionReasons) ∧
    (inp.ownerType = .publicOrSch3Specified →
      let r := evalCispo inp hols
      let r' := evalCispo { inp with siteWorkExclusion := excl' } hols
      r'.cap652Applies = r.cap652Applies ∧ r'.exclusionReasons = r.exclusionReasons) := by
  constructor
  · intro hPriv hNe
    have hBeq : (inp.siteWorkExclusion != .none) = true := by
      cases hEx : inp.siteWorkExclusion <;> simp_all
    simp [evalCispo, computeExclusionReasons, hPriv, hBeq]
  · intro hPub
    simp [evalCispo, computeExclusionReasons, hPub]

/-- ss. 57-61 dual-notice suspension gate: a valid suspension notice requires Cap. 652 to apply
    AND written notice to both the paying party and the site owner. -/
theorem cispo_suspension_requires_dual_notice (inp : CispoInput) (hols : List Nat) :
    let r := evalCispo inp hols
    r.suspensionNoticeValid =
      (r.cap652Applies && inp.suspensionNoticeToPayingParty && inp.suspensionNoticeToSiteOwner) ∧
    (inp.suspensionNoticeToPayingParty = false → r.suspensionNoticeValid = false) ∧
    (inp.suspensionNoticeToSiteOwner = false → r.suspensionNoticeValid = false) := by
  simp only [evalCispo]
  refine ⟨trivial, ?_, ?_⟩
  · intro h; simp [h]
  · intro h; simp [h]

/-! ## CLI -/

def cispoLeanTheorems : List String := [
  "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_subcontract_cascade_invariance",
  "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_response_deadline_le_30d_and_payment_deadline",
  "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_pay_when_paid_void_under_insolvency",
  "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_no_response_bars_setoff",
  "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_working_day_clock_accounting",
  "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_working_day_extension_monotone",
  "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_private_existing_residential_excluded_public_unaffected",
  "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_suspension_requires_dual_notice"
]

private def jOptStr : Option String → String
  | some s => jStr s
  | Option.none => "null"

private def isPlainDigits (s : String) : Bool :=
  !s.isEmpty && s.all Char.isDigit

private def parseIsoExact (label s : String) : Except String YMD :=
  match s.splitOn "-" with
  | [yStr, mStr, dStr] =>
    if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
        isPlainDigits yStr && isPlainDigits mStr && isPlainDigits dStr then
      match parseISO s with
      | some d => .ok d
      | Option.none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"
    else
      .error s!"Invalid YYYY-MM-DD date for {label}: {s}"
  | _ => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseOptIso (label s : String) : Except String (Option YMD) :=
  if s == "none" then
    .ok Option.none
  else do
    let d ← parseIsoExact label s
    return some d

private def parseBoolStrict (label s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {label}: {s} (expected true or false)"

private def parseBoundedNat (label s : String) (minVal maxVal : Nat) : Except String Nat := do
  if !isPlainDigits s then
    throw s!"{label} must be a non-negative integer: {s}"
  let some n := s.toNat?
    | throw s!"{label} must be a non-negative integer: {s}"
  if n < minVal || n > maxVal then
    throw s!"{label} must be in {minVal}..{maxVal}."
  return n

private def parseCategory (s : String) : Except String MainContractCategory :=
  match s with
  | "construction_works" => .ok .constructionWorks
  | "supply_related_goods_or_services" => .ok .supplyRelatedGoodsOrServices
  | _ => .error s!"Unsupported main_contract_category: {s}"

private def parseOwnerType (s : String) : Except String OwnerType :=
  match s with
  | "public_or_sch3_specified" => .ok .publicOrSch3Specified
  | "private_sector" => .ok .privateSector
  | _ => .error s!"Unsupported owner_type: {s}"

private def parseSiteExclusion (s : String) : Except String SiteWorkExclusion :=
  match s with
  | "none" => .ok .none
  | "existing_residential_unit" => .ok .existingResidentialUnit
  | "common_parts_existing_residential" => .ok .commonPartsExistingResidential
  | "minor_non_residential_no_ba_approval" => .ok .minorNonResidentialNoBaApproval
  | _ => .error s!"Unsupported site_work_exclusion: {s}"

private def parseHolidayCsv (csv : String) : Except String (List Nat) := do
  if csv == "none" then
    return []
  let parts := csv.splitOn ","
  let dates ← parts.mapM (fun tok => parseIsoExact "holidays_csv" tok)
  return dates.map toDayNum

/-- `hk-rules cap652-cispo` CLI evaluating Cap. 652 CISPO deterministically (23 positional args). -/
def evalCispoCli (args : List String) : Except String String := do
  match args with
  | [mainDateStr, catStr, mainValStr, isSubStr, subValStr, ownerStr, siteExclStr,
     empStr, nonValStr, condClauseStr, insolvStr,
     claimDateStr, payDaysStr, respDaysStr, respServedStr, respDateStr,
     adjNoticeDateStr, extDaysStr, detDateStr,
     suspDateStr, suspToPayStr, suspToOwnerStr, holCsv] =>
    let mainDate ← parseIsoExact "main_contract_date" mainDateStr
    let cat ← parseCategory catStr
    let mainVal ← parseBoundedNat "main_contract_value_cents" mainValStr 0 maxAmountCents
    let isSub ← parseBoolStrict "is_subcontract" isSubStr
    let subVal ← parseBoundedNat "subcontract_value_cents" subValStr 0 maxAmountCents
    let owner ← parseOwnerType ownerStr
    let siteExcl ← parseSiteExclusion siteExclStr
    let isEmp ← parseBoolStrict "is_employment_contract" empStr
    let isNonVal ← parseBoolStrict "is_non_value_referenced_consideration" nonValStr
    let hasCond ← parseBoolStrict "has_conditional_payment_clause" condClauseStr
    let isInsolv ← parseBoolStrict "upstream_party_insolvent" insolvStr
    let claimDate ← parseIsoExact "payment_claim_date" claimDateStr
    let payDays ← parseBoundedNat "contract_payment_days" payDaysStr 1 maxContractDays
    let respDays ← parseBoundedNat "contract_response_days" respDaysStr 1 maxContractDays
    let respServed ← parseBoolStrict "payment_response_served" respServedStr
    let respDate? ← parseOptIso "payment_response_date" respDateStr
    match respDate? with
    | some rd =>
      if rd.toKey < claimDate.toKey then
        throw "payment_response_date cannot precede payment_claim_date."
    | Option.none => pure ()
    let adjNoticeDate? ← parseOptIso "adjudication_notice_date" adjNoticeDateStr
    let extDays ← parseBoundedNat "agreed_extension_working_days" extDaysStr 0 maxExtensionWorkingDays
    let detDate? ← parseOptIso "adjudication_determination_date" detDateStr
    let suspDate? ← parseOptIso "suspension_notice_date" suspDateStr
    let suspToPay ← parseBoolStrict "suspension_notice_to_paying_party" suspToPayStr
    let suspToOwner ← parseBoolStrict "suspension_notice_to_site_owner" suspToOwnerStr
    let holDays ← parseHolidayCsv holCsv
    let inp : CispoInput := {
      mainContractDate := mainDate
      mainContractCategory := cat
      mainContractValueCents := mainVal
      isSubcontract := isSub
      subcontractValueCents := subVal
      ownerType := owner
      siteWorkExclusion := siteExcl
      isEmploymentContract := isEmp
      isNonValueReferencedConsideration := isNonVal
      hasConditionalPaymentClause := hasCond
      upstreamPartyInsolvent := isInsolv
      paymentClaimDate := claimDate
      contractPaymentDays := payDays
      contractResponseDays := respDays
      paymentResponseServed := respServed
      paymentResponseDate? := respDate?
      adjudicationNoticeDate? := adjNoticeDate?
      agreedExtensionWorkingDays := extDays
      adjudicationDeterminationDate? := detDate?
      suspensionNoticeDate? := suspDate?
      suspensionNoticeToPayingParty := suspToPay
      suspensionNoticeToSiteOwner := suspToOwner
    }
    let r := evalCispo inp holDays
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr cispoRuleId),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("main_contract_date", jStr mainDate.toISO),
      ("main_contract_category", jStr cat.toSlug),
      ("main_contract_value_cents", jNat mainVal),
      ("is_subcontract", jBool isSub),
      ("subcontract_value_cents", jNat subVal),
      ("owner_type", jStr owner.toSlug),
      ("site_work_exclusion", jStr siteExcl.toSlug),
      ("is_employment_contract", jBool isEmp),
      ("is_non_value_referenced_consideration", jBool isNonVal),
      ("has_conditional_payment_clause", jBool hasCond),
      ("upstream_party_insolvent", jBool isInsolv),
      ("payment_claim_date", jStr claimDate.toISO),
      ("contract_payment_days", jNat payDays),
      ("contract_response_days", jNat respDays),
      ("payment_response_served", jBool respServed),
      ("payment_response_date", jOptStr (respDate?.map YMD.toISO)),
      ("adjudication_notice_date", jOptStr (adjNoticeDate?.map YMD.toISO)),
      ("agreed_extension_working_days", jNat extDays),
      ("adjudication_determination_date", jOptStr (detDate?.map YMD.toISO)),
      ("suspension_notice_date", jOptStr (suspDate?.map YMD.toISO)),
      ("suspension_notice_to_paying_party", jBool suspToPay),
      ("suspension_notice_to_site_owner", jBool suspToOwner),
      ("main_contract_threshold_cents", jNat r.mainContractThresholdCents),
      ("meets_main_contract_threshold", jBool r.meetsMainContractThreshold),
      ("cascade_covered", jBool r.cascadeCovered),
      ("exclusion_reasons", jArr (r.exclusionReasons.map jStr)),
      ("cap652_applies", jBool r.cap652Applies),
      ("conditional_payment_clause_void", jBool r.conditionalPaymentClauseVoid),
      ("conditional_payment_clause_enforceable", jBool r.conditionalPaymentClauseEnforceable),
      ("payment_deadline_days", jNat r.paymentDeadlineDays),
      ("payment_deadline_date", jStr (fromDayNum r.paymentDeadlineDay).toISO),
      ("payment_response_deadline_days", jNat r.paymentResponseDeadlineDays),
      ("payment_response_deadline_date", jStr (fromDayNum r.paymentResponseDeadlineDay).toISO),
      ("payment_response_timely", jBool r.paymentResponseTimely),
      ("setoff_permitted_in_adjudication", jBool r.setoffPermittedInAdjudication),
      ("adjudication_initiation_calendar_days", jNat adjudicationInitiationDays),
      ("adjudication_initiation_deadline_date", jStr (fromDayNum r.adjudicationInitiationDeadlineDay).toISO),
      ("adjudication_anchor_date", jStr (fromDayNum r.adjudicationAnchorDay).toISO),
      ("anb_appointment_working_days", jNat anbAppointmentWorkingDays),
      ("anb_appointment_deadline_date", jStr (fromDayNum r.anbAppointmentDeadlineDay).toISO),
      ("anb_skipped_non_working_days", jArr (r.anbSkippedDays.map (fun d => jStr (fromDayNum d).toISO))),
      ("adjudication_determination_working_days", jNat r.determinationWorkingDays),
      ("adjudication_determination_deadline_date", jStr (fromDayNum r.determinationDeadlineDay).toISO),
      ("determination_skipped_non_working_days", jArr (r.determinationSkippedDays.map (fun d => jStr (fromDayNum d).toISO))),
      ("adjudication_determination_anchor_date", jStr (fromDayNum r.determinationAnchorDay).toISO),
      ("adjudicated_amount_payment_calendar_days", jNat adjudicatedPaymentDays),
      ("adjudicated_amount_payment_deadline_date", jStr (fromDayNum r.adjudicatedPaymentDeadlineDay).toISO),
      ("set_aside_application_calendar_days", jNat setAsideApplicationDays),
      ("set_aside_application_deadline_date", jStr (fromDayNum r.setAsideDeadlineDay).toISO),
      ("suspension_notice_anchor_date", jStr (fromDayNum r.suspensionAnchorDay).toISO),
      ("suspension_notice_min_working_days", jNat suspensionNoticeMinWorkingDays),
      ("suspension_notice_valid", jBool r.suspensionNoticeValid),
      ("earliest_suspension_date", jStr (fromDayNum r.earliestSuspensionDay).toISO),
      ("suspension_skipped_non_working_days", jArr (r.suspensionSkippedDays.map (fun d => jStr (fromDayNum d).toISO))),
      ("lean_theorems", jArr (cispoLeanTheorems.map jStr))
    ]
  | _ => .error "Usage: hk-rules cap652-cispo <23 positional args>"

private def runCispoCli (args : List String) : IO UInt32 := do
  match evalCispoCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap652-cispo", runCispoCli)
]

end HKRules.Rules.Cap652.CispoPaymentSecurity
