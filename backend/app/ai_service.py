"""
ai_service.py
--------------
Integrates the Google Gemini API to generate AI-powered business
insights from cleaned sales data and computed KPIs.

Requires GEMINI_API_KEY to be set in the environment (see .env.example).

Uses the current `google-genai` SDK (the older `google-generativeai`
package has been deprecated by Google).
"""

import json
import os

from google import genai
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-2.5-flash"

_client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None

# Keys the response JSON must contain, and safe fallback values used
# if the Gemini call fails or the API key isn't configured yet.
_FALLBACK_INSIGHTS = {
    "executive_summary": (
        "AI insights are unavailable right now. Configure GEMINI_API_KEY "
        "in your .env file to enable AI-generated business insights."
    ),
    "key_trends": [],
    "best_performing_products": [],
    "weak_performing_regions": [],
    "recommendations": [],
}


def _build_insights_prompt(kpi_data: dict, chart_data: dict) -> str:
    """Construct a structured prompt summarizing the dataset for Gemini."""
    return f"""
You are a business intelligence analyst. Based on the sales data summary
below, generate concise, actionable business insights.

KPI SUMMARY:
{json.dumps(kpi_data, indent=2)}

CHART DATA SUMMARY:
{json.dumps(chart_data, indent=2, default=str)}

Respond ONLY with a valid JSON object (no markdown, no extra text) using
exactly this structure:
{{
  "executive_summary": "2-3 sentence overview of overall business performance",
  "key_trends": ["trend 1", "trend 2", "trend 3"],
  "best_performing_products": ["product or category insight 1", "insight 2"],
  "weak_performing_regions": ["region or category insight 1", "insight 2"],
  "recommendations": ["actionable recommendation 1", "recommendation 2", "recommendation 3"]
}}
"""


def generate_business_insights(kpi_data: dict, chart_data: dict) -> dict:
    """
    Send a structured summary of the dataset to Gemini and return
    AI-generated business insights as a dict matching AIInsightResponse.

    Falls back to a safe default response if the API key is missing or
    the API call fails, so the rest of the app keeps working.
    """
    if not _client:
        return _FALLBACK_INSIGHTS

    try:
        prompt = _build_insights_prompt(kpi_data, chart_data)
        response = _client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
        )

        raw_text = response.text.strip()
        # Strip markdown code fences if Gemini wraps the JSON in ```json ... ```
        if raw_text.startswith("```"):
            raw_text = raw_text.strip("`")
            if raw_text.startswith("json\n"):
                raw_text = raw_text[5:]

        parsed = json.loads(raw_text)

        # Ensure all expected keys exist, falling back per-key if missing.
        return {key: parsed.get(key, _FALLBACK_INSIGHTS[key]) for key in _FALLBACK_INSIGHTS}

    except Exception as e:  # noqa: BLE001 - broad catch so a bad API response never crashes the app
        fallback = dict(_FALLBACK_INSIGHTS)
        fallback["executive_summary"] = f"AI insight generation failed: {str(e)}"
        return fallback
