import json
import os
from datetime import datetime, timedelta, timezone
import pandas as pd
import yfinance as yf


def fetch_via_yfinance(ticker: str, start_date: str, col_name: str) -> pd.DataFrame:
    df = yf.download(ticker, start=start_date, progress=False, auto_adjust=False)
    if df is None or df.empty:
        raise RuntimeError(f"yfinance returned empty for {ticker}")
    close_data = df["Close"]
    if isinstance(close_data, pd.DataFrame):
        close_data = close_data.iloc[:, 0]
    out = pd.DataFrame({
        "date": pd.to_datetime(close_data.index).strftime("%Y-%m-%d"),
        col_name: pd.to_numeric(close_data.values, errors="coerce"),
    })
    return out.dropna(subset=["date", col_name]).drop_duplicates(subset=["date"], keep="last")


def fetch_via_akshare(em_symbol: str, tx_symbol: str, col_name: str) -> pd.DataFrame:
    import akshare as ak
    errors = []
    candidates = [
        ("index_zh_daily_em", lambda: ak.index_zh_daily_em(symbol=em_symbol, start_date="20061101", end_date="20991231")),
        ("stock_zh_index_daily", lambda: ak.stock_zh_index_daily(symbol=tx_symbol)),
        ("stock_zh_index_daily_em", lambda: ak.stock_zh_index_daily_em(symbol=tx_symbol)),
        ("stock_zh_index_daily_tx", lambda: ak.stock_zh_index_daily_tx(symbol=tx_symbol)),
    ]
    for name, fn in candidates:
        if hasattr(ak, name):
            try:
                df = fn()
                if df is not None and not df.empty:
                    date_col = "日期" if "日期" in df.columns else "date"
                    close_col = "收盘" if "收盘" in df.columns else "close"
                    out = df[[date_col, close_col]].copy()
                    out.columns = ["date", col_name]
                    out["date"] = pd.to_datetime(out["date"]).dt.strftime("%Y-%m-%d")
                    out[col_name] = pd.to_numeric(out[col_name], errors="coerce")
                    return out.dropna(subset=["date", col_name]).drop_duplicates(subset=["date"], keep="last")
            except Exception as e:
                errors.append(f"{name}: {e}")
    raise RuntimeError(f"AKShare failed for {tx_symbol}: " + "; ".join(errors))


def fetch_index(yf_ticker: str, start_date: str, em_symbol: str, tx_symbol: str, col_name: str) -> pd.DataFrame:
    try:
        return fetch_via_yfinance(yf_ticker, start_date, col_name)
    except Exception as yf_err:
        print(f"yfinance fallback for {yf_ticker}: {yf_err}")
        return fetch_via_akshare(em_symbol, tx_symbol, col_name)


def main():
    sse_df = fetch_index("000001.SS", "2006-11-01", "000001", "sh000001", "sse")
    cyb_df = fetch_index("399006.SZ", "2010-06-01", "399006", "sz399006", "cyb")

    merged = pd.merge(sse_df, cyb_df, on="date", how="outer").sort_values("date")

    cutoff = (datetime.now(timezone(timedelta(hours=8))) - timedelta(days=365 * 20 + 7)).strftime("%Y-%m-%d")
    merged = merged[merged["date"] >= cutoff].reset_index(drop=True)

    records = []
    for _, row in merged.iterrows():
        if pd.isna(row["sse"]):
            continue
        records.append({
            "date": row["date"],
            "sse": round(float(row["sse"]), 2),
            "cyb": None if pd.isna(row["cyb"]) else round(float(row["cyb"]), 2),
        })

    if not records:
        raise RuntimeError("No valid records produced; aborting update.")

    tz_bj = timezone(timedelta(hours=8))
    payload = {
        "meta": {
            "updated_at": datetime.now(tz_bj).isoformat(timespec="seconds"),
            "source": "Yahoo Finance / AKShare (000001.SS 上证指数 / 399006.SZ 创业板指)",
            "frequency": "daily",
            "count": len(records),
        },
        "records": records,
    }

    out_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "indices.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))

    print(f"Updated {out_path} with {len(records)} daily records (latest: {records[-1]['date']}).")


if __name__ == "__main__":
    main()
