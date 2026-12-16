import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.domain import calculate_bet, extract_opportunities


load_dotenv()

APP_DIR = Path(__file__).parent
ODDS_URL = "https://api.the-odds-api.com/v4/sports/soccer_epl/odds"
BOOKMAKER_KEYS = (
    "betfred_uk,williamhill,skybet,virginbet,"
    "betano_uk,ladbrokes_uk,boylesports,paddypower,betvictor,livescorebet,"
    "sport888,betfair_ex_uk,betfair_sb_uk,betway,casumo,coral,grosvenor,"
    "leovegas,matchbook,unibet_uk,smarkets"
)

app = FastAPI(title="Premier League Matched Betting Finder")
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")


class CalculationInput(BaseModel):
    bookmaker_odds: float = Field(gt=1)
    lay_odds: float = Field(gt=1)
    stake: float = Field(gt=0)
    commission_percent: float = Field(default=0, ge=0, le=10)
    mode: Literal["qualifying", "free_bet"] = "qualifying"
    reward_amount: float = Field(default=0, ge=0)
    reward_type: Literal["free_bet", "cash"] = "free_bet"
    minimum_odds: float = Field(default=1, ge=1)


@app.get("/", include_in_schema=False)
async def home() -> FileResponse:
    return FileResponse(APP_DIR / "static" / "index.html")


@app.get("/api/status")
async def status() -> dict[str, object]:
    return {
        "provider": "The Odds API",
        "api_key_configured": bool(os.getenv("THE_ODDS_API_KEY")),
        "sport": "Premier League",
        "market": "Match result (1X2)",
    }


@app.get("/api/events")
async def events(
    stake: float = Query(default=10, gt=0, le=10000),
    commission_percent: float = Query(default=0, ge=0, le=10),
) -> dict[str, object]:
    api_key = os.getenv("THE_ODDS_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail="Add THE_ODDS_API_KEY to your local .env file, then restart the app.",
        )

    params = {
        "bookmakers": BOOKMAKER_KEYS,
        "markets": "h2h",
        "oddsFormat": "decimal",
        "dateFormat": "iso",
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(
                ODDS_URL,
                params=params,
                headers={"x-api-key": api_key},
            )
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="The odds provider timed out. Try again shortly.") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Could not reach The Odds API.") from exc

    if response.status_code == 401:
        raise HTTPException(status_code=502, detail="The Odds API rejected the configured key.")
    if response.status_code == 429:
        raise HTTPException(status_code=502, detail="The Odds API quota or rate limit was reached.")
    if response.is_error:
        raise HTTPException(
            status_code=502,
            detail=f"The Odds API returned status {response.status_code}.",
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="The odds provider returned invalid JSON.") from exc
    if not isinstance(payload, list):
        raise HTTPException(status_code=502, detail="The odds provider returned an unexpected response.")

    opportunities = extract_opportunities(payload, stake, commission_percent)
    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "event_count": len(payload),
        "opportunity_count": len(opportunities),
        "stake": stake,
        "commission_percent": commission_percent,
        "opportunities": opportunities,
        "requests_remaining": response.headers.get("x-requests-remaining"),
        "requests_used": response.headers.get("x-requests-used"),
        "requests_last": response.headers.get("x-requests-last"),
    }


@app.post("/api/calculate")
async def calculate(request: CalculationInput) -> dict[str, object]:
    try:
        return calculate_bet(
            bookmaker_odds=request.bookmaker_odds,
            lay_odds=request.lay_odds,
            stake=request.stake,
            commission_percent=request.commission_percent,
            mode=request.mode,
            reward_amount=request.reward_amount,
            reward_type=request.reward_type,
            minimum_odds=request.minimum_odds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

