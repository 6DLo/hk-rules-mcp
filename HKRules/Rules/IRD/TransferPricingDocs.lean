/-
  HKRules.Rules.IRD.TransferPricingDocs
  Clean-room formalization of Hong Kong Inland Revenue Ordinance (Cap. 112)
  Part 8AA (s. 50AAF arm's length principle), Part 9A (ss. 58C, 58E, 58F, 58H
  transfer pricing documentation & CbCR), and Schedule 17I exemptions:
  - Effective-date routing: Master/Local File >= 2018-04-01; CbCR >= 2018-01-01
  - Schedule 17I business-size exemption (>= 2 of 3: HK$400M rev, HK$300M assets, 100 staff)
  - Schedule 17I controlled transaction volume exemptions (HK$220M property transfers,
    HK$110M financial assets, HK$110M intangibles, HK$44M other)
  - Month-end-clamped deadlines from period end: 9m Master/Local File, 3m CbCR notification,
    12m CbCR filing; 7-year retention when Master/Local File is required
  - CbCR scope gate: HK$6.8B HK UPE or EUR 750M non-HK UPE preceding-year consolidated revenue
  - Arm's length principle (s. 50AAF) unconditionally applies
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.IRD.TransferPricingDocs

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Canonical rule identifier matching `hk_rules_mcp/rules/cap112_transfer_pricing_docs.py`. -/
def tpDocsRuleId : String := "ird.cap112.tp_docs_cbcr"

/-- Verification tier emitted by the Lean 4 kernel-verified evaluator. -/
def tpDocsVerificationTier : String := "tier3_lean4_proved"

/-- Master File / Local File commencement date key (`2018-04-01`, s. 58C). -/
def masterLocalCutoffKey : Nat := 20180401

/-- CbCR commencement date key (`2018-01-01`, s. 58E). -/
def cbcrCutoffKey : Nat := 20180101

/-- Minimum number of Schedule 17I business-size criteria required for exemption (`2` of `3`). -/
def sizeMinCriteriaMet : Nat := 2

/-- Sch. 17I business-size total revenue cap (`HK$400,000,000` in HK cents). -/
def sizeMaxRevenueCents : Nat := 40000000000

/-- Sch. 17I business-size total assets cap (`HK$300,000,000` in HK cents). -/
def sizeMaxAssetsCents : Nat := 30000000000

/-- Sch. 17I business-size average employees cap (`100`). -/
def sizeMaxEmployees : Nat := 100

/-- Sch. 17I property transfers exemption cap (`HK$220,000,000` in HK cents). -/
def txMaxPropertyCents : Nat := 22000000000

/-- Sch. 17I financial assets exemption cap (`HK$110,000,000` in HK cents). -/
def txMaxFinancialAssetsCents : Nat := 11000000000

/-- Sch. 17I intangibles exemption cap (`HK$110,000,000` in HK cents). -/
def txMaxIntangiblesCents : Nat := 11000000000

/-- Sch. 17I other controlled transactions exemption cap (`HK$44,000,000` in HK cents). -/
def txMaxOtherCents : Nat := 4400000000

/-- s. 58E CbCR consolidated revenue threshold for HK UPE (`HK$6.8B` in HK cents). -/
def cbcrThresholdHkdCents : Nat := 680000000000

/-- s. 58E CbCR consolidated revenue threshold for non-HK UPE (`EUR 750M` in EUR cents). -/
def cbcrThresholdEurCents : Nat := 75000000000

/-- Master/Local File preparation deadline in months after period end (`9`, s. 58C). -/
def masterLocalDueMonths : Nat := 9

/-- CbCR notification deadline in months after period end (`3`, s. 58H). -/
def cbcrNotificationDueMonths : Nat := 3

/-- CbCR filing deadline in months after period end (`12`, s. 58F). -/
def cbcrFilingDueMonths : Nat := 12

/-- Master/Local File retention requirement in years (`7`, s. 58C). -/
def masterLocalRetentionYears : Nat := 7

/-- Upper cent bound enforced at the CLI/API boundary (`10^15`). -/
def maxCentsBound : Nat := 1000000000000000

/-- Upper average-employees bound enforced at the CLI/API boundary (`10,000,000`). -/
def maxEmployeesBound : Nat := 10000000

/-- Exported Lean 4 theorem names embedded in Proof-Carrying JSON receipts. -/
def tpDocsLeanTheorems : List String := [
  "HKRules.Rules.IRD.TransferPricingDocs.master_local_requires_commencement",
  "HKRules.Rules.IRD.TransferPricingDocs.size_exemption_iff_two_of_three",
  "HKRules.Rules.IRD.TransferPricingDocs.all_tx_exempt_exempts_both_files",
  "HKRules.Rules.IRD.TransferPricingDocs.master_iff_local_and_nonempty_categories",
  "HKRules.Rules.IRD.TransferPricingDocs.local_file_categories_monotone_in_tx",
  "HKRules.Rules.IRD.TransferPricingDocs.size_exemption_antitone_in_size",
  "HKRules.Rules.IRD.TransferPricingDocs.cbcr_requires_commencement_and_revenue_gate",
  "HKRules.Rules.IRD.TransferPricingDocs.cbcr_deadlines_present_iff_in_scope",
  "HKRules.Rules.IRD.TransferPricingDocs.arms_length_always_applies",
  "HKRules.Rules.IRD.TransferPricingDocs.addMonthsClamped_day_bounded"
]

/-- Input record for Cap. 112 TP Documentation & CbCR evaluation. -/
structure TpDocsInput where
  periodStartDate : YMD
  periodEndDate : YMD
  totalRevenueCents : Nat := 0
  totalAssetsCents : Nat := 0
  averageEmployees : Nat := 0
  propertyTransfersCents : Nat := 0
  financialAssetsCents : Nat := 0
  intangiblesCents : Nat := 0
  otherTransactionsCents : Nat := 0
  isHkUpe : Bool := true
  prevYrConsolidatedRevHkdCents : Nat := 0
  prevYrConsolidatedRevEurCents : Nat := 0
  deriving Repr, DecidableEq

/-- Output record matching `hk_cap112_tp_docs_eval`. -/
structure TpDocsResult where
  periodStartDate : YMD
  periodEndDate : YMD
  masterLocalRegimeInForce : Bool
  cbcrRegimeInForce : Bool
  sizeRevenueMet : Bool
  sizeAssetsMet : Bool
  sizeEmployeesMet : Bool
  sizeCriteriaMetCount : Nat
  sizeExemptionApplied : Bool
  txPropertyExceeds : Bool
  txFinancialAssetsExceeds : Bool
  txIntangiblesExceeds : Bool
  txOtherExceeds : Bool
  allTxCategoriesExempt : Bool
  masterFileRequired : Bool
  localFileRequired : Bool
  localFileCategoriesRequired : List String
  masterLocalFileDueDate : Option YMD
  masterLocalFileRetentionYears : Option Nat
  isHkUpe : Bool
  cbcrThresholdCurrency : String
  cbcrThresholdCents : Nat
  cbcrRevenueCheckedCents : Nat
  cbcrInScope : Bool
  cbcrNotificationRequired : Bool
  cbcrHkUpeFilingRequired : Bool
  cbcrSecondaryFilingCheckRequired : Bool
  cbcrNotificationDueDate : Option YMD
  cbcrFilingDueDate : Option YMD
  armsLengthPrincipleStillApplies : Bool
  deriving Repr, DecidableEq

/-- Calendar-month addition with day clamped to the target month's length. -/
def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let total := d.year * 12 + (d.month - 1) + months
  let year := total / 12
  let month := total % 12 + 1
  { year := year, month := month, day := min d.day (daysInMonth year month) }

/-- Count how many of the 3 Sch. 17I business-size exemption conditions are satisfied. -/
def sizeCriteriaCount (rev assets emp : Nat) : Nat :=
  (if rev ≤ sizeMaxRevenueCents then 1 else 0) +
    (if assets ≤ sizeMaxAssetsCents then 1 else 0) +
    (if emp ≤ sizeMaxEmployees then 1 else 0)

/-- Build the ordered list of exceeding controlled transaction categories requiring Local File coverage. -/
def requiredTxCategories (propEx finEx intangEx otherEx : Bool) : List String :=
  (if propEx then ["property_transfers"] else []) ++
    (if finEx then ["financial_assets"] else []) ++
    (if intangEx then ["intangibles"] else []) ++
    (if otherEx then ["other_transactions"] else [])

/-- Deterministic Cap. 112 Part 8AA / Part 9A / Sch. 17I evaluator. -/
def evalTpDocs (inp : TpDocsInput) : TpDocsResult :=
  let mlInForce := decide (inp.periodStartDate.toKey ≥ masterLocalCutoffKey)
  let cbcrInForce := decide (inp.periodStartDate.toKey ≥ cbcrCutoffKey)
  let revMet := decide (inp.totalRevenueCents ≤ sizeMaxRevenueCents)
  let assetsMet := decide (inp.totalAssetsCents ≤ sizeMaxAssetsCents)
  let empMet := decide (inp.averageEmployees ≤ sizeMaxEmployees)
  let sizeCount := sizeCriteriaCount inp.totalRevenueCents inp.totalAssetsCents inp.averageEmployees
  let sizeExempt := decide (sizeCount ≥ sizeMinCriteriaMet)
  let propEx := decide (inp.propertyTransfersCents > txMaxPropertyCents)
  let finEx := decide (inp.financialAssetsCents > txMaxFinancialAssetsCents)
  let intangEx := decide (inp.intangiblesCents > txMaxIntangiblesCents)
  let otherEx := decide (inp.otherTransactionsCents > txMaxOtherCents)
  let allTxExempt := !(propEx || finEx || intangEx || otherEx)
  let filesReq := mlInForce && !sizeExempt && !allTxExempt
  let cats := if filesReq then requiredTxCategories propEx finEx intangEx otherEx else []
  let mlDue := if filesReq then some (addMonthsClamped inp.periodEndDate masterLocalDueMonths) else none
  let mlRet := if filesReq then some masterLocalRetentionYears else none
  let cbcrCurrency := if inp.isHkUpe then "HKD" else "EUR"
  let cbcrThresh := if inp.isHkUpe then cbcrThresholdHkdCents else cbcrThresholdEurCents
  let cbcrRevChecked :=
    if inp.isHkUpe then inp.prevYrConsolidatedRevHkdCents else inp.prevYrConsolidatedRevEurCents
  let cbcrScope := cbcrInForce && decide (cbcrRevChecked ≥ cbcrThresh)
  let cbcrNotifDue := if cbcrScope then some (addMonthsClamped inp.periodEndDate cbcrNotificationDueMonths) else none
  let cbcrFileDue := if cbcrScope then some (addMonthsClamped inp.periodEndDate cbcrFilingDueMonths) else none
  {
    periodStartDate := inp.periodStartDate
    periodEndDate := inp.periodEndDate
    masterLocalRegimeInForce := mlInForce
    cbcrRegimeInForce := cbcrInForce
    sizeRevenueMet := revMet
    sizeAssetsMet := assetsMet
    sizeEmployeesMet := empMet
    sizeCriteriaMetCount := sizeCount
    sizeExemptionApplied := sizeExempt
    txPropertyExceeds := propEx
    txFinancialAssetsExceeds := finEx
    txIntangiblesExceeds := intangEx
    txOtherExceeds := otherEx
    allTxCategoriesExempt := allTxExempt
    masterFileRequired := filesReq
    localFileRequired := filesReq
    localFileCategoriesRequired := cats
    masterLocalFileDueDate := mlDue
    masterLocalFileRetentionYears := mlRet
    isHkUpe := inp.isHkUpe
    cbcrThresholdCurrency := cbcrCurrency
    cbcrThresholdCents := cbcrThresh
    cbcrRevenueCheckedCents := cbcrRevChecked
    cbcrInScope := cbcrScope
    cbcrNotificationRequired := cbcrScope
    cbcrHkUpeFilingRequired := cbcrScope && inp.isHkUpe
    cbcrSecondaryFilingCheckRequired := cbcrScope && !inp.isHkUpe
    cbcrNotificationDueDate := cbcrNotifDue
    cbcrFilingDueDate := cbcrFileDue
    armsLengthPrincipleStillApplies := true
  }

/-! ## General Property Theorems -/

/-- Theorem 1: Before 2018-04-01, neither Master File nor Local File is required (nor deadline/categories). -/
theorem master_local_requires_commencement (inp : TpDocsInput)
    (hPre : inp.periodStartDate.toKey < masterLocalCutoffKey) :
    (evalTpDocs inp).masterLocalRegimeInForce = false ∧
      (evalTpDocs inp).masterFileRequired = false ∧
      (evalTpDocs inp).localFileRequired = false ∧
      (evalTpDocs inp).localFileCategoriesRequired = [] ∧
      (evalTpDocs inp).masterLocalFileDueDate = none ∧
      (evalTpDocs inp).masterLocalFileRetentionYears = none := by
  have hFalse : decide (inp.periodStartDate.toKey ≥ masterLocalCutoffKey) = false :=
    decide_eq_false (by omega)
  simp [evalTpDocs, hFalse]

/-- Theorem 2: Business-size exemption holds iff at least 2 of 3 criteria are met, and exempts both files. -/
theorem size_exemption_iff_two_of_three (inp : TpDocsInput) :
    (evalTpDocs inp).sizeExemptionApplied =
      decide ((evalTpDocs inp).sizeCriteriaMetCount ≥ sizeMinCriteriaMet) ∧
    ((evalTpDocs inp).sizeExemptionApplied = true →
      (evalTpDocs inp).masterFileRequired = false ∧
        (evalTpDocs inp).localFileRequired = false ∧
        (evalTpDocs inp).localFileCategoriesRequired = []) := by
  refine ⟨rfl, ?_⟩
  intro hExempt
  dsimp [evalTpDocs] at hExempt ⊢
  simp [hExempt]

/-- Theorem 3: If all four controlled transaction categories are within threshold, both files are exempt. -/
theorem all_tx_exempt_exempts_both_files (inp : TpDocsInput)
    (hProp : inp.propertyTransfersCents ≤ txMaxPropertyCents)
    (hFin : inp.financialAssetsCents ≤ txMaxFinancialAssetsCents)
    (hIntang : inp.intangiblesCents ≤ txMaxIntangiblesCents)
    (hOther : inp.otherTransactionsCents ≤ txMaxOtherCents) :
    (evalTpDocs inp).allTxCategoriesExempt = true ∧
      (evalTpDocs inp).masterFileRequired = false ∧
      (evalTpDocs inp).localFileRequired = false ∧
      (evalTpDocs inp).localFileCategoriesRequired = [] := by
  have hp : decide (inp.propertyTransfersCents > txMaxPropertyCents) = false := decide_eq_false (by omega)
  have hf : decide (inp.financialAssetsCents > txMaxFinancialAssetsCents) = false := decide_eq_false (by omega)
  have hi : decide (inp.intangiblesCents > txMaxIntangiblesCents) = false := decide_eq_false (by omega)
  have ho : decide (inp.otherTransactionsCents > txMaxOtherCents) = false := decide_eq_false (by omega)
  simp [evalTpDocs, hp, hf, hi, ho]

/-- Theorem 4: Master File and Local File requirements coincide, and files are required iff categories list is non-empty. -/
theorem master_iff_local_and_nonempty_categories (inp : TpDocsInput) :
    (evalTpDocs inp).masterFileRequired = (evalTpDocs inp).localFileRequired ∧
      ((evalTpDocs inp).localFileRequired = true ↔
        (evalTpDocs inp).localFileCategoriesRequired ≠ []) := by
  refine ⟨rfl, ?_⟩
  dsimp [evalTpDocs, requiredTxCategories]
  cases hML : decide (inp.periodStartDate.toKey ≥ masterLocalCutoffKey) <;>
  cases hSz : decide (sizeCriteriaCount inp.totalRevenueCents inp.totalAssetsCents inp.averageEmployees ≥ sizeMinCriteriaMet) <;>
  cases hp : decide (inp.propertyTransfersCents > txMaxPropertyCents) <;>
  cases hf : decide (inp.financialAssetsCents > txMaxFinancialAssetsCents) <;>
  cases hi : decide (inp.intangiblesCents > txMaxIntangiblesCents) <;>
  cases ho : decide (inp.otherTransactionsCents > txMaxOtherCents) <;>
  simp

/-- Theorem 5: Raising any controlled transaction amount never removes a required category or turns Local File off. -/
theorem local_file_categories_monotone_in_tx (inp : TpDocsInput)
    (p2 f2 i2 o2 : Nat)
    (hp : inp.propertyTransfersCents ≤ p2)
    (hf : inp.financialAssetsCents ≤ f2)
    (hi : inp.intangiblesCents ≤ i2)
    (ho : inp.otherTransactionsCents ≤ o2) :
    let out1 := evalTpDocs inp
    let out2 := evalTpDocs {
      inp with
      propertyTransfersCents := p2
      financialAssetsCents := f2
      intangiblesCents := i2
      otherTransactionsCents := o2
    }
    (out1.localFileRequired = true → out2.localFileRequired = true) ∧
      (∀ cat, cat ∈ out1.localFileCategoriesRequired → cat ∈ out2.localFileCategoriesRequired) := by
  have hpImp : txMaxPropertyCents < inp.propertyTransfersCents → txMaxPropertyCents < p2 := by omega
  have hfImp : txMaxFinancialAssetsCents < inp.financialAssetsCents → txMaxFinancialAssetsCents < f2 := by omega
  have hiImp : txMaxIntangiblesCents < inp.intangiblesCents → txMaxIntangiblesCents < i2 := by omega
  have hoImp : txMaxOtherCents < inp.otherTransactionsCents → txMaxOtherCents < o2 := by omega
  dsimp [evalTpDocs, requiredTxCategories]
  constructor
  · intro h1
    simp only [Bool.and_eq_true, Bool.not_eq_true', Bool.or_eq_true, Bool.not_eq_false',
      decide_eq_true_eq, decide_eq_false_iff_not] at h1 ⊢
    rcases h1 with ⟨⟨hML, hSz⟩, ((hP | hF) | hI) | hO⟩
    · exact ⟨⟨hML, hSz⟩, Or.inl (Or.inl (Or.inl (hpImp hP)))⟩
    · exact ⟨⟨hML, hSz⟩, Or.inl (Or.inl (Or.inr (hfImp hF)))⟩
    · exact ⟨⟨hML, hSz⟩, Or.inl (Or.inr (hiImp hI))⟩
    · exact ⟨⟨hML, hSz⟩, Or.inr (hoImp hO)⟩
  · intro cat hCat
    split at hCat
    · rename_i h1
      have h2 :
          (decide (inp.periodStartDate.toKey ≥ masterLocalCutoffKey) &&
            !decide (sizeCriteriaCount inp.totalRevenueCents inp.totalAssetsCents inp.averageEmployees ≥ sizeMinCriteriaMet) &&
            !(!(decide (p2 > txMaxPropertyCents) || decide (f2 > txMaxFinancialAssetsCents) ||
              decide (i2 > txMaxIntangiblesCents) || decide (o2 > txMaxOtherCents)))) = true := by
        simp only [Bool.and_eq_true, Bool.not_eq_true', Bool.or_eq_true, Bool.not_eq_false',
          decide_eq_true_eq, decide_eq_false_iff_not] at h1 ⊢
        rcases h1 with ⟨⟨hML, hSz⟩, ((hP | hF) | hI) | hO⟩
        · exact ⟨⟨hML, hSz⟩, Or.inl (Or.inl (Or.inl (hpImp hP)))⟩
        · exact ⟨⟨hML, hSz⟩, Or.inl (Or.inl (Or.inr (hfImp hF)))⟩
        · exact ⟨⟨hML, hSz⟩, Or.inl (Or.inr (hiImp hI))⟩
        · exact ⟨⟨hML, hSz⟩, Or.inr (hoImp hO)⟩
      simp only [h2, ↓reduceIte]
      have hMem : ∀ (b1 b2 : Bool) (s : String),
          (b1 = true → b2 = true) → cat ∈ (if b1 = true then [s] else []) → cat ∈ (if b2 = true then [s] else []) := by
        intro b1 b2 s hImp hm
        cases b1 <;> cases b2 <;> simp_all
      simp only [List.mem_append] at hCat ⊢
      rcases hCat with ((hP | hF) | hI) | hO
      · exact Or.inl (Or.inl (Or.inl (hMem _ _ _ (fun h => decide_eq_true (hpImp (of_decide_eq_true h))) hP)))
      · exact Or.inl (Or.inl (Or.inr (hMem _ _ _ (fun h => decide_eq_true (hfImp (of_decide_eq_true h))) hF)))
      · exact Or.inl (Or.inr (hMem _ _ _ (fun h => decide_eq_true (hiImp (of_decide_eq_true h))) hI))
      · exact Or.inr (hMem _ _ _ (fun h => decide_eq_true (hoImp (of_decide_eq_true h))) hO)
    · simp at hCat

/-- Theorem 6: Increasing revenue, assets, or employees is antitone in size exemption (never turns exemption on). -/
theorem size_exemption_antitone_in_size (inp : TpDocsInput)
    (r2 a2 e2 : Nat)
    (hr : inp.totalRevenueCents ≤ r2)
    (ha : inp.totalAssetsCents ≤ a2)
    (he : inp.averageEmployees ≤ e2) :
    let out1 := evalTpDocs inp
    let out2 := evalTpDocs { inp with totalRevenueCents := r2, totalAssetsCents := a2, averageEmployees := e2 }
    out2.sizeCriteriaMetCount ≤ out1.sizeCriteriaMetCount ∧
      (out2.sizeExemptionApplied = true → out1.sizeExemptionApplied = true) ∧
      (out1.masterFileRequired = true → out2.masterFileRequired = true) := by
  dsimp [evalTpDocs, sizeCriteriaCount]
  have hrLe : (if r2 ≤ sizeMaxRevenueCents then 1 else 0) ≤
      (if inp.totalRevenueCents ≤ sizeMaxRevenueCents then 1 else 0) := by split <;> split <;> omega
  have haLe : (if a2 ≤ sizeMaxAssetsCents then 1 else 0) ≤
      (if inp.totalAssetsCents ≤ sizeMaxAssetsCents then 1 else 0) := by split <;> split <;> omega
  have heLe : (if e2 ≤ sizeMaxEmployees then 1 else 0) ≤
      (if inp.averageEmployees ≤ sizeMaxEmployees then 1 else 0) := by split <;> split <;> omega
  have hCountLe :
      ((if r2 ≤ sizeMaxRevenueCents then 1 else 0) +
        (if a2 ≤ sizeMaxAssetsCents then 1 else 0) +
        (if e2 ≤ sizeMaxEmployees then 1 else 0)) ≤
      ((if inp.totalRevenueCents ≤ sizeMaxRevenueCents then 1 else 0) +
        (if inp.totalAssetsCents ≤ sizeMaxAssetsCents then 1 else 0) +
        (if inp.averageEmployees ≤ sizeMaxEmployees then 1 else 0)) := by omega
  refine ⟨hCountLe, ?_, ?_⟩
  · intro h2
    have := of_decide_eq_true h2
    exact decide_eq_true (by omega)
  · intro h1
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at h1 ⊢
    refine ⟨⟨h1.1.1, decide_eq_false ?_⟩, h1.2⟩
    have := of_decide_eq_false h1.1.2
    omega

/-- Theorem 7: CbCR applies iff accounting period starts >= 2018-01-01 and checked revenue meets the UPE threshold. -/
theorem cbcr_requires_commencement_and_revenue_gate (inp : TpDocsInput) :
    (evalTpDocs inp).cbcrInScope = true ↔
      inp.periodStartDate.toKey ≥ cbcrCutoffKey ∧
        (evalTpDocs inp).cbcrRevenueCheckedCents ≥ (evalTpDocs inp).cbcrThresholdCents := by
  dsimp [evalTpDocs]
  simp [Bool.and_eq_true]

/-- Theorem 8: CbCR notification (3m) and filing (12m) deadlines exist iff CbCR is in scope, with UPE split. -/
theorem cbcr_deadlines_present_iff_in_scope (inp : TpDocsInput) :
    (evalTpDocs inp).cbcrNotificationRequired = (evalTpDocs inp).cbcrInScope ∧
      (evalTpDocs inp).cbcrNotificationDueDate.isSome = (evalTpDocs inp).cbcrInScope ∧
      (evalTpDocs inp).cbcrFilingDueDate.isSome = (evalTpDocs inp).cbcrInScope ∧
      (evalTpDocs inp).cbcrHkUpeFilingRequired = ((evalTpDocs inp).cbcrInScope && inp.isHkUpe) ∧
      (evalTpDocs inp).cbcrSecondaryFilingCheckRequired = ((evalTpDocs inp).cbcrInScope && !inp.isHkUpe) := by
  dsimp [evalTpDocs]
  cases h : (decide (inp.periodStartDate.toKey ≥ cbcrCutoffKey) &&
      decide ((if inp.isHkUpe then inp.prevYrConsolidatedRevHkdCents else inp.prevYrConsolidatedRevEurCents) ≥
        (if inp.isHkUpe then cbcrThresholdHkdCents else cbcrThresholdEurCents))) <;> simp

/-- Theorem 9: The arm's length principle (Cap. 112 s. 50AAF) always continues to apply regardless of exemptions. -/
theorem arms_length_always_applies (inp : TpDocsInput) :
    (evalTpDocs inp).armsLengthPrincipleStillApplies = true := by
  rfl

/-- Theorem 10: Calendar-month addition with clamping always yields a valid month 1..12 and bounded day. -/
theorem addMonthsClamped_day_bounded (d : YMD) (months : Nat) :
    let res := addMonthsClamped d months
    1 ≤ res.month ∧ res.month ≤ 12 ∧ res.day ≤ daysInMonth res.year res.month := by
  dsimp [addMonthsClamped]
  refine ⟨by omega, by omega, Nat.min_le_right _ _⟩

/-! ## Strict CLI Parser & Receipt Renderer -/

private def jOptYmd : Option YMD → String
  | some d => jStr d.toISO
  | none => "null"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

/-- Reject leading zeros (except bare `"0"`), whitespace, underscores, signs, and non-ASCII digits. -/
private def parseStrictNatIn (label : String) (lo hi : Nat) (s : String) : Except String Nat :=
  if s.isEmpty || !s.all (fun c => '0' ≤ c && c ≤ '9') then
    .error s!"Invalid non-negative integer for {label}: {s}"
  else if s.length > 1 && s.startsWith "0" then
    .error s!"Leading zeros not permitted for {label}: {s}"
  else
    match s.toNat? with
    | some n =>
      if lo ≤ n && n ≤ hi then .ok n
      else .error s!"{label} out of range ({lo}..{hi}): {s}"
    | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseStrictBool01 (label s : String) : Except String Bool :=
  match s with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"Invalid 0/1 flag for {label}: {s}"

private def isDigitsOnly (s : String) : Bool :=
  !s.isEmpty && s.all (fun c => '0' ≤ c && c ≤ '9')

/-- Reject leading/trailing whitespace, non-ASCII characters, and out-of-range dates. -/
private def parseStrictIsoDate (label s : String) : Except String YMD :=
  match s.splitOn "-" with
  | [yStr, mStr, dStr] =>
    if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
        isDigitsOnly yStr && isDigitsOnly mStr && isDigitsOnly dStr then
      match yStr.toNat?, mStr.toNat?, dStr.toNat? with
      | some y, some m, some d =>
        let maxDay := daysInMonth y m
        if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
          .ok { year := y, month := m, day := d }
        else
          .error s!"Invalid YYYY-MM-DD date for {label}: {s}"
      | _, _, _ => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"
    else
      .error s!"Invalid YYYY-MM-DD date for {label}: {s}"
  | _ => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

/-- Serialize a `TpDocsResult` into its canonical Proof-Carrying JSON receipt. -/
def renderTpDocsJsonReceipt (r : TpDocsResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr tpDocsRuleId),
    ("verification_tier", jStr tpDocsVerificationTier),
    ("period_start_date", jStr r.periodStartDate.toISO),
    ("period_end_date", jStr r.periodEndDate.toISO),
    ("master_local_regime_in_force", jBool r.masterLocalRegimeInForce),
    ("cbcr_regime_in_force", jBool r.cbcrRegimeInForce),
    ("size_revenue_met", jBool r.sizeRevenueMet),
    ("size_assets_met", jBool r.sizeAssetsMet),
    ("size_employees_met", jBool r.sizeEmployeesMet),
    ("size_criteria_met_count", jNat r.sizeCriteriaMetCount),
    ("size_exemption_applied", jBool r.sizeExemptionApplied),
    ("tx_property_exceeds", jBool r.txPropertyExceeds),
    ("tx_financial_assets_exceeds", jBool r.txFinancialAssetsExceeds),
    ("tx_intangibles_exceeds", jBool r.txIntangiblesExceeds),
    ("tx_other_exceeds", jBool r.txOtherExceeds),
    ("all_tx_categories_exempt", jBool r.allTxCategoriesExempt),
    ("master_file_required", jBool r.masterFileRequired),
    ("local_file_required", jBool r.localFileRequired),
    ("local_file_categories_required", jArr (r.localFileCategoriesRequired.map jStr)),
    ("master_local_file_due_date", jOptYmd r.masterLocalFileDueDate),
    ("master_local_file_retention_years", jOptNat r.masterLocalFileRetentionYears),
    ("is_hk_upe", jBool r.isHkUpe),
    ("cbcr_threshold_currency", jStr r.cbcrThresholdCurrency),
    ("cbcr_threshold_cents", jNat r.cbcrThresholdCents),
    ("cbcr_revenue_checked_cents", jNat r.cbcrRevenueCheckedCents),
    ("cbcr_in_scope", jBool r.cbcrInScope),
    ("cbcr_notification_required", jBool r.cbcrNotificationRequired),
    ("cbcr_hk_upe_filing_required", jBool r.cbcrHkUpeFilingRequired),
    ("cbcr_secondary_filing_check_required", jBool r.cbcrSecondaryFilingCheckRequired),
    ("cbcr_notification_due_date", jOptYmd r.cbcrNotificationDueDate),
    ("cbcr_filing_due_date", jOptYmd r.cbcrFilingDueDate),
    ("arms_length_principle_still_applies", jBool r.armsLengthPrincipleStillApplies),
    ("lean_theorems", jArr (tpDocsLeanTheorems.map jStr))
  ]

/--
  `hk-rules cap112-tp-docs <period_start_date> <period_end_date> <total_revenue_cents>
  <total_assets_cents> <average_employees> <property_transfers_cents> <financial_assets_cents>
  <intangibles_cents> <other_transactions_cents> <is_hk_upe 0|1>
  <prev_yr_consolidated_rev_hkd_cents> <prev_yr_consolidated_rev_eur_cents>`
-/
def evalTpDocsCli
    (startStr endStr revStr assetsStr empStr propStr finStr intangStr otherStr hkUpeStr
      prevHkdStr prevEurStr : String) : Except String String := do
  let startDt ← parseStrictIsoDate "period_start_date" startStr
  let endDt ← parseStrictIsoDate "period_end_date" endStr
  if endDt.toKey < startDt.toKey then
    throw "Field 'period_end_date' must be on or after 'period_start_date'."
  let inp : TpDocsInput := {
    periodStartDate := startDt
    periodEndDate := endDt
    totalRevenueCents := ← parseStrictNatIn "total_revenue_cents" 0 maxCentsBound revStr
    totalAssetsCents := ← parseStrictNatIn "total_assets_cents" 0 maxCentsBound assetsStr
    averageEmployees := ← parseStrictNatIn "average_employees" 0 maxEmployeesBound empStr
    propertyTransfersCents := ← parseStrictNatIn "property_transfers_cents" 0 maxCentsBound propStr
    financialAssetsCents := ← parseStrictNatIn "financial_assets_cents" 0 maxCentsBound finStr
    intangiblesCents := ← parseStrictNatIn "intangibles_cents" 0 maxCentsBound intangStr
    otherTransactionsCents := ← parseStrictNatIn "other_transactions_cents" 0 maxCentsBound otherStr
    isHkUpe := ← parseStrictBool01 "is_hk_upe" hkUpeStr
    prevYrConsolidatedRevHkdCents := ← parseStrictNatIn "prev_yr_consolidated_rev_hkd_cents" 0 maxCentsBound prevHkdStr
    prevYrConsolidatedRevEurCents := ← parseStrictNatIn "prev_yr_consolidated_rev_eur_cents" 0 maxCentsBound prevEurStr
  }
  return renderTpDocsJsonReceipt (evalTpDocs inp)

private def runTpDocsCli (args : List String) : IO UInt32 := do
  match args with
  | [startStr, endStr, revStr, assetsStr, empStr, propStr, finStr, intangStr, otherStr, hkUpeStr, prevHkdStr, prevEurStr] =>
    match evalTpDocsCli startStr endStr revStr assetsStr empStr propStr finStr intangStr otherStr hkUpeStr prevHkdStr prevEurStr with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules cap112-tp-docs <period_start_date> <period_end_date> <total_revenue_cents> <total_assets_cents> <average_employees> <property_transfers_cents> <financial_assets_cents> <intangibles_cents> <other_transactions_cents> <is_hk_upe 0|1> <prev_yr_consolidated_rev_hkd_cents> <prev_yr_consolidated_rev_eur_cents>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap112-tp-docs", runTpDocsCli)
]

end HKRules.Rules.IRD.TransferPricingDocs
