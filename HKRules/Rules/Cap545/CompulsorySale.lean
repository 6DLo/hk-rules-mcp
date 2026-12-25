/-
  HKRules.Rules.Cap545.CompulsorySale
  Clean-room formalization of Hong Kong Cap. 545 & Cap. 545A compulsory sale for redevelopment:
  - Regime routing across 1999-06-07, 2010-04-01 (Cap. 545A), and 2024-12-06 (Ord. No. 25 of 2024)
  - Undivided-share threshold classification (50/60/70-year age bands, 7 OZP designated areas,
    industrial buildings outside industrial zones aged 30+, every unit > 10% of total shares)
  - Exact common-denominator averaging for shared staircases (simple) and adjoining lots
    (area-weighted), cluster decomposition, s. 3(2)(a)-(d) & s. 3(2A) routing, and s. 3(2B)
    wholly-owned lot rules
  - Post-order time limits (3+3 month sale, 6/7-year redevelopment, 6-month occupation,
    14-day notices, and s. 4B owner-occupier stay eligibility)
  - Dated-schedule coverage guard (`covered_until` = 2027-03-31, annual_review)
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap545.CompulsorySale

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover

/-! ## Statutory Constants & Pinned Schedule -/

def maxLots : Nat := 16
def maxPairs : Nat := 120
def maxBuildings : Nat := 20
def maxShares : Nat := 1000000000
def maxArea : Nat := 10000000000
def maxLotsInOrder : Nat := 1000

def lawFromDate : YMD := { year := 1999, month := 6, day := 7 }
def lowerPercentCutoff : YMD := { year := 2010, month := 4, day := 1 }
def amendment2024Cutoff : YMD := { year := 2024, month := 12, day := 6 }
def lastAllowedDate : YMD := { year := 2090, month := 12, day := 31 }
def scheduleCoveredUntil : YMD := { year := 2027, month := 3, day := 31 }

def cap545DatedSchedule : DatedSchedule := {
  coveredFrom? := none
  coveredUntil := scheduleCoveredUntil
  coverageKind := .annualReview
}

def generalPercent : Nat := 90
def minPercentInEachAveragedLot : Nat := 65
def largeUnitPercent : Nat := 10
def industrialMinYears : Nat := 30
def ageGroundWaiverMinYears : Nat := 50

def saleMonths : Nat := 3
def furtherSaleMonths : Nat := 3
def redevYearsOneLot : Nat := 6
def redevYearsMoreLots : Nat := 7
def occupationMonths : Nat := 6
def ownerOccupierMinMonths : Nat := 3
def noticeDays : Nat := 14

def ruleIdApplication : String := "cap545.application_threshold"
def ruleIdAfterOrder : String := "cap545.after_order"
def sectionAfterOrder : String := "Cap. 545 ss. 4B, 5(4), 7(6), 8 and 9 and Sch. 3"

def applicationLeanTheorems : List String := [
  "HKRules.Rules.Cap545.CompulsorySale.cap545_regime_cutoff_order",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_lot_percent_bounds",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_designated_area_le_elsewhere",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_pre_amendment_plan_irrelevant",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_more_shares_needed_exact",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_lot_enough_monotone",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_large_unit_uses_total_not_base",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_average_bounds_and_met_implies_le",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_average_met_monotone_owned",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_single_lot_met_iff",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_application_result_invariants",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_application_tier_stepdown_honesty"
]

def afterOrderLeanTheorems : List String := [
  "HKRules.Rules.Cap545.CompulsorySale.cap545_redevelopment_years_exact",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_sale_in_time_partition",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_sale_late_suppresses_post_sale_dates",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_owner_occupier_can_stay_iff",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_notify_dates_equal_14_days",
  "HKRules.Rules.Cap545.CompulsorySale.cap545_after_order_tier_stepdown_honesty"
]

/-! ## Domain Types & Regimes -/

inductive PlanArea where
  | none
  | sh3_34
  | sh5_31
  | sk2_24
  | sk3_36
  | sk5_39
  | sk10_30
  | stw_35
  deriving Repr, DecidableEq

def PlanArea.isDesignated : PlanArea → Bool
  | .none => false
  | _ => true

def PlanArea.toSlug : PlanArea → String
  | .none => "none"
  | .sh3_34 => "S/H3/34"
  | .sh5_31 => "S/H5/31"
  | .sk2_24 => "S/K2/24"
  | .sk3_36 => "S/K3/36"
  | .sk5_39 => "S/K5/39"
  | .sk10_30 => "S/K10/30"
  | .stw_35 => "S/TW/35"

def parsePlanArea : String → Option PlanArea
  | "none" => some .none
  | "S/H3/34" => some .sh3_34
  | "S/H5/31" => some .sh5_31
  | "S/K2/24" => some .sk2_24
  | "S/K3/36" => some .sk3_36
  | "S/K5/39" => some .sk5_39
  | "S/K10/30" => some .sk10_30
  | "S/TW/35" => some .stw_35
  | _ => none

inductive IndustrialKind where
  | notIndustrial
  | inIndustrialZone
  | outsideIndustrialZone
  deriving Repr, DecidableEq

def IndustrialKind.toSlug : IndustrialKind → String
  | .notIndustrial => "not_industrial"
  | .inIndustrialZone => "in_industrial_zone"
  | .outsideIndustrialZone => "outside_industrial_zone"

def parseIndustrialKind : String → Option IndustrialKind
  | "not_industrial" => some .notIndustrial
  | "in_industrial_zone" => some .inIndustrialZone
  | "outside_industrial_zone" => some .outsideIndustrialZone
  | _ => none

inductive RouteKind where
  | singleLot
  | majorityOwnedLots
  | staircaseConnectedLots
  | adjoiningLots
  | mixedLots
  | additionalLots
  deriving Repr, DecidableEq

def RouteKind.toSlug : RouteKind → String
  | .singleLot => "single_lot"
  | .majorityOwnedLots => "majority_owned_lots"
  | .staircaseConnectedLots => "staircase_connected_lots"
  | .adjoiningLots => "adjoining_lots"
  | .mixedLots => "mixed_lots"
  | .additionalLots => "additional_lots"

def RouteKind.sectionCode : RouteKind → String
  | .singleLot => "3(1)"
  | .majorityOwnedLots => "3(2)(a)"
  | .staircaseConnectedLots => "3(2)(b)"
  | .adjoiningLots => "3(2)(c)"
  | .mixedLots => "3(2)(d)"
  | .additionalLots => "3(2A)"

def RouteKind.mustRedevelopAsOneSite : RouteKind → Bool
  | .adjoiningLots | .mixedLots | .additionalLots => true
  | _ => false

structure AgeBand where
  low : Nat
  below? : Option Nat
  designatedPercent : Nat
  elsewherePercent : Nat
  deriving Repr, DecidableEq

structure Regime where
  fromDate : YMD
  largeUnit? : Option Nat
  industrial? : Option Nat
  ageBands : List AgeBand
  areaAveraging : Bool
  deriving Repr, DecidableEq

def regime1999 : Regime := {
  fromDate := lawFromDate
  largeUnit? := none
  industrial? := none
  ageBands := []
  areaAveraging := false
}

def regime2010 : Regime := {
  fromDate := lowerPercentCutoff
  largeUnit? := some 80
  industrial? := some 80
  ageBands := [{ low := 50, below? := none, designatedPercent := 80, elsewherePercent := 80 }]
  areaAveraging := false
}

def regime2024 : Regime := {
  fromDate := amendment2024Cutoff
  largeUnit? := some 80
  industrial? := some 70
  ageBands := [
    { low := 50, below? := some 60, designatedPercent := 70, elsewherePercent := 80 },
    { low := 60, below? := some 70, designatedPercent := 65, elsewherePercent := 70 },
    { low := 70, below? := none, designatedPercent := 65, elsewherePercent := 65 }
  ]
  areaAveraging := true
}

def regimeFor (d : YMD) : Regime :=
  if d.toKey ≥ amendment2024Cutoff.toKey then regime2024
  else if d.toKey ≥ lowerPercentCutoff.toKey then regime2010
  else regime1999

/-! ## Calendar Arithmetic -/

def addYearsWithLeap (d : YMD) (years leapMonth leapDay : Nat) : YMD :=
  let ty := d.year + years
  if d.month == 2 && d.day == 29 && !isLeapYear ty then
    { year := ty, month := leapMonth, day := leapDay }
  else
    { year := ty, month := d.month, day := d.day }

def addMonths (d : YMD) (months : Nat) : YMD :=
  let index := d.year * 12 + (d.month - 1) + months
  let year := index / 12
  let month := index % 12 + 1
  { year := year, month := month, day := min d.day (daysInMonth year month) }

def subMonths (d : YMD) (months : Nat) : YMD :=
  let index := d.year * 12 + (d.month - 1) - months
  let year := index / 12
  let month := index % 12 + 1
  { year := year, month := month, day := min d.day (daysInMonth year month) }

def isAgedAtLeast (permit : YMD) (years : Nat) (day : YMD) : Bool :=
  decide ((addYearsWithLeap permit years 3 1).toKey ≤ day.toKey)

private def minYmdList : List YMD → Option YMD
  | [] => none
  | x :: xs =>
    some (xs.foldl (fun acc y => if y.toKey < acc.toKey then y else acc) x)

private def maxYmdList : List YMD → Option YMD
  | [] => none
  | x :: xs =>
    some (xs.foldl (fun acc y => if acc.toKey < y.toKey then y else acc) x)

/-! ## Lot Input, Classification & Exact Share Math -/

structure LotInput where
  number : Nat
  owned : Nat
  total : Nat
  commonParts : Nat
  smallest : Nat
  permits : List YMD
  everyBuildingHasPermit : Bool
  plan : PlanArea
  industrial : IndustrialKind
  area? : Option Nat
  stairs? : Option Nat
  deriving Repr, DecidableEq

def LotInput.base (l : LotInput) : Nat :=
  l.total - l.commonParts

def ageBandLabel (b : AgeBand) : String :=
  match b.below? with
  | some hi => s!"age_{b.low}_to_{hi - 1}"
  | none => s!"age_{b.low}_or_more"

def minPercentDefault (classes : List (String × Nat)) : Nat :=
  match classes with
  | [] => generalPercent
  | (_, p) :: rest => rest.foldl (fun acc (_, q) => min acc q) p

def largeUnitClass (r : Regime) (total smallest : Nat) : List (String × Nat) :=
  match r.largeUnit? with
  | some p => if smallest * 100 > total * largeUnitPercent then [("every_unit_over_10_percent", p)] else []
  | none => []

def industrialClass (r : Regime) (ind : IndustrialKind) (newest? : Option YMD) (day : YMD) :
    List (String × Nat) :=
  match newest?, r.industrial? with
  | some newest, some p =>
    if ind == .outsideIndustrialZone && isAgedAtLeast newest industrialMinYears day then
      [("industrial_outside_industrial_zone", p)]
    else []
  | _, _ => []

def evalAgeBandStep (plan : PlanArea) (newest? oldest? : Option YMD) (day : YMD)
    (acc : List (String × Nat) × Option Nat) (b : AgeBand) :
    List (String × Nat) × Option Nat :=
  let (accClasses, accBandNewest) := acc
  let pct := if plan.isDesignated then b.designatedPercent else b.elsewherePercent
  match newest?, oldest? with
  | some newest, some oldest =>
    let newestInLow := isAgedAtLeast newest b.low day
    let newestInBelow :=
      match b.below? with
      | some hi => isAgedAtLeast newest hi day
      | none => false
    if newestInLow && !newestInBelow then
      let oldestInBelow :=
        match b.below? with
        | some hi => isAgedAtLeast oldest hi day
        | none => false
      let nextClasses :=
        if !oldestInBelow then accClasses ++ [(ageBandLabel b, pct)] else accClasses
      (nextClasses, some pct)
    else
      (accClasses, accBandNewest)
  | _, _ => (accClasses, accBandNewest)

def evalAgeBands (bands : List AgeBand) (plan : PlanArea) (newest? oldest? : Option YMD) (day : YMD) :
    List (String × Nat) × Option Nat :=
  bands.foldl (evalAgeBandStep plan newest? oldest? day) ([], none)

structure ClassifiedLot where
  input : LotInput
  base : Nat
  classes : List String
  percent : Nat
  agedForWaiver : Bool
  enough : Bool
  allUnits : Bool
  whole : Bool
  ownedBps : Nat
  thresholdBps : Nat
  moreSharesNeededAlone : Nat
  hasMultiClassNote : Bool
  hasMixedAgeBandNote : Bool
  hasNoPermitNote : Bool
  deriving Repr, DecidableEq

def ceilDiv100 (n : Nat) : Nat :=
  (n + 99) / 100

def moreSharesNeeded (percent base owned : Nat) : Nat :=
  ceilDiv100 (percent * base) - owned

def isLotEnough (owned percent base : Nat) : Bool :=
  decide (owned * 100 ≥ percent * base)

def classifyLot (lot : LotInput) (r : Regime) (day : YMD) : ClassifiedLot :=
  let newest? := if lot.everyBuildingHasPermit then maxYmdList lot.permits else none
  let oldest? := if lot.everyBuildingHasPermit then minYmdList lot.permits else none
  let lu := largeUnitClass r lot.total lot.smallest
  let ind := industrialClass r lot.industrial newest? day
  let special := lu ++ ind
  let (ageClasses, bandNewest?) := evalAgeBands r.ageBands lot.plan newest? oldest? day
  let allClasses := special ++ ageClasses
  let pct := minPercentDefault allClasses
  let base := lot.base
  let enough := isLotEnough lot.owned pct base
  let allUnits := lot.owned == base
  let whole := allUnits && (base == lot.total)
  let agedWaiver :=
    match newest? with
    | some newest => isAgedAtLeast newest ageGroundWaiverMinYears day
    | none => false
  let multiNote := special.any (fun (_, p) => decide (p > pct))
  let mixedBandNote :=
    match bandNewest? with
    | some bp => decide (bp < pct)
    | none => false
  let noPermitNote := newest?.isNone && !r.ageBands.isEmpty
  {
    input := lot
    base := base
    classes := allClasses.map Prod.fst
    percent := pct
    agedForWaiver := agedWaiver
    enough := enough
    allUnits := allUnits
    whole := whole
    ownedBps := (lot.owned * 10000) / base
    thresholdBps := pct * 100
    moreSharesNeededAlone := moreSharesNeeded pct base lot.owned
    hasMultiClassNote := multiNote
    hasMixedAgeBandNote := mixedBandNote
    hasNoPermitNote := noPermitNote
  }

def ClassifiedLot.number (l : ClassifiedLot) : Nat := l.input.number
def ClassifiedLot.owned (l : ClassifiedLot) : Nat := l.input.owned
def ClassifiedLot.area? (l : ClassifiedLot) : Option Nat := l.input.area?
def ClassifiedLot.stairs? (l : ClassifiedLot) : Option Nat := l.input.stairs?
def ClassifiedLot.hasClasses (l : ClassifiedLot) : Bool := !l.classes.isEmpty
def ClassifiedLot.hasAnyNote (l : ClassifiedLot) : Bool :=
  l.hasMultiClassNote || l.hasMixedAgeBandNote || l.hasNoPermitNote

/-! ## Exact Common-Denominator Weighted Averaging -/

structure AverageResult where
  lots : List Nat
  method : String
  ownedBps : Nat
  thresholdBps : Nat
  met : Bool
  deriving Repr, DecidableEq

def baseProduct : List ClassifiedLot → Nat
  | [] => 1
  | l :: ls => l.base * baseProduct ls

def weightedOwnedSum (common : Nat) : List (ClassifiedLot × Nat) → Nat
  | [] => 0
  | (l, w) :: rest => w * l.owned * (common / l.base) + weightedOwnedSum common rest

def weightedNeededSum : List (Nat × Nat) → Nat
  | [] => 0
  | (w, p) :: rest => w * p + weightedNeededSum rest

def weightTotal : List Nat → Nat
  | [] => 0
  | w :: rest => w + weightTotal rest

def computeAverage (lots : List ClassifiedLot) (weights : List Nat) (percents : List Nat)
    (method : String) : AverageResult :=
  let common := baseProduct lots
  let owned := weightedOwnedSum common (lots.zip weights)
  let needed := weightedNeededSum (weights.zip percents)
  let size := weightTotal weights
  {
    lots := lots.map ClassifiedLot.number
    method := method
    ownedBps := (owned * 10000) / (common * size)
    thresholdBps := (needed * 100) / size
    met := decide (owned * 100 ≥ needed * common)
  }

private def listMaxNat : List Nat → Nat
  | [] => 0
  | x :: xs => xs.foldl max x

private def distinctSortedNats (xs : List Nat) : List Nat :=
  let dedup := xs.foldl (fun acc x => if acc.contains x then acc else x :: acc) []
  dedup.mergeSort (fun a b => decide (a ≤ b))

private def sortLotsByNumber (lots : List ClassifiedLot) : List ClassifiedLot :=
  lots.mergeSort (fun a b => decide (a.number ≤ b.number))

private def formatLotNames (nums : List Nat) : String :=
  String.intercalate ", " (nums.map toString)

private def belowStaircaseMsg (avg : AverageResult) : String :=
  s!"Lots {formatLotNames avg.lots} share a staircase, and the average owned in them is below {avg.thresholdBps / 100}%."

private def averageByArea (lots : List ClassifiedLot) : Option AverageResult :=
  let counted := lots.filter (fun l => l.hasClasses && l.area?.isSome)
  match counted with
  | [] => none
  | _ =>
    let weights := counted.map (fun l => l.area?.getD 0)
    let percents := counted.map (fun l => l.percent)
    some (computeAverage counted weights percents "weighted_by_area")

/-! ## Connected Components (Exact Order Matching Python `_clusters`) -/

private def hasPair (pairs : List (Nat × Nat)) (a b : Nat) : Bool :=
  pairs.any (fun (x, y) => (x == a && y == b) || (x == b && y == a))

private def expandCluster (pairs : List (Nat × Nat)) :
    Nat → List ClassifiedLot → List ClassifiedLot → List ClassifiedLot →
    List ClassifiedLot × List ClassifiedLot
  | 0, acc, _, left => (sortLotsByNumber acc, left)
  | _ + 1, acc, [], left => (sortLotsByNumber acc, left)
  | fuel + 1, acc, cur :: queue, left =>
    let beside := left.filter (fun other => hasPair pairs cur.number other.number)
    let remaining := left.filter (fun other => !hasPair pairs cur.number other.number)
    expandCluster pairs fuel (acc ++ beside) (queue ++ beside) remaining

private def clustersAux (pairs : List (Nat × Nat)) :
    Nat → List ClassifiedLot → List (List ClassifiedLot)
  | 0, _ => []
  | _ + 1, [] => []
  | fuel + 1, first :: rest =>
    let (group, remaining) := expandCluster pairs (rest.length + 2) [first] [first] rest
    group :: clustersAux pairs fuel remaining

def computeClusters (lots : List ClassifiedLot) (pairs : List (Nat × Nat)) :
    List (List ClassifiedLot) :=
  clustersAux pairs (lots.length + 1) lots

/-! ## Staircase Sets, Combining & Application Evaluation -/

structure CombineOutcome where
  route : RouteKind
  averages : List AverageResult
  additionalLots : List Nat
  problems : List String
  hasNotes : Bool
  deriving Repr, DecidableEq

private def evalStaircaseSets (lots : List ClassifiedLot) :
    List AverageResult × List AverageResult × List String × Bool :=
  let keys := distinctSortedNats (lots.filterMap ClassifiedLot.stairs?)
  keys.foldl
    (fun (avgs, seps, probs, hasNotes) key =>
      let members := lots.filter (fun l => l.stairs? == some key)
      let pcts := distinctSortedNats (members.map (fun l => l.percent))
      let maxPct := listMaxNat pcts
      let avg := computeAverage members (members.map (fun _ => 1)) (members.map (fun _ => maxPct)) "simple"
      if !avg.met && members.all (fun l => l.enough) then
        (avgs, seps ++ [avg], probs, hasNotes)
      else
        let nextHasNotes := hasNotes || decide (pcts.length > 1)
        let nextProbs := if !avg.met then probs ++ [belowStaircaseMsg avg] else probs
        (avgs ++ [avg], seps, nextProbs, nextHasNotes))
    ([], [], [], false)

private def combineLots (lots : List ClassifiedLot) (pairs : List (Nat × Nat)) : CombineOutcome :=
  let (stAvgs, separate, stProbs, stNotes) := evalStaircaseSets lots
  let rest := lots.filter (fun l => l.stairs?.isNone)
  let inStairAvg (l : ClassifiedLot) : Bool :=
    stAvgs.any (fun a => a.lots.contains l.number)
  let stairs := lots.filter inStairAvg
  if rest.isEmpty && separate.isEmpty && stAvgs.length == 1 then
    {
      route := .staircaseConnectedLots
      averages := stAvgs
      additionalLots := []
      problems := stProbs
      hasNotes := stNotes
    }
  else
    let allClusters := computeClusters lots pairs
    let clusterProbs :=
      if allClusters.length > 1 then
        stProbs ++ ["The lots do not all adjoin to form one cluster. Check adjoining_lots."]
      else stProbs
    let (restProbs, restNotes) :=
      rest.foldl
        (fun (ps, ns) l =>
          let floor := if l.hasClasses then minPercentInEachAveragedLot else generalPercent
          if l.owned * 100 < floor * l.base then
            (ps ++ [s!"Lot {l.number}: at least {floor}% must be owned in this lot itself."], ns)
          else if l.area?.isNone && !l.enough then
            (ps ++ [s!"Lot {l.number}: with no area it is left out of the average, so it must reach its own {l.percent}%."], true)
          else
            (ps, ns))
        (clusterProbs, stNotes)
    let groups := computeClusters rest pairs
    let (groupAvgs, short) :=
      groups.foldl
        (fun (as_, sh) grp =>
          match averageByArea grp with
          | none => (as_, sh)
          | some avg =>
            let nextAs := if avg.lots.length > 1 then as_ ++ [avg] else as_
            let nextSh := if !avg.met then sh ++ grp else sh
            (nextAs, nextSh))
        (stAvgs, [])
    let baseRoute : RouteKind :=
      if !stairs.isEmpty || !separate.isEmpty then .mixedLots else .adjoiningLots
    let hasSeparate := !separate.isEmpty
    if short.isEmpty then
      if hasSeparate && stairs.isEmpty && groups.all (fun g => g.length == 1) then
        {
          route := baseRoute
          averages := groupAvgs ++ separate
          additionalLots := []
          problems := restProbs ++ separate.map belowStaircaseMsg
          hasNotes := restNotes || hasSeparate
        }
      else
        {
          route := baseRoute
          averages := groupAvgs
          additionalLots := []
          problems := restProbs
          hasNotes := restNotes
        }
    else
      let overall? := if !stairs.isEmpty || separate.isEmpty then averageByArea rest else none
      let avgsWithOverall :=
        match overall? with
        | some ov =>
          if ov.lots.length > 1 && !groupAvgs.contains ov then groupAvgs ++ [ov] else groupAvgs
        | none => groupAvgs
      let overallMet :=
        match overall? with
        | some ov => ov.met
        | none => false
      let (afterOverallProbs, afterOverallNotes) :=
        if !overallMet then
          let noArea := rest.any (fun l => l.hasClasses && l.area?.isNone)
          let suffix := if noArea then " Lots given without an area were left out." else ""
          (restProbs ++ ["Averaged by area, the percentage owned is below the average percentage needed." ++ suffix],
           restNotes || hasSeparate)
        else
          (restProbs, restNotes)
      if stairs.isEmpty then
        {
          route := baseRoute
          averages := avgsWithOverall
          additionalLots := []
          problems := afterOverallProbs
          hasNotes := afterOverallNotes
        }
      else
        let initialAdditional := short.filter (fun l => l.hasClasses)
        let beside := rest.filter (fun l =>
          l.hasClasses && stairs.any (fun other => hasPair pairs l.number other.number))
        if beside.isEmpty then
          {
            route := .additionalLots
            averages := avgsWithOverall
            additionalLots := []
            problems := afterOverallProbs ++ ["No additional lot adjoins a lot with a shared staircase."]
            hasNotes := afterOverallNotes || hasSeparate
          }
        else
          let chosen :=
            if initialAdditional.any (fun l => beside.contains l) then initialAdditional
            else rest.filter (fun l => l.hasClasses)
          let extraNums := distinctSortedNats (chosen.map ClassifiedLot.number)
          {
            route := .additionalLots
            averages := avgsWithOverall
            additionalLots := extraNums
            problems := afterOverallProbs
            hasNotes := afterOverallNotes
          }

structure ApplicationResult where
  applicationDate : YMD
  rulesFrom : YMD
  hasAgeBands : Bool
  thresholdMet : Bool
  route : Option RouteKind
  problems : List String
  lots : List ClassifiedLot
  averages : List AverageResult
  additionalLots : List Nat
  mustRedevelopAsOneSite : Bool
  scheduleCoverageComplete : Bool
  hasNotes : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def buildApplicationResult (day : YMD) (r : Regime) (lots : List ClassifiedLot)
    (route : RouteKind) (averages : List AverageResult) (additional : List Nat)
    (problems : List String) (hasNotes : Bool) : ApplicationResult :=
  let met := problems.isEmpty
  let routeOpt := if met then some route else none
  let extraOut := if met then additional else []
  let mustOne := met && route.mustRedevelopAsOneSite
  let baseTier : VerificationTier := if hasNotes then .tier1OfficialVectors else .tier3Lean4Proved
  let covComplete := cap545DatedSchedule.inCoverage day
  let tier := stepDownIfPast cap545DatedSchedule day baseTier
  {
    applicationDate := day
    rulesFrom := r.fromDate
    hasAgeBands := !r.ageBands.isEmpty
    thresholdMet := met
    route := routeOpt
    problems := problems
    lots := lots
    averages := averages
    additionalLots := extraOut
    mustRedevelopAsOneSite := mustOne
    scheduleCoverageComplete := covComplete
    hasNotes := hasNotes
    verificationTier := tier
  }

def evalApplicationCore (day : YMD) (rawLots : List LotInput) (pairs : List (Nat × Nat)) :
    ApplicationResult :=
  let r := regimeFor day
  let lots := rawLots.map (fun l => classifyLot l r day)
  let lotNotes := lots.any ClassifiedLot.hasAnyNote
  let wholeNums := (lots.filter (fun l => l.whole)).map ClassifiedLot.number
  let (route, averages, additional, problems, combNotes) :=
    if lots.length == 1 then
      match lots with
      | [one] =>
        let ps := if one.enough then [] else [s!"Less than {one.percent}% is owned."]
        (RouteKind.singleLot, [], [], ps, false)
      | _ => (RouteKind.singleLot, [], [], [], false)
    else if lots.all (fun l => l.enough) && wholeNums.isEmpty then
      (RouteKind.majorityOwnedLots, [], [], [], false)
    else if r.areaAveraging then
      let out := combineLots lots pairs
      let (ps1, ns1) :=
        if !out.problems.isEmpty && lots.all (fun l => l.enough) then
          (out.problems ++ [s!"Lot {formatLotNames wholeNums} is wholly owned. s. 3(2B) allows that for lots that share a staircase or adjoin, and does not mention separate lots."], true)
        else (out.problems, out.hasNotes)
      let ns2 :=
        if !ps1.isEmpty && lots.any (fun l => l.stairs?.isSome) then
          let stripped := lots.map (fun l => { l with input := { l.input with stairs? := none } })
          let alt := combineLots stripped pairs
          ns1 || alt.problems.isEmpty
        else ns1
      (out.route, out.averages, out.additionalLots, ps1, ns2)
    else
      let (stAvgs, separate, stProbs, stNotes) := evalStaircaseSets lots
      let oneSet := lots.all (fun l => l.stairs?.isSome) && (stAvgs.length + separate.length == 1)
      let ps1 :=
        if !oneSet && !lots.all (fun l => l.enough) then
          stProbs ++ ["Before 6 December 2024 every lot had to reach its own percentage, unless all of them shared a staircase."]
        else stProbs
      let (ps2, ns2) :=
        if !wholeNums.isEmpty then
          (ps1 ++ [s!"Lot {formatLotNames wholeNums} is wholly owned. Before 6 December 2024 the Ordinance did not provide for that."], true)
        else (ps1, stNotes)
      (RouteKind.staircaseConnectedLots, stAvgs, [], ps2, ns2)
  let met := problems.isEmpty
  let unsure := lots.any (fun l => l.allUnits && !l.whole)
  let commonPartNote :=
    met && unsure && (lots.all (fun l => l.allUnits) || !r.areaAveraging || route == .majorityOwnedLots)
  let finalHasNotes := lotNotes || combNotes || commonPartNote
  buildApplicationResult day r lots route averages additional problems finalHasNotes

/-! ## Mode 2: After Order -/

inductive SaleInTime where
  | yes
  | onlyIfExtended
  | no
  deriving Repr, DecidableEq

def SaleInTime.toSlug : SaleInTime → String
  | .yes => "yes"
  | .onlyIfExtended => "only_if_extended"
  | .no => "no"

structure OwnerOccupierResult where
  canStay : Bool
  reasons : List String
  stayUntilAtLatest : Option YMD
  deriving Repr, DecidableEq

structure AfterOrderInput where
  orderDate : YMD
  lotsInOrder : Nat
  ownerDate? : Option YMD
  occupiedSince? : Option YMD
  occupationNoticeDate? : Option YMD
  deriving Repr, DecidableEq

structure AfterOrderResult where
  orderDate : YMD
  completeSaleBy : YMD
  completeSaleByIfExtended : YMD
  redevelopmentMaxYears : Nat
  saleInTime : Option SaleInTime
  redevelopByAtLatest : Option YMD
  tenantsMustLeaveBy : Option YMD
  tellDirectorOfLandsBy : Option YMD
  tellTenantsBy : Option YMD
  ownerOccupier : Option OwnerOccupierResult
  governingDate : YMD
  scheduleCoverageComplete : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalAfterOrderCore (inp : AfterOrderInput) : AfterOrderResult :=
  let amended := decide (inp.orderDate.toKey ≥ amendment2024Cutoff.toKey)
  let sellBy := addMonths inp.orderDate saleMonths
  let extended := addMonths inp.orderDate (saleMonths + furtherSaleMonths)
  let years := if amended && inp.lotsInOrder > 1 then redevYearsMoreLots else redevYearsOneLot
  let (saleInTime?, redevBy?, tenantsBy?, tellBy?) :=
    match inp.ownerDate? with
    | none => (none, none, none, none)
    | some owner =>
      let sit :=
        if owner.toKey ≤ sellBy.toKey then SaleInTime.yes
        else if owner.toKey ≤ extended.toKey then SaleInTime.onlyIfExtended
        else SaleInTime.no
      match sit with
      | .no => (some sit, none, none, none)
      | _ =>
        let notify := addDays owner noticeDays
        (some sit,
         some (addYearsWithLeap owner years 2 28),
         some (addMonths owner occupationMonths),
         some notify)
  let ownerOcc? :=
    match inp.occupiedSince?, inp.occupationNoticeDate? with
    | some since, some filed =>
      let lateNotice := decide (filed.toKey ≥ inp.orderDate.toKey)
      let shortOcc := decide (since.toKey > (subMonths filed ownerOccupierMinMonths).toKey)
      let r1 :=
        if lateNotice then ["The notice of occupation must be filed before the date of the order (Cap. 17A r. 78FA)."]
        else []
      let r2 :=
        if shortOcc then ["The owner must have occupied the property for at least 3 months immediately before filing the notice (s. 4B(1))."]
        else []
      let reasons := r1 ++ r2
      let stays := reasons.isEmpty
      let stayUntil? :=
        if stays then
          match inp.ownerDate?, saleInTime? with
          | some owner, some sit =>
            if sit != .no then some (addMonths owner occupationMonths) else none
          | _, _ => none
        else none
      some { canStay := stays, reasons := reasons, stayUntilAtLatest := stayUntil? }
    | _, _ => none
  let govDate :=
    match inp.ownerDate? with
    | some owner => if owner.toKey > inp.orderDate.toKey then owner else inp.orderDate
    | none => inp.orderDate
  let covComplete := cap545DatedSchedule.inCoverage govDate
  let tier := stepDownIfPast cap545DatedSchedule govDate .tier3Lean4Proved
  {
    orderDate := inp.orderDate
    completeSaleBy := sellBy
    completeSaleByIfExtended := extended
    redevelopmentMaxYears := years
    saleInTime := saleInTime?
    redevelopByAtLatest := redevBy?
    tenantsMustLeaveBy := tenantsBy?
    tellDirectorOfLandsBy := tellBy?
    tellTenantsBy := tellBy?
    ownerOccupier := ownerOcc?
    governingDate := govDate
    scheduleCoverageComplete := covComplete
    verificationTier := tier
  }

/-! ## Constructive Proofs -/

/-- Exact chronological ordering of the three Cap. 545 statutory regime cutoffs and routing. -/
theorem cap545_regime_cutoff_order (d : YMD) :
    lawFromDate.toKey < lowerPercentCutoff.toKey ∧
    lowerPercentCutoff.toKey < amendment2024Cutoff.toKey ∧
    (regimeFor d = regime2024 ↔ amendment2024Cutoff.toKey ≤ d.toKey) ∧
    (regimeFor d = regime2010 ↔ lowerPercentCutoff.toKey ≤ d.toKey ∧ d.toKey < amendment2024Cutoff.toKey) ∧
    (regimeFor d = regime1999 ↔ d.toKey < lowerPercentCutoff.toKey) := by
  have h1 : lawFromDate.toKey < lowerPercentCutoff.toKey := by decide
  have h2 : lowerPercentCutoff.toKey < amendment2024Cutoff.toKey := by decide
  refine ⟨h1, h2, ?_, ?_, ?_⟩
  · unfold regimeFor
    by_cases h24 : amendment2024Cutoff.toKey ≤ d.toKey
    · simp [h24]
    · by_cases h10 : lowerPercentCutoff.toKey ≤ d.toKey <;> simp [h24, h10, regime2010, regime1999, regime2024]
  · unfold regimeFor
    by_cases h24 : amendment2024Cutoff.toKey ≤ d.toKey
    · simp [h24, regime2024, regime2010]
    · by_cases h10 : lowerPercentCutoff.toKey ≤ d.toKey
      · simp [h24, h10]; omega
      · simp [h24, h10, regime1999, regime2010]
  · unfold regimeFor
    by_cases h24 : amendment2024Cutoff.toKey ≤ d.toKey
    · simp only [h24, ↓reduceIte, regime2024, regime1999]
      constructor
      · intro h; cases h
      · intro h; omega
    · by_cases h10 : lowerPercentCutoff.toKey ≤ d.toKey
      · simp [h24, h10, regime2010, regime1999]
      · simp [h24, h10]; omega

private theorem foldl_min_bounds (xs : List (String × Nat)) (init : Nat)
    (hInitLo : 65 ≤ init) (hInitHi : init ≤ 90)
    (hAll : ∀ x ∈ xs, 65 ≤ x.2 ∧ x.2 ≤ 90) :
    65 ≤ xs.foldl (fun acc (_, q) => min acc q) init ∧
      xs.foldl (fun acc (_, q) => min acc q) init ≤ 90 := by
  induction xs generalizing init with
  | nil => exact ⟨hInitLo, hInitHi⟩
  | cons hd tl ih =>
    have ⟨hHdLo, hHdHi⟩ := hAll hd (by simp)
    apply ih (min init hd.2)
    · omega
    · omega
    · intro x hx; exact hAll x (by simp [hx])

private theorem evalAgeBands_bounds (bands : List AgeBand) (plan : PlanArea)
    (newest? oldest? : Option YMD) (day : YMD)
    (hBands : ∀ b ∈ bands, 65 ≤ b.designatedPercent ∧ b.designatedPercent ≤ 90 ∧
      65 ≤ b.elsewherePercent ∧ b.elsewherePercent ≤ 90) :
    ∀ x ∈ (evalAgeBands bands plan newest? oldest? day).1, 65 ≤ x.2 ∧ x.2 ≤ 90 := by
  have hStep : ∀ (bs : List AgeBand) (accC : List (String × Nat)) (accB : Option Nat),
      (∀ x ∈ accC, 65 ≤ x.2 ∧ x.2 ≤ 90) →
      (∀ b ∈ bs, 65 ≤ b.designatedPercent ∧ b.designatedPercent ≤ 90 ∧
        65 ≤ b.elsewherePercent ∧ b.elsewherePercent ≤ 90) →
      ∀ x ∈ (bs.foldl (evalAgeBandStep plan newest? oldest? day) (accC, accB)).1,
        65 ≤ x.2 ∧ x.2 ≤ 90 := by
    intro bs
    induction bs with
    | nil => intro accC accB hAcc _; exact hAcc
    | cons b bs ih =>
      intro accC accB hAcc hBs
      have hB := hBs b (by simp)
      have hRest : ∀ b' ∈ bs, 65 ≤ b'.designatedPercent ∧ b'.designatedPercent ≤ 90 ∧
          65 ≤ b'.elsewherePercent ∧ b'.elsewherePercent ≤ 90 :=
        fun b' hb' => hBs b' (by simp [hb'])
      have hPct : 65 ≤ (if plan.isDesignated then b.designatedPercent else b.elsewherePercent) ∧
          (if plan.isDesignated then b.designatedPercent else b.elsewherePercent) ≤ 90 := by
        cases plan.isDesignated <;> simp <;> omega
      simp only [List.foldl_cons]
      have hOne : ∀ x ∈ (evalAgeBandStep plan newest? oldest? day (accC, accB) b).1,
          65 ≤ x.2 ∧ x.2 ≤ 90 := by
        intro x hx
        unfold evalAgeBandStep at hx
        cases newest? with
        | none => exact hAcc x hx
        | some nw =>
          cases oldest? with
          | none => exact hAcc x hx
          | some ol =>
            dsimp only at hx
            by_cases hCond : (isAgedAtLeast nw b.low day &&
                !(match b.below? with | some hi => isAgedAtLeast nw hi day | none => false)) = true
            · simp only [hCond, ↓reduceIte] at hx
              by_cases hOld : (!(match b.below? with | some hi => isAgedAtLeast ol hi day | none => false)) = true
              · simp only [hOld, ↓reduceIte] at hx
                rcases List.mem_append.mp hx with h1 | h2
                · exact hAcc x h1
                · simp only [List.mem_singleton] at h2; subst h2; exact hPct
              · simp only [hOld, Bool.false_eq_true, ↓reduceIte] at hx
                exact hAcc x hx
            · simp only [hCond, Bool.false_eq_true, ↓reduceIte] at hx
              exact hAcc x hx
      exact ih _ _ hOne hRest
  exact hStep bands [] none (by simp) hBands

/-- Under every Cap. 545 statutory regime, a lot's required threshold lies in `[65%, 90%]`. -/
theorem cap545_lot_percent_bounds (lot : LotInput) (d day : YMD) :
    let cl := classifyLot lot (regimeFor d) day
    65 ≤ cl.percent ∧ cl.percent ≤ 90 := by
  have hReg : ∃ lu ind bs,
      (regimeFor d).largeUnit? = lu ∧ (regimeFor d).industrial? = ind ∧
      (regimeFor d).ageBands = bs ∧
      (∀ p, lu = some p → 65 ≤ p ∧ p ≤ 90) ∧
      (∀ p, ind = some p → 65 ≤ p ∧ p ≤ 90) ∧
      (∀ b ∈ bs, 65 ≤ b.designatedPercent ∧ b.designatedPercent ≤ 90 ∧
        65 ≤ b.elsewherePercent ∧ b.elsewherePercent ≤ 90) := by
    unfold regimeFor
    split
    · refine ⟨some 80, some 70, regime2024.ageBands, rfl, rfl, rfl, ?_, ?_, ?_⟩ <;>
        simp [regime2024]
    · split
      · refine ⟨some 80, some 80, regime2010.ageBands, rfl, rfl, rfl, ?_, ?_, ?_⟩ <;>
          simp [regime2010]
      · refine ⟨none, none, [], rfl, rfl, rfl, ?_, ?_, ?_⟩ <;> simp
  rcases hReg with ⟨lu, ind, bs, hLu, hInd, hBs, hLuB, hIndB, hBsB⟩
  have hAll : ∀ x ∈
      (largeUnitClass (regimeFor d) lot.total lot.smallest ++
       industrialClass (regimeFor d) lot.industrial
         (if lot.everyBuildingHasPermit then maxYmdList lot.permits else none) day ++
       (evalAgeBands (regimeFor d).ageBands lot.plan
         (if lot.everyBuildingHasPermit then maxYmdList lot.permits else none)
         (if lot.everyBuildingHasPermit then minYmdList lot.permits else none) day).1),
      65 ≤ x.2 ∧ x.2 ≤ 90 := by
    intro x hx
    rcases List.mem_append.mp hx with h12 | h3
    · rcases List.mem_append.mp h12 with h1 | h2
      · unfold largeUnitClass at h1
        rw [hLu] at h1
        cases hlu' : lu with
        | none => simp [hlu'] at h1
        | some p =>
          simp only [hlu'] at h1
          split at h1
          · simp only [List.mem_singleton] at h1; subst h1; exact hLuB p hlu'
          · simp at h1
      · unfold industrialClass at h2
        rw [hInd] at h2
        cases hn : (if lot.everyBuildingHasPermit then maxYmdList lot.permits else none) with
        | none => simp [hn] at h2
        | some _ =>
          cases hind' : ind with
          | none => simp [hn, hind'] at h2
          | some p =>
            simp only [hn, hind'] at h2
            split at h2
            · simp only [List.mem_singleton] at h2; subst h2; exact hIndB p hind'
            · simp at h2
    · rw [hBs] at h3
      exact evalAgeBands_bounds bs lot.plan _ _ day hBsB x h3
  unfold classifyLot minPercentDefault
  dsimp only
  cases hCls :
      (largeUnitClass (regimeFor d) lot.total lot.smallest ++
       industrialClass (regimeFor d) lot.industrial
         (if lot.everyBuildingHasPermit then maxYmdList lot.permits else none) day ++
       (evalAgeBands (regimeFor d).ageBands lot.plan
         (if lot.everyBuildingHasPermit then maxYmdList lot.permits else none)
         (if lot.everyBuildingHasPermit then minYmdList lot.permits else none) day).1) with
  | nil => simp [generalPercent]
  | cons hd tl =>
    have hHd := hAll hd (by simp [hCls])
    have hTl : ∀ x ∈ tl, 65 ≤ x.2 ∧ x.2 ≤ 90 := fun x hx => hAll x (by simp [hCls, hx])
    exact foldl_min_bounds tl hd.2 hHd.1 hHd.2 hTl

inductive PairwiseRel {α β : Type} (R : α → β → Prop) : List α → List β → Prop where
  | nil : PairwiseRel R [] []
  | cons {a b as bs} : R a b → PairwiseRel R as bs → PairwiseRel R (a :: as) (b :: bs)

private theorem pairwiseRel_append {α β : Type} {R : α → β → Prop}
    {as1 as2 : List α} {bs1 bs2 : List β}
    (h1 : PairwiseRel R as1 bs1) (h2 : PairwiseRel R as2 bs2) :
    PairwiseRel R (as1 ++ as2) (bs1 ++ bs2) := by
  induction h1 with
  | nil => exact h2
  | cons hHd _ ih => exact .cons hHd ih

private theorem pairwiseRel_imp {α β : Type} {R S : α → β → Prop}
    {as : List α} {bs : List β}
    (h : PairwiseRel R as bs) (hf : ∀ a b, R a b → S a b) :
    PairwiseRel S as bs := by
  induction h with
  | nil => exact .nil
  | cons hHd _ ih => exact .cons (hf _ _ hHd) ih

private theorem foldl_min_le_pointwise :
    ∀ (xs ys : List (String × Nat)) (init1 init2 : Nat),
      init1 ≤ init2 →
      PairwiseRel (fun a b => a.2 ≤ b.2) xs ys →
      xs.foldl (fun acc (_, q) => min acc q) init1 ≤
        ys.foldl (fun acc (_, q) => min acc q) init2
  | [], [], init1, init2, hInit, _ => hInit
  | _ :: xs, _ :: ys, init1, init2, hInit, .cons hHd hTl => by
    simp only [List.foldl_cons]
    exact foldl_min_le_pointwise xs ys (min init1 _) (min init2 _) (by omega) hTl

private theorem minPercentDefault_le_pointwise (xs ys : List (String × Nat))
    (h : PairwiseRel (fun a b => a.2 ≤ b.2) xs ys) :
    minPercentDefault xs ≤ minPercentDefault ys := by
  cases h with
  | nil => unfold minPercentDefault; omega
  | cons hHd hTl => exact foldl_min_le_pointwise _ _ _ _ hHd hTl

private theorem evalAgeBands_designated_le (bands : List AgeBand) (plan : PlanArea)
    (newest? oldest? : Option YMD) (day : YMD)
    (hBands : ∀ b ∈ bands, b.designatedPercent ≤ b.elsewherePercent) :
    PairwiseRel (fun a b => a.2 ≤ b.2)
      (evalAgeBands bands plan newest? oldest? day).1
      (evalAgeBands bands .none newest? oldest? day).1 := by
  have hStep : ∀ (bs : List AgeBand) (c1 c2 : List (String × Nat)) (b1 b2 : Option Nat),
      PairwiseRel (fun a b => a.2 ≤ b.2) c1 c2 →
      (∀ b ∈ bs, b.designatedPercent ≤ b.elsewherePercent) →
      PairwiseRel (fun a b => a.2 ≤ b.2)
        (bs.foldl (evalAgeBandStep plan newest? oldest? day) (c1, b1)).1
        (bs.foldl (evalAgeBandStep .none newest? oldest? day) (c2, b2)).1 := by
    intro bs
    induction bs with
    | nil => intro c1 c2 _ _ hC _; exact hC
    | cons b bs ih =>
      intro c1 c2 b1 b2 hC hBs
      have hB := hBs b (by simp)
      have hRest : ∀ b' ∈ bs, b'.designatedPercent ≤ b'.elsewherePercent :=
        fun b' hb' => hBs b' (by simp [hb'])
      have hPct : (if plan.isDesignated then b.designatedPercent else b.elsewherePercent) ≤
          (if PlanArea.none.isDesignated then b.designatedPercent else b.elsewherePercent) := by
        cases plan.isDesignated <;> simp [PlanArea.isDesignated, hB]
      simp only [List.foldl_cons]
      have hOne : PairwiseRel (fun a b => a.2 ≤ b.2)
          (evalAgeBandStep plan newest? oldest? day (c1, b1) b).1
          (evalAgeBandStep .none newest? oldest? day (c2, b2) b).1 := by
        unfold evalAgeBandStep
        cases newest? with
        | none => exact hC
        | some nw =>
          cases oldest? with
          | none => exact hC
          | some ol =>
            dsimp only
            by_cases hCond : (isAgedAtLeast nw b.low day &&
                !(match b.below? with | some hi => isAgedAtLeast nw hi day | none => false)) = true
            · simp only [hCond, ↓reduceIte]
              by_cases hOld : (!(match b.below? with | some hi => isAgedAtLeast ol hi day | none => false)) = true
              · simp only [hOld, ↓reduceIte]
                exact pairwiseRel_append hC (.cons hPct .nil)
              · simp only [hOld, Bool.false_eq_true, ↓reduceIte]
                exact hC
            · simp only [hCond, Bool.false_eq_true, ↓reduceIte]
              exact hC
      exact ih _ _ _ _ hOne hRest
  exact hStep bands [] [] none none .nil hBands

private theorem pairwiseRel_refl_le (xs : List (String × Nat)) :
    PairwiseRel (fun a b => a.2 ≤ b.2) xs xs := by
  induction xs with
  | nil => exact .nil
  | cons x xs ih => exact .cons (Nat.le_refl _) ih

/-- Being in a Cap. 545A designated area never raises the required threshold under any regime. -/
theorem cap545_designated_area_le_elsewhere (lot : LotInput) (d day : YMD) :
    (classifyLot lot (regimeFor d) day).percent ≤
      (classifyLot { lot with plan := .none } (regimeFor d) day).percent := by
  have hBands : ∀ b ∈ (regimeFor d).ageBands, b.designatedPercent ≤ b.elsewherePercent := by
    unfold regimeFor
    split
    · simp [regime2024]
    · split <;> simp [regime2010, regime1999]
  unfold classifyLot
  dsimp only
  apply minPercentDefault_le_pointwise
  exact pairwiseRel_append
    (pairwiseRel_refl_le _)
    (evalAgeBands_designated_le (regimeFor d).ageBands lot.plan _ _ day hBands)

/-- Before 2024-12-06, `designated_area_plan` has zero effect on classes or required percentage. -/
theorem cap545_pre_amendment_plan_irrelevant (lot : LotInput) (d day : YMD)
    (hPre : d.toKey < amendment2024Cutoff.toKey) :
    let a := classifyLot lot (regimeFor d) day
    let b := classifyLot { lot with plan := .none } (regimeFor d) day
    a.percent = b.percent ∧ a.classes = b.classes := by
  have hEq : evalAgeBands (regimeFor d).ageBands lot.plan
      (if lot.everyBuildingHasPermit then maxYmdList lot.permits else none)
      (if lot.everyBuildingHasPermit then minYmdList lot.permits else none) day =
    evalAgeBands (regimeFor d).ageBands .none
      (if lot.everyBuildingHasPermit then maxYmdList lot.permits else none)
      (if lot.everyBuildingHasPermit then minYmdList lot.permits else none) day := by
    unfold regimeFor
    have hNot : ¬ (d.toKey ≥ amendment2024Cutoff.toKey) := by omega
    simp only [hNot, ↓reduceIte]
    split
    · simp only [evalAgeBands, evalAgeBandStep, regime2010, List.foldl_cons, List.foldl_nil]
      cases lot.plan <;> simp
    · simp [evalAgeBands, regime1999]
  unfold classifyLot
  dsimp only
  rw [hEq]
  exact ⟨rfl, rfl⟩

/-- Exact ceiling semantics of `moreSharesNeeded`: meets threshold iff shortfall is zero,
    adding shortfall meets threshold, and one share less falls short when shortfall > 0. -/
theorem cap545_more_shares_needed_exact (owned percent base : Nat) :
    let need := moreSharesNeeded percent base owned
    (isLotEnough owned percent base = true ↔ need = 0) ∧
    (owned + need) * 100 ≥ percent * base ∧
    (need > 0 → (owned + need - 1) * 100 < percent * base) := by
  unfold moreSharesNeeded ceilDiv100 isLotEnough
  dsimp only
  have hCeil : (percent * base + 99) / 100 ≤ owned ↔ percent * base ≤ owned * 100 := by
    omega
  refine ⟨?_, ?_, ?_⟩
  · simp only [decide_eq_true_eq]
    omega
  · omega
  · intro hPos
    omega

/-- Increasing owned shares weakly increases `ownedBps`, preserves `enough`, and weakly reduces
    `moreSharesNeeded`. -/
theorem cap545_lot_enough_monotone (owned₁ owned₂ percent base : Nat) (hLe : owned₁ ≤ owned₂) :
    (owned₁ * 10000) / base ≤ (owned₂ * 10000) / base ∧
    (isLotEnough owned₁ percent base = true → isLotEnough owned₂ percent base = true) ∧
    moreSharesNeeded percent base owned₂ ≤ moreSharesNeeded percent base owned₁ := by
  refine ⟨Nat.div_le_div_right (Nat.mul_le_mul_right 10000 hLe), ?_, ?_⟩
  · unfold isLotEnough
    intro h
    have h1 := of_decide_eq_true h
    exact decide_eq_true (by omega)
  · unfold moreSharesNeeded
    exact Nat.sub_le_sub_left hLe _

/-- Under s. 3(7)(a) and Cap. 545A s. 4, the >10% unit test uses `total_shares` (including common
    parts) rather than net shares, so `commonPartShares` never changes `largeUnitClass`. -/
theorem cap545_large_unit_uses_total_not_base (r : Regime) (total smallest : Nat) :
    (largeUnitClass r total smallest ≠ [] ↔
      ∃ p, r.largeUnit? = some p ∧ smallest * 100 > total * largeUnitPercent) := by
  unfold largeUnitClass
  cases h : r.largeUnit? with
  | none => simp
  | some p =>
    by_cases hGt : smallest * 100 > total * largeUnitPercent
    · simp [hGt]
    · simp [hGt]

private theorem baseProduct_pos : ∀ (lots : List ClassifiedLot),
    (∀ l ∈ lots, 0 < l.base) → 0 < baseProduct lots
  | [], _ => by decide
  | l :: ls, h => by
    unfold baseProduct
    exact Nat.mul_pos (h l (by simp)) (baseProduct_pos ls (fun x hx => h x (by simp [hx])))

private theorem base_dvd_baseProduct : ∀ (lots : List ClassifiedLot) (l : ClassifiedLot),
    l ∈ lots → l.base ∣ baseProduct lots
  | [], _, h => by cases h
  | x :: xs, l, h => by
    unfold baseProduct
    rcases List.mem_cons.mp h with rfl | hTl
    · exact Nat.dvd_mul_right _ _
    · exact Nat.dvd_trans (base_dvd_baseProduct xs l hTl) (Nat.dvd_mul_left _ _)

private theorem weightedOwnedSum_le_mul (common : Nat) :
    ∀ (pairs : List (ClassifiedLot × Nat)),
      (∀ p ∈ pairs, p.1.owned ≤ p.1.base ∧ p.1.base ∣ common) →
      weightedOwnedSum common pairs ≤ weightTotal (pairs.map Prod.snd) * common
  | [], _ => by simp [weightedOwnedSum, weightTotal]
  | (l, w) :: rest, h => by
    have ⟨hOwn, hDvd⟩ := h (l, w) (by simp)
    have hRest := weightedOwnedSum_le_mul common rest (fun p hp => h p (by simp [hp]))
    have hStep : w * l.owned * (common / l.base) ≤ w * common := by
      have hMul1 : w * l.owned * (common / l.base) ≤ w * l.base * (common / l.base) :=
        Nat.mul_le_mul_right _ (Nat.mul_le_mul_left w hOwn)
      have hExact : l.base * (common / l.base) = common := Nat.mul_div_cancel' hDvd
      have hAssoc : w * l.base * (common / l.base) = w * (l.base * (common / l.base)) :=
        Nat.mul_assoc w l.base (common / l.base)
      rw [hAssoc, hExact] at hMul1
      exact hMul1
    simp only [weightedOwnedSum, List.map_cons, weightTotal, Nat.add_mul]
    exact Nat.add_le_add hStep hRest

private theorem weightedNeededSum_le_90 :
    ∀ (pairs : List (Nat × Nat)),
      (∀ p ∈ pairs, p.2 ≤ 90) →
      weightedNeededSum pairs ≤ weightTotal (pairs.map Prod.fst) * 90
  | [], _ => by simp [weightedNeededSum, weightTotal]
  | (w, pct) :: rest, h => by
    have hPct := h (w, pct) (by simp)
    have hRest := weightedNeededSum_le_90 rest (fun p hp => h p (by simp [hp]))
    simp only [weightedNeededSum, List.map_cons, weightTotal, Nat.add_mul]
    exact Nat.add_le_add (Nat.mul_le_mul_left w hPct) hRest

private theorem map_fst_zip_eq (ws ps : List Nat) (hLen : ws.length = ps.length) :
    (ws.zip ps).map Prod.fst = ws := by
  induction ws generalizing ps with
  | nil => simp
  | cons w ws ih =>
    cases ps with
    | nil => simp at hLen
    | cons p ps =>
      simp only [List.length_cons, Nat.succ.injEq] at hLen
      simp [List.zip_cons_cons, ih ps hLen]

private theorem map_snd_zip_eq (ls : List ClassifiedLot) (ws : List Nat) (hLen : ls.length = ws.length) :
    (ls.zip ws).map Prod.snd = ws := by
  induction ls generalizing ws with
  | nil => cases ws <;> simp at hLen ⊢
  | cons l ls ih =>
    cases ws with
    | nil => simp at hLen
    | cons w ws =>
      simp only [List.length_cons, Nat.succ.injEq] at hLen
      simp [List.zip_cons_cons, ih ws hLen]

/-- Exact weighted-average bounds: `ownedBps ≤ 10000`, `thresholdBps ≤ 9000`, and `met = true`
    guarantees `thresholdBps ≤ ownedBps`. -/
theorem cap545_average_bounds_and_met_implies_le
    (lots : List ClassifiedLot) (weights percents : List Nat) (method : String)
    (hLenW : lots.length = weights.length)
    (hLenP : weights.length = percents.length)
    (hBasePos : ∀ l ∈ lots, 0 < l.base)
    (hOwnLe : ∀ l ∈ lots, l.owned ≤ l.base)
    (hPctLe : ∀ p ∈ percents, p ≤ 90)
    (hSizePos : 0 < weightTotal weights) :
    let avg := computeAverage lots weights percents method
    avg.ownedBps ≤ 10000 ∧
    avg.thresholdBps ≤ 9000 ∧
    (avg.met = true → avg.thresholdBps ≤ avg.ownedBps) := by
  unfold computeAverage
  dsimp only
  have hCommonPos : 0 < baseProduct lots := baseProduct_pos lots hBasePos
  have hPairs : ∀ p ∈ lots.zip weights, p.1.owned ≤ p.1.base ∧ p.1.base ∣ baseProduct lots := by
    intro p hp
    have hMem1 : p.1 ∈ lots := List.of_mem_zip hp |>.1
    exact ⟨hOwnLe p.1 hMem1, base_dvd_baseProduct lots p.1 hMem1⟩
  have hOwnSum : weightedOwnedSum (baseProduct lots) (lots.zip weights) ≤
      weightTotal weights * baseProduct lots := by
    have h := weightedOwnedSum_le_mul (baseProduct lots) (lots.zip weights) hPairs
    rwa [map_snd_zip_eq lots weights hLenW] at h
  have hNeedSum : weightedNeededSum (weights.zip percents) ≤ weightTotal weights * 90 := by
    have h := weightedNeededSum_le_90 (weights.zip percents) (fun p hp => hPctLe p.2 (List.of_mem_zip hp).2)
    rwa [map_fst_zip_eq weights percents hLenP] at h
  refine ⟨?_, ?_, ?_⟩
  · have hDenPos : 0 < baseProduct lots * weightTotal weights := Nat.mul_pos hCommonPos hSizePos
    have hNum : weightedOwnedSum (baseProduct lots) (lots.zip weights) * 10000 ≤
        10000 * (baseProduct lots * weightTotal weights) := by
      calc weightedOwnedSum (baseProduct lots) (lots.zip weights) * 10000
          ≤ (weightTotal weights * baseProduct lots) * 10000 := Nat.mul_le_mul_right 10000 hOwnSum
        _ = 10000 * (baseProduct lots * weightTotal weights) := by
          rw [Nat.mul_comm (weightTotal weights) (baseProduct lots), Nat.mul_comm _ 10000]
    exact Nat.le_of_lt_succ (Nat.div_lt_of_lt_mul (by
      calc weightedOwnedSum (baseProduct lots) (lots.zip weights) * 10000
          ≤ 10000 * (baseProduct lots * weightTotal weights) := hNum
        _ < (baseProduct lots * weightTotal weights) * 10001 := by
          rw [Nat.mul_comm 10000]
          exact Nat.mul_lt_mul_of_pos_left (by decide) hDenPos))
  · have hNum : weightedNeededSum (weights.zip percents) * 100 ≤ 9000 * weightTotal weights := by
      calc weightedNeededSum (weights.zip percents) * 100
          ≤ (weightTotal weights * 90) * 100 := Nat.mul_le_mul_right 100 hNeedSum
        _ = 9000 * weightTotal weights := by
          rw [Nat.mul_assoc, Nat.mul_comm (weightTotal weights) (90 * 100)]
    exact Nat.le_of_lt_succ (Nat.div_lt_of_lt_mul (by
      calc weightedNeededSum (weights.zip percents) * 100
          ≤ 9000 * weightTotal weights := hNum
        _ < weightTotal weights * 9001 := by
          rw [Nat.mul_comm 9000]
          exact Nat.mul_lt_mul_of_pos_left (by decide) hSizePos))
  · intro hMet
    have hIneq : weightedNeededSum (weights.zip percents) * baseProduct lots ≤
        weightedOwnedSum (baseProduct lots) (lots.zip weights) * 100 := of_decide_eq_true hMet
    have hMul : weightedNeededSum (weights.zip percents) * 100 * baseProduct lots ≤
        weightedOwnedSum (baseProduct lots) (lots.zip weights) * 10000 := by
      calc weightedNeededSum (weights.zip percents) * 100 * baseProduct lots
          = (weightedNeededSum (weights.zip percents) * baseProduct lots) * 100 := by
            rw [Nat.mul_assoc, Nat.mul_comm 100 (baseProduct lots), ← Nat.mul_assoc]
        _ ≤ (weightedOwnedSum (baseProduct lots) (lots.zip weights) * 100) * 100 :=
            Nat.mul_le_mul_right 100 hIneq
        _ = weightedOwnedSum (baseProduct lots) (lots.zip weights) * 10000 := by
            rw [Nat.mul_assoc]
    have hScale : (weightedNeededSum (weights.zip percents) * 100) / weightTotal weights =
        (weightedNeededSum (weights.zip percents) * 100 * baseProduct lots) /
          (weightTotal weights * baseProduct lots) :=
      (Nat.mul_div_mul_right _ _ hCommonPos).symm
    rw [hScale, Nat.mul_comm (baseProduct lots) (weightTotal weights)]
    exact Nat.div_le_div_right hMul

private theorem weightedOwnedSum_mono (common : Nat)
    {pairs1 pairs2 : List (ClassifiedLot × Nat)}
    (h : PairwiseRel (fun a b => a.2 = b.2 ∧ a.1.base = b.1.base ∧ a.1.owned ≤ b.1.owned) pairs1 pairs2) :
    weightedOwnedSum common pairs1 ≤ weightedOwnedSum common pairs2 := by
  induction h with
  | nil => exact Nat.le_refl 0
  | @cons a b _ _ hHd _ ih =>
    rcases hHd with ⟨hw, hb, ho⟩
    simp only [weightedOwnedSum, hw]
    have hHead : b.2 * a.1.owned * (common / a.1.base) ≤ b.2 * b.1.owned * (common / b.1.base) := by
      rw [hb]
      exact Nat.mul_le_mul_right _ (Nat.mul_le_mul_left b.2 ho)
    exact Nat.add_le_add hHead ih

private theorem baseProduct_eq_of_bases {l1 l2 : List ClassifiedLot}
    (h : PairwiseRel (fun a b => a.base = b.base) l1 l2) :
    baseProduct l1 = baseProduct l2 := by
  induction h with
  | nil => rfl
  | cons hHd _ ih =>
    simp only [baseProduct, hHd, ih]

/-- Increasing owned shares across any subset of lots (keeping bases, weights and thresholds fixed)
    preserves `met = true` and weakly increases `ownedBps`. -/
theorem cap545_average_met_monotone_owned
    (lots1 lots2 : List ClassifiedLot) (weights percents : List Nat) (method : String)
    (hSameLots : PairwiseRel (fun a b => a.base = b.base ∧ a.owned ≤ b.owned) lots1 lots2) :
    let a1 := computeAverage lots1 weights percents method
    let a2 := computeAverage lots2 weights percents method
    a1.ownedBps ≤ a2.ownedBps ∧ (a1.met = true → a2.met = true) := by
  have hBaseEq : baseProduct lots1 = baseProduct lots2 :=
    baseProduct_eq_of_bases (pairwiseRel_imp hSameLots (fun _ _ h => h.1))
  have hZipMono : ∀ (l1 l2 : List ClassifiedLot) (ws : List Nat),
      PairwiseRel (fun a b => a.base = b.base ∧ a.owned ≤ b.owned) l1 l2 →
      PairwiseRel (fun a b => a.2 = b.2 ∧ a.1.base = b.1.base ∧ a.1.owned ≤ b.1.owned)
        (l1.zip ws) (l2.zip ws) := by
    intro l1 l2 ws hL
    induction hL generalizing ws with
    | nil => simp; exact .nil
    | cons hHd _ ih =>
      cases ws with
      | nil => simp; exact .nil
      | cons w ws =>
        exact .cons ⟨rfl, hHd.1, hHd.2⟩ (ih ws)
  have hSumMono : weightedOwnedSum (baseProduct lots1) (lots1.zip weights) ≤
      weightedOwnedSum (baseProduct lots2) (lots2.zip weights) := by
    rw [hBaseEq]
    exact weightedOwnedSum_mono (baseProduct lots2) (hZipMono lots1 lots2 weights hSameLots)
  unfold computeAverage
  dsimp only
  rw [hBaseEq] at hSumMono ⊢
  refine ⟨Nat.div_le_div_right (Nat.mul_le_mul_right 10000 hSumMono), ?_⟩
  intro hMet
  have h1 := of_decide_eq_true hMet
  exact decide_eq_true (by omega)

/-- For a single-lot application, the threshold is met iff the lot meets its own percentage,
    `route` is `single_lot` when met, and `mustRedevelopAsOneSite` is always `false`. -/
theorem cap545_single_lot_met_iff (day : YMD) (lot : LotInput) (pairs : List (Nat × Nat)) :
    let res := evalApplicationCore day [lot] pairs
    let cl := classifyLot lot (regimeFor day) day
    (res.thresholdMet = true ↔ cl.enough = true) ∧
    res.route = (if cl.enough then some .singleLot else none) ∧
    res.mustRedevelopAsOneSite = false := by
  unfold evalApplicationCore buildApplicationResult
  dsimp only
  cases hE : (classifyLot lot (regimeFor day) day).enough <;>
    simp [hE, RouteKind.mustRedevelopAsOneSite]

/-- Core structural invariants guaranteed on every application receipt. -/
theorem cap545_application_result_invariants
    (day : YMD) (r : Regime) (lots : List ClassifiedLot) (route : RouteKind)
    (averages : List AverageResult) (additional : List Nat) (problems : List String)
    (hasNotes : Bool) :
    let res := buildApplicationResult day r lots route averages additional problems hasNotes
    res.thresholdMet = problems.isEmpty ∧
    (res.route.isSome = true ↔ res.thresholdMet = true) ∧
    (res.thresholdMet = false → res.mustRedevelopAsOneSite = false ∧ res.additionalLots = []) ∧
    (res.mustRedevelopAsOneSite = true →
      res.route = some .adjoiningLots ∨ res.route = some .mixedLots ∨
      res.route = some .additionalLots) := by
  unfold buildApplicationResult
  dsimp only
  cases hP : problems.isEmpty <;> cases hR : route <;>
    simp [RouteKind.mustRedevelopAsOneSite]

/-- Tier step-down honesty for `application`: any scope note or date past `covered_until`
    forces `tier1_official_vectors` (never `tier3_lean4_proved`). -/
theorem cap545_application_tier_stepdown_honesty
    (day : YMD) (r : Regime) (lots : List ClassifiedLot) (route : RouteKind)
    (averages : List AverageResult) (additional : List Nat) (problems : List String)
    (hasNotes : Bool)
    (hStep : hasNotes = true ∨ cap545DatedSchedule.inCoverage day = false) :
    (buildApplicationResult day r lots route averages additional problems hasNotes).verificationTier =
      .tier1OfficialVectors := by
  unfold buildApplicationResult stepDownIfPast
  dsimp only
  rcases hStep with hN | hC
  · simp only [hN, ↓reduceIte]
    cases cap545DatedSchedule.inCoverage day <;> rfl
  · simp [hC]

/-- Exact Cap. 545 s. 9(2) redevelopment limit: 7 years iff order is on/after 2024-12-06 and
    covers more than 1 lot; otherwise 6 years. -/
theorem cap545_redevelopment_years_exact (inp : AfterOrderInput) :
    (evalAfterOrderCore inp).redevelopmentMaxYears = 7 ↔
      amendment2024Cutoff.toKey ≤ inp.orderDate.toKey ∧ 1 < inp.lotsInOrder := by
  unfold evalAfterOrderCore redevYearsMoreLots redevYearsOneLot
  dsimp only
  by_cases hA : amendment2024Cutoff.toKey ≤ inp.orderDate.toKey <;>
    by_cases hL : 1 < inp.lotsInOrder <;> simp [hA, hL]

private theorem daysInMonth_le_31 (y m : Nat) : daysInMonth y m ≤ 31 := by
  unfold daysInMonth
  split <;> try decide
  cases isLeapYear y <;> decide

private theorem addMonths_mono (d : YMD) (m1 m2 : Nat) (h : m1 ≤ m2) :
    (addMonths d m1).toKey ≤ (addMonths d m2).toKey := by
  unfold addMonths YMD.toKey
  dsimp only
  generalize hI1 : d.year * 12 + (d.month - 1) + m1 = idx1
  generalize hI2 : d.year * 12 + (d.month - 1) + m2 = idx2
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

/-- Exact trichotomy of `saleInTime` relative to the 3-month and extended 6-month sale limits. -/
theorem cap545_sale_in_time_partition (inp : AfterOrderInput) (owner : YMD)
    (hOwner : inp.ownerDate? = some owner) :
    let r := evalAfterOrderCore inp
    (r.saleInTime = some .yes ↔ owner.toKey ≤ r.completeSaleBy.toKey) ∧
    (r.saleInTime = some .onlyIfExtended ↔
      r.completeSaleBy.toKey < owner.toKey ∧ owner.toKey ≤ r.completeSaleByIfExtended.toKey) ∧
    (r.saleInTime = some .no ↔ r.completeSaleByIfExtended.toKey < owner.toKey) := by
  have hOrder : (addMonths inp.orderDate saleMonths).toKey ≤
      (addMonths inp.orderDate (saleMonths + furtherSaleMonths)).toKey :=
    addMonths_mono inp.orderDate saleMonths (saleMonths + furtherSaleMonths) (by decide)
  unfold evalAfterOrderCore
  simp only [hOwner]
  by_cases h1 : owner.toKey ≤ (addMonths inp.orderDate saleMonths).toKey
  · simp [h1]
    omega
  · by_cases h2 : owner.toKey ≤ (addMonths inp.orderDate (saleMonths + furtherSaleMonths)).toKey
    · simp [h1, h2]
      omega
    · simp [h1, h2]
      omega

/-- When sale completion is after the extended 6-month limit (`saleInTime = no`), all post-sale
    dates (redevelopment, tenants, notices, and owner-occupier stay) are omitted. -/
theorem cap545_sale_late_suppresses_post_sale_dates (inp : AfterOrderInput)
    (hLate : (evalAfterOrderCore inp).saleInTime = some .no) :
    let r := evalAfterOrderCore inp
    r.redevelopByAtLatest = none ∧
    r.tenantsMustLeaveBy = none ∧
    r.tellDirectorOfLandsBy = none ∧
    r.tellTenantsBy = none ∧
    (∀ oo, r.ownerOccupier = some oo → oo.stayUntilAtLatest = none) := by
  unfold evalAfterOrderCore at hLate ⊢
  cases hO : inp.ownerDate? with
  | none => simp [hO] at hLate
  | some owner =>
    simp only [hO] at hLate ⊢
    by_cases h1 : owner.toKey ≤ (addMonths inp.orderDate saleMonths).toKey
    · simp [h1] at hLate
    · by_cases h2 : owner.toKey ≤ (addMonths inp.orderDate (saleMonths + furtherSaleMonths)).toKey
      · simp [h1, h2] at hLate
      · simp only [h1, h2, ↓reduceIte, true_and]
        intro oo hOo
        cases hS : inp.occupiedSince? <;> cases hF : inp.occupationNoticeDate? <;>
          simp [hS, hF] at hOo
        subst hOo
        simp

/-- Exact s. 4B & Cap. 17A r. 78FA owner-occupier stay eligibility and `stayUntilAtLatest` presence. -/
theorem cap545_owner_occupier_can_stay_iff (inp : AfterOrderInput) (since filed : YMD)
    (hSince : inp.occupiedSince? = some since) (hFiled : inp.occupationNoticeDate? = some filed) :
    ∃ oo, (evalAfterOrderCore inp).ownerOccupier = some oo ∧
      (oo.canStay = true ↔
        filed.toKey < inp.orderDate.toKey ∧
        since.toKey ≤ (subMonths filed ownerOccupierMinMonths).toKey) ∧
      (oo.stayUntilAtLatest.isSome = true ↔
        oo.canStay = true ∧ inp.ownerDate?.isSome = true ∧
        (evalAfterOrderCore inp).saleInTime ≠ some .no) := by
  unfold evalAfterOrderCore
  simp only [hSince, hFiled]
  refine ⟨_, rfl, ?_, ?_⟩
  · by_cases hL : filed.toKey ≥ inp.orderDate.toKey <;>
      by_cases hS : since.toKey > (subMonths filed ownerOccupierMinMonths).toKey <;>
      simp [hL, hS] <;> omega
  · by_cases hL : filed.toKey ≥ inp.orderDate.toKey <;>
      by_cases hS : since.toKey > (subMonths filed ownerOccupierMinMonths).toKey <;>
      cases hO : inp.ownerDate? <;> simp [hL, hS]
    rename_i owner
    by_cases h1 : owner.toKey ≤ (addMonths inp.orderDate saleMonths).toKey
    · simp [h1]
    · by_cases h2 : owner.toKey ≤ (addMonths inp.orderDate (saleMonths + furtherSaleMonths)).toKey <;>
        simp [h1, h2]

/-- Both s. 7(6) (Director of Lands) and s. 8(2) (tenants) notice deadlines equal `ownerDate + 14d`
    whenever the sale completed in time. -/
theorem cap545_notify_dates_equal_14_days (inp : AfterOrderInput) (owner : YMD)
    (hOwner : inp.ownerDate? = some owner)
    (hInTime : (evalAfterOrderCore inp).saleInTime ≠ some .no) :
    let r := evalAfterOrderCore inp
    r.tellDirectorOfLandsBy = some (addDays owner noticeDays) ∧
    r.tellTenantsBy = some (addDays owner noticeDays) := by
  unfold evalAfterOrderCore at hInTime ⊢
  simp only [hOwner] at hInTime ⊢
  by_cases h1 : owner.toKey ≤ (addMonths inp.orderDate saleMonths).toKey
  · simp [h1]
  · by_cases h2 : owner.toKey ≤ (addMonths inp.orderDate (saleMonths + furtherSaleMonths)).toKey
    · simp [h1, h2]
    · simp [h1, h2] at hInTime

/-- Tier step-down honesty for `after_order`: past `covered_until` forces `tier1_official_vectors`. -/
theorem cap545_after_order_tier_stepdown_honesty (inp : AfterOrderInput)
    (hPast : cap545DatedSchedule.inCoverage (evalAfterOrderCore inp).governingDate = false) :
    (evalAfterOrderCore inp).verificationTier = .tier1OfficialVectors := by
  unfold evalAfterOrderCore stepDownIfPast at hPast ⊢
  simp [hPast]

/-! ## Strict CLI Input Parsers & JSON Output -/

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {s}"

private def parseNatBounded (field s : String) (lo hi : Nat) : Except String Nat :=
  if s.isEmpty || !s.all Char.isDigit then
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

private def parseDateStrict (field s : String) (loKey? : Option Nat := none) : Except String YMD :=
  match parseISO s with
  | none => .error s!"Invalid ISO date for {field}: {s}"
  | some d =>
    if d.toISO != s then .error s!"{field} must use canonical YYYY-MM-DD: {s}"
    else if d.toKey > lastAllowedDate.toKey then
      .error s!"{field} must be no later than {lastAllowedDate.toISO}: {s}"
    else
      match loKey? with
      | some lo =>
        if d.toKey < lo then .error s!"{field} is before minimum allowed date: {s}"
        else .ok d
      | none => .ok d

private def parseOptDateStrict (field s : String) (loKey? : Option Nat := none) :
    Except String (Option YMD) :=
  if s == "-" then .ok none
  else do
    let d ← parseDateStrict field s loKey?
    .ok (some d)

private def parsePermitList (s : String) (appDay : YMD) (lotNum : Nat) :
    Except String (List YMD) :=
  if s == "-" then .ok []
  else do
    let parts := s.splitOn ","
    if parts.length > maxBuildings then
      throw s!"occupation_permit_dates must be a list of at most {maxBuildings} dates."
    let dates ← parts.mapM (fun tok => parseDateStrict "occupation_permit_dates" tok)
    if dates.any (fun p => decide (p.toKey > appDay.toKey)) then
      throw s!"Lot {lotNum}: an occupation permit is dated after application_date."
    .ok dates

private def parseLots (numLots : Nat) (appDay : YMD) (tokens : List String) :
    Except String (List LotInput × List String) := do
  let mut remaining := tokens
  let mut acc : List LotInput := []
  for i in List.range numLots do
    let lotNum := i + 1
    match remaining with
    | ownedStr :: totalStr :: commonStr :: smallStr :: permitsStr ::
      hasPermitStr :: planStr :: indStr :: areaStr :: stairsStr :: rest =>
      let total ← parseNatBounded "total_shares" totalStr 1 maxShares
      let owned ← parseNatBounded "owned_shares" ownedStr 0 maxShares
      let common ← parseNatBounded "common_part_shares" commonStr 0 maxShares
      let smallest ← parseNatBounded "smallest_unit_shares" smallStr 1 maxShares
      if common > total then
        throw s!"Lot {lotNum}: owned_shares and smallest_unit_shares cannot exceed total_shares less common_part_shares."
      let base := total - common
      if owned > base || smallest > base then
        throw s!"Lot {lotNum}: owned_shares and smallest_unit_shares cannot exceed total_shares less common_part_shares."
      let permits ← parsePermitList permitsStr appDay lotNum
      let hasPermit ← parseBoolStrict "every_building_has_permit" hasPermitStr
      if hasPermit && permits.isEmpty then
        throw s!"Lot {lotNum}: every_building_has_permit needs at least one date in occupation_permit_dates."
      let plan ←
        match parsePlanArea planStr with
        | some p => .ok p
        | none => .error s!"Invalid designated_area_plan: {planStr}"
      let ind ←
        match parseIndustrialKind indStr with
        | some k => .ok k
        | none => .error s!"Invalid industrial_building: {indStr}"
      let areaOpt ← parseOptNatBounded "area_sqm_x100" areaStr 1 maxArea
      let stairsOpt ← parseOptNatBounded "staircase_set" stairsStr 1 maxLots
      acc := acc ++ [{
        number := lotNum
        owned := owned
        total := total
        commonParts := common
        smallest := smallest
        permits := permits
        everyBuildingHasPermit := hasPermit
        plan := plan
        industrial := ind
        area? := areaOpt
        stairs? := stairsOpt
      }]
      remaining := rest
    | _ => throw s!"Not enough tokens for lot {lotNum}."
  .ok (acc, remaining)

private def parsePairs (numLots : Nat) (tokens : List String) :
    Except String (List (Nat × Nat)) := do
  match tokens with
  | [] => throw "Missing adjoining_lots count."
  | countStr :: rest =>
    let count ← parseNatBounded "adjoining_lots_count" countStr 0 maxPairs
    if rest.length != count * 2 then
      throw s!"Expected {count * 2} tokens for {count} adjoining_lots pairs, got {rest.length}."
    let mut rem := rest
    let mut seen : List (Nat × Nat) := []
    for _ in List.range count do
      match rem with
      | aStr :: bStr :: tail =>
        let a ← parseNatBounded "lot" aStr 1 numLots
        let b ← parseNatBounded "lot" bStr 1 numLots
        if a == b || hasPair seen a b then
          throw "adjoining_lots repeats a pair, or pairs a lot with itself."
        seen := seen ++ [(a, b)]
        rem := tail
      | _ => throw "Each entry of adjoining_lots needs two lot numbers."
    .ok seen

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jOptYmd : Option YMD → String
  | some d => jStr d.toISO
  | none => "null"

private def jLotWithRegime (areaAveraging : Bool) (l : ClassifiedLot) : String :=
  jObj [
    ("lot", jNat l.number),
    ("owned_bps", jNat l.ownedBps),
    ("threshold_bps", jNat l.thresholdBps),
    ("enough_alone", jBool l.enough),
    ("more_shares_needed_alone", jNat l.moreSharesNeededAlone),
    ("classes", jArr (l.classes.map jStr)),
    ("age_ground_can_be_waived", jBool (areaAveraging && l.agedForWaiver))
  ]

private def jAvg (a : AverageResult) : String :=
  jObj [
    ("lots", jArr (a.lots.map jNat)),
    ("method", jStr a.method),
    ("owned_bps", jNat a.ownedBps),
    ("threshold_bps", jNat a.thresholdBps),
    ("met", jBool a.met)
  ]

/--
  CLI:
  `hk-rules cap545-compulsory-sale application <app_date> <num_lots> (<owned> <total> <common> <smallest> <permits_csv|-> <has_permit> <plan> <industrial> <area|-> <stairs|->)* <num_pairs> (<a> <b>)*`
-/
private def evalApplicationCli (args : List String) : Except String String :=
  match args with
  | appDateStr :: numLotsStr :: rest => do
    let appDay ← parseDateStrict "application_date" appDateStr (some lawFromDate.toKey)
    let numLots ← parseNatBounded "lots" numLotsStr 1 maxLots
    let (lots, afterLots) ← parseLots numLots appDay rest
    let pairs ← parsePairs numLots afterLots
    let stairKeys := distinctSortedNats (lots.filterMap (fun l => l.stairs?))
    for k in stairKeys do
      let cnt := (lots.filter (fun l => l.stairs? == some k)).length
      if cnt < 2 then
        throw "A staircase_set needs at least 2 lots."
    let r := evalApplicationCore appDay lots pairs
    if r.lots.all (fun l => l.whole) then
      throw "The applicants already own every lot outright, so there is nothing to order."
    let regime := regimeFor appDay
    let routeCode :=
      match r.route with
      | some rt => rt.sectionCode
      | none =>
        -- When threshold is not met, compute route code from the raw evaluation path
        if r.lots.length == 1 then RouteKind.singleLot.sectionCode
        else if r.lots.all (fun l => l.enough) && !(r.lots.any (fun l => l.whole)) then
          RouteKind.majorityOwnedLots.sectionCode
        else if regime.areaAveraging then (combineLots r.lots pairs).route.sectionCode
        else RouteKind.staircaseConnectedLots.sectionCode
    let sec :=
      s!"Cap. 545 s. {routeCode}" ++ (if r.hasAgeBands then " and Cap. 545A ss. 3 and 4" else "")
    let theorems := if r.verificationTier == .tier3Lean4Proved then applicationLeanTheorems else []
    .ok (jObj [
      ("ok", jBool true),
      ("mode", jStr "application"),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (theorems.map jStr)),
      ("rule_id", jStr ruleIdApplication),
      ("section", jStr sec),
      ("application_date", jStr r.applicationDate.toISO),
      ("rules_from", jStr r.rulesFrom.toISO),
      ("threshold_met", jBool r.thresholdMet),
      ("route", jOptStr (r.route.map RouteKind.toSlug)),
      ("problems", jArr (r.problems.map jStr)),
      ("lots", jArr (r.lots.map (jLotWithRegime regime.areaAveraging))),
      ("averages", jArr (r.averages.map jAvg)),
      ("additional_lots", jArr (r.additionalLots.map jNat)),
      ("must_redevelop_as_one_site", jBool r.mustRedevelopAsOneSite),
      ("schedule_coverage_complete", jBool r.scheduleCoverageComplete),
      ("schedule_covered_until", jStr scheduleCoveredUntil.toISO)
    ])
  | _ => .error "Usage: hk-rules cap545-compulsory-sale application <app_date> <num_lots> <lot_tokens...> <num_pairs> <pair_tokens...>"

/--
  CLI:
  `hk-rules cap545-compulsory-sale after_order <order_date> <lots_in_order> <owner_date|-> <occupied_since|-> <occupation_notice_date|->`
-/
private def evalAfterOrderCli (args : List String) : Except String String :=
  match args with
  | [orderStr, lotsCountStr, ownerStr, sinceStr, noticeStr] => do
    let ordered ← parseDateStrict "order_date" orderStr (some lawFromDate.toKey)
    let count ← parseNatBounded "lots_in_order" lotsCountStr 1 maxLotsInOrder
    let ownerOpt ← parseOptDateStrict "owner_date" ownerStr
    match ownerOpt with
    | some owner =>
      if owner.toKey < ordered.toKey then
        throw "owner_date is before order_date."
    | none => pure ()
    let sinceRaw := sinceStr != "-"
    let noticeRaw := noticeStr != "-"
    if sinceRaw != noticeRaw then
      throw "Supply occupied_since and occupation_notice_date together."
    let (sinceOpt, noticeOpt) ←
      if sinceRaw then do
        if ordered.toKey < amendment2024Cutoff.toKey then
          throw "Staying on under s. 4B is possible only for orders made on or after 2024-12-06."
        let since ← parseDateStrict "occupied_since" sinceStr
        let filed ← parseDateStrict "occupation_notice_date" noticeStr (some amendment2024Cutoff.toKey)
        if since.toKey > filed.toKey then
          throw "occupied_since is after occupation_notice_date."
        .ok (some since, some filed)
      else .ok (none, none)
    let r := evalAfterOrderCore {
      orderDate := ordered
      lotsInOrder := count
      ownerDate? := ownerOpt
      occupiedSince? := sinceOpt
      occupationNoticeDate? := noticeOpt
    }
    let theorems := if r.verificationTier == .tier3Lean4Proved then afterOrderLeanTheorems else []
    let baseFields : List (String × String) := [
      ("ok", jBool true),
      ("mode", jStr "after_order"),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (theorems.map jStr)),
      ("rule_id", jStr ruleIdAfterOrder),
      ("section", jStr sectionAfterOrder),
      ("order_date", jStr r.orderDate.toISO),
      ("complete_sale_by", jStr r.completeSaleBy.toISO),
      ("complete_sale_by_if_extended", jStr r.completeSaleByIfExtended.toISO),
      ("redevelopment_max_years", jNat r.redevelopmentMaxYears),
      ("schedule_coverage_complete", jBool r.scheduleCoverageComplete),
      ("schedule_covered_until", jStr scheduleCoveredUntil.toISO)
    ]
    let withOwner :=
      match r.saleInTime with
      | none => baseFields
      | some sit =>
        let sitField := [("sale_in_time", jStr sit.toSlug)]
        match r.redevelopByAtLatest, r.tenantsMustLeaveBy, r.tellDirectorOfLandsBy, r.tellTenantsBy with
        | some rd, some tn, some td, some tt =>
          baseFields ++ sitField ++ [
            ("redevelop_by_at_latest", jStr rd.toISO),
            ("tenants_must_leave_by", jStr tn.toISO),
            ("tell_director_of_lands_by", jStr td.toISO),
            ("tell_tenants_by", jStr tt.toISO)
          ]
        | _, _, _, _ => baseFields ++ sitField
    let withOcc :=
      match r.ownerOccupier with
      | none => withOwner
      | some oo =>
        withOwner ++ [("owner_occupier", jObj [
          ("can_stay", jBool oo.canStay),
          ("reasons", jArr (oo.reasons.map jStr)),
          ("stay_until_at_latest", jOptYmd oo.stayUntilAtLatest)
        ])]
    .ok (jObj withOcc)
  | _ => .error "Usage: hk-rules cap545-compulsory-sale after_order <order_date> <lots_in_order> <owner_date|-> <occupied_since|-> <occupation_notice_date|->"

def evalCap545Cli (args : List String) : Except String String :=
  match args with
  | "application" :: rest => evalApplicationCli rest
  | "after_order" :: rest => evalAfterOrderCli rest
  | _ => .error "Usage: hk-rules cap545-compulsory-sale <application|after_order> ..."

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runCap545Cli (args : List String) : IO UInt32 :=
  runCli (evalCap545Cli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap545-compulsory-sale", runCap545Cli)
]

end HKRules.Rules.Cap545.CompulsorySale
