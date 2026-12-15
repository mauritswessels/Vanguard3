/* The project journal: how Vanguard3 grew. Every pull request that changes
 * what the agents do or what the website shows adds an entry here (or
 * updates one), newest at the top: a date (YYYY-MM-DD), a title, a short
 * plain-English text and a tag. Work that is merged but not live yet gets
 * pending: true; take it off once it is. The flaw scan flags a journal
 * that falls more than a week behind the merged pull requests. */

export type Tag = "Agents" | "Research" | "Infrastructure" | "Platform";

export interface Entry {
  date: string;
  title: string;
  text: string;
  tag: Tag;
  /** Shown as "in progress" until it is part of the live race. */
  pending?: boolean;
}

export const JOURNAL: Entry[] = [
  {
    date: "2026-12-15", tag: "Infrastructure", title: "Sanofi reaches the broker", pending: true,
    text: "From 25 November the Team Manager held the French drug maker Sanofi (SAN.PA), but every morning Interactive Brokers turned down the copy of that buy, along with the euros bought to pay for it, so the real paper account sat about 5% short of the simulation. The broker calls Sanofi in Paris \"SAN1\", and its \"SAN\" in euros is a Spanish bank, Santander. The bridge now uses the broker's name for Sanofi, and a list in the settings holds any other share the broker names differently. From Wednesday 16 December the morning run buys Sanofi like the other European shares.",
  },
  {
    date: "2026-12-13", tag: "Agents", title: "The midday check waits for New York",
    text: "On 2 December GitHub started the News Analysts' midday check at 07:37 New York time, two hours before New York opened. The check ran with only European prices live, so last evening's US orders could not fill and no US share could trade, and the proper check at 10:37 then found the day already done. A start before 10:00 New York time now does nothing and leaves the day to the check on time.",
  },
  {
    date: "2026-12-06", tag: "Infrastructure", title: "The Day Trader minds its own clock",
    text: "On 2 December GitHub started the Day Trader's morning part at 06:44 New York time, more than three hours before the open. Waiting for the open and trading until 12:45 took longer than GitHub lets one step run, so GitHub stopped it at noon and an alert went out. Each part now stops by itself a little before that limit, saves the day so far and hands over to the next part, so an early start no longer breaks off or raises a false alarm.",
  },
  {
    date: "2026-12-04", tag: "Infrastructure", title: "A first try at Sanofi",
    text: "From 25 November the Team Manager held the French drug maker Sanofi (SAN.PA), but every morning Interactive Brokers turned down the copy of that buy, along with the euros bought to pay for it, so the real paper account sat about 5% short of the simulation. The short name \"SAN\" fits more than one company, and the bridge gave up instead of picking the Paris listing. It now asks the broker for every match and keeps the one on the share's own exchange, and it no longer buys currency for a share the broker cannot find. That was not yet enough: the broker still could not find Sanofi (see 15 December).",
  },
  {
    date: "2026-11-29", tag: "Agents", title: "A holiday no longer costs a trade",
    text: "On Thanksgiving (26 November) New York was closed and Europe was open. One agent had decided the evening before to sell a US share and use the money to buy a French one. The sale had to wait for New York to reopen, so the buy was tried without that money and turned down for lack of cash. Now a buy like that waits for its sale and both go through at the next open.",
  },
  {
    date: "2026-11-13", tag: "Infrastructure", title: "Coping with late starts",
    text: "From 10 November GitHub started the automatic runs 3 to 7 hours late. The Day Trader began after New York had closed and sat out three days, the midday check found the market shut, and on 10 November the evening run started after midnight, when Yahoo briefly has no European prices, so that day was booked a night late. Now a late evening run waits for those prices until 04:30 Swiss time instead of giving up, a late Day Trader first catches up on the checks it missed using 5-minute prices, and the midday check never runs twice in a day. The IBKR server can also start the runs on time itself, once it has a token for it. On 14 November two late runs stopped with an error because Yahoo briefly left out Friday, which an earlier run had already booked; such a run now just stops quietly and changes nothing.",
  },
  {
    date: "2026-11-10", tag: "Platform", title: "The owner's own mix on the race chart",
    text: "The race chart gets one more line: the five shares and funds the owner holds with real money (ASML, Alphabet, TSMC, an S&P 500 fund and a European defence fund). It keeps the same number of shares of each, scaled to 100,000 CHF on 7 October like the accounts, so it shows how the mix moved, not the real amounts. It never trades, pays no costs, is not in the rankings and nothing is copied to IBKR. It is there to compare a small, focused portfolio with the agents day by day.",
  },
  {
    date: "2026-11-04", tag: "Infrastructure", title: "Clearer morning messages", pending: true,
    text: "The Telegram morning update shrinks from four messages to two that take a couple of minutes to read. The first is a picture with two charts, who is ahead of SPY and how the race has gone since launch, with the top three, the last place and the IBKR result underneath. The second gives the details for those four accounts: what they hold and why, their big trades, and what they buy or sell next.",
  },
  {
    date: "2026-11-03", tag: "Agents", title: "A day trader",
    text: "The Day Trader joins the race with its own 100,000 CHF. Instead of deciding once after the close, it checks 50 US shares every 5 minutes on live prices while New York is open, buys shares that break out of their first half hour's range, and sells them the same day. It uses no AI and runs free on GitHub. A day the live run misses is completed on 5-minute prices and marked as replayed. It traded live for the first time on 4 November.",
  },
  {
    date: "2026-10-28", tag: "Infrastructure", title: "A message for every trade",
    text: "Every weekday morning a Telegram message lists each trade the accounts made the day before, with the reason in plain words, and the orders waiting for the next open, so the race can be followed from a phone without opening the website.",
  },
  {
    date: "2026-10-28", tag: "Platform", title: "The research lab gets the platform's look",
    text: "The 3D Research Lab, where a separate agent practises on past prices, gets the same colours, fonts and gold V3 logo as the rest of the platform, with a warm gold 3D scene.",
  },
  {
    date: "2026-10-28", tag: "Platform", title: "Its own address",
    text: "The platform now lives at vanguard3.xyz. The old github.io address forwards there by itself.",
  },
  {
    date: "2026-10-22", tag: "Infrastructure", title: "A full audit, and a scan that keeps looking",
    text: "An audit of the whole project fixed six flaws and four smaller gaps. A flaw scan now checks every change and runs every Sunday: accounts that must add up, the broker's paper-only lock, secrets, and scheduled jobs that fail without telling anyone.",
  },
  {
    date: "2026-10-22", tag: "Infrastructure", title: "Orders the broker accepts",
    text: "US shares now go to Interactive Brokers as limit orders, because the paper account has no US price feed and was cancelling plain market orders.",
  },
  {
    date: "2026-10-22", tag: "Research", title: "Fair comparisons and report cards",
    text: "Every account is compared with the yardsticks over exactly the same days, with an equal mix of all markets as a new yardstick. Every trade is graded against the S&P 500, the News Analysts say how sure they are and are checked on it, and the real IBKR paper account is shown next to the simulated Team Manager.",
  },
  {
    date: "2026-10-21", tag: "Agents", title: "Learners that learn from what they did",
    text: "The AI Learner stops buying and selling the same market a day apart, and both learners now learn from the trades their account really made, not from picks that were turned down or never placed.",
  },
  {
    date: "2026-10-20", tag: "Platform", title: "A new home for the race",
    text: "This platform: a 3D network of every account and market, a profile for every agent with its reasoning, a trade explorer, analytics, research and a written methodology. Built with React, TypeScript and Three.js on the same published results.",
  },
  {
    date: "2026-10-20", tag: "Research", title: "Skill or luck?",
    text: "A study that compares every account with 300 monkeys trading at random under the same rules, and with the S&P 500, and says plainly whether a lead is skill, luck, or too early to tell.",
  },
  {
    date: "2026-10-20", tag: "Infrastructure", title: "Getting the details right",
    text: "Dividends paid into cash and share splits followed, cash kept aside for orders still waiting for their market, every failed order reported, and European prices taken before Yahoo drops them at midnight.",
  },
  {
    date: "2026-10-15", tag: "Agents", title: "An AI reviewer",
    text: "The Opus Learner: the same learning model as the AI Learner, but Claude Opus approves or turns down every pick before it is placed. Does a reviewer improve a simple model?",
  },
  {
    date: "2026-10-14", tag: "Agents", title: "A smarter model, and a weekly report",
    text: "A second News Analyst running on Claude Opus races the Sonnet version on identical news. Every Saturday, Claude now writes a plain-language report of the week from the facts.",
  },
  {
    date: "2026-10-12", tag: "Infrastructure", title: "A real broker",
    text: "A bridge copies one agent into an Interactive Brokers paper account every weekday morning, first from a Mac and then from a small cloud server running IB Gateway, with a message to the phone after every run.",
  },
  {
    date: "2026-10-11", tag: "Research", title: "Keeping it honest",
    text: "The Monkey joins as a yardstick for luck. Learning agents gain optional safety rules, the News Analyst gets a report card graded against the S&P 500, the Team Manager starts backing the best agents, and failed or missed runs raise an alert.",
  },
  {
    date: "2026-10-08", tag: "Agents", title: "Claude reads the news",
    text: "The News Analyst asks Claude for a portfolio after reading hundreds of headlines and every company's quarterly results, and checks again at midday with live prices. The watchlist grows to 108 markets.",
  },
  {
    date: "2026-10-08", tag: "Agents", title: "A machine that teaches itself",
    text: "The AI Learner, a reinforcement-learning account, scores every market from ten price features and updates itself after every close.",
  },
  {
    date: "2026-10-07", tag: "Research", title: "Launch",
    text: "Three rule-based strategies and buy-and-hold SPY start trading 100,000 CHF of paper money each. A walk-forward study picks their settings, each strategy gets a learning version and a fixed twin, and a 3D research lab lets a separate agent practise on past prices.",
  },
];

export const NEXT: string[] = [
  "A longer record: the luck study estimates how many weeks each agent needs before skill can be told from chance.",
  "New agents and new questions as the project continues into university research.",
];
