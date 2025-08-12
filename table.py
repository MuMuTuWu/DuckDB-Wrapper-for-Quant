from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any

import duckdb
import pandas as pd
import tushare as ts


class Table(ABC):
    SCHEMA: str = ""  # 子类应该定义这个模式名
    TABLE: str = ""   # 子类应该定义这个表名
    # 子类应该定义这个字段结构
    FIELDS: Dict[str, str] = {}
    # 子类应该定义主键列
    PRIMARY_KEY_COLUMNS: List[str] = []

    def __init__(self, conn: duckdb.DuckDBPyConnection) -> None:
        self.conn = conn
        self.pro = ts.pro_api()
        self._ensure_schema()
        self._ensure_table()

    def _ensure_schema(self) -> None:
        if not self.SCHEMA:
            raise ValueError(f"SCHEMA must be defined in {self.__class__.__name__}")
        self.conn.execute(f"CREATE SCHEMA IF NOT EXISTS {self.SCHEMA}")

    def _ensure_table(self) -> None:
        """Create the table if it doesn't exist"""
        if not self.SCHEMA:
            raise ValueError(f"SCHEMA must be defined in {self.__class__.__name__}")
        if not self.TABLE:
            raise ValueError(f"TABLE must be defined in {self.__class__.__name__}")
        if not self.FIELDS:
            raise ValueError(f"FIELDS must be defined in {self.__class__.__name__}")
        
        field_definitions = []
        for field_name, field_type in self.FIELDS.items():
            field_definitions.append(f"  {field_name} {field_type}")
        
        fields_sql = ",\n".join(field_definitions)
        
        if self.PRIMARY_KEY_COLUMNS:
            primary_key_sql = f",\n  PRIMARY KEY ({', '.join(self.PRIMARY_KEY_COLUMNS)})"
        else:
            primary_key_sql = ""
        
        self.conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {self.SCHEMA}.{self.TABLE} (
{fields_sql}{primary_key_sql}
            )
            """
        )

    def _get_expected_columns(self) -> List[str]:
        """Return the expected column names for this table"""
        return list(self.FIELDS.keys())

    def _get_partition_columns(self) -> List[str]:
        """Return the columns used for partitioning in deduplication.
        Default implementation returns the primary key columns.
        Override if different partitioning is needed."""
        return self._get_primary_key_columns()

    def _get_primary_key_columns(self) -> List[str]:
        """Return the primary key columns for this table"""
        return self.PRIMARY_KEY_COLUMNS

    def _get_temp_view_name(self) -> str:
        """Return the temporary view name for upsert operations"""
        return f"tmp_{self.SCHEMA}_{self.TABLE}"

    def _process_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Process the dataframe with common transformations"""
        if df is None or df.empty:
            return pd.DataFrame(columns=self._get_expected_columns())
        
        df = df.copy()
        df["trade_date"] = pd.to_datetime(df["trade_date"], format="%Y%m%d")
        # 排序：按照 trade_date 从近到远（降序），并重置索引
        df = df.sort_values("trade_date", ascending=False).reset_index(drop=True)
        
        expected_cols = self._get_expected_columns()
        df = df[[c for c in expected_cols if c in df.columns]]
        for col in expected_cols:
            if col not in df.columns:
                df[col] = pd.NA
        return df[expected_cols]

    def upsert_df(self, df: pd.DataFrame) -> None:
        if df is None or df.empty:
            return
        
        view_name = self._get_temp_view_name()
        self.conn.register(view_name, df)
        
        try:
            partition_cols = self._get_partition_columns()
            expected_cols = self._get_expected_columns()
            cols_str = ", ".join(expected_cols)
            
            self.conn.execute(
                f"""
                WITH dedup AS (
                  SELECT *,
                         ROW_NUMBER() OVER (
                           PARTITION BY {", ".join(partition_cols)}
                           ORDER BY trade_date DESC
                         ) AS rn
                  FROM {view_name}
                )
                INSERT OR REPLACE INTO {self.SCHEMA}.{self.TABLE} (
                  {cols_str}
                )
                SELECT {cols_str}
                FROM dedup
                WHERE rn = 1
                """
            )
        finally:
            try:
                self.conn.unregister(view_name)
            except Exception:
                pass