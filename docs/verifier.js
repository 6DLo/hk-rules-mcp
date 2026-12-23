const HOLIDAYS_1823 = /* BEGIN_HOLIDAYS_JSON */{"2025-01-01": "The first day of January", "2025-01-29": "Lunar New Year\u2019s Day", "2025-01-30": "The second day of Lunar New Year", "2025-01-31": "The third day of Lunar New Year", "2025-04-04": "Ching Ming Festival", "2025-04-18": "Good Friday", "2025-04-19": "The day following Good Friday", "2025-04-21": "Easter Monday", "2025-05-01": "Labour Day", "2025-05-05": "The Birthday of the Buddha", "2025-05-31": "Tuen Ng Festival", "2025-07-01": "Hong Kong Special Administrative Region Establishment Day", "2025-10-01": "National Day", "2025-10-07": "The day following the Chinese Mid-Autumn Festival", "2025-10-29": "Chung Yeung Festival", "2025-12-25": "Christmas Day", "2025-12-26": "The first weekday after Christmas Day", "2026-01-01": "The first day of January", "2026-02-17": "Lunar New Year\u2019s Day", "2026-02-18": "The second day of Lunar New Year", "2026-02-19": "The third day of Lunar New Year", "2026-04-03": "Good Friday", "2026-04-04": "The day following Good Friday", "2026-04-06": "The day following Ching Ming Festival", "2026-04-07": "The day following Easter Monday", "2026-05-01": "Labour Day", "2026-05-25": "The day following the Birthday of the Buddha", "2026-06-19": "Tuen Ng Festival", "2026-07-01": "Hong Kong Special Administrative Region Establishment Day", "2026-09-26": "The day following the Chinese Mid-Autumn Festival", "2026-10-01": "National Day", "2026-10-19": "The day following Chung Yeung Festival", "2026-12-25": "Christmas Day", "2026-12-26": "The first weekday after Christmas Day", "2027-01-01": "The first day of January", "2027-02-06": "Lunar New Year's Day", "2027-02-08": "The third day of Lunar New Year", "2027-02-09": "The fourth day of Lunar New Year", "2027-03-26": "Good Friday", "2027-03-27": "The day following Good Friday", "2027-03-29": "Easter Monday", "2027-04-05": "Ching Ming Festival", "2027-05-01": "Labour Day", "2027-05-13": "The Birthday of the Buddha", "2027-06-09": "Tuen Ng Festival", "2027-07-01": "Hong Kong Special Administrative Region Establishment Day", "2027-09-16": "The day following the Chinese Mid-Autumn Festival", "2027-10-01": "National Day", "2027-10-08": "Chung Yeung Festival", "2027-12-25": "Christmas Day", "2027-12-27": "The first weekday after Christmas Day"}/* END_HOLIDAYS_JSON */;

const MAX_WEEKLY_RECORDS = 260;
const MAX_WEATHER_DATES = 64;
const MAX_ROLLOVER_DAYS = 90;
const MAX_INT_CENTS = 1000000000000000n;
const HOLIDAY_COVERAGE_YEARS = new Set(
  Object.keys(HOLIDAYS_1823)
    .map(k => Number(k.slice(0, 4)))
    .filter(y => Number.isInteger(y))
);
const HOLIDAY_COVERAGE_WARNING = "Holiday coverage outside pinned 1823 calendar years; verify statutory rollover against current Gazette/1823.";

function stripCommas(raw) {
  return String(raw == null ? "" : raw)
    .trim()
    .replace(/^(?:HK\$|\$)/i, "")
    .replace(/[,\s]/g, "");
}

function formatWithCommas(raw, finalize) {
  const cleaned = stripCommas(raw).replace(/[^\d.]/g, "");
  if (!cleaned) return finalize ? "0" : "";
  const dotIdx = cleaned.indexOf(".");
  let intPart = dotIdx >= 0 ? cleaned.slice(0, dotIdx) : cleaned;
  const hasDot = dotIdx >= 0;
  const decPart = hasDot ? cleaned.slice(dotIdx + 1).replace(/\./g, "") : "";
  if (intPart.length > 1) {
    intPart = intPart.replace(/^0+(?=\d)/, "");
  }
  if (finalize) {
    if (!intPart && !decPart) return "0";
    if (!intPart) intPart = "0";
  }
  const intFormatted = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  if (!hasDot) return intFormatted;
  if (finalize && !decPart) return intFormatted;
  return intFormatted + "." + decPart;
}

function parseHkdToCentsBig(rawStr) {
  const cleaned = stripCommas(rawStr);
  if (!cleaned || cleaned.startsWith("-")) return 0n;
  const m = /^(\d*)(?:\.(\d*))?$/.exec(cleaned);
  if (!m) return 0n;
  if (!m[1] && !m[2]) return 0n;
  const wholeDigits = (m[1] || "0").replace(/^0+(?=\d)/, "");
  if (wholeDigits.length > 14) return MAX_INT_CENTS;
  const whole = BigInt(wholeDigits || "0");
  const fracStr = ((m[2] || "") + "00").slice(0, 2);
  const frac = BigInt(fracStr);
  const cents = whole * 100n + frac;
  return cents > MAX_INT_CENTS ? MAX_INT_CENTS : cents;
}

function ceilDivDollarCents(num, den) {
  return ((num + den - 1n) / den) * 100n;
}

function formatHkdAmount(centsBig, useGrouping) {
  const dollars = centsBig / 100n;
  const rem = centsBig % 100n;
  const dStr = useGrouping ? dollars.toLocaleString("en-US") : dollars.toString();
  return rem === 0n ? dStr : dStr + "." + String(rem).padStart(2, "0");
}

function formatHkdCents(centsBig, useGrouping = true) {
  return "HK$" + formatHkdAmount(centsBig, useGrouping);
}

function tryParseYmdKey(isoStr) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(isoStr || "").trim());
  if (!m) return null;
  const y = Number(m[1]);
  const mo = Number(m[2]);
  const d = Number(m[3]);
  if (y < 1900 || y > 2100 || mo < 1 || mo > 12 || d < 1 || d > 31) {
    return null;
  }
  const dt = new Date(Date.UTC(y, mo - 1, d));
  if (
    Number.isNaN(dt.getTime()) ||
    dt.getUTCFullYear() !== y ||
    dt.getUTCMonth() !== mo - 1 ||
    dt.getUTCDate() !== d
  ) {
    return null;
  }
  return [y * 10000 + mo * 100 + d, m[0]];
}

function rejectedReceipt(tool, errorZh, error) {
  return { tool, ok: false, error, explanation: errorZh + " · " + error };
}

/** A late result with no weather dates entered assumes there was no warning on the due date. */
function uncheckedWeatherNote(dueIso) {
  return "未輸入天氣日期，假設 " + dueIso + " 當日沒有八號或以上風球或黑雨警告；若有，限期會順延 · " +
    "No weather dates entered. Assumes no T8+ gale or Black Rainstorm warning on " + dueIso + ", which would extend the deadline.";
}

function invalidDateReceipt(tool, labelZh, labelEn) {
  return rejectedReceipt(
    tool,
    "請輸入有效的" + labelZh + "（YYYY-MM-DD，年份為 1900 至 2100）",
    "Enter a valid " + labelEn + " (YYYY-MM-DD, year 1900–2100)."
  );
}

function evalScale2Post2026(p) {
  if (p <= 400000000n) return [10000n, "HK$4M 或以下定額 HK$100 · Up to HK$4,000,000: fixed HK$100"];
  if (p <= 432378000n) return [10000n + ceilDivDollarCents(p - 400000000n, 500n), "邊際寬減 HK$100 + 超逾 400 萬之 20% · Marginal relief HK$100 + 20% over HK$4M"];
  if (p <= 450000000n) return [ceilDivDollarCents(p * 3n, 20000n), "1.5%（進位至最接近 HK$1） · 1.5% rounded up to nearest HK$1"];
  if (p <= 493548000n) return [6750000n + ceilDivDollarCents(p - 450000000n, 1000n), "邊際寬減 HK$67,500 + 超逾 450 萬之 10% · Marginal relief HK$67,500 + 10% over HK$4.5M"];
  if (p <= 600000000n) return [ceilDivDollarCents(p * 9n, 40000n), "2.25%（進位至最接近 HK$1） · 2.25% rounded up to nearest HK$1"];
  if (p <= 664286000n) return [13500000n + ceilDivDollarCents(p - 600000000n, 1000n), "邊際寬減 HK$135,000 + 超逾 600 萬之 10% · Marginal relief HK$135,000 + 10% over HK$6M"];
  if (p <= 900000000n) return [ceilDivDollarCents(p * 3n, 10000n), "3.0%（進位至最接近 HK$1） · 3.0% rounded up to nearest HK$1"];
  if (p <= 1008000000n) return [27000000n + ceilDivDollarCents(p - 900000000n, 1000n), "邊際寬減 HK$270,000 + 超逾 900 萬之 10% · Marginal relief HK$270,000 + 10% over HK$9M"];
  if (p <= 2000000000n) return [ceilDivDollarCents(p * 3n, 8000n), "3.75%（進位至最接近 HK$1） · 3.75% rounded up to nearest HK$1"];
  if (p <= 2173912000n) return [75000000n + ceilDivDollarCents(p - 2000000000n, 1000n), "邊際寬減 HK$750,000 + 超逾 2,000 萬之 10% · Marginal relief HK$750,000 + 10% over HK$20M"];
  if (p <= 10000000000n) return [ceilDivDollarCents(p * 17n, 40000n), "4.25%（進位至最接近 HK$1） · 4.25% rounded up to nearest HK$1"];
  if (p <= 10957447000n) return [425000000n + ceilDivDollarCents((p - 10000000000n) * 3n, 1000n), "2026豪宅邊際寬減 HK$4.25M + 超逾 1 億之 30% · Marginal relief HK$4.25M + 30% over HK$100M"];
  return [ceilDivDollarCents(p * 13n, 20000n), "2026豪宅新稅率 6.5%（進位至最接近 HK$1） · 6.5% rounded up to nearest HK$1"];
}

function evalScale3Post2026(p) {
  if (p <= 2173912000n) return evalScale2Post2026(p);
  return [ceilDivDollarCents(p * 17n, 40000n), "非住宅第 3 標準 / 2026前上限 4.25% · Scale 3 / Pre-2026 4.25% cap"];
}

function evalStampReceipt(kind, priceStr, dateStr, extraStr) {
  const executionDate = tryParseYmdKey(dateStr);
  if (!executionDate) return invalidDateReceipt("hk_stamp_duty_eval", "簽立日期", "execution date");
  const p = parseHkdToCentsBig(priceStr);
  const [dKey, dIso] = executionDate;
  const isPost2026 = dKey >= 20260226;
  if (dKey < 20250226) {
    // Issue #112: fail closed before the 2025-02-26 schedule, matching hk_rules_mcp/engine.py.
    return {
      tool: "hk_stamp_duty_eval",
      ok: false,
      effective_date_used: dIso,
      error: "hk_stamp_duty_eval covers instruments executed on or after 2025-02-26; execution_date " + dIso + " is earlier.",
      duty_hkd: "—",
      band_explanation: "只涵蓋 2025-02-26 或之後簽立的文書 · Only instruments executed on or after 2025-02-26 are covered"
    };
  }
  if (kind === "residential") {
    const [duty, band] = isPost2026 ? evalScale2Post2026(p) : evalScale3Post2026(p);
    const [oldDuty] = evalScale3Post2026(p);
    return {
      tool: "hk_stamp_duty_eval",
      rule_id: "cap117.avd.residential",
      verification_tier: "tier3_lean4_proved",
      effective_date_used: dIso,
      consideration_cents: Number(p),
      duty_cents: Number(duty),
      duty_hkd: formatHkdCents(duty),
      pre_20260226_duty_cents: Number(oldDuty),
      band_explanation: band
    };
  }
  if (kind === "non_residential") {
    const [duty, band] = evalScale3Post2026(p);
    return {
      tool: "hk_stamp_duty_eval",
      rule_id: "cap117.avd.scale3_non_residential",
      verification_tier: "tier3_lean4_proved",
      effective_date_used: dIso,
      consideration_cents: Number(p),
      duty_cents: Number(duty),
      duty_hkd: formatHkdCents(duty),
      band_explanation: band
    };
  }
  if (kind === "stock") {
    const extraCents = parseHkdToCentsBig(extraStr);
    const base = p >= extraCents ? p : extraCents;
    const perSide = base === 0n ? 0n : ceilDivDollarCents(base, 100000n);
    const tot = perSide + perSide + 500n;
    return {
      tool: "hk_stamp_duty_eval",
      rule_id: "cap117.head2.stock_transfer",
      verification_tier: "tier3_lean4_proved",
      tax_base_cents: Number(base),
      buyer_note_cents: Number(perSide),
      seller_note_cents: Number(perSide),
      instrument_cents: 500,
      duty_cents: Number(tot),
      duty_hkd: formatHkdCents(tot),
      band_explanation: "港股買賣雙方各 0.1%（進位至 HK$1）+ HK$5 轉讓書 · HK stock 0.1% per side (rounded up to HK$1) + HK$5 deed"
    };
  }
  const rawBand = Number(stripCommas(extraStr) || "0");
  const bandNum = Number.isFinite(rawBand) ? Math.max(0, Math.trunc(rawBand)) : 0;
  const den = (bandNum === 0 || bandNum === 1) ? 40000n : (bandNum === 2 ? 20000n : 10000n);
  const duty = p === 0n ? 0n : ceilDivDollarCents(p, den);
  return {
    tool: "hk_stamp_duty_eval",
    rule_id: "cap117.head1.lease",
    verification_tier: "tier3_lean4_proved",
    rent_basis_cents: Number(p),
    lease_band: bandNum,
    duty_cents: Number(duty),
    duty_hkd: formatHkdCents(duty),
    band_explanation: "租約印花稅 0.25% / 0.5% / 1.0%（進位至 HK$1） · Lease duty 0.25% / 0.5% / 1.0% (rounded up to nearest HK$1)"
  };
}

// The date helpers below take dates that tryParseYmdKey has accepted, or dates computed from them.
function addDaysIso(isoStr, days) {
  const [y, m, d] = isoStr.split("-").map(Number);
  const safeDays = Number.isFinite(days) ? Math.trunc(days) : 0;
  const dt = new Date(Date.UTC(y, m - 1, d + safeDays));
  if (Number.isNaN(dt.getTime())) return isoStr;
  return dt.toISOString().slice(0, 10);
}

function dayOfWeekUtc(isoStr) {
  const [y, m, d] = isoStr.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).getUTCDay();
}

function addMonthsCalendarIso(isoStr, months) {
  const [y0, m0, d0] = isoStr.split("-").map(Number);
  const totalM = (m0 - 1) + months;
  const yr = y0 + Math.floor(totalM / 12);
  const mo = (totalM % 12) + 1;
  const isLeap = (yr % 4 === 0 && (yr % 100 !== 0 || yr % 400 === 0));
  const lengths = [31, isLeap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const dy = Math.min(d0, lengths[mo - 1]);
  return String(yr) + "-" + String(mo).padStart(2, "0") + "-" + String(dy).padStart(2, "0");
}

function parseTenths(tok) {
  const s = String(tok == null ? "" : tok).trim();
  if (!/^\d+(?:\.\d)?$/.test(s)) return 0;
  const parts = s.split(".");
  const w = Number(parts[0]);
  const f = Number((parts[1] || "0").slice(0, 1));
  const total = w * 10 + f;
  return Number.isSafeInteger(total) ? total : 0;
}

function evalEmp468Receipt(weeksCsv, firstEndIso, priorWeeks) {
  const firstEnd = tryParseYmdKey(firstEndIso);
  if (!firstEnd) return invalidDateReceipt("hk_employment_eval", "首週結束日期", "week 1 end date");
  const startIso = firstEnd[1];
  if (dayOfWeekUtc(startIso) !== 6) {
    // Issue #107: weeks end on Saturday, matching hk_rules_mcp/engine.py.
    return {
      tool: "hk_employment_eval",
      ok: false,
      error: "week_end_date " + startIso + " must be a Saturday (week ending Saturday).",
      explanation: "首週結束日期 " + startIso + " 必須為星期六 · Week 1 end date " + startIso + " must be a Saturday",
      week_verdicts: [],
      longest_consecutive_streak: 0,
      is_continuous_contract: false,
      legacy_418_would_qualify: false
    };
  }
  const tokens = String(weeksCsv || "").split(",").map(s => s.trim()).filter(Boolean).slice(0, MAX_WEEKLY_RECORDS);
  if (tokens.length && !tryParseYmdKey(addDaysIso(startIso, (tokens.length - 1) * 7))) {
    return invalidDateReceipt("hk_employment_eval", "最後一週結束日期", "last week end date");
  }
  const parsed = tokens.map((tok, i) => {
    const endIso = addDaysIso(startIso, i * 7);
    const [k] = tryParseYmdKey(endIso);
    return { date: endIso, key: k, tenths: parseTenths(tok) };
  });
  const rawPrior = Number(priorWeeks || 0);
  const prior = Number.isFinite(rawPrior) ? Math.max(0, Math.trunc(rawPrior)) : 0;
  const undetermined = [];
  const verdicts = parsed.map((item, idx) => {
    if (item.key < 20260118) return item.tenths >= 180;
    if (item.tenths >= 170) return true;
    if (prior + idx < 3) return false;
    if (idx < 3) { undetermined.push(idx); return false; }
    const sum4 = parsed[idx - 3].tenths + parsed[idx - 2].tenths + parsed[idx - 1].tenths + item.tenths;
    return sum4 >= 680;
  });
  let cur = 0, best = 0, legCur = 0, legBest = 0, optCur = 0, optBest = 0;
  verdicts.forEach(ok => { cur = ok ? cur + 1 : 0; if (cur > best) best = cur; });
  verdicts.forEach((ok, idx) => {
    optCur = (ok || undetermined.includes(idx)) ? optCur + 1 : 0;
    if (optCur > optBest) optBest = optCur;
  });
  parsed.forEach(p => { legCur = p.tenths >= 180 ? legCur + 1 : 0; if (legCur > legBest) legBest = legCur; });
  return {
    tool: "hk_employment_eval",
    rule_id: "cap57.continuous_contract.468",
    verification_tier: "tier3_lean4_proved",
    prior_employment_weeks: prior,
    week_verdicts: verdicts,
    longest_consecutive_streak: best,
    is_continuous_contract: best >= 4,
    legacy_418_would_qualify: legBest >= 4,
    undetermined_week_indices: undetermined,
    evaluation_status: (best >= 4) === (optBest >= 4) ? "determined" : "undetermined"
  };
}

const DEFAULT_TAX_YEAR = "2026/27";
const TAX_YEARS = new Map([
  ["2025/26", { basicHkd: "132000", capCents: 300000n }],
  ["2026/27", { basicHkd: "145000", capCents: 0n }]
]);

function evalTaxReceipt(taxType, incomeStr, mpfStr, dedStr, allowStr, twoTierFlag, year = DEFAULT_TAX_YEAR) {
  const schedule = TAX_YEARS.get(year);
  if (!schedule) {
    return { tool: "hk_tax_eval", ok: false, error: "Unsupported year_of_assessment. Choose 2025/26 or 2026/27." };
  }
  const afterReduction = tax => tax > schedule.capCents ? tax - schedule.capCents : 0n;
  const gross = parseHkdToCentsBig(incomeStr);
  let assessed, details;
  if (taxType === "salaries") {
    const mpfRaw = parseHkdToCentsBig(mpfStr);
    const mpfDed = mpfRaw <= 1800000n ? mpfRaw : 1800000n;
    const ded = parseHkdToCentsBig(dedStr);
    const allow = parseHkdToCentsBig(stripCommas(allowStr) || schedule.basicHkd);
    const netInc = gross > (mpfDed + ded) ? gross - (mpfDed + ded) : 0n;
    const nci = netInc > allow ? netInc - allow : 0n;
    let prog = 0n;
    if (nci <= 5000000n) prog = (nci * 2n) / 100n;
    else if (nci <= 10000000n) prog = 100000n + ((nci - 5000000n) * 6n) / 100n;
    else if (nci <= 15000000n) prog = 400000n + ((nci - 10000000n) * 10n) / 100n;
    else if (nci <= 20000000n) prog = 900000n + ((nci - 15000000n) * 14n) / 100n;
    else prog = 1600000n + ((nci - 20000000n) * 17n) / 100n;
    const std = netInc <= 500000000n ? (netInc * 15n) / 100n : 75000000n + ((netInc - 500000000n) * 16n) / 100n;
    assessed = prog <= std ? prog : std;
    details = {
      rule_id: "ird.salaries_tax.2026_27",
      allowances_cents: Number(allow),
      progressive_cents: Number(prog),
      standard_rate_cents: Number(std),
      standard_rate_capped: std < prog
    };
  } else {
    const flatTax = (gross * 165n) / 1000n;
    const elected = twoTierFlag !== false && String(twoTierFlag) !== "0";
    assessed = flatTax;
    if (elected) {
      assessed = gross <= 200000000n ? (gross * 825n) / 10000n : 16500000n + ((gross - 200000000n) * 165n) / 1000n;
    }
    details = {
      rule_id: "ird.profits_tax.corp_two_tier",
      assessable_profits_cents: Number(gross),
      two_tier_elected: elected,
      two_tier_savings_cents: Number(afterReduction(flatTax) - afterReduction(assessed))
    };
  }
  const payable = afterReduction(assessed);
  return {
    tool: "hk_tax_eval",
    ok: true,
    ...details,
    verification_tier: "tier3_lean4_proved",
    year_of_assessment: year,
    tax_before_reduction_cents: Number(assessed),
    tax_reduction_maximum_per_case_cents: Number(schedule.capCents),
    tax_reduction_cents: Number(assessed - payable),
    tax_payable_cents: Number(payable),
    tax_payable_hkd: formatHkdCents(payable, false)
  };
}

function evalVisaReceipt(scheme, incomeStr, uniFlag, grad5Flag, expYears, prereqFlag, qmasVal) {
  if (scheme === "ttps") {
    const inc = parseHkdToCentsBig(incomeStr);
    const hasUni = String(uniFlag) === "1";
    const grad5 = String(grad5Flag) === "1";
    const rawExp = Number(expYears || 0);
    const exp = Number.isFinite(rawExp) ? Math.max(0, Math.trunc(rawExp)) : 0;
    let elig = false, cat = "Ineligible", months = 0;
    if (inc >= 250000000n) { elig = true; cat = "Category A"; months = 36; }
    else if (hasUni && exp >= 3) { elig = true; cat = "Category B"; months = 24; }
    else if (hasUni && grad5) { elig = true; cat = "Category C (annual quota applies)"; months = 24; }
    return {
      tool: "hk_visa_eval",
      rule_id: "immd.ttps.eligibility",
      verification_tier: "tier3_lean4_proved",
      eligible: elig,
      category: cat,
      initial_stay_months: months
    };
  }
  const rawQmas = Number(qmasVal || 0);
  const score = Number.isFinite(rawQmas) ? Math.min(12, Math.max(0, Math.trunc(rawQmas))) : 0;
  const prereq = String(prereqFlag) !== "0";
  return {
    tool: "hk_visa_eval",
    rule_id: "immd.qmas.gpt12",
    verification_tier: "tier3_lean4_proved",
    eligible: prereq && score >= 6,
    criteria_met: score,
    criteria_required: 6
  };
}

function evalDeadlineReceipt(regime, anchorRaw, subRaw, cat, weatherCsv) {
  const anchorDate = tryParseYmdKey(anchorRaw);
  if (!anchorDate) return invalidDateReceipt("hk_deadline_penalty_eval", "申報表日期或文書簽立日", "return or execution date");
  const submissionDate = tryParseYmdKey(subRaw);
  if (!submissionDate) return invalidDateReceipt("hk_deadline_penalty_eval", "實際交付或加蓋印花日期", "submission date");
  const anchorIso = anchorDate[1];
  const subIso = submissionDate[1];
  const weatherTokens = String(weatherCsv || "").split(",").map(s => s.trim()).filter(Boolean);
  if (weatherTokens.length > MAX_WEATHER_DATES) {
    return rejectedReceipt(
      "hk_deadline_penalty_eval",
      "八號風球或黑雨日期最多可輸入 " + MAX_WEATHER_DATES + " 個",
      "Enter at most " + MAX_WEATHER_DATES + " T8 or Black Rain dates."
    );
  }
  if (!weatherTokens.every(tryParseYmdKey)) {
    return invalidDateReceipt("hk_deadline_penalty_eval", "八號風球或黑雨日期", "T8 or Black Rain date");
  }
  const weatherSet = new Set(weatherTokens);
  const anchorYear = Number(anchorIso.slice(0, 4));
  if (regime === "cap622_nar1") {
    if (subIso < anchorIso) {
      return rejectedReceipt(
        "hk_deadline_penalty_eval",
        "NAR1 不可在申報表日期之前交付",
        "Form NAR1 cannot be delivered before the return date."
      );
    }
    const rawDue = addDaysIso(anchorIso, 42);
    let effDue = rawDue;
    const notes = [];
    if (dayOfWeekUtc(effDue) === 6 && !Object.hasOwn(HOLIDAYS_1823, effDue) && !weatherSet.has(effDue)) {
      notes.push(effDue + " 為非假期星期六：NAR1 第 42 日限期不順延 · " + effDue + " is a non-holiday Saturday: NAR1 42-day deadline does NOT extend");
    }
    let rolloverSteps = 0;
    let rolloverCapped = false;
    while (dayOfWeekUtc(effDue) === 0 || Object.hasOwn(HOLIDAYS_1823, effDue) || weatherSet.has(effDue)) {
      if (rolloverSteps >= MAX_ROLLOVER_DAYS) {
        rolloverCapped = true;
        notes.push("Rollover cap (" + MAX_ROLLOVER_DAYS + " days) reached · 已達順延上限（" + MAX_ROLLOVER_DAYS + " 日）");
        break;
      }
      const hasHoliday = Object.hasOwn(HOLIDAYS_1823, effDue);
      const reasonZh = hasHoliday ? HOLIDAYS_1823[effDue] : (weatherSet.has(effDue) ? "八號風球或黑雨警告" : "星期日");
      const reasonEn = hasHoliday ? HOLIDAYS_1823[effDue] : (weatherSet.has(effDue) ? "T8 / Black Rainstorm warning" : "Sunday");
      notes.push(effDue + "（" + reasonZh + "）順延 · " + effDue + " (" + reasonEn + ") rolled over");
      effDue = addDaysIso(effDue, 1);
      rolloverSteps += 1;
    }
    const m3 = addMonthsCalendarIso(anchorIso, 3);
    const m6 = addMonthsCalendarIso(anchorIso, 6);
    const m9 = addMonthsCalendarIso(anchorIso, 9);
    let bandIdx = 4;
    if (subIso <= effDue) bandIdx = 0;
    else if (subIso <= m3) bandIdx = 1;
    else if (subIso <= m6) bandIdx = 2;
    else if (subIso <= m9) bandIdx = 3;
    const tiers = cat === "public" ? [14000, 120000, 240000, 360000, 480000] : [10500, 87000, 174000, 261000, 348000];
    const fee = tiers[bandIdx];
    const rawYear = Number(rawDue.slice(0, 4));
    const effYear = Number(effDue.slice(0, 4));
    const coverageComplete =
      !rolloverCapped &&
      HOLIDAY_COVERAGE_YEARS.has(anchorYear) &&
      HOLIDAY_COVERAGE_YEARS.has(rawYear) &&
      HOLIDAY_COVERAGE_YEARS.has(effYear);
    const receipt = {
      tool: "hk_deadline_penalty_eval",
      rule_id: "cap622k.nar1.annual_return_fee",
      verification_tier: coverageComplete ? "tier3_lean4_proved" : "tier1_official_vectors",
      holiday_coverage_complete: coverageComplete,
      anchor_date: anchorIso,
      submission_date: subIso,
      raw_42d_due_date: rawDue,
      effective_on_time_due_date: effDue,
      is_on_time: subIso <= effDue,
      delay_band_index: bandIdx,
      fee_cents: fee,
      fee_hkd: formatHkdCents(BigInt(fee)),
      rollover_trace: notes
    };
    if (!weatherTokens.length && !receipt.is_on_time) receipt.severe_weather_note = uncheckedWeatherNote(effDue);
    if (!coverageComplete) {
      receipt.stale_weight_warning = HOLIDAY_COVERAGE_WARNING;
    }
    return receipt;
  }
  const rawDue = addDaysIso(anchorIso, 30);
  let effDue = rawDue;
  const notes = [];
  let rolloverSteps = 0;
  let rolloverCapped = false;
  while (dayOfWeekUtc(effDue) === 0 || Object.hasOwn(HOLIDAYS_1823, effDue) || weatherSet.has(effDue)) {
    if (rolloverSteps >= MAX_ROLLOVER_DAYS) {
      rolloverCapped = true;
      notes.push("Rollover cap (" + MAX_ROLLOVER_DAYS + " days) reached · 已達順延上限（" + MAX_ROLLOVER_DAYS + " 日）");
      break;
    }
    const hasHoliday = Object.hasOwn(HOLIDAYS_1823, effDue);
    const reasonZh = hasHoliday ? HOLIDAYS_1823[effDue] : (weatherSet.has(effDue) ? "惡劣天氣警告" : "星期日");
    const reasonEn = hasHoliday ? HOLIDAYS_1823[effDue] : (weatherSet.has(effDue) ? "Severe Weather warning" : "Sunday");
    notes.push(effDue + "（" + reasonZh + "）順延 · " + effDue + " (" + reasonEn + ") rolled over");
    effDue = addDaysIso(effDue, 1);
    rolloverSteps += 1;
  }
  const rawYear = Number(rawDue.slice(0, 4));
  const effYear = Number(effDue.slice(0, 4));
  const coverageComplete =
    !rolloverCapped &&
    HOLIDAY_COVERAGE_YEARS.has(anchorYear) &&
    HOLIDAY_COVERAGE_YEARS.has(rawYear) &&
    HOLIDAY_COVERAGE_YEARS.has(effYear);
  const receipt = {
    tool: "hk_deadline_penalty_eval",
    rule_id: "cap117.stamping.30d_time_limit",
    verification_tier: coverageComplete ? "tier3_lean4_proved" : "tier1_official_vectors",
    holiday_coverage_complete: coverageComplete,
    anchor_date: anchorIso,
    submission_date: subIso,
    raw_30d_due_date: rawDue,
    effective_due_date: effDue,
    is_on_time: subIso <= effDue,
    rollover_trace: notes
  };
  if (!weatherTokens.length && !receipt.is_on_time) receipt.severe_weather_note = uncheckedWeatherNote(effDue);
  if (!coverageComplete) {
    receipt.stale_weight_warning = HOLIDAY_COVERAGE_WARNING;
  }
  return receipt;
}

let activeTool = "stamp";
let activeView = "overview";
let activeRoadmapPillar = "all";
let activeRoadmapRole = "all";
const LIVE_MCP_URL = "https://hk-rules-mcp-2yj6tk5jxq-df.a.run.app/mcp";

const VIEW_ANCHOR_MAP = {
  overview: "overview",
  top: "overview",
  why: "overview",
  coverage: "overview",
  tools: "overview",
  final: "overview",
  verifier: "verifier",
  "agent-receipt-json": "verifier",
  tables: "tables",
  "reference-tables-sec": "tables",
  "reference-tables": "tables",
  "ref-stamp": "tables",
  "ref-emp468": "tables",
  "ref-tax": "tables",
  "ref-visa": "tables",
  "ref-deadline": "tables",
  roadmap: "roadmap",
  "roadmap-board": "roadmap",
  mcp: "mcp",
  architecture: "mcp",
  proofs: "mcp",
  "open-source": "mcp",
  policy: "policy"
};

const COMMA_INPUT_IDS = new Set(["stPrice", "txIncome", "txMpf", "txAllow", "txDed", "vsIncome"]);

const I18N = {
  en: {
    navOverview: "Overview",
    navVer: "Calculator",
    navTables: "Tables",
    navRoadmap: "Roadmap",
    navMcp: "MCP",
    navCta: "Verify live",
    heroEyebrow: "Proof-carrying statutory infrastructure · MIT Open Source",
    heroH1: "The verified statutory <em>calculation engine</em> for Hong Kong AI.",
    heroSub: "Deterministic stamp duty, employment “468”, tax, talent visas, and filing deadlines — proved in Lean 4, cryptographically pinned to DATA.GOV.HK schedules, and delivered natively through the Model Context Protocol.",
    heroCtaPrimary: "Try live verifier",
    heroCtaSecondary: "Connect MCP endpoint",
    trust1Lbl: "2026 Trap Benchmark",
    trust1Val: "10 / 10 verified (vs. 1 / 10 raw LLMs)",
    trust2Lbl: "Statutory Kernel",
    trust2Val: "Lean 4 · 18 theorems in < 3s",
    trust3Lbl: "Live Hosted MCP",
    trust3Val: "Major-cloud HK infra · zero PII",
    btnCopyCurl: "Copy curl",
    whyMeta: "Why this exists",
    whyH3: "Every Hong Kong agent hits the same <em>statutory trap.</em>",
    whyP1: "Existing Hong Kong open-data MCP servers are read-only dataset pipes — they fetch bus ETAs or raw ordinance text, leaving LLMs to perform fragile multi-bracket arithmetic from stale pretraining weights.",
    whyP2: "When Hong Kong enacted the <strong>26 February 2026 6.5% luxury residential stamp duty</strong> (with six marginal-relief notches), the <strong>18 January 2026 “468” continuous contract rule</strong> (with Labour Department Note 1 new-hire exclusions), and <strong>Cap. 622 Saturday non-extension rules</strong>, frontier models scored <strong>1 out of 10</strong> — misquoting stamp duty by up to HK$2,475,000.",
    whyP3: "<span class=\"mono\">hk-rules-mcp</span> fixes the statutory calculation layer <span class=\"serif-i\">once</span>. Integer-cent exactness, machine-checked monotonicity proofs, and SHA-256 government fact pins — callable in one tool hop.",
    sec02Num: "02 / Coverage",
    sec02H2: "What’s <em>in</em> the statutory kernel.",
    sec02Lede: "Five high-trap Hong Kong statutory domains are mathematically verified and live today at v0.1.0, alongside ten community contributor tracks covering MPF brackets, IRD deductions, and deposit protection.",
    covLeftTitle: "Verified Statutory Domains",
    covPinTitle: "Cryptographic Fact Lock · facts/lock.json",
    covTrapTitle: "Protected Post-2025/2026 Boundary Traps",
    covTrapBody: "Covers the HK$100M–HK$109,574,470 30% residential notch, Scale 3 commercial 4.25% separation, Cap. 117 HK$1 ceiling rounding, Cap. 57 Note 1 new-hire lookback exclusion, and Cap. 622 NAR1 Saturday non-extension.",
    num1Sup: "verified",
    num1Lbl: "Score on the 2026 Hong Kong Statutory Trap Benchmark, where an illustrative unassisted baseline scores 1/10.",
    num2Sup: "sec",
    num2Lbl: "End-to-end Lean 4 kernel build and differential parity verification across all 18 statutory theorems.",
    num3Sup: "holidays",
    num3Lbl: "Gazetted 2025–2027 Hong Kong public holidays hash-locked from 1823.gov.hk for statutory deadline rollovers.",
    sec03Num: "03 / MCP Tools",
    sec03H2: "Deterministic evaluation, <em>callable</em> as tools.",
    sec03Lede: "Every tool accepts typed integer-cent or ISO-date inputs and returns both a human-formatted HKD verdict and the exact Lean 4 theorem list certifying the branch.",
    finalH2: "Build Hong Kong AI on rules that <em>actually</em> hold up.",
    finalP: "Connect the Hong Kong hosted MCP endpoint in thirty seconds or verify edge cases right in your browser.",
    finalBtn1: "Open live verifier",
    finalBtn2: "Star on GitHub ↗",
    sec04Num: "04 / Live Verifier",
    sec04H2: "Verify every ordinance <em>in-browser.</em>",
    sec04Lede: "Runs the exact JavaScript BigInt mirror differential-tested against Python and Lean 4. Select any ordinance below or copy a deep link for browser agents.",
    tabStamp: "1. Cap. 117 Stamp Duty",
    tabEmp468: "2. Cap. 57 “468” Rule",
    tabTax: "3. IRD Salaries & Profits Tax",
    tabVisa: "4. ImmD TTPS & QMAS",
    tabDeadline: "5. Cap. 622 NAR1 & Rollovers",
    stMeta: "hk_stamp_duty_eval · Cap. 117",
    stP1: "HK$4M (HK$100)",
    stP2: "HK$4.6M (10% Notch)",
    stP3: "HK$105M (30% Notch)",
    stP4: "HK$110M Scale 3 Office",
    stP5: "HK$110,000,005 (HK$1 Ceil)",
    stKindLbl: "Instrument Type",
    stOptRes: "Residential Scale 1/2",
    stOptNonRes: "Non-Residential Scale 3 (4.25%)",
    stOptStock: "HK Stock Transfer (0.1% x 2 + HK$5)",
    stOptLease: "Property Lease (0.25% / 0.5% / 1%)",
    stDateLbl: "Execution Date",
    stPriceLbl: "Consideration (HKD)",
    stLeaseRentLbl: "Rent (HKD) · Use total rent for terms up to 1 year and average annual rent for longer or uncertain terms",
    stLeaseBandLbl: "Lease band (0 uncertain, 1 up to 1 year, 2 over 1 to 3 years, 3 over 3 years)",
    stExtraLbl: "Stock NAV (HKD, stock transfers only)",
    empMeta: "hk_employment_eval · Cap. 57 “468”",
    empP1: "68h Rolling Rescue (20,20,18,10)",
    empP2: "Note 1 New-Hire Trap (10,10,50,20)",
    empP3: "18 Jan 2026 Straddle",
    empWeeksLbl: "Weekly Hours CSV",
    empEndLbl: "Week 1 End Date",
    empPriorLbl: "Prior Employment Weeks",
    txMeta: "hk_tax_eval · 2025/26 includes a 100% reduction up to HK$3,000 per case. No reduction for 2026/27.",
    txYearLbl: "Year of Assessment",
    txP1: "Salaries HK$600k (MPF Cap)",
    txP2: "Salaries HK$6M (15%/16% Std)",
    txP3: "Corp Two-Tier Profits HK$3M",
    txTypeLbl: "Tax Schedule",
    txOptSal: "Salaries Tax",
    txOptCorp: "Corp Two-Tier Profits Tax",
    txIncomeLbl: "Gross Income / Profits (HKD)",
    txMpfLbl: "Mandatory MPF Paid (HKD)",
    txAllowLbl: "Allowances (HKD, blank for basic)",
    txDedLbl: "Other Deductions (HKD)",
    txTwoTierLbl: "Two-Tier Profits Elected",
    txOptTt1: "Elected (8.25% / 16.5%)",
    txOptTt0: "Flat 16.5% (Connected Entity)",
    vsMeta: "hk_visa_eval · ImmD TTPS & QMAS",
    vsP1: "TTPS Cat A (HK$2.8M → 36m)",
    vsP2: "TTPS Cat B (Top Uni + 4y)",
    vsP3: "QMAS 12-Criterion (6/12 Gate)",
    vsSchemeLbl: "Scheme",
    vsOptTtps: "Top Talent Pass (TTPS)",
    vsOptQmas: "Enhanced QMAS (12 Criteria)",
    vsIncomeLbl: "Prior-Year Income (HKD)",
    vsUniLbl: "Eligible Top-Uni Degree",
    vsOptNo: "No (0)",
    vsOptYes: "Yes (1)",
    vsGrad5Lbl: "Graduated Within 5 Years",
    vsExpLbl: "Work Experience Years",
    vsQmasLbl: "QMAS Criteria Met (0..12)",
    dlMeta: "hk_deadline_penalty_eval · Cap. 622 & 1823 Rollovers",
    dlP1: "NAR1 Saturday Trap (HK$870 Late)",
    dlP2: "1823 Xmas + Sun Rollover (HK$105)",
    dlP3: "Cap. 117 30d Stamping Rollover",
    dlRegimeLbl: "Deadline Regime",
    dlOptNar1: "Cap. 622 Form NAR1 (42 days)",
    dlOptStamp30: "Cap. 117 Stamping (30 days)",
    dlCatLbl: "Company Category",
    dlOptPriv: "Private Company",
    dlOptGuar: "Limited by Guarantee",
    dlOptPub: "Public Company",
    dlAnchorLbl: "Return / Execution Date",
    dlSubLbl: "Submission Date",
    dlWeatherLbl: "T8 / Black Rain Dates CSV (Optional)",
    receiptHdr: "Verified Statutory Verdict",
    deepLinkLbl: "Deep link:",
    btnCopyLink: "Copy Deep Link",
    btnCopyJson: "Copy JSON",
    secRoadmapNum: "Hong Kong Statutory Atlas",
    secRoadmapH2: "Claim a Chapter. <em>Verify Hong Kong.</em>",
    secRoadmapLede: "22 Hong Kong statutory chapters across 6 pillars. Domain experts can contribute 3 official test cases with zero code, engineers can ship Python modules, and researchers can prove monotonicity in Lean 4.",
    secTablesNum: "Reference Schedules",
    secTablesH2: "Pre-solved 2026 <em>statutory</em> boundary tables.",
    secTablesLede: "Exact pre-computed boundary schedules across all five verified ordinances. Click any HKD amount or scenario to load it directly into the live calculator.",
    refMetaPrefix: "Pre-Solved Statutory Boundary Schedules",
    refSum1: "1. Cap. 117 Stamp Duty Boundary Schedule (>= 2026-02-26)",
    refSum2: "2. Cap. 57 “468” Continuous Contract Traps",
    refSum3: "3. IRD Salaries & Two-Tiered Profits Tax",
    refSum4: "4. ImmD TTPS & Enhanced QMAS (12-Criterion)",
    refSum5: "5. Cap. 622 Form NAR1 Saturday Trap & 1823 Rollovers",
    thStPrice: "Consideration",
    thStS2: "Scale 2 (>=2026-02-26)",
    thStS3: "Scale 3 / Pre-2026",
    thStDelta: "2026 Delta",
    thStBand: "Statutory Formula Band",
    thEmpScen: "Scenario",
    thEmpHours: "4-Wk Hours",
    thEmp468: "468 Verdict",
    thEmp418: "Legacy 418",
    thEmpWeekly: "Weekly Verdicts",
    thTxScen: "Scenario",
    thTxPay: "Tax Payable",
    thTxRegime: "Applied Regime",
    thVsScen: "Scenario",
    thVsElig: "Eligible",
    thVsCat: "Category / Score",
    thVsStay: "Initial Stay",
    thDlScen: "Scenario",
    thDlRaw: "Raw Due",
    thDlEff: "Effective Due",
    thDlOn: "On Time",
    thDlFee: "Fee",
    sec01Num: "01 / Architecture",
    sec01H2: "Two halves of <em>one</em> verified stack.",
    sec01Lede: "Raw legislation text is not an executable specification, and pure code without upstream provenance drifts when gazettes update. hk-rules-mcp ships both halves locked together in CI.",
    pil1Pill: "SHA-256 Government Facts",
    pil1H3: "Every gazetted schedule — <em>cryptographically</em> pinned.",
    pil1Desc: "Official thresholds, fee bands, and holiday calendars are snapshotted from primary Hong Kong government endpoints and hash-locked in facts/lock.json.",
    pil1Li1: "51 gazetted Hong Kong public holidays (2025–2027) locked from 1823.gov.hk / DATA.GOV.HK.",
    pil1Li2: "Published rate schedules pinned across GovHK, Inland Revenue Department, Labour Department, ImmD, and Companies Registry.",
    pil1Li3: "Explicit effective-date cutoffs route pre-cutoff and post-cutoff transactions deterministically.",
    pil1Li4: "Inspect active digests anytime via <span class=\"inline-code\">hk_rules_manifest</span>.",
    pil1Link: "Inspect SHA-256 pins →",
    pil2Pill: "Lean 4 + Python Referee",
    pil2H3: "Zero floats. Machine-checked <em>invariants.</em>",
    pil2Desc: "A zero-dependency integer-cent Python runtime ships in milliseconds while differential-testing every rule against a 154 KB compiled Lean 4 kernel.",
    pil2Li1: "Zero Mathlib, zero floating-point rounding drift, and zero unproven axioms — full Lean compilation in under 3 seconds.",
    pil2Li2: "18 proved theorems guaranteeing bracket monotonicity, HK$1 statutory ceiling rounding, and zero cliff-drops across all 12 Scale 2 handoffs.",
    pil2Li3: "Chain <span class=\"inline-code\">hk_stamp_duty_eval</span> → <span class=\"inline-code\">hk_deadline_penalty_eval</span> in a single agent turn.",
    pil2Li4: "Dual distribution: remote Streamable HTTP MCP, local stdio, and static deep-linked HTML + llms.txt.",
    pil2Link: "Run live calculations →",
    sec05Num: "05 / Integration",
    sec05H2: "MCP-native. <em>One</em> endpoint, every model.",
    sec05Lede: "Connect directly to our Hong Kong cloud-hosted Streamable HTTP endpoint or run the zero-dependency Python stdio server locally in five seconds.",
    mcpSubH3: "Plug in once. <em>Verify</em> immediately.",
    mcpSubP: "Compatible out of the box with every MCP host over Streamable HTTP (POST /mcp) and local stdio, plus pre-solved bilingual tables in llms.txt and llms-full.txt.",
    mcpCli1: "Claude Desktop & Claude Code",
    mcpCli2: "Gemini CLI & Custom MCP Agents",
    mcpCli3: "ChatGPT, Codex & OpenAI Agents",
    mcpTail3: "MCP native",
    mcpCli4: "Cursor, Windsurf & VS Code Copilot",
    tabHttp: "Remote HTTP",
    tabStdio: "Local stdio",
    tabCurl: "curl RPC",
    installReady: "→ 6 tools registered · Hong Kong hosted endpoint",
    btnCopySnippet: "Copy snippet",
    sec06Num: "06 / Trust",
    sec06H2: "Proved by <em>construction.</em>",
    sec06Lede: "A statutory figure without an effective-date gate and boundary proof is a liability. Every evaluation returns the exact ordinance regime, SHA-256 fact pin, and Lean 4 theorem certifying the calculation.",
    proofSampleLbl: "Sample Grounded Agent Answer",
    proofSampleAns: "For a first-time HKPR residential Agreement for Sale of <strong>HK$105,000,000</strong> executed on 15 June 2026, ad valorem stamp duty under <span class=\"anchor\">Cap. 117 Scale 2 (effective 26 Feb 2026)</span> is exactly <strong>HK$5,750,000</strong> — falling inside the HK$100M–HK$109,574,470 marginal-relief band rather than the flat 6.5% tier (HK$6,825,000) or repealed 4.25% cap (HK$4,462,500).",
    proofCertMeta: "↳ Kernel Certificate · tier3_lean4_proved",
    proofCiteQuote: "“HK$4,250,000 + 30% × (HK$105,000,000 − HK$100,000,000) = HK$5,750,000 (575,000,000 cents)”",
    prin1Title: "Integer-cent arithmetic",
    prin1Body: "Every rate and statutory HK$1 ceiling division runs in exact integer cents across Lean 4, Python, and BigInt JS — IEEE-754 floats are banned.",
    prin2Title: "Effective-date time travel",
    prin2Body: "An instrument dated 2026-02-25 automatically evaluates under the pre-budget 4.25% schedule; 2026-02-26 routes to the 6.5% marginal-notch regime.",
    prin3Title: "Differential CI parity gate",
    prin3Body: "Every pull request executes boundary sweeps verifying Python runtime receipts match the compiled Lean 4 referee binary byte-for-byte.",
    sec07Num: "07 / Open Infrastructure",
    sec07H2: "Free, auditable, and <em>MIT-licensed.</em>",
    sec07Lede: "Built as clean-room public statutory infrastructure for Hong Kong developers, legal engineers, and AI agents — zero paywalls, zero query retention.",
    secCard1H: "Hong Kong cloud-hosted",
    secCard1P: "Runs in a hardened non-root container on major-cloud Hong Kong infrastructure with sliding-window per-IP rate limiting (60 RPM).",
    secCard2H: "Zero payload logging",
    secCard2P: "PII-free telemetry records aggregate tool invocation counts only — property prices, salaries, dates, and arguments are never logged or stored.",
    secCard3H: "3-second local auditability",
    secCard3P: "Clone the MIT repository and run ./scripts/check.sh to compile the Lean 4 kernel and verify every official vector offline.",
    tier1Name: "Hosted MCP Endpoint",
    tier1Sub: "/ public endpoint",
    tier1Desc: "Connect any MCP client immediately to the live Hong Kong Streamable HTTP endpoint.",
    tier1L1: "All 6 Lean-verified statutory MCP tools",
    tier1L2: "60 requests / min per IP · zero auth friction",
    tier1L3: "Live SHA-256 DATA.GOV.HK holiday & fee pins",
    tier1Btn: "Copy live MCP URL",
    tier2Name: "Self-Hosted Python / Docker",
    tier2Sub: "/ air-gapped ready",
    tier2Desc: "Run locally over stdio or deploy your own container with zero external runtime dependencies.",
    tier2L1: "Pure-Python integer-cent engine (no Lean install needed)",
    tier2L2: "Optional 154 KB compiled Lean 4 referee binary",
    tier2L3: "Static HTML + llms.txt emitter (scripts/emit_pages.py)",
    tier2Btn: "View GitHub Repository ↗",
    tier3Name: "Community Expansion",
    tier3PriceLbl: "Issues",
    tier3Sub: "#2 – #11 open",
    tier3Desc: "Contribute bite-sized pure-Python statutory modules or async Lean 4 proofs under unpaid MIT terms.",
    tier3L1: "[Good First Issue]: Cap. 57 SP/LSP, Cap. 485 MPF, Cap. 584 DPS",
    tier3L2: "[Help Wanted]: Cap. 117 30-day stamping & IRD cap proofs",
    tier3L3: "Ship Tier 1 Python rules in 5 minutes without installing Lean",
    tier3Btn: "Browse Open Issues ↗",
    secPolicyNum: "Legal & Privacy",
    secPolicyH2: "Terms of Service, <em>Privacy Policy</em> & Legal Disclaimer.",
    secPolicyLede: "Please review these terms before using the calculator, reference schedules, or public MCP endpoint. In case of any discrepancy, the English version prevails.",
    polPart1Meta: "Part I",
    polPart1Title: "Terms of Service & Legal Disclaimer",
    pol1Num: "Clause 01",
    pol1H: "Acceptance & Not Professional Advice",
    pol1P: "Using this site or the public MCP server constitutes acceptance of these terms. hk-rules-mcp is a deterministic statutory calculation and developer verification tool only — not legal, tax, accounting, employment, or immigration advice, and creates no advisory, fiduciary, or solicitor-client relationship.",
    pol2Num: "Clause 02",
    pol2H: "No Government Affiliation",
    pol2P: "Independent MIT open-source software; not affiliated with, endorsed by, sponsored by, or acting on behalf of the HKSAR Government, Inland Revenue Department, Labour Department, Immigration Department, or Companies Registry.",
    pol3Num: "Clause 03",
    pol3H: "Provided “As Is” & Limitation of Liability",
    pol3P: "The website, calculator, reference tables, code, and public MCP endpoint are provided under MIT “AS IS” without warranty of accuracy, completeness, availability, or fitness. Maintainers and contributors disclaim all liability for assessments, penalties, surcharges, missed deadlines, downtime, third-party claims, or losses.",
    pol4Num: "Clause 04",
    pol4H: "Point-in-Time Snapshots, Verification Duty & Fair Use",
    pol4P: "Calculations reflect cited .gov.hk and DATA.GOV.HK snapshots at stated cutoffs in facts/lock.json. Later Gazette amendments, Budget updates, or practice notes may supersede. Users must verify directly with official government portals or qualified Hong Kong professionals before transacting or filing, and must not abuse or bypass rate limits on the public MCP endpoint.",
    pol5Num: "Clause 05",
    pol5H: "Voluntary Unpaid Open-Source Contributions",
    pol5P: "All issues, pull requests, and Lean 4 proofs are strictly voluntary unpaid MIT contributions; no monetary rewards or paid incentives are offered, and HKD figures cited refer solely to Hong Kong statutory thresholds.",
    pol6Num: "Clause 06",
    pol6H: "Language Precedence (English Prevails) & Governing Law",
    pol6P: "In the event of any discrepancy or inconsistency between the English and Traditional Chinese versions of this website, these Terms of Service, the Privacy Policy, or any disclaimers, the English version shall prevail. These terms are governed by the laws of the Hong Kong Special Administrative Region.",
    polPart2Meta: "Part II",
    polPart2Title: "Privacy Policy",
    priv1Num: "Privacy 01",
    priv1H: "100% Client-Side Browser Calculator",
    priv1P: "All calculations, comma formatting, and ?tool= deep-link parsing execute locally in your browser. Zero form inputs leave your device.",
    priv2Num: "Privacy 02",
    priv2H: "Stateless Public MCP Endpoint & Zero PII",
    priv2P: "No login or API key is required, and the endpoint stores zero PII or request payloads. Ephemeral in-memory IP counters are used strictly for sliding-window rate limiting (60 req/min) and anonymous aggregate tool-call counts. Do not submit HKID numbers, client names, or confidential records.",
    priv3Num: "Privacy 03",
    priv3H: "No Cookies, Analytics, or Ad Trackers",
    priv3P: "This site sets zero advertising cookies, zero behavioral tracking pixels, and zero third-party ad scripts.",
    priv4Num: "Privacy 04",
    priv4H: "Infrastructure Transport Metadata",
    priv4P: "Standard transient network transport metadata (such as TLS connection IP addresses) may be briefly processed by underlying major-cloud or GitHub Pages hosting strictly for delivery, routing, and DDoS mitigation.",
    polFooterNote: "Independent MIT open-source statutory verification infrastructure · Verify official filings on gov.hk.",
    polBackCalc: "Open Calculator →",
    polBackHome: "Back to Overview",
    footDesc: "Proof-carrying Hong Kong statutory rules and live government fact bridge in Lean 4 + Model Context Protocol.",
    footCol1: "Statutory Modules",
    footMod1: "Cap. 117 Stamp Duty (6.5%)",
    footMod2: "Cap. 57 “468” Continuous Contract",
    footMod3: "IRD Salaries & Profits Tax",
    footMod4: "ImmD TTPS & QMAS Visas",
    footMod5: "Cap. 622 Form NAR1 & 1823 Rollovers",
    footCol2: "Machine Indexes & Policy",
    footIdx1: "llms.txt (Bilingual Agent Index)",
    footIdx2: "llms-full.txt (Full Boundary Grids)",
    footIdx3: "GitHub (DUCKJAIII/hk-rules-mcp)",
    footIdx4: "[Good First Issue] & [Help Wanted]",
    footPolicyLink: "Terms of Service, Privacy Policy & Disclaimer",
    disclaimer: "Disclaimer: hk-rules-mcp is independent MIT open-source software and is not affiliated with or endorsed by the HKSAR Government. Calculations are deterministic implementations of published ordinances for developer verification, not legal or tax advice. In case of discrepancies, the English version prevails.",
    footPolicyShort: "Terms of Service, Privacy Policy & Disclaimer",
    footLicense: "MIT License · 2026"
  },
  zh: {
    navOverview: "總覽",
    navVer: "計算機",
    navTables: "對照表",
    navRoadmap: "路線圖",
    navMcp: "MCP",
    navCta: "即時試算",
    heroEyebrow: "經數學核實的香港法例計算基建 · MIT 開源授權",
    heroH1: "香港 AI 專用的<em>法例精準計算</em>與核實引擎。",
    heroSub: "涵蓋從價印花稅、僱傭條例「468」連續性合約、薪俸稅及利得稅、人才簽證與週年申報表限期——經 Lean 4 數學定理核實、鎖定政府官方數據 SHA-256 雜湊，並透過 MCP 原生提供。",
    heroCtaPrimary: "打開法例計算機",
    heroCtaSecondary: "接駁 MCP 伺服器",
    trust1Lbl: "2026 法例陷阱基準",
    trust1Val: "10 / 10 全數通過（通用大模型僅 1 / 10）",
    trust2Lbl: "法例核實引擎",
    trust2Val: "Lean 4 · 3 秒內核實 18 條規則定理",
    trust3Lbl: "香港雲端端點",
    trust3Val: "主流雲端香港託管 · 零個人資料紀錄",
    btnCopyCurl: "複製 curl",
    whyMeta: "設計初衷",
    whyH3: "每個香港法律與金融 AI 都會踩中同一個<em>法定陷阱。</em>",
    whyP1: "現有香港開放數據 MCP 伺服器多為唯讀數據管道——僅擷取原始條文或時刻表，卻把多級累進稅階運算與生效日期判斷交給大模型憑過時訓練權重猜測。",
    whyP2: "當香港實施 <strong>2026 年 2 月 26 日 6.5% 豪宅從價印花稅</strong>（附帶六個邊際寬減帶）、<strong>2026 年 1 月 18 日「468」連續性合約新規</strong>（附勞工處「註 1」新入職排除條款），以及<strong>第 622 章星期六不順延規則</strong>時，前沿模型僅得 <strong>1 / 10 分</strong>——印花稅誤差高達 HK$2,475,000。",
    whyP3: "<span class=\"mono\">hk-rules-mcp</span> <span class=\"serif-i\">一次過</span>解決法例計算層誤差：純整數「仙」級精算、經機器核實的單調遞增定理，以及政府官方數據 SHA-256 雜湊鎖定，單次工具呼叫即可取得精準答案。",
    sec02Num: "02 / 涵蓋範圍",
    sec02H2: "計算引擎<em>涵蓋</em>的香港條例。",
    sec02Lede: "v0.1.0 已上線 5 大高陷阱香港法例領域，並開放 10 項涵蓋強積金上下限、扣稅額上限及存款保障的開源社群擴充議題。",
    covLeftTitle: "已核實香港法例領域",
    covPinTitle: "政府數據 SHA-256 鎖定快照 · facts/lock.json",
    covTrapTitle: "受保護的 2025/2026 修例邊界陷阱",
    covTrapBody: "全面覆蓋 1 億至 1.0957 億住宅 30% 邊際寬減帶、第 3 標準非住宅 4.25% 分流、第 117 章 1 元進位規則、第 57 章註 1 新入職首 3 週排除條款及第 622 章星期六不順延陷阱。",
    num1Sup: "通過",
    num1Lbl: "於 2026 香港法例陷阱基準測試取得滿分，而示意性的未接駁工具基線僅得 1/10。",
    num2Sup: "秒",
    num2Lbl: "Lean 4 核實內核完整編譯及 18 條規則定理差分對齊測試總耗時。",
    num3Sup: "個假期",
    num3Lbl: "鎖定自 1823.gov.hk 之 2025–2027 香港憲報公眾假期，用於法定限期順延計算。",
    sec03Num: "03 / MCP 工具集",
    sec03H2: "確定性法定運算，原生<em>工具化</em>調用。",
    sec03Lede: "每項工具皆接受嚴格型別的「仙」級整數或 ISO 日期參數，並同時回傳港元格式化結果與對應分支的 Lean 4 定理名稱。",
    finalH2: "在<em>真正經得起考驗</em>的法例規則上建構香港 AI。",
    finalP: "三十秒內接駁香港主流雲端託管的 MCP 端點，或直接在瀏覽器驗算邊界案例。",
    finalBtn1: "打開法例計算機",
    finalBtn2: "於 GitHub 按讚支持 ↗",
    sec04Num: "04 / 即時法例計算機",
    sec04H2: "於瀏覽器內<em>即時核實</em>每項條例。",
    sec04Lede: "內置與 Python 及 Lean 4 通過三方對齊測試的 JavaScript BigInt 引擎。點選下方條例試算，或複製深層連結供瀏覽器代理讀取。",
    tabStamp: "1. 第 117 章印花稅",
    tabEmp468: "2. 第 57 章「468」合約",
    tabTax: "3. 稅務局薪俸及利得稅",
    tabVisa: "4. 入境處高才通及優才",
    tabDeadline: "5. 第 622 章 NAR1 及限期",
    stMeta: "hk_stamp_duty_eval · 第 117 章《印花稅條例》",
    stP1: "400萬樓價（HK$100）",
    stP2: "460萬（10% 邊際寬減）",
    stP3: "1.05億（30% 豪宅寬減）",
    stP4: "1.1億第 3 標準工商舖",
    stP5: "HK$110,000,005（1元進位）",
    stKindLbl: "文書類別",
    stOptRes: "住宅物業（第 1 / 第 2 標準）",
    stOptNonRes: "非住宅工商舖（第 3 標準最高 4.25%）",
    stOptStock: "港股轉讓（買賣各 0.1% + HK$5）",
    stOptLease: "物業租約（0.25% / 0.5% / 1%）",
    stDateLbl: "簽立日期（YYYY-MM-DD）",
    stPriceLbl: "代價（港元）",
    stLeaseRentLbl: "租金（港元）· 租期不超過一年填全期租金，超過一年或租期不定填平均年租",
    stLeaseBandLbl: "租期級別（0 不定期，1 不超過一年，2 超過一年至三年，3 超過三年）",
    stExtraLbl: "股票資產淨值（港元，只適用於股票轉讓）",
    empMeta: "hk_employment_eval · 第 57 章「468」規則",
    empP1: "4 週 68 小時補救（20,20,18,10）",
    empP2: "註 1 新入職陷阱（10,10,50,20）",
    empP3: "跨 2026-01-18 生效日測試",
    empWeeksLbl: "連續每週工時（逗號分隔）",
    empEndLbl: "首週結束日期",
    empPriorLbl: "此前已受僱週數",
    txMeta: "hk_tax_eval · 2025/26 已扣除 100% 一次性寬減，每宗上限 HK$3,000。2026/27 沒有寬減。",
    txYearLbl: "課稅年度",
    txP1: "薪俸稅 60 萬（MPF 封頂）",
    txP2: "薪俸稅 600 萬（兩級標準稅率）",
    txP3: "有限公司利得稅 300 萬（兩級制）",
    txTypeLbl: "稅項類別",
    txOptSal: "薪俸稅",
    txOptCorp: "有限公司兩級制利得稅",
    txIncomeLbl: "總入息或應評稅利潤（港元）",
    txMpfLbl: "已繳強制性強積金供款（港元）",
    txAllowLbl: "免稅額總額（港元，留空採用基本免稅額）",
    txDedLbl: "其他認可扣除額（港元）",
    txTwoTierLbl: "是否選用兩級制利得稅",
    txOptTt1: "選用兩級制（首 200 萬 8.25% / 餘額 16.5%）",
    txOptTt0: "單一 16.5% 稅率（關連實體）",
    vsMeta: "hk_visa_eval · 入境處高才通及優才計劃",
    vsP1: "高才通 A 類（年薪 280 萬 → 36 個月）",
    vsP2: "高才通 B 類（百強學士 + 4 年經驗）",
    vsP3: "新制優才（12 項準則達 6 項）",
    vsSchemeLbl: "人才入境計劃",
    vsOptTtps: "高端人才通行證計劃（高才通 TTPS）",
    vsOptQmas: "優秀人才入境計劃（優才新制 12 項準則）",
    vsIncomeLbl: "緊接申請前一年收入（港元）",
    vsUniLbl: "持有合資格百強大學學士學位",
    vsOptNo: "否（0）",
    vsOptYes: "是（1）",
    vsGrad5Lbl: "近 5 年內畢業",
    vsExpLbl: "合資格工作年資（年）",
    vsQmasLbl: "優才 12 項準則達標數目（0..12）",
    dlMeta: "hk_deadline_penalty_eval · 第 622 章及 1823 假期順延",
    dlP1: "NAR1 星期六陷阱（逾期收 HK$870）",
    dlP2: "聖誕 + 星期日順延（準時收 HK$105）",
    dlP3: "第 117 章 30 日打釐印假期順延",
    dlRegimeLbl: "法定限期類別",
    dlOptNar1: "第 622 章週年申報表 NAR1（42 日）",
    dlOptStamp30: "第 117 章打釐印限期（30 日）",
    dlCatLbl: "公司類別",
    dlOptPriv: "私人公司",
    dlOptGuar: "擔保有限公司",
    dlOptPub: "公眾公司",
    dlAnchorLbl: "申報表日期或文書簽立日",
    dlSubLbl: "實際交付或加蓋印花日期",
    dlWeatherLbl: "八號風球或黑雨日期（選填，逗號分隔）",
    receiptHdr: "經核實法例計算結果",
    deepLinkLbl: "深層連結：",
    btnCopyLink: "複製深層連結",
    btnCopyJson: "複製 JSON 結果",
    secRoadmapNum: "香港法例覆蓋版圖",
    secRoadmapH2: "認領香港法例章節，<em>共建開源核實引擎。</em>",
    secRoadmapLede: "橫跨六大範疇共 22 個香港法例章節。法律及行業從業員可免寫程式提交 3 個官方案例、工程師可編寫 Python 引擎，研究人員亦可補全 Lean 4 數學證明。",
    secTablesNum: "2026 基準對照表",
    secTablesH2: "預先驗算的 2026 <em>法例邊界</em>對照表。",
    secTablesLede: "涵蓋五大已核實香港條例的精算邊界對照表。點擊任何港元金額或情境，即可直接載入即時計算機驗算。",
    refMetaPrefix: "預先驗算雙語法例邊界對照表",
    refSum1: "1. 第 117 章香港印花稅邊界對照表（>= 2026-02-26）",
    refSum2: "2. 第 57 章僱傭條例「468」連續性合約基準表",
    refSum3: "3. 稅務局薪俸稅及兩級制利得稅基準表",
    refSum4: "4. 入境處高才通（TTPS）及優才計劃（12 項準則）基準表",
    refSum5: "5. 第 622 章 NAR1 星期六陷阱及 1823 假期順延表",
    thStPrice: "樓價代價",
    thStS2: "第 2 標準 (>=2026-02-26)",
    thStS3: "第 3 標準 / 舊制",
    thStDelta: "2026 差額",
    thStBand: "法定稅階及邊際寬減公式",
    thEmpScen: "情境",
    thEmpHours: "4 週工時",
    thEmp468: "新制 468",
    thEmp418: "舊制 418",
    thEmpWeekly: "每週判定",
    thTxScen: "稅項情境",
    thTxPay: "應繳稅款",
    thTxRegime: "適用稅制說明",
    thVsScen: "簽證計劃情境",
    thVsElig: "資格",
    thVsCat: "類別或分數",
    thVsStay: "首簽逗留期",
    thDlScen: "申報或打釐印情境",
    thDlRaw: "原定限期",
    thDlEff: "有效限期",
    thDlOn: "是否準時",
    thDlFee: "應繳費用",
    sec01Num: "01 / 系統架構",
    sec01H2: "一套核實底座的<em>雙核心</em>設計。",
    sec01Lede: "單靠條文文字無法直接執行，而缺乏官方數據溯源的程式碼亦會隨憲報更新而失效。hk-rules-mcp 於 CI 將兩者嚴格綁定。",
    pil1Pill: "SHA-256 政府數據鎖定",
    pil1H3: "每份憲報稅表與假期——皆經<em>密碼學</em>鎖定。",
    pil1Desc: "所有免稅額、稅階門檻、費用級距及公眾假期均擷取自特區政府官方端點，並以 SHA-256 鎖定於 facts/lock.json。",
    pil1Li1: "鎖定 1823.gov.hk / DATA.GOV.HK 共 51 個香港憲報公眾假期（2025–2027）。",
    pil1Li2: "涵蓋 GovHK、稅務局、勞工處、入境處及公司註冊處官方公佈收費與稅率表。",
    pil1Li3: "明確生效日期分流閘口，自動區分修例前後之歷史與現行交易。",
    pil1Li4: "隨時透過 <span class=\"inline-code\">hk_rules_manifest</span> 查閱現正生效的雜湊摘要。",
    pil1Link: "檢視 SHA-256 雜湊清單 →",
    pil2Pill: "Lean 4 + Python 雙軌校驗",
    pil2H3: "零浮點誤差。機器核實<em>不變量。</em>",
    pil2Desc: "零外部依賴的純 Python 整數運算引擎提供毫秒級回應，並在 CI 與 154 KB Lean 4 編譯二進制內核逐仙對齊。",
    pil2Li1: "零 Mathlib 依賴、零浮點捨入誤差、零未證公理——3 秒內完成 Lean 內核完整編譯。",
    pil2Li2: "18 條數學定理保證稅階單調遞增、法定「不足 1 元作 1 元計」進位及 12 個印花稅交接點零斷崖。",
    pil2Li3: "單次對話即可串聯呼叫 <span class=\"inline-code\">hk_stamp_duty_eval</span> → <span class=\"inline-code\">hk_deadline_penalty_eval</span>。",
    pil2Li4: "支援遠端 Streamable HTTP MCP、本機 stdio 及支援網址深層連結的靜態網頁與 llms.txt。",
    pil2Link: "立即試算法例案例 →",
    sec05Num: "05 / 接駁設定",
    sec05H2: "原生 MCP 協定。<em>單一</em>端點，通行所有模型。",
    sec05Lede: "可直接連線至香港主流雲端託管的 Streamable HTTP 端點，或於五秒內在本機啟動零依賴 Python stdio 伺服器。",
    mcpSubH3: "一次設定，<em>即時</em>精確推理。",
    mcpSubP: "原生支援所有 MCP 客戶端（Streamable HTTP POST /mcp 及本機 stdio），並提供雙語預先驗算邊界表 llms.txt 及 llms-full.txt。",
    mcpCli1: "Claude Desktop 及 Claude Code",
    mcpCli2: "Gemini CLI 及自訂 MCP 代理",
    mcpCli3: "ChatGPT、Codex 及 OpenAI Agents",
    mcpTail3: "原生 MCP",
    mcpCli4: "Cursor、Windsurf 及 VS Code Copilot",
    tabHttp: "遠端 HTTP",
    tabStdio: "本機 stdio",
    tabCurl: "curl 請求",
    installReady: "→ 已註冊 6 項法定工具 · 香港雲端端點",
    btnCopySnippet: "複製設定代碼",
    sec06Num: "06 / 核實證明",
    sec06H2: "由底層開始<em>經數學核實。</em>",
    sec06Lede: "缺乏生效日期閘口與邊界證明的法律數字只屬猜測。每次評估均附帶適用條例版本、SHA-256 官方快照雜湊及 Lean 4 定理憑證。",
    proofSampleLbl: "AI 代理有據回答範例",
    proofSampleAns: "就香港永久性居民首次置業並於 2026 年 6 月 15 日簽立樓價 <strong>HK$105,000,000</strong> 的住宅買賣協議而言，按<span class=\"anchor\">第 117 章第 2 標準稅率（2026 年 2 月 26 日起生效）</span>計算，應繳從價印花稅為 <strong>HK$5,750,000</strong>——適用 HK$100M–HK$109,574,470 邊際寬減帶，而非劃一 6.5%（HK$6,825,000）或已修訂前的 4.25% 上限（HK$4,462,500）。",
    proofCertMeta: "↳ 內核定理憑證 · tier3_lean4_proved",
    proofCiteQuote: "「HK$4,250,000 + 30% × (HK$105,000,000 − HK$100,000,000) = HK$5,750,000（575,000,000 仙）」",
    prin1Title: "純整數「仙」級運算",
    prin1Body: "所有稅率乘除及法定「進位至最接近 HK$1」均於 Lean 4、Python 與 BigInt JS 以精確整數仙執行，徹底禁用浮點數。",
    prin2Title: "生效日期時光機",
    prin2Body: "簽立日期為 2026-02-25 自動套用預算案前 4.25% 舊制；2026-02-26 起自動切換至 6.5% 邊際寬減新制。",
    prin3Title: "CI 差分對齊閘口",
    prin3Body: "每個 Pull Request 均執行邊界掃描，確保 Python 執行期收據與 Lean 4 編譯二進制內核完全一致。",
    sec07Num: "07 / 開源公共基建",
    sec07H2: "免費、可審計、<em>MIT 開源授權。</em>",
    sec07Lede: "專為香港開發者、法律工程師與 AI 代理打造的潔淨室開源公共基建——零收費牆、零查詢內容留存。",
    secCard1H: "香港主流雲端託管",
    secCard1P: "以非 root 加固容器運行於主流雲端香港基建，內置每 IP 每分鐘 60 次滑動速率限制。",
    secCard2H: "零參數內容紀錄",
    secCard2P: "無個人資料遙測僅統計工具呼叫次數——樓價、薪金、簽立日期及查詢參數絕不寫入日誌。",
    secCard3H: "3 秒本機離線審計",
    secCard3P: "複製 MIT 儲存庫並執行 ./scripts/check.sh，即可離線編譯 Lean 4 內核並核實所有官方測試向量。",
    tier1Name: "託管 MCP 端點",
    tier1Sub: "/ 公開端點",
    tier1Desc: "無需註冊金鑰，即時將任何 MCP 客戶端連線至香港 Streamable HTTP 端點。",
    tier1L1: "完整提供 6 項 Lean 4 驗證法定工具",
    tier1L2: "每 IP 60 RPM 速率保護 · 免金鑰即連即用",
    tier1L3: "即時同步 DATA.GOV.HK 假期與費用雜湊",
    tier1Btn: "複製公開 MCP 網址",
    tier2Name: "自託管 Python / Docker",
    tier2Sub: "/ 支援內網隔離",
    tier2Desc: "透過 stdio 於本機執行或部署自有容器，執行期零外部套件依賴。",
    tier2L1: "純 Python 整數引擎（無需安裝 Lean 即可運行）",
    tier2L2: "可選 154 KB Lean 4 編譯裁判執行檔",
    tier2L3: "內置靜態網頁及 llms.txt 產生器（scripts/emit_pages.py）",
    tier2Btn: "前往 GitHub 儲存庫 ↗",
    tier3Name: "開源社群貢獻",
    tier3PriceLbl: "開放議題",
    tier3Sub: "#2 – #11 歡迎認領",
    tier3Desc: "在無償 MIT 開源條款下貢獻純 Python 法定規則模組或 Lean 4 定理證明。",
    tier3L1: "[Good First Issue]：遣散費對沖取消、強積金、存款保障",
    tier3L2: "[Help Wanted]：印花稅 30 日順延及扣稅上限最優證明",
    tier3L3: "無需安裝 Lean，5 分鐘即可提交 Tier 1 Python 規則",
    tier3Btn: "瀏覽開放 Issues ↗",
    secPolicyNum: "法律條款與私隱政策",
    secPolicyH2: "服務條款、<em>私隱政策</em>及免責聲明。",
    secPolicyLede: "使用本計算機、參考對照表或公開 MCP 端點前，請先細閱以下條款。如中英文版本有任何歧義，概以英文版本為準。",
    polPart1Meta: "第一部分",
    polPart1Title: "服務條款及免責聲明",
    pol1Num: "第 01 條",
    pol1H: "條款接納及不構成專業意見",
    pol1P: "使用本網站或公開 MCP 伺服器即代表閣下同意遵守本條款。hk-rules-mcp 僅屬確定性法例計算與開發者驗證工具，並不構成任何法律、稅務、會計、僱傭或入境建議，亦不建立任何顧問、信託或律師與委託人關係。",
    pol2Num: "第 02 條",
    pol2H: "與香港特別行政區政府無關聯",
    pol2P: "本專案為按 MIT 授權條款發佈的獨立開源軟件，與香港特別行政區政府、稅務局、勞工處、入境事務處或公司註冊處並無任何關聯、從屬、贊助、背書或代表關係。",
    pol3Num: "第 03 條",
    pol3H: "按「現狀」提供及責任限制",
    pol3P: "本網站、計算機、對照表、原始碼及公開 MCP 端點均按 MIT「現狀」（AS IS）提供，不附帶任何準確性、完整性、可用性或特定用途適用性保證。維護者及貢獻者對任何評稅、罰款、附加費、逾期後果、系統停機、第三方申索或任何損失概不負責。",
    pol4Num: "第 04 條",
    pol4H: "特定時間點快照、用戶核實責任及合理使用",
    pol4P: "所有計算均依據 facts/lock.json 所載生效日期截點之 .gov.hk 及 DATA.GOV.HK 官方資料快照執行，其後憲報修訂、財政預算案調整或部門執行指引均可能取代相關附表。用戶在進行交易或申報前，必須直接向特區政府官方網站或合資格香港專業人士核實最新條文，且不得濫用或繞過公開 MCP 端點的速率限制。",
    pol5Num: "第 05 條",
    pol5H: "義務無償開源社群貢獻",
    pol5P: "所有社群議題、Pull Request 及 Lean 4 定理證明均屬 MIT 授權下之純義務無償開源貢獻。本專案不設任何金錢報酬或付費獎勵；所引述之港元金額僅指香港法例條文規定之門檻或費用。",
    pol6Num: "第 06 條",
    pol6H: "語文效力（以英文版本為準）及適用法律",
    pol6P: "如本網站、本服務條款、私隱政策或任何免責聲明之英文版本與繁體中文版本有任何歧義或不一致，概以英文版本為準。本條款受香港特別行政區法律管轄。",
    polPart2Meta: "第二部分",
    polPart2Title: "私隱政策",
    priv1Num: "私隱 01",
    priv1H: "100% 瀏覽器本地端運算",
    priv1P: "所有法例計算、千位逗號格式化及 ?tool= 深層連結解析均完全於閣下的瀏覽器本地執行，任何表單輸入數值絕不會傳送離開閣下的裝置。",
    priv2Num: "私隱 02",
    priv2H: "無狀態公開 MCP 端點及零個人識別資料",
    priv2P: "公開端點無需登入或金鑰，亦不儲存任何個人識別資料（PII）或請求內容。系統僅於記憶體內短暫記錄 IP 滑動視窗計數作速率限制（每分鐘 60 次）及匿名工具呼叫總次數統計。請勿提交香港身份證號碼、客戶姓名或機密紀錄。",
    priv3Num: "私隱 03",
    priv3H: "零 Cookie、行為分析或廣告追蹤",
    priv3P: "本網站不設任何廣告 Cookie、行為追蹤像素或第三方廣告指令碼。",
    priv4Num: "私隱 04",
    priv4H: "基礎設施網絡傳輸中繼資料",
    priv4P: "底層主流雲端或 GitHub Pages 託管服務僅為提供內容傳輸、網絡路由及 DDoS 防護，可能短暫處理標準的瞬時網絡傳輸中繼資料（例如 TLS 連線 IP 位址）。",
    polFooterNote: "獨立 MIT 開源法例驗證基建 · 正式申報請以 gov.hk 官方資料為準。",
    polBackCalc: "打開法例計算機 →",
    polBackHome: "返回總覽",
    footDesc: "以 Lean 4 與 Model Context Protocol 打造的香港法例精準計算與政府數據核實引擎。",
    footCol1: "法例計算模組",
    footMod1: "第 117 章印花稅（6.5%）",
    footMod2: "第 57 章「468」連續性合約",
    footMod3: "稅務局薪俸稅及利得稅",
    footMod4: "入境處高才通及優才計劃",
    footMod5: "第 622 章 NAR1 及 1823 假期順延",
    footCol2: "機器索引及網站政策",
    footIdx1: "llms.txt（雙語 AI 代理索引）",
    footIdx2: "llms-full.txt（完整邊界對照表）",
    footIdx3: "GitHub（DUCKJAIII/hk-rules-mcp）",
    footIdx4: "[Good First Issue] 及 [Help Wanted]",
    footPolicyLink: "服務條款、私隱政策及免責聲明",
    disclaimer: "免責聲明：hk-rules-mcp 為獨立 MIT 開源軟件，與香港特別行政區政府無任何關聯或獲其認可。所有運算均嚴格按照已公佈的法例附表執行，僅供開發者驗證與系統測試參考，不構成法律、稅務、僱傭或入境意見。如中英文版本有任何歧義，概以英文版本為準。",
    footPolicyShort: "服務條款、私隱政策及免責聲明",
    footLicense: "MIT 授權 · 2026"
  }
};

const HERO_RPC_DEMOS = [
  {
    tabEn: "Cap. 117 · HK$105M",
    tabZh: "印花稅 · 1.05 億",
    tool: "hk_stamp_duty_eval",
    args: { instrument_type: "residential", consideration_cents: 10500000000, execution_date: "2026-06-15" },
    resEn: "→ HK$5,750,000 · 30% marginal notch (stale LLM: HK$4,462,500)",
    resZh: "→ HK$5,750,000 · 30% 邊際寬減帶（舊模型誤算：HK$4,462,500）"
  },
  {
    tabEn: "Cap. 57 · 468 Rule",
    tabZh: "第 57 章 · 468 規則",
    tool: "hk_employment_eval",
    args: {
      prior_employment_weeks: 0,
      weekly_records: [
        { week_end_date: "2026-01-31", hours_tenths: 200 },
        { week_end_date: "2026-02-07", hours_tenths: 200 },
        { week_end_date: "2026-02-14", hours_tenths: 180 },
        { week_end_date: "2026-02-21", hours_tenths: 100 }
      ]
    },
    resEn: "→ is_continuous_contract: true · 68.0h 4-wk rescue (legacy 418: false)",
    resZh: "→ is_continuous_contract: true · 68 小時滾動補救（舊制 418：false）"
  },
  {
    tabEn: "Cap. 622 · NAR1 Sat",
    tabZh: "第 622 章 · 星期六",
    tool: "hk_deadline_penalty_eval",
    args: { regime: "cap622_nar1", anchor_date: "2026-05-02", submission_date: "2026-06-15", company_category: "private" },
    resEn: "→ HK$870 late fee · non-holiday Saturday 2026-06-13 does NOT extend",
    resZh: "→ HK$870 逾期費 · 非假期星期六 2026-06-13 限期不順延"
  }
];

const ORDINANCES = [
  { nameEn: "Cap. 117 Stamp Duty Ordinance", nameZh: "第 117 章《印花稅條例》", subEn: "26 Feb 2026 6.5% residential (>HK$100M + 6 notches) · Scale 3 commercial 4.25% · Stock Head 2 · Lease", subZh: "2026 年 2 月 26 日 1 億以上住宅 6.5%（含 6 個邊際寬減帶）· 非住宅 4.25% · 股票 · 租約", live: true, cutoffEn: "2026-02-26", cutoffZh: "2026-02-26" },
  { nameEn: "Cap. 57 Employment Ordinance (“468”)", nameZh: "第 57 章《僱傭條例》（468 連續性合約）", subEn: "18 Jan 2026 17h/wk or 68h/4-wk rolling sum · Labour Dept Note 1 new-hire exclusion · 418 straddle", subZh: "2026 年 1 月 18 日每週 17 小時或 4 週 68 小時 · 勞工處註 1 新入職首 3 週排除條款", live: true, cutoffEn: "2026-01-18", cutoffZh: "2026-01-18" },
  { nameEn: "Inland Revenue (Salaries & Profits Tax)", nameZh: "稅務局 薪俸稅及兩級制利得稅", subEn: "2%–17% progressive vs 15%/16% standard · HK$18k MPF cap · 8.25%/16.5% corp · 100% reduction up to HK$3,000 per case for 2025/26 only", subZh: "2%–17% 累進與 15%/16% 標準稅率取較低者 · HK$18,000 強積金上限 · 兩級制利得稅 · 僅 2025/26 寬減 100%，每宗上限 HK$3,000", live: true, cutoffEn: "2025/26 & 2026/27", cutoffZh: "2025/26 及 2026/27" },
  { nameEn: "ImmD Talent Admission (TTPS & QMAS)", nameZh: "入境處 高才通及優才計劃", subEn: "TTPS Category A (HK$2.5M, 36-month stay without degree) vs B/C (24m) · Enhanced 12-criterion QMAS (6/12)", subZh: "高才通 A 類（250 萬年薪獲 36 個月逗留）及 B/C 類 · 優才 12 項準則（6 項門檻）", live: true, cutoffEn: "2026 Active", cutoffZh: "2026 生效" },
  { nameEn: "Cap. 622 Form NAR1 & 1823 Holiday Rollovers", nameZh: "第 622 章 NAR1 申報費用及假期順延", subEn: "5 escalating NAR1 fee tiers (HK$105–HK$4,800) · Saturday non-extension trap · 51 gazetted holidays", subZh: "5 級遞增申報費（HK$105–HK$4,800）· 星期六不順延陷阱 · 51 個憲報公眾假期", live: true, cutoffEn: "2025–2027", cutoffZh: "2025–2027" },
  { nameEn: "Community Tracks (Issues #2 – #11)", nameZh: "開源社群擴充議題 (Issues #2 – #11)", subEn: "[Good First Issue] & [Help Wanted]: Cap. 57 SP/LSP post-offset, Cap. 485 MPF, IRD shared caps, Cap. 584 DPS", subZh: "[Good First Issue] 及 [Help Wanted]：遣散費對沖取消、強積金上下限、扣稅額共用上限、存款保障", live: false, cutoffEn: "MIT Open", cutoffZh: "MIT 開放" }
];

const TOOLS_META = [
  { fn: "hk_stamp_duty_eval", jump: "stamp", descEn: "Evaluate Cap. 117 residential Scale 1/2 (up to 6.5% + 6 marginal notches), non-residential Scale 3 (4.25%), stock transfers, and leases with HK$1 ceiling rounding.", descZh: "計算第 117 章住宅印花稅（最高 6.5% 及 6 個邊際寬減帶）、非住宅第 3 標準（4.25%）、股票轉讓及租約，嚴格執行進位至 HK$1。", sig: "({ instrument_type, consideration_cents, execution_date })" },
  { fn: "hk_employment_eval", jump: "emp468", descEn: "Evaluate Cap. 57 continuous contract qualification across weekly hour records under the 18 Jan 2026 “468” rule, Note 1 new-hire gate, and legacy “418” comparison.", descZh: "按 2026 年 1 月 18 日「468」規則、勞工處註 1 首 3 週新入職限制及舊制「418」對照，評估每週工時紀錄是否構成連續性合約。", sig: "({ weekly_records, prior_employment_weeks? })" },
  { fn: "hk_tax_eval", jump: "tax", descEn: "Calculate Salaries Tax or corporate Profits Tax for 2026/27 (default) or 2025/26. Only 2025/26 includes a 100% reduction up to HK$3,000 per case.", descZh: "計算 2026/27（預設）或 2025/26 薪俸稅及企業利得稅。僅 2025/26 扣除 100% 一次性寬減，每宗上限 HK$3,000。", sig: "({ tax_type, gross_or_profits_cents, year_of_assessment?, mpf_paid_cents?, allowances_cents?, two_tier_elected? })" },
  { fn: "hk_visa_eval", jump: "visa", descEn: "Verify ImmD Top Talent Pass Scheme (Cat A HK$2.5M → 36 months without degree; Cat B/C → 24 months) and Enhanced QMAS 12-criterion General Points Test (6/12 gate).", descZh: "核實入境處高才通（A 類 250 萬年薪無須學位獲 36 個月；B/C 類 24 個月）及優才計劃最新 12 項評核準則（6 項門檻）。", sig: "({ scheme, annual_income_cents?, qmas_criteria_flags? })" },
  { fn: "hk_deadline_penalty_eval", jump: "deadline", descEn: "Evaluate Cap. 622 Form NAR1 42-day filing deadlines (Saturday non-extension + 1823 holiday rollovers) and Cap. 117 30-day stamping time limits.", descZh: "計算第 622 章 NAR1 42 日申報限期（星期六不順延 + 1823 憲報假期順延）及第 117 章 30 日打釐印限期。", sig: "({ regime, anchor_date, submission_date, company_category? })" },
  { fn: "hk_rules_manifest", jump: "stamp", descEn: "Return active statutory effective-date cutoffs, all 18 compiled Lean 4 theorem identifiers, and SHA-256 digests from facts/lock.json.", descZh: "回傳所有現行法例生效分界日、18 條已編譯 Lean 4 定理清單及 facts/lock.json 內之 SHA-256 官方快照雜湊。", sig: "({})" }
];

let currentLang = "en";
let heroIdx = 0;
let installMode = "http";

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(window.__toastT);
  window.__toastT = setTimeout(() => el.classList.remove("show"), 2400);
}

function copyText(str, msg) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(str).then(() => showToast(msg));
  }
}

function shouldFormatComma(el) {
  if (!el) return false;
  // A blank allowance follows the selected year's basic allowance. An explicit zero overrides it.
  if (el.id === "txAllow" && el.value === "") return false;
  if (COMMA_INPUT_IDS.has(el.id)) return true;
  if (el.id === "stExtra") {
    const kindEl = document.getElementById("stKind");
    return kindEl && kindEl.value === "stock";
  }
  return false;
}

function formatAllCommaInputs(finalize) {
  COMMA_INPUT_IDS.forEach(id => {
    const el = document.getElementById(id);
    if (shouldFormatComma(el)) el.value = formatWithCommas(el.value, finalize);
  });
  const extraEl = document.getElementById("stExtra");
  const kindEl = document.getElementById("stKind");
  if (extraEl && kindEl) {
    extraEl.value = kindEl.value === "stock"
      ? formatWithCommas(extraEl.value, finalize)
      : stripCommas(extraEl.value);
  }
}

function formatInputWithCaret(el) {
  const raw = el.value;
  const sel = typeof el.selectionStart === "number" ? el.selectionStart : raw.length;
  const tokensBefore = raw.slice(0, sel).replace(/[^\d.]/g, "").length;
  const formatted = formatWithCommas(raw, false);
  if (formatted !== raw) {
    el.value = formatted;
    let count = 0;
    let pos = 0;
    while (pos < formatted.length && count < tokensBefore) {
      if (/[\d.]/.test(formatted[pos])) count += 1;
      pos += 1;
    }
    if (typeof el.setSelectionRange === "function") {
      try { el.setSelectionRange(pos, pos); } catch (e) {}
    }
  }
}

function setActiveView(viewName, updateHash, scrollTargetId) {
  const target = Object.hasOwn(VIEW_ANCHOR_MAP, viewName) ? VIEW_ANCHOR_MAP[viewName] : "overview";
  activeView = target;
  document.querySelectorAll(".page-view").forEach(v => {
    v.classList.toggle("is-active", v.getAttribute("data-view") === target);
  });
  document.querySelectorAll("header [data-view]").forEach(a => {
    const isMatch = a.getAttribute("data-view") === target && !a.classList.contains("logo-seal") && !a.classList.contains("nav-cta-desktop");
    a.classList.toggle("is-active", isMatch);
    if (isMatch) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  if (updateHash && window.history && window.history.replaceState) {
    const nextUrl = target === "verifier"
      ? (window.location.search || ("?tool=" + activeTool)) + "#verifier"
      : window.location.pathname + "#" + target;
    try { window.history.replaceState(null, "", nextUrl); } catch (e) {}
  }
  if (scrollTargetId && scrollTargetId !== target) {
    const subEl = document.getElementById(scrollTargetId);
    if (subEl) {
      subEl.scrollIntoView({ behavior: "smooth" });
      return;
    }
  }
  if (updateHash !== undefined && updateHash !== null) {
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
}

function renderEditorialChrome() {
  const zh = currentLang === "zh";
  const dict = I18N[currentLang];
  document.documentElement.lang = zh ? "zh-HK" : "en";
  document.title = zh
    ? "hk-rules-mcp — 香港法例精準計算與核實引擎"
    : "hk-rules-mcp — Verified Hong Kong Statutory Calculator & MCP Engine";

  document.getElementById("lang-en").classList.toggle("active", !zh);
  document.getElementById("lang-zh").classList.toggle("active", zh);

  document.querySelectorAll("[data-i18n]").forEach(el => {
    const k = el.getAttribute("data-i18n");
    if (dict[k]) el.textContent = dict[k];
  });
  document.querySelectorAll("[data-i18n-html]").forEach(el => {
    const k = el.getAttribute("data-i18n-html");
    if (dict[k]) el.innerHTML = dict[k];
  });

  document.getElementById("hero-rpc-tabs").innerHTML = HERO_RPC_DEMOS.map((d, i) =>
    `<button type="button" class="code-tab ${heroIdx === i ? "active" : ""}" data-hero-idx="${i}">${zh ? d.tabZh : d.tabEn}</button>`
  ).join("");

  const hd = HERO_RPC_DEMOS[heroIdx];
  const rpcBody = JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: hd.tool, arguments: hd.args } }, null, 2);
  document.getElementById("hero-rpc-pre").textContent = "POST " + LIVE_MCP_URL + "\n" + rpcBody;
  document.getElementById("hero-rpc-res").textContent = zh ? hd.resZh : hd.resEn;

  document.getElementById("ordinance-ledger").innerHTML = ORDINANCES.map(o =>
    `<div class="ord-row"><div><div class="ord-name">${zh ? o.nameZh : o.nameEn}</div><div class="ord-sub">${zh ? o.subZh : o.subEn}</div></div>` +
    `<div class="ord-right"><div class="status-tag ${o.live ? "" : "open"}"><span class="led"></span> ${o.live ? (zh ? "已上線" : "Live") : (zh ? "開放中" : "Open")}</div><div class="ord-cutoff">${zh ? o.cutoffZh : o.cutoffEn}</div></div></div>`
  ).join("");

  document.getElementById("tools-catalog").innerHTML = TOOLS_META.map(tm =>
    `<div class="tool-cell"><div class="tool-head"><span class="tool-fn">${tm.fn}</span><span class="tool-badge">${zh ? "已核實" : "Live"}</span></div>` +
    `<p class="tool-desc">${zh ? tm.descZh : tm.descEn}</p><div class="tool-foot"><span class="tool-sig">${tm.sig}</span>` +
    `<button type="button" class="tool-try" data-jump-tool="${tm.jump}">${zh ? "載入計算機 →" : "Test in Verifier →"}</button></div></div>`
  ).join("");

  document.querySelectorAll("[data-install]").forEach(b => b.classList.toggle("active", b.getAttribute("data-install") === installMode));
  const installMap = {
    http: {
      tag: zh ? "mcp.json · Streamable HTTP（香港節點）" : "mcp.json · Streamable HTTP (Hong Kong)",
      code: JSON.stringify({ mcpServers: { "hk-rules": { type: "http", url: LIVE_MCP_URL } } }, null, 2)
    },
    stdio: {
      tag: zh ? "claude_desktop_config.json · 本機 Python stdio" : "claude_desktop_config.json · Local Python stdio",
      code: JSON.stringify({ mcpServers: { "hk-rules": { command: "python3", args: ["-m", "hk_rules_mcp.mcp_server", "--stdio"] } } }, null, 2)
    },
    curl: {
      tag: zh ? "curl · HTTPS JSON-RPC 2.0 請求" : "curl · JSON-RPC 2.0 over HTTPS",
      code: "curl -X POST \"" + LIVE_MCP_URL + "\" \\\n  -H \"Content-Type: application/json\" \\\n  -d '{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/call\",\"params\":{\"name\":\"hk_stamp_duty_eval\",\"arguments\":{\"instrument_type\":\"residential\",\"consideration_cents\":10500000000,\"execution_date\":\"2026-06-15\"}}}'"
    }
  };
  document.getElementById("install-file-tag").textContent = installMap[installMode].tag;
  document.getElementById("install-code-pre").textContent = installMap[installMode].code;
  applyRoadmapFilters();
}

function applyRoadmapFilters() {
  const cards = document.querySelectorAll(".roadmap-card");
  if (!cards.length) return;
  let shown = 0;
  cards.forEach(card => {
    const pillar = card.getAttribute("data-roadmap-pillar") || "";
    const status = card.getAttribute("data-roadmap-status") || "";
    const rolesAttr = card.getAttribute("data-roadmap-roles") || "";
    const roles = rolesAttr ? rolesAttr.split(",") : [];
    const matchPillar = activeRoadmapPillar === "all" || pillar === activeRoadmapPillar;
    let matchRole = true;
    if (activeRoadmapRole === "live") matchRole = status === "live";
    else if (activeRoadmapRole !== "all") matchRole = roles.includes(activeRoadmapRole);
    const visible = matchPillar && matchRole;
    card.hidden = !visible;
    if (visible) shown += 1;
  });

  document.querySelectorAll("[data-roadmap-pillar]").forEach(btn => {
    const isMatch = btn.getAttribute("data-roadmap-pillar") === activeRoadmapPillar;
    btn.classList.toggle("active", isMatch);
    btn.setAttribute("aria-pressed", isMatch ? "true" : "false");
  });
  document.querySelectorAll("[data-roadmap-role]").forEach(btn => {
    const isMatch = btn.getAttribute("data-roadmap-role") === activeRoadmapRole;
    btn.classList.toggle("active", isMatch);
    btn.setAttribute("aria-pressed", isMatch ? "true" : "false");
  });

  const countEl = document.getElementById("roadmap-count");
  if (countEl) {
    const total = cards.length;
    countEl.textContent = currentLang === "zh"
      ? `顯示 ${shown} / ${total} 個章節`
      : `Showing ${shown} of ${total} chapters`;
  }
  const resetBtn = document.getElementById("roadmap-reset-btn");
  if (resetBtn) {
    resetBtn.hidden = activeRoadmapPillar === "all" && activeRoadmapRole === "all";
  }
  const emptyEl = document.getElementById("roadmap-empty");
  if (emptyEl) {
    emptyEl.hidden = shown > 0;
  }
}

function setActiveTab(tool) {
  activeTool = ["stamp", "emp468", "tax", "visa", "deadline"].includes(tool) ? tool : "stamp";
  document.querySelectorAll(".tab-btn").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.tool === activeTool);
  });
  document.querySelectorAll(".tool-panel").forEach(panel => {
    panel.classList.toggle("active", panel.id === "panel-" + activeTool);
  });
}

function setSelectIfValid(el, val) {
  if (!el || val == null) return;
  const s = String(val);
  const opts = el.options ? Array.from(el.options) : [];
  if (opts.some(opt => opt.value === s)) {
    el.value = s;
  }
}

function applyQueryParamsFromSearch(searchStr) {
  const q = new URLSearchParams(searchStr);
  const langParam = q.get("lang");
  if (langParam === "zh" || langParam === "zh-HK") currentLang = "zh";
  else if (langParam === "en") currentLang = "en";
  const t = q.get("tool");
  if (t) setActiveTab(t);
  if (q.has("kind")) setSelectIfValid(document.getElementById("stKind"), q.get("kind"));
  if (q.has("instrument_type")) setSelectIfValid(document.getElementById("stKind"), q.get("instrument_type"));
  if (q.has("price")) document.getElementById("stPrice").value = q.get("price");
  if (q.has("consideration_cents")) {
    const rawCents = String(q.get("consideration_cents") || "").trim();
    if (/^\d{1,16}$/.test(rawCents)) {
      let centsBig = BigInt(rawCents);
      if (centsBig > MAX_INT_CENTS) centsBig = MAX_INT_CENTS;
      document.getElementById("stPrice").value = formatHkdAmount(centsBig, false);
    }
  }
  if (q.has("date")) document.getElementById("stDate").value = q.get("date");
  if (q.has("execution_date")) document.getElementById("stDate").value = q.get("execution_date");
  if (q.has("extra")) document.getElementById("stExtra").value = q.get("extra");
  if (q.has("weeks")) document.getElementById("empWeeks").value = q.get("weeks");
  if (q.has("end")) document.getElementById("empEnd").value = q.get("end");
  if (q.has("prior")) document.getElementById("empPrior").value = q.get("prior");
  if (q.has("type")) setSelectIfValid(document.getElementById("txType"), q.get("type"));
  if (t === "tax") {
    // An unsupported value leaves the select empty so the receipt rejects it.
    document.getElementById("txYear").value = q.get("year_of_assessment") ?? DEFAULT_TAX_YEAR;
    document.getElementById("txAllow").value = q.get("allow") ?? "";
    document.getElementById("txDed").value = q.get("ded") ?? "0";
    document.getElementById("txMpf").value = q.get("mpf") ?? "0";
    setSelectIfValid(document.getElementById("txTwoTier"), q.get("twotier") ?? "1");
  }
  if (q.has("income")) {
    document.getElementById("txIncome").value = q.get("income");
    document.getElementById("vsIncome").value = q.get("income");
  }
  if (q.has("scheme")) setSelectIfValid(document.getElementById("vsScheme"), q.get("scheme"));
  if (q.has("uni")) setSelectIfValid(document.getElementById("vsUni"), q.get("uni"));
  if (q.has("grad5")) setSelectIfValid(document.getElementById("vsGrad5"), q.get("grad5"));
  if (q.has("exp")) document.getElementById("vsExp").value = q.get("exp");
  if (q.has("qmas")) document.getElementById("vsQmas").value = q.get("qmas");
  if (q.has("regime")) setSelectIfValid(document.getElementById("dlRegime"), q.get("regime"));
  if (q.has("anchor")) document.getElementById("dlAnchor").value = q.get("anchor");
  if (q.has("sub")) document.getElementById("dlSub").value = q.get("sub");
  if (q.has("cat")) setSelectIfValid(document.getElementById("dlCat"), q.get("cat"));
  if (q.has("weather")) document.getElementById("dlWeather").value = q.get("weather");
  formatAllCommaInputs(true);
}

function applyQueryParams() {
  applyQueryParamsFromSearch(window.location.search);
  const q = new URLSearchParams(window.location.search);
  const hashName = (window.location.hash || "").replace(/^#/, "");
  if (q.has("tool")) {
    setActiveView("verifier", false);
  } else if (hashName && Object.hasOwn(VIEW_ANCHOR_MAP, hashName)) {
    const mapped = VIEW_ANCHOR_MAP[hashName];
    setActiveView(mapped, false, hashName !== mapped ? hashName : null);
  } else {
    setActiveView("overview", false);
  }
}

function pickLocalizedPair(bilingual, zh) {
  const parts = String(bilingual || "").split(" · ");
  if (parts.length >= 2) return zh ? parts[0] : parts[1];
  return bilingual;
}

function renderActiveTool(syncUrl) {
  const zh = currentLang === "zh";
  let receipt = {};
  let primary = "";
  let secondary = "";
  const params = new URLSearchParams();
  params.set("tool", activeTool);

  if (activeTool === "stamp") {
    const kind = document.getElementById("stKind").value;
    const priceEl = document.getElementById("stPrice");
    const extraEl = document.getElementById("stExtra");
    // Keep the selected labels when the page re-renders its translations.
    const lease = kind === "lease";
    priceEl.labels[0].dataset.i18n = lease ? "stLeaseRentLbl" : "stPriceLbl";
    extraEl.labels[0].dataset.i18n = lease ? "stLeaseBandLbl" : "stExtraLbl";
    for (const label of [priceEl.labels[0], extraEl.labels[0]]) {
      label.textContent = I18N[currentLang][label.dataset.i18n];
    }
    const price = stripCommas(priceEl.value) || "0";
    const date = document.getElementById("stDate").value;
    const extra = stripCommas(extraEl.value) || "0";
    params.set("kind", kind);
    params.set("price", price);
    params.set("date", date);
    if (Number(extra) > 0) params.set("extra", extra);
    receipt = evalStampReceipt(kind, price, date, extra);
    primary = receipt.duty_hkd ?? "—";
    secondary = pickLocalizedPair(receipt.band_explanation ?? receipt.explanation, zh);
  } else if (activeTool === "emp468") {
    const weeks = document.getElementById("empWeeks").value;
    const end = document.getElementById("empEnd").value;
    const prior = document.getElementById("empPrior").value;
    params.set("weeks", weeks);
    params.set("end", end);
    params.set("prior", prior);
    receipt = evalEmp468Receipt(weeks, end, prior);
    if (receipt.ok === false) {
      primary = "—";
      secondary = pickLocalizedPair(receipt.explanation, zh);
    } else {
      primary = zh
        ? (receipt.is_continuous_contract ? "連續性合約：符合 468" : "連續性合約：不符合 468")
        : (receipt.is_continuous_contract ? "Continuous Contract: TRUE" : "Continuous Contract: FALSE");
      secondary = zh
        ? ("最長合資格連續週數：" + receipt.longest_consecutive_streak + " 週 · 舊制 418：" + (receipt.legacy_418_would_qualify ? "符合" : "不符合"))
        : ("Longest qualifying streak: " + receipt.longest_consecutive_streak + " wks · Legacy 418: " + (receipt.legacy_418_would_qualify ? "True" : "False"));
    }
  } else if (activeTool === "tax") {
    const txType = document.getElementById("txType").value;
    const year = document.getElementById("txYear").value;
    const allowanceInput = document.getElementById("txAllow");
    const schedule = TAX_YEARS.get(year);
    allowanceInput.placeholder = schedule ? formatWithCommas(schedule.basicHkd, true) : "";
    const inc = stripCommas(document.getElementById("txIncome").value) || "0";
    const mpf = stripCommas(document.getElementById("txMpf").value) || "0";
    const ded = stripCommas(document.getElementById("txDed").value) || "0";
    const allow = stripCommas(allowanceInput.value);
    const tt = document.getElementById("txTwoTier").value;
    params.set("type", txType);
    params.set("year_of_assessment", year);
    params.set("income", inc);
    if (txType === "salaries") {
      params.set("mpf", mpf);
      params.set("ded", ded);
      if (allow) params.set("allow", allow);
    } else {
      params.set("twotier", tt);
    }
    receipt = evalTaxReceipt(txType, inc, mpf, ded, allow, tt, year);
    if (!receipt.ok) {
      primary = "—";
      secondary = zh ? "請選擇 2025/26 或 2026/27 課稅年度。" : receipt.error;
    } else {
      if (txType === "salaries") {
        secondary = zh
          ? (receipt.standard_rate_capped ? "已觸發標準稅率封頂（15% / 16%）" : "按累進稅率計算（2%–17%）")
          : (receipt.standard_rate_capped ? "Standard-rate cap triggered (15% / 16%)" : "Progressive brackets applied (2%–17%)");
      } else {
        const sav = formatHkdCents(BigInt(receipt.two_tier_savings_cents));
        secondary = zh
          ? ("兩級制較單一 16.5% 稅率慳稅：" + sav)
          : ("Two-tier savings vs flat 16.5%: " + sav);
      }
      primary = formatHkdCents(BigInt(receipt.tax_payable_cents));
      const relief = formatHkdCents(BigInt(receipt.tax_reduction_cents));
      secondary = year + " · " + secondary + (zh ? " · 寬減 " : " · Reduction ") + relief;
    }
  } else if (activeTool === "visa") {
    const scheme = document.getElementById("vsScheme").value;
    const inc = stripCommas(document.getElementById("vsIncome").value) || "0";
    const uni = document.getElementById("vsUni").value;
    const grad5 = document.getElementById("vsGrad5").value;
    const exp = document.getElementById("vsExp").value;
    const qmas = document.getElementById("vsQmas").value;
    params.set("scheme", scheme);
    if (scheme === "ttps") {
      params.set("income", inc);
      params.set("uni", uni);
      params.set("grad5", grad5);
      params.set("exp", exp);
    } else {
      params.set("prereq", "1");
      params.set("qmas", qmas);
    }
    receipt = evalVisaReceipt(scheme, inc, uni, grad5, exp, "1", qmas);
    primary = zh
      ? (receipt.eligible ? "資格評估：符合資格" : "資格評估：不符合資格")
      : (receipt.eligible ? "Eligible: TRUE" : "Eligible: FALSE");
    if (scheme === "ttps") {
      const catZhMap = {
        "Category A": "A 類",
        "Category B": "B 類",
        "Category C (annual quota applies)": "C 類（設年度配額）",
        "Ineligible": "不符合資格"
      };
      secondary = zh
        ? ((catZhMap[receipt.category] || receipt.category) + " · 首簽逗留期：" + receipt.initial_stay_months + " 個月")
        : (receipt.category + " · Initial stay: " + receipt.initial_stay_months + " months");
    } else {
      secondary = zh
        ? ("優才新制 12 項準則達標：" + receipt.criteria_met + " / 12 項（最低門檻：6 項）")
        : ("QMAS 12-criterion score: " + receipt.criteria_met + " / 12 (minimum gate: 6)");
    }
  } else {
    const regime = document.getElementById("dlRegime").value;
    const anchor = document.getElementById("dlAnchor").value;
    const sub = document.getElementById("dlSub").value;
    const cat = document.getElementById("dlCat").value;
    const weather = document.getElementById("dlWeather").value;
    params.set("regime", regime);
    params.set("anchor", anchor);
    params.set("sub", sub);
    if (regime === "cap622_nar1") params.set("cat", cat);
    if (weather.trim()) params.set("weather", weather.trim());
    receipt = evalDeadlineReceipt(regime, anchor, sub, cat, weather);
    if (receipt.ok === false) {
      primary = "—";
      secondary = pickLocalizedPair(receipt.explanation, zh);
    } else {
      const eff = receipt.effective_on_time_due_date || receipt.effective_due_date;
      primary = zh
        ? ((receipt.is_on_time ? "準時交付" : "逾期交付") + (receipt.fee_hkd ? "（" + receipt.fee_hkd + "）" : ""))
        : ((receipt.is_on_time ? "On Time" : "LATE") + (receipt.fee_hkd ? " (" + receipt.fee_hkd + ")" : ""));
      const traces = receipt.rollover_trace.concat(receipt.severe_weather_note || []).map(t => pickLocalizedPair(t, zh));
      secondary = zh
        ? ("有效到期日：" + eff + (traces.length ? " · " + traces.join(" | ") : ""))
        : ("Effective due date: " + eff + (traces.length ? " · " + traces.join(" | ") : ""));
    }
  }

  const qs = "?" + params.toString();
  document.getElementById("primaryVerdict").textContent = primary;
  document.getElementById("secondaryVerdict").textContent = secondary;
  document.getElementById("agent-receipt-json").textContent = JSON.stringify(receipt, null, 2);
  const linkEl = document.getElementById("deepLinkAnchor");
  linkEl.href = qs + "#verifier";
  linkEl.querySelector("code").textContent = qs;
}

document.getElementById("lang-en").addEventListener("click", () => {
  currentLang = "en";
  renderEditorialChrome();
  renderActiveTool(false);
});
document.getElementById("lang-zh").addEventListener("click", () => {
  currentLang = "zh";
  renderEditorialChrome();
  renderActiveTool(false);
});

const menuBtn = document.getElementById("btn-mobile-menu");
const mobileDrawer = document.getElementById("mobile-drawer");
menuBtn.addEventListener("click", () => {
  const open = mobileDrawer.classList.toggle("open");
  menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
  menuBtn.textContent = open ? "✕" : "☰";
});

function closeMobileDrawer() {
  mobileDrawer.classList.remove("open");
  menuBtn.setAttribute("aria-expanded", "false");
  menuBtn.textContent = "☰";
}

document.querySelectorAll(".tab-btn").forEach(btn => {
  btn.addEventListener("click", () => { setActiveTab(btn.dataset.tool); renderActiveTool(true); });
});

document.querySelectorAll("input, select").forEach(el => {
  el.addEventListener("input", () => {
    if (shouldFormatComma(el)) formatInputWithCaret(el);
    renderActiveTool(true);
  });
  el.addEventListener("blur", () => {
    if (shouldFormatComma(el)) {
      el.value = formatWithCommas(el.value, true);
      renderActiveTool(true);
    }
  });
  el.addEventListener("change", () => {
    if (el.id === "stKind") {
      const extraEl = document.getElementById("stExtra");
      if (extraEl) {
        extraEl.value = el.value === "stock"
          ? formatWithCommas(extraEl.value, true)
          : stripCommas(extraEl.value);
      }
    }
    renderActiveTool(true);
  });
});

window.addEventListener("hashchange", () => {
  const hashName = (window.location.hash || "").replace(/^#/, "");
  if (hashName && Object.hasOwn(VIEW_ANCHOR_MAP, hashName)) {
    const mapped = VIEW_ANCHOR_MAP[hashName];
    setActiveView(mapped, false, hashName !== mapped ? hashName : null);
  }
});

document.addEventListener("click", (e) => {
  const hBtn = e.target.closest("[data-hero-idx]");
  if (hBtn) { heroIdx = Number(hBtn.getAttribute("data-hero-idx")) || 0; renderEditorialChrome(); return; }

  const iBtn = e.target.closest("[data-install]");
  if (iBtn) { installMode = iBtn.getAttribute("data-install"); renderEditorialChrome(); return; }

  const rpBtn = e.target.closest("button[data-roadmap-pillar]");
  if (rpBtn) {
    const val = rpBtn.getAttribute("data-roadmap-pillar") || "all";
    activeRoadmapPillar = activeRoadmapPillar === val ? "all" : val;
    applyRoadmapFilters();
    return;
  }

  const rrBtn = e.target.closest("[data-roadmap-role]");
  if (rrBtn) {
    activeRoadmapRole = rrBtn.getAttribute("data-roadmap-role") || "all";
    applyRoadmapFilters();
    return;
  }

  const resetBtn = e.target.closest("#roadmap-reset-btn, #roadmap-empty-reset");
  if (resetBtn) {
    activeRoadmapPillar = "all";
    activeRoadmapRole = "all";
    applyRoadmapFilters();
    return;
  }

  const refBtn = e.target.closest("[data-open-ref]");
  if (refBtn) {
    const refId = refBtn.getAttribute("data-open-ref");
    const el = refId ? document.getElementById(refId) : null;
    if (el) {
      setActiveView("tables", true);
      el.open = true;
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    return;
  }

  const jBtn = e.target.closest("[data-jump-tool]");
  if (jBtn) {
    e.preventDefault();
    closeMobileDrawer();
    setActiveTab(jBtn.getAttribute("data-jump-tool"));
    setActiveView("verifier", false);
    renderActiveTool(true);
    window.scrollTo({ top: 0, behavior: "smooth" });
    return;
  }

  const qLink = e.target.closest("a[href^='?tool=']");
  if (qLink) {
    e.preventDefault();
    closeMobileDrawer();
    const url = new URL(qLink.getAttribute("href"), window.location.href);
    applyQueryParamsFromSearch(url.search);
    setActiveView("verifier", false);
    renderActiveTool(true);
    window.scrollTo({ top: 0, behavior: "smooth" });
    return;
  }

  const vLink = e.target.closest("a[data-view], button[data-view], a[href^='#']");
  if (vLink && !vLink.hasAttribute("data-jump-tool")) {
    const href = vLink.getAttribute("href") || "";
    const hashName = href.startsWith("#") ? href.slice(1) : "";
    const viewAttr = vLink.getAttribute("data-view");
    const targetView = viewAttr || (Object.hasOwn(VIEW_ANCHOR_MAP, hashName) ? VIEW_ANCHOR_MAP[hashName] : undefined);
    if (targetView) {
      e.preventDefault();
      closeMobileDrawer();
      if (targetView === "verifier") {
        setActiveView("verifier", false);
        renderActiveTool(true);
        window.scrollTo({ top: 0, behavior: "smooth" });
      } else {
        setActiveView(targetView, true, hashName && hashName !== targetView ? hashName : null);
      }
      return;
    }
  }

  const stP = e.target.closest("[data-st-preset]");
  if (stP) {
    const [p, k, d] = stP.getAttribute("data-st-preset").split(",");
    document.getElementById("stPrice").value = formatWithCommas(p, true);
    document.getElementById("stKind").value = k;
    document.getElementById("stDate").value = d;
    const extraEl = document.getElementById("stExtra");
    if (extraEl) extraEl.value = k === "stock" ? formatWithCommas(extraEl.value, true) : stripCommas(extraEl.value);
    renderActiveTool(true);
    return;
  }
  const empP = e.target.closest("[data-emp-preset]");
  if (empP) {
    const [w, d, pr] = empP.getAttribute("data-emp-preset").split("|");
    document.getElementById("empWeeks").value = w;
    document.getElementById("empEnd").value = d;
    document.getElementById("empPrior").value = pr;
    renderActiveTool(true);
    return;
  }
  const txP = e.target.closest("[data-tx-preset]");
  if (txP) {
    const [tp, inc, mpf, ded, tt] = txP.getAttribute("data-tx-preset").split("|");
    document.getElementById("txType").value = tp;
    document.getElementById("txIncome").value = formatWithCommas(inc, true);
    document.getElementById("txMpf").value = formatWithCommas(mpf, true);
    document.getElementById("txDed").value = formatWithCommas(ded, true);
    document.getElementById("txAllow").value = "";
    document.getElementById("txTwoTier").value = tt;
    renderActiveTool(true);
    return;
  }
  const vsP = e.target.closest("[data-vs-preset]");
  if (vsP) {
    const [sc, inc, u, g5, ex, qm] = vsP.getAttribute("data-vs-preset").split("|");
    document.getElementById("vsScheme").value = sc;
    document.getElementById("vsIncome").value = formatWithCommas(inc, true);
    document.getElementById("vsUni").value = u;
    document.getElementById("vsGrad5").value = g5;
    document.getElementById("vsExp").value = ex;
    document.getElementById("vsQmas").value = qm;
    renderActiveTool(true);
    return;
  }
  const dlP = e.target.closest("[data-dl-preset]");
  if (dlP) {
    const [rg, an, sb, ct] = dlP.getAttribute("data-dl-preset").split("|");
    document.getElementById("dlRegime").value = rg;
    document.getElementById("dlAnchor").value = an;
    document.getElementById("dlSub").value = sb;
    document.getElementById("dlCat").value = ct;
    renderActiveTool(true);
  }
});

document.getElementById("btn-copy-hero-curl").addEventListener("click", () => {
  const hd = HERO_RPC_DEMOS[heroIdx];
  const payload = JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: hd.tool, arguments: hd.args } });
  copyText(
    "curl -X POST \"" + LIVE_MCP_URL + "\" -H \"Content-Type: application/json\" -d '" + payload + "'",
    currentLang === "zh" ? "已複製即時 MCP curl 指令" : "Copied live MCP curl command"
  );
});
document.getElementById("btn-copy-install").addEventListener("click", () => {
  copyText(
    document.getElementById("install-code-pre").textContent,
    currentLang === "zh" ? "已複製 MCP 設定代碼" : "Copied MCP snippet"
  );
});
document.getElementById("copyLinkBtn").addEventListener("click", () => {
  const url = window.location.origin + window.location.pathname + document.getElementById("deepLinkAnchor").getAttribute("href");
  copyText(url, currentLang === "zh" ? "已複製深層連結網址" : "Copied deep-link URL");
});
document.getElementById("copyJsonBtn").addEventListener("click", () => {
  copyText(
    document.getElementById("agent-receipt-json").textContent,
    currentLang === "zh" ? "已複製驗證 JSON 結果" : "Copied verified JSON receipt"
  );
});
document.getElementById("btn-tier-copy-url").addEventListener("click", () => {
  copyText(LIVE_MCP_URL, currentLang === "zh" ? "已複製公開 MCP 端點網址" : "Copied live MCP endpoint URL");
});

applyQueryParams();
renderEditorialChrome();
renderActiveTool(false);
