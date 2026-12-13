/-
  HKRules.Rules.IRD.FundRoundTrip2026
  Inland Revenue Ordinance (Cap. 112) ss.20AX-20AY as amended on 9 December 2026
  (retroactive to Year of Assessment 2025/26):
  - General resident anti-round-tripping (`>= 30%` / `3000` bps or associate) with
    explicit excluded-person carve-outs for Hong Kong resident natural persons,
    exempt UFR funds/SPEs, and non-residents
  - Specific `>= 20%` (`2000` bps) or associate/controller anti-round-tripping on
    loan/private-credit profits for HK financial institutions, insurers, and moneylenders
  - Specific `>= 20%` (`2000` bps) or associate/controller anti-round-tripping on
    precious-metal profits for HK bullion acquisition/sale businesses
  - Single-taxation sleeve union rule guaranteeing zero double taxation when general
    and specific deeming provisions overlap
-/

import HKRules.Kernel.Money

namespace HKRules.Rules.IRD.FundRoundTrip2026

open HKRules.Kernel.Money

def generalS20axThresholdBps : Nat := 3000
def specificOverlayThresholdBps : Nat := 2000
def fullOwnershipBps : Nat := 10000

inductive InvestorCategory where
  | hkNaturalPerson
  | exemptFundOrSpe
  | nonResident
  | hkResidentCorpOrTrust
  deriving Repr, DecidableEq

structure RoundTrip2026Input where
  investorCategory : InvestorCategory
  beneficialInterestBps : Nat
  isAssociateOrController : Bool := false
  carriesOnHkFiInsurerOrMoneylenderBiz : Bool := false
  carriesOnHkBullionTradingBiz : Bool := false
  fundLoanProfitCents : Cents := 0
  fundPreciousMetalProfitCents : Cents := 0
  fundOtherSch16cProfitCents : Cents := 0
  deriving Repr, DecidableEq

structure RoundTrip2026Result where
  clampedBps : Nat
  excludedFromGeneralS20ax : Bool
  generalS20axTriggered : Bool
  specificLoanTriggered : Bool
  specificBullionTriggered : Bool
  deemedLoanProfitCents : Cents
  deemedBullionProfitCents : Cents
  deemedOtherProfitCents : Cents
  totalDeemedAssessableCents : Cents
  investorTotalShareCents : Cents
  investorExemptShareCents : Cents
  deriving Repr, DecidableEq

/-- Clamp basis points to `0..10000` so total evaluation functions stay bounded. -/
def clampBps (bps : Nat) : Nat :=
  if bps ≤ fullOwnershipBps then bps else fullOwnershipBps

/-- Excluded-person test under amended Cap. 112 s.20AX (carves out HK resident natural persons). -/
def isExcludedFromGeneralS20ax (cat : InvestorCategory) : Bool :=
  match cat with
  | .hkNaturalPerson => true
  | .exemptFundOrSpe => true
  | .nonResident => true
  | .hkResidentCorpOrTrust => false

/-- Resident taxable person subject to specific loan or bullion business overlays when applicable. -/
def isSubjectToSpecificOverlay (cat : InvestorCategory) : Bool :=
  match cat with
  | .hkNaturalPerson => true
  | .hkResidentCorpOrTrust => true
  | .exemptFundOrSpe => false
  | .nonResident => false

/-- Evaluate general s.20AX and specific 2026 loan/bullion anti-round-tripping attribution. -/
def evalFundRoundTrip2026 (inp : RoundTrip2026Input) : RoundTrip2026Result :=
  let bps := clampBps inp.beneficialInterestBps
  let exclGen := isExcludedFromGeneralS20ax inp.investorCategory
  let genTrig := (!exclGen) && (inp.isAssociateOrController || decide (bps ≥ generalS20axThresholdBps))
  let specSubject := isSubjectToSpecificOverlay inp.investorCategory
  let specThreshold := inp.isAssociateOrController || decide (bps ≥ specificOverlayThresholdBps)
  let loanTrig := specSubject && inp.carriesOnHkFiInsurerOrMoneylenderBiz && specThreshold
  let bullionTrig := specSubject && inp.carriesOnHkBullionTradingBiz && specThreshold
  let deemedLoan := if genTrig || loanTrig then (inp.fundLoanProfitCents * bps) / fullOwnershipBps else 0
  let deemedBullion := if genTrig || bullionTrig then (inp.fundPreciousMetalProfitCents * bps) / fullOwnershipBps else 0
  let deemedOther := if genTrig then (inp.fundOtherSch16cProfitCents * bps) / fullOwnershipBps else 0
  let totalDeemed := deemedLoan + deemedBullion + deemedOther
  let totalFundProfit := inp.fundLoanProfitCents + inp.fundPreciousMetalProfitCents + inp.fundOtherSch16cProfitCents
  let totalShare := (totalFundProfit * bps) / fullOwnershipBps
  let exemptShare := totalShare - totalDeemed
  {
    clampedBps := bps
    excludedFromGeneralS20ax := exclGen
    generalS20axTriggered := genTrig
    specificLoanTriggered := loanTrig
    specificBullionTriggered := bullionTrig
    deemedLoanProfitCents := deemedLoan
    deemedBullionProfitCents := deemedBullion
    deemedOtherProfitCents := deemedOther
    totalDeemedAssessableCents := totalDeemed
    investorTotalShareCents := totalShare
    investorExemptShareCents := exemptShare
  }

/-- Sum clamped beneficial ownership basis points across a list of fund investors. -/
def sumInvestorClampedBps : List RoundTrip2026Input → Nat
  | [] => 0
  | inv :: rest => clampBps inv.beneficialInterestBps + sumInvestorClampedBps rest

/-- Sum deemed assessable profits across a list of investors sharing fund sleeve profits `(L, M, O)`. -/
def sumPortfolioDeemedCents (loanCents metalCents otherCents : Cents) : List RoundTrip2026Input → Cents
  | [] => 0
  | inv :: rest =>
    (evalFundRoundTrip2026 {
      inv with
      fundLoanProfitCents := loanCents
      fundPreciousMetalProfitCents := metalCents
      fundOtherSch16cProfitCents := otherCents
    }).totalDeemedAssessableCents + sumPortfolioDeemedCents loanCents metalCents otherCents rest

private theorem add_div_le_div_add (a b d : Nat) (hd : 0 < d) :
    a / d + b / d ≤ (a + b) / d := by
  have h1 : d * (a / d + b / d) ≤ a + b := by
    rw [Nat.mul_add]
    have ha : d * (a / d) ≤ a := Nat.mul_div_le a d
    have hb : d * (b / d) ≤ b := Nat.mul_div_le b d
    exact Nat.add_le_add ha hb
  have h2 : (d * (a / d + b / d)) / d ≤ (a + b) / d := Nat.div_le_div_right h1
  rw [Nat.mul_div_right (a / d + b / d) hd] at h2
  exact h2

private theorem three_div_sum_le (a b c d : Nat) (hd : 0 < d) :
    a / d + b / d + c / d ≤ (a + b + c) / d := by
  have h12 : a / d + b / d ≤ (a + b) / d := add_div_le_div_add a b d hd
  have h123 : a / d + b / d + c / d ≤ (a + b) / d + c / d := Nat.add_le_add_right h12 (c / d)
  exact Nat.le_trans h123 (add_div_le_div_add (a + b) c d hd)

/--
  2026 s.20AX natural-person fund-of-one carve-out theorem:
  A Hong Kong resident natural person who does not carry on an HK FI/insurer/moneylender
  or HK bullion trading business incurs zero deemed assessable profit at any ownership
  percentage (including 100% single-investor funds-of-one and associate/controller status).
-/
theorem natural_person_fund_of_one_zero_general_deeming
    (inp : RoundTrip2026Input)
    (hCat : inp.investorCategory = .hkNaturalPerson)
    (hNoLoanBiz : inp.carriesOnHkFiInsurerOrMoneylenderBiz = false)
    (hNoBullionBiz : inp.carriesOnHkBullionTradingBiz = false) :
    let r := evalFundRoundTrip2026 inp
    r.excludedFromGeneralS20ax = true ∧
      r.generalS20axTriggered = false ∧
      r.totalDeemedAssessableCents = 0 := by
  unfold evalFundRoundTrip2026 isExcludedFromGeneralS20ax
  rw [hCat, hNoLoanBiz, hNoBullionBiz]
  simp

/--
  20% specific loan anti-round-tripping sleeve isolation theorem:
  When general 30% s.20AX is not triggered and the investor does not carry on an HK bullion
  business, triggering the specific 20% loan rule leaves non-loan Schedule 16C sleeves
  (`deemedOtherProfitCents` and `deemedBullionProfitCents`) strictly at zero.
-/
theorem specific_loan_20pct_isolates_non_loan_sleeves
    (inp : RoundTrip2026Input)
    (hNoGen : (evalFundRoundTrip2026 inp).generalS20axTriggered = false)
    (hNoBullionBiz : inp.carriesOnHkBullionTradingBiz = false) :
    let r := evalFundRoundTrip2026 inp
    r.deemedOtherProfitCents = 0 ∧ r.deemedBullionProfitCents = 0 := by
  have hGen :
      ((!isExcludedFromGeneralS20ax inp.investorCategory) &&
        (inp.isAssociateOrController || decide (clampBps inp.beneficialInterestBps ≥ generalS20axThresholdBps))) = false := by
    simpa [evalFundRoundTrip2026] using hNoGen
  unfold evalFundRoundTrip2026
  dsimp
  simp [hGen, hNoBullionBiz]

/--
  Single-investor no-double-taxation theorem:
  Even when general s.20AX and specific loan/bullion overlays simultaneously trigger,
  an investor's total deemed assessable profit never exceeds their proportionate share
  `((L + M + O) * clampedBps) / 10000` of the fund's profits.
-/
theorem roundtrip_investor_deemed_le_share (inp : RoundTrip2026Input) :
    let r := evalFundRoundTrip2026 inp
    r.totalDeemedAssessableCents ≤ r.investorTotalShareCents ∧
      r.totalDeemedAssessableCents + r.investorExemptShareCents = r.investorTotalShareCents := by
  unfold evalFundRoundTrip2026 Cents
  dsimp
  have hd : 0 < fullOwnershipBps := by unfold fullOwnershipBps; decide
  let bps := clampBps inp.beneficialInterestBps
  let lShare := (inp.fundLoanProfitCents * bps) / fullOwnershipBps
  let mShare := (inp.fundPreciousMetalProfitCents * bps) / fullOwnershipBps
  let oShare := (inp.fundOtherSch16cProfitCents * bps) / fullOwnershipBps
  have hL :
      (if ((!isExcludedFromGeneralS20ax inp.investorCategory &&
            (inp.isAssociateOrController || decide (bps ≥ generalS20axThresholdBps))) ||
          (isSubjectToSpecificOverlay inp.investorCategory &&
            inp.carriesOnHkFiInsurerOrMoneylenderBiz &&
            (inp.isAssociateOrController || decide (bps ≥ specificOverlayThresholdBps))))
        then lShare else 0) ≤ lShare := by
    split
    · exact Nat.le_refl _
    · exact Nat.zero_le _
  have hM :
      (if ((!isExcludedFromGeneralS20ax inp.investorCategory &&
            (inp.isAssociateOrController || decide (bps ≥ generalS20axThresholdBps))) ||
          (isSubjectToSpecificOverlay inp.investorCategory &&
            inp.carriesOnHkBullionTradingBiz &&
            (inp.isAssociateOrController || decide (bps ≥ specificOverlayThresholdBps))))
        then mShare else 0) ≤ mShare := by
    split
    · exact Nat.le_refl _
    · exact Nat.zero_le _
  have hO :
      (if (!isExcludedFromGeneralS20ax inp.investorCategory &&
            (inp.isAssociateOrController || decide (bps ≥ generalS20axThresholdBps)))
        then oShare else 0) ≤ oShare := by
    split
    · exact Nat.le_refl _
    · exact Nat.zero_le _
  have hSum3 : lShare + mShare + oShare ≤
      ((inp.fundLoanProfitCents + inp.fundPreciousMetalProfitCents + inp.fundOtherSch16cProfitCents) * bps) /
        fullOwnershipBps := by
    have hThree := three_div_sum_le
      (inp.fundLoanProfitCents * bps)
      (inp.fundPreciousMetalProfitCents * bps)
      (inp.fundOtherSch16cProfitCents * bps)
      fullOwnershipBps
      hd
    have hMul :
        inp.fundLoanProfitCents * bps + inp.fundPreciousMetalProfitCents * bps + inp.fundOtherSch16cProfitCents * bps =
          (inp.fundLoanProfitCents + inp.fundPreciousMetalProfitCents + inp.fundOtherSch16cProfitCents) * bps := by
      rw [Nat.add_mul, Nat.add_mul]
    rw [hMul] at hThree
    exact hThree
  have hBound :
      (if ((!isExcludedFromGeneralS20ax inp.investorCategory &&
            (inp.isAssociateOrController || decide (bps ≥ generalS20axThresholdBps))) ||
          (isSubjectToSpecificOverlay inp.investorCategory &&
            inp.carriesOnHkFiInsurerOrMoneylenderBiz &&
            (inp.isAssociateOrController || decide (bps ≥ specificOverlayThresholdBps))))
        then lShare else 0) +
      (if ((!isExcludedFromGeneralS20ax inp.investorCategory &&
            (inp.isAssociateOrController || decide (bps ≥ generalS20axThresholdBps))) ||
          (isSubjectToSpecificOverlay inp.investorCategory &&
            inp.carriesOnHkBullionTradingBiz &&
            (inp.isAssociateOrController || decide (bps ≥ specificOverlayThresholdBps))))
        then mShare else 0) +
      (if (!isExcludedFromGeneralS20ax inp.investorCategory &&
            (inp.isAssociateOrController || decide (bps ≥ generalS20axThresholdBps)))
        then oShare else 0) ≤
      ((inp.fundLoanProfitCents + inp.fundPreciousMetalProfitCents + inp.fundOtherSch16cProfitCents) * bps) /
        fullOwnershipBps :=
    Nat.le_trans (Nat.add_le_add (Nat.add_le_add hL hM) hO) hSum3
  exact ⟨hBound, Nat.add_sub_of_le hBound⟩

private theorem sumPortfolio_le_sumBps_share
    (L M O : Cents) (investors : List RoundTrip2026Input) :
    sumPortfolioDeemedCents L M O investors ≤
      ((L + M + O) * sumInvestorClampedBps investors) / fullOwnershipBps := by
  induction investors with
  | nil =>
    simp [sumPortfolioDeemedCents, sumInvestorClampedBps]
  | cons inv rest ih =>
    unfold sumPortfolioDeemedCents sumInvestorClampedBps
    have hHead := (roundtrip_investor_deemed_le_share {
      inv with
      fundLoanProfitCents := L
      fundPreciousMetalProfitCents := M
      fundOtherSch16cProfitCents := O
    }).1
    dsimp [evalFundRoundTrip2026] at hHead
    have hAdd := Nat.add_le_add hHead ih
    have hd : 0 < fullOwnershipBps := by unfold fullOwnershipBps; decide
    have hDiv := add_div_le_div_add
      ((L + M + O) * clampBps inv.beneficialInterestBps)
      ((L + M + O) * sumInvestorClampedBps rest)
      fullOwnershipBps
      hd
    rw [← Nat.mul_add] at hDiv
    exact Nat.le_trans hAdd hDiv

/--
  Portfolio-wide single-taxation upper bound theorem:
  For every single investor and across any portfolio of investors whose combined beneficial
  ownership does not exceed `100%` (`10000` bps), aggregate deemed round-tripping profits
  never exceed `100%` of the fund's total profits `L + M + O`.
-/
theorem roundtrip_single_taxation_upper_bound
    (L M O : Cents) (investors : List RoundTrip2026Input)
    (hBps : sumInvestorClampedBps investors ≤ fullOwnershipBps) :
    sumPortfolioDeemedCents L M O investors ≤ L + M + O := by
  have h1 := sumPortfolio_le_sumBps_share L M O investors
  have hMul : (L + M + O) * sumInvestorClampedBps investors ≤ (L + M + O) * fullOwnershipBps :=
    Nat.mul_le_mul_left (L + M + O) hBps
  have h2 : ((L + M + O) * sumInvestorClampedBps investors) / fullOwnershipBps ≤
      ((L + M + O) * fullOwnershipBps) / fullOwnershipBps :=
    Nat.div_le_div_right hMul
  have hd : 0 < fullOwnershipBps := by unfold fullOwnershipBps; decide
  rw [Nat.mul_div_left (L + M + O) hd] at h2
  exact Nat.le_trans h1 h2

end HKRules.Rules.IRD.FundRoundTrip2026
