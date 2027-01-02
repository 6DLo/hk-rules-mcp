/-
  HKRules.Rules.ImmD.EligibleUniversities
  Issue #77 (`immd_unis`): Pure Lean 4.36.0 formalization of the Hong Kong Immigration
  Department (ImmD) TTPS & QMAS Aggregate Lists (203 active from 2027-01-01, 4 delisted on 2026-01-01, 6 on 2027-01-01),
  Unicode NFKD/diacritic/casefold/alias normalization, honorary & continuing-education / branch-arm
  disqualification precedence, and TTPS / QMAS visa eligibility integration.
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.ImmD.TalentVisas

namespace HKRules.Rules.ImmD.EligibleUniversities

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.ImmD.TalentVisas

/-! ## Catalog Data Structures & Official 2027 Snapshot -/

/-- Active institution entry on the ImmD TTPS / QMAS Aggregate Lists (`203` total). -/
structure InstitutionEntry where
  nameEn : String
  nameZh : Option String := none
  countryOrTerritoryEn : String
  ttpsBachelorEligible : Bool
  qmasPostgradEligible : Bool
  /-- Date the institution joined the lists; `none` if it was already on the 2025 lists. -/
  addedEffectiveDate : Option YMD

/-- Historical institution removed from the ImmD Aggregate Lists (`4` on 2026-01-01, `6` on 2027-01-01). -/
structure DelistedInstitutionEntry where
  nameEn : String
  countryOrTerritoryEn : String
  delistedEffectiveDate : YMD
  wasTtpsBachelorEligible : Bool
  wasQmasPostgradEligible : Bool

/-- Default application date (`2027-01-01`, first day of the latest pinned lists) matching `resolve_immd_university` in `hk_rules_mcp/engine.py`. -/
def immdDefaultApplicationDate : YMD := ⟨2027, 1, 1⟩

private def activeChunk1 : List InstitutionEntry := [
  ⟨"Universidad de Buenos Aires (UBA)", none, "Argentina", true, true, none⟩,
  ⟨"University of Melbourne", none, "Australia", true, true, none⟩,
  ⟨"University of Sydney", none, "Australia", true, true, none⟩,
  ⟨"The University of Queensland", none, "Australia", true, true, none⟩,
  ⟨"Monash University", none, "Australia", true, true, none⟩,
  ⟨"Australian National University", none, "Australia", true, true, none⟩,
  ⟨"University of New South Wales", none, "Australia", true, true, none⟩,
  ⟨"The University of Western Australia", none, "Australia", true, true, none⟩,
  ⟨"University of Adelaide", none, "Australia", true, true, none⟩,
  ⟨"University of Technology Sydney", none, "Australia", true, true, none⟩,
  ⟨"Adelaide University", none, "Australia", true, true, some ⟨2026, 1, 1⟩⟩,
  ⟨"University of Vienna", none, "Austria", true, true, some ⟨2026, 1, 1⟩⟩,
  ⟨"KU Leuven", none, "Belgium", true, true, none⟩,
  ⟨"Ghent University", none, "Belgium", true, true, none⟩,
  ⟨"University of São Paulo", none, "Brazil", true, true, none⟩,
  ⟨"University of Toronto", none, "Canada", true, true, none⟩,
  ⟨"University of British Columbia", none, "Canada", true, true, none⟩,
  ⟨"McGill University", none, "Canada", true, true, none⟩,
  ⟨"McMaster University", none, "Canada", true, true, none⟩,
  ⟨"University of Alberta", none, "Canada", true, true, none⟩,
  ⟨"Pontificia Universidad Católica de Chile", none, "Chile", true, true, none⟩,
  ⟨"Tsinghua University", some "清華大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Peking University", some "北京大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Fudan University", some "復旦大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Zhejiang University", some "浙江大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Shanghai Jiao Tong University", some "上海交通大學", "Chinese Mainland", true, true, none⟩,
  ⟨"University of Science and Technology of China", some "中國科學技術大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Sun Yat-sen University", some "中山大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Nanjing University", some "南京大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Huazhong University of Science and Technology", some "華中科技大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Wuhan University", some "武漢大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Xi'an Jiaotong University", some "西安交通大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Harbin Institute of Technology", some "哈爾濱工業大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Central South University", some "中南大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Sichuan University", some "四川大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Beihang University", some "北京航空航天大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Southeast University", some "東南大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Beijing Institute of Technology", some "北京理工大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Tongji University", some "同濟大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Renmin University of China", some "中國人民大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Beijing Normal University", some "北京師範大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Nankai University", some "南開大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Tianjin University", some "天津大學", "Chinese Mainland", true, true, none⟩,
  ⟨"China Europe International Business School (CEIBS)", some "中歐國際工商學院", "Chinese Mainland", false, true, none⟩,
  ⟨"University of Chinese Academy of Sciences", some "中國科學院大學", "Chinese Mainland", true, true, none⟩,
  ⟨"Xiamen University", some "廈門大學", "Chinese Mainland", true, true, some ⟨2027, 1, 1⟩⟩,
  ⟨"University of Copenhagen", none, "Denmark", true, true, none⟩,
  ⟨"Aarhus University", none, "Denmark", true, true, none⟩,
  ⟨"University of Helsinki", none, "Finland", true, true, none⟩,
  ⟨"Sorbonne University", none, "France", true, true, none⟩,
  ⟨"Université Paris Cité (formerly Université de Paris)", none, "France", true, true, none⟩
]

private def activeChunk2 : List InstitutionEntry := [
  ⟨"Université Paris-Saclay", none, "France", true, true, none⟩,
  ⟨"Université PSL", none, "France", true, true, none⟩,
  ⟨"Institut Polytechnique de Paris", none, "France", true, true, none⟩,
  ⟨"INSEAD", none, "France", false, true, none⟩,
  ⟨"HEC Paris", none, "France", false, true, none⟩,
  ⟨"Ludwig-Maximilians-Universität München", none, "Germany", true, true, none⟩,
  ⟨"Heidelberg University", none, "Germany", true, true, none⟩,
  ⟨"Technical University of Munich", none, "Germany", true, true, none⟩,
  ⟨"Humboldt-Universität zu Berlin", none, "Germany", true, true, none⟩,
  ⟨"Freie Universität Berlin", none, "Germany", true, true, none⟩,
  ⟨"RWTH Aachen University", none, "Germany", true, true, none⟩,
  ⟨"University of Tübingen", none, "Germany", true, true, none⟩,
  ⟨"Charité - Universitätsmedizin Berlin", none, "Germany", true, true, none⟩,
  ⟨"University of Bonn", none, "Germany", true, true, none⟩,
  ⟨"Karlsruhe Institute of Technology (KIT)", none, "Germany", true, true, some ⟨2026, 1, 1⟩⟩,
  ⟨"University of Hong Kong", some "香港大學", "Hong Kong SAR", true, true, none⟩,
  ⟨"Chinese University of Hong Kong", some "香港中文大學", "Hong Kong SAR", true, true, none⟩,
  ⟨"The Hong Kong University of Science and Technology", some "香港科技大學", "Hong Kong SAR", true, true, none⟩,
  ⟨"City University of Hong Kong", some "香港城市大學", "Hong Kong SAR", true, true, none⟩,
  ⟨"Hong Kong Polytechnic University", some "香港理工大學", "Hong Kong SAR", true, true, none⟩,
  ⟨"Trinity College Dublin, The University of Dublin", none, "Ireland", true, true, none⟩,
  ⟨"University College Dublin", none, "Ireland", true, true, some ⟨2027, 1, 1⟩⟩,
  ⟨"Weizmann Institute of Science", none, "Israel", true, true, none⟩,
  ⟨"Technion-Israel Institute of Technology", none, "Israel", true, true, none⟩,
  ⟨"The Hebrew University of Jerusalem", none, "Israel", true, true, none⟩,
  ⟨"SDA Bocconi School of Management", none, "Italy", false, true, none⟩,
  ⟨"Politecnico di Milano", none, "Italy", true, true, some ⟨2026, 1, 1⟩⟩,
  ⟨"The University of Tokyo", none, "Japan", true, true, none⟩,
  ⟨"Kyoto University", none, "Japan", true, true, none⟩,
  ⟨"Tokyo Institute of Technology (Tokyo Tech)", none, "Japan", true, true, none⟩,
  ⟨"Osaka University", none, "Japan", true, true, none⟩,
  ⟨"Tohoku University", none, "Japan", true, true, none⟩,
  ⟨"Universiti Malaya (UM)", none, "Malaysia", true, true, none⟩,
  ⟨"Universidad Nacional Autónoma de México (UNAM)", none, "Mexico", true, true, none⟩,
  ⟨"University of Amsterdam", none, "Netherlands", true, true, none⟩,
  ⟨"Utrecht University", none, "Netherlands", true, true, none⟩,
  ⟨"Erasmus University Rotterdam", none, "Netherlands", true, true, none⟩,
  ⟨"Wageningen University & Research", none, "Netherlands", true, true, none⟩,
  ⟨"Vrije Universiteit Amsterdam", none, "Netherlands", true, true, none⟩,
  ⟨"Leiden University", none, "Netherlands", true, true, none⟩,
  ⟨"University of Groningen", none, "Netherlands", true, true, none⟩,
  ⟨"Delft University of Technology", none, "Netherlands", true, true, none⟩,
  ⟨"The University of Auckland", none, "New Zealand", true, true, none⟩,
  ⟨"University of Oslo", none, "Norway", true, true, none⟩,
  ⟨"Lomonosov Moscow State University", none, "Russia", true, true, none⟩,
  ⟨"King Abdulaziz University", none, "Saudi Arabia", true, true, none⟩,
  ⟨"King Abdullah University of Science and Technology", none, "Saudi Arabia", true, true, none⟩,
  ⟨"King Saud University", none, "Saudi Arabia", true, true, none⟩,
  ⟨"King Fahd University of Petroleum & Minerals", none, "Saudi Arabia", true, true, some ⟨2026, 1, 1⟩⟩,
  ⟨"National University of Singapore", none, "Singapore", true, true, none⟩,
  ⟨"Nanyang Technological University, Singapore", none, "Singapore", true, true, none⟩
]

private def activeChunk3 : List InstitutionEntry := [
  ⟨"Seoul National University", none, "South Korea", true, true, none⟩,
  ⟨"Korea Advanced Institute of Science and Technology (KAIST)", none, "South Korea", true, true, none⟩,
  ⟨"Korea University", none, "South Korea", true, true, none⟩,
  ⟨"Yonsei University", none, "South Korea", true, true, none⟩,
  ⟨"Pohang University of Science And Technology (POSTECH)", none, "South Korea", true, true, none⟩,
  ⟨"Sungkyunkwan University (SKKU)", none, "South Korea", true, true, none⟩,
  ⟨"University of Barcelona", none, "Spain", true, true, none⟩,
  ⟨"IESE Business School", none, "Spain", false, true, none⟩,
  ⟨"Karolinska Institute", none, "Sweden", true, true, none⟩,
  ⟨"Lund University", none, "Sweden", true, true, none⟩,
  ⟨"KTH Royal Institute of Technology", none, "Sweden", true, true, none⟩,
  ⟨"Uppsala University", none, "Sweden", true, true, none⟩,
  ⟨"Stockholm University", none, "Sweden", true, true, none⟩,
  ⟨"ETH Zurich - Swiss Federal Institute of Technology", none, "Switzerland", true, true, none⟩,
  ⟨"École Polytechnique Fédérale de Lausanne", none, "Switzerland", true, true, none⟩,
  ⟨"University of Zurich", none, "Switzerland", true, true, none⟩,
  ⟨"University of Geneva", none, "Switzerland", true, true, none⟩,
  ⟨"University of Basel", none, "Switzerland", true, true, none⟩,
  ⟨"University of Bern", none, "Switzerland", true, true, none⟩,
  ⟨"EHL Hospitality Business School", none, "Switzerland", true, true, none⟩,
  ⟨"Swiss Hotel Management School", none, "Switzerland", true, true, none⟩,
  ⟨"Les Roches Global Hospitality Management Education", none, "Switzerland", true, true, none⟩,
  ⟨"Glion Institute of Higher Education", none, "Switzerland", true, true, none⟩,
  ⟨"Cesar Ritz Colleges Switzerland", none, "Switzerland", true, true, none⟩,
  ⟨"National Taiwan University (NTU)", some "國立台灣大學", "Taiwan", true, true, none⟩,
  ⟨"University of Oxford", none, "U.K.", true, true, none⟩,
  ⟨"University of Cambridge", none, "U.K.", true, true, none⟩,
  ⟨"Imperial College London", none, "U.K.", true, true, none⟩,
  ⟨"University College London", none, "U.K.", true, true, none⟩,
  ⟨"University of Edinburgh", none, "U.K.", true, true, none⟩,
  ⟨"King’s College London", none, "U.K.", true, true, none⟩,
  ⟨"University of Manchester", none, "U.K.", true, true, none⟩,
  ⟨"University of Bristol", none, "U.K.", true, true, none⟩,
  ⟨"University of Southampton", none, "U.K.", true, true, none⟩,
  ⟨"University of Glasgow", none, "U.K.", true, true, none⟩,
  ⟨"University of Birmingham", none, "U.K.", true, true, none⟩,
  ⟨"London School of Economics and Political Science", none, "U.K.", true, true, none⟩,
  ⟨"University of Warwick", none, "U.K.", true, true, none⟩,
  ⟨"Durham University", none, "U.K.", true, true, none⟩,
  ⟨"University of St Andrews", none, "U.K.", true, true, none⟩,
  ⟨"University of Leeds", none, "U.K.", true, true, none⟩,
  ⟨"The University of Sheffield", none, "U.K.", true, true, none⟩,
  ⟨"University of Nottingham", none, "U.K.", true, true, none⟩,
  ⟨"Queen Mary University of London", none, "U.K.", true, true, none⟩,
  ⟨"Royal College of Art", none, "U.K.", true, true, none⟩,
  ⟨"University of the Arts London", none, "U.K.", true, true, none⟩,
  ⟨"London Business School", none, "U.K.", false, true, none⟩,
  ⟨"Harvard University", none, "U.S.A.", true, true, none⟩,
  ⟨"Massachusetts Institute of Technology", none, "U.S.A.", true, true, none⟩,
  ⟨"Stanford University", none, "U.S.A.", true, true, none⟩,
  ⟨"University of California, Berkeley", none, "U.S.A.", true, true, none⟩
]

private def activeChunk4 : List InstitutionEntry := [
  ⟨"California Institute of Technology", none, "U.S.A.", true, true, none⟩,
  ⟨"Columbia University", none, "U.S.A.", true, true, none⟩,
  ⟨"Princeton University", none, "U.S.A.", true, true, none⟩,
  ⟨"University of Washington", none, "U.S.A.", true, true, none⟩,
  ⟨"Yale University", none, "U.S.A.", true, true, none⟩,
  ⟨"Johns Hopkins University", none, "U.S.A.", true, true, none⟩,
  ⟨"University of California, Los Angeles", none, "U.S.A.", true, true, none⟩,
  ⟨"The University of Chicago", none, "U.S.A.", true, true, none⟩,
  ⟨"University of California, San Francisco", none, "U.S.A.", true, true, none⟩,
  ⟨"University of Pennsylvania", none, "U.S.A.", true, true, none⟩,
  ⟨"University of California, San Diego", none, "U.S.A.", true, true, none⟩,
  ⟨"University of Michigan-Ann Arbor", none, "U.S.A.", true, true, none⟩,
  ⟨"Duke University", none, "U.S.A.", true, true, none⟩,
  ⟨"Cornell University", none, "U.S.A.", true, true, none⟩,
  ⟨"Northwestern University", none, "U.S.A.", true, true, none⟩,
  ⟨"New York University", none, "U.S.A.", true, true, none⟩,
  ⟨"Washington University in St. Louis", none, "U.S.A.", true, true, none⟩,
  ⟨"University of North Carolina--Chapel Hill", none, "U.S.A.", true, true, none⟩,
  ⟨"University of Wisconsin-Madison", none, "U.S.A.", true, true, none⟩,
  ⟨"University of Texas at Austin", none, "U.S.A.", true, true, none⟩,
  ⟨"University of California, Santa Barbara", none, "U.S.A.", true, true, none⟩,
  ⟨"University of Pittsburgh", none, "U.S.A.", true, true, none⟩,
  ⟨"University of Colorado--Boulder", none, "U.S.A.", true, true, none⟩,
  ⟨"Ohio State University--Columbus", none, "U.S.A.", true, true, none⟩,
  ⟨"Boston University", none, "U.S.A.", true, true, none⟩,
  ⟨"University of Maryland, College Park", none, "U.S.A.", true, true, none⟩,
  ⟨"University of Illinois at Urbana-Champaign", none, "U.S.A.", true, true, none⟩,
  ⟨"University of California, Davis", none, "U.S.A.", true, true, none⟩,
  ⟨"University of Southern California", none, "U.S.A.", true, true, none⟩,
  ⟨"Rockefeller University", none, "U.S.A.", true, true, none⟩,
  ⟨"Georgia Institute of Technology", none, "U.S.A.", true, true, none⟩,
  ⟨"Pennsylvania State University", none, "U.S.A.", true, true, none⟩,
  ⟨"Emory University", none, "U.S.A.", true, true, none⟩,
  ⟨"Vanderbilt University", none, "U.S.A.", true, true, none⟩,
  ⟨"Icahn School of Medicine at Mount Sinai", none, "U.S.A.", true, true, none⟩,
  ⟨"Carnegie Mellon University", none, "U.S.A.", true, true, none⟩,
  ⟨"University of Arizona", none, "U.S.A.", true, true, none⟩,
  ⟨"Michigan State University", none, "U.S.A.", true, true, none⟩,
  ⟨"Brown University", none, "U.S.A.", true, true, none⟩,
  ⟨"University of California, Irvine", none, "U.S.A.", true, true, none⟩,
  ⟨"University of Minnesota--Twin Cities", none, "U.S.A.", true, true, none⟩,
  ⟨"University of Florida", none, "U.S.A.", true, true, none⟩,
  ⟨"Rice University", none, "U.S.A.", true, true, none⟩,
  ⟨"Purdue University - West Lafayette", none, "U.S.A.", true, true, none⟩,
  ⟨"The University of Texas Southwestern Medical Center at Dallas", none, "U.S.A.", true, true, none⟩,
  ⟨"The University of Texas M. D. Anderson Cancer Center", none, "U.S.A.", true, true, none⟩,
  ⟨"Parsons School of Design, the New School", none, "U.S.A.", true, true, none⟩,
  ⟨"Rhode Island School of Design", none, "U.S.A.", true, true, none⟩,
  ⟨"University of Massachusetts", none, "U.S.A.", true, true, none⟩,
  ⟨"Pratt Institute", none, "U.S.A.", true, true, some ⟨2027, 1, 1⟩⟩
]

/-- Embedded catalog of all `203` active ImmD Aggregate List institutions (`197` TTPS + `6` QMAS-only). -/
def activeInstitutions : List InstitutionEntry :=
  activeChunk1 ++ activeChunk2 ++ activeChunk3 ++ activeChunk4

private def delistedInst0 : DelistedInstitutionEntry := ⟨"Ecole Polytechnique", "France", ⟨2026, 1, 1⟩, true, true⟩
private def delistedInst1 : DelistedInstitutionEntry := ⟨"Université Grenoble Alpes", "France", ⟨2026, 1, 1⟩, true, true⟩
private def delistedInst2 : DelistedInstitutionEntry := ⟨"Universite Sorbonne Paris Cite-USPC", "France", ⟨2026, 1, 1⟩, true, true⟩
private def delistedInst3 : DelistedInstitutionEntry := ⟨"University of Freiburg", "Germany", ⟨2026, 1, 1⟩, true, true⟩
private def delistedInst4 : DelistedInstitutionEntry := ⟨"University of Montreal", "Canada", ⟨2027, 1, 1⟩, true, true⟩
private def delistedInst5 : DelistedInstitutionEntry := ⟨"Technical University of Denmark", "Denmark", ⟨2027, 1, 1⟩, true, true⟩
private def delistedInst6 : DelistedInstitutionEntry := ⟨"Nagoya University", "Japan", ⟨2027, 1, 1⟩, true, true⟩
private def delistedInst7 : DelistedInstitutionEntry := ⟨"Hotelschool The Hague", "Netherlands", ⟨2027, 1, 1⟩, true, true⟩
private def delistedInst8 : DelistedInstitutionEntry := ⟨"University of California, Santa Cruz", "U.S.A.", ⟨2027, 1, 1⟩, true, true⟩
private def delistedInst9 : DelistedInstitutionEntry := ⟨"Dartmouth College", "U.S.A.", ⟨2027, 1, 1⟩, true, true⟩

/-- Embedded catalog of the `10` institutions delisted from the ImmD Aggregate List since `2026-01-01`. -/
def delistedInstitutions : List DelistedInstitutionEntry :=
  [delistedInst0, delistedInst1, delistedInst2, delistedInst3, delistedInst4,
   delistedInst5, delistedInst6, delistedInst7, delistedInst8, delistedInst9]

/-- Canonical English & Simplified/Traditional Chinese aliases matching `IMMD_CANONICAL_ALIASES`. -/
def canonicalAliases : List (String × String) := [
  ("hku", "University of Hong Kong"),
  ("cuhk", "Chinese University of Hong Kong"),
  ("hkust", "The Hong Kong University of Science and Technology"),
  ("polyu", "Hong Kong Polytechnic University"),
  ("cityu", "City University of Hong Kong"),
  ("mit", "Massachusetts Institute of Technology"),
  ("caltech", "California Institute of Technology"),
  ("ucl", "University College London"),
  ("lse", "London School of Economics and Political Science"),
  ("kcl", "King’s College London"),
  ("eth", "ETH Zurich - Swiss Federal Institute of Technology"),
  ("eth zurich", "ETH Zurich - Swiss Federal Institute of Technology"),
  ("swiss federal institute of technology zurich", "ETH Zurich - Swiss Federal Institute of Technology"),
  ("epfl", "École Polytechnique Fédérale de Lausanne"),
  ("nus", "National University of Singapore"),
  ("ntu", "National Taiwan University (NTU)"),
  ("ntu singapore", "Nanyang Technological University, Singapore"),
  ("nanyang technological university", "Nanyang Technological University, Singapore"),
  ("uc berkeley", "University of California, Berkeley"),
  ("ucb", "University of California, Berkeley"),
  ("ucla", "University of California, Los Angeles"),
  ("ucsd", "University of California, San Diego"),
  ("ucsf", "University of California, San Francisco"),
  ("ucsb", "University of California, Santa Barbara"),
  ("uc davis", "University of California, Davis"),
  ("uc irvine", "University of California, Irvine"),
  ("uci", "University of California, Irvine"),
  ("uc santa cruz", "University of California, Santa Cruz"),
  ("ucsc", "University of California, Santa Cruz"),
  ("nyu", "New York University"),
  ("cmu", "Carnegie Mellon University"),
  ("upenn", "University of Pennsylvania"),
  ("usc", "University of Southern California"),
  ("uiuc", "University of Illinois at Urbana-Champaign"),
  ("umich", "University of Michigan-Ann Arbor"),
  ("university of michigan", "University of Michigan-Ann Arbor"),
  ("unc", "University of North Carolina--Chapel Hill"),
  ("unc chapel hill", "University of North Carolina--Chapel Hill"),
  ("uw madison", "University of Wisconsin-Madison"),
  ("ut austin", "University of Texas at Austin"),
  ("georgia tech", "Georgia Institute of Technology"),
  ("penn state", "Pennsylvania State University"),
  ("purdue", "Purdue University - West Lafayette"),
  ("purdue university", "Purdue University - West Lafayette"),
  ("ohio state", "Ohio State University--Columbus"),
  ("ohio state university", "Ohio State University--Columbus"),
  ("university of minnesota", "University of Minnesota--Twin Cities"),
  ("university of colorado boulder", "University of Colorado--Boulder"),
  ("university of maryland", "University of Maryland, College Park"),
  ("anu", "Australian National University"),
  ("unsw", "University of New South Wales"),
  ("uts", "University of Technology Sydney"),
  ("ubc", "University of British Columbia"),
  ("ustc", "University of Science and Technology of China"),
  ("sjtu", "Shanghai Jiao Tong University"),
  ("pku", "Peking University"),
  ("thu", "Tsinghua University"),
  ("zju", "Zhejiang University"),
  ("sysu", "Sun Yat-sen University"),
  ("hust", "Huazhong University of Science and Technology"),
  ("xjtu", "Xi'an Jiaotong University"),
  ("ucas", "University of Chinese Academy of Sciences"),
  ("ceibs", "China Europe International Business School (CEIBS)"),
  ("lbs", "London Business School"),
  ("iese", "IESE Business School"),
  ("sda bocconi", "SDA Bocconi School of Management"),
  ("lmu munich", "Ludwig-Maximilians-Universität München"),
  ("lmu munchen", "Ludwig-Maximilians-Universität München"),
  ("tum", "Technical University of Munich"),
  ("tu delft", "Delft University of Technology"),
  ("kth", "KTH Royal Institute of Technology"),
  ("snu", "Seoul National University"),
  ("tcd", "Trinity College Dublin, The University of Dublin"),
  ("trinity college dublin", "Trinity College Dublin, The University of Dublin"),
  ("parsons", "Parsons School of Design, the New School"),
  ("parsons school of design", "Parsons School of Design, the New School"),
  ("risd", "Rhode Island School of Design"),
  ("pratt", "Pratt Institute"),
  ("uspc", "Universite Sorbonne Paris Cite-USPC"),
  ("universite sorbonne paris cite", "Universite Sorbonne Paris Cite-USPC"),
  ("清华大学", "Tsinghua University"),
  ("北京大学", "Peking University"),
  ("复旦大学", "Fudan University"),
  ("浙江大学", "Zhejiang University"),
  ("上海交通大学", "Shanghai Jiao Tong University"),
  ("中国科学技术大学", "University of Science and Technology of China"),
  ("中山大学", "Sun Yat-sen University"),
  ("南京大学", "Nanjing University"),
  ("华中科技大学", "Huazhong University of Science and Technology"),
  ("武汉大学", "Wuhan University"),
  ("西安交通大学", "Xi'an Jiaotong University"),
  ("哈尔滨工业大学", "Harbin Institute of Technology"),
  ("中南大学", "Central South University"),
  ("四川大学", "Sichuan University"),
  ("北京航空航天大学", "Beihang University"),
  ("东南大学", "Southeast University"),
  ("北京理工大学", "Beijing Institute of Technology"),
  ("同济大学", "Tongji University"),
  ("中国人民大学", "Renmin University of China"),
  ("北京师范大学", "Beijing Normal University"),
  ("南开大学", "Nankai University"),
  ("天津大学", "Tianjin University"),
  ("厦门大学", "Xiamen University"),
  ("中欧国际工商学院", "China Europe International Business School (CEIBS)"),
  ("中国科学院大学", "University of Chinese Academy of Sciences"),
  ("香港大学", "University of Hong Kong"),
  ("香港中文大学", "Chinese University of Hong Kong"),
  ("香港科技大学", "The Hong Kong University of Science and Technology"),
  ("香港城市大学", "City University of Hong Kong"),
  ("香港理工大学", "Hong Kong Polytechnic University"),
  ("国立台湾大学", "National Taiwan University (NTU)")
]

/-! ## Pure Unicode Normalizer (`normalizeImmdName`) -/

/-- Exact Unicode `str.isspace()` predicate matching Python 3 Unicode whitespace. -/
private def isUnicodeSpace (c : Char) : Bool :=
  let u := c.val
  if u ≤ 0x20 then
    u == 0x20 || (0x09 ≤ u && u ≤ 0x0D) || (0x1C ≤ u && u ≤ 0x1F)
  else
    u == 0x85 || u == 0xA0 || u == 0x1680 || (0x2000 ≤ u && u ≤ 0x200A) ||
      u == 0x2028 || u == 0x2029 || u == 0x202F || u == 0x205F || u == 0x3000

private def dropLeadingUnicodeSpace : List Char → List Char
  | [] => []
  | c :: cs =>
    if isUnicodeSpace c then
      dropLeadingUnicodeSpace cs
    else
      c :: cs

/-- Strip leading and trailing Unicode whitespace (`raw.strip()` in Python). -/
def stripUnicode (s : String) : String :=
  let cs := dropLeadingUnicodeSpace s.toList
  String.ofList (dropLeadingUnicodeSpace cs.reverse).reverse

private def dropTrailingStarsAndSpace : List Char → List Char
  | [] => []
  | c :: cs =>
    if c == '*' || isUnicodeSpace c then
      dropTrailingStarsAndSpace cs
    else
      c :: cs

private def latinBytes0080 : ByteArray := ("                                          a       23 ?   1o ??? aaaaaa-ceeeeiiii-nooooo -uuuuy-?aaaaaa=ceeeeiiii=nooooo =uuuuy=yaaaaaaccccccccdd+=eeeeeeeeeegggggggghh+=iiiiiiiii=??jjkk=llllll??+=nnnnnn?+=oooooo+=rrrrrrsssssssstttt+=uuuuuuuuuuuuwwyyyzzzzzzs=?+=+=?+=??+==???+=??=??+===??=?oo+=+=?+=?==+=?uu??+=+=?+===+=======?????????aaiioouuuuuuuuuu=aaaa??+=ggkkoooo??j???gg??nnaa????aaaaeeeeiiiioooorrrruuuusstt+=hh?=+=+=aaeeooooooooyy======?+=??==+=???+=+=+=+=+=").toUTF8
private def latinBytes1E00 : ByteArray := ("aabbbbbbccddddddddddeeeeeeeeeeffgghhhhhhhhhhiiiikkkkkkllllllllmmmmmmnnnnnnnnoooooooopppprrrrrrrrssssssssssttttttttuuuuuuuuuuvvvvwwwwwwwwwwxxxxyyzzzzzzhtwy?s==?=aaaaaaaaaaaaaaaaaaaaaaaaeeeeeeeeeeeeeeeeiiiioooooooooooooooooooooooouuuuuuuuuuuuuuyyyyyyyy+=+=+=").toUTF8
private def latinSpecialPacked : String := "\n181=μ\n188=1 4\n189=1 2\n190=3 4\n223=ss\n306=ij\n307=ij\n319=l \n320=l \n329=ʼn\n385=ɓ\n390=ɔ\n393=ɖ\n394=ɗ\n398=ǝ\n399=ə\n400=ɛ\n403=ɠ\n404=ɣ\n406=ɩ\n407=ɨ\n412=ɯ\n413=ɲ\n415=ɵ\n422=ʀ\n425=ʃ\n430=ʈ\n433=ʊ\n434=ʋ\n439=ʒ\n452=dz\n453=dz\n454=dz\n455=lj\n456=lj\n457=lj\n458=nj\n459=nj\n460=nj\n482=æ\n483=æ\n494=ʒ\n495=ʒ\n497=dz\n498=dz\n499=dz\n502=ƕ\n503=ƿ\n508=æ\n509=æ\n510=ø\n511=ø\n544=ƞ\n570=ⱥ\n573=ƚ\n574=ⱦ\n579=ƀ\n580=ʉ\n581=ʌ\n7834=aʾ\n7838=ss\n8304=0\n8305=i\n8308=4\n8309=5\n8310=6\n8311=7\n8312=8\n8313=9\n8319=n\n8320=0\n8321=1\n8322=2\n8323=3\n8324=4\n8325=5\n8326=6\n8327=7\n8328=8\n8329=9\n8336=a\n8337=e\n8338=o\n8339=x\n8340=ə\n8341=h\n8342=k\n8343=l\n8344=m\n8345=n\n8346=p\n8347=s\n8348=t\n8360=rs\n12321=〡\n12322=〢\n12323=〣\n12324=〤\n12325=〥\n12326=〦\n12327=〧\n12328=〨\n12329=〩\n12337=〱\n12338=〲\n12339=〳\n12340=〴\n12341=〵\n12344=十\n12345=卄\n12346=卅\n12347=〻\n12348=〼\n63744=豈\n63745=更\n63746=車\n63747=賈\n63748=滑\n63749=串\n63750=句\n63751=龜\n63752=龜\n63753=契\n63754=金\n63755=喇\n63756=奈\n63757=懶\n63758=癩\n63759=羅\n63760=蘿\n63761=螺\n63762=裸\n63763=邏\n63764=樂\n63765=洛\n63766=烙\n63767=珞\n63768=落\n63769=酪\n63770=駱\n63771=亂\n63772=卵\n63773=欄\n63774=爛\n63775=蘭\n63776=鸞\n63777=嵐\n63778=濫\n63779=藍\n63780=襤\n63781=拉\n63782=臘\n63783=蠟\n63784=廊\n63785=朗\n63786=浪\n63787=狼\n63788=郎\n63789=來\n63790=冷\n63791=勞\n63792=擄\n63793=櫓\n63794=爐\n63795=盧\n63796=老\n63797=蘆\n63798=虜\n63799=路\n63800=露\n63801=魯\n63802=鷺\n63803=碌\n63804=祿\n63805=綠\n63806=菉\n63807=錄\n63808=鹿\n63809=論\n63810=壟\n63811=弄\n63812=籠\n63813=聾\n63814=牢\n63815=磊\n63816=賂\n63817=雷\n63818=壘\n63819=屢\n63820=樓\n63821=淚\n63822=漏\n63823=累\n63824=縷\n63825=陋\n63826=勒\n63827=肋\n63828=凜\n63829=凌\n63830=稜\n63831=綾\n63832=菱\n63833=陵\n63834=讀\n63835=拏\n63836=樂\n63837=諾\n63838=丹\n63839=寧\n63840=怒\n63841=率\n63842=異\n63843=北\n63844=磻\n63845=便\n63846=復\n63847=不\n63848=泌\n63849=數\n63850=索\n63851=參\n63852=塞\n63853=省\n63854=葉\n63855=說\n63856=殺\n63857=辰\n63858=沈\n63859=拾\n63860=若\n63861=掠\n63862=略\n63863=亮\n63864=兩\n63865=凉\n63866=梁\n63867=糧\n63868=良\n63869=諒\n63870=量\n63871=勵\n63872=呂\n63873=女\n63874=廬\n63875=旅\n63876=濾\n63877=礪\n63878=閭\n63879=驪\n63880=麗\n63881=黎\n63882=力\n63883=曆\n63884=歷\n63885=轢\n63886=年\n63887=憐\n63888=戀\n63889=撚\n63890=漣\n63891=煉\n63892=璉\n63893=秊\n63894=練\n63895=聯\n63896=輦\n63897=蓮\n63898=連\n63899=鍊\n63900=列\n63901=劣\n63902=咽\n63903=烈\n63904=裂\n63905=說\n63906=廉\n63907=念\n63908=捻\n63909=殮\n63910=簾\n63911=獵\n63912=令\n63913=囹\n63914=寧\n63915=嶺\n63916=怜\n63917=玲\n63918=瑩\n63919=羚\n63920=聆\n63921=鈴\n63922=零\n63923=靈\n63924=領\n63925=例\n63926=禮\n63927=醴\n63928=隸\n63929=惡\n63930=了\n63931=僚\n63932=寮\n63933=尿\n63934=料\n63935=樂\n63936=燎\n63937=療\n63938=蓼\n63939=遼\n63940=龍\n63941=暈\n63942=阮\n63943=劉\n63944=杻\n63945=柳\n63946=流\n63947=溜\n63948=琉\n63949=留\n63950=硫\n63951=紐\n63952=類\n63953=六\n63954=戮\n63955=陸\n63956=倫\n63957=崙\n63958=淪\n63959=輪\n63960=律\n63961=慄\n63962=栗\n63963=率\n63964=隆\n63965=利\n63966=吏\n63967=履\n63968=易\n63969=李\n63970=梨\n63971=泥\n63972=理\n63973=痢\n63974=罹\n63975=裏\n63976=裡\n63977=里\n63978=離\n63979=匿\n63980=溺\n63981=吝\n63982=燐\n63983=璘\n63984=藺\n63985=隣\n63986=鱗\n63987=麟\n63988=林\n63989=淋\n63990=臨\n63991=立\n63992=笠\n63993=粒\n63994=狀\n63995=炙\n63996=識\n63997=什\n63998=茶\n63999=刺\n64000=切\n64001=度\n64002=拓\n64003=糖\n64004=宅\n64005=洞\n64006=暴\n64007=輻\n64008=行\n64009=降\n64010=見\n64011=廓\n64012=兀\n64013=嗀\n64014=﨎\n64015=﨏\n64016=塚\n64017=﨑\n64018=晴\n64019=﨓\n64020=﨔\n64021=凞\n64022=猪\n64023=益\n64024=礼\n64025=神\n64026=祥\n64027=福\n64028=靖\n64029=精\n64030=羽\n64031=﨟\n64032=蘒\n64033=﨡\n64034=諸\n64035=﨣\n64036=﨤\n64037=逸\n64038=都\n64039=﨧\n64040=﨨\n64041=﨩\n64042=飯\n64043=飼\n64044=館\n64045=鶴\n64046=郞\n64047=隷\n64048=侮\n64049=僧\n64050=免\n64051=勉\n64052=勤\n64053=卑\n64054=喝\n64055=嘆\n64056=器\n64057=塀\n64058=墨\n64059=層\n64060=屮\n64061=悔\n64062=慨\n64063=憎\n64064=懲\n64065=敏\n64066=既\n64067=暑\n64068=梅\n64069=海\n64070=渚\n64071=漢\n64072=煮\n64073=爫\n64074=琢\n64075=碑\n64076=社\n64077=祉\n64078=祈\n64079=祐\n64080=祖\n64081=祝\n64082=禍\n64083=禎\n64084=穀\n64085=突\n64086=節\n64087=練\n64088=縉\n64089=繁\n64090=署\n64091=者\n64092=臭\n64093=艹\n64094=艹\n64095=著\n64096=褐\n64097=視\n64098=謁\n64099=謹\n64100=賓\n64101=贈\n64102=辶\n64103=逸\n64104=難\n64105=響\n64106=頻\n64107=恵\n64108=𤋮\n64109=舘\n64112=並\n64113=况\n64114=全\n64115=侀\n64116=充\n64117=冀\n64118=勇\n64119=勺\n64120=喝\n64121=啕\n64122=喙\n64123=嗢\n64124=塚\n64125=墳\n64126=奄\n64127=奔\n64128=婢\n64129=嬨\n64130=廒\n64131=廙\n64132=彩\n64133=徭\n64134=惘\n64135=慎\n64136=愈\n64137=憎\n64138=慠\n64139=懲\n64140=戴\n64141=揄\n64142=搜\n64143=摒\n64144=敖\n64145=晴\n64146=朗\n64147=望\n64148=杖\n64149=歹\n64150=殺\n64151=流\n64152=滛\n64153=滋\n64154=漢\n64155=瀞\n64156=煮\n64157=瞧\n64158=爵\n64159=犯\n64160=猪\n64161=瑱\n64162=甆\n64163=画\n64164=瘝\n64165=瘟\n64166=益\n64167=盛\n64168=直\n64169=睊\n64170=着\n64171=磌\n64172=窱\n64173=節\n64174=类\n64175=絛\n64176=練\n64177=缾\n64178=者\n64179=荒\n64180=華\n64181=蝹\n64182=襁\n64183=覆\n64184=視\n64185=調\n64186=諸\n64187=請\n64188=謁\n64189=諾\n64190=諭\n64191=謹\n64192=變\n64193=贈\n64194=輸\n64195=遲\n64196=醙\n64197=鉶\n64198=陼\n64199=難\n64200=靖\n64201=韛\n64202=響\n64203=頋\n64204=頻\n64205=鬒\n64206=龜\n64207=𢡊\n64208=𢡄\n64209=𣏕\n64210=㮝\n64211=䀘\n64212=䀹\n64213=𥉉\n64214=𥳐\n64215=𧻓\n64216=齃\n64217=龎\n64256=ff\n64257=fi\n64258=fl\n64259=ffi\n64260=ffl\n64261=st\n64262=st\n"

private def lookupPackedStringVal (packed key : String) : Option String :=
  match packed.splitOn ("
" ++ key ++ "=") with
  | _ :: afterEq :: _ =>
    match afterEq.splitOn "
" with
    | val :: _ => some val
    | [] => none
  | _ => none

private def decodeLatinByte (tbl : ByteArray) (offset : Nat) (c : Char) (u : UInt32) : List Char :=
  match tbl[offset]? with
  | some b =>
    if b == 61 then
      [c]
    else if b == 43 then
      [Char.ofNat (u.toNat + 1)]
    else if b == 45 then
      [Char.ofNat (u.toNat + 32)]
    else if b == 63 then
      match lookupPackedStringVal latinSpecialPacked (toString u.toNat) with
      | some s => s.toList
      | none => [' ']
    else
      [Char.ofNat b.toNat]
  | none => [' ']

private def normalizeAsciiCodepointChars (u : UInt32) : List Char :=
  if (0x30 ≤ u && u ≤ 0x39) || (0x61 ≤ u && u ≤ 0x7A) then
    [Char.ofNat u.toNat]
  else if 0x41 ≤ u && u ≤ 0x5A then
    [Char.ofNat (u.toNat + 32)]
  else if u == 0x26 then
    [' ', 'a', 'n', 'd', ' ']
  else
    [' ']

private def isCombiningMarkMn (u : UInt32) : Bool :=
  (0x0300 ≤ u && u ≤ 0x036F) ||
    (0x1AB0 ≤ u && u ≤ 0x1ABD) ||
    (0x1ABF ≤ u && u ≤ 0x1ACE) ||
    (0x1DC0 ≤ u && u ≤ 0x1DFF) ||
    (0x20D0 ≤ u && u ≤ 0x20DC) ||
    u == 0x20E1 ||
    (0x20E5 ≤ u && u ≤ 0x20F0) ||
    (0x302A ≤ u && u ≤ 0x302D) ||
    (0xFE00 ≤ u && u ≤ 0xFE0F) ||
    (0xFE20 ≤ u && u ≤ 0xFE2F)

private def isCjkUnifiedIdeograph (u : UInt32) : Bool :=
  (0x4E00 ≤ u && u ≤ 0x9FFF) ||
    (0x3400 ≤ u && u ≤ 0x4DBF) ||
    (0x20000 ≤ u && u ≤ 0x2A6DF) ||
    (0x2A700 ≤ u && u ≤ 0x2B739) ||
    (0x2B740 ≤ u && u ≤ 0x2B81D) ||
    (0x2B820 ≤ u && u ≤ 0x2CEA1) ||
    (0x2CEB0 ≤ u && u ≤ 0x2EBE0) ||
    (0x30000 ≤ u && u ≤ 0x3134A)

private def normalizeCharToList (c : Char) : List Char :=
  let u := c.val
  if u < 0x80 then
    if (0x30 ≤ u && u ≤ 0x39) || (0x61 ≤ u && u ≤ 0x7A) then
      [c]
    else if 0x41 ≤ u && u ≤ 0x5A then
      [Char.ofNat (u.toNat + 32)]
    else if u == 0x26 then
      [' ', 'a', 'n', 'd', ' ']
    else
      [' ']
  else if isCjkUnifiedIdeograph u then
    if c == '臺' then ['台'] else [c]
  else if isCombiningMarkMn u then
    []
  else if u ≤ 0x024F then
    decodeLatinByte latinBytes0080 (u.toNat - 0x0080) c u
  else if 0x1E00 ≤ u && u ≤ 0x1EFF then
    decodeLatinByte latinBytes1E00 (u.toNat - 0x1E00) c u
  else if (0x2070 ≤ u && u ≤ 0x20AF) || (0x3021 ≤ u && u ≤ 0x303C) || (0xF900 ≤ u && u ≤ 0xFB06) then
    match lookupPackedStringVal latinSpecialPacked (toString u.toNat) with
    | some s => s.toList
    | none => [' ']
  else if 0xFF01 ≤ u && u ≤ 0xFF5E then
    normalizeAsciiCodepointChars (u - 0xFEE0)
  else if 0x3005 ≤ u && u ≤ 0x3007 then
    [c]
  else
    [' ']

private def pushCollapsedChars : List Char → Bool → List Char → Bool × List Char
  | [], inWord, acc => (inWord, acc)
  | ' ' :: cs, inWord, acc =>
    pushCollapsedChars cs false (if inWord then ' ' :: acc else acc)
  | c :: cs, _, acc =>
    pushCollapsedChars cs true (c :: acc)

private def normalizeCharsLoop : List Char → Bool → List Char → List Char
  | [], _, acc =>
    match acc with
    | ' ' :: rest => rest.reverse
    | _ => acc.reverse
  | c :: cs, inWord, acc =>
    let piece := normalizeCharToList c
    let (inWord', acc') := pushCollapsedChars piece inWord acc
    normalizeCharsLoop cs inWord' acc'

private def normalizeImmdChars (rawCs : List Char) : List Char :=
  let cs0 := dropLeadingUnicodeSpace rawCs
  let cs1 := (dropTrailingStarsAndSpace cs0.reverse).reverse
  normalizeCharsLoop cs1 false []

/--
  Pure-Lean normalizer matching Python `_normalize_immd_name`:
  1. Strip Unicode whitespace and trailing `*` markers (`while s.endswith("*"): s = s[:-1].strip()`).
  2. NFKD decomposition + combining-mark (`Mn`) stripping + casefolding.
  3. Canonicalize `臺 -> 台` and `& -> " and "`.
  4. Replace non-alphanumeric codepoints with spaces and collapse whitespace runs to single `' '`.
-/
def normalizeImmdName (raw : String) : String :=
  String.ofList (normalizeImmdChars raw.toList)

/-! ## Honorary & Continuing-Education / Branch-Arm Disqualifier Detection -/

/-- ImmD FAQ qualification / arm disqualifier category (honorary has strict precedence). -/
inductive ArmDisqualifier where
  | honoraryQualificationExcluded
  | continuingEdOrBranchArmExcluded
  deriving Repr, DecidableEq

/-- Canonical machine-readable exclusion reason slug matching `hk_rules_mcp/engine.py`. -/
def ArmDisqualifier.toReason : ArmDisqualifier → String
  | .honoraryQualificationExcluded => "honorary_qualification_excluded"
  | .continuingEdOrBranchArmExcluded => "continuing_ed_or_branch_arm_excluded"

/-- Canonical warning text emitted for FAQ arm / honorary exclusions matching `hk_rules_mcp/engine.py`. -/
def ArmDisqualifier.toWarning : ArmDisqualifier → String
  | .honoraryQualificationExcluded =>
    "ImmD TTPS/QMAS FAQ exclusion: honorary degrees awarded by eligible universities are not accepted."
  | .continuingEdOrBranchArmExcluded =>
    "ImmD TTPS/QMAS FAQ exclusion: academic qualifications obtained from continuing and professional " ++
      "education arms, branch schools, extension schools, or subsidiary schools established by eligible " ++
      "universities are not accepted."

private def honoraryEnPhrases : List (List String) := [
  ["honorary"], ["honourary"], ["honoris", "causa"]
]

private def honoraryZhTerms : List String := ["榮譽學位", "名譽學位", "榮譽博士", "名譽博士", "榮譽碩士", "名譽碩士", "榮譽學士", "名譽學士", "荣誉学位", "名誉学位", "荣誉博士", "名誉博士", "荣誉硕士", "名誉硕士", "荣誉学士", "名誉学士"]

private def branchOrContEdEnPhrases : List (List String) := [
  ["hkuspace"], ["hku", "space"], ["cuscs"], ["polyu", "speed"], ["cityu", "scope"],
  ["school", "of", "professional", "and", "continuing", "education"],
  ["school", "of", "continuing", "and", "professional", "studies"],
  ["school", "of", "continuing", "and", "professional", "education"],
  ["school", "of", "professional", "education", "and", "executive", "development"],
  ["continuing", "and", "professional", "education"],
  ["continuing", "and", "professional", "studies"],
  ["professional", "and", "continuing", "education"],
  ["continuing", "education"], ["continuing", "studies"],
  ["extension", "school"], ["university", "extension"], ["extension", "division"], ["extension", "arm"],
  ["professional", "studies"], ["lifelong", "learning"],
  ["branch", "school"], ["branch", "campus"], ["satellite", "campus"],
  ["offshore", "campus"], ["overseas", "campus"],
  ["subsidiary", "school"], ["subsidiary", "college"],
  ["affiliated", "college"], ["affiliated", "school"],
  ["independent", "college"], ["community", "college"],
  ["distance", "learning"], ["online", "degree"], ["evening", "school"]
]

private def branchOrContEdZhTerms : List String := ["專業進修", "专业进修", "繼續教育", "继续教育", "持續教育", "持续教育", "持續進修", "持续进修", "進修學院", "进修学院", "延伸學院", "延伸学院", "獨立學院", "独立学院", "附屬學院", "附属学院", "分校", "校區", "校区", "網絡教育", "网络教育", "遠程教育", "远程教育", "函授", "夜大"]

private def isPrefixTokens : List String → List String → Bool
  | [], _ => true
  | _ :: _, [] => false
  | p :: ps, w :: ws => (p == w) && isPrefixTokens ps ws

private def containsTokenPhrase (phrase : List String) : List String → Bool
  | [] => phrase.isEmpty
  | w :: ws => isPrefixTokens phrase (w :: ws) || containsTokenPhrase phrase ws

private def containsSubstring (haystack needle : String) : Bool :=
  !needle.isEmpty && ((haystack.splitOn needle).length > 1)

/-- Whether `rawText` matches an English or Chinese honorary-qualification marker. -/
def matchesHonoraryDisqualifier (rawText : String) : Bool :=
  let norm := normalizeImmdName rawText
  let words := if norm.isEmpty then [] else norm.splitOn " "
  honoraryEnPhrases.any (fun p => containsTokenPhrase p words) ||
    honoraryZhTerms.any (fun t => containsSubstring rawText t)

/-- Whether `rawText` matches an English or Chinese continuing-education / branch-arm marker. -/
def matchesBranchOrContEdDisqualifier (rawText : String) : Bool :=
  let norm := normalizeImmdName rawText
  let words := if norm.isEmpty then [] else norm.splitOn " "
  branchOrContEdEnPhrases.any (fun p => containsTokenPhrase p words) ||
    branchOrContEdZhTerms.any (fun t => containsSubstring rawText t)

/--
  Pure-Lean arm/qualification disqualifier detector matching `_detect_immd_arm_disqualifier`.
  Honorary degree detection takes strict precedence over continuing-education / branch-arm detection.
-/
def detectImmdArmDisqualifier (rawText : String) : Option ArmDisqualifier :=
  if matchesHonoraryDisqualifier rawText then
    some .honoraryQualificationExcluded
  else if matchesBranchOrContEdDisqualifier rawText then
    some .continuingEdOrBranchArmExcluded
  else
    none

/-! ## Lookup Table Registration & Packed Index (`resolveImmdUniversity`) -/

private def stripLeadingTheChars : List Char → List Char
  | 't' :: 'h' :: 'e' :: ' ' :: rest => dropLeadingUnicodeSpace rest
  | cs => cs

private def stripLeadingThe (key : String) : String :=
  String.ofList (stripLeadingTheChars key.toList)

private def registerKeyPairs {α : Type} (key : String) (recVal : α) : List (String × α) :=
  if key.isEmpty then
    []
  else
    let noThe := stripLeadingThe key
    if noThe.isEmpty || noThe == key then
      [(key, recVal)]
    else
      [(key, recVal), (noThe, recVal)]

private def takeInnerBeforeOpenParen : List Char → List Char → Option (List Char × List Char)
  | [], _ => none
  | '(' :: restRev, innerAcc =>
    if innerAcc.isEmpty || restRev.isEmpty then
      none
    else
      some (restRev.reverse, innerAcc)
  | ')' :: _, _ => none
  | c :: restRev, innerAcc =>
    takeInnerBeforeOpenParen restRev (c :: innerAcc)

/-- Extract `(basePart, innerPart)` matching `^(.+?)\s*\(([^()]+)\)\s*$`. -/
def extractTrailingParen (nameEn : String) : Option (String × String) :=
  let trimmedRev := dropLeadingUnicodeSpace nameEn.toList.reverse
  match trimmedRev with
  | ')' :: afterCloseRev =>
    match takeInnerBeforeOpenParen afterCloseRev [] with
    | some (baseChars, innerChars) =>
      some (stripUnicode (String.ofList baseChars), stripUnicode (String.ofList innerChars))
    | none => none
  | _ => none

private def asciiLowerChar (c : Char) : Char :=
  let u := c.val
  if 0x41 ≤ u && u ≤ 0x5A then Char.ofNat (u.toNat + 32) else c

private def stripFormerlyPrefix (innerPart : String) : String :=
  let cs := innerPart.toList
  if (cs.take 9 |>.map asciiLowerChar) == ['f', 'o', 'r', 'm', 'e', 'r', 'l', 'y', ' '] then
    stripUnicode (String.ofList (cs.drop 9))
  else
    innerPart

private def activeEntryKeys (inst : InstitutionEntry) : List (String × InstitutionEntry) :=
  let kEn := registerKeyPairs (normalizeImmdName inst.nameEn) inst
  let kZh :=
    match inst.nameZh with
    | some zh =>
      if zh.isEmpty then [] else registerKeyPairs (normalizeImmdName zh) inst
    | none => []
  let kParen :=
    match extractTrailingParen inst.nameEn with
    | some (basePart, innerPart) =>
      registerKeyPairs (normalizeImmdName basePart) inst ++
        registerKeyPairs (normalizeImmdName (stripFormerlyPrefix innerPart)) inst
    | none => []
  kEn ++ kZh ++ kParen

/-- Reference table builder matching `_build_immd_lookup_tables` registration order in `hk_rules_mcp/engine.py`. -/
def buildImmdLookupTables :
    List (String × InstitutionEntry) × List (String × DelistedInstitutionEntry) :=
  let baseActive := activeInstitutions.foldr (fun inst acc => activeEntryKeys inst ++ acc) []
  let baseDelisted :=
    delistedInstitutions.foldr
      (fun d acc => registerKeyPairs (normalizeImmdName d.nameEn) d ++ acc)
      []
  let (aliasActive, aliasDelisted) :=
    canonicalAliases.foldl
      (fun (accA, accD) (aliasRaw, targetEn) =>
        let aliasKey := normalizeImmdName aliasRaw
        match activeInstitutions.find? (fun inst => inst.nameEn == targetEn) with
        | some inst => (accA ++ registerKeyPairs aliasKey inst, accD)
        | none =>
          match delistedInstitutions.find? (fun d => d.nameEn == targetEn) with
          | some d => (accA, accD ++ registerKeyPairs aliasKey d)
          | none => (accA, accD))
      ([], [])
  (baseActive ++ aliasActive, baseDelisted ++ aliasDelisted)

private def activeKeyPacked0 : String := "\nuniversity of queensland=3\nghent university=13\npontificia universidad catolica de chile=20\nfudan university=23\n中國科學技術大學=26\nwuhan university=30\ncentral south university=33\n北京航空航天大學=35\nchina europe international business school ceibs=43\n中歐國際工商學院=43\nuniversity of copenhagen=46\nfreie universitat berlin=60\nhong kong polytechnic university=70\nsda bocconi school of management=76\nkyoto university=79\ntokyo institute of technology tokyo tech=80\nosaka university=81\nnational university of singapore=100\nkorea advanced institute of science and technology kaist=103\nkorea university=104\neth zurich swiss federal institute of technology=115\necole polytechnique federale de lausanne=116\nuniversity of manchester=133\nuniversity of birmingham=137\nlondon school of economics and political science=138\nuniversity of st andrews=141\nuniversity of nottingham=144\nuniversity of washington=156\njohns hopkins university=158\nuniversity of michigan ann arbor=164\nuniversity of north carolina chapel hill=170\nuniversity of pittsburgh=174\nemory university=185\nbrown university=191\npurdue university west lafayette=196\nnanyang technological university=101\nuc davis=180\ntu delft=92\nparsons school of design=199\n中国科学技术大学=26\n北京航空航天大学=35\n中欧国际工商学院=43\n"
private def activeKeyPacked1 : String := "\nmonash university=4\nku leuven=12\nmcgill university=17\npeking university=22\nxi an jiaotong university=31\ntongji university=38\nbeijing normal university=40\nnankai university=41\nuniversity of chinese academy of sciences=44\nxiamen university=45\naarhus university=47\nhec paris=55\nkarlsruhe institute of technology=65\nuniversity college dublin=72\ntohoku university=82\nuniversiti malaya=83\nleiden university=90\nlomonosov moscow state university=95\nking abdulaziz university=96\nseoul national university=102\nyonsei university=105\nkth royal institute of technology=112\nuniversity college london=130\nuniversity of southampton=135\ndurham university=140\nuniversity of california berkeley=152\nthe university of chicago=160\nwashington university in st louis=169\nboston university=177\nuniversity of southern california=181\nmichigan state university=190\nuniversity of texas southwestern medical center at dallas=197\nuc irvine=192\nut austin=172\npurdue university=196\n"
private def activeKeyPacked2 : String := "\n上海交通大學=25\nnanjing university=28\n華中科技大學=29\n西安交通大學=31\nsichuan university=34\nbeihang university=35\n北京理工大學=37\nrenmin university of china=39\n中國人民大學=39\n北京師範大學=40\ntianjin university=42\nchina europe international business school=43\nuniversite paris cite formerly universite de paris=50\ncharite universitatsmedizin berlin=63\nuniversity of bonn=64\n香港中文大學=67\nthe hong kong university of science and technology=68\n香港科技大學=68\n香港城市大學=69\n香港理工大學=70\nthe hebrew university of jerusalem=75\ntokyo tech=80\num=83\nutrecht university=86\nwageningen university and research=88\nthe university of auckland=93\nuniversity of oslo=94\nking abdullah university of science and technology=97\nnanyang technological university singapore=101\nkorea advanced institute of science and technology=103\nuppsala university=113\nuniversity of bern=120\nles roches global hospitality management education=123\n國立台灣大學=126\nnational taiwan university=126\nharvard university=149\ncalifornia institute of technology=153\nuniversity of pennsylvania=162\nuniversity of california san diego=163\ncornell university=166\nuniversity of illinois at urbana champaign=179\ncarnegie mellon university=188\nthe university of texas m d anderson cancer center=198\neth zurich=115\nuw madison=171\npenn state=184\nohio state=176\nlmu munich=56\n上海交通大学=25\n华中科技大学=29\n西安交通大学=31\n北京理工大学=37\n中国人民大学=39\n北京师范大学=40\n香港中文大学=67\n香港科技大学=68\n香港城市大学=69\n香港理工大学=70\n国立台湾大学=126\n"
private def activeKeyPacked3 : String := "\nuniversidad de buenos aires=0\nuba=0\nthe university of western australia=7\nadelaide university=10\nmcmaster university=18\ntsinghua university=21\nzhejiang university=24\nsorbonne university=49\nuniversite de paris=50\nkit=65\nuniversity of tokyo=78\npohang university of science and technology postech=106\npohang university of science and technology=106\nuniversity of basel=119\nglion institute of higher education=124\nntu=126\nuniversity of leeds=142\nthe university of sheffield=143\nstanford university=151\ncolumbia university=154\nnew york university=168\nuniversity of maryland college park=178\nuniversity of minnesota twin cities=193\nuniversity of massachusetts=201\nhku=66\nmit=150\nucl=130\nlse=138\nkcl=132\neth=115\nnus=100\nuc berkeley=152\nucb=152\nuci=192\nnyu=168\ncmu=188\nusc=181\nunc=170\nanu=5\nuts=9\nubc=16\npku=22\nthu=21\nzju=24\nlbs=148\nsda bocconi=76\nlmu munchen=56\ntum=58\nkth=112\nsnu=102\ntcd=71\n"
private def activeKeyPacked4 : String := "\nuniversity of sydney=2\nthe university of queensland=3\nuniversity of vienna=11\n清華大學=21\n北京大學=22\n復旦大學=23\n浙江大學=24\n中山大學=27\n南京大學=28\n武漢大學=30\n中南大學=33\n四川大學=34\nsoutheast university=36\n東南大學=36\n同濟大學=38\n南開大學=41\n天津大學=42\n廈門大學=45\n香港大學=66\ncity university of hong kong=69\nuniversiti malaya um=83\nuniversidad nacional autonoma de mexico unam=84\nunam=84\nerasmus university rotterdam=87\nvrije universiteit amsterdam=89\nking saud university=98\nsungkyunkwan university skku=107\nskku=107\niese business school=109\nkarolinska institute=110\nstockholm university=114\nuniversity of zurich=117\nuniversity of geneva=118\nuniversity of oxford=127\nroyal college of art=146\nprinceton university=155\nuniversity of california los angeles=159\ncuhk=67\nswiss federal institute of technology zurich=115\nepfl=116\nucla=159\nucsd=163\nucsf=161\nucsb=173\nuiuc=179\ngeorgia tech=183\nunsw=6\nustc=26\nsjtu=25\nsysu=27\nhust=29\nxjtu=31\nucas=44\niese=109\nrisd=200\n清华大学=21\n北京大学=22\n复旦大学=23\n浙江大学=24\n中山大学=27\n南京大学=28\n武汉大学=30\n中南大学=33\n四川大学=34\n东南大学=36\n同济大学=38\n南开大学=41\n天津大学=42\n厦门大学=45\n香港大学=66\n"
private def activeKeyPacked5 : String := "\nuniversity of new south wales=6\nuniversity of toronto=15\nuniversity of alberta=19\nshanghai jiao tong university=25\nuniversity of science and technology of china=26\nhuazhong university of science and technology=29\n哈爾濱工業大學=32\nceibs=43\n中國科學院大學=44\nuniversite paris cite=50\nheidelberg university=57\nkarlsruhe institute of technology kit=65\nweizmann institute of science=73\npolitecnico di milano=77\ntokyo institute of technology=80\nkaist=103\nswiss hotel management school=122\nking s college london=132\nuniversity of bristol=134\nuniversity of glasgow=136\nuniversity of warwick=139\nuniversity of the arts london=147\nmassachusetts institute of technology=150\nuniversity of chicago=160\nuniversity of texas at austin=172\npennsylvania state university=184\nvanderbilt university=186\nuniversity of arizona=189\nuniversity of florida=194\nthe university of texas southwestern medical center at dallas=197\nrhode island school of design=200\nhkust=68\npolyu=70\ncityu=69\nntu singapore=101\nupenn=162\numich=164\nohio state university=176\npratt=202\n哈尔滨工业大学=32\n中国科学院大学=44\n"
private def activeKeyPacked6 : String := "\naustralian national university=5\nuniversity of adelaide=8\nuniversity of british columbia=16\nsun yat sen university=27\nharbin institute of technology=32\nuniversity of helsinki=48\nuniversite psl=52\ninsead=54\nludwig maximilians universitat munchen=56\ntechnical university of munich=58\nhumboldt universitat zu berlin=59\nrwth aachen university=61\nuniversity of tubingen=62\nhong kong university of science and technology=68\nhebrew university of jerusalem=75\ndelft university of technology=92\nuniversity of auckland=93\nking fahd university of petroleum and minerals=99\nnational taiwan university ntu=126\nlondon business school=148\nuniversity of california san francisco=161\nuniversity of california santa barbara=173\nuniversity of colorado boulder=175\nohio state university columbus=176\nuniversity of california davis=180\nrockefeller university=182\nuniversity of texas m d anderson cancer center=198\nuniversity of michigan=164\npurdue=196\nuniversity of maryland=178\ntrinity college dublin=71\n"
private def activeKeyPacked7 : String := "\nuniversidad de buenos aires uba=0\nuniversity of melbourne=1\nuniversity of western australia=7\nuniversity of technology sydney=9\nuniversity of sao paulo=14\nbeijing institute of technology=37\nuniversite paris saclay=51\ninstitut polytechnique de paris=53\nuniversity of hong kong=66\nchinese university of hong kong=67\ntrinity college dublin the university of dublin=71\ntechnion israel institute of technology=74\nthe university of tokyo=78\nuniversidad nacional autonoma de mexico=84\nuniversity of amsterdam=85\nuniversity of groningen=91\npostech=106\nsungkyunkwan university=107\nuniversity of barcelona=108\nlund university=111\nehl hospitality business school=121\ncesar ritz colleges switzerland=125\nuniversity of cambridge=128\nimperial college london=129\nuniversity of edinburgh=131\nuniversity of sheffield=143\nqueen mary university of london=145\nyale university=157\nduke university=165\nnorthwestern university=167\nuniversity of wisconsin madison=171\ngeorgia institute of technology=183\nicahn school of medicine at mount sinai=187\nuniversity of california irvine=192\nrice university=195\nparsons school of design the new school=199\npratt institute=202\ncaltech=153\nunc chapel hill=170\nuniversity of minnesota=193\nparsons=199\n"

private def delistedKeyPacked : String := "\necole polytechnique=0\nuniversite grenoble alpes=1\nuniversite sorbonne paris cite uspc=2\nuniversity of freiburg=3\nuniversity of montreal=4\ntechnical university of denmark=5\nnagoya university=6\nhotelschool the hague=7\nuniversity of california santa cruz=8\ndartmouth college=9\nuc santa cruz=8\nucsc=8\nuspc=2\nuniversite sorbonne paris cite=2\n"

private def getActiveByIdx (idx : Nat) : Option InstitutionEntry :=
  if idx < 51 then
    activeChunk1[idx]?
  else if idx < 102 then
    activeChunk2[idx - 51]?
  else if idx < 153 then
    activeChunk3[idx - 102]?
  else
    activeChunk4[idx - 153]?

private def lookupActiveExact (k : String) : Option InstitutionEntry :=
  let packed :=
    match k.utf8ByteSize % 8 with
    | 0 => activeKeyPacked0
    | 1 => activeKeyPacked1
    | 2 => activeKeyPacked2
    | 3 => activeKeyPacked3
    | 4 => activeKeyPacked4
    | 5 => activeKeyPacked5
    | 6 => activeKeyPacked6
    | _ => activeKeyPacked7
  match lookupPackedStringVal packed k with
  | some idxStr =>
    match String.toNat? idxStr with
    | some idx => getActiveByIdx idx
    | none => none
  | none => none

private def lookupDelistedExact (k : String) : Option DelistedInstitutionEntry :=
  match lookupPackedStringVal delistedKeyPacked k with
  | some "0" => some delistedInst0
  | some "1" => some delistedInst1
  | some "2" => some delistedInst2
  | some "3" => some delistedInst3
  | some "4" => some delistedInst4
  | some "5" => some delistedInst5
  | some "6" => some delistedInst6
  | some "7" => some delistedInst7
  | some "8" => some delistedInst8
  | some "9" => some delistedInst9
  | _ => none

private inductive MatchedInstitution where
  | active (entry : InstitutionEntry)
  | delisted (entry : DelistedInstitutionEntry)

private def lookupWithTheFallback {α : Type} (lookupFn : String → Option α) (qNorm qNoThe : String) : Option α :=
  match lookupFn qNorm with
  | some v => some v
  | none =>
    if qNoThe.isEmpty || qNoThe == qNorm then none else lookupFn qNoThe

private def lookupImmdInstitution (uniRaw : String) : Option MatchedInstitution :=
  if uniRaw == delistedInst0.nameEn then
    some (.delisted delistedInst0)
  else if uniRaw == delistedInst1.nameEn then
    some (.delisted delistedInst1)
  else if uniRaw == delistedInst2.nameEn then
    some (.delisted delistedInst2)
  else if uniRaw == delistedInst3.nameEn then
    some (.delisted delistedInst3)
  else if uniRaw == delistedInst4.nameEn then
    some (.delisted delistedInst4)
  else if uniRaw == delistedInst5.nameEn then
    some (.delisted delistedInst5)
  else if uniRaw == delistedInst6.nameEn then
    some (.delisted delistedInst6)
  else if uniRaw == delistedInst7.nameEn then
    some (.delisted delistedInst7)
  else if uniRaw == delistedInst8.nameEn then
    some (.delisted delistedInst8)
  else if uniRaw == delistedInst9.nameEn then
    some (.delisted delistedInst9)
  else
    let qCs := normalizeImmdChars uniRaw.toList
    let qNorm := String.ofList qCs
    let qNoThe := String.ofList (stripLeadingTheChars qCs)
    match lookupWithTheFallback lookupActiveExact qNorm qNoThe with
    | some inst => some (.active inst)
    | none =>
      match lookupWithTheFallback lookupDelistedExact qNorm qNoThe with
      | some d => some (.delisted d)
      | none => none

private def cleanQueryInput (s : String) : Option String :=
  if s == delistedInst0.nameEn || s == delistedInst1.nameEn ||
      s == delistedInst2.nameEn || s == delistedInst3.nameEn ||
      s == delistedInst4.nameEn || s == delistedInst5.nameEn ||
      s == delistedInst6.nameEn || s == delistedInst7.nameEn ||
      s == delistedInst8.nameEn || s == delistedInst9.nameEn then
    some s
  else
    let t := stripUnicode s
    if t.isEmpty then none else some t

/-- Exclusion-reason slug for a list change on `d`, e.g. `prefix_2027_01_01`. -/
def listChangeReason (pre : String) (d : YMD) : String :=
  pre ++ d.toISO.map (fun c => if c == '-' then '_' else c)

/-- Exclusion reason on and after a delisting date. -/
def delistedReason (d : YMD) : String := listChangeReason "delisted_effective_" d

/-- Exclusion reason before a listing date. -/
def addedReason (d : YMD) : String := listChangeReason "added_effective_" d

/-- Whether the institution had not yet joined the lists on `appDate`. -/
def InstitutionEntry.notYetListed (inst : InstitutionEntry) (appDate : YMD) : Bool :=
  match inst.addedEffectiveDate with
  | some d => decide (appDate.toKey < d.toKey)
  | none => false

/-- Deterministic output of `resolveImmdUniversity` matching Python `resolve_immd_university`. -/
structure UniversityResolution where
  applicationDateUsed : String
  matchedUniversityEn : Option String
  matchedUniversityZh : Option String
  ttpsBachelorInstitutionEligible : Option Bool
  qmasPostgradInstitutionEligible : Option Bool
  ttpsExclusionReason : Option String
  qmasExclusionReason : Option String
  ttpsWarning : Option String
  qmasWarning : Option String

/--
  Pure-Lean institution resolver matching `resolve_immd_university` in `hk_rules_mcp/engine.py`:
  - Matches active `203`-institution list (English, Chinese, parenthetical/formerly, `"The "` prefix, aliases)
    before the `10` institutions delisted on `2026-01-01` or `2027-01-01`.
  - Enforces honorary degree exclusion over continuing-education / branch-arm exclusion, overriding even
    active `203`-list university matches.
  - Applies each institution's own listing and delisting date gates and the QMAS postgraduate-only
    exclusion on TTPS.
-/
def resolveImmdUniversity
    (universityName : Option String := none)
    (awardingUnitOrCampus : Option String := none)
    (isContinuingEdOrBranchArm : Bool := false)
    (applicationDate : YMD := immdDefaultApplicationDate) :
    UniversityResolution :=
  let appIso := applicationDate.toISO
  let uniClean : Option String :=
    match universityName with
    | some s => cleanQueryInput s
    | none => none
  let matched : Option MatchedInstitution :=
    match uniClean with
    | some u => lookupImmdInstitution u
    | none => none
  let matchedEn : Option String :=
    match matched with
    | some (.active inst) => some inst.nameEn
    | some (.delisted d) => some d.nameEn
    | none => none
  let matchedZh : Option String :=
    match matched with
    | some (.active inst) => inst.nameZh
    | _ => none
  let unitDisq : Option ArmDisqualifier :=
    match awardingUnitOrCampus with
    | some u => detectImmdArmDisqualifier u
    | none => none
  let armDisq : Option ArmDisqualifier :=
    match unitDisq with
    | some d => some d
    | none =>
      if isContinuingEdOrBranchArm then
        some .continuingEdOrBranchArmExcluded
      else
        match matched, uniClean with
        | none, some u => detectImmdArmDisqualifier u
        | _, _ => none
  match armDisq with
  | some .honoraryQualificationExcluded =>
    let r := ArmDisqualifier.honoraryQualificationExcluded.toReason
    let w := ArmDisqualifier.honoraryQualificationExcluded.toWarning
    ⟨appIso, matchedEn, matchedZh, some false, some false, some r, some r, some w, some w⟩
  | some .continuingEdOrBranchArmExcluded =>
    let r := ArmDisqualifier.continuingEdOrBranchArmExcluded.toReason
    let w := ArmDisqualifier.continuingEdOrBranchArmExcluded.toWarning
    ⟨appIso, matchedEn, matchedZh, some false, some false, some r, some r, some w, some w⟩
  | none =>
    match matched with
    | some (.delisted d) =>
      let cutoffIso := d.delistedEffectiveDate.toISO
      if decide (applicationDate.toKey ≥ d.delistedEffectiveDate.toKey) then
        let w :=
          s!"{d.nameEn} was removed from the ImmD Aggregate List effective {cutoffIso} " ++
            s!"(application_date={appIso}); graduates are no longer eligible under TTPS Categories B/C " ++
            "or QMAS General Points Test Academic Qualifications."
        ⟨appIso, matchedEn, matchedZh, some false, some false,
          some (delistedReason d.delistedEffectiveDate), some (delistedReason d.delistedEffectiveDate), some w, some w⟩
      else
        ⟨appIso, matchedEn, matchedZh, some d.wasTtpsBachelorEligible,
          some d.wasQmasPostgradEligible, none, none, none, none⟩
    | some (.active inst) =>
      if inst.notYetListed applicationDate then
        let added := inst.addedEffectiveDate.getD applicationDate
        let w :=
          s!"{inst.nameEn} was added to the ImmD Aggregate List effective {added.toISO} " ++
            s!"(application_date={appIso}); it was not on the previous list, so its graduates were not eligible " ++
            "under TTPS Categories B/C or QMAS General Points Test Academic Qualifications."
        ⟨appIso, matchedEn, matchedZh, some false, some false,
          some (addedReason added), some (addedReason added), some w, some w⟩
      else
      let ttpsOk := inst.ttpsBachelorEligible
      let qmasOk := inst.qmasPostgradEligible
      let ttpsReason :=
        if !ttpsOk then some "qmas_postgrad_only_not_on_ttps_bachelor_list" else none
      let ttpsWarn :=
        if !ttpsOk then
          some (
            s!"{inst.nameEn} appears only on the QMAS postgraduate MBA Aggregate List and is not on " ++
              "the TTPS Aggregate List for Category B/C bachelor-degree applications."
          )
        else
          none
      let qmasReason :=
        if !qmasOk then some "not_on_immd_aggregate_list" else none
      ⟨appIso, matchedEn, matchedZh, some ttpsOk, some qmasOk, ttpsReason, qmasReason, ttpsWarn, none⟩
    | none =>
      match uniClean with
      | some _ =>
        ⟨appIso, none, none, some false, some false,
          some "not_on_immd_aggregate_list", some "not_on_immd_aggregate_list", none, none⟩
      | none =>
        ⟨appIso, none, none, none, none, none, none, none, none⟩

/-! ## TTPS & QMAS Visa Evaluation with University Resolution (`evalVisaWithUni`) -/

/-- Supported talent visa schemes in `evalVisaWithUni`. -/
inductive VisaScheme where
  | ttps
  | qmas
  deriving Repr, DecidableEq

/-- All-false 12-criterion QMAS General Points Test record. -/
def emptyQmasCriteria12 : QmasCriteria12 :=
  ⟨false, false, false, false, false, false, false, false, false, false, false, false⟩

/-- Clear QMAS General Points Test academic criteria `(2)` and `(3)` when institution is ineligible. -/
def clearAcademicCriteria (q : QmasCriteria12) : QmasCriteria12 :=
  { q with
     c2_eligibleTopUniversityMasterOrDoctor := false,
     c3_eligibleTopUniversityStemFocus := false }

/-- Decode a 12-bit integer mask (`0..4095`, bit `i = flags[i]`) into `QmasCriteria12`. -/
def qmasCriteriaFromMask (mask : Nat) : QmasCriteria12 :=
  let bit (k : Nat) : Bool := ((mask >>> k) &&& 1) == 1
  ⟨bit 0, bit 1, bit 2, bit 3, bit 4, bit 5, bit 6, bit 7, bit 8, bit 9, bit 10, bit 11⟩

/-- Unified TTPS / QMAS evaluation receipt with resolved university metadata. -/
structure VisaUniEvalResult where
  scheme : VisaScheme
  ruleId : String
  regimeApplied : String
  applicationDateUsed : String
  eligible : Bool
  ttpsOutcome : TtpsOutcome
  category : String
  initialStayMonths : Nat
  criteriaMet : Nat
  criteriaRequired : Nat
  universityVerified : Bool
  ttpsBachelorInstitutionEligible : Bool
  qmasPostgradInstitutionEligible : Bool
  matchedUniversityEn : Option String
  matchedUniversityZh : Option String
  universityExclusionReason : Option String
  qmasAcademicCriteriaOverridden : Bool
  staleWeightWarning : Option String

/--
  Evaluate TTPS or QMAS eligibility given a resolved `UniversityResolution`, matching
  `eval_visa(..., university_resolution=res)` in `hk_rules_mcp/engine.py`.
-/
def evalVisaWithUni
    (scheme : VisaScheme)
    (res : UniversityResolution)
    (annualIncomeCents : Cents := 0)
    (hasEligibleUniBachelor : Bool := false)
    (graduatedWithin5Years : Bool := false)
    (workExpYears : Nat := 0)
    (qmasPrereqsMet : Bool := true)
    (qmasCriteria : QmasCriteria12 := emptyQmasCriteria12) :
    VisaUniEvalResult :=
  match scheme with
  | .ttps =>
    let effHasUni :=
      match res.ttpsBachelorInstitutionEligible with
      | some b => b
      | none => hasEligibleUniBachelor
    let out := evalTtps annualIncomeCents effHasUni graduatedWithin5Years workExpYears
    let (elig, cat, months) :=
      match out with
      | .categoryA_36Months => (true, "Category A", 36)
      | .categoryB_24Months => (true, "Category B", 24)
      | .categoryC_24MonthsQuotaSubject => (true, "Category C (annual quota applies)", 24)
      | .ineligible => (false, "Ineligible", 0)
    let qmasInstOk :=
      match res.qmasPostgradInstitutionEligible with
      | some b => b
      | none => false
    ⟨.ttps,
      "immd.ttps.eligibility",
      "ImmD Top Talent Pass Scheme (Cat A HK$2.5M 36m / Cat B & C 24m + Aggregate List & branch-arm verification)",
      res.applicationDateUsed,
      elig, out, cat, months, 0, 0,
      effHasUni, effHasUni, qmasInstOk,
      res.matchedUniversityEn, res.matchedUniversityZh,
      res.ttpsExclusionReason, false, res.ttpsWarning⟩
  | .qmas =>
    let isIneligibleUni := res.qmasPostgradInstitutionEligible == some false
    let effCriteria := if isIneligibleUni then clearAcademicCriteria qmasCriteria else qmasCriteria
    let overridden :=
      isIneligibleUni &&
        (qmasCriteria.c2_eligibleTopUniversityMasterOrDoctor ||
          qmasCriteria.c3_eligibleTopUniversityStemFocus)
    let (elig, score) := evalQmasEligible qmasPrereqsMet true true true effCriteria
    let qmasVer :=
      match res.qmasPostgradInstitutionEligible with
      | some b => b
      | none => true
    let qmasInstOk :=
      match res.qmasPostgradInstitutionEligible with
      | some b => b
      | none => false
    let ttpsInstOk :=
      match res.ttpsBachelorInstitutionEligible with
      | some b => b
      | none => false
    let qmasWarn :=
      match res.qmasWarning with
      | some w => some w
      | none =>
        if overridden then
          some (
            "QMAS General Points Test Academic Qualifications Criteria (2)/(3) overridden to False " ++
              "because the specified institution is not on the ImmD QMAS Aggregate List."
          )
        else
          none
    ⟨.qmas,
      "immd.qmas.gpt12",
      "ImmD Enhanced QMAS General Points Test (6-of-12 criteria threshold + Aggregate List & branch-arm verification)",
      res.applicationDateUsed,
      elig, .ineligible, "", 0, score, 6,
      qmasVer, ttpsInstOk, qmasInstOk,
      res.matchedUniversityEn, res.matchedUniversityZh,
      res.qmasExclusionReason, overridden, qmasWarn⟩

/-! ## Formal Proofs (Exact 5 Public Theorems) -/

private def subsetPred (inst : InstitutionEntry) : Bool :=
  !inst.ttpsBachelorEligible || inst.qmasPostgradEligible

/--
  Theorem 1 (`snapshot_partition_invariants`):
  Verifies the exact 2027 ImmD Aggregate List snapshot counts (`203` active, `197` TTPS bachelor-eligible,
  `203` QMAS postgraduate-eligible, `10` delisted on `2026-01-01` or `2027-01-01`) and that every TTPS-eligible
  institution is also QMAS-eligible.
-/
theorem snapshot_partition_invariants :
    activeInstitutions.length = 203 ∧
      (activeInstitutions.filter (·.ttpsBachelorEligible)).length = 197 ∧
      (activeInstitutions.filter (·.qmasPostgradEligible)).length = 203 ∧
      delistedInstitutions.length = 10 ∧
      (∀ inst ∈ activeInstitutions, inst.ttpsBachelorEligible = true → inst.qmasPostgradEligible = true) := by
  have hL1 : activeChunk1.length = 51 := rfl
  have hL2 : activeChunk2.length = 51 := rfl
  have hL3 : activeChunk3.length = 51 := rfl
  have hL4 : activeChunk4.length = 50 := rfl
  have hT1 : (activeChunk1.filter (·.ttpsBachelorEligible)).length = 50 := rfl
  have hT2 : (activeChunk2.filter (·.ttpsBachelorEligible)).length = 48 := rfl
  have hT3 : (activeChunk3.filter (·.ttpsBachelorEligible)).length = 49 := rfl
  have hT4 : (activeChunk4.filter (·.ttpsBachelorEligible)).length = 50 := rfl
  have hQ1 : (activeChunk1.filter (·.qmasPostgradEligible)).length = 51 := rfl
  have hQ2 : (activeChunk2.filter (·.qmasPostgradEligible)).length = 51 := rfl
  have hQ3 : (activeChunk3.filter (·.qmasPostgradEligible)).length = 51 := rfl
  have hQ4 : (activeChunk4.filter (·.qmasPostgradEligible)).length = 50 := rfl
  have hS1 : activeChunk1.all subsetPred = true := rfl
  have hS2 : activeChunk2.all subsetPred = true := rfl
  have hS3 : activeChunk3.all subsetPred = true := rfl
  have hS4 : activeChunk4.all subsetPred = true := rfl
  refine ⟨?_, ?_, ?_, rfl, ?_⟩
  · unfold activeInstitutions
    rw [List.length_append, List.length_append, List.length_append, hL1, hL2, hL3, hL4]
  · unfold activeInstitutions
    rw [List.filter_append, List.filter_append, List.filter_append,
        List.length_append, List.length_append, List.length_append, hT1, hT2, hT3, hT4]
  · unfold activeInstitutions
    rw [List.filter_append, List.filter_append, List.filter_append,
        List.length_append, List.length_append, List.length_append, hQ1, hQ2, hQ3, hQ4]
  · intro inst hMem hTtps
    unfold activeInstitutions at hMem
    rw [List.mem_append, List.mem_append, List.mem_append] at hMem
    have hPred : subsetPred inst = true := by
      rcases hMem with ((h1 | h2) | h3) | h4
      · exact (List.all_eq_true.mp hS1) inst h1
      · exact (List.all_eq_true.mp hS2) inst h2
      · exact (List.all_eq_true.mp hS3) inst h3
      · exact (List.all_eq_true.mp hS4) inst h4
    unfold subsetPred at hPred
    rw [hTtps] at hPred
    exact hPred

/--
  Theorem 2 (`honorary_and_branch_exclusions_override_active_match`):
  Proves that honorary-degree detection takes strict precedence over continuing-education / branch-arm
  detection, and whenever either honorary or continuing-education / branch-arm disqualification fires,
  both `ttpsBachelorInstitutionEligible` and `qmasPostgradInstitutionEligible` evaluate to `some false`
  regardless of whether `universityName` matches an active-list university.
-/
theorem honorary_and_branch_exclusions_override_active_match
    (universityName : Option String)
    (unitText : String)
    (isBranch : Bool)
    (appDate : YMD) :
    let resUnit := resolveImmdUniversity universityName (some unitText) isBranch appDate
    let resFlag := resolveImmdUniversity universityName none true appDate
    (matchesHonoraryDisqualifier unitText = true →
      detectImmdArmDisqualifier unitText = some .honoraryQualificationExcluded ∧
        resUnit.ttpsBachelorInstitutionEligible = some false ∧
        resUnit.qmasPostgradInstitutionEligible = some false ∧
        resUnit.ttpsExclusionReason = some "honorary_qualification_excluded" ∧
        resUnit.qmasExclusionReason = some "honorary_qualification_excluded") ∧
    (matchesHonoraryDisqualifier unitText = false →
      matchesBranchOrContEdDisqualifier unitText = true →
      detectImmdArmDisqualifier unitText = some .continuingEdOrBranchArmExcluded ∧
        resUnit.ttpsBachelorInstitutionEligible = some false ∧
        resUnit.qmasPostgradInstitutionEligible = some false ∧
        resUnit.ttpsExclusionReason = some "continuing_ed_or_branch_arm_excluded" ∧
        resUnit.qmasExclusionReason = some "continuing_ed_or_branch_arm_excluded") ∧
    (resFlag.ttpsBachelorInstitutionEligible = some false ∧
      resFlag.qmasPostgradInstitutionEligible = some false ∧
      resFlag.ttpsExclusionReason = some "continuing_ed_or_branch_arm_excluded" ∧
      resFlag.qmasExclusionReason = some "continuing_ed_or_branch_arm_excluded") := by
  dsimp only []
  refine ⟨?_, ?_, ?_⟩
  · intro hHon
    have hDet : detectImmdArmDisqualifier unitText = some .honoraryQualificationExcluded := by
      unfold detectImmdArmDisqualifier
      simp [hHon]
    refine ⟨hDet, ?_⟩
    unfold resolveImmdUniversity
    simp [hDet, ArmDisqualifier.toReason]
  · intro hNoHon hBr
    have hDet : detectImmdArmDisqualifier unitText = some .continuingEdOrBranchArmExcluded := by
      unfold detectImmdArmDisqualifier
      simp [hNoHon, hBr]
    refine ⟨hDet, ?_⟩
    unfold resolveImmdUniversity
    simp [hDet, ArmDisqualifier.toReason]
  · unfold resolveImmdUniversity
    simp [ArmDisqualifier.toReason]



private theorem delisted_gate_for_entry
    (d : DelistedInstitutionEntry)
    (appDate : YMD)
    (hClean : cleanQueryInput d.nameEn = some d.nameEn)
    (hLookup : lookupImmdInstitution d.nameEn = some (.delisted d)) :
    let res := resolveImmdUniversity (some d.nameEn) none false appDate
    res.matchedUniversityEn = some d.nameEn ∧
      (appDate.toKey < d.delistedEffectiveDate.toKey →
        res.ttpsBachelorInstitutionEligible = some d.wasTtpsBachelorEligible ∧
          res.qmasPostgradInstitutionEligible = some d.wasQmasPostgradEligible ∧
          res.ttpsExclusionReason = none ∧
          res.qmasExclusionReason = none) ∧
      (appDate.toKey ≥ d.delistedEffectiveDate.toKey →
        res.ttpsBachelorInstitutionEligible = some false ∧
          res.qmasPostgradInstitutionEligible = some false ∧
          res.ttpsExclusionReason = some (delistedReason d.delistedEffectiveDate) ∧
          res.qmasExclusionReason = some (delistedReason d.delistedEffectiveDate)) := by
  dsimp only []
  unfold resolveImmdUniversity
  simp only [hClean, hLookup]
  refine ⟨?_, ?_, ?_⟩
  · by_cases hGe : appDate.toKey ≥ d.delistedEffectiveDate.toKey <;> simp [hGe]
  · intro hLt
    have hNotGe : ¬ (appDate.toKey ≥ d.delistedEffectiveDate.toKey) := by omega
    simp [hNotGe]
  · intro hGe
    simp [hGe]

/--
  Theorem 3 (`delisting_date_gate_soundness`):
  For any of the 10 delisted institutions without arm/honorary disqualifiers, an application before the
  institution's own delisting date gets its former list flags (TTPS and QMAS, all `true`), whereas an
  application on or after that date yields `(some false, some false)` with that date's exclusion reason.
  `4` institutions left on `2026-01-01` and `6` on `2027-01-01`.
-/
theorem delisting_date_gate_soundness :
    (∀ d ∈ delistedInstitutions, ∀ appDate : YMD,
      let res := resolveImmdUniversity (some d.nameEn) none false appDate
      res.matchedUniversityEn = some d.nameEn ∧
        (appDate.toKey < d.delistedEffectiveDate.toKey →
          res.ttpsBachelorInstitutionEligible = some d.wasTtpsBachelorEligible ∧
            res.qmasPostgradInstitutionEligible = some d.wasQmasPostgradEligible ∧
            res.ttpsExclusionReason = none ∧
            res.qmasExclusionReason = none) ∧
        (appDate.toKey ≥ d.delistedEffectiveDate.toKey →
          res.ttpsBachelorInstitutionEligible = some false ∧
            res.qmasPostgradInstitutionEligible = some false ∧
            res.ttpsExclusionReason = some (delistedReason d.delistedEffectiveDate) ∧
            res.qmasExclusionReason = some (delistedReason d.delistedEffectiveDate))) ∧
      (∀ d ∈ delistedInstitutions, d.wasTtpsBachelorEligible = true ∧ d.wasQmasPostgradEligible = true) ∧
      (delistedInstitutions.filter (·.delistedEffectiveDate == ⟨2026, 1, 1⟩)).length = 4 ∧
      (delistedInstitutions.filter (·.delistedEffectiveDate == ⟨2027, 1, 1⟩)).length = 6 := by
  refine ⟨?_, by decide +kernel, by decide +kernel, by decide +kernel⟩
  intro d hMem appDate
  simp only [delistedInstitutions, List.mem_cons, List.not_mem_nil, or_false] at hMem
  rcases hMem with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
  · exact delisted_gate_for_entry delistedInst0 appDate rfl rfl
  · exact delisted_gate_for_entry delistedInst1 appDate rfl rfl
  · exact delisted_gate_for_entry delistedInst2 appDate rfl rfl
  · exact delisted_gate_for_entry delistedInst3 appDate rfl rfl
  · exact delisted_gate_for_entry delistedInst4 appDate rfl rfl
  · exact delisted_gate_for_entry delistedInst5 appDate rfl rfl
  · exact delisted_gate_for_entry delistedInst6 appDate rfl rfl
  · exact delisted_gate_for_entry delistedInst7 appDate rfl rfl
  · exact delisted_gate_for_entry delistedInst8 appDate rfl rfl
  · exact delisted_gate_for_entry delistedInst9 appDate rfl rfl

/-- `query` (an official name, Chinese name or alias) resolves to the active-list entry `inst`. -/
def ResolvesToActive (query : String) (inst : InstitutionEntry) : Prop :=
  ∃ u, cleanQueryInput query = some u ∧ lookupImmdInstitution u = some (.active inst)

/-- Number of TTPS-eligible institutions on the list in force on `appDate`. -/
def ttpsListCountOn (appDate : YMD) : Nat :=
  (activeInstitutions.filter (fun i => i.ttpsBachelorEligible && !i.notYetListed appDate)).length +
    (delistedInstitutions.filter
      (fun d => d.wasTtpsBachelorEligible && decide (appDate.toKey < d.delistedEffectiveDate.toKey))).length

/-- Number of QMAS-eligible institutions on the list in force on `appDate`. -/
def qmasListCountOn (appDate : YMD) : Nat :=
  (activeInstitutions.filter (fun i => i.qmasPostgradEligible && !i.notYetListed appDate)).length +
    (delistedInstitutions.filter
      (fun d => d.wasQmasPostgradEligible && decide (appDate.toKey < d.delistedEffectiveDate.toKey))).length

/--
  Theorem 4 (`listing_date_gate_soundness`):
  For any query that resolves to an active-list institution, without arm/honorary disqualifiers:
  an application before the institution's own listing date yields `(some false, some false)` with that date's
  exclusion reason; in every other case the result is the institution's own list flags. `5` institutions
  joined on `2026-01-01` and `3` on `2027-01-01`. The TTPS lists so derived have the sizes the Government
  published: `199` for 2025, `200` for 2026 and `197` for 2027 (QMAS PDFs: `206` for 2026, `203` for 2027).
-/
theorem listing_date_gate_soundness :
    (∀ (query : String) (inst : InstitutionEntry) (appDate : YMD), ResolvesToActive query inst →
      let res := resolveImmdUniversity (some query) none false appDate
      res.matchedUniversityEn = some inst.nameEn ∧
        (∀ added : YMD, inst.addedEffectiveDate = some added → appDate.toKey < added.toKey →
          res.ttpsBachelorInstitutionEligible = some false ∧
            res.qmasPostgradInstitutionEligible = some false ∧
            res.ttpsExclusionReason = some (addedReason added) ∧
            res.qmasExclusionReason = some (addedReason added)) ∧
        ((∀ added : YMD, inst.addedEffectiveDate = some added → appDate.toKey ≥ added.toKey) →
          res.ttpsBachelorInstitutionEligible = some inst.ttpsBachelorEligible ∧
            res.qmasPostgradInstitutionEligible = some inst.qmasPostgradEligible)) ∧
      (activeInstitutions.filter (·.addedEffectiveDate == some ⟨2026, 1, 1⟩)).length = 5 ∧
      (activeInstitutions.filter (·.addedEffectiveDate == some ⟨2027, 1, 1⟩)).length = 3 ∧
      ttpsListCountOn ⟨2025, 12, 31⟩ = 199 ∧
      ttpsListCountOn ⟨2026, 1, 1⟩ = 200 ∧ ttpsListCountOn ⟨2026, 12, 31⟩ = 200 ∧
      ttpsListCountOn ⟨2027, 1, 1⟩ = 197 ∧
      qmasListCountOn ⟨2026, 12, 31⟩ = 206 ∧ qmasListCountOn ⟨2027, 1, 1⟩ = 203 := by
  refine ⟨?_, by decide +kernel, by decide +kernel, by decide +kernel, by decide +kernel, by decide +kernel,
    by decide +kernel, by decide +kernel, by decide +kernel⟩
  intro query inst appDate ⟨u, hClean, hLookup⟩
  dsimp only []
  unfold resolveImmdUniversity
  simp only [hClean, hLookup]
  refine ⟨?_, ?_, ?_⟩
  · by_cases hGate : inst.notYetListed appDate = true <;> simp [hGate]
  · intro added hAdded hLt
    have hGate : inst.notYetListed appDate = true := by
      simp [InstitutionEntry.notYetListed, hAdded, hLt]
    simp [hGate, hAdded]
  · intro hListed
    have hGate : inst.notYetListed appDate = false := by
      unfold InstitutionEntry.notYetListed
      cases hAdded : inst.addedEffectiveDate with
      | none => rfl
      | some added =>
        have hGe := hListed added hAdded
        have hNotLt : ¬ (appDate.toKey < added.toKey) := by omega
        simp [hNotLt]
    simp [hGate]

private theorem clearAcademicCriteria_metCount_le (q : QmasCriteria12) :
    (clearAcademicCriteria q).metCount ≤ q.metCount := by
  cases q with
  | mk c1 c2 c3 c4 c5 c6 c7 c8 c9 c10 c11 c12 =>
    unfold clearAcademicCriteria QmasCriteria12.metCount
    dsimp
    cases c2 <;> cases c3
    · exact Nat.le_refl _
    · change _ + 0 + 0 + _ + _ + _ + _ + _ + _ + _ + _ + _ ≤ _ + 0 + 1 + _ + _ + _ + _ + _ + _ + _ + _ + _
      omega
    · change _ + 0 + 0 + _ + _ + _ + _ + _ + _ + _ + _ + _ ≤ _ + 1 + 0 + _ + _ + _ + _ + _ + _ + _ + _ + _
      omega
    · change _ + 0 + 0 + _ + _ + _ + _ + _ + _ + _ + _ + _ ≤ _ + 1 + 1 + _ + _ + _ + _ + _ + _ + _ + _ + _
      omega

/--
  Theorem 5 (`qmas_ineligible_uni_clears_c2_c3_and_ttps_catA_invariance`):
  Clearing QMAS academic criteria `c2` and `c3` to `false` never increases `QmasCriteria12.metCount`,
  while TTPS Category A (`annualIncomeCents ≥ 250000000`) always yields `.categoryA_36Months`
  (`eligible = true`, `category = "Category A"`, `initialStayMonths = 36`) even when
  `ttpsBachelorInstitutionEligible = some false`.
-/
theorem qmas_ineligible_uni_clears_c2_c3_and_ttps_catA_invariance
    (q : QmasCriteria12)
    (res : UniversityResolution)
    (annualIncomeCents : Cents)
    (hasUni grad5y qmasPrereqs : Bool)
    (workExp : Nat) :
    (clearAcademicCriteria q).metCount ≤ q.metCount ∧
      (res.qmasPostgradInstitutionEligible = some false →
        (evalVisaWithUni .qmas res 0 false false 0 qmasPrereqs q).criteriaMet =
          (clearAcademicCriteria q).metCount ∧
        (evalVisaWithUni .qmas res 0 false false 0 qmasPrereqs q).criteriaMet ≤ q.metCount) ∧
      (annualIncomeCents ≥ 250000000 →
        res.ttpsBachelorInstitutionEligible = some false →
        let out := evalVisaWithUni .ttps res annualIncomeCents hasUni grad5y workExp
        out.ttpsOutcome = .categoryA_36Months ∧
          out.eligible = true ∧
          out.category = "Category A" ∧
          out.initialStayMonths = 36) := by
  have hClearLe := clearAcademicCriteria_metCount_le q
  refine ⟨hClearLe, ?_, ?_⟩
  · intro hQmasFalse
    unfold evalVisaWithUni evalQmasEligible
    simp [hQmasFalse, hClearLe]
  · intro hIncome _hTtpsFalse
    dsimp only []
    unfold evalVisaWithUni evalTtps
    simp [hIncome]

/-! ## CLI & Proof-Carrying Receipt JSON Serializer (`evalVisaUniCli`) -/

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def parseNatStrict (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseBool01Strict (label s : String) : Except String Bool :=
  match s.trimAscii.toString with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"Invalid 0/1 flag for {label}: {s}"

private def parseBranchFlagStrict (s : String) : Except String Bool :=
  match s.trimAscii.toString with
  | "0" | "false" | "False" => .ok false
  | "1" | "true" | "True" => .ok true
  | _ => .error s!"Invalid boolean flag for is_continuing_ed_or_branch_arm: {s}"

private def parseAppDateStrict (s : String) : Except String YMD :=
  let t := s.trimAscii.toString
  if t == "none" || t == "-" then
    .ok immdDefaultApplicationDate
  else
    match parseISO t with
    | some d => .ok d
    | none => .error s!"Invalid YYYY-MM-DD date for application_date: {s}"

private def parseOptImmdTextArg (fieldName raw : String) : Except String (Option String) :=
  let tAscii := raw.trimAscii.toString
  if tAscii == "none" || tAscii == "-" then
    .ok none
  else if raw.toList.any (fun c => c.val < 32) then
    .error s!"Field '{fieldName}' must not contain control characters."
  else
    let stripped := stripUnicode raw
    let len := stripped.toList.length
    if len == 0 || len > 256 then
      .error s!"Field '{fieldName}' must be a non-empty string of at most 256 characters."
    else
      .ok (some stripped)

private def ttpsUniLeanTheorems : List String := [
  "HKRules.Rules.ImmD.TalentVisas.ttps_catA_grants_36m_without_degree",
  "HKRules.Rules.ImmD.EligibleUniversities.snapshot_partition_invariants",
  "HKRules.Rules.ImmD.EligibleUniversities.honorary_and_branch_exclusions_override_active_match",
  "HKRules.Rules.ImmD.EligibleUniversities.delisting_date_gate_soundness",
  "HKRules.Rules.ImmD.EligibleUniversities.listing_date_gate_soundness",
  "HKRules.Rules.ImmD.EligibleUniversities.qmas_ineligible_uni_clears_c2_c3_and_ttps_catA_invariance"
]

private def qmasUniLeanTheorems : List String := [
  "HKRules.Rules.ImmD.TalentVisas.qmas_score_bounded",
  "HKRules.Rules.ImmD.EligibleUniversities.snapshot_partition_invariants",
  "HKRules.Rules.ImmD.EligibleUniversities.honorary_and_branch_exclusions_override_active_match",
  "HKRules.Rules.ImmD.EligibleUniversities.delisting_date_gate_soundness",
  "HKRules.Rules.ImmD.EligibleUniversities.listing_date_gate_soundness",
  "HKRules.Rules.ImmD.EligibleUniversities.qmas_ineligible_uni_clears_c2_c3_and_ttps_catA_invariance"
]

/--
  CLI entry point for `hk-rules visa-uni <scheme> <uni_name_or_none> <unit_or_none> <is_branch_flag> <app_date_iso> <a> <b> <c> <d>`.
-/
def evalVisaUniCli
    (schemeStr uniStr unitStr branchFlagStr appDateStr aStr bStr cStr dStr : String) :
    Except String String := do
  let schemeTrim := schemeStr.trimAscii.toString
  let scheme ←
    if schemeTrim == "ttps" then
      .ok VisaScheme.ttps
    else if schemeTrim == "qmas" then
      .ok VisaScheme.qmas
    else
      .error s!"Unsupported visa scheme: {schemeStr}"
  let uniOpt ← parseOptImmdTextArg "university_name" uniStr
  let unitOpt ← parseOptImmdTextArg "awarding_unit_or_campus" unitStr
  let isBranch ← parseBranchFlagStrict branchFlagStr
  let appDate ← parseAppDateStrict appDateStr
  let uniRes := resolveImmdUniversity uniOpt unitOpt isBranch appDate
  match scheme with
  | .ttps =>
    let annualIncomeCents ← parseNatStrict "annual_income_cents" aStr
    let hasUni ← parseBool01Strict "has_eligible_uni_bachelor" bStr
    let grad5y ← parseBool01Strict "graduated_within_5_years" cStr
    let workExpYears ← parseNatStrict "work_experience_years" dStr
    let r := evalVisaWithUni .ttps uniRes annualIncomeCents hasUni grad5y workExpYears
    let baseFields : List (String × String) := [
      ("ok", jBool true),
      ("rule_id", jStr r.ruleId),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("regime_applied", jStr r.regimeApplied),
      ("application_date_used", jStr r.applicationDateUsed),
      ("eligible", jBool r.eligible),
      ("category", jStr r.category),
      ("initial_stay_months", jNat r.initialStayMonths),
      ("university_verified", jBool r.universityVerified),
      ("ttps_bachelor_institution_eligible", jBool r.ttpsBachelorInstitutionEligible),
      ("qmas_postgrad_institution_eligible", jBool r.qmasPostgradInstitutionEligible),
      ("matched_university_en", jOptStr r.matchedUniversityEn),
      ("matched_university_zh", jOptStr r.matchedUniversityZh),
      ("university_exclusion_reason", jOptStr r.universityExclusionReason),
      ("lean_theorems", jArr (ttpsUniLeanTheorems.map jStr))
    ]
    let fullFields :=
      match r.staleWeightWarning with
      | some w => baseFields ++ [("stale_weight_warning", jStr w)]
      | none => baseFields
    .ok (jObj fullFields)
  | .qmas =>
    let prereqsMet ← parseBool01Strict "qmas_prerequisites_all_met" aStr
    let mask ← parseNatStrict "qmas_12bit_mask" bStr
    if mask > 4095 then
      .error s!"qmas_12bit_mask out of range (expected 0..4095): {mask}"
    else
      let _ ← parseNatStrict "c_param" cStr
      let _ ← parseNatStrict "d_param" dStr
      let q := qmasCriteriaFromMask mask
      let r := evalVisaWithUni .qmas uniRes 0 false false 0 prereqsMet q
      let baseFields : List (String × String) := [
        ("ok", jBool true),
        ("rule_id", jStr r.ruleId),
        ("verification_tier", jStr "tier3_lean4_proved"),
        ("regime_applied", jStr r.regimeApplied),
        ("application_date_used", jStr r.applicationDateUsed),
        ("eligible", jBool r.eligible),
        ("criteria_met", jNat r.criteriaMet),
        ("criteria_required", jNat r.criteriaRequired),
        ("university_verified", jBool r.universityVerified),
        ("qmas_postgrad_institution_eligible", jBool r.qmasPostgradInstitutionEligible),
        ("ttps_bachelor_institution_eligible", jBool r.ttpsBachelorInstitutionEligible),
        ("matched_university_en", jOptStr r.matchedUniversityEn),
        ("matched_university_zh", jOptStr r.matchedUniversityZh),
        ("university_exclusion_reason", jOptStr r.universityExclusionReason),
        ("qmas_academic_criteria_overridden", jBool r.qmasAcademicCriteriaOverridden),
        ("lean_theorems", jArr (qmasUniLeanTheorems.map jStr))
      ]
      let fullFields :=
        match r.staleWeightWarning with
        | some w => baseFields ++ [("stale_weight_warning", jStr w)]
        | none => baseFields
      .ok (jObj fullFields)

end HKRules.Rules.ImmD.EligibleUniversities
