from __future__ import annotations

from alsfinder.db import connect, init_db, upsert_dataset, upsert_sample
from alsfinder.geo import geo_series_search


DB_PATH = "inventory.sqlite"


def main() -> None:
    connection = connect(DB_PATH)
    init_db(connection)
    connection.execute("DELETE FROM feature_map")
    connection.execute("DELETE FROM platform_features")
    connection.execute("DELETE FROM platforms")
    connection.execute("DELETE FROM samples")
    connection.execute("DELETE FROM datasets")

    query = '("amyotrophic lateral sclerosis" OR ALS)'
    response = geo_series_search(query=query, retmax=200)

    for row in response["results"]:
        upsert_dataset(connection, row)
        for sample in row.get("samples", []):
            upsert_sample(connection, sample)

    connection.commit()
    connection.close()

    print(
        f"Done. Stored {len(response['results'])} GEO/GSE records and "
        f"{sum(len(row.get('samples', [])) for row in response['results'])} GSM samples. "
        f"Total matches reported: {response['count']}"
    )


if __name__ == "__main__":
    main()
