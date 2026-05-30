from __future__ import annotations

import re
from datetime import datetime, timezone

from alsfinder.db import connect, init_db, insert_many, upsert_platform
from alsfinder.gpl import (
    extract_features_from_gpl_text,
    fetch_gpl_quick_text,
    gpl_quick_text_url,
    normalize_feature_value,
)


DB_PATH = "inventory.sqlite"
GPL_RE = re.compile(r"^GPL\d+$")


def parse_gpls(platforms_field: str | None) -> list[str]:
    if not platforms_field:
        return []
    values = [value.strip() for value in platforms_field.split(",")]
    return [value for value in values if GPL_RE.match(value)]


def main() -> None:
    connection = connect(DB_PATH)
    init_db(connection)

    dataset_rows = connection.execute(
        """
        SELECT repo, accession, platforms
        FROM datasets
        WHERE platforms IS NOT NULL AND TRIM(platforms) <> ''
        """
    ).fetchall()

    gpls = sorted({gpl for _, _, platforms in dataset_rows for gpl in parse_gpls(platforms)})
    print(f"Found {len(dataset_rows)} datasets with platforms; unique GPLs={len(gpls)}")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    gpl_features: dict[str, dict[str, set[str]]] = {}

    for gpl in gpls:
        print(f"Indexing {gpl} ...")
        text = fetch_gpl_quick_text(gpl)
        features = extract_features_from_gpl_text(text)

        upsert_platform(
            connection,
            {
                "platform_acc": gpl,
                "title": None,
                "organism": None,
                "url": gpl_quick_text_url(gpl),
                "last_indexed": now,
            },
        )

        platform_rows = []
        for feature_type, values in features.items():
            for value in values:
                normalized_value = normalize_feature_value(value)
                if not normalized_value:
                    continue
                platform_rows.append((gpl, normalized_value, feature_type))

        insert_many(
            connection,
            """
            INSERT OR IGNORE INTO platform_features(platform_acc, feature, feature_type)
            VALUES (?, ?, ?)
            """,
            platform_rows,
        )
        connection.commit()
        gpl_features[gpl] = features

    feature_rows = []
    for repo, accession, platforms in dataset_rows:
        feature_to_gpls: dict[tuple[str, str], set[str]] = {}
        for gpl in parse_gpls(platforms):
            features = gpl_features.get(gpl)
            if not features:
                continue
            for feature_type, values in features.items():
                for value in values:
                    normalized_value = normalize_feature_value(value)
                    if not normalized_value:
                        continue
                    feature_to_gpls.setdefault((normalized_value, feature_type), set()).add(gpl)

        for (feature, feature_type), gpl_set in feature_to_gpls.items():
            feature_rows.append((feature, feature_type, accession, repo, ",".join(sorted(gpl_set))))

    print(f"Writing feature_map rows: {len(feature_rows):,}")

    insert_many(
        connection,
        """
        INSERT OR REPLACE INTO feature_map(feature, feature_type, accession, repo, platforms)
        VALUES (?, ?, ?, ?, ?)
        """,
        feature_rows,
    )

    connection.commit()
    connection.close()
    print("Done.")


if __name__ == "__main__":
    main()
