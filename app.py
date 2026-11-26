from __future__ import annotations

import json
from datetime import datetime

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from xrp_analytics.analysis import analyze_all
from xrp_analytics.data_sources import DataSourceError, fetch_all
from xrp_analytics.storage import analysis_history, save_analysis, stored_table

st.set_page_config(page_title="XRP Insight", page_icon=None, layout="wide")
st.title("XRP Insight")
st.caption("Интеллектуальная система комплексного анализа Ripple (XRP)")


@st.cache_data(ttl=300, show_spinner=False)
def load_data(days: int, ledgers: int) -> dict:
    return fetch_all(days, ledgers)


def money(value: float | None) -> str:
    if value is None:
        return "н/д"
    if abs(value) >= 1_000_000_000:
        return f"${value / 1_000_000_000:,.2f} млрд"
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:,.2f} млн"
    return f"${value:,.2f}"


def line_chart(frame: pd.DataFrame, columns: list[str], ylabel: str, labels: list[str] | None = None):
    fig, ax = plt.subplots(figsize=(11, 4.2))
    for index, column in enumerate(columns):
        ax.plot(frame.index, frame[column], label=(labels or columns)[index], linewidth=1.5)
    ax.set_ylabel(ylabel)
    ax.grid(alpha=0.2)
    ax.legend()
    fig.autofmt_xdate()
    fig.tight_layout()
    st.pyplot(fig, clear_figure=True)
    plt.close(fig)


def csv_download(frame: pd.DataFrame, label: str, filename: str) -> None:
    st.download_button(label, frame.to_csv(index=False).encode("utf-8-sig"), filename, "text/csv")


with st.sidebar:
    st.header("Параметры исследования")
    period = st.selectbox("Период рыночных и новостных данных", [90, 180, 365], index=1, format_func=lambda value: f"{value} дней")
    ledger_count = st.select_slider("Глубина ончейн-окна, леджеров", options=[16, 32, 64, 128], value=32)
    st.caption("Один леджер закрывается примерно каждые 3–5 секунд. Ончейн-окно намерено короче рыночного периода.")
    refresh = st.button("Обновить данные и рассчитать", type="primary", use_container_width=True)
    st.markdown("**Источники**")
    st.markdown("CoinGecko — рынок  \nXRPL JSON-RPC — сеть  \nCointelegraph и Google News — публикации  \nAlternative.me — общий рыночный контекст")
    st.caption("Результат не является финансовой рекомендацией.")

if refresh:
    load_data.clear()

try:
    with st.spinner("Загрузка внешних данных и программный расчёт показателей…"):
        raw = load_data(period, ledger_count)
        result = analyze_all(raw)
except (DataSourceError, ValueError, KeyError) as exc:
    st.error(f"Не удалось выполнить анализ: {exc}")
    st.info("Проверьте подключение к интернету. При временной недоступности API программа использует сохранённые исходные данные из data/cache.")
    st.stop()

if result["composite"]["score"] is None:
    st.error("Недостаточно данных для комплексной оценки")
    st.json(result["errors"])
    st.stop()

save_key = f"{raw['generated_at']}:{period}:{ledger_count}"
if st.session_state.get("saved_key") != save_key:
    analysis_id = save_analysis(raw, result)
    st.session_state["saved_key"] = save_key
    st.session_state["analysis_id"] = analysis_id

technical = result["technical"]
fundamental = result["fundamental"]
onchain = result["onchain"]
sentiment = result["sentiment"]
composite = result["composite"]
confidence = result["confidence"]

for source_name, meta in {
    "CoinGecko / профиль": raw["market"]["meta"]["coin"],
    "CoinGecko / история": raw["market"]["meta"]["chart"],
    "XRPL": raw["onchain"]["meta"],
    **raw["news"]["meta"],
    "Alternative.me": raw["fear_greed"]["meta"],
}.items():
    if meta.get("warning"):
        st.warning(f"{source_name}: {meta['warning']}")
for error in raw["news"].get("errors", []):
    st.warning(error)

main_tab, technical_tab, fundamental_tab, onchain_tab, sentiment_tab, composite_tab, data_tab = st.tabs([
    "Главная панель", "Технический анализ", "Фундаментальный анализ", "Ончейн-анализ",
    "Анализ настроений", "Комплексная оценка", "История и исходные данные",
])

with main_tab:
    st.subheader("Ripple (XRP): текущее состояние")
    columns = st.columns(5)
    columns[0].metric("Цена XRP", f"${technical['price']:.4f}", f"{technical['day_change_pct']:+.2f}% за сутки")
    columns[1].metric(f"Изменение за {period} дней", f"{technical['period_change_pct']:+.2f}%")
    columns[2].metric("Интегральная оценка", f"{composite['score']:+.2f} / 100")
    columns[3].metric("Confidence Score", f"{confidence['score']:.1f}%")
    columns[4].metric("Публикаций по XRP", sentiment["count"], f"ручная проверка: {sentiment['manual_ratio']:.0%}")
    st.info(f"**{composite['interpretation']}.** {composite['formula']}")
    left, right = st.columns([2, 1])
    with left:
        price_frame = technical["frame"]
        line_chart(price_frame, ["price", "sma20", "sma50"], "USD", ["Цена", "SMA20", "SMA50"])
    with right:
        st.markdown("#### Краткое заключение")
        st.write(f"Тренд: **{technical['trend'].lower()}**.")
        st.write(f"RSI14: **{technical['latest']['rsi14']:.2f}** — {technical['rsi_state'].lower()}.")
        st.write(f"Поддержка по минимуму закрытий 20 дней: **${technical['support']:.4f}**.")
        st.write(f"Сопротивление по максимуму закрытий 20 дней: **${technical['resistance']:.4f}**.")
        st.write(f"В выборке XRPL: **{onchain['total_transactions']:,}** транзакций, успешность **{onchain['success_rate']:.2%}**.")
        st.write(f"Настроения: **{sentiment['positive_count']}** позитивных, **{sentiment['negative_count']}** негативных, **{sentiment['neutral_count']}** нейтральных публикаций.")
        if composite["conflicts"]:
            st.warning("Обнаружены противоречия между модулями. Подробности — в комплексной оценке.")
    st.caption(f"Расчёт: {raw['generated_at']}. Длительность загрузки и обработки: {raw['elapsed_seconds']} с. ID сохранённого расчёта: {st.session_state['analysis_id']}.")

with technical_tab:
    st.subheader("Технический анализ")
    st.write("Используются дневные значения цены и объёма CoinGecko. Все индикаторы рассчитываются программно, без готовой библиотеки технического анализа.")
    latest = technical["latest"]
    columns = st.columns(6)
    for column, name, key, digits in zip(columns, ["SMA20", "SMA50", "EMA12", "RSI14", "MACD", "Объём"], ["sma20", "sma50", "ema12", "rsi14", "macd", "volume_usd"], [4, 4, 4, 2, 5, 0]):
        value = latest[key]
        column.metric(name, f"{value:,.{digits}f}" if value is not None else "н/д")
    frame = technical["frame"]
    line_chart(frame, ["price", "sma20", "sma50", "bb_upper", "bb_lower"], "USD", ["Цена", "SMA20", "SMA50", "Верхняя полоса", "Нижняя полоса"])
    left, right = st.columns(2)
    with left:
        line_chart(frame, ["macd", "macd_signal"], "MACD", ["MACD", "Сигнальная линия"])
    with right:
        fig, ax = plt.subplots(figsize=(7, 3.8))
        ax.plot(frame.index, frame["rsi14"], color="#5b5bd6")
        ax.axhline(70, color="#c44", linestyle="--", linewidth=1)
        ax.axhline(30, color="#287d4f", linestyle="--", linewidth=1)
        ax.set_ylim(0, 100)
        ax.grid(alpha=0.2)
        ax.set_title("RSI14")
        fig.autofmt_xdate()
        st.pyplot(fig, clear_figure=True)
        plt.close(fig)
    line_chart(frame, ["volume_usd", "volume_sma20"], "USD", ["Объём", "Средний объём 20 дней"])
    if technical["anomalies"]:
        st.warning(f"Обнаружено аномальных дневных изменений цены (>50%): {len(technical['anomalies'])}. Они отмечены для ручной проверки и не удалены автоматически.")
    st.markdown("#### Объяснение сигналов")
    for explanation in technical["explanations"]:
        st.write(f"- {explanation}")
    st.write(f"**Итог TA = {technical['score']:+.2f}.** Оценка объединяет структуру тренда (±30), пересечение SMA (±20), MACD (±15), RSI (−10…+15), положение в полосах Боллинджера (±10) и подтверждение объёмом (±10).")
    with st.expander("Исходные и обработанные значения индикаторов"):
        display = frame.reset_index()
        st.dataframe(display, use_container_width=True, hide_index=True)
        csv_download(display, "Скачать технические данные CSV", "xrp_technical.csv")

with fundamental_tab:
    st.subheader("Фундаментальный анализ XRP")
    columns = st.columns(5)
    columns[0].metric("Рыночная капитализация", money(fundamental["market_cap_usd"]))
    columns[1].metric("FDV", money(fundamental["fdv_usd"]))
    columns[2].metric("Объём за 24 часа", money(fundamental["volume_24h_usd"]))
    columns[3].metric("В обращении", f"{fundamental['circulating_supply'] / 1e9:.3f} млрд XRP")
    columns[4].metric("Уничтожено комиссиями", f"{fundamental['burned_xrp']:,.3f} XRP" if fundamental["burned_xrp"] is not None else "н/д")
    st.write(f"Максимальное предложение: **{fundamental['max_supply'] / 1e9:.0f} млрд XRP**; в обращении **{fundamental['circulation_ratio_pct']:.2f}%**; FDV / Market Cap = **{fundamental['fdv_market_cap_ratio']:.3f}**.")
    criteria = pd.DataFrame(fundamental["criteria"]).rename(columns={"name": "Критерий", "score": "Оценка −2…+2", "rationale": "Экономическое обоснование"})
    st.dataframe(criteria, use_container_width=True, hide_index=True)
    st.write(f"Сумма оценок: **{fundamental['raw_score']}** из 16. FA = сумма / 16 × 100 = **{fundamental['score']:+.2f}**.")
    st.markdown("#### Риски")
    for risk in fundamental["risks"]:
        st.write(f"- {risk}")
    st.markdown("#### Источники")
    for source in fundamental["sources"]:
        st.markdown(f"- {source}")

with onchain_tab:
    st.subheader("Ончейн-анализ XRP Ledger")
    st.write(f"Прямой JSON-RPC: **{raw['onchain']['endpoint']}**. Леджеры {onchain['first_ledger']}–{onchain['last_ledger']}, период {onchain['start_time']} — {onchain['end_time']}.")
    columns = st.columns(6)
    columns[0].metric("Транзакции", f"{onchain['total_transactions']:,}")
    columns[1].metric("XRP-платежи", f"{onchain['total_payments']:,}")
    columns[2].metric("Объём платежей", f"{onchain['payment_volume_xrp']:,.0f} XRP")
    columns[3].metric("Активные адреса", f"{onchain['average_active_addresses']:.1f} / леджер")
    columns[4].metric("Комиссии", f"{onchain['network_fees_xrp']:.5f} XRP")
    columns[5].metric("Успешность", f"{onchain['success_rate']:.2%}")
    frame = onchain["frame"].set_index("close_time")
    line_chart(frame, ["transaction_count", "payment_count"], "Количество", ["Все транзакции", "XRP-платежи"])
    line_chart(frame, ["active_addresses"], "Уникальные адреса на леджер")
    line_chart(frame, ["payment_volume_xrp", "network_fees_xrp"], "XRP", ["Объём XRP-платежей", "Комиссии"])
    st.markdown("#### Динамика первой и второй половины окна")
    for explanation in onchain["explanations"]:
        st.write(f"- {explanation}")
    st.write(f"**Итог ON = {onchain['score']:+.2f}.** Медианные изменения транзакций, адресов и платёжного объёма нормированы через tanh; отдельно учтена доля успешных транзакций.")
    st.warning(onchain["limitations"])
    with st.expander("Исходные агрегированные данные по леджерам"):
        display = onchain["frame"].drop(columns=["transaction_types"], errors="ignore")
        st.dataframe(display, use_container_width=True, hide_index=True)
        csv_download(display, "Скачать ончейн-данные CSV", "xrp_onchain.csv")

with sentiment_tab:
    st.subheader("Анализ рыночных настроений по XRP")
    columns = st.columns(5)
    columns[0].metric("SA", f"{sentiment['score']:+.2f}")
    columns[1].metric("Позитивные", sentiment["positive_count"])
    columns[2].metric("Нейтральные", sentiment["neutral_count"])
    columns[3].metric("Негативные", sentiment["negative_count"])
    columns[4].metric("Проверено вручную", f"{sentiment['manual_count']} / {sentiment['count']}")
    st.info(sentiment["explanation"])
    left, right = st.columns(2)
    with left:
        fig, ax = plt.subplots(figsize=(6, 4))
        ax.bar(["Позитивные", "Нейтральные", "Негативные"], [sentiment["positive_count"], sentiment["neutral_count"], sentiment["negative_count"]], color=["#2e8b57", "#8b93a7", "#c55353"])
        ax.set_ylabel("Публикации")
        ax.set_title("Распределение тональности")
        st.pyplot(fig, clear_figure=True)
        plt.close(fig)
    with right:
        daily = sentiment["daily"].copy()
        daily["date"] = pd.to_datetime(daily["date"])
        daily = daily.set_index("date")
        line_chart(daily, ["score"], "Средняя тональность", ["SA по дате публикации"])
    publications = sentiment["frame"][["published_at", "source", "title", "label", "score", "manual_reviewed", "promotional_or_prediction", "url"]].copy()
    publications.columns = ["Дата", "Источник", "Заголовок", "Тональность", "Оценка", "Ручная проверка", "Промо/прогноз", "Ссылка"]
    st.dataframe(publications, use_container_width=True, hide_index=True, column_config={"Ссылка": st.column_config.LinkColumn("Ссылка")})
    csv_download(publications, "Скачать публикации и тональность CSV", "xrp_sentiment.csv")
    st.warning(sentiment["limitations"])
    if not sentiment["fear_greed"].empty:
        st.markdown("#### Общий индекс страха и жадности — не входит в SA")
        fng = sentiment["fear_greed"].set_index("date")
        line_chart(fng, ["value"], "0–100", ["Fear & Greed Index"])
        st.caption("Индекс Alternative.me относится ко всему рынку криптовалют, поэтому показан только как дополнительный контекст.")

with composite_tab:
    st.subheader("Комплексная оценка")
    left, right = st.columns([1.4, 1])
    with left:
        names = ["Технический", "Фундаментальный", "Ончейн", "Настроения"]
        keys = ["TA", "FA", "ON", "SA"]
        fig, ax = plt.subplots(figsize=(8, 4.2))
        values = [composite["scores"][key] for key in keys]
        colors = ["#287d4f" if value >= 0 else "#c55353" for value in values]
        ax.barh(names, values, color=colors)
        ax.axvline(0, color="#555", linewidth=0.8)
        ax.set_xlim(-100, 100)
        ax.set_xlabel("Нормированная оценка")
        for index, value in enumerate(values):
            ax.text(value + (2 if value >= 0 else -2), index, f"{value:+.1f}", va="center", ha="left" if value >= 0 else "right")
        fig.tight_layout()
        st.pyplot(fig, clear_figure=True)
        plt.close(fig)
    with right:
        st.metric("Интегральная оценка S", f"{composite['score']:+.2f}")
        st.write(f"**{composite['interpretation']}**")
        st.code(composite["formula"], language=None)
        st.write("Веса: TA 30%, FA 25%, ON 25%, SA 20%. Техническому и ончейн-анализу присвоен больший вес, поскольку они основаны на наблюдаемых рыночных и сетевых данных; настроения более шумные.")
    st.markdown("#### Confidence Score")
    st.progress(confidence["score"] / 100)
    st.write(f"Достоверность результата: **{confidence['score']:.1f}%**. Это мера качества данных, а не вероятность роста цены.")
    components = pd.DataFrame({"Компонент": list(confidence["components"].keys()), "Значение, %": list(confidence["components"].values())})
    st.dataframe(components, hide_index=True, use_container_width=True)
    st.markdown("#### Противоречия и риски")
    if composite["conflicts"]:
        for conflict in composite["conflicts"]:
            st.warning(conflict)
    else:
        st.success("Значимых направленных конфликтов между модулями не обнаружено.")
    for risk in fundamental["risks"]:
        st.write(f"- {risk}")
    conclusion = f"""# Аналитическое заключение XRP Insight

Дата расчёта: {raw['generated_at']}
Период: {period} дней; леджеров XRPL: {len(raw['onchain']['ledgers'])}.

Цена XRP: ${technical['price']:.6f}; изменение за период: {technical['period_change_pct']:+.2f}%.
Технический анализ: {technical['score']:+.2f}; {technical['trend']}; RSI14 = {technical['latest']['rsi14']:.2f}.
Фундаментальный анализ: {fundamental['score']:+.2f}.
Ончейн-анализ: {onchain['score']:+.2f}; транзакций в окне: {onchain['total_transactions']}.
Анализ настроений: {sentiment['score']:+.2f}; публикаций: {sentiment['count']}; проверено вручную: {sentiment['manual_count']}.

{composite['formula']}
Итог: {composite['interpretation']}.
Confidence Score: {confidence['score']:.1f}%.

Противоречия: {chr(10).join(composite['conflicts']) if composite['conflicts'] else 'не выявлены'}.

Результат является учебным исследованием и не является финансовой рекомендацией.
"""
    st.download_button("Скачать аналитическое заключение", conclusion.encode("utf-8"), "XRP_заключение.md", "text/markdown")

with data_tab:
    st.subheader("История расчётов и исходные данные")
    history = analysis_history()
    st.write("Каждый новый расчёт сохраняется в `data/xrp_insight.db`. Повторный расчёт того же набора данных воспроизводит оценки.")
    st.dataframe(history, use_container_width=True, hide_index=True)
    csv_download(history, "Скачать историю анализов CSV", "xrp_analysis_history.csv")
    st.markdown("#### Накопленные таблицы SQLite")
    selected = st.selectbox("Таблица", ["price_history", "onchain_history", "news_history"])
    stored = stored_table(selected)
    st.dataframe(stored, use_container_width=True, hide_index=True)
    csv_download(stored, "Скачать выбранную таблицу CSV", f"xrp_{selected}.csv")
    st.markdown("#### Исходный ответ текущего запуска")
    st.download_button("Скачать исходные данные JSON", json.dumps(raw, ensure_ascii=False, indent=2).encode("utf-8"), "xrp_raw_data.json", "application/json")
    with st.expander("Просмотреть метаданные источников"):
        st.json({
            "CoinGecko": raw["market"]["meta"],
            "XRPL": raw["onchain"]["meta"],
            "Новости": raw["news"]["meta"],
            "Fear & Greed": raw["fear_greed"]["meta"],
        })
