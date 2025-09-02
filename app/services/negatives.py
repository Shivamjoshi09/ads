from typing import Dict, Any
from app.services.google_ads_queries import (
    fetch_negative_change_events_last_30d,
    fetch_negative_breakdown,
)

def build_negatives_summary(customer_id: str, industry_avg_neg: int | None = None) -> Dict[str, Any]:
    changes = fetch_negative_change_events_last_30d(customer_id)
    count_30d = len(changes)
    breakdown = fetch_negative_breakdown(customer_id)

    out = {
        "last_30_days_added_count": count_30d,
        "industry_avg": industry_avg_neg,
        "comparison": None,
        "breakdown_by_level": breakdown,
    }
    if industry_avg_neg is not None:
        out["comparison"] = {
            "delta": count_30d - int(industry_avg_neg),
            "above_industry": count_30d > int(industry_avg_neg)
        }
    return out
