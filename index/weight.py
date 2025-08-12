from typing import List, Optional

import pandas as pd

from ..table import Table


class Weight(Table):
    SCHEMA = "index"
    TABLE = "weight"
    FIELDS = {
        "index_code": "VARCHAR NOT NULL",
        "con_code": "VARCHAR NOT NULL", 
        "trade_date": "DATE NOT NULL",
        "weight": "DOUBLE",
    }
    PRIMARY_KEY_COLUMNS = ["index_code", "con_code", "trade_date"]

    def fetch_index_weight(
        self,
        index_code: str,
        trade_date: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> pd.DataFrame:
        df: pd.DataFrame = self.pro.index_weight(
            index_code=index_code,
            trade_date=trade_date,
            start_date=start_date,
            end_date=end_date
        )
        df = self._process_dataframe(df)
        return df

    def select(
        self,
        fields: Optional[List[str]] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        index_code: Optional[str] = None,
        con_code: Optional[str] = None,
    ) -> pd.DataFrame:
        """
        Select data from the weight table
        
        Args:
            fields: List of field names to return. If None, returns all fields.
            start_date: Start date filter (YYYY-MM-DD format)
            end_date: End date filter (YYYY-MM-DD format)
            index_code: Filter by specific index code
            con_code: Filter by specific constituent code
            
        Returns:
            DataFrame with selected data
        """
        # 确定要选择的字段
        if fields is None:
            fields = self._get_expected_columns()
        else:
            # 验证字段是否存在
            available_fields = self._get_expected_columns()
            invalid_fields = [f for f in fields if f not in available_fields]
            if invalid_fields:
                raise ValueError(f"Invalid fields: {invalid_fields}. Available fields: {available_fields}")
        
        fields_str = ", ".join(fields)
        
        # 构建 WHERE 条件
        conditions = []
        if start_date:
            conditions.append(f"trade_date >= '{start_date}'")
        if end_date:
            conditions.append(f"trade_date <= '{end_date}'")
        if index_code:
            conditions.append(f"index_code = '{index_code}'")
        if con_code:
            conditions.append(f"con_code = '{con_code}'")
        
        where_clause = ""
        if conditions:
            where_clause = "WHERE " + " AND ".join(conditions)
        
        query = f"""
        SELECT {fields_str}
        FROM {self.SCHEMA}.{self.TABLE}
        {where_clause}
        ORDER BY trade_date, index_code, con_code
        """
        
        return self.conn.execute(query).df()

    def load_and_upsert(
        self,
        index_code: str,
        trade_date: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> None:
        df = self.fetch_index_weight(
            index_code=index_code,
            trade_date=trade_date,
            start_date=start_date,
            end_date=end_date
        )
        self.upsert_df(df)