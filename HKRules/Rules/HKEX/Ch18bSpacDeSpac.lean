/-
  HKRules.Rules.HKEX.Ch18bSpacDeSpac
  Clean-room formalization of HKEX Main Board Listing Rules Chapter 18B
  (SPAC fundraising, de-SPAC deadlines, and independent PIPE gates),
  mirroring `hk_hkex_ch18b_spac_eval` in `hk_rules_mcp/rules/hkex_ch18b_spac_de_spac_gates.py`:
  - spac_ipo (MB LR 18B.05, 18B.07-08, 18B.16, 18B.23, 18B.29-30)
  - de_spac_deadlines (MB LR 18B.69-74, exact clamped month arithmetic)
  - de_spac_pipe (MB LR 18B.39, 18B.41-42 + 2024-09-01..2027-08-31 HK$500M cap)

  Every exported theorem is stated directly about the evaluator functions called
  by the `hk-rules hkex-ch18b-spac` CLI command.
-/

import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.HKEX.Ch18bSpacDeSpac

open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Parameters -/

def ruleId : String := "hkex.ch18b_spac_de_spac_gates"
def moduleRef : String := "hkex_ch18b_spac_de_spac_gates"
def ruleRef : String :=
  "HKEX MB LR Ch. 18B (18B.05, 18B.07-08, 18B.16, 18B.23, 18B.29-30, 18B.39, 18B.41-42, 18B.69-74)"

def ch18bEffectiveDate : YMD := { year := 2022, month := 1, day := 1 }
def pipeTempModStartDate : YMD := { year := 2024, month := 9, day := 1 }
def pipeTempModEndDate : YMD := { year := 2027, month := 8, day := 31 }

def pipeTempModSchedule : DatedSchedule :=
  { coveredFrom? := none, coveredUntil := pipeTempModEndDate, coverageKind := .finitePublishedTable }

def bpsScale : Nat := 10000
def maxMoneyCents : Nat := 10000000000000000
def maxPriceCents : Nat := 1000000000000
def maxShares : Nat := 1000000000000000
def maxInvestors : Nat := 100000
def maxSophInvestors : Nat := 10000
def maxBps : Nat := 10000
def maxExtensionMonths : Nat := 6

def minGrossProceedsCents : Nat := 100000000000
def minShareIssuePriceCents : Nat := 1000
def minProfessionalInvestors : Nat := 75
def minInstitutionalPi : Nat := 20
def minInstitutionalPiHoldingBps : Nat := 7500
def maxPromoterSharesBps : Nat := 2000
def maxPromoterCombinedEarnoutBps : Nat := 3000
def maxWarrantDilutionBps : Nat := 5000
def minPromoterWarrantPriceBps : Nat := 1000

def announcementMonths : Nat := 24
def completionMonths : Nat := 36
def returnOfFundsMonths : Nat := 1

def minTargetFmvBps : Nat := 8000
def pipeTempModCapCents : Nat := 50000000000
def sophMinShareBps : Nat := 5000
def sophMinInvestors : Nat := 3
def sophMinAumHkdCents : Nat := 800000000000

def lt2bCutoffCents : Nat := 200000000000
def lt2bBps : Nat := 2500
def lt5bCutoffCents : Nat := 500000000000
def lt5bBps : Nat := 1500
def lt7bCutoffCents : Nat := 700000000000
def lt7bBps : Nat := 1000
def gte7bBps : Nat := 750

def theoremNames : List String :=
  [ "HKRules.Rules.HKEX.Ch18bSpacDeSpac.spac_ipo_proceeds_monotone",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.spac_promoter_cap_implies_combined_cap_when_no_earnout",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.spac_warrant_dilution_cap_antitone",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.spac_open_market_pi_requires_institutional_share",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.pipe_tier_bps_antitone_in_nv",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.pipe_temp_mod_le_baseline_required",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.pipe_temp_mod_cap_exact_hk500m",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.pipe_post_window_steps_down_tier",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.despac_extension_requires_both_approvals",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.despac_return_funds_iff_suspension",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.add_months_clamped_preserves_calendar_validity" ]

/-! ## Strict Parsing Helpers -/

private def isAsciiDigit (c : Char) : Bool :=
  c.toNat ≥ 48 && c.toNat ≤ 57

def parseStrictNat (s : String) : Option Nat :=
  let cs := s.toList
  if cs.isEmpty then none
  else if !cs.all isAsciiDigit then none
  else if cs.length > 1 && cs.head? == some '0' then none
  else s.toNat?

def parseFixedNat (s : String) (width : Nat) : Option Nat :=
  let cs := s.toList
  if cs.length != width || !cs.all isAsciiDigit then none
  else s.toNat?

def parseISOStrict (s : String) : Option YMD :=
  match s.splitOn "-" with
  | [yStr, mStr, dStr] =>
    match parseFixedNat yStr 4, parseFixedNat mStr 2, parseFixedNat dStr 2 with
    | some y, some m, some d =>
      let maxDay := daysInMonth y m
      if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
        some { year := y, month := m, day := d }
      else none
    | _, _, _ => none
  | _ => none

private def parseBoolStrict (s : String) : Option Bool :=
  if s == "true" then some true
  else if s == "false" then some false
  else none

private def parseOptISOStrict (s : String) : Option (Option YMD) :=
  if s == "none" then some none
  else match parseISOStrict s with
    | some d => some (some d)
    | none => none

private def jOptISO (o : Option YMD) : String :=
  match o with
  | some d => jStr d.toISO
  | none => "null"

/-! ## Pure Domain Helpers -/

def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let total := d.year * 12 + (d.month - 1) + months
  let ny := total / 12
  let nm := total % 12 + 1
  let nd := min d.day (daysInMonth ny nm)
  { year := ny, month := nm, day := nd }

def ceilBpsAmount (valueCents bps : Nat) : Nat :=
  (valueCents * bps + bpsScale - 1) / bpsScale

def pipeTierBps (nvCents : Nat) : Nat :=
  if nvCents < lt2bCutoffCents then lt2bBps
  else if nvCents < lt5bCutoffCents then lt5bBps
  else if nvCents < lt7bCutoffCents then lt7bBps
  else gte7bBps

def pipeTierSlug (nvCents : Nat) : String :=
  if nvCents < lt2bCutoffCents then "lt_2b"
  else if nvCents < lt5bCutoffCents then "2b_to_lt_5b"
  else if nvCents < lt7bCutoffCents then "5b_to_lt_7b"
  else "gte_7b"

def isTempModActive (evalDate : YMD) : Bool :=
  decide (pipeTempModStartDate.toKey ≤ evalDate.toKey ∧ evalDate.toKey ≤ pipeTempModEndDate.toKey)

def effectiveRequiredPipe (nvCents : Nat) (tempModActive : Bool) : Nat :=
  let pct := ceilBpsAmount nvCents (pipeTierBps nvCents)
  if tempModActive then min pct pipeTempModCapCents else pct

def effectiveExtMonths (reqMonths : Nat) (shOk exOk : Bool) : Nat :=
  if shOk && exOk then reqMonths else 0

/-! ## Mode 1: spac_ipo -/

structure SpacIpoInput where
  evaluationDate : YMD
  ipoGrossProceedsCents : Nat
  shareIssuePriceCents : Nat
  escrowFundedCents : Nat
  professionalInvestorsCount : Nat
  institutionalPiCount : Nat
  institutionalPiHoldingBps : Nat
  totalSharesAtListing : Nat
  promoterSharesIssued : Nat
  earnOutSharesMax : Nat
  totalWarrantUnderlyingShares : Nat
  promoterWarrantIssuePriceCents : Nat
  deriving Repr, DecidableEq

structure SpacIpoResult where
  meetsMinIpoProceeds : Bool
  meetsMinSharePrice : Bool
  meetsEscrow100pct : Bool
  meetsOpenMarketPi : Bool
  promoterSharesBpsFloor : Nat
  promoterCombinedBpsFloor : Nat
  warrantDilutionBpsFloor : Nat
  withinPromoterShareCap20pct : Bool
  withinPromoterCombinedCap30pct : Bool
  withinWarrantDilutionCap50pct : Bool
  meetsPromoterWarrantMinPrice10pct : Bool
  modeCompliant : Bool
  deriving Repr, DecidableEq

def SpacIpoInput.firstError (inp : SpacIpoInput) : Option String :=
  if inp.evaluationDate.toKey < ch18bEffectiveDate.toKey then
    some "evaluation_date must be on or after 2022-01-01 (HKEX Chapter 18B effective date)."
  else if maxMoneyCents < inp.ipoGrossProceedsCents then
    some s!"Field 'ipo_gross_proceeds_cents' out of range (0..{maxMoneyCents})."
  else if maxPriceCents < inp.shareIssuePriceCents then
    some s!"Field 'share_issue_price_cents' out of range (0..{maxPriceCents})."
  else if maxMoneyCents < inp.escrowFundedCents then
    some s!"Field 'escrow_funded_cents' out of range (0..{maxMoneyCents})."
  else if maxInvestors < inp.professionalInvestorsCount then
    some s!"Field 'professional_investors_count' out of range (0..{maxInvestors})."
  else if maxInvestors < inp.institutionalPiCount then
    some s!"Field 'institutional_pi_count' out of range (0..{maxInvestors})."
  else if inp.professionalInvestorsCount < inp.institutionalPiCount then
    some "institutional_pi_count cannot exceed professional_investors_count."
  else if maxBps < inp.institutionalPiHoldingBps then
    some s!"Field 'institutional_pi_holding_bps' out of range (0..{maxBps})."
  else if inp.totalSharesAtListing == 0 ∨ maxShares < inp.totalSharesAtListing then
    some s!"Field 'total_shares_at_listing' out of range (1..{maxShares})."
  else if maxShares < inp.promoterSharesIssued then
    some s!"Field 'promoter_shares_issued' out of range (0..{maxShares})."
  else if inp.totalSharesAtListing < inp.promoterSharesIssued then
    some "promoter_shares_issued cannot exceed total_shares_at_listing."
  else if maxShares < inp.earnOutSharesMax then
    some s!"Field 'earn_out_shares_max' out of range (0..{maxShares})."
  else if maxShares < inp.totalWarrantUnderlyingShares then
    some s!"Field 'total_warrant_underlying_shares' out of range (0..{maxShares})."
  else if maxPriceCents < inp.promoterWarrantIssuePriceCents then
    some s!"Field 'promoter_warrant_issue_price_cents' out of range (0..{maxPriceCents})."
  else none

def evalSpacIpo (inp : SpacIpoInput) : SpacIpoResult :=
  let mProc := decide (minGrossProceedsCents ≤ inp.ipoGrossProceedsCents)
  let mPrice := decide (minShareIssuePriceCents ≤ inp.shareIssuePriceCents)
  let mEscrow := decide (inp.ipoGrossProceedsCents ≤ inp.escrowFundedCents)
  let mOpen :=
    decide (minProfessionalInvestors ≤ inp.professionalInvestorsCount) &&
    decide (minInstitutionalPi ≤ inp.institutionalPiCount) &&
    decide (minInstitutionalPiHoldingBps ≤ inp.institutionalPiHoldingBps)
  let pFloor := (inp.promoterSharesIssued * bpsScale) / inp.totalSharesAtListing
  let pCombFloor := ((inp.promoterSharesIssued + inp.earnOutSharesMax) * bpsScale) / inp.totalSharesAtListing
  let wFloor := (inp.totalWarrantUnderlyingShares * bpsScale) / inp.totalSharesAtListing
  let wProm20 := decide (inp.promoterSharesIssued * bpsScale ≤ maxPromoterSharesBps * inp.totalSharesAtListing)
  let wProm30 :=
    decide ((inp.promoterSharesIssued + inp.earnOutSharesMax) * bpsScale ≤ maxPromoterCombinedEarnoutBps * inp.totalSharesAtListing)
  let wWarr50 := decide (inp.totalWarrantUnderlyingShares * bpsScale ≤ maxWarrantDilutionBps * inp.totalSharesAtListing)
  let mPwPrice :=
    decide (minPromoterWarrantPriceBps * inp.shareIssuePriceCents ≤ inp.promoterWarrantIssuePriceCents * bpsScale)
  let ok := mProc && mPrice && mEscrow && mOpen && wProm20 && wProm30 && wWarr50 && mPwPrice
  { meetsMinIpoProceeds := mProc
    meetsMinSharePrice := mPrice
    meetsEscrow100pct := mEscrow
    meetsOpenMarketPi := mOpen
    promoterSharesBpsFloor := pFloor
    promoterCombinedBpsFloor := pCombFloor
    warrantDilutionBpsFloor := wFloor
    withinPromoterShareCap20pct := wProm20
    withinPromoterCombinedCap30pct := wProm30
    withinWarrantDilutionCap50pct := wWarr50
    meetsPromoterWarrantMinPrice10pct := mPwPrice
    modeCompliant := ok }

/-! ## Mode 2: de_spac_deadlines -/

structure DeadlinesInput where
  evaluationDate : YMD
  listingDate : YMD
  announcementDate : Option YMD
  completionDate : Option YMD
  announcementExtensionMonths : Nat
  completionExtensionMonths : Nat
  extensionShareholderApproved : Bool
  extensionExchangeApproved : Bool
  deriving Repr, DecidableEq

structure DeadlinesResult where
  extensionApproved : Bool
  effectiveAnnouncementExtensionMonths : Nat
  effectiveCompletionExtensionMonths : Nat
  baseAnnouncementDeadline : YMD
  effectiveAnnouncementDeadline : YMD
  baseCompletionDeadline : YMD
  effectiveCompletionDeadline : YMD
  announcementMet : Bool
  completionMet : Bool
  announcementBreached : Bool
  completionBreached : Bool
  tradingSuspensionTriggered : Bool
  returnOfFundsRequired : Bool
  returnOfFundsWithinMonths : Nat
  deadlineStatus : String
  modeCompliant : Bool
  deriving Repr, DecidableEq

def DeadlinesInput.firstError (inp : DeadlinesInput) : Option String :=
  if inp.evaluationDate.toKey < ch18bEffectiveDate.toKey then
    some "evaluation_date must be on or after 2022-01-01 (HKEX Chapter 18B effective date)."
  else if inp.listingDate.toKey < ch18bEffectiveDate.toKey then
    some "listing_date must be on or after 2022-01-01 (HKEX Chapter 18B effective date)."
  else if inp.evaluationDate.toKey < inp.listingDate.toKey then
    some "listing_date cannot be after evaluation_date."
  else if maxExtensionMonths < inp.announcementExtensionMonths then
    some s!"Field 'announcement_extension_months' out of range (0..{maxExtensionMonths})."
  else if maxExtensionMonths < inp.completionExtensionMonths then
    some s!"Field 'completion_extension_months' out of range (0..{maxExtensionMonths})."
  else
    match inp.announcementDate, inp.completionDate with
    | some ad, some cd =>
      if ad.toKey < inp.listingDate.toKey then some "announcement_date cannot be before listing_date."
      else if inp.evaluationDate.toKey < ad.toKey then some "announcement_date cannot be after evaluation_date."
      else if cd.toKey < ad.toKey then some "completion_date cannot be before announcement_date."
      else if inp.evaluationDate.toKey < cd.toKey then some "completion_date cannot be after evaluation_date."
      else none
    | some ad, none =>
      if ad.toKey < inp.listingDate.toKey then some "announcement_date cannot be before listing_date."
      else if inp.evaluationDate.toKey < ad.toKey then some "announcement_date cannot be after evaluation_date."
      else none
    | none, some _ =>
      some "completion_date requires announcement_date to be provided."
    | none, none => none

def evalDeadlines (inp : DeadlinesInput) : DeadlinesResult :=
  let extValid := inp.extensionShareholderApproved && inp.extensionExchangeApproved
  let effAnnExt := effectiveExtMonths inp.announcementExtensionMonths inp.extensionShareholderApproved inp.extensionExchangeApproved
  let effCompExt := effectiveExtMonths inp.completionExtensionMonths inp.extensionShareholderApproved inp.extensionExchangeApproved
  let baseAnnDl := addMonthsClamped inp.listingDate announcementMonths
  let effAnnDl := addMonthsClamped inp.listingDate (announcementMonths + effAnnExt)
  let baseCompDl := addMonthsClamped inp.listingDate completionMonths
  let effCompDl := addMonthsClamped inp.listingDate (completionMonths + effCompExt)
  let annBreached :=
    match inp.announcementDate with
    | some ad => decide (effAnnDl.toKey < ad.toKey)
    | none => decide (effAnnDl.toKey < inp.evaluationDate.toKey)
  let compBreached :=
    match inp.completionDate with
    | some cd => decide (effCompDl.toKey < cd.toKey)
    | none => decide (effCompDl.toKey < inp.evaluationDate.toKey)
  let annMet :=
    match inp.announcementDate with
    | some ad => decide (ad.toKey ≤ effAnnDl.toKey)
    | none => false
  let compMet :=
    match inp.completionDate with
    | some cd => decide (cd.toKey ≤ effCompDl.toKey)
    | none => false
  let susp := annBreached || compBreached
  let retReq := susp
  let status :=
    if susp then "breached_liquidation_triggered"
    else if inp.completionDate.isSome then "completed_on_time"
    else if inp.announcementDate.isSome then "announced_pending_completion"
    else "pending_announcement"
  { extensionApproved := extValid
    effectiveAnnouncementExtensionMonths := effAnnExt
    effectiveCompletionExtensionMonths := effCompExt
    baseAnnouncementDeadline := baseAnnDl
    effectiveAnnouncementDeadline := effAnnDl
    baseCompletionDeadline := baseCompDl
    effectiveCompletionDeadline := effCompDl
    announcementMet := annMet
    completionMet := compMet
    announcementBreached := annBreached
    completionBreached := compBreached
    tradingSuspensionTriggered := susp
    returnOfFundsRequired := retReq
    returnOfFundsWithinMonths := if retReq then returnOfFundsMonths else 0
    deadlineStatus := status
    modeCompliant := !susp }

/-! ## Mode 3: de_spac_pipe -/

structure PipeInput where
  evaluationDate : YMD
  ipoGrossProceedsCents : Nat
  targetFairMarketValueCents : Nat
  targetNegotiatedValueCents : Nat
  independentPipeCents : Nat
  sophisticatedPipeCents : Nat
  sophisticatedInvestorsCount : Nat
  deriving Repr, DecidableEq

structure PipeResult where
  pipeRegime : String
  tempModActive : Bool
  tempModCapBinding : Bool
  negotiatedValueTier : String
  requiredPipeBps : Nat
  pctRequiredPipeCents : Nat
  effectiveRequiredPipeCents : Nat
  meetsTargetFmv80pct : Bool
  meetsIndependentPipeMin : Bool
  meetsSophisticatedShare50pct : Bool
  meetsSophisticatedCount3 : Bool
  modeCompliant : Bool
  scheduleCoverageComplete : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def PipeInput.firstError (inp : PipeInput) : Option String :=
  if inp.evaluationDate.toKey < ch18bEffectiveDate.toKey then
    some "evaluation_date must be on or after 2022-01-01 (HKEX Chapter 18B effective date)."
  else if inp.ipoGrossProceedsCents == 0 ∨ maxMoneyCents < inp.ipoGrossProceedsCents then
    some s!"Field 'ipo_gross_proceeds_cents' out of range (1..{maxMoneyCents})."
  else if maxMoneyCents < inp.targetFairMarketValueCents then
    some s!"Field 'target_fair_market_value_cents' out of range (0..{maxMoneyCents})."
  else if inp.targetNegotiatedValueCents == 0 ∨ maxMoneyCents < inp.targetNegotiatedValueCents then
    some s!"Field 'target_negotiated_value_cents' out of range (1..{maxMoneyCents})."
  else if maxMoneyCents < inp.independentPipeCents then
    some s!"Field 'independent_pipe_cents' out of range (0..{maxMoneyCents})."
  else if maxMoneyCents < inp.sophisticatedPipeCents then
    some s!"Field 'sophisticated_pipe_cents' out of range (0..{maxMoneyCents})."
  else if inp.independentPipeCents < inp.sophisticatedPipeCents then
    some "sophisticated_pipe_cents cannot exceed independent_pipe_cents."
  else if maxSophInvestors < inp.sophisticatedInvestorsCount then
    some s!"Field 'sophisticated_investors_count' out of range (0..{maxSophInvestors})."
  else none

def evalPipe (inp : PipeInput) : PipeResult :=
  let reqBps := pipeTierBps inp.targetNegotiatedValueCents
  let tierSlug := pipeTierSlug inp.targetNegotiatedValueCents
  let pctReq := ceilBpsAmount inp.targetNegotiatedValueCents reqBps
  let tmActive := isTempModActive inp.evaluationDate
  let effReq := effectiveRequiredPipe inp.targetNegotiatedValueCents tmActive
  let capBinding := tmActive && decide (pipeTempModCapCents < pctReq)
  let regime := if tmActive then "ch18b_pipe_2024_temp_modification" else "ch18b_pipe_baseline_18b41"
  let mFmv := decide (minTargetFmvBps * inp.ipoGrossProceedsCents ≤ inp.targetFairMarketValueCents * bpsScale)
  let mPipe := decide (effReq ≤ inp.independentPipeCents)
  let mSoph50 := decide (sophMinShareBps * effReq ≤ inp.sophisticatedPipeCents * bpsScale)
  let mSophCnt := decide (sophMinInvestors ≤ inp.sophisticatedInvestorsCount)
  let ok := mFmv && mPipe && mSoph50 && mSophCnt
  let covComplete := pipeTempModSchedule.inCoverage inp.evaluationDate
  let vTier := stepDownIfPast pipeTempModSchedule inp.evaluationDate .tier3Lean4Proved
  { pipeRegime := regime
    tempModActive := tmActive
    tempModCapBinding := capBinding
    negotiatedValueTier := tierSlug
    requiredPipeBps := reqBps
    pctRequiredPipeCents := pctReq
    effectiveRequiredPipeCents := effReq
    meetsTargetFmv80pct := mFmv
    meetsIndependentPipeMin := mPipe
    meetsSophisticatedShare50pct := mSoph50
    meetsSophisticatedCount3 := mSophCnt
    modeCompliant := ok
    scheduleCoverageComplete := covComplete
    verificationTier := vTier }

/-! ## Universal Theorems (all `general_property`) -/

theorem spac_ipo_proceeds_monotone
    (inp : SpacIpoInput) (extra : Nat)
    (h : (evalSpacIpo inp).meetsMinIpoProceeds = true) :
    (evalSpacIpo { inp with ipoGrossProceedsCents := inp.ipoGrossProceedsCents + extra }).meetsMinIpoProceeds = true := by
  simp only [evalSpacIpo, decide_eq_true_eq] at h ⊢
  omega

theorem spac_promoter_cap_implies_combined_cap_when_no_earnout
    (inp : SpacIpoInput)
    (h0 : inp.earnOutSharesMax = 0)
    (h20 : (evalSpacIpo inp).withinPromoterShareCap20pct = true) :
    (evalSpacIpo inp).withinPromoterCombinedCap30pct = true := by
  simp only [evalSpacIpo, decide_eq_true_eq, h0, Nat.add_zero] at h20 ⊢
  simp only [maxPromoterSharesBps, maxPromoterCombinedEarnoutBps] at h20 ⊢
  omega

theorem spac_warrant_dilution_cap_antitone
    (inp : SpacIpoInput) (w1 w2 : Nat)
    (hle : w1 ≤ w2)
    (h2 : (evalSpacIpo { inp with totalWarrantUnderlyingShares := w2 }).withinWarrantDilutionCap50pct = true) :
    (evalSpacIpo { inp with totalWarrantUnderlyingShares := w1 }).withinWarrantDilutionCap50pct = true := by
  simp only [evalSpacIpo, decide_eq_true_eq] at h2 ⊢
  exact Nat.le_trans (Nat.mul_le_mul_right bpsScale hle) h2

theorem spac_open_market_pi_requires_institutional_share
    (inp : SpacIpoInput)
    (h : (evalSpacIpo inp).meetsOpenMarketPi = true) :
    minInstitutionalPiHoldingBps ≤ inp.institutionalPiHoldingBps := by
  simp only [evalSpacIpo, Bool.and_eq_true, decide_eq_true_eq] at h
  exact h.2

theorem pipe_tier_bps_antitone_in_nv (nv1 nv2 : Nat) (hle : nv1 ≤ nv2) :
    pipeTierBps nv2 ≤ pipeTierBps nv1 := by
  unfold pipeTierBps lt2bCutoffCents lt5bCutoffCents lt7bCutoffCents lt2bBps lt5bBps lt7bBps gte7bBps
  by_cases h1 : nv1 < 200000000000 <;> by_cases h2 : nv2 < 200000000000 <;>
  by_cases h3 : nv1 < 500000000000 <;> by_cases h4 : nv2 < 500000000000 <;>
  by_cases h5 : nv1 < 700000000000 <;> by_cases h6 : nv2 < 700000000000 <;>
  simp only [h1, h2, h3, h4, h5, h6, ↓reduceIte] <;> omega

theorem pipe_temp_mod_le_baseline_required (nv : Nat) :
    effectiveRequiredPipe nv true ≤ effectiveRequiredPipe nv false := by
  simp only [effectiveRequiredPipe, ↓reduceIte, Bool.false_eq_true]
  exact Nat.min_le_left _ _

theorem pipe_temp_mod_cap_exact_hk500m (nv : Nat) :
    effectiveRequiredPipe nv true ≤ pipeTempModCapCents := by
  simp only [effectiveRequiredPipe, ↓reduceIte]
  exact Nat.min_le_right _ _

theorem pipe_post_window_steps_down_tier
    (inp : PipeInput)
    (hPast : pipeTempModEndDate.toKey < inp.evaluationDate.toKey) :
    (evalPipe inp).scheduleCoverageComplete = false ∧
      (evalPipe inp).verificationTier = .tier1OfficialVectors := by
  have hAfter : pipeTempModSchedule.afterEnd inp.evaluationDate = true := by
    unfold DatedSchedule.afterEnd pipeTempModSchedule
    exact decide_eq_true hPast
  have hCov : pipeTempModSchedule.inCoverage inp.evaluationDate = false := by
    simp only [DatedSchedule.inCoverage, hAfter, Bool.not_true, Bool.and_false]
  simp only [evalPipe, stepDownIfPast, hCov, Bool.false_eq_true, ↓reduceIte, and_self]

theorem despac_extension_requires_both_approvals (req : Nat) (shOk exOk : Bool) :
    effectiveExtMonths req shOk exOk = req ∨ effectiveExtMonths req shOk exOk = 0 := by
  unfold effectiveExtMonths
  cases shOk <;> cases exOk <;> simp

theorem despac_return_funds_iff_suspension (inp : DeadlinesInput) :
    (evalDeadlines inp).returnOfFundsRequired = (evalDeadlines inp).tradingSuspensionTriggered := by
  rfl

theorem add_months_clamped_preserves_calendar_validity
    (d : YMD) (months : Nat) :
    1 ≤ (addMonthsClamped d months).month ∧
      (addMonthsClamped d months).month ≤ 12 ∧
      (addMonthsClamped d months).day ≤ daysInMonth (addMonthsClamped d months).year (addMonthsClamped d months).month := by
  dsimp only [addMonthsClamped]
  refine ⟨?_, ?_, Nat.min_le_right _ _⟩
  · omega
  · omega

/-! ## JSON Encoding & CLI -/

private def baseFields (mode : String) (evalDate : YMD) : List (String × String) :=
  [ ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
    ("mode", jStr mode),
    ("evaluation_date", jStr evalDate.toISO),
    ("module_ref", jStr moduleRef),
    ("rule_ref", jStr ruleRef),
    ("ch18b_effective_date", jStr ch18bEffectiveDate.toISO),
    ("lean_theorems", jArr (theoremNames.map jStr)) ]

private def spacIpoJson (inp : SpacIpoInput) (r : SpacIpoResult) : String :=
  jObj (baseFields "spac_ipo" inp.evaluationDate ++
    [ ("ipo_gross_proceeds_cents", jNat inp.ipoGrossProceedsCents),
      ("share_issue_price_cents", jNat inp.shareIssuePriceCents),
      ("escrow_funded_cents", jNat inp.escrowFundedCents),
      ("professional_investors_count", jNat inp.professionalInvestorsCount),
      ("institutional_pi_count", jNat inp.institutionalPiCount),
      ("institutional_pi_holding_bps", jNat inp.institutionalPiHoldingBps),
      ("total_shares_at_listing", jNat inp.totalSharesAtListing),
      ("promoter_shares_issued", jNat inp.promoterSharesIssued),
      ("earn_out_shares_max", jNat inp.earnOutSharesMax),
      ("total_warrant_underlying_shares", jNat inp.totalWarrantUnderlyingShares),
      ("promoter_warrant_issue_price_cents", jNat inp.promoterWarrantIssuePriceCents),
      ("promoter_shares_bps_floor", jNat r.promoterSharesBpsFloor),
      ("promoter_combined_bps_floor", jNat r.promoterCombinedBpsFloor),
      ("warrant_dilution_bps_floor", jNat r.warrantDilutionBpsFloor),
      ("meets_min_ipo_proceeds", jBool r.meetsMinIpoProceeds),
      ("meets_min_share_price", jBool r.meetsMinSharePrice),
      ("meets_escrow_100pct", jBool r.meetsEscrow100pct),
      ("meets_open_market_pi", jBool r.meetsOpenMarketPi),
      ("within_promoter_share_cap_20pct", jBool r.withinPromoterShareCap20pct),
      ("within_promoter_combined_cap_30pct", jBool r.withinPromoterCombinedCap30pct),
      ("within_warrant_dilution_cap_50pct", jBool r.withinWarrantDilutionCap50pct),
      ("meets_promoter_warrant_min_price_10pct", jBool r.meetsPromoterWarrantMinPrice10pct),
      ("mode_compliant", jBool r.modeCompliant) ])

private def deadlinesJson (inp : DeadlinesInput) (r : DeadlinesResult) : String :=
  jObj (baseFields "de_spac_deadlines" inp.evaluationDate ++
    [ ("listing_date", jStr inp.listingDate.toISO),
      ("announcement_date", jOptISO inp.announcementDate),
      ("completion_date", jOptISO inp.completionDate),
      ("announcement_extension_months", jNat inp.announcementExtensionMonths),
      ("completion_extension_months", jNat inp.completionExtensionMonths),
      ("extension_shareholder_approved", jBool inp.extensionShareholderApproved),
      ("extension_exchange_approved", jBool inp.extensionExchangeApproved),
      ("extension_approved", jBool r.extensionApproved),
      ("effective_announcement_extension_months", jNat r.effectiveAnnouncementExtensionMonths),
      ("effective_completion_extension_months", jNat r.effectiveCompletionExtensionMonths),
      ("base_announcement_deadline", jStr r.baseAnnouncementDeadline.toISO),
      ("effective_announcement_deadline", jStr r.effectiveAnnouncementDeadline.toISO),
      ("base_completion_deadline", jStr r.baseCompletionDeadline.toISO),
      ("effective_completion_deadline", jStr r.effectiveCompletionDeadline.toISO),
      ("announcement_met", jBool r.announcementMet),
      ("completion_met", jBool r.completionMet),
      ("announcement_breached", jBool r.announcementBreached),
      ("completion_breached", jBool r.completionBreached),
      ("trading_suspension_triggered", jBool r.tradingSuspensionTriggered),
      ("return_of_funds_required", jBool r.returnOfFundsRequired),
      ("return_of_funds_within_months", jNat r.returnOfFundsWithinMonths),
      ("deadline_status", jStr r.deadlineStatus),
      ("mode_compliant", jBool r.modeCompliant) ])

private def pipeJson (inp : PipeInput) (r : PipeResult) : String :=
  jObj (
    [ ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("mode", jStr "de_spac_pipe"),
      ("evaluation_date", jStr inp.evaluationDate.toISO),
      ("module_ref", jStr moduleRef),
      ("rule_ref", jStr ruleRef),
      ("ch18b_effective_date", jStr ch18bEffectiveDate.toISO),
      ("lean_theorems", jArr (theoremNames.map jStr)),
      ("pipe_regime", jStr r.pipeRegime),
      ("temp_mod_start_date", jStr pipeTempModStartDate.toISO),
      ("temp_mod_end_date", jStr pipeTempModEndDate.toISO),
      ("temp_mod_active", jBool r.tempModActive),
      ("temp_mod_cap_cents", jNat pipeTempModCapCents),
      ("temp_mod_cap_binding", jBool r.tempModCapBinding),
      ("ipo_gross_proceeds_cents", jNat inp.ipoGrossProceedsCents),
      ("target_fair_market_value_cents", jNat inp.targetFairMarketValueCents),
      ("target_negotiated_value_cents", jNat inp.targetNegotiatedValueCents),
      ("negotiated_value_tier", jStr r.negotiatedValueTier),
      ("required_pipe_bps", jNat r.requiredPipeBps),
      ("pct_required_pipe_cents", jNat r.pctRequiredPipeCents),
      ("effective_required_pipe_cents", jNat r.effectiveRequiredPipeCents),
      ("independent_pipe_cents", jNat inp.independentPipeCents),
      ("sophisticated_pipe_cents", jNat inp.sophisticatedPipeCents),
      ("sophisticated_investors_count", jNat inp.sophisticatedInvestorsCount),
      ("sophisticated_min_aum_hkd_cents", jNat sophMinAumHkdCents),
      ("meets_target_fmv_80pct", jBool r.meetsTargetFmv80pct),
      ("meets_independent_pipe_min", jBool r.meetsIndependentPipeMin),
      ("meets_sophisticated_share_50pct", jBool r.meetsSophisticatedShare50pct),
      ("meets_sophisticated_count_3", jBool r.meetsSophisticatedCount3),
      ("mode_compliant", jBool r.modeCompliant),
      ("schedule_covered_until", jStr pipeTempModEndDate.toISO),
      ("schedule_coverage_complete", jBool r.scheduleCoverageComplete) ]
  )

private def errJson (msg : String) : String :=
  jObj [("ok", jBool false), ("error", jStr msg)]

private def runCli (args : List String) : IO UInt32 := do
  match args with
  | "spac_ipo" :: evalS :: procS :: priceS :: escrowS :: piS :: instPiS :: instBpsS ::
    totShS :: promShS :: earnS :: warrS :: pwPriceS :: [] =>
    match parseISOStrict evalS, parseStrictNat procS, parseStrictNat priceS, parseStrictNat escrowS,
          parseStrictNat piS, parseStrictNat instPiS, parseStrictNat instBpsS, parseStrictNat totShS,
          parseStrictNat promShS, parseStrictNat earnS, parseStrictNat warrS, parseStrictNat pwPriceS with
    | some ev, some pr, some px, some es, some pi, some ipi, some ibps, some tot,
      some prom, some earn, some warr, some pwp =>
      let inp : SpacIpoInput :=
        { evaluationDate := ev, ipoGrossProceedsCents := pr, shareIssuePriceCents := px,
          escrowFundedCents := es, professionalInvestorsCount := pi, institutionalPiCount := ipi,
          institutionalPiHoldingBps := ibps, totalSharesAtListing := tot,
          promoterSharesIssued := prom, earnOutSharesMax := earn,
          totalWarrantUnderlyingShares := warr, promoterWarrantIssuePriceCents := pwp }
      match inp.firstError with
      | some e => IO.println (errJson e); return 1
      | none => IO.println (spacIpoJson inp (evalSpacIpo inp)); return 0
    | _, _, _, _, _, _, _, _, _, _, _, _ =>
      IO.println (errJson "Invalid argument(s) for hkex-ch18b-spac spac_ipo."); return 1
  | "de_spac_deadlines" :: evalS :: listS :: annS :: compS :: annExtS :: compExtS ::
    shOkS :: exOkS :: [] =>
    match parseISOStrict evalS, parseISOStrict listS, parseOptISOStrict annS, parseOptISOStrict compS,
          parseStrictNat annExtS, parseStrictNat compExtS, parseBoolStrict shOkS, parseBoolStrict exOkS with
    | some ev, some ld, some ad, some cd, some ae, some ce, some shOk, some exOk =>
      let inp : DeadlinesInput :=
        { evaluationDate := ev, listingDate := ld, announcementDate := ad, completionDate := cd,
          announcementExtensionMonths := ae, completionExtensionMonths := ce,
          extensionShareholderApproved := shOk, extensionExchangeApproved := exOk }
      match inp.firstError with
      | some e => IO.println (errJson e); return 1
      | none => IO.println (deadlinesJson inp (evalDeadlines inp)); return 0
    | _, _, _, _, _, _, _, _ =>
      IO.println (errJson "Invalid argument(s) for hkex-ch18b-spac de_spac_deadlines."); return 1
  | "de_spac_pipe" :: evalS :: procS :: fmvS :: nvS :: pipeS :: sophS :: sophCntS :: [] =>
    match parseISOStrict evalS, parseStrictNat procS, parseStrictNat fmvS, parseStrictNat nvS,
          parseStrictNat pipeS, parseStrictNat sophS, parseStrictNat sophCntS with
    | some ev, some pr, some fmv, some nv, some pi, some sp, some sc =>
      let inp : PipeInput :=
        { evaluationDate := ev, ipoGrossProceedsCents := pr, targetFairMarketValueCents := fmv,
          targetNegotiatedValueCents := nv, independentPipeCents := pi,
          sophisticatedPipeCents := sp, sophisticatedInvestorsCount := sc }
      match inp.firstError with
      | some e => IO.println (errJson e); return 1
      | none => IO.println (pipeJson inp (evalPipe inp)); return 0
    | _, _, _, _, _, _, _ =>
      IO.println (errJson "Invalid argument(s) for hkex-ch18b-spac de_spac_pipe."); return 1
  | _ =>
    IO.println (errJson "Usage: hk-rules hkex-ch18b-spac <spac_ipo|de_spac_deadlines|de_spac_pipe> ...")
    return 1

def cliCommands : List (String × (List String → IO UInt32)) :=
  [ ("hkex-ch18b-spac", runCli) ]

end HKRules.Rules.HKEX.Ch18bSpacDeSpac
