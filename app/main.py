import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.schemas import (
    OAuthInitResponse, OAuthCallbackResponse,  # OAuthCallbackResponse kept for compatibility
    AuditRequest, AuditResponse,
    NegativesRequest, NegativesResponse,
)
from app.services.oauth_google_ads import (
    build_auth_url,
    exchange_code_for_token,  # NEW import
)
from app.services.google_ads_queries import fetch_keywords
from app.services.audit import build_audit
from app.services.negatives import build_negatives_summary
from app.services.google_ads_client import get_google_ads_client, MissingRefreshToken
from app.services.secret_store import get_secret_store
from app.services.state_store import RedisStateStore

log = setup_logging()
s = get_settings()

app = FastAPI(title=s.APP_NAME, version="1.0.0")

# ---- CORS ----
origins = [o.strip() for o in s.CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins if origins else [],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["authorization", "content-type"],
)

# ---- Health ----
@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": s.APP_NAME, "env": s.ENV}

# ---- OAuth (frontend-driven) ----
@app.get(f"{s.API_PREFIX}/oauth/google-ads/init", response_model=OAuthInitResponse)
def oauth_init():
    try:
        return {"auth_url": build_auth_url()}
    except Exception as e:
        log.exception("oauth_init error")
        raise HTTPException(status_code=500, detail="Failed to build auth URL")

@app.post(f"{s.API_PREFIX}/oauth/google-ads/exchange")
def oauth_exchange(code: str, state: str):
    """
    Frontend posts ?code & ?state (captured at http://localhost:8081/) to this endpoint.
    We store the refresh token in Redis on success.
    """
    exchange_code_for_token(code, state)
    return {"status": "ok", "message": "Refresh token stored securely."}

# ---- Optional probe ----
@app.get(f"{s.API_PREFIX}/probe/google-ads")
def probe_google_ads():
    try:
        _ = get_google_ads_client()
        return {"status": "ok"}
    except MissingRefreshToken as e:
        raise HTTPException(status_code=401, detail=str(e))
    except Exception as e:
        log.exception("probe failed")
        raise HTTPException(status_code=500, detail=str(e))

# ---- Audit ----
@app.post(f"{s.API_PREFIX}/audit", response_model=AuditResponse)
def audit(req: AuditRequest):
    try:
        rows = fetch_keywords(req.customer_id, req.start_date, req.end_date)
        if not rows:
            raise HTTPException(status_code=404, detail="No keyword data found for the selected date range.")

        industry = {
            "ctr": req.industry_avg_ctr,
            "cpc": req.industry_avg_cpc,
            "conversion_rate": req.industry_avg_conversion_rate,
            "spend_share": req.industry_avg_spend_share,
        }
        industry = {k: v for k, v in industry.items() if v is not None}

        payload = build_audit(
            rows=rows,
            view=req.keyword_view,
            use_industry_flagging=req.use_industry_flagging,
            industry_benchmarks=industry,
            pagination={"offset": req.offset or 0, "limit": req.limit or 250},
        )
        return payload
    except MissingRefreshToken as e:
        raise HTTPException(status_code=401, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        log.exception("Audit error")
        raise HTTPException(status_code=500, detail=str(e))

# ---- Negatives ----
@app.post(f"{s.API_PREFIX}/negatives", response_model=NegativesResponse)
def negatives(req: NegativesRequest):
    try:
        return build_negatives_summary(req.customer_id, req.industry_avg_neg)
    except MissingRefreshToken as e:
        raise HTTPException(status_code=401, detail=str(e))
    except Exception as e:
        log.exception("Negatives error")
        raise HTTPException(status_code=500, detail=str(e))

# ---- Dev-only debug endpoints ----
if s.ENV.lower() == "development":
    @app.get(f"{s.API_PREFIX}/debug/token")
    def debug_token_present():
        try:
            token = get_secret_store().read_refresh_token()
            return {"present": bool(token)}
        except Exception as e:
            log.exception("debug_token_present error")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get(f"{s.API_PREFIX}/debug/redis")
    def debug_redis_ping():
        try:
            rs = RedisStateStore()
            if getattr(rs, "disabled", False):
                return {"ok": False, "reason": "in-memory fallback active (Redis unreachable)"}
            pong = rs.r.ping()
            return {"ok": bool(pong)}
        except Exception as e:
            log.exception("debug_redis_ping error")
            raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(app, host=s.HOST, port=s.PORT)
