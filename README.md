# hk-rules-mcp

**Exact Hong Kong tax, stamp duty, fund, employment, MPF, visa, housing, accounting, securities, and cross-border calculators for AI assistants (MCP & REST).**

[Live Web Calculator (繁中 / EN)](https://duckjaiii.github.io/hk-rules-mcp/) · [llms.txt](https://duckjaiii.github.io/hk-rules-mcp/llms.txt) · [Benchmarks](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/benchmarks/README.md) · [Agent Skill (SKILL.md)](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/SKILL.md) · [Contributing](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/CONTRIBUTING.md)

General-purpose LLMs frequently miscalculate Hong Kong statutory rules — quoting superseded tax brackets, missing marginal-relief notches, or treating a non-holiday Saturday as an extended filing deadline. `hk-rules-mcp` equips Claude, Cursor, Codex, and Gemini with **140 deterministic calculators and verification tools** backed by official `.gov.hk` schedules (including 51 gazetted `2025–2027` public holidays) and Lean 4 mathematical proofs.

## Quick Install

Connect in seconds via **Claude Desktop**, **Claude Code**, **Cursor**, **Codex**, or **Gemini CLI**:

### Option A — Zero-Install Hosted Endpoint (Hong Kong `asia-east2`)

```json
{
  "mcpServers": {
    "hk-rules": {
      "type": "streamable-http",
      "url": "https://hk-rules-mcp-2yj6tk5jxq-df.a.run.app/mcp?profile=compact"
    }
  }
}
```

### Option B — Local `uvx` (`stdio`, Offline with All Schedules Bundled)

```json
{
  "mcpServers": {
    "hk-rules": {
      "command": "uvx",
      "args": ["hk-rules-mcp", "--profile", "compact"]
    }
  }
}
```

- **Full tool list vs. compact router**: `?profile=compact` (`--profile compact`) exposes 4 low-token routing and verification tools (`manifest`, `evaluate`, `compare`, `audit_draft`) that dispatch all 136 rule calculators and index tools on demand. Remove `?profile=compact` / `"--profile", "compact"` to expose all **140 tools** directly, or filter by domain pack via `?packs=statutes,funds,securities,accounting`.
- **Portable skill & local CLI**: Drop [SKILL.md](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/SKILL.md) into your coding agent's skill folder for automatic integer-cent grounding, or install from source (`pip install -e .`) and run `hk-rules-mcp` (`stdio`) or `hk-rules-mcp --http` (REST + Streamable HTTP).

## What You Can Ask Your AI

- *"How much buyer stamp duty is payable on a HK$4.6M Hong Kong residential flat signed in July 2026?"* → Applies the post-26 Feb 2026 `10%` marginal-relief band (`HK$77,500`, preventing an outdated flat `2.25%` `HK$103,500` quote).
- *"Should a married couple earning HK$720k and HK$480k with QDAP and TVC contributions elect joint or separate Salaries Tax for 2026/27?"* → Enforces `HK$145k / HK$290k` allowances, the shared `HK$60,000` `QDAP + TVC` cap, and flags when joint election increases tax.
- *"An employee hired in 2020 at HK$25,000/month is made redundant in August 2026 with HK$90,000 in employer mandatory MPF. What is the net Severance Payment?"* → Splits pre/post **1 May 2025** service so employer mandatory MPF only offsets the pre-transition tranche.
- *"Our private company's Annual Return date was 2 May 2026 and we filed Form NAR1 on Monday 15 June 2026. Is it on time?"* → Catches the Companies Registry **Saturday non-extension rule** (`HK$870` escalating fee instead of `HK$105`).
- *"Audit every statutory figure and filing deadline in this draft client memo before we send it."* → `hk_rules_audit_draft` batch-verifies 1–20 numeric, boolean, and `YYYY-MM-DD` claims in one call with zero PII stored.

## What's Covered (140 Live MCP Tools Across 4 Domain Packs)

| Domain | Plain-English Capabilities | MCP Tools |
| :--- | :--- | :--- |
| **Progressive Router & Draft Auditor (`meta`)** | Inspect active statutory cutoffs & schemas on demand, evaluate any rule, compare 2–8 scenarios side by side, or batch-audit 1–20 draft claims | `hk_rules_manifest`, `hk_rules_evaluate`, `hk_rules_compare`, `hk_rules_audit_draft` |
| **Salaries, Profits, Property Tax, R&D, FRT, Hotel & Departure Tax, Liquor & Tobacco Duty & Pillar Two** (`Cap. 112`, `112A`, `330`, `348`, `140`, `109`) | `2025/26` & `2026/27` Salaries Tax, married joint vs. separate election + `HK$60k` QDAP/TVC cap, two-tier Corporate Profits Tax (`8.25% / 16.5%`), Property Tax vs. Personal Assessment, provisional tax holdover (`90%` test, `28`/`14`-day limits), late-tax surcharges (`5%`, then `10%`) & s. 82A ceilings, `60%` IA + `10%/20%/30%` machinery pooling / `s.16G`, Sch. 45 R&D super-deduction & Sch. 17FD `5%` Patent Box, Cap. 330 motor vehicle FRT & 2026 EV expiry, `3%` hotel accommodation tax from **1 Jan 2025**, `HK$200` air passenger departure tax on tickets bought from **1 Oct 2025** & transfer exemptions, Cap. 109 two-tier liquor duty from **16 Oct 2024**, tobacco & fuel duty and the `19`-cigarette / 1-litre passenger limits, and Part 4AA BEPS 2.0 HKMTT / CbCR safe harbours plus special corporate regimes (QCTC 8.25%, 2024 Aircraft Leasing, Dec 2026 Ship Leasing 0%/8.25%/15%) (`?packs=accounting`) | `hk_tax_eval`, `hk_salaries_joint_qdap_eval`, `hk_provisional_tax_holdover_eval`, `hk_depreciation_eval`, `hk_rd_patent_box_eval`, `hk_vehicle_frt_eval`, `hk_hat_apdt_eval`, `hk_customs_duty_eval`, `hk_hkmtt_pillar2_eval`, `hk_corporate_concession_eval`, `hk_cap112_fsie_eval`, `hk_cap112_iba_cba_losses_eval`, `hk_cap112_tp_docs_eval`, `hk_cap111_estate_duty_eval`, `hk_cap112_double_tax_credit_eval`, `hk_cap112_ip_deductions_eval`, `hk_cap112_objection_appeal_eval` |
| **2026 Fund, Carry, Family Office & Private Placement** (`Cap. 112`, `571D`) | **9 Dec 2026** Unified Fund Exemption (`ss.20AM–20AY`, `HK$240M` SAVR funds-of-one), multi-strategy pod carried interest (`Sch. 16D`), Family Office FIHV/FSPE `0%` concession (`Sch. 16E`), anti-round-tripping (`s.20AX`), `YoA 2025/26` retroactive transition routing, and Cap. 571D Professional Investor / Cap. 32 Sch. 17 private-placement safe harbours | `hk_ufe_fund_eval`, `hk_carried_interest_eval`, `hk_fihv_family_office_eval`, `hk_fund_roundtrip_eval`, `hk_fund_2526_transition_eval`, `hk_pi_private_placement_eval`, `hk_cap637_lpf_ofc_eval` |
| **Property, Stamp Duty, Mortgages, First-Hand Sales, Land Registration, BMO, CISPO, Compulsory Sale, Building Safety & Housing** (`Cap. 117`, `116`, `7`, `344`, `652`, `545`, `123`, `572`, `621`, `128`, `128B`, `HKMA`, `HA`) | **26 Feb 2026** residential (`6.5%` above `HK$100M` + 6 notches), non-residential Scale 3 (`4.25%`), stock & lease Stamp Duty, progressive domestic rates (`5%/8%/12%`), SDU Part IVA rent/utility caps, Part IV Form CR109 (1-month free vs `HK$310` late fee, s.119L rent-action bar, s.117(3) 15-day forfeiture & 7-day relief / Lands Tribunal routing), `2026/27` PRH/HOS/WSM/Green Form eligibility, HKMA `70%` LTV / `50%` DSR & HKMC MIP, Cap. 344 BMO 2025 procurement/quorum gates, **28 Aug 2025** Cap. 652 CISPO payment-security cascade & adjudication clocks, **6 Dec 2024** Cap. 545 compulsory sale thresholds (`65%`–`90%` by age, 7 designated plan areas & industrial zoning) with staircase & area-weighted averaging, Cap. 123 building (`30`-year) & window (`10`-year) inspection notices, Cap. 572 fire safety directions (`1 Mar 1987` cutoff, **13 Dec 2024** fines), Cap. 621 first-hand sales (`5%` deposit, `5`/`8` working days to sign, `7`/`3`-day document periods & Register of Transactions entries), and Cap. 128 priority of registered documents (one month to relate back; charging orders and lis pendens from the next day) with registration fees rising on **16 Jul 2025**, **1 Jul 2026** & **1 Jul 2027** | `hk_stamp_duty_eval`, `hk_property_rates_eval`, `hk_sdu_tenancy_eval`, `hk_tenancy_cr109_eval`, `hk_housing_eval`, `hk_mortgage_ltv_dsr_eval`, `hk_cap344_bmo_procurement_eval`, `hk_cap652_cispo_eval`, `hk_compulsory_sale_eval`, `hk_building_safety_eval`, `hk_first_hand_sales_eval`, `hk_land_registration_eval`, `hk_cap117_s45_reit_relief_eval`, `hk_cap219_title_root_eval`, `hk_cap511_estate_agents_eval` |
| **Employment, Leave, Notice & Lay-off, Domestic Helpers, EC, PWIF, MPF & Claims Forum** (`Cap. 57`, `57A`, `282`, `380`, `485`, `608`, `453`, `25`, `ID 407`) | **18 Jan 2026 `"468"`** continuous contract (incl. Note 1 exclusion), **1 May 2026 `HK$43.10/hr`** Minimum Wage & phased holidays/leave, sickness/maternity/paternity 4/5ths ADW caps, end of year payment & s. 32 wage-deduction limits, termination notice (none in the first month of probation, `7`-day minimum, 1-month default), 12-month average pay instead of notice & s. 31E lay-off tests, **1 May 2025** SP/LSP MPF-offset abolition, **3 Oct 2026 `HK$5,220`** foreign domestic helper minimum allowable wage with ID 407 end-of-contract items & `10%` agency commission cap, Cap. 282 Employees' Compensation caps, Cap. 380 PWIF 4-head ex-gratia insolvency caps, and Cap. 485 MPF brackets + 30-day new-hire holiday, 10th-day Sat/holiday rollover, s.18 5% surcharge, penalty tiers & 6 early-withdrawal gates, plus where to file a claim: MECAB (10 claimants, `HK$15,000` each, 12 months) or the Labour Tribunal (6 years, `HK$20`–`HK$50` fee), with the Cap. 57 3- and 9-month limits | `hk_employment_eval`, `hk_sickness_parental_leave_eval`, `hk_cap57_eoy_deductions_eval`, `hk_cap57_notice_layoff_eval`, `hk_severance_lsp_eval`, `hk_fdh_contract_eval`, `hk_employees_comp_eval`, `hk_pwif_insolvency_eval`, `hk_mpf_eval`, `hk_mpf_default_eval`, `hk_employment_tribunal_eval`, `hk_cap59_osh_penalties_eval`, `hk_eoc_discrimination_claims_eval` |
| **Corporate Deadlines, BR, Grants, Small Claims, Legal Aid, Intestacy, Maintenance, Welfare, Traffic Penalties, Competition, Privacy & Copyright** (`Cap. 622`, `310`, `338`, `91`, `73`, `10`, `192`, `13A`, `SWD`, `WFSFAA`, `237`, `240`, `375`, `374B`, `619`, `486`, `528`, `HKPC`) | Form NAR1 late-fee tiers + Saturday trap, 30-day stamping holiday/T8/Black Rainstorm rollovers (`2025–2027` `1823` holidays), `s.610` AGM windows, **1 Apr 2026** Business Registration + PWIF levy, **BUD Fund / Easy BUD (`HK$150k`, 1:3) / EMF merger / TVP sunset** & 2/3/5-quote tiers, Small Claims Tribunal `HK$75k` gate & fees, Cap. 91/91B Legal Aid means & contributions, Cap. 73 intestate shares (`HK$500k` / `HK$1M` spouse net sums, per stirpes) & Cap. 10 small-estate gates, Cap. 192 maintenance arrears (judgment-rate interest by quarter, payment order, `12`-month leave limit, `100%` surcharge ceiling) & Cap. 13A attachment of income, **1 Feb 2026** SWD OALA (`HK$4,345/mo`, HKMC Annuity & `<65` spouse MPF disregards), **2026/27** WFSFAA WFA (`144h/168h/192h` vs single-parent `36h/54h/72h`, `4p==5p` & `6p+` plateaus) & cross-scheme `>100%` benefit-cliff compositor, **1 Jan 2026** traffic fixed penalties (parking `HK$400`, 19 offences up 50%), 15-point disqualification & probationary licences, Cap. 619 Competition Sch. 1 SME safe harbours, Cap. 528 copyright duration (life + `50` years, year-end expiry, separate rules for works made before **27 Jun 1997**), and Cap. 486 data access requests (`40` days + Cap. 1 s.71 rollover), fees, direct-marketing consent, doxxing tiers & cessation / enforcement notices | `hk_deadline_penalty_eval`, `hk_business_reg_eval`, `hk_sme_grant_bud_eval`, `hk_small_claims_eval`, `hk_legal_aid_means_eval`, `hk_intestacy_probate_eval`, `hk_maintenance_arrears_eval`, `hk_oala_wfa_eval`, `hk_benefit_cliff_eval`, `hk_traffic_penalty_eval`, `hk_cap619_competition_eval`, `hk_pdpo_compliance_eval`, `hk_cap622_redomiciliation_eval`, `hk_limitation_civil_forum_eval`, `hk_cap528_copyright_eval`, `hk_cap159_solicitors_gates_eval`, `hk_cap201_pobo_eval`, `hk_cap362_tdo_eval`, `hk_cap456_cap424_safety_eval`, `hk_cap553_eto_esignature_eval`, `hk_cap559_cap514_ip_eval`, `hk_cap609_arbitration_o22_eval`, `hk_cap615_tcsp_dpms_eval`, `hk_cap622_charges_nonhk_eval`, `hk_cap622_directors_dq_books_eval`, `hk_cap622_directors_loans_fair_dealing_eval`, `hk_cap622_resolutions_scr_eval`, `hk_cap639_mainland_matrimonial_eval`, `hk_cap645_mainland_judgment_eval`, `hk_cap653_pcicso_eval`, `hk_cbni_trade_declaration_eval`, `hk_cap227_magistrates_bars_eval`, `hk_cap26_cap71_ceco_sogo_eval`, `hk_cap319_foreign_judgment_eval`, `hk_cap4a_taxation_costs_eval`, `hk_cap623_third_party_rights_eval` |
| **Visas, New CIES, Deposit Protection, Insurance Levy & Money Lenders** (`Cap. 115`, `115A`, `ImmD`, `Cap. 581`, `41J`, `163`) | Enhanced QMAS (`6-of-12`), TTPS (`Cat A` 36-month stay + Eligible Universities), `Sch. 1` 7-year PR & 28-day extension, **26 Feb 2025** Cap. 115A specified-scheme two-tier visa fees, New CIES `HK$30M` portfolio & FIHV gates, **1 Oct 2024 `HK$800,000`** Deposit Protection payout, Cap. 41J insurance levy caps & the Code of Banking Practice `HK$500` card-loss limit, and Cap. 163 Money Lenders Schedule 2 effective rates, **30 Dec 2022 `48%/36%`** caps, s.22/s.29(10) gates & **1 Aug 2026 `35%/40%`** low-income DSR caps | `hk_visa_eval`, `hk_immd_scheme_fees_eval`, `hk_new_cies_eval`, `hk_deposit_protection_eval`, `hk_ia_levy_card_cap_eval`, `hk_money_lenders_eval` |
| **Securities, Takeovers, AMLO, Stablecoins & Listing Rules** (`Cap. 571`, `571N`, `615`, `656`, `HKEX`, `SFC`, `HKMA`) | `?packs=securities` HKEX Main Board Ch. 14 notifiable size tests (`5%/25%/75%/100%`), Ch. 14A connected-transaction de minimis, **1 Jan 2026** ongoing public float / A+H / shortfall cure gates, SFC Takeovers Code r. 26.1 MGO, Cap. 571 Part XV Disclosure of Interests, Cap. 571N SFC FRR capital floors, Cap. 615 AMLO Sch. 2 CDD & Part 5B VA licensing gates, and Cap. 656 Stablecoins FRS issuer capital/reserve/redemption/offer gates | `hk_hkex_ch14_notifiable_eval`, `hk_hkex_ch14a_connected_eval`, `hk_hkex_public_float_eval`, `hk_sfc_takeovers_r26_eval`, `hk_cap571_doi_eval`, `hk_sfc_frr_capital_eval`, `hk_cap615_amlo_eval`, `hk_stablecoin_frs_eval`, `hk_hkex_listing_eligibility_eval`, `hk_cap584_svf_eval`, `hk_cap155_two_tier_banking_eval`, `hk_cap155l_basel_capital_eval`, `hk_cap155q_banking_liquidity_eval`, `hk_cap155s_banking_exposure_eval`, `hk_cap41_rbc_intermediary_eval`, `hk_cap571_licensing_cpt_ro_eval`, `hk_cap571_market_misconduct_eval`, `hk_cap571_otc_derivatives_eval`, `hk_cap571_s103_offers_prospectus_eval`, `hk_cap571aj_short_position_eval`, `hk_cap571i_cap571h_client_assets_eval`, `hk_cap571t_icf_eval`, `hk_cap615_vatp_eval`, `hk_cap628_fi_resolution_eval`, `hk_cap656_cap615_va_2026_eval`, `hk_hkex_ch13_results_blackout_eval`, `hk_hkex_ch17_share_schemes_eval`, `hk_hkex_ch18b_spac_eval`, `hk_hkex_ch37_debt_eval`, `hk_hkex_equity_mandates_eval` |
| **Accounting, Insolvency, Reporting Exemption & Demand Index** (`Cap. 6`, `32`, `380`, `622`) | Cap. 6 bankruptcy & Cap. 32 winding-up gates (HK$10k 21-day Form 1A demand vs. s. 10 no-floor debtor petition, HK$200k summary procedure, ORO deposits, 4y/5y max 8y discharge & post-`2016-11-01` s. 30AB suspension, 6m/24m/60m clawback windows, Cap. 32 s. 265 legacy caps vs. Cap. 380 PWIF subrogation), Cap. 622 Sch. 3 SME reporting-exemption size tests, Part 5 court-free capital reduction / buy-back out of capital / financial assistance (`ss. 204–207, 215–225, 257–266, 270, 283–289`), and Part 6 distributable profits / `s.379(3)` consolidation / `s.447` dormancy gates (`?packs=accounting`), plus the zero-PII agentic statutory demand index (`?packs=statutes`) | `hk_insolvency_gates_eval`, `hk_cap622_sch3_reporting_eval`, `hk_share_capital_part5_eval`, `hk_cap622_accounting_gates_eval`, `hk_cap588_afrc_pie_eval`, `hk_rules_demand_index` |
| **Cross-Border Corridors** (`HK` + `Mainland` / `SG` / `US` / `UK` / `IE`) | Multi-jurisdiction reconciliation for HK+SG+US private placements (`?packs=funds`, Cap. 571D / MAS / Reg D), HK+US banking AML & OFAC/CTA BOI (`?packs=securities`), and OECD BEPS 2.0 Pillar Two QDMTT/IIR/UTPR (HK+SG+UK+IE) + HK+Mainland+SG DTA withholding & beneficial ownership (`?packs=accounting`) | `hk_corridor_private_placement_eval`, `hk_corridor_aml_sanctions_eval`, `hk_corridor_pillar2_qdmtt_eval`, `hk_corridor_dta_wht_eval`, `hk_corridor_employment_termination_eval`, `hk_corridor_privacy_breach_eval` |

## Why Deterministic Grounding Matters (`10/10` vs. Illustrative `1/10` Baseline)

On our reproducible 10-prompt post-2025/2026 evaluation suite ([full scorecard & CLI runner](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/benchmarks/README.md)), an illustrative fixture of ungrounded pre-2026 answers (`benchmarks/fixtures/stale_pre2026_llm_responses.jsonl`, no model or date attribution) scores **`1/10`** with **`HK$3,789,266`** in cumulative numeric drift:

| Real-World Trap | `hk-rules-mcp` | Unassisted Baseline | Why Unassisted LLMs Miss It |
| :--- | :---: | :---: | :--- |
| **Cap. 117** `HK$105M` Residential Stamp Duty (`2026-06-15`) | `HK$5,750,000` | `HK$4,462,500` | Quotes pre-26 Feb 2026 `4.25%` cap (`-HK$1,287,500`) or skips `30%` notch |
| **Cap. 57** `"468"` New-Hire `10h, 10h, 50h, 20h` (first 4 wks) | `false` | `true` | Misses First Schedule **Note 1** excluding the first 3 weeks of employment |
| **Cap. 622K** Form `NAR1` Day 42 on Saturday, filed Monday | `HK$870` | `HK$105` | Falsely extends a non-holiday Saturday 42nd day to Monday |

```bash
python3 benchmarks/run_trap_benchmark.py --verify-ground-truth
python3 benchmarks/run_trap_benchmark.py --demo-baseline
```

## How Verification Works

Every evaluator computes in **exact integer cents and integer tenths of an hour** (floating-point math is blocked by CI AST checks) against `SHA-256`-locked clean-room parameter snapshots, and returns a machine-readable `verification_tier` alongside any `stale_weight_warning` for recent statutory cutoffs. Schedules that end or are reviewed on a known date (BR fees, rates concessions, Housing Authority limits, the minimum wage and ImmD's university lists) pin a `covered_until` date: past it, receipts still use the latest pinned figures but add `schedule_coverage_complete: false` and a `schedule_coverage_warning`, and step `verification_tier` down to `tier1_official_vectors`. Dates before the pinned figures start are either rejected or flagged the same way (`covered_from`).

<details>
<summary><strong>Under the hood: Lean 4.36.0 proofs, SHA-256 fact locks & local test commands</strong></summary>

- **Clean-Room Locked Parameters (`facts/`)**: `138` `SHA-256`-pinned official & clean-room schedules across `DATA.GOV.HK` / `1823.gov.hk` (`51` gazetted public holidays for `2025–2027`), `elegislation.gov.hk`, `GovHK`, `IRD`, `Labour Department`, `ImmD`, `Companies Registry`, `HKMA / HKDPB`, `Housing Authority`, `MPFA`, `RVD`, `Judiciary`, `SFC`, `HKEX`, `Competition Commission`, `Legal Aid`, `SWD`, `WFSFAA`, and cross-border clean-room regulatory parameters (`OECD`, `FinCEN / OFAC`, `MAS`, `HMRC`).
- **Stdlib-Only Integer Math Engine + FastAPI MCP/REST Runtime (`hk_rules_mcp/`)**: Zero-float arithmetic in `hk_rules_mcp/engine.py` and auto-discovered `hk_rules_mcp/rules/*.py` plugins (`1,689` official & clean-room test vectors), served over `stdio` and Streamable HTTP (`POST /mcp`, `POST /v1/eval/<tool>`) with per-IP rate limiting, allowlisted `roadmap.json` candidate-slug telemetry, Uvicorn socket access logs disabled by default (`HK_RULES_ACCESS_LOG=0`), and zero application payload/IP retention (managed cloud ingress platforms such as Google Cloud Run's `run.googleapis.com/requests` logs still record standard HTTP transport metadata under the cloud project's log-retention policy; see [SECURITY.md](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/SECURITY.md)).
- **Pure Lean `4.36.0` Kernel (`HKRules/`)**: Zero `Mathlib`, zero unproven axioms (`1,713` theorems auto-discovered via Lake globs, audited via auto-generated `.lake/build/ChecksGen.lean`, and classified in per-module `hk_rules_mcp/lean_kinds/*.json` fragments), compiling in under 3 seconds and differential-tested against Python in `tests/test_lean_parity.py`.
- **Run local verification**:
  ```bash
  pip install -e ".[dev]"
  bash scripts/check.sh --fast   # Fast Python, SHA-256 lock, Pages & 10-trap suite (no Lean install needed)
  bash scripts/check.sh          # Full Lean 4.36.0 kernel build + Python-vs-Lean differential parity
  ```

</details>

## Contributing

Know how a Hong Kong ordinance, tax allowance, regulatory threshold, or fee schedule works? You can ship a verified pure-Python rule plugin in ~10 minutes across 4 conflict-free files with **no Lean 4 install required** — read [CONTRIBUTING.md](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/CONTRIBUTING.md) (or [AGENTS.md](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/AGENTS.md) for coding agents) and grab any `[Good First Issue]` or `[Help Wanted]` task on the issue tracker.

## Disclaimer & License

`hk-rules-mcp` is independent open-source software licensed under the [MIT License](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/LICENSE) and is **not** affiliated with or endorsed by the HKSAR Government, SFC, HKEX, or HKICPA. Calculations are deterministic clean-room formalizations of published statutory and market rules for developer verification and AI-agent grounding, not legal, tax, or investment advice; see [NOTICE](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/NOTICE) for upstream IP boundaries.

<!-- mcp-name: io.github.DUCKJAIII/hk-rules-mcp -->
