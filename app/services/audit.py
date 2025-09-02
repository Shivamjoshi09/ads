# app/services/audit.py
from typing import List, Dict, Any
import math
from collections import Counter

VALID_MATCH_TYPES = {"BROAD", "PHRASE", "EXACT"}

def _safe_div(n, d):
    try:
        return float(n) / float(d) if d else None
    except Exception:
        return None

def compute_account_benchmarks(rows: List[Dict[str, Any]]) -> Dict[str, float]:
    total_impr = sum(float(r.get("impressions", 0) or 0) for r in rows)
    total_clicks = sum(float(r.get("clicks", 0) or 0) for r in rows)
    total_cost = sum(float(r.get("cost_micros", 0) or 0) for r in rows) / 1_000_000.0

    avg_ctr = (sum((r.get("ctr") or 0.0) * float(r.get("impressions", 0) or 0) for r in rows) / total_impr) if total_impr else 0.0
    avg_cpc = (total_cost / total_clicks) if total_clicks else 0.0
    avg_conv_rate = (sum(float(r.get("conversions", 0) or 0) for r in rows) / total_clicks) if total_clicks else 0.0
    spend_share = (1.0 / len(rows)) if rows else 0.0

    return {"ctr": avg_ctr, "cpc": avg_cpc, "conversion_rate": avg_conv_rate, "spend_share": spend_share}

def apply_keyword_view(rows: List[Dict[str, Any]], view: str) -> List[Dict[str, Any]]:
    # normalize, compute cost/cpc/cvr/spend share
    for r in rows:
        r["status_norm"] = (r.get("status") or "").upper()
        r["system_status_norm"] = (r.get("system_status") or "").upper()
        r["cost"] = (float(r.get("cost_micros", 0) or 0) / 1_000_000.0)
        r["cpc"] = _safe_div(r.get("cost"), float(r.get("clicks", 0) or 0))
        r["conversion_rate"] = _safe_div(float(r.get("conversions", 0) or 0), float(r.get("clicks", 0) or 0))

    total_cost = sum(r.get("cost", 0.0) or 0.0 for r in rows) or 0.0
    for r in rows:
        r["spend_share"] = (r.get("cost", 0.0) / total_cost) if total_cost > 0 else 0.0

    if view == "Total Keywords":
        return rows

    audit = [
        r for r in rows
        if r.get("status_norm") == "ENABLED"
        and not bool(r.get("negative"))
        and (r.get("impressions", 0) or 0) > 0
    ]
    if view == "Active Keywords":
        return audit

    # Traffic Driving
    return [r for r in audit if (r.get("clicks", 0) or 0) > 0]

def _assign_flags(row, ctr_bench, cpc_bench, conv_bench, spend_bench):
    cpc_val = row.get("cpc")
    return {
        "ctr_Tag": "Above" if (row.get("ctr") or 0.0) > (ctr_bench or 0.0) else "Below",
        "cpc_Tag": "Above" if (cpc_val if cpc_val is not None else math.inf) > (cpc_bench or 0.0) else "Below",
        "conversion_Tag": "Above" if (row.get("conversion_rate") or 0.0) > (conv_bench or 0.0) else "Below",
        "spend_Tag": "Above" if (row.get("spend_share") or 0.0) > (spend_bench or 0.0) else "Below",
    }

def _final_flag(tags):
    ctr, cpc, conv, spend = tags["ctr_Tag"], tags["cpc_Tag"], tags["conversion_Tag"], tags["spend_Tag"]
    if ctr == "Above" and cpc == "Below" and conv == "Above":
        return "Pass"
    if ctr == "Above" and conv == "Above" and spend == "Above":
        return "Pass"
    if ctr == "Below" and cpc == "Above" and conv == "Below" and spend == "Above":
        return "Fail"
    if ctr == "Below" and conv == "Below" and spend == "Above":
        return "Fail"
    if all(flag == "Below" for flag in (ctr, cpc, conv, spend)):
        return "Fail"
    return "Warn"

def quality_buckets(rows: List[Dict[str, Any]]) -> Dict[str, int]:
    b = {"1-3": 0, "4-6": 0, "7-10": 0, "None": 0}
    for r in rows:
        try:
            qs = int(r.get("quality_score") or 0)
        except Exception:
            qs = 0
        if qs == 0:
            b["None"] += 1
        elif 1 <= qs <= 3:
            b["1-3"] += 1
        elif 4 <= qs <= 6:
            b["4-6"] += 1
        elif 7 <= qs <= 10:
            b["7-10"] += 1
    return b

def build_audit(
    rows: List[Dict[str, Any]],
    view: str,
    use_industry_flagging: bool,
    industry_benchmarks: Dict[str, float],
    pagination: Dict[str, int] | None = None
) -> Dict[str, Any]:
    total_keywords = sum(1 for r in rows if not bool(r.get("negative")))
    active_rows = [r for r in rows if r.get("status_norm") == "ENABLED" and not bool(r.get("negative")) and (r.get("impressions", 0) or 0) > 0]
    traffic_rows = [r for r in active_rows if (r.get("clicks", 0) or 0) > 0]
    negatives_count = sum(1 for r in rows if bool(r.get("negative")))

    filtered = apply_keyword_view(rows, view)

    acct_bench = compute_account_benchmarks(rows)
    if use_industry_flagging:
        ctr_bench = industry_benchmarks.get("ctr", acct_bench["ctr"])
        cpc_bench = industry_benchmarks.get("cpc", acct_bench["cpc"])
        conv_bench = industry_benchmarks.get("conversion_rate", acct_bench["conversion_rate"])
        spend_bench = industry_benchmarks.get("spend_share", acct_bench["spend_share"])
        bench_source = "industry"
    else:
        ctr_bench = acct_bench["ctr"]
        cpc_bench = acct_bench["cpc"]
        conv_bench = acct_bench["conversion_rate"]
        spend_bench = acct_bench["spend_share"]
        bench_source = "account"

    audited = []
    for r in filtered:
        tags = _assign_flags(r, ctr_bench, cpc_bench, conv_bench, spend_bench)
        final_flag = _final_flag(tags)
        audited.append({**r, **tags, "final_flag": final_flag})

    counts = Counter(r.get("final_flag", "Warn") for r in audited)
    total_filtered = max(1, len(audited))
    breakdown = {
        "pass": {"count": counts.get("Pass", 0), "pct": round(counts.get("Pass", 0) * 100.0 / total_filtered, 2)},
        "warn": {"count": counts.get("Warn", 0), "pct": round(counts.get("Warn", 0) * 100.0 / total_filtered, 2)},
        "fail": {"count": counts.get("Fail", 0), "pct": round(counts.get("Fail", 0) * 100.0 / total_filtered, 2)},
    }

    qs_b = quality_buckets(audited)
    qs_pct = {k: round((qs_b[k] * 100.0 / total_filtered), 2) for k in qs_b}

    top10 = sorted(audited, key=lambda x: x.get("conversions", 0) or 0, reverse=True)[:10]

    eligible = sum(1 for r in filtered if r.get("status_norm") == "ENABLED")
    not_eligible = max(0, len(filtered) - eligible)

    from collections import Counter as Cntr
    kw_counts = Cntr(((r.get("keyword") or "").strip().lower()) for r in filtered)
    duplicates = [k for k, v in kw_counts.items() if v > 1 and k]
    invalid_match_type_count = sum(1 for r in filtered if (r.get("match_type") or "").upper() not in VALID_MATCH_TYPES)
    lsv_count = sum(1 for r in filtered if (r.get("system_status_norm") or "") == "LOW_SEARCH_VOLUME")

    total_results = len(audited)
    if pagination:
        offset = max(0, int(pagination.get("offset", 0)))
        limit = max(1, min(1000, int(pagination.get("limit", 250))))
        items = audited[offset:offset+limit]
    else:
        offset, limit = 0, min(250, total_results)
        items = audited[:limit]

    return {
        "meta": {"view": view, "benchmarks_source": bench_source},
        "summary": {
            "total_keywords": total_keywords,
            "active_keywords": len(active_rows),
            "traffic_driving_keywords": len(traffic_rows),
            "negative_keywords": negatives_count
        },
        "benchmarks_used": {
            "ctr": ctr_bench,
            "cpc": cpc_bench,
            "conversion_rate": conv_bench,
            "spend_share": spend_bench
        },
        "breakdown": breakdown,
        "quality_score_buckets": {"counts": qs_b, "percentages": qs_pct},
        "results": {"total": total_results, "offset": offset, "limit": limit, "items": items},
        "top10_by_conversions": top10,
        "checkpoints": {
            "eligible_count": eligible,
            "not_eligible_count": not_eligible,
            "duplicate_keywords_count": len(duplicates),
            "duplicate_keywords": duplicates[:100],
            "invalid_match_type_count": invalid_match_type_count,
            "low_search_volume_count": lsv_count
        }
    }
