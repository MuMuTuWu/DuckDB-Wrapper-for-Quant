"""duckdb_loaders

面向 DuckDB 的数据加载器集合，提供 DB(schema.table.method) 的调用风格。

快速使用：

```python
from duckdb_loaders import DuckDBWrapper

with DuckDBWrapper() as wrapper:
    wrapper.index.daily.load_and_upsert(ts_code="000300.SH", start_date="20100101")
    print("数据加载完成")
```
"""

from .wrapper import DuckDBWrapper

__all__ = [
    "DuckDBWrapper",
]