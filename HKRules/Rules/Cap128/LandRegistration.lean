/-
  HKRules.Rules.Cap128.LandRegistration
  Clean-room formalization of Hong Kong Land Registration Ordinance (Cap. 128)
  and Land Registration Fees Regulations (Cap. 128B):
  - Priority ranking (ss. 3(1), 3(2), 5 one-month relation-back, 5A next-day priority
    for charging orders and lis pendens, s. 16 unregistered lis pendens, s. 17 5-year
    re-registration and HCMP 166/2011 gap rules, cycle detection & pairwise fallback)
  - Cap. 128B Sch. items 1 to 7 phased fee schedule (1997-07-01, 2025-07-16, 2026-07-01,
    2027-07-01 under L.N. 79 of 2025), 1.30 p.m. cut-off on day before, HK$750,000 cliff,
    no/nominal consideration & refund test, item 6 100-mortgage lot ceiling, e-lodgement
    fees from 2027-10-04 (L.N. 130 of 2026), and item 7 28-day withheld document fee
  - Honest Tier 3 / Tier 1 step-down when priority ambiguity/gap/near-miss flags or
    withheld-document 28-day boundary ambiguity apply
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap128.LandRegistration

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover

/-! ## Statutory Constants -/

def priorityLawFrom : YMD := { year := 1981, month := 6, day := 8 }
def feeLawFrom : YMD := { year := 1997, month := 7, day := 1 }
def item7LawFrom : YMD := { year := 2005, month := 2, day := 12 }
def lastAllowedDate : YMD := { year := 2099, month := 12, day := 31 }

def phase1Cutoff : YMD := { year := 2025, month := 7, day := 16 }
def phase2Cutoff : YMD := { year := 2026, month := 7, day := 1 }
def phase3Cutoff : YMD := { year := 2027, month := 7, day := 1 }
def eLodgementFrom : YMD := { year := 2027, month := 10, day := 4 }

def maxCents : Nat := 10000000000000
def maxCount : Nat := 1000000
def maxDocuments : Nat := 20
def maxLaterDates : Nat := 20
def nominalBelowCents : Nat := 10000
def considerationLimitCents : Nat := 75000000

def relationBackMonths : Nat := 1
def courtDocWaitDays : Nat := 1
def registrationLastsMonths : Nat := 60
def maxUncheckedLateDays : Nat := 7

def item4UnitLimit : Nat := 10
def item4UpToLimitCents : Nat := 100000
def item4AboveLimitCents : Nat := 200000
def item6MortgagesPerUnit : Nat := 100
def item7PeriodDays : Nat := 28
def item7CentsPerPeriod : Nat := 20000

def ruleIdPriority : String := "cap128.priority"
def ruleIdFee : String := "cap128b.fee"

/-! ## Theorem Lists -/

def priorityLeanTheorems : List String := [
  "HKRules.Rules.Cap128.LandRegistration.cap128_priority_date_next_day_eq",
  "HKRules.Rules.Cap128.LandRegistration.cap128_priority_date_relation_back_iff",
  "HKRules.Rules.Cap128.LandRegistration.cap128_unregistered_has_no_rank_and_section",
  "HKRules.Rules.Cap128.LandRegistration.cap128_add_months_monotone",
  "HKRules.Rules.Cap128.LandRegistration.cap128_holds_instrument_always_true",
  "HKRules.Rules.Cap128.LandRegistration.cap128_in_force_at_registry_monotone",
  "HKRules.Rules.Cap128.LandRegistration.cap128_registration_lapses_eq_add_60_months",
  "HKRules.Rules.Cap128.LandRegistration.cap128_priority_tier_stepdown_honesty"
]

def feeLeanTheorems : List String := [
  "HKRules.Rules.Cap128.LandRegistration.cap128b_phase_cutoff_order",
  "HKRules.Rules.Cap128.LandRegistration.cap128b_phase_index_monotone",
  "HKRules.Rules.Cap128.LandRegistration.cap128b_phase_fees_monotone",
  "HKRules.Rules.Cap128.LandRegistration.cap128b_after_130_pm_never_decreases_fee",
  "HKRules.Rules.Cap128.LandRegistration.cap128b_item1_threshold_and_nominal",
  "HKRules.Rules.Cap128.LandRegistration.cap128b_item4_dmc_invariant_across_phases",
  "HKRules.Rules.Cap128.LandRegistration.cap128b_item6_lot_rounding_exact",
  "HKRules.Rules.Cap128.LandRegistration.cap128b_e_lodgement_strictly_cheaper_and_cutoff"
]

def withheldFeeLeanTheorems : List String := [
  "HKRules.Rules.Cap128.LandRegistration.cap128b_item7_periods_and_fee_exact",
  "HKRules.Rules.Cap128.LandRegistration.cap128b_item7_fee_monotone",
  "HKRules.Rules.Cap128.LandRegistration.cap128b_item7_tier_stepdown_honesty"
]

/-! ## Calendar Helpers -/

def addMonths (d : YMD) (months : Nat) : YMD :=
  let index := d.year * 12 + (d.month - 1) + months
  let year := index / 12
  let month := index % 12 + 1
  { year := year, month := month, day := min d.day (daysInMonth year month) }

def isClosedDayNum (holDays : List Nat) (z : Nat) : Bool :=
  isSundayDay z || holDays.contains z

private def lastOpenDayNum (holDays : List Nat) : Nat → Nat → Option Nat
  | 0, cur =>
    if isClosedDayNum holDays cur || isSaturdayDay cur then none else some cur
  | fuel + 1, cur =>
    if isClosedDayNum holDays cur || isSaturdayDay cur then
      if cur == 0 then none else lastOpenDayNum holDays fuel (cur - 1)
    else
      some cur

def lastOpenDay (holDays : List Nat) (coveredYears : List Nat) (d : YMD) : Option YMD :=
  let fuel := 2 * holDays.length + 14
  match lastOpenDayNum holDays fuel (toDayNum d) with
  | some foundNum =>
    let found := fromDayNum foundNum
    if coveredYears.contains d.year && coveredYears.contains found.year then some found else none
  | none => none

def movePastClosed (holDays : List Nat) (d : YMD) : YMD :=
  let fuel := 2 * holDays.length + 14
  match rolloverDayNum holDays [] fuel (toDayNum d) with
  | some (eff, _) => fromDayNum eff
  | none => d

/-! ## Priority Domain Types & Evaluator -/

inductive DocType where
  | deedOrOtherInstrument
  | judgmentOrOrder
  | chargingOrder
  | lisPendens
  deriving Repr, DecidableEq

def DocType.isNextDay : DocType → Bool
  | .chargingOrder | .lisPendens => true
  | _ => false

def DocType.toSlug : DocType → String
  | .deedOrOtherInstrument => "deed_or_other_instrument"
  | .judgmentOrOrder => "judgment_or_order"
  | .chargingOrder => "charging_order"
  | .lisPendens => "lis_pendens"

def parseDocType : String → Option DocType
  | "deed_or_other_instrument" => some .deedOrOtherInstrument
  | "judgment_or_order" => some .judgmentOrOrder
  | "charging_order" => some .chargingOrder
  | "lis_pendens" => some .lisPendens
  | _ => none

inductive PriorityFrom where
  | documentDate
  | registrationDate
  | dayAfterRegistration
  | notRegistered
  deriving Repr, DecidableEq

def PriorityFrom.toSlug : PriorityFrom → String
  | .documentDate => "document_date"
  | .registrationDate => "registration_date"
  | .dayAfterRegistration => "day_after_registration"
  | .notRegistered => "not_registered"

def sectionFor (dt : DocType) (pf : PriorityFrom) : String :=
  match pf with
  | .documentDate => "5"
  | .registrationDate => "3(1)"
  | .dayAfterRegistration => "5A"
  | .notRegistered => if dt == .lisPendens then "16" else "3(2)"

structure DocumentInput where
  position : Nat
  docType : DocType
  made? : Option YMD
  registered? : Option YMD
  later : List YMD
  deriving Repr, DecidableEq

def docWaitDays (dt : DocType) : Nat :=
  if dt.isNextDay then courtDocWaitDays else 0

def docPeriods (d : DocumentInput) : List (YMD × YMD) :=
  match d.registered? with
  | none => []
  | some reg =>
    let firstStart := if d.docType.isNextDay then reg else d.made?.getD reg
    let firstPeriod := (firstStart, addMonths reg registrationLastsMonths)
    let restPeriods := d.later.map (fun l => (l, addMonths l registrationLastsMonths))
    firstPeriod :: restPeriods

def inForce (d : DocumentInput) (day : YMD) (atRegistry : Bool := false) : Bool :=
  let wait := if atRegistry then 0 else docWaitDays d.docType
  let dayNum := toDayNum day
  (docPeriods d).any (fun (s, e) => decide (toDayNum s + wait ≤ dayNum && dayNum ≤ toDayNum e))

/-- Whether an earlier document `first` keeps its place against a later document `second`. -/
def holds (first : DocumentInput) (firstDay : YMD) (second : DocumentInput) (secondDay : YMD) : Bool :=
  if first.docType == .deedOrOtherInstrument then
    true
  else if second.docType.isNextDay then
    match second.registered? with
    | some reg => inForce first reg true
    | none => false
  else
    let onMaking :=
      match second.made? with
      | some m => decide (m.toKey < firstDay.toKey) || inForce first m false
      | none => false
    let onPriorityDate := inForce first secondDay false
    if second.docType == .deedOrOtherInstrument then onMaking else onPriorityDate

structure PriorityKey where
  day : YMD
  slot : Nat
  deriving Repr, DecidableEq

def PriorityKey.lt (a b : PriorityKey) : Bool :=
  decide (a.day.toKey < b.day.toKey || (a.day.toKey == b.day.toKey && a.slot < b.slot))

structure PriorityRow where
  position : Nat
  docType : DocType
  made? : Option YMD
  registered? : Option YMD
  lastDayToRelateBack? : Option YMD
  lastOpenDayToRelateBack? : Option YMD
  registeredWithinOneMonth? : Option Bool
  priorityDate? : Option YMD
  priorityFrom : PriorityFrom
  sectionStr : String
  rank? : Option Nat
  tiedWith : List Nat
  registrationInForce? : Option Bool
  registrationLapsesAfter? : Option YMD
  lastOpenDayToReRegister? : Option YMD
  deriving Repr, DecidableEq

def lastRegDate (reg : YMD) (later : List YMD) : YMD :=
  later.foldl (fun _ x => x) reg

def buildInitialRow (holDays : List Nat) (coveredYears : List Nat)
    (asOf? : Option YMD) (latest? : Option YMD) (d : DocumentInput) : PriorityRow :=
  let nextDay := d.docType.isNextDay
  let last? :=
    if nextDay then none
    else d.made?.map (fun m => addMonths m relationBackMonths)
  let (inTime?, starts?, basis) :=
    match d.registered? with
    | none => (none, none, PriorityFrom.notRegistered)
    | some reg =>
      if nextDay then
        (none, some (addDays reg courtDocWaitDays), PriorityFrom.dayAfterRegistration)
      else
        match d.made?, last? with
        | some made, some last =>
          let ok := decide (reg.toKey ≤ last.toKey)
          if ok then (some true, some made, PriorityFrom.documentDate)
          else (some false, some reg, PriorityFrom.registrationDate)
        | _, _ => (none, none, PriorityFrom.notRegistered)
  let lapses? :=
    if d.docType == .deedOrOtherInstrument then none
    else d.registered?.map (fun reg => addMonths (lastRegDate reg d.later) registrationLastsMonths)
  let inForce? :=
    match lapses?, asOf? with
    | some lapses, some asOf => some (decide (asOf.toKey ≤ lapses.toKey))
    | _, _ => none
  let lastOpenRel? := last?.bind (fun l => lastOpenDay holDays coveredYears l)
  let lastOpenReReg? :=
    match lapses?, latest? with
    | some lapses, some latest =>
      if latest.toKey ≤ lapses.toKey then
        lastOpenDay holDays coveredYears (fromDayNum (toDayNum lapses - 1))
      else none
    | _, _ => none
  {
    position := d.position
    docType := d.docType
    made? := d.made?
    registered? := d.registered?
    lastDayToRelateBack? := last?
    lastOpenDayToRelateBack? := lastOpenRel?
    registeredWithinOneMonth? := inTime?
    priorityDate? := starts?
    priorityFrom := basis
    sectionStr := sectionFor d.docType basis
    rank? := none
    tiedWith := []
    registrationInForce? := inForce?
    registrationLapsesAfter? := lapses?
    lastOpenDayToReRegister? := lastOpenReReg?
  }

def buildAheadEdges (docs : List DocumentInput) (keys : List (Nat × PriorityKey)) :
    List (Nat × Nat) :=
  let findDoc (pos : Nat) : Option DocumentInput := docs.find? (fun d => d.position == pos)
  keys.foldl
    (fun acc (p1, k1) =>
      keys.foldl
        (fun acc2 (p2, k2) =>
          if k1.lt k2 then
            match findDoc p1, findDoc p2 with
            | some d1, some d2 =>
              let edge := if holds d1 k1.day d2 k2.day then (p1, p2) else (p2, p1)
              acc2 ++ [edge]
            | _, _ => acc2
          else acc2)
        acc)
    []

private def sortNats (xs : List Nat) : List Nat :=
  xs.mergeSort (fun a b => decide (a ≤ b))

private def peelLayers (ahead : List (Nat × Nat)) :
    Nat → List Nat → List (List Nat) → Option (List (List Nat))
  | 0, [], acc => some acc
  | 0, _ :: _, _ => none
  | _ + 1, [], acc => some acc
  | fuel + 1, left, acc =>
    let group := left.filter (fun p => !left.any (fun q => ahead.contains (q, p)))
    if group.isEmpty then none
    else
      let remaining := left.filter (fun p => !group.contains p)
      peelLayers ahead fuel remaining (acc ++ [group])

private def rankOfPos (order : List (List Nat)) (pos : Nat) : Nat :=
  let rec go (idx : Nat) : List (List Nat) → Nat
    | [] => 0
    | grp :: rest => if grp.contains pos then idx else go (idx + 1) rest
  go 0 order

def computeSingleOrder (keys : List (Nat × PriorityKey)) (ahead : List (Nat × Nat)) :
    Option (List (List Nat)) :=
  let sorted := sortNats (keys.map Prod.fst)
  match peelLayers ahead (sorted.length + 1) sorted [] with
  | none => none
  | some order =>
    let ok := sorted.all (fun p =>
      sorted.all (fun q =>
        ahead.contains (p, q) || ahead.contains (q, p) ||
        rankOfPos order p == rankOfPos order q))
    if ok then some order else none

structure PairOrder where
  p : Nat
  q : Nat
  first? : Option Nat
  deriving Repr, DecidableEq

def computePairs (keys : List (Nat × PriorityKey)) (ahead : List (Nat × Nat)) :
    List PairOrder :=
  let sorted := sortNats (keys.map Prod.fst)
  sorted.foldl
    (fun acc p =>
      sorted.foldl
        (fun acc2 q =>
          if p < q then
            let f? :=
              if ahead.contains (p, q) then some p
              else if ahead.contains (q, p) then some q
              else none
            acc2 ++ [{ p := p, q := q, first? := f? }]
          else acc2)
        acc)
    []

def priorityTier (doubtful unchecked aged overtaken exposed : List Nat) : VerificationTier :=
  if !doubtful.isEmpty || !unchecked.isEmpty || !aged.isEmpty ||
      !overtaken.isEmpty || !exposed.isEmpty then
    .tier1OfficialVectors
  else
    .tier3Lean4Proved

structure PriorityResult where
  asOf? : Option YMD
  rows : List PriorityRow
  order? : Option (List (List Nat))
  pairs? : Option (List PairOrder)
  extended? : Option (List (List Nat))
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

private def maxYmdOpt (xs : List YMD) : Option YMD :=
  match xs with
  | [] => none
  | x :: rest => some (rest.foldl (fun acc y => if acc.toKey < y.toKey then y else acc) x)

private def collectGivenDates (docs : List DocumentInput) : List YMD :=
  docs.foldl
    (fun acc d =>
      let withMade := match d.made? with | some m => acc ++ [m] | none => acc
      let withReg := match d.registered? with | some r => withMade ++ [r] | none => withMade
      withReg ++ d.later)
    []

def evalPriorityCore (holDays : List Nat) (coveredYears : List Nat)
    (docs : List DocumentInput) (asOf? : Option YMD) : PriorityResult :=
  let given := collectGivenDates docs
  let latest? := match asOf? with | some d => some d | none => maxYmdOpt given
  let initRows := docs.map (buildInitialRow holDays coveredYears asOf? latest?)
  let keys : List (Nat × PriorityKey) :=
    initRows.filterMap (fun r =>
      r.priorityDate?.map (fun pd => (r.position, { day := pd, slot := if r.docType.isNextDay then 0 else 1 })))
  let (otherKeys, doubtful, unchecked, aged) :=
    docs.zip initRows |>.foldl
      (fun (oKeys, dList, uList, aList) (d, r) =>
        let oKeys1 :=
          match r.priorityDate? with
          | some pd => oKeys ++ [(r.position, { day := pd, slot := if d.docType.isNextDay then 0 else 1 })]
          | none => oKeys
        let (oKeys2, dList1, uList1) :=
          if r.registeredWithinOneMonth? == some false then
            match r.lastDayToRelateBack?, r.registered?, r.made? with
            | some last, some reg, some made =>
              let moved := movePastClosed holDays last
              if reg.toKey ≤ moved.toKey then
                let replaced := oKeys1.map (fun (pos, k) =>
                  if pos == r.position then (pos, { day := made, slot := 1 }) else (pos, k))
                (replaced, dList ++ [r.position], uList)
              else
                let missesYear := !coveredYears.contains last.year || !coveredYears.contains moved.year
                let diff := toDayNum reg - toDayNum last
                let uList' := if missesYear && diff ≤ maxUncheckedLateDays then uList ++ [r.position] else uList
                (oKeys1, dList, uList')
            | _, _, _ => (oKeys1, dList, uList)
          else (oKeys1, dList, uList)
        let aList1 :=
          if d.docType != .deedOrOtherInstrument then
            match d.registered?, latest? with
            | some reg, some latest =>
              if (addMonths reg registrationLastsMonths).toKey ≤ latest.toKey then
                aList ++ [r.position]
              else aList
            | _, _ => aList
          else aList
        (oKeys2, dList1, uList1, aList1))
      ([], [], [], [])
  let ahead := buildAheadEdges docs keys
  let order? := computeSingleOrder keys ahead
  let extended? :=
    if !doubtful.isEmpty then
      let extAhead := buildAheadEdges docs otherKeys
      computeSingleOrder otherKeys extAhead
    else none
  let rankedRows :=
    initRows.map (fun r =>
      match order? with
      | none => r
      | some ord =>
        match ord.zip (List.range ord.length) |>.find? (fun (grp, _) => grp.contains r.position) with
        | some (grp, idx) =>
          { r with
            rank? := some (idx + 1)
            tiedWith := grp.filter (fun p => p != r.position) }
        | none => r)
  let inKeys (pos : Nat) : Bool := keys.any (fun (p, _) => p == pos)
  let overtaken :=
    rankedRows.filterMap (fun row =>
      if row.docType == .deedOrOtherInstrument then
        match row.made? with
        | none => none
        | some m =>
          let hit := rankedRows.any (fun cred =>
            cred.docType != .deedOrOtherInstrument &&
            match cred.priorityDate? with
            | some pd => decide (m.toKey < pd.toKey) && (!inKeys row.position || ahead.contains (cred.position, row.position))
            | none => false)
          if hit then some row.position else none
      else none)
  let exposed :=
    rankedRows.foldl
      (fun acc row =>
        if row.registeredWithinOneMonth? == some false then
          match row.made?, row.registered? with
          | some rm, some rr =>
            rankedRows.foldl
              (fun acc2 other =>
                if other.docType == .deedOrOtherInstrument then
                  match other.made? with
                  | some om =>
                    if rm.toKey < om.toKey && om.toKey < rr.toKey && !ahead.contains (other.position, row.position) then
                      acc2 ++ [row.position]
                    else acc2
                  | none => acc2
                else acc2)
              acc
          | _, _ => acc
        else acc)
      []
  let pairs? := match order? with | none => some (computePairs keys ahead) | some _ => none
  {
    asOf? := asOf?
    rows := rankedRows
    order? := order?
    pairs? := pairs?
    extended? := extended?
    verificationTier := priorityTier doubtful unchecked aged overtaken exposed
  }

/-! ## Fee Domain Types & Evaluator -/

inductive FeeType where
  | transferMortgageOrRelease
  | agreementForSaleOrMortgage
  | lease
  | deedOfMutualCovenant
  | courtProbateOrOther
  | transferOfMortgages
  | withheldDocumentReturned
  deriving Repr, DecidableEq

def FeeType.toSlug : FeeType → String
  | .transferMortgageOrRelease => "transfer_mortgage_or_release"
  | .agreementForSaleOrMortgage => "agreement_for_sale_or_mortgage"
  | .lease => "lease"
  | .deedOfMutualCovenant => "deed_of_mutual_covenant"
  | .courtProbateOrOther => "court_probate_or_other"
  | .transferOfMortgages => "transfer_of_mortgages"
  | .withheldDocumentReturned => "withheld_document_returned"

def parseFeeType : String → Option FeeType
  | "transfer_mortgage_or_release" => some .transferMortgageOrRelease
  | "agreement_for_sale_or_mortgage" => some .agreementForSaleOrMortgage
  | "lease" => some .lease
  | "deed_of_mutual_covenant" => some .deedOfMutualCovenant
  | "court_probate_or_other" => some .courtProbateOrOther
  | "transfer_of_mortgages" => some .transferOfMortgages
  | "withheld_document_returned" => some .withheldDocumentReturned
  | _ => none

structure FeePhase where
  fromDate : YMD
  item1aCents : Nat
  item1bCents : Nat
  items235Cents : Nat
  item6Cents : Nat
  deriving Repr, DecidableEq

def phase0 : FeePhase := { fromDate := feeLawFrom, item1aCents := 23000, item1bCents := 45000, items235Cents := 21000, item6Cents := 200000 }
def phase1 : FeePhase := { fromDate := phase1Cutoff, item1aCents := 26500, item1bCents := 52000, items235Cents := 28000, item6Cents := 266000 }
def phase2 : FeePhase := { fromDate := phase2Cutoff, item1aCents := 30500, item1bCents := 60500, items235Cents := 37500, item6Cents := 354000 }
def phase3 : FeePhase := { fromDate := phase3Cutoff, item1aCents := 35500, item1bCents := 70000, items235Cents := 51000, item6Cents := 475000 }

def eLodgementPhase : FeePhase := {
  fromDate := eLodgementFrom
  item1aCents := 30000
  item1bCents := 59500
  items235Cents := 43500
  item6Cents := 404000
}
def eLodgementItem4UpToCents : Nat := 85000
def eLodgementItem4AboveCents : Nat := 170000

def phaseByIndex : Nat → FeePhase
  | 0 => phase0
  | 1 => phase1
  | 2 => phase2
  | _ => phase3

def nextPhaseByIndex : Nat → Option FeePhase
  | 0 => some phase1
  | 1 => some phase2
  | 2 => some phase3
  | _ => none

def phaseIndexFor (counted : YMD) : Nat :=
  let k := counted.toKey
  if k ≥ phase3Cutoff.toKey then 3
  else if k ≥ phase2Cutoff.toKey then 2
  else if k ≥ phase1Cutoff.toKey then 1
  else 0

def feeSumFor (ft : FeeType) (nominal : Bool) (consideration units mortgages : Nat)
    (phase : FeePhase) (item4UpTo item4Above : Nat) : Nat × String :=
  match ft with
  | .transferMortgageOrRelease =>
    if !nominal && consideration ≤ considerationLimitCents then
      (phase.item1aCents, "1(a)")
    else
      (phase.item1bCents, "1(b)")
  | .deedOfMutualCovenant =>
    if units ≤ item4UnitLimit then
      (item4UpTo, "4(a)")
    else
      (item4Above, "4(b)")
  | .transferOfMortgages =>
    ((mortgages + item6MortgagesPerUnit - 1) / item6MortgagesPerUnit * phase.item6Cents, "6")
  | .agreementForSaleOrMortgage => (phase.items235Cents, "2")
  | .lease => (phase.items235Cents, "3")
  | .courtProbateOrOther => (phase.items235Cents, "5")
  | .withheldDocumentReturned => (phase.items235Cents, "7")

structure FeeInput where
  feeType : FeeType
  receivedDate : YMD
  after130Pm : Bool
  nominal : Bool
  considerationCents : Nat
  propertyValue? : Option Nat
  propertyUnits : Nat
  mortgagesTransferred : Nat
  deriving Repr, DecidableEq

structure FeeResult where
  feeType : FeeType
  scheduleItem : String
  receivedDate : YMD
  feeCents : Nat
  feePeriodFrom? : Option YMD
  eLodgementFeeCents? : Option Nat
  possibleRefundCents? : Option Nat
  nextChangeDate? : Option YMD
  feeAfterNextChangeCents? : Option Nat
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalStandardFeeCore (inp : FeeInput) : FeeResult :=
  let counted := if inp.after130Pm then addDays inp.receivedDate 1 else inp.receivedDate
  let idx := phaseIndexFor counted
  let now := phaseByIndex idx
  let (fee, exactItem) :=
    feeSumFor inp.feeType inp.nominal inp.considerationCents inp.propertyUnits
      inp.mortgagesTransferred now item4UpToLimitCents item4AboveLimitCents
  let eFee? :=
    if inp.receivedDate.toKey ≥ eLodgementFrom.toKey then
      some (feeSumFor inp.feeType inp.nominal inp.considerationCents inp.propertyUnits
        inp.mortgagesTransferred eLodgementPhase eLodgementItem4UpToCents eLodgementItem4AboveCents).1
    else none
  let upcoming? := nextPhaseByIndex idx
  let isItem4 := inp.feeType == .deedOfMutualCovenant
  let refund? :=
    if inp.feeType == .transferMortgageOrRelease && inp.nominal then
      inp.propertyValue?.map (fun worth =>
        if worth ≤ considerationLimitCents then fee - now.item1aCents else 0)
    else none
  {
    feeType := inp.feeType
    scheduleItem := exactItem
    receivedDate := inp.receivedDate
    feeCents := fee
    feePeriodFrom? := if isItem4 then none else some now.fromDate
    eLodgementFeeCents? := eFee?
    possibleRefundCents? := refund?
    nextChangeDate? := if isItem4 then none else upcoming?.map FeePhase.fromDate
    feeAfterNextChangeCents? :=
      if isItem4 then none
      else upcoming?.map (fun p =>
        (feeSumFor inp.feeType inp.nominal inp.considerationCents inp.propertyUnits
          inp.mortgagesTransferred p item4UpToLimitCents item4AboveLimitCents).1)
    verificationTier := .tier3Lean4Proved
  }

def withheldTier (diffDays : Nat) : VerificationTier :=
  let periods := diffDays / item7PeriodDays + 1
  if periods > 1 && diffDays % item7PeriodDays == 0 then
    .tier1OfficialVectors
  else
    .tier3Lean4Proved

structure WithheldFeeResult where
  receivedDate : YMD
  periodsOf28Days : Nat
  feeCents : Nat
  lastDayAtThisFee : YMD
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalWithheldFeeCore (collected received : YMD) : WithheldFeeResult :=
  let diff := toDayNum received - toDayNum collected
  let periods := diff / item7PeriodDays + 1
  {
    receivedDate := received
    periodsOf28Days := periods
    feeCents := periods * item7CentsPerPeriod
    lastDayAtThisFee := addDays collected (periods * item7PeriodDays - 1)
    verificationTier := withheldTier diff
  }

/-! ## Constructive Kernel Theorems -/

/-- Charging orders and lis pendens (s. 5A) start priority on the day after registration,
    with no 1-month relation-back period. -/
theorem cap128_priority_date_next_day_eq (holDays : List Nat) (coveredYears : List Nat)
    (asOf? latest? : Option YMD) (d : DocumentInput) (reg : YMD)
    (hNext : d.docType.isNextDay = true) (hReg : d.registered? = some reg) :
    let r := buildInitialRow holDays coveredYears asOf? latest? d
    r.priorityDate? = some (addDays reg courtDocWaitDays) ∧
      r.priorityFrom = .dayAfterRegistration ∧
      r.sectionStr = "5A" ∧
      r.lastDayToRelateBack? = none ∧
      r.registeredWithinOneMonth? = none := by
  unfold buildInitialRow
  simp [hNext, hReg, sectionFor]

/-- For a registered deed or judgment, registration within 1 month relates back to `document_date`
    (s. 5); late registration takes `registration_date` (s. 3(1)). -/
theorem cap128_priority_date_relation_back_iff (holDays : List Nat) (coveredYears : List Nat)
    (asOf? latest? : Option YMD) (d : DocumentInput) (made reg : YMD)
    (hNotNext : d.docType.isNextDay = false) (hMade : d.made? = some made) (hReg : d.registered? = some reg) :
    let r := buildInitialRow holDays coveredYears asOf? latest? d
    let last := addMonths made relationBackMonths
    (r.registeredWithinOneMonth? = some true ↔ reg.toKey ≤ last.toKey) ∧
      (reg.toKey ≤ last.toKey → r.priorityDate? = some made ∧ r.priorityFrom = .documentDate ∧ r.sectionStr = "5") ∧
      (last.toKey < reg.toKey → r.priorityDate? = some reg ∧ r.priorityFrom = .registrationDate ∧ r.sectionStr = "3(1)") := by
  unfold buildInitialRow
  simp only [hNotNext, hMade, hReg, Option.map_some, Bool.false_eq_true, ↓reduceIte]
  by_cases hOk : reg.toKey ≤ (addMonths made relationBackMonths).toKey
  · simp [hOk, sectionFor]
  · simp [hOk, sectionFor]

/-- Any unregistered document has no priority date, no relation-back status, no lapse date,
    and cites s. 16 if `lis_pendens` or s. 3(2) otherwise. -/
theorem cap128_unregistered_has_no_rank_and_section (holDays : List Nat) (coveredYears : List Nat)
    (asOf? latest? : Option YMD) (d : DocumentInput) (hUnreg : d.registered? = none) :
    let r := buildInitialRow holDays coveredYears asOf? latest? d
    r.priorityDate? = none ∧
      r.priorityFrom = .notRegistered ∧
      r.registeredWithinOneMonth? = none ∧
      r.registrationLapsesAfter? = none ∧
      (d.docType = .lisPendens → r.sectionStr = "16") ∧
      (d.docType ≠ .lisPendens → r.sectionStr = "3(2)") := by
  unfold buildInitialRow
  cases hDt : d.docType <;> simp [hUnreg, sectionFor]

private theorem daysInMonth_le_31 (y m : Nat) : daysInMonth y m ≤ 31 := by
  unfold daysInMonth
  split <;> try decide
  cases isLeapYear y <;> decide

/-- `addMonths` is monotonically non-decreasing in the number of months added. -/
theorem cap128_add_months_monotone (d : YMD) (m₁ m₂ : Nat) (h : m₁ ≤ m₂) :
    (addMonths d m₁).toKey ≤ (addMonths d m₂).toKey := by
  unfold addMonths YMD.toKey
  dsimp only
  generalize hI1 : d.year * 12 + (d.month - 1) + m₁ = idx1
  generalize hI2 : d.year * 12 + (d.month - 1) + m₂ = idx2
  have hIdx : idx1 ≤ idx2 := by omega
  have hD1 : min d.day (daysInMonth (idx1 / 12) (idx1 % 12 + 1)) ≤ 31 :=
    Nat.le_trans (Nat.min_le_right _ _) (daysInMonth_le_31 _ _)
  have hD2 : min d.day (daysInMonth (idx2 / 12) (idx2 % 12 + 1)) ≤ 31 :=
    Nat.le_trans (Nat.min_le_right _ _) (daysInMonth_le_31 _ _)
  by_cases hY : idx1 / 12 < idx2 / 12
  · omega
  · have hYeq : idx1 / 12 = idx2 / 12 := by omega
    by_cases hM : idx1 % 12 < idx2 % 12
    · omega
    · have hMeq : idx1 % 12 = idx2 % 12 := by omega
      rw [hYeq, hMeq]
      omega

/-- An earlier `deed_or_other_instrument` always retains its priority against any later document. -/
theorem cap128_holds_instrument_always_true (first second : DocumentInput)
    (firstDay secondDay : YMD) (hInst : first.docType = .deedOrOtherInstrument) :
    holds first firstDay second secondDay = true := by
  simp [holds, hInst]

/-- Being in force with the statutory waiting period implies being shown in force at the registry
    on the same day (zero waiting period). -/
theorem cap128_in_force_at_registry_monotone (d : DocumentInput) (day : YMD)
    (hIn : inForce d day false = true) :
    inForce d day true = true := by
  unfold inForce at hIn ⊢
  simp only [List.any_eq_true] at hIn ⊢
  obtain ⟨⟨s, e⟩, hMem, hSat⟩ := hIn
  refine ⟨(s, e), hMem, ?_⟩
  simp only [↓reduceIte, Bool.false_eq_true, decide_eq_true_eq, Bool.and_eq_true, Nat.add_zero] at hSat ⊢
  exact ⟨Nat.le_trans (Nat.le_add_right _ _) hSat.1, hSat.2⟩

/-- For any registered non-instrument document, `registrationLapsesAfter` is exactly 60 months
    (5 years, s. 17) after its last registration date. -/
theorem cap128_registration_lapses_eq_add_60_months (holDays : List Nat) (coveredYears : List Nat)
    (asOf? latest? : Option YMD) (d : DocumentInput) (reg : YMD)
    (hNotInst : d.docType ≠ .deedOrOtherInstrument) (hReg : d.registered? = some reg) :
    (buildInitialRow holDays coveredYears asOf? latest? d).registrationLapsesAfter? =
      some (addMonths (lastRegDate reg d.later) registrationLastsMonths) := by
  unfold buildInitialRow
  have hBeq : (d.docType == .deedOrOtherInstrument) = false := beq_false_of_ne hNotInst
  simp [hBeq, hReg]

/-- Honest tier step-down for `priority`: returns Tier 1 iff any of the 5 ambiguity/gap/near-miss
    lists is non-empty, else Tier 3. -/
theorem cap128_priority_tier_stepdown_honesty (doubtful unchecked aged overtaken exposed : List Nat) :
    (priorityTier doubtful unchecked aged overtaken exposed = .tier1OfficialVectors ↔
      doubtful ≠ [] ∨ unchecked ≠ [] ∨ aged ≠ [] ∨ overtaken ≠ [] ∨ exposed ≠ []) ∧
    (priorityTier doubtful unchecked aged overtaken exposed = .tier3Lean4Proved ↔
      doubtful = [] ∧ unchecked = [] ∧ aged = [] ∧ overtaken = [] ∧ exposed = []) := by
  unfold priorityTier
  cases doubtful <;> cases unchecked <;> cases aged <;> cases overtaken <;> cases exposed <;> simp

/-- Strict chronological order of the Cap. 128B fee phases (1997, 2025, 2026, 2027) and
    e-lodgement commencement (4 October 2027). -/
theorem cap128b_phase_cutoff_order :
    feeLawFrom.toKey < phase1Cutoff.toKey ∧
      phase1Cutoff.toKey < phase2Cutoff.toKey ∧
      phase2Cutoff.toKey < phase3Cutoff.toKey ∧
      phase3Cutoff.toKey < eLodgementFrom.toKey := by
  decide

/-- `phaseIndexFor` is monotonically non-decreasing in date order and bounded by `3`. -/
theorem cap128b_phase_index_monotone (d₁ d₂ : YMD) (h : d₁.toKey ≤ d₂.toKey) :
    phaseIndexFor d₁ ≤ phaseIndexFor d₂ ∧ phaseIndexFor d₂ ≤ 3 := by
  have h12 : phase1Cutoff.toKey < phase2Cutoff.toKey := cap128b_phase_cutoff_order.2.1
  have h23 : phase2Cutoff.toKey < phase3Cutoff.toKey := cap128b_phase_cutoff_order.2.2.1
  unfold phaseIndexFor
  dsimp only
  by_cases a3 : d₁.toKey ≥ phase3Cutoff.toKey
  · have b3 : d₂.toKey ≥ phase3Cutoff.toKey := by omega
    simp [a3, b3]
  · by_cases a2 : d₁.toKey ≥ phase2Cutoff.toKey
    · have b2 : d₂.toKey ≥ phase2Cutoff.toKey := by omega
      by_cases b3 : d₂.toKey ≥ phase3Cutoff.toKey <;> simp [a3, a2, b3, b2]
    · by_cases a1 : d₁.toKey ≥ phase1Cutoff.toKey
      · have b1 : d₂.toKey ≥ phase1Cutoff.toKey := by omega
        by_cases b3 : d₂.toKey ≥ phase3Cutoff.toKey
        · simp [a3, a2, a1, b3]
        · by_cases b2 : d₂.toKey ≥ phase2Cutoff.toKey <;> simp [a3, a2, a1, b3, b2, b1]
      · by_cases b3 : d₂.toKey ≥ phase3Cutoff.toKey
        · simp [a3, a2, a1, b3]
        · by_cases b2 : d₂.toKey ≥ phase2Cutoff.toKey
          · simp [a3, a2, a1, b3, b2]
          · by_cases b1 : d₂.toKey ≥ phase1Cutoff.toKey <;> simp [a3, a2, a1, b3, b2, b1]

private theorem phaseByIndex_ge3 (n : Nat) (h : n ≥ 3) : phaseByIndex n = phase3 := by
  match n with
  | 0 | 1 | 2 => omega
  | _ + 3 => rfl

/-- Every phased Cap. 128B fee column is monotonically non-decreasing across phases 0..3,
    and item 1(a) is strictly below item 1(b) in every phase. -/
theorem cap128b_phase_fees_monotone (i j : Nat) (h : i ≤ j) :
    (phaseByIndex i).item1aCents ≤ (phaseByIndex j).item1aCents ∧
      (phaseByIndex i).item1bCents ≤ (phaseByIndex j).item1bCents ∧
      (phaseByIndex i).items235Cents ≤ (phaseByIndex j).items235Cents ∧
      (phaseByIndex i).item6Cents ≤ (phaseByIndex j).item6Cents ∧
      (phaseByIndex i).item1aCents < (phaseByIndex i).item1bCents := by
  by_cases hi0 : i = 0
  · subst hi0
    by_cases hj0 : j = 0
    · subst hj0; decide
    · by_cases hj1 : j = 1
      · subst hj1; decide
      · by_cases hj2 : j = 2
        · subst hj2; decide
        · rw [phaseByIndex_ge3 j (by omega)]; decide
  · by_cases hi1 : i = 1
    · subst hi1
      by_cases hj1 : j = 1
      · subst hj1; decide
      · by_cases hj2 : j = 2
        · subst hj2; decide
        · rw [phaseByIndex_ge3 j (by omega)]; decide
    · by_cases hi2 : i = 2
      · subst hi2
        by_cases hj2 : j = 2
        · subst hj2; decide
        · rw [phaseByIndex_ge3 j (by omega)]; decide
      · rw [phaseByIndex_ge3 i (by omega), phaseByIndex_ge3 j (by omega)]; decide

/-- Receiving a paper document after 1.30 p.m. shifts counting to the next day and never
    decreases the fee (whenever `receivedDate.toKey ≤ (addDays receivedDate 1).toKey`). -/
theorem cap128b_after_130_pm_never_decreases_fee (inp : FeeInput)
    (hNext : inp.receivedDate.toKey ≤ (addDays inp.receivedDate 1).toKey) :
    (evalStandardFeeCore { inp with after130Pm := false }).feeCents ≤
      (evalStandardFeeCore { inp with after130Pm := true }).feeCents := by
  have hIdx := (cap128b_phase_index_monotone inp.receivedDate (addDays inp.receivedDate 1) hNext).1
  have hFees := cap128b_phase_fees_monotone (phaseIndexFor inp.receivedDate)
    (phaseIndexFor (addDays inp.receivedDate 1)) hIdx
  unfold evalStandardFeeCore feeSumFor
  dsimp only
  cases inp.feeType
  · dsimp only
    by_cases hLow : !inp.nominal && decide (inp.considerationCents ≤ considerationLimitCents)
    · simp only [hLow, ↓reduceIte]
      exact hFees.1
    · simp only [hLow, ↓reduceIte]
      exact hFees.2.1
  · exact hFees.2.2.1
  · exact hFees.2.2.1
  · simp
  · exact hFees.2.2.1
  · exact Nat.mul_le_mul_left _ hFees.2.2.2.1
  · exact hFees.2.2.1

/-- Exact HK$750,000 cliff for Schedule item 1, and nominal-consideration higher-fee & refund test. -/
theorem cap128b_item1_threshold_and_nominal (inp : FeeInput)
    (hItem1 : inp.feeType = .transferMortgageOrRelease) :
    let r := evalStandardFeeCore inp
    let now := phaseByIndex (phaseIndexFor (if inp.after130Pm then addDays inp.receivedDate 1 else inp.receivedDate))
    (inp.nominal = false ∧ inp.considerationCents ≤ considerationLimitCents →
      r.scheduleItem = "1(a)" ∧ r.feeCents = now.item1aCents ∧ r.possibleRefundCents? = none) ∧
    (inp.nominal = false ∧ considerationLimitCents < inp.considerationCents →
      r.scheduleItem = "1(b)" ∧ r.feeCents = now.item1bCents ∧ r.possibleRefundCents? = none) ∧
    (inp.nominal = true →
      r.scheduleItem = "1(b)" ∧ r.feeCents = now.item1bCents ∧
      (∀ w, inp.propertyValue? = some w →
        r.possibleRefundCents? = some (if w ≤ considerationLimitCents then now.item1bCents - now.item1aCents else 0))) := by
  unfold evalStandardFeeCore feeSumFor
  simp only [hItem1]
  refine ⟨?_, ?_, ?_⟩
  · intro ⟨hN, hLe⟩
    simp [hN, hLe]
  · intro ⟨hN, hGt⟩
    have hNotLe : ¬ inp.considerationCents ≤ considerationLimitCents := Nat.not_le_of_gt hGt
    simp [hN, hNotLe]
  · intro hN
    refine ⟨by simp [hN], by simp [hN], ?_⟩
    intro w hW
    simp [hN, hW]

/-- Schedule item 4 (deed of mutual covenant) is unchanged across all fee phases and has no
    `feePeriodFrom`, `nextChangeDate`, or `feeAfterNextChangeCents`. -/
theorem cap128b_item4_dmc_invariant_across_phases (inp : FeeInput)
    (hItem4 : inp.feeType = .deedOfMutualCovenant) :
    let r := evalStandardFeeCore inp
    (inp.propertyUnits ≤ item4UnitLimit → r.scheduleItem = "4(a)" ∧ r.feeCents = item4UpToLimitCents) ∧
    (item4UnitLimit < inp.propertyUnits → r.scheduleItem = "4(b)" ∧ r.feeCents = item4AboveLimitCents) ∧
    r.feePeriodFrom? = none ∧ r.nextChangeDate? = none ∧ r.feeAfterNextChangeCents? = none := by
  unfold evalStandardFeeCore feeSumFor
  simp only [hItem4]
  refine ⟨?_, ?_, by simp, by simp, by simp⟩
  · intro hLe; simp [hLe]
  · intro hGt
    have hNot : ¬ inp.propertyUnits ≤ item4UnitLimit := Nat.not_le_of_gt hGt
    simp [hNot]

/-- Schedule item 6 rounds mortgage transfers up to whole lots of 100 and is monotone in count. -/
theorem cap128b_item6_lot_rounding_exact (inp : FeeInput) (c₁ c₂ : Nat)
    (hItem6 : inp.feeType = .transferOfMortgages) (hPos : 1 ≤ c₁) (hLe : c₁ ≤ c₂) :
    let lots1 := (c₁ + item6MortgagesPerUnit - 1) / item6MortgagesPerUnit
    c₁ ≤ lots1 * item6MortgagesPerUnit ∧
      (lots1 - 1) * item6MortgagesPerUnit < c₁ ∧
      (evalStandardFeeCore { inp with mortgagesTransferred := c₁ }).feeCents ≤
        (evalStandardFeeCore { inp with mortgagesTransferred := c₂ }).feeCents := by
  dsimp only
  have hMod : c₁ ≤ (c₁ + item6MortgagesPerUnit - 1) / item6MortgagesPerUnit * item6MortgagesPerUnit := by
    unfold item6MortgagesPerUnit
    omega
  have hTight : ((c₁ + item6MortgagesPerUnit - 1) / item6MortgagesPerUnit - 1) * item6MortgagesPerUnit < c₁ := by
    unfold item6MortgagesPerUnit
    omega
  have hDivLe : (c₁ + item6MortgagesPerUnit - 1) / item6MortgagesPerUnit ≤
      (c₂ + item6MortgagesPerUnit - 1) / item6MortgagesPerUnit := by
    exact Nat.div_le_div_right (by omega)
  refine ⟨hMod, hTight, ?_⟩
  unfold evalStandardFeeCore feeSumFor
  simp only [hItem6]
  exact Nat.mul_le_mul_right _ hDivLe

/-- Electronic lodgement fees appear iff `receivedDate ≥ 2027-10-04` and are strictly cheaper
    than phase-3 paper fees for every non-withheld registration type (with `mortgagesTransferred ≥ 1`). -/
theorem cap128b_e_lodgement_strictly_cheaper_and_cutoff (inp : FeeInput)
    (hNotItem7 : inp.feeType ≠ .withheldDocumentReturned) (hMort : 1 ≤ inp.mortgagesTransferred) :
    let r := evalStandardFeeCore inp
    (r.eLodgementFeeCents?.isSome = true ↔ eLodgementFrom.toKey ≤ inp.receivedDate.toKey) ∧
    (∀ ef, r.eLodgementFeeCents? = some ef →
      ef < (feeSumFor inp.feeType inp.nominal inp.considerationCents inp.propertyUnits
        inp.mortgagesTransferred phase3 item4UpToLimitCents item4AboveLimitCents).1) := by
  unfold evalStandardFeeCore
  dsimp only
  constructor
  · by_cases hE : eLodgementFrom.toKey ≤ inp.receivedDate.toKey <;> simp [hE]
  · intro ef hEf
    by_cases hE : eLodgementFrom.toKey ≤ inp.receivedDate.toKey
    · simp only [hE, ↓reduceIte, Option.some.injEq] at hEf
      subst hEf
      cases hFt : inp.feeType with
      | transferMortgageOrRelease =>
        unfold feeSumFor
        by_cases hLow : !inp.nominal && decide (inp.considerationCents ≤ considerationLimitCents) <;>
          simp [hLow, eLodgementPhase, phase3]
      | agreementForSaleOrMortgage => simp [feeSumFor, eLodgementPhase, phase3]
      | lease => simp [feeSumFor, eLodgementPhase, phase3]
      | deedOfMutualCovenant =>
        unfold feeSumFor
        by_cases hU : inp.propertyUnits ≤ item4UnitLimit <;>
          simp [hU, eLodgementItem4UpToCents, eLodgementItem4AboveCents, item4UpToLimitCents, item4AboveLimitCents]
      | courtProbateOrOther => simp [feeSumFor, eLodgementPhase, phase3]
      | transferOfMortgages =>
        unfold feeSumFor
        have hLotsPos : 0 < (inp.mortgagesTransferred + item6MortgagesPerUnit - 1) / item6MortgagesPerUnit := by
          unfold item6MortgagesPerUnit
          omega
        simp only [eLodgementPhase, phase3]
        exact Nat.mul_lt_mul_of_pos_left (by decide) hLotsPos
      | withheldDocumentReturned => exact absurd hFt hNotItem7
    · simp [hE] at hEf

/-- Schedule item 7 charges HK$200 per 28-day period (or part), starting on the collection day,
    with `diff = toDayNum received - toDayNum collected`. -/
theorem cap128b_item7_periods_and_fee_exact (collected received : YMD) :
    let r := evalWithheldFeeCore collected received
    let diff := toDayNum received - toDayNum collected
    1 ≤ r.periodsOf28Days ∧
      r.feeCents = r.periodsOf28Days * item7CentsPerPeriod ∧
      diff < r.periodsOf28Days * item7PeriodDays ∧
      (r.periodsOf28Days - 1) * item7PeriodDays ≤ diff ∧
      r.lastDayAtThisFee = addDays collected (r.periodsOf28Days * item7PeriodDays - 1) := by
  unfold evalWithheldFeeCore item7PeriodDays item7CentsPerPeriod
  dsimp only
  refine ⟨by omega, rfl, by omega, by omega, rfl⟩

/-- Returning a withheld document later never decreases its 28-day period count or item 7 fee. -/
theorem cap128b_item7_fee_monotone (collected r₁ r₂ : YMD) (h : toDayNum r₁ ≤ toDayNum r₂) :
    (evalWithheldFeeCore collected r₁).periodsOf28Days ≤ (evalWithheldFeeCore collected r₂).periodsOf28Days ∧
      (evalWithheldFeeCore collected r₁).feeCents ≤ (evalWithheldFeeCore collected r₂).feeCents := by
  unfold evalWithheldFeeCore
  dsimp only
  have hDiv : (toDayNum r₁ - toDayNum collected) / item7PeriodDays ≤
      (toDayNum r₂ - toDayNum collected) / item7PeriodDays := Nat.div_le_div_right (by omega)
  exact ⟨by omega, Nat.mul_le_mul_right _ (by omega)⟩

/-- Honest tier step-down for item 7: returns Tier 1 iff `periods > 1` and `diff % 28 = 0`,
    else Tier 3. -/
theorem cap128b_item7_tier_stepdown_honesty (diffDays : Nat) :
    (withheldTier diffDays = .tier1OfficialVectors ↔
      diffDays / item7PeriodDays + 1 > 1 ∧ diffDays % item7PeriodDays = 0) ∧
    (withheldTier diffDays = .tier3Lean4Proved ↔
      ¬ (diffDays / item7PeriodDays + 1 > 1 ∧ diffDays % item7PeriodDays = 0)) := by
  unfold withheldTier
  dsimp only
  by_cases h : diffDays / item7PeriodDays + 1 > 1 ∧ diffDays % item7PeriodDays = 0
  · have hCond : (decide (diffDays / item7PeriodDays + 1 > 1) && (diffDays % item7PeriodDays == 0)) = true := by
      simp [h.1, h.2]
    rw [hCond]
    refine ⟨⟨fun _ => h, fun _ => rfl⟩, ⟨fun hc => ?_, fun hn => absurd h hn⟩⟩
    cases hc
  · have hCond : (decide (diffDays / item7PeriodDays + 1 > 1) && (diffDays % item7PeriodDays == 0)) = false := by
      cases h1 : decide (diffDays / item7PeriodDays + 1 > 1) <;>
        cases h2 : (diffDays % item7PeriodDays == 0) <;> simp_all
    rw [hCond]
    refine ⟨⟨fun hc => ?_, fun hp => absurd hp h⟩, ⟨fun _ => h, fun _ => rfl⟩⟩
    cases hc

/-! ## Strict CLI Input Parsers & JSON Serialization -/

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {s}"

private def parseOptBoolStrict (field s : String) : Except String (Option Bool) :=
  if s == "-" then .ok none
  else do
    let b ← parseBoolStrict field s
    .ok (some b)

private def parseNatBounded (field s : String) (lo hi : Nat) : Except String Nat :=
  if s.isEmpty || !s.all Char.isDigit || (s.length > 1 && s.startsWith "0") then
    .error s!"Invalid integer for {field}: {s}"
  else
    match s.toNat? with
    | some n =>
      if n ≥ lo && n ≤ hi then .ok n
      else .error s!"{field} out of range [{lo}, {hi}]: {n}"
    | none => .error s!"Invalid integer for {field}: {s}"

private def parseOptNatBounded (field s : String) (lo hi : Nat) : Except String (Option Nat) :=
  if s == "-" then .ok none
  else do
    let n ← parseNatBounded field s lo hi
    .ok (some n)

private def parseIsoStrict (field s : String) (loKey? : Option Nat := none)
    (hiKey? : Option Nat := none) : Except String YMD :=
  match parseISO s with
  | none => .error s!"Invalid ISO date for {field}: {s}"
  | some d =>
    if d.toISO != s then
      .error s!"{field} must use canonical YYYY-MM-DD: {s}"
    else
      match loKey?, hiKey? with
      | some lo, some hi =>
        if d.toKey < lo || d.toKey > hi then .error s!"{field} out of range: {s}"
        else .ok d
      | some lo, none =>
        if d.toKey < lo then .error s!"{field} is before minimum allowed date: {s}"
        else .ok d
      | none, some hi =>
        if d.toKey > hi then .error s!"{field} is after maximum allowed date: {s}"
        else .ok d
      | none, none => .ok d

private def parseOptIsoStrict (field s : String) (loKey? : Option Nat := none)
    (hiKey? : Option Nat := none) : Except String (Option YMD) :=
  if s == "-" then .ok none
  else do
    let d ← parseIsoStrict field s loKey? hiKey?
    .ok (some d)

private def parseIsoCsvStrict (field s : String) (maxItems : Nat)
    (loKey? : Option Nat := none) (hiKey? : Option Nat := none) : Except String (List YMD) :=
  if s == "-" then .ok []
  else do
    let parts := s.splitOn ","
    if parts.length > maxItems then
      throw s!"{field} must be a list of at most {maxItems} dates."
    parts.mapM (fun tok => parseIsoStrict field tok loKey? hiKey?)

private def parseYearsCsvStrict (s : String) : Except String (List Nat) :=
  if s == "-" then .ok []
  else do
    let parts := s.splitOn ","
    if parts.length > 200 then
      throw "covered_years must be a list of at most 200 years."
    parts.mapM (fun tok =>
      if tok.length != 4 then .error s!"Invalid year: {tok}"
      else parseNatBounded "covered_years" tok 1900 2100)

private def checkStrictlyIncreasing (after : YMD) : List YMD → Bool
  | [] => true
  | d :: rest => decide (after.toKey < d.toKey) && checkStrictlyIncreasing d rest

private def parseDocuments (numDocs : Nat) (tokens : List String) :
    Except String (List DocumentInput × List String) := do
  let mut rem := tokens
  let mut out : List DocumentInput := []
  for i in List.range numDocs do
    let pos := i + 1
    match rem with
    | typeStr :: madeStr :: regStr :: laterStr :: tail =>
      let dt ←
        match parseDocType typeStr with
        | some v => .ok v
        | none => .error s!"Invalid document type: {typeStr}"
      let made? ← parseOptIsoStrict "document_date" madeStr
        (some priorityLawFrom.toKey) (some lastAllowedDate.toKey)
      let reg? ← parseOptIsoStrict "registration_date" regStr
        (some priorityLawFrom.toKey) (some lastAllowedDate.toKey)
      if made?.isNone && !dt.isNextDay then
        throw s!"Document {pos} needs document_date."
      match made?, reg? with
      | some m, some r =>
        if r.toKey < m.toKey then
          throw s!"Document {pos} has a registration_date before its document_date."
      | _, _ => pure ()
      let later ← parseIsoCsvStrict "later_registration_dates" laterStr maxLaterDates
        (some priorityLawFrom.toKey) (some lastAllowedDate.toKey)
      if !later.isEmpty && (dt == .deedOrOtherInstrument || reg?.isNone) then
        throw s!"Document {pos}: later_registration_dates needs registration_date, and does not apply to deed_or_other_instrument."
      match reg? with
      | some r =>
        if !checkStrictlyIncreasing r later then
          throw s!"Document {pos} must list later_registration_dates in order, all after registration_date."
      | none => pure ()
      out := out ++ [{
        position := pos
        docType := dt
        made? := made?
        registered? := reg?
        later := later
      }]
      rem := tail
    | _ => throw s!"Not enough tokens for document {pos}."
  .ok (out, rem)

private def jOptYmd : Option YMD → String
  | some d => jStr d.toISO
  | none => "null"

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def jOrder : Option (List (List Nat)) → String
  | none => "null"
  | some groups => jArr (groups.map (fun g => jArr (g.map jNat)))

private def jPairs : Option (List PairOrder) → String
  | none => "null"
  | some ps =>
    jArr (ps.map (fun po =>
      jObj [
        ("documents", jArr [jNat po.p, jNat po.q]),
        ("first", jOptNat po.first?)
      ]))

private def jPriorityRow (r : PriorityRow) : String :=
  jObj [
    ("position", jNat r.position),
    ("type", jStr r.docType.toSlug),
    ("document_date", jOptYmd r.made?),
    ("registration_date", jOptYmd r.registered?),
    ("last_day_to_relate_back", jOptYmd r.lastDayToRelateBack?),
    ("last_open_day_to_relate_back", jOptYmd r.lastOpenDayToRelateBack?),
    ("registered_within_one_month", jOptBool r.registeredWithinOneMonth?),
    ("priority_date", jOptYmd r.priorityDate?),
    ("priority_from", jStr r.priorityFrom.toSlug),
    ("section", jStr r.sectionStr),
    ("rank", jOptNat r.rank?),
    ("tied_with", jArr (r.tiedWith.map jNat)),
    ("registration_in_force", jOptBool r.registrationInForce?),
    ("registration_lapses_after", jOptYmd r.registrationLapsesAfter?),
    ("last_open_day_to_re_register", jOptYmd r.lastOpenDayToReRegister?)
  ]

/--
  CLI (priority):
  `hk-rules cap128-land-registration priority <assessment_date|-> <holidays_csv|-> <covered_years_csv|-> <num_docs> (<type> <doc_date|-> <reg_date|-> <later_csv|->)*`
-/
private def evalPriorityCli (args : List String) : Except String String :=
  match args with
  | asOfStr :: holCsv :: covCsv :: numDocsStr :: rest => do
    let asOf? ← parseOptIsoStrict "assessment_date" asOfStr
      (some priorityLawFrom.toKey) (some lastAllowedDate.toKey)
    let hols ← parseIsoCsvStrict "holidays" holCsv 2000
    let holDays := hols.map toDayNum
    let coveredYears ← parseYearsCsvStrict covCsv
    let numDocs ← parseNatBounded "documents" numDocsStr 1 maxDocuments
    let (docs, leftover) ← parseDocuments numDocs rest
    if !leftover.isEmpty then
      throw s!"Unexpected trailing arguments: {leftover.length}"
    let given := collectGivenDates docs
    match asOf?, maxYmdOpt given with
    | some asOf, some maxD =>
      if maxD.toKey > asOf.toKey then
        throw "assessment_date is before a date given for one of the documents."
    | _, _ => pure ()
    let r := evalPriorityCore holDays coveredYears docs asOf?
    let theorems := if r.verificationTier == .tier3Lean4Proved then priorityLeanTheorems else []
    .ok (jObj [
      ("ok", jBool true),
      ("mode", jStr "priority"),
      ("rule_id", jStr ruleIdPriority),
      ("assessment_date", jOptYmd r.asOf?),
      ("documents", jArr (r.rows.map jPriorityRow)),
      ("priority_order", jOrder r.order?),
      ("order_between_pairs", jPairs r.pairs?),
      ("priority_order_if_extended", jOrder r.extended?),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (theorems.map jStr))
    ])
  | _ => .error "Usage: hk-rules cap128-land-registration priority <assessment_date|-> <holidays_csv|-> <covered_years_csv|-> <num_docs> <doc_tokens...>"

/--
  CLI (fee):
  `hk-rules cap128-land-registration fee <reg_type> <received_date> <after_130|-> <consideration_cents|-> <nominal|-> <property_value_cents|-> <property_units|-> <mortgages_transferred|-> <collected_date|->`
-/
private def evalFeeCli (args : List String) : Except String String :=
  match args with
  | [ftStr, recvStr, after130Str, consStr, nomStr, propValStr, unitsStr, mortStr, collStr] => do
    let ft ←
      match parseFeeType ftStr with
      | some v => .ok v
      | none => .error s!"Invalid registration_type: {ftStr}"
    let recv ← parseIsoStrict "received_date" recvStr
      (some feeLawFrom.toKey) (some lastAllowedDate.toKey)
    let after130? ← parseOptBoolStrict "received_after_1_30_pm" after130Str
    let cons? ← parseOptNatBounded "consideration_cents" consStr 0 maxCents
    let nom? ← parseOptBoolStrict "no_or_nominal_consideration" nomStr
    let propVal? ← parseOptNatBounded "property_value_cents" propValStr 0 maxCents
    let units? ← parseOptNatBounded "property_units" unitsStr 1 maxCount
    let mort? ← parseOptNatBounded "mortgages_transferred" mortStr 1 maxCount
    let coll? ← parseOptIsoStrict "collected_date" collStr
      (some item7LawFrom.toKey) (some lastAllowedDate.toKey)
    match ft with
    | .withheldDocumentReturned =>
      if after130?.isSome || cons?.isSome || nom?.isSome || propVal?.isSome ||
          units?.isSome || mort?.isSome then
        throw "Inapplicable fields for withheld_document_returned."
      match coll? with
      | none => throw "withheld_document_returned needs collected_date."
      | some coll =>
        if coll.toKey > recv.toKey then
          throw "collected_date is after received_date."
        let r := evalWithheldFeeCore coll recv
        let theorems := if r.verificationTier == .tier3Lean4Proved then withheldFeeLeanTheorems else []
        .ok (jObj [
          ("ok", jBool true),
          ("mode", jStr "fee"),
          ("rule_id", jStr ruleIdFee),
          ("registration_type", jStr ft.toSlug),
          ("schedule_item", jStr "7"),
          ("received_date", jStr r.receivedDate.toISO),
          ("periods_of_28_days", jNat r.periodsOf28Days),
          ("fee_cents", jNat r.feeCents),
          ("last_day_at_this_fee", jStr r.lastDayAtThisFee.toISO),
          ("verification_tier", jStr r.verificationTier.toSlug),
          ("lean_theorems", jArr (theorems.map jStr))
        ])
    | _ =>
      if coll?.isSome then
        throw s!"collected_date does not apply to {ft.toSlug}."
      let nominal := nom?.getD false
      let mut consideration := 0
      let mut units := 1
      let mut mort := 1
      let mut propValOut? : Option Nat := none
      match ft with
      | .transferMortgageOrRelease =>
        if units?.isSome || mort?.isSome then
          throw "Inapplicable fields for transfer_mortgage_or_release."
        if nominal == cons?.isSome then
          throw "Supply either consideration_cents or no_or_nominal_consideration: true."
        if propVal?.isSome && !nominal then
          throw "property_value_cents needs no_or_nominal_consideration: true."
        if !nominal then
          match cons? with
          | some c =>
            if c < nominalBelowCents then
              throw "consideration_cents is below HK$100."
            consideration := c
          | none => throw "consideration_cents is required."
        propValOut? := propVal?
      | .deedOfMutualCovenant =>
        if cons?.isSome || nom?.isSome || propVal?.isSome || mort?.isSome then
          throw "Inapplicable fields for deed_of_mutual_covenant."
        match units? with
        | some u => units := u
        | none => throw "deed_of_mutual_covenant needs property_units."
      | .transferOfMortgages =>
        if cons?.isSome || nom?.isSome || propVal?.isSome || units?.isSome then
          throw "Inapplicable fields for transfer_of_mortgages."
        match mort? with
        | some m => mort := m
        | none => throw "transfer_of_mortgages needs mortgages_transferred."
      | _ =>
        if cons?.isSome || nom?.isSome || propVal?.isSome || units?.isSome || mort?.isSome then
          throw s!"Inapplicable fields for {ft.toSlug}."
      let r := evalStandardFeeCore {
        feeType := ft
        receivedDate := recv
        after130Pm := after130?.getD false
        nominal := nominal
        considerationCents := consideration
        propertyValue? := propValOut?
        propertyUnits := units
        mortgagesTransferred := mort
      }
      .ok (jObj [
        ("ok", jBool true),
        ("mode", jStr "fee"),
        ("rule_id", jStr ruleIdFee),
        ("registration_type", jStr r.feeType.toSlug),
        ("schedule_item", jStr r.scheduleItem),
        ("received_date", jStr r.receivedDate.toISO),
        ("fee_cents", jNat r.feeCents),
        ("fee_period_from", jOptYmd r.feePeriodFrom?),
        ("e_lodgement_fee_cents", jOptNat r.eLodgementFeeCents?),
        ("possible_refund_cents", jOptNat r.possibleRefundCents?),
        ("next_change_date", jOptYmd r.nextChangeDate?),
        ("fee_after_next_change_cents", jOptNat r.feeAfterNextChangeCents?),
        ("verification_tier", jStr r.verificationTier.toSlug),
        ("lean_theorems", jArr (feeLeanTheorems.map jStr))
      ])
  | _ => .error "Usage: hk-rules cap128-land-registration fee <reg_type> <received_date> <after_130|-> <consideration_cents|-> <nominal|-> <property_value_cents|-> <property_units|-> <mortgages_transferred|-> <collected_date|->"

def evalCap128Cli (args : List String) : Except String String :=
  match args with
  | "priority" :: rest => evalPriorityCli rest
  | "fee" :: rest => evalFeeCli rest
  | _ => .error "Usage: hk-rules cap128-land-registration <priority|fee> ..."

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runCap128Cli (args : List String) : IO UInt32 :=
  runCli (evalCap128Cli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap128-land-registration", runCap128Cli)
]

end HKRules.Rules.Cap128.LandRegistration
