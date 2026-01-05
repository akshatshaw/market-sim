// Initialize chart
const chartContainer = document.getElementById('chart');
const chart = LightweightCharts.createChart(chartContainer, {
    layout: {
        background: { type: 'solid', color: '#161b22' },
        textColor: '#8b949e',
    },
    grid: {
        vertLines: { color: '#21262d' },
        horzLines: { color: '#21262d' },
    },
    crosshair: {
        mode: LightweightCharts.CrosshairMode.Normal,
        vertLine: {
            width: 1,
            color: '#758696',
            style: LightweightCharts.LineStyle.Dashed,
            labelBackgroundColor: '#58a6ff',
        },
        horzLine: {
            width: 1,
            color: '#758696',
            style: LightweightCharts.LineStyle.Dashed,
            labelBackgroundColor: '#58a6ff',
        },
    },
    rightPriceScale: {
        borderColor: '#30363d',
        scaleMargins: {
            top: 0.1,
            bottom: 0.2,
        },
    },
    timeScale: {
        borderColor: '#30363d',
        timeVisible: true,
        secondsVisible: true,
        rightOffset: 5,
        barSpacing: 10,
        minBarSpacing: 5,
    },
    // watermark: {
    //     visible: true,
    //     fontSize: 48,
    //     horzAlign: 'center',
    //     vertAlign: 'center',
    //     color: 'rgba(88, 166, 255, 0.1)',
    //     text: 'MARKET SIM',
    // },
});

// Candlestick series
const candleSeries = chart.addCandlestickSeries({
    upColor: '#3fb950',
    downColor: '#f85149',
    borderDownColor: '#f85149',
    borderUpColor: '#3fb950',
    wickDownColor: '#f85149',
    wickUpColor: '#3fb950',
});

// Volume series
const volumeSeries = chart.addHistogramSeries({
    color: '#26a69a',
    priceFormat: { type: 'volume' },
    priceScaleId: 'volume',
});

chart.priceScale('volume').applyOptions({
    scaleMargins: { top: 0.85, bottom: 0 },
});

// SMA (Simple Moving Average) line
const smaLine = chart.addLineSeries({
    color: '#f0b90b',
    lineWidth: 2,
    title: 'SMA 10',
    priceLineVisible: false,
    lastValueVisible: true,
    crosshairMarkerVisible: true,
});

// EMA (Exponential Moving Average) line
const emaLine = chart.addLineSeries({
    color: '#8b5cf6',
    lineWidth: 2,
    title: 'EMA 20',
    priceLineVisible: false,
    lastValueVisible: true,
    crosshairMarkerVisible: true,
});

// VWAP line
const vwapLine = chart.addLineSeries({
    color: '#06b6d4',
    lineWidth: 1,
    lineStyle: LightweightCharts.LineStyle.Dotted,
    title: 'VWAP',
    priceLineVisible: false,
    lastValueVisible: true,
});

// Current price line (horizontal)
let currentPriceLine = null;

// High/Low markers
let highMarker = null;
let lowMarker = null;

// Data storage for calculations
let allCandles = [];
let cumulativeVolumePrice = 0;
let cumulativeVolume = 0;

// Calculate SMA
function calculateSMA(data, period) {
    const result = [];
    for (let i = period - 1; i < data.length; i++) {
        let sum = 0;
        for (let j = 0; j < period; j++) {
            sum += data[i - j].close;
        }
        result.push({
            time: data[i].time,
            value: sum / period
        });
    }
    return result;
}

// Calculate EMA
function calculateEMA(data, period) {
    const result = [];
    const multiplier = 2 / (period + 1);
    
    // Start with SMA for first value
    let sum = 0;
    for (let i = 0; i < period && i < data.length; i++) {
        sum += data[i].close;
    }
    let ema = sum / Math.min(period, data.length);
    
    for (let i = 0; i < data.length; i++) {
        if (i < period - 1) continue;
        if (i === period - 1) {
            result.push({ time: data[i].time, value: ema });
        } else {
            ema = (data[i].close - ema) * multiplier + ema;
            result.push({ time: data[i].time, value: ema });
        }
    }
    return result;
}

// Calculate VWAP
function calculateVWAP(candles) {
    let cumPV = 0;
    let cumV = 0;
    return candles.map(c => {
        const typicalPrice = (c.high + c.low + c.close) / 3;
        cumPV += typicalPrice * c.volume;
        cumV += c.volume;
        return {
            time: c.time,
            value: cumV > 0 ? cumPV / cumV : typicalPrice
        };
    });
}

// Resize handler
new ResizeObserver(() => {
    chart.applyOptions({
        width: chartContainer.clientWidth,
        height: chartContainer.clientHeight
    });
}).observe(chartContainer);

// Tooltip/Legend
const legend = document.createElement('div');
legend.className = 'chart-legend';
legend.innerHTML = `
    <div class="legend-row"><span class="legend-label">O</span><span id="leg-open">-</span></div>
    <div class="legend-row"><span class="legend-label">H</span><span id="leg-high">-</span></div>
    <div class="legend-row"><span class="legend-label">L</span><span id="leg-low">-</span></div>
    <div class="legend-row"><span class="legend-label">C</span><span id="leg-close">-</span></div>
    <div class="legend-row"><span class="legend-label">Vol</span><span id="leg-vol">-</span></div>
`;
chartContainer.style.position = 'relative';
chartContainer.appendChild(legend);

// Subscribe to crosshair move for tooltip
chart.subscribeCrosshairMove((param) => {
    if (!param.time || !param.seriesData) {
        return;
    }
    
    const candleData = param.seriesData.get(candleSeries);
    const volumeData = param.seriesData.get(volumeSeries);
    
    if (candleData) {
        const change = candleData.close - candleData.open;
        const changeClass = change >= 0 ? 'price-up' : 'price-down';
        
        document.getElementById('leg-open').textContent = `$${candleData.open.toFixed(2)}`;
        document.getElementById('leg-high').textContent = `$${candleData.high.toFixed(2)}`;
        document.getElementById('leg-low').textContent = `$${candleData.low.toFixed(2)}`;
        document.getElementById('leg-close').innerHTML = `<span class="${changeClass}">$${candleData.close.toFixed(2)}</span>`;
    }
    
    if (volumeData) {
        document.getElementById('leg-vol').textContent = volumeData.value.toLocaleString();
    }
});

// WebSocket connection
let ws;
let lastPrice = 100;

function connect() {
    ws = new WebSocket(`ws://${window.location.host}/ws`);

    ws.onopen = () => {
        console.log('Connected to market');
    };

    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        updateUI(data);
    };

    ws.onclose = () => {
        console.log('Disconnected, reconnecting...');
        setTimeout(connect, 1000);
    };

    ws.onerror = (err) => {
        console.error('WebSocket error:', err);
    };
}

function updateUI(data) {
    // Update stats
    const priceEl = document.getElementById('price');
    const priceChange = data.price - lastPrice;
    priceEl.textContent = `$${data.price.toFixed(2)}`;
    priceEl.className = `stat-value ${data.price >= lastPrice ? 'price-up' : 'price-down'}`;
    lastPrice = data.price;

    document.getElementById('bid').textContent = `$${data.bid.toFixed(2)}`;
    document.getElementById('ask').textContent = `$${data.ask.toFixed(2)}`;
    document.getElementById('spread').textContent = `$${data.spread.toFixed(4)}`;
    document.getElementById('trades').textContent = data.total_trades.toLocaleString();
    document.getElementById('ob-spread').textContent = `Spread: $${data.spread.toFixed(4)} (${data.spread_pct.toFixed(3)}%)`;

    // Update candles and indicators
    if (data.candles.length > 0) {
        const candles = data.candles.map(c => ({
            time: c.time / 1000,
            open: c.open,
            high: c.high,
            low: c.low,
            close: c.close,
            volume: c.volume
        }));
        
        allCandles = candles;
        
        // Set candlestick data
        candleSeries.setData(candles);

        // Volume with colors
        const volumes = candles.map(c => ({
            time: c.time,
            value: c.volume,
            color: c.close >= c.open ? '#3fb95066' : '#f8514966'
        }));
        volumeSeries.setData(volumes);
        
        // Calculate and set SMA
        if (candles.length >= 10) {
            const smaData = calculateSMA(candles, 10);
            smaLine.setData(smaData);
        }
        
        // Calculate and set EMA
        if (candles.length >= 20) {
            const emaData = calculateEMA(candles, 20);
            emaLine.setData(emaData);
        }
        
        // Calculate and set VWAP
        if (candles.length > 0) {
            const vwapData = calculateVWAP(candles);
            vwapLine.setData(vwapData);
        }
        
        // Update price line
        const lastCandle = candles[candles.length - 1];
        if (currentPriceLine) {
            candleSeries.removePriceLine(currentPriceLine);
        }
        currentPriceLine = candleSeries.createPriceLine({
            price: lastCandle.close,
            color: lastCandle.close >= lastCandle.open ? '#3fb950' : '#f85149',
            lineWidth: 1,
            lineStyle: LightweightCharts.LineStyle.Dotted,
            axisLabelVisible: true,
            title: 'Last',
        });
        
        // Find and mark session high/low
        const sessionHigh = Math.max(...candles.map(c => c.high));
        const sessionLow = Math.min(...candles.map(c => c.low));
        
        // Add markers for significant candles
        const markers = [];
        candles.forEach((c, i) => {
            if (c.high === sessionHigh) {
                markers.push({
                    time: c.time,
                    position: 'aboveBar',
                    color: '#3fb950',
                    shape: 'arrowDown',
                    text: `H: $${sessionHigh.toFixed(2)}`
                });
            }
            if (c.low === sessionLow) {
                markers.push({
                    time: c.time,
                    position: 'belowBar',
                    color: '#f85149',
                    shape: 'arrowUp',
                    text: `L: $${sessionLow.toFixed(2)}`
                });
            }
        });
        
        // Only show last high/low markers
        const highMarkers = markers.filter(m => m.position === 'aboveBar');
        const lowMarkers = markers.filter(m => m.position === 'belowBar');
        const finalMarkers = [];
        if (highMarkers.length > 0) finalMarkers.push(highMarkers[highMarkers.length - 1]);
        if (lowMarkers.length > 0) finalMarkers.push(lowMarkers[lowMarkers.length - 1]);
        
        candleSeries.setMarkers(finalMarkers);
    }

    // Update order book
    updateOrderBook(data.orderbook, data.spread, data.spread_pct);

    // Update recent trades
    updateTrades(data.trades);
}

function updateOrderBook(ob, spread, spreadPct) {
    const maxQty = Math.max(
        ...ob.bids.map(b => b[1]),
        ...ob.asks.map(a => a[1])
    );

    const asksEl = document.getElementById('asks');
    asksEl.innerHTML = ob.asks.slice().reverse().map(([price, qty]) => `
        <div class="ob-row">
            <div class="bg" style="width: ${(qty / maxQty) * 100}%"></div>
            <span class="price-down">$${price.toFixed(2)}</span>
            <span>${qty.toLocaleString()}</span>
        </div>
    `).join('');

    const bidsEl = document.getElementById('bids');
    bidsEl.innerHTML = ob.bids.map(([price, qty]) => `
        <div class="ob-row">
            <div class="bg" style="width: ${(qty / maxQty) * 100}%"></div>
            <span class="price-up">$${price.toFixed(2)}</span>
            <span>${qty.toLocaleString()}</span>
        </div>
    `).join('');
}

function updateTrades(trades) {
    const el = document.getElementById('recent-trades');
    el.innerHTML = trades.slice().reverse().map(t => {
        const time = new Date(t.time).toLocaleTimeString();
        return `
            <div class="trade-row">
                <span class="trade-${t.side}">$${t.price.toFixed(2)}</span>
                <span>${t.qty.toLocaleString()}</span>
                <span class="trade-time">${time}</span>
            </div>
        `;
    }).join('');
}

// Keyboard shortcuts
document.addEventListener('keydown', (e) => {
    switch(e.key) {
        case 'r':
        case 'R':
            // Reset zoom
            chart.timeScale().fitContent();
            break;
        case '+':
        case '=':
            // Zoom in
            chart.timeScale().applyOptions({
                barSpacing: chart.timeScale().options().barSpacing + 2
            });
            break;
        case '-':
            // Zoom out
            chart.timeScale().applyOptions({
                barSpacing: Math.max(3, chart.timeScale().options().barSpacing - 2)
            });
            break;
    }
});

// Start connection
connect();
