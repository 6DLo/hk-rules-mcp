/-
  HKRules.Rules.IP.CopyrightDuration
  Clean-room formalization of the duration of copyright in Hong Kong (Cap. 528):
  - ss. 17 to 21 for works made on or after 27 June 1997
  - Schedule 2 paras. 5, 7, 8 and 13 for works made before that date, on the facts immediately before it
  Every period runs from the end of the calendar year of an event and ends on a 31 December.
  Cases under other sections, or left open by the text, are answered `not_determined`.
  Mirrors `hk_rules_mcp/rules/cap528_copyright_duration.py`.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.IP.CopyrightDuration

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Statutory parameters -/

/-- General period in years (ss. 17 to 20). -/
def generalYears : Nat := 50

/-- Period for typographical arrangements in years (s. 21). -/
def typographicalYears : Nat := 25

/-- Commencement of Cap. 528 (`1997-06-27`). -/
def commencement : YMD := ⟨1997, 6, 27⟩

/-- Copyright Act 1911 in force in Hong Kong (`1912-07-01`). -/
def act1911 : YMD := ⟨1912, 7, 1⟩

/-- Dividing day in Sch. 2 for films, photographs, sound recordings and broadcasts (`1972-12-12`). -/
def sch2Day1972 : YMD := ⟨1972, 12, 12⟩

/-- Main provisions of the 1956 Act in operation in Hong Kong (`1973-01-01`). -/
def act1956 : YMD := ⟨1973, 1, 1⟩

/-- First day of protection for cable programmes (`1994-03-11`, Sch. 2 para. 8). -/
def cableDay : YMD := ⟨1994, 3, 11⟩

/-- First day of the "communicated to the public" wording (`2023-05-01`). -/
def communicationDay : YMD := ⟨2023, 5, 1⟩

/-- `a` is strictly before `b`. -/
def before (a b : YMD) : Bool := decide (a.toKey < b.toKey)

/-! ## Inputs -/

inductive WorkType where
  | literaryDramaticMusical | artisticOther | photograph | engraving
  | soundRecording | film | broadcast | cableProgramme | typographicalArrangement
  deriving Repr, DecidableEq

inductive CopyrightClass where
  | ordinary | government | ordinanceOrBill | legislativeCouncil | internationalOrganization
  deriving Repr, DecidableEq

inductive Authorship where
  | allKnown | someKnown | unknown | noSuchPerson
  deriving Repr, DecidableEq

/-- Death of the last identified author to die, or a living one. -/
inductive Death where
  | alive
  | on (d : YMD)
  deriving Repr, DecidableEq

/-- First authorised release or publication, or none so far. -/
inductive FirstAct where
  | never
  | on (d : YMD)
  deriving Repr, DecidableEq

inductive TransmissionType where
  | broadcast | cableProgramme
  deriving Repr, DecidableEq

structure Facts where
  workType : WorkType
  asOf : YMD
  made : Option YMD := none
  copyrightClass : CopyrightClass := .ordinary
  authorship : Option Authorship := none
  lastDeath : Option Death := none
  identityKnown : Option YMD := none
  available : Option FirstAct := none
  actUnlisted : Bool := false
  published : Option FirstAct := none
  filmArrangerDead : Option Bool := none
  original : Option (TransmissionType × YMD) := none
  deriving Repr, DecidableEq

/-! ## Outcomes -/

inductive Rule where
  | s17Life | s17Made | s17Available | s17Computer
  | s18Made | s18Released
  | s19Life | s19Made | s19Available | s19NoPerson
  | s20Transmitted | s20Repeat | s20RepeatLate
  | s21Published
  | excluded
  | posthumous | engravingPosthumous | photoTaken | photoPublished
  | soundMade | soundPublishedBefore | filmPublished
  | anonPublished | anonUnpublished | anonAvailable
  | neverExploited | engravingUnpublished | photoUnpublished | filmUnpublished
  | soundUnpublished | soundPublishedAfter
  deriving Repr, DecidableEq

/-- Rule code and provisions (without the Sch. 2 para. 13(6) or 13(3) route to ss. 17 to 21). -/
def Rule.info : Rule → String × String
  | .s17Life => ("s17_2_life", "s. 17(2), (7)")
  | .s17Made => ("s17_3_a_made", "s. 17(3)(a)")
  | .s17Available => ("s17_3_b_available", "s. 17(3)(b)")
  | .s17Computer => ("s17_6_computer_generated", "s. 17(6)")
  | .s18Made => ("s18_2_a_made", "s. 18(2)(a)")
  | .s18Released => ("s18_2_b_released", "s. 18(2)(b)")
  | .s19Life => ("s19_2_life", "s. 19(2), (3)")
  | .s19Made => ("s19_4_a_made", "s. 19(4)(a)")
  | .s19Available => ("s19_4_b_available", "s. 19(4)(b)")
  | .s19NoPerson => ("s19_7_no_such_person", "s. 19(7)")
  | .s20Transmitted => ("s20_2_transmitted", "s. 20(2)")
  | .s20Repeat => ("s20_3_repeat", "s. 20(3)")
  | .s20RepeatLate => ("s20_3_repeat_after_expiry", "s. 20(3)")
  | .s21Published => ("s21_published", "s. 21")
  | .excluded => ("sch2_8_excluded", "Sch. 2 para. 8")
  | .posthumous => ("sch2_13_2_a_posthumous", "Sch. 2 para. 13(2)(a); 1956 Act s. 2(3) proviso")
  | .engravingPosthumous =>
    ("sch2_13_2_b_engraving", "Sch. 2 para. 13(2)(b); 1956 Act s. 3(4) proviso (a)")
  | .photoTaken => ("sch2_13_2_c_photo_taken", "Sch. 2 para. 13(2)(c); 1956 Act Sch. 7 para. 2")
  | .photoPublished =>
    ("sch2_13_2_c_photo_published", "Sch. 2 para. 13(2)(c); 1956 Act s. 3(4) proviso (b)")
  | .soundMade => ("sch2_13_2_d_sound_made", "Sch. 2 para. 13(2)(d); 1956 Act Sch. 7 para. 11")
  | .soundPublishedBefore =>
    ("sch2_13_2_d_sound_published", "Sch. 2 para. 13(2)(d); 1956 Act s. 12(3)")
  | .filmPublished =>
    ("sch2_13_2_e_film_published",
      "Sch. 2 para. 13(2)(e); 1956 Act s. 13(3) as modified for Hong Kong")
  | .anonPublished =>
    ("sch2_13_3_a_anonymous_published", "Sch. 2 para. 13(3)(a); 1956 Act Sch. 2")
  | .anonUnpublished => ("sch2_13_3_b_anonymous_unpublished", "Sch. 2 para. 13(3)(b)")
  | .anonAvailable => ("sch2_13_3_b_anonymous_available", "Sch. 2 para. 13(3)(b); s. 17(3)(b)")
  | .neverExploited => ("sch2_13_4_a_never_exploited", "Sch. 2 para. 13(4)(a)")
  | .engravingUnpublished => ("sch2_13_4_b_engraving_unpublished", "Sch. 2 para. 13(4)(b)")
  | .photoUnpublished => ("sch2_13_4_c_photo_unpublished", "Sch. 2 para. 13(4)(c)")
  | .filmUnpublished => ("sch2_13_4_d_film_unpublished", "Sch. 2 para. 13(4)(d)")
  | .soundUnpublished => ("sch2_13_5_sound_unpublished", "Sch. 2 para. 13(5)")
  | .soundPublishedAfter => ("sch2_13_5_sound_published", "Sch. 2 para. 13(5)")

/-- True for a rule in ss. 17 to 21, which an existing work reaches through Sch. 2 para. 13. -/
def Rule.inMainSections : Rule → Bool
  | .s17Life | .s17Made | .s17Available | .s17Computer | .s18Made | .s18Released
  | .s19Life | .s19Made | .s19Available | .s19NoPerson
  | .s20Transmitted | .s20Repeat | .s20RepeatLate | .s21Published => true
  | _ => false

inductive StartEvent where
  | making | lastKnownDeath | firstMadeAvailable | firstPublished
  | transmission | originalTransmission | commencement
  deriving Repr, DecidableEq

def StartEvent.toSlug : StartEvent → String
  | .making => "making"
  | .lastKnownDeath => "last_known_death"
  | .firstMadeAvailable => "first_made_available"
  | .firstPublished => "first_published"
  | .transmission => "transmission"
  | .originalTransmission => "original_transmission"
  | .commencement => "commencement"

inductive Reason where
  | specialClass | before1912 | filmBefore1972 | december1972
  | computerBefore | filmAnonymity | jointPartlyKnown | actUnlisted
  deriving Repr, DecidableEq

def Reason.toSlug : Reason → String
  | .specialClass => "special_copyright_class"
  | .before1912 => "made_before_1912_07_01"
  | .filmBefore1972 => "film_made_before_1972_12_12"
  | .december1972 => "made_1972_12_12_to_1972_12_31"
  | .computerBefore => "computer_generated_before_commencement"
  | .filmAnonymity => "film_anonymity_before_commencement"
  | .jointPartlyKnown => "joint_authors_partly_known_before_commencement"
  | .actUnlisted => "act_unlisted_before_commencement"

inductive Note where
  | livingAuthor | releaseMayChange | identificationMayChange
  | identityInTime | identityTooLate | identityBeforeCommencement
  | eventAfterPeriod | fixedAtCommencement | lapsedBefore | anonymousAssumed | deathBeforeMaking
  | exactDay | earlierDisregarded | releaseLongAfterMaking | actUnlisted | underlyingWorks
  deriving Repr, DecidableEq

def Note.toSlug : Note → String
  | .livingAuthor => "living_author"
  | .releaseMayChange => "release_may_change_date"
  | .identificationMayChange => "identification_may_change_date"
  | .identityInTime => "identity_known_in_time"
  | .identityTooLate => "identity_known_too_late"
  | .identityBeforeCommencement => "identity_known_before_commencement"
  | .eventAfterPeriod => "event_after_period"
  | .fixedAtCommencement => "fixed_at_commencement"
  | .lapsedBefore => "expired_before_commencement"
  | .anonymousAssumed => "anonymous_or_pseudonymous_assumed"
  | .deathBeforeMaking => "death_before_making"
  | .exactDay => "exact_day_matters"
  | .earlierDisregarded => "earlier_transmission_disregarded"
  | .releaseLongAfterMaking => "release_long_after_making"
  | .actUnlisted => "act_unlisted"
  | .underlyingWorks => "underlying_works_separate"

/-- A period of `years` years from the end of `year`. -/
structure Period where
  rule : Rule
  event : StartEvent
  year : Nat
  years : Nat := generalYears
  releaseOpen : Bool := false
  identityOpen : Bool := false
  usesAvailable : Bool := false
  notes : List Note := []
  deriving Repr, DecidableEq

/-- Last calendar year of the period. -/
def Period.expiryYear (p : Period) : Nat := p.year + p.years

inductive Outcome where
  | dated (p : Period)
  /-- A known author is living: the period of life + 50 has not begun. -/
  | living (rule : Rule) (usesAvailable : Bool) (notes : List Note)
  | noCopyright (rule : Rule)
  | notDetermined (reason : Reason)
  deriving Repr, DecidableEq

/-! ## Decision -/

/-- A fact that the applicable rule needs. -/
def need {α : Type} (value : Option α) (field : String) : Except String α :=
  match value with
  | some v => .ok v
  | none => .error s!"Field '{field}' is needed for this work."

/-- 50 years from making, restarted by a first release within that period (ss. 17(3), 18(2), 19(4)). -/
def madeOrFirstAct (made : YMD) (first : FirstAct) (madeRule actRule : Rule) : Period :=
  match first with
  | .never =>
    { rule := madeRule, event := .making, year := made.year, releaseOpen := true,
      usesAvailable := true }
  | .on d =>
    if d.year > made.year + generalYears then
      { rule := madeRule, event := .making, year := made.year, usesAvailable := true,
        notes := [.eventAfterPeriod] }
    else
      { rule := actRule, event := .firstMadeAvailable, year := d.year, usesAvailable := true }

/-- Life of the last identified author + 50 years (ss. 17(2), (7) and 19(2), (3)). -/
def lifeTerm (rule : Rule) (death : Death) (someKnown : Bool) : Outcome :=
  match death with
  | .alive => .living rule false [.livingAuthor]
  | .on d => 
    .dated { rule := rule, event := .lastKnownDeath, year := d.year, identityOpen := someKnown }

/-- Record that an answer by life + 50 follows an identification within the period. -/
def Outcome.markIdentified (usesAvailable : Bool) : Outcome → Outcome
  | .dated p => .dated { p with usesAvailable := usesAvailable, notes := .identityInTime :: p.notes }
  | .living r _ notes => .living r usesAvailable (.identityInTime :: notes)
  | o => o

/-- Ss. 17(4), 19(5), Sch. 2 para. 13(3): life + 50 applies if an identity became known in time. -/
def afterIdentification (f : Facts) (unknownTerm : Period) (lifeRule : Rule) : Except String Outcome :=
  match f.identityKnown with
  | none => .ok (.dated { unknownTerm with identityOpen := true })
  | some d =>
    if d.year > unknownTerm.expiryYear then
      .ok (.dated 
        { unknownTerm with notes := unknownTerm.notes ++ [.identityTooLate] })
    else do
      let death ← need f.lastDeath "last_known_death_date"
      return (lifeTerm lifeRule death (f.authorship == some .someKnown)).markIdentified
        unknownTerm.usesAvailable

/-- Ss. 17 and 19. -/
def newAuthored (f : Facts) (made : YMD) : Except String Outcome := do
  let isFilm := f.workType == .film
  let lifeRule := if isFilm then Rule.s19Life else Rule.s17Life
  match ← need f.authorship "authorship" with
  | .noSuchPerson =>
    return .dated
      { rule := if isFilm then .s19NoPerson else .s17Computer, event := .making, year := made.year }
  | authorship =>
    if authorship != .unknown && f.identityKnown.isNone then
      let death ← need f.lastDeath "last_known_death_date"
      return lifeTerm lifeRule death (authorship == .someKnown)
    else
      let first ← need f.available "first_made_available_date"
      let term := madeOrFirstAct made first
        (if isFilm then .s19Made else .s17Made) (if isFilm then .s19Available else .s17Available)
      afterIdentification f term lifeRule

/-- First protected day of each kind of transmission (Sch. 2 para. 8). -/
def TransmissionType.firstDay : TransmissionType → YMD
  | .broadcast => sch2Day1972
  | .cableProgramme => cableDay

/-- S. 20 and Sch. 2 para. 8. -/
def transmission (kind : TransmissionType) (made : YMD) (original : Option (TransmissionType × YMD)) :
    Outcome :=
  let own : Period := { rule := .s20Transmitted, event := .transmission, year := made.year }
  if before made kind.firstDay then .noCopyright .excluded
  else
    match original with
    | none => .dated own
    | some (originalKind, d) =>
      if before d originalKind.firstDay then .dated { own with notes := [.earlierDisregarded] }
      else if made.year > d.year + generalYears then .noCopyright .s20RepeatLate
      else .dated { rule := .s20Repeat, event := .originalTransmission, year := d.year }

/-- A period fixed at the end of 2047 by the facts at commencement (Sch. 2 para. 13(4)). -/
def fixedAt2047 (rule : Rule) : Period :=
  { rule := rule, event := .commencement, year := commencement.year, notes := [.fixedAtCommencement] }

/-- 50 years from the end of 1997 (Sch. 2 para. 13(3)(b) and (5)). -/
def fromCommencement (rule : Rule) : Period :=
  { rule := rule, event := .commencement, year := commencement.year }

/-- Sch. 2 para. 13(3): anonymous and pseudonymous works other than photographs. -/
def existingAnonymous (f : Facts) : Except String Outcome := do
  let unpublished (_ : Unit) : Except String Outcome := do
    let base := { fromCommencement .anonUnpublished with
      usesAvailable := true, notes := [.anonymousAssumed] }
    match ← need f.available "first_made_available_date" with
    | .never => afterIdentification f { base with releaseOpen := true } .s17Life
    | .on a =>
      if before a commencement then afterIdentification f base .s17Life
      else if a.year > base.expiryYear then
        afterIdentification f { base with notes := [.anonymousAssumed, .eventAfterPeriod] } .s17Life
      else
        afterIdentification f
          { base with rule := .anonAvailable, event := .firstMadeAvailable, year := a.year } .s17Life
  match ← need f.published "first_published_date" with
  | .never => unpublished ()
  | .on d =>
    if before d commencement then
      afterIdentification f
        { rule := .anonPublished, event := .firstPublished, year := d.year,
          notes := [.anonymousAssumed] } .s17Life
    else unpublished ()

/-- Sch. 2 para. 13(2)(a), (b), (4)(a), (b) and (6): an identified author. -/
def existingKnown (f : Facts) : Except String Outcome := do
  let death ← need f.lastDeath "last_known_death_date"
  let life := lifeTerm .s17Life death (f.authorship == some .someKnown)
  match death with
  | .alive => return life
  | .on died =>
    if f.workType == .artisticOther || !before died commencement then return life
    else if f.workType == .engraving then
      match ← need f.published "first_published_date" with
      | .never => return .dated (fixedAt2047 .engravingUnpublished)
      | .on d =>
        if !before d commencement then return .dated (fixedAt2047 .engravingUnpublished)
        else if !before died d then return life
        else return .dated { rule := .engravingPosthumous, event := .firstPublished, year := d.year }
    else
      match ← need f.available "first_made_available_date" with
      | .never => return .dated (fixedAt2047 .neverExploited)
      | .on d =>
        if !before d commencement then return .dated (fixedAt2047 .neverExploited)
        else if f.actUnlisted then return .notDetermined .actUnlisted
        else if !before died d then return life
        else return .dated { rule := .posthumous, event := .firstMadeAvailable, year := d.year }

/-- Existing literary, dramatic, musical and artistic works other than photographs. -/
def existingAuthored (f : Facts) : Except String Outcome := do
  match ← need f.authorship "authorship" with
  | .noSuchPerson => return .notDetermined .computerBefore
  | .someKnown =>
    if f.lastDeath == some .alive && f.identityKnown.isNone then
      return lifeTerm .s17Life .alive true
    else return .notDetermined .jointPartlyKnown
  | .unknown => existingAnonymous f
  | .allKnown =>
    match f.identityKnown with
    | none => existingKnown f
    | some known =>
      if !before known commencement then existingAnonymous f
      else
        match ← need f.published "first_published_date" with
        | .never => existingKnown f
        | .on d =>
          if d.year + generalYears < known.year then existingAnonymous f else existingKnown f

/-- Sch. 2 para. 13(2)(c) and (4)(c). -/
def existingPhotograph (f : Facts) (made : YMD) : Except String Outcome := do
  if before made sch2Day1972 then
    return .dated { rule := .photoTaken, event := .making, year := made.year }
  else
    match ← need f.published "first_published_date" with
    | .never => return .dated (fixedAt2047 .photoUnpublished)
    | .on d =>
      if before d commencement then
        return .dated { rule := .photoPublished, event := .firstPublished, year := d.year }
      else return .dated (fixedAt2047 .photoUnpublished)

/-- Sch. 2 para. 13(2)(d) and (5). -/
def existingSound (f : Facts) (made : YMD) : Except String Outcome := do
  if before made sch2Day1972 then
    return .dated { rule := .soundMade, event := .making, year := made.year }
  else
    match ← need f.published "first_published_date" with
    | .never => return .dated { fromCommencement .soundUnpublished with releaseOpen := true }
    | .on d =>
      if d.year > commencement.year + generalYears then
        return .dated { fromCommencement .soundUnpublished with notes := [.eventAfterPeriod] }
      else
        return .dated
          { rule := if before d commencement then .soundPublishedBefore else .soundPublishedAfter,
            event := .firstPublished, year := d.year }

/-- Sch. 2 para. 13(2)(e), (4)(d) and (6). A film-maker known before commencement was simply a known one
    on the facts that para. 13(1) looks at. -/
def existingFilm (f : Facts) (made : YMD) : Except String Outcome := do
  let knownLater := f.identityKnown.filter (!before · commencement)
  let unpublished (_ : Unit) : Except String Outcome := do
    let authorship ← need f.authorship "authorship"
    if authorship == .unknown || knownLater.isSome then return .notDetermined .filmAnonymity
    else if ← need f.filmArrangerDead "film_arranger_dead_at_commencement" then
      return .dated (fixedAt2047 .filmUnpublished)
    else newAuthored { f with identityKnown := none } made
  match ← need f.published "first_published_date" with
  | .never => unpublished ()
  | .on d =>
    if before d commencement then
      match knownLater with
      | none =>
        return .dated
          { rule := .filmPublished, event := .firstPublished, year := d.year,
            identityOpen := f.authorship == none || f.authorship == some .unknown }
      | some known =>
        if known.year > d.year + generalYears then
          return .dated
            { rule := .filmPublished, event := .firstPublished, year := d.year, notes := [.identityTooLate] }
        else return .notDetermined .filmAnonymity
    else unpublished ()

/-- Works made before commencement, other than transmissions and typographical arrangements. -/
def existingWork (f : Facts) (made : YMD) : Except String Outcome :=
  -- A photograph or sound recording that old had 50 years from making at most (1956 Act Sch. 7).
  if before made act1911 && f.workType != .photograph && f.workType != .soundRecording then
    .ok (.notDetermined .before1912)
  else
    let inGap := !before made sch2Day1972 && before made act1956
    match f.workType with
    | .film =>
      if before made sch2Day1972 then .ok (.notDetermined .filmBefore1972)
      else if inGap then .ok (.notDetermined .december1972)
      else existingFilm f made
    | .photograph =>
      if inGap then .ok (.notDetermined .december1972) else existingPhotograph f made
    | .soundRecording =>
      if inGap then .ok (.notDetermined .december1972) else existingSound f made
    | _ => existingAuthored f

/-- Works made on or after commencement, other than transmissions and typographical arrangements. -/
def newWork (f : Facts) (made : YMD) : Except String Outcome :=
  match f.workType with
  | .soundRecording => do
    let first ← need f.available "first_made_available_date"
    return .dated (madeOrFirstAct made first .s18Made .s18Released)
  | _ => newAuthored f made

/-- S. 21. -/
def typographical (f : Facts) : Except String Outcome := do
  match ← need f.published "first_published_date" with
  | .never => throw "Field 'first_published_date' must be a date: s. 21 covers published editions only."
  | .on d =>
    return .dated
      { rule := .s21Published, event := .firstPublished, year := d.year,
        years := typographicalYears }

/-- The rule that governs a work, and the period it gives. It does not look at `asOf`. -/
def decideOutcome (f : Facts) : Except String Outcome :=
  if f.copyrightClass ≠ .ordinary then .ok (.notDetermined .specialClass)
  else
    match f.workType with
    | .typographicalArrangement => typographical f
    | .broadcast => do return transmission .broadcast (← need f.made "made_date") f.original
    | .cableProgramme => do return transmission .cableProgramme (← need f.made "made_date") f.original
    | _ => do
      let made ← need f.made "made_date"
      if before made commencement then existingWork f made else newWork f made

/-! ## Receipt -/

inductive Status where
  | inCopyright | expired | noCopyright | notDetermined
  deriving Repr, DecidableEq

def Status.toSlug : Status → String
  | .inCopyright => "in_copyright"
  | .expired => "expired"
  | .noCopyright => "no_copyright"
  | .notDetermined => "not_determined"

structure Receipt where
  steppedDown : Bool
  existing : Bool
  status : Status
  expiry : Option YMD
  firstDayAfter : Option YMD
  isFinal : Bool
  termYears : Option Nat
  event : Option StartEvent
  fromYear : Option Nat
  rule : Option Rule
  reason : Option Reason
  notes : List Note
  deriving Repr, DecidableEq

def FirstAct.date? : FirstAct → Option YMD
  | .never => none
  | .on d => some d

def Death.date? : Death → Option YMD
  | .alive => none
  | .on d => some d

/-- Made before commencement; a typographical arrangement is made by its publication. -/
def Facts.isExisting (f : Facts) : Bool :=
  let made := if f.workType == .typographicalArrangement then f.published.bind (·.date?) else f.made
  made.any (before · commencement)

/-- Moving an event within its calendar year, across a dividing day, can change the answer. Other events
    in 1997 cannot: 50 years from the end of 1997 is also the period fixed at commencement. With
    `actDateMatters`, the day of an unlisted act in 2023 decides whether the law then named it. -/
def Facts.exactDayMatters (f : Facts) (actDateMatters : Bool) : Bool :=
  let transmitted (kind : TransmissionType) (made : YMD) : Bool :=
    made.year == kind.firstDay.year ||
      f.original.any (fun (originalKind, d) => d.year == originalKind.firstDay.year)
  let in1997 (d : Option YMD) : Bool := d.any (·.year == commencement.year)
  let recorded := f.workType == .photograph || f.workType == .soundRecording
  if f.copyrightClass ≠ .ordinary then false
  else
    match f.workType, f.made with
    | _, none | .typographicalArrangement, _ => false
    | .broadcast, some made => transmitted .broadcast made
    | .cableProgramme, some made => transmitted .cableProgramme made
    | workType, some made =>
      made.year == commencement.year ||
        (actDateMatters && workType != .literaryDramaticMusical &&
          (f.available.bind (·.date?)).any (·.year == communicationDay.year)) ||
        (made.year == act1911.year && !recorded) ||
        (made.year == sch2Day1972.year && (recorded || workType == .film)) ||
        (before made commencement && !recorded && made.year != act1911.year &&
          (in1997 f.identityKnown ||
            (workType == .film && in1997 (f.published.bind (·.date?))) ||
            (f.actUnlisted && workType == .literaryDramaticMusical &&
              (in1997 (f.lastDeath.bind (·.date?)) || in1997 (f.available.bind (·.date?))))))

/-- Sound recordings, films, transmissions and typographical arrangements embody other works. -/
def WorkType.embodiesOtherWorks : WorkType → Bool
  | .literaryDramaticMusical | .artisticOther | .photograph | .engraving => false
  | _ => true

/-- The first act is of an unlisted kind and its date plays a part. -/
def Facts.unlistedAct (f : Facts) (usesAvailable : Bool) : Bool :=
  usesAvailable && f.actUnlisted && (f.available.bind (·.date?)).isSome

/-- The date assumes that an act counts which ss. 17 to 19 did not name when it was done. S. 17(5)(a) does
    not name exhibition at any time. -/
def Facts.assumedAct (f : Facts) (usesAvailable : Bool) : Bool :=
  f.unlistedAct usesAvailable &&
    (f.workType == .literaryDramaticMusical || (f.available.bind (·.date?)).any (before · communicationDay))

/-- A person known at commencement, under a rule other than life + 50, where the closing words of Sch. 2
    para. 13(3) could be read to give life + 50 instead. -/
def Facts.literalReading (f : Facts) (p : Period) : Bool :=
  f.identityKnown.isSome && !p.notes.contains .identityTooLate &&
    [Rule.posthumous, .engravingPosthumous, .filmPublished, .neverExploited, .engravingUnpublished,
      .filmUnpublished].contains p.rule

/-- Sch. 2 para. 13(3)(b) with a first release more than 50 years after making: it refers to s. 17(5),
    which has no period of its own. -/
def Facts.lateRelease (f : Facts) (p : Period) : Bool :=
  p.rule == .anonAvailable && f.made.any (fun made => decide (p.year > made.year + generalYears))

/-- The last author is recorded as dying before the work was made: worth a check, not an error. -/
def Facts.diedBeforeMaking (f : Facts) (event : StartEvent) : Bool :=
  event == .lastKnownDeath && f.workType != .film && f.authorship == some .allKnown &&
    (f.lastDeath.bind (·.date?)).any (fun d => f.made.any (before d ·))

def report (f : Facts) (o : Outcome) : Receipt :=
  let tail (usesAvailable : Bool) : List Note :=
    (if f.assumedAct usesAvailable then [.actUnlisted] else []) ++
      (if f.exactDayMatters (f.unlistedAct usesAvailable) then [.exactDay] else []) ++
      (if f.workType.embodiesOtherWorks then [.underlyingWorks] else [])
  let blank : Receipt :=
    { steppedDown := false, existing := f.isExisting, status := .noCopyright, expiry := none,
      firstDayAfter := none, isFinal := false, termYears := none, event := none, fromYear := none,
      rule := none, reason := none, notes := tail false }
  match o with
  | .notDetermined reason =>
    { blank with steppedDown := true, status := .notDetermined, reason := some reason }
  | .noCopyright rule => { blank with rule := some rule }
  | .living rule usesAvailable notes =>
    { blank with
      steppedDown := f.assumedAct usesAvailable, status := .inCopyright, termYears := some generalYears,
      event := some .lastKnownDeath, rule := some rule, notes := notes ++ tail usesAvailable }
  | .dated p =>
    let isExpired := decide (f.asOf.year > p.expiryYear)
    let releaseOpen := p.releaseOpen && !isExpired
    let identityOpen := p.identityOpen && !isExpired
    let literal := f.literalReading p
    let lateRelease := f.lateRelease p
    let unsettled := f.assumedAct p.usesAvailable || literal || lateRelease
    let lapsed := f.isExisting && decide (p.expiryYear < commencement.year) &&
      !p.notes.contains .identityInTime
    { blank with
      steppedDown := unsettled
      status := if isExpired then .expired else .inCopyright
      expiry := some ⟨p.expiryYear, 12, 31⟩
      firstDayAfter := some ⟨p.expiryYear + 1, 1, 1⟩
      isFinal := !(releaseOpen || identityOpen || unsettled)
      termYears := some p.years
      event := some p.event
      fromYear := some p.year
      rule := some p.rule
      notes := p.notes ++ (if releaseOpen then [.releaseMayChange] else []) ++
        (if identityOpen then [.identificationMayChange] else []) ++
        (if literal then [.identityBeforeCommencement] else []) ++
        (if f.diedBeforeMaking p.event then [.deathBeforeMaking] else []) ++
        (if lapsed then [.lapsedBefore] else []) ++
        (if lateRelease then [.releaseLongAfterMaking] else []) ++ tail p.usesAvailable }

/-- Consistency checks on the supplied facts; `none` when they pass. -/
def factsError (f : Facts) : Option String :=
  let laterThanAsOf (d : Option YMD) : Bool := d.any (before f.asOf ·)
  let death := f.lastDeath.bind (·.date?)
  let available := f.available.bind (·.date?)
  let published := f.published.bind (·.date?)
  let earlierThanMade (d : Option YMD) : Bool := f.made.any (fun made => d.any (before · made))
  let isTransmission := f.workType == .broadcast || f.workType == .cableProgramme
  if before f.asOf commencement then some "Field 'as_of_date' must be on or after 1997-06-27."
  else if [f.made, death, f.identityKnown, available, published, f.original.map (·.2)].any laterThanAsOf then
    some "No date may be later than 'as_of_date'."
  else if f.workType != .typographicalArrangement &&
      [f.identityKnown, available, published].any earlierThanMade then
    some "A release, publication or identification date must not be earlier than 'made_date'."
  else if f.original.any (fun (_, d) => f.made.any (before · d)) then
    some "Field 'original_transmission_date' must not be later than 'made_date'."
  else if published.isSome && (f.available == some .never ||
      available.any (fun a => published.any (before · a))) then
    some "Field 'first_made_available_date' must not be later than 'first_published_date'."
  else if f.identityKnown.isSome && f.authorship != some .allKnown && f.authorship != some .someKnown then
    some "Field 'identity_first_known_date' needs 'authorship' all_known or some_known."
  else if f.original.isSome && !isTransmission then
    some "Field 'original_transmission_date' applies only to a broadcast or cable programme."
  else none

/-- Evaluate checked facts. -/
def evalFacts (f : Facts) : Except String Receipt :=
  match factsError f with
  | some e => .error e
  | none => (decideOutcome f).map (report f)

/-! ## Theorems -/

/-- A work covered by ss. 17 and 19: any type other than a recording, transmission or arrangement. -/
def WorkType.isAuthored : WorkType → Bool
  | .literaryDramaticMusical | .artisticOther | .photograph | .engraving | .film => true
  | _ => false

private theorem evalFacts_ok {f : Facts} {r : Receipt} (h : evalFacts f = .ok r) :
    ∃ o, decideOutcome f = .ok o ∧ r = report f o := by
  unfold evalFacts at h
  split at h
  · cases h
  · cases ho : decideOutcome f with
    | error e => simp [ho, Except.map] at h
    | ok o => exact ⟨o, rfl, by simpa [ho, Except.map] using h.symm⟩

/-- For an authored work made on or after commencement, only ss. 17 and 19 decide. -/
private theorem decide_new_authored (f : Facts) (made : YMD)
    (hc : f.copyrightClass = .ordinary) (hw : f.workType.isAuthored = true)
    (hm : f.made = some made) (hn : before made commencement = false) :
    decideOutcome f = newAuthored f made := by
  unfold decideOutcome
  cases hwt : f.workType <;>
    simp_all [WorkType.isAuthored, need, newWork, bind, Except.bind]

/-- Every dated answer is the 31 December that ends the stated number of years after the starting year,
    and the following day is 1 January. -/
theorem expiry_is_31_december_of_term_year (f : Facts) (r : Receipt) (d : YMD)
    (h : evalFacts f = .ok r) (hd : r.expiry = some d) :
    ∃ y n, r.fromYear = some y ∧ r.termYears = some n ∧ d = ⟨y + n, 12, 31⟩ ∧
      r.firstDayAfter = some ⟨y + n + 1, 1, 1⟩ := by
  obtain ⟨o, -, rfl⟩ := evalFacts_ok h
  cases o with
  | dated p => exact ⟨p.year, p.years, rfl, rfl, by simpa [report, Period.expiryYear] using hd.symm, rfl⟩
  | _ => simp [report] at hd

/-- A dated outcome uses a period of `n` years. -/
private def Outcome.HasYears (n : Nat) : Outcome → Prop
  | .dated p => p.years = n
  | _ => True

private theorem lifeTerm_years (rule : Rule) (d : Death) (b : Bool) :
    (lifeTerm rule d b).HasYears generalYears := by
  cases d <;> simp [lifeTerm, Outcome.HasYears]

private theorem afterIdentification_years (f : Facts) (p : Period) (rule : Rule) (o : Outcome)
    (hp : p.years = generalYears) (h : afterIdentification f p rule = .ok o) :
    o.HasYears generalYears := by
  unfold afterIdentification at h
  split at h
  · cases h; exact hp
  · split at h
    · cases h; exact hp
    · cases hd : f.lastDeath with
      | none => simp [need, hd, bind, Except.bind] at h
      | some death =>
        simp only [need, hd, bind, Except.bind, pure, Except.pure, Except.ok.injEq] at h
        subst h
        cases death <;> simp [lifeTerm, Outcome.markIdentified, Outcome.HasYears]

private theorem madeOrFirstAct_years (made : YMD) (a : FirstAct) (r1 r2 : Rule) :
    (madeOrFirstAct made a r1 r2).years = generalYears := by
  unfold madeOrFirstAct
  split
  · rfl
  · split <;> rfl

private theorem newAuthored_years (f : Facts) (made : YMD) (o : Outcome)
    (h : newAuthored f made = .ok o) : o.HasYears generalYears := by
  simp only [newAuthored, need, bind, Except.bind, pure, Except.pure] at h
  repeat' split at h
  all_goals first
    | cases h; done
    | (cases h; first | rfl | exact lifeTerm_years _ _ _)
    | exact afterIdentification_years _ _ _ _ (madeOrFirstAct_years _ _ _ _) h

private theorem existingAnonymous_years (f : Facts) (o : Outcome)
    (h : existingAnonymous f = .ok o) : o.HasYears generalYears := by
  simp only [existingAnonymous, need, bind, Except.bind] at h
  repeat' split at h
  all_goals first
    | cases h; done
    | exact afterIdentification_years _ _ _ _ rfl h

private theorem existingKnown_years (f : Facts) (o : Outcome)
    (h : existingKnown f = .ok o) : o.HasYears generalYears := by
  simp only [existingKnown, need, bind, Except.bind, pure, Except.pure] at h
  repeat' split at h
  all_goals first
    | cases h; done
    | (cases h; first | rfl | exact True.intro | exact lifeTerm_years _ _ _)

private theorem existingAuthored_years (f : Facts) (o : Outcome)
    (h : existingAuthored f = .ok o) : o.HasYears generalYears := by
  simp only [existingAuthored, need, bind, Except.bind, pure, Except.pure] at h
  repeat' split at h
  all_goals first
    | cases h; done
    | (cases h; first | exact True.intro | exact lifeTerm_years _ _ _)
    | exact existingAnonymous_years _ _ h
    | exact existingKnown_years _ _ h

private theorem existingWork_years (f : Facts) (made : YMD) (o : Outcome)
    (h : existingWork f made = .ok o) : o.HasYears generalYears := by
  simp only [existingWork, existingFilm, existingPhotograph, existingSound, need, bind, Except.bind, pure,
    Except.pure] at h
  repeat' split at h
  all_goals first
    | cases h; done
    | (cases h; first | rfl | exact True.intro)
    | exact newAuthored_years _ _ _ h
    | exact existingAuthored_years _ _ h

private theorem transmission_years (kind : TransmissionType) (made : YMD)
    (original : Option (TransmissionType × YMD)) :
    (transmission kind made original).HasYears generalYears := by
  simp only [transmission]
  repeat' split
  all_goals first | rfl | exact True.intro

/-- Every period is 50 years, except 25 years for typographical arrangements (s. 21). No route gives 70. -/
theorem term_is_25_only_for_typographical (f : Facts) (r : Receipt) (n : Nat)
    (h : evalFacts f = .ok r) (hn : r.termYears = some n) :
    n = if f.workType = .typographicalArrangement then 25 else 50 := by
  obtain ⟨o, ho, rfl⟩ := evalFacts_ok h
  have key : o.HasYears (if f.workType = .typographicalArrangement then 25 else 50) ∧
      (f.workType = .typographicalArrangement → ∀ a b c, o ≠ .living a b c) := by
    unfold decideOutcome at ho
    split at ho
    · cases ho; exact ⟨True.intro, fun _ _ _ _ => by simp⟩
    · split at ho
      · rename_i hw
        simp only [typographical, need, bind, Except.bind, pure, Except.pure] at ho
        repeat' split at ho
        all_goals first
          | cases ho; done
          | (cases ho; simp [hw, Outcome.HasYears, typographicalYears])
      · rename_i hw
        simp only [need, bind, Except.bind, pure, Except.pure] at ho
        split at ho
        · cases ho
        · cases ho; simpa [hw, generalYears] using transmission_years _ _ _
      · rename_i hw
        simp only [need, bind, Except.bind, pure, Except.pure] at ho
        split at ho
        · cases ho
        · cases ho; simpa [hw, generalYears] using transmission_years _ _ _
      · rename_i h1 h2 h3
        simp only [need, bind, Except.bind] at ho
        have hw : f.workType ≠ .typographicalArrangement := h1
        simp only [hw, ite_false, false_implies, and_true]
        repeat' split at ho
        all_goals first
          | cases ho; done
          | exact existingWork_years _ _ _ ho
          | skip
        all_goals
          simp only [newWork, need, bind, Except.bind, pure, Except.pure] at ho
          repeat' split at ho
          all_goals first
            | cases ho; done
            | (cases ho; exact madeOrFirstAct_years _ _ _ _)
            | exact newAuthored_years _ _ _ ho
  cases o with
  | dated p =>
    have := key.1
    simp only [report, Option.some.injEq] at hn
    exact hn ▸ this
  | living a b c =>
    have hw : f.workType ≠ .typographicalArrangement := fun e => key.2 e a b c rfl
    simp only [report, Option.some.injEq] at hn
    simp [hw, ← hn, generalYears]
  | _ => simp [report] at hn

/-- A copyright counts as expired exactly when the tested date is after the last protected day. -/
theorem expired_iff_as_of_after_expiry (f : Facts) (r : Receipt)
    (hm : 1 ≤ f.asOf.month ∧ f.asOf.month ≤ 12) (hday : f.asOf.day ≤ 31)
    (h : evalFacts f = .ok r) :
    r.status = .expired ↔ ∃ d, r.expiry = some d ∧ d.toKey < f.asOf.toKey := by
  obtain ⟨o, -, rfl⟩ := evalFacts_ok h
  cases o with
  | dated p =>
    simp only [report, Option.some.injEq, exists_eq_left', YMD.toKey, gt_iff_lt, decide_eq_true_eq]
    split <;> simp <;> omega
  | _ => simp [report]

private theorem decide_ignores_as_of (f : Facts) (t : YMD) :
    decideOutcome { f with asOf := t } = decideOutcome f := rfl

/-- Testing the same facts on a later date never brings an expired copyright back or moves its date. -/
theorem later_as_of_never_revives (f : Facts) (t : YMD) (r1 r2 : Receipt)
    (ht : f.asOf.year ≤ t.year) (h1 : evalFacts f = .ok r1)
    (h2 : evalFacts { f with asOf := t } = .ok r2) :
    r2.expiry = r1.expiry ∧ (r1.status = .expired → r2.status = .expired) := by
  obtain ⟨o1, ho1, rfl⟩ := evalFacts_ok h1
  obtain ⟨o2, ho2, rfl⟩ := evalFacts_ok h2
  rw [decide_ignores_as_of, ho1] at ho2
  cases ho2
  cases o1 with
  | dated p =>
    refine ⟨rfl, ?_⟩
    simp only [report, gt_iff_lt, decide_eq_true_eq]
    split <;> split <;> simp <;> omega
  | _ => simp [report]

/-- S. 17(2) and s. 19(2), works made on or after commencement: with identified authors, release and publication do not matter. -/
theorem life_term_ignores_release (f : Facts) (made : YMD) (a p : Option FirstAct) (who : Authorship)
    (hc : f.copyrightClass = .ordinary) (hw : f.workType.isAuthored = true)
    (hm : f.made = some made) (hn : before made commencement = false)
    (hwho : f.authorship = some who) (hk : who = .allKnown ∨ who = .someKnown)
    (hi : f.identityKnown = none) :
    decideOutcome { f with available := a, published := p } = decideOutcome f := by
  rw [decide_new_authored f made hc hw hm hn,
    decide_new_authored { f with available := a, published := p } made hc hw hm hn]
  rcases hk with rfl | rfl <;> simp [newAuthored, need, hwho, hi, bind, Except.bind]

/-- S. 17(2), (7) and s. 19(2), (3), works made on or after commencement: the period is 50 years from the
    end of the year in which the last identified author died, so a later death never shortens it. -/
theorem later_death_never_shortens (f : Facts) (made d1 d2 : YMD) (who : Authorship)
    (hc : f.copyrightClass = .ordinary) (hw : f.workType.isAuthored = true)
    (hm : f.made = some made) (hn : before made commencement = false)
    (hwho : f.authorship = some who) (hk : who = .allKnown ∨ who = .someKnown)
    (hi : f.identityKnown = none) (hle : d1.year ≤ d2.year) :
    ∃ p1 p2, decideOutcome { f with lastDeath := some (.on d1) } = .ok (.dated p1) ∧
      decideOutcome { f with lastDeath := some (.on d2) } = .ok (.dated p2) ∧
      p1.expiryYear = d1.year + 50 ∧ p2.expiryYear = d2.year + 50 ∧
      p1.expiryYear ≤ p2.expiryYear := by
  rw [decide_new_authored { f with lastDeath := some (.on d1) } made hc hw hm hn,
    decide_new_authored { f with lastDeath := some (.on d2) } made hc hw hm hn]
  rcases hk with rfl | rfl <;>
    simp [newAuthored, need, hwho, hi, lifeTerm, Period.expiryYear, generalYears, bind, Except.bind,
      pure, Except.pure, hle]

/-- Works made on or after commencement: while an identified author is living, the work is in copyright and no end date is given. -/
theorem living_author_has_no_expiry_date (f : Facts) (made : YMD) (who : Authorship) (r : Receipt)
    (hc : f.copyrightClass = .ordinary) (hw : f.workType.isAuthored = true)
    (hm : f.made = some made) (hn : before made commencement = false)
    (hwho : f.authorship = some who) (hk : who = .allKnown ∨ who = .someKnown)
    (hi : f.identityKnown = none) (hl : f.lastDeath = some .alive) (h : evalFacts f = .ok r) :
    r.status = .inCopyright ∧ r.expiry = none ∧ r.isFinal = false := by
  obtain ⟨o, ho, rfl⟩ := evalFacts_ok h
  rw [decide_new_authored f made hc hw hm hn] at ho
  rcases hk with rfl | rfl <;>
    simp [newAuthored, need, hwho, hi, hl, lifeTerm, bind, Except.bind, pure, Except.pure] at ho <;>
    subst ho <;> simp [report]

/-- S. 17(6) and s. 19(7), works made on or after commencement: without a human author, or without any of
    the four film-makers, the period is 50 years from making, whatever happens later. -/
theorem no_such_person_term_never_extended (f : Facts) (made : YMD)
    (hc : f.copyrightClass = .ordinary) (hw : f.workType.isAuthored = true)
    (hm : f.made = some made) (hn : before made commencement = false)
    (hwho : f.authorship = some .noSuchPerson) :
    ∃ p, decideOutcome f = .ok (.dated p) ∧ p.expiryYear = made.year + 50 := by
  rw [decide_new_authored f made hc hw hm hn]
  simp [newAuthored, need, hwho, Period.expiryYear, generalYears, bind, Except.bind, pure, Except.pure]

private theorem decide_new_sound (f : Facts) (made : YMD) (first : FirstAct)
    (hc : f.copyrightClass = .ordinary) (hw : f.workType = .soundRecording)
    (hm : f.made = some made) (hn : before made commencement = false) (ha : f.available = some first) :
    decideOutcome f = .ok (.dated (madeOrFirstAct made first .s18Made .s18Released)) := by
  simp [decideOutcome, newWork, need, hc, hw, hm, hn, ha, bind, Except.bind, pure, Except.pure]

/-- S. 18(2)(b), recordings made on or after commencement: a release within the first 50 years restarts the
    period and never shortens it. -/
theorem sound_release_in_period_restarts_term (f : Facts) (made rel : YMD)
    (hc : f.copyrightClass = .ordinary) (hw : f.workType = .soundRecording)
    (hm : f.made = some made) (hn : before made commencement = false)
    (ha : f.available = some (.on rel)) (hlo : made.year ≤ rel.year) (hhi : rel.year ≤ made.year + 50) :
    ∃ p, decideOutcome f = .ok (.dated p) ∧ p.expiryYear = rel.year + 50 ∧
      made.year + 50 ≤ p.expiryYear := by
  rw [decide_new_sound f made _ hc hw hm hn ha]
  have : ¬ made.year + 50 < rel.year := by omega
  exact ⟨_, rfl, by simp [madeOrFirstAct, this, Period.expiryYear, generalYears],
    by simp [madeOrFirstAct, this, Period.expiryYear, generalYears, hlo]⟩

/-- S. 18(2), recordings made on or after commencement: a release after the first 50 years does not revive
    copyright. -/
theorem sound_release_after_period_has_no_effect (f : Facts) (made rel : YMD)
    (hc : f.copyrightClass = .ordinary) (hw : f.workType = .soundRecording)
    (hm : f.made = some made) (hn : before made commencement = false)
    (ha : f.available = some (.on rel)) (hlate : made.year + 50 < rel.year) :
    ∃ p, decideOutcome f = .ok (.dated p) ∧ p.expiryYear = made.year + 50 := by
  rw [decide_new_sound f made _ hc hw hm hn ha]
  exact ⟨_, rfl, by simp [madeOrFirstAct, hlate, Period.expiryYear, generalYears]⟩

private theorem decide_existing (f : Facts) (made : YMD)
    (hc : f.copyrightClass = .ordinary)
    (hw : f.workType.isAuthored = true ∨ f.workType = .soundRecording)
    (hm : f.made = some made) (ho : before made commencement = true) :
    decideOutcome f = existingWork f made := by
  unfold decideOutcome
  cases hwt : f.workType <;> simp_all [WorkType.isAuthored, need, bind, Except.bind]

/-- Sch. 2 para. 13(2)(c): a photograph taken before 12 December 1972 has 50 years from
    taking. Its author, their death, and publication are never consulted. -/
theorem existing_photo_before_1972_ignores_author (f : Facts) (made : YMD)
    (hc : f.copyrightClass = .ordinary) (hw : f.workType = .photograph)
    (hm : f.made = some made) (hhi : made.toKey < sch2Day1972.toKey) :
    ∃ p, decideOutcome f = .ok (.dated p) ∧ p.expiryYear = made.year + 50 := by
  have h2 : before made sch2Day1972 = true := by simpa [before] using hhi
  have h3 : before made commencement = true := by
    simp only [before, decide_eq_true_eq]
    simp only [sch2Day1972, commencement, YMD.toKey] at *; omega
  rw [decide_existing f made hc (.inl (by simp [hw, WorkType.isAuthored])) hm h3]
  simp [existingWork, existingPhotograph, hw, h2, Period.expiryYear, generalYears, pure, Except.pure]

/-- Sch. 2 para. 13(2)(e): a film made from 1973 and published before commencement has 50 years from
    publication, whenever its makers died, if none of them was first identified later. -/
theorem existing_published_film_ignores_deaths (f : Facts) (made pub : YMD)
    (hc : f.copyrightClass = .ordinary) (hw : f.workType = .film)
    (hm : f.made = some made) (hlo : act1956.toKey ≤ made.toKey)
    (hhi : made.toKey < commencement.toKey) (hp : f.published = some (.on pub))
    (hpub : pub.toKey < commencement.toKey) (hi : f.identityKnown = none) :
    ∃ p, decideOutcome f = .ok (.dated p) ∧ p.expiryYear = pub.year + 50 := by
  have h1 : before made act1911 = false := by
    simp only [before, decide_eq_false_iff_not]
    simp only [act1956, act1911, YMD.toKey] at *; omega
  have h2 : before made sch2Day1972 = false := by
    simp only [before, decide_eq_false_iff_not]
    simp only [act1956, sch2Day1972, YMD.toKey] at *; omega
  have h3 : before made act1956 = false := by simp [before]; omega
  have h4 : before made commencement = true := by simpa [before] using hhi
  have h5 : before pub commencement = true := by simpa [before] using hpub
  rw [decide_existing f made hc (.inl (by simp [hw, WorkType.isAuthored])) hm h4]
  simp [existingWork, existingFilm, need, hw, h1, h2, h3, h5, hp, hi, Period.expiryYear, generalYears,
    bind, Except.bind, pure, Except.pure]

/-- Sch. 2 para. 13(4)(a): if the author died before commencement and no listed act had been done by then,
    a literary, dramatic or musical work is protected to the end of 2047, whatever is done later. -/
theorem never_exploited_existing_work_ends_2047 (f : Facts) (made died : YMD) (first : FirstAct)
    (hc : f.copyrightClass = .ordinary) (hw : f.workType = .literaryDramaticMusical)
    (hm : f.made = some made) (hlo : act1911.toKey ≤ made.toKey)
    (hhi : made.toKey < commencement.toKey) (hwho : f.authorship = some .allKnown)
    (hi : f.identityKnown = none) (hd : f.lastDeath = some (.on died))
    (hdied : died.toKey < commencement.toKey) (ha : f.available = some first)
    (hnone : first = .never ∨ ∃ a, first = .on a ∧ commencement.toKey ≤ a.toKey) :
    ∃ p, decideOutcome f = .ok (.dated p) ∧ p.expiryYear = 2047 := by
  have h1 : before made act1911 = false := by simp [before]; omega
  have h4 : before made commencement = true := by simpa [before] using hhi
  have h5 : before died commencement = true := by simpa [before] using hdied
  rw [decide_existing f made hc (.inl (by simp [hw, WorkType.isAuthored])) hm h4]
  rcases hnone with rfl | ⟨a, rfl, hle⟩
  · simp [existingWork, existingAuthored, existingKnown, need, hw, h1, h5, hwho, hi, hd, ha,
      fixedAt2047, Period.expiryYear, generalYears, bind, Except.bind, pure, Except.pure]
    rfl
  · have h6 : before a commencement = false := by simp [before]; omega
    simp [existingWork, existingAuthored, existingKnown, need, hw, h1, h5, h6, hwho, hi, hd, ha,
      fixedAt2047, Period.expiryYear, generalYears, bind, Except.bind, pure, Except.pure]
    rfl

/-- Sch. 2 para. 8: a broadcast before 12 December 1972 or a cable programme before 11 March 1994 has no
    copyright, even as a repeat. -/
theorem excluded_transmissions_have_no_copyright (f : Facts) (made : YMD)
    (hc : f.copyrightClass = .ordinary) (hm : f.made = some made)
    (h : f.workType = .broadcast ∧ made.toKey < sch2Day1972.toKey ∨
      f.workType = .cableProgramme ∧ made.toKey < cableDay.toKey) :
    decideOutcome f = .ok (.noCopyright .excluded) := by
  rcases h with ⟨hw, h⟩ | ⟨hw, h⟩ <;>
    simp [decideOutcome, transmission, need, before, TransmissionType.firstDay, hc, hw, hm, h, bind,
      Except.bind, pure, Except.pure]

private theorem transmission_repeat (kind originalKind : TransmissionType) (made d : YMD)
    (h1 : kind.firstDay.toKey ≤ made.toKey) (h2 : originalKind.firstDay.toKey ≤ d.toKey) :
    (made.year ≤ d.year + 50 →
      ∃ p, transmission kind made (some (originalKind, d)) = .dated p ∧ p.expiryYear = d.year + 50) ∧
    (d.year + 50 < made.year →
      transmission kind made (some (originalKind, d)) = .noCopyright .s20RepeatLate) := by
  have h1' : before made kind.firstDay = false := by simp [before]; omega
  have h2' : before d originalKind.firstDay = false := by simp [before]; omega
  constructor <;> intro h
  · have : ¬ d.year + 50 < made.year := by omega
    simp [transmission, h1', h2', this, Period.expiryYear, generalYears]
  · simp [transmission, h1', h2', h, generalYears]

/-- S. 20(3): a repeat of a protected transmission expires with the original, and one made after that
    expiry has no copyright. -/
theorem repeat_expires_with_the_original (f : Facts) (originalKind : TransmissionType) (made d : YMD)
    (hc : f.copyrightClass = .ordinary) (hm : f.made = some made)
    (h1 : f.workType = .broadcast ∧ sch2Day1972.toKey ≤ made.toKey ∨
      f.workType = .cableProgramme ∧ cableDay.toKey ≤ made.toKey)
    (ho : f.original = some (originalKind, d)) (h2 : originalKind.firstDay.toKey ≤ d.toKey) :
    (made.year ≤ d.year + 50 →
      ∃ p, decideOutcome f = .ok (.dated p) ∧ p.expiryYear = d.year + 50) ∧
    (d.year + 50 < made.year → decideOutcome f = .ok (.noCopyright .s20RepeatLate)) := by
  have key : ∃ kind : TransmissionType, kind.firstDay.toKey ≤ made.toKey ∧
      decideOutcome f = .ok (transmission kind made (some (originalKind, d))) := by
    rcases h1 with ⟨hw, h⟩ | ⟨hw, h⟩
    · exact ⟨.broadcast, h, by
        simp [decideOutcome, need, hc, hw, hm, ho, bind, Except.bind, pure, Except.pure]⟩
    · exact ⟨.cableProgramme, h, by
        simp [decideOutcome, need, hc, hw, hm, ho, bind, Except.bind, pure, Except.pure]⟩
  obtain ⟨kind, h, hdec⟩ := key
  simpa [hdec] using transmission_repeat kind originalKind made d h h2

private theorem decide_new_first_unknown (f : Facts) (made known : YMD) (who : Authorship) (first : FirstAct)
    (hc : f.copyrightClass = .ordinary) (hw : f.workType.isAuthored = true)
    (hm : f.made = some made) (hn : before made commencement = false)
    (hwho : f.authorship = some who) (hk : who = .allKnown ∨ who = .someKnown)
    (hi : f.identityKnown = some known) (ha : f.available = some first) :
    ∃ r1 r2 lifeRule,
      decideOutcome f = afterIdentification f (madeOrFirstAct made first r1 r2) lifeRule := by
  rw [decide_new_authored f made hc hw hm hn]
  rcases hk with rfl | rfl <;>
    exact ⟨_, _, _, by simp [newAuthored, need, hwho, hi, ha, bind, Except.bind]; rfl⟩

private theorem madeOrFirstAct_expiry_rule_free (made : YMD) (first : FirstAct) (r1 r2 r3 r4 : Rule) :
    (madeOrFirstAct made first r1 r2).expiryYear = (madeOrFirstAct made first r3 r4).expiryYear := by
  unfold madeOrFirstAct
  split
  · rfl
  · split <;> rfl

/-- Ss. 17(4) and 19(5), works made on or after commencement: if an author at first unknown is identified
    before the end of the period for unknown authorship, the period is life + 50 years. -/
theorem identity_known_in_time_switches_to_life (f : Facts) (made known died : YMD) (who : Authorship)
    (first : FirstAct)
    (hc : f.copyrightClass = .ordinary) (hw : f.workType.isAuthored = true)
    (hm : f.made = some made) (hn : before made commencement = false)
    (hwho : f.authorship = some who) (hk : who = .allKnown ∨ who = .someKnown)
    (hi : f.identityKnown = some known) (ha : f.available = some first)
    (hd : f.lastDeath = some (.on died))
    (ht : known.year ≤ (madeOrFirstAct made first .s17Made .s17Available).expiryYear) :
    ∃ p, decideOutcome f = .ok (.dated p) ∧ p.expiryYear = died.year + 50 := by
  obtain ⟨r1, r2, lifeRule, h⟩ := decide_new_first_unknown f made known who first hc hw hm hn hwho hk hi ha
  rw [madeOrFirstAct_expiry_rule_free made first _ _ r1 r2] at ht
  rw [h]
  have : ¬ (madeOrFirstAct made first r1 r2).year + (madeOrFirstAct made first r1 r2).years < known.year := by
    simpa [Period.expiryYear] using ht
  simp [afterIdentification, need, hi, hd, this, lifeTerm, Outcome.markIdentified, Period.expiryYear,
    generalYears, bind, Except.bind, pure, Except.pure]

/-- Ss. 17(4) and 19(5), works made on or after commencement: an identification after that period has ended
    does not change the date, whenever the author died. -/
theorem identity_known_too_late_changes_nothing (f : Facts) (made known : YMD) (who : Authorship)
    (first : FirstAct)
    (hc : f.copyrightClass = .ordinary) (hw : f.workType.isAuthored = true)
    (hm : f.made = some made) (hn : before made commencement = false)
    (hwho : f.authorship = some who) (hk : who = .allKnown ∨ who = .someKnown)
    (hi : f.identityKnown = some known) (ha : f.available = some first)
    (ht : (madeOrFirstAct made first .s17Made .s17Available).expiryYear < known.year) :
    ∃ p, decideOutcome f = .ok (.dated p) ∧
      p.expiryYear = (madeOrFirstAct made first .s17Made .s17Available).expiryYear := by
  obtain ⟨r1, r2, lifeRule, h⟩ := decide_new_first_unknown f made known who first hc hw hm hn hwho hk hi ha
  rw [madeOrFirstAct_expiry_rule_free made first _ _ r1 r2] at ht ⊢
  rw [h]
  simp [afterIdentification, hi, ht]
  rfl

/-- Sch. 2 para. 13(3)(a): an anonymous or pseudonymous literary, dramatic or musical work made from 1 July
    1912 and published before commencement has 50 years from publication while its author is unknown. -/
theorem existing_anonymous_published_runs_from_publication (f : Facts) (made pub : YMD)
    (hc : f.copyrightClass = .ordinary) (hw : f.workType = .literaryDramaticMusical)
    (hm : f.made = some made) (hlo : act1911.toKey ≤ made.toKey)
    (hhi : made.toKey < commencement.toKey) (hwho : f.authorship = some .unknown)
    (hi : f.identityKnown = none) (hp : f.published = some (.on pub))
    (hpub : pub.toKey < commencement.toKey) :
    ∃ p, decideOutcome f = .ok (.dated p) ∧ p.expiryYear = pub.year + 50 := by
  have h1 : before made act1911 = false := by simp [before]; omega
  have h4 : before made commencement = true := by simpa [before] using hhi
  have h5 : before pub commencement = true := by simpa [before] using hpub
  rw [decide_existing f made hc (.inl (by simp [hw, WorkType.isAuthored])) hm h4]
  simp [existingWork, existingAuthored, existingAnonymous, afterIdentification, need, hw, h1, h5, hwho,
    hi, hp, Period.expiryYear, generalYears, bind, Except.bind]

/-- S. 17(8): special classes of copyright are never given a date here. -/
theorem special_classes_never_dated (f : Facts) (r : Receipt) (hc : f.copyrightClass ≠ .ordinary)
    (h : evalFacts f = .ok r) : r.status = .notDetermined ∧ r.expiry = none := by
  obtain ⟨o, ho, rfl⟩ := evalFacts_ok h
  simp [decideOutcome, hc] at ho
  subst ho
  simp [report]

/-- An undetermined answer gives no date and no term, states a reason, and steps the tier down. -/
theorem undetermined_has_no_date_and_steps_down (f : Facts) (r : Receipt)
    (h : evalFacts f = .ok r) (hs : r.status = .notDetermined) :
    r.expiry = none ∧ r.termYears = none ∧ r.reason.isSome ∧ r.steppedDown = true := by
  obtain ⟨o, -, rfl⟩ := evalFacts_ok h
  cases o with
  | dated p => simp only [report] at hs; split at hs <;> cases hs
  | _ => simp_all [report]

/-! ## Command line: `hk-rules cap528-copyright` -/

/-- Rule identifier shared with the Python rule. -/
def ruleId : String := "hk.cap528.copyright_duration"

/-- Theorems cited in every receipt. -/
def citedTheorems : List String := [
  "HKRules.Rules.IP.CopyrightDuration.expiry_is_31_december_of_term_year",
  "HKRules.Rules.IP.CopyrightDuration.term_is_25_only_for_typographical",
  "HKRules.Rules.IP.CopyrightDuration.expired_iff_as_of_after_expiry",
  "HKRules.Rules.IP.CopyrightDuration.later_as_of_never_revives",
  "HKRules.Rules.IP.CopyrightDuration.life_term_ignores_release",
  "HKRules.Rules.IP.CopyrightDuration.later_death_never_shortens",
  "HKRules.Rules.IP.CopyrightDuration.living_author_has_no_expiry_date",
  "HKRules.Rules.IP.CopyrightDuration.no_such_person_term_never_extended",
  "HKRules.Rules.IP.CopyrightDuration.sound_release_in_period_restarts_term",
  "HKRules.Rules.IP.CopyrightDuration.sound_release_after_period_has_no_effect",
  "HKRules.Rules.IP.CopyrightDuration.existing_photo_before_1972_ignores_author",
  "HKRules.Rules.IP.CopyrightDuration.existing_published_film_ignores_deaths",
  "HKRules.Rules.IP.CopyrightDuration.never_exploited_existing_work_ends_2047",
  "HKRules.Rules.IP.CopyrightDuration.excluded_transmissions_have_no_copyright",
  "HKRules.Rules.IP.CopyrightDuration.repeat_expires_with_the_original",
  "HKRules.Rules.IP.CopyrightDuration.identity_known_in_time_switches_to_life",
  "HKRules.Rules.IP.CopyrightDuration.identity_known_too_late_changes_nothing",
  "HKRules.Rules.IP.CopyrightDuration.existing_anonymous_published_runs_from_publication",
  "HKRules.Rules.IP.CopyrightDuration.special_classes_never_dated",
  "HKRules.Rules.IP.CopyrightDuration.undetermined_has_no_date_and_steps_down"
]

private def workTypes : List (String × WorkType) := [
  ("literary_dramatic_musical", .literaryDramaticMusical), ("artistic_other", .artisticOther),
  ("photograph", .photograph), ("engraving", .engraving), ("sound_recording", .soundRecording),
  ("film", .film), ("broadcast", .broadcast), ("cable_programme", .cableProgramme),
  ("typographical_arrangement", .typographicalArrangement)]

private def copyrightClasses : List (String × CopyrightClass) := [
  ("ordinary", .ordinary), ("government", .government), ("ordinance_or_bill", .ordinanceOrBill),
  ("legislative_council", .legislativeCouncil),
  ("international_organization", .internationalOrganization)]

private def authorships : List (String × Authorship) := [
  ("all_known", .allKnown), ("some_known", .someKnown), ("unknown", .unknown), ("none", .noSuchPerson)]

private def transmissionTypes : List (String × TransmissionType) := [
  ("broadcast", .broadcast), ("cable_programme", .cableProgramme)]

private def parseWord {α : Type} (table : List (String × α)) (label s : String) : Except String α :=
  match table.lookup s with
  | some v => .ok v
  | none => .error s!"Invalid value for {label}: {s}"

private def parseDay (label s : String) : Except String YMD :=
  let digits (t : String) (n : Nat) : Bool := t.length == n && t.all (fun c => '0' ≤ c && c ≤ '9')
  match s.splitOn "-" with
  | [y, m, d] =>
    if digits y 4 && digits m 2 && digits d 2 then
      match parseISO s with
      | some day => .ok day
      | none => .error s!"Invalid date for {label}: {s}"
    else .error s!"Invalid date for {label}: {s}"
  | _ => .error s!"Invalid date for {label}: {s}"

private def parseFlag (label s : String) : Except String Bool :=
  parseWord [("0", false), ("1", true)] label s

/-- `-` stands for a fact that is not supplied. -/
private def optional {α : Type} (parse : String → Except String α) (s : String) :
    Except String (Option α) :=
  if s == "-" then .ok none else (parse s).map some

private def parseFirstAct (label s : String) : Except String FirstAct :=
  if s == "never" then .ok .never else (parseDay label s).map .on

private def parseDeath (label s : String) : Except String Death :=
  if s == "alive" then .ok .alive else (parseDay label s).map .on

private def parseFacts : List String → Except String Facts
  | [workType, asOf, made, copyrightClass, authorship, death, identity, available, other, published,
      arranger, originalType, originalDate] => do
    let kind ← optional (parseWord transmissionTypes "original_transmission_type") originalType
    let day ← optional (parseDay "original_transmission_date") originalDate
    let original ← match kind, day with
      | some k, some d => pure (some (k, d))
      | none, none => pure none
      | _, _ => throw "Give 'original_transmission_date' and 'original_transmission_type' together."
    return {
      workType := ← parseWord workTypes "work_type" workType
      asOf := ← parseDay "as_of_date" asOf
      made := ← optional (parseDay "made_date") made
      copyrightClass := ← parseWord copyrightClasses "copyright_class" copyrightClass
      authorship := ← optional (parseWord authorships "authorship") authorship
      lastDeath := ← optional (parseDeath "last_known_death_date") death
      identityKnown := ← optional (parseDay "identity_first_known_date") identity
      available := ← optional (parseFirstAct "first_made_available_date") available
      actUnlisted := ← parseFlag "first_act_unlisted" other
      published := ← optional (parseFirstAct "first_published_date") published
      filmArrangerDead := ← optional (parseFlag "film_arranger_dead_at_commencement") arranger
      original := original }
  | _ => .error "Expected 13 arguments, with '-' for a fact that is not supplied."

private def jOpt {α : Type} (render : α → String) : Option α → String
  | some v => render v
  | none => "null"

/-- Provisions behind the answer; an existing work reaches ss. 17 to 21 through Sch. 2 para. 13. -/
def Receipt.basis (r : Receipt) : Option String :=
  r.rule.map fun rule =>
    if r.existing && rule.inMainSections then
      let route := if r.notes.contains .identityInTime then "13(3)" else "13(6)"
      s!"Sch. 2 para. {route}; {rule.info.2}"
    else rule.info.2

private def renderReceipt (workType : String) (asOf : YMD) (r : Receipt) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("verification_tier", jStr (if r.steppedDown then "tier1_official_vectors" else "tier3_lean4_proved")),
    ("work_type", jStr workType),
    ("as_of_date", jStr asOf.toISO),
    ("made_before_commencement", jBool r.existing),
    ("status", jStr r.status.toSlug),
    ("copyright_expiry_date", jOpt (jStr ·.toISO) r.expiry),
    ("first_day_after_expiry", jOpt (jStr ·.toISO) r.firstDayAfter),
    ("expiry_is_final", jBool r.isFinal),
    ("term_years", jOpt jNat r.termYears),
    ("term_runs_from_event", jOpt (jStr ·.toSlug) r.event),
    ("term_runs_from_end_of_year", jOpt jNat r.fromYear),
    ("rule_applied", jOpt (jStr ·.info.1) r.rule),
    ("statutory_basis", jOpt jStr r.basis),
    ("not_determined_reason", jOpt (jStr ·.toSlug) r.reason),
    ("note_codes", jArr (r.notes.map (jStr ·.toSlug))),
    ("lean_theorems", jArr (citedTheorems.map jStr))
  ]

/-- Parse the 13 arguments, evaluate, and render the receipt. -/
def evalCli (args : List String) : Except String String := do
  let f ← parseFacts args
  let r ← evalFacts f
  return renderReceipt (args.headD "") f.asOf r

private def runCli (args : List String) : IO UInt32 := do
  match evalCli args with
  | .ok out => IO.println out; return 0
  | .error e => IO.println (jObj [("ok", jBool false), ("error", jStr e)]); return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap528-copyright", runCli)
]

end HKRules.Rules.IP.CopyrightDuration
