from typing import Optional

import duckdb

from .index.daily import Daily
from .index.weight import Weight
from .stock.daily import StockDaily


class IndexSchema:
    SCHEMA = "index"

    def __init__(self, conn: duckdb.DuckDBPyConnection) -> None:
        self.conn = conn
        self._ensure_schema()
        self._daily: Optional[Daily] = None
        self._weight: Optional[Weight] = None

    def _ensure_schema(self) -> None:
        self.conn.execute(f"CREATE SCHEMA IF NOT EXISTS {self.SCHEMA}")

    @property
    def daily(self) -> Daily:
        if self._daily is None:
            self._daily = Daily(self.conn)
        return self._daily

    @property
    def weight(self) -> Weight:
        if self._weight is None:
            self._weight = Weight(self.conn)
        return self._weight


class StockSchema:
    SCHEMA = "stock"

    def __init__(self, conn: duckdb.DuckDBPyConnection) -> None:
        self.conn = conn
        self._ensure_schema()
        self._daily: Optional[StockDaily] = None

    def _ensure_schema(self) -> None:
        self.conn.execute(f"CREATE SCHEMA IF NOT EXISTS {self.SCHEMA}")

    @property
    def daily(self) -> StockDaily:
        if self._daily is None:
            self._daily = StockDaily(self.conn)
        return self._daily