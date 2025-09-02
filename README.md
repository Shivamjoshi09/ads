# Google Ads Audit API (Production Ready)

FastAPI backend to:
- Run a **Google OAuth** flow to obtain a **refresh token** (securely stored).
- Provide **audit APIs** for Google Ads Keyword performance.
- No `google-ads.yaml` on disk required.

## Features
- Secure OAuth: Redis-backed CSRF `state`, short TTL
- Secrets: AWS Secrets Manager (prod) or file fallback (dev)
- Google Ads client from memory (no token file)
- Audit endpoints with pagination & benchmarks
- Docker + docker-compose (Redis included)
- OpenAPI docs at `/docs`

## Quick Start (local dev, file secret)
1. Copy `.env.example` to `.env` and fill values. For local dev:
