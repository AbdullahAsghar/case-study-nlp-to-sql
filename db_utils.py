"""
Safe, read-only SQL execution against the local SQLite database.
"""

import re
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).parent / "case_study.db"
MAX_ROWS = 500

FORBIDDEN_KEYWORDS = [
    "insert", "update", "delete", "drop", "alter", "create", "replace",
    "truncate", "attach", "detach", "pragma", "vacuum", "reindex",
    "grant", "revoke", "exec", "execute", "call",
]
_WORD_RE_CACHE = {kw: re.compile(rf"\b{kw}\b", re.IGNORECASE) for kw in FORBIDDEN_KEYWORDS}


@dataclass
class SafetyCheck:
    is_safe: bool
    reason: str = ""


@dataclass
class QueryResult:
    ok: bool
    df: pd.DataFrame = field(default_factory=pd.DataFrame)
    row_count: int = 0
    truncated: bool = False
    error: str = ""
    elapsed_ms: float = 0.0
    tables_used: list = field(default_factory=list)


def check_sql_safety(sql: str) -> SafetyCheck:
    if not sql or not sql.strip():
        return SafetyCheck(False, "Empty query.")

    stripped = sql.strip()
    body = stripped[:-1] if stripped.endswith(";") else stripped
    if ";" in body:
        return SafetyCheck(False, "Multiple statements are not allowed.")

    first_word_match = re.match(r"^\s*(\w+)", body, re.IGNORECASE)
    first_word = first_word_match.group(1).lower() if first_word_match else ""
    if first_word not in ("select", "with"):
        return SafetyCheck(False, f"Only SELECT statements are allowed (got '{first_word}').")

    for kw, pattern in _WORD_RE_CACHE.items():
        if pattern.search(body):
            return SafetyCheck(False, f"Query contains a disallowed keyword: '{kw}'.")

    return SafetyCheck(True)


def _extract_tables_used(sql: str) -> list:
    known = [
        "clean_orders", "clean_customers", "clean_products", "clean_paid_media",
        "clean_web_analytics", "clean_returns_refunds", "clean_targets_budgets",
        "stg_order_items_all",
    ]
    return [t for t in known if re.search(rf"\b{t}\b", sql, re.IGNORECASE)]


def run_query(sql: str) -> QueryResult:
    safety = check_sql_safety(sql)
    if not safety.is_safe:
        return QueryResult(ok=False, error=f"Blocked: {safety.reason}")

    if not DB_PATH.exists():
        return QueryResult(ok=False, error=f"Database not found at {DB_PATH}.")

    exec_sql = sql.strip().rstrip(";")
    if not re.search(r"\blimit\s+\d+", exec_sql, re.IGNORECASE):
        capped_sql = f"SELECT * FROM ({exec_sql}) AS _q LIMIT {MAX_ROWS + 1}"
    else:
        capped_sql = exec_sql

    start = time.time()
    try:
        uri = f"file:{DB_PATH}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        try:
            df = pd.read_sql_query(capped_sql, conn)
        finally:
            conn.close()
    except Exception as e:
        return QueryResult(ok=False, error=str(e), elapsed_ms=(time.time() - start) * 1000)

    elapsed_ms = (time.time() - start) * 1000
    truncated = len(df) > MAX_ROWS
    if truncated:
        df = df.iloc[:MAX_ROWS]

    return QueryResult(
        ok=True, df=df, row_count=len(df), truncated=truncated,
        elapsed_ms=elapsed_ms, tables_used=_extract_tables_used(sql),
    )
