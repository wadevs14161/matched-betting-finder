from decimal import Decimal, ROUND_HALF_UP
from typing import Any


CENT = Decimal("0.01")
MINIMUM_EXCHANGE_STAKE = Decimal("0.05")
BOOKMAKERS = {
    "betfred_uk": "Betfred",
    "williamhill": "William Hill",
    "skybet": "Sky Bet",
    "virginbet": "Virgin Bet",
    "betano_uk": "Betano",
    "ladbrokes_uk": "Ladbrokes",
    "boylesports": "BOYLE Sports",
    "paddypower": "Paddy Power",
    "betvictor": "BetVictor",
    "livescorebet": "LiveScore Bet",
    "sport888": "888sport",
    "betfair_ex_uk": "Betfair Exchange",
    "betfair_sb_uk": "Betfair Sportsbook",
    "betway": "Betway",
    "casumo": "Casumo",
    "coral": "Coral",
    "grosvenor": "Grosvenor",
    "leovegas": "LeoVegas",
    "matchbook": "Matchbook",
    "unibet_uk": "Unibet",
}
LAY_MARKET_KEYS = {
    "h2h": "h2h_lay",
    "h2h_3_way": "h2h_3_way_lay",
    "outrights": "outrights_lay",
}


def _decimal(value: Any) -> Decimal:
    return Decimal(str(value))


def _money(value: Decimal) -> float:
    return float(value.quantize(CENT, rounding=ROUND_HALF_UP))


def _lay_stake(back_stake: Decimal, back_odds: Decimal, lay_odds: Decimal, commission: Decimal) -> Decimal:
    stake = back_stake * back_odds / (lay_odds - commission)
    return max(stake.quantize(CENT, rounding=ROUND_HALF_UP), MINIMUM_EXCHANGE_STAKE)


def calculate_bet(
    bookmaker_odds: Any,
    lay_odds: Any,
    stake: Any,
    commission_percent: Any = 0,
    mode: str = "qualifying",
    reward_amount: Any = 0,
    reward_type: str = "free_bet",
    minimum_odds: Any = 1,
) -> dict[str, Any]:
    back_odds = _decimal(bookmaker_odds)
    exchange_odds = _decimal(lay_odds)
    back_stake = _decimal(stake)
    commission = _decimal(commission_percent) / Decimal("100")
    reward = _decimal(reward_amount)
    min_odds = _decimal(minimum_odds)

    if back_odds <= 1 or exchange_odds <= 1:
        raise ValueError("Odds must be greater than 1.00.")
    if back_stake <= 0:
        raise ValueError("Stake must be greater than zero.")
    if not Decimal("0") <= commission <= Decimal("0.10"):
        raise ValueError("Commission must be between 0% and 10%.")
    if reward < 0 or min_odds < 1:
        raise ValueError("Reward must be non-negative and minimum odds cannot be below 1.00.")
    if mode not in {"qualifying", "free_bet"}:
        raise ValueError("Mode must be 'qualifying' or 'free_bet'.")
    if reward_type not in {"free_bet", "cash"}:
        raise ValueError("Reward type must be 'free_bet' or 'cash'.")

    keep_rate = Decimal("1") - commission
    result: dict[str, Any] = {
        "mode": mode,
        "bookmaker_odds": float(back_odds),
        "lay_odds": float(exchange_odds),
        "commission_percent": float(_decimal(commission_percent)),
        "reward_eligible": back_odds >= min_odds,
        "qualifying_profit": None,
        "reward_conversion": 0.0,
        "guaranteed_profit": 0.0,
        "profit_if_back_wins": 0.0,
        "profit_if_back_loses": 0.0,
        "lay_stake": 0.0,
        "lay_liability": 0.0,
        "reward_lay_stake": 0.0,
    }

    if mode == "qualifying":
        lay_stake = _lay_stake(back_stake, back_odds, exchange_odds, commission)
        qualifier_wins = back_stake * (back_odds - 1) - lay_stake * (exchange_odds - 1)
        qualifier_loses = -back_stake + lay_stake * keep_rate
        result["qualifying_profit"] = _money(min(qualifier_wins, qualifier_loses))
        win_profit = qualifier_wins
        lose_profit = qualifier_loses
        result["lay_stake"] = _money(lay_stake)

        if result["reward_eligible"] and reward > 0:
            if reward_type == "cash":
                win_profit += reward
                lose_profit += reward
                result["reward_conversion"] = _money(reward)
            else:
                reward_lay_stake = _lay_stake(
                    reward, back_odds - 1, exchange_odds, commission
                )
                reward_wins = reward * (back_odds - 1) - reward_lay_stake * (exchange_odds - 1)
                reward_loses = reward_lay_stake * keep_rate
                win_profit += reward_wins
                lose_profit += reward_loses
                result["reward_conversion"] = _money(min(reward_wins, reward_loses))
                result["reward_lay_stake"] = _money(reward_lay_stake)

        result["profit_if_back_wins"] = _money(win_profit)
        result["profit_if_back_loses"] = _money(lose_profit)
        result["guaranteed_profit"] = _money(min(win_profit, lose_profit))
        result["lay_liability"] = _money(lay_stake * (exchange_odds - 1))
        return result

    free_bet_lay_stake = _lay_stake(
        back_stake, back_odds - 1, exchange_odds, commission
    )
    win_profit = back_stake * (back_odds - 1) - free_bet_lay_stake * (exchange_odds - 1)
    lose_profit = free_bet_lay_stake * keep_rate
    result["profit_if_back_wins"] = _money(win_profit)
    result["profit_if_back_loses"] = _money(lose_profit)
    result["guaranteed_profit"] = _money(min(win_profit, lose_profit))
    result["lay_stake"] = _money(free_bet_lay_stake)
    result["lay_liability"] = _money(free_bet_lay_stake * (exchange_odds - 1))
    return result


def extract_opportunities(
    events: list[dict[str, Any]], stake: Any = 10, commission_percent: Any = 0
) -> list[dict[str, Any]]:
    opportunities: list[dict[str, Any]] = []

    for event in events:
        bookmakers = {bookmaker.get("key"): bookmaker for bookmaker in event.get("bookmakers", [])}
        smarkets = bookmakers.get("smarkets")
        if smarkets is None:
            continue

        lay_markets = {
            market.get("key"): market
            for market in smarkets.get("markets", [])
        }

        for bookmaker_key, bookmaker_name in BOOKMAKERS.items():
            bookmaker = bookmakers.get(bookmaker_key)
            if bookmaker is None:
                continue

            for back_market in bookmaker.get("markets", []):
                lay_market_key = LAY_MARKET_KEYS.get(back_market.get("key"))
                lay_market = lay_markets.get(lay_market_key)
                if lay_market is None:
                    continue
                lay_prices = {
                    _normalize(outcome.get("name", "")): outcome
                    for outcome in lay_market.get("outcomes", [])
                }

                for outcome in back_market.get("outcomes", []):
                    label = str(outcome.get("name", ""))
                    lay_outcome = lay_prices.get(_normalize(label))
                    if lay_outcome is None:
                        continue

                    back_odds = _decimal(outcome.get("price", 0))
                    exchange_odds = _decimal(lay_outcome.get("price", 0))
                    if back_odds <= 1 or exchange_odds <= 1:
                        continue

                    estimate = calculate_bet(
                        back_odds,
                        exchange_odds,
                        stake,
                        commission_percent,
                    )
                    free_bet_estimate = calculate_bet(
                        back_odds,
                        exchange_odds,
                        stake,
                        commission_percent,
                        mode="free_bet",
                    )
                    free_bet_retention = (
                        _decimal(free_bet_estimate["guaranteed_profit"])
                        / _decimal(stake)
                        * Decimal("100")
                    ).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
                    opportunities.append(
                        {
                            "id": f"{event.get('id')}:{bookmaker_key}:{back_market.get('key')}:{_normalize(label)}",
                            "event_id": event.get("id"),
                            "event_title": event.get("sport_title") or event.get("sport_key") or "Event",
                            "home_team": event.get("home_team") or "",
                            "away_team": event.get("away_team") or "",
                            "commence_time": event.get("commence_time"),
                            "outcome": label,
                            "market_key": back_market.get("key"),
                            "bookmaker": bookmaker_name,
                            "bookmaker_key": bookmaker_key,
                            "bookmaker_odds": float(back_odds),
                            "lay_odds": float(exchange_odds),
                            "bookmaker_url": bookmaker.get("link"),
                            "bookmaker_updated_at": bookmaker.get("last_update")
                            or back_market.get("last_update"),
                            "smarkets_updated_at": lay_market.get("last_update"),
                            "guaranteed_profit": estimate["guaranteed_profit"],
                            "lay_stake": estimate["lay_stake"],
                            "lay_liability": estimate["lay_liability"],
                            "free_bet_guaranteed_profit": free_bet_estimate["guaranteed_profit"],
                            "free_bet_lay_stake": free_bet_estimate["lay_stake"],
                            "free_bet_lay_liability": free_bet_estimate["lay_liability"],
                            "free_bet_retention_percent": float(free_bet_retention),
                        }
                    )

    return sorted(opportunities, key=lambda item: item["guaranteed_profit"], reverse=True)


def _normalize(value: str) -> str:
    return " ".join(value.casefold().split())