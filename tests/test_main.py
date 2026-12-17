import os
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

import httpx
from fastapi import HTTPException

from app import main


class MultiSportEventTests(IsolatedAsyncioTestCase):
    async def test_second_api_key_is_used_after_primary_key_is_limited(self):
        limited_response = httpx.Response(
            429,
            headers={"x-requests-remaining": "0"},
            request=httpx.Request("GET", "https://api.example.test"),
        )
        successful_responses = [
            httpx.Response(
                200,
                headers={"x-requests-remaining": "10"},
                request=httpx.Request("GET", "https://api.example.test"),
            ),
            httpx.Response(
                200,
                headers={"x-requests-remaining": "9"},
                request=httpx.Request("GET", "https://api.example.test"),
            ),
        ]
        client = AsyncMock()
        client.get = AsyncMock(side_effect=[limited_response, *successful_responses])
        main.preferred_api_key_name = None
        self.addCleanup(setattr, main, "preferred_api_key_name", None)

        with patch.dict(
            os.environ,
            {
                "THE_ODDS_API_KEY": "primary-test-key",
                "THE_ODDS_API_KEY_2": "secondary-test-key",
            },
        ):
            first_response = await main._request_provider_response(client, "https://api.example.test", {})
            second_response = await main._request_provider_response(client, "https://api.example.test", {})

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 200)
        self.assertEqual(client.get.await_count, 3)
        self.assertEqual(
            client.get.await_args_list[0].kwargs["headers"]["x-api-key"],
            "primary-test-key",
        )
        self.assertEqual(
            client.get.await_args_list[1].kwargs["headers"]["x-api-key"],
            "secondary-test-key",
        )
        self.assertEqual(
            client.get.await_args_list[2].kwargs["headers"]["x-api-key"],
            "secondary-test-key",
        )

    async def test_second_api_key_is_not_used_for_non_limit_errors(self):
        invalid_key_response = httpx.Response(
            401,
            request=httpx.Request("GET", "https://api.example.test"),
        )
        client = AsyncMock()
        client.get = AsyncMock(return_value=invalid_key_response)
        main.preferred_api_key_name = None
        self.addCleanup(setattr, main, "preferred_api_key_name", None)

        with patch.dict(
            os.environ,
            {
                "THE_ODDS_API_KEY": "primary-test-key",
                "THE_ODDS_API_KEY_2": "secondary-test-key",
            },
        ):
            with self.assertRaises(HTTPException):
                await main._request_provider_response(client, "https://api.example.test", {})

        self.assertEqual(client.get.await_count, 1)

    async def test_sports_catalog_only_includes_requested_sport_groups(self):
        football_keys = {
            "soccer_epl",
            "soccer_england_league1",
            "soccer_england_league2",
            "soccer_efl_champ",
            "soccer_spl",
            "soccer_uefa_champs_league",
            "soccer_uefa_europa_league",
            "soccer_spain_la_liga",
            "soccer_italy_serie_a",
        }
        response = httpx.Response(
            200,
            json=[
                *[
                    {"key": key, "group": "Soccer", "title": key, "active": True}
                    for key in football_keys
                ],
                {"key": "soccer_germany_bundesliga", "group": "Soccer", "title": "Bundesliga", "active": True},
                {"key": "tennis_atp", "group": "Tennis", "title": "ATP", "active": True},
                {"key": "darts_world", "group": "Darts", "title": "World Championship", "active": True},
                {"key": "horse_racing_uk", "group": "Horse Racing", "title": "UK Racing", "active": True},
                {"key": "basketball_nba", "group": "Basketball", "title": "NBA", "active": True},
            ],
            request=httpx.Request("GET", "https://api.example.test"),
        )

        with patch("app.main._get_provider_response", new=AsyncMock(return_value=response)):
            sports = await main._load_sports_catalog()

        self.assertEqual(
            {sport["group"] for sport in sports},
            {"Soccer", "Tennis", "Darts", "Horse Racing"},
        )
        self.assertEqual(
            {sport["key"] for sport in sports if sport["group"] == "Soccer"},
            football_keys,
        )

    async def test_all_sports_stops_sending_requests_after_rate_limit(self):
        catalog = [
            {"key": f"sport_{index}", "title": f"Sport {index}", "active": True, "has_outrights": False}
            for index in range(4)
        ]
        requested_sports = []

        async def fetch_sport(*args):
            sport = args[1]
            requested_sports.append(sport["key"])
            raise HTTPException(status_code=502, detail=main.ODDS_API_RATE_LIMITED)

        with (
            patch("app.main._load_sports_catalog", new=AsyncMock(return_value=catalog)),
            patch("app.main._fetch_sport_odds", new=AsyncMock(side_effect=fetch_sport)),
        ):
            result = await main._events_for_all_active_sports(10, 0)

        self.assertEqual(len(requested_sports), 1)
        self.assertEqual(result["error_count"], 1)
        self.assertEqual(result["skipped_count"], 3)
        self.assertEqual(result["stop_reason"], main.ODDS_API_RATE_LIMITED)

    def test_429_response_distinguishes_exhausted_quota_from_rate_limit(self):
        for remaining, expected_detail in (
            ("0", main.ODDS_API_QUOTA_EXHAUSTED),
            ("5", main.ODDS_API_RATE_LIMITED),
        ):
            with self.subTest(remaining=remaining):
                response = httpx.Response(
                    429,
                    headers={"x-requests-remaining": remaining},
                    request=httpx.Request("GET", "https://api.example.test"),
                )
                with self.assertRaises(HTTPException) as raised:
                    main._validate_provider_response(response)
                self.assertEqual(raised.exception.detail, expected_detail)

    async def test_all_sports_uses_only_active_sports_and_reports_partial_failures(self):
        catalog = [
            {"key": "active_h2h", "title": "Active H2H", "active": True, "has_outrights": False},
            {"key": "active_outright", "title": "Active Outright", "active": True, "has_outrights": True},
            {"key": "inactive", "title": "Inactive", "active": False, "has_outrights": False},
        ]
        requested_sports = []

        async def fetch_sport(*args):
            sport = args[1]
            requested_sports.append(sport["key"])
            if sport["key"] == "active_outright":
                raise HTTPException(status_code=502, detail="Provider request failed.")
            response = httpx.Response(
                200,
                headers={
                    "x-requests-remaining": "97",
                    "x-requests-used": "3",
                    "x-requests-last": "2",
                },
                request=httpx.Request("GET", "https://api.example.test"),
            )
            return ([{}, {}], [{"guaranteed_profit": 1.0}], response, "h2h")

        with (
            patch("app.main._load_sports_catalog", new=AsyncMock(return_value=catalog)),
            patch("app.main._fetch_sport_odds", new=AsyncMock(side_effect=fetch_sport)),
        ):
            result = await main._events_for_all_active_sports(10, 0)

        self.assertCountEqual(requested_sports, ["active_h2h", "active_outright"])
        self.assertEqual(result["sports_count"], 2)
        self.assertEqual(result["successful_sports"], 1)
        self.assertEqual(result["event_count"], 2)
        self.assertEqual(result["requests_last"], 2)
        errors = result["errors"]
        assert isinstance(errors, list)
        first_error = errors[0]
        assert isinstance(first_error, dict)
        self.assertEqual(first_error["sport_title"], "Active Outright")
        self.assertEqual(first_error["detail"], "Provider request failed.")

    async def test_fetch_sport_requests_market_indicated_by_provider_metadata(self):
        response = httpx.Response(
            200,
            json=[],
            request=httpx.Request("GET", "https://api.example.test"),
        )
        for has_outrights, expected_market in ((False, "h2h"), (True, "outrights")):
            with self.subTest(expected_market=expected_market):
                with patch(
                    "app.main._request_provider_response",
                    new=AsyncMock(return_value=response),
                ) as provider_request:
                    with patch(
                        "app.main.extract_opportunities",
                        return_value=[{"id": "test-opportunity"}],
                    ):
                        _, opportunities, _, _ = await main._fetch_sport_odds(
                            AsyncMock(),
                            {
                                "key": "test_sport",
                                "title": "Test sport",
                                "has_outrights": has_outrights,
                            },
                            10,
                            0,
                        )

                request_call = provider_request.await_args
                assert request_call is not None
                self.assertEqual(request_call.args[2]["markets"], expected_market)
                self.assertEqual(opportunities[0]["sport_key"], "test_sport")
                self.assertEqual(opportunities[0]["sport_title"], "Test sport")
