import random
import time
from collections import deque
from dataclasses import dataclass, field
from typing import List, Dict
import threading

@dataclass
class Order:
    order_id: int
    side: str  # 'buy' or 'sell'
    price: float
    quantity: int
    timestamp: float = field(default_factory=time.time)

@dataclass
class Trade:
    price: float
    quantity: int
    timestamp: float
    aggressor: str  # 'buy' or 'sell'

@dataclass
class Candle:
    timestamp: float
    open: float
    high: float
    low: float
    close: float
    volume: int

class OrderBook:
    def __init__(self):
        self.bids: Dict[float, int] = {}  # price -> total quantity
        self.asks: Dict[float, int] = {}
        self.order_id_counter = 0
        self.lock = threading.Lock()
    
    def add_order(self, side: str, price: float, quantity: int) -> Order:
        with self.lock:
            self.order_id_counter += 1
            order = Order(self.order_id_counter, side, price, quantity)
            
            if side == 'buy':
                self.bids[price] = self.bids.get(price, 0) + quantity
            else:
                self.asks[price] = self.asks.get(price, 0) + quantity
            
            return order
    
    def get_best_bid(self) -> float:
        return max(self.bids.keys()) if self.bids else 0
    
    def get_best_ask(self) -> float:
        return min(self.asks.keys()) if self.asks else float('inf')
    
    def get_spread(self) -> float:
        best_bid = self.get_best_bid()
        best_ask = self.get_best_ask()
        if best_bid > 0 and best_ask < float('inf'):
            return best_ask - best_bid
        return 0.10
    
    def get_mid_price(self) -> float:
        bid = self.get_best_bid()
        ask = self.get_best_ask()
        if bid > 0 and ask < float('inf'):
            return (bid + ask) / 2
        return 100.0
    
    def get_order_book_snapshot(self, levels: int = 10) -> Dict:
        with self.lock:
            sorted_bids = sorted(self.bids.items(), key=lambda x: -x[0])[:levels]
            sorted_asks = sorted(self.asks.items(), key=lambda x: x[0])[:levels]
            return {
                'bids': sorted_bids,
                'asks': sorted_asks,
                'best_bid': sorted_bids[0][0] if sorted_bids else 0,
                'best_ask': sorted_asks[0][0] if sorted_asks else 0,
                'spread': self.get_spread()
            }
            
    def prune_orders(self, current_price: float, max_deviation: float = 0.05):
        """Simulate order cancellations by removing levels too far from price"""
        with self.lock:
            # Prune bids too low
            min_bid = current_price * (1 - max_deviation)
            bids_to_remove = [p for p in self.bids if p < min_bid]
            for p in bids_to_remove:
                del self.bids[p]
            
            # Prune asks too high
            max_ask = current_price * (1 + max_deviation)
            asks_to_remove = [p for p in self.asks if p > max_ask]
            for p in asks_to_remove:
                del self.asks[p]
    
    def match_orders(self) -> List[Trade]:
        """Match crossing orders and generate trades"""
        trades = []
        with self.lock:
            while self.bids and self.asks:
                best_bid = max(self.bids.keys())
                best_ask = min(self.asks.keys())
                
                # Check if orders cross (bid >= ask means trade happens)
                if best_bid >= best_ask:
                    # Trade at mid price
                    trade_price = round((best_bid + best_ask) / 2, 2)
                    trade_qty = min(self.bids[best_bid], self.asks[best_ask])
                    
                    trades.append(Trade(
                        price=trade_price,
                        quantity=trade_qty,
                        timestamp=time.time(),
                        aggressor='buy' if best_bid > best_ask else 'sell'
                    ))
                    
                    # Reduce quantities
                    self.bids[best_bid] -= trade_qty
                    self.asks[best_ask] -= trade_qty
                    
                    # Remove empty price levels
                    if self.bids[best_bid] <= 0:
                        del self.bids[best_bid]
                    if self.asks[best_ask] <= 0:
                        del self.asks[best_ask]
                else:
                    break
        return trades


class MarketSimulator:
    def __init__(self, initial_price: float = 100.0):
        self.order_book = OrderBook()
        self.current_price = initial_price
        self.trades: deque = deque(maxlen=50000)
        self.candles: deque = deque(maxlen=1000)
        self.candle_interval = 5  # seconds per candle
        self.current_candle: Candle = None
        self.lock = threading.Lock()
        
        # Market dynamics
        self.momentum = 0.0  # Price momentum (-1 to 1)
        self.volatility = 0.2  # Base volatility
        
        # Phase 1: Fair Value Driver
        self.fair_value = initial_price
        self.volatility_state = 1.0 # Multiplier for activity regimes
        
        # Initialize order book with tight spread
        self._seed_order_book()
    
    def _seed_order_book(self):
        """Add initial liquidity with tight spread"""
        for i in range(1, 20):
            bid_price = round(self.current_price - i * 0.01, 2)
            ask_price = round(self.current_price + i * 0.01, 2)
            qty = random.randint(100, 300)
            self.order_book.add_order('buy', bid_price, qty)
            self.order_book.add_order('sell', ask_price, qty)
            
    def _update_fair_value(self):
        """Update the hidden fair value using Geometric Brownian Motion"""
        # Random walk with drift
        shock = random.gauss(0, 1) * (self.volatility * 0.005) # Small steps
        self.fair_value *= (1 + shock)
    
    def _generate_random_order(self):
        """Generate orders with realistic maker/taker distribution"""
        # Taker probability - high value means more market orders = more price movement
        taker_probability = 0.6 # Reduced slightly as makers now move price via fair value tracking
        
        # Order flow imbalance creates trends
        # Momentum affects whether we get more buys or sells
        buy_probability = 0.4 + self.momentum * 0.3 
        side = 'buy' if random.random() < buy_probability else 'sell'
        
        best_bid = self.order_book.get_best_bid()
        best_ask = self.order_book.get_best_ask()
        
        is_taker = random.random() < taker_probability
        
        # Phase 4: Realistic Order Sizing (Pareto Distribution)
        # Whales vs Retail: Most orders small, few very large
        base_qty = int(random.paretovariate(2) * 50)
        quantity = max(10, min(base_qty, 2000))
        
        if is_taker:
            # TAKER: Market order - crosses the spread immediately
            if side == 'buy':
                # Buy at ask or higher - will execute immediately
                # Fallback to fair_value if book is empty to prevent stall
                ref_price = best_ask if best_ask < float('inf') else self.fair_value
                price = round(ref_price + random.uniform(0, 0.10), 2)
            else:
                # Sell at bid or lower - will execute immediately
                # Fallback to fair_value if book is empty to prevent stall
                ref_price = best_bid if best_bid > 0 else self.fair_value
                price = round(ref_price - random.uniform(0, 0.10), 2)
        else:
            # MAKER: Limit order - adds to order book, waits
            # Phase 1: Makers center around Fair Value, not just current book mid
            spread_offset = random.uniform(0.01, 0.2)
            if side == 'buy':
                # Place bid relative to fair value
                price = round(self.fair_value - spread_offset, 2)
            else:
                # Place ask relative to fair value
                price = round(self.fair_value + spread_offset, 2)
            
            # Ensure we don't cross spread accidentally as a maker (unless intended)
            if side == 'buy' and price >= best_ask: price = best_ask - 0.01
            if side == 'sell' and price <= best_bid: price = best_bid + 0.01
        
        return side, max(price, 0.01), quantity
    
    def _update_momentum(self, trades: List[Trade]):
        """Update price momentum based on recent trade flow"""
        if not trades:
            # Decay momentum towards zero when no trades
            self.momentum *= 0.75
            return
        
        # Calculate net order flow
        buy_volume = sum(t.quantity for t in trades if t.aggressor == 'buy')
        sell_volume = sum(t.quantity for t in trades if t.aggressor == 'sell')
        total_volume = buy_volume + sell_volume
        
        if total_volume > 0:
            # Order flow imbalance drives momentum
            flow_imbalance = (buy_volume - sell_volume) / total_volume
            # Momentum is a smoothed version of order flow
            self.momentum = 0.7 * self.momentum + 0.3 * flow_imbalance
            # Add some random noise to create regime changes
            self.momentum += random.uniform(-0.2, 0.2)
            self.momentum = max(-0.8, min(0.8, self.momentum))  # Clamp
    
    def _update_candle(self, trade: Trade):
        """Update or create candle based on trade"""
        with self.lock:
            now = trade.timestamp
            candle_start = int(now / self.candle_interval) * self.candle_interval
            
            if self.current_candle is None or self.current_candle.timestamp != candle_start:
                # Save old candle and create new one
                if self.current_candle is not None:
                    self.candles.append(self.current_candle)
                
                self.current_candle = Candle(
                    timestamp=candle_start,
                    open=trade.price,
                    high=trade.price,
                    low=trade.price,
                    close=trade.price,
                    volume=trade.quantity
                )
            else:
                # Update existing candle
                self.current_candle.high = max(self.current_candle.high, trade.price)
                self.current_candle.low = min(self.current_candle.low, trade.price)
                self.current_candle.close = trade.price
                self.current_candle.volume += trade.quantity
    
    def simulate_tick(self):
        """Run one tick of simulation - high frequency trading"""
        # Phase 1: Update Fair Value
        self._update_fair_value()

        # Phase 3: Variable Volatility (Clustering)
        if random.random() < 0.05: # 5% chance to change regime
            self.volatility_state = random.choice([0.5, 1.0, 3.0]) # Calm, Normal, Chaotic

        # Generate multiple orders per tick (Poisson process)
        base_orders = 10
        num_orders = int(random.expovariate(1.0 / base_orders) * self.volatility_state)
        num_orders = max(2, min(num_orders, 50)) # Clamp

        for _ in range(num_orders):
            side, price, qty = self._generate_random_order()
            self.order_book.add_order(side, price, qty)
        
        # Match orders and generate trades
        new_trades = self.order_book.match_orders()
        
        for trade in new_trades:
            self.trades.append(trade)
            self.current_price = trade.price
            self._update_candle(trade)
        
        # Update momentum based on trade flow
        self._update_momentum(new_trades)
        
        # Phase 2: Order Cancellation (Pruning)
        if random.random() < 0.05:
            # FIX: Prune based on fair_value, not current_price. 
            # This prevents deleting valid liquidity when price drifts significantly without trades.
            self.order_book.prune_orders(self.fair_value)
        
        # Refresh liquidity - but not too much (thin book = more volatility)
        if random.random() < 0.3:  # Less frequent liquidity = more price movement
            self._add_liquidity()
        
        return new_trades
    
    def _add_liquidity(self):
        """Add liquidity around current price - makers replenishing the book"""
        # Phase 1: Liquidity centers on Fair Value
        mid = self.fair_value
        # Add thin liquidity at various levels
        for i in range(1, 8):
            bid_price = round(mid - i * 0.01, 2)
            ask_price = round(mid + i * 0.01, 2)
            # Thin liquidity = easier to move price
            self.order_book.add_order('buy', bid_price, random.randint(50, 500))
            self.order_book.add_order('sell', ask_price, random.randint(50, 500))
    
    def get_candles(self) -> List[Candle]:
        with self.lock:
            candles = list(self.candles)
            if self.current_candle:
                candles.append(self.current_candle)
            return candles
    
    def get_recent_trades(self, n: int = 20) -> List[Trade]:
        return list(self.trades)[-n:]
    
    def get_market_stats(self) -> Dict:
        ob_snapshot = self.order_book.get_order_book_snapshot()
        return {
            'current_price': self.current_price,
            'best_bid': ob_snapshot['best_bid'],
            'best_ask': ob_snapshot['best_ask'],
            'spread': ob_snapshot['spread'],
            'spread_pct': (ob_snapshot['spread'] / self.current_price * 100) if self.current_price > 0 else 0,
            'total_trades': len(self.trades),
            'order_book': ob_snapshot
        }
