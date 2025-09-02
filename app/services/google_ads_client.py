from google.ads.googleads.client import GoogleAdsClient
from app.core.config import get_settings
from app.services.secret_store import get_secret_store

class MissingRefreshToken(RuntimeError):
    """Raised when the refresh token is not yet obtained via OAuth."""
    pass

def get_google_ads_client() -> GoogleAdsClient:
    s = get_settings()
    refresh_token = get_secret_store().read_refresh_token()
    if not refresh_token:
        raise MissingRefreshToken(
            "Refresh token not available. Complete OAuth at /api/v1/oauth/google-ads/init first."
        )

    cfg = {
        "developer_token": s.GA_DEVELOPER_TOKEN,
        "client_id": s.GA_CLIENT_ID,
        "client_secret": s.GA_CLIENT_SECRET,
        "refresh_token": refresh_token,
        "login_customer_id": s.GA_LOGIN_CUSTOMER_ID,
        "use_proto_plus": True,
        "token_uri": "https://oauth2.googleapis.com/token",
    }
    return GoogleAdsClient.load_from_dict(cfg, version=s.GOOGLE_ADS_API_VERSION)
