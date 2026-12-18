/-
  HKRules.Rules.Cap7.SduTenancy
  Landlord and Tenant (Consolidation) Ordinance (Cap. 7) Part IVA (ss.120AAZ-120AAZT):
  - s.120AAZE second-term regulated SDU renewal rent control:
    `control_percentage_bps = min(rvd_rent_index_change_bps, +1000)` (+10% statutory cap)
    and mandatory rent reduction whenever `rvd_rent_index_change_bps < 0`, with whole-cent
    floor truncation `(first_rent_cents * max(0, 10000 + control_percentage_bps)) / 10000`
  - s.120AAZL prohibition of non-permitted money / fees outside specified utility heads
  - s.120AAZM apportioned utility reimbursement zero-markup rule
    (`sum_apportioned_tenant_utility_cents ≤ official_utility_bill_cents`)
  - s.120AAZT 60-day Form AR2 Notice of Tenancy statutory endorsement deadline
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap7.SduTenancy

open HKRules.Kernel.EffectiveDate
open HKRules.Rules.Cap117.StampingRollover

/-- Cap. 7 Part IVA regulated SDU tenancy regime commencement date: 22 January 2022. -/
def cap7PartIvaCommencement : YMD :=
  { year := 2022, month := 1, day := 22 }

/-- Cap. 7 s.120AAZE statutory maximum second-term rent increase cap (`+10%` = `1000` bps). -/
def sduMaxRentIncreaseCapBps : Int := 1000

/-- Cap. 7 s.120AAZT Form AR2 Notice of Tenancy submission deadline (`60` calendar days). -/
def sduAr2NoticeDeadlineDays : Nat := 60

/-- Input parameters for Cap. 7 Part IVA SDU regulated tenancy evaluation. -/
structure SduTenancyInput where
  firstTermMonthlyRentCents : Nat
  rvdRentIndexChangeBps : Int
  proposedSecondTermRentCents : Nat
  officialUtilityBillCents : Nat := 0
  sumApportionedTenantUtilityCents : Nat := 0
  nonPermittedChargesCents : Nat := 0
  tenancyCommencementDate : Option YMD := none
  deriving Repr, DecidableEq

/-- Verified evaluation verdict for Cap. 7 Part IVA SDU tenancy control. -/
structure SduTenancyResult where
  controlPercentageBps : Int
  mandatoryReductionApplies : Bool
  maxPermittedSecondTermRentCents : Nat
  isRentCompliant : Bool
  rentExcessCents : Nat
  isUtilityCompliant : Bool
  utilityOverchargeCents : Nat
  ar2NoticeDueDate : Option YMD
  staleWeightWarning : Option String
  deriving Repr, DecidableEq

/-- Cap. 7 s.120AAZE effective rent control percentage in basis points: `min(rvdIndexBps, 1000)`. -/
def evalControlPercentageBps (rvdIndexBps : Int) : Int :=
  if rvdIndexBps ≤ sduMaxRentIncreaseCapBps then
    rvdIndexBps
  else
    sduMaxRentIncreaseCapBps

/-- Cap. 7 s.120AAZE maximum permitted second-term monthly rent in whole HK cents (floor-truncated). -/
def evalMaxPermittedSecondTermRentCents (firstRentCents : Nat) (rvdIndexBps : Int) : Nat :=
  let ctrlBps := evalControlPercentageBps rvdIndexBps
  (firstRentCents * (10000 + ctrlBps).toNat) / 10000

/-- Cap. 7 s.120AAZT 60-day Form AR2 Notice of Tenancy due date (`some (addDays d 60)` when `d ≥ 2022-01-22`). -/
def evalAr2NoticeDueDate (commencement : Option YMD) : Option YMD :=
  match commencement with
  | some d =>
    if decide (d.toKey ≥ cap7PartIvaCommencement.toKey) then
      some (addDays d sduAr2NoticeDeadlineDays)
    else
      none
  | none => none

/-- Full deterministic evaluator for Cap. 7 Part IVA SDU renewal rent cap, utility compliance, and AR2 deadline. -/
def evalSduTenancy (inp : SduTenancyInput) : SduTenancyResult :=
  let ctrlBps := evalControlPercentageBps inp.rvdRentIndexChangeBps
  let mandatoryReduction := decide (inp.rvdRentIndexChangeBps < 0)
  let maxRentCents := evalMaxPermittedSecondTermRentCents inp.firstTermMonthlyRentCents inp.rvdRentIndexChangeBps
  let rentExcessCents := inp.proposedSecondTermRentCents - maxRentCents
  let isRentCompliant := decide (rentExcessCents = 0)
  let utilityBillExcessCents := inp.sumApportionedTenantUtilityCents - inp.officialUtilityBillCents
  let utilityOverchargeCents := utilityBillExcessCents + inp.nonPermittedChargesCents
  let isUtilityCompliant := decide (utilityOverchargeCents = 0)
  let ar2Due := evalAr2NoticeDueDate inp.tenancyCommencementDate
  let flat10PctCents := (inp.firstTermMonthlyRentCents * 11000) / 10000
  let warning :=
    if !isRentCompliant && decide (inp.proposedSecondTermRentCents ≤ flat10PctCents) then
      some "Cap. 7 s.120AAZE caps second-term SDU rent at min(RVD index change, +10%) and mandates a rent cut when the RVD index is negative; a flat +10% or frozen-rent assumption violates Part IVA."
    else if !isUtilityCompliant then
      some "Cap. 7 s.120AAZM prohibits per-kWh/per-cubic-metre utility markups or apportioned sums exceeding the official utility bill (and requires official bill copies), while s.120AAZL bans non-permitted fees/charges."
    else
      none
  {
    controlPercentageBps := ctrlBps
    mandatoryReductionApplies := mandatoryReduction
    maxPermittedSecondTermRentCents := maxRentCents
    isRentCompliant := isRentCompliant
    rentExcessCents := rentExcessCents
    isUtilityCompliant := isUtilityCompliant
    utilityOverchargeCents := utilityOverchargeCents
    ar2NoticeDueDate := ar2Due
    staleWeightWarning := warning
  }

private theorem mul_div_lt_self_of_pos_of_lt_10000
    {a m : Nat} (ha : 0 < a) (hm : m < 10000) :
    (a * m) / 10000 < a := by
  have h1 : m + 1 ≤ 10000 := hm
  have h2 : a * (m + 1) ≤ a * 10000 := Nat.mul_le_mul_left a h1
  have h3 : a * m < 10000 * a := by
    have hSucc : a * (m + 1) = a * m + a := Nat.mul_succ a m
    have hComm : a * 10000 = 10000 * a := Nat.mul_comm a 10000
    omega
  have hDivMod : 10000 * ((a * m) / 10000) + (a * m) % 10000 = a * m :=
    Nat.div_add_mod (a * m) 10000
  by_cases hLt : (a * m) / 10000 < a
  · exact hLt
  · have hGe : a ≤ (a * m) / 10000 := by omega
    have hMulGe : 10000 * a ≤ 10000 * ((a * m) / 10000) := Nat.mul_le_mul_left 10000 hGe
    omega

/--
  Theorem 1 (Cap. 7 s.120AAZE +10% statutory ceiling):
  For every `firstTermMonthlyRentCents` and every signed `rvdRentIndexChangeBps`,
  `maxPermittedSecondTermRentCents` never exceeds `(firstTermMonthlyRentCents * 11000) / 10000`.
-/
theorem s120aaze_second_term_rent_never_exceeds_plus_10pct (inp : SduTenancyInput) :
    (evalSduTenancy inp).maxPermittedSecondTermRentCents ≤
      (inp.firstTermMonthlyRentCents * 11000) / 10000 := by
  unfold evalSduTenancy evalMaxPermittedSecondTermRentCents evalControlPercentageBps sduMaxRentIncreaseCapBps
  dsimp
  have hFactor :
      (10000 + if inp.rvdRentIndexChangeBps ≤ 1000 then inp.rvdRentIndexChangeBps else 1000).toNat ≤ 11000 := by
    omega
  have hMul :
      inp.firstTermMonthlyRentCents *
          (10000 + if inp.rvdRentIndexChangeBps ≤ 1000 then inp.rvdRentIndexChangeBps else 1000).toNat ≤
        inp.firstTermMonthlyRentCents * 11000 :=
    Nat.mul_le_mul_left inp.firstTermMonthlyRentCents hFactor
  exact Nat.div_le_div_right hMul

/--
  Theorem 2 (Cap. 7 s.120AAZE mandatory rent reduction on negative RVD index):
  Whenever `rvdRentIndexChangeBps < 0`, `mandatoryReductionApplies = true`,
  `maxPermittedSecondTermRentCents ≤ firstTermMonthlyRentCents`, and for any positive
  `firstTermMonthlyRentCents > 0` with `-10000 ≤ rvdRentIndexChangeBps < 0`, freezing rent at
  `proposedSecondTermRentCents = firstTermMonthlyRentCents` strictly violates `isRentCompliant`.
-/
theorem s120aaze_negative_index_mandates_rent_reduction
    (inp : SduTenancyInput)
    (hNeg : inp.rvdRentIndexChangeBps < 0) :
    let r := evalSduTenancy inp
    let rFrozen := evalSduTenancy { inp with proposedSecondTermRentCents := inp.firstTermMonthlyRentCents }
    r.mandatoryReductionApplies = true ∧
      r.maxPermittedSecondTermRentCents ≤ inp.firstTermMonthlyRentCents ∧
      (inp.firstTermMonthlyRentCents > 0 → -10000 ≤ inp.rvdRentIndexChangeBps →
        rFrozen.maxPermittedSecondTermRentCents < inp.firstTermMonthlyRentCents ∧
          rFrozen.isRentCompliant = false ∧
          rFrozen.rentExcessCents > 0) := by
  have hCtrl : evalControlPercentageBps inp.rvdRentIndexChangeBps = inp.rvdRentIndexChangeBps := by
    unfold evalControlPercentageBps sduMaxRentIncreaseCapBps
    omega
  have hFactorLt : (10000 + evalControlPercentageBps inp.rvdRentIndexChangeBps).toNat < 10000 := by
    rw [hCtrl]
    omega
  have hMaxLe :
      evalMaxPermittedSecondTermRentCents inp.firstTermMonthlyRentCents inp.rvdRentIndexChangeBps ≤
        inp.firstTermMonthlyRentCents := by
    unfold evalMaxPermittedSecondTermRentCents
    by_cases hPos : 0 < inp.firstTermMonthlyRentCents
    · exact Nat.le_of_lt (mul_div_lt_self_of_pos_of_lt_10000 hPos hFactorLt)
    · have hZero : inp.firstTermMonthlyRentCents = 0 := by omega
      simp [hZero]
  refine ⟨?_, hMaxLe, ?_⟩
  · unfold evalSduTenancy
    dsimp
    exact decide_eq_true hNeg
  · intro hPos _hFloor
    have hStrict :
        evalMaxPermittedSecondTermRentCents inp.firstTermMonthlyRentCents inp.rvdRentIndexChangeBps <
          inp.firstTermMonthlyRentCents := by
      unfold evalMaxPermittedSecondTermRentCents
      exact mul_div_lt_self_of_pos_of_lt_10000 hPos hFactorLt
    unfold evalSduTenancy
    dsimp
    refine ⟨hStrict, ?_, ?_⟩
    · simp only [decide_eq_false_iff_not]
      omega
    · omega

/--
  Theorem 3 (Cap. 7 s.120AAZE joint monotonicity):
  `controlPercentageBps` and `maxPermittedSecondTermRentCents` are monotonically non-decreasing
  in both `firstTermMonthlyRentCents` and `rvdRentIndexChangeBps`.
-/
theorem s120aaze_max_rent_monotone_in_first_rent_and_index
    (inp1 inp2 : SduTenancyInput)
    (hRent : inp1.firstTermMonthlyRentCents ≤ inp2.firstTermMonthlyRentCents)
    (hIdx : inp1.rvdRentIndexChangeBps ≤ inp2.rvdRentIndexChangeBps) :
    (evalSduTenancy inp1).controlPercentageBps ≤ (evalSduTenancy inp2).controlPercentageBps ∧
      (evalSduTenancy inp1).maxPermittedSecondTermRentCents ≤
        (evalSduTenancy inp2).maxPermittedSecondTermRentCents := by
  have hCtrl :
      evalControlPercentageBps inp1.rvdRentIndexChangeBps ≤
        evalControlPercentageBps inp2.rvdRentIndexChangeBps := by
    unfold evalControlPercentageBps sduMaxRentIncreaseCapBps
    omega
  have hFactor :
      (10000 + evalControlPercentageBps inp1.rvdRentIndexChangeBps).toNat ≤
        (10000 + evalControlPercentageBps inp2.rvdRentIndexChangeBps).toNat := by
    omega
  have hMul :
      inp1.firstTermMonthlyRentCents * (10000 + evalControlPercentageBps inp1.rvdRentIndexChangeBps).toNat ≤
        inp2.firstTermMonthlyRentCents * (10000 + evalControlPercentageBps inp2.rvdRentIndexChangeBps).toNat :=
    Nat.mul_le_mul hRent hFactor
  refine ⟨hCtrl, ?_⟩
  unfold evalSduTenancy evalMaxPermittedSecondTermRentCents
  dsimp
  exact Nat.div_le_div_right hMul

/--
  Theorem 4 (Cap. 7 ss.120AAZL & 120AAZM zero-markup utility & prohibited-fee compliance):
  `isUtilityCompliant = true` if and only if apportioned tenant utility reimbursements do not
  exceed the official utility bill AND non-permitted charges are strictly zero.
-/
theorem s120aazl_s120aazm_zero_markup_utility_compliance_iff (inp : SduTenancyInput) :
    (evalSduTenancy inp).isUtilityCompliant = true ↔
      inp.sumApportionedTenantUtilityCents ≤ inp.officialUtilityBillCents ∧
        inp.nonPermittedChargesCents = 0 := by
  unfold evalSduTenancy
  dsimp
  simp only [decide_eq_true_eq]
  constructor
  · intro h
    omega
  · intro h
    omega

/--
  Theorem 5 (Cap. 7 s.120AAZT 60-day Form AR2 Notice of Tenancy deadline):
  Whenever `tenancyCommencementDate = some d` on or after Part IVA commencement (`2022-01-22`),
  `ar2NoticeDueDate = some (addDays d 60)`, omitted commencement dates map to `none`, and
  60-day calendar & day-number arithmetic holds across leap (`2024-01-22`, `2024-02-29`) and
  non-leap (`2022-01-22`, `2026-01-15`) dates.
-/
theorem s120aazt_ar2_deadline_exact_60_days
    (inp : SduTenancyInput) (d : YMD)
    (hComm : inp.tenancyCommencementDate = some d)
    (hValid : d.toKey ≥ cap7PartIvaCommencement.toKey) :
    (evalSduTenancy inp).ar2NoticeDueDate = some (addDays d 60) ∧
      (evalSduTenancy { inp with tenancyCommencementDate := none }).ar2NoticeDueDate = none ∧
      addDays { year := 2022, month := 1, day := 22 } 60 = { year := 2022, month := 3, day := 23 } ∧
      addDays { year := 2024, month := 1, day := 22 } 60 = { year := 2024, month := 3, day := 22 } ∧
      addDays { year := 2024, month := 2, day := 29 } 60 = { year := 2024, month := 4, day := 29 } ∧
      addDays { year := 2026, month := 1, day := 15 } 60 = { year := 2026, month := 3, day := 16 } ∧
      toDayNum (addDays { year := 2024, month := 2, day := 29 } 60) =
        toDayNum { year := 2024, month := 2, day := 29 } + 60 := by
  refine ⟨?_, rfl, ?_⟩
  · unfold evalSduTenancy evalAr2NoticeDueDate sduAr2NoticeDeadlineDays
    dsimp
    rw [hComm]
    simp [hValid]
  · decide

end HKRules.Rules.Cap7.SduTenancy
