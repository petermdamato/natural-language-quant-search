# algolia_fetch.py
import pandas as pd
import os
from algoliasearch.search.client import SearchClientSync
from dotenv import load_dotenv

load_dotenv()

def stream_from_algolia(index_name="explore_data_measures", hits_per_page=200):
    """
    Fetch all records from an Algolia index and return as a Pandas DataFrame.
    Args: index_name, hits_per_page (int)

    Currently returns a pd.DataFrame: DataFrame containing all records with columns displayValue, metric_id, calculation.
    """
    ALGOLIA_APP_ID = os.getenv("ALGOLIA_APP_ID")
    ALGOLIA_API_KEY = os.getenv("ALGOLIA_API_KEY")

    if not ALGOLIA_APP_ID or not ALGOLIA_API_KEY:
        raise ValueError("Algolia credentials not set in environment variables.")

    client = SearchClientSync(ALGOLIA_APP_ID, ALGOLIA_API_KEY)

    all_records = []
    page = 0

    while True:
        results = client.search_single_index(
            index_name,
            {
                "params": f"query=&page={page}&hitsPerPage={hits_per_page}"
            }
        )

        hits = results.hits
        if not hits:
            break

        for hit in hits:
            all_records.append({
                "displayValue": hit.displayValue,
                "metric_id": hit.metricId,
                "calculation": hit.calculation,
                "source_id": hit.sources[0].get("id", ""),
                "is_race_disaggregated": hit.isRaceDisaggregated
            })

        page += 1

    df = pd.DataFrame(all_records)
    df.fillna("", inplace=True)
    return df
