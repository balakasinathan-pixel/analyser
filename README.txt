
QUOTEX CANDLE SEQUENCE ANALYZER — FIRST PROTOTYPE

What this version does
----------------------
- Captures a fixed rectangle of your Windows screen.
- Detects the green/red candle pixels visible in the Quotex chart.
- Converts them to UP/DOWN direction sequence.
- Searches the selected recent window for repeated short patterns.
- Reports historical next-UP / next-DOWN frequency.

Important
---------
This is a research/analysis prototype. It does not place trades.
It does not guarantee prediction accuracy.
Screenshot-based extraction is approximate. Exact OHLC/WebSocket extraction
will be a later phase after we verify how the chart renders on your browser.

Your supplied screenshot
------------------------
The defaults are tuned approximately to the screenshot:
X=65, Y=200, W=1370, H=620

If your browser is maximized differently, adjust X/Y/W/H.

Setup
-----
1. Install Python 3.11+.
2. Open Command Prompt in this folder.
3. Run:
   py -m pip install -r requirements.txt
4. Run:
   py quotex_candle_analyzer.py

Build one EXE
-------------
pyinstaller --onefile --windowed --name QuotexCandleAnalyzer quotex_candle_analyzer.py

The EXE will be in:
dist\QuotexCandleAnalyzer.exe

Testing
-------
1. Open Quotex in Chrome.
2. Select USD/BDT (OTC) and 1m as in the screenshot.
3. Keep the chart in a stable position.
4. Start this program.
5. Press Start.
6. If the candle count is wrong, adjust the ROI.

Next phase
----------
The next version should:
- distinguish completed vs currently-forming candle,
- persist candles locally,
- support 50/100/200/500 windows,
- perform walk-forward backtesting,
- add body/wick/range features,
- rank repeated multi-candle continuations,
- and investigate a more accurate browser/chart data source than pixels.
