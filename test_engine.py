from market_engine import MarketSimulator

m = MarketSimulator()
print("Initial state:")
print(f"  Price: {m.current_price}")
stats = m.get_market_stats()
print(f"  Best Bid: {stats['best_bid']}")
print(f"  Best Ask: {stats['best_ask']}")
print(f"  Spread: {stats['spread']}")

print("\nRunning 20 ticks...")
for i in range(20):
    trades = m.simulate_tick()
    if trades:
        print(f"  Tick {i+1}: {len(trades)} trades executed")

print(f"\nAfter simulation:")
print(f"  Total trades: {len(m.trades)}")
print(f"  Current price: {m.current_price}")
print(f"  Candles: {len(m.get_candles())}")

print("\nRecent trades:")
for t in m.get_recent_trades(10):
    print(f"  ${t.price:.2f} x{t.quantity} ({t.aggressor})")
