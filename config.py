"""Global configuration for the Vanguard3 paper-trading simulator.

Every tunable number lives here so that experiments never require edits to
the engine or the agents. All monetary values are in the base currency (CHF)
unless the name says otherwise.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent
CACHE_DIR = PROJECT_ROOT / "data" / "cache"
RESULTS_DIR = PROJECT_ROOT / "results"
DASHBOARD_DATA_DIR = PROJECT_ROOT / "docs" / "data"
PAPER_STATE_FILE = PROJECT_ROOT / "state" / "paper_state.json"

# ---------------------------------------------------------------------------
# Account
# ---------------------------------------------------------------------------
BASE_CURRENCY = "CHF"
INITIAL_CAPITAL_CHF = 100_000.0

# ---------------------------------------------------------------------------
# Execution / cost model (modelled on Interactive Brokers, fixed pricing)
# ---------------------------------------------------------------------------
COMMISSION_PER_TRADE_CHF = 2.0   # flat fee charged on every fill
SLIPPAGE_BPS = 5.0               # adverse price move per fill (1 bp = 0.01 %)
FX_CONVERSION_BPS = 2.0          # spread paid when converting CHF <-> foreign
CASH_BUFFER_PCT = 0.005          # cash kept back when sizing to absorb gaps
MIN_ORDER_CHF = 500.0            # smaller buys are skipped: the fee would eat them,
                                 # and a 1-share order often cannot be paid at the open
# Dividends are paid into cash on the day the share goes ex-dividend, minus
# the tax the share's home country keeps and a Swiss investor cannot get
# back: 15% for US and euro-area shares (after the tax treaty); Swiss
# dividends count in full, as the 35% Swiss tax comes back with the tax
# return. (Paper trading only: the backtests' prices include dividends.)
DIVIDEND_TAX = {"USD": 0.15, "EUR": 0.15, "CHF": 0.0}

# ---------------------------------------------------------------------------
# Watchlist: ticker (Yahoo Finance symbol) -> trading currency.
# About 100 large, heavily traded markets, all tradable at Interactive
# Brokers. The currency decides which FX rate converts prices into CHF;
# Swiss shares trade in CHF and need no conversion.
# ---------------------------------------------------------------------------
_US_STOCKS = [
    # Technology and communication
    "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "AVGO", "TSLA", "ORCL",
    "ADBE", "CRM", "AMD", "CSCO", "INTC", "QCOM", "TXN", "IBM", "NFLX", "DIS",
    # Finance
    "BRK-B", "JPM", "V", "MA", "BAC", "GS",
    # Health care
    "UNH", "LLY", "JNJ", "ABBV", "MRK", "PFE", "TMO", "ABT",
    # Consumer
    "PG", "KO", "PEP", "WMT", "COST", "HD", "MCD", "NKE",
    # Energy, industry, telecoms
    "XOM", "CVX", "CAT", "GE", "HON", "BA", "LIN", "T", "VZ",
]
_SWISS_STOCKS = [   # the SMI and other large SIX shares, traded in CHF
    "NESN.SW", "NOVN.SW", "UBSG.SW", "ZURN.SW", "ABBN.SW",
    "CFR.SW", "LONN.SW", "SIKA.SW", "GIVN.SW", "ALC.SW", "HOLN.SW",
    "SREN.SW", "PGHN.SW", "SCMN.SW", "SLHN.SW", "GEBN.SW", "LOGN.SW",
    "KNIN.SW", "SOON.SW",
]
_EURO_STOCKS = [    # large euro-area shares, traded in EUR
    "ASML.AS", "SAP.DE", "MC.PA", "SIE.DE", "TTE.PA", "SAN.PA", "ALV.DE",
    "OR.PA", "AIR.PA", "SU.PA", "DTE.DE", "BNP.PA",
]
_FUNDS = [          # US-listed ETFs: indices, countries, sectors, bonds, raw materials
    "SPY", "QQQ", "IWM", "DIA",
    "EWL", "VGK", "EWJ", "EEM", "FXI", "INDA", "EWZ",
    "XLK", "XLF", "XLV", "XLE", "XLI", "XLU", "VNQ",
    "TLT", "IEF", "LQD", "HYG",
    "GLD", "SLV", "DBC", "USO",
]
WATCHLIST = {
    **{t: "USD" for t in _US_STOCKS},
    **{t: "CHF" for t in _SWISS_STOCKS},
    **{t: "EUR" for t in _EURO_STOCKS},
    **{t: "USD" for t in _FUNDS},
}

# Yahoo Finance symbol giving the price of 1 unit of the currency in CHF.
FX_TICKERS = {
    "USD": "USDCHF=X",
    "EUR": "EURCHF=X",
    "GBP": "GBPCHF=X",
    "JPY": "JPYCHF=X",
}

# Ticker used for the passive buy-and-hold benchmark on the scoreboard.
BENCHMARK_TICKER = "SPY"

# Competitors, by registry key (see models/__init__.py). The two yardsticks
# (SPY, and an equal share of every watched market) run as normal agents so
# they pay the same costs as everyone else.
AGENT_LINEUP = ["trend", "reversion", "volatility", "benchmark",
                "equal_weight"]

# ---------------------------------------------------------------------------
# Simulation window
# ---------------------------------------------------------------------------
DATA_INTERVAL = "1d"             # end-of-day bars only
BACKTEST_DAYS = 365              # calendar days traded in the backtest
WARMUP_DAYS = 400                # history so 200-day indicators are ready
TRADING_DAYS_PER_YEAR = 252
RISK_FREE_RATE = 0.005           # annual CHF risk-free rate used for Sharpe

# "yfinance", "synthetic", or "auto" (yfinance, falling back to synthetic).
DATA_SOURCE = "auto"
SYNTHETIC_SEED = 42

# ---------------------------------------------------------------------------
# Live paper trading (daily_run.py)
# ---------------------------------------------------------------------------
PAPER_START_DATE = "2026-10-07"  # first session the paper accounts trade
# Minutes after the 16:00 New York close before a day's bar is final.
CLOSE_SETTLE_MINUTES = 30

# ---------------------------------------------------------------------------
# Agent parameters
# ---------------------------------------------------------------------------
TREND_PARAMS = {
    "ema_fast": 20,
    "ema_slow": 50,
    "adx_period": 14,
    "adx_threshold": 25.0,
    "position_pct": 0.10,        # target weight of equity per position
    # Safety rules, off (0) unless the monthly review switches them on:
    "market_filter": 0,          # no new buys while SPY is under its N-day average
    "stop_loss_pct": 0.0,        # sell a holding down this much since the buy
    "max_corr": 0.0,             # skip buys moving in step with a holding
}

REVERSION_PARAMS = {
    "rsi_period": 14,
    "rsi_entry": 40.0,           # walk-forward: 30 almost never triggered
    "bb_period": 20,
    "bb_std": 2.0,
    "quality_sma": 0,            # 0 = off; 200 = only buy above long trend
    "max_holding_days": 20,      # time stop if the snap-back never comes
    "position_pct": 0.10,
    # Safety rules, off (0) unless the monthly review switches them on:
    "market_filter": 0,          # no new buys while SPY is under its N-day average
    "stop_loss_pct": 0.0,        # sell a holding down this much since the buy
    "max_corr": 0.0,             # skip buys moving in step with a holding
}

VOLATILITY_PARAMS = {
    "donchian_entry": 55,        # walk-forward: 20/10 churned on noise
    "donchian_exit": 20,
    "atr_period": 14,
    "atr_stop_mult": 3.5,        # trailing stop distance in ATRs
    "risk_per_trade_pct": 0.01,  # equity lost if the initial stop is hit
    "max_position_pct": 0.15,
    # Safety rules, off (0) unless the monthly review switches them on:
    "market_filter": 0,          # no new buys while SPY is under its N-day average
    "stop_loss_pct": 0.0,        # sell a holding down this much since the buy
    "max_corr": 0.0,             # skip buys moving in step with a holding
}

LEARNER_PARAMS = {
    "lr": 0.01,                  # learning rate of each daily update
    "gamma": 0.9,                # how much tomorrow's value counts today
    "epsilon": 0.05,             # share of random decisions, to keep learning
    "explore_on_paper": True,    # random decisions are learned from, not traded
    "min_hold": 10,              # keep each holding at least this many sessions
    "trade_cost": 0.1,           # reward penalty (in %) per change of position
    "pretrain_years": 3,         # practice on this much history before day one
    "pretrain_epochs": 3,
    "position_pct": 0.10,
    "max_positions": 8,
    "seed": 7,
    "live_from": "2026-10-13",   # learns in shadow mode until this session
}

# The AI Learner with Claude Opus as a reviewer: the same learning model
# proposes trades, and once per evening Opus reads a short brief on its best
# picks (prices, the model's scores, a few headlines) and approves or turns
# down each one. Only approved trades are placed. About 0.05 USD an evening.
LEARNER_OPUS_PARAMS = {
    **LEARNER_PARAMS,
    "model": "claude-opus-5-5",
    "effort": "medium",          # how hard Opus thinks (low/medium/high)
    "max_review": 12,            # at most this many buy picks shown to Opus
    "headlines": 3,              # recent headlines per pick (free, Google News)
    "usd_per_m_input": 4.0,      # rough cost estimate only; check your bill
    "usd_per_m_output": 20.0,
}

MANAGER_PARAMS = {
    "min_history": 35,           # days of results before it starts choosing (from Dec 2026)
    "lookback": 63,              # judges agents on about the last 3 months
    "top_n": 3,                  # how many agents it backs
    "band": 0.02,                # only trades a market this far off target
}

# Buy & Hold All Markets (models/equal_weight_agent.py): an equal share of
# every watched market, bought once. It sends about 106 buys at once, all
# paid at the next open: if the markets open higher than they closed, the
# last ones would run out of cash. Over the last 4 years the whole basket
# opened more than 1.2% higher on about 1 day in 40, and more than 2% higher
# on about 1 in 170, so it keeps this much cash back on top of the usual
# buffer (about 2% of the account ends up in cash, with the rounding).
EQUAL_WEIGHT_PARAMS = {
    "cushion": 0.01,
}

MONKEY_PARAMS = {
    "position_pct": 0.10,        # same slot size as the Trend Follower
    "max_positions": 10,
    "avg_hold_days": 20,         # each evening a holding has a 1 in 20 sell chance
    "seed": 11,
}

NEWS_PARAMS = {
    "model": "claude-sonnet-5-5",  # Anthropic model that reads the news
    "max_weight": 0.15,          # largest share of the account per market
    "max_total": 0.90,           # at most this much invested, rest cash
    "min_weight": 0.02,          # smaller targets are treated as "no"
    # Rough cost estimate only (USD per million tokens); check your bill.
    "usd_per_m_input": 3.0,
    "usd_per_m_output": 15.0,
}

# The same News Analyst on a stronger (and pricier) model, racing the first
# one to show whether a smarter model trades better. About 0.13 USD a look.
NEWS_OPUS_PARAMS = {
    **NEWS_PARAMS,
    "model": "claude-opus-5-5",
    "usd_per_m_input": 4.0,
    "usd_per_m_output": 20.0,
}

# The Day Trader (models/day_trader_agent.py, day_trader.py): buys US shares
# that break out of their first half hour's range and sells them the same
# day, by a stop, a target or 10 minutes before the close. It looks at live
# prices (Finnhub, real time) every few minutes while New York is open.
# Pure rules: no Claude calls, so it costs nothing to run.
DAY_TRADER_PARAMS = {
    "check_minutes": 5,          # looks at the prices this often
    "range_minutes": 30,         # the opening range: the first half hour
    "last_entry": "15:00",       # New York time: no new buys after this
    "flat_minutes": 10,          # sells everything this long before the close
    "min_range": 0.004,          # opening range at least 0.4% of the price...
    "max_range": 0.03,           # ...and at most 3% (the stop would be too far)
    "max_chase": 0.5,            # buys only up to half a range above its top
    "risk_pct": 0.005,           # a stop-out costs about 0.5% of the account
    "max_position_pct": 0.20,    # at most 20% of the account per share
    "max_positions": 4,          # open at once
    "max_entries": 6,            # new buys per day
    "target_r": 2.0,             # takes profit at twice the risk
    "day_loss_limit": 0.01,      # no new buys once the day has lost 1%
    "stale_minutes": 10,         # a price older than this is not used
}
# The markets it trades: the US shares on the watchlist (real-time prices
# are free only for US markets). SPY tells it which way the market goes.
DAY_TRADER_MARKETS = list(_US_STOCKS)
# One file per trading day with every check and fill (written live).
DAY_TRADER_DIR = PROJECT_ROOT / "state" / "day_trader"

# ---------------------------------------------------------------------------
# Skill or luck study (luck_study.py)
# ---------------------------------------------------------------------------
LUCK_PARAMS = {
    "monkeys": 300,              # random-pick accounts, each with its own dice
    "years": 5,                  # past prices replayed
    "starts": 5,                 # each replay starts on this many days...
    "start_gap": 5,              # ...this many sessions apart (the middle counts)
    "edge": 0.10,                # lead a year worth spotting (10% is a lot)
    "alpha": 0.05,               # accepted chance of calling luck skill
    "power": 0.80,               # chance of spotting a real edge of that size
    "block_days": 20,            # the bootstrap keeps runs of days together
    "resamples": 2000,           # bootstrap repeats
    "min_days": 20,              # fewer live sessions: always "can't tell yet"
    "seed": 2026,
    # The fixed settings (and the AI Learner's rules) were picked by looking
    # at prices from this day on, so their past is judged on the years before.
    "tuned_since": "2018-10-08",
}

# ---------------------------------------------------------------------------
# Interactive Brokers paper account (ibkr_bridge.py, runs on your computer)
# ---------------------------------------------------------------------------
IBKR_PARAMS = {
    "agent": "manager",          # dashboard id of the agent to copy
    "host": "127.0.0.1",         # TWS on this computer
    "port": 7497,                # TWS paper trading (IB Gateway paper: 4002)
    "client_id": 31,             # keep fixed so a later run can cancel its orders
    "min_trade_pct": 0.005,      # skip changes smaller than this share of the account
    "order_ref": "Vanguard3",    # label on every order the bridge sends
    "answer_seconds": 60,        # give up when TWS / IB Gateway stays silent
    "max_minutes": 10,           # and on any run that takes longer than this
    "max_invested": 1.05,        # send nothing if the targets add up to more
    "change_currency": True,     # change francs into dollars/euros, don't borrow
    "us_limit_room": 0.05,       # US shares: limit orders 5% from the last close
    "results_url": ("https://raw.githubusercontent.com/mauritswessels/"
                    "Vanguard3/main/docs/data/paper.json"),
    "summary_days": 750,         # mornings the website summary keeps (ibkr_summary.py)
}

# The owner's own real-money mix (owner_mix.py), shown on the website as a
# watch-only line next to the race: the same number of shares of each
# holding, scaled to 100,000 CHF at the close the race started from, held
# without trading or costs. It is not an account: no agent, no orders, not
# in the rankings, and nothing reaches the IBKR copy. Yahoo ticker ->
# (shares held, trading currency, name on the website).
OWNER_MIX = {
    "name": "Owner's mix",
    "start": PAPER_START_DATE,
    "holdings": {
        "ASML.AS": (0.75, "EUR", "ASML"),
        "GOOGL": (3.0, "USD", "Alphabet (Google)"),
        "TSM": (0.9, "USD", "TSMC"),
        "IUSC.SW": (2.5, "CHF", "iShares S&P 500, CHF hedged"),
        "DFEU.AS": (65.0, "EUR", "iShares Europe Defence"),
    },
}

# Shares IBKR knows under another name than Yahoo's. Yahoo ticker -> IBKR
# symbol, on the exchange the ticker's ending names. IBKR calls Sanofi in
# Paris "SAN1"; its "SAN" in euros is Banco Santander in Madrid (checked on
# the paper account, 15 Dec 2026).
IBKR_SYMBOLS = {
    "SAN.PA": "SAN1",
}

# IBKR does not sell US-listed funds to Swiss and EU private investors (they
# have no KID, the key information sheet). The IBKR copy holds a European
# version of the same fund instead; the agents keep trading the US funds.
# Watchlist ticker -> (IBKR symbol, IBKR exchange, currency, Yahoo ticker
# for its price). All are the same index as the US fund, except where noted.
# Listings checked on justetf.com (20 Oct 2026).
IBKR_STAND_INS = {
    "SPY": ("CSPX", "LSEETF", "USD", "CSPX.L"),    # iShares Core S&P 500
    "QQQ": ("CNDX", "LSEETF", "USD", "CNDX.L"),    # iShares Nasdaq 100
    "IWM": ("R2US", "LSEETF", "USD", "R2US.L"),    # SPDR Russell 2000
    "DIA": ("CIND", "LSEETF", "USD", "CIND.L"),    # iShares Dow Jones
    "EWL": ("CHSPI", "EBS", "CHF", "CHSPI.SW"),    # iShares Core SPI: all Swiss shares
    "VGK": ("VEUD", "LSEETF", "USD", "VEUD.L"),    # Vanguard FTSE Developed Europe
    "EWJ": ("IJPU", "LSEETF", "USD", "IJPU.L"),    # iShares MSCI Japan
    "EEM": ("IDEM", "LSEETF", "USD", "IDEM.L"),    # iShares MSCI EM
    "FXI": ("IDFX", "LSEETF", "USD", "IDFX.L"),    # iShares China Large Cap
    "INDA": ("NDIA", "LSEETF", "USD", "NDIA.L"),   # iShares MSCI India
    "EWZ": ("IDBZ", "LSEETF", "USD", "IDBZ.L"),    # iShares MSCI Brazil
    "XLK": ("SXLK", "LSEETF", "USD", "SXLK.L"),    # SPDR S&P US sector funds
    "XLF": ("SXLF", "LSEETF", "USD", "SXLF.L"),
    "XLV": ("SXLV", "LSEETF", "USD", "SXLV.L"),
    "XLE": ("SXLE", "LSEETF", "USD", "SXLE.L"),
    "XLI": ("SXLI", "LSEETF", "USD", "SXLI.L"),
    "XLU": ("SXLU", "LSEETF", "USD", "SXLU.L"),
    "VNQ": ("IDUP", "LSEETF", "USD", "IDUP.L"),    # iShares US Property Yield: US REITs
    "TLT": ("IDTL", "LSEETF", "USD", "IDTL.L"),    # iShares $ Treasury 20+yr
    "IEF": ("IDTM", "LSEETF", "USD", "IDTM.L"),    # iShares $ Treasury 7-10yr
    "LQD": ("LQDE", "LSEETF", "USD", "LQDE.L"),    # iShares $ Corp Bond
    "HYG": ("IHYU", "LSEETF", "USD", "IHYU.L"),    # iShares $ High Yield Corp Bond
    "GLD": ("IGLN", "LSEETF", "USD", "IGLN.L"),    # iShares Physical Gold
    "SLV": ("ISLN", "LSEETF", "USD", "ISLN.L"),    # iShares Physical Silver
    "DBC": ("ICOM", "LSEETF", "USD", "ICOM.L"),    # iShares Bloomberg Commodity: a similar basket
    "USO": ("CRUD", "LSEETF", "USD", "CRUD.L"),    # WisdomTree WTI Crude Oil
}
