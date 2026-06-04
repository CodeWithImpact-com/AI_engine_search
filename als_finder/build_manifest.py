"""Build dataset file manifest from GEO metadata."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from alsfinder.db import connect, init_db, upsert_dataset_file
from alsfinder.manifest import create_file_manifest_record, parse_geo_supplementary_files


DB_PATH = "inventory.sqlite"


def main() -> None:
    connection = connect(DB_PATH)
    init_db(connection)

    datasets = connection.execute(
        """
        SELECT repo, accession, raw_json
        FROM datasets
        WHERE repo LIKE 'GEO%' AND raw_json IS NOT NULL
        """
    ).fetchall()

    print(f"Processing {len(datasets)} GEO datasets...")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    for repo, accession, raw_json_str in datasets:
        try:
            if not raw_json_str:
                continue

            raw_json = json.loads(raw_json_str)

            files = parse_geo_supplementary_files(raw_json)

            if not files:
                continue

            for file_info in files:
                manifest_record = create_file_manifest_record(
                    repo=repo,
                    accession=accession,
                    filename=file_info["filename"],
                    file_url=file_info.get("file_url"),
                    file_size=file_info.get("file_size"),
                    last_checked=now,
                )
                upsert_dataset_file(connection, manifest_record)

            connection.commit()
            print(f"  {accession}: {len(files)} files indexed")

        except Exception as e:
            print(f"  Error processing {accession}: {e}")
            continue

    connection.close()
    print("Done.")


if __name__ == "__main__":
    main()
