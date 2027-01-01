/-
  HKRules.Rules.SFC.ShortPositionReporting
  Clean-room formalization of the Securities and Futures (Short Position Reporting) Rules
  (Cap. 571AJ) and associated penalty ceilings (Cap. 571AH), mirroring
  `eval_cap571aj_short_position` in `hk_rules_mcp/rules/cap571aj_short_position_reporting.py`:
  - Net short position value `(short - long) * closing_price_cents` (floored at 0)
  - Lower-of trigger for specified shares: >= 0.02% of issued shares (2 / 10000) OR
    >= HK$30,000,000 (3,000,000,000 HK cents), with exact crossover at HK$150B market cap
  - Collective investment scheme (CIS) routing: not covered before 2017-03-15; flat HK$30M
    threshold from 2017-03-15 onward
  - 2-business-day weekly reporting deadline (r. 4(2)) vs. 1-business-day contingency daily
    reporting deadline (r. 7 Gazette notice requiring >= 24 hours prior publication)
  - HK public-holiday rollover over weekdays excluding pinned holidays
  - Penalty ceilings under Cap. 571AH: indictment Level 6 HK$100,000 / 24 months;
    summary Level 3 HK$10,000 / 6 months
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.SFC.PartXvDoi

namespace HKRules.Rules.SFC.ShortPositionReporting

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum dayOfWeek)
open HKRules.Rules.SFC.PartXvDoi (isWeekday isBusinessDay advanceBusinessDays advanceBusinessDaysFuel defaultBusinessDayFuel)

/-! ## Parameters -/

def sprRuleId : String := "sfo.cap571aj.short_position_reporting"

def commencementDate : YMD := { year := 2012, month := 6, day := 18 }
def expansionDate : YMD := { year := 2017, month := 3, day := 15 }

def maxShareCount : Nat := 1000000000000000
def maxPriceCents : Nat := 1000000000000
def maxGazetteHours : Nat := 8760

def pctThresholdBps : Nat := 2
def pctDenomBps : Nat := 10000
def valueThresholdCents : Nat := 3000000000

def weeklyReportingBusinessDays : Nat := 2
def contingencyDailyBusinessDays : Nat := 1
def gazetteNoticeMinHours : Nat := 24

def penaltyIndictmentMaxFineCents : Nat := 10000000
def penaltyIndictmentMaxImprisonmentMonths : Nat := 24
def penaltySummaryMaxFineCents : Nat := 1000000
def penaltySummaryMaxImprisonmentMonths : Nat := 6

/-! ## Inputs & Outputs -/

inductive InstrumentType where
  | specifiedShares
  | collectiveInvestmentScheme
  deriving Repr, DecidableEq

def InstrumentType.toSlug : InstrumentType → String
  | .specifiedShares => "specified_shares"
  | .collectiveInvestmentScheme => "collective_investment_scheme"

structure SprInput where
  reportingDay : YMD
  instrumentType : InstrumentType := .specifiedShares
  issuedShares : Nat := 0
  shortShares : Nat
  longShares : Nat := 0
  closingPriceCents : Nat
  contingencyDailyMode : Bool := false
  gazetteNoticeHoursBefore : Nat := 24
  deriving Repr, DecidableEq

structure SprResult where
  effectiveRegime : String
  cisCoveredUnderRegime : Bool
  netShortShares : Nat
  netShortValueCents : Nat
  marketCapCents : Nat
  pctThresholdMinShares : Nat
  pctThresholdMinCents : Nat
  meetsPctThreshold : Bool
  meetsValueThreshold : Bool
  bindingThreshold : String
  reportable : Bool
  gazetteNoticeValid : Bool
  dailyModeActive : Bool
  reportingMode : String
  businessDaysWindow : Nat
  startDay : Nat
  deadlineDay : Nat
  skippedDays : List Nat
  deriving Repr, DecidableEq

/-! ## Core Computations -/

def netShortSharesOf (shortShares longShares : Nat) : Nat :=
  shortShares - longShares

def netShortValueOf (shortShares longShares closingPriceCents : Nat) : Nat :=
  netShortSharesOf shortShares longShares * closingPriceCents

def ceilDiv (num denom : Nat) : Nat :=
  (num + (denom - 1)) / denom

def meetsPctThresholdOf (netShortShares issuedShares : Nat) : Bool :=
  decide (netShortShares * pctDenomBps ≥ issuedShares * pctThresholdBps)

def meetsValueThresholdOf (netShortValueCents : Nat) : Bool :=
  decide (netShortValueCents ≥ valueThresholdCents)

def bindingThresholdSpecified (marketCapCents : Nat) : String :=
  let pctScaled := marketCapCents * pctThresholdBps
  let valScaled := valueThresholdCents * pctDenomBps
  if pctScaled < valScaled then
    "pct_0_02_issued_shares"
  else if pctScaled > valScaled then
    "value_30m_hkd"
  else
    "tie_pct_and_value_30m"

def gazetteNoticeValidOf (contingencyDailyMode : Bool) (hoursBefore : Nat) : Bool :=
  (!contingencyDailyMode) || decide (hoursBefore ≥ gazetteNoticeMinHours)

def dailyModeActiveOf (contingencyDailyMode : Bool) (hoursBefore : Nat) : Bool :=
  contingencyDailyMode && gazetteNoticeValidOf contingencyDailyMode hoursBefore

def evalSpr (inp : SprInput) (holidayDays : List Nat) : SprResult :=
  let cisCovered := decide (inp.reportingDay.toKey ≥ expansionDate.toKey)
  let regime :=
    if cisCovered then "expanded_designated_securities_2017"
    else "initial_specified_shares_2012"
  let netShares := netShortSharesOf inp.shortShares inp.longShares
  let netVal := netShares * inp.closingPriceCents
  let mktCap := inp.issuedShares * inp.closingPriceCents
  let (pctMinShares, pctMinCents, meetsPct, meetsVal, binding, reportable) :=
    match inp.instrumentType with
    | .specifiedShares =>
      let minS := ceilDiv (inp.issuedShares * pctThresholdBps) pctDenomBps
      let minC := ceilDiv (mktCap * pctThresholdBps) pctDenomBps
      let mp := meetsPctThresholdOf netShares inp.issuedShares
      let mv := meetsValueThresholdOf netVal
      (minS, minC, mp, mv, bindingThresholdSpecified mktCap, mp || mv)
    | .collectiveInvestmentScheme =>
      let mv := meetsValueThresholdOf netVal
      if cisCovered then
        (0, 0, false, mv, "value_30m_cis_flat", mv)
      else
        (0, 0, false, mv, "cis_not_covered_pre_2017", false)
  let noticeValid := gazetteNoticeValidOf inp.contingencyDailyMode inp.gazetteNoticeHoursBefore
  let dailyActive := dailyModeActiveOf inp.contingencyDailyMode inp.gazetteNoticeHoursBefore
  let bdWindow := if dailyActive then contingencyDailyBusinessDays else weeklyReportingBusinessDays
  let repMode :=
    if dailyActive then "daily_contingency_r7"
    else if inp.contingencyDailyMode then "weekly_standard_r4_2_invalid_notice"
    else "weekly_standard_r4_2"
  let startDay := toDayNum inp.reportingDay
  let (deadlineDay, skippedDays) := advanceBusinessDays holidayDays startDay bdWindow
  {
    effectiveRegime := regime
    cisCoveredUnderRegime := cisCovered
    netShortShares := netShares
    netShortValueCents := netVal
    marketCapCents := mktCap
    pctThresholdMinShares := pctMinShares
    pctThresholdMinCents := pctMinCents
    meetsPctThreshold := meetsPct
    meetsValueThreshold := meetsVal
    bindingThreshold := binding
    reportable := reportable
    gazetteNoticeValid := noticeValid
    dailyModeActive := dailyActive
    reportingMode := repMode
    businessDaysWindow := bdWindow
    startDay := startDay
    deadlineDay := deadlineDay
    skippedDays := skippedDays
  }

/-! ## Helper Lemmas for Business-Day Walk -/

private theorem length_le_of_nodup_subset : ∀ {l ys : List Nat},
    l.Nodup → (∀ x ∈ l, x ∈ ys) → l.length ≤ ys.length
  | [], _, _, _ => Nat.zero_le _
  | a :: t, ys, hNodup, hSub => by
    have ⟨hNotMem, hNodupT⟩ := List.nodup_cons.mp hNodup
    have hMem : a ∈ ys := hSub a List.mem_cons_self
    have hSubErase : ∀ x ∈ t, x ∈ ys.erase a := by
      intro x hx
      have hne : x ≠ a := fun hEq => hNotMem (hEq ▸ hx)
      exact (List.mem_erase_of_ne hne).mpr (hSub x (List.mem_cons_of_mem a hx))
    have hLenT := length_le_of_nodup_subset hNodupT hSubErase
    have hEraseLen : (ys.erase a).length + 1 = ys.length :=
      List.length_erase_of_mem hMem ▸ Nat.sub_add_cancel (List.length_pos_of_mem hMem)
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
      ⟨x, (Classical.not_imp.mp hx).1, (Classical.not_imp.mp hx).2⟩

private theorem isWeekday_add_seven (z i : Nat) :
    isWeekday (z + 7 * i) = isWeekday z := by
  unfold isWeekday dayOfWeek
  have hMod : (z + 7 * i + 3) % 7 = (z + 3) % 7 := by omega
  simp [hMod]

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
      simp [h0, h6]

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
  have hLen : holDays.length < candidates.length := by simp [candidates]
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
  | 0, f2, c, 0, acc, p, _, h => by cases f2 <;> simpa [advanceBusinessDaysFuel] using h
  | 0, _, _, _ + 1, _, _, _, h => by simp [advanceBusinessDaysFuel] at h
  | _ + 1, 0, _, _, _, _, hLe, _ => by omega
  | f1 + 1, f2 + 1, c, 0, acc, p, _, h => by simpa [advanceBusinessDaysFuel] using h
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
        simp only [↓reduceIte]
        obtain ⟨p, hP⟩ := hRem (cur + 1) skippedRev
        exact ⟨p, advance_fuel_mono holDays (by omega) hP⟩
      | false =>
        simp only [Bool.false_eq_true, ↓reduceIte]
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

private theorem advanceFuel_accounting
    (holDays : List Nat) (fuel cur rem : Nat) (skippedRev : List Nat)
    (endDay : Nat) (skipped : List Nat)
    (h : advanceBusinessDaysFuel holDays fuel cur rem skippedRev = some (endDay, skipped)) :
    endDay = cur + rem + (skipped.length - skippedRev.length) ∧
      skippedRev.length ≤ skipped.length := by
  induction fuel generalizing cur rem skippedRev with
  | zero =>
    cases rem with
    | zero =>
      simp [advanceBusinessDaysFuel] at h
      rcases h with ⟨rfl, rfl⟩
      simp
    | succ r =>
      simp [advanceBusinessDaysFuel] at h
  | succ f ih =>
    cases rem with
    | zero =>
      simp [advanceBusinessDaysFuel] at h
      rcases h with ⟨rfl, rfl⟩
      simp
    | succ r =>
      simp only [advanceBusinessDaysFuel] at h
      by_cases hb : isBusinessDay holDays (cur + 1) = true
      · rw [ite_eq_left hb] at h
        obtain ⟨heq, hle⟩ := ih (cur + 1) r skippedRev h
        omega
      · rw [ite_eq_right hb] at h
        obtain ⟨heq, hle⟩ := ih (cur + 1) (r + 1) ((cur + 1) :: skippedRev) h
        simp only [List.length_cons] at heq hle
        omega

/-! ## Exported General-Property Theorems -/

/-- 1. When long shares cover or exceed short shares, net short shares and value are zero. -/
theorem net_short_zero_when_long_covers_short
    (shortShares longShares closingPriceCents : Nat)
    (hcover : longShares ≥ shortShares) :
    netShortSharesOf shortShares longShares = 0 ∧
      netShortValueOf shortShares longShares closingPriceCents = 0 := by
  unfold netShortSharesOf netShortValueOf
  have hz : shortShares - longShares = 0 := by omega
  simp [netShortSharesOf, hz]

/-- 2. Net short value is monotone in short shares and antitone in long shares. -/
theorem net_short_value_nonneg_and_monotone_in_short
    (s₁ s₂ l₁ l₂ price : Nat)
    (hs : s₁ ≤ s₂) (hl : l₂ ≤ l₁) :
    netShortValueOf s₁ l₁ price ≤ netShortValueOf s₂ l₂ price := by
  unfold netShortValueOf netShortSharesOf
  have hsub : s₁ - l₁ ≤ s₂ - l₂ := by omega
  exact Nat.mul_le_mul_right price hsub

/-- 3. Exact cross-multiplied 0.02% threshold matches ceiling division with zero rounding drift. -/
theorem pct_threshold_iff_exact_cross_mult (netShortShares issuedShares : Nat) :
    meetsPctThresholdOf netShortShares issuedShares = true ↔
      netShortShares ≥ ceilDiv (issuedShares * pctThresholdBps) pctDenomBps := by
  unfold meetsPctThresholdOf ceilDiv pctDenomBps pctThresholdBps
  simp only [decide_eq_true_eq]
  omega

/-- 4. For specified shares, reportability is the exact OR of the 0.02% and HK$30M thresholds,
    and 0.02% binds strictly below HK$150B market cap while HK$30M binds strictly above HK$150B. -/
theorem specified_shares_lower_of_threshold_iff
    (inp : SprInput) (holidayDays : List Nat)
    (hspec : inp.instrumentType = .specifiedShares) :
    let r := evalSpr inp holidayDays
    (r.reportable = (r.meetsPctThreshold || r.meetsValueThreshold)) ∧
      (r.marketCapCents * pctThresholdBps < valueThresholdCents * pctDenomBps →
        r.bindingThreshold = "pct_0_02_issued_shares") ∧
      (r.marketCapCents * pctThresholdBps > valueThresholdCents * pctDenomBps →
        r.bindingThreshold = "value_30m_hkd") := by
  simp only [evalSpr, hspec, bindingThresholdSpecified]
  refine ⟨by simp, ?_, ?_⟩
  · intro hlt
    rw [ite_eq_left hlt]
  · intro hgt
    have hnotlt : ¬(inp.issuedShares * inp.closingPriceCents * pctThresholdBps < valueThresholdCents * pctDenomBps) := by omega
    rw [ite_eq_right hnotlt, ite_eq_left hgt]

/-- 5. Collective investment schemes (ETFs/REITs) are not covered before 2017-03-15 and are
    subject to the flat HK$30M threshold (independent of issuedShares) from 2017-03-15 onward. -/
theorem cis_pre_2017_not_covered_and_flat_30m_post_2017
    (inp : SprInput) (holidayDays : List Nat)
    (hcis : inp.instrumentType = .collectiveInvestmentScheme) :
    let r := evalSpr inp holidayDays
    (inp.reportingDay.toKey < expansionDate.toKey →
      r.cisCoveredUnderRegime = false ∧ r.reportable = false ∧
        r.bindingThreshold = "cis_not_covered_pre_2017") ∧
    (inp.reportingDay.toKey ≥ expansionDate.toKey →
      r.cisCoveredUnderRegime = true ∧ r.meetsPctThreshold = false ∧
        r.bindingThreshold = "value_30m_cis_flat" ∧
        r.reportable = decide (r.netShortValueCents ≥ valueThresholdCents)) := by
  simp only [evalSpr, hcis, meetsValueThresholdOf]
  constructor
  · intro hpre
    have hf : decide (inp.reportingDay.toKey ≥ expansionDate.toKey) = false := by
      simp only [decide_eq_false_iff_not]; omega
    simp [hf]
  · intro hpost
    have ht : decide (inp.reportingDay.toKey ≥ expansionDate.toKey) = true := by
      simp only [decide_eq_true_eq]; omega
    simp [ht]

/-- 6. Contingency 1-business-day daily reporting activates iff contingency mode is true AND
    the Gazette notice was published at least 24 hours before the effective time. -/
theorem daily_contingency_requires_24h_gazette_notice
    (contingencyDailyMode : Bool) (hoursBefore : Nat) :
    dailyModeActiveOf contingencyDailyMode hoursBefore = true ↔
      contingencyDailyMode = true ∧ hoursBefore ≥ gazetteNoticeMinHours := by
  cases contingencyDailyMode <;> simp [dailyModeActiveOf, gazetteNoticeValidOf]

/-- 7. A valid 1-business-day contingency deadline is strictly earlier than the standard
    2-business-day weekly deadline for every reporting day and holiday calendar. -/
theorem daily_1bd_deadline_strictly_earlier_than_weekly_2bd
    (inp : SprInput) (holidayDays : List Nat) :
    (advanceBusinessDays holidayDays (toDayNum inp.reportingDay) contingencyDailyBusinessDays).1 <
      (advanceBusinessDays holidayDays (toDayNum inp.reportingDay) weeklyReportingBusinessDays).1 := by
  unfold advanceBusinessDays contingencyDailyBusinessDays weeklyReportingBusinessDays
  obtain ⟨⟨d2, s2⟩, h2⟩ := advanceBusinessDaysFuel_total holidayDays 2 (toDayNum inp.reportingDay) []
  rw [h2]
  have h2' : advanceBusinessDaysFuel holidayDays (defaultBusinessDayFuel holidayDays 2)
      (toDayNum inp.reportingDay) (1 + 1) [] = some (d2, s2) := h2
  obtain ⟨d1, s1, h1Big, hLt⟩ := advance_fuel_add holidayDays h2'
  obtain ⟨⟨d1s, s1s⟩, h1Small⟩ := advanceBusinessDaysFuel_total holidayDays 1 (toDayNum inp.reportingDay) []
  have hLeFuel : defaultBusinessDayFuel holidayDays 1 ≤ defaultBusinessDayFuel holidayDays 2 := by
    unfold defaultBusinessDayFuel; omega
  have h1Eq := advance_fuel_mono holidayDays hLeFuel h1Small
  rw [h1Eq] at h1Big
  have hdEq : d1s = d1 := by
    injection h1Big with hPair
    exact congrArg Prod.fst hPair
  rw [h1Small]
  simp only
  rw [hdEq]
  exact hLt (by omega)

/-- 8. Every filing deadline equals reportingDay + businessDaysWindow + skippedDays.length. -/
theorem spr_deadline_exact_business_day_accounting
    (inp : SprInput) (holidayDays : List Nat) :
    let r := evalSpr inp holidayDays
    r.deadlineDay = r.startDay + r.businessDaysWindow + r.skippedDays.length := by
  dsimp only [evalSpr]
  generalize (if dailyModeActiveOf inp.contingencyDailyMode inp.gazetteNoticeHoursBefore = true
              then contingencyDailyBusinessDays else weeklyReportingBusinessDays) = bdWindow
  generalize toDayNum inp.reportingDay = startDay
  unfold advanceBusinessDays
  obtain ⟨⟨endDay, skipped⟩, hsome⟩ := advanceBusinessDaysFuel_total holidayDays bdWindow startDay []
  rw [hsome]
  obtain ⟨heq, _⟩ := advanceFuel_accounting holidayDays (defaultBusinessDayFuel holidayDays bdWindow) startDay bdWindow [] endDay skipped hsome
  simp only [List.length_nil, Nat.sub_zero] at heq
  exact heq

/-- 9. Under positive issued shares (for specified shares) and positive closing price, any
    reportable short position has strictly positive net short value in HK cents. -/
theorem reportable_implies_positive_net_short_value
    (inp : SprInput) (holidayDays : List Nat)
    (hPrice : inp.closingPriceCents > 0)
    (hIssued : inp.instrumentType = .specifiedShares → inp.issuedShares > 0)
    (hRep : (evalSpr inp holidayDays).reportable = true) :
    (evalSpr inp holidayDays).netShortValueCents > 0 := by
  have hnet_pos : netShortSharesOf inp.shortShares inp.longShares > 0 := by
    cases hInst : inp.instrumentType with
    | specifiedShares =>
      have hIss := hIssued hInst
      simp only [evalSpr, hInst, meetsPctThresholdOf, meetsValueThresholdOf,
        Bool.or_eq_true, decide_eq_true_eq] at hRep
      unfold pctDenomBps pctThresholdBps valueThresholdCents at hRep
      rcases hRep with hPct | hVal
      · omega
      · cases hn : netShortSharesOf inp.shortShares inp.longShares with
        | zero =>
          rw [hn, Nat.zero_mul] at hVal
          omega
        | succ _ => omega
    | collectiveInvestmentScheme =>
      simp only [evalSpr, hInst, meetsValueThresholdOf] at hRep
      by_cases hcov : decide (inp.reportingDay.toKey ≥ expansionDate.toKey) = true
      · simp only [hcov, ↓reduceIte, valueThresholdCents] at hRep
        cases hn : netShortSharesOf inp.shortShares inp.longShares with
        | zero =>
          simp [hn] at hRep
        | succ _ => omega
      · simp only [hcov, Bool.false_eq_true, ↓reduceIte] at hRep
  simp only [evalSpr]
  exact Nat.mul_pos hnet_pos hPrice

/-! ## CLI Wiring -/

def sprLeanTheorems : List String := [
  "HKRules.Rules.SFC.ShortPositionReporting.net_short_zero_when_long_covers_short",
  "HKRules.Rules.SFC.ShortPositionReporting.net_short_value_nonneg_and_monotone_in_short",
  "HKRules.Rules.SFC.ShortPositionReporting.pct_threshold_iff_exact_cross_mult",
  "HKRules.Rules.SFC.ShortPositionReporting.specified_shares_lower_of_threshold_iff",
  "HKRules.Rules.SFC.ShortPositionReporting.cis_pre_2017_not_covered_and_flat_30m_post_2017",
  "HKRules.Rules.SFC.ShortPositionReporting.daily_contingency_requires_24h_gazette_notice",
  "HKRules.Rules.SFC.ShortPositionReporting.daily_1bd_deadline_strictly_earlier_than_weekly_2bd",
  "HKRules.Rules.SFC.ShortPositionReporting.spr_deadline_exact_business_day_accounting",
  "HKRules.Rules.SFC.ShortPositionReporting.reportable_implies_positive_net_short_value"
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

private def parseNatRange (label s : String) (minVal maxVal : Nat) : Except String Nat := do
  if !isPlainDigits s then
    throw s!"{label} must be a non-negative integer: {s}"
  let some n := s.toNat?
    | throw s!"{label} must be a non-negative integer: {s}"
  if n < minVal || n > maxVal then
    throw s!"{label} must be in {minVal}..{maxVal}."
  return n

private def parseInstrumentType (s : String) : Except String InstrumentType :=
  match s with
  | "specified_shares" => .ok .specifiedShares
  | "collective_investment_scheme" => .ok .collectiveInvestmentScheme
  | _ => .error s!"Unsupported instrument_type: {s}"

private def parseHolidayCsv (csv : String) : Except String (List Nat) := do
  if csv == "none" then
    return []
  let parts := csv.splitOn ","
  let dates ← parts.mapM (fun tok => parseIsoExact "holidays_csv" tok)
  return dates.map toDayNum

/-- `hk-rules cap571aj-spr <reporting_day> <instrument_type> <issued_shares> <short_shares> <long_shares> <closing_price_cents> <contingency_daily_mode> <gazette_notice_hours_before> <holidays_csv|none>`. -/
def evalSprCli
    (dateStr instStr issuedStr shortStr longStr priceStr contStr gazHoursStr holCsv : String) :
    Except String String := do
  let repDay ← parseIsoExact "reporting_day" dateStr
  if repDay.toKey < commencementDate.toKey then
    throw "reporting_day must be >= 2012-06-18 (Cap. 571AJ commencement)."
  let inst ← parseInstrumentType instStr
  let issued ← parseNatRange "issued_shares" issuedStr 0 maxShareCount
  if inst == .specifiedShares && issued < 1 then
    throw "issued_shares must be >= 1 for specified_shares."
  let shortS ← parseNatRange "short_shares" shortStr 0 maxShareCount
  let longS ← parseNatRange "long_shares" longStr 0 maxShareCount
  let priceCents ← parseNatRange "closing_price_cents" priceStr 1 maxPriceCents
  let contMode ← parseBoolStrict "contingency_daily_mode" contStr
  let gazHours ← parseNatRange "gazette_notice_hours_before" gazHoursStr 0 maxGazetteHours
  let holDays ← parseHolidayCsv holCsv
  let inp : SprInput := {
    reportingDay := repDay
    instrumentType := inst
    issuedShares := issued
    shortShares := shortS
    longShares := longS
    closingPriceCents := priceCents
    contingencyDailyMode := contMode
    gazetteNoticeHoursBefore := gazHours
  }
  let r := evalSpr inp holDays
  return jObj [
    ("ok", jBool true),
    ("rule_id", jStr sprRuleId),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("reporting_day", jStr repDay.toISO),
    ("effective_regime", jStr r.effectiveRegime),
    ("instrument_type", jStr inst.toSlug),
    ("cis_covered_under_regime", jBool r.cisCoveredUnderRegime),
    ("issued_shares", jNat issued),
    ("short_shares", jNat shortS),
    ("long_shares", jNat longS),
    ("closing_price_cents", jNat priceCents),
    ("net_short_shares", jNat r.netShortShares),
    ("net_short_value_cents", jNat r.netShortValueCents),
    ("market_cap_cents", jNat r.marketCapCents),
    ("pct_threshold_min_shares", jNat r.pctThresholdMinShares),
    ("pct_threshold_min_cents", jNat r.pctThresholdMinCents),
    ("value_threshold_cents", jNat valueThresholdCents),
    ("meets_pct_threshold", jBool r.meetsPctThreshold),
    ("meets_value_threshold", jBool r.meetsValueThreshold),
    ("binding_threshold", jStr r.bindingThreshold),
    ("reportable", jBool r.reportable),
    ("contingency_daily_mode", jBool contMode),
    ("gazette_notice_hours_before", jNat gazHours),
    ("gazette_notice_min_hours", jNat gazetteNoticeMinHours),
    ("gazette_notice_valid", jBool r.gazetteNoticeValid),
    ("daily_mode_active", jBool r.dailyModeActive),
    ("reporting_mode", jStr r.reportingMode),
    ("business_days_window", jNat r.businessDaysWindow),
    ("filing_deadline_date", jStr (fromDayNum r.deadlineDay).toISO),
    ("skipped_non_business_days", jArr (r.skippedDays.map (fun d => jStr (fromDayNum d).toISO))),
    ("penalty_indictment_max_fine_cents", jNat penaltyIndictmentMaxFineCents),
    ("penalty_indictment_max_imprisonment_months", jNat penaltyIndictmentMaxImprisonmentMonths),
    ("penalty_summary_max_fine_cents", jNat penaltySummaryMaxFineCents),
    ("penalty_summary_max_imprisonment_months", jNat penaltySummaryMaxImprisonmentMonths),
    ("reasonable_excuse_defence_available", jBool true),
    ("lean_theorems", jArr (sprLeanTheorems.map jStr))
  ]

private def runSprCli (args : List String) : IO UInt32 := do
  match args with
  | [dateStr, instStr, issuedStr, shortStr, longStr, priceStr, contStr, gazHoursStr, holCsv] =>
    match evalSprCli dateStr instStr issuedStr shortStr longStr priceStr contStr gazHoursStr holCsv with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules cap571aj-spr <reporting_day> <instrument_type> <issued_shares> <short_shares> <long_shares> <closing_price_cents> <contingency_daily_mode> <gazette_notice_hours_before> <holidays_csv|none>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap571aj-spr", runSprCli)
]

end HKRules.Rules.SFC.ShortPositionReporting
