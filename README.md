# XRP Insight

Учебная система комплексного анализа Ripple (XRP): Python, Streamlit, SQLite, CoinGecko, XRPL JSON-RPC и RSS.

## Запуск
Дважды щёлкните `run.bat` или выполните:
```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
Откройте `http://localhost:8501`.

## Проверка
```bash
python -m unittest discover -s tests -v
python run_analysis.py --days 180 --ledgers 32
```

## Материалы
- `Отчетная_документация/` — полный отчёт, протокол испытаний и руководство.
- `Презентация/` — PowerPoint и защитное слово.
- `xrp_analytics/` — источники данных, индикаторы, аналитика и SQLite.
- `data/` — реальные исходные и обработанные данные.
- `assets/` — обязательные схемы и графики.
- `tests/` — автоматические проверки.

Проект не является финансовой рекомендацией.
