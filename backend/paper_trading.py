import os
import re
# backend/paper_trading.py
import sqlite3
import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple
from decimal import Decimal, ROUND_HALF_UP, ROUND_DOWN
from dataclasses import dataclass, asdict
from enum import Enum
import threading
import yfinance as yf
from contextlib import contextmanager

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class OrderType(Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"

class OrderStatus(Enum):
    PENDING = "pending"
    FILLED = "filled"
    PARTIAL = "partial"
    CANCELLED = "cancelled"
    REJECTED = "rejected"

class PositionType(Enum):
    LONG = "long"
    SHORT = "short"
    CALL = "call"
    PUT = "put"
    SPREAD = "spread"

@dataclass
class Order:
    order_id: str
    user_id: str
    ticker: str
    order_type: OrderType
    position_type: PositionType
    quantity: int
    price: Optional[Decimal]
    stop_price: Optional[Decimal]
    status: OrderStatus
    strategy_id: str
    belief: str
    created_at: datetime
    filled_at: Optional[datetime] = None
    filled_price: Optional[Decimal] = None
    filled_quantity: int = 0
    commission: Decimal = Decimal('0.00')
    
SHARE_STEP = Decimal('0.0001')  # practice shares are fractional to 4 decimals

# Dividends on practice shares, like a broker pays them: shares held going into the ex-date (bought before that day,
# whether or not they're sold later) are paid quantity x the dividend in cash on the pay date; a short position is
# charged the same amount. Without this, every ex-date's price drop read as a loss with no cash to show for it.
DIV_EVERY = 6 * 3600     # seconds between dividend checks for one account (corporate actions are cached 12 h anyway)
DIV_MAX_TICKERS = 15     # stocks looked up per check (open positions first, then the most recently traded)
DIV_BUDGET = 4.0         # seconds of lookups per portfolio load; the rest wait for the next load (lookups cache 12 h)
_HOLD_SIGN = {"BUY": ("long", 1), "SELL": ("long", -1), "SELL_SHORT": ("short", 1), "BUY_TO_COVER": ("short", -1)}


def _dividends(ticker: str):
    """market.cash_dividends (Alpaca corporate actions), or None without market-data keys (tests, offline dev)."""
    if not os.getenv("ALPACA_API_KEY"):
        return None
    from backend.v4 import market
    return market.cash_dividends(ticker)


def _splits(ticker: str):
    """market.stock_splits (Alpaca corporate actions), or None without market-data keys (tests, offline dev)."""
    if not os.getenv("ALPACA_API_KEY"):
        return None
    from backend.v4 import market
    return market.stock_splits(ticker)


# Stock splits on practice shares, like a broker applies them: shares held going into the split's ex-date become
# shares x ratio (2-for-1: 10 at $200 -> 20 at $100), same total cost, recorded once as a SPLIT transaction (its
# quantity is the shares added, negative for a reverse split; price is the ratio; amount is the shares held into it, not
# money: no cash moves). Without this, the live price halves on a 2-for-1 and
# the position read as a 50% loss. Practice shares are fractional, so a reverse split leaves no cash in lieu.
SPLIT_BUDGET = 3.0       # seconds of lookups per portfolio load (lookups cache 12 h)
_PLAIN_TICKER = re.compile(r"^[A-Z][A-Z.]{0,6}$")


def _split_key(ticker: str, ex_day, side: str) -> str:
    """Stored as the SPLIT transaction's order_id, so each split is applied once: split:<ticker>:<ex-date>:<side>."""
    return f"split:{ticker}:{ex_day.isoformat()}:{side}"


def _ny_day(ts):
    """The New York trading date of a stored timestamp (ISO or sqlite text; no zone = UTC). None if unreadable."""
    from datetime import date as _date
    from zoneinfo import ZoneInfo
    if isinstance(ts, datetime):
        t = ts
    elif isinstance(ts, _date):
        return ts
    else:
        try:
            t = datetime.fromisoformat(str(ts).strip().replace(" ", "T").replace("Z", "+00:00"))
        except ValueError:
            return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return t.astimezone(ZoneInfo("America/New_York")).date()


def _held_into(rows, ticker: str, day) -> Dict[str, Decimal]:
    """{"long": shares, "short": shares} of `ticker` held at the start of `day` (trades on earlier dates only)."""
    out = {"long": Decimal("0"), "short": Decimal("0")}
    for r in rows:
        typ = r["transaction_type"]
        if r["ticker"] != ticker or (typ not in _HOLD_SIGN and typ != "SPLIT"):
            continue
        d = _ny_day(r["executed_at"])
        if d is None or d >= day:
            continue
        if typ == "SPLIT":  # shares a split added (or, reverse, took away): split:<T>:<ex>:<side>
            parts = str(r.get("order_id") or "").split(":")
            side, sign = (parts[3] if len(parts) == 4 and parts[3] in out else "long"), 1
        else:
            side, sign = _HOLD_SIGN[typ]
        out[side] += sign * Decimal(str(r["quantity"]))
    return {k: max(Decimal("0"), v) for k, v in out.items()}


def _order_splits(splits, order_type: str, created_at, through_day) -> Tuple[Decimal, List[dict]]:
    """(product of ratios, [splits]) of the splits that change an order waiting for the open, the way a broker adjusts
    open orders on the ex-date (2-for-1: 10 shares become 20, the price estimate halves; same money). A split counts
    when its ex-date is on or before `through_day` (the fill's session, or the next open for a preview) and:
    - a sale (order_type 'close'): its ex-date is after the New York day the sale was placed. That's exactly when the
      position the sale was sized from hadn't been split yet (close_position applies splits up to that day first).
    - a buy or short: the order was placed before that ex-date's 9:30 open, when the price estimate was pre-split."""
    placed = _ny_day(created_at)
    try:
        t = datetime.fromisoformat(str(created_at).strip().replace(" ", "T").replace("Z", "+00:00"))
        t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except ValueError:
        t = None
    if placed is None or t is None or through_day is None:
        return Decimal("1"), []
    from backend.v4 import market as _m
    out, ratio = [], Decimal("1")
    for sp in sorted(splits or [], key=lambda x: x.get("ex_date")):
        ex, r = sp.get("ex_date"), float(sp.get("ratio") or 0)
        if not ex or r <= 0 or abs(r - 1) < 1e-9 or ex > through_day:
            continue
        hit = ex > placed if order_type == 'close' else _m._session_open_dt(ex.isoformat()) > t
        if hit:
            out.append({"ex_date": ex, "ratio": r})
            ratio *= Decimal(str(r))
    return ratio, out


def _div_key(ticker: str, ex_day, side: str) -> str:
    """Stored as the DIVIDEND transaction's order_id, so each payment is made once: div:<ticker>:<ex-date>:<side>."""
    return f"div:{ticker}:{ex_day.isoformat()}:{side}"


def _shares_txt(q) -> str:
    """2.5 shares, 1 share: for sale messages."""
    n = float(q)
    t = f"{n:,.4f}".rstrip("0").rstrip(".")
    return f"{t} share{'' if n == 1 else 's'}"


def _clock() -> dict:
    """Market open/closed from the shared v4 market clock (Alpaca, holiday-aware)."""
    try:
        from backend.v4 import market as _m
        return _m.clock()
    except Exception:
        return {"is_open": True}


def _session(clk: dict) -> dict:
    """Part of the 23/5 trading day now (overnight, pre-market, ...), regular hours from the clock above."""
    try:
        from backend.v4 import market as _m
        return _m.session_at(regular_open=bool(clk.get("is_open")))
    except Exception:
        return {"session": "regular" if clk.get("is_open") else "closed", "label": "", "next_start": None}


def _wait_why(clk: dict) -> str:
    try:
        from backend.v4 import market as _m
        return _m.wait_reason(_session(clk).get("session"))
    except Exception:
        return "The market is closed"


def _market_session(clk: dict) -> dict:
    """For the Portfolio's status line: `session` (regular/pre/after/overnight/pause/closed), its `session_label`,
    and `trades_again_text` (when stocks next trade at all, while closed or paused)."""
    ss = _session(clk)
    return {"session": ss.get("session"), "session_label": ss.get("label"),
            "trades_again_text": _when(ss.get("next_start")) if ss.get("next_start") else None}


def _when(iso) -> str:
    try:
        from backend.v4 import brokerage as _b
        return _b._when(iso)
    except Exception:
        return "next trading day, 9:30am ET"


def _open_after(ticker: str, after_iso: str):
    """(date, opening price) of the first session that opened after this order was placed, or None."""
    from backend.v4 import market as _m
    after = datetime.fromisoformat(str(after_iso).replace("Z", "+00:00"))
    if after.tzinfo is None:
        after = after.replace(tzinfo=timezone.utc)
    return _m.session_open_after(ticker, after)


def _short_aware(position_type, qty, avg, cur):
    """(market_value, unrealized_pnl, counts_toward_account) for one share position, in Decimal.
    A long is worth qty x price. A short's market_value is what it would cost to buy the shares back (shown as a size),
    its gain is (sold price - price now) x qty, and only that gain counts toward the account: opening a practice short
    leaves cash unchanged and sets margin aside from buying power, so cash + the short's gain is the account."""
    qty, avg, cur = Decimal(str(qty)), Decimal(str(avg)), Decimal(str(cur))
    mv = qty * cur
    if position_type == PositionType.SHORT.value:
        pnl = (avg - cur) * qty
        return mv, pnl, pnl
    pnl = mv - qty * avg
    return mv, pnl, mv


class PaperTradingEngine:
    def __init__(self, db_path: str = None):
        # MP_DATA_DIR points at a persistent disk on Render so practice portfolios survive deploys.
        if db_path is None:
            data_dir = os.getenv("MP_DATA_DIR", "backend")
            os.makedirs(data_dir, exist_ok=True)
            db_path = os.path.join(data_dir, "paper_trading.db")
        self.db_path = db_path
        # Commission-free, like today's US brokerages for stocks and ETFs (practice should feel like the real thing)
        self.commission_rate = Decimal('0.00')
        self.min_commission = Decimal('0.00')
        self.starting_balance = Decimal('100000.00')  # $100k starting
        self.max_position_size = Decimal('0.20')  # 20% max per position
        self.margin_requirement = Decimal('0.25')  # 25% margin for shorts
        self._lock = threading.Lock()
        self._div_state: Dict[str, dict] = {}  # user -> {"at": time checked, "upcoming": [...]}
        
        self._init_database()
        
    def _init_database(self):
        """Initialize SQLite database with proper schema"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    cash_balance DECIMAL(15,2) NOT NULL DEFAULT 100000.00,
                    equity_value DECIMAL(15,2) NOT NULL DEFAULT 0.00,
                    margin_used DECIMAL(15,2) NOT NULL DEFAULT 0.00,
                    buying_power DECIMAL(15,2) NOT NULL DEFAULT 100000.00,
                    total_pnl DECIMAL(15,2) NOT NULL DEFAULT 0.00,
                    day_pnl DECIMAL(15,2) NOT NULL DEFAULT 0.00,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    order_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    ticker TEXT NOT NULL,
                    order_type TEXT NOT NULL,
                    position_type TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    price DECIMAL(10,4),
                    stop_price DECIMAL(10,4),
                    status TEXT NOT NULL,
                    strategy_id TEXT NOT NULL,
                    belief TEXT NOT NULL,
                    created_at TIMESTAMP NOT NULL,
                    filled_at TIMESTAMP,
                    filled_price DECIMAL(10,4),
                    filled_quantity REAL DEFAULT 0,
                    commission DECIMAL(8,2) DEFAULT 0.00,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS positions (
                    position_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    ticker TEXT NOT NULL,
                    position_type TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    avg_price DECIMAL(10,4) NOT NULL,
                    current_price DECIMAL(10,4) NOT NULL,
                    market_value DECIMAL(15,2) NOT NULL,
                    unrealized_pnl DECIMAL(15,2) NOT NULL,
                    realized_pnl DECIMAL(15,2) DEFAULT 0.00,
                    day_pnl DECIMAL(15,2) DEFAULT 0.00,
                    strategy_id TEXT NOT NULL,
                    belief TEXT NOT NULL,
                    opened_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    transaction_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    order_id TEXT NOT NULL,
                    ticker TEXT NOT NULL,
                    transaction_type TEXT NOT NULL,  -- BUY, SELL, DIVIDEND, FEE
                    quantity REAL NOT NULL,
                    price DECIMAL(10,4) NOT NULL,
                    amount DECIMAL(15,2) NOT NULL,
                    commission DECIMAL(8,2) NOT NULL,
                    net_amount DECIMAL(15,2) NOT NULL,
                    executed_at TIMESTAMP NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users (user_id),
                    FOREIGN KEY (order_id) REFERENCES orders (order_id)
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS market_data (
                    ticker TEXT NOT NULL,
                    price DECIMAL(10,4) NOT NULL,
                    bid DECIMAL(10,4),
                    ask DECIMAL(10,4),
                    volume INTEGER,
                    timestamp TIMESTAMP NOT NULL,
                    PRIMARY KEY (ticker, timestamp)
                )
            """)
            
            # One row per sale, with what it cost, so a sold position leaves a record (Closed trades on Portfolio).
            conn.execute("""
                CREATE TABLE IF NOT EXISTS closed_trades (
                    trade_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    order_id TEXT NOT NULL,
                    ticker TEXT NOT NULL,
                    position_type TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    avg_price REAL NOT NULL,
                    exit_price REAL NOT NULL,
                    realized_pnl REAL NOT NULL,
                    proceeds REAL NOT NULL,
                    belief TEXT,
                    opened_at TEXT,
                    closed_at TEXT NOT NULL
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_closed_trades_user ON closed_trades(user_id, closed_at)")

            # Create indexes for performance
            conn.execute("CREATE INDEX IF NOT EXISTS idx_orders_user_status ON orders(user_id, status)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_positions_user ON positions(user_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_transactions_user ON transactions(user_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_market_data_ticker ON market_data(ticker)")
            
    @contextmanager
    def _get_db_connection(self):
        """Context manager for database connections"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            conn.close()
            
    def _get_real_market_price(self, ticker: str) -> Decimal:
        """Latest price from the same feed the idea cards use (Alpaca via backend.v4.market), then Yahoo, then
        the last price we cached. Never a made-up number: if nothing is available the trade is refused."""
        try:
            from backend.v4 import market as _m
            p = float(_m.latest_price(ticker))
            if p > 0:
                return Decimal(str(round(p, 4)))
        except Exception as e:
            logger.warning(f"Primary price feed failed for {ticker}: {e}")
        try:
            stock = yf.Ticker(ticker)
            data = stock.history(period="1d", interval="1m")
            if not data.empty:
                latest_price = data['Close'].iloc[-1]
                return Decimal(str(round(latest_price, 4)))
        except Exception as e:
            logger.warning(f"Failed to fetch price for {ticker}: {e}")
        cached = self._get_cached_price(ticker)
        if cached is None:
            raise ValueError(f"Couldn't get a live price for {ticker} right now. Please try again in a minute.")
        return cached

    def _get_cached_price(self, ticker: str) -> Optional[Decimal]:
        """Get last cached price from database"""
        with self._get_db_connection() as conn:
            result = conn.execute("""
                SELECT price FROM market_data 
                WHERE ticker = ? 
                ORDER BY timestamp DESC 
                LIMIT 1
            """, (ticker,)).fetchone()
            
            if result:
                return Decimal(str(result['price']))
            
            return None  # no invented fallback prices: a practice fill must be a real price
    
    def _calculate_commission(self, quantity: int, price: Decimal) -> Decimal:
        """Calculate commission based on trade value"""
        trade_value = Decimal(str(quantity)) * Decimal(str(price))
        commission = trade_value * self.commission_rate
        return max(commission, self.min_commission)
    
    def _initialize_user(self, user_id: str) -> None:
        """Initialize new user account"""
        with self._get_db_connection() as conn:
            conn.execute("""
                INSERT OR IGNORE INTO users (user_id, cash_balance, buying_power)
                VALUES (?, ?, ?)
            """, (user_id, self.starting_balance, self.starting_balance))
    
    def execute_paper_trade(self, user_id: str, strategy_data: dict, belief: str):
        """Execute a paper trade with full validation and risk management"""
        with self._lock:
            try:
                self._initialize_user(user_id)
                
                # Extract strategy details
                ticker = strategy_data.get('ticker', '').upper()
                strategy_type = strategy_data.get('type', '')
                trade_legs = strategy_data.get('trade_legs', [])
                
                if not ticker or not trade_legs:
                    return {"status": "error", "message": "Invalid strategy data"}
                
                # Get current market price
                current_price = self._get_real_market_price(ticker)
                
                # Process each trade leg
                orders = []
                total_cost = Decimal('0.00')
                
                # Extract investment amount from strategy data
                target_investment = strategy_data.get('investment_amount', 1000)  # Default $1000 if not specified

                for leg in trade_legs:
                    action = leg.get('action', '').lower()
                    
                    # Calculate optimal position size based on investment amount
                    if 'buy' in action:
                        # For stocks: quantity = investment_amount / price (rounded down)
                        if strategy_data.get('asset_class') == 'options':
                            # For options: account for premium costs
                            estimated_premium = current_price * 0.05  # Rough premium estimate
                            quantity = max(1, int(target_investment / (estimated_premium * 100)))  # Options are per 100 shares
                        else:
                            # For stocks: fractional shares, like real brokers, so $1,000 buys $1,000 of the stock
                            # (whole shares meant $1,000 of a $5,000 stock bought $5,000, and $1,000 of a $185 one bought $925).
                            quantity = (Decimal(str(target_investment)) / current_price).quantize(SHARE_STEP, rounding=ROUND_DOWN)
                            if quantity <= 0:
                                return {"status": "error", "message": f"That amount is too small to buy any {ticker}. Try at least $1."}
                    else:
                        quantity = Decimal(str(leg.get('quantity', 1)))  # Keep original for sell orders
                    
                    # Determine position type
                    if 'buy' in action:
                        position_type = PositionType.LONG
                        cost = quantity * current_price
                    elif 'sell' in action:
                        position_type = PositionType.SHORT
                        cost = quantity * current_price * self.margin_requirement
                    else:
                        continue
                    
                    commission = self._calculate_commission(quantity, current_price)
                    total_cost += cost + commission
                    
                    # Create order
                    order = Order(
                        order_id=str(uuid.uuid4()),
                        user_id=user_id,
                        ticker=ticker,
                        order_type=OrderType.MARKET,
                        position_type=position_type,
                        quantity=quantity,
                        price=current_price,
                        stop_price=None,
                        status=OrderStatus.PENDING,
                        strategy_id=str(uuid.uuid4()),
                        belief=belief,
                        created_at=datetime.now(),
                        commission=commission
                    )
                    orders.append(order)
                
                # Validate buying power
                user_data = self._get_user_data(user_id)
                if total_cost > user_data['buying_power']:
                    return {
                        "status": "error", 
                        "message": f"Insufficient buying power. Required: ${total_cost}, Available: ${user_data['buying_power']}"
                    }
                
                # Market closed: queue the orders like a real broker would. Buying power is held now;
                # the fill happens at the next session's opening price (see _fill_queued).
                clk = _clock()
                if not clk.get("is_open"):
                    now_utc = datetime.now(timezone.utc)
                    with self._get_db_connection() as conn:
                        for order in orders:
                            conn.execute("""
                                INSERT INTO orders
                                (order_id, user_id, ticker, order_type, position_type, quantity,
                                 price, status, strategy_id, belief, created_at, commission)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """, (order.order_id, order.user_id, order.ticker, order.order_type.value,
                                  order.position_type.value, order.quantity, float(order.price),
                                  OrderStatus.PENDING.value, order.strategy_id, order.belief,
                                  now_utc.isoformat(), float(order.commission)))
                        conn.execute("UPDATE users SET buying_power = buying_power - ? WHERE user_id = ?",
                                     (float(total_cost), user_id))
                    return {
                        "status": "queued",
                        "message": f"{_wait_why(clk)}, so practice share orders wait for the regular open. Your {ticker} order "
                                   f"is queued and fills at the opening price ({_when(clk.get('next_open'))}). The price "
                                   f"can be different from now.",
                        "next_open": clk.get("next_open"),
                        "orders": [asdict(o) for o in orders],
                        "total_cost": float(total_cost),
                        "current_price": float(current_price),
                    }

                # Execute orders
                executed_orders = []
                with self._get_db_connection() as conn:
                    for order in orders:
                        # Fill order immediately (paper trading)
                        order.status = OrderStatus.FILLED
                        order.filled_at = datetime.now()
                        order.filled_price = current_price
                        order.filled_quantity = order.quantity
                        
                        # Insert order record
                        conn.execute("""
                            INSERT INTO orders 
                            (order_id, user_id, ticker, order_type, position_type, quantity, 
                             price, status, strategy_id, belief, created_at, filled_at, 
                             filled_price, filled_quantity, commission)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            order.order_id, order.user_id, order.ticker, 
                            order.order_type.value, order.position_type.value,
                            order.quantity, order.price, order.status.value,
                            order.strategy_id, order.belief, order.created_at,
                            order.filled_at, order.filled_price, order.filled_quantity,
                            order.commission
                        ))
                        
                        # Create/update position
                        self._update_position(conn, order, current_price)
                        
                        # Record transaction
                        transaction_type = "BUY" if order.position_type == PositionType.LONG else "SELL_SHORT"
                        net_amount = (order.filled_quantity * order.filled_price) + order.commission
                        
                        conn.execute("""
                            INSERT INTO transactions 
                            (transaction_id, user_id, order_id, ticker, transaction_type,
                             quantity, price, amount, commission, net_amount, executed_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            str(uuid.uuid4()), order.user_id, order.order_id,
                            order.ticker, transaction_type, order.filled_quantity,
                            order.filled_price, order.filled_quantity * order.filled_price,
                            order.commission, net_amount, order.filled_at
                        ))
                        
                        executed_orders.append(order)
                    
                    # Update user cash balance
                    cash_impact = -total_cost if orders[0].position_type == PositionType.LONG else Decimal('0.00')
                    conn.execute("""
                        UPDATE users 
                        SET cash_balance = cash_balance + ?,
                            buying_power = buying_power - ?,
                            last_updated = CURRENT_TIMESTAMP
                        WHERE user_id = ?
                    """, (cash_impact, total_cost, user_id))
                
                # Update market data cache
                self._cache_market_data(ticker, current_price)
                
                return {
                    "status": "success",
                    "message": f"Successfully executed {strategy_type} strategy on {ticker}",
                    "orders": [asdict(order) for order in executed_orders],
                    "total_cost": float(total_cost),
                    "current_price": float(current_price)
                }
                
            except Exception as e:
                logger.error(f"Trade execution failed: {e}")
                return {"status": "error", "message": f"Trade execution failed: {str(e)}"}
    
    def _update_position(self, conn, order: Order, current_price: Decimal):
        """Update or create position from order"""
        # Check if position exists
        existing = conn.execute("""
            SELECT * FROM positions 
            WHERE user_id = ? AND ticker = ? AND position_type = ?
        """, (order.user_id, order.ticker, order.position_type.value)).fetchone()
        
        if existing:
            # Update existing position (average price). sqlite hands back floats; keep the math in Decimal.
            fq = Decimal(str(order.filled_quantity))
            fp = Decimal(str(order.filled_price))
            cp = Decimal(str(current_price))
            old_q = Decimal(str(existing['quantity']))
            old_avg = Decimal(str(existing['avg_price']))
            total_quantity = old_q + fq
            new_avg_price = ((old_q * old_avg) + (fq * fp)) / total_quantity
            market_value, unrealized_pnl, _ = _short_aware(order.position_type.value, total_quantity, new_avg_price, cp)

            conn.execute("""
                UPDATE positions 
                SET quantity = ?, avg_price = ?, current_price = ?,
                    market_value = ?, unrealized_pnl = ?, updated_at = CURRENT_TIMESTAMP
                WHERE position_id = ?
            """, (total_quantity, float(new_avg_price), float(cp),
                  float(market_value), float(unrealized_pnl), existing['position_id']))
        else:
            # Create new position
            market_value, unrealized_pnl, _ = _short_aware(order.position_type.value, order.filled_quantity,
                                                           order.filled_price, current_price)
            market_value, unrealized_pnl = float(market_value), float(unrealized_pnl)
            
            conn.execute("""
                INSERT INTO positions 
                (position_id, user_id, ticker, position_type, quantity, avg_price,
                 current_price, market_value, unrealized_pnl, strategy_id, belief, opened_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                str(uuid.uuid4()), order.user_id, order.ticker, order.position_type.value,
                order.filled_quantity, order.filled_price, current_price,
                market_value, unrealized_pnl, order.strategy_id, order.belief, order.filled_at
            ))
    
    def _cache_market_data(self, ticker: str, price: Decimal):
        """Cache market data for later use. Best effort: a cache hiccup must never turn a trade that
        already went through into an error (two trades in the same second used to do exactly that)."""
        try:
            with self._get_db_connection() as conn:
                conn.execute("""
                    INSERT OR REPLACE INTO market_data (ticker, price, timestamp)
                    VALUES (?, ?, CURRENT_TIMESTAMP)
                """, (ticker, float(price)))
        except Exception as e:
            logger.warning(f"price cache skipped for {ticker}: {e}")
    
    def _get_user_data(self, user_id: str) -> Dict:
        """Get user account data"""
        with self._get_db_connection() as conn:
            result = conn.execute("""
                SELECT * FROM users WHERE user_id = ?
            """, (user_id,)).fetchone()
            
            if result:
                return dict(result)
            return {}
    
    def _pending(self, conn, user_id: str):
        return conn.execute("SELECT * FROM orders WHERE user_id = ? AND status = 'pending' ORDER BY created_at",
                            (user_id,)).fetchall()

    def _fill_queued(self, user_id: str) -> int:
        """Fill orders placed while the market was closed, at the opening price of the next session."""
        from datetime import date as _date
        from backend.v4 import market as _m
        filled = 0
        with self._get_db_connection() as conn:
            pend = [dict(o) for o in self._pending(conn, user_id)]
        hits, adj = {}, {}
        for o in pend:  # price lookups outside the lock; the fill below re-reads what's still pending
            try:
                hit = _open_after(o['ticker'], o['created_at'])
            except Exception as e:
                logger.warning(f"queued fill check failed for {o['ticker']}: {e}")
                continue
            if not hit:
                continue
            hits[o['order_id']] = hit
            # A split between placing the order and the session it fills in: adjust it like a broker would (a sale
            # placed for 10 pre-split shares sells the 20 they became; a buy keeps its money, not its share count).
            try:
                sp = _splits(o['ticker']) if _PLAIN_TICKER.match(str(o['ticker'] or "")) else None
            except Exception as e:
                logger.warning(f"splits {o['ticker']}: {e}")
                sp = None
            ratio, used = _order_splits(sp, o['order_type'], o['created_at'], _date.fromisoformat(hit[0]))
            if used:
                adj[o['order_id']] = (ratio, used)
        # A sale filling on or after a split's ex-date: split the position up to that day first, so it sells the
        # post-split shares at the post-split open (otherwise it sold half the shares at half the price, a fake loss).
        for day in sorted({hits[k][0] for k, v in adj.items()
                           if next(o for o in pend if o['order_id'] == k)['order_type'] == 'close'}):
            try:
                self._apply_splits(user_id, today=_date.fromisoformat(day))
            except Exception as e:
                logger.warning(f"splits before queued sale skipped: {e}")
        with self._lock, self._get_db_connection() as conn:
            for o in self._pending(conn, user_id):
                hit = hits.get(o['order_id'])
                if not hit:
                    continue
                day, open_px = hit
                when = _m._session_open_dt(day).isoformat()  # 9:30 New York with that day's offset (-05:00 in winter)
                px = Decimal(str(round(open_px, 4)))
                ratio, used = adj.get(o['order_id'], (Decimal("1"), []))
                if o['order_type'] == 'close':
                    pos = conn.execute("SELECT * FROM positions WHERE position_id = ? AND user_id = ?",
                                       (o['strategy_id'], user_id)).fetchone()
                    recent = (_ny_day(datetime.now(timezone.utc)) - _date.fromisoformat(day)).days <= 7
                    if pos and used and recent and any(not conn.execute(
                            "SELECT 1 FROM transactions WHERE user_id = ? AND order_id = ?",
                            (user_id, _split_key(o['ticker'], x["ex_date"], pos['position_type']))).fetchone()
                            for x in used):
                        continue  # the split isn't on the position yet (lookup timed out): fill on a later load
                        # (after a week, fill anyway: a stuck sale is worse than one sized from the unsplit position)
                    sell_q = (Decimal(str(o['quantity'])) * ratio).quantize(SHARE_STEP, rounding=ROUND_HALF_UP)
                    if pos:
                        self._close_at(conn, pos, px, executed_at=when, qty=sell_q)
                    conn.execute("UPDATE orders SET status = ?, filled_at = ?, filled_price = ?, filled_quantity = ? WHERE order_id = ?",
                                 ('filled' if pos else 'cancelled', when, float(px),
                                  float(min(sell_q, Decimal(str(pos['quantity'])))) if pos else 0, o['order_id']))
                    filled += 1
                    continue
                qty = Decimal(str(o['quantity']))
                est_px = Decimal(str(o['price']))
                est_comm = Decimal(str(o['commission'] or 0))
                is_long = o['position_type'] == PositionType.LONG.value
                mult = Decimal('1') if is_long else Decimal(str(self.margin_requirement))
                held = qty * est_px * mult + est_comm   # exactly what was set aside when it was placed
                if used and px > 0 and est_px > 0:
                    # Only if the estimate really was on the old scale: the scaled estimate must be nearer the open.
                    # (A pre-market price on the ex-date could already be post-split.)
                    import math
                    if abs(math.log(float(px * ratio / est_px))) < abs(math.log(float(px / est_px))):
                        qty = (qty * ratio).quantize(SHARE_STEP, rounding=ROUND_DOWN)
                        est_px = est_px / ratio   # same money: the hold above doesn't change
                comm = Decimal(str(self._calculate_commission(qty, px)))
                actual = qty * px * mult + comm
                # If it opened higher than the estimate, buy only what the account can afford
                # (the money held for this order + spare buying power), like a real broker would.
                u = conn.execute("SELECT buying_power FROM users WHERE user_id = ?", (user_id,)).fetchone()
                available = held + Decimal(str(u['buying_power'] if u else 0))
                while qty > 0 and actual > available:
                    qty -= max(1, qty // 20)
                    comm = Decimal(str(self._calculate_commission(qty, px))) if qty > 0 else Decimal('0')
                    actual = qty * px * mult + comm
                if qty <= 0:
                    conn.execute("UPDATE orders SET status = 'cancelled' WHERE order_id = ?", (o['order_id'],))
                    conn.execute("UPDATE users SET buying_power = buying_power + ? WHERE user_id = ?", (float(held), user_id))
                    continue
                order = Order(order_id=o['order_id'], user_id=user_id, ticker=o['ticker'], order_type=OrderType.MARKET,
                              position_type=PositionType(o['position_type']), quantity=qty, price=est_px, stop_price=None,
                              status=OrderStatus.FILLED, strategy_id=o['strategy_id'], belief=o['belief'],
                              created_at=o['created_at'], filled_at=when, filled_price=px, filled_quantity=qty, commission=comm)
                conn.execute("UPDATE orders SET status = 'filled', filled_at = ?, filled_price = ?, filled_quantity = ?, commission = ? WHERE order_id = ?",
                             (when, float(px), qty, float(comm), o['order_id']))
                self._update_position(conn, order, px)
                conn.execute("""
                    INSERT INTO transactions (transaction_id, user_id, order_id, ticker, transaction_type,
                                              quantity, price, amount, commission, net_amount, executed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (str(uuid.uuid4()), user_id, o['order_id'], o['ticker'], "BUY" if is_long else "SELL_SHORT",
                      qty, float(px), float(qty * px), float(comm), float(qty * px + comm), when))
                # swap the hold for the real cost
                conn.execute("UPDATE users SET cash_balance = cash_balance - ?, buying_power = buying_power + ? - ? WHERE user_id = ?",
                             (float(actual) if is_long else 0.0, float(held), float(actual), user_id))
                filled += 1
        return filled

    def cancel_queued(self, user_id: str, order_id: str) -> dict:
        """Cancel an order that hasn't filled yet; a held buy gives its buying power back."""
        with self._lock, self._get_db_connection() as conn:
            o = conn.execute("SELECT * FROM orders WHERE order_id = ? AND user_id = ? AND status = 'pending'",
                             (order_id, user_id)).fetchone()
            if not o:
                return {"status": "error", "message": "That order already filled or was cancelled."}
            if o['order_type'] != 'close':
                mult = Decimal('1') if o['position_type'] == PositionType.LONG.value else Decimal(str(self.margin_requirement))
                held = Decimal(str(o['quantity'])) * Decimal(str(o['price'])) * mult + Decimal(str(o['commission'] or 0))
                conn.execute("UPDATE users SET buying_power = buying_power + ? WHERE user_id = ?", (float(held), user_id))
            conn.execute("UPDATE orders SET status = 'cancelled' WHERE order_id = ?", (order_id,))
        return {"status": "cancelled", "message": f"Cancelled the queued {o['ticker']} order."}

    def _credit_dividends(self, user_id: str, today=None, force: bool = False) -> int:
        """Pay (or, on a short, charge) every dividend whose pay date has come on shares held into its ex-date, once
        each, as a DIVIDEND transaction and a cash change. Remembers the ones declared but not yet paid ("upcoming").
        At most every DIV_EVERY per account. Returns how many payments were made. Never raises to the caller."""
        import time as _t
        today = today or _ny_day(datetime.now(timezone.utc))
        st = self._div_state.get(user_id)
        if st and not force and _t.time() - st["at"] < DIV_EVERY:
            return 0
        if len(self._div_state) > 5000:
            self._div_state.clear()
        self._div_state[user_id] = {"at": _t.time(), "upcoming": (st or {}).get("upcoming", [])}
        with self._get_db_connection() as conn:
            rows = [dict(r) for r in conn.execute(
                "SELECT ticker, transaction_type, quantity, executed_at, order_id FROM transactions WHERE user_id = ? "
                "AND transaction_type IN ('BUY', 'SELL', 'SELL_SHORT', 'BUY_TO_COVER', 'SPLIT') ORDER BY executed_at",
                (user_id,)).fetchall()]
            open_now = [r["ticker"] for r in conn.execute("SELECT ticker FROM positions WHERE user_id = ?", (user_id,))]
        if not rows:
            return 0
        order = list(dict.fromkeys(open_now + [r["ticker"] for r in reversed(rows)]))[:DIV_MAX_TICKERS]
        due, upcoming = [], []
        t0 = _t.time()
        for i, tk in enumerate(order):
            if i and _t.time() - t0 > DIV_BUDGET:  # slow feed: finish on a later load rather than stall this one
                self._div_state[user_id]["at"] = 0
                break
            first = min((d for d in (_ny_day(r["executed_at"]) for r in rows if r["ticker"] == tk) if d), default=None)
            try:
                divs = _dividends(tk)
            except Exception as e:
                logger.warning(f"dividends {tk}: {e}")
                divs = None
            for dv in divs or []:
                ex, rate = dv.get("ex_date"), float(dv.get("rate") or 0)
                if not ex or rate <= 0 or first is None or ex <= first or ex > today:
                    continue  # not held into it (or the ex-date hasn't come yet)
                pay = dv.get("pay_date") or ex
                for side, q in _held_into(rows, tk, ex).items():
                    amt = (q * Decimal(str(rate))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    if amt < Decimal("0.01"):
                        continue
                    item = {"ticker": tk, "side": side, "ex_date": ex, "pay_date": pay, "rate": rate,
                            "quantity": q, "amount": amt if side == "long" else -amt}
                    (due if pay <= today else upcoming).append(item)
        self._div_state[user_id]["upcoming"] = [
            {"ticker": u["ticker"], "side": u["side"], "ex_date": u["ex_date"].isoformat(),
             "pay_date": u["pay_date"].isoformat(), "rate": u["rate"], "quantity": float(u["quantity"]),
             "amount": float(u["amount"])} for u in upcoming]
        paid = 0
        if due:
            with self._lock, self._get_db_connection() as conn:
                for d in due:
                    key = _div_key(d["ticker"], d["ex_date"], d["side"])
                    if conn.execute("SELECT 1 FROM transactions WHERE user_id = ? AND order_id = ?",
                                    (user_id, key)).fetchone():
                        continue
                    amt = float(d["amount"])
                    conn.execute("""
                        INSERT INTO transactions (transaction_id, user_id, order_id, ticker, transaction_type,
                                                  quantity, price, amount, commission, net_amount, executed_at)
                        VALUES (?, ?, ?, ?, 'DIVIDEND', ?, ?, ?, 0, ?, ?)
                    """, (str(uuid.uuid4()), user_id, key, d["ticker"], float(d["quantity"]), d["rate"], amt, amt,
                          f"{d['pay_date'].isoformat()}T12:00:00+00:00"))
                    conn.execute("UPDATE users SET cash_balance = cash_balance + ?, buying_power = buying_power + ? "
                                 "WHERE user_id = ?", (amt, amt, user_id))
                    paid += 1
        return paid

    def _apply_splits(self, user_id: str, today=None) -> int:
        """Apply every split whose ex-date has come to the open share positions held into it, once each: quantity x
        ratio, same total cost (avg price / ratio), plus a SPLIT transaction. Returns how many were applied. Lookups are
        cached 12 h in market, so this runs on every portfolio load and before a sale. Never raises to the caller."""
        import time as _t
        today = today or _ny_day(datetime.now(timezone.utc))
        with self._get_db_connection() as conn:
            tickers = list(dict.fromkeys(r["ticker"] for r in conn.execute(
                "SELECT ticker FROM positions WHERE user_id = ? ORDER BY opened_at", (user_id,))))
        tickers = [t for t in tickers if _PLAIN_TICKER.match(str(t or ""))]
        if not tickers:
            return 0
        found = {}
        t0 = _t.time()
        for i, tk in enumerate(tickers):
            if i and _t.time() - t0 > SPLIT_BUDGET:  # slow feed: the rest on a later load
                break
            try:
                sp = _splits(tk)
            except Exception as e:
                logger.warning(f"splits {tk}: {e}")
                sp = None
            sp = [x for x in (sp or []) if x.get("ex_date") and x["ex_date"] <= today and float(x.get("ratio") or 0) > 0
                  and abs(float(x["ratio"]) - 1) > 1e-9]
            if sp:
                found[tk] = sorted(sp, key=lambda x: x["ex_date"])
        if not found:
            return 0
        applied = 0
        with self._lock, self._get_db_connection() as conn:
            for tk, splits in found.items():
                rows = [dict(r) for r in conn.execute(
                    "SELECT ticker, transaction_type, quantity, executed_at, order_id FROM transactions WHERE user_id = ? "
                    "AND ticker = ? AND transaction_type IN ('BUY', 'SELL', 'SELL_SHORT', 'BUY_TO_COVER', 'SPLIT') "
                    "ORDER BY executed_at", (user_id, tk)).fetchall()]
                for sp in splits:
                    ex, ratio = sp["ex_date"], Decimal(str(sp["ratio"]))
                    for pos in conn.execute("SELECT * FROM positions WHERE user_id = ? AND ticker = ?",
                                            (user_id, tk)).fetchall():
                        side = pos["position_type"]
                        key = _split_key(tk, ex, side)
                        if conn.execute("SELECT 1 FROM transactions WHERE user_id = ? AND order_id = ?",
                                        (user_id, key)).fetchone():
                            continue
                        held = _held_into(rows, tk, ex).get(side, Decimal("0"))
                        if held <= 0:
                            continue  # bought on or after the ex-date: already at the new price
                        q, avg = Decimal(str(pos["quantity"])), Decimal(str(pos["avg_price"]))
                        add = (held * ratio).quantize(SHARE_STEP, rounding=ROUND_HALF_UP) - held
                        new_q = q + add
                        if add == 0 or new_q <= 0:
                            continue
                        new_avg = q * avg / new_q
                        conn.execute("UPDATE positions SET quantity = ?, avg_price = ?, updated_at = CURRENT_TIMESTAMP "
                                     "WHERE position_id = ?", (float(new_q), float(new_avg), pos["position_id"]))
                        at = f"{ex.isoformat()}T13:00:00+00:00"  # before that day's open in New York
                        conn.execute("""
                            INSERT INTO transactions (transaction_id, user_id, order_id, ticker, transaction_type,
                                                      quantity, price, amount, commission, net_amount, executed_at)
                            VALUES (?, ?, ?, ?, 'SPLIT', ?, ?, ?, 0, 0, ?)
                        """, (str(uuid.uuid4()), user_id, key, tk, float(add), float(ratio), float(held), at))
                        rows.append({"ticker": tk, "transaction_type": "SPLIT", "quantity": float(add),
                                     "executed_at": at, "order_id": key})
                        rows.sort(key=lambda r: str(r["executed_at"]))
                        applied += 1
        return applied

    def _queued_split_notes(self, queued: List[dict], clk: dict) -> None:
        """Mark orders waiting for the open that a split will change by the time they fill (ex-date on or before the
        next open): `splits` [{ex_date, ratio}], `fill_quantity` and, for buys, `fill_est_price`. Display only; the
        fill itself is adjusted in _fill_queued. Lookups are the cached ones (12 h), within SPLIT_BUDGET."""
        import time as _t
        if not queued:
            return
        nxt = _ny_day(clk.get("next_open")) if clk.get("next_open") and not clk.get("is_open") else None
        through = nxt or _ny_day(datetime.now(timezone.utc))
        t0 = _t.time()
        for i, o in enumerate(queued):
            o["splits"] = []
            if (i and _t.time() - t0 > SPLIT_BUDGET) or not _PLAIN_TICKER.match(str(o["ticker"] or "")):
                continue
            try:
                sp = _splits(o["ticker"])
            except Exception as e:
                logger.warning(f"splits {o['ticker']}: {e}")
                continue
            # Splits after the day it was placed only: a buy placed before the open on the ex-date itself may already
            # have a post-split estimate, which only the opening price can tell (the fill checks; the preview doesn't).
            ratio, used = _order_splits(sp, "close", o["placed_at"], through)
            if not used:
                continue
            o["splits"] = [{"ex_date": x["ex_date"].isoformat(), "ratio": x["ratio"]} for x in used]
            o["fill_quantity"] = float((Decimal(str(o["quantity"])) * ratio).quantize(SHARE_STEP, rounding=ROUND_HALF_UP))
            if o["side"] != "sell":
                o["fill_est_price"] = round(float(Decimal(str(o["est_price"])) / ratio), 4)

    def _split_rows(self, conn, user_id: str) -> List[dict]:
        out = []
        for r in conn.execute("SELECT order_id, ticker, quantity, price, amount FROM transactions "
                              "WHERE user_id = ? AND transaction_type = 'SPLIT' ORDER BY executed_at", (user_id,)):
            parts = str(r["order_id"]).split(":")
            if len(parts) != 4:
                continue
            held = Decimal(str(r["amount"])).quantize(SHARE_STEP)
            out.append({"ticker": r["ticker"], "side": parts[3], "ex_date": parts[2], "ratio": float(r["price"]),
                        "added": float(r["quantity"]), "before": float(held),
                        "after": float(held + Decimal(str(r["quantity"])).quantize(SHARE_STEP))})
        return out

    def _dividend_rows(self, conn, user_id: str) -> List[dict]:
        out = []
        for r in conn.execute("SELECT order_id, ticker, quantity, price, net_amount, executed_at FROM transactions "
                              "WHERE user_id = ? AND transaction_type = 'DIVIDEND' ORDER BY executed_at", (user_id,)):
            parts = str(r["order_id"]).split(":")
            out.append({"ticker": r["ticker"], "side": parts[3] if len(parts) == 4 else "long",
                        "ex_date": parts[2] if len(parts) == 4 else None, "pay_date": str(r["executed_at"])[:10],
                        "rate": float(r["price"]), "quantity": float(r["quantity"]), "amount": float(r["net_amount"])})
        return out

    def get_portfolio(self, user_id: str, force_refresh: bool = True):
        """Get comprehensive portfolio with real-time data"""
        self._initialize_user(user_id)
        try:
            self._fill_queued(user_id)
        except Exception as e:
            logger.warning(f"queued fills skipped: {e}")
        try:
            self._apply_splits(user_id)
        except Exception as e:
            logger.warning(f"splits skipped: {e}")
        try:
            self._credit_dividends(user_id)
        except Exception as e:
            logger.warning(f"dividends skipped: {e}")
        
        with self._get_db_connection() as conn:
            # Get user account data
            user_data = conn.execute("""
                SELECT * FROM users WHERE user_id = ?
            """, (user_id,)).fetchone()
            
            # Get all positions with current prices
            positions = conn.execute("""
                SELECT * FROM positions WHERE user_id = ?
            """, (user_id,)).fetchall()
            
            # Update positions with live prices
            portfolio_positions = []
            total_equity = Decimal('0.00')
            total_unrealized_pnl = Decimal('0.00')
            short_margin = Decimal('0.00')

            divs = self._dividend_rows(conn, user_id)
            splits = self._split_rows(conn, user_id)
            for pos in positions:
                opened = _ny_day(pos['opened_at'])
                pos_divs = [d for d in divs if d["ticker"] == pos['ticker'] and d["side"] == pos['position_type']
                            and (opened is None or (d["ex_date"] or "") > opened.isoformat())]
                pos_splits = [x for x in splits if x["ticker"] == pos['ticker'] and x["side"] == pos['position_type']
                              and (opened is None or x["ex_date"] > opened.isoformat())]
                pos_up = [u for u in (self._div_state.get(user_id) or {}).get("upcoming", [])
                          if u["ticker"] == pos['ticker'] and u["side"] == pos['position_type']]
                try:
                    current_price = self._get_real_market_price(pos['ticker'])
                except ValueError:  # feed down: keep the last mark rather than break the whole portfolio
                    current_price = Decimal(str(pos['current_price'] or pos['avg_price']))
                market_value, unrealized_pnl, counts = _short_aware(pos['position_type'], pos['quantity'],
                                                                    pos['avg_price'], current_price)
                if pos['position_type'] == PositionType.SHORT.value:
                    short_margin += Decimal(str(pos['quantity'])) * Decimal(str(pos['avg_price'])) * self.margin_requirement
                
                # Update position in database
                conn.execute("""
                    UPDATE positions 
                    SET current_price = ?, market_value = ?, unrealized_pnl = ?
                    WHERE position_id = ?
                """, (float(current_price), float(market_value), float(unrealized_pnl), pos['position_id']))
                
                position_data = {
                    'position_id': pos['position_id'],
                    'ticker': pos['ticker'],
                    'position_type': pos['position_type'],
                    'quantity': pos['quantity'],
                    'avg_price': float(pos['avg_price']),
                    'current_price': float(current_price),
                    'market_value': float(market_value),
                    'unrealized_pnl': float(unrealized_pnl),
                    'unrealized_pnl_pct': float((unrealized_pnl / (Decimal(str(pos['quantity'])) * Decimal(str(pos['avg_price'])))) * 100),
                    'strategy_id': pos['strategy_id'],
                    'belief': pos['belief'],
                    'opened_at': pos['opened_at'],
                    # paid into (or, short, taken from) cash since this position opened; not in unrealized_pnl
                    'dividends': round(sum(d["amount"] for d in pos_divs), 2),
                    'dividends_upcoming': pos_up,
                    # splits applied since this position opened: [{ex_date, ratio, added}] (shares and avg already adjusted)
                    'splits': [{k: x[k] for k in ("ex_date", "ratio", "added", "before", "after")} for x in pos_splits],
                }
                portfolio_positions.append(position_data)
                
                total_equity += counts
                total_unrealized_pnl += unrealized_pnl
            
            # Calculate portfolio metrics
            total_value = Decimal(str(user_data['cash_balance'])) + total_equity
            total_return = total_value - self.starting_balance
            total_return_pct = (total_return / self.starting_balance) * 100
            
            clk = _clock()
            queued = [{
                "order_id": o['order_id'], "ticker": o['ticker'],
                "side": "sell" if o['order_type'] == 'close' else ("buy" if o['position_type'] == 'long' else "short"),
                "quantity": o['quantity'], "est_price": float(o['price']), "placed_at": o['created_at'],
            } for o in self._pending(conn, user_id)]
            self._queued_split_notes(queued, clk)
            held_for_orders = Decimal(str(user_data['cash_balance'])) - Decimal(str(user_data['buying_power'])) - short_margin
            return {
                "user_id": user_id,
                "market": {"is_open": bool(clk.get("is_open")), "next_open": clk.get("next_open"),
                           "next_open_text": _when(clk.get("next_open")), **_market_session(clk)},
                "queued_orders": queued,
                "account": {
                    "cash_balance": float(user_data['cash_balance']),
                    "equity_value": float(total_equity),
                    "total_value": float(total_value),
                    "buying_power": float(user_data['buying_power']),
                    "short_margin": round(float(short_margin), 2),
                    "held_for_orders": round(max(0.0, float(held_for_orders)), 2),
                    "day_pnl": float(user_data['day_pnl']),
                    "total_pnl": float(total_return),
                    "total_return_pct": float(total_return_pct),
                    # every dividend paid in (negative: charged on shorts), already inside cash_balance
                    "dividends": round(sum(d["amount"] for d in divs), 2),
                },
                "dividends": divs[-20:],
                "positions": portfolio_positions,
                "summary": {
                    "total_positions": len(portfolio_positions),
                    "unrealized_pnl": float(total_unrealized_pnl),
                    "starting_balance": float(self.starting_balance),
                    "performance_grade": self._calculate_performance_grade(total_return_pct)
                }
            }
    
    def _calculate_performance_grade(self, return_pct: Decimal) -> str:
        """Calculate performance grade A-F"""
        if return_pct >= 20:
            return "A+"
        elif return_pct >= 15:
            return "A"
        elif return_pct >= 10:
            return "B+"
        elif return_pct >= 5:
            return "B"
        elif return_pct >= 0:
            return "C"
        elif return_pct >= -5:
            return "D"
        else:
            return "F"

    def get_leaderboard(self):
        """Get performance leaderboard"""
        with self._get_db_connection() as conn:
            users = conn.execute("""
                SELECT user_id, cash_balance,
                       (SELECT COALESCE(SUM(CASE WHEN position_type = 'short' THEN (avg_price - current_price) * quantity
                                                ELSE market_value END), 0)
                          FROM positions WHERE user_id = users.user_id) as equity_value
                FROM users
            """).fetchall()

            leaderboard = []
            for user in users:
                total_value = user['cash_balance'] + user['equity_value']
                total_return = total_value - float(self.starting_balance)
                total_return_pct = (total_return / float(self.starting_balance)) * 100 if self.starting_balance else 0.0
                leaderboard.append({
                    "user_id": user['user_id'],
                    "total_value": float(total_value),
                    "total_return": float(total_return),
                    "total_return_pct": float(total_return_pct),
                    "performance_grade": self._calculate_performance_grade(total_return_pct),
                })
            
            # Sort by return percentage
            leaderboard.sort(key=lambda x: x["total_return_pct"], reverse=True)
            
            return {"leaderboard": leaderboard[:25]}  # Top 25
    
    def _sell_qty(self, position, qty=None, fraction=None, amount_usd=None, price=None):
        """How many shares a sale covers: all of them, a share count, a fraction (0.25 = a quarter) or a dollar amount
        at `price`. Returns (Decimal shares, None) or (None, error). A sale leaving under $1 or one share step sells it all."""
        held = Decimal(str(position['quantity']))
        px = Decimal(str(price if price is not None else (position['current_price'] or position['avg_price'])))
        try:
            if fraction is not None:
                f = Decimal(str(fraction))
                if not (0 < f <= 1):
                    return None, "Pick a share of the position between 1% and 100%."
                want = held if f == 1 else (held * f).quantize(SHARE_STEP, rounding=ROUND_DOWN)
            elif amount_usd is not None:
                a = Decimal(str(amount_usd))
                if a <= 0:
                    return None, "Type an amount above $0."
                want = (a / px).quantize(SHARE_STEP, rounding=ROUND_DOWN) if px > 0 else held
            elif qty not in (None, ""):
                want = Decimal(str(qty))
                if want <= 0:
                    return None, "Pick at least some shares to sell."
            else:
                want = held
        except Exception:
            return None, "That amount isn't a number."
        if want <= 0:
            return None, f"That amount is too small to sell any {position['ticker']}."
        if want >= held or (held - want) * px < 1 or held - want < SHARE_STEP:
            want = held
        return want, None

    def close_position(self, user_id: str, position_id: str, qty: Optional[int] = None,
                       fraction: Optional[float] = None, amount_usd: Optional[float] = None):
        """Sell a position, all of it or part (shares, a fraction, or dollars), and realize P&L."""
        try:  # a split since the last portfolio load must be applied before shares are sold at the new price
            self._apply_splits(user_id)
        except Exception as e:
            logger.warning(f"splits skipped: {e}")
        with self._lock:
            try:
                with self._get_db_connection() as conn:
                    # Get position
                    position = conn.execute("""
                        SELECT * FROM positions WHERE position_id = ? AND user_id = ?
                    """, (position_id, user_id)).fetchone()
                    
                    if not position:
                        return {"status": "error", "message": "Position not found"}

                    clk = _clock()
                    if not clk.get("is_open"):
                        est = position['current_price'] or position['avg_price']
                        want, err = self._sell_qty(position, qty, fraction, amount_usd, est)
                        if err:
                            return {"status": "error", "message": err}
                        dup = conn.execute("SELECT order_id FROM orders WHERE user_id = ? AND status = 'pending' AND order_type = 'close' AND strategy_id = ?",
                                           (user_id, position_id)).fetchone()
                        if dup:  # one queued sale per position (tapping twice doesn't queue two)
                            return {"status": "queued", "already": True,
                                    "message": f"A sale of {position['ticker']} is already queued for the opening price "
                                               f"({_when(clk.get('next_open'))}). Cancel it first to change it.",
                                    "next_open": clk.get("next_open")}
                        conn.execute("""
                            INSERT INTO orders (order_id, user_id, ticker, order_type, position_type, quantity,
                                                price, status, strategy_id, belief, created_at, commission)
                            VALUES (?, ?, ?, 'close', ?, ?, ?, 'pending', ?, ?, ?, 0)
                        """, (str(uuid.uuid4()), user_id, position['ticker'], position['position_type'],
                              float(want), float(est), position_id, position['belief'], datetime.now(timezone.utc).isoformat()))
                        part = "" if want >= Decimal(str(position['quantity'])) else f"{_shares_txt(want)} of "
                        return {"status": "queued",
                                "message": f"{_wait_why(clk)}, so practice sales wait for the regular open. Selling "
                                           f"{part}{position['ticker']} is queued for the opening price "
                                           f"({_when(clk.get('next_open'))}).",
                                "next_open": clk.get("next_open"), "quantity": float(want)}
                    px = self._get_real_market_price(position['ticker'])
                    want, err = self._sell_qty(position, qty, fraction, amount_usd, px)
                    if err:
                        return {"status": "error", "message": err}
                    return self._close_at(conn, position, px, qty=want)
            except Exception as e:
                logger.error(f"Failed to close position: {e}")
                return {"status": "error", "message": f"Failed to close position: {str(e)}"}

    def _close_at(self, conn, position, current_price, executed_at=None, qty=None):
        """Realize a position, or `qty` shares of it, at a given price (now, or a queued sale at the open)."""
        
        # Calculate realized P&L (sqlite returns floats; keep money math in Decimal)
        current_price = Decimal(str(current_price))
        avg = Decimal(str(position['avg_price']))
        held = Decimal(str(position['quantity']))
        qty_d = held if qty is None else min(held, Decimal(str(qty)))
        partial = qty_d < held
        if position['position_type'] == 'long':
            realized_pnl = (current_price - avg) * qty_d
            proceeds = qty_d * current_price
        else:  # short: buying back costs qty x price now
            realized_pnl = (avg - current_price) * qty_d
            proceeds = qty_d * current_price

        commission = Decimal(str(self._calculate_commission(qty_d, current_price)))
        net_proceeds = proceeds - commission
        if position['position_type'] == 'long':
            cash_in = net_proceeds
            power_in = net_proceeds
        else:
            # Opening the short left cash unchanged and set margin aside from buying power, so covering adds only the
            # gain (or takes the loss) to cash, and gives the margin back. (It used to credit the whole buy-back price.)
            cash_in = realized_pnl - commission
            power_in = qty_d * avg * self.margin_requirement + realized_pnl - commission
        
        # Create closing order
        order_id = str(uuid.uuid4())
        transaction_type = "SELL" if position['position_type'] == 'long' else "BUY_TO_COVER"
        
        executed_at = executed_at or datetime.now(timezone.utc).isoformat()
        # Record transaction
        user_id = position['user_id']
        conn.execute("""
            INSERT INTO transactions 
            (transaction_id, user_id, order_id, ticker, transaction_type,
             quantity, price, amount, commission, net_amount, executed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            str(uuid.uuid4()), user_id, order_id, position['ticker'],
            transaction_type, float(qty_d), float(current_price),
            float(proceeds), float(commission), float(net_proceeds),
            executed_at
        ))
        
        conn.execute("""
            INSERT INTO closed_trades (trade_id, user_id, order_id, ticker, position_type, quantity, avg_price,
                                       exit_price, realized_pnl, proceeds, belief, opened_at, closed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (str(uuid.uuid4()), user_id, order_id, position['ticker'], position['position_type'],
              float(qty_d), float(avg), float(current_price), float(realized_pnl), float(net_proceeds),
              position['belief'], str(position['opened_at'] or ''),
              executed_at))

        # Update user balance
        conn.execute("""
            UPDATE users 
            SET cash_balance = cash_balance + ?,
                buying_power = buying_power + ?,
                total_pnl = total_pnl + ?
            WHERE user_id = ?
        """, (float(cash_in), float(power_in), float(realized_pnl), user_id))
        
        # Remove the position, or keep what's left of it (same cost per share)
        if partial:
            left = held - qty_d
            conn.execute("UPDATE positions SET quantity = ?, market_value = ?, unrealized_pnl = ? WHERE position_id = ?",
                         (float(left), float(left * current_price),
                          float((current_price - avg) * left if position['position_type'] == 'long' else (avg - current_price) * left),
                          position['position_id']))
        else:
            conn.execute("""
                DELETE FROM positions WHERE position_id = ?
            """, (position['position_id'],))
        
        return {
            "status": "success",
            "message": (f"Sold {_shares_txt(qty_d)} of {position['ticker']}; {_shares_txt(held - qty_d)} left" if partial
                        else "Position closed successfully"),
            "quantity": float(qty_d), "remaining": float(held - qty_d) if partial else 0.0,
            "realized_pnl": float(realized_pnl),
            "proceeds": float(net_proceeds),
            "commission": float(commission)
        }

    def closed_trades(self, user_id: str, limit: int = 50) -> list:
        """Sold share positions, newest first: what they cost, what they sold for, the gain.
        Sales from before this record existed come from the transactions table with no cost known."""
        out = []
        with self._get_db_connection() as conn:
            for r in conn.execute("SELECT * FROM closed_trades WHERE user_id = ? ORDER BY closed_at DESC LIMIT ?",
                                  (user_id, limit)).fetchall():
                cost = r['avg_price'] * r['quantity']
                out.append({
                    "kind": "shares", "id": r['trade_id'], "ticker": r['ticker'], "position_type": r['position_type'],
                    "quantity": r['quantity'], "avg_price": round(r['avg_price'], 4), "exit_price": round(r['exit_price'], 4),
                    "cost": round(cost, 2), "proceeds": round(r['proceeds'], 2), "pnl": round(r['realized_pnl'], 2),
                    "pnl_pct": round(r['realized_pnl'] / cost * 100, 2) if cost > 0 else None,
                    "belief": r['belief'], "opened_at": r['opened_at'] or None, "closed_at": r['closed_at'],
                })
            legacy = conn.execute("""
                SELECT * FROM transactions WHERE user_id = ? AND transaction_type IN ('SELL', 'BUY_TO_COVER')
                AND order_id NOT IN (SELECT order_id FROM closed_trades WHERE user_id = ?)
                ORDER BY executed_at DESC LIMIT ?""", (user_id, user_id, limit)).fetchall()
            for t in legacy:
                out.append({
                    "kind": "shares", "id": t['transaction_id'], "ticker": t['ticker'],
                    "position_type": "long" if t['transaction_type'] == 'SELL' else "short",
                    "quantity": t['quantity'], "avg_price": None, "exit_price": round(float(t['price']), 4),
                    "cost": None, "proceeds": round(float(t['net_amount']), 2), "pnl": None, "pnl_pct": None,
                    "belief": None, "opened_at": None, "closed_at": str(t['executed_at']),
                })
        return out

    def evaluate_strategy_performance(self, evaluation_days: int = 7):
        """
        Auto-evaluate paper trading positions to generate ML training data.
        Replaces manual feedback buttons with objective market performance.
        """
        # Calculate cutoff date for mature positions
        cutoff_date = datetime.now() - timedelta(days=evaluation_days)
        
        training_labels = []
        
        with self._get_db_connection() as conn:
            # Get positions old enough to evaluate
            positions = conn.execute("""
                SELECT * FROM positions 
                WHERE opened_at < ?
            """, (cutoff_date,)).fetchall()
            
            for pos in positions:
                # Get current market price
                try:
                    current_price = self._get_real_market_price(pos['ticker'])
                except ValueError:
                    continue
                
                # Calculate P&L percentage
                entry_price = Decimal(str(pos['avg_price']))
                pnl_pct = ((current_price - entry_price) / entry_price) * 100
                
                # Auto-generate training label based on performance
                if pnl_pct >= 5.0:
                    label = "good"
                elif pnl_pct <= -5.0:
                    label = "bad"
                else:
                    label = "neutral"
                
                # Store training data
                training_labels.append({
                    'belief': pos['belief'],
                    'strategy': pos['strategy_id'],
                    'feedback': label,
                    'pnl_pct': float(pnl_pct),
                    'auto_generated': True
                })
        
        return training_labels

    def process_automatic_feedback(self, evaluation_days: int = 7):
        """
        Process paper trading performance and send to ML training pipeline.
        Integrates with existing feedback_handler system.
        """
        from backend.feedback_handler import save_feedback_entry
        
        # Get performance evaluations
        training_data = self.evaluate_strategy_performance(evaluation_days)
        
        processed_count = 0
        for result in training_data:
            # Send to existing feedback system with metadata
            save_feedback_entry(
                belief=result['belief'],
                strategy=result['strategy'], 
                result=result['feedback'],
                user_id="auto_evaluation",
                pnl_percent=result['pnl_pct'],
                source="paper_trading_performance",
                auto_generated=True,
                confidence=abs(result['pnl_pct']) / 10.0,  # Scale confidence
                notes=f"Auto-evaluated after {evaluation_days} days"
            )
            processed_count += 1
        
        return {"processed": processed_count, "message": f"Added {processed_count} automatic feedback entries"}    

# Create the singleton instance
paper_engine = PaperTradingEngine()
