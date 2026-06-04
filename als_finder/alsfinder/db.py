from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


SCHEMA_SQL = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS datasets (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  repo TEXT NOT NULL,
  accession TEXT NOT NULL,
  title TEXT,
  summary TEXT,
  organism TEXT,
  study_type TEXT,
  n_samples INTEGER,
  platforms TEXT,
  url TEXT,
  pubdate TEXT,
  last_updated TEXT,
  keywords TEXT,
  raw_json TEXT,
  UNIQUE(repo, accession)
);

CREATE INDEX IF NOT EXISTS idx_datasets_repo_acc ON datasets(repo, accession);
CREATE INDEX IF NOT EXISTS idx_datasets_title ON datasets(title);

CREATE TABLE IF NOT EXISTS platforms (
  platform_acc TEXT PRIMARY KEY,
  title TEXT,
  organism TEXT,
  url TEXT,
  last_indexed TEXT
);

CREATE TABLE IF NOT EXISTS platform_features (
  platform_acc TEXT NOT NULL,
  feature TEXT NOT NULL,
  feature_type TEXT NOT NULL,
  PRIMARY KEY (platform_acc, feature, feature_type),
  FOREIGN KEY (platform_acc) REFERENCES platforms(platform_acc)
);

CREATE TABLE IF NOT EXISTS feature_map (
  feature TEXT NOT NULL,
  feature_type TEXT NOT NULL,
  accession TEXT NOT NULL,
  repo TEXT NOT NULL,
  platforms TEXT,
  PRIMARY KEY (feature, feature_type, accession, repo)
);

CREATE INDEX IF NOT EXISTS idx_feature_map_feature ON feature_map(feature);
CREATE INDEX IF NOT EXISTS idx_feature_map_accession ON feature_map(accession);

CREATE TABLE IF NOT EXISTS dataset_files (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  repo TEXT NOT NULL,
  accession TEXT NOT NULL,
  filename TEXT NOT NULL,
  file_url TEXT,
  file_type TEXT,
  file_size INTEGER,
  classification TEXT,
  last_checked TEXT,
  FOREIGN KEY (repo, accession) REFERENCES datasets(repo, accession),
  UNIQUE(repo, accession, filename)
);

CREATE INDEX IF NOT EXISTS idx_dataset_files_accession ON dataset_files(repo, accession);
CREATE INDEX IF NOT EXISTS idx_dataset_files_type ON dataset_files(file_type);
"""


def connect(db_path: str | Path) -> sqlite3.Connection:
    connection = sqlite3.connect(str(db_path), timeout=30)
    connection.execute("PRAGMA foreign_keys = ON;")
    connection.execute("PRAGMA busy_timeout = 10000;")
    return connection


def init_db(connection: sqlite3.Connection) -> None:
    connection.executescript(SCHEMA_SQL)
    connection.commit()


def upsert_dataset(connection: sqlite3.Connection, row: dict[str, Any]) -> None:
    columns = [
        "repo",
        "accession",
        "title",
        "summary",
        "organism",
        "study_type",
        "n_samples",
        "platforms",
        "url",
        "pubdate",
        "last_updated",
        "keywords",
        "raw_json",
    ]
    values = [row.get(column) for column in columns]
    placeholders = ",".join(["?"] * len(columns))
    updates = ",".join([f"{column}=excluded.{column}" for column in columns[2:]])

    sql = f"""
    INSERT INTO datasets ({','.join(columns)})
    VALUES ({placeholders})
    ON CONFLICT(repo, accession) DO UPDATE SET {updates};
    """
    connection.execute(sql, values)


def upsert_platform(connection: sqlite3.Connection, row: dict[str, Any]) -> None:
    connection.execute(
        """
        INSERT INTO platforms(platform_acc, title, organism, url, last_indexed)
        VALUES(?,?,?,?,?)
        ON CONFLICT(platform_acc) DO UPDATE SET
          title=excluded.title,
          organism=excluded.organism,
          url=excluded.url,
          last_indexed=excluded.last_indexed;
        """,
        (
            row.get("platform_acc"),
            row.get("title"),
            row.get("organism"),
            row.get("url"),
            row.get("last_indexed"),
        ),
    )


def insert_many(connection: sqlite3.Connection, sql: str, rows: list[tuple]) -> None:
    if rows:
        connection.executemany(sql, rows)


def upsert_dataset_file(connection: sqlite3.Connection, row: dict[str, Any]) -> None:
    """Insert or update a dataset file record."""
    connection.execute(
        """
        INSERT INTO dataset_files(repo, accession, filename, file_url, file_type, file_size, classification, last_checked)
        VALUES(?,?,?,?,?,?,?,?)
        ON CONFLICT(repo, accession, filename) DO UPDATE SET
          file_url=excluded.file_url,
          file_type=excluded.file_type,
          file_size=excluded.file_size,
          classification=excluded.classification,
          last_checked=excluded.last_checked;
        """,
        (
            row.get("repo"),
            row.get("accession"),
            row.get("filename"),
            row.get("file_url"),
            row.get("file_type"),
            row.get("file_size"),
            row.get("classification"),
            row.get("last_checked"),
        ),
    )


def insert_dataset_files(connection: sqlite3.Connection, files: list[dict[str, Any]]) -> None:
    """Batch insert dataset file records."""
    for file_row in files:
        upsert_dataset_file(connection, file_row)


def get_inventory_stats(connection: sqlite3.Connection) -> dict[str, int]:
    """Return basic counts for the local inventory database."""
    stats: dict[str, int] = {}
    tables = [
        "datasets",
        "platforms",
        "platform_features",
        "feature_map",
        "dataset_files",
    ]
    for table in tables:
        try:
            stats[table] = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        except Exception:
            stats[table] = 0
    return stats
