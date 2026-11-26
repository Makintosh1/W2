from __future__ import annotations

import argparse
import json
from pathlib import Path

from xrp_analytics.analysis import analyze_all
from xrp_analytics.data_sources import fetch_all
from xrp_analytics.storage import save_analysis

ROOT = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description="Комплексный анализ XRP")
    parser.add_argument("--days", type=int, default=180, choices=[90, 180, 365])
    parser.add_argument("--ledgers", type=int, default=32, choices=[16, 32, 64, 128])
    args = parser.parse_args()
    raw = fetch_all(args.days, args.ledgers)
    result = analyze_all(raw)
    if result["composite"]["score"] is None:
        raise SystemExit(f"Недостаточно данных: {result['errors']}")
    analysis_id = save_analysis(raw, result)
    processed = ROOT / "data" / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    result["technical"]["frame"].reset_index().to_csv(processed / "technical.csv", index=False, encoding="utf-8-sig")
    result["onchain"]["frame"].drop(columns=["transaction_types"], errors="ignore").to_csv(processed / "onchain.csv", index=False, encoding="utf-8-sig")
    result["sentiment"]["frame"].to_csv(processed / "sentiment.csv", index=False, encoding="utf-8-sig")
    (ROOT / "data" / "latest_raw.json").write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {
        "analysis_id": analysis_id,
        "generated_at": raw["generated_at"],
        "price_usd": result["technical"]["price"],
        "period_change_pct": result["technical"]["period_change_pct"],
        "TA": result["technical"]["score"],
        "FA": result["fundamental"]["score"],
        "ON": result["onchain"]["score"],
        "SA": result["sentiment"]["score"],
        "S": result["composite"]["score"],
        "confidence": result["confidence"]["score"],
        "interpretation": result["composite"]["interpretation"],
        "publications": result["sentiment"]["count"],
        "manual_reviews": result["sentiment"]["manual_count"],
        "conflicts": result["composite"]["conflicts"],
    }
    (processed / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
