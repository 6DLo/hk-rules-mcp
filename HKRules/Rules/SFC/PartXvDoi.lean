/-
  HKRules.Rules.SFC.PartXvDoi
  Clean-room formalization of the Securities and Futures Ordinance (Cap. 571) Part XV
  Disclosure of Interests rules (s.310, s.313, s.315, s.325, s.341, s.347, s.348),
  mirroring `eval_cap571_doi` in `hk_rules_mcp/rules/cap571_part_xv_doi.py`:
  - 5% substantial shareholder long-interest threshold (exact cross-multiplication & truncated
    whole-percentage bands `floor(shares * 100 / issued_voting_shares)`)
  - Non-netting of long and short positions
  - 1% short-position threshold gated strictly on holding a >= 5% long interest
  - Unrestricted director / chief executive Form 3A sensitivity (no 5% / 1% floor)
  - Form 1 (individual), Form 2 (corporate), and Form 3A (director/CE) routing
  - 3 business-day (ongoing) vs. 10 business-day (initial notification) deadline walk over
    weekdays excluding pinned HK public holidays

  Every exported theorem is stated about `evalDoi` (or its exact helper definitions), the
  function called by the `hk-rules cap571-doi` CLI.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.SFC.PartXvDoi

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum dayOfWeek)

/-! ## Parameters -/

def doiRuleId : String := "sfo.cap571.part_xv_disclosure_of_interests"

/-- Cap. 571 Part XV commencement date: 1 April 2003. -/
def commencementDate : YMD := { year := 2003, month := 4, day := 1 }

/-- Input guard matching `MAX_SHARE_COUNT` in Python. -/
def maxShareCount : Nat := 1000000000000000

def percentageScale : Nat := 100
def longThresholdPct : Nat := 5
def shortThresholdPct : Nat := 1
def standardFilingBusinessDays : Nat := 3
def initialNotificationBusinessDays : Nat := 10

/-! ## Inputs -/

inductive HolderCapacity where
  | substantialShareholder
  | directorOrChiefExecutive
  deriving Repr, DecidableEq

def HolderCapacity.toSlug : HolderCapacity → String
  | .substantialShareholder => "substantial_shareholder"
  | .directorOrChiefExecutive => "director_or_chief_executive"

inductive HolderEntityType where
  | corporate
  | individual
  deriving Repr, DecidableEq

def HolderEntityType.toSlug : HolderEntityType → String
  | .corporate => "corporate"
  | .individual => "individual"

structure DoiInput where
  relevantEventDate : YMD
  holderCapacity : HolderCapacity := .substantialShareholder
  holderEntityType : HolderEntityType := .corporate
  isInitialNotification : Bool := false
  issuedVotingShares : Nat
  preLongShares : Nat
  postLongShares : Nat
  preShortShares : Nat := 0
  postShortShares : Nat := 0
  natureOfLongInterestChanged : Bool := false
  deriving Repr, DecidableEq

structure DoiResult where
  preLongPctBand : Nat
  postLongPctBand : Nat
  preShortPctBand : Nat
  postShortPctBand : Nat
  preIsSubstantial : Bool
  postIsSubstantial : Bool
  preHasNotifiableShort : Bool
  postHasNotifiableShort : Bool
  longTriggerReasons : List String
  shortTriggerReasons : List String
  longDisclosureRequired : Bool
  shortDisclosureRequired : Bool
  filingRequired : Bool
  diForm : String
  businessDaysWindow : Nat
  eventDay : Nat
  deadlineDay : Nat
  skippedDays : List Nat
  deriving Repr, DecidableEq

/-! ## Calendar & Business-Day Walk -/

/-- Monday through Friday (`dayOfWeek` returns `0 = Sunday`, `6 = Saturday`). -/
def isWeekday (z : Nat) : Bool :=
  let dow := dayOfWeek z
  dow != 0 && dow != 6

/-- A Hong Kong business day for Part XV is a weekday not in the gazetted public holiday list. -/
def isBusinessDay (holDays : List Nat) (z : Nat) : Bool :=
  isWeekday z && !(holDays.contains z)

/-- Advance `rem` business days strictly after `cur`, recording skipped non-business days. -/
def advanceBusinessDaysFuel (holDays : List Nat) :
    Nat → Nat → Nat → List Nat → Option (Nat × List Nat)
  | _, cur, 0, skippedRev => some (cur, skippedRev.reverse)
  | 0, _, _ + 1, _ => none
  | fuel + 1, cur, rem + 1, skippedRev =>
    let next := cur + 1
    if isBusinessDay holDays next then
      advanceBusinessDaysFuel holDays fuel next rem skippedRev
    else
      advanceBusinessDaysFuel holDays fuel next (rem + 1) (next :: skippedRev)

/-- Sufficient fuel for any `holDays : List Nat` and `target : Nat` (proven total below). -/
def defaultBusinessDayFuel (holDays : List Nat) (target : Nat) : Nat :=
  target * (7 * holDays.length + 3)

/-- Total business-day advancement function matching the Python `while` loop identically. -/
def advanceBusinessDays (holDays : List Nat) (start target : Nat) : Nat × List Nat :=
  match advanceBusinessDaysFuel holDays (defaultBusinessDayFuel holDays target) start target [] with
  | some pair => pair
  | none => (start, [])

/-! ## Evaluator -/

def pctBand (shares issued : Nat) : Nat :=
  (shares * percentageScale) / issued

def isSubstantial (shares issued : Nat) : Bool :=
  decide (shares * percentageScale ≥ longThresholdPct * issued)

def hasSubstantialShort (shares issued : Nat) : Bool :=
  decide (shares * percentageScale ≥ shortThresholdPct * issued)

def diFormFor (capacity : HolderCapacity) (entityType : HolderEntityType) : String :=
  match capacity, entityType with
  | .directorOrChiefExecutive, _ => "Form_3A"
  | .substantialShareholder, .corporate => "Form_2"
  | .substantialShareholder, .individual => "Form_1"

def evalDoi (inp : DoiInput) (holidayDays : List Nat) : DoiResult :=
  let n := inp.issuedVotingShares
  let preLongBand := pctBand inp.preLongShares n
  let postLongBand := pctBand inp.postLongShares n
  let preShortBand := pctBand inp.preShortShares n
  let postShortBand := pctBand inp.postShortShares n
  let preSub := isSubstantial inp.preLongShares n
  let postSub := isSubstantial inp.postLongShares n
  let (preShortNotif, postShortNotif, longReasons, shortReasons) :=
    match inp.holderCapacity with
    | .substantialShareholder =>
      let preNS := preSub && hasSubstantialShort inp.preShortShares n
      let postNS := postSub && hasSubstantialShort inp.postShortShares n
      let lr :=
        if inp.isInitialNotification then
          if postSub then ["initial_5pct_notifiable_interest"] else []
        else
          (if !preSub && postSub then ["acquired_5pct_notifiable_interest"] else []) ++
          (if preSub && !postSub then ["ceased_5pct_notifiable_interest"] else []) ++
          (if preSub && postSub && postLongBand != preLongBand then ["crossed_whole_pct_long_band"] else []) ++
          (if postSub && inp.natureOfLongInterestChanged then ["changed_nature_of_long_interest"] else [])
      let sr :=
        if inp.isInitialNotification then
          if postNS then ["initial_1pct_short_position"] else []
        else
          (if !preNS && postNS then ["came_to_have_1pct_short_position"] else []) ++
          (if preNS && !postNS then ["ceased_1pct_short_position"] else []) ++
          (if preNS && postNS && postShortBand != preShortBand then ["crossed_whole_pct_short_band"] else [])
      (preNS, postNS, lr, sr)
    | .directorOrChiefExecutive =>
      let preNS := decide (inp.preShortShares > 0)
      let postNS := decide (inp.postShortShares > 0)
      let lr :=
        if inp.isInitialNotification then
          if inp.postLongShares > 0 then ["initial_director_long_interest"] else []
        else
          if inp.postLongShares != inp.preLongShares || (inp.postLongShares > 0 && inp.natureOfLongInterestChanged) then
            ["director_long_interest_change"]
          else []
      let sr :=
        if inp.isInitialNotification then
          if inp.postShortShares > 0 then ["initial_director_short_position"] else []
        else
          if inp.postShortShares != inp.preShortShares then
            ["director_short_position_change"]
          else []
      (preNS, postNS, lr, sr)
  let longReq := !longReasons.isEmpty
  let shortReq := !shortReasons.isEmpty
  let window := if inp.isInitialNotification then initialNotificationBusinessDays else standardFilingBusinessDays
  let evDay := toDayNum inp.relevantEventDate
  let (deadDay, skipped) := advanceBusinessDays holidayDays evDay window
  {
    preLongPctBand := preLongBand
    postLongPctBand := postLongBand
    preShortPctBand := preShortBand
    postShortPctBand := postShortBand
    preIsSubstantial := preSub
    postIsSubstantial := postSub
    preHasNotifiableShort := preShortNotif
    postHasNotifiableShort := postShortNotif
    longTriggerReasons := longReasons
    shortTriggerReasons := shortReasons
    longDisclosureRequired := longReq
    shortDisclosureRequired := shortReq
    filingRequired := longReq || shortReq
    diForm := diFormFor inp.holderCapacity inp.holderEntityType
    businessDaysWindow := window
    eventDay := evDay
    deadlineDay := deadDay
    skippedDays := skipped
  }

/-! ## Business-Day Totality & Calendar Lemmas -/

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

private theorem exists_business_day_within (holDays : List Nat) (start : Nat) :
    ∃ k, k ≤ 7 * holDays.length + 2 ∧ isBusinessDay holDays (start + k) = true := by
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
  unfold isBusinessDay
  have hEq : start + (off + 7 * i) = w + 7 * i := by omega
  rw [hEq, hWk, hNotHol]
  rfl

private theorem advance_fuel_mono (holDays : List Nat) :
    ∀ {f1 f2 c r acc p},
      f1 ≤ f2 →
      advanceBusinessDaysFuel holDays f1 c r acc = some p →
      advanceBusinessDaysFuel holDays f2 c r acc = some p
  | 0, f2, c, 0, acc, p, _, h => by
    cases f2 <;> simpa [advanceBusinessDaysFuel] using h
  | 0, _, _, _ + 1, _, _, _, h => by simp [advanceBusinessDaysFuel] at h
  | _ + 1, 0, _, _, _, _, hLe, _ => by omega
  | f1 + 1, f2 + 1, c, 0, acc, p, _, h => by
    simpa [advanceBusinessDaysFuel] using h
  | f1 + 1, f2 + 1, c, r + 1, acc, p, hLe, h => by
    unfold advanceBusinessDaysFuel at h ⊢
    dsimp only at h ⊢
    split at h <;> simp_all
    · exact advance_fuel_mono holDays (by omega) h
    · exact advance_fuel_mono holDays (by omega) h

private theorem advance_find_next_or_done (holDays : List Nat) :
    ∀ (k f cur rem remFuel : Nat) (skippedRev : List Nat),
      isBusinessDay holDays (cur + 1 + k) = true →
      (∀ c' acc', ∃ p, advanceBusinessDaysFuel holDays remFuel c' rem acc' = some p) →
      k + 1 + remFuel ≤ f →
      ∃ p, advanceBusinessDaysFuel holDays f cur (rem + 1) skippedRev = some p
  | 0, f, cur, rem, remFuel, skippedRev, hBiz, hRem, hBound => by
    cases f with
    | zero => omega
    | succ f' =>
      have hB : isBusinessDay holDays (cur + 1) = true := by simpa using hBiz
      unfold advanceBusinessDaysFuel
      dsimp only
      rw [ite_eq_left hB]
      obtain ⟨p, hP⟩ := hRem (cur + 1) skippedRev
      exact ⟨p, advance_fuel_mono holDays (by omega) hP⟩
  | k' + 1, f, cur, rem, remFuel, skippedRev, hBiz, hRem, hBound => by
    cases f with
    | zero => omega
    | succ f' =>
      unfold advanceBusinessDaysFuel
      dsimp only
      cases hB : isBusinessDay holDays (cur + 1) with
      | true =>
        obtain ⟨p, hP⟩ := hRem (cur + 1) skippedRev
        exact ⟨p, advance_fuel_mono holDays (by omega) hP⟩
      | false =>
        have hBiz' : isBusinessDay holDays (cur + 1 + 1 + k') = true := by
          have : cur + 1 + 1 + k' = cur + 1 + (k' + 1) := by omega
          rw [this]
          exact hBiz
        exact advance_find_next_or_done holDays k' f' (cur + 1) rem remFuel ((cur + 1) :: skippedRev)
          hBiz' hRem (by omega)

private theorem advanceBusinessDaysFuel_total (holDays : List Nat) :
    ∀ (rem cur : Nat) (skippedRev : List Nat),
      ∃ p, advanceBusinessDaysFuel holDays (defaultBusinessDayFuel holDays rem) cur rem skippedRev = some p
  | 0, cur, skippedRev => ⟨(cur, skippedRev.reverse), by simp [advanceBusinessDaysFuel, defaultBusinessDayFuel]⟩
  | rem + 1, cur, skippedRev => by
    obtain ⟨k, hkLe, hBiz⟩ := exists_business_day_within holDays (cur + 1)
    have hRem : ∀ c' acc',
        ∃ p, advanceBusinessDaysFuel holDays (defaultBusinessDayFuel holDays rem) c' rem acc' = some p :=
      fun c' acc' => advanceBusinessDaysFuel_total holDays rem c' acc'
    have hBound : k + 1 + defaultBusinessDayFuel holDays rem ≤ defaultBusinessDayFuel holDays (rem + 1) := by
      unfold defaultBusinessDayFuel
      rw [Nat.add_mul, Nat.one_mul]
      omega
    exact advance_find_next_or_done holDays k (defaultBusinessDayFuel holDays (rem + 1)) cur rem
      (defaultBusinessDayFuel holDays rem) skippedRev hBiz hRem hBound

private theorem advance_fuel_spec (holDays : List Nat) :
    ∀ {f cur rem skippedRev finalDay finalSkipped},
      advanceBusinessDaysFuel holDays f cur rem skippedRev = some (finalDay, finalSkipped) →
      (∀ z ∈ skippedRev, isBusinessDay holDays z = false) →
      finalDay + skippedRev.length = cur + rem + finalSkipped.length ∧
      (∀ z ∈ finalSkipped, isBusinessDay holDays z = false) ∧
      (0 < rem → cur < finalDay ∧ isBusinessDay holDays finalDay = true)
  | _, cur, 0, skippedRev, finalDay, finalSkipped, h, hInv => by
    simp [advanceBusinessDaysFuel] at h
    rcases h with ⟨rfl, rfl⟩
    refine ⟨by simp, ?_, ?_⟩
    · intro z hz
      exact hInv z (List.mem_reverse.mp hz)
    · intro hPos; omega
  | 0, _, _ + 1, _, _, _, h, _ => by simp [advanceBusinessDaysFuel] at h
  | f + 1, cur, rem + 1, skippedRev, finalDay, finalSkipped, h, hInv => by
    unfold advanceBusinessDaysFuel at h
    dsimp only at h
    cases hB : isBusinessDay holDays (cur + 1) with
    | true =>
      rw [ite_eq_left hB] at h
      have ⟨hEq, hAll, hPos⟩ := advance_fuel_spec holDays h hInv
      refine ⟨by omega, hAll, fun _ => ?_⟩
      cases rem with
      | zero =>
        simp [advanceBusinessDaysFuel] at h
        rcases h with ⟨rfl, rfl⟩
        exact ⟨by omega, hB⟩
      | succ rem' =>
        have ⟨hLt, hFin⟩ := hPos (Nat.succ_pos rem')
        exact ⟨by omega, hFin⟩
    | false =>
      rw [ite_eq_right (by simp [hB])] at h
      have hInv' : ∀ z ∈ ((cur + 1) :: skippedRev), isBusinessDay holDays z = false := by
        intro z hz
        rcases List.mem_cons.mp hz with rfl | hz'
        · exact hB
        · exact hInv z hz'
      have ⟨hEq, hAll, hPos⟩ := advance_fuel_spec holDays h hInv'
      have ⟨hLt, hFin⟩ := hPos (Nat.succ_pos rem)
      simp only [List.length_cons] at hEq
      exact ⟨by omega, hAll, fun _ => ⟨by omega, hFin⟩⟩

private theorem advance_fuel_pos (holDays : List Nat) :
    ∀ {f cur rem skippedRev finalDay finalSkipped},
      advanceBusinessDaysFuel holDays f cur rem skippedRev = some (finalDay, finalSkipped) →
      0 < rem → cur < finalDay
  | 0, _, _ + 1, _, _, _, h, _ => by simp [advanceBusinessDaysFuel] at h
  | f + 1, cur, rem + 1, skippedRev, finalDay, finalSkipped, h, _ => by
    unfold advanceBusinessDaysFuel at h
    dsimp only at h
    cases hB : isBusinessDay holDays (cur + 1) with
    | true =>
      rw [ite_eq_left hB] at h
      cases rem with
      | zero =>
        simp [advanceBusinessDaysFuel] at h
        omega
      | succ rem' =>
        have hLt := advance_fuel_pos holDays h (Nat.succ_pos rem')
        omega
    | false =>
      rw [ite_eq_right (by simp [hB])] at h
      have hLt := advance_fuel_pos holDays h (Nat.succ_pos rem)
      omega

private theorem advance_fuel_add (holDays : List Nat) :
    ∀ {f cur rem1 rem2 skippedRev d2 s2},
      advanceBusinessDaysFuel holDays f cur (rem1 + rem2) skippedRev = some (d2, s2) →
      ∃ d1 s1,
        advanceBusinessDaysFuel holDays f cur rem1 skippedRev = some (d1, s1) ∧
        (0 < rem2 → d1 < d2)
  | _, cur, 0, rem2, skippedRev, d2, s2, h =>
    ⟨cur, skippedRev.reverse, by unfold advanceBusinessDaysFuel; rfl, fun hPos =>
      advance_fuel_pos holDays h (by omega)⟩
  | 0, _, rem1 + 1, rem2, _, _, _, h => by
    rw [show rem1 + 1 + rem2 = (rem1 + rem2) + 1 by omega] at h
    simp [advanceBusinessDaysFuel] at h
  | f + 1, cur, rem1 + 1, rem2, skippedRev, d2, s2, h => by
    have hAdd : rem1 + 1 + rem2 = (rem1 + rem2) + 1 := by omega
    rw [hAdd] at h
    unfold advanceBusinessDaysFuel at h ⊢
    dsimp only at h ⊢
    cases hB : isBusinessDay holDays (cur + 1) with
    | true =>
      simp only [hB, ↓reduceIte] at h ⊢
      exact advance_fuel_add holDays h
    | false =>
      simp only [hB, Bool.false_eq_true, ↓reduceIte] at h ⊢
      have hAdd' : (rem1 + rem2) + 1 = (rem1 + 1) + rem2 := by omega
      rw [hAdd'] at h
      exact advance_fuel_add holDays h

/-! ## Public Theorems (Cap. 571 Part XV) -/

/-- Truncated integer percentage bands match exact cross-multiplication thresholds for 5% long and 1% short. -/
theorem long_and_short_thresholds_iff_pct_band (shares issued : Nat) (hIssued : 0 < issued) :
    (isSubstantial shares issued = true ↔ longThresholdPct ≤ pctBand shares issued) ∧
      (hasSubstantialShort shares issued = true ↔ shortThresholdPct ≤ pctBand shares issued) := by
  unfold isSubstantial hasSubstantialShort pctBand longThresholdPct shortThresholdPct percentageScale
  simp only [decide_eq_true_eq]
  constructor
  · exact ⟨fun h => Nat.le_div_iff_mul_le hIssued |>.mpr h,
           fun h => Nat.le_div_iff_mul_le hIssued |>.mp h⟩
  · exact ⟨fun h => Nat.le_div_iff_mul_le hIssued |>.mpr h,
           fun h => Nat.le_div_iff_mul_le hIssued |>.mp h⟩

/-- Long and short positions are never netted: changing short shares never alters long bands,
    substantial-shareholder status, long trigger reasons, long disclosure requirement, or form routing. -/
theorem long_short_netting_prohibited_invariance
    (inp : DoiInput) (hols : List Nat) (preShort' postShort' : Nat) :
    let inp' := { inp with preShortShares := preShort', postShortShares := postShort' }
    let r := evalDoi inp hols
    let r' := evalDoi inp' hols
    r'.preLongPctBand = r.preLongPctBand ∧
      r'.postLongPctBand = r.postLongPctBand ∧
      r'.preIsSubstantial = r.preIsSubstantial ∧
      r'.postIsSubstantial = r.postIsSubstantial ∧
      r'.longTriggerReasons = r.longTriggerReasons ∧
      r'.longDisclosureRequired = r.longDisclosureRequired ∧
      r'.diForm = r.diForm := by
  cases hCap : inp.holderCapacity <;> simp [evalDoi, hCap]

/-- Silent intra-band accumulation: for an ongoing substantial shareholder with unchanged nature and
    short position, staying in the same truncated whole-percentage band (e.g. 5.12% -> 5.9999%)
    triggers zero filing. -/
theorem intra_band_accumulation_no_filing
    (inp : DoiInput) (hols : List Nat)
    (hCap : inp.holderCapacity = .substantialShareholder)
    (hOngoing : inp.isInitialNotification = false)
    (hPreSub : isSubstantial inp.preLongShares inp.issuedVotingShares = true)
    (hPostSub : isSubstantial inp.postLongShares inp.issuedVotingShares = true)
    (hSameBand : pctBand inp.preLongShares inp.issuedVotingShares = pctBand inp.postLongShares inp.issuedVotingShares)
    (hNature : inp.natureOfLongInterestChanged = false)
    (hSameShort : inp.preShortShares = inp.postShortShares) :
    let r := evalDoi inp hols
    r.longTriggerReasons = [] ∧
      r.shortTriggerReasons = [] ∧
      r.filingRequired = false := by
  simp [evalDoi, hCap, hOngoing, hPreSub, hPostSub, hSameBand, hNature, hSameShort]

/-- For substantial shareholders, 1% short-position disclosure is strictly gated on holding >= 5% long.
    Without a substantial long interest, any short position is non-notifiable and triggers no filing. -/
theorem short_position_gated_strictly_on_substantial_long
    (inp : DoiInput) (hols : List Nat)
    (hCap : inp.holderCapacity = .substantialShareholder)
    (hPostBelow : inp.postLongShares * percentageScale < longThresholdPct * inp.issuedVotingShares) :
    let r := evalDoi inp hols
    r.postHasNotifiableShort = false ∧
      (inp.preLongShares * percentageScale < longThresholdPct * inp.issuedVotingShares →
        r.preHasNotifiableShort = false ∧
          r.shortTriggerReasons = [] ∧
          r.shortDisclosureRequired = false ∧
          r.longTriggerReasons = [] ∧
          r.filingRequired = false) := by
  have hPostFalse : isSubstantial inp.postLongShares inp.issuedVotingShares = false := by
    unfold isSubstantial
    simp [Nat.not_le.mpr hPostBelow]
  refine ⟨by simp [evalDoi, hCap, hPostFalse], fun hPreBelow => ?_⟩
  have hPreFalse : isSubstantial inp.preLongShares inp.issuedVotingShares = false := by
    unfold isSubstantial
    simp [Nat.not_le.mpr hPreBelow]
  cases hInit : inp.isInitialNotification <;>
    simp [evalDoi, hCap, hPreFalse, hPostFalse, hInit]

/-- An ongoing substantial shareholder crossing between distinct whole-percentage long bands
    must file a long disclosure. -/
theorem substantial_band_crossing_triggers_long_filing
    (inp : DoiInput) (hols : List Nat)
    (hCap : inp.holderCapacity = .substantialShareholder)
    (hOngoing : inp.isInitialNotification = false)
    (hPreSub : isSubstantial inp.preLongShares inp.issuedVotingShares = true)
    (hPostSub : isSubstantial inp.postLongShares inp.issuedVotingShares = true)
    (hCross : pctBand inp.postLongShares inp.issuedVotingShares ≠ pctBand inp.preLongShares inp.issuedVotingShares) :
    let r := evalDoi inp hols
    "crossed_whole_pct_long_band" ∈ r.longTriggerReasons ∧
      r.longDisclosureRequired = true ∧
      r.filingRequired = true := by
  simp [evalDoi, hCap, hOngoing, hPreSub, hPostSub, hCross]

/-- Directors and chief executives always route to Form_3A with no 5% long or 1% short floor:
    any positive initial interest or any ongoing share-count change triggers disclosure. -/
theorem director_form3a_unrestricted_sensitivity (inp : DoiInput) (hols : List Nat)
    (hCap : inp.holderCapacity = .directorOrChiefExecutive) :
    let r := evalDoi inp hols
    r.diForm = "Form_3A" ∧
      (inp.isInitialNotification = true → inp.postLongShares > 0 →
        "initial_director_long_interest" ∈ r.longTriggerReasons ∧ r.filingRequired = true) ∧
      (inp.isInitialNotification = true → inp.postShortShares > 0 →
        "initial_director_short_position" ∈ r.shortTriggerReasons ∧ r.filingRequired = true) ∧
      (inp.isInitialNotification = false → inp.postLongShares ≠ inp.preLongShares →
        "director_long_interest_change" ∈ r.longTriggerReasons ∧ r.filingRequired = true) ∧
      (inp.isInitialNotification = false → inp.postShortShares ≠ inp.preShortShares →
        "director_short_position_change" ∈ r.shortTriggerReasons ∧ r.filingRequired = true) := by
  refine ⟨by simp [evalDoi, diFormFor, hCap], ?_, ?_, ?_, ?_⟩
  · intro hInit hPos
    simp [evalDoi, hCap, hInit, hPos]
  · intro hInit hPos
    simp [evalDoi, hCap, hInit, hPos]
  · intro hInit hNe
    simp [evalDoi, hCap, hInit, hNe]
  · intro hInit hNe
    simp [evalDoi, hCap, hInit, hNe]

/-- Exhaustive statutory DI form routing: Form_3A for directors/CEs, Form_2 for corporate
    substantial shareholders, and Form_1 for individual substantial shareholders. -/
theorem di_form_routing_exhaustive (inp : DoiInput) (hols : List Nat) :
    (evalDoi inp hols).diForm =
      match inp.holderCapacity, inp.holderEntityType with
      | .directorOrChiefExecutive, _ => "Form_3A"
      | .substantialShareholder, .corporate => "Form_2"
      | .substantialShareholder, .individual => "Form_1" := by
  cases hCap : inp.holderCapacity <;> cases hEnt : inp.holderEntityType <;>
    simp [evalDoi, diFormFor, hCap, hEnt]

/-- Exact deadline accounting: for every event date and holiday list, the deadline strictly
    advances past the event date, lands on a business day, every skipped day is non-business,
    and `deadlineDay = eventDay + businessDaysWindow + skippedDays.length`. -/
theorem doi_deadline_exact_business_day_accounting (inp : DoiInput) (hols : List Nat) :
    let r := evalDoi inp hols
    r.eventDay < r.deadlineDay ∧
      isBusinessDay hols r.deadlineDay = true ∧
      (∀ z ∈ r.skippedDays, isBusinessDay hols z = false) ∧
      r.deadlineDay = r.eventDay + r.businessDaysWindow + r.skippedDays.length := by
  let window := if inp.isInitialNotification then initialNotificationBusinessDays else standardFilingBusinessDays
  let evDay := toDayNum inp.relevantEventDate
  have hWinPos : 0 < window := by
    unfold window initialNotificationBusinessDays standardFilingBusinessDays
    split <;> omega
  obtain ⟨⟨d, s⟩, hRun⟩ := advanceBusinessDaysFuel_total hols window evDay []
  have hSpec := advance_fuel_spec hols hRun (fun z hz => nomatch hz)
  have hEqAdv : advanceBusinessDays hols evDay window = (d, s) := by
    unfold advanceBusinessDays
    rw [hRun]
  have ⟨hLt, hBiz⟩ := hSpec.2.2 hWinPos
  simp only [evalDoi]
  change evDay < (advanceBusinessDays hols evDay window).1 ∧
    isBusinessDay hols (advanceBusinessDays hols evDay window).1 = true ∧
    (∀ z ∈ (advanceBusinessDays hols evDay window).2, isBusinessDay hols z = false) ∧
    (advanceBusinessDays hols evDay window).1 = evDay + window + (advanceBusinessDays hols evDay window).2.length
  rw [hEqAdv]
  refine ⟨hLt, hBiz, hSpec.2.1, ?_⟩
  have hEq := hSpec.1
  simp only [List.length_nil, Nat.add_zero] at hEq
  exact hEq

/-- Initial notifications (10 business days) always produce a strictly later filing deadline
    than ongoing notifications (3 business days) for the same event date and holiday calendar. -/
theorem initial_10bd_deadline_strictly_later_than_3bd (inp : DoiInput) (hols : List Nat) :
    let rStd := evalDoi { inp with isInitialNotification := false } hols
    let rInit := evalDoi { inp with isInitialNotification := true } hols
    rStd.businessDaysWindow = 3 ∧
      rInit.businessDaysWindow = 10 ∧
      rStd.deadlineDay < rInit.deadlineDay := by
  let evDay := toDayNum inp.relevantEventDate
  obtain ⟨⟨dInit, sInit⟩, hInit⟩ := advanceBusinessDaysFuel_total hols initialNotificationBusinessDays evDay []
  have hAdd : initialNotificationBusinessDays = standardFilingBusinessDays + 7 := rfl
  rw [hAdd] at hInit
  obtain ⟨dStd, sStd, hStd, hLtFn⟩ := advance_fuel_add hols hInit
  have hStdDef := advanceBusinessDaysFuel_total hols standardFilingBusinessDays evDay []
  obtain ⟨⟨dStdDef, sStdDef⟩, hStdRun⟩ := hStdDef
  have hFuelLe : defaultBusinessDayFuel hols standardFilingBusinessDays ≤
      defaultBusinessDayFuel hols (standardFilingBusinessDays + 7) := by
    unfold defaultBusinessDayFuel
    exact Nat.mul_le_mul_right _ (by omega)
  have hStdSame : advanceBusinessDaysFuel hols (defaultBusinessDayFuel hols (standardFilingBusinessDays + 7))
      evDay standardFilingBusinessDays [] = some (dStdDef, sStdDef) :=
    advance_fuel_mono hols hFuelLe hStdRun
  have hEqStd : dStdDef = dStd := by
    rw [hStdSame] at hStd
    exact congrArg Prod.fst (Option.some.inj hStd)
  have hAdvStd : (advanceBusinessDays hols evDay standardFilingBusinessDays).1 = dStdDef := by
    unfold advanceBusinessDays
    rw [hStdRun]
  have hAdvInit : (advanceBusinessDays hols evDay initialNotificationBusinessDays).1 = dInit := by
    unfold advanceBusinessDays
    rw [hAdd, hInit]
  have hStrict : dStd < dInit := hLtFn (by omega)
  refine ⟨rfl, rfl, ?_⟩
  simp only [evalDoi]
  change (advanceBusinessDays hols evDay standardFilingBusinessDays).1 <
    (advanceBusinessDays hols evDay initialNotificationBusinessDays).1
  rw [hAdvStd, hAdvInit, hEqStd]
  exact hStrict

/-! ## CLI -/

def doiLeanTheorems : List String := [
  "HKRules.Rules.SFC.PartXvDoi.long_and_short_thresholds_iff_pct_band",
  "HKRules.Rules.SFC.PartXvDoi.long_short_netting_prohibited_invariance",
  "HKRules.Rules.SFC.PartXvDoi.intra_band_accumulation_no_filing",
  "HKRules.Rules.SFC.PartXvDoi.short_position_gated_strictly_on_substantial_long",
  "HKRules.Rules.SFC.PartXvDoi.substantial_band_crossing_triggers_long_filing",
  "HKRules.Rules.SFC.PartXvDoi.director_form3a_unrestricted_sensitivity",
  "HKRules.Rules.SFC.PartXvDoi.di_form_routing_exhaustive",
  "HKRules.Rules.SFC.PartXvDoi.doi_deadline_exact_business_day_accounting",
  "HKRules.Rules.SFC.PartXvDoi.initial_10bd_deadline_strictly_later_than_3bd"
]

private def isPlainDigits (s : String) : Bool :=
  !s.isEmpty && s.all Char.isDigit

private def parseIsoExact (label s : String) : Except String YMD :=
  match s.splitOn "-" with
  | [yStr, mStr, dStr] =>
    if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
        isPlainDigits yStr && isPlainDigits mStr && isPlainDigits dStr then
      match parseISO s with
      | some d => .ok d
      | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"
    else
      .error s!"Invalid YYYY-MM-DD date for {label}: {s}"
  | _ => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseBoolStrict (label s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {label}: {s} (expected true or false)"

private def parseShares (label s : String) (minVal : Nat) : Except String Nat := do
  if !isPlainDigits s then
    throw s!"{label} must be a non-negative integer: {s}"
  let some n := s.toNat?
    | throw s!"{label} must be a non-negative integer: {s}"
  if n < minVal || n > maxShareCount then
    throw s!"{label} must be in {minVal}..{maxShareCount}."
  return n

private def parseCapacity (s : String) : Except String HolderCapacity :=
  match s with
  | "substantial_shareholder" => .ok .substantialShareholder
  | "director_or_chief_executive" => .ok .directorOrChiefExecutive
  | _ => .error s!"Unsupported holder_capacity: {s}"

private def parseEntityType (s : String) : Except String HolderEntityType :=
  match s with
  | "corporate" => .ok .corporate
  | "individual" => .ok .individual
  | _ => .error s!"Unsupported holder_entity_type: {s}"

private def parseHolidayCsv (csv : String) : Except String (List Nat) := do
  if csv == "none" then
    return []
  let parts := csv.splitOn ","
  let dates ← parts.mapM (fun tok => parseIsoExact "holidays_csv" tok)
  return dates.map toDayNum

/-- `hk-rules cap571-doi <event_date> <capacity> <entity_type> <is_initial> <issued> <pre_long> <post_long> <pre_short> <post_short> <nature_changed> <holidays_csv|none>`. -/
def evalDoiCli
    (dateStr capStr entStr initStr issuedStr preLongStr postLongStr preShortStr postShortStr natureStr holCsv : String) :
    Except String String := do
  let evDate ← parseIsoExact "relevant_event_date" dateStr
  if evDate.toKey < commencementDate.toKey then
    throw "relevant_event_date must be >= 2003-04-01 (Cap. 571 Part XV commencement)."
  let cap ← parseCapacity capStr
  let ent ← parseEntityType entStr
  let isInit ← parseBoolStrict "is_initial_notification" initStr
  let issued ← parseShares "issued_voting_shares" issuedStr 1
  let preLong ← parseShares "pre_long_shares" preLongStr 0
  let postLong ← parseShares "post_long_shares" postLongStr 0
  let preShort ← parseShares "pre_short_shares" preShortStr 0
  let postShort ← parseShares "post_short_shares" postShortStr 0
  if preLong > issued then
    throw s!"pre_long_shares ({preLong}) cannot exceed issued_voting_shares ({issued})."
  if postLong > issued then
    throw s!"post_long_shares ({postLong}) cannot exceed issued_voting_shares ({issued})."
  if preShort > issued then
    throw s!"pre_short_shares ({preShort}) cannot exceed issued_voting_shares ({issued})."
  if postShort > issued then
    throw s!"post_short_shares ({postShort}) cannot exceed issued_voting_shares ({issued})."
  let natureChanged ← parseBoolStrict "nature_of_long_interest_changed" natureStr
  let holDays ← parseHolidayCsv holCsv
  let inp : DoiInput := {
    relevantEventDate := evDate
    holderCapacity := cap
    holderEntityType := ent
    isInitialNotification := isInit
    issuedVotingShares := issued
    preLongShares := preLong
    postLongShares := postLong
    preShortShares := preShort
    postShortShares := postShort
    natureOfLongInterestChanged := natureChanged
  }
  let r := evalDoi inp holDays
  return jObj [
    ("ok", jBool true),
    ("rule_id", jStr doiRuleId),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("relevant_event_date", jStr evDate.toISO),
    ("holder_capacity", jStr cap.toSlug),
    ("holder_entity_type", jStr ent.toSlug),
    ("is_initial_notification", jBool isInit),
    ("issued_voting_shares", jNat issued),
    ("pre_long_shares", jNat preLong),
    ("post_long_shares", jNat postLong),
    ("pre_short_shares", jNat preShort),
    ("post_short_shares", jNat postShort),
    ("nature_of_long_interest_changed", jBool natureChanged),
    ("long_short_netting_prohibited", jBool true),
    ("pre_long_pct_band", jNat r.preLongPctBand),
    ("post_long_pct_band", jNat r.postLongPctBand),
    ("pre_short_pct_band", jNat r.preShortPctBand),
    ("post_short_pct_band", jNat r.postShortPctBand),
    ("pre_is_substantial", jBool r.preIsSubstantial),
    ("post_is_substantial", jBool r.postIsSubstantial),
    ("pre_has_notifiable_short", jBool r.preHasNotifiableShort),
    ("post_has_notifiable_short", jBool r.postHasNotifiableShort),
    ("long_trigger_reasons", jArr (r.longTriggerReasons.map jStr)),
    ("short_trigger_reasons", jArr (r.shortTriggerReasons.map jStr)),
    ("long_disclosure_required", jBool r.longDisclosureRequired),
    ("short_disclosure_required", jBool r.shortDisclosureRequired),
    ("filing_required", jBool r.filingRequired),
    ("di_form", jStr r.diForm),
    ("business_days_window", jNat r.businessDaysWindow),
    ("filing_deadline_date", jStr (fromDayNum r.deadlineDay).toISO),
    ("skipped_non_business_days", jArr (r.skippedDays.map (fun d => jStr (fromDayNum d).toISO))),
    ("lean_theorems", jArr (doiLeanTheorems.map jStr))
  ]

private def runDoiCli (args : List String) : IO UInt32 := do
  match args with
  | [dateStr, capStr, entStr, initStr, issuedStr, preLongStr, postLongStr, preShortStr, postShortStr, natureStr, holCsv] =>
    match evalDoiCli dateStr capStr entStr initStr issuedStr preLongStr postLongStr preShortStr postShortStr natureStr holCsv with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules cap571-doi <event_date> <capacity> <entity_type> <is_initial> <issued> <pre_long> <post_long> <pre_short> <post_short> <nature_changed> <holidays_csv|none>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap571-doi", runDoiCli)
]

end HKRules.Rules.SFC.PartXvDoi
