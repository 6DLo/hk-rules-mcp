/-
  HKRules.Rules.Cap57.SeveranceLsp
  Employment Ordinance (Cap. 57 ss.31B, 31G, 31R, 31V & Schedule 11) and
  Employment and Retirement Schemes Legislation (Offsetting Arrangement) (Amendment) Ordinance 2022:
  Severance Payment (SP) & Long Service Payment (LSP) two-tranche 1 May 2025 transition evaluator,
  HK$22,500 monthly wage cap (2/3 statutory formula), HK$390,000 aggregate ceiling (excess deducted
  from post-transition portion first), and ERMC pre-transition offset isolation vs ERVC offset.
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap57.SeveranceLsp

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover

/-- Statutory 1 May 2025 MPF-offset abolition transition date (`2025-05-01`). -/
def spLspTransitionDate : YMD :=
  { year := 2025, month := 5, day := 1 }

/-- Monotone YYYYMMDD date key for 1 May 2025 (`20250501`). -/
def spLspTransitionDateKey : Nat :=
  20250501

/-- Statutory Cap. 57 s.31G / s.31V monthly wage cap (`HK$22,500 = 2,250,000` cents). -/
def spLspMonthlyWageCapCents : Cents :=
  2250000

/-- Statutory Cap. 57 Schedule 11 aggregate SP/LSP maximum (`HK$390,000 = 39,000,000` cents). -/
def spLspMaxTotalCents : Cents :=
  39000000

/-- Standard non-leap service-year day denominator (`365`). -/
def spLspDaysPerYear : Nat :=
  365

/-- Leap service-year day denominator (`366`). -/
def spLspLeapDaysPerYear : Nat :=
  366

/-- Statutory payment category under Cap. 57 Part VA (`sp`, 2-year qualifying) or Part VB (`lsp`, 5-year qualifying). -/
inductive PaymentType where
  | sp
  | lsp
  deriving Repr, DecidableEq

def PaymentType.toSlug : PaymentType → String
  | .sp => "sp"
  | .lsp => "lsp"

def PaymentType.requiredYears : PaymentType → Nat
  | .sp => 2
  | .lsp => 5

def parsePaymentType (s : String) : Option PaymentType :=
  match s.trimAscii.toString with
  | "sp" => some .sp
  | "lsp" => some .lsp
  | _ => none

/-- Add `yearsToAdd` calendar years to `start`, clamping `Feb 29` to `Feb 28` in non-leap target years. -/
def anniversaryDate (start : YMD) (yearsToAdd : Nat) : YMD :=
  let targetYear := start.year + yearsToAdd
  if start.month == 2 && start.day == 29 && !isLeapYear targetYear then
    { year := targetYear, month := 2, day := 28 }
  else
    { year := targetYear, month := start.month, day := start.day }

/-- Clamp an anniversary day-count difference to `{365, 366}`, defaulting to `365`. -/
def clampYearDenom (rawDenom : Nat) : Nat :=
  if rawDenom == spLspDaysPerYear || rawDenom == spLspLeapDaysPerYear then
    rawDenom
  else
    spLspDaysPerYear

/--
  Split half-open interval `[start, endExclusive)` into
  `(completeYears, remainingDays, incompleteYearDenom)` where `incompleteYearDenom ∈ {365, 366}`.
-/
def splitServiceYearsDays (start endExclusive : YMD) : Nat × Nat × Nat :=
  let startDay := toDayNum start
  let endDay := toDayNum endExclusive
  if endDay ≤ startDay then
    (0, 0, spLspDaysPerYear)
  else
    let initYears := endExclusive.year - start.year
    let initAnniv := anniversaryDate start initYears
    let years := if toDayNum initAnniv > endDay then initYears - 1 else initYears
    let anniv := anniversaryDate start years
    let remDays := endDay - toDayNum anniv
    let nextAnniv := anniversaryDate start (years + 1)
    let denom := clampYearDenom (toDayNum nextAnniv - toDayNum anniv)
    (years, remDays, denom)

/--
  Day denominator of an incomplete service year given as explicit days. Counting `days` back from
  `endExclusive` gives the start of that service year; the denominator is its full length, the same
  rule `splitServiceYearsDays` applies to a commencement date.
-/
def incompleteYearDenom (endExclusive : YMD) (days : Nat) : Nat :=
  if days == 0 then
    spLspDaysPerYear
  else
    let yearStart := fromDayNum (toDayNum endExclusive - days)
    clampYearDenom (toDayNum (anniversaryDate yearStart 1) - toDayNum yearStart)

/--
  Evaluate whether explicit `(preY, preD, postY, postD)` service meets the `reqYears`
  continuous-contract qualifying threshold under Cap. 57 s.31B (2y SP) or s.31R (5y LSP).
  For straddling service across 1 May 2025, reconstruct the contiguous calendar span anchored
  at `2025-05-01` so differing pre/post leap-year denominators (`365` vs `366`) do not
  undercount exact calendar-year anniversaries (e.g. `2022-05-02..2027-05-01`).
-/
def explicitQualifyingServiceMet
    (termKey preY preD preDenom postY postD postDenom reqYears : Nat) : Bool :=
  if preY + postY ≥ reqYears then
    true
  else if
      termKey ≥ spLspTransitionDateKey &&
      (preY > 0 || preD > 0) &&
      (postY > 0 || postD > 0) &&
      preD ≤ spLspDaysPerYear &&
      postD ≤ spLspDaysPerYear then
    let preAnchor := fromDayNum (toDayNum spLspTransitionDate - preD)
    let preStart : YMD := {
      year := preAnchor.year - preY
      month := preAnchor.month
      day := preAnchor.day
    }
    let postEndExcl := addDays (anniversaryDate spLspTransitionDate postY) postD
    decide ((splitServiceYearsDays preStart postEndExcl).1 ≥ reqYears)
  else
    decide
      (((preY * preDenom + preD) * postDenom + (postY * postDenom + postD) * preDenom) ≥
        (reqYears * preDenom * postDenom))

/--
  Evaluate a single tranche's SP/LSP entitlement in exact integer cents using the statutory
  monthly-rated `2/3` formula (`min(wage, HK$22,500) * (2/3) * (years + days / denom)`)
  with half-up cent rounding:
  `((cappedWage * 2 * (years * denom + days) * 2 + 3 * denom) / (6 * denom))`.
-/
def trancheSpLspCents (monthlyWageCents : Cents) (years days : Nat)
    (denom : Nat := spLspDaysPerYear) : Cents :=
  let cappedWage := min monthlyWageCents spLspMonthlyWageCapCents
  (cappedWage * 2 * (years * denom + days) * 2 + 3 * denom) / (6 * denom)

private def insertCommasRev : List Char → List Char
  | d0 :: d1 :: d2 :: rest@(_ :: _) => d0 :: d1 :: d2 :: ',' :: insertCommasRev rest
  | ds => ds

/-- Format a natural number with thousands separators (e.g. `12500` → `"12,500"`). -/
def formatNatWithCommas (n : Nat) : String :=
  String.ofList ((insertCommasRev (toString n).toList.reverse).reverse)

/-- Format cents as `HK$X,XXX` (when whole dollars) or `HK$X,XXX.YY` (matching Python `stale_weight_warning`). -/
def formatHKDWithCommas (c : Cents) : String :=
  let dollars := c / 100
  let rem := c % 100
  let dStr := formatNatWithCommas dollars
  if rem == 0 then
    s!"HK${dStr}"
  else if rem < 10 then
    s!"HK${dStr}.0{rem}"
  else
    s!"HK${dStr}.{rem}"

/-- Input bundle for Cap. 57 SP/LSP two-tranche & MPF-offset abolition evaluation. -/
structure SeveranceLspInput where
  paymentType : PaymentType := .sp
  terminationDate : YMD
  commencementDate : Option YMD := none
  preTransitionMonthlyWageCents : Option Cents := none
  terminationMonthlyWageCents : Cents
  preTransitionYears : Option Nat := none
  preTransitionDays : Option Nat := none
  postTransitionYears : Option Nat := none
  postTransitionDays : Option Nat := none
  employerMandatoryMpfCents : Cents := 0
  employerVoluntaryMpfOrGratuityCents : Cents := 0
  deriving Repr, DecidableEq

/-- Output receipt for Cap. 57 SP/LSP two-tranche & MPF-offset abolition evaluation. -/
structure SeveranceLspResult where
  regimeApplied : String
  paymentType : PaymentType
  terminationDate : YMD
  commencementDate : Option YMD
  preTransitionYears : Nat
  preTransitionDays : Nat
  postTransitionYears : Nat
  postTransitionDays : Nat
  rawPreTransitionCents : Cents
  rawPostTransitionCents : Cents
  preTransitionCents : Cents
  postTransitionCents : Cents
  totalSpLspCents : Cents
  totalSpLspHkd : String
  cap390kApplied : Bool
  qualifyingServiceMet : Bool
  ermcOffsetCents : Cents
  ervcOffsetCents : Cents
  totalOffsetCents : Cents
  netEmployerCashPayableCents : Cents
  netEmployerCashPayableHkd : String
  ermcRetainedByEmployeeCents : Cents
  qualifyingServiceNote : Option String
  staleWeightWarning : Option String
  deriving Repr, DecidableEq

/-- Internal resolved service split `(preY, preD, preDenom, postY, postD, postDenom, qualifyingMet)`. -/
structure ResolvedServiceSplit where
  preYears : Nat
  preDays : Nat
  preDenom : Nat
  postYears : Nat
  postDays : Nat
  postDenom : Nat
  qualifyingServiceMet : Bool
  deriving Repr, DecidableEq

/-- Resolve pre- and post-transition years, days, leap denominators, and qualifying-service status. -/
def resolveServiceSplit (inp : SeveranceLspInput) : ResolvedServiceSplit :=
  let termDt := inp.terminationDate
  let termKey := termDt.toKey
  let termEndExcl := addDays termDt 1
  let reqYears := inp.paymentType.requiredYears
  let noExplicitService :=
    inp.preTransitionYears.isNone &&
      inp.preTransitionDays.isNone &&
      inp.postTransitionYears.isNone &&
      inp.postTransitionDays.isNone
  match inp.commencementDate, noExplicitService with
  | some commDt, true =>
    let commKey := commDt.toKey
    let preTriple :=
      if termKey < spLspTransitionDateKey then
        splitServiceYearsDays commDt termEndExcl
      else if commKey ≥ spLspTransitionDateKey then
        (0, 0, spLspDaysPerYear)
      else
        splitServiceYearsDays commDt spLspTransitionDate
    let postTriple :=
      if termKey < spLspTransitionDateKey then
        (0, 0, spLspDaysPerYear)
      else if commKey ≥ spLspTransitionDateKey then
        splitServiceYearsDays commDt termEndExcl
      else
        splitServiceYearsDays spLspTransitionDate termEndExcl
    let totalTriple := splitServiceYearsDays commDt termEndExcl
    {
      preYears := preTriple.1
      preDays := preTriple.2.1
      preDenom := preTriple.2.2
      postYears := postTriple.1
      postDays := postTriple.2.1
      postDenom := postTriple.2.2
      qualifyingServiceMet := decide (totalTriple.1 ≥ reqYears)
    }
  | _, _ =>
    let preY := inp.preTransitionYears.getD 0
    let preD := inp.preTransitionDays.getD 0
    let postY := inp.postTransitionYears.getD 0
    let postD := inp.postTransitionDays.getD 0
    let preDenom :=
      incompleteYearDenom
        (if termKey ≥ spLspTransitionDateKey then spLspTransitionDate else termEndExcl) preD
    let postDenom :=
      if postD == 0 then
        spLspDaysPerYear
      else if preY > 0 || preD > 0 then
        let postAnniv := anniversaryDate spLspTransitionDate postY
        let postNextAnniv := anniversaryDate spLspTransitionDate (postY + 1)
        clampYearDenom (toDayNum postNextAnniv - toDayNum postAnniv)
      else
        incompleteYearDenom termEndExcl postD
    let qualMet :=
      explicitQualifyingServiceMet termKey preY preD preDenom postY postD postDenom reqYears
    {
      preYears := preY
      preDays := preD
      preDenom := preDenom
      postYears := postY
      postDays := postD
      postDenom := postDenom
      qualifyingServiceMet := qualMet
    }

/-- Validate domain constraints matching Python `eval_severance_lsp`. -/
def validateSeveranceLspInput (inp : SeveranceLspInput) : Except String Unit := do
  let termKey := inp.terminationDate.toKey
  match inp.commencementDate with
  | some commDt =>
    if commDt.toKey > termKey then
      .error "commencement_date cannot be after termination_date."
    else
      .ok ()
  | none => .ok ()
  let split := resolveServiceSplit inp
  if split.preDays > spLspDaysPerYear || split.postDays > spLspDaysPerYear then
    .error "Incomplete-year pro-rata days must be in 0..365."
  else if termKey < spLspTransitionDateKey && (split.postYears > 0 || split.postDays > 0) then
    .error "post_transition service must be 0 when termination_date < 2025-05-01."
  else
    match inp.commencementDate with
    | some commDt =>
      if commDt.toKey ≥ spLspTransitionDateKey && (split.preYears > 0 || split.preDays > 0) then
        .error "pre_transition service must be 0 when commencement_date >= 2025-05-01."
      else
        .ok ()
    | none => .ok ()
  if termKey < spLspTransitionDateKey then
    match inp.preTransitionMonthlyWageCents with
    | some preWage =>
      if preWage != inp.terminationMonthlyWageCents then
        .error "pre_transition_monthly_wage_cents cannot differ from termination_monthly_wage_cents when termination_date < 2025-05-01."
      else
        .ok ()
    | none => .ok ()
  else if split.preYears == 0 && split.preDays == 0 then
    .ok ()
  else
    match inp.preTransitionMonthlyWageCents with
    | some _ => .ok ()
    | none =>
      .error "pre_transition_monthly_wage_cents is required for pre-2025-05-01 service when termination_date >= 2025-05-01."

def preMay2025RegimeStr : String :=
  "Cap. 57 SP/LSP Pre-1 May 2025 Full MPF-Offset Regime (termination < 2025-05-01; monthly-rated 2/3 formula)"

def postMay2025SingleTrancheRegimeStr : String :=
  "Cap. 57 SP/LSP Post-1 May 2025 MPF-Offset Abolition (post-transition tranche only; 0 ERMC offset; monthly-rated 2/3 formula)"

def postMay2025StraddleRegimeStr : String :=
  "Cap. 57 SP/LSP Post-1 May 2025 MPF-Offset Abolition (two-tranche straddle; HK$390,000 excess deducted from post-transition; monthly-rated 2/3 formula)"

def spQualifyingNoteStr : String :=
  "Cap. 57 s.31B requires at least 24 months (2 years) of continuous-contract service to qualify for Severance Payment; statutory formula amounts above are shown for reference."

def lspQualifyingNoteStr : String :=
  "Cap. 57 s.31R requires at least 5 years of continuous-contract service to qualify for Long Service Payment; statutory formula amounts above are shown for reference."

/-- Compute raw pre-transition tranche SP/LSP cents. -/
def evalRawPreTransitionCents (inp : SeveranceLspInput) (split : ResolvedServiceSplit) : Cents :=
  if inp.terminationDate.toKey < spLspTransitionDateKey then
    trancheSpLspCents inp.terminationMonthlyWageCents split.preYears split.preDays split.preDenom
  else if split.preYears == 0 && split.preDays == 0 then
    0
  else
    let preWage := inp.preTransitionMonthlyWageCents.getD inp.terminationMonthlyWageCents
    trancheSpLspCents preWage split.preYears split.preDays split.preDenom

/-- Compute raw post-transition tranche SP/LSP cents. -/
def evalRawPostTransitionCents (inp : SeveranceLspInput) (split : ResolvedServiceSplit) : Cents :=
  if inp.terminationDate.toKey < spLspTransitionDateKey then
    0
  else
    trancheSpLspCents inp.terminationMonthlyWageCents split.postYears split.postDays split.postDenom

/-- Select regime description string for the evaluated termination date and service split. -/
def evalRegimeAppliedStr (inp : SeveranceLspInput) (split : ResolvedServiceSplit) : String :=
  if inp.terminationDate.toKey < spLspTransitionDateKey then
    preMay2025RegimeStr
  else if split.preYears == 0 && split.preDays == 0 then
    postMay2025SingleTrancheRegimeStr
  else
    postMay2025StraddleRegimeStr

/-- Pure total evaluator for Cap. 57 SP/LSP two-tranche calculation and MPF-offset abolition. -/
def evalSeveranceLsp (inp : SeveranceLspInput) : SeveranceLspResult :=
  let split := resolveServiceSplit inp
  let rawPreCents := evalRawPreTransitionCents inp split
  let rawPostCents := evalRawPostTransitionCents inp split
  let regime := evalRegimeAppliedStr inp split
  let cap390kApplied := decide (rawPreCents + rawPostCents > spLspMaxTotalCents)
  let preCappedCents := min rawPreCents spLspMaxTotalCents
  let postCappedCents := min rawPostCents (spLspMaxTotalCents - preCappedCents)
  let totalSpLspCents := preCappedCents + postCappedCents
  let ermcOffsetCents := min preCappedCents inp.employerMandatoryMpfCents
  let ervcOffsetCents :=
    min (totalSpLspCents - ermcOffsetCents) inp.employerVoluntaryMpfOrGratuityCents
  let totalOffsetCents := ermcOffsetCents + ervcOffsetCents
  let netEmployerCashPayableCents := totalSpLspCents - totalOffsetCents
  let ermcRetainedByEmployeeCents := inp.employerMandatoryMpfCents - ermcOffsetCents
  let qualNote :=
    if split.qualifyingServiceMet then
      none
    else
      match inp.paymentType with
      | .sp => some spQualifyingNoteStr
      | .lsp => some lspQualifyingNoteStr
  let warning :=
    if decide (postCappedCents > 0) && decide (inp.employerMandatoryMpfCents > ermcOffsetCents) then
      let wronglyOffsetCents := min postCappedCents (inp.employerMandatoryMpfCents - ermcOffsetCents)
      let wHkd := formatHKDWithCommas wronglyOffsetCents
      some
        ("1 May 2025 MPF-offset abolition prohibits offsetting post-transition SP/LSP with ERMC: " ++
          wHkd ++
          " of employer mandatory MPF contributions would have been wrongly offset under pre-2025-05-01 rules and must instead be retained in the employee's MPF account.")
    else
      none
  {
    regimeApplied := regime
    paymentType := inp.paymentType
    terminationDate := inp.terminationDate
    commencementDate := inp.commencementDate
    preTransitionYears := split.preYears
    preTransitionDays := split.preDays
    postTransitionYears := split.postYears
    postTransitionDays := split.postDays
    rawPreTransitionCents := rawPreCents
    rawPostTransitionCents := rawPostCents
    preTransitionCents := preCappedCents
    postTransitionCents := postCappedCents
    totalSpLspCents := totalSpLspCents
    totalSpLspHkd := formatHKD totalSpLspCents
    cap390kApplied := cap390kApplied
    qualifyingServiceMet := split.qualifyingServiceMet
    ermcOffsetCents := ermcOffsetCents
    ervcOffsetCents := ervcOffsetCents
    totalOffsetCents := totalOffsetCents
    netEmployerCashPayableCents := netEmployerCashPayableCents
    netEmployerCashPayableHkd := formatHKD netEmployerCashPayableCents
    ermcRetainedByEmployeeCents := ermcRetainedByEmployeeCents
    qualifyingServiceNote := qualNote
    staleWeightWarning := warning
  }

/-! ## Private Helper Lemmas -/

private theorem two_tranche_cap_identities (rawPre rawPost cap : Nat) :
    let pre := min rawPre cap
    let post := min rawPost (cap - pre)
    pre + post ≤ cap ∧ pre + post = min (rawPre + rawPost) cap := by
  dsimp
  omega

private theorem clampYearDenom_pos (n : Nat) : 0 < clampYearDenom n := by
  unfold clampYearDenom spLspDaysPerYear spLspLeapDaysPerYear
  cases h1 : (n == 365)
  · cases h2 : (n == 366)
    · exact Nat.zero_lt_succ 364
    · rw [beq_iff_eq] at h2
      subst h2
      exact Nat.zero_lt_succ 365
  · rw [beq_iff_eq] at h1
    subst h1
    exact Nat.zero_lt_succ 364

private theorem ite_triple_third_pos (p : Prop) [Decidable p] (y r raw : Nat) :
    0 < (if p then ((0 : Nat), (0 : Nat), spLspDaysPerYear) else (y, r, clampYearDenom raw)).2.2 := by
  split
  · exact Nat.zero_lt_succ 364
  · exact clampYearDenom_pos raw

private theorem splitServiceYearsDays_denom_pos (start endExcl : YMD) :
    0 < (splitServiceYearsDays start endExcl).2.2 :=
  ite_triple_third_pos _ _ _ _

private theorem incompleteYearDenom_pos (endExclusive : YMD) (days : Nat) :
    0 < incompleteYearDenom endExclusive days := by
  unfold incompleteYearDenom
  split
  · exact Nat.zero_lt_succ 364
  · exact clampYearDenom_pos _

private theorem autoPreTriple_denom_pos (p1 p2 : Prop) [Decidable p1] [Decidable p2]
    (commDt termEndExcl : YMD) :
    0 <
      (if p1 then
        splitServiceYearsDays commDt termEndExcl
      else if p2 then
        ((0 : Nat), (0 : Nat), spLspDaysPerYear)
      else
        splitServiceYearsDays commDt spLspTransitionDate).2.2 := by
  split
  · exact splitServiceYearsDays_denom_pos commDt termEndExcl
  · split
    · exact Nat.zero_lt_succ 364
    · exact splitServiceYearsDays_denom_pos commDt spLspTransitionDate

private theorem resolveServiceSplit_preDenom_pos (inp : SeveranceLspInput) :
    0 < (resolveServiceSplit inp).preDenom := by
  unfold resolveServiceSplit
  dsimp only []
  cases inp.commencementDate with
  | none =>
    exact incompleteYearDenom_pos _ _
  | some commDt =>
    cases (inp.preTransitionYears.isNone &&
        inp.preTransitionDays.isNone &&
        inp.postTransitionYears.isNone &&
        inp.postTransitionDays.isNone) with
    | false =>
      exact incompleteYearDenom_pos _ _
    | true =>
      exact autoPreTriple_denom_pos _ _ commDt (addDays inp.terminationDate 1)

private theorem trancheSpLspCents_zero_of_zero_service (w : Cents) (denom : Nat) (hPos : 0 < denom) :
    trancheSpLspCents w 0 0 denom = 0 := by
  unfold trancheSpLspCents
  dsimp
  have hNum : min w spLspMonthlyWageCapCents * 2 * (0 * denom) * 2 + 3 * denom = 3 * denom := by
    rw [Nat.zero_mul, Nat.mul_zero, Nat.zero_mul, Nat.zero_add]
  rw [hNum]
  exact Nat.div_eq_of_lt (by omega)

private theorem ermc_ervc_cash_conservation_aux (pre post ermc ervc : Nat) :
    let tot := pre + post
    let ermcOff := min pre ermc
    let ervcOff := min (tot - ermcOff) ervc
    let totOff := ermcOff + ervcOff
    let netCash := tot - totOff
    let ermcRet := ermc - ermcOff
    ermcOff ≤ pre ∧
      netCash + ermcOff + ervcOff = tot ∧
      ermcOff + ermcRet = ermc := by
  dsimp
  omega

private theorem min_cap_monotone {w1 w2 : Nat} (cap : Nat) (h : w1 ≤ w2) :
    min w1 cap ≤ min w2 cap := by
  omega

private theorem min_cap_clamped {w cap : Nat} (h : w ≥ cap) :
    min w cap = min cap cap := by
  omega

/-! ## Exported Statutory Theorems (Exact 5 Public Theorems) -/

/--
  Theorem 1 (`sp_lsp_total_never_exceeds_390k_ceiling`):
  Across all employment inputs, total statutory SP/LSP never exceeds HK$390,000 (`39,000,000` cents).
-/
theorem sp_lsp_total_never_exceeds_390k_ceiling (inp : SeveranceLspInput) :
    (evalSeveranceLsp inp).totalSpLspCents ≤ 39000000 := by
  let split := resolveServiceSplit inp
  let rawPre := evalRawPreTransitionCents inp split
  let rawPost := evalRawPostTransitionCents inp split
  change
    min rawPre spLspMaxTotalCents +
        min rawPost (spLspMaxTotalCents - min rawPre spLspMaxTotalCents) ≤
      spLspMaxTotalCents
  exact (two_tranche_cap_identities rawPre rawPost spLspMaxTotalCents).1

/--
  Theorem 2 (`cap_390k_excess_reduces_post_tranche_first`):
  Under Cap. 57 Schedule 11, any excess above the HK$390,000 (`39,000,000` cents) aggregate cap
  is deducted from the post-transition portion first, leaving `preTransitionCents = min rawPreTransitionCents 39000000`
  and `preTransitionCents + postTransitionCents = min (rawPreTransitionCents + rawPostTransitionCents) 39000000`.
-/
theorem cap_390k_excess_reduces_post_tranche_first (inp : SeveranceLspInput) :
    let r := evalSeveranceLsp inp
    r.preTransitionCents = min r.rawPreTransitionCents 39000000 ∧
      r.preTransitionCents + r.postTransitionCents =
        min (r.rawPreTransitionCents + r.rawPostTransitionCents) 39000000 := by
  let split := resolveServiceSplit inp
  let rawPre := evalRawPreTransitionCents inp split
  let rawPost := evalRawPostTransitionCents inp split
  refine ⟨rfl, ?_⟩
  change
    min rawPre spLspMaxTotalCents +
        min rawPost (spLspMaxTotalCents - min rawPre spLspMaxTotalCents) =
      min (rawPre + rawPost) spLspMaxTotalCents
  exact (two_tranche_cap_identities rawPre rawPost spLspMaxTotalCents).2

/--
  Theorem 3 (`ermc_offset_strictly_isolated_to_pre_transition`):
  Employer mandatory MPF contribution (ERMC) offset never exceeds `preTransitionCents`, and whenever
  `preTransitionYears = 0 ∧ preTransitionDays = 0` (so `rawPreTransitionCents = 0`),
  `ermcOffsetCents = 0` and `ermcRetainedByEmployeeCents = employerMandatoryMpfCents` regardless of `postTransitionCents`.
-/
theorem ermc_offset_strictly_isolated_to_pre_transition (inp : SeveranceLspInput) :
    let r := evalSeveranceLsp inp
    r.ermcOffsetCents ≤ r.preTransitionCents ∧
      (r.preTransitionYears = 0 ∧ r.preTransitionDays = 0 →
        r.rawPreTransitionCents = 0 ∧
          r.ermcOffsetCents = 0 ∧
          r.ermcRetainedByEmployeeCents = inp.employerMandatoryMpfCents) := by
  refine ⟨Nat.min_le_left _ _, ?_⟩
  intro ⟨hPreY, hPreD⟩
  have hSplitY : (resolveServiceSplit inp).preYears = 0 := hPreY
  have hSplitD : (resolveServiceSplit inp).preDays = 0 := hPreD
  have hDenomPos : 0 < (resolveServiceSplit inp).preDenom := resolveServiceSplit_preDenom_pos inp
  have hRawZero : (evalSeveranceLsp inp).rawPreTransitionCents = 0 := by
    change evalRawPreTransitionCents inp (resolveServiceSplit inp) = 0
    unfold evalRawPreTransitionCents
    rw [hSplitY, hSplitD]
    split
    · exact trancheSpLspCents_zero_of_zero_service inp.terminationMonthlyWageCents (resolveServiceSplit inp).preDenom hDenomPos
    · rfl
  have hPreCapZero : (evalSeveranceLsp inp).preTransitionCents = 0 := by
    change min (evalSeveranceLsp inp).rawPreTransitionCents spLspMaxTotalCents = 0
    rw [hRawZero]
    exact Nat.zero_min spLspMaxTotalCents
  have hErmcZero : (evalSeveranceLsp inp).ermcOffsetCents = 0 := by
    change min (evalSeveranceLsp inp).preTransitionCents inp.employerMandatoryMpfCents = 0
    rw [hPreCapZero]
    exact Nat.zero_min inp.employerMandatoryMpfCents
  have hRetEq : (evalSeveranceLsp inp).ermcRetainedByEmployeeCents = inp.employerMandatoryMpfCents := by
    change inp.employerMandatoryMpfCents - (evalSeveranceLsp inp).ermcOffsetCents = inp.employerMandatoryMpfCents
    rw [hErmcZero, Nat.sub_zero]
  exact ⟨hRawZero, hErmcZero, hRetEq⟩

/--
  Theorem 4 (`sp_lsp_cash_and_mpf_conservation`):
  Exact cent conservation of SP/LSP settlement and employer mandatory MPF account balance:
  `netEmployerCashPayableCents + ermcOffsetCents + ervcOffsetCents = totalSpLspCents` and
  `ermcOffsetCents + ermcRetainedByEmployeeCents = employerMandatoryMpfCents`.
-/
theorem sp_lsp_cash_and_mpf_conservation (inp : SeveranceLspInput) :
    let r := evalSeveranceLsp inp
    r.netEmployerCashPayableCents + r.ermcOffsetCents + r.ervcOffsetCents = r.totalSpLspCents ∧
      r.ermcOffsetCents + r.ermcRetainedByEmployeeCents = inp.employerMandatoryMpfCents := by
  let r := evalSeveranceLsp inp
  have hAux :=
    ermc_ervc_cash_conservation_aux
      r.preTransitionCents
      r.postTransitionCents
      inp.employerMandatoryMpfCents
      inp.employerVoluntaryMpfOrGratuityCents
  exact ⟨hAux.2.1, hAux.2.2⟩

/--
  Theorem 5 (`tranche_wage_clamped_at_22500_hkd`):
  `trancheSpLspCents` is monotone non-decreasing in `monthlyWageCents` and constant for all
  monthly wages at or above HK$22,500 (`2,250,000` cents).
-/
theorem tranche_wage_clamped_at_22500_hkd
    (w1 w2 w : Cents) (y d denom : Nat) :
    (w1 ≤ w2 → trancheSpLspCents w1 y d denom ≤ trancheSpLspCents w2 y d denom) ∧
      (w ≥ 2250000 → trancheSpLspCents w y d denom = trancheSpLspCents 2250000 y d denom) := by
  constructor
  · intro hLe
    unfold trancheSpLspCents
    dsimp
    have hCap : min w1 spLspMonthlyWageCapCents ≤ min w2 spLspMonthlyWageCapCents :=
      min_cap_monotone spLspMonthlyWageCapCents hLe
    have h1 : min w1 spLspMonthlyWageCapCents * 2 ≤ min w2 spLspMonthlyWageCapCents * 2 :=
      Nat.mul_le_mul_right 2 hCap
    have h2 :
        min w1 spLspMonthlyWageCapCents * 2 * (y * denom + d) ≤
          min w2 spLspMonthlyWageCapCents * 2 * (y * denom + d) :=
      Nat.mul_le_mul_right (y * denom + d) h1
    have h3 :
        min w1 spLspMonthlyWageCapCents * 2 * (y * denom + d) * 2 ≤
          min w2 spLspMonthlyWageCapCents * 2 * (y * denom + d) * 2 :=
      Nat.mul_le_mul_right 2 h2
    have h4 :
        min w1 spLspMonthlyWageCapCents * 2 * (y * denom + d) * 2 + 3 * denom ≤
          min w2 spLspMonthlyWageCapCents * 2 * (y * denom + d) * 2 + 3 * denom :=
      Nat.add_le_add_right h3 (3 * denom)
    exact Nat.div_le_div_right h4
  · intro hGe
    have hGeCap : w ≥ spLspMonthlyWageCapCents := hGe
    have hEqCap : min w spLspMonthlyWageCapCents = min spLspMonthlyWageCapCents spLspMonthlyWageCapCents :=
      min_cap_clamped hGeCap
    unfold trancheSpLspCents
    dsimp
    change
      (min w spLspMonthlyWageCapCents * 2 * (y * denom + d) * 2 + 3 * denom) / (6 * denom) =
        (min spLspMonthlyWageCapCents spLspMonthlyWageCapCents * 2 * (y * denom + d) * 2 + 3 * denom) / (6 * denom)
    rw [hEqCap]

/-! ## CLI Parser & Proof-Carrying JSON Receipt Emitter -/

private def parseNatStrict (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseOptNatStrict (label s : String) : Except String (Option Nat) :=
  let t := s.trimAscii.toString
  if t.isEmpty || t == "none" || t == "null" || t == "-" then
    .ok none
  else
    (parseNatStrict label t).map some

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseOptIsoStrict (label s : String) : Except String (Option YMD) :=
  let t := s.trimAscii.toString
  if t.isEmpty || t == "none" || t == "null" || t == "-" then
    .ok none
  else
    (parseIsoStrict label t).map some

private def parseSplitSpec (s : String) :
    Except String (Option Nat × Option Nat × Option Nat × Option Nat) := do
  let t := s.trimAscii.toString
  if t.isEmpty || t == "auto" || t == "none" || t == "null" || t == "-" then
    .ok (none, none, none, none)
  else
    match t.splitOn ":" with
    | [preYStr, preDStr, postYStr, postDStr] =>
      let preY ← parseOptNatStrict "pre_transition_years" preYStr
      let preD ← parseOptNatStrict "pre_transition_days" preDStr
      let postY ← parseOptNatStrict "post_transition_years" postYStr
      let postD ← parseOptNatStrict "post_transition_days" postDStr
      .ok (preY, preD, postY, postD)
    | _ =>
      .error s!"Invalid service split spec (expected pre_y:pre_d:post_y:post_d or auto): {s}"

def severanceLspTheoremNames : List String := [
  "HKRules.Rules.Cap57.SeveranceLsp.sp_lsp_total_never_exceeds_390k_ceiling",
  "HKRules.Rules.Cap57.SeveranceLsp.cap_390k_excess_reduces_post_tranche_first",
  "HKRules.Rules.Cap57.SeveranceLsp.ermc_offset_strictly_isolated_to_pre_transition",
  "HKRules.Rules.Cap57.SeveranceLsp.sp_lsp_cash_and_mpf_conservation",
  "HKRules.Rules.Cap57.SeveranceLsp.tranche_wage_clamped_at_22500_hkd"
]

/--
  CLI entrypoint matching:
  `hk-rules splsp <payment_type> <term_date> <comm_date_or_none> <pre_wage_or_none> <term_wage> <pre_y:pre_d:post_y:post_d_or_auto> <ermc_cents> <ervc_cents>`
-/
def evalSplspCli
    (payTypeStr termDateStr commDateStr preWageStr termWageStr splitSpec ermcStr ervcStr : String) :
    Except String String := do
  let payType ←
    match parsePaymentType payTypeStr with
    | some pt => .ok pt
    | none => .error s!"Unsupported payment_type: {payTypeStr}"
  let termDate ← parseIsoStrict "termination_date" termDateStr
  let commDateOpt ← parseOptIsoStrict "commencement_date" commDateStr
  let preWageOpt ← parseOptNatStrict "pre_transition_monthly_wage_cents" preWageStr
  let termWage ← parseNatStrict "termination_monthly_wage_cents" termWageStr
  let (preYOpt, preDOpt, postYOpt, postDOpt) ← parseSplitSpec splitSpec
  let ermc ← parseNatStrict "employer_mandatory_mpf_cents" ermcStr
  let ervc ← parseNatStrict "employer_voluntary_mpf_or_gratuity_cents" ervcStr
  let inp : SeveranceLspInput := {
    paymentType := payType
    terminationDate := termDate
    commencementDate := commDateOpt
    preTransitionMonthlyWageCents := preWageOpt
    terminationMonthlyWageCents := termWage
    preTransitionYears := preYOpt
    preTransitionDays := preDOpt
    postTransitionYears := postYOpt
    postTransitionDays := postDOpt
    employerMandatoryMpfCents := ermc
    employerVoluntaryMpfOrGratuityCents := ervc
  }
  validateSeveranceLspInput inp
  let r := evalSeveranceLsp inp
  let baseFields : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr "cap57.sp_lsp.mpf_offset_abolition"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr (severanceLspTheoremNames.map jStr)),
    ("regime_applied", jStr r.regimeApplied),
    ("payment_type", jStr r.paymentType.toSlug),
    ("termination_date", jStr r.terminationDate.toISO),
    ("pre_transition_years", jNat r.preTransitionYears),
    ("pre_transition_days", jNat r.preTransitionDays),
    ("post_transition_years", jNat r.postTransitionYears),
    ("post_transition_days", jNat r.postTransitionDays),
    ("raw_pre_transition_cents", jNat r.rawPreTransitionCents),
    ("raw_post_transition_cents", jNat r.rawPostTransitionCents),
    ("pre_transition_cents", jNat r.preTransitionCents),
    ("post_transition_cents", jNat r.postTransitionCents),
    ("total_sp_lsp_cents", jNat r.totalSpLspCents),
    ("total_sp_lsp_hkd", jStr r.totalSpLspHkd),
    ("cap_390k_applied", jBool r.cap390kApplied),
    ("qualifying_service_met", jBool r.qualifyingServiceMet),
    ("ermc_offset_cents", jNat r.ermcOffsetCents),
    ("ervc_offset_cents", jNat r.ervcOffsetCents),
    ("total_offset_cents", jNat r.totalOffsetCents),
    ("net_employer_cash_payable_cents", jNat r.netEmployerCashPayableCents),
    ("net_employer_cash_payable_hkd", jStr r.netEmployerCashPayableHkd),
    ("ermc_retained_by_employee_cents", jNat r.ermcRetainedByEmployeeCents)
  ]
  let withComm :=
    match r.commencementDate with
    | some c => baseFields ++ [("commencement_date", jStr c.toISO)]
    | none => baseFields
  let withNote :=
    match r.qualifyingServiceNote with
    | some note => withComm ++ [("qualifying_service_note", jStr note)]
    | none => withComm
  let allFields :=
    match r.staleWeightWarning with
    | some w => withNote ++ [("stale_weight_warning", jStr w)]
    | none => withNote
  .ok (jObj allFields)

end HKRules.Rules.Cap57.SeveranceLsp
