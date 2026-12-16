import unittest

from app.domain import calculate_bet, extract_opportunities


class CalculateBetTests(unittest.TestCase):
    def test_qualifying_bet_uses_exchange_commission(self):
        result = calculate_bet(3.0, 3.2, 10, commission_percent=2)

        self.assertEqual(result["lay_stake"], 9.43)
        self.assertEqual(result["lay_liability"], 20.75)
        self.assertEqual(result["guaranteed_profit"], -0.76)

    def test_free_bet_stake_is_not_counted_as_cash_cost(self):
        result = calculate_bet(3.0, 3.2, 10, mode="free_bet")

        self.assertEqual(result["lay_stake"], 6.25)
        self.assertEqual(result["profit_if_back_wins"], 6.25)
        self.assertEqual(result["profit_if_back_loses"], 6.25)
        self.assertEqual(result["guaranteed_profit"], 6.25)

    def test_qualifying_reward_is_not_counted_below_minimum_odds(self):
        result = calculate_bet(
            2.0,
            2.1,
            10,
            reward_amount=5,
            minimum_odds=2.2,
        )

        self.assertFalse(result["reward_eligible"])
        self.assertEqual(result["reward_conversion"], 0)

    def test_invalid_odds_are_rejected(self):
        with self.assertRaises(ValueError):
            calculate_bet(1.0, 2.0, 10)


class OpportunityParsingTests(unittest.TestCase):
    def test_matches_three_outcomes_and_twenty_bookmakers_to_smarkets_lays(self):
        payload = [
            {
                "id": "fixture-1",
                "home_team": "Home FC",
                "away_team": "Away FC",
                "commence_time": "2026-12-11T19:00:00Z",
                "bookmakers": [
                    {
                        "key": "smarkets",
                        "markets": [
                            {
                                "key": "h2h_lay",
                                "last_update": "2026-12-10T12:00:00Z",
                                "outcomes": [
                                    {"name": "Home FC", "price": 2.1},
                                    {"name": "Draw", "price": 3.4},
                                    {"name": "Away FC", "price": 3.8},
                                ],
                            }
                        ],
                    },
                    {
                        "key": "betfred_uk",
                        "title": "Betfred",
                        "markets": [
                            {
                                "key": "h2h",
                                "outcomes": [
                                    {"name": "Home FC", "price": 2.2},
                                    {"name": "Draw", "price": 3.5},
                                    {"name": "Away FC", "price": 3.9},
                                ],
                            }
                        ],
                    },
                    {
                        "key": "williamhill",
                        "title": "William Hill",
                        "markets": [
                            {
                                "key": "h2h",
                                "outcomes": [
                                    {"name": "Home FC", "price": 2.3},
                                    {"name": "Draw", "price": 3.6},
                                    {"name": "Away FC", "price": 4.0},
                                ],
                            }
                        ],
                    },
                    {
                        "key": "skybet",
                        "title": "Sky Bet",
                        "markets": [
                            {
                                "key": "h2h",
                                "outcomes": [
                                    {"name": "Home FC", "price": 2.4},
                                    {"name": "Draw", "price": 3.7},
                                    {"name": "Away FC", "price": 4.1},
                                ],
                            }
                        ],
                    },
                    {
                        "key": "virginbet",
                        "title": "Virgin Bet",
                        "last_update": "2026-12-10T19:55:33Z",
                        "markets": [
                            {
                                "key": "h2h",
                                "last_update": "2026-12-10T19:55:33Z",
                                "outcomes": [
                                    {"name": "Home FC", "price": 2.5},
                                    {"name": "Draw", "price": 3.8},
                                    {"name": "Away FC", "price": 4.2},
                                ],
                            }
                        ],
                    },
                    {
                        "key": "betano_uk",
                        "title": "Betano",
                        "markets": [
                            {
                                "key": "h2h",
                                "outcomes": [
                                    {"name": "Home FC", "price": 2.2},
                                    {"name": "Draw", "price": 3.45},
                                    {"name": "Away FC", "price": 3.85},
                                ],
                            }
                        ],
                    },
                    {
                        "key": "ladbrokes_uk",
                        "title": "Ladbrokes",
                        "markets": [
                            {
                                "key": "h2h",
                                "outcomes": [
                                    {"name": "Home FC", "price": 2.22},
                                    {"name": "Draw", "price": 3.45},
                                    {"name": "Away FC", "price": 3.85},
                                ],
                            }
                        ],
                    },
                    {
                        "key": "boylesports",
                        "title": "BOYLE Sports",
                        "markets": [
                            {
                                "key": "h2h",
                                "outcomes": [
                                    {"name": "Home FC", "price": 2.25},
                                    {"name": "Draw", "price": 3.5},
                                    {"name": "Away FC", "price": 3.9},
                                ],
                            }
                        ],
                    },
                    {
                        "key": "paddypower",
                        "title": "Paddy Power",
                        "markets": [
                            {
                                "key": "h2h",
                                "outcomes": [
                                    {"name": "Home FC", "price": 2.18},
                                    {"name": "Draw", "price": 3.4},
                                    {"name": "Away FC", "price": 3.8},
                                ],
                            }
                        ],
                    },
                    {
                        "key": "betvictor",
                        "title": "BetVictor",
                        "markets": [
                            {
                                "key": "h2h",
                                "outcomes": [
                                    {"name": "Home FC", "price": 2.28},
                                    {"name": "Draw", "price": 3.5},
                                    {"name": "Away FC", "price": 3.9},
                                ],
                            }
                        ],
                    },
                    {
                        "key": "livescorebet",
                        "title": "LiveScore Bet",
                        "markets": [
                            {
                                "key": "h2h",
                                "outcomes": [
                                    {"name": "Home FC", "price": 2.26},
                                    {"name": "Draw", "price": 3.45},
                                    {"name": "Away FC", "price": 3.85},
                                ],
                            }
                        ],
                    },
                ],
            }
        ]

        additional_bookmakers = [
            ("sport888", "888sport"),
            ("betfair_ex_uk", "Betfair Exchange"),
            ("betfair_sb_uk", "Betfair Sportsbook"),
            ("betway", "Betway"),
            ("casumo", "Casumo"),
            ("coral", "Coral"),
            ("grosvenor", "Grosvenor"),
            ("leovegas", "LeoVegas"),
            ("matchbook", "Matchbook"),
            ("unibet_uk", "Unibet"),
        ]
        for index, (key, title) in enumerate(additional_bookmakers):
            payload[0]["bookmakers"].append(
                {
                    "key": key,
                    "title": title,
                    "markets": [
                        {
                            "key": "h2h",
                            "outcomes": [
                                {"name": "Home FC", "price": 2.1 + index / 100},
                                {"name": "Draw", "price": 3.4},
                                {"name": "Away FC", "price": 3.8},
                            ],
                        }
                    ],
                }
            )

        opportunities = extract_opportunities(payload, stake=10)

        self.assertEqual(len(opportunities), 60)
        self.assertEqual(
            {opportunity["bookmaker_key"] for opportunity in opportunities},
            {
                "betfred_uk",
                "williamhill",
                "skybet",
                "virginbet",
                "betano_uk",
                "ladbrokes_uk",
                "boylesports",
                "paddypower",
                "betvictor",
                "livescorebet",
                "sport888",
                "betfair_ex_uk",
                "betfair_sb_uk",
                "betway",
                "casumo",
                "coral",
                "grosvenor",
                "leovegas",
                "matchbook",
                "unibet_uk",
            },
        )
        self.assertEqual(opportunities[0]["bookmaker"], "Virgin Bet")
        self.assertEqual(opportunities[0]["outcome"], "Home FC")
        self.assertEqual(opportunities[0]["lay_odds"], 2.1)
        self.assertEqual(opportunities[0]["bookmaker_updated_at"], "2026-12-10T19:55:33Z")
        self.assertLess(opportunities[0]["free_bet_lay_stake"], opportunities[0]["lay_stake"])
        self.assertLess(opportunities[0]["free_bet_lay_liability"], opportunities[0]["lay_liability"])
        self.assertEqual(opportunities[0]["free_bet_retention_percent"], 71.4)

    def test_matches_outright_prices_and_uses_event_title_when_teams_are_absent(self):
        payload = [
            {
                "id": "outright-1",
                "sport_key": "golf_masters_winner",
                "sport_title": "Masters Tournament Winner",
                "commence_time": "2026-04-09T12:00:00Z",
                "bookmakers": [
                    {
                        "key": "smarkets",
                        "markets": [
                            {
                                "key": "outrights_lay",
                                "outcomes": [{"name": "Player One", "price": 8.0}],
                            }
                        ],
                    },
                    {
                        "key": "betfred_uk",
                        "markets": [
                            {
                                "key": "outrights",
                                "last_update": "2026-04-08T12:00:00Z",
                                "outcomes": [{"name": "Player One", "price": 7.5}],
                            }
                        ],
                    },
                ],
            }
        ]

        opportunities = extract_opportunities(payload, stake=10)

        self.assertEqual(len(opportunities), 1)
        self.assertEqual(opportunities[0]["market_key"], "outrights")
        self.assertEqual(opportunities[0]["event_title"], "Masters Tournament Winner")
        self.assertEqual(opportunities[0]["home_team"], "")
        self.assertEqual(opportunities[0]["outcome"], "Player One")

    def test_matches_three_way_market_to_its_matching_lay_market(self):
        payload = [
            {
                "id": "three-way-1",
                "home_team": "Home FC",
                "away_team": "Away FC",
                "bookmakers": [
                    {
                        "key": "smarkets",
                        "markets": [
                            {
                                "key": "h2h_3_way_lay",
                                "outcomes": [{"name": "Home FC", "price": 2.2}],
                            }
                        ],
                    },
                    {
                        "key": "betfred_uk",
                        "markets": [
                            {
                                "key": "h2h_3_way",
                                "outcomes": [{"name": "Home FC", "price": 2.1}],
                            }
                        ],
                    },
                ],
            }
        ]

        opportunities = extract_opportunities(payload, stake=10)

        self.assertEqual(len(opportunities), 1)
        self.assertEqual(opportunities[0]["market_key"], "h2h_3_way")
        self.assertEqual(opportunities[0]["lay_odds"], 2.2)

    def test_missing_lay_market_does_not_create_false_opportunities(self):
        payload = [{"bookmakers": [{"key": "smarkets", "markets": []}]}]

        self.assertEqual(extract_opportunities(payload), [])


if __name__ == "__main__":
    unittest.main()