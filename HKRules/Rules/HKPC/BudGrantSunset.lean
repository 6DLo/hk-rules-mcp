/-
  HKRules.Rules.HKPC.BudGrantSunset
  Clean-room formalization of HKPC BUD Fund, Easy BUD, E-commerce Easy,
  standalone EMF consolidation, TVP permanent closure, and procurement tiers.

  Cutoffs modeled:
  - 2024-12-31: TVP permanent closure (new applications after this date blocked)
  - 2025-03-14: BUD / EMF matching ratio 1:1 (50%) -> 1:3 (25%);
                initial payment 75% -> 20% (General / E-commerce Easy / EMF), 0% Easy BUD
  - 2026-06-15: Easy BUD per-application cap HK$100,000 -> HK$150,000;
                eligible economies 40 -> 48
  - 2026-07-01: Standalone EMF consolidated into BUD Fund
                (transitional claims only for activities completed on or before 2026-06-30)

  The `evalBudGrant` evaluator backs the `hk-rules hkpc-bud-grant` CLI command;
  the soundness and cap theorems quantify over `evalBudGrant`, while the matching-rate,
  initial-payment, Easy BUD expansion, and procurement monotonicity theorems state
  properties directly over the underlying statutory schedule functions.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.HKPC.BudGrantSunset

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Parameters -/

def tvpLastDate : YMD := { year := 2024, month := 12, day := 31 }
def match1to3Date : YMD := { year := 2025, month := 3, day := 14 }
def easyBud150kDate : YMD := { year := 2026, month := 6, day := 15 }
def emfMergerDate : YMD := { year := 2026, month := 7, day := 1 }
def emfLastActivityDate : YMD := { year := 2026, month := 6, day := 30 }

def legacyMatchingBps : Nat := 5000
def newMatchingBps : Nat := 2500
def bpsScale : Nat := 10000

def legacyInitialPct : Nat := 75
def newInitialPct : Nat := 20
def easyBudInitialPct : Nat := 0

def easyBudCapPre2026Cents : Nat := 10000000
def easyBudCapFrom2026Cents : Nat := 15000000
def generalBudCapCents : Nat := 80000000
def ecomPerAppCapCents : Nat := 80000000
def ecomLifetimeCapCents : Nat := 100000000
def ipLifetimeCapCents : Nat := 60000000
def concurrentCapCents : Nat := 80000000
def lifetimeCapCents : Nat := 700000000
def lifetimeProjectLimit : Nat := 70

def easyBudMaxDurationMonths : Nat := 12
def generalMaxDurationMonths : Nat := 24
def easyBudCooldownMonths : Nat := 3

def easyBudAuditFeeCapCents : Nat := 500000
def generalAuditFeeCapCents : Nat := 1000000

def emfPerAppCapCents : Nat := 10000000
def emfCumulativeCapCents : Nat := 100000000
def emfClaimWindowDays : Nat := 60

def economiesPre2026 : Nat := 40
def economiesFrom2026 : Nat := 48

def procTier1MaxCents : Nat := 500000
def procTier2MaxCents : Nat := 5000000
def procTier3MaxCents : Nat := 30000000
def procTier4MaxCents : Nat := 136000000

/-! ## Types -/

inductive Programme where
  | budGeneral
  | budEcommerceEasy
  | easyBud
  | emfStandalone
  | tvp
  deriving Repr, DecidableEq

def Programme.toSlug : Programme → String
  | .budGeneral => "bud_general"
  | .budEcommerceEasy => "bud_ecommerce_easy"
  | .easyBud => "easy_bud"
  | .emfStandalone => "emf_standalone"
  | .tvp => "tvp"

def Programme.isBud : Programme → Bool
  | .budGeneral => true
  | .budEcommerceEasy => true
  | .easyBud => true
  | .emfStandalone => false
  | .tvp => false

def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let total := (d.year * 12 + (d.month - 1)) + months
  let y := total / 12
  let m := (total % 12) + 1
  let maxD := daysInMonth y m
  { year := y, month := m, day := Nat.min d.day maxD }

def nextDay (d : YMD) : YMD :=
  if d.day < daysInMonth d.year d.month then
    { year := d.year, month := d.month, day := d.day + 1 }
  else if d.month < 12 then
    { year := d.year, month := d.month + 1, day := 1 }
  else
    { year := d.year + 1, month := 1, day := 1 }

def addDays (d : YMD) : Nat → YMD
  | 0 => d
  | n + 1 => addDays (nextDay d) n

def procurementTier (valueCents : Nat) : String × Nat × Bool :=
  if valueCents ≤ procTier1MaxCents then
    ("up_to_5k", 0, false)
  else if valueCents ≤ procTier2MaxCents then
    ("over_5k_to_50k", 2, false)
  else if valueCents ≤ procTier3MaxCents then
    ("over_50k_to_300k", 3, false)
  else if valueCents ≤ procTier4MaxCents then
    ("over_300k_to_1_36m", 5, false)
  else
    ("open_tender", 5, true)

def procurementRank (valueCents : Nat) : Nat :=
  if valueCents ≤ procTier1MaxCents then 1
  else if valueCents ≤ procTier2MaxCents then 2
  else if valueCents ≤ procTier3MaxCents then 3
  else if valueCents ≤ procTier4MaxCents then 4
  else 5

structure BudGrantInput where
  programme : Programme
  applicationDate : YMD
  eligibleSpendCents : Nat
  auditFeeCents : Nat := 0
  hasValidBr : Bool := true
  isListedCompany : Bool := false
  hasSubstantiveHkOps : Bool := true
  projectDurationMonths : Nat := 12
  activeBudFundingCents : Nat := 0
  cumulativeBudUsedCents : Nat := 0
  cumulativeBudProjects : Nat := 0
  cumulativeEcomUsedCents : Nat := 0
  ipSpendCents : Nat := 0
  cumulativeIpUsedCents : Nat := 0
  emfPriorCumulativeGrantCents : Nat := 0
  priorEasyBudSubmissionDate : Option YMD := none
  earliestContractOrDepositDate : Option YMD := none
  activityCompletionDate : Option YMD := none
  procurementItemValueCents : Nat := 0
  deriving Repr, DecidableEq

structure BudGrantResult where
  programme : Programme
  applicationDate : YMD
  regimeApplied : String
  eligible : Bool
  sunsetBlocked : Bool
  ineligibilityReasons : List String
  eligibleEconomiesCount : Nat
  matchingRatioLabel : String
  matchingRatioBps : Nat
  initialPaymentPct : Nat
  perAppCapCents : Nat
  maxDurationMonths : Nat
  auditFeeCapCents : Nat
  cappedAuditFeeCents : Nat
  maxAuditGrantCents : Nat
  totalEligibleSpendCents : Nat
  rawMatchedGrantCents : Nat
  ipRawGrantCents : Nat
  ipGrantCappedCents : Nat
  remainingConcurrentCents : Nat
  remainingLifetimeCents : Nat
  remainingEcomCents : Nat
  remainingIpCents : Nat
  remainingEmfCents : Nat
  emfClaimDeadlineDate : Option YMD
  approvedGrantCents : Nat
  initialPaymentCents : Nat
  enterpriseCashCents : Nat
  easyBudCooldownNextEligibleDate : Option YMD
  procurementTierName : String
  requiredQuotations : Nat
  openTenderRequired : Bool
  deriving Repr, DecidableEq

def matchingBpsFor (p : Programme) (appDate : YMD) : Nat :=
  match p with
  | .tvp => 0
  | _ => if match1to3Date.toKey ≤ appDate.toKey then newMatchingBps else legacyMatchingBps

def matchingLabelFor (p : Programme) (appDate : YMD) : String :=
  match p with
  | .tvp => if tvpLastDate.toKey < appDate.toKey then "closed" else "legacy_unmodeled_pre_closure"
  | _ => if match1to3Date.toKey ≤ appDate.toKey then "1:3" else "1:1"

def verificationTierFor (p : Programme) (appDate : YMD) : String :=
  match p with
  | .tvp => if tvpLastDate.toKey < appDate.toKey then "tier3_lean4_proved" else "tier1_official_vectors"
  | _ => "tier3_lean4_proved"

def initialPctFor (p : Programme) (appDate : YMD) : Nat :=
  match p with
  | .tvp => 0
  | .easyBud => easyBudInitialPct
  | _ => if match1to3Date.toKey ≤ appDate.toKey then newInitialPct else legacyInitialPct

def auditFeeCapFor (p : Programme) : Nat :=
  match p with
  | .easyBud => easyBudAuditFeeCapCents
  | .budGeneral => generalAuditFeeCapCents
  | .budEcommerceEasy => generalAuditFeeCapCents
  | .emfStandalone => 0
  | .tvp => 0

def perAppCapFor (p : Programme) (appDate : YMD) : Nat :=
  match p with
  | .easyBud =>
    if easyBud150kDate.toKey ≤ appDate.toKey then easyBudCapFrom2026Cents else easyBudCapPre2026Cents
  | .budGeneral => generalBudCapCents
  | .budEcommerceEasy => ecomPerAppCapCents
  | .emfStandalone => emfPerAppCapCents
  | .tvp => 0

def maxDurationFor (p : Programme) : Nat :=
  match p with
  | .easyBud => easyBudMaxDurationMonths
  | .budGeneral => generalMaxDurationMonths
  | .budEcommerceEasy => generalMaxDurationMonths
  | .emfStandalone => 0
  | .tvp => 0

def economiesCountFor (appDate : YMD) : Nat :=
  if easyBud150kDate.toKey ≤ appDate.toKey then economiesFrom2026 else economiesPre2026

def approvedGrantFor
    (eligible : Bool)
    (prog : Programme)
    (effRaw perAppCap remConcurrent remLifetime remEcom remEmf rawMatched : Nat) : Nat :=
  if !eligible then 0
  else
    match prog with
    | .tvp => 0
    | .emfStandalone => Nat.min (Nat.min rawMatched perAppCap) remEmf
    | .budEcommerceEasy =>
      Nat.min (Nat.min (Nat.min (Nat.min effRaw perAppCap) remConcurrent) remLifetime) remEcom
    | _ =>
      Nat.min (Nat.min (Nat.min effRaw perAppCap) remConcurrent) remLifetime

def BudGrantInput.receipt (inp : BudGrantInput) : BudGrantResult :=
  let coreReasons : List String :=
    (if !inp.hasValidBr then ["missing_valid_br_cap310"] else []) ++
    (if inp.isListedCompany then ["listed_company_ineligible"] else []) ++
    (if !inp.hasSubstantiveHkOps then ["no_substantive_hk_operations"] else [])
  let isPost1to3 := decide (match1to3Date.toKey ≤ inp.applicationDate.toKey)
  let isPostEasy150k := decide (easyBud150kDate.toKey ≤ inp.applicationDate.toKey)
  let isPostEmfMerger := decide (emfMergerDate.toKey ≤ inp.applicationDate.toKey)
  let effActDate := inp.activityCompletionDate.getD inp.applicationDate
  let (progReasons, sunsetBlocked, regime) : List String × Bool × String :=
    match inp.programme with
    | .tvp =>
      if tvpLastDate.toKey < inp.applicationDate.toKey then
        (["tvp_permanently_closed_2024_12_31"], true, "tvp_permanently_closed")
      else
        ([], false, "tvp_pre_closure_legacy")
    | .emfStandalone =>
      let dlR := match inp.activityCompletionDate with
        | some cd =>
          let dl := addDays cd emfClaimWindowDays
          if dl.toKey < inp.applicationDate.toKey && effActDate.toKey ≤ emfLastActivityDate.toKey then
            ["emf_claim_window_60d_expired"]
          else []
        | none => []
      if emfLastActivityDate.toKey < effActDate.toKey then
        (dlR ++ ["emf_consolidated_into_bud_2026_07_01"], true, "emf_consolidated_closed")
      else if isPostEmfMerger then
        (dlR, false, "emf_transitional_post_merger_claim")
      else if isPost1to3 then
        (dlR, false, "emf_1to3_matching_2025")
      else
        (dlR, false, "emf_legacy_1to1_matching")
    | .easyBud =>
      let durR := if maxDurationFor .easyBud < inp.projectDurationMonths then ["project_duration_exceeds_track_limit"] else []
      let cdR := match inp.priorEasyBudSubmissionDate with
        | some pd =>
          let nextOk := addMonthsClamped pd easyBudCooldownMonths
          if inp.applicationDate.toKey < nextOk.toKey then ["easy_bud_3m_cooldown_active"] else []
        | none => []
      let ndR := match inp.earliestContractOrDepositDate with
        | some cd =>
          if cd.toKey ≤ inp.applicationDate.toKey then ["easy_bud_commenced_before_next_day"] else []
        | none => []
      let reg :=
        if isPostEasy150k then "easy_bud_150k_1to3_2026"
        else if isPost1to3 then "easy_bud_100k_1to3_2025"
        else "easy_bud_100k_legacy_1to1"
      (durR ++ cdR ++ ndR, false, reg)
    | .budGeneral =>
      let durR := if maxDurationFor .budGeneral < inp.projectDurationMonths then ["project_duration_exceeds_track_limit"] else []
      let reg := if isPost1to3 then "bud_general_1to3_2025" else "bud_general_legacy_1to1"
      (durR, false, reg)
    | .budEcommerceEasy =>
      let durR := if maxDurationFor .budEcommerceEasy < inp.projectDurationMonths then ["project_duration_exceeds_track_limit"] else []
      let reg := if isPost1to3 then "bud_ecommerce_easy_1to3_2025" else "bud_ecommerce_easy_legacy_1to1"
      (durR, false, reg)
  let projReasons : List String :=
    if inp.programme.isBud && lifetimeProjectLimit ≤ inp.cumulativeBudProjects then
      ["bud_lifetime_project_limit_reached"]
    else []
  let reasons := coreReasons ++ progReasons ++ projReasons
  let eligible := reasons.isEmpty
  let mBps := matchingBpsFor inp.programme inp.applicationDate
  let mLbl := matchingLabelFor inp.programme inp.applicationDate
  let initPct := initialPctFor inp.programme inp.applicationDate
  let audCap := auditFeeCapFor inp.programme
  let perAppCap := perAppCapFor inp.programme inp.applicationDate
  let maxDur := maxDurationFor inp.programme
  let econCount := economiesCountFor inp.applicationDate
  let remConcurrent := concurrentCapCents - inp.activeBudFundingCents
  let remLifetime := lifetimeCapCents - inp.cumulativeBudUsedCents
  let remEcom := ecomLifetimeCapCents - inp.cumulativeEcomUsedCents
  let remIp := ipLifetimeCapCents - inp.cumulativeIpUsedCents
  let remEmf := emfCumulativeCapCents - inp.emfPriorCumulativeGrantCents
  let emfDl :=
    match inp.programme, inp.activityCompletionDate with
    | .emfStandalone, some cd => some (addDays cd emfClaimWindowDays)
    | _, _ => none
  let cappedAud := Nat.min inp.auditFeeCents audCap
  let totalElig := inp.eligibleSpendCents + cappedAud
  let rawMatched := (totalElig * mBps) / bpsScale
  let maxAudGrant := (cappedAud * mBps) / bpsScale
  let ipRaw := (inp.ipSpendCents * mBps) / bpsScale
  let ipCapped := Nat.min ipRaw remIp
  let ipExcess := ipRaw - ipCapped
  let effRaw := rawMatched - ipExcess
  let approved :=
    approvedGrantFor eligible inp.programme effRaw perAppCap remConcurrent remLifetime remEcom remEmf rawMatched
  let initPay := (approved * initPct) / 100
  let entCash := totalElig - approved
  let nextCd := inp.priorEasyBudSubmissionDate.map (fun pd => addMonthsClamped pd easyBudCooldownMonths)
  let (pTier, pQuotes, pTender) := procurementTier inp.procurementItemValueCents
  {
    programme := inp.programme
    applicationDate := inp.applicationDate
    regimeApplied := regime
    eligible := eligible
    sunsetBlocked := sunsetBlocked
    ineligibilityReasons := reasons
    eligibleEconomiesCount := econCount
    matchingRatioLabel := mLbl
    matchingRatioBps := mBps
    initialPaymentPct := initPct
    perAppCapCents := perAppCap
    maxDurationMonths := maxDur
    auditFeeCapCents := audCap
    cappedAuditFeeCents := cappedAud
    maxAuditGrantCents := maxAudGrant
    totalEligibleSpendCents := totalElig
    rawMatchedGrantCents := rawMatched
    ipRawGrantCents := ipRaw
    ipGrantCappedCents := ipCapped
    remainingConcurrentCents := remConcurrent
    remainingLifetimeCents := remLifetime
    remainingEcomCents := remEcom
    remainingIpCents := remIp
    remainingEmfCents := remEmf
    emfClaimDeadlineDate := emfDl
    approvedGrantCents := approved
    initialPaymentCents := initPay
    enterpriseCashCents := entCash
    easyBudCooldownNextEligibleDate := nextCd
    procurementTierName := pTier
    requiredQuotations := pQuotes
    openTenderRequired := pTender
  }

def evalBudGrant (inp : BudGrantInput) : Except String BudGrantResult :=
  if inp.ipSpendCents > inp.eligibleSpendCents then
    .error "ip_spend_cents cannot exceed eligible_spend_cents."
  else
    .ok inp.receipt

private theorem eval_ok_iff (inp : BudGrantInput) (r : BudGrantResult) :
    evalBudGrant inp = .ok r ↔ inp.ipSpendCents ≤ inp.eligibleSpendCents ∧ r = inp.receipt := by
  unfold evalBudGrant
  by_cases h : inp.ipSpendCents > inp.eligibleSpendCents
  · simp [h]
    omega
  · simp [h]
    constructor
    · intro hr
      exact ⟨by omega, hr.symm⟩
    · intro ⟨_, hr⟩
      exact hr.symm

/-! ## Constructive General-Property Theorems -/

/-- For every non-negative eligible spend, post-2025-03-14 25% (1:3) matching yields
    at most legacy 50% (1:1) matching. -/
theorem bud_1to3_le_legacy_1to1 (spend : Nat) :
    (spend * newMatchingBps) / bpsScale ≤ (spend * legacyMatchingBps) / bpsScale :=
  Nat.div_le_div_right (Nat.mul_le_mul_left spend (by decide : newMatchingBps ≤ legacyMatchingBps))

private theorem min4_le (a b c d : Nat) :
    Nat.min (Nat.min (Nat.min a b) c) d ≤ a ∧
      Nat.min (Nat.min (Nat.min a b) c) d ≤ b ∧
      Nat.min (Nat.min (Nat.min a b) c) d ≤ c ∧
      Nat.min (Nat.min (Nat.min a b) c) d ≤ d := by
  refine ⟨?_, ?_, ?_, Nat.min_le_right _ _⟩
  · exact Nat.le_trans (Nat.min_le_left _ _) (Nat.le_trans (Nat.min_le_left _ _) (Nat.min_le_left _ _))
  · exact Nat.le_trans (Nat.min_le_left _ _) (Nat.le_trans (Nat.min_le_left _ _) (Nat.min_le_right _ _))
  · exact Nat.le_trans (Nat.min_le_left _ _) (Nat.min_le_right _ _)

private theorem approvedGrantFor_bud_bounds
    (eligible : Bool) (prog : Programme)
    (effRaw perAppCap remConcurrent remLifetime remEcom remEmf rawMatched : Nat)
    (hBud : prog.isBud = true) :
    approvedGrantFor eligible prog effRaw perAppCap remConcurrent remLifetime remEcom remEmf rawMatched ≤ effRaw ∧
      approvedGrantFor eligible prog effRaw perAppCap remConcurrent remLifetime remEcom remEmf rawMatched ≤ perAppCap ∧
      approvedGrantFor eligible prog effRaw perAppCap remConcurrent remLifetime remEcom remEmf rawMatched ≤ remConcurrent ∧
      approvedGrantFor eligible prog effRaw perAppCap remConcurrent remLifetime remEcom remEmf rawMatched ≤ remLifetime := by
  unfold approvedGrantFor
  cases eligible
  · exact ⟨Nat.zero_le _, Nat.zero_le _, Nat.zero_le _, Nat.zero_le _⟩
  · cases prog
    · exact min4_le effRaw perAppCap remConcurrent remLifetime
    · have hm := min4_le effRaw perAppCap remConcurrent remLifetime
      have h5 := Nat.min_le_left (Nat.min (Nat.min (Nat.min effRaw perAppCap) remConcurrent) remLifetime) remEcom
      exact ⟨Nat.le_trans h5 hm.1, Nat.le_trans h5 hm.2.1, Nat.le_trans h5 hm.2.2.1, Nat.le_trans h5 hm.2.2.2⟩
    · exact min4_le effRaw perAppCap remConcurrent remLifetime
    · cases hBud
    · cases hBud

private theorem approvedGrantFor_ecom_bound
    (eligible : Bool)
    (effRaw perAppCap remConcurrent remLifetime remEcom remEmf rawMatched : Nat) :
    approvedGrantFor eligible .budEcommerceEasy effRaw perAppCap remConcurrent remLifetime remEcom remEmf rawMatched ≤ remEcom := by
  unfold approvedGrantFor
  cases eligible
  · exact Nat.zero_le _
  · exact Nat.min_le_right _ _

private theorem approvedGrantFor_emf_bound
    (eligible : Bool)
    (effRaw perAppCap remConcurrent remLifetime remEcom remEmf rawMatched : Nat) :
    approvedGrantFor eligible .emfStandalone effRaw perAppCap remConcurrent remLifetime remEcom remEmf rawMatched ≤ perAppCap ∧
      approvedGrantFor eligible .emfStandalone effRaw perAppCap remConcurrent remLifetime remEcom remEmf rawMatched ≤ remEmf := by
  unfold approvedGrantFor
  cases eligible
  · exact ⟨Nat.zero_le _, Nat.zero_le _⟩
  · exact ⟨Nat.min_le_right _ _ |> fun h => Nat.le_trans (Nat.min_le_left _ _) h, Nat.min_le_right _ _⟩

private theorem mul_2500_div_10000 (n : Nat) : (n * newMatchingBps) / bpsScale = n / 4 := by
  unfold newMatchingBps bpsScale
  rw [Nat.mul_comm n 2500, show (10000 : Nat) = 2500 * 4 from rfl, Nat.mul_div_mul_left _ _ (by decide : 0 < 2500)]

/-- Post-2025-03-14 approved BUD Fund grants never exceed `totalEligibleSpend / 4`,
    the per-track cap, remaining concurrent active capacity (HK$800k), or
    remaining lifetime capacity (HK$7M). -/
theorem bud_grant_four_cap_upper_bound
    (inp : BudGrantInput) (r : BudGrantResult)
    (h : evalBudGrant inp = .ok r)
    (hBud : inp.programme.isBud = true)
    (hPost : match1to3Date.toKey ≤ inp.applicationDate.toKey) :
    r.approvedGrantCents ≤ r.totalEligibleSpendCents / 4 ∧
      r.approvedGrantCents ≤ r.perAppCapCents ∧
      r.approvedGrantCents ≤ r.remainingConcurrentCents ∧
      r.approvedGrantCents ≤ r.remainingLifetimeCents := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  have hBps : matchingBpsFor inp.programme inp.applicationDate = newMatchingBps := by
    unfold matchingBpsFor
    cases hp : inp.programme
    · simp [hPost]
    · simp [hPost]
    · simp [hPost]
    · simp [hPost]
    · simp only [Programme.isBud, hp] at hBud; cases hBud
  have hApp : inp.receipt.approvedGrantCents =
      approvedGrantFor inp.receipt.eligible inp.programme
        (inp.receipt.rawMatchedGrantCents - (inp.receipt.ipRawGrantCents - inp.receipt.ipGrantCappedCents))
        inp.receipt.perAppCapCents inp.receipt.remainingConcurrentCents
        inp.receipt.remainingLifetimeCents inp.receipt.remainingEcomCents inp.receipt.remainingEmfCents
        inp.receipt.rawMatchedGrantCents := rfl
  have hm := approvedGrantFor_bud_bounds
    inp.receipt.eligible inp.programme
    (inp.receipt.rawMatchedGrantCents - (inp.receipt.ipRawGrantCents - inp.receipt.ipGrantCappedCents))
    inp.receipt.perAppCapCents inp.receipt.remainingConcurrentCents
    inp.receipt.remainingLifetimeCents inp.receipt.remainingEcomCents inp.receipt.remainingEmfCents
    inp.receipt.rawMatchedGrantCents hBud
  have hRaw : inp.receipt.rawMatchedGrantCents = inp.receipt.totalEligibleSpendCents / 4 := by
    have : inp.receipt.rawMatchedGrantCents =
        (inp.receipt.totalEligibleSpendCents * matchingBpsFor inp.programme inp.applicationDate) / bpsScale := rfl
    rw [this, hBps, mul_2500_div_10000]
  rw [hApp]
  exact ⟨Nat.le_trans hm.1 (hRaw ▸ Nat.sub_le _ _), hm.2.1, hm.2.2.1, hm.2.2.2⟩

/-- Post-2025-03-14 initial payment on General and E-commerce Easy drops from 75% to 20%,
    and Easy BUD always pays 0% upfront regardless of date. -/
theorem bud_initial_payment_cut_2025 (appDate : YMD) (hPost : match1to3Date.toKey ≤ appDate.toKey) :
    initialPctFor .budGeneral appDate ≤ legacyInitialPct ∧
      initialPctFor .budEcommerceEasy appDate ≤ legacyInitialPct ∧
      initialPctFor .easyBud appDate = 0 := by
  refine ⟨?_, ?_, rfl⟩
  · show (if match1to3Date.toKey ≤ appDate.toKey then newInitialPct else legacyInitialPct) ≤ legacyInitialPct
    simp only [hPost, ite_true]; decide
  · show (if match1to3Date.toKey ≤ appDate.toKey then newInitialPct else legacyInitialPct) ≤ legacyInitialPct
    simp only [hPost, ite_true]; decide

/-- From 2026-06-15, the Easy BUD per-application cap rises strictly from HK$100,000 to HK$150,000
    and eligible economies rise strictly from 40 to 48. -/
theorem easy_bud_cap_expansion_2026
    (preDate postDate : YMD)
    (hPre : preDate.toKey < easyBud150kDate.toKey)
    (hPost : easyBud150kDate.toKey ≤ postDate.toKey) :
    perAppCapFor .easyBud preDate = easyBudCapPre2026Cents ∧
      perAppCapFor .easyBud postDate = easyBudCapFrom2026Cents ∧
      perAppCapFor .easyBud preDate < perAppCapFor .easyBud postDate ∧
      economiesCountFor preDate < economiesCountFor postDate := by
  have hNotLe : ¬ (easyBud150kDate.toKey ≤ preDate.toKey) := by omega
  simp [perAppCapFor, economiesCountFor, hNotLe, hPost,
    easyBudCapPre2026Cents, easyBudCapFrom2026Cents, economiesPre2026, economiesFrom2026]

/-- For Easy BUD, violating either the 3-month submission cooldown or the next-day
    commencement rule forces `eligible = false` and `approvedGrantCents = 0`. -/
theorem easy_bud_cooldown_and_next_day_soundness
    (inp : BudGrantInput) (r : BudGrantResult)
    (h : evalBudGrant inp = .ok r)
    (hEasy : inp.programme = .easyBud)
    (hViol :
      (∃ pd, inp.priorEasyBudSubmissionDate = some pd ∧
        inp.applicationDate.toKey < (addMonthsClamped pd easyBudCooldownMonths).toKey) ∨
      (∃ cd, inp.earliestContractOrDepositDate = some cd ∧
        cd.toKey ≤ inp.applicationDate.toKey)) :
    r.eligible = false ∧ r.approvedGrantCents = 0 := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold BudGrantInput.receipt
  simp only [hEasy]
  cases hViol with
  | inl hCd =>
    obtain ⟨pd, hPd, hLt⟩ := hCd
    simp [hPd, hLt, approvedGrantFor]
  | inr hNd =>
    obtain ⟨cd, hCd, hLe⟩ := hNd
    simp [hCd, hLe, approvedGrantFor]

/-- Any TVP application after 2024-12-31 or standalone EMF activity completed after
    2026-06-30 evaluates to `eligible = false` and `approvedGrantCents = 0`. -/
theorem tvp_and_standalone_emf_sunset_soundness
    (inp : BudGrantInput) (r : BudGrantResult)
    (h : evalBudGrant inp = .ok r)
    (hSunset :
      (inp.programme = .tvp ∧ tvpLastDate.toKey < inp.applicationDate.toKey) ∨
      (inp.programme = .emfStandalone ∧
        emfLastActivityDate.toKey < (inp.activityCompletionDate.getD inp.applicationDate).toKey)) :
    r.eligible = false ∧ r.sunsetBlocked = true ∧ r.approvedGrantCents = 0 := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold BudGrantInput.receipt
  cases hSunset with
  | inl hTvp =>
    obtain ⟨hp, hAfter⟩ := hTvp
    simp [hp, hAfter, approvedGrantFor]
  | inr hEmf =>
    obtain ⟨hp, hAfter⟩ := hEmf
    simp [hp, hAfter, approvedGrantFor]

/-- E-commerce Easy approved grants never exceed remaining HK$1M cumulative capacity,
    and capped IP grants never exceed remaining HK$600k IP lifetime capacity. -/
theorem bud_ecommerce_and_ip_subcaps_bound
    (inp : BudGrantInput) (r : BudGrantResult)
    (h : evalBudGrant inp = .ok r) :
    (inp.programme = .budEcommerceEasy → r.approvedGrantCents ≤ r.remainingEcomCents) ∧
      r.ipGrantCappedCents ≤ r.remainingIpCents := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  constructor
  · intro hEcom
    have hApp : inp.receipt.approvedGrantCents =
        approvedGrantFor inp.receipt.eligible .budEcommerceEasy
          (inp.receipt.rawMatchedGrantCents - (inp.receipt.ipRawGrantCents - inp.receipt.ipGrantCappedCents))
          inp.receipt.perAppCapCents inp.receipt.remainingConcurrentCents
          inp.receipt.remainingLifetimeCents inp.receipt.remainingEcomCents inp.receipt.remainingEmfCents
          inp.receipt.rawMatchedGrantCents := by
      unfold BudGrantInput.receipt
      simp [hEcom]
    rw [hApp]
    exact approvedGrantFor_ecom_bound _ _ _ _ _ _ _ _
  · unfold BudGrantInput.receipt
    exact Nat.min_le_right _ _

/-- Standalone EMF approved grants never exceed the HK$100,000 per-application cap or
    remaining HK$1,000,000 cumulative cap, and claims filed more than 60 calendar days
    after activity completion evaluate to `eligible = false` and `approvedGrantCents = 0`. -/
theorem emf_standalone_cap_and_window_bound
    (inp : BudGrantInput) (r : BudGrantResult)
    (h : evalBudGrant inp = .ok r)
    (hEmf : inp.programme = .emfStandalone) :
    r.approvedGrantCents ≤ emfPerAppCapCents ∧
      r.approvedGrantCents ≤ r.remainingEmfCents ∧
      (∀ cd, inp.activityCompletionDate = some cd →
        cd.toKey ≤ emfLastActivityDate.toKey →
        (addDays cd emfClaimWindowDays).toKey < inp.applicationDate.toKey →
        r.eligible = false ∧ r.approvedGrantCents = 0) := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  have hCap : inp.receipt.perAppCapCents = emfPerAppCapCents := by
    unfold BudGrantInput.receipt
    simp [hEmf, perAppCapFor]
  have hApp : inp.receipt.approvedGrantCents =
      approvedGrantFor inp.receipt.eligible .emfStandalone
        (inp.receipt.rawMatchedGrantCents - (inp.receipt.ipRawGrantCents - inp.receipt.ipGrantCappedCents))
        inp.receipt.perAppCapCents inp.receipt.remainingConcurrentCents
        inp.receipt.remainingLifetimeCents inp.receipt.remainingEcomCents inp.receipt.remainingEmfCents
        inp.receipt.rawMatchedGrantCents := by
    unfold BudGrantInput.receipt
    simp [hEmf]
  have hb := approvedGrantFor_emf_bound
    inp.receipt.eligible
    (inp.receipt.rawMatchedGrantCents - (inp.receipt.ipRawGrantCents - inp.receipt.ipGrantCappedCents))
    inp.receipt.perAppCapCents inp.receipt.remainingConcurrentCents
    inp.receipt.remainingLifetimeCents inp.receipt.remainingEcomCents inp.receipt.remainingEmfCents
    inp.receipt.rawMatchedGrantCents
  refine ⟨?_, ?_, ?_⟩
  · rw [hApp, ← hCap]; exact hb.1
  · rw [hApp]; exact hb.2
  · intro cd hCd hLe hLate
    unfold BudGrantInput.receipt
    simp only [hEmf, hCd, Option.getD_some, hLe, hLate, decide_true, Bool.and_true, ite_true]
    have hNotGt : ¬ (emfLastActivityDate.toKey < cd.toKey) := Nat.not_lt.mpr hLe
    simp only [hNotGt, ite_false]
    by_cases h1 : emfMergerDate.toKey ≤ inp.applicationDate.toKey
    · simp [h1, approvedGrantFor]
    · by_cases h2 : match1to3Date.toKey ≤ inp.applicationDate.toKey
      · simp [h1, h2, approvedGrantFor]
      · simp [h1, h2, approvedGrantFor]

/-- Required independent quotation counts (0, 2, 3, 5, 5), procurement tier rank (1..5),
    and open-tender requirement are monotone non-decreasing in item procurement value. -/
theorem bud_procurement_quotations_monotone (v1 v2 : Nat) (hLe : v1 ≤ v2) :
    (procurementTier v1).2.1 ≤ (procurementTier v2).2.1 ∧
      procurementRank v1 ≤ procurementRank v2 ∧
      ((procurementTier v1).2.2 = true → (procurementTier v2).2.2 = true) := by
  unfold procurementTier procurementRank procTier1MaxCents procTier2MaxCents procTier3MaxCents procTier4MaxCents
  repeat (first | split | omega | simp)

/-! ## CLI -/

def budGrantLeanTheorems : List String := [
  "HKRules.Rules.HKPC.BudGrantSunset.bud_grant_four_cap_upper_bound",
  "HKRules.Rules.HKPC.BudGrantSunset.bud_1to3_le_legacy_1to1",
  "HKRules.Rules.HKPC.BudGrantSunset.bud_initial_payment_cut_2025",
  "HKRules.Rules.HKPC.BudGrantSunset.easy_bud_cap_expansion_2026",
  "HKRules.Rules.HKPC.BudGrantSunset.easy_bud_cooldown_and_next_day_soundness",
  "HKRules.Rules.HKPC.BudGrantSunset.tvp_and_standalone_emf_sunset_soundness",
  "HKRules.Rules.HKPC.BudGrantSunset.bud_ecommerce_and_ip_subcaps_bound",
  "HKRules.Rules.HKPC.BudGrantSunset.emf_standalone_cap_and_window_bound",
  "HKRules.Rules.HKPC.BudGrantSunset.bud_procurement_quotations_monotone"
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

private def parseOptIsoStrict (label s : String) : Except String (Option YMD) :=
  if s == "-" || s == "none" then .ok none
  else
    match parseIsoStrict label s with
    | .ok d => .ok (some d)
    | .error e => .error e

private def parseProgrammeStrict (s : String) : Except String Programme :=
  if s == "bud_general" then .ok .budGeneral
  else if s == "bud_ecommerce_easy" then .ok .budEcommerceEasy
  else if s == "easy_bud" then .ok .easyBud
  else if s == "emf_standalone" then .ok .emfStandalone
  else if s == "tvp" then .ok .tvp
  else .error s!"Invalid programme: {s}"

private def jOptIso : Option YMD → String
  | some d => jStr d.toISO
  | none => "null"

def evalBudGrantCli (args : List String) : Except String String := do
  match args with
  | [progS, appS, spendS, audS, brS, listedS, hkOpsS, durS, actBudS, cumBudS, cumProjS, cumEcomS, ipSpendS, cumIpS, emfCumS, priorEasyS, contractS, compS, procS] =>
    let inp : BudGrantInput := {
      programme := ← parseProgrammeStrict progS
      applicationDate := ← parseIsoStrict "application_date" appS
      eligibleSpendCents := ← parseNatStrict "eligible_spend_cents" spendS
      auditFeeCents := ← parseNatStrict "audit_fee_cents" audS
      hasValidBr := ← parseBoolStrict "has_valid_br" brS
      isListedCompany := ← parseBoolStrict "is_listed_company" listedS
      hasSubstantiveHkOps := ← parseBoolStrict "has_substantive_hk_ops" hkOpsS
      projectDurationMonths := ← parseNatStrict "project_duration_months" durS
      activeBudFundingCents := ← parseNatStrict "active_bud_funding_cents" actBudS
      cumulativeBudUsedCents := ← parseNatStrict "cumulative_bud_used_cents" cumBudS
      cumulativeBudProjects := ← parseNatStrict "cumulative_bud_projects" cumProjS
      cumulativeEcomUsedCents := ← parseNatStrict "cumulative_ecom_used_cents" cumEcomS
      ipSpendCents := ← parseNatStrict "ip_spend_cents" ipSpendS
      cumulativeIpUsedCents := ← parseNatStrict "cumulative_ip_used_cents" cumIpS
      emfPriorCumulativeGrantCents := ← parseNatStrict "emf_prior_cumulative_grant_cents" emfCumS
      priorEasyBudSubmissionDate := ← parseOptIsoStrict "prior_easy_bud_submission_date" priorEasyS
      earliestContractOrDepositDate := ← parseOptIsoStrict "earliest_contract_or_deposit_date" contractS
      activityCompletionDate := ← parseOptIsoStrict "activity_completion_date" compS
      procurementItemValueCents := ← parseNatStrict "procurement_item_value_cents" procS
    }
    let r ← evalBudGrant inp
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr "hk_statutes.hkpc.bud_grant_sunset_gates"),
      ("verification_tier", jStr (verificationTierFor r.programme r.applicationDate)),
      ("regime_applied", jStr r.regimeApplied),
      ("programme", jStr r.programme.toSlug),
      ("application_date", jStr r.applicationDate.toISO),
      ("eligible", jBool r.eligible),
      ("sunset_blocked", jBool r.sunsetBlocked),
      ("ineligibility_reasons", jArr (r.ineligibilityReasons.map jStr)),
      ("eligible_economies_count", jNat r.eligibleEconomiesCount),
      ("matching_ratio_label", jStr r.matchingRatioLabel),
      ("matching_ratio_bps", jNat r.matchingRatioBps),
      ("initial_payment_pct", jNat r.initialPaymentPct),
      ("per_app_cap_cents", jNat r.perAppCapCents),
      ("max_duration_months", jNat r.maxDurationMonths),
      ("audit_fee_cap_cents", jNat r.auditFeeCapCents),
      ("capped_audit_fee_cents", jNat r.cappedAuditFeeCents),
      ("max_audit_grant_cents", jNat r.maxAuditGrantCents),
      ("total_eligible_spend_cents", jNat r.totalEligibleSpendCents),
      ("raw_matched_grant_cents", jNat r.rawMatchedGrantCents),
      ("ip_raw_grant_cents", jNat r.ipRawGrantCents),
      ("ip_grant_capped_cents", jNat r.ipGrantCappedCents),
      ("remaining_concurrent_cents", jNat r.remainingConcurrentCents),
      ("remaining_lifetime_cents", jNat r.remainingLifetimeCents),
      ("remaining_ecom_cents", jNat r.remainingEcomCents),
      ("remaining_ip_cents", jNat r.remainingIpCents),
      ("remaining_emf_cents", jNat r.remainingEmfCents),
      ("emf_claim_deadline_date", jOptIso r.emfClaimDeadlineDate),
      ("approved_grant_cents", jNat r.approvedGrantCents),
      ("initial_payment_cents", jNat r.initialPaymentCents),
      ("enterprise_cash_cents", jNat r.enterpriseCashCents),
      ("easy_bud_cooldown_next_eligible_date", jOptIso r.easyBudCooldownNextEligibleDate),
      ("procurement_tier", jStr r.procurementTierName),
      ("required_quotations", jNat r.requiredQuotations),
      ("open_tender_required", jBool r.openTenderRequired),
      ("lean_theorems", jArr (budGrantLeanTheorems.map jStr))
    ]
  | _ =>
    .error "Usage: hk-rules hkpc-bud-grant <programme> <app_date> <spend> <audit> <has_br> <is_listed> <hk_ops> <dur_m> <active_bud> <cum_bud> <cum_proj> <cum_ecom> <ip_spend> <cum_ip> <emf_cum> <prior_easy|-> <contract|-> <completion|-> <proc_val>"

private def runBudGrantCli (args : List String) : IO UInt32 := do
  match evalBudGrantCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("hkpc-bud-grant", runBudGrantCli)
]

end HKRules.Rules.HKPC.BudGrantSunset
