#!/usr/bin/env python3
"""Compile bilingual (Traditional Chinese + English) editorial GitHub Pages (`docs/`) and `/llms.txt`.

Combines an editorial legal-infrastructure front page (warm ivory canvas, paper cards,
serif display typography, and dark-ink JSON-RPC receipts) with:
- Pre-rendered bilingual (`繁體中文 + English`) boundary & trap tables across all 5
  verified statutory engines in both static HTML (`docs/index.html`) and Markdown
  (`docs/llms.txt`, `docs/llms-full.txt`) so non-JS crawlers read exact verified figures.
- Deterministic URL query-parameter deep links (`?tool=stamp|emp468|tax|visa|deadline&...`)
  and a machine-readable JSON receipt in `#agent-receipt-json` backed by a pure-JS `BigInt`
  mirror differential-tested against Python and Lean 4.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp import engine  # noqa: E402
from hk_rules_mcp.mcp_server import TOOLS, VALID_PACKS, execute_tool, load_ha_limits, load_holidays, load_lock  # noqa: E402

DOCS_DIR = REPO_ROOT / "docs"
ROADMAP_PATH = REPO_ROOT / "roadmap.json"
ROADMAP_ISSUES_PATH = REPO_ROOT / "roadmap_issues.json"
PUBLIC_MCP_URL = "https://hk-rules-mcp-2yj6tk5jxq-df.a.run.app/mcp"

BAND_ZH_MAP: dict[str, str] = {
    "Up to HK$4,000,000: fixed HK$100": "HK$4,000,000 或以下：定額 HK$100",
    "Marginal relief HK$4,000,001 to HK$4,323,780: HK$100 + 20% of excess over HK$4,000,000": "邊際寬減（HK$4M–HK$4,323,780）：HK$100 + 超逾 400 萬部分的 20%",
    "HK$4,323,781 to HK$4,500,000: 1.5% rounded up to nearest HK$1": "HK$4,323,781–HK$4,500,000：1.5%（進位至最接近 HK$1）",
    "Marginal relief HK$4,500,001 to HK$4,935,480: HK$67,500 + 10% of excess over HK$4,500,000": "邊際寬減（HK$4.5M–HK$4,935,480）：HK$67,500 + 超逾 450 萬部分的 10%",
    "HK$4,935,481 to HK$6,000,000: 2.25% rounded up to nearest HK$1": "HK$4,935,481–HK$6,000,000：2.25%（進位至最接近 HK$1）",
    "Marginal relief HK$6,000,001 to HK$6,642,860: HK$135,000 + 10% of excess over HK$6,000,000": "邊際寬減（HK$6M–HK$6,642,860）：HK$135,000 + 超逾 600 萬部分的 10%",
    "HK$6,642,861 to HK$9,000,000: 3.0% rounded up to nearest HK$1": "HK$6,642,861–HK$9,000,000：3.0%（進位至最接近 HK$1）",
    "Marginal relief HK$9,000,001 to HK$10,080,000: HK$270,000 + 10% of excess over HK$9,000,000": "邊際寬減（HK$9M–HK$10,080,000）：HK$270,000 + 超逾 900 萬部分的 10%",
    "HK$10,080,001 to HK$20,000,000: 3.75% rounded up to nearest HK$1": "HK$10,080,001–HK$20,000,000：3.75%（進位至最接近 HK$1）",
    "Marginal relief HK$20,000,001 to HK$21,739,120: HK$750,000 + 10% of excess over HK$20,000,000": "邊際寬減（HK$20M–HK$21,739,120）：HK$750,000 + 超逾 2,000 萬部分的 10%",
    "HK$21,739,121 to HK$100,000,000: 4.25% rounded up to nearest HK$1": "HK$21,739,121–HK$100,000,000：4.25%（進位至最接近 HK$1）",
    "Marginal relief HK$100,000,001 to HK$109,574,470: HK$4,250,000 + 30% of excess over HK$100,000,000": "2026豪宅邊際寬減（HK$100M–HK$109,574,470）：HK$4,250,000 + 超逾 1 億部分的 30%",
    "Above HK$109,574,470: 6.5% rounded up to nearest HK$1": "HK$109,574,470 以上：2026新制 6.5%（進位至最接近 HK$1）",
}


def build_emp468_scenarios() -> list[dict[str, Any]]:
    specs = [
        {
            "title_zh": "第 4 週工時跌至 10h（4 週共 68h 成功補救）",
            "title_en": "Week-4 dip to 10h rescued by 68.0h 4-week sum",
            "hours_label": "20h, 20h, 18h, 10h (>= 2026-01-31)",
            "deep_link": "?tool=emp468&weeks=20,20,18,10&end=2026-01-31&prior=0#verifier",
            "args": {
                "weekly_records": [
                    {"week_end_date": "2026-01-31", "hours_tenths": 200},
                    {"week_end_date": "2026-02-07", "hours_tenths": 200},
                    {"week_end_date": "2026-02-14", "hours_tenths": 180},
                    {"week_end_date": "2026-02-21", "hours_tenths": 100},
                ],
                "prior_employment_weeks": 0,
            },
        },
        {
            "title_zh": "新入職首 3 週「註 1」陷阱（共 90h 仍不獲追溯）",
            "title_en": "Note 1 first-3-weeks new-hire trap (90h total still fails)",
            "hours_label": "10h, 10h, 50h, 20h (prior=0)",
            "deep_link": "?tool=emp468&weeks=10,10,50,20&end=2026-01-31&prior=0#verifier",
            "args": {
                "weekly_records": [
                    {"week_end_date": "2026-01-31", "hours_tenths": 100},
                    {"week_end_date": "2026-02-07", "hours_tenths": 100},
                    {"week_end_date": "2026-02-14", "hours_tenths": 500},
                    {"week_end_date": "2026-02-21", "hours_tenths": 200},
                ],
                "prior_employment_weeks": 0,
            },
        },
        {
            "title_zh": "跨 2026-01-18 生效日過渡（舊週仍受 18h 限制）",
            "title_en": "Non-retrospective 18 Jan 2026 straddle (pre-cutoff week needs 18h)",
            "hours_label": "17.5h x 4 (2026-01-17..02-07)",
            "deep_link": "?tool=emp468&weeks=17.5,17.5,17.5,17.5&end=2026-01-17&prior=0#verifier",
            "args": {
                "weekly_records": [
                    {"week_end_date": "2026-01-17", "hours_tenths": 175},
                    {"week_end_date": "2026-01-24", "hours_tenths": 175},
                    {"week_end_date": "2026-01-31", "hours_tenths": 175},
                    {"week_end_date": "2026-02-07", "hours_tenths": 175},
                ],
                "prior_employment_weeks": 0,
            },
        },
        {
            "title_zh": "新制每週穩定 17.0 小時（舊 418 不合資格，新 468 合資格）",
            "title_en": "Steady 17.0h/wk post-cutoff (fails old 418, passes 468)",
            "hours_label": "17h, 17h, 17h, 17h (>= 2026-01-31)",
            "deep_link": "?tool=emp468&weeks=17,17,17,17&end=2026-01-31&prior=0#verifier",
            "args": {
                "weekly_records": [
                    {"week_end_date": "2026-01-31", "hours_tenths": 170},
                    {"week_end_date": "2026-02-07", "hours_tenths": 170},
                    {"week_end_date": "2026-02-14", "hours_tenths": 170},
                    {"week_end_date": "2026-02-21", "hours_tenths": 170},
                ],
                "prior_employment_weeks": 0,
            },
        },
    ]
    return [{**sp, "res": execute_tool("hk_employment_eval", sp["args"])} for sp in specs]


def build_tax_scenarios() -> list[dict[str, Any]]:
    year = "2025/26"
    specs = [
        {
            "label_zh": "薪俸稅：年薪 HK$300,000（單身基本免稅額 13.2 萬 + MPF 1.5 萬）",
            "label_en": "Salaries: HK$300k gross (Basic HK$132k + HK$15k MPF)",
            "deep_link": f"?tool=tax&year_of_assessment={year}&type=salaries&income=300000&mpf=15000&ded=0&allow=132000#verifier",
            "args": {
                "year_of_assessment": year,
                "tax_type": "salaries",
                "gross_or_profits_cents": 30_000_000,
                "mpf_paid_cents": 1_500_000,
                "other_deductions_cents": 0,
                "allowances_cents": 13_200_000,
            },
        },
        {
            "label_zh": "薪俸稅：年薪 HK$600,000（MPF 封頂扣減 HK$18,000）",
            "label_en": "Salaries: HK$600k gross (MPF capped at HK$18,000)",
            "deep_link": f"?tool=tax&year_of_assessment={year}&type=salaries&income=600000&mpf=30000&ded=0&allow=132000#verifier",
            "args": {
                "year_of_assessment": year,
                "tax_type": "salaries",
                "gross_or_profits_cents": 60_000_000,
                "mpf_paid_cents": 3_000_000,
                "other_deductions_cents": 0,
                "allowances_cents": 13_200_000,
            },
        },
        {
            "label_zh": "薪俸稅：年薪 HK$2,500,000（轉用 15% 標準稅率封頂）",
            "label_en": "Salaries: HK$2.5M gross (15% standard rate cap kicks in)",
            "deep_link": f"?tool=tax&year_of_assessment={year}&type=salaries&income=2500000&mpf=18000&ded=0&allow=132000#verifier",
            "args": {
                "year_of_assessment": year,
                "tax_type": "salaries",
                "gross_or_profits_cents": 250_000_000,
                "mpf_paid_cents": 1_800_000,
                "other_deductions_cents": 0,
                "allowances_cents": 13_200_000,
            },
        },
        {
            "label_zh": "薪俸稅：年薪 HK$6,000,000（兩級制標準稅率：首 500 萬 15% / 餘額 16%）",
            "label_en": "Salaries: HK$6.0M gross (Two-tier 15% / 16% standard rate)",
            "deep_link": f"?tool=tax&year_of_assessment={year}&type=salaries&income=6000000&mpf=18000&ded=0&allow=132000#verifier",
            "args": {
                "year_of_assessment": year,
                "tax_type": "salaries",
                "gross_or_profits_cents": 600_000_000,
                "mpf_paid_cents": 1_800_000,
                "other_deductions_cents": 0,
                "allowances_cents": 13_200_000,
            },
        },
        {
            "label_zh": "有限公司兩級制利得稅：應評稅利潤 HK$3,000,000（首 200 萬 8.25% + 餘額 16.5%）",
            "label_en": "Corp Profits Tax: HK$3.0M profits (8.25% first HK$2M / 16.5% excess)",
            "deep_link": f"?tool=tax&year_of_assessment={year}&type=profits_corp&income=3000000&twotier=1#verifier",
            "args": {
                "year_of_assessment": year,
                "tax_type": "profits_corp",
                "gross_or_profits_cents": 300_000_000,
                "two_tier_elected": True,
            },
        },
    ]
    return [{**sp, "res": execute_tool("hk_tax_eval", sp["args"])} for sp in specs]


def build_visa_scenarios() -> list[dict[str, Any]]:
    specs = [
        {
            "label_zh": "高才通 TTPS A 類：年薪 >= HK$250 萬（免大學學位，首簽 36 個月）",
            "label_en": "TTPS Cat A: >= HK$2.5M annual income (no degree req, 36-month initial stay)",
            "deep_link": "?tool=visa&scheme=ttps&income=2800000&uni=0&grad5=0&exp=0#verifier",
            "args": {
                "scheme": "ttps",
                "annual_income_cents": 280_000_000,
                "has_eligible_uni_bachelor": False,
                "graduated_within_5_years": False,
                "work_experience_years": 0,
            },
        },
        {
            "label_zh": "高才通 TTPS B 類：百強合資格大學學士 + >= 3 年工作經驗（首簽 24 個月）",
            "label_en": "TTPS Cat B: Eligible top-uni bachelor + >= 3 yrs experience (24-month stay)",
            "deep_link": "?tool=visa&scheme=ttps&income=900000&uni=1&grad5=0&exp=4#verifier",
            "args": {
                "scheme": "ttps",
                "annual_income_cents": 90_000_000,
                "has_eligible_uni_bachelor": True,
                "graduated_within_5_years": False,
                "work_experience_years": 4,
            },
        },
        {
            "label_zh": "高才通 TTPS C 類：近 5 年內百強大學畢業但少於 3 年經驗（24 個月，受年度配額限制）",
            "label_en": "TTPS Cat C: Eligible uni grad within 5 yrs, < 3 yrs exp (24m, quota-subject)",
            "deep_link": "?tool=visa&scheme=ttps&income=360000&uni=1&grad5=1&exp=1#verifier",
            "args": {
                "scheme": "ttps",
                "annual_income_cents": 36_000_000,
                "has_eligible_uni_bachelor": True,
                "graduated_within_5_years": True,
                "work_experience_years": 1,
            },
        },
        {
            "label_zh": "優才計劃 QMAS 新制綜合計分制：12 項評核準則達 6 項最低門檻",
            "label_en": "Enhanced QMAS 12-criterion GPT: 6 of 12 criteria met (minimum gate)",
            "deep_link": "?tool=visa&scheme=qmas&prereq=1&qmas=6#verifier",
            "args": {
                "scheme": "qmas",
                "qmas_prerequisites_all_met": True,
                "qmas_criteria_flags": [True] * 6 + [False] * 6,
            },
        },
    ]
    return [{**sp, "res": execute_tool("hk_visa_eval", sp["args"])} for sp in specs]


def build_deadline_scenarios() -> list[dict[str, Any]]:
    specs = [
        {
            "label_zh": "NAR1 星期六不順延陷阱：第 42 日為非假期星期六（2026-06-13），星期一交表即屬逾期！",
            "label_en": "NAR1 Saturday Trap: 42nd day is non-holiday Sat 2026-06-13; Mon 2026-06-15 is LATE",
            "deep_link": "?tool=deadline&regime=cap622_nar1&anchor=2026-05-02&sub=2026-06-15&cat=private#verifier",
            "args": {
                "regime": "cap622_nar1",
                "anchor_date": "2026-05-02",
                "submission_date": "2026-06-15",
                "company_category": "private",
            },
        },
        {
            "label_zh": "NAR1 聖誕公眾假期 + 星期日順延（1823 憲報假期：12月25–27日順延至 12月28日準時）",
            "label_en": "NAR1 Christmas + Boxing Day + Sunday 1823 rollover (due 2026-12-28 on time)",
            "deep_link": "?tool=deadline&regime=cap622_nar1&anchor=2026-11-13&sub=2026-12-28&cat=private#verifier",
            "args": {
                "regime": "cap622_nar1",
                "anchor_date": "2026-11-13",
                "submission_date": "2026-12-28",
                "company_category": "private",
            },
        },
        {
            "label_zh": "NAR1 私人公司逾期 >3 個月至 <=6 個月（三級遞增註冊費）",
            "label_en": "NAR1 Private Company late >3 months to <=6 months escalating fee",
            "deep_link": "?tool=deadline&regime=cap622_nar1&anchor=2026-03-01&sub=2026-08-01&cat=private#verifier",
            "args": {
                "regime": "cap622_nar1",
                "anchor_date": "2026-03-01",
                "submission_date": "2026-08-01",
                "company_category": "private",
            },
        },
        {
            "label_zh": "NAR1 私人公司嚴重逾期 >9 個月（最高註冊費級別）",
            "label_en": "NAR1 Private Company >9 months late (maximum statutory registration fee)",
            "deep_link": "?tool=deadline&regime=cap622_nar1&anchor=2026-01-10&sub=2026-11-15&cat=private#verifier",
            "args": {
                "regime": "cap622_nar1",
                "anchor_date": "2026-01-10",
                "submission_date": "2026-11-15",
                "company_category": "private",
            },
        },
        {
            "label_zh": "Cap. 117 買賣合約 30 日打釐印限期（遇公眾假期 / 八號風球黑雨順延）",
            "label_en": "Cap. 117 30-day stamping time limit (holiday + T8/Black Rainstorm rollover)",
            "deep_link": "?tool=deadline&regime=cap117_stamping_30d&anchor=2026-11-25&sub=2026-12-28#verifier",
            "args": {
                "regime": "cap117_stamping_30d",
                "anchor_date": "2026-11-25",
                "submission_date": "2026-12-28",
            },
        },
    ]
    return [{**sp, "res": execute_tool("hk_deadline_penalty_eval", sp["args"])} for sp in specs]


def build_housing_markdown_section() -> str:
    ha_doc = load_ha_limits()
    nre_by_size = {
        int(r["household_size"]): int(r["monthly_income_limit_cents"])
        for r in ha_doc["prh_non_related_elderly_2026_27"]
    }
    prh_lines = [
        "### 6A. 公屋申請每月入息及資產淨值限額表 (`PRH 2026/27`, Effective `>= 2026-04-01`)",
        "",
        "| 家庭人數 / Size | 一般家庭每月入息限額 (註1可扣強積金) | 一般家庭資產淨值限額 | 全長者家庭 (>=60歲) 雙倍資產限額 (註2) | 非親屬長者住戶每月入息限額 |",
        "| :---: | ---: | ---: | ---: | ---: |",
    ]
    for row in ha_doc["prh_ordinary_family_2026_27"]:
        sz = int(row["household_size"])
        lbl = f"{row['label']} 人 ({row['label']}p)"
        r_ord = execute_tool(
            "hk_housing_eval",
            {
                "scheme": "prh",
                "household_size": sz,
                "monthly_gross_income_cents": int(row["monthly_income_limit_cents"]),
                "net_asset_cents": int(row["net_asset_limit_cents"]),
                "application_date": "2026-04-01",
            },
        )
        r_eld = execute_tool(
            "hk_housing_eval",
            {
                "scheme": "prh",
                "household_size": sz,
                "monthly_gross_income_cents": int(row["monthly_income_limit_cents"]),
                "net_asset_cents": int(row["all_elderly_60_plus_net_asset_limit_cents"]),
                "all_elderly_60_plus": True,
                "application_date": "2026-04-01",
            },
        )
        inc_hkd = r_ord["income_limit_cents"] // 100
        ast_hkd = r_ord["asset_limit_cents"] // 100
        eld_hkd = r_eld["asset_limit_cents"] // 100
        nre_txt = f"HK${nre_by_size[sz] // 100:,}" if sz in nre_by_size else "不適用 (N/A)"
        prh_lines.append(
            f"| {lbl} | HK${inc_hkd:,} | HK${ast_hkd:,} | HK${eld_hkd:,} | {nre_txt} |"
        )

    wf_1p = execute_tool(
        "hk_housing_eval",
        {"scheme": "hos_white_form", "household_size": 1, "monthly_gross_income_cents": 3_000_000, "net_asset_cents": 61_500_000},
    )
    wf_2p = execute_tool(
        "hk_housing_eval",
        {"scheme": "hos_white_form", "household_size": 2, "monthly_gross_income_cents": 6_000_000, "net_asset_cents": 123_000_000},
    )
    mpf_rescue = execute_tool(
        "hk_housing_eval",
        {"scheme": "prh", "household_size": 1, "earner_monthly_gross_incomes_cents": [1_390_000], "net_asset_cents": 20_000_000},
    )
    gsh_ex = execute_tool(
        "hk_housing_eval",
        {"scheme": "gsh_green_form", "household_size": 4, "monthly_gross_income_cents": 8_500_000, "net_asset_cents": 250_000_000, "has_valid_green_form_or_prh_tenancy": True},
    )
    hos_lines = [
        "",
        "### 6B. 居屋白表 (`HOS 2025` / 白居二 `WSM 2025`)、綠表 (`GSH`) 及強積金扣減基準案例",
        "",
        "| 計劃及基準案例 / Scheme & Worked Scenario | 每月入息上限 / Income Cap | 資產淨值上限 / Asset Cap | 核實判定 / Verified Verdict |",
        "| :--- | ---: | ---: | :--- |",
        f"| 居屋 / 白居二白表 1 人申請者 (`hos_white_form` / `wsm_white_form`, 1p) | HK${wf_1p['income_limit_cents'] // 100:,} | HK${wf_1p['asset_limit_cents'] // 100:,} | 懷孕滿 16 週胎兒可計作額外 1 名家庭成員 (`unborn_children_16w_plus >= 1`) |",
        f"| 居屋 / 白居二白表 2 人或以上家庭 (`hos_white_form` / `wsm_white_form`, 2p+) | HK${wf_2p['income_limit_cents'] // 100:,} | HK${wf_2p['asset_limit_cents'] // 100:,} | 申請人及家庭成員均不可擁有香港住宅物業 (`owns_hk_domestic_property = False`) |",
        f"| 1 人公屋總月薪 HK$13,900 扣減 5% 法定強積金 HK$695 (`Remark 1` MPF Rescue) | HK${mpf_rescue['income_limit_cents'] // 100:,} | HK${mpf_rescue['asset_limit_cents'] // 100:,} | 應評稅入息 `HK${mpf_rescue['assessable_monthly_income_cents'] // 100:,}` <= 上限：**合資格 (`{mpf_rescue['eligible']}`)** |",
        f"| 綠表居屋 / 綠置居公屋租戶或綠表資格證明書持有人 (`hos_green_form` / `gsh_green_form`) | 豁免入息上限 (`Exempt`) | 豁免資產上限 (`Exempt`) | 交還公屋或持有效綠表且無擁有香港住宅物業：**合資格 (`{gsh_ex['eligible']}`)** |",
    ]
    return "\n".join(prh_lines + hos_lines)



def load_roadmap_issue_overlay(path: Path = ROADMAP_ISSUES_PATH) -> dict[str, dict[str, int]]:
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Expected JSON object in {path}")
    issues_obj = raw.get("issues", {})
    if not isinstance(issues_obj, dict):
        raise ValueError(f"Expected 'issues' object in {path}")
    overlay: dict[str, dict[str, int]] = {}
    for mod_id, mapping in issues_obj.items():
        if not isinstance(mod_id, str) or not isinstance(mapping, dict):
            continue
        clean_entry: dict[str, int] = {}
        for key in ("issue", "lean_issue", "secondary_issue"):
            val = mapping.get(key)
            if isinstance(val, int) and not isinstance(val, bool) and val > 0:
                clean_entry[key] = val
        if clean_entry:
            overlay[mod_id] = clean_entry
    return overlay


def build_lean4_claim_url(repo_url: str, m: dict[str, Any], p_info: dict[str, Any]) -> str:
    base_url = repo_url.rstrip("/")
    mod_id = str(m["id"])
    target_tool = str(m.get("mcp_tool") or m.get("tool") or mod_id)
    paired_suffix = f" (paired Python Issue #{m['issue']})" if "issue" in m else ""
    title = f"[Help Wanted] Lean 4.36.0 Formalization & Differential Parity for {m['cap']} ({mod_id})"
    body = (
        f"<!-- hk-rules-backlog: {mod_id}:lean4 -->\n"
        f"## Voluntary Unpaid MIT Open-Source Contribution\n"
        f"All Lean proofs compile on pure `Lean 4.36.0` (`0` `Mathlib`, `0` `Float`, `0` `sorry` / `admit` / `axiom` / `native_decide`) "
        f"under the MIT License (`CONTRIBUTING.md` / `NOTICE`).\n\n"
        f"### Target Python Rule / MCP Tool & Paired Issue\n"
        f"- **Chapter ID:** `{mod_id}`\n"
        f"- **Pillar:** {p_info['name_en']} ({p_info['name_zh']})\n"
        f"- **Target Python Rule / MCP Tool:** `{target_tool}`{paired_suffix}\n"
        f"- **Ordinance / Effective Date:** {m['cap']} · `{m['effective']}`\n"
        f"- **Summary:** {m['summary_en']}\n\n"
        f"### Target Constructive Theorems (Auto-Audited via `.lake/build/ChecksGen.lean`)\n"
        f"- [ ] Formalize pure `Lean 4.36.0` definitions and constructive monotonicity, ceiling-bound, conservation, or effective-date routing theorems under `HKRules/Rules/` (auto-discovered by Lake globs and `.lake/build/ChecksGen.lean`)\n"
        f"- [ ] Generate the per-module theorem-kind fragment `hk_rules_mcp/lean_kinds/<module>.json` via `python3 scripts/lean_audit.py --write-kinds`\n\n"
        f"### CLI Subcommand & Differential Parity Sweep (`tests/test_lean_parity.py`)\n"
        f"- [ ] Export `def cliCommands` in the rule module (auto-registered in `HKRulesRegistry`) and add Python-vs-Lean differential parity sweeps in `tests/test_lean_parity.py` (or `tests/suites/test_{mod_id}_lean_parity.py`)\n"
    )
    return (
        f"{base_url}/issues/new"
        f"?labels={quote('help wanted')}"
        f"&title={quote(title, safe='')}"
        f"&body={quote(body, safe='')}"
    )


def _req_pos_int(val: Any, field: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val <= 0:
        raise ValueError(f"Expected positive integer for roadmap field {field!r}, got {val!r}")
    return val


def build_roadmap_board_html() -> str:
    roadmap = json.loads(ROADMAP_PATH.read_text(encoding="utf-8"))
    issue_overlay = load_roadmap_issue_overlay(ROADMAP_ISSUES_PATH)
    pillars = roadmap["pillars"]
    pillar_map = {p["id"]: p for p in pillars}
    modules: list[dict[str, Any]] = []
    for raw_m in roadmap["modules"]:
        m_copy = dict(raw_m)
        overlay_fields = issue_overlay.get(str(m_copy.get("id", "")), {})
        for field in ("issue", "lean_issue", "secondary_issue"):
            if field not in m_copy and field in overlay_fields:
                m_copy[field] = overlay_fields[field]
        if m_copy.get("status") == "unclaimed" and "issue" in m_copy:
            m_copy["status"] = "open"
        modules.append(m_copy)
    repo_url = roadmap.get("repository", "https://github.com/DUCKJAIII/hk-rules-mcp")
    if not isinstance(repo_url, str):
        raise ValueError(f"Invalid repository URL in roadmap.json: {repo_url!r}")
    repo_url = repo_url.rstrip("/")
    if not re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo_url):
        raise ValueError(f"Invalid repository URL in roadmap.json: {repo_url!r}")
    safe_repo_url = html.escape(repo_url, quote=True)
    total = len(modules)
    live_count = sum(1 for m in modules if m["status"] == "live")
    review_count = sum(1 for m in modules if m["status"] == "in_review")
    open_count = sum(1 for m in modules if m["status"] == "open")
    unclaimed_count = sum(1 for m in modules if m["status"] == "unclaimed")

    stage_defs = (
        ("vectors", "Vectors", "案例"),
        ("fact_pin", "Fact Pin", "數據鎖"),
        ("python", "Python", "Python"),
        ("lean4", "Lean 4", "Lean 4"),
    )

    pillar_tiles: list[str] = []
    for p in pillars:
        pid = p["id"]
        p_mods = [m for m in modules if m["pillar"] == pid]
        p_live = sum(1 for m in p_mods if m["status"] == "live")
        dots_html = "".join(
            f"<span class='pillar-dot {html.escape(m['status'], quote=True)}' title='{html.escape(m['cap'], quote=True)}'></span>"
            for m in p_mods
        )
        pillar_tiles.append(
            f"<button type='button' class='pillar-tile' data-roadmap-pillar='{html.escape(pid, quote=True)}' aria-pressed='false'>"
            f"<div class='pillar-tile-top'>"
            f"<span class='pillar-name'><span class='lang-en'>{html.escape(p['name_en'], quote=True)}</span>"
            f"<span class='lang-zh'>{html.escape(p['name_zh'], quote=True)}</span></span>"
            f"<span class='pillar-frac'><span class='lang-en'>{p_live}/{len(p_mods)} live</span>"
            f"<span class='lang-zh'>{p_live}/{len(p_mods)} 已上線</span></span>"
            f"</div>"
            f"<div class='pillar-dots' aria-hidden='true'>{dots_html}</div>"
            f"</button>"
        )

    cards: list[str] = []
    for m in modules:
        status = m["status"]
        pillar_id = m["pillar"]
        p_info = pillar_map[pillar_id]
        needs_roles = m.get("needs_roles", [])
        roles_attr = ",".join(needs_roles)
        stages = m["stages"]

        stage_chips = []
        for sk, en_lbl, zh_lbl in stage_defs:
            st_val = stages.get(sk, "open")
            stage_chips.append(
                f"<span class='stage-chip stage-{html.escape(st_val, quote=True)}'>"
                f"<span class='lang-en'>{html.escape(en_lbl, quote=True)}</span>"
                f"<span class='lang-zh'>{html.escape(zh_lbl, quote=True)}</span>"
                f"</span>"
            )
        stage_track_html = f"<div class='stage-track' aria-label='Verification pipeline'>{''.join(stage_chips)}</div>"

        trap_html = ""
        if status != "live":
            trap_html = (
                f"<div class='trap-callout'>"
                f"<span class='trap-label'><span class='lang-en'>LLM Trap</span><span class='lang-zh'>模型常見盲點</span></span>"
                f"<p class='trap-text'><span class='lang-en'>{html.escape(m['trap_en'], quote=True)}</span>"
                f"<span class='lang-zh'>{html.escape(m['trap_zh'], quote=True)}</span></p>"
                f"</div>"
            )

        if status == "live":
            if "Tier 3" in m["tier"]:
                short_tier = "Tier 3"
            elif "Tier 2" in m["tier"]:
                short_tier = "Tier 2"
            else:
                short_tier = "Tier 1"
            pill_html = (
                f"<span class='status-pill status-live'>"
                f"<span class='lang-en'>Live · {html.escape(short_tier, quote=True)}</span>"
                f"<span class='lang-zh'>已上線 · {html.escape(short_tier, quote=True)}</span>"
                f"</span>"
            )
            action_parts: list[str] = []
            if m.get("ref_id") and m.get("tool"):
                action_parts.append(
                    f"<button type='button' class='btn btn-ghost btn-sm' data-open-ref='{html.escape(m['ref_id'], quote=True)}'>"
                    f"<span class='lang-en'>Open Schedule ↓</span><span class='lang-zh'>展開對照表 ↓</span></button>"
                    f"<button type='button' class='btn btn-primary btn-sm' data-jump-tool='{html.escape(m['tool'], quote=True)}'>"
                    f"<span class='lang-en'>Calculator →</span><span class='lang-zh'>打開計算機 →</span></button>"
                )
            else:
                mcp_label = m.get("mcp_tool") or m["id"]
                action_parts.append(
                    f"<code class='inline-code'>MCP · {html.escape(str(mcp_label), quote=True)}</code>"
                )
            if stages.get("lean4") != "done" and (stages.get("lean4") == "open" or "lean4" in needs_roles):
                if "lean_issue" in m:
                    lean_issue_num = _req_pos_int(m["lean_issue"], "lean_issue")
                    action_parts.append(
                        f"<a href='{safe_repo_url}/issues/{lean_issue_num}' target='_blank' rel='noopener noreferrer' class='btn btn-ghost btn-sm'>"
                        f"<span class='lang-en'>Lean 4 #{lean_issue_num} ↗</span>"
                        f"<span class='lang-zh'>Lean 4 #{lean_issue_num} ↗</span></a>"
                    )
                else:
                    lean_claim_url = build_lean4_claim_url(repo_url, m, p_info)
                    action_parts.append(
                        f"<a href='{html.escape(lean_claim_url, quote=True)}' target='_blank' rel='noopener noreferrer' class='btn btn-ghost btn-sm'>"
                        f"<span class='lang-en'>Prove in Lean 4 ↗</span>"
                        f"<span class='lang-zh'>認領 Lean 4 證明 ↗</span></a>"
                    )
            actions_html = "".join(action_parts)
        elif status == "in_review":
            pr_num = _req_pos_int(m["pr"], "pr")
            pill_html = (
                f"<span class='status-pill status-review'>"
                f"<span class='lang-en'>In Review · PR #{pr_num}</span>"
                f"<span class='lang-zh'>審核中 · PR #{pr_num}</span>"
                f"</span>"
            )
            action_parts = [
                f"<a href='{safe_repo_url}/pull/{pr_num}' target='_blank' rel='noopener noreferrer' class='btn btn-primary btn-sm'>PR #{pr_num} ↗</a>"
            ]
            if "issue" in m:
                issue_num = _req_pos_int(m["issue"], "issue")
                action_parts.append(
                    f"<a href='{safe_repo_url}/issues/{issue_num}' target='_blank' rel='noopener noreferrer' class='btn btn-ghost btn-sm'>Issue #{issue_num} ↗</a>"
                )
            if "lean_issue" in m:
                lean_issue_num = _req_pos_int(m["lean_issue"], "lean_issue")
                action_parts.append(
                    f"<a href='{safe_repo_url}/issues/{lean_issue_num}' target='_blank' rel='noopener noreferrer' class='btn btn-ghost btn-sm'>"
                    f"<span class='lang-en'>Lean 4 #{lean_issue_num} ↗</span>"
                    f"<span class='lang-zh'>Lean 4 #{lean_issue_num} ↗</span></a>"
                )
            actions_html = "".join(action_parts)
        elif status == "open":
            issue_num = _req_pos_int(m["issue"], "issue")
            pill_html = (
                f"<span class='status-pill status-open'>"
                f"<span class='lang-en'>Open · #{issue_num}</span>"
                f"<span class='lang-zh'>開放中 · #{issue_num}</span>"
                f"</span>"
            )
            action_parts = [
                f"<a href='{safe_repo_url}/issues/{issue_num}' target='_blank' rel='noopener noreferrer' class='btn btn-primary btn-sm'>Issue #{issue_num} ↗</a>"
            ]
            if "lean_issue" in m:
                lean_issue_num = _req_pos_int(m["lean_issue"], "lean_issue")
                action_parts.append(
                    f"<a href='{safe_repo_url}/issues/{lean_issue_num}' target='_blank' rel='noopener noreferrer' class='btn btn-ghost btn-sm'>"
                    f"<span class='lang-en'>Lean 4 #{lean_issue_num} ↗</span>"
                    f"<span class='lang-zh'>Lean 4 #{lean_issue_num} ↗</span></a>"
                )
            if "secondary_issue" in m:
                sec_issue_num = _req_pos_int(m["secondary_issue"], "secondary_issue")
                action_parts.append(
                    f"<a href='{safe_repo_url}/issues/{sec_issue_num}' target='_blank' rel='noopener noreferrer' class='btn btn-ghost btn-sm'>Issue #{sec_issue_num} ↗</a>"
                )
            actions_html = "".join(action_parts)
        else:
            pill_html = (
                f"<span class='status-pill status-unclaimed'>"
                f"<span class='lang-en'>Unclaimed</span>"
                f"<span class='lang-zh'>待認領</span>"
                f"</span>"
            )
            claim_title = f"[{m['cap']}] Claim Chapter: {m['title_en']} ({m['id']})"
            source_line = m.get("source_hint") or "https://www.elegislation.gov.hk / DATA.GOV.HK"
            claim_body = (
                f"<!-- hk-rules-backlog: {m['id']}:python -->\n"
                f"## Chapter Metadata\n"
                f"- **Chapter ID:** `{m['id']}`\n"
                f"- **Pillar:** {p_info['name_en']} ({p_info['name_zh']})\n"
                f"- **Ordinance / Ref:** {m['cap']}\n"
                f"- **Effective Date:** {m['effective']}\n"
                f"- **LLM Trap:** {m['trap_en']}\n\n"
                f"## Official .gov.hk Source Checklist\n"
                f"- [ ] Verify primary official source: {source_line}\n"
                f"- [ ] Confirm effective-date cutoff (`{m['effective']}`) and boundary thresholds\n\n"
                f"## 4-Role Contribution Checklist (Unpaid MIT Open Source)\n"
                f"- [ ] **1. Domain Vectors (No Code):** Submit 3+ official worked examples in `vectors/suites/<module>.json`\n"
                f"- [ ] **2. Fact Pin (JSON):** Lock official rate/threshold schedule SHA-256 in `facts/pins/<module>.json`\n"
                f"- [ ] **3. Python Dev:** Implement integer-cent evaluator in `hk_rules_mcp/rules/<module>.py` + `tests/suites/test_<module>.py` boundary sweeps\n"
                f"- [ ] **4. Lean 4 Prover:** Formalize monotonicity theorem in `HKRules/Rules/` + parity test\n"
            )
            claim_url = f"{repo_url}/issues/new?title={quote(claim_title, safe='')}&body={quote(claim_body, safe='')}"
            action_parts = [
                f"<a href='{html.escape(claim_url, quote=True)}' target='_blank' rel='noopener noreferrer' class='btn btn-primary btn-sm'>"
                f"<span class='lang-en'>Claim Chapter ↗</span><span class='lang-zh'>認領章節 ↗</span></a>"
            ]
            if "lean_issue" in m:
                lean_issue_num = _req_pos_int(m["lean_issue"], "lean_issue")
                action_parts.append(
                    f"<a href='{safe_repo_url}/issues/{lean_issue_num}' target='_blank' rel='noopener noreferrer' class='btn btn-ghost btn-sm'>"
                    f"<span class='lang-en'>Lean 4 #{lean_issue_num} ↗</span>"
                    f"<span class='lang-zh'>Lean 4 #{lean_issue_num} ↗</span></a>"
                )
            actions_html = "".join(action_parts)

        cards.append(
            f"<article class='roadmap-card' data-roadmap-status='{html.escape(status, quote=True)}' data-roadmap-pillar='{html.escape(pillar_id, quote=True)}' data-roadmap-roles='{html.escape(roles_attr, quote=True)}'>"
            f"<div class='roadmap-card-head'>"
            f"<span class='roadmap-cap'>"
            f"<span class='lang-en'>{html.escape(p_info['name_en'], quote=True)}</span>"
            f"<span class='lang-zh'>{html.escape(p_info['name_zh'], quote=True)}</span>"
            f" · {html.escape(m['cap'], quote=True)} · {html.escape(m['effective'], quote=True)}</span>"
            f"{pill_html}"
            f"</div>"
            f"<h3 class='roadmap-title'><span class='lang-en'>{html.escape(m['title_en'], quote=True)}</span>"
            f"<span class='lang-zh'>{html.escape(m['title_zh'], quote=True)}</span></h3>"
            f"<p class='roadmap-summary'><span class='lang-en'>{html.escape(m['summary_en'], quote=True)}</span>"
            f"<span class='lang-zh'>{html.escape(m['summary_zh'], quote=True)}</span></p>"
            f"{stage_track_html}"
            f"{trap_html}"
            f"<div class='roadmap-card-actions'>{actions_html}</div>"
            f"</article>"
        )

    progress_html = (
        f"<div class='roadmap-progress'>"
        f"<div class='roadmap-legend'>"
        f"<span><span class='lang-en'>{total} Chapters · {len(pillars)} Pillars</span>"
        f"<span class='lang-zh'>共 {total} 個章節 · {len(pillars)} 大範疇</span></span>"
        f"<div class='roadmap-legend-items'>"
        f"<span class='roadmap-legend-item'><span class='roadmap-dot live'></span><span class='lang-en'>Live ({live_count})</span><span class='lang-zh'>已上線 ({live_count})</span></span>"
        f"<span class='roadmap-legend-item'><span class='roadmap-dot review'></span><span class='lang-en'>In Review ({review_count})</span><span class='lang-zh'>審核中 ({review_count})</span></span>"
        f"<span class='roadmap-legend-item'><span class='roadmap-dot open'></span><span class='lang-en'>Open Issues ({open_count})</span><span class='lang-zh'>開放議題 ({open_count})</span></span>"
        f"<span class='roadmap-legend-item'><span class='roadmap-dot unclaimed'></span><span class='lang-en'>Unclaimed Atlas ({unclaimed_count})</span><span class='lang-zh'>待認領章節 ({unclaimed_count})</span></span>"
        f"</div></div>"
        f"<div class='roadmap-bar' role='img' aria-label='Atlas progress: {live_count} live, {review_count} in review, {open_count} open, {unclaimed_count} unclaimed'>"
        f"<div class='roadmap-bar-seg live' style='flex:{live_count}'></div>"
        f"<div class='roadmap-bar-seg review' style='flex:{review_count}'></div>"
        f"<div class='roadmap-bar-seg open' style='flex:{open_count}'></div>"
        f"<div class='roadmap-bar-seg unclaimed' style='flex:{unclaimed_count}'></div>"
        f"</div></div>"
    )

    pillars_strip_html = (
        f"<div class='atlas-pillars' role='group' aria-label='Filter by statutory pillar'>\n"
        + "\n".join(pillar_tiles)
        + "\n</div>"
    )

    filters_html = (
        f"<div class='roadmap-filters' role='group' aria-label='Filter by contributor role'>"
        f"<button type='button' class='roadmap-filter-btn active' data-roadmap-role='all' aria-pressed='true'>"
        f"<span class='lang-en'>All ({total})</span><span class='lang-zh'>全部 ({total})</span></button>"
        f"<button type='button' class='roadmap-filter-btn' data-roadmap-role='live' aria-pressed='false'>"
        f"<span class='lang-en'>Live ({live_count})</span><span class='lang-zh'>已上線 ({live_count})</span></button>"
        f"<button type='button' class='roadmap-filter-btn' data-roadmap-role='vectors' aria-pressed='false'>"
        f"<span class='lang-en'>Domain Vectors · No Code</span><span class='lang-zh'>法例案例（無需寫程式）</span></button>"
        f"<button type='button' class='roadmap-filter-btn' data-roadmap-role='fact_pin' aria-pressed='false'>"
        f"<span class='lang-en'>Fact Pin · JSON</span><span class='lang-zh'>官方數據鎖定（JSON）</span></button>"
        f"<button type='button' class='roadmap-filter-btn' data-roadmap-role='python' aria-pressed='false'>"
        f"<span class='lang-en'>Python Dev</span><span class='lang-zh'>Python 開發</span></button>"
        f"<button type='button' class='roadmap-filter-btn' data-roadmap-role='lean4' aria-pressed='false'>"
        f"<span class='lang-en'>Lean 4 Prover</span><span class='lang-zh'>Lean 4 定理證明</span></button>"
        f"</div>"
    )

    count_bar_html = (
        f"<div class='atlas-count-bar'>"
        f"<span id='roadmap-count' class='atlas-count-text'>"
        f"<span class='lang-en'>Showing {total} of {total} chapters</span>"
        f"<span class='lang-zh'>顯示 {total} / {total} 個章節</span></span>"
        f"<button type='button' id='roadmap-reset-btn' class='btn btn-ghost btn-sm' hidden>"
        f"<span class='lang-en'>Reset filters</span><span class='lang-zh'>重設篩選</span></button>"
        f"</div>"
    )

    grid_html = "<div class='roadmap-grid'>\n" + "\n".join(cards) + "\n</div>"

    empty_html = (
        f"<div id='roadmap-empty' class='atlas-empty' hidden>"
        f"<p><span class='lang-en'>No chapters match this pillar and contributor role combination.</span>"
        f"<span class='lang-zh'>此範疇與貢獻角色組合暫無符合的法例章節。</span></p>"
        f"<button type='button' id='roadmap-empty-reset' class='btn btn-ghost btn-sm'>"
        f"<span class='lang-en'>Reset filters</span><span class='lang-zh'>顯示全部章節</span></button>"
        f"</div>"
    )

    credit_html = (
        f"<div class='atlas-credit-note'>"
        f"<span class='lang-en'>Contributor Attribution: every merged rule credits its <strong>Vector Author</strong>, <strong>Fact Pinner</strong>, <strong>Python Implementer</strong>, and <strong>Lean 4 Prover</strong> on the Atlas and in <code class='inline-code'>hk_rules_manifest</code>.</span>"
        f"<span class='lang-zh'>貢獻者署名機制：每項合併的法例規則均會於覆蓋版圖及 <code class='inline-code'>hk_rules_manifest</code> 永久列明<strong>法例案例提供者</strong>、<strong>官方數據鎖定者</strong>、<strong>Python 開發者</strong>及<strong>Lean 4 證明者</strong>。</span>"
        f"</div>"
    )

    return "\n" + "\n".join(
        [progress_html, pillars_strip_html, filters_html, count_bar_html, grid_html, empty_html, credit_html]
    ) + "\n"


def _replace_marker(doc: str, start_tag: str, end_tag: str, payload: str) -> str:
    if start_tag in payload or end_tag in payload:
        raise ValueError(f"Marker payload must not contain {start_tag!r} or {end_tag!r}")
    pattern = re.compile(re.escape(start_tag) + r".*?" + re.escape(end_tag), re.DOTALL)
    replacement = f"{start_tag}{payload}{end_tag}"
    updated, count = pattern.subn(lambda _: replacement, doc, count=1)
    if count != 1:
        raise RuntimeError(f"Expected marker pair {start_tag} .. {end_tag} in docs/ asset (found {count})")
    return updated


def build_outputs() -> dict[str, str]:
    grid = engine.emit_boundary_grid()
    lock = load_lock()
    holidays = load_holidays()
    holiday_pin = next(p for p in lock["pins"] if p["file"] == "facts/hk_public_holidays.json")

    emp_rows = build_emp468_scenarios()
    tax_rows = build_tax_scenarios()
    visa_rows = build_visa_scenarios()
    deadline_rows = build_deadline_scenarios()

    tool_list_md = ", ".join(f"`{t['name']}`" for t in TOOLS)
    packs_list_md = ", ".join(f"`{p}`" for p in VALID_PACKS)
    llms_txt = f"""# hk-rules-mcp · 香港法定、會計及證券規則驗證引擎 (Verifiable HK Statutory, Accounting & Securities Rules Bridge)

> MIT open-source Lean 4 (`0` unproven assumptions) + pure-Python integer-cent MCP server (`{PUBLIC_MCP_URL}`, supporting `?profile=compact` and `?packs=...`) + zero-backend bilingual (`繁體中文 / English`) browser verifier for post-2025/2026 Hong Kong ordinances and live `DATA.GOV.HK` (`1823`) public holidays.

## Bilingual Search Index · 中英搜尋關鍵字
1. **香港印花稅計算機 2026 (`Cap. 117` Stamp Duty, effective `2026-02-26`)**: 買樓從價印花稅第1標準第1部及第2標準 (`Scale 1 Part 1 / Scale 2`), 1億以上豪宅新稅率 `6.5%` (HK$100M–HK$109,574,470 邊際寬減 `HK$4,250,000 + 30%`), 400萬或以下細價樓定額 `HK$100`, 非住宅工商舖第3標準 (`Scale 3` 上限 `4.25%`), 租約釐印費 (`0.25% / 0.5% / 1%`), 港股股票印花稅 (`0.1% x 2 + HK$5`), 不足 HK$1 進位至最接近 HK$1.
2. **僱傭條例「468」連續性合約計算機 (`Cap. 57` Continuous Contract `"468"`, effective `2026-01-18`)**: 兼職工時門檻由每週 18 小時降至 `17.0` 小時，或連續 4 週合計 `68.0` 小時；嚴格執行勞工處《僱傭條例》第一附表**註 1（新入職首 3 星期不適用 68 小時合計補救）**及 `2026-01-18` 不具追溯力過渡條款。
3. **香港薪俸稅及兩級制利得稅計算機 (`IRD` 2025/26 & 2026/27 Salaries & Profits Tax)**: 累進稅率 (`2% / 6% / 10% / 14% / 17%`) 與兩級制標準稅率 (首 HK$500萬 `15%` / 餘額 `16%`) 取較低者，強積金強制性供款扣稅上限 `HK$18,000`，有限公司兩級制利得稅 (首 HK$200萬 `8.25%` / 餘額 `16.5%`，最高慳稅 `HK$165,000`)。`year_of_assessment` 預設為 `2026/27`，沒有一次性寬減。選用 `2025/26` 時寬減 100%，每宗上限 HK$3,000。
4. **入境處高才通及優才計劃資格評估 (`ImmD` Enhanced `TTPS` & `QMAS`)**: 高才通 A 類年薪 `>= HK$2,500,000` 免學位首簽 **36 個月**（B / C 類 24 個月）；優才計劃新制綜合計分制 **12 項評核準則須達至少 6 項**。
5. **公司註冊處週年申報表 `NAR1` 限期及逾期費用 + `1823` 公眾假期順延 (`Cap. 622` & `Cap. 117` Deadlines)**: 私人公司 `NAR1` 遞增註冊費 (`HK$105 / HK$870 / HK$1,740 / HK$2,610 / HK$3,480`)，**第 42 日如遇非公眾假期星期六絕不順延**（星期一交表即收 `HK$870`），星期日、憲報公眾假期（已鎖定 `{len(holidays)}` 個 `2025–2027` 政府 `1823` 假期，SHA-256 `{holiday_pin['sha256'][:16]}...`）及八號風球 / 黑雨順延。
6. **房委會公屋 (`PRH`) / 居屋白表 (`HOS` / 白居二 `WSM`) / 綠置居 (`GSH`) 入息及資產限額審查 (`2026/27` effective `2026-04-01`)**: `1` 至 `10+` 人家庭入息及資產淨值上限（1人 `HK$13,230 / HK$295,000` 至 10人以上 `HK$69,150 / HK$974,000`）、全長者家庭（60歲或以上）資產限額**雙倍**（註2）、法定 `5%` 強制性強積金供款扣減（上限每人每月 `HK$1,500`，註1）、居屋白表 1 人 (`HK$30,000 / HK$615,000`) 及 2 人或以上 (`HK$60,000 / HK$1,230,000`，懷孕滿 16 週胎兒計入人數)，以及綠表 / 綠置居豁免入息及資產上限。

## Deterministic Browser URL Deep Links (DOM JSON Extraction via `#agent-receipt-json`)
Browser agents can open `index.html` with query parameters to pre-compute any scenario and read the canonical JSON receipt from `<pre id="agent-receipt-json">`:
- **Stamp Duty (`Cap. 117`)**: `./index.html?tool=stamp&kind=residential&price=105000000&date=2026-06-15`
- **Employment `"468"` (`Cap. 57`)**: `./index.html?tool=emp468&weeks=20,20,18,10&end=2026-01-31&prior=0`
- **Salaries & Profits Tax (`IRD`)**: `./index.html?tool=tax&year_of_assessment=2025/26&type=salaries&income=600000&mpf=30000&ded=0&allow=132000`
  Only YA 2025/26 includes the one-off 100% reduction, capped at HK$3,000 per case. The default is 2026/27. Omit `allow` for the selected year’s basic allowance or use `allow=0` for none.
- **Talent Visas (`ImmD`)**: `./index.html?tool=visa&scheme=ttps&income=2800000&uni=0&grad5=0&exp=0`
- **Filing Deadlines & Holiday Rollover (`NAR1` / `Cap. 117`)**: `./index.html?tool=deadline&regime=cap622_nar1&anchor=2026-05-02&sub=2026-06-15&cat=private`

## Machine-Readable Endpoints & Source
- Live Streamable HTTP MCP (Hong Kong hosted): `{PUBLIC_MCP_URL}` (or `{PUBLIC_MCP_URL}?profile=compact` for constant-token 4-tool routing)
- Authority Packs (`?packs=`): {packs_list_md}
- Full pre-solved bilingual tables (verified boundary tables): `./llms-full.txt`
- MCP Tools (`POST /mcp` or `--stdio`, {len(TOOLS)} live): {tool_list_md}
- Receipt honesty fields: `verification_tier`, `stale_weight_warning`, and for dated schedules `schedule_coverage_complete` / `schedule_covered_from` / `schedule_covered_until` / `schedule_coverage_warning` (outside the covered dates the nearest pinned figures are returned and the tier steps down to `tier1_official_vectors`)
- Source & Lean 4 proofs: https://github.com/DUCKJAIII/hk-rules-mcp
"""

    stamp_md = [
        "| 樓價 / Consideration | 住宅 Scale 2 (>=2026-02-26) | 非住宅 Scale 3 / 舊制 (2025-02-26..2026-02-25) | 2026 差額 | 法定稅階及邊際寬減 / Statutory Formula Band |",
        "| ---: | ---: | ---: | ---: | :--- |",
    ]
    stamp_html = []
    for r in grid:
        p = r["price_hkd"]
        s2 = r["scale2_2026_hkd"]
        s3 = r["scale3_or_pre2026_hkd"]
        delta = r["delta_2026_hkd"]
        band_en = r["band"]
        band_zh = BAND_ZH_MAP.get(band_en, band_en)
        link = f"?tool=stamp&amp;kind=residential&amp;price={p}&amp;date=2026-06-15#verifier"
        stamp_md.append(
            f"| HK${p:,} | HK${s2:,} | HK${s3:,} | +HK${delta:,} | {band_zh} · {band_en} |"
        )
        stamp_html.append(
            f"<tr><td class='num'><a href='{link}' class='gold-link'>HK${p:,}</a></td>"
            f"<td class='num strong'>HK${s2:,}</td>"
            f"<td class='num'>HK${s3:,}</td>"
            f"<td class='num'>+HK${delta:,}</td>"
            f"<td><span class='lang-zh'>{html.escape(band_zh)}</span><span class='lang-en'>{html.escape(band_en)}</span></td></tr>"
        )

    emp_md = [
        "| 情境 / Scenario | 4 週工時 / Weekly Hours | 新制 468 連續性合約 | 舊制 418 | 每週判定 / Verdicts |",
        "| :--- | :--- | :---: | :---: | :--- |",
    ]
    emp_html = []
    for row in emp_rows:
        res = row["res"]
        ok468_zh = "符合" if res["is_continuous_contract"] else "不符合"
        ok468_en = "True" if res["is_continuous_contract"] else "False"
        ok468 = f"{ok468_zh} ({ok468_en})"
        ok418_zh = "符合" if res["legacy_418_would_qualify"] else "不符合"
        ok418_en = "True" if res["legacy_418_would_qualify"] else "False"
        ok418 = f"{ok418_zh} ({ok418_en})"
        v_str = json.dumps(res["week_verdicts"])
        emp_md.append(
            f"| {row['title_zh']} / {row['title_en']} | `{row['hours_label']}` | **{ok468}** | {ok418} | `{v_str}` |"
        )
        emp_html.append(
            f"<tr><td><span class='lang-zh'><strong>{html.escape(row['title_zh'])}</strong></span>"
            f"<span class='lang-en'><strong>{html.escape(row['title_en'])}</strong></span></td>"
            f"<td><a href='{html.escape(row['deep_link'])}' class='gold-link'><code class='inline-code'>{html.escape(row['hours_label'])}</code></a></td>"
            f"<td class='strong'><span class='lang-zh'>{ok468_zh}</span><span class='lang-en'>{ok468_en}</span></td>"
            f"<td><span class='lang-zh'>{ok418_zh}</span><span class='lang-en'>{ok418_en}</span></td>"
            f"<td><code class='inline-code'>{html.escape(v_str)}</code></td></tr>"
        )

    tax_md = [
        "| 稅項情境 / Tax Scenario | 應繳稅款 / Tax Payable | 稅制說明 / Applied Rate |",
        "| :--- | ---: | :--- |",
    ]
    tax_html = []
    for row in tax_rows:
        res = row["res"]
        payable_hkd = res["tax_payable_cents"] // 100
        if "standard_rate_capped" in res:
            if res["standard_rate_capped"]:
                note_zh = "已觸發標準稅率封頂（15% / 16%）"
                note_en = "Standard rate capped (15% / 16%)"
            else:
                note_zh = "累進稅率較低（2%–17%）"
                note_en = "Progressive 2%–17% lower"
        else:
            sav = res["two_tier_savings_cents"] // 100
            note_zh = f"兩級制慳稅 HK${sav:,}"
            note_en = f"Two-tier saves HK${sav:,}"
        reduction = res["tax_reduction_cents"] // 100
        year = res["year_of_assessment"]
        note_zh += f" · {year} 已扣寬減 HK${reduction:,}"
        note_en += f" · {year} reduction of HK${reduction:,} applied"
        note = f"{note_zh} ({note_en})"
        tax_md.append(
            f"| {row['label_zh']} / {row['label_en']} | HK${payable_hkd:,} | {note} |"
        )
        tax_html.append(
            f"<tr><td><a href='{html.escape(row['deep_link'])}' class='gold-link'>"
            f"<span class='lang-zh'><strong>{html.escape(row['label_zh'])}</strong></span>"
            f"<span class='lang-en'><strong>{html.escape(row['label_en'])}</strong></span></a></td>"
            f"<td class='num strong'>HK${payable_hkd:,}</td>"
            f"<td><span class='lang-zh'>{html.escape(note_zh)}</span><span class='lang-en'>{html.escape(note_en)}</span></td></tr>"
        )

    visa_md = [
        "| 簽證計劃情境 / Talent Visa Scenario | 資格 / Eligible | 類別或分數 / Category or Score | 首簽逗留期 / Initial Stay |",
        "| :--- | :---: | :--- | :---: |",
    ]
    visa_html = []
    cat_zh_map = {
        "Category A": "A 類",
        "Category B": "B 類",
        "Category C (annual quota applies)": "C 類（設年度配額）",
    }
    for row in visa_rows:
        res = row["res"]
        elig_zh = "合資格" if res["eligible"] else "不合資格"
        elig_en = "True" if res["eligible"] else "False"
        elig_txt = f"{elig_zh} ({elig_en})"
        if "category" in res:
            cat_en = res["category"]
            cat_zh = cat_zh_map.get(cat_en, cat_en)
            cat_txt = cat_en
            stay_zh = f"{res['initial_stay_months']} 個月"
            stay_en = f"{res['initial_stay_months']} months"
            stay_txt = f"{stay_zh} ({stay_en})"
        else:
            cat_zh = f"優才 {res['criteria_met']}/12 項達標（門檻 6 項）"
            cat_en = f"QMAS {res['criteria_met']}/12 criteria (req 6)"
            cat_txt = f"QMAS {res['criteria_met']}/12 項達標 (req 6)"
            stay_zh = "24–36 個月（按計劃條款）"
            stay_en = "24–36 months (scheme rules)"
            stay_txt = "24–36 個月 (scheme rules)"
        visa_md.append(
            f"| {row['label_zh']} / {row['label_en']} | **{elig_txt}** | `{cat_txt}` | {stay_txt} |"
        )
        visa_html.append(
            f"<tr><td><a href='{html.escape(row['deep_link'])}' class='gold-link'>"
            f"<span class='lang-zh'><strong>{html.escape(row['label_zh'])}</strong></span>"
            f"<span class='lang-en'><strong>{html.escape(row['label_en'])}</strong></span></a></td>"
            f"<td class='strong'><span class='lang-zh'>{elig_zh}</span><span class='lang-en'>{elig_en}</span></td>"
            f"<td><code class='inline-code'><span class='lang-zh'>{html.escape(cat_zh)}</span><span class='lang-en'>{html.escape(cat_en)}</span></code></td>"
            f"<td class='num'><span class='lang-zh'>{html.escape(stay_zh)}</span><span class='lang-en'>{html.escape(stay_en)}</span></td></tr>"
        )

    dl_md = [
        "| 申報或打釐印限期情境 / Filing Deadline Scenario | 原定限期 / Raw Due | 有效限期 / Effective Due | 準時 / On Time | 費用 / Fee |",
        "| :--- | :---: | :---: | :---: | ---: |",
    ]
    dl_html = []
    for row in deadline_rows:
        res = row["res"]
        raw_d = res.get("raw_42d_due_date") or res.get("raw_30d_due_date", "")
        eff_d = res.get("effective_on_time_due_date") or res.get("effective_due_date", "")
        ontime_zh = "準時" if res["is_on_time"] else "逾期"
        ontime_en = "True" if res["is_on_time"] else "False"
        ontime_txt = f"{ontime_zh} ({ontime_en})"
        if "fee_cents" in res:
            fee_html = f"HK${res['fee_cents'] // 100:,}"
            fee_txt = fee_html
        else:
            fee_html = "<span class='lang-zh'>免逾期罰款</span><span class='lang-en'>HK$0 penalty</span>"
            fee_txt = "免逾期罰款 (0 penalty)"
        dl_md.append(
            f"| {row['label_zh']} / {row['label_en']} | `{raw_d}` | `{eff_d}` | **{ontime_txt}** | {fee_txt} |"
        )
        dl_html.append(
            f"<tr><td><a href='{html.escape(row['deep_link'])}' class='gold-link'>"
            f"<span class='lang-zh'><strong>{html.escape(row['label_zh'])}</strong></span>"
            f"<span class='lang-en'><strong>{html.escape(row['label_en'])}</strong></span></a></td>"
            f"<td class='num'><code class='inline-code'>{html.escape(raw_d)}</code></td>"
            f"<td class='num'><code class='inline-code'>{html.escape(eff_d)}</code></td>"
            f"<td class='strong'><span class='lang-zh'>{ontime_zh}</span><span class='lang-en'>{ontime_en}</span></td>"
            f"<td class='num strong'>{fee_html}</td></tr>"
        )

    llms_full = (
        llms_txt
        + "\n## 1. Cap. 117 香港印花稅邊界對照表 · Pre-Solved Stamp Duty Boundary Grid (>= 2026-02-26)\n\n"
        + "\n".join(stamp_md)
        + "\n\n## 2. Cap. 57 僱傭條例「468」連續性合約基準案例 · Continuous Contract '468' Reference Table\n\n"
        + "\n".join(emp_md)
        + "\n\n## 3. IRD 2025/26 薪俸稅及兩級制利得稅基準表 · Salaries & Profits Tax Reference Table\n\n"
        + "\n".join(tax_md)
        + "\n\n## 4. ImmD 高才通 (TTPS) 及優才計劃 (QMAS 12選6) 基準表 · Talent Visas Reference Table\n\n"
        + "\n".join(visa_md)
        + "\n\n## 5. Cap. 622 週年申報表 NAR1 星期六陷阱及 1823 公眾假期順延表 · Deadlines & Rollovers\n\n"
        + "\n".join(dl_md)
        + "\n\n## 6. 房委會公屋 (PRH) / 居屋白表 (HOS) / 綠置居 (GSH) 入息及資產限額表 · Housing Authority Eligibility Gates\n\n"
        + build_housing_markdown_section()
        + "\n"
    )

    fact_pins_html = []
    for p in lock["pins"]:
        parsed_upstream = urlparse(p["upstream_url"])
        if (
            parsed_upstream.scheme != "https"
            or not parsed_upstream.hostname
            or parsed_upstream.username is not None
            or parsed_upstream.password is not None
        ):
            raise ValueError(f"Invalid pin upstream_url: {p['upstream_url']!r}")
        host = parsed_upstream.hostname
        fact_pins_html.append(
            f"<div class='pin-row'>"
            f"<div class='pin-top'><span class='mono' style='font-size:12px'>{html.escape(p['file'], quote=True)}</span>"
            f"<span style='color:var(--gold-deep);font-size:12px'>{html.escape(host, quote=True)} ({p['bytes']:,} B)</span></div>"
            f"<div class='pin-sha'>sha256:{html.escape(p['sha256'], quote=True)}</div>"
            f"</div>"
        )

    roadmap_board_html = build_roadmap_board_html()

    base_html = (DOCS_DIR / "index.html").read_text(encoding="utf-8")
    index_html = base_html
    index_html = _replace_marker(index_html, "<!-- BEGIN_HOLIDAY_COUNT -->", "<!-- END_HOLIDAY_COUNT -->", str(len(holidays)))
    index_html = _replace_marker(index_html, "<!-- BEGIN_FACT_PINS -->", "<!-- END_FACT_PINS -->", "\n" + "\n".join(fact_pins_html) + "\n")
    index_html = _replace_marker(index_html, "<!-- BEGIN_ROADMAP_BOARD -->", "<!-- END_ROADMAP_BOARD -->", roadmap_board_html)
    index_html = _replace_marker(index_html, "<!-- BEGIN_STAMP_ROWS -->", "<!-- END_STAMP_ROWS -->", "\n" + "\n".join(stamp_html) + "\n")
    index_html = _replace_marker(index_html, "<!-- BEGIN_EMP_ROWS -->", "<!-- END_EMP_ROWS -->", "\n" + "\n".join(emp_html) + "\n")
    index_html = _replace_marker(index_html, "<!-- BEGIN_TAX_ROWS -->", "<!-- END_TAX_ROWS -->", "\n" + "\n".join(tax_html) + "\n")
    index_html = _replace_marker(index_html, "<!-- BEGIN_VISA_ROWS -->", "<!-- END_VISA_ROWS -->", "\n" + "\n".join(visa_html) + "\n")
    index_html = _replace_marker(index_html, "<!-- BEGIN_DL_ROWS -->", "<!-- END_DL_ROWS -->", "\n" + "\n".join(dl_html) + "\n")

    holidays_json = json.dumps(holidays, ensure_ascii=True, sort_keys=True)
    if "/*" in holidays_json or "*/" in holidays_json:
        raise ValueError("Serialized holidays JSON contains disallowed comment delimiters.")
    base_js = (DOCS_DIR / "verifier.js").read_text(encoding="utf-8")
    verifier_js = _replace_marker(
        base_js,
        "/* BEGIN_HOLIDAYS_JSON */",
        "/* END_HOLIDAYS_JSON */",
        holidays_json,
    )
    site_css = (DOCS_DIR / "site.css").read_text(encoding="utf-8")

    return {
        ".nojekyll": "",
        "llms.txt": llms_txt,
        "llms-full.txt": llms_full,
        "site.css": site_css,
        "verifier.js": verifier_js,
        "index.html": index_html,
    }


def validate_compiled_outputs(outputs: dict[str, str]) -> None:
    forbidden_term = "bou" + "nty"
    for name, body in outputs.items():
        if forbidden_term in body.lower():
            raise RuntimeError(f"Forbidden paid terminology found in compiled docs/{name}")
    for kw in (
        "香港印花稅計算機",
        "468",
        "連續性合約",
        "薪俸稅",
        "兩級制利得稅",
        "高才通",
        "優才計劃",
        "星期六",
        "?tool=stamp",
        "?tool=emp468",
        "?tool=tax",
        "?tool=visa",
        "?tool=deadline",
        "#agent-receipt-json",
    ):
        if kw not in outputs["llms.txt"] or kw not in outputs["llms-full.txt"]:
            raise RuntimeError(f"Missing required bilingual/deep-link keyword {kw!r} in compiled llms index")
    for panel_id in ("panel-stamp", "panel-emp468", "panel-tax", "panel-visa", "panel-deadline", "agent-receipt-json"):
        if f'id="{panel_id}"' not in outputs["index.html"]:
            raise RuntimeError(f"Missing required panel id {panel_id!r} in compiled index.html")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--check",
        action="store_true",
        help="Compile and validate all docs/ outputs in memory without failing PRs on uncommitted generated blocks.",
    )
    parser.add_argument(
        "--check-disk",
        action="store_true",
        help="Strictly verify committed docs/ files on disk match compiled outputs byte-for-byte.",
    )
    args = parser.parse_args()

    outputs = build_outputs()
    validate_compiled_outputs(outputs)

    if args.check or args.check_disk:
        drifted = []
        for rel, expected in outputs.items():
            target = DOCS_DIR / rel
            if not target.is_file() or target.read_text(encoding="utf-8") != expected:
                drifted.append(rel)
        if args.check_disk and drifted:
            print(f"FAIL: docs/ disk drift detected in {drifted}. Run `python3 scripts/emit_pages.py`.", file=sys.stderr)
            return 1
        if drifted:
            print(
                f"PASS: docs/ ({len(outputs)} bilingual editorial files) compiled cleanly in memory "
                f"(disk sync deferred to deploy-pages on main for {drifted})."
            )
            return 0
        print(f"PASS: docs/ ({len(outputs)} bilingual editorial files) matches compiled engine output.")
        return 0

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    for rel, content in outputs.items():
        (DOCS_DIR / rel).write_text(content, encoding="utf-8")
    print(f"Wrote {len(outputs)} bilingual editorial GitHub Pages & llms.txt files to {DOCS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
