/-
  HKRules.Rules.AgentEconomics.DemandIndex
  Clean-room formalization of the Zero-PII Hong Kong Agentic Statutory Demand Index (MIT):
  exact integer basis-point tool-call share truncation bounds, stale-weight trap rate
  monotonicity, roadmap unfulfilled-demand ranking monotonicity, unknown-slug demand
  conservation across disjoint candidate catalogs, and zero-PII telemetry projection invariance.
-/

import HKRules.Kernel.Json

namespace HKRules.Rules.AgentEconomics.DemandIndex

open HKRules.Kernel.Json

/-- Canonical rule identifier matching `server/rules/demand_index.py`. -/
def demandIndexRuleId : String := "hk_rules.agent_economics.demand_index"

/-- Canonical regime identifier matching `server/rules/demand_index.py`. -/
def demandIndexRegimeApplied : String := "hk_agentic_statutory_demand_index_mit"

/-- Verification tier emitted by the Lean 4 proved engine. -/
def demandIndexVerificationTier : String := "tier3_lean4_proved"

/-- Public dataset title emitted in Demand Index snapshots. -/
def demandIndexDatasetName : String := "Hong Kong Agentic Statutory Demand Index"

/-- Demand Index JSON schema version. -/
def demandIndexSchemaVersion : String := "1.0.0"

/-- Open dataset license identifier. -/
def demandIndexLicense : String := "MIT"

/-- Zero-PII recording policy tag. -/
def demandIndexPiiPolicy : String := "zero_payload_values_recorded"

/-- Scope note matching `server/rules/demand_index.py`. -/
def demandIndexScopeNote : String :=
  "Zero-PII aggregate process-memory MCP/REST tool-call shares, stale-weight trap rates (bps), and unfulfilled hk_* slug counts mapped against roadmap.json."

/-- Process-memory telemetry window scope tag. -/
def demandIndexWindowScope : String := "process_memory_since_start"

/-- Exported Lean 4 theorem names embedded in proof-carrying JSON receipts. -/
def demandIndexLeanTheorems : List String := [
  "HKRules.Rules.AgentEconomics.DemandIndex.roadmap_priority_score_monotone",
  "HKRules.Rules.AgentEconomics.DemandIndex.share_bps_floor_conservation_and_bounds",
  "HKRules.Rules.AgentEconomics.DemandIndex.stale_trap_rate_bps_bounded_and_monotone",
  "HKRules.Rules.AgentEconomics.DemandIndex.unknown_slug_demand_conservation",
  "HKRules.Rules.AgentEconomics.DemandIndex.zero_pii_schema_projection_invariance"
]

/-- Supported pillar filters for `hk_rules_demand_index`. -/
inductive PillarFilter where
  | all
  | property
  | employment
  | tax
  | corporate
  | immigration
  | publicGates
  | securities
  | accounting
  | agentEconomics
  deriving Repr, DecidableEq

/-- Canonical wire slug for `PillarFilter`. -/
def PillarFilter.toSlug : PillarFilter → String
  | .all => "all"
  | .property => "property"
  | .employment => "employment"
  | .tax => "tax"
  | .corporate => "corporate"
  | .immigration => "immigration"
  | .publicGates => "public_gates"
  | .securities => "securities"
  | .accounting => "accounting"
  | .agentEconomics => "agent_economics"

/-- Parse wire string into `Option PillarFilter`. -/
def parsePillarFilter (s : String) : Option PillarFilter :=
  match s.trimAscii.toString with
  | "all" => some .all
  | "property" => some .property
  | "employment" => some .employment
  | "tax" => some .tax
  | "corporate" => some .corporate
  | "immigration" => some .immigration
  | "public_gates" => some .publicGates
  | "securities" => some .securities
  | "accounting" => some .accounting
  | "agent_economics" => some .agentEconomics
  | _ => none

/-- Exact integer floor basis-point share (`(cnt * 10000) / totalCalls`, or `0` when `totalCalls == 0`). -/
def shareBps (cnt totalCalls : Nat) : Nat :=
  if totalCalls == 0 then 0 else (cnt * 10000) / totalCalls

/-- Exact integer floor basis-point stale-weight trap rate (`(staleFired * 10000) / totalCalls`, or `0` when `totalCalls == 0`). -/
def staleTrapRateBps (staleFired totalCalls : Nat) : Nat :=
  if totalCalls == 0 then 0 else (staleFired * 10000) / totalCalls

/-- Recursive sum of a list of natural numbers. -/
def listSum : List Nat → Nat
  | [] => 0
  | x :: xs => x + listSum xs

/-- Static specification of a `roadmap.json` chapter and its candidate unfulfilled tool slugs. -/
structure RoadmapChapterSpec where
  chapterId : String
  pillar : String
  cap : String
  titleEn : String
  status : String
  candidateSlugs : List String
  deriving Repr, DecidableEq

/-- Ranked `roadmap.json` chapter decorated with observed unfulfilled `hk_*` calls. -/
structure RankedRoadmapChapter where
  chapterId : String
  pillar : String
  cap : String
  titleEn : String
  status : String
  candidateSlugs : List String
  observedUnfulfilledCalls : Nat
  deriving Repr, DecidableEq

/-- Ranked live tool usage record with integer basis-point share. -/
structure RankedLiveTool where
  tool : String
  calls : Nat
  shareBps : Nat
  deriving Repr, DecidableEq

/-- Unknown `hk_*` slug demand entry. -/
structure UnknownSlugCount where
  slug : String
  count : Nat
  deriving Repr, DecidableEq

/-- Raw incoming request event carrying sensitive payload and network fields prior to zero-PII projection. -/
structure RawTelemetryEvent where
  requestedSlug : String
  staleWarningFired : Bool
  payloadArgs : String
  clientIp : String
  deriving Repr, DecidableEq

/-- Zero-PII projected telemetry event retaining only tool slug and stale-warning flag. -/
structure ProjectedTelemetryEvent where
  requestedSlug : String
  staleWarningFired : Bool
  deriving Repr, DecidableEq

/-- Drop `payloadArgs` and `clientIp` before telemetry aggregation. -/
def projectTelemetryEvent (ev : RawTelemetryEvent) : ProjectedTelemetryEvent := {
  requestedSlug := ev.requestedSlug
  staleWarningFired := ev.staleWarningFired
}

/-- Aggregated process-memory telemetry counters without payload values or client IPs. -/
structure AggregatedTelemetryWindow where
  totalCalls : Nat
  staleWeightWarningsFired : Nat
  liveCounts : List (String × Nat)
  unknownCounts : List (String × Nat)
  unmappedUnknownCalls : Nat

/-- Complete evaluated Demand Index snapshot. -/
structure DemandIndexSnapshot where
  ruleId : String
  regimeApplied : String
  verificationTier : String
  datasetName : String
  schemaVersion : String
  license : String
  piiPolicy : String
  scopeNote : String
  windowScope : String
  totalCalls : Nat
  staleWeightWarningsFired : Nat
  staleTrapRateBps : Nat
  topLiveTools : List RankedLiveTool
  unmappedUnknownCalls : Nat
  unmappedUnknownSlugs : List UnknownSlugCount
  roadmapDemandRanking : List RankedRoadmapChapter

/-- Sum all counts matching `key` in an association list `counts` (coincides with dictionary lookup on unique-key maps). -/
def lookupCount : List (String × Nat) → String → Nat
  | [], _ => 0
  | (k, v) :: rest, key => (if k = key then v else 0) + lookupCount rest key

/-- Total observed unfulfilled calls across a chapter's candidate slugs. -/
def observedUnfulfilledCalls (unknownCounts : List (String × Nat)) (slugs : List String) : Nat :=
  slugs.foldr (fun s acc => lookupCount unknownCounts s + acc) 0

/-- Attach `observedUnfulfilledCalls` to a `RoadmapChapterSpec`. -/
def rankChapter (unknownCounts : List (String × Nat)) (ch : RoadmapChapterSpec) : RankedRoadmapChapter := {
  chapterId := ch.chapterId
  pillar := ch.pillar
  cap := ch.cap
  titleEn := ch.titleEn
  status := ch.status
  candidateSlugs := ch.candidateSlugs
  observedUnfulfilledCalls := observedUnfulfilledCalls unknownCounts ch.candidateSlugs
}

/-- Deterministic chapter ordering matching Python `key=lambda r: (-r["observed_unfulfilled_calls"], r["chapter_id"])`. -/
def chapterPrecedes (a b : RankedRoadmapChapter) : Bool :=
  if a.observedUnfulfilledCalls != b.observedUnfulfilledCalls then
    decide (a.observedUnfulfilledCalls > b.observedUnfulfilledCalls)
  else
    decide (a.chapterId ≤ b.chapterId)

/-- Ordered insertion of a `RankedRoadmapChapter`. -/
def insertChapter (x : RankedRoadmapChapter) : List RankedRoadmapChapter → List RankedRoadmapChapter
  | [] => [x]
  | y :: ys => if chapterPrecedes x y then x :: y :: ys else y :: insertChapter x ys

/-- Deterministic insertion sort for `RankedRoadmapChapter`. -/
def sortChapters : List RankedRoadmapChapter → List RankedRoadmapChapter
  | [] => []
  | x :: xs => insertChapter x (sortChapters xs)

/-- Deterministic live-tool ordering matching Python `key=lambda kv: (-kv[1], kv[0])`. -/
def liveToolPrecedes (a b : RankedLiveTool) : Bool :=
  if a.calls != b.calls then
    decide (a.calls > b.calls)
  else
    decide (a.tool ≤ b.tool)

/-- Ordered insertion of a `RankedLiveTool`. -/
def insertLiveTool (x : RankedLiveTool) : List RankedLiveTool → List RankedLiveTool
  | [] => [x]
  | y :: ys => if liveToolPrecedes x y then x :: y :: ys else y :: insertLiveTool x ys

/-- Deterministic insertion sort for `RankedLiveTool`. -/
def sortLiveTools : List RankedLiveTool → List RankedLiveTool
  | [] => []
  | x :: xs => insertLiveTool x (sortLiveTools xs)

/-- Concatenate all `candidateSlugs` registered across a catalog of roadmap chapters. -/
def allCandidateSlugs : List RoadmapChapterSpec → List String
  | [] => []
  | ch :: rest => ch.candidateSlugs ++ allCandidateSlugs rest

/-- Rank and deterministically sort all chapters in `catalog` against `unknownCounts`. -/
def rankAllChapters (catalog : List RoadmapChapterSpec) (unknownCounts : List (String × Nat)) :
    List RankedRoadmapChapter :=
  sortChapters (catalog.map (rankChapter unknownCounts))

/-- Structural extraction of entries whose slug does not appear in `mapped`. -/
def filterUnmappedBySlugs (mapped : List String) : List (String × Nat) → List UnknownSlugCount
  | [] => []
  | (s, cnt) :: rest =>
    if decide (s ∈ mapped) then
      filterUnmappedBySlugs mapped rest
    else
      { slug := s, count := cnt } :: filterUnmappedBySlugs mapped rest

/-- Partition out unknown-count entries whose slug is not mapped to any chapter in `catalog`. -/
def unmappedUnknownEntries (catalog : List RoadmapChapterSpec) (unknownCounts : List (String × Nat)) :
    List UnknownSlugCount :=
  filterUnmappedBySlugs (allCandidateSlugs catalog) unknownCounts

/-- Total observed unfulfilled calls across a list of ranked chapters. -/
def sumChapterUnfulfilled : List RankedRoadmapChapter → Nat
  | [] => 0
  | c :: cs => c.observedUnfulfilledCalls + sumChapterUnfulfilled cs

/-- Total calls across a list of `UnknownSlugCount` entries. -/
def sumUnknownEntries : List UnknownSlugCount → Nat
  | [] => 0
  | e :: es => e.count + sumUnknownEntries es

/-- Total calls across a raw `(slug, count)` association list. -/
def sumPairCounts : List (String × Nat) → Nat
  | [] => 0
  | (_, cnt) :: rest => cnt + sumPairCounts rest

/-- Disjointness of two slug lists. -/
def DisjointSlugs (xs ys : List String) : Prop :=
  ∀ s, s ∈ xs → s ∉ ys

/-- Every chapter has deduplicated `candidateSlugs` and no slug appears in two distinct chapters. -/
def PairwiseDisjointSlugs : List RoadmapChapterSpec → Prop
  | [] => True
  | ch :: rest =>
    ch.candidateSlugs.Nodup ∧
    DisjointSlugs ch.candidateSlugs (allCandidateSlugs rest) ∧
    PairwiseDisjointSlugs rest

/-- Add `delta` to `key` in a deduplicated `(String × Nat)` counter list (ignoring `delta == 0`). -/
def addKeyCount (counts : List (String × Nat)) (key : String) (delta : Nat) : List (String × Nat) :=
  if delta == 0 then
    counts
  else
    let rec go : List (String × Nat) → List (String × Nat)
      | [] => [(key, delta)]
      | (k, c) :: rest =>
        if k == key then (k, c + delta) :: rest else (k, c) :: go rest
    go counts

/-- Empty process-memory telemetry window. -/
def emptyTelemetryWindow : AggregatedTelemetryWindow := {
  totalCalls := 0
  staleWeightWarningsFired := 0
  liveCounts := []
  unknownCounts := []
  unmappedUnknownCalls := 0
}

/-- Update aggregated counters from one zero-PII `ProjectedTelemetryEvent`. -/
def stepProjectedEvent
    (knownTools : List String)
    (registeredCandidateSlugs : List String)
    (win : AggregatedTelemetryWindow)
    (ev : ProjectedTelemetryEvent) : AggregatedTelemetryWindow :=
  let total' := win.totalCalls + 1
  let stale' := win.staleWeightWarningsFired + (if ev.staleWarningFired then 1 else 0)
  if decide (ev.requestedSlug ∈ knownTools) then
    { win with
      totalCalls := total'
      staleWeightWarningsFired := stale'
      liveCounts := addKeyCount win.liveCounts ev.requestedSlug 1 }
  else
    let cand := ev.requestedSlug.trimAscii.toString
    if decide (cand ∈ registeredCandidateSlugs) then
      { win with
        totalCalls := total'
        staleWeightWarningsFired := stale'
        unknownCounts := addKeyCount win.unknownCounts cand 1 }
    else
      { win with
        totalCalls := total'
        staleWeightWarningsFired := stale'
        unmappedUnknownCalls := win.unmappedUnknownCalls + 1 }

/-- Fold a trace of zero-PII `ProjectedTelemetryEvent` items into an `AggregatedTelemetryWindow`. -/
def aggregateProjectedTrace
    (knownTools : List String)
    (registeredCandidateSlugs : List String)
    (events : List ProjectedTelemetryEvent) : AggregatedTelemetryWindow :=
  events.foldl (stepProjectedEvent knownTools registeredCandidateSlugs) emptyTelemetryWindow

/-- Filter predicate matching `handle_demand_index` (`include_live` and `pillar` gates). -/
def chapterMatchesQuery (pillar : PillarFilter) (includeLive : Bool) (ch : RoadmapChapterSpec) : Bool :=
  (includeLive || ch.status != "live") &&
  (pillar == .all || ch.pillar == pillar.toSlug)

/-- Strip any already-live `knownTools` from a chapter's `candidateSlugs`, mirroring `demand_index.py`. -/
def sanitizeChapterKnownTools (knownTools : List String) (ch : RoadmapChapterSpec) : RoadmapChapterSpec :=
  { ch with candidateSlugs := ch.candidateSlugs.filter (fun s => !decide (s ∈ knownTools)) }

/-- Build ranked live-tool shares from `liveCounts` and `totalCalls`, filtering out zero counts. -/
def rankLiveTools (totalCalls : Nat) (liveCounts : List (String × Nat)) : List RankedLiveTool :=
  let positive :=
    liveCounts.filterMap (fun (tname, cnt) =>
      if cnt > 0 then
        some { tool := tname, calls := cnt, shareBps := shareBps cnt totalCalls }
      else
        none)
  sortLiveTools positive

/-- Build a `DemandIndexSnapshot` from an `AggregatedTelemetryWindow`. -/
def buildDemandIndexSnapshot
    (pillar : PillarFilter)
    (topN : Nat)
    (includeLive : Bool)
    (knownTools : List String)
    (catalog : List RoadmapChapterSpec)
    (win : AggregatedTelemetryWindow) : DemandIndexSnapshot :=
  let filteredCatalog :=
    (catalog.filter (chapterMatchesQuery pillar includeLive)).map (sanitizeChapterKnownTools knownTools)
  let rankedChapters := (rankAllChapters filteredCatalog win.unknownCounts).take topN
  let topTools := (rankLiveTools win.totalCalls win.liveCounts).take topN
  let publicUnmappedSlugs := ([] : List UnknownSlugCount).take topN
  {
    ruleId := demandIndexRuleId
    regimeApplied := demandIndexRegimeApplied
    verificationTier := demandIndexVerificationTier
    datasetName := demandIndexDatasetName
    schemaVersion := demandIndexSchemaVersion
    license := demandIndexLicense
    piiPolicy := demandIndexPiiPolicy
    scopeNote := demandIndexScopeNote
    windowScope := demandIndexWindowScope
    totalCalls := win.totalCalls
    staleWeightWarningsFired := win.staleWeightWarningsFired
    staleTrapRateBps := staleTrapRateBps win.staleWeightWarningsFired win.totalCalls
    topLiveTools := topTools
    unmappedUnknownCalls := win.unmappedUnknownCalls
    unmappedUnknownSlugs := publicUnmappedSlugs
    roadmapDemandRanking := rankedChapters
  }

/-- Evaluate Demand Index snapshot from a pre-projected zero-PII event trace. -/
def evalDemandIndexFromProjectedTrace
    (pillar : PillarFilter)
    (topN : Nat)
    (includeLive : Bool)
    (knownTools : List String)
    (catalog : List RoadmapChapterSpec)
    (projected : List ProjectedTelemetryEvent) : DemandIndexSnapshot :=
  let sanitizedAll := catalog.map (sanitizeChapterKnownTools knownTools)
  let regSlugs := allCandidateSlugs sanitizedAll
  let win := aggregateProjectedTrace knownTools regSlugs projected
  buildDemandIndexSnapshot pillar topN includeLive knownTools catalog win

/-- Evaluate Demand Index snapshot from a raw request trace by factoring strictly through `projectTelemetryEvent`. -/
def evalDemandIndexFromRawTrace
    (pillar : PillarFilter)
    (topN : Nat)
    (includeLive : Bool)
    (knownTools : List String)
    (catalog : List RoadmapChapterSpec)
    (rawTrace : List RawTelemetryEvent) : DemandIndexSnapshot :=
  evalDemandIndexFromProjectedTrace pillar topN includeLive knownTools catalog
    (rawTrace.map projectTelemetryEvent)

/-! ## Constructive Proofs of the 5 Exported Theorems -/

private def singleKeySlugSum (target : String) (delta : Nat) : List String → Nat
  | [] => 0
  | s :: ss => (if target = s then delta else 0) + singleKeySlugSum target delta ss

private theorem observed_cons_pair
    (target : String) (delta : Nat) (unknownCounts : List (String × Nat)) (slugs : List String) :
    observedUnfulfilledCalls ((target, delta) :: unknownCounts) slugs =
      singleKeySlugSum target delta slugs + observedUnfulfilledCalls unknownCounts slugs := by
  induction slugs with
  | nil =>
    simp [observedUnfulfilledCalls, singleKeySlugSum]
  | cons s ss ih =>
    show ((if target = s then delta else 0) + lookupCount unknownCounts s) +
        observedUnfulfilledCalls ((target, delta) :: unknownCounts) ss =
      ((if target = s then delta else 0) + singleKeySlugSum target delta ss) +
        (lookupCount unknownCounts s + observedUnfulfilledCalls unknownCounts ss)
    rw [ih]
    omega

private theorem singleKeySlugSum_not_mem
    (target : String) (delta : Nat) (slugs : List String)
    (hNotMem : target ∉ slugs) :
    singleKeySlugSum target delta slugs = 0 := by
  induction slugs with
  | nil => rfl
  | cons s ss ih =>
    have hNe : target ≠ s := fun hEq => hNotMem (by simp [hEq])
    have hNotTail : target ∉ ss := fun hIn => hNotMem (by simp [hIn])
    simp [singleKeySlugSum, hNe, ih hNotTail]

private theorem singleKeySlugSum_mem_nodup
    (target : String) (delta : Nat) (slugs : List String)
    (hMem : target ∈ slugs) (hNodup : slugs.Nodup) :
    singleKeySlugSum target delta slugs = delta := by
  induction slugs with
  | nil =>
    cases hMem
  | cons s ss ih =>
    rcases List.nodup_cons.mp hNodup with ⟨hNotInTail, hNodupTail⟩
    by_cases hEq : target = s
    · subst hEq
      have hZero := singleKeySlugSum_not_mem target delta ss hNotInTail
      simp [singleKeySlugSum, hZero]
    · have hInTail : target ∈ ss := by
        rcases List.mem_cons.mp hMem with hHead | hTail
        · exact False.elim (hEq hHead)
        · exact hTail
      have hTailVal := ih hInTail hNodupTail
      simp [singleKeySlugSum, hEq, hTailVal]

private theorem chapterPrecedes_preserved_of_left_increase
    (a b a' b' : RankedRoadmapChapter)
    (hIdA : a'.chapterId = a.chapterId)
    (hIdB : b'.chapterId = b.chapterId)
    (hScoreA : a'.observedUnfulfilledCalls > a.observedUnfulfilledCalls)
    (hScoreB : b'.observedUnfulfilledCalls = b.observedUnfulfilledCalls)
    (hPre : chapterPrecedes a b = true) :
    chapterPrecedes a' b' = true := by
  unfold chapterPrecedes at hPre ⊢
  rw [hIdA, hIdB, hScoreB]
  by_cases hNe : a.observedUnfulfilledCalls != b.observedUnfulfilledCalls
  · simp [hNe] at hPre
    have hGt' : a'.observedUnfulfilledCalls > b.observedUnfulfilledCalls := by omega
    have hNe' : (a'.observedUnfulfilledCalls != b.observedUnfulfilledCalls) = true := by
      simp [bne_iff_ne]
      omega
    simp [hNe', hGt']
  · have hEqScore : a.observedUnfulfilledCalls = b.observedUnfulfilledCalls := by
      revert hNe
      simp [bne_iff_ne]
    have hGt' : a'.observedUnfulfilledCalls > b.observedUnfulfilledCalls := by omega
    have hNe' : (a'.observedUnfulfilledCalls != b.observedUnfulfilledCalls) = true := by
      simp [bne_iff_ne]
      omega
    simp [hNe', hGt']

/--
  Theorem 1: Recording positive unfulfilled demand (`delta > 0`) for a candidate slug `s`
  belonging to a deduplicated chapter `ch` increments `ch`'s priority score by exactly `delta`
  (hence strictly increasing it), leaves every disjoint chapter `other` (`s ∉ other.candidateSlugs`)
  unchanged, and preserves `ch`'s ranking precedence over `other`.
-/
theorem roadmap_priority_score_monotone
    (unknownCounts : List (String × Nat))
    (ch other : RoadmapChapterSpec)
    (s : String)
    (delta : Nat)
    (hDelta : delta > 0)
    (hMem : s ∈ ch.candidateSlugs)
    (hNodup : ch.candidateSlugs.Nodup)
    (hDisjoint : s ∉ other.candidateSlugs) :
    let counts' := (s, delta) :: unknownCounts
    observedUnfulfilledCalls counts' ch.candidateSlugs =
      observedUnfulfilledCalls unknownCounts ch.candidateSlugs + delta ∧
    observedUnfulfilledCalls counts' ch.candidateSlugs >
      observedUnfulfilledCalls unknownCounts ch.candidateSlugs ∧
    observedUnfulfilledCalls counts' other.candidateSlugs =
      observedUnfulfilledCalls unknownCounts other.candidateSlugs ∧
    (chapterPrecedes (rankChapter unknownCounts ch) (rankChapter unknownCounts other) = true →
      chapterPrecedes (rankChapter counts' ch) (rankChapter counts' other) = true) := by
  dsimp only
  have hChInc :
      observedUnfulfilledCalls ((s, delta) :: unknownCounts) ch.candidateSlugs =
        observedUnfulfilledCalls unknownCounts ch.candidateSlugs + delta := by
    rw [observed_cons_pair, singleKeySlugSum_mem_nodup s delta ch.candidateSlugs hMem hNodup]
    omega
  have hChGt :
      observedUnfulfilledCalls ((s, delta) :: unknownCounts) ch.candidateSlugs >
        observedUnfulfilledCalls unknownCounts ch.candidateSlugs := by
    omega
  have hOtherEq :
      observedUnfulfilledCalls ((s, delta) :: unknownCounts) other.candidateSlugs =
        observedUnfulfilledCalls unknownCounts other.candidateSlugs := by
    rw [observed_cons_pair, singleKeySlugSum_not_mem s delta other.candidateSlugs hDisjoint]
    omega
  refine ⟨hChInc, hChGt, hOtherEq, ?_⟩
  intro hPre
  exact chapterPrecedes_preserved_of_left_increase
    (rankChapter unknownCounts ch)
    (rankChapter unknownCounts other)
    (rankChapter ((s, delta) :: unknownCounts) ch)
    (rankChapter ((s, delta) :: unknownCounts) other)
    rfl rfl hChGt hOtherEq hPre

private theorem shareBps_pos_eq (c totalCalls : Nat) (hPos : totalCalls > 0) :
    shareBps c totalCalls = (c * 10000) / totalCalls := by
  unfold shareBps
  have hNe : (totalCalls == 0) = false := by
    cases totalCalls with
    | zero => omega
    | succ _ => rfl
  simp [hNe]

private theorem div_mul_le_numer (n d : Nat) : (n / d) * d ≤ n :=
  Nat.div_mul_le_self n d

private theorem numer_lt_succ_div_mul (n d : Nat) (hPos : d > 0) :
    n < ((n / d) + 1) * d := by
  have hEq : (n / d) * d + n % d = n := by
    rw [Nat.mul_comm]
    exact Nat.div_add_mod n d
  have hMod : n % d < d := Nat.mod_lt n hPos
  calc
    n = (n / d) * d + n % d := hEq.symm
    _ < (n / d) * d + d := Nat.add_lt_add_left hMod ((n / d) * d)
    _ = ((n / d) + 1) * d := by rw [Nat.add_mul, Nat.one_mul]

private theorem mem_le_listSum (c : Nat) (counts : List Nat) (hMem : c ∈ counts) :
    c ≤ listSum counts := by
  induction counts with
  | nil => cases hMem
  | cons x xs ih =>
    rcases List.mem_cons.mp hMem with hHead | hTail
    · subst hHead
      simp [listSum]
    · have hSub := ih hTail
      simp [listSum]
      omega

private theorem le_of_mul_le_mul_pos_right (a b d : Nat) (hPos : d > 0) (hMul : a * d ≤ b * d) :
    a ≤ b := by
  by_cases hGt : b < a
  · have hStep : b + 1 ≤ a := by omega
    have hMulStep : (b + 1) * d ≤ a * d := Nat.mul_le_mul_right d hStep
    rw [Nat.add_mul, Nat.one_mul] at hMulStep
    omega
  · omega

private theorem lt_of_mul_lt_mul_right (a b d : Nat) (hMul : a * d < b * d) :
    a < b := by
  by_cases hLt : a < b
  · exact hLt
  · have hGe : b ≤ a := by omega
    have hMulGe : b * d ≤ a * d := Nat.mul_le_mul_right d hGe
    omega

private theorem add_succ_rearrange (q r n : Nat) :
    q + r + (n + 1) = (q + 1) + (r + n) := by
  omega

private theorem sum_shareBps_mul_le
    (totalCalls : Nat) (counts : List Nat) (hPos : totalCalls > 0) :
    listSum (counts.map (fun c => shareBps c totalCalls)) * totalCalls ≤
      listSum counts * 10000 := by
  induction counts with
  | nil =>
    simp [listSum]
  | cons c cs ih =>
    simp only [List.map_cons, listSum]
    rw [shareBps_pos_eq c totalCalls hPos, Nat.add_mul, Nat.add_mul]
    exact Nat.add_le_add (div_mul_le_numer (c * 10000) totalCalls) ih

private theorem sum_shareBps_add_len_mul_le
    (totalCalls : Nat) (counts : List Nat) (hPos : totalCalls > 0) :
    listSum counts * 10000 ≤
      (listSum (counts.map (fun c => shareBps c totalCalls)) + counts.length) * totalCalls := by
  induction counts with
  | nil =>
    simp [listSum]
  | cons c cs ih =>
    have hHead : c * 10000 < (((c * 10000) / totalCalls) + 1) * totalCalls :=
      numer_lt_succ_div_mul (c * 10000) totalCalls hPos
    simp only [List.map_cons, listSum, List.length_cons]
    rw [shareBps_pos_eq c totalCalls hPos, Nat.add_mul,
      add_succ_rearrange ((c * 10000) / totalCalls) _ cs.length, Nat.add_mul]
    exact Nat.add_le_add (Nat.le_of_lt hHead) ih

private theorem sum_shareBps_add_len_mul_gt
    (totalCalls : Nat) (counts : List Nat) (hPos : totalCalls > 0) (hNonEmpty : counts ≠ []) :
    listSum counts * 10000 <
      (listSum (counts.map (fun c => shareBps c totalCalls)) + counts.length) * totalCalls := by
  cases counts with
  | nil =>
    exact False.elim (hNonEmpty rfl)
  | cons c cs =>
    have hHead : c * 10000 < (((c * 10000) / totalCalls) + 1) * totalCalls :=
      numer_lt_succ_div_mul (c * 10000) totalCalls hPos
    have hTail := sum_shareBps_add_len_mul_le totalCalls cs hPos
    simp only [List.map_cons, listSum, List.length_cons]
    rw [shareBps_pos_eq c totalCalls hPos, Nat.add_mul,
      add_succ_rearrange ((c * 10000) / totalCalls) _ cs.length, Nat.add_mul]
    exact Nat.add_lt_add_of_lt_of_le hHead hTail

/--
  Theorem 2: Basis-point floor shares are bounded individually and in aggregate by `10000` bps
  whenever `listSum counts ≤ totalCalls` (`totalCalls > 0`), and when `counts` is a non-empty
  complete partition (`listSum counts = totalCalls`), total rounding loss across all buckets is
  strictly less than `counts.length` basis points.
-/
theorem share_bps_floor_conservation_and_bounds
    (totalCalls : Nat)
    (counts : List Nat)
    (hPos : totalCalls > 0)
    (hLe : listSum counts ≤ totalCalls) :
    (∀ c ∈ counts, shareBps c totalCalls ≤ 10000) ∧
    listSum (counts.map (fun c => shareBps c totalCalls)) ≤ 10000 ∧
    (counts ≠ [] → listSum counts = totalCalls →
      10000 < listSum (counts.map (fun c => shareBps c totalCalls)) + counts.length) ∧
    (counts ≠ [] → counts.length ≤ 10000 → listSum counts = totalCalls →
      10000 - counts.length < listSum (counts.map (fun c => shareBps c totalCalls))) := by
  have hEach : ∀ c ∈ counts, shareBps c totalCalls ≤ 10000 := by
    intro c hMem
    have hcLe : c ≤ totalCalls := Nat.le_trans (mem_le_listSum c counts hMem) hLe
    rw [shareBps_pos_eq c totalCalls hPos]
    have hMul1 : ((c * 10000) / totalCalls) * totalCalls ≤ c * 10000 :=
      div_mul_le_numer (c * 10000) totalCalls
    have hMul2 : c * 10000 ≤ 10000 * totalCalls := by
      rw [Nat.mul_comm 10000 totalCalls]
      exact Nat.mul_le_mul_right 10000 hcLe
    exact le_of_mul_le_mul_pos_right ((c * 10000) / totalCalls) 10000 totalCalls hPos
      (Nat.le_trans hMul1 hMul2)
  have hSumLe : listSum (counts.map (fun c => shareBps c totalCalls)) ≤ 10000 := by
    have hMul1 := sum_shareBps_mul_le totalCalls counts hPos
    have hMul2 : listSum counts * 10000 ≤ 10000 * totalCalls := by
      rw [Nat.mul_comm 10000 totalCalls]
      exact Nat.mul_le_mul_right 10000 hLe
    exact le_of_mul_le_mul_pos_right
      (listSum (counts.map (fun c => shareBps c totalCalls))) 10000 totalCalls hPos
      (Nat.le_trans hMul1 hMul2)
  have hLowerAdd :
      counts ≠ [] → listSum counts = totalCalls →
        10000 < listSum (counts.map (fun c => shareBps c totalCalls)) + counts.length := by
    intro hNe hEq
    have hMulGt := sum_shareBps_add_len_mul_gt totalCalls counts hPos hNe
    rw [hEq, Nat.mul_comm totalCalls 10000] at hMulGt
    exact lt_of_mul_lt_mul_right
      10000 (listSum (counts.map (fun c => shareBps c totalCalls)) + counts.length)
      totalCalls hMulGt
  have hLowerSub :
      counts ≠ [] → counts.length ≤ 10000 → listSum counts = totalCalls →
        10000 - counts.length < listSum (counts.map (fun c => shareBps c totalCalls)) := by
    intro hNe hLenLe hEq
    have hAdd := hLowerAdd hNe hEq
    omega
  exact ⟨hEach, hSumLe, hLowerAdd, hLowerSub⟩

private theorem div_monotone_numer (a b d : Nat) (hLe : a ≤ b) : a / d ≤ b / d := by
  cases d with
  | zero =>
    simp
  | succ k =>
    have hPos : k + 1 > 0 := by omega
    have hA : (a / (k + 1)) * (k + 1) ≤ a := div_mul_le_numer a (k + 1)
    have hB : b < ((b / (k + 1)) + 1) * (k + 1) := numer_lt_succ_div_mul b (k + 1) hPos
    have hLtMul : (a / (k + 1)) * (k + 1) < ((b / (k + 1)) + 1) * (k + 1) := by omega
    have hLt : a / (k + 1) < (b / (k + 1)) + 1 :=
      lt_of_mul_lt_mul_right (a / (k + 1)) ((b / (k + 1)) + 1) (k + 1) hLtMul
    omega

/--
  Theorem 3: `staleTrapRateBps` vanishes at zero calls or zero warnings, is monotone non-decreasing
  in `staleFired`, and never exceeds `10000` bps (`100.00%`) when `staleFired ≤ totalCalls`.
-/
theorem stale_trap_rate_bps_bounded_and_monotone
    (s1 s2 totalCalls : Nat) :
    (staleTrapRateBps s1 0 = 0 ∧ staleTrapRateBps 0 totalCalls = 0) ∧
    (s1 ≤ s2 → staleTrapRateBps s1 totalCalls ≤ staleTrapRateBps s2 totalCalls) ∧
    (s1 ≤ totalCalls → staleTrapRateBps s1 totalCalls ≤ 10000) := by
  have hZeroDenom : staleTrapRateBps s1 0 = 0 := rfl
  have hZeroNumer : staleTrapRateBps 0 totalCalls = 0 := by
    cases totalCalls with
    | zero => rfl
    | succ k =>
      unfold staleTrapRateBps
      simp
  have hMono : s1 ≤ s2 → staleTrapRateBps s1 totalCalls ≤ staleTrapRateBps s2 totalCalls := by
    intro hLe
    cases totalCalls with
    | zero =>
      simp [staleTrapRateBps]
    | succ k =>
      show (s1 * 10000) / (k + 1) ≤ (s2 * 10000) / (k + 1)
      exact div_monotone_numer (s1 * 10000) (s2 * 10000) (k + 1) (Nat.mul_le_mul_right 10000 hLe)
  have hBound : s1 ≤ totalCalls → staleTrapRateBps s1 totalCalls ≤ 10000 := by
    intro hLe
    cases totalCalls with
    | zero =>
      simp [staleTrapRateBps]
    | succ k =>
      have hPos : k + 1 > 0 := by omega
      show (s1 * 10000) / (k + 1) ≤ 10000
      have hMul1 : ((s1 * 10000) / (k + 1)) * (k + 1) ≤ s1 * 10000 :=
        div_mul_le_numer (s1 * 10000) (k + 1)
      have hMul2 : s1 * 10000 ≤ 10000 * (k + 1) := by
        rw [Nat.mul_comm 10000 (k + 1)]
        exact Nat.mul_le_mul_right 10000 hLe
      exact le_of_mul_le_mul_pos_right ((s1 * 10000) / (k + 1)) 10000 (k + 1) hPos
        (Nat.le_trans hMul1 hMul2)
  exact ⟨⟨hZeroDenom, hZeroNumer⟩, hMono, hBound⟩

private theorem sumChapterUnfulfilled_insert
    (x : RankedRoadmapChapter) (ys : List RankedRoadmapChapter) :
    sumChapterUnfulfilled (insertChapter x ys) =
      x.observedUnfulfilledCalls + sumChapterUnfulfilled ys := by
  induction ys with
  | nil =>
    simp [insertChapter, sumChapterUnfulfilled]
  | cons y rest ih =>
    unfold insertChapter
    by_cases hPre : chapterPrecedes x y = true
    · simp [hPre, sumChapterUnfulfilled]
    · simp [hPre, sumChapterUnfulfilled, ih]
      omega

private theorem sumChapterUnfulfilled_sort
    (xs : List RankedRoadmapChapter) :
    sumChapterUnfulfilled (sortChapters xs) = sumChapterUnfulfilled xs := by
  induction xs with
  | nil => rfl
  | cons x rest ih =>
    simp [sortChapters, sumChapterUnfulfilled_insert, sumChapterUnfulfilled, ih]

private theorem observed_append
    (unknownCounts : List (String × Nat)) (xs ys : List String) :
    observedUnfulfilledCalls unknownCounts (xs ++ ys) =
      observedUnfulfilledCalls unknownCounts xs + observedUnfulfilledCalls unknownCounts ys := by
  induction xs with
  | nil =>
    simp [observedUnfulfilledCalls]
  | cons x rest ih =>
    show lookupCount unknownCounts x + observedUnfulfilledCalls unknownCounts (rest ++ ys) =
      (lookupCount unknownCounts x + observedUnfulfilledCalls unknownCounts rest) +
        observedUnfulfilledCalls unknownCounts ys
    rw [ih]
    omega

private theorem sumChapterUnfulfilled_map_rank
    (catalog : List RoadmapChapterSpec) (unknownCounts : List (String × Nat)) :
    sumChapterUnfulfilled (catalog.map (rankChapter unknownCounts)) =
      observedUnfulfilledCalls unknownCounts (allCandidateSlugs catalog) := by
  induction catalog with
  | nil =>
    rfl
  | cons ch rest ih =>
    simp only [List.map_cons, sumChapterUnfulfilled, rankChapter, allCandidateSlugs]
    rw [ih, observed_append]

private theorem nodup_append_of_disjoint
    (xs ys : List String)
    (hX : xs.Nodup) (hY : ys.Nodup) (hDisj : DisjointSlugs xs ys) :
    (xs ++ ys).Nodup := by
  induction xs with
  | nil =>
    simpa using hY
  | cons x rest ih =>
    rcases List.nodup_cons.mp hX with ⟨hNotRest, hRestNodup⟩
    have hDisjRest : DisjointSlugs rest ys := by
      intro s hs
      exact hDisj s (by simp [hs])
    have hTailNodup : (rest ++ ys).Nodup := ih hRestNodup hDisjRest
    have hNotInAppend : x ∉ rest ++ ys := by
      intro hMem
      rcases List.mem_append.mp hMem with hInRest | hInYs
      · exact hNotRest hInRest
      · exact hDisj x (by simp) hInYs
    exact List.nodup_cons.mpr ⟨hNotInAppend, hTailNodup⟩

private theorem allCandidateSlugs_nodup
    (catalog : List RoadmapChapterSpec)
    (hDisjoint : PairwiseDisjointSlugs catalog) :
    (allCandidateSlugs catalog).Nodup := by
  induction catalog with
  | nil =>
    exact List.nodup_nil
  | cons ch rest ih =>
    rcases hDisjoint with ⟨hChNodup, hChDisj, hRestDisj⟩
    exact nodup_append_of_disjoint
      ch.candidateSlugs (allCandidateSlugs rest) hChNodup (ih hRestDisj) hChDisj

private theorem observed_nil_counts (mapped : List String) :
    observedUnfulfilledCalls [] mapped = 0 := by
  induction mapped with
  | nil => rfl
  | cons s ss ih =>
    show lookupCount [] s + observedUnfulfilledCalls [] ss = 0
    rw [ih]
    rfl

private theorem partition_slugs_conservation_on_list
    (mapped : List String)
    (unknownCounts : List (String × Nat))
    (hNodup : mapped.Nodup) :
    observedUnfulfilledCalls unknownCounts mapped +
      sumUnknownEntries (filterUnmappedBySlugs mapped unknownCounts) =
    sumPairCounts unknownCounts := by
  induction unknownCounts with
  | nil =>
    simp [observed_nil_counts, filterUnmappedBySlugs, sumUnknownEntries, sumPairCounts]
  | cons pair rest ih =>
    rcases pair with ⟨s, cnt⟩
    rw [observed_cons_pair]
    by_cases hMem : s ∈ mapped
    · have hHit := singleKeySlugSum_mem_nodup s cnt mapped hMem hNodup
      have hDec : decide (s ∈ mapped) = true := decide_eq_true hMem
      simp only [filterUnmappedBySlugs, hDec, ↓reduceIte, hHit, sumPairCounts]
      omega
    · have hMiss := singleKeySlugSum_not_mem s cnt mapped hMem
      have hDec : decide (s ∈ mapped) = false := decide_eq_false hMem
      simp only [filterUnmappedBySlugs, hDec, Bool.false_eq_true, ↓reduceIte,
        sumUnknownEntries, hMiss, sumPairCounts]
      omega

/--
  Theorem 4: Across any roadmap catalog with deduplicated, pairwise-disjoint `candidateSlugs`,
  every observed unknown `hk_*` call is conserved exactly once between ranked roadmap chapter
  unfulfilled-demand totals and unmapped unknown-slug counts.
-/
theorem unknown_slug_demand_conservation
    (catalog : List RoadmapChapterSpec)
    (unknownCounts : List (String × Nat))
    (hDisjoint : PairwiseDisjointSlugs catalog) :
    sumChapterUnfulfilled (rankAllChapters catalog unknownCounts) +
      sumUnknownEntries (unmappedUnknownEntries catalog unknownCounts) =
    sumPairCounts unknownCounts := by
  unfold rankAllChapters unmappedUnknownEntries
  rw [sumChapterUnfulfilled_sort, sumChapterUnfulfilled_map_rank]
  exact partition_slugs_conservation_on_list
    (allCandidateSlugs catalog) unknownCounts (allCandidateSlugs_nodup catalog hDisjoint)

private theorem list_take_length_le {α : Type} (n : Nat) (xs : List α) :
    (xs.take n).length ≤ n := by
  induction n generalizing xs with
  | zero =>
    simp
  | succ k ih =>
    cases xs with
    | nil =>
      simp
    | cons x rest =>
      simp only [List.take_succ_cons, List.length_cons]
      have hSub := ih rest
      omega

/--
  Theorem 5: Evaluating the Demand Index from a raw request trace depends exclusively on the
  zero-PII projection (`requestedSlug`, `staleWarningFired`)—arbitrary mutations to `payloadArgs`
  or `clientIp` produce bit-identical snapshots—and every bounded output list respects `≤ topN`.
-/
theorem zero_pii_schema_projection_invariance
    (trace1 trace2 : List RawTelemetryEvent)
    (pillar : PillarFilter)
    (topN : Nat)
    (includeLive : Bool)
    (knownTools : List String)
    (catalog : List RoadmapChapterSpec) :
    (trace1.map projectTelemetryEvent = trace2.map projectTelemetryEvent →
      evalDemandIndexFromRawTrace pillar topN includeLive knownTools catalog trace1 =
        evalDemandIndexFromRawTrace pillar topN includeLive knownTools catalog trace2) ∧
    (let snap := evalDemandIndexFromRawTrace pillar topN includeLive knownTools catalog trace1
     snap.topLiveTools.length ≤ topN ∧
     snap.roadmapDemandRanking.length ≤ topN ∧
     snap.unmappedUnknownSlugs.length ≤ topN) := by
  refine ⟨?_, ?_⟩
  · intro hProj
    unfold evalDemandIndexFromRawTrace
    rw [hProj]
  · dsimp only [evalDemandIndexFromRawTrace, evalDemandIndexFromProjectedTrace,
      buildDemandIndexSnapshot]
    exact ⟨list_take_length_le topN _, list_take_length_le topN _, list_take_length_le topN _⟩

/-! ## Embedded `roadmap.json` Default Catalog & Live Tool Set -/

/-- Default live MCP tool names (`KNOWN_TOOL_NAMES` in `server/mcp_server.py`). -/
def defaultKnownToolNames : List String := [
  "hk_business_reg_eval",
  "hk_cap344_bmo_procurement_eval",
  "hk_cap571_doi_eval",
  "hk_cap615_amlo_eval",
  "hk_cap619_competition_eval",
  "hk_cap622_accounting_gates_eval",
  "hk_cap622_sch3_reporting_eval",
  "hk_carried_interest_eval",
  "hk_corridor_aml_sanctions_eval",
  "hk_corridor_dta_wht_eval",
  "hk_corridor_pillar2_qdmtt_eval",
  "hk_corridor_private_placement_eval",
  "hk_deadline_penalty_eval",
  "hk_deposit_protection_eval",
  "hk_depreciation_eval",
  "hk_employees_comp_eval",
  "hk_employment_eval",
  "hk_fihv_family_office_eval",
  "hk_fund_2526_transition_eval",
  "hk_fund_roundtrip_eval",
  "hk_hkex_ch14_notifiable_eval",
  "hk_hkex_ch14a_connected_eval",
  "hk_hkmtt_pillar2_eval",
  "hk_housing_eval",
  "hk_legal_aid_means_eval",
  "hk_mortgage_ltv_dsr_eval",
  "hk_mpf_eval",
  "hk_new_cies_eval",
  "hk_pi_private_placement_eval",
  "hk_property_rates_eval",
  "hk_pwif_insolvency_eval",
  "hk_rd_patent_box_eval",
  "hk_rules_audit_draft",
  "hk_rules_compare",
  "hk_rules_demand_index",
  "hk_rules_evaluate",
  "hk_rules_manifest",
  "hk_salaries_joint_qdap_eval",
  "hk_sdu_tenancy_eval",
  "hk_severance_lsp_eval",
  "hk_sfc_frr_capital_eval",
  "hk_sfc_takeovers_r26_eval",
  "hk_sickness_parental_leave_eval",
  "hk_small_claims_eval",
  "hk_stamp_duty_eval",
  "hk_tax_eval",
  "hk_ufe_fund_eval",
  "hk_visa_eval"
]

/-- Fallback candidate slugs by chapter matching `CANDIDATE_SLUGS_BY_CHAPTER` in `server/rules/demand_index.py`. -/
def fallbackCandidateSlugsByChapter (chapterId : String) : List String :=
  match chapterId with
  | "cap7_tenancy" => ["hk_tenancy_eval", "hk_subdivided_unit_eval", "hk_sdu_rent_eval"]
  | "cap485_mpf" => ["hk_mpf_contribution_eval", "hk_mpf_offset_eval"]
  | "cap57_leave_smw" => ["hk_statutory_holiday_eval", "hk_annual_leave_eval", "hk_smw_eval"]
  | "cap112_property_tax" => ["hk_property_tax_eval", "hk_personal_assessment_eval"]
  | "cap112_depreciation" => ["hk_depreciation_allowance_eval", "hk_plant_machinery_eval"]
  | "cap622_agm" => ["hk_agm_deadline_eval", "hk_cap622_agm_eval"]
  | "immd_pr_7yr" => ["hk_pr_eligibility_eval", "hk_immd_pr_eval", "hk_7yr_residence_eval"]
  | "hkex_ch14_notifiable" => ["hk_hkex_ch14_eval", "hk_notifiable_tx_eval"]
  | "cap622_sch3_reporting_exemption" => ["hk_sme_frs_eval", "hk_cap622_sch3_eval"]
  | "hkex_ch14a_connected" => ["hk_hkex_ch14a_eval", "hk_connected_tx_eval"]
  | "cap571n_sfc_frr" => ["hk_cap571n_frr_eval"]
  | "cap282_ec_caps" => ["hk_cap282_ec_eval"]
  | "cap622_consolidation_distributable" => ["hk_distributable_profits_eval"]
  | "cap112_beps_hkmtt_2025" => ["hk_beps_pillar2_eval"]
  | "cap380_pwif_exgratia" => ["hk_cap380_pwif_eval"]
  | "hkma_mortgage_ltv_dsr" => ["hk_hkma_ltv_eval"]
  | "cap571d_pi_private_placement" => ["hk_professional_investor_eval"]
  | "new_cies_2026" => ["hk_cies_30m_eval"]
  | "cap91_legal_aid_means" => ["hk_olas_slas_eval"]
  | "welfare_oala_wfa_cliff_2026" => ["hk_oala_wfa_eval", "hk_benefit_cliff_eval", "hk_working_family_allowance_eval"]
  | "cap57_eoy_deductions_wages" => ["hk_cap57_eoy_deductions_eval", "hk_end_of_year_payment_eval", "hk_wage_deduction_s32_eval"]
  | "fdh_id407_statutory_package" => ["hk_fdh_contract_eval", "hk_foreign_domestic_helper_eval", "hk_id407_maw_eval"]
  | "cap73_intestacy_probate_gates" => ["hk_intestacy_probate_eval", "hk_cap73_intestate_estate_eval", "hk_small_estate_probate_eval"]
  | "cap163_money_lenders_caps" => ["hk_money_lenders_eval", "hk_cap163_effective_rate_eval", "hk_loan_usury_cap_eval"]
  | "employment_tribunal_router" => ["hk_employment_tribunal_eval", "hk_labour_tribunal_mecab_eval", "hk_cap25_cap453_router_eval"]
  | "cap7_tenancy_cr109_forfeiture" => ["hk_tenancy_cr109_eval", "hk_cap7_forfeiture_eval", "hk_residential_lease_cr109_eval"]
  | "cap123_mbis_mwis_cap572" => ["hk_building_safety_eval", "hk_mbis_mwis_inspection_eval", "hk_cap572_fire_safety_eval"]
  | "cap545_compulsory_sale" => ["hk_compulsory_sale_eval", "hk_cap545_compulsory_sale_eval", "hk_redevelopment_threshold_eval"]
  | "cap237_240_375_traffic_penalties" => ["hk_traffic_penalty_eval", "hk_fixed_penalty_dop_eval", "hk_pplate_disqualification_eval"]
  | "cap486_pdpo_compliance" => ["hk_pdpo_compliance_eval", "hk_cap486_dar_doxxing_eval", "hk_privacy_direct_marketing_eval"]
  | "cap192_maintenance_enforcement" => ["hk_maintenance_arrears_eval", "hk_cap192_maintenance_eval", "hk_attachment_of_income_eval"]
  | "cap330_frt_ev" => ["hk_vehicle_frt_eval", "hk_ev_one_for_one_frt_eval", "hk_cap330_first_registration_tax_eval"]
  | "cap109_dutiable_commodities" => ["hk_customs_duty_eval", "hk_cap109_liquor_tobacco_duty_eval", "hk_duty_free_allowance_eval"]
  | "cap6_cap32_insolvency" => ["hk_insolvency_gates_eval", "hk_bankruptcy_winding_up_eval", "hk_statutory_demand_eval"]
  | "cap112_special_regimes" => ["hk_corporate_concession_eval", "hk_aircraft_ship_leasing_tax_eval", "hk_qctc_treasury_tax_eval"]
  | "cap656_stablecoin_frs" => ["hk_stablecoin_frs_eval", "hk_cap656_stablecoin_eval", "hk_hkma_stablecoin_issuer_eval"]
  | "cap485_mpf_default_withdrawal" => ["hk_mpf_default_eval", "hk_cap485_surcharge_withdrawal_eval", "hk_mpf_early_withdrawal_eval"]
  | "cap41_ia_levy_cobp" => ["hk_ia_levy_card_cap_eval", "hk_insurance_levy_eval", "hk_card_unauthorized_loss_eval"]
  | "cap622_part5_share_capital" => ["hk_share_capital_part5_eval", "hk_cap622_capital_reduction_eval", "hk_financial_assistance_s283_eval"]
  | "immd_specified_scheme_fees_2025" => ["hk_immd_scheme_fees_eval", "hk_visa_fee_2025_eval", "hk_talent_visa_fee_eval"]
  | "hkex_public_float_2026" => ["hk_hkex_public_float_eval", "hk_listing_public_float_eval", "hk_public_float_shortfall_eval"]
  | "hkpc_bud_grant_sunset_gates" => ["hk_sme_grant_bud_eval", "hk_bud_fund_easy_bud_eval", "hk_tvp_emf_grant_eval"]
  | "cap652_cispo_payment_security" => ["hk_cap652_cispo_eval", "hk_construction_security_of_payment_eval", "hk_cispo_adjudication_eval"]
  | "sfc_takeovers_r26" => ["hk_takeovers_code_eval", "hk_mandatory_offer_eval"]
  | "cap571_part_xv_doi" => ["hk_disclosure_of_interests_eval", "hk_sfo_part15_eval"]
  | "cap112_rd_patent_box" => ["hk_rd_deduction_eval", "hk_patent_box_eval"]
  | "cap57_sickness_maternity_paternity" => ["hk_sickness_allowance_eval", "hk_maternity_leave_eval", "hk_paternity_leave_eval"]
  | "cap619_competition_sme_gates" => ["hk_competition_sme_eval", "hk_cap619_conduct_eval"]
  | "cap344_bmo_procurement" => ["hk_bmo_procurement_eval", "hk_cap344_oc_eval"]
  | _ => []

private def mkChapter (cid pillar cap title status : String) (slugs : List String) : RoadmapChapterSpec :=
  { chapterId := cid, pillar := pillar, cap := cap, titleEn := title, status := status, candidateSlugs := slugs }

/--
  Embedded `roadmap.json` catalog, in file order, filtered against `defaultKnownToolNames`.
  `test_demand_index_embedded_catalog_matches_roadmap` fails when either list falls behind.
-/
def defaultRoadmapCatalog : List RoadmapChapterSpec := [
  mkChapter "cap117_stamp" "property" "Cap. 117" "Stamp Duty (6.5% Residential, Scale 3, Stock & Lease)" "live" [],
  mkChapter "cap117_scale1" "property" "Cap. 117" "Stamp Duty Historical Scale 1 Part 2 (2013–2020)" "live" [],
  mkChapter "cap116_rates" "property" "Cap. 116" "Progressive Residential Rates (5% / 8% / 12%)" "live" [],
  mkChapter "cap7_tenancy" "property" "Cap. 7" "Subdivided Unit Tenancy Control (Part IVA Rent & Utility Cap)" "live" ["hk_tenancy_eval", "hk_subdivided_unit_eval", "hk_sdu_rent_eval"],
  mkChapter "cap57_468" "employment" "Cap. 57" "Continuous Contract “468” Rule" "live" [],
  mkChapter "cap57_severance" "employment" "Cap. 57" "Severance & LSP Post-MPF-Offset Abolition (2025-05-01)" "live" [],
  mkChapter "cap485_mpf" "employment" "Cap. 485" "MPF Contribution Brackets & 30-Day Exemption" "live" ["hk_mpf_contribution_eval", "hk_mpf_offset_eval"],
  mkChapter "cap57_leave_smw" "employment" "Cap. 57 / 608" "Statutory Holidays (15→17), Annual Leave & Statutory Minimum Wage" "live" ["hk_statutory_holiday_eval", "hk_annual_leave_eval", "hk_smw_eval"],
  mkChapter "cap112_tax" "tax" "Cap. 112" "IRD Salaries & Two-Tier Profits Tax" "live" [],
  mkChapter "cap112_deductions" "tax" "Cap. 112" "IRD Shared-Cap Deductions (QDAP + TVC / VHIS / Domestic Rent)" "live" [],
  mkChapter "cap112_carried_interest_2026" "tax" "Cap. 112 Sch. 16D" "Schedule 16D Pod Carried Interest & Pillar Two Delinking" "live" [],
  mkChapter "cap112_fihv_2026" "tax" "Cap. 112 Sch. 16E" "Schedule 16E FIHV Family Office & Uncapped Precious Metals" "live" [],
  mkChapter "cap112_fund_roundtrip_2026" "tax" "Cap. 112 s.20AX" "Fund Anti-Round-Tripping (20% Loan / Bullion Sleeve Overlays)" "live" [],
  mkChapter "cap112_property_tax" "tax" "Cap. 112" "Property Tax (15% on 80% Net Assessable Value) vs. Personal Assessment" "live" ["hk_property_tax_eval", "hk_personal_assessment_eval"],
  mkChapter "cap112_depreciation" "tax" "Cap. 112" "Profits Tax Plant & Machinery Allowances (60% Initial + 10/20/30% Annual)" "live" ["hk_depreciation_allowance_eval", "hk_plant_machinery_eval"],
  mkChapter "cap622_deadlines" "corporate" "Cap. 622 / 117" "NAR1 & 1823 Holiday Rollovers" "live" [],
  mkChapter "cap117_rollover_lean" "corporate" "Cap. 117" "Cap. 117 30-Day Stamping Holiday Rollover (Lean 4 Upgrade)" "live" [],
  mkChapter "cap310_br" "corporate" "Cap. 310" "Business Registration 1-Year / 3-Year Fees & PWIF Levy" "live" [],
  mkChapter "cap622_agm" "corporate" "Cap. 622" "AGM & Financial Statement Laying Deadlines (6m / 9m Accounting Reference)" "live" ["hk_agm_deadline_eval", "hk_cap622_agm_eval"],
  mkChapter "immd_visas" "immigration" "ImmD" "TTPS & Enhanced QMAS Visas" "live" [],
  mkChapter "immd_unis" "immigration" "ImmD" "Eligible-University Snapshot & Extension Exclusion" "live" [],
  mkChapter "immd_pr_7yr" "immigration" "Cap. 115" "7-Year Continuous Ordinary Residence Day-Counter & Visa Extension Window" "live" ["hk_pr_eligibility_eval", "hk_immd_pr_eval", "hk_7yr_residence_eval"],
  mkChapter "cap581_dps" "public_gates" "Cap. 581" "Deposit Protection (HK$800,000 Limit & Joint Accounts)" "live" [],
  mkChapter "ha_housing" "public_gates" "Housing Authority" "PRH / HOS / GSH Income & Asset Gates" "live" [],
  mkChapter "cap338_sct" "public_gates" "Cap. 338 / 338B" "Small Claims Tribunal HK$75,000 Jurisdiction & 4-Tier Filing Fees" "live" [],
  mkChapter "hkex_ch14_notifiable" "securities" "HKEX MB Ch. 14" "HKEX Chapter 14 Five-Ratio Size Tests (Notifiable Transactions)" "live" ["hk_hkex_ch14_eval", "hk_notifiable_tx_eval"],
  mkChapter "cap622_sch3_reporting_exemption" "accounting" "Cap. 622 Sch. 3 / SME-FRS" "Cap. 622 Schedule 3 Reporting Exemption (SME-FRS 2-of-3 Size Gates)" "live" ["hk_sme_frs_eval", "hk_cap622_sch3_eval"],
  mkChapter "cap112_salaries_joint_qdap" "tax" "Cap. 112 s.12B / 26O" "Shared HK$60,000 QDAP+TVC Cap & Married Joint Salaries Tax Election" "live" [],
  mkChapter "cap112_ufe_2026" "tax" "Cap. 112 ss.20AM–20AY" "2026 Unified Fund Exemption, HK$240M SAVR Fund-of-One & 100% SPE" "live" [],
  mkChapter "cap112_fund_transition_2026" "tax" "Cap. 112 (2026 Transition)" "YoA 2025/26 Fund & Carry Reform Transition, s.64 Objection & 2027/28 Substance" "live" [],
  mkChapter "mcp_progressive_router_audit" "agent_economics" "MCP Spec 2025-03-26" "Progressive Compact Router (?profile=compact), Regime Comparator & Draft Auditor" "live" [],
  mkChapter "demand_index" "agent_economics" "MIT Demand Index" "Zero-PII Hong Kong Agentic Statutory Demand Index (MIT)" "live" [],
  mkChapter "hkex_ch14a_connected" "securities" "HKEX MB Ch. 14A" "HKEX Chapter 14A Connected Transactions De Minimis & Partial-Exemption Gates" "live" ["hk_hkex_ch14a_eval", "hk_connected_tx_eval"],
  mkChapter "cap571n_sfc_frr" "securities" "Cap. 571N" "Cap. 571N SFC Financial Resources Rules (FRR) Paid-Up & Liquid-Capital Floors (Types 1, 4 & 9)" "live" ["hk_cap571n_frr_eval"],
  mkChapter "cap282_ec_caps" "employment" "Cap. 282" "Cap. 282 Employees' Compensation 17 Apr 2025 Ceilings, Multipliers & s.40 Insurance Cover" "live" ["hk_cap282_ec_eval"],
  mkChapter "cap622_consolidation_distributable" "accounting" "Cap. 622 Pt. 6 & s.379" "Cap. 622 Part 6 Distributable Profits (s.297 vs. s.298 Listed Haircut) & s.379(3) Consolidation Gates" "live" ["hk_distributable_profits_eval"],
  mkChapter "cap112_beps_hkmtt_2025" "accounting" "Cap. 112 Pt. 4AA" "Cap. 112 Part 4AA BEPS 2.0 Pillar Two HKMTT 15% Top-Up, CbCR Safe Harbours (16%→17%) & SBIE Ladder" "live" ["hk_beps_pillar2_eval"],
  mkChapter "corridor_beps_pillar2_qdmtt" "accounting" "Cap. 112 Pt. 4AA / SG MMT Act / UK F(No.2)A 2023 / IE TCA Pt. 4A" "OECD BEPS 2.0 Pillar Two QDMTT, IIR & UTPR Corridor (HK + SG + UK + IE)" "live" ["hk_beps_corridor_eval"],
  mkChapter "corridor_dta_wht_bo" "accounting" "Cap. 112 ss. 15H-21A / Mainland-HK CDTA / SAT PN [2018] No. 9 / SG ITA s. 13(8) & CN-SG DTA" "HK + Mainland + SG DTA Dividend/Royalty Withholding, Beneficial Ownership & FSIE Corridor" "live" ["hk_dta_withholding_corridor_eval"],
  mkChapter "cap380_pwif_exgratia" "employment" "Cap. 380" "Cap. 380 Protection of Wages on Insolvency Fund (PWIF) 21 Mar 2025 HK$200k+50% SP Cap & 4-Head Limits" "live" ["hk_cap380_pwif_eval"],
  mkChapter "hkma_mortgage_ltv_dsr" "public_gates" "HKMA / HKMC MIP" "HKMA 16 Oct 2024 Uniform 70% LTV / 50% DSR Gate & HKMC MIP 80%/90% High-LTV Notches" "live" ["hk_hkma_ltv_eval"],
  mkChapter "cap571d_pi_private_placement" "securities" "Cap. 571D / Cap. 32 Sch. 17" "Cap. 571D Professional Investor Portfolio Gates (HK$8M / HK$40M) & Cap. 32 Sch. 17 Private Placement Safe Harbours" "live" ["hk_professional_investor_eval"],
  mkChapter "corridor_pi_ai_regd" "securities" "Cap. 571D / SG SFA s.4A / US 17 CFR 230.506" "HK + SG + US Cross-Border Private Placement & Investor Qualification Corridor" "live" ["hk_cross_border_placement_eval"],
  mkChapter "new_cies_2026" "immigration" "New CIES" "New Capital Investment Entrant Scheme (New CIES) HK$30M Portfolio, Real-Estate Sub-Caps & 1 Mar 2026 FIHV Gates" "live" ["hk_cies_30m_eval"],
  mkChapter "cap91_legal_aid_means" "public_gates" "Cap. 91 / Cap. 91B" "Cap. 91 & Cap. 91B Legal Aid Financial Eligibility (4 Dec 2026 HK$461,370 OLAS / HK$2,306,830 SLAS & Age-60 Disregard)" "live" ["hk_olas_slas_eval"],
  mkChapter "cap117_stock_lease" "property" "Cap. 117 Sch. 1 Heads 1(2) & 2" "Cap. 117 Stock Transfer (0.1% Per Note + HK$5) & Lease Term-Tier Stamp Duty" "live" [],
  mkChapter "sfc_takeovers_r26" "securities" "SFC Takeovers Code r. 26.1" "SFC Takeovers Code Rule 26.1 Mandatory General Offer (30% Trigger & 2% 12-Month Creeper)" "live" ["hk_takeovers_code_eval", "hk_mandatory_offer_eval"],
  mkChapter "cap571_part_xv_doi" "securities" "Cap. 571 Pt. XV" "Cap. 571 Part XV Disclosure of Interests (5% Threshold, Whole-Pct Crossing & 1% Short Position)" "live" ["hk_disclosure_of_interests_eval", "hk_sfo_part15_eval"],
  mkChapter "cap112_rd_patent_box" "tax" "Cap. 112 Sch. 45 & Sch. 17FD" "Cap. 112 Sch. 45 R&D Super-Deduction (300% / 200%) & Sch. 17FD 5% Patent Box Nexus Regime" "live" ["hk_rd_deduction_eval", "hk_patent_box_eval"],
  mkChapter "cap57_sickness_maternity_paternity" "employment" "Cap. 57 Pts. III, IIIA & V" "Cap. 57 Sickness Allowance (4-Day Gate & 120d Cap), 14-Week Maternity HK$80k Cap & 5-Day Paternity Pay" "live" ["hk_sickness_allowance_eval", "hk_maternity_leave_eval", "hk_paternity_leave_eval"],
  mkChapter "cap619_competition_sme_gates" "corporate" "Cap. 619 Sch. 1 ss. 5–6" "Cap. 619 Competition Ordinance Conduct Rule Turnover Safe Harbours (HK$200M / HK$40M) & s.93 Penalty Cap" "live" ["hk_competition_sme_eval", "hk_cap619_conduct_eval"],
  mkChapter "cap344_bmo_procurement" "property" "Cap. 344" "Cap. 344 Building Management (13 Jul 2025) High-Value Tender, HK$30k/Flat Works & In-Person Quorum Gates" "live" ["hk_bmo_procurement_eval", "hk_cap344_oc_eval"],
  mkChapter "welfare_oala_wfa_cliff_2026" "public_gates" "SWD OALA / WFSFAA WFA" "SWD Old Age Living Allowance (1 Feb 2026 HK$4,345) & WFSFAA Working Family Allowance (2026/27) Benefit-Cliff Compositor" "unclaimed" ["hk_oala_wfa_eval", "hk_benefit_cliff_eval", "hk_working_family_allowance_eval"],
  mkChapter "cap57_eoy_deductions_wages" "employment" "Cap. 57 Pt. IIA & s. 32" "Cap. 57 Part IIA End-of-Year Payment (ss.11A–11F Probation/Pro-Rata Split) & s.32 Wage-Deduction Dual/50% Ceilings" "unclaimed" ["hk_cap57_eoy_deductions_eval", "hk_end_of_year_payment_eval", "hk_wage_deduction_s32_eval"],
  mkChapter "fdh_id407_statutory_package" "employment" "ID 407 / Cap. 57 / 608 / 485" "Foreign Domestic Helper (FDH) ID 407 Package (3 Oct 2026 HK$5,220 MAW, HK$1,236 Food Floor, SMW/MPF Exemptions & 10% Agency Cap)" "unclaimed" ["hk_fdh_contract_eval", "hk_foreign_domestic_helper_eval", "hk_id407_maw_eval"],
  mkChapter "cap73_intestacy_probate_gates" "public_gates" "Cap. 73 & Cap. 10" "Cap. 73 Intestates' Estates Distribution Waterfall (HK$500k / HK$1M Spouse Legacy) & Cap. 10 Small-Estate Gates (HK$50k / HK$150k)" "unclaimed" ["hk_intestacy_probate_eval", "hk_cap73_intestate_estate_eval", "hk_small_estate_probate_eval"],
  mkChapter "cap163_money_lenders_caps" "public_gates" "Cap. 163 & 2026 CR Conditions" "Cap. 163 Money Lenders Effective Interest Caps (30 Dec 2022 48% / 36% Reform), s.22 No-Compound Gate & 1 Aug 2026 Low-Income DSR Caps" "unclaimed" ["hk_money_lenders_eval", "hk_cap163_effective_rate_eval", "hk_loan_usury_cap_eval"],
  mkChapter "employment_tribunal_router" "employment" "Cap. 453, Cap. 25 & Cap. 347" "Employment Dispute Forum Router: Cap. 453 MECAB (<=10 Claimants / <=HK$15k / 12m Bar) vs Cap. 25 Labour Tribunal (6y Limit & ss.32I/32J Bars)" "unclaimed" ["hk_employment_tribunal_eval", "hk_labour_tribunal_mecab_eval", "hk_cap25_cap453_router_eval"],
  mkChapter "cap7_tenancy_cr109_forfeiture" "property" "Cap. 7 Pt. IV (ss. 117 & 119L)" "Cap. 7 Part IV Domestic Tenancy Form CR109 (s.119L 1-Month Free vs HK$310 Late Fee & Rent-Action Bar) & s.117(3) 15-Day Forfeiture Gate" "unclaimed" ["hk_tenancy_cr109_eval", "hk_cap7_forfeiture_eval", "hk_residential_lease_cr109_eval"],
  mkChapter "cap123_mbis_mwis_cap572" "property" "Cap. 123 Pt. IIA & Cap. 572" "Cap. 123 MBIS (30-Year) & MWIS (10-Year) Inspection Gates, <=3-Storey Domestic Exemption & Cap. 572 Pre-1987 Fire Safety Cutoff" "unclaimed" ["hk_building_safety_eval", "hk_mbis_mwis_inspection_eval", "hk_cap572_fire_safety_eval"],
  mkChapter "cap545_compulsory_sale" "property" "Cap. 545 & Cap. 545A" "Cap. 545 Compulsory Sale for Redevelopment (6 Dec 2024 65%–90% Thresholds & 7 Designated Areas)" "unclaimed" ["hk_compulsory_sale_eval", "hk_cap545_compulsory_sale_eval", "hk_redevelopment_threshold_eval"],
  mkChapter "cap237_240_375_traffic_penalties" "public_gates" "Cap. 237, Cap. 240, Cap. 375 & Cap. 374B" "Cap. 237 (+25%) & Cap. 240 (+50%) 1 Jan 2026 Traffic Fixed Penalties, Cap. 375 15-Point DOP & P-Plate Gates" "unclaimed" ["hk_traffic_penalty_eval", "hk_fixed_penalty_dop_eval", "hk_pplate_disqualification_eval"],
  mkChapter "cap486_pdpo_compliance" "corporate" "Cap. 486 ss. 19, 28, Pt. 6A & s. 66M" "Cap. 486 PDPO 40-Day Data Access Request Gate, Part 6A Direct Marketing Tiers & s.66M Doxxing Cessation" "unclaimed" ["hk_pdpo_compliance_eval", "hk_cap486_dar_doxxing_eval", "hk_privacy_direct_marketing_eval"],
  mkChapter "cap192_maintenance_enforcement" "public_gates" "Cap. 192 ss. 28AA–28AB & Cap. 192A" "Cap. 192 Maintenance Arrears Piecewise Judgment Interest (s.28AA), 100% Surcharge Cap & AIO Wage Priority" "unclaimed" ["hk_maintenance_arrears_eval", "hk_cap192_maintenance_eval", "hk_attachment_of_income_eval"],
  mkChapter "cap330_frt_ev" "tax" "Cap. 330 & 2026 EV Transitional Gate" "Cap. 330 Motor Vehicle First Registration Tax Brackets & 1 Apr 2026 Electric Private Car Concession Expiry" "unclaimed" ["hk_vehicle_frt_eval", "hk_ev_one_for_one_frt_eval", "hk_cap330_first_registration_tax_eval"],
  mkChapter "cap109_dutiable_commodities" "tax" "Cap. 109 Sch. 1" "Cap. 109 Dutiable Commodities: 16 Oct 2024 Two-Tier >30% Liquor Duty (>1L Normalization), Tobacco & Passenger Gates" "unclaimed" ["hk_customs_duty_eval", "hk_cap109_liquor_tobacco_duty_eval", "hk_duty_free_allowance_eval"],
  mkChapter "cap6_cap32_insolvency" "accounting" "Cap. 6 & Cap. 32 Pt. V" "Cap. 6 Bankruptcy & Cap. 32 Winding-Up: HK$10k 21-Day Statutory Demand, 4y/5y/8y Discharge & Clawback Windows" "unclaimed" ["hk_insolvency_gates_eval", "hk_bankruptcy_winding_up_eval", "hk_statutory_demand_eval"],
  mkChapter "cap112_special_regimes" "tax" "Cap. 112 ss. 14C–14RH" "Cap. 112 Special Corporate Regimes: QCTC 8.25%, 2024 Aircraft Leasing Reform & Dec 2026 Ship Leasing (0% / 8.25% / 15%)" "unclaimed" ["hk_corporate_concession_eval", "hk_aircraft_ship_leasing_tax_eval", "hk_qctc_treasury_tax_eval"],
  mkChapter "cap656_stablecoin_frs" "securities" "Cap. 656" "Stablecoins Ordinance (Cap. 656, 1 Aug 2025) HKMA FRS Capital (HK$25M), 100% Frozen-Inclusive Reserve & Retail Gates" "unclaimed" ["hk_stablecoin_frs_eval", "hk_cap656_stablecoin_eval", "hk_hkma_stablecoin_issuer_eval"],
  mkChapter "cap485_mpf_default_withdrawal" "employment" "Cap. 485 ss. 15, 18 & 43B" "Cap. 485 MPF 10th-Day Saturday/Holiday Rollover, s.18 5% Default Surcharge, Penalty Tiers & 6 Early-Withdrawal Gates" "unclaimed" ["hk_mpf_default_eval", "hk_cap485_surcharge_withdrawal_eval", "hk_mpf_early_withdrawal_eval"],
  mkChapter "cap41_ia_levy_cobp" "public_gates" "Cap. 41 & HKMA CoBP s. 32.3" "Cap. 41 Insurance Authority Policyholders' Levy Caps (HK$100 / HK$5,000, >12m Pro-Rata) & CoBP s.32.3 HK$500 Card Cap" "unclaimed" ["hk_ia_levy_card_cap_eval", "hk_insurance_levy_eval", "hk_card_unauthorized_loss_eval"],
  mkChapter "cap622_part5_share_capital" "corporate" "Cap. 622 Pt. 5" "Cap. 622 Part 5 Court-Free Capital Reduction & Buy-Back Out of Capital (15d SR & 5–7w Window) & s.283 5% Financial Assistance" "unclaimed" ["hk_share_capital_part5_eval", "hk_cap622_capital_reduction_eval", "hk_financial_assistance_s283_eval"],
  mkChapter "immd_specified_scheme_fees_2025" "immigration" "Cap. 115A Sch. 2" "Cap. 115A Specified Talent & Capital Scheme Two-Tier Visa Fees (26 Feb 2025 HK$600 App + HK$600 / HK$1,300 180-Day Cliff)" "unclaimed" ["hk_immd_scheme_fees_eval", "hk_visa_fee_2025_eval", "hk_talent_visa_fee_eval"],
  mkChapter "hkex_public_float_2026" "securities" "HKEX MB Rules 8.08 & 13.32B\u201313.32G / GEM 17.37B\u201317.37G" "HKEX 1 Jan 2026 Ongoing Public Fl\x6fat Gates (HK$1B + 10% Alternative Threshold, A+H 5% Limb & 18m/12m Cure Clocks)" "unclaimed" ["hk_hkex_public_float_eval", "hk_listing_public_float_eval", "hk_public_float_shortfall_eval"],
  mkChapter "hkpc_bud_grant_sunset_gates" "corporate" "TID / HKPC BUD Fund & ITC TVP Sunset" "HKPC BUD Fund (14 Mar 2025 1:3 Matching, 15 Jun 2026 HK$150k Easy BUD & 1 Jul 2026 EMF Merger) & TVP Sunset Gates" "unclaimed" ["hk_sme_grant_bud_eval", "hk_bud_fund_easy_bud_eval", "hk_tvp_emf_grant_eval"],
  mkChapter "cap652_cispo_payment_security" "property" "Cap. 652" "Cap. 652 Construction Industry Security of Payment Ordinance (28 Aug 2025 HK$5M/HK$500k Cascade, Void Pay-When-Paid & Adjudication Clocks)" "unclaimed" ["hk_cap652_cispo_eval", "hk_construction_security_of_payment_eval", "hk_cispo_adjudication_eval"],
  mkChapter "cap615_amlo_cdd_gates" "public_gates" "Cap. 615 Sch. 2 & Pt. 5B" "Cap. 615 AMLO Schedule 2 CDD, Strict >25% UBO, Transfer Information, PEP/Digital-ID Cutoffs & Part 5B VA Gates" "live" ["hk_amlo_cdd_eval"],
  mkChapter "corridor_hk_us_aml" "securities" "Cap. 615 / 537 / 575 / US 31 CFR 1010.230 & 501.601" "HK + US Banking AML & Sanctions Corridor (Cap. 615 vs FinCEN UBO, Foreign CTA BOI, OFAC 10y Retention & 50% Rule)" "live" ["hk_us_aml_corridor_eval"]
]

/-! ## JSON Serialization & CLI Entry Points -/

private def encodeRankedLiveToolJson (item : RankedLiveTool) : String :=
  jObj [
    ("tool", jStr item.tool),
    ("calls", jNat item.calls),
    ("share_bps", jNat item.shareBps)
  ]

private def encodeUnknownSlugCountJson (item : UnknownSlugCount) : String :=
  jObj [
    ("slug", jStr item.slug),
    ("count", jNat item.count)
  ]

private def encodeRankedChapterJson (item : RankedRoadmapChapter) : String :=
  jObj [
    ("chapter_id", jStr item.chapterId),
    ("pillar", jStr item.pillar),
    ("cap", jStr item.cap),
    ("title_en", jStr item.titleEn),
    ("status", jStr item.status),
    ("candidate_slugs", jArr (item.candidateSlugs.map jStr)),
    ("observed_unfulfilled_calls", jNat item.observedUnfulfilledCalls)
  ]

/-- Deterministic JSON serializer for `DemandIndexSnapshot` matching `server/rules/demand_index.py`. -/
def encodeDemandIndexSnapshotJson (snap : DemandIndexSnapshot) : String :=
  let liveWindowJson := jObj [
    ("window_scope", jStr snap.windowScope),
    ("total_calls", jNat snap.totalCalls),
    ("stale_weight_warnings_fired", jNat snap.staleWeightWarningsFired),
    ("stale_trap_rate_bps", jNat snap.staleTrapRateBps),
    ("top_live_tools", jArr (snap.topLiveTools.map encodeRankedLiveToolJson)),
    ("unmapped_unknown_calls", jNat snap.unmappedUnknownCalls),
    ("unmapped_unknown_slugs", jArr (snap.unmappedUnknownSlugs.map encodeUnknownSlugCountJson))
  ]
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr snap.ruleId),
    ("regime_applied", jStr snap.regimeApplied),
    ("verification_tier", jStr snap.verificationTier),
    ("lean_theorems", jArr (demandIndexLeanTheorems.map jStr)),
    ("dataset_name", jStr snap.datasetName),
    ("schema_version", jStr snap.schemaVersion),
    ("license", jStr snap.license),
    ("pii_policy", jStr snap.piiPolicy),
    ("scope_note", jStr snap.scopeNote),
    ("live_window", liveWindowJson),
    ("roadmap_demand_ranking", jArr (snap.roadmapDemandRanking.map encodeRankedChapterJson)),
    ("fact_provenance", jArr [])
  ]

private def parseNatStrict (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseBoolStrict (label s : String) : Except String Bool :=
  match s.trimAscii.toString with
  | "0" | "false" => .ok false
  | "1" | "true" => .ok true
  | _ => .error s!"Invalid boolean flag for {label}: {s} (expected '0', '1', 'false', or 'true')."

private def parseSlugCountsCsv (label csv : String) : Except String (List (String × Nat)) :=
  let trimmed := csv.trimAscii.toString
  if trimmed == "" || trimmed == "none" || trimmed == "-" then
    .ok []
  else
    let tokens := trimmed.splitOn ","
    tokens.foldlM
      (fun acc rawTok => do
        let tok := rawTok.trimAscii.toString
        if tok == "" then
          .error s!"Empty entry in {label} CSV: {csv}"
        else
          match tok.splitOn ":" with
          | [rawKey, rawCnt] =>
            let key := rawKey.trimAscii.toString
            if key == "" then
              .error s!"Empty slug key in {label} entry: {tok}"
            else do
              let cnt ← parseNatStrict label rawCnt
              .ok (addKeyCount acc key cnt)
          | _ => .error s!"Malformed slug:count entry in {label}: {tok}")
      []

private def parseSlugListField (raw : String) (chapterId : String) : List String :=
  let t := raw.trimAscii.toString
  if t == "" || t == "none" || t == "-" then
    []
  else if t == "fallback" then
    fallbackCandidateSlugsByChapter chapterId
  else
    (t.splitOn ",").filterMap (fun item =>
      let s := item.trimAscii.toString
      if s == "" then none else some s)

private def parseChaptersSpec (spec : String) : Except String (List RoadmapChapterSpec) :=
  let trimmed := spec.trimAscii.toString
  if trimmed == "default" then
    .ok defaultRoadmapCatalog
  else if trimmed == "" || trimmed == "none" || trimmed == "-" then
    .ok []
  else
    let rawRecords :=
      if spec.contains '\n' then
        spec.splitOn "\n"
      else
        spec.splitOn ";"
    let nonEmptyRecords :=
      rawRecords.filter (fun r => r.trimAscii.toString != "")
    nonEmptyRecords.mapM (fun recStr =>
      let recTrim := recStr.trimAscii.toString
      match recTrim.splitOn "|" with
      | [cidRaw, pillarRaw, capRaw, titleRaw, statusRaw, slugsRaw] =>
        let cid := cidRaw.trimAscii.toString
        if cid == "" then
          .error s!"Empty chapter_id in chaptersSpec record: {recTrim}"
        else
          let statusVal :=
            let st := statusRaw.trimAscii.toString
            if st == "" then "unclaimed" else st
          .ok {
            chapterId := cid
            pillar := pillarRaw.trimAscii.toString
            cap := capRaw.trimAscii.toString
            titleEn := titleRaw.trimAscii.toString
            status := statusVal
            candidateSlugs := parseSlugListField slugsRaw cid
          }
      | _ =>
        .error s!"Malformed chapter record in chaptersSpec (expected 6 '|'-separated fields): {recTrim}")

/--
  Full-fidelity 9-argument CLI evaluator for `hk_rules_demand_index`.
  Supports `"default"` or dynamic `chapter_id|pillar|cap|title_en|status|slug1,slug2,...` catalogs
  and either an explicit integer or `"auto"` for `unmappedCallsStr`.
-/
def evalDemandIndexFullCli
    (pillarStr topNStr includeLiveStr totalCallsStr staleFiredStr unmappedCallsStr liveCountsCsv unknownCountsCsv chaptersSpec : String) :
    Except String String := do
  let pillar ←
    match parsePillarFilter pillarStr with
    | some p => .ok p
    | none => .error s!"Unsupported pillar filter: {pillarStr}"
  let topN ← parseNatStrict "top_n" topNStr
  if topN < 1 || topN > 25 then
    .error s!"top_n out of range [1, 25]: {topN}"
  else do
    let includeLive ← parseBoolStrict "include_live" includeLiveStr
    let totalCalls ← parseNatStrict "total_calls" totalCallsStr
    let staleFired ← parseNatStrict "stale_weight_warnings_fired" staleFiredStr
    let liveCounts ← parseSlugCountsCsv "live_counts" liveCountsCsv
    let unknownCounts ← parseSlugCountsCsv "unknown_counts" unknownCountsCsv
    let rawCatalog ← parseChaptersSpec chaptersSpec
    let sanitizedCatalog := rawCatalog.map (sanitizeChapterKnownTools defaultKnownToolNames)
    let unmappedCalls ←
      if unmappedCallsStr.trimAscii.toString == "auto" then
        .ok (sumUnknownEntries (unmappedUnknownEntries sanitizedCatalog unknownCounts))
      else
        parseNatStrict "unmapped_unknown_calls" unmappedCallsStr
    let win : AggregatedTelemetryWindow := {
      totalCalls := totalCalls
      staleWeightWarningsFired := staleFired
      liveCounts := liveCounts
      unknownCounts := unknownCounts
      unmappedUnknownCalls := unmappedCalls
    }
    let snap := buildDemandIndexSnapshot pillar topN includeLive defaultKnownToolNames sanitizedCatalog win
    .ok (encodeDemandIndexSnapshotJson snap)

/--
  Compact 6-argument CLI evaluator (`include_live = false`, `chaptersSpec = "default"`,
  and automatic `unmapped_unknown_calls` calculation from `unknownCountsCsv`).
-/
def evalDemandIndexCli
    (pillarStr topNStr totalCallsStr staleFiredStr liveCountsCsv unknownCountsCsv : String) :
    Except String String :=
  evalDemandIndexFullCli pillarStr topNStr "0" totalCallsStr staleFiredStr "auto"
    liveCountsCsv unknownCountsCsv "default"

end HKRules.Rules.AgentEconomics.DemandIndex
