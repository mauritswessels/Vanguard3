"""Engine correctness tests. Run with ``python -m unittest discover tests``.

All tests use synthetic data, so they run offline and deterministically.
"""

import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

import config
import daily_run
from data_manager import (MarketData, SyntheticProvider, clean_bars,
                          load_market_data)
from engine import metrics
from engine.broker import MAX_WAIT_DAYS, Order, SimulatedBroker
from engine.portfolio import CostModel, InsufficientFundsError, Portfolio
from daily_run import advance, last_completed_session
from engine.simulator import Simulator, build_accounts
from main import default_agents, run_simulation
from models import ReversionAgent, TrendAgent, VolatilityAgent, make_agent
from models import indicators as ind

D1 = pd.Timestamp("2025-01-06")
D2 = pd.Timestamp("2025-01-07")


def synthetic_market(days=730, seed=1):
    end = pd.Timestamp("2026-06-30")
    return load_market_data("synthetic", end - pd.Timedelta(days=days), end,
                            cache_dir=None, seed=seed)


class PortfolioAccountingTest(unittest.TestCase):

    def test_buy_charges_slippage_fx_and_commission(self):
        pf = Portfolio("t", 100_000)
        pf.buy(D1, "AAPL", "USD", 10, 200.0, 0.9)
        unit = 200.0 * (1 + 5e-4) * 0.9 * (1 + 2e-4)
        self.assertAlmostEqual(pf.cash, 100_000 - 10 * unit - 2.0, places=9)
        self.assertEqual(pf.quantity("AAPL"), 10)
        self.assertAlmostEqual(pf.positions["AAPL"].cost_basis_chf,
                               10 * unit + 2.0, places=9)

    def test_chf_asset_has_no_fx_spread(self):
        pf = Portfolio("t", 10_000)
        pf.buy(D1, "NESN.SW", "CHF", 10, 100.0, 1.0)
        self.assertAlmostEqual(pf.cash, 10_000 - 10 * 100.0 * 1.0005 - 2.0)

    def test_round_trip_at_flat_price_loses_exactly_costs(self):
        pf = Portfolio("t", 50_000)
        buy = pf.buy(D1, "SPY", "USD", 20, 500.0, 0.85)
        sell = pf.sell(D2, "SPY", 20, 500.0, 0.85)
        total_costs = sum(t.commission_chf + t.slippage_chf + t.fx_cost_chf
                          for t in (buy, sell))
        self.assertAlmostEqual(sell.realized_pnl_chf, -total_costs, places=6)
        self.assertAlmostEqual(pf.cash, 50_000 - total_costs, places=6)
        self.assertFalse(pf.positions)

    def test_partial_sell_keeps_average_cost(self):
        pf = Portfolio("t", 50_000)
        pf.buy(D1, "GLD", "USD", 10, 100.0, 1.0)
        avg = pf.positions["GLD"].avg_cost_chf
        pf.sell(D2, "GLD", 4, 100.0, 1.0)
        self.assertEqual(pf.quantity("GLD"), 6)
        self.assertAlmostEqual(pf.positions["GLD"].avg_cost_chf, avg)

    def test_rejects_overdraft_short_and_bad_input(self):
        pf = Portfolio("t", 1_000)
        with self.assertRaises(InsufficientFundsError):
            pf.buy(D1, "SPY", "USD", 10, 500.0, 1.0)
        with self.assertRaises(ValueError):
            pf.sell(D1, "SPY", 1, 500.0, 1.0)
        for qty, px in [(0, 10.0), (-1, 10.0), (1.5, 10.0), (1, float("nan"))]:
            with self.assertRaises(ValueError):
                pf.buy(D1, "SPY", "USD", qty, px, 1.0)
        self.assertEqual(pf.cash, 1_000)

    def test_max_affordable_qty_is_tight(self):
        pf = Portfolio("t", 10_000)
        qty = pf.max_affordable_qty(97.0, 0.88, "USD")
        pf.buy(D1, "X", "USD", qty, 97.0, 0.88)
        self.assertGreaterEqual(pf.cash, 0)
        self.assertLess(pf.cash,
                        CostModel().buy_price_chf(97.0, 0.88, "USD"))


class MetricsTest(unittest.TestCase):

    def test_max_drawdown(self):
        eq = pd.Series([100, 120, 90, 130, 65])
        self.assertAlmostEqual(metrics.max_drawdown(eq), 65 / 130 - 1)

    def test_sharpe_matches_formula(self):
        rets = pd.Series([0.01, -0.005, 0.002, 0.007, -0.001])
        rf = config.RISK_FREE_RATE / 252
        ex = rets - rf
        expected = ex.mean() / ex.std(ddof=1) * math.sqrt(252)
        self.assertAlmostEqual(metrics.sharpe_ratio(rets), expected)

    def test_flat_curve_has_undefined_sharpe(self):
        flat = pd.Series([0.0] * 10)
        self.assertTrue(math.isnan(metrics.sharpe_ratio(flat)))
        self.assertTrue(math.isnan(metrics.sortino_ratio(flat)))


class IndicatorTest(unittest.TestCase):

    def setUp(self):
        end = pd.Timestamp("2025-12-31")
        self.bars = clean_bars(SyntheticProvider(3).fetch(
            "TEST", end - pd.Timedelta(days=600), end))

    def test_indicators_are_causal(self):
        """Values at bar t must not change when future bars are removed."""
        cut = len(self.bars) // 2
        for agent in (TrendAgent(), ReversionAgent(), VolatilityAgent()):
            full = agent.compute_indicators(self.bars)
            part = agent.compute_indicators(self.bars.iloc[:cut])
            pd.testing.assert_frame_equal(full.iloc[:cut], part,
                                          check_exact=False, rtol=1e-10)

    def test_indicator_ranges(self):
        b = self.bars
        r = ind.rsi(b["Close"]).dropna()
        a = ind.adx(b["High"], b["Low"], b["Close"]).dropna()
        self.assertTrue(((r >= 0) & (r <= 100)).all())
        self.assertTrue(((a["adx"] >= 0) & (a["adx"] <= 100)).all())
        self.assertTrue((ind.atr(b["High"], b["Low"], b["Close"]).dropna()
                         > 0).all())
        bb = ind.bollinger_bands(b["Close"]).dropna()
        self.assertTrue((bb["bb_lower"] <= bb["bb_upper"]).all())

    def test_rsi_extremes(self):
        up = pd.Series(np.arange(1.0, 40.0))
        self.assertEqual(ind.rsi(up).iloc[-1], 100.0)
        flat = pd.Series(np.full(40, 5.0))
        self.assertEqual(ind.rsi(flat).iloc[-1], 50.0)

    def test_donchian_excludes_current_bar(self):
        dc = ind.donchian(self.bars["High"], self.bars["Low"], 20)
        i = 50
        self.assertEqual(dc["dc_upper"].iloc[i],
                         self.bars["High"].iloc[i - 20:i].max())


class BrokerTest(unittest.TestCase):

    def test_orders_fill_at_next_open_not_same_day(self):
        market = synthetic_market(days=60)
        d0, d1 = market.calendar[-3], market.calendar[-2]
        pf = Portfolio("t", 100_000)
        broker = SimulatedBroker(pf, market)
        broker.submit(Order("SPY", "BUY", 5, d0))
        self.assertEqual(broker.process(d0), [])          # same day: no fill
        fills = broker.process(d1)
        self.assertEqual(len(fills), 1)
        self.assertEqual(fills[0].date, d1)
        self.assertEqual(fills[0].market_price,
                         market.open_panel.at[d1, "SPY"])

    def test_buy_is_scaled_down_to_available_cash(self):
        market = synthetic_market(days=60)
        d0, d1 = market.calendar[-3], market.calendar[-2]
        pf = Portfolio("t", 1_000)
        broker = SimulatedBroker(pf, market)
        broker.submit(Order("SPY", "BUY", 1_000_000, d0))
        fills = broker.process(d1)
        self.assertTrue(len(fills) <= 1)
        self.assertGreaterEqual(pf.cash, 0)

    def test_a_buy_cut_below_the_minimum_by_the_cash_is_skipped(self):
        # Cut to the cash, it would buy a share or two that the fee eats.
        market = synthetic_market(days=60)
        d0, d1 = market.calendar[-3], market.calendar[-2]
        price = market.open_panel.at[d1, "SPY"] * market.fx_rate("SPY", d1, "Open")
        cash = min(config.MIN_ORDER_CHF - 10, 3 * price)
        pf = Portfolio("t", cash)
        broker = SimulatedBroker(pf, market)
        broker.submit(Order("SPY", "BUY", 1_000, d0))
        self.assertEqual(broker.process(d1), [])
        self.assertEqual(pf.cash, cash)
        self.assertEqual([why for _, why in broker.rejected],
                         ["insufficient cash"])


    def test_a_newer_order_replaces_one_still_waiting(self):
        """Orders for a market with no session pile up otherwise (the Team
        Manager re-orders each evening): only the newest one may fill."""
        market = synthetic_market(days=60)
        d0, d1, d2 = market.calendar[-4], market.calendar[-3], market.calendar[-2]
        pf = Portfolio("t", 100_000)
        broker = SimulatedBroker(pf, market)
        broker.submit(Order("SPY", "BUY", 5, d0 - pd.Timedelta(days=1)))
        broker.submit(Order("SPY", "BUY", 5, d0))
        broker.submit(Order("QQQ", "BUY", 2, d0))
        self.assertEqual(len(broker.pending), 2)
        # A saved state from before still holds both: they are tidied too.
        broker.load_pending([{"ticker": "SPY", "side": "BUY", "quantity": 5,
                              "created": f"{d:%Y-%m-%d}"}
                             for d in (d0 - pd.Timedelta(days=1), d0)]
                            + broker.pending_to_list()[1:])
        broker.rejected.clear()
        fills = broker.process(d1)
        self.assertEqual(sorted((f.ticker, f.quantity) for f in fills),
                         [("QQQ", 2), ("SPY", 5)])
        self.assertEqual([why for _, why in broker.rejected],
                         ["replaced by a newer order"])
        self.assertEqual(broker.process(d2), [])

    def test_an_order_waiting_over_a_week_expires(self):
        market = synthetic_market(days=60)
        d = market.calendar[-2]
        pf = Portfolio("t", 100_000)
        broker = SimulatedBroker(pf, market)
        broker.submit(Order("SPY", "BUY", 5, d - pd.Timedelta(days=8)))
        broker.submit(Order("QQQ", "BUY", 2, d - pd.Timedelta(days=6)))
        fills = broker.process(d)
        self.assertEqual([f.ticker for f in fills], ["QQQ"])
        self.assertEqual([(o.ticker, why) for o, why in broker.rejected],
                         [("SPY", "expired")])


class HolidaySaleTest(unittest.TestCase):
    """A buy paid for by a sale in a market that has a holiday the next day
    (seen on Thanksgiving, 26 Nov 2026: a US sale waited, the Paris buy it
    paid for was turned down for lack of cash)."""

    def setUp(self):
        self.market = synthetic_market(days=60)
        cal = self.market.calendar
        self.d0, self.d1, self.d2 = cal[-4], cal[-3], cal[-2]
        # New York closed on d1, Europe open.
        self.market.open_panel.loc[self.d1, "SPY"] = math.nan
        self.pf = Portfolio("t", 50_000)
        self.pf.buy(self.d0, "SPY", "USD", 80, 400.0, 0.9)   # ~28,800 CHF
        self.broker = SimulatedBroker(self.pf, self.market)

    def big_buy(self, ticker="NOVN.SW"):
        """A buy the cash can only pay for with the sale's money."""
        unit = self.pf.costs.buy_price_chf(
            self.market.open_panel.at[self.d1, ticker],
            self.market.fx_rate(ticker, self.d1, "Open"),
            self.market.currencies[ticker])
        return int((self.pf.cash + 20_000) // unit)

    def test_the_buy_waits_for_the_sale(self):
        qty = self.big_buy()
        self.broker.submit(Order("SPY", "SELL", 80, self.d0))
        self.broker.submit(Order("NOVN.SW", "BUY", qty, self.d0))
        self.assertEqual(self.broker.process(self.d1), [])
        self.assertEqual(self.broker.rejected, [])
        self.assertEqual(sorted(o.ticker for o in self.broker.pending),
                         ["NOVN.SW", "SPY"])
        fills = self.broker.process(self.d2)
        self.assertEqual([(f.ticker, f.side, f.quantity) for f in fills],
                         [("SPY", "SELL", 80), ("NOVN.SW", "BUY", qty)])
        self.assertEqual(fills[1].date, self.d2)
        self.assertEqual(fills[1].market_price,
                         self.market.open_panel.at[self.d2, "NOVN.SW"])
        self.assertGreaterEqual(self.pf.cash, 0)
        self.assertEqual(self.broker.rejected, [])

    def test_a_buy_the_cash_pays_for_fills_at_once(self):
        self.broker.submit(Order("SPY", "SELL", 80, self.d0))
        self.broker.submit(Order("NOVN.SW", "BUY", 10, self.d0))
        [fill] = self.broker.process(self.d1)
        self.assertEqual((fill.ticker, fill.quantity), ("NOVN.SW", 10))
        self.assertEqual([o.ticker for o in self.broker.pending], ["SPY"])

    def test_without_a_waiting_sale_it_is_cut_to_the_cash_as_before(self):
        qty = self.big_buy()
        self.broker.submit(Order("NOVN.SW", "BUY", qty, self.d0))
        [fill] = self.broker.process(self.d1)
        self.assertLess(fill.quantity, qty)
        self.assertEqual(self.broker.pending, [])

    def test_a_sale_decided_later_does_not_hold_it(self):
        # That sale's money was not part of the plan the buy came from.
        qty = self.big_buy()
        self.broker.submit(Order("NOVN.SW", "BUY", qty, self.d0))
        self.broker.submit(Order("SPY", "SELL", 80,
                                 self.d0 + pd.Timedelta(days=1)))
        [fill] = self.broker.process(self.d1)
        self.assertEqual(fill.ticker, "NOVN.SW")
        self.assertLess(fill.quantity, qty)

    def test_it_still_expires_after_a_week(self):
        qty = self.big_buy()
        old = self.d1 - pd.Timedelta(days=MAX_WAIT_DAYS + 1)
        self.broker.submit(Order("SPY", "SELL", 80, self.d0))
        self.broker.submit(Order("NOVN.SW", "BUY", qty, old))
        self.broker.process(self.d1)
        self.assertIn(("NOVN.SW", "expired"),
                      [(o.ticker, why) for o, why in self.broker.rejected])


class CloseOrderTest(unittest.TestCase):
    """Orders the midday check places for that day's close."""

    @classmethod
    def setUpClass(cls):
        cls.market = synthetic_market(days=60)
        cls.d0, cls.d1 = cls.market.calendar[-3], cls.market.calendar[-2]

    def setUp(self):
        self.pf = Portfolio("t", 100_000)
        self.broker = SimulatedBroker(self.pf, self.market)

    def test_fills_at_that_days_close_never_at_an_open(self):
        self.broker.submit(Order("NOVN.SW", "BUY", 10, self.d0, kind="close"))
        self.assertEqual(self.broker.process(self.d0), [])   # not the open
        [fill] = self.broker.process_close(self.d0)
        self.assertEqual(fill.date, self.d0)
        self.assertAlmostEqual(fill.market_price,
                               self.market.bars["NOVN.SW"].at[self.d0, "Close"])
        self.assertEqual(fill.commission_chf, config.COMMISSION_PER_TRADE_CHF)
        self.assertEqual(self.broker.pending, [])

    def test_a_later_day_does_not_fill_it(self):
        """Neither the next open nor the next close: it lapses."""
        self.broker.submit(Order("NOVN.SW", "BUY", 10, self.d0, kind="close"))
        self.assertEqual(self.broker.process(self.d1), [])
        self.assertEqual(self.broker.process_close(self.d1), [])
        self.assertEqual(self.pf.trades, [])
        self.assertEqual([why for _, why in self.broker.rejected],
                         ["the day it was ordered for had passed"])

    def test_a_holiday_lapses_with_a_reason(self):
        """The forward-filled close of a market with no session that day
        must not be used as a fill price."""
        bars = dict(self.market.bars)
        bars["NOVN.SW"] = bars["NOVN.SW"].drop(self.d0)
        market = MarketData(bars=bars, fx=self.market.fx,
                            currencies=self.market.currencies, source="test")
        broker = SimulatedBroker(self.pf, market)
        broker.submit(Order("NOVN.SW", "BUY", 10, self.d0, kind="close"))
        self.assertEqual(broker.process_close(self.d0), [])
        self.assertEqual([why for _, why in broker.rejected],
                         ["its market was closed that day"])

    def test_sells_first_so_their_money_pays_for_buys(self):
        """An account nearly all in one Swiss stock swaps it for another."""
        bars = self.market.bars
        pf = Portfolio("t", 10_000)
        before = self.market.calendar[-4]
        held = int(9_900 // pf.costs.buy_price_chf(
            bars["NOVN.SW"].at[before, "Close"], 1.0, "CHF"))
        pf.buy(before, "NOVN.SW", "CHF", held,
               bars["NOVN.SW"].at[before, "Close"], 1.0, "seed")
        want = int(5_000 // bars["UBSG.SW"].at[self.d0, "Close"])
        self.assertGreater(want * bars["UBSG.SW"].at[self.d0, "Close"],
                           pf.cash)
        broker = SimulatedBroker(pf, self.market)
        broker.submit(Order("UBSG.SW", "BUY", want, self.d0, kind="close"))
        broker.submit(Order("NOVN.SW", "SELL", held, self.d0, kind="close"))
        fills = broker.process_close(self.d0)
        self.assertEqual([(f.side, f.quantity) for f in fills],
                         [("SELL", held), ("BUY", want)])
        self.assertGreaterEqual(pf.cash, 0)

    def test_saved_and_restored_with_its_kind(self):
        self.broker.submit(Order("NOVN.SW", "BUY", 10, self.d0, kind="close"))
        self.broker.submit(Order("SPY", "BUY", 3, self.d0))
        saved = json.loads(json.dumps(self.broker.pending_to_list()))
        other = SimulatedBroker(self.pf, self.market)
        other.load_pending(saved)
        self.assertEqual(other.pending, self.broker.pending)
        self.assertEqual([o.kind for o in other.pending], ["close", "open"])
        # States saved before orders had a kind hold open orders.
        for o in saved:
            del o["kind"]
        other.load_pending(saved)
        self.assertEqual([o.kind for o in other.pending], ["open", "open"])

    def test_a_split_keeps_it_an_order_for_the_close(self):
        self.broker.submit(Order("NOVN.SW", "BUY", 10, self.d0, kind="close"))
        self.broker.split("NOVN.SW", 2.0)
        self.assertEqual([(o.quantity, o.kind) for o in self.broker.pending],
                         [(20, "close")])

    def test_the_evening_run_fills_it_before_marking_the_day(self):
        sim = Simulator(self.market, build_accounts(
            self.market, [make_agent("benchmark")]))
        sim.run(self.market.calendar[:-3])
        acc = sim.accounts[0]
        # Buy & Hold has spent its cash on SPY: room for the 10 shares (a
        # buy cut down to a share or two by the cash is skipped).
        acc.portfolio.cash += 10 * 2 * float(
            self.market.close_panel["NOVN.SW"].max())
        acc.broker.submit(Order("NOVN.SW", "BUY", 10, self.d0, "midday",
                                kind="close"))
        acc.broker.submit(Order("UBSG.SW", "BUY", 10, self.d1, "midday",
                                kind="close"))
        sim.step(self.d0)
        pf = acc.portfolio
        self.assertIn("NOVN.SW", pf.positions)
        self.assertAlmostEqual(pf.equity_curve.loc[self.d0],
                               pf.equity(self.market.close_chf(self.d0)))
        [fill] = [f for f in acc.activity[-1]["fills"]
                  if f["ticker"] == "NOVN.SW"]
        self.assertTrue(fill["at_close"])
        # The next day's order waits for its own close.
        self.assertEqual([(o.ticker, o.kind) for o in acc.broker.pending],
                         [("UBSG.SW", "close")])

    def test_an_unknown_kind_is_refused(self):
        with self.assertRaises(ValueError):
            Order("SPY", "BUY", 1, self.d0, kind="limit")


class WaitingOrderTest(unittest.TestCase):
    """Orders still waiting for their market (a holiday there)."""

    @classmethod
    def setUpClass(cls):
        cls.market = synthetic_market(days=400)
        cls.day = cls.market.calendar[-2]

    def setUp(self):
        self.agent = make_agent("trend")
        self.agent.prepare(self.market)
        self.pf = Portfolio("t", 10_000)
        self.broker = SimulatedBroker(self.pf, self.market)

    def unit(self, ticker):
        return self.pf.costs.buy_price_chf(*self.agent._quote(ticker,
                                                              self.day))

    def test_their_cash_is_not_spent_again(self):
        from models.base_agent import Action, Signal
        held = int(9_500 // self.unit("SPY"))
        self.broker.submit(Order("SPY", "BUY", held,
                                 self.day - pd.Timedelta(days=1)))
        orders = self.agent.execute_trade(
            [Signal("QQQ", Action.BUY, "test")], self.day, self.pf,
            self.broker)
        spent = sum(o.quantity * self.unit(o.ticker) + 2.0 for o in orders)
        self.assertLessEqual(spent + held * self.unit("SPY") + 2.0,
                             self.pf.cash)

    def test_a_new_order_on_the_same_market_frees_it(self):
        from models.base_agent import Action, Signal
        held = int(9_500 // self.unit("SPY"))
        self.broker.submit(Order("SPY", "BUY", held,
                                 self.day - pd.Timedelta(days=1)))
        orders = self.agent.execute_trade(
            [Signal("SPY", Action.BUY, "test")], self.day, self.pf,
            self.broker)
        self.assertEqual([o.ticker for o in orders], ["SPY"])
        self.assertEqual([o.created for o in self.broker.pending], [self.day])

    def test_no_tiny_orders(self):
        """A position of a few hundred francs would mostly pay fees, and a
        1-share order made with the last cash often fails at the open."""
        from models.base_agent import Action, Signal
        small = Portfolio("t", 3_000)          # 10% = 300 CHF per position
        orders = self.agent.execute_trade(
            [Signal("QQQ", Action.BUY, "test")], self.day, small,
            SimulatedBroker(small, self.market))
        self.assertEqual(orders, [])
        self.assertLess(3_000 * self.agent.params["position_pct"],
                        config.MIN_ORDER_CHF)

    def test_orders_that_did_not_go_through_are_recorded(self):
        sim = Simulator(self.market, build_accounts(
            self.market, [make_agent("benchmark")]))
        cal = self.market.calendar
        sim.run(cal[-12:-3])
        acc = sim.accounts[0]
        old = cal[-3] - pd.Timedelta(days=10)
        acc.broker.submit(Order("QQQ", "BUY", 5, old))
        with self.assertLogs("engine.broker", "WARNING") as logs:
            sim.step(cal[-3])
        entry = acc.activity[-1]
        self.assertEqual(entry["date"], f"{cal[-3]:%Y-%m-%d}")
        self.assertEqual(entry["rejected"], [
            {"ticker": "QQQ", "side": "BUY", "quantity": 5,
             "created": f"{old:%Y-%m-%d}", "why": "expired"}])
        self.assertIn("5 QQQ not filled: expired", logs.output[0])


class BacktestIntegrationTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.market = synthetic_market(days=800, seed=11)
        cls.start = cls.market.calendar[-1] - pd.Timedelta(days=365)
        cls.accounts = run_simulation(cls.market, cls.start).accounts

    def test_every_agent_trades(self):
        for acc in self.accounts:
            self.assertGreater(len(acc.portfolio.trades), 0, acc.agent.name)

    def test_cash_ledger_reconciles(self):
        for acc in self.accounts:
            pf = acc.portfolio
            flows = sum(t.cash_flow_chf for t in pf.trades)
            self.assertAlmostEqual(pf.initial_cash + flows, pf.cash, places=4)
            self.assertGreaterEqual(pf.cash, -1e-6)

    def test_equity_equals_cash_plus_positions(self):
        last = self.market.calendar[-1]
        prices = self.market.close_chf(last)
        for acc in self.accounts:
            pf = acc.portfolio
            self.assertAlmostEqual(pf.equity_curve.iloc[-1],
                                   pf.cash + pf.market_value(prices),
                                   places=4)

    def test_positions_match_trade_log(self):
        for acc in self.accounts:
            log = acc.portfolio.trade_log()
            signed = np.where(log["side"] == "BUY", 1, -1) * log["quantity"]
            net = signed.groupby(log["ticker"]).sum()
            held = {t: p.quantity for t, p in acc.portfolio.positions.items()}
            self.assertEqual({t: int(q) for t, q in net.items() if q}, held)

    def test_no_trades_before_start(self):
        for acc in self.accounts:
            first = min(t.date for t in acc.portfolio.trades)
            self.assertGreater(first, self.start)

    def test_metrics_are_finite(self):
        for acc in self.accounts:
            stats = acc.portfolio.performance()
            for key in ("final_equity_chf", "total_return", "max_drawdown"):
                self.assertTrue(math.isfinite(stats[key]), key)


class PersistenceTest(unittest.TestCase):
    """Saving and restoring mid-run must not change a single trade."""

    def test_split_run_with_save_restore_matches_straight_run(self):
        market = synthetic_market(days=700, seed=5)
        dates = market.calendar[-250:]
        straight = run_simulation(market, dates[0])

        first = Simulator(market, build_accounts(market,
                                                 default_agents(market)))
        first.run(dates[:120])
        saved = json.loads(json.dumps(first.to_dict()))
        resumed = Simulator.from_dict(saved, market)
        resumed.run(dates[120:])

        for a, b in zip(straight.accounts, resumed.accounts):
            self.assertEqual(len(a.portfolio.trades), len(b.portfolio.trades),
                             a.agent.name)
            self.assertAlmostEqual(a.portfolio.cash, b.portfolio.cash,
                                   places=4)
            pd.testing.assert_series_equal(a.portfolio.equity_curve,
                                           b.portfolio.equity_curve)

    def test_daily_run_catches_up_and_is_idempotent(self):
        market = synthetic_market(days=60)
        start = market.calendar[-30]
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state.json"
            mid = market.calendar[-15]
            _, n1 = advance(state, "synthetic", start, mid)
            sim, n2 = advance(state, "synthetic", start, market.calendar[-1])
            _, n3 = advance(state, "synthetic", start, market.calendar[-1])
        self.assertEqual(n1 + n2, 30)
        self.assertEqual(n3, 0)
        self.assertEqual(sim.last_date, market.calendar[-1])

    def test_a_download_behind_the_saved_state_changes_nothing(self):
        """A late run whose download lacks the day another run already
        booked (Yahoo after midnight, Sat 14 Nov 2026) stops cleanly and
        leaves the saved accounts untouched."""
        market = synthetic_market(days=60)
        start, last = market.calendar[-30], market.calendar[-1]
        behind = market.until(market.calendar[-2])
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state.json"
            advance(state, "synthetic", start, last)
            before = state.read_text()
            with mock.patch.object(daily_run, "load_for_state",
                                   lambda *a, **k: behind):
                with self.assertRaises(daily_run.DownloadBehind):
                    advance(state, "synthetic", start, last)
            self.assertEqual(state.read_text(), before)
            # The next download with the day in it carries on as usual.
            sim, n = advance(state, "synthetic", start, last)
        self.assertEqual((n, sim.last_date), (0, last))

    def test_waits_for_the_european_prices(self):
        """A download without Europe's latest day (Yahoo after midnight in
        Zurich) leaves that day for the next run instead of simulating it
        with stale European prices."""
        market = synthetic_market(days=60)
        start, last = market.calendar[-30], market.calendar[-1]
        europe = [t for t in market.bars if t.endswith(daily_run.EUROPE)]
        self.assertTrue(europe)
        late = MarketData(
            bars={t: df.drop(last) if t in europe else df
                  for t, df in market.bars.items()},
            fx=market.fx, currencies=market.currencies, source=market.source)
        self.assertTrue(daily_run.europe_missing(late, last))
        self.assertFalse(daily_run.europe_missing(market, last))
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state.json"
            with mock.patch.object(daily_run, "load_for_state",
                                   lambda *a, **k: late):
                sim, n1 = advance(state, "synthetic", start, last)
            self.assertEqual(sim.last_date, market.calendar[-2])
            self.assertEqual(sim.market.calendar[-1], market.calendar[-2])
            with mock.patch.object(daily_run, "load_for_state",
                                   lambda *a, **k: market):
                sim, n2 = advance(state, "synthetic", start, last)
        self.assertEqual((n1, n2), (29, 1))
        self.assertEqual(sim.last_date, last)

    def test_after_midnight_it_waits_for_europe_then_books_the_day(self):
        """GitHub sometimes starts the evening run hours late, inside
        Yahoo's gap after midnight in Zurich: the run downloads again every
        ten minutes and books the day once Europe's prices are there,
        straight from Yahoo (not the copy on disk)."""
        market = synthetic_market(days=60)
        start, last = market.calendar[-30], market.calendar[-1]
        europe = [t for t in market.bars if t.endswith(daily_run.EUROPE)]
        late = MarketData(
            bars={t: df.drop(last) if t in europe else df
                  for t, df in market.bars.items()},
            fx=market.fx, currencies=market.currencies, source=market.source)
        clock = {"t": pd.Timestamp("2026-11-11 01:00", tz="UTC")}
        calls = []

        def loader(*a, **k):
            calls.append(k.get("cache_dir", "default"))
            # Europe's prices arrive with the third download.
            return market if len(calls) >= 3 else late

        def sleep(seconds):
            clock["t"] += pd.Timedelta(seconds=seconds)

        deadline = daily_run.europe_wait_deadline(clock["t"])
        self.assertEqual(deadline, pd.Timestamp("2026-11-11 03:30", tz="UTC"))
        with tempfile.TemporaryDirectory() as tmp:
            sim, n = advance(Path(tmp) / "state.json", "synthetic", start,
                             last, wait_until=deadline,
                             now_fn=lambda: clock["t"], sleep_fn=sleep,
                             loader=loader)
        self.assertEqual(sim.last_date, last)
        self.assertEqual(n, 30)
        self.assertEqual(calls, ["default", None, None])
        self.assertEqual(clock["t"], pd.Timestamp("2026-11-11 01:20", tz="UTC"))

    def test_the_wait_for_europe_has_an_end(self):
        market = synthetic_market(days=60)
        start, last = market.calendar[-30], market.calendar[-1]
        europe = [t for t in market.bars if t.endswith(daily_run.EUROPE)]
        late = MarketData(
            bars={t: df.drop(last) if t in europe else df
                  for t, df in market.bars.items()},
            fx=market.fx, currencies=market.currencies, source=market.source)
        clock = {"t": pd.Timestamp("2026-11-11 03:00", tz="UTC")}

        def sleep(seconds):
            clock["t"] += pd.Timedelta(seconds=seconds)

        with tempfile.TemporaryDirectory() as tmp:
            sim, _ = advance(Path(tmp) / "state.json", "synthetic", start,
                             last, wait_until=daily_run.europe_wait_deadline(
                                 clock["t"]),
                             now_fn=lambda: clock["t"], sleep_fn=sleep,
                             loader=lambda *a, **k: late)
        self.assertEqual(sim.last_date, market.calendar[-2])
        self.assertLessEqual(clock["t"],
                             pd.Timestamp("2026-11-11 03:30", tz="UTC"))

    def test_no_waiting_before_midnight_in_zurich(self):
        """Before midnight a missing European day is a European holiday:
        the run does not wait for it. (Summer: Zurich is UTC+2.)"""
        wait = daily_run.europe_wait_deadline
        self.assertIsNone(wait(pd.Timestamp("2026-11-10 21:40", tz="UTC")))
        self.assertIsNone(wait(pd.Timestamp("2026-11-11 03:31", tz="UTC")))
        self.assertEqual(wait(pd.Timestamp("2026-07-01 23:30", tz="UTC")),
                         pd.Timestamp("2026-07-02 02:30", tz="UTC"))

    def test_waits_for_new_york_close(self):
        before = pd.Timestamp("2026-10-07 19:00", tz="UTC")  # 15:00 NY
        after = pd.Timestamp("2026-10-07 21:00", tz="UTC")   # 17:00 NY
        self.assertEqual(last_completed_session(before),
                         pd.Timestamp("2026-10-06"))
        self.assertEqual(last_completed_session(after),
                         pd.Timestamp("2026-10-07"))


class StandInPriceTest(unittest.TestCase):

    def test_the_evening_run_publishes_the_ibkr_fund_prices(self):
        class Provider:
            def fetch(self, symbol, start, end):
                if symbol == "IDBZ.L":
                    raise RuntimeError("no data")
                if symbol == "IDTL.L":
                    return pd.DataFrame({"Close": []})
                return pd.DataFrame({"Close": [1.0, 2.0]}, index=pd.to_datetime(
                    ["2026-10-08", "2026-10-09"]))
        out = daily_run.stand_in_prices(pd.Timestamp("2026-10-09"), Provider())
        self.assertEqual(out["SPY"], {"symbol": "CSPX", "exchange": "LSEETF",
                                      "currency": "USD", "price": 2.0,
                                      "date": "2026-10-09"})
        self.assertNotIn("EWZ", out)
        self.assertNotIn("TLT", out)
        self.assertEqual(len(out), len(config.IBKR_STAND_INS) - 2)


class LearningTest(unittest.TestCase):

    def test_monthly_review_picks_a_grid_setting_and_logs_it(self):
        from learning import GRIDS, SAFETY_GRID, expand, retune
        market = synthetic_market(days=1500, seed=9)
        agent = make_agent("volatility", learning=True)
        agent.prepare(market)
        entry = retune(agent, market, market.calendar[-1])
        current = {k: agent.params[k] for k in entry["new"]}
        self.assertEqual(current, entry["new"])
        core = {k: v for k, v in entry["new"].items() if k not in SAFETY_GRID}
        safety = {k: v for k, v in entry["new"].items() if k in SAFETY_GRID}
        old_core = {k: v for k, v in entry["old"].items()
                    if k not in SAFETY_GRID}
        self.assertIn(core, expand(GRIDS["volatility"]) + [old_core])
        self.assertIn(safety, expand(SAFETY_GRID))
        self.assertEqual(agent.learning_log, [entry])
        # Core settings plus up to 7 new mixes of safety rules.
        self.assertLessEqual(entry["tested"],
                             len(expand(GRIDS["volatility"])) + 8)

    def test_paper_lineup_has_learner_and_fixed_twin_per_strategy(self):
        from learning import paper_lineup
        agents = paper_lineup(synthetic_market(days=60))
        self.assertEqual(sum(a.learning for a in agents), 3)
        self.assertEqual(sum("(fixed)" in a.name for a in agents), 3)
        self.assertEqual(len({a.name for a in agents}), len(agents))


if __name__ == "__main__":
    unittest.main()
