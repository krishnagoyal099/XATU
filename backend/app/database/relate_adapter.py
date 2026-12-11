
"""Explicit adapter for relate-db 1.6.0 with graph object deserialization."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import date, datetime
from importlib import import_module, metadata
from pathlib import Path
from threading import Lock
from types import ModuleType
from typing import Any, TypeVar

from app.core.exceptions import (
    DatabasePersistenceError,
    DatabaseQueryError,
    DatabaseUnavailableError,
)
from app.database.queries import HEALTH_QUERY

logger = logging.getLogger(__name__)

SUPPORTED_RELATE_VERSION = "1.6.0"
T = TypeVar("T")


def _sanitize_value(val: Any) -> Any:
    """Recursively deserialize native Relate objects into standard Python dictionaries."""
    if val is None or isinstance(val, (int, float, str, bool)):
        return val

    # Relate Node
    if hasattr(val, "labels") and hasattr(val, "properties"):
        labels = [str(lbl) for lbl in getattr(val, "labels", [])]
        props = dict(getattr(val, "properties", {}))
        return {
            "__type__": "node",
            "id": str(props.get("id", getattr(val, "id", ""))),
            "labels": labels,
            "properties": {k: _sanitize_value(v) for k, v in props.items()},
        }

    # Relate Relationship
    if hasattr(val, "type") and hasattr(val, "start_node"):
        props = dict(getattr(val, "properties", {}))
        return {
            "__type__": "relationship",
            "id": str(props.get("id", getattr(val, "id", ""))),
            "type": str(getattr(val, "type", "")),
            "start_node": getattr(val, "start_node", None),
            "end_node": getattr(val, "end_node", None),
            "properties": {k: _sanitize_value(v) for k, v in props.items()},
        }

    if isinstance(val, (datetime, date)):
        return val.isoformat()

    # Any mapping-like native object → dict (Relate may return native Maps).
    if hasattr(val, "items") and callable(getattr(val, "items")):
        try:
            return {str(k): _sanitize_value(v) for k, v in val.items()}
        except Exception:
            pass

    if isinstance(val, dict):
        return {str(k): _sanitize_value(v) for k, v in val.items()}

    if isinstance(val, (list, tuple, set)):
        return [_sanitize_value(item) for item in val]

    # Handle Record objects that support .data()
    if hasattr(val, "data") and callable(val.data):
        try:
            return _sanitize_value(val.data())
        except Exception:
            pass

    return str(val)


@dataclass(frozen=True)
class CypherStatement:
    """An internal, backend-owned statement with separate parameter values."""

    cypher: str
    parameters: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.cypher, str) or not self.cypher.strip():
            raise ValueError("A non-empty Cypher statement is required.")


def load_relate() -> ModuleType:
    install_hint = (
        "From the project root, run: "
        "python -m pip install -r backend/requirements.txt"
    )

    try:
        installed_version = metadata.version("relate-db")
    except metadata.PackageNotFoundError as exc:
        raise DatabaseUnavailableError(
            f"relate-db is not installed in this Python environment. {install_hint}"
        ) from exc

    if installed_version != SUPPORTED_RELATE_VERSION:
        raise DatabaseUnavailableError(
            f"This adapter requires relate-db=={SUPPORTED_RELATE_VERSION}; "
            f"found {installed_version}. {install_hint}"
        )

    try:
        return import_module("relate")
    except (ImportError, OSError) as exc:
        raise DatabaseUnavailableError(
            "The Relate Python/native module could not be imported. "
            "Check the active virtual environment and platform-compatible "
            f"installation. {install_hint}"
        ) from exc


class RelateAdapter:
    """Thread-safe persistent Relate connection with deserialized record returns."""

    def __init__(self, store_path: Path | str) -> None:
        if str(store_path).strip() == ":memory:":
            raise ValueError("A persistent Relate store is required.")

        self._store_path = Path(store_path).expanduser().resolve()
        self._executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="knowbefore-relate",
        )
        self._state_lock = Lock()
        self._closed = False
        self._close_future: Future[None] | None = None
        self._connection: Any | None = None
        self._broken = False

    @property
    def store_path(self) -> Path:
        return self._store_path

    def _dispatch(self, operation: Callable[..., T], *args: Any) -> T:
        with self._state_lock:
            if self._closed:
                raise DatabaseUnavailableError("The Relate adapter is closed.")
            future = self._executor.submit(operation, *args)

        return future.result()

    def open(self) -> None:
        self._dispatch(self._open_connection)

    def _open_connection(self) -> None:
        if self._connection is not None:
            self._require_connection()
            return

        relate = load_relate()
        connection = None

        try:
            if self._store_path.exists() and not self._store_path.is_dir():
                raise ValueError(
                    f"The configured Relate store must be a directory: {self._store_path}"
                )

            self._store_path.mkdir(parents=True, exist_ok=True)
            connection = relate.connect(str(self._store_path))
            connection.autocommit = False

            self._connection = connection
            self._broken = False
        except Exception as exc:
            if connection is not None:
                try:
                    connection.close()
                except Exception:
                    logger.exception("Cleanup after Relate initialization failed.")

            raise DatabaseUnavailableError(
                f"Could not open the Relate directory '{self._store_path}'."
            ) from exc

    def _require_connection(self) -> Any:
        if self._connection is None:
            raise DatabaseUnavailableError("Relate has not been opened.")
        if self._broken:
            raise DatabaseUnavailableError(
                "Relate was marked unavailable after a persistence or recovery failure."
            )
        return self._connection

    @staticmethod
    def _fetch(connection: Any, statement: CypherStatement) -> list[dict[str, Any]]:
        cursor = connection.execute(
            statement.cypher,
            dict(statement.parameters),
        )
        try:
            raw_records = cursor.fetchall()
            results: list[dict[str, Any]] = []
            for record in raw_records:
                record_dict = dict(record)
                sanitized = {k: _sanitize_value(v) for k, v in record_dict.items()}
                results.append(sanitized)
            return results
        finally:
            cursor.close()

    def _rollback_or_fail(self, connection: Any) -> None:
        try:
            connection.rollback()
        except Exception as exc:
            self._broken = True
            raise DatabaseUnavailableError(
                "Relate rollback failed. Connection marked broken."
            ) from exc

    def _run_transaction(
        self,
        statements: tuple[CypherStatement, ...],
        commit: bool,
    ) -> list[list[dict[str, Any]]]:
        connection = self._require_connection()

        try:
            results = [
                self._fetch(connection, statement)
                for statement in statements
            ]
        except Exception as exc:
            self._rollback_or_fail(connection)
            raise DatabaseQueryError(
                "Relate rejected a database operation; its transaction was rolled back."
            ) from exc

        if not commit:
            self._rollback_or_fail(connection)
            return results

        try:
            connection.commit()
        except Exception as exc:
            self._broken = True
            try:
                connection.rollback()
            except Exception:
                logger.exception("Rollback after a failed Relate commit also failed.")

            raise DatabasePersistenceError("Relate commit failed.") from exc

        return results

    def query(
        self,
        cypher: str,
        parameters: Mapping[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        statement = CypherStatement(
            cypher,
            deepcopy(dict(parameters or {})),
        )
        return self._dispatch(
            self._run_transaction,
            (statement,),
            False,
        )[0]

    def write_transaction(
        self,
        statements: Sequence[CypherStatement],
    ) -> list[list[dict[str, Any]]]:
        if not statements:
            raise ValueError("A write transaction requires at least one statement.")

        copied = tuple(
            CypherStatement(
                statement.cypher,
                deepcopy(dict(statement.parameters)),
            )
            for statement in statements
        )
        return self._dispatch(self._run_transaction, copied, True)

    def health_check(self) -> int:
        rows = self.query(HEALTH_QUERY)
        if len(rows) != 1:
            raise DatabaseUnavailableError("Unexpected health-check row shape.")

        count = rows[0].get("node_count")
        if type(count) is not int or count < 0:
            raise DatabaseUnavailableError("Invalid health-check node count.")

        return count

    def _close_connection(self) -> None:
        connection = self._connection
        self._connection = None

        if connection is None:
            return

        try:
            try:
                connection.rollback()
            finally:
                connection.close()
        except Exception as exc:
            raise DatabaseUnavailableError(
                "Relate did not shut down cleanly."
            ) from exc

    def close(self) -> None:
        with self._state_lock:
            if self._close_future is None:
                self._closed = True
                self._close_future = self._executor.submit(self._close_connection)

            future = self._close_future

        try:
            future.result()
        finally:
            self._executor.shutdown(wait=True, cancel_futures=False)
