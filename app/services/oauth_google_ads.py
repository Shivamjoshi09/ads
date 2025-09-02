# app/services/oauth_google_ads.py
from google_auth_oauthlib.flow import Flow
from fastapi import HTTPException
from app.core.config import get_settings
from app.services.state_store import RedisStateStore
from app.services.secret_store import get_secret_store

AUTH_URI = "https://accounts.google.com/o/oauth2/auth"
TOKEN_URI = "https://oauth2.googleapis.com/token"


def _new_flow() -> Flow:
    """
    Create a Flow using env-provided OAuth client + redirect.
    Redirect URI is http://localhost:8081/ for your local setup.
    """
    s = get_settings()
    return Flow.from_client_config(
        {
            "web": {
                "client_id": s.GA_CLIENT_ID,
                "client_secret": s.GA_CLIENT_SECRET,
                "auth_uri": AUTH_URI,
                "token_uri": TOKEN_URI,
                "redirect_uris": [str(s.GA_REDIRECT_URI)],
            }
        },
        scopes=[s.GA_SCOPES],
        redirect_uri=str(s.GA_REDIRECT_URI),
    )


def build_auth_url() -> str:
    """
    Step 1: Return Google's consent URL.
    Google will later redirect the browser to GA_REDIRECT_URI (e.g., http://localhost:8081/?code=...&state=...).
    We also force include_granted_scopes to be lowercase 'true' to avoid 400.
    """
    state = RedisStateStore().new_state()
    try:
        flow = _new_flow()
        auth_url, _ = flow.authorization_url(
            access_type="offline",
            # Some versions of google-auth-oauthlib serialize this param as 'True' (capitalized),
            # which Google rejects. We'll normalize it after the URL is generated.
            include_granted_scopes=True,
            prompt="consent",
            state=state,
        )
        # Normalize param casing just in case:
        auth_url = auth_url.replace("include_granted_scopes=True", "include_granted_scopes=true")
        return auth_url
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to build auth URL: {e}")


def exchange_code_for_token(code: str, state: str) -> None:
    """
    Step 2 (frontend-driven):
      - Frontend receives ?code & ?state at http://localhost:8081/
      - Frontend POSTs them to this backend
      - We exchange code -> refresh_token and store it in Redis
    """
    # CSRF check
    try:
        RedisStateStore().consume(state)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid or expired state")

    try:
        flow = _new_flow()
        flow.fetch_token(code=code)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Token exchange failed: {e}")

    creds = flow.credentials
    if not creds or not creds.refresh_token:
        # Google may skip refresh_token if user previously consented; ask them to revoke and try again.
        raise HTTPException(
            status_code=400,
            detail="No refresh_token returned. Revoke app access and retry (prompt=consent).",
        )

    try:
        get_secret_store().write_refresh_token(creds.refresh_token)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to persist refresh token: {e}")


# (Optional legacy helper—unused when redirecting to '/')
def handle_callback(code: str, state: str) -> None:
    exchange_code_for_token(code, state)
