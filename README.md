# Matchday Matched Betting Finder

A local FastAPI app that compares Premier League match-result odds from UK bookmakers supported by The Odds API with Smarkets lay odds. It ranks qualifying positions and calculates qualifying-bet and free-bet hedges. It does not place bets.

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

4. Copy `.env.example` to `.env` and set `THE_ODDS_API_KEY` to your key.
5. Start the server:

   ```sh
   uvicorn app.main:app --reload
   ```

6. Open http://127.0.0.1:8000.

The provider key stays on the server and is read from `.env`; do not commit `.env` or paste the key into the UI.

## Current scope

- The Odds API v4: Premier League (`soccer_epl`), match-result market (`h2h`), and decimal odds from 888sport, Betano, Betfair Exchange, Betfair Sportsbook, Betfred, BetVictor, Betway, BOYLE Sports, Casumo, Coral, Grosvenor, Ladbrokes, LeoVegas, LiveScore Bet, Matchbook, Paddy Power, Sky Bet, Unibet, Virgin Bet, William Hill, and Smarkets.
- Smarkets lay odds are matched by outcome from the provider's `h2h_lay` market. Positions without a matching lay price are omitted.
- The calculator supports qualifying bets and free bets; free-bet calculations treat the free-bet stake as non-cash.
- GBP is used throughout. Smarkets commission defaults to 0% as requested and is editable per calculation. Stake is editable per opportunity.

## Calculation notes

Lay stakes are rounded to the nearest penny, with a £0.05 minimum. Qualifying-bet hedges include exchange commission on lay winnings. The free-bet estimate assumes stake-not-returned terms. SNR retention is the estimated guaranteed free-bet return as a percentage of the free-bet stake. Promotion rules, market liquidity, price movement, rejected bets, limits, and account-specific terms can change the result; verify all details with each operator before betting. Provider prices may be delayed or unavailable and are not guaranteed to be executable.

## Tests

```sh
python -m unittest discover -s tests -v
```