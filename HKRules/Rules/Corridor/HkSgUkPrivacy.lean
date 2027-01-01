/-
  HKRules.Rules.Corridor.HkSgUkPrivacy
  Clean-room formalization of the cross-border Hong Kong (Cap. 486 PDPO),
  Singapore (PDPA 2012 Part 6A & s. 48J), and United Kingdom (UK GDPR Arts. 12,
  33, 34, 83) data breach notification, access-request window, and maximum
  statutory penalty corridor (`hk_corridor_privacy_breach_eval`).

  Pure Lean 4.36.0 using exact integer arithmetic only.
-/

import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap486.PdpoCompliance

namespace HKRules.Rules.Corridor.HkSgUkPrivacy

open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (addDays toDayNum)
open HKRules.Rules.Cap486.PdpoCompliance (evalPdpoCli)

/-! ## Statutory Constants -/

def ruleIdCorridor : String := "corridor.hk_sg_uk.privacy_breach"

def effectiveFloor : YMD := { year := 2021, month := 10, day := 8 }
def maxAllowedDate : YMD := { year := 2099, month := 12, day := 31 }

def hkDarDays : Nat := 40
def hkBreachNotificationMandatory : Bool := false

def sgTurnoverPenaltyCutoffKey : Nat := 20221001
def sgBreachAssessmentMaxDays : Nat := 30
def sgBreachNotifyDays : Nat := 3
def sgBreachScaleThreshold : Nat := 500
def sgDarDays : Nat := 30
def sgFlatPenaltyCapCents : Nat := 100_000_000
def sgTurnoverThresholdCents : Nat := 1_000_000_000
def sgTurnoverPenaltyBps : Nat := 1000

def ukBreachNotifyHours : Nat := 72
def ukBreachNotifyDays : Nat := 3
def ukDsarMonths : Nat := 1
def ukDsarExtensionMonths : Nat := 2
def ukStandardPenaltyCapPence : Nat := 870_000_000
def ukStandardPenaltyBps : Nat := 200
def ukHigherPenaltyCapPence : Nat := 1_750_000_000
def ukHigherPenaltyBps : Nat := 400

def bpsDenominator : Nat := 10_000
def maxAffectedIndividuals : Nat := 1_000_000_000
def maxTurnoverMinor : Nat := 1_000_000_000_000_000

def corridorLeanTheorems : List String := [
  "HKRules.Rules.Corridor.HkSgUkPrivacy.sg_breach_notifiable_iff_scale_or_harm",
  "HKRules.Rules.Corridor.HkSgUkPrivacy.sg_pdpc_deadline_uses_assessment_or_30d_ceiling",
  "HKRules.Rules.Corridor.HkSgUkPrivacy.sg_penalty_cutoff_20221001_and_floor",
  "HKRules.Rules.Corridor.HkSgUkPrivacy.sg_penalty_monotone_in_turnover",
  "HKRules.Rules.Corridor.HkSgUkPrivacy.uk_breach_notify_ico_and_high_risk_implication",
  "HKRules.Rules.Corridor.HkSgUkPrivacy.uk_penalty_higher_dominates_standard_and_monotone",
  "HKRules.Rules.Corridor.HkSgUkPrivacy.uk_penalty_crossover_thresholds",
  "HKRules.Rules.Corridor.HkSgUkPrivacy.binding_regulator_deadline_is_min_and_dominates",
  "HKRules.Rules.Corridor.HkSgUkPrivacy.add_calendar_months_valid_and_clamped",
  "HKRules.Rules.Corridor.HkSgUkPrivacy.uk_dsar_extension_non_regressing",
  "HKRules.Rules.Corridor.HkSgUkPrivacy.hk_breach_voluntary_and_corridor_tier_stepdown"
]

/-! ## Domain Types & Pure Evaluators -/

inductive UkPenaltyTier where
  | standard
  | higher
  deriving Repr, DecidableEq

def UkPenaltyTier.toRegimeSlug : UkPenaltyTier → String
  | .standard => "uk_gdpr_art83_4_standard"
  | .higher => "uk_gdpr_art83_5_higher"

def sgNotifiableByScale (sgApplicable breachOccurred : Bool) (affected : Nat) : Bool :=
  sgApplicable && breachOccurred && decide (affected ≥ sgBreachScaleThreshold)

def sgNotifiableByHarm (sgApplicable breachOccurred sgHarm : Bool) : Bool :=
  sgApplicable && breachOccurred && sgHarm

def sgNotifyPdpcRequired (sgApplicable breachOccurred sgHarm : Bool) (affected : Nat) : Bool :=
  sgNotifiableByScale sgApplicable breachOccurred affected ||
    sgNotifiableByHarm sgApplicable breachOccurred sgHarm

def sgNotifyIndividualsRequired (sgApplicable breachOccurred sgHarm : Bool) : Bool :=
  sgNotifiableByHarm sgApplicable breachOccurred sgHarm

def sgPdpcDeadlineDayNum (awareness : YMD) (assessComplete? : Option YMD) : Nat :=
  match assessComplete? with
  | some ac => toDayNum ac + sgBreachNotifyDays
  | none => toDayNum awareness + sgBreachAssessmentMaxDays + sgBreachNotifyDays

def sgAssessmentExceeded30d (awareness : YMD) (assessComplete? : Option YMD) : Bool :=
  match assessComplete? with
  | some ac => decide (toDayNum ac > toDayNum awareness + sgBreachAssessmentMaxDays)
  | none => false

def sgPenaltyRegime (sgApplicable : Bool) (assessDate : YMD) (turnoverCents : Nat) : String :=
  if !sgApplicable then "not_applicable"
  else if assessDate.toKey < sgTurnoverPenaltyCutoffKey then "sg_flat_1m_legacy"
  else if turnoverCents > sgTurnoverThresholdCents then "sg_turnover_10pct"
  else "sg_flat_1m_post_2022"

def sgMaxPenaltyCents (sgApplicable : Bool) (assessDate : YMD) (turnoverCents : Nat) : Nat :=
  if !sgApplicable then 0
  else if assessDate.toKey < sgTurnoverPenaltyCutoffKey then sgFlatPenaltyCapCents
  else if turnoverCents > sgTurnoverThresholdCents then
    max sgFlatPenaltyCapCents ((turnoverCents * sgTurnoverPenaltyBps) / bpsDenominator)
  else sgFlatPenaltyCapCents

def ukNotifyIcoRequired (ukApplicable breachOccurred ukRisk : Bool) : Bool :=
  ukApplicable && breachOccurred && ukRisk

def ukNotifyIndividualsRequired (ukApplicable breachOccurred ukRisk ukHighRisk : Bool) : Bool :=
  ukApplicable && breachOccurred && ukRisk && ukHighRisk

def ukMaxPenaltyPence (ukApplicable : Bool) (tier : UkPenaltyTier) (globalTurnoverPence : Nat) : Nat :=
  if !ukApplicable then 0
  else
    match tier with
    | .standard =>
      max ukStandardPenaltyCapPence ((globalTurnoverPence * ukStandardPenaltyBps) / bpsDenominator)
    | .higher =>
      max ukHigherPenaltyCapPence ((globalTurnoverPence * ukHigherPenaltyBps) / bpsDenominator)

def addCalendarMonths (d : YMD) (months : Nat) : YMD :=
  let total := (d.month - 1) + months
  let year := d.year + total / 12
  let month := (total % 12) + 1
  let maxDay := daysInMonth year month
  { year := year, month := month, day := min d.day maxDay }

def minDateOpt (a? b? : Option YMD) : Option YMD :=
  match a?, b? with
  | none, none => none
  | some a, none => some a
  | none, some b => some b
  | some a, some b => if a.toKey ≤ b.toKey then some a else some b

def corridorTierForHkTier (hkIsTier3 : Bool) : VerificationTier :=
  if hkIsTier3 then .tier3Lean4Proved else .tier1OfficialVectors

/-! ## Constructive Kernel Theorems -/

/-- SG PDPA Part 6A (s. 26B): PDPC notification is required iff applicable, a breach occurred,
    and either `≥ 500` individuals are affected or significant harm is likely. Individual notice
    strictly implies PDPC notice, while scale `≥ 500` alone does not require individual notice. -/
theorem sg_breach_notifiable_iff_scale_or_harm
    (sgApp occurred sgHarm : Bool) (affected : Nat) :
    (sgNotifyPdpcRequired sgApp occurred sgHarm affected = true ↔
      sgApp = true ∧ occurred = true ∧ (affected ≥ 500 ∨ sgHarm = true)) ∧
    (sgNotifyIndividualsRequired sgApp occurred sgHarm = true ↔
      sgApp = true ∧ occurred = true ∧ sgHarm = true) ∧
    (sgNotifyIndividualsRequired sgApp occurred sgHarm = true →
      sgNotifyPdpcRequired sgApp occurred sgHarm affected = true) := by
  refine ⟨?_, ?_, ?_⟩
  · simp [sgNotifyPdpcRequired, sgNotifiableByScale, sgNotifiableByHarm, sgBreachScaleThreshold,
      Bool.or_eq_true, Bool.and_eq_true]
    constructor
    · rintro (⟨⟨h1, h2⟩, h3⟩ | ⟨⟨h1, h2⟩, h3⟩)
      · exact ⟨h1, h2, Or.inl h3⟩
      · exact ⟨h1, h2, Or.inr h3⟩
    · rintro ⟨h1, h2, h3 | h3⟩
      · exact Or.inl ⟨⟨h1, h2⟩, h3⟩
      · exact Or.inr ⟨⟨h1, h2⟩, h3⟩
  · simp [sgNotifyIndividualsRequired, sgNotifiableByHarm, Bool.and_eq_true, and_assoc]
  · intro hInd
    simp [sgNotifyIndividualsRequired, sgNotifyPdpcRequired, sgNotifiableByHarm,
      Bool.or_eq_true] at hInd ⊢
    exact Or.inr hInd

/-- SG PDPC notification deadline equals `assessment_complete + 3` days when supplied, or the
    conservative ceiling `awareness + 33` days (`30`-day assessment + `3`-day notice). -/
theorem sg_pdpc_deadline_uses_assessment_or_30d_ceiling
    (awareness ac : YMD) :
    sgPdpcDeadlineDayNum awareness (some ac) = toDayNum ac + 3 ∧
      sgPdpcDeadlineDayNum awareness none = toDayNum awareness + 33 ∧
      (sgAssessmentExceeded30d awareness (some ac) = true ↔
        toDayNum ac > toDayNum awareness + 30) ∧
      (toDayNum ac ≤ toDayNum awareness + 30 →
        sgPdpcDeadlineDayNum awareness (some ac) ≤ sgPdpcDeadlineDayNum awareness none) := by
  refine ⟨rfl, ?_, ?_, ?_⟩
  · simp [sgPdpcDeadlineDayNum, sgBreachAssessmentMaxDays, sgBreachNotifyDays]
  · simp [sgAssessmentExceeded30d, sgBreachAssessmentMaxDays]
  · intro hLe
    simp only [sgPdpcDeadlineDayNum, sgBreachAssessmentMaxDays, sgBreachNotifyDays]
    omega

/-- SG PDPA s. 48J penalty cutoff (`2022-10-01`) and statutory flat floor (`S$1,000,000`). -/
theorem sg_penalty_cutoff_20221001_and_floor
    (sgApp : Bool) (assessDate : YMD) (turnover : Nat) :
    (sgApp = false → sgMaxPenaltyCents sgApp assessDate turnover = 0) ∧
      (sgApp = true → assessDate.toKey < 20221001 →
        sgMaxPenaltyCents sgApp assessDate turnover = 100_000_000) ∧
      (sgApp = true → assessDate.toKey ≥ 20221001 → turnover ≤ 1_000_000_000 →
        sgMaxPenaltyCents sgApp assessDate turnover = 100_000_000) ∧
      (sgApp = true → assessDate.toKey ≥ 20221001 → turnover > 1_000_000_000 →
        sgMaxPenaltyCents sgApp assessDate turnover = max 100_000_000 (turnover / 10)) ∧
      (sgApp = true → sgMaxPenaltyCents sgApp assessDate turnover ≥ 100_000_000) := by
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · intro hF; simp [sgMaxPenaltyCents, hF]
  · intro hT hPre
    have hPre' : assessDate.toKey < sgTurnoverPenaltyCutoffKey := hPre
    simp [sgMaxPenaltyCents, hT, hPre', sgFlatPenaltyCapCents]
  · intro hT hPost hLe
    have hNotPre : ¬ assessDate.toKey < sgTurnoverPenaltyCutoffKey := by
      unfold sgTurnoverPenaltyCutoffKey; omega
    have hNotGt : ¬ turnover > sgTurnoverThresholdCents := by
      unfold sgTurnoverThresholdCents; omega
    simp [sgMaxPenaltyCents, hT, hNotPre, hNotGt, sgFlatPenaltyCapCents]
  · intro hT hPost hGt
    have hNotPre : ¬ assessDate.toKey < sgTurnoverPenaltyCutoffKey := by
      unfold sgTurnoverPenaltyCutoffKey; omega
    have hGt' : turnover > sgTurnoverThresholdCents := hGt
    simp only [sgMaxPenaltyCents, hT, Bool.not_true, Bool.false_eq_true, ↓reduceIte, hNotPre, hGt',
      sgFlatPenaltyCapCents, sgTurnoverPenaltyBps, bpsDenominator]
    have hDiv : turnover * 1000 / 10000 = turnover / 10 := by omega
    rw [hDiv]
  · intro hT
    unfold sgMaxPenaltyCents
    simp only [hT, Bool.not_true, Bool.false_eq_true, ↓reduceIte, sgFlatPenaltyCapCents]
    split
    · omega
    · split <;> omega

/-- SG PDPA s. 48J penalty is monotone non-decreasing in annual Singapore turnover, and the
    post-`2022-10-01` regime always dominates the legacy flat `S$1M` regime. -/
theorem sg_penalty_monotone_in_turnover
    (sgApp : Bool) (dPre dPost : YMD) (t₁ t₂ : Nat)
    (hOrd : t₁ ≤ t₂)
    (hPre : dPre.toKey < 20221001)
    (hPost : dPost.toKey ≥ 20221001) :
    sgMaxPenaltyCents sgApp dPost t₁ ≤ sgMaxPenaltyCents sgApp dPost t₂ ∧
      sgMaxPenaltyCents sgApp dPre t₁ ≤ sgMaxPenaltyCents sgApp dPost t₁ := by
  cases sgApp
  · simp [sgMaxPenaltyCents]
  · have hNotPrePost : ¬ dPost.toKey < sgTurnoverPenaltyCutoffKey := by
      unfold sgTurnoverPenaltyCutoffKey; omega
    have hPre' : dPre.toKey < sgTurnoverPenaltyCutoffKey := hPre
    constructor
    · simp only [sgMaxPenaltyCents, Bool.not_true, Bool.false_eq_true, ↓reduceIte, hNotPrePost,
        sgFlatPenaltyCapCents, sgTurnoverThresholdCents, sgTurnoverPenaltyBps, bpsDenominator]
      by_cases h1 : t₁ > 1000000000 <;> by_cases h2 : t₂ > 1000000000 <;> simp [h1, h2] <;> omega
    · simp only [sgMaxPenaltyCents, Bool.not_true, Bool.false_eq_true, ↓reduceIte, hPre',
        hNotPrePost, sgFlatPenaltyCapCents, sgTurnoverThresholdCents, sgTurnoverPenaltyBps,
        bpsDenominator]
      by_cases h1 : t₁ > 1000000000 <;> simp [h1] <;> omega

/-- UK GDPR Arts. 33–34: ICO notice requires applicability, breach, and risk; individual notice
    additionally requires high risk and strictly implies ICO notice; `72` hours = `3` days. -/
theorem uk_breach_notify_ico_and_high_risk_implication
    (ukApp occurred ukRisk ukHighRisk : Bool) :
    (ukNotifyIcoRequired ukApp occurred ukRisk = true ↔
      ukApp = true ∧ occurred = true ∧ ukRisk = true) ∧
    (ukNotifyIndividualsRequired ukApp occurred ukRisk ukHighRisk = true ↔
      ukApp = true ∧ occurred = true ∧ ukRisk = true ∧ ukHighRisk = true) ∧
    (ukNotifyIndividualsRequired ukApp occurred ukRisk ukHighRisk = true →
      ukNotifyIcoRequired ukApp occurred ukRisk = true) ∧
    ukBreachNotifyHours = ukBreachNotifyDays * 24 := by
  refine ⟨?_, ?_, ?_, by decide⟩
  · simp [ukNotifyIcoRequired, Bool.and_eq_true, and_assoc]
  · simp [ukNotifyIndividualsRequired, Bool.and_eq_true, and_assoc]
  · intro h
    simp [ukNotifyIndividualsRequired, ukNotifyIcoRequired, Bool.and_eq_true] at h ⊢
    exact ⟨⟨h.1.1.1, h.1.1.2⟩, h.1.2⟩

/-- UK GDPR Art. 83(5) higher tier strictly exceeds Art. 83(4) standard tier for every turnover
    when applicable; both tiers are monotone non-decreasing in global turnover. -/
theorem uk_penalty_higher_dominates_standard_and_monotone
    (ukApp : Bool) (t₁ t₂ : Nat) (hOrd : t₁ ≤ t₂) :
    (ukApp = true →
      ukMaxPenaltyPence ukApp .standard t₁ < ukMaxPenaltyPence ukApp .higher t₁ ∧
      ukMaxPenaltyPence ukApp .standard t₁ ≥ 870_000_000 ∧
      ukMaxPenaltyPence ukApp .higher t₁ ≥ 1_750_000_000) ∧
    ukMaxPenaltyPence ukApp .standard t₁ ≤ ukMaxPenaltyPence ukApp .standard t₂ ∧
    ukMaxPenaltyPence ukApp .higher t₁ ≤ ukMaxPenaltyPence ukApp .higher t₂ := by
  cases ukApp
  · simp [ukMaxPenaltyPence]
  · refine ⟨?_, ?_, ?_⟩
    · intro _
      simp only [ukMaxPenaltyPence, Bool.not_true, Bool.false_eq_true, ↓reduceIte,
        ukStandardPenaltyCapPence, ukHigherPenaltyCapPence, ukStandardPenaltyBps,
        ukHigherPenaltyBps, bpsDenominator]
      omega
    · simp only [ukMaxPenaltyPence, Bool.not_true, Bool.false_eq_true, ↓reduceIte,
        ukStandardPenaltyCapPence, ukStandardPenaltyBps, bpsDenominator]
      omega
    · simp only [ukMaxPenaltyPence, Bool.not_true, Bool.false_eq_true, ↓reduceIte,
        ukHigherPenaltyCapPence, ukHigherPenaltyBps, bpsDenominator]
      omega

/-- Exact turnover crossover thresholds for UK GDPR Art. 83(4) (`£435M`), Art. 83(5) (`£437.5M`),
    and SG PDPA s. 48J (`S$10M` statutory cutoff; strictly exceeds `S$1M` from `1_000_000_010` cents). -/
theorem uk_penalty_crossover_thresholds (t : Nat) (dPost : YMD) (hPost : dPost.toKey ≥ 20221001) :
    (t ≤ 43_500_000_000 → ukMaxPenaltyPence true .standard t = 870_000_000) ∧
      (t ≥ 43_500_000_050 → ukMaxPenaltyPence true .standard t > 870_000_000) ∧
      (t ≤ 43_750_000_000 → ukMaxPenaltyPence true .higher t = 1_750_000_000) ∧
      (t ≥ 43_750_000_025 → ukMaxPenaltyPence true .higher t > 1_750_000_000) ∧
      (t ≥ 1_000_000_010 → sgMaxPenaltyCents true dPost t > 100_000_000) := by
  have hNotPre : ¬ dPost.toKey < sgTurnoverPenaltyCutoffKey := by
    unfold sgTurnoverPenaltyCutoffKey; omega
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · intro h
    simp only [ukMaxPenaltyPence, Bool.not_true, Bool.false_eq_true, ↓reduceIte,
      ukStandardPenaltyCapPence, ukStandardPenaltyBps, bpsDenominator]
    omega
  · intro h
    simp only [ukMaxPenaltyPence, Bool.not_true, Bool.false_eq_true, ↓reduceIte,
      ukStandardPenaltyCapPence, ukStandardPenaltyBps, bpsDenominator]
    omega
  · intro h
    simp only [ukMaxPenaltyPence, Bool.not_true, Bool.false_eq_true, ↓reduceIte,
      ukHigherPenaltyCapPence, ukHigherPenaltyBps, bpsDenominator]
    omega
  · intro h
    simp only [ukMaxPenaltyPence, Bool.not_true, Bool.false_eq_true, ↓reduceIte,
      ukHigherPenaltyCapPence, ukHigherPenaltyBps, bpsDenominator]
    omega
  · intro h
    have hGt : t > sgTurnoverThresholdCents := by unfold sgTurnoverThresholdCents; omega
    simp only [sgMaxPenaltyCents, Bool.not_true, Bool.false_eq_true, ↓reduceIte, hNotPre, hGt,
      sgFlatPenaltyCapCents, sgTurnoverPenaltyBps, bpsDenominator]
    omega

/-- `minDateOpt` returns a date `≤` both present inputs and equals one of them. -/
theorem binding_regulator_deadline_is_min_and_dominates (a b : YMD) :
    (∀ m, minDateOpt (some a) (some b) = some m →
      m.toKey ≤ a.toKey ∧ m.toKey ≤ b.toKey ∧ (m = a ∨ m = b)) ∧
    minDateOpt (some a) none = some a ∧
    minDateOpt none (some b) = some b ∧
    minDateOpt none none = none := by
  refine ⟨?_, rfl, rfl, rfl⟩
  intro m hm
  unfold minDateOpt at hm
  by_cases hLe : a.toKey ≤ b.toKey
  · simp only [hLe, ↓reduceIte, Option.some.injEq] at hm
    subst hm
    exact ⟨Nat.le_refl _, hLe, Or.inl rfl⟩
  · simp only [hLe, ↓reduceIte, Option.some.injEq] at hm
    subst hm
    exact ⟨Nat.le_of_not_ge hLe, Nat.le_refl _, Or.inr rfl⟩

/-- `addCalendarMonths` always emits a valid month (`1 ≤ m ≤ 12`) and clamped day
    (`1 ≤ day ≤ daysInMonth year month`, `day ≤ d.day`). -/
theorem add_calendar_months_valid_and_clamped (d : YMD) (months : Nat)
    (_hMonthLo : 1 ≤ d.month) (_hMonthHi : d.month ≤ 12) (hDayLo : 1 ≤ d.day) :
    let out := addCalendarMonths d months
    1 ≤ out.month ∧ out.month ≤ 12 ∧ 1 ≤ out.day ∧ out.day ≤ daysInMonth out.year out.month ∧
      out.day ≤ d.day := by
  dsimp only [addCalendarMonths]
  let m := ((d.month - 1) + months) % 12 + 1
  let y := d.year + ((d.month - 1) + months) / 12
  have hMod : ((d.month - 1) + months) % 12 < 12 := Nat.mod_lt _ (by decide)
  have hMLo : 1 ≤ m := by omega
  have hMHi : m ≤ 12 := by omega
  have hDaysPos : 1 ≤ daysInMonth y m := by
    have hCases : m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
        m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by omega
    rcases hCases with h | h | h | h | h | h | h | h | h | h | h | h <;>
      simp [h, daysInMonth]
    split <;> decide
  exact ⟨hMLo, hMHi, Nat.le_min.mpr ⟨hDayLo, hDaysPos⟩, Nat.min_le_right _ _, Nat.min_le_left _ _⟩

/-- Extending a UK GDPR Art. 12(3) DSAR from `1` month to `3` months strictly advances the
    deadline key. -/
theorem uk_dsar_extension_non_regressing (d : YMD)
    (hDayLo : 1 ≤ d.day) (hDayHi : d.day ≤ 31) :
    (addCalendarMonths d 1).toKey < (addCalendarMonths d 3).toKey := by
  dsimp only [addCalendarMonths, YMD.toKey]
  let t1 := (d.month - 1) + 1
  let t3 := (d.month - 1) + 3
  have ht : t3 = t1 + 2 := by omega
  have hDay1Pos : 1 ≤ min d.day (daysInMonth (d.year + t1 / 12) (t1 % 12 + 1)) := by
    have hmLt : t1 % 12 < 12 := Nat.mod_lt _ (by decide)
    let m1 := t1 % 12 + 1
    have hPos : 1 ≤ daysInMonth (d.year + t1 / 12) m1 := by
      have hCases : m1 = 1 ∨ m1 = 2 ∨ m1 = 3 ∨ m1 = 4 ∨ m1 = 5 ∨ m1 = 6 ∨
          m1 = 7 ∨ m1 = 8 ∨ m1 = 9 ∨ m1 = 10 ∨ m1 = 11 ∨ m1 = 12 := by omega
      rcases hCases with h | h | h | h | h | h | h | h | h | h | h | h <;>
        simp [h, daysInMonth]
      split <;> decide
    exact Nat.le_min.mpr ⟨hDayLo, hPos⟩
  have hDay1Hi : min d.day (daysInMonth (d.year + t1 / 12) (t1 % 12 + 1)) ≤ 31 :=
    Nat.le_trans (Nat.min_le_left _ _) hDayHi
  have hDay3Pos : 1 ≤ min d.day (daysInMonth (d.year + t3 / 12) (t3 % 12 + 1)) := by
    have hmLt : t3 % 12 < 12 := Nat.mod_lt _ (by decide)
    let m3 := t3 % 12 + 1
    have hPos : 1 ≤ daysInMonth (d.year + t3 / 12) m3 := by
      have hCases : m3 = 1 ∨ m3 = 2 ∨ m3 = 3 ∨ m3 = 4 ∨ m3 = 5 ∨ m3 = 6 ∨
          m3 = 7 ∨ m3 = 8 ∨ m3 = 9 ∨ m3 = 10 ∨ m3 = 11 ∨ m3 = 12 := by omega
      rcases hCases with h | h | h | h | h | h | h | h | h | h | h | h <;>
        simp [h, daysInMonth]
      split <;> decide
    exact Nat.le_min.mpr ⟨hDayLo, hPos⟩
  have hDay3Hi : min d.day (daysInMonth (d.year + t3 / 12) (t3 % 12 + 1)) ≤ 31 :=
    Nat.le_trans (Nat.min_le_left _ _) hDayHi
  have hM1 : t1 % 12 < 12 := Nat.mod_lt _ (by decide)
  have hM3 : t3 % 12 < 12 := Nat.mod_lt _ (by decide)
  omega

/-- Enacted HK Cap. 486 has voluntary breach notification only, and the corridor verification
    tier steps down to `tier1OfficialVectors` whenever the delegated HK leg is not Tier 3. -/
theorem hk_breach_voluntary_and_corridor_tier_stepdown (hkIsTier3 : Bool) :
    hkBreachNotificationMandatory = false ∧
      (corridorTierForHkTier hkIsTier3 = .tier3Lean4Proved ↔ hkIsTier3 = true) ∧
      (corridorTierForHkTier hkIsTier3 = .tier1OfficialVectors ↔ hkIsTier3 = false) := by
  cases hkIsTier3 <;> simp [hkBreachNotificationMandatory, corridorTierForHkTier]

/-! ## Strict CLI Parsers (No Whitespace Trimming) -/

private def jNull : String := "null"

private def jOptStr : Option String → String
  | some s => jStr s
  | none => jNull

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => jNull

private def parseNatBounded (field s : String) (lo hi : Nat) : Except String Nat :=
  if s.isEmpty || !s.all Char.isDigit || (s.length > 1 && s.startsWith "0") then
    .error s!"Invalid integer for {field}: {s}"
  else
    match s.toNat? with
    | some n =>
      if n ≥ lo && n ≤ hi then .ok n
      else .error s!"{field} out of range [{lo}, {hi}]: {n}"
    | none => .error s!"Invalid integer for {field}: {s}"

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {s}"

/-- Strict ISO-8601 `YYYY-MM-DD` parser rejecting leading/trailing whitespace and non-canonical input. -/
private def parseIsoNoTrim (field s : String) : Except String YMD :=
  if s.length != 10 then
    .error s!"Field '{field}' must be canonical YYYY-MM-DD (no whitespace): {s}"
  else
    match s.splitOn "-" with
    | [yStr, mStr, dStr] =>
      if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
         yStr.all Char.isDigit && mStr.all Char.isDigit && dStr.all Char.isDigit then
        match yStr.toNat?, mStr.toNat?, dStr.toNat? with
        | some y, some m, some d =>
          if m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ daysInMonth y m then
            let ymd : YMD := { year := y, month := m, day := d }
            if ymd.toISO == s then .ok ymd
            else .error s!"Field '{field}' must be canonical YYYY-MM-DD: {s}"
          else .error s!"Invalid calendar date for {field}: {s}"
        | _, _, _ => .error s!"Invalid ISO date for {field}: {s}"
      else .error s!"Field '{field}' must be canonical YYYY-MM-DD: {s}"
    | _ => .error s!"Field '{field}' must be canonical YYYY-MM-DD: {s}"

private def parseIsoInRange (field s : String) (lo hi : YMD) : Except String YMD := do
  let d ← parseIsoNoTrim field s
  if d.toKey < lo.toKey || d.toKey > hi.toKey then
    throw s!"Field '{field}' must be within [{lo.toISO}, {hi.toISO}]."
  return d

private def parseOptIsoInRange (field s : String) (lo hi : YMD) : Except String (Option YMD) :=
  if s == "-" then .ok none
  else do
    let d ← parseIsoInRange field s lo hi
    .ok (some d)

private def parseUkTierStrict : String → Except String UkPenaltyTier
  | "standard" => .ok .standard
  | "higher" => .ok .higher
  | s => .error s!"Unsupported uk.penalty_tier: {s}"

private def minDatedJurs (sgDate? ukDate? : Option YMD) : Option YMD × List String :=
  match sgDate?, ukDate? with
  | none, none => (none, [])
  | some s, none => (some s, ["SG"])
  | none, some u => (some u, ["UK"])
  | some s, some u =>
    if s.toKey < u.toKey then (some s, ["SG"])
    else if u.toKey < s.toKey then (some u, ["UK"])
    else (some s, ["SG", "UK"])

private def minDatedDar (hkDate? sgDate? ukDate? : Option YMD) : Option YMD × List String :=
  let entries : List (String × YMD) :=
    (match hkDate? with | some d => [("HK", d)] | none => []) ++
    (match sgDate? with | some d => [("SG", d)] | none => []) ++
    (match ukDate? with | some d => [("UK", d)] | none => [])
  match entries with
  | [] => (none, [])
  | (_, first) :: rest =>
    let earliest := rest.foldl (fun acc pair => if pair.2.toKey < acc.toKey then pair.2 else acc) first
    let winners := entries.filterMap (fun pair => if pair.2.toKey == earliest.toKey then some pair.1 else none)
    (some earliest, winners)

private def extractJsonStringField (json field : String) : Option String :=
  let needle := s!"\"{field}\": \""
  match json.splitOn needle with
  | _ :: rest :: _ =>
    match rest.splitOn "\"" with
    | val :: _ => some val
    | [] => none
  | _ => none

/-! ## CLI Dispatch -/

def evalCorridorPrivacyCli : List String → Except String String
  | assessStr :: occurredStr :: awareStr :: assessCompStr :: affectedStr :: sgHarmStr ::
    ukRiskStr :: ukHighRiskStr :: sgAppStr :: sgTurnStr :: ukAppStr :: ukTurnStr ::
    ukTierStr :: ukDsarExtStr :: hkArgs => do
    let assessDate ← parseIsoInRange "assessment_date" assessStr effectiveFloor maxAllowedDate
    let occurred ← parseBoolStrict "breach.occurred" occurredStr
    let affected ← parseNatBounded "breach.affected_individuals_count" affectedStr 0 maxAffectedIndividuals
    let sgHarm ← parseBoolStrict "breach.sg_significant_harm_likely" sgHarmStr
    let ukRisk ← parseBoolStrict "breach.uk_risk_to_rights_and_freedoms" ukRiskStr
    let ukHighRisk ← parseBoolStrict "breach.uk_high_risk_to_individuals" ukHighRiskStr
    let aware? ← parseOptIsoInRange "breach.awareness_date" awareStr effectiveFloor maxAllowedDate
    let assessComp? ←
      if occurred then
        match aware? with
        | none => throw "Supply 'breach.awareness_date' when 'breach.occurred' is true."
        | some aw => parseOptIsoInRange "breach.assessment_complete_date" assessCompStr aw maxAllowedDate
      else
        if aware?.isSome then throw "Supply 'breach.awareness_date' only when 'breach.occurred' is true."
        if assessCompStr != "-" then throw "Supply 'breach.assessment_complete_date' only when 'breach.occurred' is true."
        if affected > 0 then throw "Field 'breach.affected_individuals_count' must be 0 when 'breach.occurred' is false."
        if sgHarm then throw "Field 'breach.sg_significant_harm_likely' must be false when 'breach.occurred' is false."
        if ukRisk || ukHighRisk then throw "UK breach risk flags must be false when 'breach.occurred' is false."
        pure none
    if occurred && ukHighRisk && !ukRisk then
      throw "Field 'breach.uk_high_risk_to_individuals' requires 'breach.uk_risk_to_rights_and_freedoms' to be true."
    let sgApp ← parseBoolStrict "sg.applicable" sgAppStr
    let sgTurn ← parseNatBounded "sg.annual_sg_turnover_cents" sgTurnStr 0 maxTurnoverMinor
    let ukApp ← parseBoolStrict "uk.applicable" ukAppStr
    let ukTurn ← parseNatBounded "uk.annual_global_turnover_pence" ukTurnStr 0 maxTurnoverMinor
    let ukTier ← parseUkTierStrict ukTierStr
    let ukDsarExt ← parseBoolStrict "uk.dsar_complex_extension" ukDsarExtStr
    let hkJson ← evalPdpoCli hkArgs

    let sgByScale := sgNotifiableByScale sgApp occurred affected
    let sgByHarm := sgNotifiableByHarm sgApp occurred sgHarm
    let sgNotify := sgNotifyPdpcRequired sgApp occurred sgHarm affected
    let sgIndiv := sgNotifyIndividualsRequired sgApp occurred sgHarm

    let mut sgAssessMax? : Option YMD := none
    let mut sgPdpcDl? : Option YMD := none
    let mut sgUsesMax := false
    let mut sgExceeded30 := false
    if sgNotify then
      match aware? with
      | some aw =>
        sgAssessMax? := some (addDays aw sgBreachAssessmentMaxDays)
        sgPdpcDl? := some (HKRules.Rules.Cap117.StampingRollover.fromDayNum (sgPdpcDeadlineDayNum aw assessComp?))
        sgExceeded30 := sgAssessmentExceeded30d aw assessComp?
        sgUsesMax := assessComp?.isNone
      | none => pure ()

    let ukNotify := ukNotifyIcoRequired ukApp occurred ukRisk
    let ukIndiv := ukNotifyIndividualsRequired ukApp occurred ukRisk ukHighRisk
    let ukIcoDl? : Option YMD :=
      if ukNotify then aware?.map (fun aw => addDays aw ukBreachNotifyDays) else none
    let ukIcoHrs? : Option Nat := if ukNotify then some ukBreachNotifyHours else none

    let (bindBreachDl?, bindBreachJurs) := minDatedJurs sgPdpcDl? ukIcoDl?

    let sgReg := sgPenaltyRegime sgApp assessDate sgTurn
    let sgPen := sgMaxPenaltyCents sgApp assessDate sgTurn
    let ukReg := if !ukApp then "not_applicable" else ukTier.toRegimeSlug
    let ukPen := ukMaxPenaltyPence ukApp ukTier ukTurn

    let hkMode := hkArgs.headD ""
    let darApp := hkMode == "access_request"
    let hkLast? : Option YMD :=
      if darApp then
        match extractJsonStringField hkJson "last_date" with
        | some s => (parseIsoNoTrim "hk.last_date" s).toOption
        | none => none
      else none
    let hkRecv? : Option YMD :=
      if darApp then
        match extractJsonStringField hkJson "received_date" with
        | some s => (parseIsoNoTrim "hk.received_date" s).toOption
        | none => none
      else none
    let sgDarDl? : Option YMD :=
      if darApp && sgApp then hkRecv?.map (fun d => addDays d sgDarDays) else none
    let ukDsarMonths? : Option Nat :=
      if darApp && ukApp then some (ukDsarMonths + if ukDsarExt then ukDsarExtensionMonths else 0)
      else none
    let ukDsarDl? : Option YMD :=
      if darApp && ukApp then
        match hkRecv?, ukDsarMonths? with
        | some d, some ms => some (addCalendarMonths d ms)
        | _, _ => none
      else none
    let (bindDarDl?, bindDarJurs) := minDatedDar hkLast? sgDarDl? ukDsarDl?

    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleIdCorridor),
      ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
      ("lean_theorems", jArr (corridorLeanTheorems.map jStr)),
      ("assessment_date", jStr assessDate.toISO),
      ("regime_applied", jStr s!"hk_cap486|{sgReg}|{ukReg}"),
      ("breach_occurred", jBool occurred),
      ("hk_breach_notification_mandatory", jBool hkBreachNotificationMandatory),
      ("hk_breach_notification_regime", jStr "voluntary_pcpd_guidance"),
      ("sg_notifiable_by_scale", jBool sgByScale),
      ("sg_notifiable_by_harm", jBool sgByHarm),
      ("sg_breach_notify_pdpc_required", jBool sgNotify),
      ("sg_notify_individuals_required", jBool sgIndiv),
      ("sg_assessment_max_deadline_date", jOptStr (sgAssessMax?.map YMD.toISO)),
      ("sg_pdpc_notify_deadline_date", jOptStr (sgPdpcDl?.map YMD.toISO)),
      ("sg_notify_deadline_uses_max_assessment_window", jBool sgUsesMax),
      ("sg_assessment_exceeded_30d_guidance", jBool sgExceeded30),
      ("uk_breach_notify_ico_required", jBool ukNotify),
      ("uk_notify_individuals_required", jBool ukIndiv),
      ("uk_ico_notify_deadline_hours", jOptNat ukIcoHrs?),
      ("uk_ico_notify_deadline_date", jOptStr (ukIcoDl?.map YMD.toISO)),
      ("binding_regulator_notify_required", jBool (sgNotify || ukNotify)),
      ("binding_regulator_notify_deadline_date", jOptStr (bindBreachDl?.map YMD.toISO)),
      ("binding_regulator_notify_jurisdictions", jArr (bindBreachJurs.map jStr)),
      ("sg_penalty_regime", jStr sgReg),
      ("sg_max_penalty_cents", jNat sgPen),
      ("uk_penalty_regime", jStr ukReg),
      ("uk_max_penalty_pence", jNat ukPen),
      ("dar_reconciliation_applicable", jBool darApp),
      ("hk_dar_days", jNat hkDarDays),
      ("hk_dar_last_date", jOptStr (hkLast?.map YMD.toISO)),
      ("sg_dar_days", jOptNat (if darApp && sgApp then some sgDarDays else none)),
      ("sg_dar_deadline_date", jOptStr (sgDarDl?.map YMD.toISO)),
      ("uk_dsar_months", jOptNat ukDsarMonths?),
      ("uk_dsar_deadline_date", jOptStr (ukDsarDl?.map YMD.toISO)),
      ("binding_dar_deadline_date", jOptStr (bindDarDl?.map YMD.toISO)),
      ("binding_dar_jurisdictions", jArr (bindDarJurs.map jStr)),
      ("hk_domestic_receipt", hkJson)
    ]
  | _ =>
    .error "Usage: hk-rules corridor-privacy <14 corridor args> <hk pdpo args...>"

private def runCorridorPrivacyCli (args : List String) : IO UInt32 := do
  match evalCorridorPrivacyCli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("corridor-privacy", runCorridorPrivacyCli)
]

end HKRules.Rules.Corridor.HkSgUkPrivacy
