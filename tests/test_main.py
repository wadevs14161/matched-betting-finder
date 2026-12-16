from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

import httpx
from fastapi import HTTPException

from app import main


class MultiSportEventTests(IsolatedAsyncioTestCase):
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
