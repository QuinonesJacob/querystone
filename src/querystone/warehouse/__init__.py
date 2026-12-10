"""Warehouse connectors (HARDENED — read CLAUDE.md here before editing).

Each connector is constructible from a WarehouseProfile; non-DuckDB drivers are imported
lazily, so importing this package never needs an optional extra.
"""

from querystone.warehouse.base import QueryResult, Warehouse
from querystone.warehouse.bigquery import BigQueryWarehouse
from querystone.warehouse.clickhouse import ClickHouseWarehouse
from querystone.warehouse.databricks import DatabricksWarehouse
from querystone.warehouse.duckdb import DuckDBWarehouse
from querystone.warehouse.mysql import MySQLWarehouse
from querystone.warehouse.postgres import PostgresWarehouse
from querystone.warehouse.redshift import RedshiftWarehouse
from querystone.warehouse.snowflake import SnowflakeWarehouse

__all__ = [
    "BigQueryWarehouse",
    "ClickHouseWarehouse",
    "DatabricksWarehouse",
    "DuckDBWarehouse",
    "MySQLWarehouse",
    "PostgresWarehouse",
    "QueryResult",
    "RedshiftWarehouse",
    "SnowflakeWarehouse",
    "Warehouse",
]
