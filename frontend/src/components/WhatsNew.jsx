// "What's new", folded at the bottom of the Account page. Newest first; keep each line short and plain (about 30 words
// at most). Not shown on the welcome or login screens (Dec 2026 facelift): put details in docs, not here.
// To update: add a line at the top of UPDATES and bump the date.
import React from 'react';

export const UPDATED = 'Dec 15';
export const UPDATES = [
  "New: the Portfolio's risk card shows bad days: what today's holdings would have lost on the worst 1 day in 20 and 1 in 40 over the past year (95% value at risk, 97.5% expected shortfall), options fully re-priced",
  "New: option cards set the volatility they're priced at beside how much the stock has actually moved (past 20 and 60 days), the typical move each implies by expiry, and whether the trade owns or sells volatility",
  "New: 'How the numbers work' now sets the 4% interest rate every option price uses beside the Treasury's own 1- and 3-month bill yields, re-read daily, and says what the gap does to prices",
  "New: each open options trade in the Portfolio has a 'What if it moves?' grid: its gain if the stock jumped up or down today and at expiry, fully re-priced, plus a 5-point volatility shift",
  "New: each open options trade in the Portfolio says where its gain came from: the stock's move, time passing and volatility, adding up to the gain shown",
  "New: option cards now say how much early exercise adds (a binomial tree at the card's own volatility), a share and for the whole trade, instead of calling it small",
  "New: each open options trade in the Portfolio shows its Greeks today (delta, gamma, theta, vega) from the same model as its value, and a line adds up your whole options book",
  "New: 'How the numbers work' now checks the 4% interest rate every option price uses against the rate SPY's and QQQ's own options imply, once a trading day, and says what the gap does to prices and Close Call's odds",
  "Fixed: Close Call's welcome card said the market's favourite came true 64% with nothing to judge it by. It now gives the odds it had (58% on average), whether that gap beats luck, and that the brain's odds have trailed the market's",
  "New: the Brain page's '53% of its #1 picks beat the S&P' now shows how often the average idea for the same beliefs beat it, so the number has a yardstick",
  "New: 'How the numbers work' now says how far our price feed (IEX, one exchange) is from the official closing prices, measured every night on the stocks our ideas name, and how many recent grades would change side on the official closes",
  "Fixed: the Brain page's 'How good is it?' now says its numbers come from practice calls (written with hindsight on past dates) and shows the same #1's score on calls made in real time beside them",
  "Fixed: the Brain page's likely size of the #1's lead said '43 fixed rules' beside '62 ways we tested' with no reason. It now says which ways it leaves out and why (trained models, blends, the stored #1)",
  "Fixed: News no longer marks a stock's move 'before this news' when the story is a later write-up of that move (Birkenstock's Friday drop, posted Sunday). It says the news may predate the post",
  "Fixed: on the market's 1 pm early-close days (Christmas Eve), the app now says regular hours end at 1 pm, and a Close Call for Dec 24 says it settles at the 1 pm close, not 4 pm",
  "New: share positions in the Portfolio held under 90 days get the same early-read line as My beliefs: how often calls going the same way after a week or a month ended the other way",
  "New: before a call reaches its own check, My beliefs says how often calls going the wrong (or right) way after a week or a month ended the other way, so an early read isn't taken for the result",
  "Fixed: an option spread that costs more than the amount you set no longer says nothing fits. Its strikes move closer together until one contract fits ($185/$215 at $1,007 becomes $185/$212.50 at $951 for $1,000), and the card says so",
  "Fixed: Close Call's odds check no longer marks one band of odds 'past luck' by chance. The three bands are three looks at the same questions, so each now has to clear a stricter bar",
  "New: tap Close on a practice options trade to see what closing it for real would get on the listed quotes (sell at the bid, buy back at the ask), beside the practice estimate, and why they differ",
  "Fixed: the Brain page's real-time proof for today's #1 now says how its call count adds up: which of the graded 30-day calls it leaves out (ones the ranker ordered, ones still missing the rule's input) and why",
  "New: Close Call's 'If you traded this for real' says what a real spread would do that practice doesn't: early assignment (most often before an ex-dividend date), ending with shares when the close lands between the strikes, and pin risk",
  "Fixed: the Brain page's activity no longer says 'Retrained the brain' every night when nothing new came in. A run on the same graded calls as the one before now reads 'Re-checked the brain'",
  "New: the Brain page counts how many separate stretches of market back each lead, and tests the lead across those few stretches, so thousands of calls riding the same few moves can't look surer than they are",
  "Fixed: Close Call odds on stocks going ex-dividend before the date. The price drops by the dividend that day, so the odds are now read at the price less it; they sat a few points too high",
  "Fixed: on stocks that pay dividends, option cards now sit at the listed price. The quotes' own volatilities already include the dividend, so it was being counted twice (an XOM call read about $1.86 a share too low)",
  "Fixed: option prices now count the stock's dividends: calls cost less and puts more when an ex-dividend date falls before expiry. Cards and new practice trades say which dividends they allow for",
  "New: 'How the numbers work' (link at the bottom of the Brain page): where prices come from, how calls are graded, when a new way of ranking may go live, how option and Close Call prices are set, and what they leave out",
  "New: stocks now trade 23 hours on weekdays. Portfolio says which session it is (overnight, pre-market, after-hours) and that practice share trades still fill at the 9:30 open",
  "Fixed: on News, tap a 'pts vs S&P' number to see the stock's β, so you can check it: the move minus β × the S&P's. Story mode shows the β again",
  "Fixed: Close Call dates reach about six weeks out again. SPY and the big stocks now list options every day, so the dates stopped about 10 days out; now it's the next two days, then one date a week",
  "Fixed: a sale waiting for the open no longer sells half your shares when the stock splits overnight: it sells the shares yours became, and a waiting buy keeps its dollar amount",
  "Fixed: a Close Call question on a stock that splits keeps its meaning: a 2-for-1 halves the line like the option strikes, and answers are graded on the close as it printed, the same price your trade settles at",
  "Fixed: practice options handle stock splits the way the exchange does: a 2-for-1 turns each contract into two at half the strike, so the split is no gain or loss",
  "Fixed: a stock split no longer looks like a loss on practice shares: 10 shares held into a 2-for-1 become 20 at half the cost each, like a real account",
  "Fixed: practice shares now earn dividends like a real account: shares you held into the ex-dividend date are paid in cash on the pay date (shorts are charged)",
  "New: Portfolio's 'You vs the S&P 500' also allows for risk (each stock's beta), so a stock that simply swings more than the market isn't counted as skill",
  "Fixed: Moving now's \"vs S&P\" allows for each stock's beta, so a stock that usually swings more than the market isn't marked behind on a down day just for that",
  "New: a User Agreement and Privacy notice (Terms and Privacy at the bottom of the welcome screen). Practice money stays free; real-money trading will be a paid plan, coming soon",
  "Fixed: the Brain page's scorecard names which #1 pick its numbers are for and shows that pick's own luck check, so the two no longer seem to disagree",
  "New: the Brain page asks whether the #1 pick's lead is fading: a trend line through its lead over time (and whether that trend is more than noise), plus an early-warning check that says when, if ever, the lead started to look gone",
  "New: each open options trade in your Portfolio shows the same chances from today to expiration: that it ends with a gain on what it cost to open, at its max gain or at its max loss (in dollars), and where the stock has to close for a gain, read from the volatility the trade is marked at",
  "New: option idea cards show the chances their own prices imply at expiration: that the trade ends with a gain, reaches its max gain, or hits its max loss (risk-neutral odds, read from the same volatility as the prices and labelled as not our forecast)",
  "Fixed: a put is never priced below what exercising it pays, on idea cards and in your Portfolio (a $100 put on a $60 stock read $37.84, under the $40 you could exercise it for); listed US options can be exercised any day",
  "Fixed: Portfolio's \"vs the S&P 500\" compares an options trade with the amount of S&P 500 that moved like it when it opened, not the same cash: a $502 SPY call spread acting like 13 shares is matched with about $8,600 of the S&P, so leverage isn't counted as beating the market",
  "New: Portfolio's risk card counts your options trades by the shares they act like today (their delta), and works out a 10% market fall by repricing each one, so a $557 Close Call shows losing at most $557, not the $810 a straight-line estimate says",
  "Fixed: companies whose names say Trust (Digital Realty Trust, Northern Trust) are called stocks, not funds, on Moving now, news search and My beliefs",
  "New: Portfolio shows how much risk you hold: how much your account has tended to move when the S&P 500 moves 1% (its beta), roughly what a 10% market fall would mean in dollars, how much today's mix swung over the past year, and how concentrated it is",
  "Fixed: idea cards name the company the plain way (\"Coinbase Global, Inc.\", not \"Coinbase Global, Inc. Class A Common Stock\")",
  "New: on Portfolio, each stock you sold shows what it did next beside the S&P 500 over the same days (up to 90 days), and a card counts how many you sold at a gain vs at a loss, a common habit worth seeing in your own trades",
  "Fixed: Moving now's \"vs S&P\" is worked out from the moves as shown, so the numbers add up (a stock at 0.0% on a -1.3% day showed +1.4 pts, not +1.3); an option card's dividend dollar figure is the delta it prints times the dividend",
  "New: option cards say what the stock's dividends do to the trade: how much it pays, which ex-dividend dates fall before expiry, and roughly how much allowing for them would change the trade's value (prices still leave dividends out, and now say so with the rate they use)",
  "Fixed: \"If you'd believed this a year ago\" says when the trade and the market comparison disagree (a bearish call whose picks rose 40% while the S&P 500 rose 73% now says they trailed it by 33 pts; calls are graded against the S&P 500)",
  "Fixed: an options ticket puts each % next to its own number (a protective put showed 'worst case $1,645 · 19% of account': 19% is what it ties up, the worst case is 1.6%); Portfolio says how much cash is held for orders waiting for the open",
  "Fixed: Close Call warns when the contracts you type cost more than your practice cash, and won't place that trade (it showed 1,000 contracts as 557% of the account); typing 0 asks for a count",
  "Fixed: My beliefs' summary only says \"Early days\" while your calls are under a week old, and doesn't call a handful of calls \"nice instincts\": too few to tell from luck",
  "Fixed: Moving now calls a fund like QQQ a fund, not a stock, even after the app restarts",
  "Fixed: the share image on My beliefs shows the same score as the call's card (it had averaged the picks instead, so it could read ahead while the card said not playing out yet), and only once the call has a score",
  "Fixed: the brain's practice calls on Moving now stories keep to each story's own read of its companies (it had bought aircraft lessor AerCap on a story the card said hurts it)",
  "Fixed: See how to invest on a Moving now story never suggests betting a company the opposite way to the story's own read of it (a story that hurts DoorDash no longer suggests buying DoorDash)",
  "Fixed: after the close, Close Call reads the closing option smile for any stock people asked about this week, not just the big ones, and an older smile says which day it's from",
  "Fixed: on the Brain page, our #1's real-time score uses the same calls as the live forward test, so the two show one number",
  "New: the Brain page checks our strongest research rules again on calls made in real time, since practice calls were written with hindsight on companies that still trade today, and says when it's too early to judge",
  "New: Close Call checks whether the stocks swung as far as the options priced in, so the record's reason for favourites winning more comes from the data, not a textbook line",
  "New: Close Call checks whether the market's odds mean what they say: how often the favourite won beside the odds it was given, each closing day counted once",
  "Fixed: Close Call no longer calls the brain's lean \"untested\": each question says what its graded record shows (as of Dec 3, its odds had trailed the market's)",
  "New: Baskets show what the exact mix did over the past five years from real prices (yearly return, worst drop, yearly swings) beside the S&P 500, instead of a written guess",
  "Fixed: when the options feed is busy, Close Call retries and offers Try again, instead of saying nothing is listed on a date it had just priced",
  "New: size any practice trade in dollars or % of your account, and sell part of a position or buy more by % or dollars",
  "New: add MarketPlayground to your phone's home screen from Home, after your first call",
  "New: Close Call's brain record lists its latest graded questions, right and wrong, with the close, not just the ones still open",
  "New: the Brain page's luck check asks whether picking the best-looking research rule on half the history would have picked a winner on the other half (probability of backtest overfitting)",
  "New: Share on My beliefs gives each call its own link: the preview shows its 7, 30 and 90-day checks against the S&P 500, misses included, and anything not graded yet says so",
  "New: the Brain page's luck check splits the research into four stretches of time and says whether the #1 pick's lead held in each, not just on average",
  "Fixed: Close Call's odds now include the option smile (skew), checked across many strikes, so they fall steadily as the line rises, even on weekend quotes (SPY Nov 27: $690 had read 55% beside 57% for $695)",
  "Fixed: Close Call reads the odds from a wider spread when the nearest strikes are quoted too loosely to read (SPY's $1 strikes on weekends), so odds no longer rise with the line",
  "Fixed: a Close Call now trades a spread centred on the line, even where the listed strikes are uneven (SPY $700: $695/$705), so YES costs the market's odds, and YES and NO break even at about the same price, between the strikes",
  "New: the Brain page's luck check says whether the strongest research rule picks the same #1 as the app, and how it does where it doesn't",
  "New: option idea cards price each strike at its own implied volatility from listed options, so the skew is in the card's price, max loss and Greeks",
  "New: an option idea's Price check puts the card's own price next to the listed bid/ask for each leg, says why they differ, and totals the whole trade three ways",
  "New: Moving now says when a stock's move came before the news (overnight and weekend stories), so it isn't read as the reaction",
  "New: Close Call shows the listed bid and ask for the same spreads next to the practice price, and the odds you need to break even at the ask",
  "New: Close Call lists the brain's own daily questions, its odds beside the market's, and marks where it took the other side",
  "New: Moving now shows the S&P 500's move, and each stock's move against it, so a market-wide day isn't read as the story",
  "New: the Brain page's luck check shows whether the #1 pick's lead survives without the few giant wins and losses",
  "New: Close Call answers placed as practice trades show what the trade made or lost, and say when that differs from right or wrong",
  "New: Close Call shows how far the stock could move by that date, and flags when options expect a bigger move than usual",
  'New: Portfolio puts each practice trade next to the same money in the S&P 500 over the same days',
  'New: Closed trades on Portfolio: what you put in, what came back, and the gain; expired options settle at the expiration-day close',
  "New: Close Call keeps your record: how often you picked the right side, next to what the market's odds expected",
  'New: "How sure are you?" on your calls, beside how often similar calls came true; later, a score of how well your confidence matched',
  'New: "I\'m wrong if...": write your own test for a call, then mark whether it happened',
  'New: Close Call. Yes or no: will a stock close above a price by a date? Real option odds, the brain\'s lean, fixed-risk practice trades',
  'New: Price check on option ideas: cheap or expensive vs how much the stock moves',
  'New: a confidence badge on the #1 pick, checked on past calls the AI never saw',
  'New: MuLine, our own trend line, on every pick: uptrend or downtrend at a glance',
  "Market's open alerts: the day's top story at 9:35 am ET",
  'Live forward test on the Brain page: real-time calls only, no hindsight',
  'Watch any news story in 30 seconds with Story mode',
  'AI strategists compete daily: only the strong survive',
  'An honest scorecard on the brain page, real numbers only',
  'The brain now learns from 90-day results, not 30',
  'Log in with Face ID',
  'Practice options trades, priced live',
];

// Shown folded on the Account page only (not to first-time visitors): a fix log is not a welcome.
export default function WhatsNew({ max = 4, className = '' }) {
  return (
    <details className={`group rounded-2xl border border-slate-800 bg-slate-900 px-4 py-3 text-left ${className}`}>
      <summary className="flex items-center justify-between cursor-pointer list-none text-sm font-medium">
        <span>What's new</span>
        <span className="text-xs text-slate-500">Updated {UPDATED} <span className="group-open:hidden">+</span><span className="hidden group-open:inline">−</span></span>
      </summary>
      <ul className="mt-3 space-y-2">
        {UPDATES.slice(0, max).map((u) => (
          <li key={u} className="text-sm text-slate-400 leading-snug">{u}</li>
        ))}
      </ul>
    </details>
  );
}
