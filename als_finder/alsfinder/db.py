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

CREATE TABLE IF NOT EXISTS samples (
  sample_accession TEXT PRIMARY KEY,
  series_accession TEXT NOT NULL,
  title TEXT,
  source_name TEXT,
  organism TEXT,
  characteristics TEXT,
  molecule TEXT,
  description TEXT,
  platform_acc TEXT,
  library_strategy TEXT,
  library_source TEXT,
  biosample_url TEXT,
  sra_url TEXT,
  supplementary_file TEXT,
  raw_json TEXT
);

CREATE INDEX IF NOT EXISTS idx_feature_map_feature ON feature_map(feature);
CREATE INDEX IF NOT EXISTS idx_feature_map_accession ON feature_map(accession);
CREATE INDEX IF NOT EXISTS idx_samples_series_accession ON samples(series_accession);
CREATE INDEX IF NOT EXISTS idx_samples_platform_acc ON samples(platform_acc);
"""


def connect(db_path: str | Path) -> sqlite3.Connection:
    connection = sqlite3.connect(str(db_path))
    connection.execute("PRAGMA foreign_keys = ON;")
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


def upsert_sample(connection: sqlite3.Connection, row: dict[str, Any]) -> None:
    columns = [
        "sample_accession",
        "series_accession",
        "title",
        "source_name",
        "organism",
        "characteristics",
        "molecule",
        "description",
        "platform_acc",
        "library_strategy",
        "library_source",
        "biosample_url",
        "sra_url",
        "supplementary_file",
        "raw_json",
    ]
    values = [row.get(column) for column in columns]
    placeholders = ",".join(["?"] * len(columns))
    updates = ",".join([f"{column}=excluded.{column}" for column in columns[1:]])

    sql = f"""
    INSERT INTO samples ({','.join(columns)})
    VALUES ({placeholders})
    ON CONFLICT(sample_accession) DO UPDATE SET {updates};
    """
    connection.execute(sql, values)


def insert_many(connection: sqlite3.Connection, sql: str, rows: list[tuple]) -> None:
    if rows:
        connection.executemany(sql, rows)
