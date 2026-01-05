import dash # type: ignore
from dash import dcc, html, callback_context# type: ignore
from dash.dependencies import Input, Output# type: ignore
import plotly.graph_objects as go# type: ignore
from plotly.subplots import make_subplots# type: ignore
import threading
import time
from datetime import datetime
from market_engine import MarketSimulator

# Initialize the market simulator
market = MarketSimulator(initial_price=100.0)

# Background thread for market simulation
def run_market():
    while True:
        market.simulate_tick()
        time.sleep(0.01)  # 10 ticks per second

market_thread = threading.Thread(target=run_market, daemon=True)
market_thread.start()

# Dash app
app = dash.Dash(__name__)

app.layout = html.Div([
    html.H1("Live Market Simulator", style={'textAlign': 'center', 'color': "#ffffff"}),
    
    # Stats bar
    html.Div([
        html.Div([
            html.Span("Price: ", style={'fontWeight': 'bold', 'color': "#000000"}),
            html.Span(id='current-price', style={'fontSize': '24px', 'color': '#27ae60'})
        ], style={'display': 'inline-block', 'marginRight': '30px'}),
        html.Div([
            html.Span("Bid: ", style={'fontWeight': 'bold', 'color': "#000000"}),
            html.Span(id='best-bid', style={'color': '#27ae60'})
        ], style={'display': 'inline-block', 'marginRight': '30px'}),
        html.Div([
            html.Span("Ask: ", style={'fontWeight': 'bold', 'color': "#000000"}),
            html.Span(id='best-ask', style={'color': '#e74c3c'})
        ], style={'display': 'inline-block', 'marginRight': '30px'}),
        html.Div([
            html.Span("Spread: ", style={'fontWeight': 'bold', 'color': "#000000"}),
            html.Span(id='spread', style={'color': '#f39c12'})
        ], style={'display': 'inline-block', 'marginRight': '30px'}),
        html.Div([
            html.Span("Trades: ", style={'fontWeight': 'bold', 'color': "#000000"}),
            html.Span(id='total-trades')
        ], style={'display': 'inline-block'})
    ], style={'textAlign': 'center', 'padding': '20px', 'backgroundColor': "#635757", 'marginBottom': '20px'}),
    
    # Main content
    html.Div([
        # Candlestick chart
        html.Div([
            dcc.Graph(id='candlestick-chart', style={'height': '500px'})
        ], style={'width': '65%', 'display': 'inline-block', 'verticalAlign': 'top'}),
        
        # Order book
        html.Div([
            html.H3("Order Book", style={'textAlign': 'center'}),
            dcc.Graph(id='orderbook-chart', style={'height': '450px'})
        ], style={'width': '33%', 'display': 'inline-block', 'verticalAlign': 'top', 'marginLeft': '2%'})
    ]),
    
    # Recent trades
    html.Div([
        html.H3("Recent Trades"),
        html.Div(id='recent-trades', style={
            'maxHeight': '200px', 'overflowY': 'auto',
            'backgroundColor': '#2c3e50', 'padding': '10px', 'borderRadius': '5px'
        })
    ], style={'marginTop': '20px'}),
    
    # Interval for updates
    dcc.Interval(id='interval-component', interval=10, n_intervals=0)  # 100ms updates
    
], style={'padding': '20px', 'fontFamily': 'Arial, sans-serif', 'backgroundColor': "#2C2C30", 'minHeight': '100vh', 'color': 'white'})


@app.callback(
    [Output('candlestick-chart', 'figure'),
     Output('orderbook-chart', 'figure'),
     Output('current-price', 'children'),
     Output('best-bid', 'children'),
     Output('best-ask', 'children'),
     Output('spread', 'children'),
     Output('total-trades', 'children'),
     Output('recent-trades', 'children')],
    [Input('interval-component', 'n_intervals')]
)
def update_charts(n):
    stats = market.get_market_stats()
    candles = market.get_candles()
    trades = market.get_recent_trades(15)
    
    # Candlestick chart
    fig_candle = make_subplots(rows=2, cols=1, shared_xaxes=True,
                               vertical_spacing=0.03, row_heights=[0.7, 0.3])
    
    if candles:
        timestamps = [datetime.fromtimestamp(c.timestamp) for c in candles]
        opens = [c.open for c in candles]
        highs = [c.high for c in candles]
        lows = [c.low for c in candles]
        closes = [c.close for c in candles]
        volumes = [c.volume for c in candles]
        
        # Candlestick
        fig_candle.add_trace(
            go.Candlestick(
                x=timestamps, open=opens, high=highs, low=lows, close=closes,
                increasing_line_color='#27ae60', decreasing_line_color='#e74c3c',
                name='Price'
            ), row=1, col=1
        )
        
        # Volume bars
        colors = ['#27ae60' if c >= o else '#e74c3c' for o, c in zip(opens, closes)]
        fig_candle.add_trace(
            go.Bar(x=timestamps, y=volumes, marker_color=colors, name='Volume', opacity=0.7),
            row=2, col=1
        )
    
    fig_candle.update_layout(
        template='plotly_dark',
        paper_bgcolor='#1a1a2e',
        plot_bgcolor='#16213e',
        showlegend=False,
        xaxis_rangeslider_visible=False,
        margin=dict(l=50, r=50, t=30, b=30),
        yaxis_title='Price',
        yaxis2_title='Volume'
    )
    
    # Order book chart (horizontal bar chart for bid-ask visualization)
    ob = stats['order_book']
    fig_ob = go.Figure()
    
    if ob['bids']:
        bid_prices = [b[0] for b in ob['bids']]
        bid_qtys = [b[1] for b in ob['bids']]
        fig_ob.add_trace(go.Bar(
            y=bid_prices, x=bid_qtys, orientation='h',
            marker_color='#27ae60', name='Bids', opacity=0.8
        ))
    
    if ob['asks']:
        ask_prices = [a[0] for a in ob['asks']]
        ask_qtys = [-a[1] for a in ob['asks']]  # Negative for opposite side
        fig_ob.add_trace(go.Bar(
            y=ask_prices, x=ask_qtys, orientation='h',
            marker_color='#e74c3c', name='Asks', opacity=0.8
        ))
    
    fig_ob.update_layout(
        template='plotly_dark',
        paper_bgcolor='#1a1a2e',
        plot_bgcolor='#16213e',
        barmode='overlay',
        showlegend=True,
        legend=dict(orientation='h', yanchor='bottom', y=1.02),
        margin=dict(l=60, r=20, t=40, b=30),
        xaxis_title='Quantity',
        yaxis_title='Price'
    )
    
    # Format stats
    price_str = f"${stats['current_price']:.2f}"
    bid_str = f"${stats['best_bid']:.2f}"
    ask_str = f"${stats['best_ask']:.2f}"
    spread_str = f"${stats['spread']:.4f} ({stats['spread_pct']:.3f}%)"
    trades_str = str(stats['total_trades'])
    
    # Recent trades display
    trade_elements = []
    for t in reversed(trades):
        color = '#27ae60' if t.aggressor == 'buy' else '#e74c3c'
        trade_time = datetime.fromtimestamp(t.timestamp).strftime('%H:%M:%S')
        trade_elements.append(
            html.Div([
                html.Span(f"{trade_time} ", style={'color': '#7f8c8d'}),
                html.Span(f"${t.price:.2f} ", style={'color': color, 'fontWeight': 'bold'}),
                html.Span(f"x{t.quantity}", style={'color': '#bdc3c7'})
            ], style={'marginBottom': '5px', 'fontFamily': 'monospace'})
        )
    
    return fig_candle, fig_ob, price_str, bid_str, ask_str, spread_str, trades_str, trade_elements


if __name__ == '__main__':
    print("Starting Market Simulator...")
    print("Open http://127.0.0.1:8050 in your browser")
    app.run(debug=True, port=8050)
