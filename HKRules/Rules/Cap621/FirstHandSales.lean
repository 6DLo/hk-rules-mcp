/-
  HKRules.Rules.Cap621.FirstHandSales
  Clean-room formalization of Hong Kong Cap. 621 (Residential Properties (First-hand Sales) Ordinance):
  - Fixed 5% preliminary deposit overriding inconsistent PASP terms (s. 52)
  - 5-working-day buyer and 8-working-day owner signing limits excluding Saturdays, Sundays,
    gazetted public holidays, and severe-weather warning days (ss. 2(1), 53)
  - Automatic termination, 5% deposit forfeiture as sole remedy, and bar on further claims (s. 53(3)-(4))
  - Calendar-day notice periods before sale (7-day sales brochure, 3-day price list and sales
    arrangements, s. 2(2)) and 3-month brochure age limit including replaced-version checks (s. 25(9))
  - Register of Transactions deadlines (24 hours after PASP, 6th working day if no ASP, 1 working day
    for formal ASP, price revision, or termination; s. 59)
  - Sale-type exemptions (ss. 63-67) and honest Tier 1 step-down when holiday coverage is incomplete
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap621.FirstHandSales

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover

/-! ## Statutory Constants -/

def lawFromDate : YMD := { year := 2013, month := 4, day := 29 }
def lastAllowedDate : YMD := { year := 2099, month := 12, day := 31 }
def maxCents : Cents := 10000000000000
def maxWeatherDates : Nat := 60

def preliminaryDepositPercent : Nat := 5
def buyerSignsWorkingDays : Nat := 5
def ownerSignsWorkingDays : Nat := 8
def ownerLateMaxFineCents : Cents := 100000000

def brochureMinDays : Nat := 7
def brochureHardCopyFineCents : Cents := 100000000
def brochureWebsiteFineCents : Cents := 10000000
def priceListMinDays : Nat := 3
def priceListHardCopyFineCents : Cents := 100000000
def priceListWebsiteFineCents : Cents := 10000000
def salesArrangementsMinDays : Nat := 3
def salesArrangementsHardCopyFineCents : Cents := 50000000
def salesArrangementsWebsiteFineCents : Cents := 50000000
def brochureMaxAgeMonths : Nat := 3

def registerPreliminaryDays : Nat := 1
def registerNoAgreementWorkingDay : Nat := 6
def registerOtherWorkingDays : Nat := 1
def registerMaxFineCents : Cents := 50000000

def agreementLeanTheorems : List String := [
  "HKRules.Rules.Cap621.FirstHandSales.cap621_deposit_exact_5_percent",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_deposit_monotone",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_stated_deposit_iff_5_percent",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_in_time_exact",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_agreement_terminated_forfeiture_and_bar",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_agreement_signed_or_owner_late_no_forfeiture",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_agreement_exempt_not_covered",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_working_days_valid_and_strictly_increasing",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_buyer_last_lt_owner_last",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_sale_type_exclusions_monotone",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_holiday_stepdown_honesty"
]

def documentsLeanTheorems : List String := [
  "HKRules.Rules.Cap621.FirstHandSales.cap621_doc_min_days_exact",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_all_true_exact",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_usable_until_bounds",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_documents_ready_implies_needed_in_time",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_documents_exempt_no_requirements",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_sale_type_exclusions_monotone"
]

def registerLeanTheorems : List String := [
  "HKRules.Rules.Cap621.FirstHandSales.cap621_register_preliminary_two_entries",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_register_other_events_one_working_day",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_register_exempt_empty_entries",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_working_days_valid_and_strictly_increasing",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_sale_type_exclusions_monotone",
  "HKRules.Rules.Cap621.FirstHandSales.cap621_holiday_stepdown_honesty"
]

/-! ## Domain Types & Sale-Type Exclusions (ss. 63-67) -/

inductive SaleType where
  | ordinary
  | tenderOrAuction
  | sittingTenant
  | wholeBuilding
  | groupCompanyOrFamily
  | housingAuthority
  deriving Repr, DecidableEq

def SaleType.toSlug : SaleType → String
  | .ordinary => "ordinary"
  | .tenderOrAuction => "tender_or_auction"
  | .sittingTenant => "sitting_tenant"
  | .wholeBuilding => "whole_building"
  | .groupCompanyOrFamily => "group_company_or_family"
  | .housingAuthority => "housing_authority"

def parseSaleType : String → Option SaleType
  | "ordinary" => some .ordinary
  | "tender_or_auction" => some .tenderOrAuction
  | "sitting_tenant" => some .sittingTenant
  | "whole_building" => some .wholeBuilding
  | "group_company_or_family" => some .groupCompanyOrFamily
  | "housing_authority" => some .housingAuthority
  | _ => none

inductive RuleItem where
  | salesBrochure
  | priceList
  | salesArrangements
  | agreement
  | register
  deriving Repr, DecidableEq

inductive DocKind where
  | salesBrochure
  | priceList
  | salesArrangements
  deriving Repr, DecidableEq

def DocKind.toRuleItem : DocKind → RuleItem
  | .salesBrochure => .salesBrochure
  | .priceList => .priceList
  | .salesArrangements => .salesArrangements

def DocKind.toSlug : DocKind → String
  | .salesBrochure => "sales_brochure"
  | .priceList => "price_list"
  | .salesArrangements => "sales_arrangements"

def DocKind.sectionCode : DocKind → String
  | .salesBrochure => "25"
  | .priceList => "32"
  | .salesArrangements => "47"

def DocKind.minDays : DocKind → Nat
  | .salesBrochure => brochureMinDays
  | .priceList => priceListMinDays
  | .salesArrangements => salesArrangementsMinDays

def DocKind.hardCopyFineCents : DocKind → Cents
  | .salesBrochure => brochureHardCopyFineCents
  | .priceList => priceListHardCopyFineCents
  | .salesArrangements => salesArrangementsHardCopyFineCents

def DocKind.websiteFineCents : DocKind → Cents
  | .salesBrochure => brochureWebsiteFineCents
  | .priceList => priceListWebsiteFineCents
  | .salesArrangements => salesArrangementsWebsiteFineCents

def allDocKinds : List DocKind := [.salesBrochure, .priceList, .salesArrangements]

def baseExcluded (st : SaleType) : List RuleItem :=
  match st with
  | .ordinary => []
  | .tenderOrAuction => [.priceList]
  | .sittingTenant => [.priceList, .salesArrangements]
  | .wholeBuilding | .groupCompanyOrFamily =>
    [.salesBrochure, .priceList, .salesArrangements, .agreement]
  | .housingAuthority =>
    [.salesBrochure, .priceList, .salesArrangements, .agreement, .register]

def effectiveExcluded (st : SaleType) (tenantAgreedNoBrochure : Bool) : List RuleItem :=
  if st == .sittingTenant && tenantAgreedNoBrochure then
    baseExcluded st ++ [.salesBrochure]
  else
    baseExcluded st

/-! ## Working Days & Holiday Coverage -/

def isWeekendDay (z : Nat) : Bool :=
  dayOfWeek z == 0 || dayOfWeek z == 6

structure SkippedDay where
  date : YMD
  reason : String
  deriving Repr, DecidableEq

structure WorkingDaysResult where
  found : List YMD
  skipped : List SkippedDay
  deriving Repr, DecidableEq

def workingDaysAux (holDays weatherDays : List Nat) :
    Nat → Nat → Nat → List YMD → List SkippedDay → WorkingDaysResult
  | 0, _, _, found, skipped => { found := found.reverse, skipped := skipped.reverse }
  | _ + 1, _, 0, found, skipped => { found := found.reverse, skipped := skipped.reverse }
  | fuel + 1, cur, remaining + 1, found, skipped =>
    if isWeekendDay cur then
      workingDaysAux holDays weatherDays fuel (cur + 1) (remaining + 1) found skipped
    else if holDays.contains cur then
      workingDaysAux holDays weatherDays fuel (cur + 1) (remaining + 1) found
        ({ date := fromDayNum cur, reason := "public_holiday" } :: skipped)
    else if weatherDays.contains cur then
      workingDaysAux holDays weatherDays fuel (cur + 1) (remaining + 1) found
        ({ date := fromDayNum cur, reason := "severe_weather_warning" } :: skipped)
    else
      workingDaysAux holDays weatherDays fuel (cur + 1) remaining (fromDayNum cur :: found) skipped

def workingDays (start : YMD) (count : Nat) (holidays severeWeather : List YMD) :
    WorkingDaysResult :=
  let holDays := holidays.map toDayNum
  let weatherDays := severeWeather.map toDayNum
  let fuel := (holDays.length + weatherDays.length + count) * 3 + 4
  workingDaysAux holDays weatherDays fuel (toDayNum start + 1) count [] []

def distinctSortedNats (xs : List Nat) : List Nat :=
  let dedup := xs.foldl (fun acc x => if acc.contains x then acc else x :: acc) []
  dedup.mergeSort (fun a b => decide (a ≤ b))

def holidayCoverageComplete (checked : List YMD) (coverageYears : List Nat) : Bool :=
  checked.all (fun d => coverageYears.contains d.year)

def tierForHolidayCoverage : Option Bool → VerificationTier
  | some false => .tier1OfficialVectors
  | _ => .tier3Lean4Proved

def leanTheoremsFor (base : List String) (tier : VerificationTier) : List String :=
  if tier == .tier3Lean4Proved then base else []

/-! ## Mode 1: Agreement (ss. 52 and 53) -/

def depositCents (priceCents : Cents) : Cents :=
  (priceCents * preliminaryDepositPercent) / 100

def statedDepositIs5Percent (priceCents : Cents) (stated? : Option Cents) : Option Bool :=
  stated?.map (fun s => s == depositCents priceCents)

def inTime (done? : Option YMD) (last : YMD) (today? : Option YMD) : Option Bool :=
  match done? with
  | some d => some (decide (d.toKey ≤ last.toKey))
  | none =>
    match today? with
    | some t => if t.toKey > last.toKey then some false else none
    | none => none

inductive AgreementStatus where
  | notCovered
  | signedInTime
  | ownerLate
  | awaitingOwner
  | awaitingBuyer
  | terminated
  deriving Repr, DecidableEq

def AgreementStatus.toSlug : AgreementStatus → String
  | .notCovered => "not_covered"
  | .signedInTime => "signed_in_time"
  | .ownerLate => "owner_late"
  | .awaitingOwner => "awaiting_owner"
  | .awaitingBuyer => "awaiting_buyer"
  | .terminated => "terminated"

structure AgreementInput where
  saleType : SaleType
  preliminaryDate : YMD
  priceCents : Cents
  statedDepositCents? : Option Cents
  buyerSignedDate? : Option YMD
  ownerSignedDate? : Option YMD
  assessmentDate? : Option YMD
  severeWeatherDates : List YMD
  holidays : List YMD
  coverageYears : List Nat
  deriving Repr, DecidableEq

structure AgreementResult where
  applies : Bool
  preliminaryDate : YMD
  priceCents : Cents
  preliminaryDepositCents? : Option Cents
  statedDepositIs5Percent? : Option Bool
  buyerLastDay? : Option YMD
  ownerLastDay? : Option YMD
  status : AgreementStatus
  buyerInTime? : Option Bool
  ownerInTime? : Option Bool
  depositForfeitedCents? : Option Cents
  ownerFurtherClaimBarred? : Option Bool
  ownerLateMaxFineCents? : Option Cents
  skipped : List SkippedDay
  holidayCoverageComplete? : Option Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalAgreementCore (inp : AgreementInput) : AgreementResult :=
  let wd := workingDays inp.preliminaryDate ownerSignsWorkingDays inp.holidays inp.severeWeatherDates
  let applies := !(baseExcluded inp.saleType).contains .agreement
  if !applies then
    {
      applies := false
      preliminaryDate := inp.preliminaryDate
      priceCents := inp.priceCents
      preliminaryDepositCents? := none
      statedDepositIs5Percent? := none
      buyerLastDay? := none
      ownerLastDay? := none
      status := .notCovered
      buyerInTime? := none
      ownerInTime? := none
      depositForfeitedCents? := none
      ownerFurtherClaimBarred? := none
      ownerLateMaxFineCents? := none
      skipped := []
      holidayCoverageComplete? := none
      verificationTier := .tier3Lean4Proved
    }
  else
    let buyerLast := wd.found.getD (buyerSignsWorkingDays - 1) inp.preliminaryDate
    let ownerLast := wd.found.getLastD inp.preliminaryDate
    let deposit := depositCents inp.priceCents
    let buyerOk := inTime inp.buyerSignedDate? buyerLast inp.assessmentDate?
    let ownerOk :=
      if buyerOk == some true then
        inTime inp.ownerSignedDate? ownerLast inp.assessmentDate?
      else
        none
    let status :=
      match buyerOk, ownerOk with
      | some true, some true => AgreementStatus.signedInTime
      | some true, some false => AgreementStatus.ownerLate
      | some true, none => AgreementStatus.awaitingOwner
      | none, _ => AgreementStatus.awaitingBuyer
      | some false, _ => AgreementStatus.terminated
    let ended := status == .terminated
    let forfeited? :=
      if ended then some deposit
      else if status == .awaitingBuyer then none
      else some 0
    let barred? := if ended then some true else none
    let checked := inp.preliminaryDate :: wd.found
    let cov := holidayCoverageComplete checked inp.coverageYears
    let tier := tierForHolidayCoverage (some cov)
    {
      applies := true
      preliminaryDate := inp.preliminaryDate
      priceCents := inp.priceCents
      preliminaryDepositCents? := some deposit
      statedDepositIs5Percent? := statedDepositIs5Percent inp.priceCents inp.statedDepositCents?
      buyerLastDay? := some buyerLast
      ownerLastDay? := some ownerLast
      status := status
      buyerInTime? := buyerOk
      ownerInTime? := ownerOk
      depositForfeitedCents? := forfeited?
      ownerFurtherClaimBarred? := barred?
      ownerLateMaxFineCents? := some ownerLateMaxFineCents
      skipped := wd.skipped
      holidayCoverageComplete? := some cov
      verificationTier := tier
    }

/-! ## Mode 2: Documents (ss. 25, 32 and 47) -/

def subDays (d : YMD) (n : Nat) : YMD :=
  fromDayNum (toDayNum d - n)

def maxYmd (a b : YMD) : YMD :=
  if a.toKey ≥ b.toKey then a else b

def oldestBrochure (day : YMD) (months : Nat) : YMD :=
  let before := subDays day 1
  let index := before.year * 12 + (before.month - 1) - months
  let year := index / 12
  let month := index % 12 + 1
  addDays { year := year, month := month, day := min before.day (daysInMonth year month) } 1

def usableUntilDayAux (checkedKey : Nat) (months : Nat) : Nat → Nat → Nat
  | 0, z => z
  | fuel + 1, z =>
    if (oldestBrochure (fromDayNum (z + 1)) months).toKey ≤ checkedKey then
      usableUntilDayAux checkedKey months fuel (z + 1)
    else
      z

def usableUntil (checked : YMD) (months : Nat) : YMD :=
  fromDayNum (usableUntilDayAux checked.toKey months (months * 32 + 4) (toDayNum checked))

def allTrue : List (Option Bool) → Option Bool
  | [] => some true
  | some false :: _ => some false
  | none :: xs =>
    match allTrue xs with
    | some false => some false
    | _ => none
  | some true :: xs => allTrue xs

structure DocumentRow where
  kind : DocKind
  needed : Bool
  minFullDays? : Option Nat
  latestFirstFullDay? : Option YMD
  firstFullDay? : Option YMD
  inTime? : Option Bool
  hardCopyFineCents? : Option Cents
  websiteFineCents? : Option Cents
  deriving Repr, DecidableEq

structure DocumentsInput where
  saleType : SaleType
  saleDate : YMD
  tenantAgreedNoBrochure : Bool
  brochureFirst? : Option YMD
  brochureChecked? : Option YMD
  earlierBrochureChecked? : Option YMD
  updatedBrochureFirst? : Option YMD
  priceListFirst? : Option YMD
  salesArrangementsFirst? : Option YMD
  deriving Repr, DecidableEq

def DocumentsInput.firstDayFor (inp : DocumentsInput) : DocKind → Option YMD
  | .salesBrochure => inp.brochureFirst?
  | .priceList => inp.priceListFirst?
  | .salesArrangements => inp.salesArrangementsFirst?

structure DocumentsResult where
  applies : Bool
  saleDate : YMD
  rows : List DocumentRow
  brochureOldestAllowed? : Option YMD
  brochureInDate? : Option Bool
  brochureUsableUntil? : Option YMD
  earlierBrochureUsableUntil? : Option YMD
  brochureInDate7DaysBefore? : Option Bool
  readyForSaleDate? : Option Bool
  earliestSaleDate? : Option YMD
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

private def versionOn (checked? earlier? updated? : Option YMD) (day : YMD) : Option YMD :=
  match updated? with
  | some up => if day.toKey < up.toKey then earlier? else checked?
  | none => checked?

private def noticeInDate (checked? earlier? updated? : Option YMD) (day : YMD) : Option Bool :=
  let checks := (List.range brochureMinDays).map fun idx =>
    let offered := subDays day (idx + 1)
    match versionOn checked? earlier? updated? offered with
    | some v =>
      if v.toKey ≤ offered.toKey then
        some (decide (v.toKey ≥ (oldestBrochure offered brochureMaxAgeMonths).toKey))
      else
        none
    | none => none
  allTrue checks

private def collectKnownEarliest : List (Option YMD) → Option (List YMD)
  | [] => some []
  | none :: _ => none
  | some d :: rest =>
    match collectKnownEarliest rest with
    | some ds => some (d :: ds)
    | none => none

private def maxYmdOption : List YMD → Option YMD
  | [] => none
  | d :: ds => some (ds.foldl maxYmd d)

def evalDocumentsCore (inp : DocumentsInput) : DocumentsResult :=
  let excluded := effectiveExcluded inp.saleType inp.tenantAgreedNoBrochure
  let rows := allDocKinds.map fun kind =>
    let first? := inp.firstDayFor kind
    let needed := !excluded.contains kind.toRuleItem
    let latest := subDays inp.saleDate kind.minDays
    if needed then
      {
        kind := kind
        needed := true
        minFullDays? := some kind.minDays
        latestFirstFullDay? := some latest
        firstFullDay? := first?
        inTime? := first?.map (fun f => decide (f.toKey ≤ latest.toKey))
        hardCopyFineCents? := some kind.hardCopyFineCents
        websiteFineCents? := some kind.websiteFineCents
      }
    else
      {
        kind := kind
        needed := false
        minFullDays? := none
        latestFirstFullDay? := none
        firstFullDay? := first?
        inTime? := first?.map (fun f => decide (f.toKey ≤ latest.toKey))
        hardCopyFineCents? := none
        websiteFineCents? := none
      }
  let neededRows := rows.filter (fun r => r.needed)
  let earliestOptList := neededRows.map fun r =>
    r.firstFullDay?.map (fun f => addDays f r.kind.minDays)
  let brochureNeeded := !excluded.contains .salesBrochure
  let oldest? := if brochureNeeded then some (oldestBrochure inp.saleDate brochureMaxAgeMonths) else none
  let inDate? :=
    match inp.brochureChecked?, oldest? with
    | some c, some o => some (decide (c.toKey ≥ o.toKey))
    | _, _ => none
  let beforeSale? :=
    match inp.brochureChecked? with
    | some _ => noticeInDate inp.brochureChecked? inp.earlierBrochureChecked? inp.updatedBrochureFirst? inp.saleDate
    | none => none
  let docTests := neededRows.map (fun r => r.inTime?)
  let tests := docTests ++ (if brochureNeeded then [inDate?, beforeSale?] else [])
  let applies := !tests.isEmpty
  let ready? := if applies then allTrue tests else none
  let baseFirstSale? :=
    match collectKnownEarliest earliestOptList with
    | some ds => maxYmdOption ds
    | none => none
  let described? := inp.earlierBrochureChecked?.orElse (fun _ => inp.brochureChecked?)
  let undescribed :=
    match described?, inp.brochureFirst? with
    | some d, some bf => decide (bf.toKey < d.toKey)
    | _, _ => false
  let firstSale? :=
    match baseFirstSale?, inp.brochureChecked? with
    | some fs, some _ =>
      let floor := if ready? == some true && !undescribed then fs else maxYmd fs inp.saleDate
      let describedFrom? := if undescribed && beforeSale?.isNone then none else described?
      let start1 :=
        match describedFrom? with
        | some s => [maxYmd floor (addDays s brochureMinDays)]
        | none => []
      let start2 :=
        match inp.updatedBrochureFirst? with
        | some s => [maxYmd floor (addDays s brochureMinDays)]
        | none => []
      (start1 ++ start2).find? fun day =>
        let okBefore := noticeInDate inp.brochureChecked? inp.earlierBrochureChecked? inp.updatedBrochureFirst? day == some true
        let ver := (versionOn inp.brochureChecked? inp.earlierBrochureChecked? inp.updatedBrochureFirst? day).getD day
        okBefore && decide (ver.toKey ≥ (oldestBrochure day brochureMaxAgeMonths).toKey)
    | fs?, _ => fs?
  {
    applies := applies
    saleDate := inp.saleDate
    rows := rows
    brochureOldestAllowed? := oldest?
    brochureInDate? := inDate?
    brochureUsableUntil? := inp.brochureChecked?.map (fun c => usableUntil c brochureMaxAgeMonths)
    earlierBrochureUsableUntil? := inp.earlierBrochureChecked?.map (fun e => usableUntil e brochureMaxAgeMonths)
    brochureInDate7DaysBefore? := beforeSale?
    readyForSaleDate? := ready?
    earliestSaleDate? := firstSale?
    verificationTier := .tier3Lean4Proved
  }

/-! ## Mode 3: Register of Transactions (s. 59) -/

inductive RegisterEvent where
  | preliminaryAgreementSigned
  | agreementSigned
  | agreementSignedWithoutPreliminary
  | agreementTerminated
  | priceRevised
  deriving Repr, DecidableEq

def RegisterEvent.toSlug : RegisterEvent → String
  | .preliminaryAgreementSigned => "preliminary_agreement_signed"
  | .agreementSigned => "agreement_signed"
  | .agreementSignedWithoutPreliminary => "agreement_signed_without_preliminary"
  | .agreementTerminated => "agreement_terminated"
  | .priceRevised => "price_revised"

def RegisterEvent.sectionCode : RegisterEvent → String
  | .preliminaryAgreementSigned => "59(2)(a)"
  | .agreementSigned => "59(2)(b)"
  | .agreementSignedWithoutPreliminary => "59(3)"
  | .agreementTerminated => "59(5)"
  | .priceRevised => "59(4)"

def parseRegisterEvent : String → Option RegisterEvent
  | "preliminary_agreement_signed" => some .preliminaryAgreementSigned
  | "agreement_signed" => some .agreementSigned
  | "agreement_signed_without_preliminary" => some .agreementSignedWithoutPreliminary
  | "agreement_terminated" => some .agreementTerminated
  | "price_revised" => some .priceRevised
  | _ => none

structure RegisterEntry where
  sectionCode : String
  whenCode : String
  date : YMD
  time? : Option String
  onlyIf? : Option String
  deriving Repr, DecidableEq

structure RegisterInput where
  saleType : SaleType
  event : RegisterEvent
  eventDate : YMD
  eventTime? : Option String
  severeWeatherDates : List YMD
  holidays : List YMD
  coverageYears : List Nat
  deriving Repr, DecidableEq

structure RegisterResult where
  applies : Bool
  event : RegisterEvent
  eventDate : YMD
  entries : List RegisterEntry
  maxFineCents? : Option Cents
  skipped : List SkippedDay
  holidayCoverageComplete? : Option Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalRegisterCore (inp : RegisterInput) : RegisterResult :=
  let preliminary := inp.event == .preliminaryAgreementSigned
  let count := if preliminary then registerNoAgreementWorkingDay else registerOtherWorkingDays
  let wd := workingDays inp.eventDate count inp.holidays inp.severeWeatherDates
  let applies := !(baseExcluded inp.saleType).contains .register
  if !applies then
    {
      applies := false
      event := inp.event
      eventDate := inp.eventDate
      entries := []
      maxFineCents? := none
      skipped := []
      holidayCoverageComplete? := none
      verificationTier := .tier3Lean4Proved
    }
  else
    let entries :=
      if preliminary then
        let day5 := wd.found.getD (registerNoAgreementWorkingDay - 2) inp.eventDate
        let day6 := wd.found.getLastD inp.eventDate
        [
          {
            sectionCode := inp.event.sectionCode
            whenCode := "within_24_hours"
            date := addDays inp.eventDate registerPreliminaryDays
            time? := inp.eventTime?
            onlyIf? := none
          },
          {
            sectionCode := "59(2)(c)"
            whenCode := "on_this_day"
            date := day6
            time? := none
            onlyIf? := some s!"The buyer has not entered into the formal agreement with the owner by {day5.toISO}, the 5th working day. The section speaks of entering into the agreement, not of the buyer's signature alone."
          }
        ]
      else
        [
          {
            sectionCode := inp.event.sectionCode
            whenCode := "within_1_working_day"
            date := wd.found.getLastD inp.eventDate
            time? := none
            onlyIf? := none
          }
        ]
    let checked := inp.eventDate :: wd.found
    let cov := holidayCoverageComplete checked inp.coverageYears
    let tier := tierForHolidayCoverage (some cov)
    {
      applies := true
      event := inp.event
      eventDate := inp.eventDate
      entries := entries
      maxFineCents? := some registerMaxFineCents
      skipped := wd.skipped
      holidayCoverageComplete? := some cov
      verificationTier := tier
    }

/-! ## Constructive Kernel Theorems -/

/-- For any whole-dollar price (`price % 100 = 0`), the statutory 5% deposit is exact:
    `20 * deposit = price` and `deposit = (price / 100) * 5`. -/
theorem cap621_deposit_exact_5_percent (price : Cents) (hWhole : price % 100 = 0) :
    depositCents price * 20 = price ∧ depositCents price = (price / 100) * 5 := by
  have hDm : 100 * (price / 100) + price % 100 = price := Nat.div_add_mod price 100
  rw [hWhole, Nat.add_zero] at hDm
  have hMul : price * 5 = 100 * ((price / 100) * 5) :=
    calc price * 5 = (100 * (price / 100)) * 5 := congrArg (· * 5) hDm.symm
      _ = 100 * ((price / 100) * 5) := Nat.mul_assoc 100 (price / 100) 5
  have hDep : depositCents price = (price / 100) * 5 := by
    unfold depositCents preliminaryDepositPercent
    rw [hMul, Nat.mul_div_cancel_left _ (by decide)]
  refine ⟨?_, hDep⟩
  rw [hDep]
  calc (price / 100) * 5 * 20 = (price / 100) * 100 := by rw [Nat.mul_assoc]
    _ = 100 * (price / 100) := Nat.mul_comm _ 100
    _ = price := hDm

/-- Statutory 5% deposit is monotonically non-decreasing in purchase price. -/
theorem cap621_deposit_monotone (p₁ p₂ : Cents) (h : p₁ ≤ p₂) :
    depositCents p₁ ≤ depositCents p₂ := by
  unfold depositCents preliminaryDepositPercent
  exact Nat.div_le_div_right (Nat.mul_le_mul_right 5 h)

/-- When a stated preliminary deposit is supplied, it matches s. 52 iff it equals the statutory 5%. -/
theorem cap621_stated_deposit_iff_5_percent (price stated : Cents) :
    statedDepositIs5Percent price (some stated) = some true ↔ stated = depositCents price := by
  simp [statedDepositIs5Percent]

/-- Exact characterization of `inTime`: signed on or before `last` passes; signed after `last`
    or unsigned with `assessment_date > last` fails; unsigned otherwise is `none`. -/
theorem cap621_in_time_exact (done? : Option YMD) (last : YMD) (today? : Option YMD) :
    (inTime done? last today? = some true ↔ ∃ d, done? = some d ∧ d.toKey ≤ last.toKey) ∧
    (inTime done? last today? = some false ↔
      (∃ d, done? = some d ∧ last.toKey < d.toKey) ∨
      (done? = none ∧ ∃ t, today? = some t ∧ last.toKey < t.toKey)) ∧
    (inTime done? last today? = none ↔
      done? = none ∧ ∀ t, today? = some t → t.toKey ≤ last.toKey) := by
  refine ⟨?_, ?_, ?_⟩
  · cases done? with
    | none =>
      cases today? with
      | none => simp [inTime]
      | some t =>
        by_cases h : t.toKey > last.toKey <;> simp [inTime, h]
    | some d =>
      simp [inTime]
  · cases done? with
    | none =>
      cases today? with
      | none => simp [inTime]
      | some t =>
        by_cases h : t.toKey > last.toKey <;> simp [inTime, h] <;> omega
    | some d =>
      simp only [inTime, Option.some.injEq, decide_eq_false_iff_not, reduceCtorEq, false_and,
        or_false, exists_eq_left']
      omega
  · cases done? with
    | none =>
      cases today? with
      | none => simp [inTime]
      | some t =>
        by_cases h : t.toKey > last.toKey <;> simp [inTime, h] <;> omega
    | some d =>
      simp [inTime]

/-- When a covered PASP is terminated for the buyer's failure to sign within 5 working days,
    the full 5% deposit is forfeited, further claims are barred, and `buyerInTime? = some false`. -/
theorem cap621_agreement_terminated_forfeiture_and_bar (inp : AgreementInput)
    (hApp : (evalAgreementCore inp).applies = true)
    (hTerm : (evalAgreementCore inp).status = .terminated) :
    let r := evalAgreementCore inp
    r.depositForfeitedCents? = some (depositCents inp.priceCents) ∧
    r.ownerFurtherClaimBarred? = some true ∧
    r.buyerInTime? = some false := by
  unfold evalAgreementCore at hApp hTerm ⊢
  cases hEx : (baseExcluded inp.saleType).contains .agreement with
  | true =>
    have hMem : RuleItem.agreement ∈ baseExcluded inp.saleType := List.contains_iff_mem.mp hEx
    simp [hMem] at hApp
  | false =>
    simp only [hEx, Bool.not_false, Bool.not_true, Bool.false_eq_true, ↓reduceIte] at hTerm ⊢
    cases hB : inTime inp.buyerSignedDate?
        ((workingDays inp.preliminaryDate ownerSignsWorkingDays inp.holidays inp.severeWeatherDates).found.getD
          (buyerSignsWorkingDays - 1) inp.preliminaryDate)
        inp.assessmentDate? with
    | none =>
      simp only [hB] at hTerm
      cases hTerm
    | some b =>
      cases b with
      | false =>
        simp
      | true =>
        simp only [hB, beq_self_eq_true, ↓reduceIte] at hTerm
        cases hO : inTime inp.ownerSignedDate?
            ((workingDays inp.preliminaryDate ownerSignsWorkingDays inp.holidays inp.severeWeatherDates).found.getLastD
              inp.preliminaryDate)
            inp.assessmentDate? with
        | none =>
          simp only [hO] at hTerm
          cases hTerm
        | some o =>
          cases o <;> (simp only [hO] at hTerm; cases hTerm)

/-- When a covered buyer signs within 5 working days (`signed_in_time`, `owner_late`, or
    `awaiting_owner`), forfeiture is zero, `buyerInTime? = some true`, and no claim bar applies. -/
theorem cap621_agreement_signed_or_owner_late_no_forfeiture (inp : AgreementInput)
    (hApp : (evalAgreementCore inp).applies = true)
    (hBuyer : (evalAgreementCore inp).status = .signedInTime ∨
      (evalAgreementCore inp).status = .ownerLate ∨
      (evalAgreementCore inp).status = .awaitingOwner) :
    let r := evalAgreementCore inp
    r.depositForfeitedCents? = some 0 ∧
    r.buyerInTime? = some true ∧
    r.ownerFurtherClaimBarred? = none := by
  unfold evalAgreementCore at hApp hBuyer ⊢
  cases hEx : (baseExcluded inp.saleType).contains .agreement with
  | true =>
    have hMem : RuleItem.agreement ∈ baseExcluded inp.saleType := List.contains_iff_mem.mp hEx
    simp [hMem] at hApp
  | false =>
    simp only [hEx, Bool.not_false, Bool.not_true, Bool.false_eq_true, ↓reduceIte] at hBuyer ⊢
    cases hB : inTime inp.buyerSignedDate?
        ((workingDays inp.preliminaryDate ownerSignsWorkingDays inp.holidays inp.severeWeatherDates).found.getD
          (buyerSignsWorkingDays - 1) inp.preliminaryDate)
        inp.assessmentDate? with
    | none =>
      simp only [hB] at hBuyer
      rcases hBuyer with h | h | h <;> cases h
    | some b =>
      cases b with
      | false =>
        simp only [hB] at hBuyer
        rcases hBuyer with h | h | h <;> cases h
      | true =>
        simp only [beq_self_eq_true, ↓reduceIte]
        cases hO : inTime inp.ownerSignedDate?
            ((workingDays inp.preliminaryDate ownerSignsWorkingDays inp.holidays inp.severeWeatherDates).found.getLastD
              inp.preliminaryDate)
            inp.assessmentDate? with
        | none => simp
        | some o => cases o <;> simp

/-- For exempt sales (`whole_building`, `group_company_or_family`, `housing_authority`),
    agreement mode returns `not_covered` with no deposit, deadlines, forfeiture, bar, or fine. -/
theorem cap621_agreement_exempt_not_covered (inp : AgreementInput)
    (hEx : (baseExcluded inp.saleType).contains .agreement = true) :
    let r := evalAgreementCore inp
    r.applies = false ∧
    r.status = .notCovered ∧
    r.preliminaryDepositCents? = none ∧
    r.buyerLastDay? = none ∧
    r.ownerLastDay? = none ∧
    r.depositForfeitedCents? = none ∧
    r.ownerFurtherClaimBarred? = none ∧
    r.ownerLateMaxFineCents? = none ∧
    r.holidayCoverageComplete? = none ∧
    r.verificationTier = .tier3Lean4Proved := by
  unfold evalAgreementCore
  have hMem : RuleItem.agreement ∈ baseExcluded inp.saleType := List.contains_iff_mem.mp hEx
  simp [hMem]

private theorem hinnant_yoe_century (doe c : Nat)
    (hLo : 36524 * c ≤ doe) (hHi : doe < 36524 * (c + 1)) (hC : c ≤ 3) :
    let s := doe - doe / 1460 + c
    let yoe := s / 365
    100 * c ≤ yoe ∧ yoe < 100 * (c + 1) ∧
    365 * yoe + yoe / 4 - c ≤ doe ∧
    doe - (365 * yoe + yoe / 4 - c) < 366 := by
  have hDm := Nat.div_add_mod doe 1460
  have hRm : doe % 1460 < 1460 := Nat.mod_lt doe (by decide)
  let q := doe / 1460
  let r := doe % 1460
  have hQlo : 25 * c ≤ q := by omega
  have hQhi : q ≤ 25 * (c + 1) := by omega
  have hS : doe - q + c = 365 * (4 * q) + r + c - q := by omega
  by_cases hCmp : r + c < q
  · have hYoe : (doe - q + c) / 365 = 4 * q - 1 := by omega
    dsimp only
    rw [show doe - doe / 1460 + c = doe - q + c from rfl, hYoe]
    omega
  · have hK : (r + c - q) / 365 ≤ 3 := by omega
    have hYoe : (doe - q + c) / 365 = 4 * q + (r + c - q) / 365 := by omega
    dsimp only
    rw [show doe - doe / 1460 + c = doe - q + c from rfl, hYoe]
    omega

private theorem hinnant_yoe_bounds (doe : Nat) (hDoeLt : doe < 146097) :
    let yoe := (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365
    yoe < 400 ∧
    365 * yoe + yoe / 4 - yoe / 100 ≤ doe ∧
    doe - (365 * yoe + yoe / 4 - yoe / 100) < 366 := by
  by_cases hLast : doe = 146096
  · subst hLast; decide
  · have hDiv3 : doe / 146096 = 0 := by omega
    dsimp only
    rw [hDiv3, Nat.sub_zero]
    have hSplit :
        doe < 36524 ∨ (36524 ≤ doe ∧ doe < 73048) ∨
        (73048 ≤ doe ∧ doe < 109572) ∨ (109572 ≤ doe ∧ doe < 146096) := by omega
    rcases hSplit with h0 | ⟨h1a, h1b⟩ | ⟨h2a, h2b⟩ | ⟨h3a, h3b⟩
    · have hc : doe / 36524 = 0 := by omega
      rw [hc]
      have ⟨_, hHi, hBase, hDoy⟩ := hinnant_yoe_century doe 0 (by omega) (by omega) (by decide)
      have hCent : (doe - doe / 1460 + 0) / 365 / 100 = 0 := by omega
      rw [hCent]; omega
    · have hc : doe / 36524 = 1 := by omega
      rw [hc]
      have ⟨hLo, hHi, hBase, hDoy⟩ := hinnant_yoe_century doe 1 (by omega) (by omega) (by decide)
      have hCent : (doe - doe / 1460 + 1) / 365 / 100 = 1 := by omega
      rw [hCent]; omega
    · have hc : doe / 36524 = 2 := by omega
      rw [hc]
      have ⟨hLo, hHi, hBase, hDoy⟩ := hinnant_yoe_century doe 2 (by omega) (by omega) (by decide)
      have hCent : (doe - doe / 1460 + 2) / 365 / 100 = 2 := by omega
      rw [hCent]; omega
    · have hc : doe / 36524 = 3 := by omega
      rw [hc]
      have ⟨hLo, hHi, hBase, hDoy⟩ := hinnant_yoe_century doe 3 (by omega) (by omega) (by decide)
      have hCent : (doe - doe / 1460 + 3) / 365 / 100 = 3 := by omega
      rw [hCent]; omega

private theorem hinnant_month_roundtrip (mp : Nat) (hMpLt : mp < 12) :
    let month := if mp < 10 then mp + 3 else mp - 9
    (if month > 2 then month - 3 else month + 9) = mp := by
  intro month
  by_cases h10 : mp < 10 <;> simp only [month, h10, ↓reduceIte] <;> split <;> omega

private theorem toDayNum_fromDayNum_step (n era doe yoe y doy mp day month year : Nat)
    (hDoeDef : doe = n - era * 146097)
    (hEraDef : era = n / 146097)
    (hYoeLt : yoe < 400)
    (hBaseLe : 365 * yoe + yoe / 4 - yoe / 100 ≤ doe)
    (hDoyDef : doy = doe - (365 * yoe + yoe / 4 - yoe / 100))
    (hDoyLt : doy < 366)
    (hYDef : y = yoe + era * 400)
    (hMpDef : mp = (5 * doy + 2) / 153)
    (hDayDef : day = doy - (153 * mp + 2) / 5 + 1)
    (hMonthDef : month = if mp < 10 then mp + 3 else mp - 9)
    (hYearDef : year = if month ≤ 2 then y + 1 else y) :
    toDayNum { year := year, month := month, day := day } = n := by
  have hMpLt : mp < 12 := by omega
  have hYearAdj : (if month ≤ 2 then year - 1 else year) = y := by
    rw [hYearDef]; split <;> omega
  have hMpAdj : (if month > 2 then month - 3 else month + 9) = mp := by
    rw [hMonthDef]
    exact hinnant_month_roundtrip mp hMpLt
  have hDayEq : (153 * mp + 2) / 5 + day - 1 = doy := by
    have : (153 * mp + 2) / 5 ≤ doy := by omega
    omega
  have hEraY : y / 400 = era := by omega
  have hYoeY : y - era * 400 = yoe := by omega
  unfold toDayNum
  dsimp only
  rw [hYearAdj, hMpAdj, hDayEq, hEraY, hYoeY]
  omega

private theorem toDayNum_fromDayNum_id_aux (n : Nat) :
    toDayNum (fromDayNum n) = n := by
  have ⟨hYoeLt, hBaseLe, hDoyLt⟩ := hinnant_yoe_bounds (n - n / 146097 * 146097) (by omega)
  exact toDayNum_fromDayNum_step
    n
    (n / 146097)
    (n - n / 146097 * 146097)
    (((n - n / 146097 * 146097) - (n - n / 146097 * 146097) / 1460 +
      (n - n / 146097 * 146097) / 36524 - (n - n / 146097 * 146097) / 146096) / 365)
    ((((n - n / 146097 * 146097) - (n - n / 146097 * 146097) / 1460 +
      (n - n / 146097 * 146097) / 36524 - (n - n / 146097 * 146097) / 146096) / 365) +
      (n / 146097) * 400)
    ((n - n / 146097 * 146097) -
      (365 * (((n - n / 146097 * 146097) - (n - n / 146097 * 146097) / 1460 +
        (n - n / 146097 * 146097) / 36524 - (n - n / 146097 * 146097) / 146096) / 365) +
       (((n - n / 146097 * 146097) - (n - n / 146097 * 146097) / 1460 +
        (n - n / 146097 * 146097) / 36524 - (n - n / 146097 * 146097) / 146096) / 365) / 4 -
       (((n - n / 146097 * 146097) - (n - n / 146097 * 146097) / 1460 +
        (n - n / 146097 * 146097) / 36524 - (n - n / 146097 * 146097) / 146096) / 365) / 100))
    ((5 * ((n - n / 146097 * 146097) -
      (365 * (((n - n / 146097 * 146097) - (n - n / 146097 * 146097) / 1460 +
        (n - n / 146097 * 146097) / 36524 - (n - n / 146097 * 146097) / 146096) / 365) +
       (((n - n / 146097 * 146097) - (n - n / 146097 * 146097) / 1460 +
        (n - n / 146097 * 146097) / 36524 - (n - n / 146097 * 146097) / 146096) / 365) / 4 -
       (((n - n / 146097 * 146097) - (n - n / 146097 * 146097) / 1460 +
        (n - n / 146097 * 146097) / 36524 - (n - n / 146097 * 146097) / 146096) / 365) / 100)) + 2) / 153)
    _ _ _ rfl rfl hYoeLt hBaseLe rfl hDoyLt rfl rfl rfl rfl rfl

private theorem workingDaysAux_spec
    (holDays weatherDays : List Nat) :
    ∀ (fuel cur remaining : Nat) (found : List YMD) (skipped : List SkippedDay),
      (∀ d ∈ found,
        toDayNum d < cur ∧
        isWeekendDay (toDayNum d) = false ∧
        holDays.contains (toDayNum d) = false ∧
        weatherDays.contains (toDayNum d) = false) →
      found.Pairwise (fun a b => toDayNum b < toDayNum a) →
      let out := (workingDaysAux holDays weatherDays fuel cur remaining found skipped).found
      (∀ d ∈ out,
        isWeekendDay (toDayNum d) = false ∧
        holDays.contains (toDayNum d) = false ∧
        weatherDays.contains (toDayNum d) = false) ∧
      out.Pairwise (fun a b => toDayNum a < toDayNum b) := by
  intro fuel
  induction fuel with
  | zero =>
    intro cur remaining found skipped hFound hPair
    simp only [workingDaysAux]
    refine ⟨?_, ?_⟩
    · intro d hd
      have hMem : d ∈ found := List.mem_reverse.mp hd
      exact (hFound d hMem).2
    · exact List.pairwise_reverse.mpr hPair
  | succ f ih =>
    intro cur remaining found skipped hFound hPair
    cases remaining with
    | zero =>
      simp only [workingDaysAux]
      refine ⟨?_, ?_⟩
      · intro d hd
        have hMem : d ∈ found := List.mem_reverse.mp hd
        exact (hFound d hMem).2
      · exact List.pairwise_reverse.mpr hPair
    | succ r =>
      simp only [workingDaysAux]
      by_cases hW : isWeekendDay cur = true
      · simp only [hW, ↓reduceIte]
        apply ih (cur + 1) (r + 1) found skipped
        · intro d hd
          have ⟨hLt, hw, hh, hwt⟩ := hFound d hd
          exact ⟨by omega, hw, hh, hwt⟩
        · exact hPair
      · have hWf : isWeekendDay cur = false := by cases h : isWeekendDay cur <;> simp_all
        simp only [hWf, Bool.false_eq_true, ↓reduceIte]
        by_cases hH : holDays.contains cur = true
        · simp only [hH, ↓reduceIte]
          apply ih (cur + 1) (r + 1) found _
          · intro d hd
            have ⟨hLt, hw, hh, hwt⟩ := hFound d hd
            exact ⟨by omega, hw, hh, hwt⟩
          · exact hPair
        · have hHf : holDays.contains cur = false := by cases h : holDays.contains cur <;> simp_all
          simp only [hHf, Bool.false_eq_true, ↓reduceIte]
          by_cases hS : weatherDays.contains cur = true
          · simp only [hS, ↓reduceIte]
            apply ih (cur + 1) (r + 1) found _
            · intro d hd
              have ⟨hLt, hw, hh, hwt⟩ := hFound d hd
              exact ⟨by omega, hw, hh, hwt⟩
            · exact hPair
          · have hSf : weatherDays.contains cur = false := by cases h : weatherDays.contains cur <;> simp_all
            simp only [hSf, Bool.false_eq_true, ↓reduceIte]
            have hRt := toDayNum_fromDayNum_id_aux cur
            apply ih (cur + 1) r (fromDayNum cur :: found) skipped
            · intro d hd
              rcases List.mem_cons.mp hd with rfl | hTail
              · rw [hRt]
                exact ⟨by omega, hWf, hHf, hSf⟩
              · have ⟨hLt, hw, hh, hwt⟩ := hFound d hTail
                exact ⟨by omega, hw, hh, hwt⟩
            · refine List.pairwise_cons.mpr ⟨?_, hPair⟩
              intro b hb
              rw [hRt]
              exact (hFound b hb).1

private theorem workingDaysAux_lower_bound
    (holDays weatherDays : List Nat) :
    ∀ (fuel cur remaining : Nat) (found : List YMD) (skipped : List SkippedDay) (lo : Nat),
      (∀ d ∈ found, lo < toDayNum d) →
      lo < cur →
      ∀ d ∈ (workingDaysAux holDays weatherDays fuel cur remaining found skipped).found,
        lo < toDayNum d := by
  intro fuel
  induction fuel with
  | zero =>
    intro cur remaining found skipped lo hFound _ d hd
    exact hFound d (List.mem_reverse.mp hd)
  | succ f ih =>
    intro cur remaining found skipped lo hFound hCur d hd
    cases remaining with
    | zero => exact hFound d (List.mem_reverse.mp hd)
    | succ r =>
      simp only [workingDaysAux] at hd
      split at hd
      · exact ih (cur + 1) (r + 1) found skipped lo hFound (by omega) d hd
      · split at hd
        · exact ih (cur + 1) (r + 1) found _ lo hFound (by omega) d hd
        · split at hd
          · exact ih (cur + 1) (r + 1) found _ lo hFound (by omega) d hd
          · apply ih (cur + 1) r (fromDayNum cur :: found) skipped lo _ (by omega) d hd
            intro x hx
            rcases List.mem_cons.mp hx with rfl | hTail
            · rw [toDayNum_fromDayNum_id_aux]; exact hCur
            · exact hFound x hTail

/-- Every date returned by `workingDays` is strictly after `start`, neither Saturday nor Sunday,
    absent from `holidays` and `severeWeather`, and the returned list is strictly increasing. -/
theorem cap621_working_days_valid_and_strictly_increasing
    (start : YMD) (count : Nat) (holidays severeWeather : List YMD) :
    let found := (workingDays start count holidays severeWeather).found
    (∀ d ∈ found,
      toDayNum start < toDayNum d ∧
      isWeekendDay (toDayNum d) = false ∧
      (holidays.map toDayNum).contains (toDayNum d) = false ∧
      (severeWeather.map toDayNum).contains (toDayNum d) = false) ∧
    found.Pairwise (fun a b => toDayNum a < toDayNum b) := by
  unfold workingDays
  dsimp only
  have hSpec := workingDaysAux_spec (holidays.map toDayNum) (severeWeather.map toDayNum)
    (((holidays.map toDayNum).length + (severeWeather.map toDayNum).length + count) * 3 + 4)
    (toDayNum start + 1) count [] [] (by simp) (by simp)
  have hLb := workingDaysAux_lower_bound (holidays.map toDayNum) (severeWeather.map toDayNum)
    (((holidays.map toDayNum).length + (severeWeather.map toDayNum).length + count) * 3 + 4)
    (toDayNum start + 1) count [] [] (toDayNum start) (by simp) (by omega)
  exact ⟨fun d hd => ⟨hLb d hd, hSpec.1 d hd⟩, hSpec.2⟩

private def weekendGap (z : Nat) : Nat :=
  if dayOfWeek z == 6 then 2
  else if dayOfWeek z == 0 then 1
  else 0

private theorem filter_ge_succ_le (xs : List Nat) (cur : Nat) :
    (xs.filter (fun z => cur + 1 ≤ z)).length ≤ (xs.filter (fun z => cur ≤ z)).length := by
  induction xs with
  | nil => simp
  | cons x rest ih =>
    simp only [List.filter_cons]
    by_cases h1 : cur + 1 ≤ x
    · have h0 : cur ≤ x := by omega
      simp [h1, h0]; omega
    · by_cases h0 : cur ≤ x <;> simp [h1, h0] <;> omega

private theorem filter_ge_succ_lt_of_mem (xs : List Nat) (cur : Nat) (hMem : cur ∈ xs) :
    (xs.filter (fun z => cur + 1 ≤ z)).length < (xs.filter (fun z => cur ≤ z)).length := by
  induction xs with
  | nil => cases hMem
  | cons x rest ih =>
    simp only [List.filter_cons]
    rcases List.mem_cons.mp hMem with rfl | hTail
    · have h0 : cur ≤ cur := Nat.le_refl _
      have h1 : ¬ cur + 1 ≤ cur := by omega
      simp [h1]
      have hLe := filter_ge_succ_le rest cur
      omega
    · have hLt := ih hTail
      by_cases h1 : cur + 1 ≤ x
      · have h0 : cur ≤ x := by omega
        simp [h1, h0]; omega
      · by_cases h0 : cur ≤ x <;> simp [h1, h0] <;> omega

private theorem workingDaysAux_length_eq_count
    (holDays weatherDays : List Nat) :
    ∀ (fuel cur remaining : Nat) (found : List YMD) (skipped : List SkippedDay),
      ((holDays.filter (fun z => cur ≤ z)).length +
        (weatherDays.filter (fun z => cur ≤ z)).length +
        remaining) * 3 + weekendGap cur ≤ fuel →
      (workingDaysAux holDays weatherDays fuel cur remaining found skipped).found.length =
        found.length + remaining := by
  intro fuel
  induction fuel with
  | zero =>
    intro cur remaining found skipped hFuel
    have hR : remaining = 0 := by omega
    subst hR
    simp [workingDaysAux]
  | succ f ih =>
    intro cur remaining found skipped hFuel
    cases remaining with
    | zero => simp [workingDaysAux]
    | succ r =>
      simp only [workingDaysAux]
      have hHolLe := filter_ge_succ_le holDays cur
      have hWeaLe := filter_ge_succ_le weatherDays cur
      have hDowNext : dayOfWeek (cur + 1) = (dayOfWeek cur + 1) % 7 := by
        unfold dayOfWeek; omega
      by_cases hW : isWeekendDay cur = true
      · simp only [hW, ↓reduceIte]
        have hGap : weekendGap (cur + 1) + 1 = weekendGap cur := by
          unfold isWeekendDay at hW
          unfold weekendGap
          rw [hDowNext]
          have hCases : dayOfWeek cur = 0 ∨ dayOfWeek cur = 6 := by
            simp only [Bool.or_eq_true, beq_iff_eq] at hW; exact hW
          rcases hCases with h0 | h6
          · simp [h0]
          · simp [h6]
        exact ih (cur + 1) (r + 1) found skipped (by omega)
      · have hWf : isWeekendDay cur = false := by cases h : isWeekendDay cur <;> simp_all
        simp only [hWf, Bool.false_eq_true, ↓reduceIte]
        have hGap0 : weekendGap cur = 0 := by
          unfold isWeekendDay at hWf
          unfold weekendGap
          have hNe0 : dayOfWeek cur ≠ 0 := by
            intro h0; simp [h0] at hWf
          have hNe6 : dayOfWeek cur ≠ 6 := by
            intro h6; simp [h6] at hWf
          simp [hNe0, hNe6]
        have hGapNextLe : weekendGap (cur + 1) ≤ 2 := by
          unfold weekendGap
          split
          · decide
          · split <;> decide
        by_cases hH : holDays.contains cur = true
        · simp only [hH, ↓reduceIte]
          have hHolLt := filter_ge_succ_lt_of_mem holDays cur (List.contains_iff_mem.mp hH)
          exact ih (cur + 1) (r + 1) found _ (by omega)
        · have hHf : holDays.contains cur = false := by cases h : holDays.contains cur <;> simp_all
          simp only [hHf, Bool.false_eq_true, ↓reduceIte]
          by_cases hS : weatherDays.contains cur = true
          · simp only [hS, ↓reduceIte]
            have hWeaLt := filter_ge_succ_lt_of_mem weatherDays cur (List.contains_iff_mem.mp hS)
            exact ih (cur + 1) (r + 1) found _ (by omega)
          · have hSf : weatherDays.contains cur = false := by cases h : weatherDays.contains cur <;> simp_all
            simp only [hSf, Bool.false_eq_true, ↓reduceIte]
            have hEq := ih (cur + 1) r (fromDayNum cur :: found) skipped (by omega)
            simp only [List.length_cons] at hEq
            omega

private theorem workingDays_length_eq (start : YMD) (count : Nat) (holidays severeWeather : List YMD) :
    (workingDays start count holidays severeWeather).found.length = count := by
  unfold workingDays
  have hHolLen : ((holidays.map toDayNum).filter (fun z => toDayNum start + 1 ≤ z)).length ≤
      (holidays.map toDayNum).length := List.length_filter_le _ _
  have hWeaLen : ((severeWeather.map toDayNum).filter (fun z => toDayNum start + 1 ≤ z)).length ≤
      (severeWeather.map toDayNum).length := List.length_filter_le _ _
  have hGapLe : weekendGap (toDayNum start + 1) ≤ 2 := by
    unfold weekendGap
    split
    · decide
    · split <;> decide
  have h := workingDaysAux_length_eq_count
    (holidays.map toDayNum) (severeWeather.map toDayNum)
    (((holidays.map toDayNum).length + (severeWeather.map toDayNum).length + count) * 3 + 4)
    (toDayNum start + 1) count [] [] (by omega)
  simpa using h

/-- For any covered agreement, the buyer's 5th-working-day signing deadline strictly precedes
    the owner's 8th-working-day signing deadline. -/
theorem cap621_buyer_last_lt_owner_last (inp : AgreementInput)
    (hApp : (evalAgreementCore inp).applies = true) :
    ∃ b o, (evalAgreementCore inp).buyerLastDay? = some b ∧
      (evalAgreementCore inp).ownerLastDay? = some o ∧
      toDayNum b < toDayNum o := by
  unfold evalAgreementCore at hApp ⊢
  cases hEx : (baseExcluded inp.saleType).contains .agreement with
  | true =>
    have hMem : RuleItem.agreement ∈ baseExcluded inp.saleType := List.contains_iff_mem.mp hEx
    simp [hMem] at hApp
  | false =>
    simp only [Bool.not_false, Bool.not_true, Bool.false_eq_true, ↓reduceIte]
    refine ⟨_, _, rfl, rfl, ?_⟩
    let wd := workingDays inp.preliminaryDate ownerSignsWorkingDays inp.holidays inp.severeWeatherDates
    have hLen : wd.found.length = ownerSignsWorkingDays :=
      workingDays_length_eq inp.preliminaryDate ownerSignsWorkingDays inp.holidays inp.severeWeatherDates
    have hSpec := workingDaysAux_spec (inp.holidays.map toDayNum) (inp.severeWeatherDates.map toDayNum)
      (((inp.holidays.map toDayNum).length + (inp.severeWeatherDates.map toDayNum).length + ownerSignsWorkingDays) * 3 + 4)
      (toDayNum inp.preliminaryDate + 1) ownerSignsWorkingDays [] [] (by simp) (by simp)
    have hPair : wd.found.Pairwise (fun a b => toDayNum a < toDayNum b) := by
      simpa [wd, workingDays] using hSpec.2
    have h4 : 4 < wd.found.length := by rw [hLen]; decide
    have h7 : 7 < wd.found.length := by rw [hLen]; decide
    have hGet4 : wd.found.getD (buyerSignsWorkingDays - 1) inp.preliminaryDate = wd.found[4]'h4 := by
      simp [List.getD_eq_getElem?_getD, h4, buyerSignsWorkingDays]
    have hGet7 : wd.found.getLastD inp.preliminaryDate = wd.found[7]'h7 := by
      rw [List.getLastD_eq_getLast?, List.getLast?_eq_getElem?, List.getElem?_eq_getElem (by omega)]
      simp [hLen, ownerSignsWorkingDays]
    rw [hGet4, hGet7]
    exact (List.pairwise_iff_getElem.mp hPair) 4 7 h4 h7 (by decide)

/-- Sale-type exclusion hierarchy (ss. 63-67): ordinary ⊆ tender_or_auction ⊆ sitting_tenant
    (without waiver) ⊆ sitting_tenant (with waiver) ⊆ whole_building = group_company_or_family
    ⊆ housing_authority; only housing_authority excludes the Register of Transactions. -/
theorem cap621_sale_type_exclusions_monotone (item : RuleItem) (st : SaleType) :
    (item ∈ baseExcluded .ordinary → item ∈ baseExcluded .tenderOrAuction) ∧
    (item ∈ baseExcluded .tenderOrAuction → item ∈ baseExcluded .sittingTenant) ∧
    (item ∈ effectiveExcluded .sittingTenant false → item ∈ effectiveExcluded .sittingTenant true) ∧
    (item ∈ effectiveExcluded .sittingTenant true → item ∈ baseExcluded .wholeBuilding) ∧
    (item ∈ baseExcluded .wholeBuilding ↔ item ∈ baseExcluded .groupCompanyOrFamily) ∧
    (item ∈ baseExcluded .wholeBuilding → item ∈ baseExcluded .housingAuthority) ∧
    (.register ∈ baseExcluded st ↔ st = .housingAuthority) := by
  cases item <;> cases st <;> decide

/-- Holiday coverage honesty: whenever `holidayCoverageComplete? = some false`, the receipt
    steps down to `tier1_official_vectors` and emits an empty theorem list. -/
theorem cap621_holiday_stepdown_honesty (base : List String) (cov : Option Bool) :
    (tierForHolidayCoverage cov = .tier1OfficialVectors ↔ cov = some false) ∧
    (cov = some false → leanTheoremsFor base (tierForHolidayCoverage cov) = []) ∧
    (cov ≠ some false → tierForHolidayCoverage cov = .tier3Lean4Proved ∧
      leanTheoremsFor base (tierForHolidayCoverage cov) = base) := by
  cases cov with
  | none => simp [tierForHolidayCoverage, leanTheoremsFor]
  | some b => cases b <;> simp [tierForHolidayCoverage, leanTheoremsFor]

/-- Exact minimum calendar-day lead times before a sale (ss. 25, 32, 47): 7 days for the
    sales brochure and 3 days each for the price list and sales arrangements. -/
theorem cap621_doc_min_days_exact (k : DocKind) :
    3 ≤ k.minDays ∧ k.minDays ≤ 7 ∧
    (k = .salesBrochure ↔ k.minDays = 7) ∧
    (k ≠ .salesBrochure ↔ k.minDays = 3) := by
  cases k <;> decide

/-- Exact three-valued Kleene conjunction semantics for `allTrue`: `false` dominates `none`,
    which dominates `true`. -/
theorem cap621_all_true_exact (tests : List (Option Bool)) :
    (allTrue tests = some false ↔ some false ∈ tests) ∧
    (allTrue tests = some true ↔ ∀ x ∈ tests, x = some true) ∧
    (allTrue tests = none ↔ some false ∉ tests ∧ none ∈ tests) := by
  induction tests with
  | nil => simp [allTrue]
  | cons hd tl ih =>
    cases hd with
    | none =>
      cases h : allTrue tl with
      | none =>
        have ⟨hNf, hNn⟩ := ih.2.2.mp h
        simp [allTrue, h, hNf]
      | some b =>
        cases b with
        | false =>
          have hF := ih.1.mp h
          simp [allTrue, h, hF]
        | true =>
          have hT := ih.2.1.mp h
          have hNf : some false ∉ tl := fun hm => by simpa using hT (some false) hm
          simp [allTrue, h, hNf]
    | some b =>
      cases b with
      | false =>
        simp [allTrue]
      | true =>
        simp [allTrue, ih.1, ih.2.1, ih.2.2]

/-- `usableUntilDayAux` stays in `[z, z + fuel]`, and whenever fuel is not exhausted,
    the very next day (`res + 1`) is strictly past `checkedKey` (exact maximality). -/
theorem cap621_usable_until_bounds (checkedKey months : Nat) :
    ∀ (fuel z : Nat),
      let res := usableUntilDayAux checkedKey months fuel z
      z ≤ res ∧ res ≤ z + fuel ∧
      (res < z + fuel → checkedKey < (oldestBrochure (fromDayNum (res + 1)) months).toKey) := by
  intro fuel
  induction fuel with
  | zero =>
    intro z
    simp [usableUntilDayAux]
  | succ f ih =>
    intro z
    simp only [usableUntilDayAux]
    by_cases hOk : (oldestBrochure (fromDayNum (z + 1)) months).toKey ≤ checkedKey
    · simp only [hOk, ↓reduceIte]
      have ⟨hLo, hHi, hMax⟩ := ih (z + 1)
      refine ⟨by omega, by omega, ?_⟩
      intro hLt
      exact hMax (by omega)
    · simp only [hOk, ↓reduceIte]
      exact ⟨Nat.le_refl _, by omega, fun _ => by omega⟩

/-- Whenever `readyForSaleDate? = some true`, every needed document row has `inTime? = some true`,
    and if the sales brochure is needed then both `brochureInDate?` and `brochureInDate7DaysBefore?`
    are `some true`. -/
private theorem allTrue_of_nonempty_eq_true (tests : List (Option Bool))
    (h : (if !tests.isEmpty then allTrue tests else none) = some true) :
    ∀ x ∈ tests, x = some true := by
  cases tests with
  | nil => simp at h
  | cons hd tl =>
    simp only [List.isEmpty_cons, Bool.not_false, ↓reduceIte] at h
    exact (cap621_all_true_exact (hd :: tl)).2.1.mp h

/-- Whenever `readyForSaleDate? = some true`, every needed document row has `inTime? = some true`,
    and if the sales brochure is needed then both `brochureInDate?` and `brochureInDate7DaysBefore?`
    are `some true`. -/
theorem cap621_documents_ready_implies_needed_in_time (inp : DocumentsInput)
    (hReady : (evalDocumentsCore inp).readyForSaleDate? = some true) :
    let r := evalDocumentsCore inp
    (∀ row ∈ r.rows, row.needed = true → row.inTime? = some true) ∧
    (!(effectiveExcluded inp.saleType inp.tenantAgreedNoBrochure).contains .salesBrochure = true →
      r.brochureInDate? = some true ∧ r.brochureInDate7DaysBefore? = some true) := by
  unfold evalDocumentsCore at hReady ⊢
  dsimp only at hReady ⊢
  have hAll := allTrue_of_nonempty_eq_true _ hReady
  refine ⟨?_, ?_⟩
  · intro row hRow hNeed
    exact hAll row.inTime? (List.mem_append_left _ (List.mem_map.mpr ⟨row, List.mem_filter.mpr ⟨hRow, hNeed⟩, rfl⟩))
  · intro hBro
    have hNotMem : RuleItem.salesBrochure ∉ effectiveExcluded inp.saleType inp.tenantAgreedNoBrochure := by
      intro hm
      exact absurd (List.contains_iff_mem.mpr hm) (by simpa using hBro)
    constructor
    · exact hAll _ (List.mem_append_right _ (by simp [hNotMem]))
    · exact hAll _ (List.mem_append_right _ (by simp [hNotMem]))

/-- When every document is excluded (whole_building, group_company_or_family, housing_authority,
    or sitting_tenant with written waiver), `applies = false`, no row is needed, and brochure
    age / readiness / earliest sale date are all `none`. -/
theorem cap621_documents_exempt_no_requirements (inp : DocumentsInput)
    (hEx : (effectiveExcluded inp.saleType inp.tenantAgreedNoBrochure).contains .salesBrochure = true)
    (hExP : (effectiveExcluded inp.saleType inp.tenantAgreedNoBrochure).contains .priceList = true)
    (hExA : (effectiveExcluded inp.saleType inp.tenantAgreedNoBrochure).contains .salesArrangements = true) :
    let r := evalDocumentsCore inp
    r.applies = false ∧
    (∀ row ∈ r.rows, row.needed = false) ∧
    r.brochureOldestAllowed? = none ∧
    r.brochureInDate? = none ∧
    r.readyForSaleDate? = none ∧
    r.earliestSaleDate? = none := by
  have hMemB : RuleItem.salesBrochure ∈ effectiveExcluded inp.saleType inp.tenantAgreedNoBrochure :=
    List.contains_iff_mem.mp hEx
  have hMemP : RuleItem.priceList ∈ effectiveExcluded inp.saleType inp.tenantAgreedNoBrochure :=
    List.contains_iff_mem.mp hExP
  have hMemA : RuleItem.salesArrangements ∈ effectiveExcluded inp.saleType inp.tenantAgreedNoBrochure :=
    List.contains_iff_mem.mp hExA
  unfold evalDocumentsCore
  simp [allDocKinds, hMemB, hMemP, hMemA, DocKind.toRuleItem, collectKnownEarliest, maxYmdOption]

/-- For a covered `preliminary_agreement_signed` event, `evalRegisterCore` emits exactly two
    entries: `e1` (`59(2)(a)`, `within_24_hours`, `addDays eventDate 1`, `time? = eventTime?`)
    and `e2` (`59(2)(c)`, `on_this_day`, `time? = none`). -/
theorem cap621_register_preliminary_two_entries (inp : RegisterInput)
    (hApp : (evalRegisterCore inp).applies = true)
    (hPrelim : inp.event = .preliminaryAgreementSigned) :
    let r := evalRegisterCore inp
    r.entries.length = 2 ∧
    (∃ e1 e2, r.entries = [e1, e2] ∧
      e1.sectionCode = "59(2)(a)" ∧
      e1.whenCode = "within_24_hours" ∧
      e1.date = addDays inp.eventDate registerPreliminaryDays ∧
      e1.time? = inp.eventTime? ∧
      e2.sectionCode = "59(2)(c)" ∧
      e2.whenCode = "on_this_day" ∧
      e2.time? = none) := by
  unfold evalRegisterCore at hApp ⊢
  cases hEx : (baseExcluded inp.saleType).contains .register with
  | true =>
    have hMem : RuleItem.register ∈ baseExcluded inp.saleType := List.contains_iff_mem.mp hEx
    simp [hMem] at hApp
  | false =>
    simp only [Bool.not_false, Bool.not_true, Bool.false_eq_true, ↓reduceIte,
      hPrelim, beq_self_eq_true, RegisterEvent.sectionCode]
    exact ⟨rfl, _, _, rfl, rfl, rfl, rfl, rfl, rfl, rfl, rfl⟩

/-- For any covered non-preliminary event, `evalRegisterCore` emits exactly one entry with
    `sectionCode = event.sectionCode`, `whenCode = "within_1_working_day"`, `time? = none`,
    and `onlyIf? = none`. -/
theorem cap621_register_other_events_one_working_day (inp : RegisterInput)
    (hApp : (evalRegisterCore inp).applies = true)
    (hNotPrelim : inp.event ≠ .preliminaryAgreementSigned) :
    let r := evalRegisterCore inp
    r.entries.length = 1 ∧
    (∃ e, r.entries = [e] ∧
      e.sectionCode = inp.event.sectionCode ∧
      e.whenCode = "within_1_working_day" ∧
      e.time? = none ∧
      e.onlyIf? = none) := by
  unfold evalRegisterCore at hApp ⊢
  cases hEx : (baseExcluded inp.saleType).contains .register with
  | true =>
    have hMem : RuleItem.register ∈ baseExcluded inp.saleType := List.contains_iff_mem.mp hEx
    simp [hMem] at hApp
  | false =>
    have hBeq : (inp.event == .preliminaryAgreementSigned) = false := beq_false_of_ne hNotPrelim
    simp [hBeq]

/-- For `housing_authority`, the Register of Transactions does not apply: empty entries,
    no fine, no holiday coverage guard, and Tier 3 verification. -/
theorem cap621_register_exempt_empty_entries (inp : RegisterInput)
    (hHA : inp.saleType = .housingAuthority) :
    let r := evalRegisterCore inp
    r.applies = false ∧
    r.entries = [] ∧
    r.maxFineCents? = none ∧
    r.holidayCoverageComplete? = none ∧
    r.verificationTier = .tier3Lean4Proved := by
  unfold evalRegisterCore
  simp [hHA, baseExcluded]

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

private def parseDateStrict (field s : String) (enforceLawFrom : Bool) : Except String YMD :=
  match parseISO s with
  | none => .error s!"Invalid ISO date for {field}: {s}"
  | some d =>
    if d.toISO != s then
      .error s!"{field} must use canonical YYYY-MM-DD: {s}"
    else if d.toKey > lastAllowedDate.toKey then
      .error s!"{field} must be no later than {lastAllowedDate.toISO}: {s}"
    else if enforceLawFrom && d.toKey < lawFromDate.toKey then
      .error s!"{field} must be on or after {lawFromDate.toISO}, when Cap. 621 took effect."
    else
      .ok d

private def parseOptDateStrict (field s : String) (enforceLawFrom : Bool) :
    Except String (Option YMD) :=
  if s == "-" then .ok none
  else do
    let d ← parseDateStrict field s enforceLawFrom
    .ok (some d)

private def parseDateCsv (field s : String) (maxLen? : Option Nat) : Except String (List YMD) :=
  if s == "-" then .ok []
  else do
    let parts := s.splitOn ","
    match maxLen? with
    | some m =>
      if parts.length > m then
        throw s!"{field} must be a list of at most {m} dates."
    | none => pure ()
    parts.mapM (fun tok => parseDateStrict field tok false)

private def parseYearCsv (field s : String) : Except String (List Nat) :=
  if s == "-" then .ok []
  else do
    let parts := s.splitOn ","
    parts.mapM (fun tok =>
      if tok.length != 4 || !tok.all Char.isDigit then
        .error s!"Invalid year for {field}: {tok}"
      else
        parseNatBounded field tok 1900 2100)

private def parseTimeStrict (s : String) : Except String String :=
  let parts := s.splitOn ":"
  match parts with
  | [hh, mm] =>
    if hh.length != 2 || mm.length != 2 || !hh.all Char.isDigit || !mm.all Char.isDigit then
      .error s!"event_time must use HH:MM on a 24-hour clock: {s}"
    else
      match hh.toNat?, mm.toNat? with
      | some h, some m =>
        if h ≤ 23 && m ≤ 59 then .ok s
        else .error s!"event_time must use HH:MM on a 24-hour clock: {s}"
      | _, _ => .error s!"event_time must use HH:MM on a 24-hour clock: {s}"
  | _ => .error s!"event_time must use HH:MM on a 24-hour clock: {s}"

private def parseOptTimeStrict (s : String) : Except String (Option String) :=
  if s == "-" then .ok none
  else do
    let t ← parseTimeStrict s
    .ok (some t)

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

private def jOptYmd : Option YMD → String
  | some d => jStr d.toISO
  | none => "null"

private def jSkipped (s : SkippedDay) : String :=
  jObj [
    ("date", jStr s.date.toISO),
    ("reason", jStr s.reason)
  ]

private def jDocRow (r : DocumentRow) : String :=
  jObj [
    ("document", jStr r.kind.toSlug),
    ("needed", jBool r.needed),
    ("section", jStr r.kind.sectionCode),
    ("min_full_days_before_sale", jOptNat r.minFullDays?),
    ("latest_first_full_day", jOptYmd r.latestFirstFullDay?),
    ("first_full_day", jOptYmd r.firstFullDay?),
    ("in_time", jOptBool r.inTime?),
    ("max_fine_hard_copy_cents", jOptNat r.hardCopyFineCents?),
    ("max_fine_website_cents", jOptNat r.websiteFineCents?)
  ]

private def jRegisterEntry (e : RegisterEntry) : String :=
  jObj [
    ("section", jStr e.sectionCode),
    ("when", jStr e.whenCode),
    ("date", jStr e.date.toISO),
    ("time", jOptStr e.time?),
    ("only_if", jOptStr e.onlyIf?)
  ]

private def encodeHolidayGuard (cov? : Option Bool) (covYears : List Nat) :
    List (String × String) :=
  match cov? with
  | none => []
  | some cov => [
    ("holiday_coverage_years", jArr ((distinctSortedNats covYears).map jNat)),
    ("holiday_coverage_complete", jBool cov)
  ]

private def evalAgreementCli (args : List String) : Except String String :=
  match args with
  | [saleTypeStr, prelimStr, priceStr, statedStr, buyerStr, ownerStr, assessStr,
     weatherSuppliedStr, weatherCsv, holidaysCsv, covYearsCsv] => do
    let st ← match parseSaleType saleTypeStr with
      | some v => .ok v
      | none => .error s!"Invalid sale_type: {saleTypeStr}"
    let prelim ← parseDateStrict "preliminary_agreement_date" prelimStr true
    let price ← parseNatBounded "price_cents" priceStr 100 maxCents
    if price % 100 != 0 then
      throw "price_cents must be a whole number of dollars, so a multiple of 100."
    let stated? ← parseOptNatBounded "stated_deposit_cents" statedStr 0 maxCents
    let buyer? ← parseOptDateStrict "buyer_signed_date" buyerStr false
    let owner? ← parseOptDateStrict "owner_signed_date" ownerStr false
    let assess? ← parseOptDateStrict "assessment_date" assessStr false
    let weatherSupplied ← parseBoolStrict "weather_supplied" weatherSuppliedStr
    if !weatherSupplied && weatherCsv != "-" then
      throw "severe_weather_dates must be '-' when weather_supplied is false."
    let weather ← parseDateCsv "severe_weather_dates" weatherCsv (some maxWeatherDates)
    let holidays ← parseDateCsv "holidays" holidaysCsv none
    let covYears ← parseYearCsv "holiday_coverage_years" covYearsCsv
    if owner?.isSome && buyer?.isNone then
      throw "owner_signed_date needs buyer_signed_date."
    for (field, day?) in [("buyer_signed_date", buyer?), ("owner_signed_date", owner?), ("assessment_date", assess?)] do
      match day? with
      | some d =>
        if d.toKey < prelim.toKey then
          throw s!"{field} is before preliminary_agreement_date."
        match assess? with
        | some a =>
          if d.toKey > a.toKey then
            throw s!"{field} is after assessment_date."
        | none => pure ()
      | none => pure ()
    let r := evalAgreementCore {
      saleType := st
      preliminaryDate := prelim
      priceCents := price
      statedDepositCents? := stated?
      buyerSignedDate? := buyer?
      ownerSignedDate? := owner?
      assessmentDate? := assess?
      severeWeatherDates := weather
      holidays := holidays
      coverageYears := covYears
    }
    let theorems := leanTheoremsFor agreementLeanTheorems r.verificationTier
    let weatherFields :=
      if r.applies then [("weekdays_not_counted", jArr (r.skipped.map jSkipped))]
      else []
    .ok (jObj ([
      ("ok", jBool true),
      ("mode", jStr "agreement"),
      ("sale_type", jStr st.toSlug),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (theorems.map jStr)),
      ("rule_id", jStr "cap621.agreement"),
      ("section", jStr "52 and 53"),
      ("applies", jBool r.applies),
      ("preliminary_agreement_date", jStr r.preliminaryDate.toISO),
      ("price_cents", jNat r.priceCents),
      ("preliminary_deposit_cents", jOptNat r.preliminaryDepositCents?),
      ("stated_deposit_is_5_percent", jOptBool r.statedDepositIs5Percent?),
      ("buyer_last_day_to_sign", jOptYmd r.buyerLastDay?),
      ("owner_last_day_to_sign", jOptYmd r.ownerLastDay?),
      ("status", jStr r.status.toSlug),
      ("buyer_in_time", jOptBool r.buyerInTime?),
      ("owner_in_time", jOptBool r.ownerInTime?),
      ("deposit_forfeited_cents", jOptNat r.depositForfeitedCents?),
      ("owner_further_claim_barred", jOptBool r.ownerFurtherClaimBarred?),
      ("owner_late_max_fine_cents", jOptNat r.ownerLateMaxFineCents?)
    ] ++ weatherFields ++ encodeHolidayGuard r.holidayCoverageComplete? covYears))
  | _ => .error "Usage: hk-rules cap621-first-hand agreement <sale_type> <prelim_date> <price_cents> <stated_deposit|-> <buyer_signed|-> <owner_signed|-> <assessment|-> <weather_supplied> <weather_csv|-> <holidays_csv|-> <cov_years_csv|->"

private def evalDocumentsCli (args : List String) : Except String String :=
  match args with
  | [saleTypeStr, saleDateStr, tenantStr, brochureFirstStr, brochureCheckedStr,
     earlierCheckedStr, updatedFirstStr, priceListFirstStr, salesArrFirstStr] => do
    let st ← match parseSaleType saleTypeStr with
      | some v => .ok v
      | none => .error s!"Invalid sale_type: {saleTypeStr}"
    let sale ← parseDateStrict "sale_date" saleDateStr true
    let tenant? ← parseOptBoolStrict "tenant_agreed_no_brochure" tenantStr
    let isTenant := st == .sittingTenant
    if tenant?.isSome != isTenant then
      throw "Supply tenant_agreed_no_brochure for sitting_tenant, and only then."
    let tenantWaived := tenant?.getD false
    let excluded := effectiveExcluded st tenantWaived
    let bFirst? ← parseOptDateStrict "brochure_first_full_day" brochureFirstStr false
    let bChecked? ← parseOptDateStrict "brochure_checked_date" brochureCheckedStr false
    let eChecked? ← parseOptDateStrict "earlier_brochure_checked_date" earlierCheckedStr false
    let uFirst? ← parseOptDateStrict "updated_brochure_first_full_day" updatedFirstStr false
    let pFirst? ← parseOptDateStrict "price_list_first_full_day" priceListFirstStr false
    let sFirst? ← parseOptDateStrict "sales_arrangements_first_full_day" salesArrFirstStr false
    match bChecked? with
    | some c =>
      if c.toKey > sale.toKey then
        throw "brochure_checked_date is after sale_date. Give the date for the brochure used on sale_date."
    | none => pure ()
    if eChecked?.isSome != uFirst?.isSome || (eChecked?.isSome && bChecked?.isNone) then
      throw "Supply earlier_brochure_checked_date, updated_brochure_first_full_day and brochure_checked_date together."
    match eChecked?, bChecked?, uFirst? with
    | some e, some c, some u =>
      if !(e.toKey < c.toKey && c.toKey ≤ u.toKey && u.toKey ≤ sale.toKey) then
        throw "These dates must run in order: earlier_brochure_checked_date, brochure_checked_date, updated_brochure_first_full_day, sale_date."
      match bFirst? with
      | some bf =>
        if bf.toKey ≥ u.toKey then
          throw "brochure_first_full_day must be before updated_brochure_first_full_day: count the earlier version too."
      | none => pure ()
    | _, _, _ => pure ()
    if excluded.contains .salesBrochure && (bFirst?.isSome || bChecked?.isSome) then
      throw "This sale does not need the sales brochure. Omit its dates."
    if excluded.contains .priceList && pFirst?.isSome then
      throw "This sale does not need the price list. Omit its dates."
    if excluded.contains .salesArrangements && sFirst?.isSome then
      throw "This sale does not need the sales arrangements. Omit its dates."
    let r := evalDocumentsCore {
      saleType := st
      saleDate := sale
      tenantAgreedNoBrochure := tenantWaived
      brochureFirst? := bFirst?
      brochureChecked? := bChecked?
      earlierBrochureChecked? := eChecked?
      updatedBrochureFirst? := uFirst?
      priceListFirst? := pFirst?
      salesArrangementsFirst? := sFirst?
    }
    let theorems := leanTheoremsFor documentsLeanTheorems r.verificationTier
    .ok (jObj [
      ("ok", jBool true),
      ("mode", jStr "documents"),
      ("sale_type", jStr st.toSlug),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (theorems.map jStr)),
      ("rule_id", jStr "cap621.documents"),
      ("section", jStr "25, 32 and 47"),
      ("applies", jBool r.applies),
      ("sale_date", jStr r.saleDate.toISO),
      ("documents", jArr (r.rows.map jDocRow)),
      ("brochure_oldest_allowed_date", jOptYmd r.brochureOldestAllowed?),
      ("brochure_in_date", jOptBool r.brochureInDate?),
      ("brochure_usable_until", jOptYmd r.brochureUsableUntil?),
      ("earlier_brochure_usable_until", jOptYmd r.earlierBrochureUsableUntil?),
      ("brochure_in_date_for_7_days_before", jOptBool r.brochureInDate7DaysBefore?),
      ("ready_for_sale_date", jOptBool r.readyForSaleDate?),
      ("earliest_sale_date", jOptYmd r.earliestSaleDate?)
    ])
  | _ => .error "Usage: hk-rules cap621-first-hand documents <sale_type> <sale_date> <tenant_no_brochure|-> <brochure_first|-> <brochure_checked|-> <earlier_checked|-> <updated_first|-> <price_list_first|-> <sales_arr_first|->"

private def evalRegisterCli (args : List String) : Except String String :=
  match args with
  | [saleTypeStr, eventStr, eventDateStr, eventTimeStr,
     weatherSuppliedStr, weatherCsv, holidaysCsv, covYearsCsv] => do
    let st ← match parseSaleType saleTypeStr with
      | some v => .ok v
      | none => .error s!"Invalid sale_type: {saleTypeStr}"
    let ev ← match parseRegisterEvent eventStr with
      | some v => .ok v
      | none => .error s!"Invalid event: {eventStr}"
    let evDate ← parseDateStrict "event_date" eventDateStr true
    let evTime? ← parseOptTimeStrict eventTimeStr
    if evTime?.isSome && ev != .preliminaryAgreementSigned then
      throw "event_time applies only to preliminary_agreement_signed."
    let weatherSupplied ← parseBoolStrict "weather_supplied" weatherSuppliedStr
    if !weatherSupplied && weatherCsv != "-" then
      throw "severe_weather_dates must be '-' when weather_supplied is false."
    let weather ← parseDateCsv "severe_weather_dates" weatherCsv (some maxWeatherDates)
    let holidays ← parseDateCsv "holidays" holidaysCsv none
    let covYears ← parseYearCsv "holiday_coverage_years" covYearsCsv
    let r := evalRegisterCore {
      saleType := st
      event := ev
      eventDate := evDate
      eventTime? := evTime?
      severeWeatherDates := weather
      holidays := holidays
      coverageYears := covYears
    }
    let theorems := leanTheoremsFor registerLeanTheorems r.verificationTier
    let weatherFields :=
      if r.applies then [("weekdays_not_counted", jArr (r.skipped.map jSkipped))]
      else []
    .ok (jObj ([
      ("ok", jBool true),
      ("mode", jStr "register"),
      ("sale_type", jStr st.toSlug),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (theorems.map jStr)),
      ("rule_id", jStr "cap621.register"),
      ("section", jStr "59"),
      ("applies", jBool r.applies),
      ("event", jStr r.event.toSlug),
      ("event_date", jStr r.eventDate.toISO),
      ("entries", jArr (r.entries.map jRegisterEntry)),
      ("max_fine_cents", jOptNat r.maxFineCents?)
    ] ++ weatherFields ++ encodeHolidayGuard r.holidayCoverageComplete? covYears))
  | _ => .error "Usage: hk-rules cap621-first-hand register <sale_type> <event> <event_date> <event_time|-> <weather_supplied> <weather_csv|-> <holidays_csv|-> <cov_years_csv|->"

def evalCap621Cli (args : List String) : Except String String :=
  match args with
  | "agreement" :: rest => evalAgreementCli rest
  | "documents" :: rest => evalDocumentsCli rest
  | "register" :: rest => evalRegisterCli rest
  | _ => .error "Usage: hk-rules cap621-first-hand <agreement|documents|register> ..."

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runCap621Cli (args : List String) : IO UInt32 :=
  runCli (evalCap621Cli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap621-first-hand", runCap621Cli)
]

end HKRules.Rules.Cap621.FirstHandSales
