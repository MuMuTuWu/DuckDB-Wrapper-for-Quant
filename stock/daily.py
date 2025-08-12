from typing import Optional, List
from threading import Lock

import pandas as pd
import tushare as ts

from ..table import Table


class StockDaily(Table):
    SCHEMA = "stock"
    TABLE = "daily"
    FIELDS = {
        "ts_code": "VARCHAR NOT NULL",
        "trade_date": "DATE NOT NULL",
        "open": "DOUBLE",
        "high": "DOUBLE",
        "low": "DOUBLE",
        "close": "DOUBLE",
        "pre_close": "DOUBLE",
        "change": "DOUBLE",
        "pct_chg": "DOUBLE",
        "vol": "DOUBLE",
        "amount": "DOUBLE",
        "adj_factor": "DOUBLE",  # 复权因子
    }
    PRIMARY_KEY_COLUMNS = ["ts_code", "trade_date"]

    def fetch_stock_daily(
        self,
        ts_code: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        adj: Optional[str] = None,
    ) -> pd.DataFrame:
        """调用 ts.pro_bar 获取单只股票日线行情。

        NOTE: 这里只获取未复权或前/后复权价格，不带 adj_factor。
        """
        df: pd.DataFrame = ts.pro_bar(
            ts_code=ts_code,
            start_date=start_date,
            end_date=end_date,
            adj=adj,
            freq="D",
            asset="E",
        )
        df = self._process_dataframe(df)
        return df

    # --- helpers ---
    def _prepare_factor_df(self, df_factor: Optional[pd.DataFrame]) -> pd.DataFrame:
        if df_factor is None or df_factor.empty:
            return pd.DataFrame(columns=["ts_code", "trade_date", "adj_factor"])  # empty
        if "adj_factor" not in df_factor.columns:
            return pd.DataFrame(columns=["ts_code", "trade_date", "adj_factor"])  # empty
        factor = df_factor[["ts_code", "trade_date", "adj_factor"]].copy()
        factor["trade_date"] = pd.to_datetime(factor["trade_date"], format="%Y%m%d")
        return factor

    def _merge_adj_factor(self, df_main: pd.DataFrame, df_factor: pd.DataFrame) -> pd.DataFrame:
        if df_main is None or df_main.empty:
            return pd.DataFrame(columns=self._get_expected_columns())
        merged = df_main.merge(
            df_factor,
            on=["ts_code", "trade_date"],
            how="left",
            suffixes=("", "_f"),
        )
        if "adj_factor_f" in merged.columns:
            if "adj_factor" not in merged.columns:
                merged["adj_factor"] = merged["adj_factor_f"]
            else:
                merged["adj_factor"] = merged["adj_factor"].combine_first(merged["adj_factor_f"])
            merged.drop(columns=["adj_factor_f"], inplace=True)
        if "adj_factor" in merged.columns:
            merged["adj_factor"] = pd.to_numeric(merged["adj_factor"], errors="coerce")
        return merged

    def _deduplicate_by_primary_key(self, df: pd.DataFrame) -> pd.DataFrame:
        if df is None or df.empty:
            return df
        # 已在基类中按 trade_date 降序排序，这里保留第一条即可
        return df.drop_duplicates(subset=self._get_primary_key_columns(), keep="first")

    def load_and_upsert(
        self,
        ts_code: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        db_lock: Optional[Lock] = None,
    ) -> None:
        """加载并 upsert 股票日线数据。

        固定流程:
          1. 第一次调用 pro_bar 使用 adj=None (未复权) 获取主行情字段 (open/high/low/close 等)
          2. 第二次调用 pro_bar 使用 adj='hfq', adjfactor=True 获取复权因子列 adj_factor
          3. 将第二次结果中的 adj_factor 合并进第一次 dataframe
          4. upsert 到 stock.daily 表
        """
        # 第一次：未复权主行情
        df_main_raw = ts.pro_bar(
            ts_code=ts_code,
            start_date=start_date,
            end_date=end_date,
            adj=None,
            freq="D",
            asset="E",
        )
        # 第二次：后复权 + 复权因子
        df_factor_raw = ts.pro_bar(
            ts_code=ts_code,
            start_date=start_date,
            end_date=end_date,
            adj="hfq",
            freq="D",
            asset="E",
            adjfactor=True,
        )

        # 规范化与合并
        df_main = self._process_dataframe(df_main_raw)
        df_factor = self._prepare_factor_df(df_factor_raw)
        merged = self._merge_adj_factor(df_main, df_factor)
        merged = self._deduplicate_by_primary_key(merged)

        # 仅在写库时加锁，允许网络请求并发
        if db_lock is not None:
            with db_lock:
                self.upsert_df(merged)
        else:
            self.upsert_df(merged)

    def select(
        self,
        fields: Optional[List[str]] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        ts_code: Optional[str] = None,
    ) -> pd.DataFrame:
        if fields is None:
            fields = self._get_expected_columns()
        else:
            available_fields = self._get_expected_columns()
            invalid = [f for f in fields if f not in available_fields]
            if invalid:
                raise ValueError(f"Invalid fields: {invalid}. Available: {available_fields}")
        conds = []
        if start_date:
            conds.append(f"trade_date >= '{start_date}'")
        if end_date:
            conds.append(f"trade_date <= '{end_date}'")
        if ts_code:
            conds.append(f"ts_code = '{ts_code}'")
        where = f"WHERE {' AND '.join(conds)}" if conds else ""
        query = f"""
        SELECT {', '.join(fields)}
        FROM {self.SCHEMA}.{self.TABLE}
        {where}
        ORDER BY trade_date, ts_code
        """
        return self.conn.execute(query).df()
