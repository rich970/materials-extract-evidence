"""Save and read extracted evidence in a small SQLite database."""

import sqlite3
from pathlib import Path


class EvidenceDatabase:
    """Persist property records with enough paper information to cite them."""

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.database_path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS evidence (
                    id INTEGER PRIMARY KEY,
                    pubmed_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    pubmed_url TEXT NOT NULL,
                    material TEXT NOT NULL,
                    property_name TEXT NOT NULL,
                    value TEXT NOT NULL,
                    units TEXT NOT NULL,
                    context TEXT NOT NULL,
                    UNIQUE (pubmed_id, material, property_name, value, units, context)
                )
                """
            )

    def save_records(self, records: list[dict[str, str]]) -> None:
        """Add extracted records, ignoring exact duplicates."""
        with sqlite3.connect(self.database_path) as connection:
            connection.executemany(
                """
                INSERT OR IGNORE INTO evidence (
                    pubmed_id, title, pubmed_url, material, property_name,
                    value, units, context
                ) VALUES (
                    :pubmed_id, :title, :pubmed_url, :material, :property_name,
                    :value, :units, :context
                )
                """,
                records,
            )

    def get_records(
        self, property_name: str | None = None, limit: int = 100
    ) -> list[dict[str, object]]:
        """Return stored evidence, optionally filtered by property name."""
        if limit < 1:
            raise ValueError("limit must be at least 1.")

        query = "SELECT * FROM evidence"
        parameters: list[str | int] = []
        if property_name:
            query += " WHERE property_name = ?"
            parameters.append(property_name)
        query += " ORDER BY id LIMIT ?"
        parameters.append(limit)

        with sqlite3.connect(self.database_path) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(query, parameters).fetchall()
        return [dict(row) for row in rows]
