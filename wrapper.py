import os
from typing import Optional

import duckdb
import tushare as ts
from dotenv import load_dotenv

from .schema import IndexSchema, StockSchema  # 添加 StockSchema 导入

# Initialize Tushare token
load_dotenv()
if os.getenv("TUSHARE_TOKEN"):
    ts.set_token(os.getenv("TUSHARE_TOKEN", ""))


class DuckDBWrapper:
    def __init__(
        self,
        db_path: Optional[str] = None,
        conn: Optional[duckdb.DuckDBPyConnection] = None,
        read_only: bool = False,
    ) -> None:
        self._external_conn = conn is not None
        self._conn = conn or duckdb.connect(
            db_path or os.getenv("DUCKDB_PATH", ""), read_only=read_only
        )

        self._index: Optional[IndexSchema] = None
        self._stock: Optional[StockSchema] = None  # 新增 stock schema 占位

    @property
    def conn(self) -> duckdb.DuckDBPyConnection:
        return self._conn

    @property
    def index(self) -> IndexSchema:
        if self._index is None:
            self._index = IndexSchema(self._conn)
        return self._index

    @property
    def stock(self) -> StockSchema:  # 新增 stock 访问器
        if self._stock is None:
            self._stock = StockSchema(self._conn)
        return self._stock

    def close(self) -> None:
        if self._conn is not None and not self._external_conn:
            try:
                self._conn.close()
            finally:
                self._conn = None
                self._index = None
                self._stock = None  # 清理 stock schema

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


