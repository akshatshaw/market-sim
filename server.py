import asyncio
import json
import threading
import time
import pandas as pd
from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from market_engine import MarketSimulator

# Global market instance
market = MarketSimulator(initial_price=100.0)
connected_clients: list[WebSocket] = []

def run_market_simulation():
    """Background thread for market simulation"""
    while True:
        market.simulate_tick()
        time.sleep(0.001)  # 1000 ticks per second

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start market simulation thread
    thread = threading.Thread(target=run_market_simulation, daemon=True)
    thread.start()
    # Start broadcast task
    task = asyncio.create_task(broadcast_market_data())
    yield
    task.cancel()

app = FastAPI(lifespan=lifespan)

# Serve static files
STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

df = pd.DataFrame(columns=["Timestamp", "Price", "Bid",
                           "Ask", "Spread", "Spread_Pct",
                           "Total_Trades", "Open", "High", "Low", 
                           "Close", "Volume"])

async def broadcast_market_data():
    """Broadcast market data to all connected clients"""
    while True:
        if connected_clients:
            data = get_market_data()
            message = json.dumps(data)
            df.loc[len(df)] = [int(time.time() * 1000), data['price'], data['bid'], data['ask'],
                               data['spread'], data['spread_pct'], data['total_trades'], 
                               data['candles'][-1]['open'], data['candles'][-1]['high'], data['candles'][-1]['low'], 
                               data['candles'][-1]['close'], data['candles'][-1]['volume']]
            df.to_csv("data.csv", index=False)
            disconnected = []
            for client in connected_clients:
                try:
                    await client.send_text(message)
                except:
                    disconnected.append(client)
            for client in disconnected:
                connected_clients.remove(client)
        await asyncio.sleep(0.001)  # 10 updates per second        

def get_market_data():
    """Get current market data for broadcast"""
    stats = market.get_market_stats()
    candles = market.get_candles()[:]   
    trades = market.get_recent_trades(20)
    
    return {
        'price': round(stats['current_price'], 2),
        'bid': round(stats['best_bid'], 2),
        'ask': round(stats['best_ask'], 2),
        'spread': round(stats['spread'], 4),
        'spread_pct': round(stats['spread_pct'], 3),
        'total_trades': stats['total_trades'],
        'candles': [
            {
                'time': int(c.timestamp * 1000),
                'open': round(c.open, 2),
                'high': round(c.high, 2),
                'low': round(c.low, 2),
                'close': round(c.close, 2),
                'volume': c.volume
            } for c in candles
        ],
        'orderbook': {
            'bids': [[round(p, 2), q] for p, q in stats['order_book']['bids'][:15]],
            'asks': [[round(p, 2), q] for p, q in stats['order_book']['asks'][:15]]
        },
        'trades': [
            {
                'price': round(t.price, 2),
                'qty': t.quantity,
                'side': t.aggressor,
                'time': int(t.timestamp * 1000)
            } for t in trades
        ]
    }

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.append(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        if websocket in connected_clients:
            connected_clients.remove(websocket)

@app.get("/")
async def get_index():
    return FileResponse(STATIC_DIR / "index.html")

if __name__ == "__main__":
    import uvicorn
    print("Starting Market Simulator...")
    print("Open http://127.0.0.1:8000 in your browser")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")
