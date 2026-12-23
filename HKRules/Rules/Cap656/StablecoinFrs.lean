/-
  HKRules.Rules.Cap656.StablecoinFrs
  Clean-room formalization of the Stablecoins Ordinance (Cap. 656, effective 2025-08-01;
  L.N. 126 of 2025), mirroring `hk_stablecoin_frs_eval` in
  `hk_rules_mcp/rules/cap656_stablecoin_frs.py`:
  - Commencement (2025-08-01) and s. 5 extraterritorial HKD-referenced FRS licensing trigger
  - Schedule 2 s. 4 minimum paid-up share capital (HK$25,000,000 for non-banks; Cap. 155 AI exempt)
  - Schedule 2 s. 5 100% segregated liquid reserve backing inclusive of frozen/blacklisted tokens
  - Schedule 2 s. 6 par redemption (T+1 per HKMA Guideline) and Schedule 2 s. 15 0 bps zero-interest ban
  - s. 9 and L.N. 126 of 2025 retail vs Cap. 571/571D Professional Investor offering gates
  - ss. 8-10 criminal penalty ceilings (summary, indictment, and s. 10 unauthorized advertising)

  Every exported theorem is stated about `evalStablecoinFrs`, the function the
  `hk-rules cap656-stablecoin-frs` CLI calls.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap656.StablecoinFrs

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Parameters -/

/-- Commencement date of Cap. 656. -/
def commencementDate : YMD := { year := 2025, month := 8, day := 1 }

/-- Schedule 2 s. 4 non-AI minimum paid-up share capital: HK$25,000,000 in cents. -/
def minPaidUpCapitalNonAiCents : Nat := 2500000000

/-- Schedule 2 s. 6 maximum standard redemption timeline in business days (T+1 per HKMA Guideline). -/
def maxRedemptionBusinessDays : Nat := 1

/-- ss. 8-9 summary conviction ceilings in integer HK cents and months. -/
def summaryMaxFineCents : Nat := 50000000
def summaryMaxImprisonmentMonths : Nat := 24
def summaryDailyFineCents : Nat := 1000000

/-- ss. 8-9 indictment conviction ceilings in integer HK cents and months. -/
def indictmentMaxFineCents : Nat := 500000000
def indictmentMaxImprisonmentMonths : Nat := 84
def indictmentDailyFineCents : Nat := 10000000

/-- s. 10 Level 5 unauthorized advertising ceilings in integer HK cents and months. -/
def advertisingLevel5MaxFineCents : Nat := 5000000
def advertisingMaxImprisonmentMonths : Nat := 6

/-- Input bounds matching the Python tool (`MAX_AMOUNT_CENTS`, `MAX_DAYS`, `MAX_BPS`). -/
def maxAmountCents : Nat := 1000000000000000
def maxDays : Nat := 3650
def maxBps : Nat := 100000

/-! ## Types -/

inductive InvestorClass where
  | retail
  | cap571ProfessionalInvestor
  deriving Repr, DecidableEq

def InvestorClass.toSlug : InvestorClass → String
  | .retail => "retail"
  | .cap571ProfessionalInvestor => "cap571_professional_investor"

structure StablecoinFrsInput where
  assessmentDate : YMD
  issuedInHk : Bool
  referencesHkd : Bool
  isAuthorizedInstitution : Bool := false
  paidUpCapitalCents : Nat := 0
  approvedResourcesCents : Nat := 0
  reserveMarketValueCents : Nat := 0
  circulatingActiveParCents : Nat := 0
  frozenParCents : Nat := 0
  reserveInSegregatedTrust : Bool := true
  redemptionSettlementBusinessDays : Nat := 1
  maApprovedRedemptionExtension : Bool := false
  redemptionAtPar : Bool := true
  holderYieldBps : Nat := 0
  isPermittedOfferor : Bool := true
  isHkmaLicensedFrs : Bool := false
  isMaExempt : Bool := false
  investorClass : InvestorClass := .retail
  unauthorizedAdvertising : Bool := false
  continuingOffenceDays : Nat := 0
  deriving Repr, DecidableEq

structure StablecoinFrsResult where
  assessmentDate : YMD
  inForce : Bool
  hkmaLicenseRequired : Bool
  s5ExtraterritorialHkdTrigger : Bool
  requiredCapitalFloorCents : Nat
  totalCapitalCents : Nat
  capitalCompliant : Bool
  capitalShortfallCents : Nat
  totalParOutstandingCents : Nat
  reserveAmountSufficient : Bool
  reserveActiveOnlySufficient : Bool
  reserveFrozenTrapTriggered : Bool
  reserveShortfallCents : Nat
  reserveCompliant : Bool
  redemptionTimely : Bool
  redemptionCompliant : Bool
  zeroInterestCompliant : Bool
  licenseeCompliant : Bool
  investorClass : InvestorClass
  offeringLawful : Bool
  offeringGateReason : String
  unlicensedIssuanceOffence : Bool
  unauthorizedOfferOffence : Bool
  principalOffenceExposed : Bool
  advertisingOffenceExposed : Bool
  maxSummaryFineCents : Nat
  maxSummaryImprisonmentMonths : Nat
  maxIndictmentFineCents : Nat
  maxIndictmentImprisonmentMonths : Nat
  maxAdvertisingFineCents : Nat
  maxAdvertisingImprisonmentMonths : Nat
  overallCompliant : Bool
  deriving Repr, DecidableEq

/-! ## Validation & Evaluator -/

def StablecoinFrsInput.firstError (inp : StablecoinFrsInput) : Option String :=
  if maxAmountCents < inp.paidUpCapitalCents then
    some s!"Field 'paid_up_capital_cents' out of range (0..{maxAmountCents})."
  else if maxAmountCents < inp.approvedResourcesCents then
    some s!"Field 'approved_resources_cents' out of range (0..{maxAmountCents})."
  else if maxAmountCents < inp.reserveMarketValueCents then
    some s!"Field 'reserve_market_value_cents' out of range (0..{maxAmountCents})."
  else if maxAmountCents < inp.circulatingActiveParCents then
    some s!"Field 'circulating_active_par_cents' out of range (0..{maxAmountCents})."
  else if maxAmountCents < inp.frozenParCents then
    some s!"Field 'frozen_par_cents' out of range (0..{maxAmountCents})."
  else if maxDays < inp.redemptionSettlementBusinessDays then
    some s!"Field 'redemption_settlement_business_days' out of range (0..{maxDays})."
  else if maxBps < inp.holderYieldBps then
    some s!"Field 'holder_yield_bps' out of range (0..{maxBps})."
  else if maxDays < inp.continuingOffenceDays then
    some s!"Field 'continuing_offence_days' out of range (0..{maxDays})."
  else
    none

def StablecoinFrsInput.receipt (inp : StablecoinFrsInput) : StablecoinFrsResult :=
  let inForce := decide (commencementDate.toKey ≤ inp.assessmentDate.toKey)
  let hkmaLicenseRequired := inForce && (inp.issuedInHk || inp.referencesHkd)
  let s5Trigger := inForce && !inp.issuedInHk && inp.referencesHkd
  let reqFloor := if inp.isAuthorizedInstitution then 0 else minPaidUpCapitalNonAiCents
  let totalCap := inp.paidUpCapitalCents + inp.approvedResourcesCents
  let capCompliant := inp.isAuthorizedInstitution || decide (minPaidUpCapitalNonAiCents ≤ totalCap)
  let capShortfall := if capCompliant then 0 else minPaidUpCapitalNonAiCents - totalCap
  let totalPar := inp.circulatingActiveParCents + inp.frozenParCents
  let resAmtSuff := decide (totalPar ≤ inp.reserveMarketValueCents)
  let resActiveSuff := decide (inp.circulatingActiveParCents ≤ inp.reserveMarketValueCents)
  let frozenTrap := decide (0 < inp.frozenParCents) && resActiveSuff && !resAmtSuff
  let resShortfall := if resAmtSuff then 0 else totalPar - inp.reserveMarketValueCents
  let resCompliant := inp.reserveInSegregatedTrust && resAmtSuff
  let redTimely := decide (inp.redemptionSettlementBusinessDays ≤ maxRedemptionBusinessDays) || inp.maApprovedRedemptionExtension
  let redCompliant := inp.redemptionAtPar && redTimely
  let zeroInt := decide (inp.holderYieldBps = 0)
  let licCompliant := capCompliant && resCompliant && redCompliant && zeroInt
  let licOrExempt := inp.isHkmaLicensedFrs || inp.isMaExempt
  let (offerLawful, offerReason) :=
    if !inForce then
      (true, "pre_commencement")
    else
      match inp.investorClass with
      | .retail =>
        let ok := inp.isPermittedOfferor && licOrExempt
        let reason :=
          if ok then "retail_permitted_licensed"
          else if !inp.isPermittedOfferor then "unpermitted_offeror"
          else "retail_unlicensed_frs_prohibited"
        (ok, reason)
      | .cap571ProfessionalInvestor =>
        let ok := inp.isPermittedOfferor
        let reason :=
          if !inp.isPermittedOfferor then "unpermitted_offeror"
          else if licOrExempt then "pi_permitted_licensed"
          else "pi_permitted_unlicensed_frs"
        (ok, reason)
  let unlicIss := hkmaLicenseRequired && !licOrExempt
  let unauthOffer := inForce && !offerLawful
  let principalOff := unlicIss || unauthOffer
  let advOff := inForce && inp.unauthorizedAdvertising
  let (sumFine, sumMos, indFine, indMos) :=
    if principalOff then
      ( summaryMaxFineCents + inp.continuingOffenceDays * summaryDailyFineCents,
        summaryMaxImprisonmentMonths,
        indictmentMaxFineCents + inp.continuingOffenceDays * indictmentDailyFineCents,
        indictmentMaxImprisonmentMonths )
    else
      (0, 0, 0, 0)
  let (advFine, advMos) :=
    if advOff then (advertisingLevel5MaxFineCents, advertisingMaxImprisonmentMonths) else (0, 0)
  let overall := !inForce || (!unlicIss && offerLawful && !advOff && (!inp.isHkmaLicensedFrs || licCompliant))
  {
    assessmentDate := inp.assessmentDate
    inForce := inForce
    hkmaLicenseRequired := hkmaLicenseRequired
    s5ExtraterritorialHkdTrigger := s5Trigger
    requiredCapitalFloorCents := reqFloor
    totalCapitalCents := totalCap
    capitalCompliant := capCompliant
    capitalShortfallCents := capShortfall
    totalParOutstandingCents := totalPar
    reserveAmountSufficient := resAmtSuff
    reserveActiveOnlySufficient := resActiveSuff
    reserveFrozenTrapTriggered := frozenTrap
    reserveShortfallCents := resShortfall
    reserveCompliant := resCompliant
    redemptionTimely := redTimely
    redemptionCompliant := redCompliant
    zeroInterestCompliant := zeroInt
    licenseeCompliant := licCompliant
    investorClass := inp.investorClass
    offeringLawful := offerLawful
    offeringGateReason := offerReason
    unlicensedIssuanceOffence := unlicIss
    unauthorizedOfferOffence := unauthOffer
    principalOffenceExposed := principalOff
    advertisingOffenceExposed := advOff
    maxSummaryFineCents := sumFine
    maxSummaryImprisonmentMonths := sumMos
    maxIndictmentFineCents := indFine
    maxIndictmentImprisonmentMonths := indMos
    maxAdvertisingFineCents := advFine
    maxAdvertisingImprisonmentMonths := advMos
    overallCompliant := overall
  }

/-- `hk_stablecoin_frs_eval`: first validation error, or the receipt. Called by the CLI. -/
def evalStablecoinFrs (inp : StablecoinFrsInput) : Except String StablecoinFrsResult :=
  match inp.firstError with
  | some msg => .error msg
  | none => .ok inp.receipt

/-! ## Helper Lemmas -/

private theorem eval_ok_iff (inp : StablecoinFrsInput) (r : StablecoinFrsResult) :
    evalStablecoinFrs inp = .ok r ↔ inp.firstError = none ∧ inp.receipt = r := by
  unfold evalStablecoinFrs
  cases inp.firstError <;> simp

/-! ## Exported General-Property Theorems -/

/-- Commencement (`2025-08-01`) and s. 5 extraterritorial HKD-referenced FRS licensing trigger. -/
theorem cap656_commencement_and_s5_extraterritorial_hkd_trigger
    (inp : StablecoinFrsInput) (r : StablecoinFrsResult) (h : evalStablecoinFrs inp = .ok r) :
    r.inForce = decide (commencementDate.toKey ≤ inp.assessmentDate.toKey) ∧
      (r.inForce = false →
        r.hkmaLicenseRequired = false ∧
          r.s5ExtraterritorialHkdTrigger = false ∧
          r.offeringLawful = true ∧
          r.unlicensedIssuanceOffence = false ∧
          r.maxSummaryFineCents = 0 ∧
          r.maxIndictmentFineCents = 0 ∧
          r.maxAdvertisingFineCents = 0) ∧
      (r.inForce = true → inp.issuedInHk = false → inp.referencesHkd = true →
        r.hkmaLicenseRequired = true ∧ r.s5ExtraterritorialHkdTrigger = true) ∧
      (r.inForce = true → inp.issuedInHk = false → inp.referencesHkd = false →
        r.hkmaLicenseRequired = false) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold StablecoinFrsInput.receipt
  cases hIn : decide (commencementDate.toKey ≤ inp.assessmentDate.toKey) <;>
    cases hHk : inp.issuedInHk <;>
    cases hHkd : inp.referencesHkd <;>
    simp

/-- Schedule 2 s. 4 capital gate: non-AI licensees must hold at least HK$25M (`2_500_000_000` cents)
    in paid-up capital plus MA-approved resources; Cap. 155 Authorized Institutions are exempt. -/
theorem cap656_non_ai_capital_gate
    (inp : StablecoinFrsInput) (r : StablecoinFrsResult) (h : evalStablecoinFrs inp = .ok r) :
    (inp.isAuthorizedInstitution = false →
      r.requiredCapitalFloorCents = minPaidUpCapitalNonAiCents ∧
        (r.capitalCompliant = true ↔
          minPaidUpCapitalNonAiCents ≤ inp.paidUpCapitalCents + inp.approvedResourcesCents) ∧
        r.capitalShortfallCents =
          minPaidUpCapitalNonAiCents - (inp.paidUpCapitalCents + inp.approvedResourcesCents)) ∧
      (inp.isAuthorizedInstitution = true →
        r.requiredCapitalFloorCents = 0 ∧
          r.capitalCompliant = true ∧
          r.capitalShortfallCents = 0) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold StablecoinFrsInput.receipt
  cases hAi : inp.isAuthorizedInstitution
  · simp only [Bool.false_eq_true, ↓reduceIte, Bool.false_or, decide_eq_true_eq, true_implies,
      forall_false, and_true, true_and]
    by_cases hCap : minPaidUpCapitalNonAiCents ≤ inp.paidUpCapitalCents + inp.approvedResourcesCents
    · simp [hCap]
    · simp [hCap]
  · simp

/-- Schedule 2 s. 5 100% reserve backing includes frozen/blacklisted tokens and is strictly stronger
    than backing active tokens alone whenever `frozenParCents > 0`. -/
theorem cap656_reserve_includes_frozen_tokens
    (inp : StablecoinFrsInput) (r : StablecoinFrsResult) (h : evalStablecoinFrs inp = .ok r) :
    r.totalParOutstandingCents = inp.circulatingActiveParCents + inp.frozenParCents ∧
      (r.reserveAmountSufficient = true ↔
        inp.circulatingActiveParCents + inp.frozenParCents ≤ inp.reserveMarketValueCents) ∧
      (r.reserveAmountSufficient = true → r.reserveActiveOnlySufficient = true) ∧
      r.reserveCompliant = (inp.reserveInSegregatedTrust && r.reserveAmountSufficient) ∧
      (0 < inp.frozenParCents →
        inp.circulatingActiveParCents ≤ inp.reserveMarketValueCents →
        inp.reserveMarketValueCents < inp.circulatingActiveParCents + inp.frozenParCents →
        r.reserveFrozenTrapTriggered = true ∧
          r.reserveAmountSufficient = false ∧
          r.reserveCompliant = false ∧
          r.licenseeCompliant = false) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold StablecoinFrsInput.receipt
  refine ⟨rfl, ?_, ?_, rfl, ?_⟩
  · simp [decide_eq_true_eq]
  · intro hSuff
    simp only [decide_eq_true_eq] at hSuff ⊢
    omega
  · intro hPos hAct hLt
    have hNotAll : ¬(inp.circulatingActiveParCents + inp.frozenParCents ≤ inp.reserveMarketValueCents) := by omega
    simp [decide_eq_true hPos, decide_eq_true hAct, decide_eq_false hNotAll]

/-- Schedule 2 s. 15 zero-interest invariant: `holderYieldBps = 0` is necessary for licensee compliance. -/
theorem cap656_zero_interest_invariant
    (inp : StablecoinFrsInput) (r : StablecoinFrsResult) (h : evalStablecoinFrs inp = .ok r) :
    (r.zeroInterestCompliant = true ↔ inp.holderYieldBps = 0) ∧
      (r.licenseeCompliant = true → inp.holderYieldBps = 0) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold StablecoinFrsInput.receipt
  simp [Bool.and_eq_true, decide_eq_true_eq]

/-- Schedule 2 s. 6 redemption gate: par redemption within T+1 business day (per HKMA Guideline, unless MA-approved)
    is necessary for licensee compliance. -/
theorem cap656_redemption_par_and_t1_gate
    (inp : StablecoinFrsInput) (r : StablecoinFrsResult) (h : evalStablecoinFrs inp = .ok r) :
    (r.redemptionCompliant = true ↔
        inp.redemptionAtPar = true ∧
          (inp.redemptionSettlementBusinessDays ≤ maxRedemptionBusinessDays ∨
            inp.maApprovedRedemptionExtension = true)) ∧
      (r.licenseeCompliant = true → r.redemptionCompliant = true) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold StablecoinFrsInput.receipt
  refine ⟨?_, ?_⟩
  · simp [Bool.and_eq_true, Bool.or_eq_true, decide_eq_true_eq]
  · intro hc
    simp only [Bool.and_eq_true] at hc ⊢
    exact hc.1.2

/-- s. 9 and L.N. 126 of 2025 offering gate: retail HK offering requires both a permitted offeror
    and an HKMA-licensed (or MA-exempt) FRS; unlicensed FRS may only be offered by a permitted
    intermediary to a Cap. 571/571D Professional Investor. -/
theorem cap656_retail_offer_requires_hkma_license
    (inp : StablecoinFrsInput) (r : StablecoinFrsResult) (h : evalStablecoinFrs inp = .ok r) :
    (r.inForce = true → inp.investorClass = .retail →
      (r.offeringLawful = true ↔
        inp.isPermittedOfferor = true ∧ (inp.isHkmaLicensedFrs = true ∨ inp.isMaExempt = true))) ∧
      (r.inForce = true → inp.investorClass = .cap571ProfessionalInvestor →
        (r.offeringLawful = true ↔ inp.isPermittedOfferor = true)) ∧
      (r.inForce = true → inp.isHkmaLicensedFrs = false → inp.isMaExempt = false →
        r.offeringLawful = true →
        inp.investorClass = .cap571ProfessionalInvestor ∧ inp.isPermittedOfferor = true) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold StablecoinFrsInput.receipt
  cases hIn : decide (commencementDate.toKey ≤ inp.assessmentDate.toKey)
  · simp
  · cases hCls : inp.investorClass <;>
      cases hPerm : inp.isPermittedOfferor <;>
      cases hLic : inp.isHkmaLicensedFrs <;>
      cases hEx : inp.isMaExempt <;>
      simp

/-- ss. 8-10 criminal penalty ceilings match statutory amounts and continuing-offence daily rates. -/
theorem cap656_penalty_ceilings_exact
    (inp : StablecoinFrsInput) (r : StablecoinFrsResult) (h : evalStablecoinFrs inp = .ok r) :
    (r.principalOffenceExposed = true →
      r.maxSummaryFineCents = summaryMaxFineCents + inp.continuingOffenceDays * summaryDailyFineCents ∧
        r.maxSummaryImprisonmentMonths = summaryMaxImprisonmentMonths ∧
        r.maxIndictmentFineCents = indictmentMaxFineCents + inp.continuingOffenceDays * indictmentDailyFineCents ∧
        r.maxIndictmentImprisonmentMonths = indictmentMaxImprisonmentMonths) ∧
      (r.principalOffenceExposed = false →
        r.maxSummaryFineCents = 0 ∧
          r.maxSummaryImprisonmentMonths = 0 ∧
          r.maxIndictmentFineCents = 0 ∧
          r.maxIndictmentImprisonmentMonths = 0) ∧
      (r.advertisingOffenceExposed = true →
        r.maxAdvertisingFineCents = advertisingLevel5MaxFineCents ∧
          r.maxAdvertisingImprisonmentMonths = advertisingMaxImprisonmentMonths) ∧
      (r.advertisingOffenceExposed = false →
        r.maxAdvertisingFineCents = 0 ∧ r.maxAdvertisingImprisonmentMonths = 0) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold StablecoinFrsInput.receipt
  dsimp only
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hp
    simp only [hp, ↓reduceIte, and_self]
  · intro hp
    simp only [hp, Bool.false_eq_true, ↓reduceIte, and_self]
  · intro ha
    simp only [ha, ↓reduceIte, and_self]
  · intro ha
    simp only [ha, Bool.false_eq_true, ↓reduceIte, and_self]

/-- Monotonicity of capital and reserve compliance and shortfalls under additional capital/reserves. -/
theorem cap656_capital_and_reserve_monotonic
    (inp₁ inp₂ : StablecoinFrsInput) (r₁ r₂ : StablecoinFrsResult)
    (h₁ : evalStablecoinFrs inp₁ = .ok r₁)
    (h₂ : evalStablecoinFrs inp₂ = .ok r₂)
    (hAi : inp₁.isAuthorizedInstitution = inp₂.isAuthorizedInstitution)
    (hCapLe : inp₁.paidUpCapitalCents + inp₁.approvedResourcesCents ≤
      inp₂.paidUpCapitalCents + inp₂.approvedResourcesCents)
    (hParEq : inp₁.circulatingActiveParCents + inp₁.frozenParCents =
      inp₂.circulatingActiveParCents + inp₂.frozenParCents)
    (hTrust : inp₁.reserveInSegregatedTrust = inp₂.reserveInSegregatedTrust)
    (hResLe : inp₁.reserveMarketValueCents ≤ inp₂.reserveMarketValueCents) :
    (r₁.capitalCompliant = true → r₂.capitalCompliant = true) ∧
      r₂.capitalShortfallCents ≤ r₁.capitalShortfallCents ∧
      (r₁.reserveCompliant = true → r₂.reserveCompliant = true) ∧
      r₂.reserveShortfallCents ≤ r₁.reserveShortfallCents := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp₁ r₁).mp h₁
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp₂ r₂).mp h₂
  unfold StablecoinFrsInput.receipt
  dsimp only
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hc
    rw [← hAi]
    cases hA : inp₁.isAuthorizedInstitution
    · simp only [hA, Bool.false_or, decide_eq_true_eq] at hc ⊢
      omega
    · simp
  · rw [← hAi]
    cases hA : inp₁.isAuthorizedInstitution
    · simp only [Bool.false_or]
      by_cases c1 : minPaidUpCapitalNonAiCents ≤ inp₁.paidUpCapitalCents + inp₁.approvedResourcesCents
      · have c2 : minPaidUpCapitalNonAiCents ≤ inp₂.paidUpCapitalCents + inp₂.approvedResourcesCents := by omega
        simp [decide_eq_true c1, decide_eq_true c2]
      · by_cases c2 : minPaidUpCapitalNonAiCents ≤ inp₂.paidUpCapitalCents + inp₂.approvedResourcesCents
        · simp [decide_eq_false c1, decide_eq_true c2]
        · simp [decide_eq_false c1, decide_eq_false c2]; omega
    · simp
  · intro hr
    rw [← hTrust]
    simp only [Bool.and_eq_true, decide_eq_true_eq] at hr ⊢
    exact ⟨hr.1, by omega⟩
  · by_cases s1 : inp₁.circulatingActiveParCents + inp₁.frozenParCents ≤ inp₁.reserveMarketValueCents
    · have s2 : inp₂.circulatingActiveParCents + inp₂.frozenParCents ≤ inp₂.reserveMarketValueCents := by omega
      simp [decide_eq_true s1, decide_eq_true s2]
    · by_cases s2 : inp₂.circulatingActiveParCents + inp₂.frozenParCents ≤ inp₂.reserveMarketValueCents
      · simp [decide_eq_false s1, decide_eq_true s2]
      · simp [decide_eq_false s1, decide_eq_false s2]; omega

/-! ## CLI -/

def cap656LeanTheorems : List String := [
  "HKRules.Rules.Cap656.StablecoinFrs.cap656_commencement_and_s5_extraterritorial_hkd_trigger",
  "HKRules.Rules.Cap656.StablecoinFrs.cap656_non_ai_capital_gate",
  "HKRules.Rules.Cap656.StablecoinFrs.cap656_reserve_includes_frozen_tokens",
  "HKRules.Rules.Cap656.StablecoinFrs.cap656_zero_interest_invariant",
  "HKRules.Rules.Cap656.StablecoinFrs.cap656_redemption_par_and_t1_gate",
  "HKRules.Rules.Cap656.StablecoinFrs.cap656_retail_offer_requires_hkma_license",
  "HKRules.Rules.Cap656.StablecoinFrs.cap656_penalty_ceilings_exact",
  "HKRules.Rules.Cap656.StablecoinFrs.cap656_capital_and_reserve_monotonic"
]

private def parseNatStrict (label s : String) : Except String Nat :=
  if s.isEmpty || !(s.all Char.isDigit) then
    .error s!"Invalid non-negative integer for {label}: {s}"
  else
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseBoolStrict (label s : String) : Except String Bool :=
  if s == "true" then .ok true
  else if s == "false" then .ok false
  else .error s!"Invalid boolean for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => if d.toISO == s then .ok d else .error s!"{label} must use YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseInvestorClass (s : String) : Except String InvestorClass :=
  if s == "retail" then .ok .retail
  else if s == "cap571_professional_investor" then .ok .cap571ProfessionalInvestor
  else .error s!"Unsupported investor_class: {s}"

/--
  `hk-rules cap656-stablecoin-frs <assessment_date> <issued_in_hk> <references_hkd>
  <is_authorized_institution> <paid_up_capital_cents> <approved_resources_cents>
  <reserve_market_value_cents> <circulating_active_par_cents> <frozen_par_cents>
  <reserve_in_segregated_trust> <redemption_settlement_business_days>
  <ma_approved_redemption_extension> <redemption_at_par> <holder_yield_bps>
  <is_permitted_offeror> <is_hkma_licensed_frs> <is_ma_exempt> <investor_class>
  <unauthorized_advertising> <continuing_offence_days>`.
-/
def evalStablecoinFrsCli (args : List String) : Except String String := do
  match args with
  | [dateStr, hkStr, hkdStr, aiStr, paidStr, resAddStr, mvStr, actStr, frzStr, trustStr,
     redDaysStr, maExtStr, parStr, yieldStr, permStr, licStr, exStr, invStr, advStr, contStr] =>
    let inp : StablecoinFrsInput := {
      assessmentDate := ← parseIsoStrict "assessment_date" dateStr
      issuedInHk := ← parseBoolStrict "issued_in_hk" hkStr
      referencesHkd := ← parseBoolStrict "references_hkd" hkdStr
      isAuthorizedInstitution := ← parseBoolStrict "is_authorized_institution" aiStr
      paidUpCapitalCents := ← parseNatStrict "paid_up_capital_cents" paidStr
      approvedResourcesCents := ← parseNatStrict "approved_resources_cents" resAddStr
      reserveMarketValueCents := ← parseNatStrict "reserve_market_value_cents" mvStr
      circulatingActiveParCents := ← parseNatStrict "circulating_active_par_cents" actStr
      frozenParCents := ← parseNatStrict "frozen_par_cents" frzStr
      reserveInSegregatedTrust := ← parseBoolStrict "reserve_in_segregated_trust" trustStr
      redemptionSettlementBusinessDays := ← parseNatStrict "redemption_settlement_business_days" redDaysStr
      maApprovedRedemptionExtension := ← parseBoolStrict "ma_approved_redemption_extension" maExtStr
      redemptionAtPar := ← parseBoolStrict "redemption_at_par" parStr
      holderYieldBps := ← parseNatStrict "holder_yield_bps" yieldStr
      isPermittedOfferor := ← parseBoolStrict "is_permitted_offeror" permStr
      isHkmaLicensedFrs := ← parseBoolStrict "is_hkma_licensed_frs" licStr
      isMaExempt := ← parseBoolStrict "is_ma_exempt" exStr
      investorClass := ← parseInvestorClass invStr
      unauthorizedAdvertising := ← parseBoolStrict "unauthorized_advertising" advStr
      continuingOffenceDays := ← parseNatStrict "continuing_offence_days" contStr
    }
    let r ← evalStablecoinFrs inp
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr "hkma.cap656.stablecoin_frs_gates"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("assessment_date", jStr r.assessmentDate.toISO),
      ("in_force", jBool r.inForce),
      ("hkma_license_required", jBool r.hkmaLicenseRequired),
      ("s5_extraterritorial_hkd_trigger", jBool r.s5ExtraterritorialHkdTrigger),
      ("required_capital_floor_cents", jNat r.requiredCapitalFloorCents),
      ("total_capital_cents", jNat r.totalCapitalCents),
      ("capital_compliant", jBool r.capitalCompliant),
      ("capital_shortfall_cents", jNat r.capitalShortfallCents),
      ("total_par_outstanding_cents", jNat r.totalParOutstandingCents),
      ("reserve_amount_sufficient", jBool r.reserveAmountSufficient),
      ("reserve_active_only_sufficient", jBool r.reserveActiveOnlySufficient),
      ("reserve_frozen_trap_triggered", jBool r.reserveFrozenTrapTriggered),
      ("reserve_shortfall_cents", jNat r.reserveShortfallCents),
      ("reserve_compliant", jBool r.reserveCompliant),
      ("redemption_timely", jBool r.redemptionTimely),
      ("redemption_compliant", jBool r.redemptionCompliant),
      ("zero_interest_compliant", jBool r.zeroInterestCompliant),
      ("licensee_compliant", jBool r.licenseeCompliant),
      ("investor_class", jStr r.investorClass.toSlug),
      ("offering_lawful", jBool r.offeringLawful),
      ("offering_gate_reason", jStr r.offeringGateReason),
      ("unlicensed_issuance_offence", jBool r.unlicensedIssuanceOffence),
      ("unauthorized_offer_offence", jBool r.unauthorizedOfferOffence),
      ("principal_offence_exposed", jBool r.principalOffenceExposed),
      ("advertising_offence_exposed", jBool r.advertisingOffenceExposed),
      ("max_summary_fine_cents", jNat r.maxSummaryFineCents),
      ("max_summary_imprisonment_months", jNat r.maxSummaryImprisonmentMonths),
      ("max_indictment_fine_cents", jNat r.maxIndictmentFineCents),
      ("max_indictment_imprisonment_months", jNat r.maxIndictmentImprisonmentMonths),
      ("max_advertising_fine_cents", jNat r.maxAdvertisingFineCents),
      ("max_advertising_imprisonment_months", jNat r.maxAdvertisingImprisonmentMonths),
      ("overall_compliant", jBool r.overallCompliant),
      ("lean_theorems", jArr (cap656LeanTheorems.map jStr))
    ]
  | _ => .error "expected 20 arguments"

private def runStablecoinFrsCli (args : List String) : IO UInt32 := do
  if args.length != 20 then
    IO.eprintln "Usage: hk-rules cap656-stablecoin-frs <assessment_date> <issued_in_hk> <references_hkd> <is_authorized_institution> <paid_up_capital_cents> <approved_resources_cents> <reserve_market_value_cents> <circulating_active_par_cents> <frozen_par_cents> <reserve_in_segregated_trust> <redemption_settlement_business_days> <ma_approved_redemption_extension> <redemption_at_par> <holder_yield_bps> <is_permitted_offeror> <is_hkma_licensed_frs> <is_ma_exempt> <investor_class> <unauthorized_advertising> <continuing_offence_days>"
    return 1
  match evalStablecoinFrsCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap656-stablecoin-frs", runStablecoinFrsCli)
]

end HKRules.Rules.Cap656.StablecoinFrs
