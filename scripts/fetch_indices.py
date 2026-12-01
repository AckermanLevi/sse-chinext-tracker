import json
import os
from datetime import datetime, timedelta, timezone
import pandas as pd
import akshare as ak


def fetch_index_df(em_symbol: str, tx_symbol: str) -> pd.DataFrame:
    """Fetch daily index close prices with automatic AKShare interface fallback."""
    errors = []
    # 1) Prefer index_zh_daily_em (AKShare >= 1.20)
    if hasattr(ak, "index_zh_daily_em"):
        try:
            df = ak.index_zh_daily_em(symbol=em_symbol, start_date="20061101", end_date="20991231")
            if df is not None and not df.empty:
                return df
        except Exception as e:
            errors.append(f"index_zh_daily_em: {e}")

    # 2) Fallback: stock_zh_index_daily_em (older AKShare)
    if hasattr(ak, "stock_zh_index_daily_em"):
        try:
            df = ak.stock_zh_index_daily_em(symbol=tx_symbol)
            if df is not None and not df.empty:
                return df
        except Exception as e:
            errors.append(f"stock_zh_index_daily_em: {e}")

    # 3) Fallback: stock_zh_index_daily_tx (Tencent source)
    if hasattr(ak, "stock_zh_index_daily_tx"):
        try:
            df = ak.stock_zh_index_daily_tx(symbol=tx_symbol)
            if df is not None and not df.empty:
                return df
        except Exception as e:
            errors.append(f"stock_zh_index_daily_tx: {e}")

    raise RuntimeError(f"Failed to fetch {tx_symbol}: " + "; ".join(errors))


def normalize_df(df: pd.DataFrame, col_name: str) -> pd.DataFrame:
    date_col = "日期" if "日期" in df.columns else "date"
    close_col = "收盘" if "收盘" in df.columns else "close"
    out = df[[date_col, close_col]].copy()
    out.columns = ["date", col_name]
    out["date"] = pd.to_datetime(out["date"]).dt.strftime("%Y-%m-%d")
    out[col_name] = pd.to_numeric(out[col_name], errors="coerce")
    return out.dropna(subset=["date", col_name]).drop_duplicates(subset=["date"], keep="last")


def main():
    sse_raw = fetch_index_df(em_symbol="000001", tx_symbol="sh000001")
    cyb_raw = fetch_index_df(em_symbol="399006", tx_symbol="sz399006")

    sse_df = normalize_df(sse_raw, "sse")
    cyb_df = normalize_df(cyb_raw, "cyb")

    merged = pd.merge(sse_df, cyb_df, on="date", how="outer").sort_values("date")

    # Keep rolling 20-year window
    cutoff = (datetime.now(timezone(timedelta(hours=8))) - timedelta(days=365 * 20 + 7)).strftime("%Y-%m-%d")
    merged = merged[merged["date"] >= cutoff].reset_index(drop=True)

    records = []
    for _, row in merged.iterrows():
        sse_val = None if pd.isna(row["sse"]) else round(float(row["sse"]), 2)
        cyb_val = None if pd.isna(row["cyb"]) else round(float(row["cyb"]), 2)
        if sse_val is None:
            continue
        records.append({
            "date": row["date"],
            "sse": sse_val,
            "cyb": cyb_val,
        })

    if not records:
        raise RuntimeError("No valid records produced; aborting update.")

    tz_bj = timezone(timedelta(hours=8))
    payload = {
        "meta": {
            "updated_at": datetime.now(tz_bj).isoformat(timespec="seconds"),
            "source": "AKShare (000001 上证指数 / 399006 创业板指)",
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
