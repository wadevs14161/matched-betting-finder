import asyncio
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Optional, Union

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.domain import calculate_bet, extract_opportunities


load_dotenv()

APP_DIR = Path(__file__).parent
SPORTS_URL = "https://api.the-odds-api.com/v4/sports"
ODDS_URL = "https://api.the-odds-api.com/v4/sports/{sport_key}/odds"
REQUESTED_SPORT_GROUPS = frozenset({"soccer", "football", "tennis", "darts", "horse racing"})
REQUESTED_FOOTBALL_KEYS = frozenset({
    "soccer_epl",
    "soccer_england_league1",
    "soccer_england_league2",
    "soccer_efl_champ",
    "soccer_spl",
    "soccer_uefa_champs_league",
    "soccer_uefa_europa_league",
    "soccer_spain_la_liga",
    "soccer_italy_serie_a",
})
ODDS_API_QUOTA_EXHAUSTED = "The Odds API request quota is exhausted."
ODDS_API_RATE_LIMITED = "The Odds API rate limit was reached; wait before retrying."
API_KEY_ENV_NAMES = ("THE_ODDS_API_KEY", "THE_ODDS_API_KEY_2")
preferred_api_key_name: Optional[str] = None

app = FastAPI(title="Multi-sport Matched Betting Finder")
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")


def _configured_api_keys() -> list[tuple[str, str]]:
    configured = []
    seen = set()
    for name in API_KEY_ENV_NAMES:
        value = os.getenv(name, "").strip()
        if value and value not in seen:
            configured.append((name, value))
            seen.add(value)
    return configured


def _validate_provider_response(response: httpx.Response) -> httpx.Response:
    if response.status_code == 401:
        raise HTTPException(status_code=502, detail="The Odds API rejected the configured key.")
    if response.status_code == 429:
        detail = (
            ODDS_API_QUOTA_EXHAUSTED
            if response.headers.get("x-requests-remaining") == "0"
            else ODDS_API_RATE_LIMITED
        )
        raise HTTPException(status_code=502, detail=detail)
    if response.status_code == 422:
        raise HTTPException(
            status_code=502,
            detail="The selected market is not available for this sport in The Odds API.",
        )
    if response.is_error:
        raise HTTPException(
            status_code=502,
            detail=f"The Odds API returned status {response.status_code}.",
        )
    return response


async def _request_provider_response(
    client: httpx.AsyncClient,
    url: str,
    params: dict[str, str],
) -> httpx.Response:
    global preferred_api_key_name
    api_keys = _configured_api_keys()
    if not api_keys:
        raise HTTPException(
            status_code=503,
            detail="Add THE_ODDS_API_KEY or THE_ODDS_API_KEY_2 to your local .env file, then restart the app.",
        )
    preferred_index = next(
        (index for index, (name, _) in enumerate(api_keys) if name == preferred_api_key_name),
        0,
    )
    ordered_api_keys = api_keys[preferred_index:] + api_keys[:preferred_index]

    for index, (name, api_key) in enumerate(ordered_api_keys):
        try:
            response = await client.get(
                url,
                params=params,
                headers={"x-api-key": api_key},
            )
        except httpx.TimeoutException as exc:
            raise HTTPException(status_code=504, detail="The odds provider timed out. Try again shortly.") from exc
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail="Could not reach The Odds API.") from exc

        if response.status_code == 429 and index < len(ordered_api_keys) - 1:
            continue
        validated_response = _validate_provider_response(response)
        preferred_api_key_name = name
        if response.headers.get("x-requests-remaining") == "0":
            alternative_name = next(
                (candidate for candidate, _ in api_keys if candidate != name),
                None,
            )
            if alternative_name:
                preferred_api_key_name = alternative_name
        return validated_response

    raise HTTPException(status_code=502, detail=ODDS_API_RATE_LIMITED)


async def _get_provider_response(url: str, params: dict[str, str]) -> httpx.Response:
    async with httpx.AsyncClient(timeout=15) as client:
        return await _request_provider_response(client, url, params)


def _response_json(response: httpx.Response) -> object:
    try:
        return response.json()
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="The odds provider returned invalid JSON.") from exc


def _normalize_sports(payload: object) -> list[dict[str, Any]]:
    if not isinstance(payload, list):
        raise HTTPException(status_code=502, detail="The odds provider returned an unexpected sports response.")
    return [
        {
            "key": item.get("key"),
            "group": item.get("group", ""),
            "title": item.get("title", ""),
            "active": bool(item.get("active")),
            "has_outrights": bool(item.get("has_outrights")),
        }
        for item in payload
        if isinstance(item, dict) and item.get("key") and item.get("title")
    ]


async def _load_sports_catalog() -> list[dict[str, Any]]:
    response = await _get_provider_response(SPORTS_URL, {"all": "true"})
    available_sports = _normalize_sports(_response_json(response))
    requested_sports = []
    for sport in available_sports:
        group = str(sport.get("group") or "").strip().casefold()
        if group not in REQUESTED_SPORT_GROUPS:
            continue
        if group in {"soccer", "football"} and sport["key"] not in REQUESTED_FOOTBALL_KEYS:
            continue
        requested_sports.append(sport)
    return requested_sports


async def _fetch_sport_odds(
    client: httpx.AsyncClient,
    sport: dict[str, Any],
    stake: float,
    commission_percent: float,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], httpx.Response, str]:
    market_key = "outrights" if sport["has_outrights"] else "h2h"
    params = {
        "regions": "uk",
        "markets": market_key,
        "oddsFormat": "decimal",
        "dateFormat": "iso",
    }
    response = await _request_provider_response(
        client,
        ODDS_URL.format(sport_key=sport["key"]),
        params,
    )
    payload = _response_json(response)
    if not isinstance(payload, list):
        raise HTTPException(status_code=502, detail="The odds provider returned an unexpected response.")
    opportunities = extract_opportunities(payload, stake, commission_percent)
    for opportunity in opportunities:
        opportunity["sport_key"] = sport["key"]
        opportunity["sport_title"] = sport.get("title", sport["key"])
    return payload, opportunities, response, market_key


def _quota_header(response: httpx.Response, header: str) -> Optional[int]:
    value = response.headers.get(header)
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


async def _events_for_all_active_sports(
    stake: float,
    commission_percent: float,
) -> dict[str, object]:
    active_sports = [
        sport for sport in await _load_sports_catalog()
        if sport["active"]
    ]
    semaphore = asyncio.Semaphore(2)
    request_lock = asyncio.Lock()
    request_interval = 0.25
    loop = asyncio.get_running_loop()
    next_request_at = 0.0
    limit_reached = asyncio.Event()
    limit_details = []

    async with httpx.AsyncClient(timeout=15) as client:
        async def fetch_sport(
            sport: dict[str, Any],
        ) -> Optional[Union[
            tuple[list[dict[str, Any]], list[dict[str, Any]], httpx.Response, str],
            HTTPException,
        ]]:
            nonlocal next_request_at
            async with semaphore:
                async with request_lock:
                    if limit_reached.is_set():
                        return None
                    delay = next_request_at - loop.time()
                    if delay > 0:
                        await asyncio.sleep(delay)
                    if limit_reached.is_set():
                        return None
                    next_request_at = loop.time() + request_interval
                try:
                    result = await _fetch_sport_odds(client, sport, stake, commission_percent)
                except HTTPException as error:
                    if error.detail in (ODDS_API_QUOTA_EXHAUSTED, ODDS_API_RATE_LIMITED):
                        limit_details.append(str(error.detail))
                        limit_reached.set()
                    return error
                if (
                    _quota_header(result[2], "x-requests-remaining") == 0
                    and len(_configured_api_keys()) == 1
                ):
                    limit_details.append(ODDS_API_QUOTA_EXHAUSTED)
                    limit_reached.set()
                return result

        results = await asyncio.gather(*(fetch_sport(sport) for sport in active_sports))

    event_count = 0
    opportunities = []
    responses = []
    errors = []
    skipped_sports = []
    for sport, result in zip(active_sports, results):
        if result is None:
            skipped_sports.append({
                "sport_key": sport["key"],
                "sport_title": sport["title"],
            })
            continue
        if isinstance(result, HTTPException):
            errors.append({
                "sport_key": sport["key"],
                "sport_title": sport["title"],
                "detail": str(result.detail),
            })
            continue
        sport_events, sport_opportunities, response, _ = result
        event_count += len(sport_events)
        opportunities.extend(sport_opportunities)
        responses.append(response)

    remaining = [
        value for response in responses
        if (value := _quota_header(response, "x-requests-remaining")) is not None
    ]
    stop_reason = limit_details[0] if limit_details else None
    if stop_reason == ODDS_API_QUOTA_EXHAUSTED:
        remaining = [0]
    used = [
        value for response in responses
        if (value := _quota_header(response, "x-requests-used")) is not None
    ]
    last_cost = [
        value for response in responses
        if (value := _quota_header(response, "x-requests-last")) is not None
    ]

    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "sport_key": "all",
        "market_key": "mixed",
        "sports_count": len(active_sports),
        "successful_sports": len(responses),
        "error_count": len(errors),
        "errors": errors,
        "skipped_count": len(skipped_sports),
        "skipped_sports": skipped_sports,
        "stop_reason": stop_reason,
        "event_count": event_count,
        "opportunity_count": len(opportunities),
        "stake": stake,
        "commission_percent": commission_percent,
        "opportunities": sorted(
            opportunities,
            key=lambda item: item["guaranteed_profit"],
            reverse=True,
        ),
        "requests_remaining": min(remaining) if remaining else None,
        "requests_used": max(used) if used else None,
        "requests_last": sum(last_cost) if last_cost else None,
    }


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
        "api_key_configured": bool(_configured_api_keys()),
        "market": "Match result and outright markets",
    }


@app.get("/api/sports")
async def sports() -> dict[str, object]:
    return {"sports": await _load_sports_catalog()}


@app.get("/api/events")
async def events(
    sport_key: str = Query(default="soccer_epl", min_length=1, max_length=128),
    market_key: Literal["h2h", "outrights"] = "h2h",
    stake: float = Query(default=10, gt=0, le=10000),
    commission_percent: float = Query(default=0, ge=0, le=10),
) -> dict[str, object]:
    if sport_key == "all":
        return await _events_for_all_active_sports(stake, commission_percent)
    if not re.fullmatch(r"[a-z0-9_]+", sport_key):
        raise HTTPException(status_code=422, detail="Invalid sport key.")
    sport = {"key": sport_key, "has_outrights": market_key == "outrights"}
    async with httpx.AsyncClient(timeout=15) as client:
        payload, opportunities, response, response_market_key = await _fetch_sport_odds(
            client,
            sport,
            stake,
            commission_percent,
        )
    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "sport_key": sport_key,
        "market_key": response_market_key,
        "sports_count": 1,
        "successful_sports": 1,
        "error_count": 0,
        "errors": [],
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

