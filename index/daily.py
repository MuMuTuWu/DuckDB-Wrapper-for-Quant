from typing import List, Optional

import pandas as pd

from ..table import Table


class Daily(Table):
    SCHEMA = "index"
    TABLE = "daily"
    FIELDS = {
        "ts_code": "VARCHAR NOT NULL",
        "trade_date": "DATE NOT NULL",
        "close": "DOUBLE",
        "open": "DOUBLE", 
        "high": "DOUBLE",
        "low": "DOUBLE",
        "pre_close": "DOUBLE",
        "change": "DOUBLE",
        "pct_chg": "DOUBLE",
        "vol": "DOUBLE",
        "amount": "DOUBLE",
    }
    PRIMARY_KEY_COLUMNS = ["ts_code", "trade_date"]

    def fetch_index_daily(
        self,
        ts_code: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> pd.DataFrame:
        df: pd.DataFrame = self.pro.index_daily(
            ts_code=ts_code, start_date=start_date, end_date=end_date
        )
        df = self._process_dataframe(df)
        return df

    def select(
        self,
        fields: Optional[List[str]] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        ts_code: Optional[str] = None,
    ) -> pd.DataFrame:
        """
        从 `index.daily` 表选择数据。

        Args:
            fields: 需要返回的字段列表，None 表示返回所有字段
            start_date: 起始交易日过滤 (YYYY-MM-DD)
            end_date: 结束交易日过滤 (YYYY-MM-DD)
            ts_code: 指定指数代码过滤

        Returns:
            选取后的 DataFrame
        """
        # 处理字段选择与校验
        if fields is None:
            fields = self._get_expected_columns()
        else:
            available_fields = self._get_expected_columns()
            invalid_fields = [f for f in fields if f not in available_fields]
            if invalid_fields:
                raise ValueError(
                    f"Invalid fields: {invalid_fields}. Available fields: {available_fields}"
                )

        fields_str = ", ".join(fields)

        # 构建过滤条件
        conditions = []
        if start_date:
            conditions.append(f"trade_date >= '{start_date}'")
        if end_date:
            conditions.append(f"trade_date <= '{end_date}'")
        if ts_code:
            conditions.append(f"ts_code = '{ts_code}'")

        where_clause = ""
        if conditions:
            where_clause = "WHERE " + " AND ".join(conditions)

        query = f"""
        SELECT {fields_str}
        FROM {self.SCHEMA}.{self.TABLE}
        {where_clause}
        ORDER BY trade_date, ts_code
        """

        return self.conn.execute(query).df()

    def load_and_upsert(
        self,
        ts_code: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> None:
        df = self.fetch_index_daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
        self.upsert_df(df)