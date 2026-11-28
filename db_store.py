"""
VĨ MÔ PULSE — Smart Incremental SQLite Database Store (Local WAL L1 + Optional Turso Cloud L2)
Persists per-source snapshots, incremental date-keyed time-series points,
and assembled dashboard state so:
  1. Opening the website always serves complete verified data immediately (<50ms from L1 SQLite).
  2. Upstream rate-limits or empty responses NEVER overwrite valid data.
  3. New dates/points are merged incrementally (append/upsert by date).
  4. When TURSO_DATABASE_URL + TURSO_AUTH_TOKEN are configured (free cloud SQLite),
     all snapshots & series points replicate permanently to Turso over HTTPS (Hrana v2)
     and automatically restore on Render cold starts / redeploys (zero data loss!).
"""

from __future__ import annotations

import hashlib
import json
import os
import queue
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from security_utils import build_pooled_session, get_logger

logger = get_logger("db_store")

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DEFAULT_DB_PATH = DATA_DIR / "vimo_pulse.db"

SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS source_snapshots (
        source_key TEXT PRIMARY KEY,
        payload_json TEXT NOT NULL,
        fetched_at REAL NOT NULL,
        latest_date TEXT,
        record_count INTEGER NOT NULL DEFAULT 0,
        data_hash TEXT NOT NULL DEFAULT ''
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS series_points (
        series_key TEXT NOT NULL,
        point_date TEXT NOT NULL,
        value_json TEXT NOT NULL,
        updated_at REAL NOT NULL,
        PRIMARY KEY (series_key, point_date)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_series_points_key
        ON series_points (series_key, point_date)
    """,
    """
    CREATE TABLE IF NOT EXISTS dashboard_state (
        state_key TEXT PRIMARY KEY,
        payload_json TEXT NOT NULL,
        updated_at REAL NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS macro_score_history (
        date_ymd TEXT PRIMARY KEY,
        total_score REAL NOT NULL,
        ext_us_score REAL,
        int_vn_score REAL,
        vni_close REAL,
        stance TEXT,
        updated_at REAL NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS signal_history (
        signal_date TEXT NOT NULL,
        ticker TEXT NOT NULL,
        tier_code TEXT NOT NULL,
        triple_score REAL NOT NULL,
        entry_price REAL NOT NULL,
        fair_value REAL,
        wyckoff_stage TEXT,
        macro_score REAL,
        updated_at REAL NOT NULL,
        PRIMARY KEY (signal_date, ticker)
    )
    """,
]


def _canonical_hash(data: Any) -> str:
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]


def _encode_hrana_arg(val: Any) -> dict[str, Any]:
    """Encode Python scalar into Turso Hrana HTTP v2 argument format."""
    if val is None:
        return {"type": "null"}
    if isinstance(val, bool):
        return {"type": "integer", "value": "1" if val else "0"}
    if isinstance(val, int):
        return {"type": "integer", "value": str(val)}
    if isinstance(val, float):
        return {"type": "float", "value": val}
    return {"type": "text", "value": str(val)}


def _decode_hrana_cell(cell: dict[str, Any] | None) -> Any:
    if not cell or cell.get("type") == "null":
        return None
    ctype = cell.get("type")
    val = cell.get("value")
    if ctype == "integer":
        return int(val)
    if ctype == "float":
        return float(val)
    return val


def normalize_turso_pipeline_url(raw_url: str | None) -> str:
    """Convert libsql:// or https:// Turso URL into the Hrana /v2/pipeline HTTPS endpoint."""
    url = (raw_url or "").strip().rstrip("/")
    if not url:
        return ""
    if url.startswith("libsql://"):
        url = "https://" + url[len("libsql://"):]
    elif url.startswith("wss://"):
        url = "https://" + url[len("wss://"):]
    if not url.startswith("https://"):
        return ""
    if not url.endswith("/v2/pipeline"):
        url = url + "/v2/pipeline"
    return url


class TursoCloudClient:
    """Zero-dependency Turso SQLite Cloud client using Hrana HTTP v2 pipeline."""

    def __init__(self, database_url: str, auth_token: str) -> None:
        self.endpoint = normalize_turso_pipeline_url(database_url)
        self.auth_token = (auth_token or "").strip()
        self.enabled = bool(self.endpoint and self.auth_token)
        self._http = build_pooled_session(pool_connections=4, pool_maxsize=4) if self.enabled else None
        self._lock = threading.Lock()
        self.connected = False
        self.synced_writes = 0
        self.last_sync_at: float | None = None
        self.last_error: str | None = None
        self._queue: queue.Queue[list[tuple[str, list[Any]]]] = queue.Queue(maxsize=256)
        if self.enabled:
            threading.Thread(target=self._sync_loop, daemon=True, name="turso-sync").start()

    def _sync_loop(self) -> None:
        """Single serialized background writer to Turso Cloud (prevents concurrent write-lock timeouts)."""
        while True:
            batch = self._queue.get()
            try:
                for i in range(0, len(batch), 80):
                    chunk = batch[i : i + 80]
                    self.execute_batch(chunk, timeout=25.0)
                    with self._lock:
                        self.synced_writes += len(chunk)
            except Exception as exc:
                with self._lock:
                    self.last_error = type(exc).__name__
                logger.warning("Turso async sync failed: %s", exc)
            finally:
                self._queue.task_done()

    def execute_batch(self, statements: list[tuple[str, list[Any]]], timeout: float = 15.0) -> list[list[dict[str, Any]]]:
        """Execute a list of (sql, args) statements in one Hrana /v2/pipeline HTTPS call."""
        if not self.enabled or not self._http or not statements:
            return []
        reqs: list[dict[str, Any]] = []
        for sql, args in statements:
            stmt: dict[str, Any] = {"sql": sql.strip()}
            if args:
                stmt["args"] = [_encode_hrana_arg(a) for a in args]
            reqs.append({"type": "execute", "stmt": stmt})
        reqs.append({"type": "close"})

        resp = self._http.post(
            self.endpoint,
            headers={
                "Authorization": f"Bearer {self.auth_token}",
                "Content-Type": "application/json",
            },
            json={"requests": reqs},
            timeout=timeout,
            allow_redirects=False,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Turso HTTP {resp.status_code}")

        body = resp.json()
        parsed_results: list[list[dict[str, Any]]] = []
        for item in (body.get("results") or [])[: len(statements)]:
            if item.get("type") != "ok":
                err = (item.get("error") or {}).get("message") or "Turso SQL error"
                raise RuntimeError(err)
            res = (item.get("response") or {}).get("result") or {}
            cols = [c.get("name", f"c{idx}") for idx, c in enumerate(res.get("cols") or [])]
            rows_out: list[dict[str, Any]] = []
            for raw_row in res.get("rows") or []:
                rows_out.append({cols[i]: _decode_hrana_cell(raw_row[i]) for i in range(min(len(cols), len(raw_row)))})
            parsed_results.append(rows_out)

        with self._lock:
            self.connected = True
            self.last_sync_at = time.time()
            self.last_error = None
        return parsed_results

    def ensure_schema(self) -> bool:
        if not self.enabled:
            return False
        try:
            self.execute_batch([(sql, []) for sql in SCHEMA_STATEMENTS], timeout=12.0)
            return True
        except Exception as exc:
            with self._lock:
                self.connected = False
                self.last_error = type(exc).__name__
            logger.warning("Turso ensure_schema failed: %s", exc)
            return False

    def push_async(self, statements: list[tuple[str, list[Any]]], chunk_size: int = 80) -> None:
        """Enqueue delta writes to the single serialized Turso background worker without blocking HTTP requests."""
        if not self.enabled or not statements:
            return
        try:
            self._queue.put_nowait(list(statements))
        except queue.Full:
            logger.warning("Turso sync queue full — skipping transient batch.")

    def status_dict(self) -> dict[str, Any]:
        with self._lock:
            return {
                "enabled": self.enabled,
                "provider": "Turso Cloud SQLite" if self.enabled else None,
                "connected": self.connected,
                "synced_writes": self.synced_writes,
                "last_sync_at": self.last_sync_at,
                "last_error": self.last_error,
            }


class MacroDatabase:
    """Thread-safe SQLite WAL store (L1) with optional Turso Cloud SQLite persistence (L2)."""

    def __init__(
        self,
        db_path: Path | str = DEFAULT_DB_PATH,
        turso_url: str | None = None,
        turso_token: str | None = None,
        auto_cloud_env: bool = False,
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        if auto_cloud_env:
            turso_url = turso_url if turso_url is not None else os.environ.get("TURSO_DATABASE_URL", "")
            turso_token = turso_token if turso_token is not None else os.environ.get("TURSO_AUTH_TOKEN", "")
        self.cloud = TursoCloudClient(turso_url or "", turso_token or "")
        self._init_schema()
        if self.cloud.enabled:
            self._bootstrap_from_cloud()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA temp_store=MEMORY;")
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._lock:
            with self._connect() as conn:
                for sql in SCHEMA_STATEMENTS:
                    conn.execute(sql)

    def _bootstrap_from_cloud(self) -> None:
        """On startup (e.g. fresh Render container), restore all permanent data from Turso Cloud into L1 SQLite."""
        if not self.cloud.ensure_schema():
            return
        try:
            res = self.cloud.execute_batch(
                [
                    ("SELECT source_key, payload_json, fetched_at, latest_date, record_count, data_hash FROM source_snapshots", []),
                    ("SELECT series_key, point_date, value_json, updated_at FROM series_points", []),
                    ("SELECT state_key, payload_json, updated_at FROM dashboard_state WHERE state_key = 'latest_dashboard'", []),
                    ("SELECT date_ymd, total_score, ext_us_score, int_vn_score, vni_close, stance, updated_at FROM macro_score_history ORDER BY date_ymd DESC LIMIT 120", []),
                    ("SELECT signal_date, ticker, tier_code, triple_score, entry_price, fair_value, wyckoff_stage, macro_score, updated_at FROM signal_history ORDER BY signal_date DESC LIMIT 200", []),
                ],
                timeout=20.0,
            )
            src_rows = res[0] if len(res) > 0 else []
            pt_rows = res[1] if len(res) > 1 else []
            dash_rows = res[2] if len(res) > 2 else []
            mh_rows = res[3] if len(res) > 3 else []
            sh_rows = res[4] if len(res) > 4 else []

            with self._lock:
                with self._connect() as conn:
                    if src_rows:
                        conn.executemany(
                            """
                            INSERT INTO source_snapshots (source_key, payload_json, fetched_at, latest_date, record_count, data_hash)
                            VALUES (?, ?, ?, ?, ?, ?)
                            ON CONFLICT(source_key) DO UPDATE SET
                                payload_json = CASE WHEN excluded.fetched_at >= source_snapshots.fetched_at THEN excluded.payload_json ELSE source_snapshots.payload_json END,
                                fetched_at = MAX(excluded.fetched_at, source_snapshots.fetched_at),
                                latest_date = COALESCE(excluded.latest_date, source_snapshots.latest_date),
                                record_count = MAX(excluded.record_count, source_snapshots.record_count),
                                data_hash = CASE WHEN excluded.fetched_at >= source_snapshots.fetched_at THEN excluded.data_hash ELSE source_snapshots.data_hash END
                            """,
                            [
                                (
                                    r["source_key"],
                                    r["payload_json"],
                                    float(r["fetched_at"] or 0),
                                    r.get("latest_date"),
                                    int(r.get("record_count") or 0),
                                    r.get("data_hash") or "",
                                )
                                for r in src_rows
                            ],
                        )
                    if pt_rows:
                        conn.executemany(
                            """
                            INSERT INTO series_points (series_key, point_date, value_json, updated_at)
                            VALUES (?, ?, ?, ?)
                            ON CONFLICT(series_key, point_date) DO UPDATE SET
                                value_json = CASE WHEN excluded.updated_at >= series_points.updated_at THEN excluded.value_json ELSE series_points.value_json END,
                                updated_at = MAX(excluded.updated_at, series_points.updated_at)
                            """,
                            [
                                (r["series_key"], r["point_date"], r["value_json"], float(r["updated_at"] or 0))
                                for r in pt_rows
                            ],
                        )
                    if dash_rows:
                        r = dash_rows[0]
                        conn.execute(
                            """
                            INSERT INTO dashboard_state (state_key, payload_json, updated_at)
                            VALUES (?, ?, ?)
                            ON CONFLICT(state_key) DO UPDATE SET
                                payload_json = CASE WHEN excluded.updated_at >= dashboard_state.updated_at THEN excluded.payload_json ELSE dashboard_state.payload_json END,
                                updated_at = MAX(excluded.updated_at, dashboard_state.updated_at)
                            """,
                            (r["state_key"], r["payload_json"], float(r["updated_at"] or 0)),
                        )
                    if mh_rows:
                        conn.executemany(
                            """
                            INSERT INTO macro_score_history (date_ymd, total_score, ext_us_score, int_vn_score, vni_close, stance, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT(date_ymd) DO UPDATE SET
                                total_score = excluded.total_score,
                                ext_us_score = COALESCE(excluded.ext_us_score, macro_score_history.ext_us_score),
                                int_vn_score = COALESCE(excluded.int_vn_score, macro_score_history.int_vn_score),
                                vni_close = COALESCE(excluded.vni_close, macro_score_history.vni_close),
                                stance = COALESCE(excluded.stance, macro_score_history.stance),
                                updated_at = MAX(excluded.updated_at, macro_score_history.updated_at)
                            """,
                            [
                                (r["date_ymd"], float(r["total_score"]), r.get("ext_us_score"), r.get("int_vn_score"), r.get("vni_close"), r.get("stance"), float(r["updated_at"] or 0))
                                for r in mh_rows
                            ],
                        )
                    if sh_rows:
                        conn.executemany(
                            """
                            INSERT INTO signal_history (signal_date, ticker, tier_code, triple_score, entry_price, fair_value, wyckoff_stage, macro_score, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT(signal_date, ticker) DO NOTHING
                            """,
                            [
                                (r["signal_date"], r["ticker"], r["tier_code"], float(r["triple_score"]), float(r["entry_price"]), r.get("fair_value"), r.get("wyckoff_stage"), r.get("macro_score"), float(r["updated_at"] or 0))
                                for r in sh_rows
                            ],
                        )
            logger.info(
                "Turso Cloud bootstrap restored %d sources & %d time-series points into local SQLite L1.",
                len(src_rows),
                len(pt_rows),
            )
        except Exception as exc:
            logger.warning("Turso Cloud bootstrap skipped (%s): %s", type(exc).__name__, exc)

    def get_source_snapshot(self, source_key: str) -> dict[str, Any] | None:
        with self._lock:
            try:
                with self._connect() as conn:
                    row = conn.execute(
                        "SELECT payload_json, fetched_at, latest_date, record_count, data_hash "
                        "FROM source_snapshots WHERE source_key = ?",
                        (source_key,),
                    ).fetchone()
                    if not row:
                        return None
                    return {
                        "data": json.loads(row["payload_json"]),
                        "ts": float(row["fetched_at"]),
                        "latest_date": row["latest_date"],
                        "record_count": int(row["record_count"] or 0),
                        "data_hash": row["data_hash"] or "",
                    }
            except Exception as exc:
                logger.warning("SQLite get_source_snapshot(%s) error: %s", source_key, exc)
                return None

    def get_all_source_snapshots(self) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        with self._lock:
            try:
                with self._connect() as conn:
                    rows = conn.execute(
                        "SELECT source_key, payload_json, fetched_at, latest_date, record_count, data_hash "
                        "FROM source_snapshots"
                    ).fetchall()
                    for row in rows:
                        try:
                            out[row["source_key"]] = {
                                "data": json.loads(row["payload_json"]),
                                "ts": float(row["fetched_at"]),
                                "latest_date": row["latest_date"],
                                "record_count": int(row["record_count"] or 0),
                                "data_hash": row["data_hash"] or "",
                            }
                        except Exception:
                            continue
            except Exception as exc:
                logger.warning("SQLite get_all_source_snapshots error: %s", exc)
        return out

    def save_source_snapshot(
        self,
        source_key: str,
        data: Any,
        latest_date: str | None = None,
        record_count: int = 0,
        fetched_at: float | None = None,
    ) -> dict[str, Any]:
        ts = float(fetched_at if fetched_at is not None else time.time())
        new_hash = _canonical_hash(data)
        payload_json = json.dumps(data, ensure_ascii=False)
        upsert_sql = """
            INSERT INTO source_snapshots (source_key, payload_json, fetched_at, latest_date, record_count, data_hash)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_key) DO UPDATE SET
                payload_json = excluded.payload_json,
                fetched_at = excluded.fetched_at,
                latest_date = COALESCE(excluded.latest_date, source_snapshots.latest_date),
                record_count = excluded.record_count,
                data_hash = excluded.data_hash
        """
        params = [source_key, payload_json, ts, latest_date, int(record_count), new_hash]
        with self._lock:
            try:
                with self._connect() as conn:
                    prev = conn.execute(
                        "SELECT data_hash, record_count FROM source_snapshots WHERE source_key = ?",
                        (source_key,),
                    ).fetchone()
                    changed = (prev is None) or (prev["data_hash"] != new_hash)
                    prev_count = int(prev["record_count"]) if prev else 0
                    conn.execute(upsert_sql, params)
                    if self.cloud.enabled and ts > 0:
                        self.cloud.push_async([(upsert_sql, params)])
                    return {
                        "changed": changed,
                        "prev_count": prev_count,
                        "new_count": int(record_count),
                        "added_delta": max(0, int(record_count) - prev_count),
                    }
            except Exception as exc:
                logger.warning("SQLite save_source_snapshot(%s) error: %s", source_key, exc)
                return {"changed": False, "prev_count": 0, "new_count": int(record_count), "added_delta": 0}

    def touch_source_checked(self, source_key: str, checked_at: float | None = None) -> None:
        """Update fetched_at timestamp when upstream was checked and confirmed unchanged."""
        ts = float(checked_at if checked_at is not None else time.time())
        sql = "UPDATE source_snapshots SET fetched_at = ? WHERE source_key = ?"
        with self._lock:
            try:
                with self._connect() as conn:
                    conn.execute(sql, (ts, source_key))
                if self.cloud.enabled:
                    self.cloud.push_async([(sql, [ts, source_key])])
            except Exception as exc:
                logger.warning("SQLite touch_source_checked(%s) error: %s", source_key, exc)

    def upsert_series_points(
        self,
        series_key: str,
        points: list[dict[str, Any]],
        date_key: str = "date",
    ) -> tuple[list[dict[str, Any]], int]:
        """
        Incrementally merge incoming time-series points with existing SQLite history.
        Only inserts/updates dates that are new or changed; NEVER deletes older history.
        Also replicates ONLY the new/changed delta points to Turso Cloud if configured.
        """
        now = time.time()
        upsert_sql = """
            INSERT INTO series_points (series_key, point_date, value_json, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(series_key, point_date) DO UPDATE SET
                value_json = excluded.value_json,
                updated_at = excluded.updated_at
        """
        with self._lock:
            try:
                with self._connect() as conn:
                    existing_rows = conn.execute(
                        "SELECT point_date, value_json FROM series_points WHERE series_key = ? ORDER BY point_date ASC",
                        (series_key,),
                    ).fetchall()
                    existing_map: dict[str, str] = {r["point_date"]: r["value_json"] for r in existing_rows}

                    to_write: list[tuple[str, str, str, float]] = []
                    for pt in points or []:
                        if not isinstance(pt, dict):
                            continue
                        dt = str(pt.get(date_key) or "").strip()
                        if not dt:
                            continue
                        val_json = json.dumps(pt, ensure_ascii=False, sort_keys=True)
                        if existing_map.get(dt) != val_json:
                            existing_map[dt] = val_json
                            to_write.append((series_key, dt, val_json, now))

                    if to_write:
                        conn.executemany(upsert_sql, to_write)
                        if self.cloud.enabled:
                            self.cloud.push_async([(upsert_sql, list(row)) for row in to_write])

                    merged = [json.loads(existing_map[d]) for d in sorted(existing_map.keys())]
                    return merged, len(to_write)
            except Exception as exc:
                logger.warning("SQLite upsert_series_points(%s) error: %s", series_key, exc)
                dedup = {str(p.get(date_key)): p for p in (points or []) if isinstance(p, dict) and p.get(date_key)}
                return [dedup[d] for d in sorted(dedup.keys())], 0

    def load_series_points(self, series_key: str) -> list[dict[str, Any]]:
        with self._lock:
            try:
                with self._connect() as conn:
                    rows = conn.execute(
                        "SELECT value_json FROM series_points WHERE series_key = ? ORDER BY point_date ASC",
                        (series_key,),
                    ).fetchall()
                    return [json.loads(r["value_json"]) for r in rows]
            except Exception as exc:
                logger.warning("SQLite load_series_points(%s) error: %s", series_key, exc)
                return []

    def save_dashboard_snapshot(self, payload: dict[str, Any]) -> None:
        now = time.time()
        raw = json.dumps(payload, ensure_ascii=False)
        sql = """
            INSERT INTO dashboard_state (state_key, payload_json, updated_at)
            VALUES ('latest_dashboard', ?, ?)
            ON CONFLICT(state_key) DO UPDATE SET
                payload_json = excluded.payload_json,
                updated_at = excluded.updated_at
        """
        with self._lock:
            try:
                with self._connect() as conn:
                    conn.execute(sql, (raw, now))
                if self.cloud.enabled:
                    self.cloud.push_async([(sql, [raw, now])])
            except Exception as exc:
                logger.warning("SQLite save_dashboard_snapshot error: %s", exc)

    def load_dashboard_snapshot(self) -> dict[str, Any] | None:
        with self._lock:
            try:
                with self._connect() as conn:
                    row = conn.execute(
                        "SELECT payload_json FROM dashboard_state WHERE state_key = 'latest_dashboard'"
                    ).fetchone()
                    if not row:
                        return None
                    return json.loads(row["payload_json"])
            except Exception as exc:
                logger.warning("SQLite load_dashboard_snapshot error: %s", exc)
                return None

    def record_macro_score(
        self,
        date_ymd: str,
        total_score: float,
        ext_us_score: float | None = None,
        int_vn_score: float | None = None,
        vni_close: float | None = None,
        stance: str = "",
    ) -> None:
        """Persist daily Macro Compass & External/Internal score snapshot (L1 SQLite + L2 Turso)."""
        if not date_ymd:
            return
        now = time.time()
        sql = """
            INSERT INTO macro_score_history (date_ymd, total_score, ext_us_score, int_vn_score, vni_close, stance, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date_ymd) DO UPDATE SET
                total_score = excluded.total_score,
                ext_us_score = COALESCE(excluded.ext_us_score, macro_score_history.ext_us_score),
                int_vn_score = COALESCE(excluded.int_vn_score, macro_score_history.int_vn_score),
                vni_close = COALESCE(excluded.vni_close, macro_score_history.vni_close),
                stance = COALESCE(excluded.stance, macro_score_history.stance),
                updated_at = excluded.updated_at
        """
        params = [date_ymd[:10], float(total_score), ext_us_score, int_vn_score, vni_close, stance, now]
        with self._lock:
            try:
                with self._connect() as conn:
                    conn.execute(sql, params)
                if self.cloud.enabled:
                    self.cloud.push_async([(sql, params)])
            except Exception as exc:
                logger.warning("SQLite record_macro_score error: %s", exc)

    def load_macro_score_history(self, limit: int = 90) -> list[dict[str, Any]]:
        with self._lock:
            try:
                with self._connect() as conn:
                    rows = conn.execute(
                        "SELECT date_ymd, total_score, ext_us_score, int_vn_score, vni_close, stance "
                        "FROM macro_score_history ORDER BY date_ymd DESC LIMIT ?",
                        (max(1, min(365, int(limit))),),
                    ).fetchall()
                    out = [dict(r) for r in reversed(rows)]
                    return out
            except Exception as exc:
                logger.warning("SQLite load_macro_score_history error: %s", exc)
                return []

    def record_signal_snapshots(
        self,
        signal_date: str,
        rows: list[dict[str, Any]],
        macro_score: float | None = None,
    ) -> int:
        """Record daily DIAMOND / ACCUMULATE / AVOID conviction signals (immutable per date+ticker for honest backtesting)."""
        if not signal_date or not rows:
            return 0
        now = time.time()
        sql = """
            INSERT INTO signal_history (signal_date, ticker, tier_code, triple_score, entry_price, fair_value, wyckoff_stage, macro_score, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(signal_date, ticker) DO NOTHING
        """
        batch: list[list[Any]] = []
        for r in rows:
            tier = r.get("tier_code")
            px = float(r.get("price") or 0)
            if tier not in ("DIAMOND", "ACCUMULATE", "AVOID") or px <= 0:
                continue
            batch.append([
                signal_date[:10],
                str(r["ticker"]).upper(),
                tier,
                round(float(r.get("triple_score") or 0), 1),
                round(px, 2),
                round(float(r.get("fair_value_macro") or 0), 2),
                str(r.get("wyckoff_stage") or ""),
                float(macro_score) if macro_score is not None else None,
                now,
            ])
        if not batch:
            return 0
        with self._lock:
            try:
                inserted = 0
                with self._connect() as conn:
                    for item in batch:
                        cur = conn.execute(sql, item)
                        if cur.rowcount and cur.rowcount > 0:
                            inserted += 1
                if inserted > 0 and self.cloud.enabled:
                    self.cloud.push_async([(sql, item) for item in batch])
                return inserted
            except Exception as exc:
                logger.warning("SQLite record_signal_snapshots error: %s", exc)
                return 0

    def load_signal_history(self, limit: int = 120) -> list[dict[str, Any]]:
        with self._lock:
            try:
                with self._connect() as conn:
                    rows = conn.execute(
                        "SELECT signal_date, ticker, tier_code, triple_score, entry_price, fair_value, wyckoff_stage, macro_score "
                        "FROM signal_history ORDER BY signal_date DESC, triple_score DESC LIMIT ?",
                        (max(1, min(500, int(limit))),),
                    ).fetchall()
                    return [dict(r) for r in rows]
            except Exception as exc:
                logger.warning("SQLite load_signal_history error: %s", exc)
                return []

    def get_db_stats(self) -> dict[str, Any]:
        with self._lock:
            try:
                now = time.time()
                with self._connect() as conn:
                    src_rows = conn.execute(
                        "SELECT source_key, fetched_at, latest_date, record_count FROM source_snapshots ORDER BY source_key"
                    ).fetchall()
                    pt_row = conn.execute("SELECT COUNT(*) AS cnt FROM series_points").fetchone()
                    total_points = int(pt_row["cnt"]) if pt_row else 0
                size_kb = round(self.db_path.stat().st_size / 1024.0, 1) if self.db_path.exists() else 0.0
                sources = {
                    r["source_key"]: {
                        "age_sec": round(max(0.0, now - float(r["fetched_at"])), 1),
                        "latest_date": r["latest_date"],
                        "records": int(r["record_count"] or 0),
                    }
                    for r in src_rows
                }
                return {
                    "engine": "Turso Cloud + SQLite WAL" if self.cloud.enabled else "SQLite WAL",
                    "db_file": self.db_path.name,
                    "size_kb": size_kb,
                    "sources_count": len(sources),
                    "total_series_points": total_points,
                    "cloud_sync": self.cloud.status_dict(),
                    "sources": sources,
                }
            except Exception as exc:
                logger.warning("SQLite get_db_stats error: %s", exc)
                return {
                    "engine": "SQLite WAL",
                    "sources_count": 0,
                    "total_series_points": 0,
                    "cloud_sync": self.cloud.status_dict(),
                    "sources": {},
                }


# Global singleton DB instance (auto-connects to Turso Cloud if TURSO_DATABASE_URL & TURSO_AUTH_TOKEN are set)
macro_db = MacroDatabase(DEFAULT_DB_PATH, auto_cloud_env=True)
