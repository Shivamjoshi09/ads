# app/schemas.py
from pydantic import BaseModel, Field, conint, confloat
from typing import Optional, List, Dict, Any, Literal

class OAuthInitResponse(BaseModel):
    auth_url: str

class OAuthCallbackResponse(BaseModel):
    status: str
    message: str

KeywordView = Literal["Total Keywords", "Active Keywords", "Traffic Driving Keywords"]

class AuditRequest(BaseModel):
    customer_id: str = Field(..., example="1234567890")
    start_date: str = Field(..., regex=r"^\d{4}-\d{2}-\d{2}$")
    end_date: str   = Field(..., regex=r"^\d{4}-\d{2}-\d{2}$")
    keyword_view: KeywordView = "Active Keywords"
    use_industry_flagging: bool = False

    industry_avg_ctr: Optional[confloat(ge=0)] = None               # proportion e.g. 0.025
    industry_avg_cpc: Optional[confloat(ge=0)] = None               # dollars
    industry_avg_conversion_rate: Optional[confloat(ge=0)] = None   # proportion
    industry_avg_spend_share: Optional[confloat(ge=0, le=1)] = None

    offset: Optional[conint(ge=0)] = 0
    limit: Optional[conint(ge=1, le=1000)] = 250

class AuditResponse(BaseModel):
    meta: Dict[str, Any]
    summary: Dict[str, Any]
    benchmarks_used: Dict[str, float]
    breakdown: Dict[str, Any]
    quality_score_buckets: Dict[str, Any]
    results: Dict[str, Any]
    top10_by_conversions: List[Dict[str, Any]]
    checkpoints: Dict[str, Any]

class NegativesRequest(BaseModel):
    customer_id: str
    industry_avg_neg: Optional[int] = None

class NegativesResponse(BaseModel):
    last_30_days_added_count: int
    industry_avg: Optional[int]
    comparison: Optional[Dict[str, Any]]
    breakdown_by_level: Dict[str, Dict[str, int]]
