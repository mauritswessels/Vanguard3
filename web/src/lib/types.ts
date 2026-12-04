/* The shapes of the JSON files the bots write to docs/data/ (reporting.py,
 * daily_run.py, midday_news.py, weekly_report.py, walk_forward.py). Fields
 * the app does not read are left out; optional ones may be missing in older
 * files. */

export type Point = [date: string, value: number];

export interface Decision {
  ticker: string;
  action: "BUY" | "SELL" | "HOLD";
  reason: string;
  ordered: boolean;
  score: number | null;
  stop: number | null;
  check: string | null;
  details: {
    target_weight?: number;
    market_view?: string;
    headlines?: string[];
    quarterly?: string;
    [k: string]: unknown;
  };
  date: string;
  time?: string;
  note?: string;
}

export interface Fill {
  id: number;
  date: string;
  decided: string;
  /** "intraday": the Day Trader, bought and sold during the day. */
  session: "open" | "midday" | "intraday" | string;
  ticker: string;
  side: "BUY" | "SELL";
  quantity: number;
  price: number;
  market_price: number;
  fx: number;
  value_chf: number;
  fees_chf: number;
  commission_chf: number;
  cash_flow_chf: number;
  pnl_chf: number | null;
  reason: string;
  decision: Decision | null;
}

export interface Trip {
  id: number;
  ticker: string;
  status: "open" | "closed";
  entry_date: string;
  exit_date: string | null;
  quantity: number;
  entry_price: number;
  exit_price: number | null;
  cost_chf: number;
  size_pct: number;
  holding_days: number;
  fills: number[];
  entry: Decision | null;
  exit: Decision | null;
  entry_fill?: number;
  exit_fill?: number;
  pnl_chf: number;
  pnl_pct: number;
}

export interface Position {
  ticker: string;
  quantity: number;
  entry_date: string;
  avg_cost_chf: number;
  price_chf: number;
  value_chf: number;
  pnl_chf: number;
  pnl_pct: number;
  stop: number | null;
}

export interface PendingOrder {
  ticker: string;
  side: "BUY" | "SELL";
  quantity: number;
  reason: string;
}

export interface DayFill {
  ticker: string;
  side: "BUY" | "SELL";
  quantity: number;
  price: number;
  pnl_chf?: number | null;
  at_open?: boolean;
  /** Ordered at midday in a market without a real-time price, filled at that day's close. */
  at_close?: boolean;
}

export interface Rejected {
  ticker: string;
  side: "BUY" | "SELL";
  quantity: number;
  why: string;
}

export interface Corporate {
  kind: "dividend" | "split";
  ticker: string;
  chf?: number;
  per_share?: number;
  currency?: string;
  shares?: number;
  tax_pct?: number;
  ratio?: number;
  shares_before?: number;
}

export interface Activity {
  date: string;
  time?: "midday" | "intraday" | string;
  fills: DayFill[];
  signals: Decision[];
  rejected?: Rejected[];
  corporate?: Corporate[];
}

export interface Watch {
  ticker: string;
  held: boolean;
  progress: number | null;
  ready: boolean;
  note: string;
}

export interface LearningReview {
  date: string;
  switched: boolean;
  new: Record<string, number>;
  sharpe_old: number | null;
  sharpe_best: number | null;
}

export interface ReportCardCall {
  date: string;
  ticker: string;
  side: "BUY" | "SELL";
  edge_5?: number | null;
  edge_20?: number | null;
}

export interface NewsAI {
  kind: "news";
  model: string;
  status: string;
  decided: string;
  market_view?: string;
  calls: number;
  headlines?: number;
  tokens?: { input: number; output: number };
  est_cost_usd: number;
  midday?: {
    time: string;
    ok: boolean;
    status: string;
    view?: string;
    opening_fills: number;
    trades: number;
    waiting: unknown[];
    prices?: string;
  };
  report_card?: {
    calls: ReportCardCall[];
    graded_5: number;
    hit_rate_5: number | null;
    avg_edge_5: number | null;
    graded_20: number;
    hit_rate_20: number | null;
    avg_edge_20: number | null;
  };
}

export interface LearnerAI {
  kind?: "learner" | "learner_review";
  live_from: string;
  days_learned: number;
  updates: number;
  epsilon: number;
  pretrain?: { from: string; to: string; sessions: number; epochs: number; updates: number };
  td_recent?: number[];
  weights?: Record<"SELL" | "HOLD" | "BUY", Record<string, number>>;
  model?: string;
  status?: string;
  decided?: string;
  calls?: number;
  est_cost_usd?: number;
  review?: {
    date: string;
    view: string;
    picks: { ticker: string; action: "BUY" | "SELL"; approve: boolean; reason: string }[];
  };
}

/** The Day Trader's latest days (models/day_trader_agent.py day_view). */
export interface DayTradingDay {
  date: string;
  /** "live", "live, then replayed" (the live run stopped) or "replayed" (no live run). */
  source: string;
  live_checks: number;
  replayed_checks: number;
  trades: number;
  pnl_chf: number;
  start_chf: number;
  notes: string[];
  fills: {
    time: string; ticker: string; side: "BUY" | "SELL"; quantity: number;
    price: number; pnl_chf: number | null; live: boolean; reason: string;
  }[];
}

export interface DayTrading {
  first_live: string | null;
  params: Record<string, number | string>;
  days: DayTradingDay[];
}

export interface Team {
  backing: Record<string, number>;
  chosen: string;
  why: string;
}

export interface Stats {
  final_equity_chf: number;
  total_return: number;
  cagr: number;
  volatility: number;
  sharpe: number;
  sortino: number;
  max_drawdown: number;
  calmar: number;
  trades: number;
  closed_trades: number;
  win_rate: number | null;
  realized_pnl_chf: number;
  commissions_chf: number;
  slippage_fx_chf: number;
  open_positions: number;
  cash_chf: number;
}

/* Report cards (engine/grading.py): every fill graded against SPY after 5
 * and 20 trading days. An edge above zero is a right call. */
export interface GradeStats {
  graded_5: number; hit_rate_5: number | null; avg_edge_5: number | null; median_edge_5?: number | null;
  graded_20: number; hit_rate_20: number | null; avg_edge_20: number | null; median_edge_20?: number | null;
}

/** How well a News Analyst's stated chances of beating SPY matched what
 *  happened (engine/grading.py calibration); null for agents that state none. */
export interface Calibration {
  horizon: number; stated: number; scored: number;
  brier: number | null; avg_probability: number | null; base_rate: number | null;
  base_rate_brier: number | null; skill: number | null;
  buckets: { from: number; to: number; count: number; avg_probability: number | null; came_true: number | null }[];
}

export interface ReportCard extends GradeStats {
  /** News Analysts only (newer files). */
  calibration?: Calibration | null;
  calls: number;
  pending: number;
  by_side: { buy: GradeStats; sell: GradeStats };
  recent: { date: string; ticker: string; side: "BUY" | "SELL"; decided?: string | null; edge_5?: number; edge_20?: number }[];
}

/** One account against a yardstick over the days both were trading (reporting.py same_days). */
export interface SameDays {
  name: string; from: string; to: string; days: number;
  return: number; yardstick_return: number; difference: number;
}

export interface Agent {
  id: string;
  key: string;
  name: string;
  style: string;
  learning: boolean;
  fixed_twin: boolean;
  benchmark: boolean;
  learning_log: LearningReview[];
  params: Record<string, number | string>;
  stats: Stats;
  equity: Point[];
  cash_chf: number;
  positions: Position[];
  trades: Fill[];
  trips: Trip[];
  activity: Activity[];
  pending_orders: PendingOrder[];
  watch: Watch[] | null;
  ai: NewsAI | LearnerAI | null;
  team: Team | null;
  /** Newer files, Day Trader only: its latest days, trade by trade. */
  day_trading?: DayTrading | null;
  scans: [string, Record<string, number>][] | null;
  events?: { date: string; chf?: number }[];
  /** Newer files: every fill graded against SPY. */
  report_card?: ReportCard | null;
  /** Newer files: the first session it could trade. */
  joined?: string | null;
  /** Newer files: against each yardstick ("benchmark", "equal_weight") over the same days. */
  same_days?: Record<string, SameDays | null>;
}

export interface RunData {
  mode: "paper" | "backtest";
  status?: "live" | "waiting";
  generated_utc: string;
  data_source: string;
  start: string;
  last: string;
  base_currency: string;
  initial_capital_chf: number;
  costs: { commission_chf: number; slippage_bps: number; fx_bps: number };
  currencies: Record<string, string>;
  groups: Record<string, string>;
  agents: Agent[];
  prices: Record<string, Point[]>;
  fx: Record<string, Point[]>;
  /** Newer files: all accounts' report cards side by side. */
  report_cards?: {
    as_of: string; horizons: number[]; benchmark: string;
    accounts: ({ id: string; name: string } & Pick<GradeStats, "graded_5" | "hit_rate_5" | "avg_edge_5" | "graded_20" | "hit_rate_20" | "avg_edge_20">)[];
    pooled: GradeStats;
  };
  /** Newer files: the yardsticks of same_days, with the day each joined. */
  yardsticks?: Record<string, { name: string; joined: string | null } | null>;
}

export interface WeeklyData {
  reports: { week_start: string; week_end: string; generated_utc: string; text: string; model?: string }[];
}

export interface WalkForwardData {
  generated_utc: string;
  data_source: string;
  train_years: number;
  folds: [string, string][];
  agents: {
    key: string;
    name: string;
    folds: {
      test: [string, string];
      params: Record<string, number>;
      train_sharpe: number | null;
      test_return: number;
      test_sharpe: number;
      test_trades: number;
      default_test_return: number;
    }[];
    tuned: { return: number; sharpe: number; max_drawdown: number };
    default: { return: number; sharpe: number; max_drawdown: number };
    tuned_equity: Point[];
    default_equity: Point[];
  }[];
  benchmark: { name: string; return: number; sharpe: number; max_drawdown: number; equity: Point[] };
}

/* data/skill.json (luck_study.py): is each account's lead skill or luck? */
export type Verdict = "skill" | "can't tell yet" | "looks like luck";

export interface SkillPart {
  from: string;
  to: string;
  days: number;
  return: number;
  spy_return: number;
  monkey_median_return: number;
  percentile_vs_monkeys: number;
  verdict: Verdict;
  verdict_vs_spy: Verdict;
  excess_vs_monkey: number;
  excess_vs_monkey_low: number;
  excess_vs_monkey_high: number;
  excess_vs_spy: number;
  excess_vs_spy_low: number;
  excess_vs_spy_high: number;
  p_vs_monkeys: number;
  p_vs_monkeys_adjusted: number;
  p_vs_spy: number;
  p_vs_spy_adjusted: number;
  weeks_needed: number | null;
  weeks_needed_vs_spy: number | null;
  /** Which years: "recent" (the last 5), "before_tuning" (the years before
   *  the settings were picked) or "live". Missing in older files. */
  window?: "recent" | "before_tuning" | "live";
  /** Judged on years its settings were picked from: kept out of the verdict. */
  in_sample?: boolean;
}

export interface SkillWindow {
  from: string; to: string; years: number; days: number; monkeys: number; agents_tested: number;
  monkey_returns: number[]; tuned_since?: string | null;
}

export interface SkillData {
  generated_utc: string;
  as_of: string;
  data_source: string;
  method: string;
  verdict_meanings: Record<Verdict, string>;
  settings: { monkeys: number; years: number; edge: number; alpha: number; min_days: number; [k: string]: number };
  past: SkillWindow | null;
  /** The years before the fixed settings were picked (newer files only). */
  past_before_tuning?: SkillWindow | null;
  live: { from: string; to: string; monkeys: number; agents_tested: number } | null;
  accounts: {
    id: string; key: string; name: string; fixed_twin: boolean; yardstick: boolean;
    verdict: Verdict | null; verdict_from: "live" | "past prices" | null;
    summary: string[];
    past: SkillPart | null;
    live: SkillPart | null;
  }[];
}

/* The IBKR paper account next to the simulated agent it copies
 * (ibkr_summary.py, published by the cloud server to its own repository). */
export interface IbkrRow {
  date: string; results_of: string; same_close: boolean;
  value: number; value_chf: number; cash_chf: number; invested: number; positions: number;
  sim_value_chf: number; sim_invested: number; sim_positions: number;
  return: number | null; sim_return: number | null; difference: number | null;
  return_total: number | null; sim_return_total: number | null; difference_total: number | null;
  holdings_gap: number | null;
  planned: number; sent: number; refused: number; kept_in_cash: number;
  filled: number | null; partly_filled: number | null; not_filled: number | null;
}

export interface IbkrSummary {
  schema: number; generated_utc: string; about: string;
  agent: string; agent_name: string; account_currency: string; since: string;
  latest: {
    date: string; results_of: string; same_close: boolean;
    real: { value: number; currency: string; value_chf: number; cash: number; cash_chf: number; invested: number; positions: number; watchlist_positions: number };
    sim: { value_chf: number; cash_chf: number; invested: number; positions: number };
    tracking: { since: string; holdings_gap: number | null; tracking_error_yearly: number | null; [k: string]: unknown };
    weights: { ticker: string; holds_as: string | null; sim: number; real: number; difference: number }[];
    orders: {
      planned: number; sent: number; refused: number;
      orders: { ticker: string; holds_as: string | null; side: "BUY" | "SELL"; quantity: number; value: number; outcome: string; note?: string }[];
      currency?: { currency: string; side: "BUY" | "SELL"; amount: number; value: number | null; outcome: string; note?: string }[];
      kept_in_cash: { ticker: string; holds_as: string | null; reason: string }[];
    };
    previous_orders: { date: string; sent: number; filled: number; partly_filled: number; not_filled: number } | null;
  };
  history: IbkrRow[];
}

/** The owner's own mix (data/mix.json, owner_mix.py): fixed shares valued
 *  in CHF and scaled to the starting capital. A watch-only line, never an
 *  account. */
export interface MixData {
  name: string; start: string; last: string; capital_chf: number;
  generated_utc: string; data_source: string;
  holdings: { ticker: string; name: string; currency: string; weight_start: number; weight_now: number; return: number }[];
  missing: string[];
  equity: Point[];
}
