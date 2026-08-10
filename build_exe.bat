@echo off
py -m pip install -r requirements.txt
pyinstaller --onefile --windowed --name QuotexCandleAnalyzer quotex_candle_analyzer.py
echo.
echo Done. EXE: dist\QuotexCandleAnalyzer.exe
pause
