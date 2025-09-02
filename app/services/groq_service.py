import requests
from typing import Optional, Dict, Any
from app.core.config import get_settings

def ask_groq(prompt: str) -> Dict[str, Any]:
    settings = get_settings()
    if not settings.GROQ_API_KEY:
        return {"error": "GROQ_API_KEY not configured."}

    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {settings.GROQ_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": settings.GROQ_MODEL,
        "messages": [
            {"role": "system", "content": (
                "You are an AI marketing analyst with 10+ years of experience in keyword audits. "
                "When analyzing a keyword, always produce two focused lists:\n"
                "1) Reasons why performance is like this (reference CTR, CPC, Conv Rate, ROI, Spend Share vs benchmarks)\n"
                "2) Quick & powerful action insights (bid, budget, targeting, ad copy tests, negatives, quick wins)\n"
                "Keep insights crisp and actionable."
            )},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.7
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    return {"response": data["choices"][0]["message"]["content"]}
