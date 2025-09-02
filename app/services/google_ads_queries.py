# app/services/google_ads_queries.py
from typing import Dict, List, Any, Iterable
from app.services.google_ads_client import get_google_ads_client

def _iterate_search_stream(customer_id: str, query: str) -> Iterable[Any]:
    client = get_google_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    stream = ga_service.search_stream(customer_id=customer_id, query=query)
    for batch in stream:
        for row in batch.results:
            yield row

def _iterate_search(customer_id: str, query: str) -> Iterable[Any]:
    client = get_google_ads_client()
    ga_service = client.get_service("GoogleAdsService")
    resp = ga_service.search(customer_id=customer_id, query=query)
    for r in resp:
        yield r

def _to_float(x, default=0.0) -> float:
    try:
        return float(x) if x is not None else float(default)
    except Exception:
        return float(default)

def _to_int(x, default=0) -> int:
    try:
        return int(x) if x is not None else int(default)
    except Exception:
        return int(default)

def fetch_keywords(customer_id: str, start_date: str, end_date: str) -> List[Dict[str, Any]]:
    # NOTE: metrics.ctr in Google Ads API is a proportion (e.g., 0.1234 for 12.34%)
    query = f"""
        SELECT
          ad_group_criterion.keyword.text,
          ad_group_criterion.keyword.match_type,
          ad_group_criterion.quality_info.quality_score,
          ad_group_criterion.status,
          ad_group_criterion.system_serving_status,
          ad_group_criterion.negative,
          metrics.impressions,
          metrics.clicks,
          metrics.ctr,
          metrics.conversions,
          metrics.cost_micros
        FROM keyword_view
        WHERE segments.date BETWEEN '{start_date}' AND '{end_date}'
    """

    rows: List[Dict[str, Any]] = []
    for row in _iterate_search_stream(customer_id, query):
        status_name = row.ad_group_criterion.status.name if row.ad_group_criterion.status else ""
        system_status_name = (
            row.ad_group_criterion.system_serving_status.name
            if row.ad_group_criterion.system_serving_status else ""
        )
        keyword_text = row.ad_group_criterion.keyword.text if row.ad_group_criterion.keyword else ""

        rows.append({
            "keyword": keyword_text or "",
            "match_type": (
                row.ad_group_criterion.keyword.match_type.name
                if (row.ad_group_criterion.keyword and row.ad_group_criterion.keyword.match_type)
                else None
            ),
            "status": status_name or None,
            "status_norm": (status_name or "").upper(),
            "system_status": system_status_name or None,
            "system_status_norm": (system_status_name or "").upper(),
            "negative": bool(getattr(row.ad_group_criterion, "negative", False)),
            "impressions": _to_int(getattr(row.metrics, "impressions", 0)),
            "clicks": _to_int(getattr(row.metrics, "clicks", 0)),
            "ctr": _to_float(getattr(row.metrics, "ctr", 0.0)),  # proportion
            "conversions": _to_float(getattr(row.metrics, "conversions", 0.0)),
            "cost_micros": _to_int(getattr(row.metrics, "cost_micros", 0)),
            "quality_score": _to_int(getattr(getattr(row.ad_group_criterion, "quality_info", None), "quality_score", 0)),
        })
    return rows

def fetch_negative_change_events_last_30d(customer_id: str) -> List[Dict[str, Any]]:
    from datetime import datetime, timedelta
    end_dt = datetime.utcnow()
    start_dt = end_dt - timedelta(days=30)
    start = start_dt.strftime("%Y-%m-%d %H:%M:%S")
    end   = end_dt.strftime("%Y-%m-%d %H:%M:%S")
    query = f"""
        SELECT
          change_event.change_date_time,
          change_event.user_email,
          change_event.change_resource_type,
          change_event.resource_name
        FROM change_event
        WHERE change_event.change_resource_type = 'AD_GROUP_CRITERION'
          AND change_event.change_date_time BETWEEN '{start}' AND '{end}'
        LIMIT 1000
    """
    rows: List[Dict[str, Any]] = []
    for row in _iterate_search(customer_id, query):
        rows.append({
            "change_date_time": str(getattr(row.change_event, "change_date_time", "")),
            "user_email": str(getattr(row.change_event, "user_email", "")),
            "resource_name": str(getattr(row.change_event, "resource_name", "")),
        })
    return rows

def fetch_negative_breakdown(customer_id: str) -> Dict[str, Dict[str, int]]:
    def count_match_types(results, attr_name):
        counts = {"BROAD": 0, "PHRASE": 0, "EXACT": 0}
        for row in results:
            crit = getattr(row, attr_name, None)
            kw = getattr(crit, "keyword", None) if crit else None
            mt = getattr(kw, "match_type", None) if kw else None
            name = mt.name if mt else None
            if name in counts:
                counts[name] += 1
        return counts

    campaign_q = """
      SELECT campaign_criterion.keyword.match_type
      FROM campaign_criterion
      WHERE campaign_criterion.negative = TRUE
        AND campaign_criterion.type = KEYWORD
    """
    adgroup_q = """
      SELECT ad_group_criterion.keyword.match_type
      FROM ad_group_criterion
      WHERE ad_group_criterion.negative = TRUE
        AND ad_group_criterion.type = KEYWORD
    """
    list_q = """
      SELECT shared_criterion.keyword.match_type
      FROM shared_criterion
      WHERE shared_criterion.type = KEYWORD
    """

    campaign_counts = count_match_types(_iterate_search(customer_id, campaign_q), "campaign_criterion")
    adgroup_counts  = count_match_types(_iterate_search(customer_id, adgroup_q),  "ad_group_criterion")
    list_counts     = count_match_types(_iterate_search(customer_id, list_q),     "shared_criterion")

    return {
        "campaign": campaign_counts,
        "ad_group": adgroup_counts,
        "shared_list": list_counts
    }
