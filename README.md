# Matchday Matched Betting Finder

A local FastAPI app that compares odds across sports listed by The Odds API with UK bookmaker prices and Smarkets lay odds. It ranks qualifying positions and calculates qualifying-bet and free-bet hedges. It does not place bets.

## Run locally

1. Create a The Odds API key at https://the-odds-api.com/.
2. Create and activate a virtual environment if you do not already have one:

   ```sh
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Install dependencies:

   ```sh
   pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and set `THE_ODDS_API_KEY`. Optionally set `THE_ODDS_API_KEY_2` as a fallback key.
5. Start the server:

   ```sh
   uvicorn app.main:app --reload
   ```

6. Open http://127.0.0.1:8000.

Provider keys stay on the server and are read from `.env`; do not commit `.env` or paste keys into the UI. The app uses the primary key first and tries the optional second key if the current key returns a rate-limit or quota (`429`) response. Keys on the same Odds API account may share a quota.

## Current scope

- The sport selector is limited to Football (the provider's Soccer group), Tennis, Darts, and Horse Racing, when those categories have provider feeds. Football is further limited to Premier League, EFL Championship, EFL League One, EFL League Two, Scottish Premiership, UEFA Champions League, UEFA Europa League, Spanish La Liga, and Italian Serie A. It loads active and inactive competitions and includes an “All active sports” choice. Selecting it makes a separate odds request for each active competition (with rate-limited concurrency), so a refresh can use substantial API quota. The app combines successful results and stops queuing requests after a quota or rate-limit response, reporting any competitions it could not query. It requests match-result (`h2h`) odds for regular sports and outright (`outrights`) odds for sports marked as outright events by the provider.
- Odds are requested from the UK region. Bookmaker coverage and supported markets vary by sport; only positions with a matching Smarkets lay market and outcome are shown. Outright and match markets use their corresponding lay-market keys.
- The calculator supports qualifying bets and free bets; free-bet calculations treat the free-bet stake as non-cash.
- The opportunity list can be filtered by bookmaker, SNR retention percentage, bookmaker back odds, and lay liability. Numeric thresholds support over/under comparisons and are ignored when left blank; liability follows the selected qualifying-bet or free-bet mode.
- GBP is used throughout. Smarkets commission defaults to 0% as requested and is editable per calculation. Stake is editable per opportunity.

## Calculation notes

Lay stakes are rounded to the nearest penny, with a £0.05 minimum. Qualifying-bet hedges include exchange commission on lay winnings. The free-bet estimate assumes stake-not-returned terms. SNR retention is the estimated guaranteed free-bet return as a percentage of the free-bet stake. Promotion rules, market liquidity, price movement, rejected bets, limits, and account-specific terms can change the result; verify all details with each operator before betting. Provider prices may be delayed or unavailable and are not guaranteed to be executable.

## Tests

```sh
python -m unittest discover -s tests -v
```