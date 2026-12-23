/-
  HKRules.Rules.ImmD.EligibleUniversities
  Issue #77 (`immd_unis`): Pure Lean 4.36.0 formalization of the Hong Kong Immigration
  Department (ImmD) TTPS & QMAS Aggregate Lists (206 active + 4 delisted effective 2026-01-01),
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

/-! ## Catalog Data Structures & Official 2026 Snapshot -/

/-- Active institution entry on the ImmD TTPS / QMAS Aggregate Lists (`206` total). -/
structure InstitutionEntry where
  nameEn : String
  nameZh : Option String := none
  countryOrTerritoryEn : String
  ttpsBachelorEligible : Bool
  qmasPostgradEligible : Bool
  added2026 : Bool

/-- Historical institution removed from the ImmD Aggregate Lists (`4` removed effective 2026-01-01). -/
structure DelistedInstitutionEntry where
  nameEn : String
  countryOrTerritoryEn : String
  delistedEffectiveDate : YMD
  pre2026TtpsBachelorEligible : Bool
  pre2026QmasPostgradEligible : Bool

/-- Effective date (`2026-01-01`) of the 5 additions to and 4 removals from the ImmD Aggregate List. -/
def immdDelistingCutoff : YMD := ⟨2026, 1, 1⟩

/-- Default application date (`2026-12-13`) matching `resolve_immd_university` in `hk_rules_mcp/engine.py`. -/
def immdDefaultApplicationDate : YMD := ⟨2026, 12, 13⟩

private def activeChunk1 : List InstitutionEntry := [
  ⟨"Universidad de Buenos Aires (UBA)", none, "Argentina", true, true, false⟩,
  ⟨"University of Melbourne", none, "Australia", true, true, false⟩,
  ⟨"University of Sydney", none, "Australia", true, true, false⟩,
  ⟨"The University of Queensland", none, "Australia", true, true, false⟩,
  ⟨"Monash University", none, "Australia", true, true, false⟩,
  ⟨"Australian National University", none, "Australia", true, true, false⟩,
  ⟨"University of New South Wales", none, "Australia", true, true, false⟩,
  ⟨"The University of Western Australia", none, "Australia", true, true, false⟩,
  ⟨"University of Adelaide", none, "Australia", true, true, false⟩,
  ⟨"University of Technology Sydney", none, "Australia", true, true, false⟩,
  ⟨"Adelaide University", none, "Australia", true, true, true⟩,
  ⟨"University of Vienna", none, "Austria", true, true, true⟩,
  ⟨"KU Leuven", none, "Belgium", true, true, false⟩,
  ⟨"Ghent University", none, "Belgium", true, true, false⟩,
  ⟨"University of São Paulo", none, "Brazil", true, true, false⟩,
  ⟨"University of Toronto", none, "Canada", true, true, false⟩,
  ⟨"University of British Columbia", none, "Canada", true, true, false⟩,
  ⟨"McGill University", none, "Canada", true, true, false⟩,
  ⟨"McMaster University", none, "Canada", true, true, false⟩,
  ⟨"University of Montreal", none, "Canada", true, true, false⟩,
  ⟨"University of Alberta", none, "Canada", true, true, false⟩,
  ⟨"Pontificia Universidad Católica de Chile", none, "Chile", true, true, false⟩,
  ⟨"Tsinghua University", some "清華大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Peking University", some "北京大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Fudan University", some "復旦大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Zhejiang University", some "浙江大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Shanghai Jiao Tong University", some "上海交通大學", "Chinese Mainland", true, true, false⟩,
  ⟨"University of Science and Technology of China", some "中國科學技術大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Sun Yat-sen University", some "中山大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Nanjing University", some "南京大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Huazhong University of Science and Technology", some "華中科技大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Wuhan University", some "武漢大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Xi'an Jiaotong University", some "西安交通大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Harbin Institute of Technology", some "哈爾濱工業大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Central South University", some "中南大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Sichuan University", some "四川大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Beihang University", some "北京航空航天大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Southeast University", some "東南大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Beijing Institute of Technology", some "北京理工大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Tongji University", some "同濟大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Renmin University of China", some "中國人民大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Beijing Normal University", some "北京師範大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Nankai University", some "南開大學", "Chinese Mainland", true, true, false⟩,
  ⟨"Tianjin University", some "天津大學", "Chinese Mainland", true, true, false⟩,
  ⟨"China Europe International Business School (CEIBS)", some "中歐國際工商學院", "Chinese Mainland", false, true, false⟩,
  ⟨"University of Chinese Academy of Sciences", some "中國科學院大學", "Chinese Mainland", true, true, false⟩,
  ⟨"University of Copenhagen", none, "Denmark", true, true, false⟩,
  ⟨"Technical University of Denmark", none, "Denmark", true, true, false⟩,
  ⟨"Aarhus University", none, "Denmark", true, true, false⟩,
  ⟨"University of Helsinki", none, "Finland", true, true, false⟩,
  ⟨"Sorbonne University", none, "France", true, true, false⟩,
  ⟨"Université Paris Cité (formerly Université de Paris)", none, "France", true, true, false⟩
]

private def activeChunk2 : List InstitutionEntry := [
  ⟨"Université Paris-Saclay", none, "France", true, true, false⟩,
  ⟨"Université PSL", none, "France", true, true, false⟩,
  ⟨"Institut Polytechnique de Paris", none, "France", true, true, false⟩,
  ⟨"INSEAD", none, "France", false, true, false⟩,
  ⟨"HEC Paris", none, "France", false, true, false⟩,
  ⟨"Ludwig-Maximilians-Universität München", none, "Germany", true, true, false⟩,
  ⟨"Heidelberg University", none, "Germany", true, true, false⟩,
  ⟨"Technical University of Munich", none, "Germany", true, true, false⟩,
  ⟨"Humboldt-Universität zu Berlin", none, "Germany", true, true, false⟩,
  ⟨"Freie Universität Berlin", none, "Germany", true, true, false⟩,
  ⟨"RWTH Aachen University", none, "Germany", true, true, false⟩,
  ⟨"University of Tübingen", none, "Germany", true, true, false⟩,
  ⟨"Charité - Universitätsmedizin Berlin", none, "Germany", true, true, false⟩,
  ⟨"University of Bonn", none, "Germany", true, true, false⟩,
  ⟨"Karlsruhe Institute of Technology (KIT)", none, "Germany", true, true, true⟩,
  ⟨"University of Hong Kong", some "香港大學", "Hong Kong SAR", true, true, false⟩,
  ⟨"Chinese University of Hong Kong", some "香港中文大學", "Hong Kong SAR", true, true, false⟩,
  ⟨"The Hong Kong University of Science and Technology", some "香港科技大學", "Hong Kong SAR", true, true, false⟩,
  ⟨"City University of Hong Kong", some "香港城市大學", "Hong Kong SAR", true, true, false⟩,
  ⟨"Hong Kong Polytechnic University", some "香港理工大學", "Hong Kong SAR", true, true, false⟩,
  ⟨"Trinity College Dublin, The University of Dublin", none, "Ireland", true, true, false⟩,
  ⟨"Weizmann Institute of Science", none, "Israel", true, true, false⟩,
  ⟨"Technion-Israel Institute of Technology", none, "Israel", true, true, false⟩,
  ⟨"The Hebrew University of Jerusalem", none, "Israel", true, true, false⟩,
  ⟨"SDA Bocconi School of Management", none, "Italy", false, true, false⟩,
  ⟨"Politecnico di Milano", none, "Italy", true, true, true⟩,
  ⟨"The University of Tokyo", none, "Japan", true, true, false⟩,
  ⟨"Kyoto University", none, "Japan", true, true, false⟩,
  ⟨"Tokyo Institute of Technology (Tokyo Tech)", none, "Japan", true, true, false⟩,
  ⟨"Osaka University", none, "Japan", true, true, false⟩,
  ⟨"Tohoku University", none, "Japan", true, true, false⟩,
  ⟨"Nagoya University", none, "Japan", true, true, false⟩,
  ⟨"Universiti Malaya (UM)", none, "Malaysia", true, true, false⟩,
  ⟨"Universidad Nacional Autónoma de México (UNAM)", none, "Mexico", true, true, false⟩,
  ⟨"University of Amsterdam", none, "Netherlands", true, true, false⟩,
  ⟨"Utrecht University", none, "Netherlands", true, true, false⟩,
  ⟨"Erasmus University Rotterdam", none, "Netherlands", true, true, false⟩,
  ⟨"Wageningen University & Research", none, "Netherlands", true, true, false⟩,
  ⟨"Vrije Universiteit Amsterdam", none, "Netherlands", true, true, false⟩,
  ⟨"Leiden University", none, "Netherlands", true, true, false⟩,
  ⟨"University of Groningen", none, "Netherlands", true, true, false⟩,
  ⟨"Delft University of Technology", none, "Netherlands", true, true, false⟩,
  ⟨"Hotelschool The Hague", none, "Netherlands", true, true, false⟩,
  ⟨"The University of Auckland", none, "New Zealand", true, true, false⟩,
  ⟨"University of Oslo", none, "Norway", true, true, false⟩,
  ⟨"Lomonosov Moscow State University", none, "Russia", true, true, false⟩,
  ⟨"King Abdulaziz University", none, "Saudi Arabia", true, true, false⟩,
  ⟨"King Abdullah University of Science and Technology", none, "Saudi Arabia", true, true, false⟩,
  ⟨"King Saud University", none, "Saudi Arabia", true, true, false⟩,
  ⟨"King Fahd University of Petroleum & Minerals", none, "Saudi Arabia", true, true, true⟩,
  ⟨"National University of Singapore", none, "Singapore", true, true, false⟩,
  ⟨"Nanyang Technological University, Singapore", none, "Singapore", true, true, false⟩
]

private def activeChunk3 : List InstitutionEntry := [
  ⟨"Seoul National University", none, "South Korea", true, true, false⟩,
  ⟨"Korea Advanced Institute of Science and Technology (KAIST)", none, "South Korea", true, true, false⟩,
  ⟨"Korea University", none, "South Korea", true, true, false⟩,
  ⟨"Yonsei University", none, "South Korea", true, true, false⟩,
  ⟨"Pohang University of Science And Technology (POSTECH)", none, "South Korea", true, true, false⟩,
  ⟨"Sungkyunkwan University (SKKU)", none, "South Korea", true, true, false⟩,
  ⟨"University of Barcelona", none, "Spain", true, true, false⟩,
  ⟨"IESE Business School", none, "Spain", false, true, false⟩,
  ⟨"Karolinska Institute", none, "Sweden", true, true, false⟩,
  ⟨"Lund University", none, "Sweden", true, true, false⟩,
  ⟨"KTH Royal Institute of Technology", none, "Sweden", true, true, false⟩,
  ⟨"Uppsala University", none, "Sweden", true, true, false⟩,
  ⟨"Stockholm University", none, "Sweden", true, true, false⟩,
  ⟨"ETH Zurich - Swiss Federal Institute of Technology", none, "Switzerland", true, true, false⟩,
  ⟨"École Polytechnique Fédérale de Lausanne", none, "Switzerland", true, true, false⟩,
  ⟨"University of Zurich", none, "Switzerland", true, true, false⟩,
  ⟨"University of Geneva", none, "Switzerland", true, true, false⟩,
  ⟨"University of Basel", none, "Switzerland", true, true, false⟩,
  ⟨"University of Bern", none, "Switzerland", true, true, false⟩,
  ⟨"EHL Hospitality Business School", none, "Switzerland", true, true, false⟩,
  ⟨"Swiss Hotel Management School", none, "Switzerland", true, true, false⟩,
  ⟨"Les Roches Global Hospitality Management Education", none, "Switzerland", true, true, false⟩,
  ⟨"Glion Institute of Higher Education", none, "Switzerland", true, true, false⟩,
  ⟨"Cesar Ritz Colleges Switzerland", none, "Switzerland", true, true, false⟩,
  ⟨"National Taiwan University (NTU)", some "國立台灣大學", "Taiwan", true, true, false⟩,
  ⟨"University of Oxford", none, "U.K.", true, true, false⟩,
  ⟨"University of Cambridge", none, "U.K.", true, true, false⟩,
  ⟨"Imperial College London", none, "U.K.", true, true, false⟩,
  ⟨"University College London", none, "U.K.", true, true, false⟩,
  ⟨"University of Edinburgh", none, "U.K.", true, true, false⟩,
  ⟨"King’s College London", none, "U.K.", true, true, false⟩,
  ⟨"University of Manchester", none, "U.K.", true, true, false⟩,
  ⟨"University of Bristol", none, "U.K.", true, true, false⟩,
  ⟨"University of Southampton", none, "U.K.", true, true, false⟩,
  ⟨"University of Glasgow", none, "U.K.", true, true, false⟩,
  ⟨"University of Birmingham", none, "U.K.", true, true, false⟩,
  ⟨"London School of Economics and Political Science", none, "U.K.", true, true, false⟩,
  ⟨"University of Warwick", none, "U.K.", true, true, false⟩,
  ⟨"Durham University", none, "U.K.", true, true, false⟩,
  ⟨"University of St Andrews", none, "U.K.", true, true, false⟩,
  ⟨"University of Leeds", none, "U.K.", true, true, false⟩,
  ⟨"The University of Sheffield", none, "U.K.", true, true, false⟩,
  ⟨"University of Nottingham", none, "U.K.", true, true, false⟩,
  ⟨"Queen Mary University of London", none, "U.K.", true, true, false⟩,
  ⟨"Royal College of Art", none, "U.K.", true, true, false⟩,
  ⟨"University of the Arts London", none, "U.K.", true, true, false⟩,
  ⟨"London Business School", none, "U.K.", false, true, false⟩,
  ⟨"Harvard University", none, "U.S.A.", true, true, false⟩,
  ⟨"Massachusetts Institute of Technology", none, "U.S.A.", true, true, false⟩,
  ⟨"Stanford University", none, "U.S.A.", true, true, false⟩,
  ⟨"University of California, Berkeley", none, "U.S.A.", true, true, false⟩
]

private def activeChunk4 : List InstitutionEntry := [
  ⟨"California Institute of Technology", none, "U.S.A.", true, true, false⟩,
  ⟨"Columbia University", none, "U.S.A.", true, true, false⟩,
  ⟨"Princeton University", none, "U.S.A.", true, true, false⟩,
  ⟨"University of Washington", none, "U.S.A.", true, true, false⟩,
  ⟨"Yale University", none, "U.S.A.", true, true, false⟩,
  ⟨"Johns Hopkins University", none, "U.S.A.", true, true, false⟩,
  ⟨"University of California, Los Angeles", none, "U.S.A.", true, true, false⟩,
  ⟨"The University of Chicago", none, "U.S.A.", true, true, false⟩,
  ⟨"University of California, San Francisco", none, "U.S.A.", true, true, false⟩,
  ⟨"University of Pennsylvania", none, "U.S.A.", true, true, false⟩,
  ⟨"University of California, San Diego", none, "U.S.A.", true, true, false⟩,
  ⟨"University of Michigan-Ann Arbor", none, "U.S.A.", true, true, false⟩,
  ⟨"Duke University", none, "U.S.A.", true, true, false⟩,
  ⟨"Cornell University", none, "U.S.A.", true, true, false⟩,
  ⟨"Northwestern University", none, "U.S.A.", true, true, false⟩,
  ⟨"New York University", none, "U.S.A.", true, true, false⟩,
  ⟨"Washington University in St. Louis", none, "U.S.A.", true, true, false⟩,
  ⟨"University of North Carolina--Chapel Hill", none, "U.S.A.", true, true, false⟩,
  ⟨"University of Wisconsin-Madison", none, "U.S.A.", true, true, false⟩,
  ⟨"University of Texas at Austin", none, "U.S.A.", true, true, false⟩,
  ⟨"University of California, Santa Barbara", none, "U.S.A.", true, true, false⟩,
  ⟨"University of Pittsburgh", none, "U.S.A.", true, true, false⟩,
  ⟨"University of Colorado--Boulder", none, "U.S.A.", true, true, false⟩,
  ⟨"Ohio State University--Columbus", none, "U.S.A.", true, true, false⟩,
  ⟨"Boston University", none, "U.S.A.", true, true, false⟩,
  ⟨"University of Maryland, College Park", none, "U.S.A.", true, true, false⟩,
  ⟨"University of Illinois at Urbana-Champaign", none, "U.S.A.", true, true, false⟩,
  ⟨"University of California, Santa Cruz", none, "U.S.A.", true, true, false⟩,
  ⟨"University of California, Davis", none, "U.S.A.", true, true, false⟩,
  ⟨"University of Southern California", none, "U.S.A.", true, true, false⟩,
  ⟨"Rockefeller University", none, "U.S.A.", true, true, false⟩,
  ⟨"Georgia Institute of Technology", none, "U.S.A.", true, true, false⟩,
  ⟨"Pennsylvania State University", none, "U.S.A.", true, true, false⟩,
  ⟨"Emory University", none, "U.S.A.", true, true, false⟩,
  ⟨"Vanderbilt University", none, "U.S.A.", true, true, false⟩,
  ⟨"Icahn School of Medicine at Mount Sinai", none, "U.S.A.", true, true, false⟩,
  ⟨"Carnegie Mellon University", none, "U.S.A.", true, true, false⟩,
  ⟨"University of Arizona", none, "U.S.A.", true, true, false⟩,
  ⟨"Michigan State University", none, "U.S.A.", true, true, false⟩,
  ⟨"Brown University", none, "U.S.A.", true, true, false⟩,
  ⟨"University of California, Irvine", none, "U.S.A.", true, true, false⟩,
  ⟨"University of Minnesota--Twin Cities", none, "U.S.A.", true, true, false⟩,
  ⟨"University of Florida", none, "U.S.A.", true, true, false⟩,
  ⟨"Rice University", none, "U.S.A.", true, true, false⟩,
  ⟨"Purdue University - West Lafayette", none, "U.S.A.", true, true, false⟩,
  ⟨"Dartmouth College", none, "U.S.A.", true, true, false⟩,
  ⟨"The University of Texas Southwestern Medical Center at Dallas", none, "U.S.A.", true, true, false⟩,
  ⟨"The University of Texas M. D. Anderson Cancer Center", none, "U.S.A.", true, true, false⟩,
  ⟨"Parsons School of Design, the New School", none, "U.S.A.", true, true, false⟩,
  ⟨"Rhode Island School of Design", none, "U.S.A.", true, true, false⟩,
  ⟨"University of Massachusetts", none, "U.S.A.", true, true, false⟩
]

/-- Embedded catalog of all `206` active ImmD Aggregate List institutions (`200` TTPS + `6` QMAS-only). -/
def activeInstitutions : List InstitutionEntry :=
  activeChunk1 ++ activeChunk2 ++ activeChunk3 ++ activeChunk4

private def delistedInst0 : DelistedInstitutionEntry := ⟨"Ecole Polytechnique", "France", ⟨2026, 1, 1⟩, true, true⟩
private def delistedInst1 : DelistedInstitutionEntry := ⟨"Université Grenoble Alpes", "France", ⟨2026, 1, 1⟩, true, true⟩
private def delistedInst2 : DelistedInstitutionEntry := ⟨"Universite Sorbonne Paris Cite-USPC", "France", ⟨2026, 1, 1⟩, true, true⟩
private def delistedInst3 : DelistedInstitutionEntry := ⟨"University of Freiburg", "Germany", ⟨2026, 1, 1⟩, true, true⟩

/-- Embedded catalog of all `4` institutions delisted from the ImmD Aggregate List effective `2026-01-01`. -/
def delistedInstitutions : List DelistedInstitutionEntry :=
  [delistedInst0, delistedInst1, delistedInst2, delistedInst3]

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

private def activeKeyPacked0 : String := "\nuniversity of queensland=3\nghent university=13\npontificia universidad catolica de chile=21\nfudan university=24\n中國科學技術大學=27\nwuhan university=31\ncentral south university=34\n北京航空航天大學=36\nchina europe international business school ceibs=44\n中歐國際工商學院=44\nuniversity of copenhagen=46\nfreie universitat berlin=61\nhong kong polytechnic university=71\nsda bocconi school of management=76\nkyoto university=79\ntokyo institute of technology tokyo tech=80\nosaka university=81\nnational university of singapore=102\nkorea advanced institute of science and technology kaist=105\nkorea university=106\neth zurich swiss federal institute of technology=117\necole polytechnique federale de lausanne=118\nuniversity of manchester=135\nuniversity of birmingham=139\nlondon school of economics and political science=140\nuniversity of st andrews=143\nuniversity of nottingham=146\nuniversity of washington=158\njohns hopkins university=160\nuniversity of michigan ann arbor=166\nuniversity of north carolina chapel hill=172\nuniversity of pittsburgh=176\nemory university=188\nbrown university=194\npurdue university west lafayette=199\nnanyang technological university=103\nuc davis=183\ntu delft=93\nparsons school of design=203\n中国科学技术大学=27\n北京航空航天大学=36\n中欧国际工商学院=44\n"
private def activeKeyPacked1 : String := "\nmonash university=4\nku leuven=12\nmcgill university=17\npeking university=23\nxi an jiaotong university=32\ntongji university=39\nbeijing normal university=41\nnankai university=42\nuniversity of chinese academy of sciences=45\naarhus university=48\nhec paris=56\nkarlsruhe institute of technology=66\ntohoku university=82\nnagoya university=83\nuniversiti malaya=84\nleiden university=91\nlomonosov moscow state university=97\nking abdulaziz university=98\nseoul national university=104\nyonsei university=107\nkth royal institute of technology=114\nuniversity college london=132\nuniversity of southampton=137\ndurham university=142\nuniversity of california berkeley=154\nthe university of chicago=162\nwashington university in st louis=171\nboston university=179\nuniversity of southern california=184\nmichigan state university=193\ndartmouth college=200\nuniversity of texas southwestern medical center at dallas=201\nuc irvine=195\nut austin=174\npurdue university=199\n"
private def activeKeyPacked2 : String := "\n上海交通大學=26\nnanjing university=29\n華中科技大學=30\n西安交通大學=32\nsichuan university=35\nbeihang university=36\n北京理工大學=38\nrenmin university of china=40\n中國人民大學=40\n北京師範大學=41\ntianjin university=43\nchina europe international business school=44\nuniversite paris cite formerly universite de paris=51\ncharite universitatsmedizin berlin=64\nuniversity of bonn=65\n香港中文大學=68\nthe hong kong university of science and technology=69\n香港科技大學=69\n香港城市大學=70\n香港理工大學=71\nthe hebrew university of jerusalem=75\ntokyo tech=80\num=84\nutrecht university=87\nwageningen university and research=89\nthe university of auckland=95\nuniversity of oslo=96\nking abdullah university of science and technology=99\nnanyang technological university singapore=103\nkorea advanced institute of science and technology=105\nuppsala university=115\nuniversity of bern=122\nles roches global hospitality management education=125\n國立台灣大學=128\nnational taiwan university=128\nharvard university=151\ncalifornia institute of technology=155\nuniversity of pennsylvania=164\nuniversity of california san diego=165\ncornell university=168\nuniversity of illinois at urbana champaign=181\ncarnegie mellon university=191\nthe university of texas m d anderson cancer center=202\neth zurich=117\nuw madison=173\npenn state=187\nohio state=178\nlmu munich=57\n上海交通大学=26\n华中科技大学=30\n西安交通大学=32\n北京理工大学=38\n中国人民大学=40\n北京师范大学=41\n香港中文大学=68\n香港科技大学=69\n香港城市大学=70\n香港理工大学=71\n国立台湾大学=128\n"
private def activeKeyPacked3 : String := "\nuniversidad de buenos aires=0\nuba=0\nthe university of western australia=7\nadelaide university=10\nmcmaster university=18\ntsinghua university=22\nzhejiang university=25\nsorbonne university=50\nuniversite de paris=51\nkit=66\nuniversity of tokyo=78\npohang university of science and technology postech=108\npohang university of science and technology=108\nuniversity of basel=121\nglion institute of higher education=126\nntu=128\nuniversity of leeds=144\nthe university of sheffield=145\nstanford university=153\ncolumbia university=156\nnew york university=170\nuniversity of maryland college park=180\nuniversity of california santa cruz=182\nuniversity of minnesota twin cities=196\nuniversity of massachusetts=205\nhku=67\nmit=152\nucl=132\nlse=140\nkcl=134\neth=117\nnus=102\nuc berkeley=154\nucb=154\nuci=195\nnyu=170\ncmu=191\nusc=184\nunc=172\nanu=5\nuts=9\nubc=16\npku=23\nthu=22\nzju=25\nlbs=150\nsda bocconi=76\nlmu munchen=57\ntum=59\nkth=114\nsnu=104\ntcd=72\n"
private def activeKeyPacked4 : String := "\nuniversity of sydney=2\nthe university of queensland=3\nuniversity of vienna=11\n清華大學=22\n北京大學=23\n復旦大學=24\n浙江大學=25\n中山大學=28\n南京大學=29\n武漢大學=31\n中南大學=34\n四川大學=35\nsoutheast university=37\n東南大學=37\n同濟大學=39\n南開大學=42\n天津大學=43\n香港大學=67\ncity university of hong kong=70\nuniversiti malaya um=84\nuniversidad nacional autonoma de mexico unam=85\nunam=85\nerasmus university rotterdam=88\nvrije universiteit amsterdam=90\nking saud university=100\nsungkyunkwan university skku=109\nskku=109\niese business school=111\nkarolinska institute=112\nstockholm university=116\nuniversity of zurich=119\nuniversity of geneva=120\nuniversity of oxford=129\nroyal college of art=148\nprinceton university=157\nuniversity of california los angeles=161\ncuhk=68\nswiss federal institute of technology zurich=117\nepfl=118\nucla=161\nucsd=165\nucsf=163\nucsb=175\nucsc=182\nuiuc=181\ngeorgia tech=186\nunsw=6\nustc=27\nsjtu=26\nsysu=28\nhust=30\nxjtu=32\nucas=45\niese=111\nrisd=204\n清华大学=22\n北京大学=23\n复旦大学=24\n浙江大学=25\n中山大学=28\n南京大学=29\n武汉大学=31\n中南大学=34\n四川大学=35\n东南大学=37\n同济大学=39\n南开大学=42\n天津大学=43\n香港大学=67\n"
private def activeKeyPacked5 : String := "\nuniversity of new south wales=6\nuniversity of toronto=15\nuniversity of alberta=20\nshanghai jiao tong university=26\nuniversity of science and technology of china=27\nhuazhong university of science and technology=30\n哈爾濱工業大學=33\nceibs=44\n中國科學院大學=45\nuniversite paris cite=51\nheidelberg university=58\nkarlsruhe institute of technology kit=66\nweizmann institute of science=73\npolitecnico di milano=77\ntokyo institute of technology=80\nhotelschool the hague=94\nkaist=105\nswiss hotel management school=124\nking s college london=134\nuniversity of bristol=136\nuniversity of glasgow=138\nuniversity of warwick=141\nuniversity of the arts london=149\nmassachusetts institute of technology=152\nuniversity of chicago=162\nuniversity of texas at austin=174\npennsylvania state university=187\nvanderbilt university=189\nuniversity of arizona=192\nuniversity of florida=197\nthe university of texas southwestern medical center at dallas=201\nrhode island school of design=204\nhkust=69\npolyu=71\ncityu=70\nntu singapore=103\nuc santa cruz=182\nupenn=164\numich=166\nohio state university=178\n哈尔滨工业大学=33\n中国科学院大学=45\n"
private def activeKeyPacked6 : String := "\naustralian national university=5\nuniversity of adelaide=8\nuniversity of british columbia=16\nuniversity of montreal=19\nsun yat sen university=28\nharbin institute of technology=33\nuniversity of helsinki=49\nuniversite psl=53\ninsead=55\nludwig maximilians universitat munchen=57\ntechnical university of munich=59\nhumboldt universitat zu berlin=60\nrwth aachen university=62\nuniversity of tubingen=63\nhong kong university of science and technology=69\nhebrew university of jerusalem=75\ndelft university of technology=93\nuniversity of auckland=95\nking fahd university of petroleum and minerals=101\nnational taiwan university ntu=128\nlondon business school=150\nuniversity of california san francisco=163\nuniversity of california santa barbara=175\nuniversity of colorado boulder=177\nohio state university columbus=178\nuniversity of california davis=183\nrockefeller university=185\nuniversity of texas m d anderson cancer center=202\nuniversity of michigan=166\npurdue=199\nuniversity of maryland=180\ntrinity college dublin=72\n"
private def activeKeyPacked7 : String := "\nuniversidad de buenos aires uba=0\nuniversity of melbourne=1\nuniversity of western australia=7\nuniversity of technology sydney=9\nuniversity of sao paulo=14\nbeijing institute of technology=38\ntechnical university of denmark=47\nuniversite paris saclay=52\ninstitut polytechnique de paris=54\nuniversity of hong kong=67\nchinese university of hong kong=68\ntrinity college dublin the university of dublin=72\ntechnion israel institute of technology=74\nthe university of tokyo=78\nuniversidad nacional autonoma de mexico=85\nuniversity of amsterdam=86\nuniversity of groningen=92\npostech=108\nsungkyunkwan university=109\nuniversity of barcelona=110\nlund university=113\nehl hospitality business school=123\ncesar ritz colleges switzerland=127\nuniversity of cambridge=130\nimperial college london=131\nuniversity of edinburgh=133\nuniversity of sheffield=145\nqueen mary university of london=147\nyale university=159\nduke university=167\nnorthwestern university=169\nuniversity of wisconsin madison=173\ngeorgia institute of technology=186\nicahn school of medicine at mount sinai=190\nuniversity of california irvine=195\nrice university=198\nparsons school of design the new school=203\ncaltech=155\nunc chapel hill=172\nuniversity of minnesota=196\nparsons=203\n"

private def delistedKeyPacked : String := "\necole polytechnique=0\nuniversite grenoble alpes=1\nuniversite sorbonne paris cite uspc=2\nuniversity of freiburg=3\nuspc=2\nuniversite sorbonne paris cite=2\n"

private def getActiveByIdx (idx : Nat) : Option InstitutionEntry :=
  if idx < 52 then
    activeChunk1[idx]?
  else if idx < 104 then
    activeChunk2[idx - 52]?
  else if idx < 155 then
    activeChunk3[idx - 104]?
  else
    activeChunk4[idx - 155]?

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
      s == delistedInst2.nameEn || s == delistedInst3.nameEn then
    some s
  else
    let t := stripUnicode s
    if t.isEmpty then none else some t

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
  - Matches active `206`-institution list (English, Chinese, parenthetical/formerly, `"The "` prefix, aliases)
    before `4`-institution `2026-01-01` delisted list.
  - Enforces honorary degree exclusion over continuing-education / branch-arm exclusion, overriding even
    active `206`-list university matches.
  - Applies the `2026-01-01` listing (`added2026`) and delisting date gates and the QMAS postgraduate-only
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
          some "delisted_effective_2026_01_01", some "delisted_effective_2026_01_01", some w, some w⟩
      else
        ⟨appIso, matchedEn, matchedZh, some d.pre2026TtpsBachelorEligible,
          some d.pre2026QmasPostgradEligible, none, none, none, none⟩
    | some (.active inst) =>
      if inst.added2026 && decide (applicationDate.toKey < immdDelistingCutoff.toKey) then
        let w :=
          s!"{inst.nameEn} was added to the ImmD Aggregate List effective {immdDelistingCutoff.toISO} " ++
            s!"(application_date={appIso}); it was not on the previous list, so its graduates were not eligible " ++
            "under TTPS Categories B/C or QMAS General Points Test Academic Qualifications."
        ⟨appIso, matchedEn, matchedZh, some false, some false,
          some "added_effective_2026_01_01", some "added_effective_2026_01_01", some w, some w⟩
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
  Theorem 1 (`snapshot_206_partition_invariants`):
  Verifies the exact 2026 ImmD Aggregate List snapshot counts (`206` active, `200` TTPS bachelor-eligible,
  `206` QMAS postgraduate-eligible, `4` delisted effective `2026-01-01`) and that every TTPS-eligible
  institution is also QMAS-eligible.
-/
theorem snapshot_206_partition_invariants :
    activeInstitutions.length = 206 ∧
      (activeInstitutions.filter (·.ttpsBachelorEligible)).length = 200 ∧
      (activeInstitutions.filter (·.qmasPostgradEligible)).length = 206 ∧
      delistedInstitutions.length = 4 ∧
      (∀ inst ∈ activeInstitutions, inst.ttpsBachelorEligible = true → inst.qmasPostgradEligible = true) := by
  have hL1 : activeChunk1.length = 52 := rfl
  have hL2 : activeChunk2.length = 52 := rfl
  have hL3 : activeChunk3.length = 51 := rfl
  have hL4 : activeChunk4.length = 51 := rfl
  have hT1 : (activeChunk1.filter (·.ttpsBachelorEligible)).length = 51 := rfl
  have hT2 : (activeChunk2.filter (·.ttpsBachelorEligible)).length = 49 := rfl
  have hT3 : (activeChunk3.filter (·.ttpsBachelorEligible)).length = 49 := rfl
  have hT4 : (activeChunk4.filter (·.ttpsBachelorEligible)).length = 51 := rfl
  have hQ1 : (activeChunk1.filter (·.qmasPostgradEligible)).length = 52 := rfl
  have hQ2 : (activeChunk2.filter (·.qmasPostgradEligible)).length = 52 := rfl
  have hQ3 : (activeChunk3.filter (·.qmasPostgradEligible)).length = 51 := rfl
  have hQ4 : (activeChunk4.filter (·.qmasPostgradEligible)).length = 51 := rfl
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
  regardless of whether `universityName` matches an active 206-list university.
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
    (hLookup : lookupImmdInstitution d.nameEn = some (.delisted d))
    (hCutoff : d.delistedEffectiveDate = ⟨2026, 1, 1⟩)
    (hPreTtps : d.pre2026TtpsBachelorEligible = true)
    (hPreQmas : d.pre2026QmasPostgradEligible = true) :
    let res := resolveImmdUniversity (some d.nameEn) none false appDate
    res.matchedUniversityEn = some d.nameEn ∧
      (appDate.toKey < 20260101 →
        res.ttpsBachelorInstitutionEligible = some true ∧
          res.qmasPostgradInstitutionEligible = some true ∧
          res.ttpsExclusionReason = none ∧
          res.qmasExclusionReason = none) ∧
      (appDate.toKey ≥ 20260101 →
        res.ttpsBachelorInstitutionEligible = some false ∧
          res.qmasPostgradInstitutionEligible = some false ∧
          res.ttpsExclusionReason = some "delisted_effective_2026_01_01" ∧
          res.qmasExclusionReason = some "delisted_effective_2026_01_01") := by
  dsimp only []
  have hKey : d.delistedEffectiveDate.toKey = 20260101 := by
    rw [hCutoff]
    rfl
  unfold resolveImmdUniversity
  simp only [hClean, hLookup, hPreTtps, hPreQmas, hKey]
  refine ⟨?_, ?_, ?_⟩
  · by_cases hGe : appDate.toKey ≥ 20260101 <;> simp [hGe]
  · intro hLt
    have hNotGe : ¬ (appDate.toKey ≥ 20260101) := by omega
    simp [hNotGe]
  · intro hGe
    simp [hGe]

/--
  Theorem 3 (`delisting_2026_01_01_date_gate_soundness`):
  For any of the 4 delisted institutions without arm/honorary disqualifiers, `appDate.toKey < 20260101`
  yields `(some true, some true)` whereas `appDate.toKey ≥ 20260101` yields `(some false, some false)`
  with exclusion reason `some "delisted_effective_2026_01_01"`.
-/
theorem delisting_2026_01_01_date_gate_soundness
    (delist : DelistedInstitutionEntry)
    (hMem : delist ∈ delistedInstitutions)
    (appDate : YMD) :
    let res := resolveImmdUniversity (some delist.nameEn) none false appDate
    res.matchedUniversityEn = some delist.nameEn ∧
      (appDate.toKey < 20260101 →
        res.ttpsBachelorInstitutionEligible = some true ∧
          res.qmasPostgradInstitutionEligible = some true ∧
          res.ttpsExclusionReason = none ∧
          res.qmasExclusionReason = none) ∧
      (appDate.toKey ≥ 20260101 →
        res.ttpsBachelorInstitutionEligible = some false ∧
          res.qmasPostgradInstitutionEligible = some false ∧
          res.ttpsExclusionReason = some "delisted_effective_2026_01_01" ∧
          res.qmasExclusionReason = some "delisted_effective_2026_01_01") := by
  dsimp only []
  simp only [delistedInstitutions, List.mem_cons, List.not_mem_nil, or_false] at hMem
  rcases hMem with rfl | rfl | rfl | rfl
  · exact delisted_gate_for_entry delistedInst0 appDate rfl rfl rfl rfl rfl
  · exact delisted_gate_for_entry delistedInst1 appDate rfl rfl rfl rfl rfl
  · exact delisted_gate_for_entry delistedInst2 appDate rfl rfl rfl rfl rfl
  · exact delisted_gate_for_entry delistedInst3 appDate rfl rfl rfl rfl rfl

/-- `query` (an official name, Chinese name or alias) resolves to the active-list entry `inst`. -/
def ResolvesToActive (query : String) (inst : InstitutionEntry) : Prop :=
  ∃ u, cleanQueryInput query = some u ∧ lookupImmdInstitution u = some (.active inst)

/--
  Theorem 4 (`listing_2026_01_01_date_gate_soundness`):
  For any query that resolves to an active-list institution, without arm/honorary disqualifiers:
  an institution added on `2026-01-01` yields `(some false, some false)` with exclusion reason
  `some "added_effective_2026_01_01"` when `appDate.toKey < 20260101`; in every other case the result is the
  institution's own list flags. The list in force before that date (active TTPS institutions that are not
  2026 additions, plus the 4 later delisted) has the `199` institutions the Government published for 2025.
-/
theorem listing_2026_01_01_date_gate_soundness :
    (∀ (query : String) (inst : InstitutionEntry) (appDate : YMD), ResolvesToActive query inst →
      let res := resolveImmdUniversity (some query) none false appDate
      res.matchedUniversityEn = some inst.nameEn ∧
        (inst.added2026 = true → appDate.toKey < 20260101 →
          res.ttpsBachelorInstitutionEligible = some false ∧
            res.qmasPostgradInstitutionEligible = some false ∧
            res.ttpsExclusionReason = some "added_effective_2026_01_01" ∧
            res.qmasExclusionReason = some "added_effective_2026_01_01") ∧
        (inst.added2026 = false ∨ appDate.toKey ≥ 20260101 →
          res.ttpsBachelorInstitutionEligible = some inst.ttpsBachelorEligible ∧
            res.qmasPostgradInstitutionEligible = some inst.qmasPostgradEligible)) ∧
      (activeInstitutions.filter (·.added2026)).length = 5 ∧
      (activeInstitutions.filter (fun i => i.ttpsBachelorEligible && !i.added2026)).length +
        (delistedInstitutions.filter (·.pre2026TtpsBachelorEligible)).length = 199 := by
  refine ⟨?_, by decide +kernel, by decide +kernel⟩
  intro query inst appDate ⟨u, hClean, hLookup⟩
  dsimp only []
  have hKey : immdDelistingCutoff.toKey = 20260101 := rfl
  unfold resolveImmdUniversity
  simp only [hClean, hLookup, hKey]
  refine ⟨?_, ?_, ?_⟩
  · by_cases hGate : (inst.added2026 && decide (appDate.toKey < 20260101)) = true <;> simp [hGate]
  · intro hAdded hLt
    simp [hAdded, hLt]
  · intro hOther
    have hGate : (inst.added2026 && decide (appDate.toKey < 20260101)) = false := by
      rcases hOther with hNot | hGe
      · simp [hNot]
      · have hNotLt : ¬ (appDate.toKey < 20260101) := by omega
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
  "HKRules.Rules.ImmD.EligibleUniversities.snapshot_206_partition_invariants",
  "HKRules.Rules.ImmD.EligibleUniversities.honorary_and_branch_exclusions_override_active_match",
  "HKRules.Rules.ImmD.EligibleUniversities.delisting_2026_01_01_date_gate_soundness",
  "HKRules.Rules.ImmD.EligibleUniversities.listing_2026_01_01_date_gate_soundness",
  "HKRules.Rules.ImmD.EligibleUniversities.qmas_ineligible_uni_clears_c2_c3_and_ttps_catA_invariance"
]

private def qmasUniLeanTheorems : List String := [
  "HKRules.Rules.ImmD.TalentVisas.qmas_score_bounded",
  "HKRules.Rules.ImmD.EligibleUniversities.snapshot_206_partition_invariants",
  "HKRules.Rules.ImmD.EligibleUniversities.honorary_and_branch_exclusions_override_active_match",
  "HKRules.Rules.ImmD.EligibleUniversities.delisting_2026_01_01_date_gate_soundness",
  "HKRules.Rules.ImmD.EligibleUniversities.listing_2026_01_01_date_gate_soundness",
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
