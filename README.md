# Vanguard3

End-of-day, multi-agent paper-trading simulator. Three rule-based agents
(pure pandas/NumPy, no LLM calls) each trade their own 100,000 CHF account
against the same watchlist of 108 large markets (US, Swiss and euro-area shares plus index, sector, bond and commodity funds), all tradable at Interactive Brokers; a scoreboard ranks them against two buy-and-hold yardsticks: SPY, and an equal share of every watched market.

On macOS the command is `python3` (there is no `python`). Install the
packages once into a virtual environment, then run through it. Use Python
3.12, as GitHub and the cloud server do (if `python3 --version` shows a
newer one, install 3.12 and make the environment with `python3.12`):

```bash
cd vanguard3
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements.txt

.venv/bin/python main.py                      # 1-year backtest (auto data)
.venv/bin/python main.py --source synthetic --seed 7 --days 730
.venv/bin/python -m unittest discover -s tests -t .
.venv/bin/python walk_forward.py              # tune on the past, test blind
.venv/bin/python main.py --days 1825 --dashboard   # refresh dashboard backtest
.venv/bin/python luck_study.py                # skill or luck: everyone against 300 monkeys
.venv/bin/python day_trader.py --replay 30    # the Day Trader's rules on the last 30 days
```

### Pinned packages

`requirements.txt` (the simulation) and `requirements-ibkr.txt` (the IBKR
bridge and its Telegram chart) pin the exact version of every package,
down to a fingerprint (hash) of each file. Every run on GitHub, on the
cloud server and on your Mac installs exactly the files the tests passed
with, and pip stops if a file does not match its fingerprint. A new
release on PyPI, broken or tampered with, cannot reach a run by itself.
The packages the code asks for, with the oldest versions it works with,
are listed in `requirements.in` and `requirements-ibkr.in`.

Once a month Dependabot (`.github/dependabot.yml`) opens one pull request
with newer versions. The tests run on it, and nothing changes until you
merge it; the IBKR bridge runs on `main` the next morning, so merge with
care. To update by hand (with Python 3.12):

```bash
.venv/bin/pip install pip-tools
.venv/bin/pip-compile --upgrade --generate-hashes --allow-unsafe --strip-extras requirements.in
.venv/bin/pip-compile --upgrade --generate-hashes --allow-unsafe --strip-extras requirements-ibkr.in
.venv/bin/pip-compile --upgrade --generate-hashes --allow-unsafe --strip-extras requirements-check.in
.venv/bin/python -m pip install --require-hashes -r requirements.txt -r requirements-ibkr.txt
.venv/bin/python -m unittest discover -s tests -t .
```

Never edit the `.txt` files by hand. Packages both of the first two need
(such as numpy) must have the same version in both; a test checks that.
`requirements-check.txt` holds the flaw scan's own tools (see "The flaw
scan"), which are installed apart and never next to the others.

## Live paper trading and dashboard

`daily_run.py` advances every agent by the sessions completed since its last
run and saves everything (cash, positions, pending orders, trailing stops) to
`state/paper_state.json`. The GitHub Actions workflow in
`.github/workflows/daily.yml` runs it every weekday evening between the New
York close and midnight in Zurich, commits the new state, and refreshes
`docs/data/` (the 5-year backtest only on Fridays, New York time, or when
you start the run by hand: it is 4 MB and barely moves in a day). After midnight in Zurich Yahoo leaves out the European
markets' newest day for a few hours (until about 03:30). GitHub sometimes
starts the run hours late (3 to 7 hours in November 2026), so a run that
starts after midnight downloads again every 10 minutes until those prices
are there, at most until 04:30 Swiss time, and books the day then; after
that it leaves the day to the next evening. In that gap Yahoo can even
leave out a day for every market; when the download ends before the day
the accounts are already at, the run stops quietly and changes nothing. To have the runs start on
time, the IBKR server can start them itself (see "Starting the GitHub runs
on time" below).
GitHub Pages serves the platform in `docs/` (built from `web/`, see below)
at https://vanguard3.xyz/, so nothing needs to run on your own computer. The
domain is set by `docs/CNAME`; the old github.io address forwards to it.

Live, each strategy runs twice: a **learning** agent that reviews its own
settings on the first trading day of every month (`learning.py`: it replays
the last 3 years with every allowed setting and switches only when another
one is clearly better), and a **fixed twin** that never changes. Comparing
the two on the dashboard shows whether learning pays off.

An eighth account, the **AI Learner** (`models/learner_agent.py`), learns
every day instead of every month. It is the Python version of the lab's
reinforcement-learning agent: a linear score for SELL / HOLD / BUY built from
10 price features, updated after every close with what its last decisions
earned. It practises on the 3 years before its first day, then runs in
practice mode (deciding and learning, but placing no orders) until
`LEARNER_PARAMS["live_from"]` in `config.py`. Accounts added to the lineup
after launch join automatically on the next daily run.

Two trading rules stop it from churning. Its random tries (5% of decisions,
there so it keeps learning) are learned on paper and never traded, and it
keeps every holding at least 10 sessions (`explore_on_paper` and `min_hold`
in `LEARNER_PARAMS`). A sell it wants sooner counts as a hold, so the model
learns from what the account really did. Without these rules it bought and
sold the next day almost every time: replayed over the last 5 years it made
8,108 fills, paid about 49,500 CHF in costs and lost 64.5%. With them the
same replay makes 678 fills, pays about 6,300 CHF and gains 27%. Over 10
random seeds the median is +31% and every seed gains. That is still behind
buy-and-hold SPY (+63%) and the typical random-pick monkey (+44%).

A buy the model wants but the account does not make is learned as a hold
too. The model wants to buy about 19 markets an evening and the cap of 8
holdings leaves almost all of them out (an order that is too small or does
not fit the cash counts the same way). It used to learn each one as bought,
so the next evening started from a holding the account did not have.
Replayed over the last 5 years on 100 seeds (the 10 above were a lucky
draw), learning them as holds raised the median return from +15% to +28%,
and 91 seeds gained instead of 79. It did better on 67 seeds. The model
stays keener to buy, so it keeps the book fuller and trades more: 1,126
fills instead of 828, and about 10,400 CHF in costs instead of 7,300. It
also falls further in a bad year. In 2022 the median seed lost 13% instead
of 7% (worse on 78 seeds), and the typical worst drop from a peak went from
19% to 23%. Most of the gain came in the 2023 rebound.

Its twin, the **Opus Learner** (`models/opus_learner_agent.py`), runs the
same learning model but lets Claude Opus check its picks: once per evening it
reads the model's proposed sells and its best proposed buys, with recent
price moves and a few headlines each, and approves or turns down every one.
Only approved trades are placed, so the race against the AI Learner shows
whether an AI reviewer improves a simple learning model. One Opus call per
evening at most, about 0.05 USD (`LEARNER_OPUS_PARAMS` in `config.py`), and
none when nothing could be placed: a full account (8 holdings) that sells
nothing shows Opus no buys, because none of them could be bought. Like
the News Analyst it needs the `ANTHROPIC_API_KEY` secret and only trades on
the newest session.

The model learns from what the account did. A pick Opus turns down or leaves
out is learned as a hold, and so is every pick on an evening without a
review (catching up, no key, a failed call). It used to learn each pick as
if it had been placed. Opus cannot be replayed honestly, so this was
checked over the last 5 years with a stand-in reviewer that approves picks
at random, on 40 seeds. With half the picks approved the median return went
from +16% to +30%; with a quarter, from +22% to +36%; with one in ten, from
+32% to +52%. It trades a little more (724 fills instead of 631 at one in
two) and wins on about two seeds in three. This says nothing about whether
Opus itself chooses well.

An approved buy the cap of 8 holdings leaves out is learned as a hold too,
as in the AI Learner. With the stand-in approving half the picks, that
raised the median further, from +30% to +53%, did better on 29 of 40
seeds, and every seed gained. With a quarter approved it made no clear
difference (better on 20 of 40 seeds), nor with one in ten (50 of 100):
few approved buys then run into the cap.

A ninth account, the **News Analyst** (`models/news_agent.py`, `news.py`),
reads free headlines (Google News RSS) on every market and on politics and
the economy, plus each stock's latest quarterly results (Yahoo Finance), and
asks Claude for target weights with a short stated reason per market. With
each target Claude also states the chance (0 to 1) that the market beats
SPY over the next 5 trading days; the report card later checks how well
those chances matched what happened (see
[Calibration](#calibration-do-the-stated-chances-mean-anything)). A missing
or odd chance is simply left out: it never stops a trade. It
needs an `ANTHROPIC_API_KEY` repository secret; without one it waits and
the dashboard says so. A reply Claude did not finish is not traded either:
cut off at its length limit, or declined by Claude's safety checks, the
agent keeps its targets and the dashboard says why ("Claude's reply was cut
off", "Claude declined: <category>"). It only decides for the newest session (news cannot
be replayed honestly) and cannot be backtested, because the model already
knows how past markets turned out. `python news.py` prints today's brief, and
the manual "News check" workflow does the same on GitHub.

Its twin, the **News Analyst (Opus)**, reads the same news (downloaded
once and handed to both) under the same rules and limits but asks Claude Opus, a stronger and pricier model
(`NEWS_OPUS_PARAMS` in `config.py`, about 0.13 USD a look against 0.07). The
race between the two shows whether a smarter model trades better.

It also checks once around midday (`midday_news.py`, workflow "Midday news
check", weekdays 14:37 UTC, while New York and Europe are both open; a
second start on the same day does nothing, so it never pays for two
Claude calls, and a start before 10:00 New York time, which GitHub's
timetable sometimes makes, waits for the next one). That run first fills last evening's orders at the morning's open (at the
morning's exchange rate too), reads the news
again with live prices and asks Claude whether anything changed. How a
change trades depends on how fresh its market's price is:

- **Real-time price** (US markets, from Finnhub when `FINNHUB_API_KEY` is
  set): it fills at once at that price.
- **Delayed price** (Yahoo, about 15 minutes old: all Swiss and European
  markets, and US ones when Finnhub has no quote): a real order cannot trade
  at a price from 15 minutes ago, so it becomes a **market-on-close** order.
  The evening run fills it at that day's official closing price, before it
  marks the day and before the agents decide. If the market has no session
  that day (a holiday), the order lapses with a reason; it never fills at an
  open or on a later day. The dashboard's activity marks such fills
  `at_close` ("at the close, ordered at midday").
- **Market closed now**: the change waits for the evening check.

Every fill pays the usual costs. Only the two news agents' accounts are
touched. Like everything else it is a simulation: no broker is contacted.

A second yardstick, the **Monkey** (`models/monkey_agent.py`), picks markets
at random under the same rules as the agents (10 positions of 10%, same
costs; each evening a holding has a 1 in 20 chance of being sold; a buy
still waiting for its market to open takes one of the 10 places). With a
dozen accounts racing, one will lead by luck alone; an agent shows skill only
if it keeps beating the Monkey over many weeks.

SPY alone is a narrow yardstick: the agents trade Swiss and euro-area
shares too, all in CHF, so part of any gap to SPY is just "the US against
Europe and Switzerland", not skill. A third yardstick, **Buy & Hold All
Markets** (`models/equal_weight_agent.py`), takes that part out: on its
first evening it splits the account into equal shares, one per watched
market (about 920 CHF each), buys them at the next open with the usual
costs, and never sells. Shares are whole, so each holding is as close to an
equal share as whole shares allow; a market whose single share costs more
than about twice an equal share (Givaudan) is left out. All its buys are
paid at one open, so it keeps an extra 1% of cash back (`cushion` in
`EQUAL_WEIGHT_PARAMS`): when the markets open higher than they closed, the
last orders are still paid in full. About 2% of the account stays in cash.
It is bought once,
not rebalanced every month: with a flat 2 CHF a fill, a monthly rebalance of
some 100 markets would cost about 2.5% a year and turn the yardstick into a
strategy of its own (selling winners, buying losers). It joined the live race
on the first evening run after it was added, so it started later than the
others; the same-days comparisons below take care of that.

The race chart also shows one line that is not an account: the **owner's
mix** (`owner_mix.py`, `OWNER_MIX` in `config.py`), the shares and funds
the owner holds with real money. It keeps the same number of shares of each
holding, valued in CHF at every close and scaled to 100,000 CHF at the close
the race started from (7 October 2026), so it shows how the mix moved and
never the real amounts. It does not trade, pays no costs, is not in the
rankings or the Team Manager, and its markets are not added to the agents'
watchlist. The evening run writes it to `docs/data/mix.json` after the
accounts (a failed download keeps the day before). To change the holdings,
edit `OWNER_MIX`: the whole line is worked out again from the start.

How many weeks? `luck_study.py` puts a number on it. It runs 300 monkeys,
each with its own dice, over the same days as each account: on five years
of past prices for every agent that can be replayed honestly, and live for
every paper account from the session it joined (waiting in cash after
that counts: it is a choice). The learning versions (re-tuned each year
as in the walk-forward study, so their settings are picked blind) are
replayed over the last five years. The three fixed
settings and the AI Learner's rules were picked by looking at prices from
8 October 2018 on (`tuned_since`), and judging them on those same years
would flatter them, so they are replayed over the five years before that,
against their own monkeys. If the prices do not reach back that far, they
are replayed over the last five years, marked as in-sample, and that result
never decides their verdict. Buy & Hold All Markets races along: in each
replay it starts with the monkeys, and live each join date gets its own
copy, started with cash on that day like the monkeys. For each account it
gives the share of monkeys it beat, its average lead a year over SPY and
over the equal mix of every market with a 95% range (its own days
reshuffled in runs of 20, a block bootstrap), and a verdict: **skill**
when the lead is too big for luck even allowing for the number of agents
racing (Holm's correction), **looks like luck** when the results rule out
an edge of 10% a year, and **can't tell yet** otherwise, with how many more
weeks of live results it would take to spot such an edge. A rule's
five-year result depends a lot on the day it starts (started a few days
apart, the Trend Follower ended anywhere between +22% and +59%), so each replayed
agent starts on 5 days a week apart and the middle one counts. Expect years
rather than weeks: day-to-day swings are large next to any edge, so even
10% a year over random picks takes well over ten years to show. The news
agents, the Opus Learner and the Team Manager are judged on their live
results only. The study runs every Saturday (workflow "Skill or luck",
about 45 minutes, with a 105-minute limit; a run that fails or runs out of
time adds to the "Vanguard3 needs attention" issue; settings in
`LUCK_PARAMS` in `config.py`), writes
`docs/data/skill.json` and is on the platform under Research > Skill or
luck?

`docs/data/skill.json` keeps a fixed shape, so pages can rely on it. Shares
and returns are fractions (0.1 = 10%), dates are `YYYY-MM-DD`, and a value
that does not apply is `null`. At the top: `generated_utc`, `as_of` (the
last session with results), `data_source`, `method` (the method in a few
plain sentences), `verdict_meanings` (each verdict explained), `settings`
(`LUCK_PARAMS`), `past` (`from`, `to`, `years`, `days`, `monkeys`,
`agents_tested`, `start_days`, and `monkey_returns`: every monkey's
return over those years, for a histogram), `past_before_tuning` (the same
for the five years before `tuned_since`, plus `tuned_since`; `null` when
the prices do not reach back that far), `live` (`from`, `to`, `monkeys`,
`agents_tested`; `null` before paper trading starts), and `accounts`, one
entry per account (racing accounts first, the three yardsticks last):

| Field | Meaning |
| --- | --- |
| `id`, `key`, `name` | As in `paper.json`: `trend-fixed`, `trend`, "Trend Follower (fixed)" |
| `fixed_twin`, `yardstick` | A fixed twin; Buy & Hold SPY, Buy & Hold All Markets or the Monkey (never judged) |
| `verdict` | "skill", "can't tell yet" or "looks like luck" against the monkeys: live once there are `min_days` live sessions, otherwise from the past prices (never from an in-sample past) |
| `verdict_from` | "live", "past prices", or `null` (no results yet, or a yardstick) |
| `summary` | A few plain sentences: one on the past prices, one on the live results |
| `past`, `live` | The two parts, with the same fields below (`null` when the account has none) |

Fields of `past` and `live`:

| Field | Meaning |
| --- | --- |
| `from`, `to`, `days` | Counted from this close (live: the session the account joined) to `to`; `days` sessions with a result |
| `return`, `spy_return`, `monkey_median_return` | Over those days: the account, buy-and-hold SPY, the middle monkey |
| `percentile_vs_monkeys` | Share of the monkeys it beat (0 to 1) |
| `verdict`, `verdict_vs_spy` | The verdict against the monkeys, and against SPY |
| `excess_vs_monkey`, `excess_vs_monkey_low`, `excess_vs_monkey_high` | Average lead a year over the typical monkey, with its 95% range |
| `excess_vs_spy`, `excess_vs_spy_low`, `excess_vs_spy_high` | The same over SPY |
| `p_vs_monkeys`, `p_vs_monkeys_adjusted`, `p_vs_spy`, `p_vs_spy_adjusted` | Chance of a result this good by luck alone, before and after allowing for the number of agents tested |
| `weeks_needed`, `weeks_needed_vs_spy` | Live only, while it can't tell yet: more weeks of results needed to spot an edge of `settings.edge` a year |
| `returns_by_start_day` | Past only, replayed agents: the return of each start-day copy, lowest first (the fields above describe the middle one) |
| `window` | "recent" (the last years, as in `past`), "before_tuning" (as in `past_before_tuning`) or "live" |
| `in_sample` | True when the settings were picked by looking at these same years: the result flatters the agent and does not count for its verdict |
| `equal_weight_return`, `verdict_vs_equal_weight` | Buy & Hold All Markets over the same days, and the verdict against it |
| `excess_vs_equal_weight`, `excess_vs_equal_weight_low`, `excess_vs_equal_weight_high` | Average lead a year over it, with its 95% range |
| `p_vs_equal_weight`, `p_vs_equal_weight_adjusted`, `weeks_needed_vs_equal_weight` | As for SPY above |

The **Team Manager** (`models/manager_agent.py`) picks agents, not
markets: it owns its share of what the agents it backs own. Until there are
35 days of results it backs every racing agent equally; after that, on the
first trading day of each month, it backs the 3 agents with the best return
over the last 3 months. Each agent counts only from the day it joined:
one that joined less than 35 days before is too new to judge and waits
for a later month.

The **Day Trader** (`models/day_trader_agent.py`, `day_trader.py`) is
the only account that trades during the day. Every other agent decides once,
after the close; it looks at live prices every 5 minutes while New York is
open and is back in cash before every close, so it never holds anything
overnight. It trades the 50 US shares on the watchlist (real-time prices
are free only for US markets) with the opening-range breakout, one of the
oldest day-trading rules (settings in `DAY_TRADER_PARAMS` in `config.py`):

* the first half hour (9:30 to 10:00 New York time) sets each share's
  opening range, its highest and lowest price;
* after that, a share whose price climbs above the top of its range is
  bought when it is up on yesterday's close, SPY is above today's opening
  price, the range is between 0.4% and 3% of the price, and the price has
  not already run more than half a range past the top (the strongest
  shares against SPY go first);
* each buy gets a stop in the middle of the range and a target twice as
  far above the buy as the stop is below it, and is sized so that the stop
  costs about 0.5% of the account (at most 20% of it);
* it sells at the stop, at the target, or 10 minutes before the close;
* at most 4 shares at once, 6 buys a day, each share once a day, no new
  buys after 15:00 New York time (an hour before an early close) or once
  the day has lost 1%.

Every fill pays the usual costs, so a round trip of 20,000 CHF costs about
32 CHF (two fees, slippage and the currency spread both ways): the race
shows whether its gains beat that. It uses no Claude calls and costs
nothing to run.

It runs on GitHub Actions (workflow "Day trader", weekdays): one job from
before the open to 12:45 New York time, a second one to the close (a job
may run at most 6 hours). Each part stops by itself shortly before its time
limit (`--max-minutes`), so a part GitHub starts hours early still saves
its record and hands over to the next one instead of being cut off. Each check reads real-time prices from Finnhub
(`FINNHUB_API_KEY`; a 5-minute check of 51 quotes stays under the free
plan's 60 a minute) and the dollar rate from Yahoo, and the run writes the
day's record, every check and fill, to `state/day_trader/<day>.json`.
That is all it commits, so it has its own queue and never makes the
evening or midday runs wait. The evening run books the record into the
account with the usual costs (`trade_day`, called by `Simulator.step`
before the day is marked). If the live run stopped early or never ran (a
failure, no Finnhub key, GitHub starting it late), the evening run replays
the missing part under the same rules on Yahoo's 5-minute prices, each
check seeing only the bars finished by then, and sells whatever is still
held at the official close. The website marks such days "replayed", and
the alert issue says why. The account joins the race on its first live
day; a replay alone never starts it. A live run that starts late (GitHub
sometimes starts it hours late) first catches up on the checks it missed
on Yahoo's 5-minute prices, exactly as the evening replay would, and then
trades the rest of the day live; the website marks those trades
"replayed". If it cannot load those prices, it trades nothing live and
leaves the whole day to the evening replay, so a day with skipped checks
never counts as live. If the run starts after the close, the evening run
replays the day. New York's early closes (13:00 on
the day after Thanksgiving, and on 24 December and 3 July from Monday to
Thursday) are built in. On a New York holiday when Europe trades
(Thanksgiving, 4 July) the evening run skips the Day Trader: there is no
day to book or replay.

To see how the rules would have done on past days (Yahoo keeps 5-minute
prices for 60 days), open the "Day trader" workflow on GitHub, click "Run
workflow" and enter a number of days (at most about 55): the run's page
shows each day's result next to SPY. On your Mac: `.venv/bin/python
day_trader.py --replay 30`. Either way it starts a fresh 100,000 CHF
account and saves nothing.

Three shared safety rules (`BaseAgent.guard`, off by default) can be
switched on by the monthly review of the learning agents, which tries every
mix of them on top of its best core settings; the fixed twins keep them off,
so the race shows whether they help:

* market weather: no new buys while SPY is under its 200-day average,
* stop loss: sell a holding that is down 12% since the buy,
* similar markets: skip a buy that moved almost in step (correlation above
  0.8 over 60 days) with something already owned.

Every fill of every account is also graded against SPY; see
[Report cards](#report-cards-every-trade-graded-against-spy) below.

Every Saturday morning `weekly_report.py` (workflow "Weekly report") hands
Claude the facts of the week (each account's return, trades and stated
reasons, holdings) and asks for a short report in plain words. It goes on
the dashboard ("The week in plain words", from `docs/data/weekly.json`) and
arrives by email as a closed GitHub issue. Claude only describes the facts;
it decides nothing.

Everything Claude reads and answers is kept word for word in
`state/briefs/` (`claude_archive.py`), so any decision can be checked, or
graded again, long after the dashboard's 90 days: every News Analyst
decision (evening and midday), every Opus Learner review and every weekly
report. Each call keeps the exact request (the model and settings, the
system prompt and the message with the full news brief) and Claude's reply,
with the model that answered, the tokens used and why it stopped, or the
error when there was no reply. The API key is never saved. There is one
compressed file per day (UTC date), such as
`state/briefs/2026-10-21.json.xz`, about 20 to 100 KB. To read one:

```bash
.venv/bin/python claude_archive.py                     # the newest day, in short
.venv/bin/python claude_archive.py 2026-10-21 --full   # with every text in full
```

In Python, `claude_archive.load("2026-10-21")` gives that day's calls as a
list. If saving ever fails, the reply is used all the same and the log says
why: trading never waits for the archive.

If a run fails, a scheduled run never starts, a news agent cannot decide,
or an order does not go through (not enough cash, or its market did not
open for a week), `health_check.py` notices and the workflow opens (or adds
to) a GitHub issue titled "Vanguard3 needs attention", which GitHub emails
out. Every pull request runs the tests first (workflow "Tests").

That issue needs a run to notice the problem. For a run that never starts
at all, add a free watchdog at [healthchecks.io](https://healthchecks.io):
make a check with the schedule `40 21 * * 1-5` (time zone UTC, grace time 3
hours) and save its ping address as the repository secret
`HEALTHCHECK_URL`. Every evening run then tells it "all fine" once the
accounts are up to date (also on market holidays) or "failed" when the run
broke, and healthchecks.io emails you when neither arrives. The server's
morning run does the same with its own check (schedule `30 8 * * 1-5`, time
zone Europe/Zurich, grace time 1 hour): put
`HEALTHCHECK_URL=<that check's ping address>` in
`/opt/Vanguard3/ibkr_morning.env`.

### The flaw scan

Mistakes are cheaper to find before they trade. Two things look for them
by themselves:

* **The flaw scan** (workflow "Flaw scan", `.github/workflows/flaw-scan.yml`)
  runs every Sunday at 07:30 UTC and on every pull request. It changes
  nothing; it only reports:
  * `flaw_scan.py`: every live account adds up (cash is the starting cash
    plus every fill, dividend and split; the shares held are what the
    fills bought and sold; no cash below zero, no value that is not a
    number; waiting orders that make sense), the settings agree with each
    other (an exchange rate for every currency, a European stand-in for
    every US fund, no two markets with one IBKR symbol), the IBKR bridge
    still refuses every account that is not a paper account, no secret
    file or API key is in the repository, every workflow that pushes waits
    its turn in the `paper-trading` queue (only one that commits nothing
    but the Day Trader's own records may keep its own), every scheduled
    workflow says
    so when it fails, the website can read every
    file in `docs/data/`, and the website's timeline (the Journal page)
    is no more than a week behind the pull requests merged into `main`;
  * `ruff`: likely bugs in the Python code (`ruff.toml` lists the kinds);
  * `pip-audit` and `npm audit`: known security holes in the pinned
    packages;
  * on Sundays also the whole test suite, on the newest `main`.

  A finding on Sunday opens (or adds to) the GitHub issue "Vanguard3 flaw
  scan", which GitHub emails out; on a pull request the check turns red.
  The account checks also run after every evening run (`health_check.py`),
  so an account that stops adding up is in that evening's alert. Its tools
  are pinned with hashes in `requirements-check.txt` (built from
  `requirements-check.in`, like the other lists). To run it yourself:
  `.venv/bin/python flaw_scan.py`.
* **The weekly code review**: every Sunday at 10:17 Swiss time a scheduled
  task on the owner's Claude account (not in this repository: the thread
  "Project flaw audit and bot" of the Vanguard3 project on claude.ai)
  reads the week's changes, runs the tests and the flaw scan, and opens a
  pull request with fixes for any real flaw it finds. It never merges
  anything, never places orders and never runs the scripts that call the
  paid Claude API; merging stays with you. It uses the Claude plan's
  usage, not the API credit.

With a `FINNHUB_API_KEY` repository secret (free plan at finnhub.io), the
midday check takes real-time US prices from Finnhub instead (Yahoo stays the
backup, and covers Swiss and European markets, whose midday trades fill at
the close), and the brief adds each US
company's latest news from Finnhub (`finnhub_feed.py`).

The platform (https://vanguard3.xyz/) has these pages:

* **Live race**: a 3D network of every account and market (agents on the
  inner ring, sized by their place in the race; markets in five sectors
  around them; arcs for each position held, dashed for orders queued for
  the next open; a speck for every day an agent came close to buying a
  market; a slider replays it since launch), the headline numbers, the race
  chart, the standings, the weekly report, the latest moves, learning
  agents against their fixed twins and where each account's money is.
* **Agents** and a profile per agent: how it thinks, its result against
  SPY, the Monkey and its twin, its holdings and queued orders, how it
  learns (monthly reviews, the learner's weights, Opus's verdicts, the News
  Analyst's view and report card, the Team Manager's backing), its trades
  on a price chart, every position from entry to exit and its decisions day
  by day.
* **Trades**: every position of every agent, with the reasons, rule values
  and scores it recorded when it bought and sold (for the last 90 days also
  the headlines and other details it read).
* **Analytics**: performance, risk (warnings, concentration, exposure) and
  any two agents compared in plain sentences, over today, 7 days, 30 days or
  all time.
* **Research**: skill or luck (`docs/data/skill.json`), the 5-year replay,
  the walk-forward check and the 3D research lab.
* **Methodology**, **Journal** (`web/src/content/journal.ts`) and
  **About** (`web/src/content/about.ts`). The Journal's timeline is
  written by hand: every pull request that changes what the agents do or
  what the website shows adds an entry (marked "in progress" until it is
  live), and the flaw scan flags a timeline that falls behind.

Every number is computed once, in `web/src/lib/metrics.ts`, from the fills
and closing values the simulation saved (`engine/journal.py` groups fills
into positions); for "all time" it matches the Python scoreboard, which
`web/src/lib/metrics.test.ts` checks on the real data.

## The platform (`web/`)

React, TypeScript, Three.js and TradingView Lightweight Charts, built with
Vite into `docs/` (only `docs/index.html`, `docs/favicon.svg` and
`docs/app/` are build output; `docs/data/` and `docs/lab/` are untouched).
It reads the same `docs/data/*.json` the bots write, so a daily run updates
the site without a rebuild. Node 24:

```bash
cd web
npm ci
npm run dev          # http://localhost:5173, reading ../docs/data
npm test             # metrics against the Python scoreboard
npm run typecheck
npm run build        # writes ../docs; commit docs/ with the change
```

The "Tests" workflow fails a pull request whose `docs/` does not match a
fresh build of `web/`.

To start over, delete `state/paper_state.json` and change
`PAPER_START_DATE` in `config.py`.

### Comparing over the same days

The accounts joined on different days: the rule-based agents, Buy & Hold
SPY and the News Analyst on 7 Oct 2026, the Team Manager and the Monkey on
12 Oct, the AI Learner on 13 Oct (when its practice run ended), the News
Analyst (Opus) on 14 Oct and the Opus Learner on 15 Oct, and the Day Trader
from the close of 3 Nov (it trades during the day, so its first live day,
4 Nov, counts from the close before). Buy & Hold SPY lost
about 3% between 12 and 16 Oct, so a late joiner skipped part of that fall,
and its return since its own start flatters it next to "SPY since launch". Each
account in `docs/data/paper.json` (and `backtest.json`) therefore also says
when it joined and how it did against each yardstick over exactly the days
both were trading. The older fields are unchanged.

| Field | Meaning |
| --- | --- |
| `joined` | The close the account's own record starts from (`YYYY-MM-DD`): the first session it could trade, or for the Day Trader the session before its first live day; `null` before that. The days before are filled in with its starting cash and are not its own |
| `same_days.benchmark`, `same_days.equal_weight` | The account against Buy & Hold SPY and against Buy & Hold All Markets; `null` for the yardstick itself, or while either has not joined |
| ... `name` | The yardstick's name |
| ... `from`, `to`, `days` | Counted from the close of `from` (the later of the two join dates) to the close of `to`: `days` sessions |
| ... `return`, `yardstick_return` | Both returns over exactly those days (fractions: 0.01 = 1%) |
| ... `difference` | `return` minus `yardstick_return`: the lead over the yardstick |

At the top, `yardsticks` names both yardsticks with the day each joined
(`null` when one is not in the race). Rank accounts by
`same_days.benchmark.difference`, not by `stats.total_return`. Against Buy &
Hold All Markets, accounts that joined before it are counted from its own
join date. The weekly report gets the same figures. Join dates are saved in
`state/paper_state.json`; for accounts saved before that, the late joiners
are listed in `JOINED_BEFORE_RECORDS` (`engine/simulator.py`, taken from
the history of the state file).

## Report cards: every trade graded against SPY

Returns need years to tell skill from luck (see `luck_study.py` above), but
an account makes many decisions a week. `engine/grading.py` grades every
fill of every account, buys and sells: a **buy was right** if its market
then beat SPY, a **sell was right** if its market then did worse than SPY.
The **edge** is that gap (0.02 = 2 percentage points, above zero = right).
Each fill is graded twice, at the close 5 and 20 trading days after the day
it filled. The market and SPY are measured over the same stretch, in the
market's own currency: from the open of the fill day for an order filled at
the open (the usual case), and from the close of the fill day for a midday
trade, because the agent had already seen that morning. Prices are adjusted
for dividends and splits, so a split never looks like a loss. A fill is
**pending** until its 5 trading days have passed; nothing is graded with
prices it could not have known on the day of the card. Trades in SPY itself
are not graded (SPY cannot beat itself), so Buy & Hold SPY has an empty
card, and the Monkey's card shows what random picks get.

The News Analysts use the same grader for their own card (`ai.report_card`
in `paper.json`, shown on their dashboard desk), and their latest 15 graded
trades go in front of every brief, so Claude can learn from its record.

Every account in `paper.json` and `backtest.json` has a `report_card`
(fractions, rounded; `null` when nothing is graded yet):

| Field | Meaning |
| --- | --- |
| `calls`, `pending` | Fills so far, and those still inside their first 5 trading days |
| `graded_5`, `graded_20` | Fills graded after 5 and after 20 trading days |
| `hit_rate_5`, `hit_rate_20` | Share of those that were right |
| `avg_edge_5`, `median_edge_5`, `avg_edge_20`, `median_edge_20` | Average and middle edge |
| `by_side` | The same numbers for `buy` and `sell` separately |
| `recent` | The latest 20 graded fills, oldest first: `date` (filled), `decided` (the session whose data the decision used), `ticker`, `side`, `fill` (its index in `trades`), `edge_5`, `edge_20` (once graded), `probability` (if the decision stated one) |
| `calibration` | How well stated chances matched what happened (below); `null` for an account that states none |

At the top of each file, `report_cards` puts the accounts side by side:
`as_of` (the last session used), `horizons` (`[5, 20]`), `benchmark`
(`SPY`), `accounts` (each account's `id`, `name`, and `graded_`, `hit_rate_`
and `avg_edge_` at both horizons, best average 5-day edge first) and
`pooled` (every graded fill of every account together).

### Calibration: do the stated chances mean anything?

With every target the News Analysts (Sonnet and Opus) state the chance
that its market does better than SPY over the next 5 trading days, at the
evening check and at midday alike. The chance is saved with the decision
(`probability` in the trade's `decision.details`, and word for word in
Claude's reply in `state/briefs/`). If Claude is well calibrated, about 70%
of the calls it gave 70% come true. A call **came true** if its market beat
SPY over the same window the report card grades (from the fill), whichever
the side: a sell at 0.3 says the market will probably lag. Only fills
count, and only once their 5 trading days have passed.

The **Brier score** is the average of (stated chance − outcome)², with the
outcome 1 if it came true and 0 if not: 0 is perfect, and always saying
0.5 scores 0.25. As a sanity check it is set against the **base rate**:
always stating the share that came true scores base rate × (1 − base
rate). That share is only known afterwards, so this yardstick has a small
head start.

`report_card.calibration` (fractions, rounded; `null` fields until a call
is scored):

| Field | Meaning |
| --- | --- |
| `horizon` | Trading days the chance was about (5) |
| `stated`, `scored` | Fills with a stated chance, and those whose 5 days have passed |
| `brier` | Brier score of the scored calls (lower is better) |
| `avg_probability` | Average stated chance |
| `base_rate` | Share of scored calls that came true |
| `base_rate_brier` | Brier score of always stating `base_rate` |
| `skill` | 1 − `brier` / `base_rate_brier`: above 0 beats the base rate, `null` if every call went the same way |
| `buckets` | Four rows, chances 0-40%, 40-60%, 60-80% and 80-100%: `from`, `to`, `count`, `avg_probability`, `came_true` (share). Well calibrated means `came_true` close to `avg_probability` |

A handful of calls says little: the table becomes worth reading after a
few dozen scored calls per account.

## Layout

| Path | Role |
| --- | --- |
| `config.py` | Capital, costs, watchlist + currencies, strategy parameters |
| `data_manager.py` | Data Fetching Engine: `DataProvider` interface, `YFinanceProvider`, `SyntheticProvider`, CSV cache, aligned `MarketData` |
| `engine/portfolio.py` | CHF cash, positions, fills, trade log, cost model (2 CHF/fill, slippage, FX spread), metrics |
| `engine/broker.py` | `BaseBroker` interface and `SimulatedBroker` (market-on-open fills, and market-on-close fills for the midday check) |
| `engine/metrics.py` | Sharpe, Sortino, max drawdown, CAGR, volatility |
| `models/base_agent.py` | `BaseAgent`: `prepare`, `calculate_signals`, `execute_trade`, sizing |
| `models/indicators.py` | Causal EMA, SMA, RSI, ATR, ADX, Bollinger, Donchian |
| `models/trend_agent.py` | Trend Follower: EMA 20/50 + ADX |
| `models/reversion_agent.py` | Bargain Hunter: RSI < 30 + Bollinger, exit at the mean |
| `models/volatility_agent.py` | Volatility Protected: Donchian breakout, ATR trailing stop, risk sizing |
| `engine/simulator.py` | The daily loop shared by backtests and paper trading, with save/restore |
| `models/benchmark_agent.py` | Buy & Hold SPY, run as an agent so it pays the same costs |
| `models/equal_weight_agent.py` | Buy & Hold All Markets: an equal share of every watched market, bought once |
| `models/monkey_agent.py` | The Monkey: random picks, the luck yardstick |
| `models/manager_agent.py` | Team Manager: backs the agents with the best recent results |
| `ibkr_bridge.py` | Copies one agent into an IBKR paper account through TWS or IB Gateway |
| `ibkr_schedule.py`, `ibkr_morning.sh` | Run the bridge by itself every weekday morning (Mac or cloud server) |
| `ibkr_summary.py` | The paper account next to the simulated agent, for the website (`ibkr_logs/public/ibkr.json`) |
| `server/` | Cloud server: IB Gateway in Docker and the weekday runs (`setup.sh`); `publish.sh` puts the summary on GitHub; `trigger.sh` starts the GitHub runs on time |
| `health_check.py` | Notices missed or failed runs for the alert issue |
| `flaw_scan.py`, `ruff.toml`, `.github/workflows/flaw-scan.yml` | The flaw scan: accounts that add up, settings that agree, no secrets, a timeline that keeps up; ruff and the package audits (Sundays and every pull request) |
| `reporting.py` | Scoreboard and dashboard JSON export |
| `main.py` | Backtest entry point |
| `daily_run.py` | Live paper trading, one step per completed session |
| `owner_mix.py` | The owner's own holdings as a watch-only line on the race chart (`docs/data/mix.json`) |
| `engine/journal.py` | Fills with their decisions, grouped into positions (entry to exit) |
| `engine/grading.py` | Report cards: every fill graded against SPY after 5 and 20 trading days, and the News Analysts' calibration |
| `midday_news.py` | News agents' midday check: live prices; real-time markets fill at once, delayed ones at that day's close |
| `models/day_trader_agent.py` | The Day Trader: opening-range breakout rules, the day's record, the evening booking and the replay on 5-minute prices |
| `day_trader.py`, `.github/workflows/day-trader.yml` | The Day Trader's live run every weekday (Finnhub prices every 5 minutes), and `--replay` to test the rules on past days |
| `state/day_trader/` | One record per trading day: every live check and fill (written by the live run, booked by the evening run) |
| `telegram_chart.py` | The two Telegram morning messages: race charts with the headline, then the details |
| `weekly_report.py` | Saturday report: Claude explains the week in plain words |
| `claude_api.py` | Every call to Claude: clear errors, one retry when busy, the check that a reply is finished |
| `claude_archive.py`, `state/briefs/` | Every Claude call word for word, one file per day, and a reader |
| `requirements.in`, `requirements-ibkr.in`, `requirements-check.in` | The packages the code (and the flaw scan) asks for; the `.txt` files pin them with hashes |
| `.github/dependabot.yml` | A monthly pull request with newer package versions |
| `learning.py` | Monthly self-tuning for the live learning agents |
| `walk_forward.py` | Walk-forward parameter study |
| `luck_study.py` | Skill or luck: every account against hundreds of monkeys, SPY and an equal mix of every market |
| `web/` | The platform's source (React + TypeScript); `npm run build` writes `docs/` |
| `web/src/lib/metrics.ts` | The platform's single source for performance and risk numbers |
| `web/src/components/network/Network3D.tsx` | The 3D network of accounts and markets on the live page |
| `docs/index.html`, `docs/app/` | The built platform (GitHub Pages) reading `docs/data/*.json` |
| `docs/CNAME` | The site's own domain (vanguard3.xyz) for GitHub Pages; the build leaves it alone |
| `docs/lab/` | 3D AI research lab: a browser-only reinforcement-learning simulation (see below) |
| `tests/` | Accounting, no-look-ahead, broker timing and full-backtest tests |

## 3D AI research lab (`docs/lab/`)

An interactive 3D view of a learning trading agent, running entirely in the
browser on the prices in `docs/data/backtest.json`. It is a research
simulation: nothing in it can place a real order.

Run it locally:

```bash
cd docs
python3 -m http.server 8000
# open http://localhost:8000/lab/
```

It is also served by GitHub Pages at `/lab/`. Opening `index.html` straight
from disk works too, but browsers block the data file there, so it falls back
to a synthetic market (the System Health panel says so).

The lab is plain HTML, CSS and JavaScript with no build step, but it uses the
platform's look: the same gold-on-black colours, the Inter fonts and the gold
V3 logo (`css/lab.css` copies the tokens from `web/src/styles.css`, and the
logo in the top left leads back to the Research page). If the platform's
colours change, change them in `css/lab.css` and the colour constants in
`js/` too.

| File | Layer | Role |
| --- | --- | --- |
| `js/core.js` | shared | Event bus, `V3.EVENTS` contract, config, component graph, helpers |
| `js/sim/market.js` | simulation | Loads and CHF-converts prices, 10 causal features, regime classifier |
| `js/sim/agent.js` | simulation | Linear Q-learning agent, risk manager, simulated execution |
| `js/sim/engine.js` | simulation | Training episodes, validation on the held-out final year, versions, backtests |
| `js/viz/graph3d.js` | visualization | three.js network, camera controls, particles, decision flow |
| `js/ui/*.js` | UI | Panels, charts, tabs; they only listen to the bus and read `engine.state()` |
| `js/main.js` | wiring | Boots everything and connects the bus to the 3D view |

To plug in your own model, keep the same `act()` / `update()` shape in
`sim/agent.js`, or replace `V3.Engine` in `main.js` with your own object that
emits the same `V3.EVENTS`. The UI and the 3D view need no changes.

## Execution model

Agents decide after the close of day *t* using data up to *t*. Orders fill
at the **open of day t+1** with 5 bp adverse slippage, a 2 bp CHF/USD
conversion spread and a flat 2 CHF commission. Sells fill first, so their
money pays for the same morning's buys. Buys are scaled down to available
cash; cash can never go negative. An order for a market that is closed
that day (a holiday there) waits for its next open. So does a buy that
needs the money of a sale still waiting that way (a European buy paid for
by a US sale on Thanksgiving): it fills with the sale, instead of failing
for lack of cash. Positions are marked at the
close in CHF using the daily USDCHF rate. There are two exceptions. The
midday check's market-on-close orders (see the News Analyst above) fill at
the close of the day they were placed, with the same costs, just before
that day is marked. The Day Trader decides during the day on prices up to
that moment (the live quote, or the 5-minute bars finished by then) and
fills at that price, with the same costs, and is back in cash before the
day is marked.

Backtests use Yahoo's dividend- and split-adjusted prices. The live paper
accounts are paid each dividend in cash on its ex-date, after the tax a
Swiss investor cannot reclaim (`DIVIDEND_TAX` in `config.py`: 15% on US and
European dividends, none on Swiss ones), and a share split restates the
holding, its pending orders and stops before the next session is
simulated. Both show up in the agents' activity on the dashboard.

## Interactive Brokers paper account (`ibkr_bridge.py`)

The agents keep running in the cloud. `ibkr_bridge.py` runs on your own
computer next to Trader Workstation (TWS), or on a small cloud server next
to IB Gateway (see below), and copies **one** agent into an IBKR paper
account (`IBKR_PARAMS["agent"]` in `config.py`, default the Team
Manager; `--agent trend` etc. to try another).

Set up TWS once: log in with **Paper Trading** selected, then in File (or
Edit) > Global Configuration > API > Settings tick "Enable ActiveX and Socket
Clients", untick "Read-Only API" and check the port is 7497; under API >
Precautions tick "Bypass Order Precautions for API Orders".

Then, in this folder:

    python3 -m venv .venv
    .venv/bin/pip install --require-hashes -r requirements-ibkr.txt
    .venv/bin/python ibkr_bridge.py           # shows the plan only
    .venv/bin/python ibkr_bridge.py --send    # places the orders

Run it each weekday morning before 09:00 Swiss time (before the Swiss,
European and US opens). It downloads the latest results from GitHub, works
out what the agent holds once its pending orders fill (as a share of its
account), and sends market orders so the paper account holds the same
shares scaled to its own size; orders wait for each market's open. It only
trades paper accounts (IDs starting with "D"), only touches watchlist
markets, and cancels its own unfilled orders from an earlier run first.
Each run is logged in `ibkr_logs/`.

US shares get a limit order instead: 5% above the last close for a buy,
5% below it for a sell (`us_limit_room` in `IBKR_PARAMS`). IBKR cancels a
US market order sent before the open from an account without paid US
prices ("No market data on major exchange for market order", code 202),
but accepts a limit order, which still fills at the opening price. Only a
share that opens more than 5% beyond the last close (higher for a buy,
lower for a sell) waits for a better price that day; if none comes, the
next morning's run sends it again. Until then an unsold US share's
dollars are missing for that day's buys, so the account may borrow them
for a day.

European customers may not buy US-listed funds (EU rules), so for each of
the 26 US funds the bridge holds its closest European (UCITS) version
instead, listed in `IBKR_STAND_INS` in `config.py`: for example CSPX on the
London Stock Exchange for SPY. Most trade in US dollars, follow the same
index and differ only a little in price moves (and in how they pay
dividends: several keep them inside the fund). The evening run looks up their prices
on Yahoo, so the bridge can size the orders; the logs show them as
"SPY (as CSPX)". A non-US market with no price that day is left as it is,
unless the agent has sold it: then the bridge sells the whole holding at
the market, which needs no price.

The bridge looks each share up on its own home exchange (Paris for
`.PA`, and so on); when IBKR offers several, it takes the one listed
there and never guesses between two. A few shares
have another name at IBKR than at Yahoo; they are listed in
`IBKR_SYMBOLS` in `config.py` (IBKR calls Sanofi in Paris "SAN1", and
its "SAN" in euros is Santander in Madrid).

Before the stock orders, the bridge changes currency (`change_currency`
in `IBKR_PARAMS`): it works out how many US dollars, euros or francs the
new holdings need, compares that with the cash the account holds in each
currency, and places currency orders for the difference (with a 1% margin),
so a buy in another currency than the account's no longer borrows it.

IBKR may still refuse some markets (regions without trading permission);
the bridge then remembers that and keeps their share in cash.

### Every weekday morning by itself (Mac)

    .venv/bin/python ibkr_schedule.py              # every weekday at 08:30
    .venv/bin/python ibkr_schedule.py --time 08:15
    .venv/bin/python ibkr_schedule.py --remove     # stop

Each morning run (`ibkr_morning.sh`) updates this folder from GitHub (if
that changed the script itself, it starts again with the new version), runs
`ibkr_bridge.py --send` (up to three tries, two minutes apart) and shows a
notification with the result; details go to `ibkr_logs/morning.log`. The
Mac has to be on: if it is asleep at that time, the run starts as soon as
it wakes up. TWS has to stay logged in to Paper Trading: under Global
Configuration > Lock and Exit choose "Auto restart", and log in again when
IBKR asks (about once a week).

### Every weekday morning on a cloud server

A small cloud server (for example at Hetzner, about 5 euros a month) runs
IB Gateway, IBKR's trading app for servers, next to the bridge, so your
own computer can stay off.

1. Create a server with Ubuntu 24.04, about 4 GB of memory and a public
   IPv4 address, and add your SSH key.
2. On the Mac, stop the Mac schedule (`ibkr_schedule.py --remove`) and
   quit TWS: IBKR allows one login at a time, and from now on the
   server keeps it.
3. Log in to the server as root (`ssh root@<server address>`) and run:

       git clone https://github.com/mauritswessels/Vanguard3.git /opt/Vanguard3
       bash /opt/Vanguard3/server/setup.sh

   It installs Docker and Python, asks once for the IBKR **paper**
   username and password (IBKR website: person icon > Settings > Paper
   Trading Account), starts IB Gateway (`server/docker-compose.yml`), plans the
   runs for 08:30 Swiss time every weekday and ends with a dry run.
4. For a message on your phone after every run, install the free ntfy
   app and subscribe to the topic the setup prints (it is kept in
   `ibkr_morning.env`). Prefer Telegram? Make a bot with @BotFather in
   Telegram, then run `bash /opt/Vanguard3/server/telegram.sh` on the
   server and paste the bot's token. Telegram then gets two messages
   after each run (`telegram_chart.py`), meant to be read in two or three
   minutes. The headline is a picture with two charts (who is ahead of or
   behind Buy & Hold SPY over the same days, and every account's return
   since launch with the top three and the last place in colour), and
   underneath it the top three, the last place, the yardsticks and how
   the IBKR run went. The details follow: the full IBKR result, then for
   the top three and the last place how each one picks, its biggest
   holdings with the reason it bought them, its big trades of the last
   session (5% of the account or more) with the reason, and what it
   trades at the next open. Smaller trades are only counted; every trade
   is on the website.

IB Gateway restarts itself every night and logs in afresh on Sundays,
and the server updates it every Saturday. If it stops answering (IBKR
sometimes refuses its early-morning re-login), the bridge gives up after
60 seconds instead of waiting forever, and the morning run restarts IB
Gateway before its next try; a run that still fails sends a "Morning run
failed" message. The login stays on the server
(`server/.env`, `server/ib_password.txt`) and never goes into git.
Useful commands on the server:

    systemctl start vanguard3-bridge          # run it now
    systemctl list-timers 'vanguard3*'        # when it runs next
    tail -n 40 /opt/Vanguard3/ibkr_logs/morning.log
    docker logs --tail 30 ib-gateway          # what IB Gateway is doing
    bash /opt/Vanguard3/server/setup.sh --login   # type a new login

### Starting the GitHub runs on time

GitHub starts scheduled runs when it has room, usually within half an
hour. From 10 November 2026 it started them 3 to 7 hours late: the Day
Trader began after New York had closed, the midday check found the market
shut, and the evening run landed in Yahoo's gap after midnight. The server's
clock is reliable, so it can ask GitHub to start each run on time
(`server/trigger.sh`), every weekday in New York time: the Day trader at
09:05, the midday check at 10:37 and the evening run at 16:40. GitHub's own
timetable stays as a backup; a run that finds its work done stops after a
minute. The server's evening start asks for no 5-year backtest, so that
4 MB file is still redone only on Fridays.

It needs a GitHub token that can only start runs of this repository. Set
it up once:

1. On GitHub, signed in as the repository's owner, open
   https://github.com/settings/personal-access-tokens/new: name "Vanguard3
   server", expiration 1 year, Repository access > Only select
   repositories > `mauritswessels/Vanguard3`, Permissions > Repository
   permissions > **Actions: Read and write** > Generate token, and copy it.
2. On the server, as root:

       cd /opt/Vanguard3 && git pull && bash server/trigger.sh --setup

   and paste the token. It checks the token with GitHub, keeps it in
   `ibkr_morning.env` (never in git) and plans the three starts.

The token cannot change the code, the secrets or the settings. When it
expires, a start fails, Telegram says so and GitHub's timetable takes
over again; make a new token and run `trigger.sh --setup` again. What it
did: `tail /opt/Vanguard3/ibkr_logs/trigger.log`.

### The paper account on the website

The simulation fills every order at the open with fixed costs. A real
broker does not: orders can be refused, fill late or only in part, a US
fund is held as its European version, and prices differ a little. To show
that gap, every morning run can publish a small summary of the paper
account next to the simulated Team Manager.

After the orders are placed, `ibkr_summary.py` reads that run's log and
the results it copied and writes `ibkr_logs/public/ibkr.json`;
`server/publish.sh` then pushes it to GitHub. Both run in their own steps
after the orders, so they cannot stop or change them: a problem only adds
one line to the morning message ("Could not publish the account summary
for the website: ..."), and the run still counts as a success.

The file goes to its own public repository (default
`mauritswessels/vanguard3-ibkr-data`, branch `ibkr-data`), not to this
one. The server writes with a GitHub deploy key, and a deploy key opens
the whole repository it belongs to: in this repository it could also
change the code, the workflows and so reach the secrets. In a repository
of its own it can only ever change the summary. `publish.sh` also refuses
to push to `main` or `master`, and trusts only GitHub's published server
keys (`server/github_known_hosts`). Each morning replaces a single commit
there; the file keeps its own history (the last 750 mornings,
`summary_days` in `IBKR_PARAMS`). The website reads it from

    https://raw.githubusercontent.com/mauritswessels/vanguard3-ibkr-data/ibkr-data/ibkr.json

(GitHub serves it to any website; it can take up to five minutes to
show a new version).

Set it up once, after the server setup above:

1. On the server, as root:

       bash /opt/Vanguard3/server/setup.sh --publish

   Press Enter to keep the suggested repository name. It makes the key
   (`/root/.ssh/vanguard3_publish`, never in git), saves the settings in
   `ibkr_morning.env` (`PUBLISH_REPO`, `PUBLISH_BRANCH`, `PUBLISH_KEY`)
   and prints the two steps below with the key filled in. Leave it
   waiting.
2. On GitHub, make the repository at https://github.com/new: name
   `vanguard3-ibkr-data`, Public, no README > Create repository.
3. In that repository, Settings > Deploy keys > Add deploy key: title
   "Vanguard3 server", paste the line starting with `ssh-ed25519` that
   the setup printed, tick **Allow write access** > Add key.
4. Back on the server, press Enter. The setup checks that the key may
   push (a dry run: nothing is published yet) and says Done. The first
   summary appears after the next morning run.

To stop publishing, delete the `PUBLISH_` lines from `ibkr_morning.env`
(and the deploy key on GitHub).

Nothing personal is published: no account ID, username, password, token
or Telegram chat, and none of IBKR's own messages, which can name the
account (a refused order shows only IBKR's error code). Before the file is
written it is searched for the account ID, anything shaped like an IBKR
account ID, and every login detail and token on the server; if one turns
up, nothing is written.

Both accounts are valued at the same close: the paper account before
that morning's orders (so at the last close), the Team Manager at the
close whose results were copied. Returns are in francs, at the results'
exchange rates, so the account's own currency (usually US dollars) does
not blur the comparison. Whether an order filled is judged the next
morning, from the account's holdings: until then it is `null`.

`ibkr.json` keeps a fixed shape. Shares and returns are fractions (0.1 =
10%), dates are `YYYY-MM-DD`, money is rounded to cents, and a value that
is not known is `null`. At the top: `schema` (1), `generated_utc`,
`about` (a plain sentence on what it shows), `agent` and `agent_name` (the
copied agent), `account_currency`, `since` (the first morning the
returns count from), `latest` (the newest morning in detail) and `history`
(one row per morning, oldest first).

Rows of `history`:

| Field | Meaning |
| --- | --- |
| `date` | The morning of the run |
| `results_of` | The close whose results were copied; both values are measured there |
| `same_close` | `false` when the results were older than the last weekday close (the evening run failed, or a holiday): that row has no returns |
| `value`, `value_chf` | The paper account's net liquidation value, in its own currency and in CHF |
| `cash_chf`, `invested`, `positions` | Its cash (value minus positions), share invested and number of positions |
| `sim_value_chf`, `sim_invested`, `sim_positions` | The same for the simulated agent |
| `return`, `sim_return`, `difference` | Since the previous row with `same_close`, in CHF; `difference` = account minus simulation |
| `return_total`, `sim_return_total`, `difference_total` | The same since `since` |
| `holdings_gap` | Share of the account held differently from the simulation: half the sum of the differences per market (0 = the same holdings) |
| `planned`, `sent`, `refused`, `kept_in_cash` | This morning's orders: worked out, taken by IBKR, refused, and markets left in cash |
| `filled`, `partly_filled`, `not_filled` | What became of the orders sent, filled in the next morning (`null` until then) |

`latest` has `date`, `results_of`, `same_close` and:

| Field | Meaning |
| --- | --- |
| `real` | `value`, `currency`, `value_chf`, `cash`, `cash_chf`, `invested`, `positions`, `watchlist_positions` |
| `sim` | `value_chf`, `cash_chf`, `invested`, `positions` |
| `tracking` | The row's returns, `since`, `holdings_gap`, and `tracking_error_yearly`: how much the daily differences swing, scaled to a year (from 5 mornings on) |
| `weights` | Per market, biggest first: `ticker`, `holds_as` (the European fund held instead of a US one, or `null`), `sim`, `real`, `difference` |
| `orders` | `planned`, `sent`, `refused`; `orders` (`ticker`, `holds_as`, `side`, `quantity`, `value` in the account currency, `outcome` "sent" or "refused", `note`); `currency` (currency changes: `currency`, `side`, `amount`, `value`, `outcome`, `note`: what became of it, with only IBKR's error code for a refusal); `kept_in_cash` (`ticker`, `holds_as`, `reason`) |
| `previous_orders` | The orders of the last earlier run and what became of them: `date`, `sent`, `filled`, `partly_filled`, `not_filled`, and `orders` (`ticker`, `holds_as`, `side`, `quantity`, `outcome`: "filled", "partly filled" or "not filled"); `null` on the first morning |

## Going live with Interactive Brokers

1. Add `IBKRProvider(DataProvider)` in `data_manager.py` (`ib.reqHistoricalData`).
2. Add `IBKRBroker(BaseBroker)` in `engine/broker.py`: `submit` places MOO
   orders via `ib_insync`; fills are passed to `Portfolio.record_fill`.
3. Run `prepare` + `calculate_signals` + `execute_trade` once per evening.

The agents and the portfolio accounting do not change.
