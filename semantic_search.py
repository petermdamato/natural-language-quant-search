import os
import re
import json
import time
import pandas as pd
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import StrOutputParser
from shift_geos import shift_geos
from explore_data_prompts import prompt, backup_prompt, dimension_match_prompt
from algoliasearch.search.client import SearchClientSync
from collections import defaultdict

def clean_json_string(json_str):
    return re.sub(r"^```json\n|```$", "", json_str.strip())

def get_race_value(dimensions):
    for d in dimensions or []:
        if str(d.get("dimension", "")).strip().lower() == "race":
            return str(d.get("value", "")).strip().lower()
    return None

# Load .env
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Initialize to Algolia dimensions index
ALGOLIA_APP_ID = os.getenv("ALGOLIA_APP_ID")
ALGOLIA_API_KEY = os.getenv("ALGOLIA_API_KEY")
DIMENSIONS_INDEX_NAME = "explore_data_dimensions"

algolia_client = SearchClientSync(ALGOLIA_APP_ID, ALGOLIA_API_KEY)

# LLM Setup
llm = ChatOpenAI(model="gpt-3.5-turbo", openai_api_key=OPENAI_API_KEY)

def transform_hits(hits):
    # Group by category
    grouped = defaultdict(list)

    for hit in hits:
        category = getattr(hit, "category", "Unknown")  
        grouped[category].append({
            "id": getattr(hit, "metaDataId", None),
            "displayValue": getattr(hit, "displayValue", None),
            "objectId": getattr(hit, "object_id", None),
            "queryPhrase": getattr(hit, "queryPhrase", None)
        })
        
    grouped_dict = dict(grouped)

    grouped_dict = {k: v for k, v in grouped_dict.items() if k not in ['Date (Year)']}

    exclude_keys = ['Location', 'Date (Year)','Date (Month)','Date (Quarter)','Date (Week)']

    # Transform to list of dimension dictionaries
    dimension_list = [
        {
            'id': rows[0]['id'],
            'name': key,
            'values': [r['displayValue'] for r in rows],
        }
        for key, rows in grouped_dict.items()
        if key not in exclude_keys
    ]

    # Transform to list of dimension dictionaries
    location_types_list = [r['displayValue'] for r in grouped_dict.get('Location', [])]

    return dimension_list, location_types_list

def fetch_dimensions_for_record(record_id):
    try:
        params = {
            "query": "",
            "hitsPerPage": 1000,
            "filters": f"measureId:{record_id}"
        }

        # search_single_index takes the index name as the first arg
        results = algolia_client.search_single_index(
            DIMENSIONS_INDEX_NAME,
            {"params": "&".join(f"{k}={v}" for k, v in params.items())}
        )

        return transform_hits(results.hits)
    
    except Exception as e:
        print(f"Error fetching dimensions for measure {record_id}: {e}")
        return []
    
def location_checker(row, location_types_list, location, location_type_for_check, score):
    geo_levels = [
        "zcta" if x.lower() == "zip code"
        else "place" if x.lower() == "city"
        else x
        for x in location_types_list
    ]

    if isinstance(geo_levels, str):
        try:
            geo_levels = json.loads(geo_levels)
        except Exception:
            geo_levels = []

    if 'national' in location_types_list:
        matched_location = 'United States'
        matched_location_type = 'national'
    else:
        matched_location = ''
        matched_location_type = ''

    # We shift out of lower geography levels if we can't service them to the user for the matched metric
    if location_type_for_check in geo_levels:
        score += 3
        matched_location_type = location_type_for_check
        matched_location = location.replace(",", " city,") if location_type_for_check == 'place' else location
    else:
        location_type = shift_geos(location_type_for_check, 'up')
        if location_type == 'county':
            location_type = shift_geos(location_type, 'up')

        if location_type in geo_levels:
            score += 1
            parts = location.split(',')
            matched_location = parts[1].strip() if parts and len(parts) > 1 else 'United States'
            matched_location_type = location_type

    return matched_location, matched_location_type, score


def get_dimension_alignment_score(llm, user_dimensions, record_dimensions):
    chain = dimension_match_prompt | llm | StrOutputParser()

    try:
        result = chain.invoke({
            "user_dimensions": json.dumps(user_dimensions),
            "record_dimensions": json.dumps(record_dimensions)
        })
        return result
    except Exception as e:
        print(f"LLM scoring failed: {e}")
        return 0
   
def get_calculation(calc_str):
    if not calc_str:
        return None

    options = [x.strip() for x in str(calc_str).split(",") if x.strip()]
    for preferred in ["percentage", "median"]:
        for opt in options:
            if isinstance(opt, str) and preferred in opt.lower():
                return opt
    return options[0] if options else None

def score_record(row, user_dimensions, has_race, llm):
    score = 0
    calculation = row.get("calculation", [])
    if calculation.lower() in ['median', 'average', 'count']:
        score += 2
    if calculation.lower() in ['percentage']:
        score += 1

    # Get and parse secondary_dimensions
    source_id = row.get("source_id")
    metric_id = row.get("metric_id")

    if source_id and metric_id:
        secondary_dims, location_types_list = fetch_dimensions_for_record(f"{source_id}/{metric_id}")
    else:
        secondary_dims = []
        location_types_list = []

    if isinstance(secondary_dims, str):
        try:
            secondary_dims = json.loads(secondary_dims)
        except Exception:
            secondary_dims = []

    # Use LLM to score dimension alignment
    llm_score_raw = get_dimension_alignment_score(llm, user_dimensions, secondary_dims)

    try:
        llm_score = json.loads(llm_score_raw)
        matches_in_dimensions = llm_score.get("matched_dimensions", [])
    except Exception:
        matches_in_dimensions = []

    # Score for race
    if has_race and bool(row.get("is_race_disaggregated", False)):
        score += 3

    score += len(matches_in_dimensions)

    return score, matches_in_dimensions, location_types_list

def extract_query_variables(query, df):
    start_time = time.time()
    df["metric_calculation_string"] = df.apply(
        lambda row: f"{row['displayValue']} | {row['calculation']} | {row['metric_id']}", axis=1
    )
    measure_list = df["metric_calculation_string"].tolist()

    print(f"\nExtracting for query: \"{query}\"")
    chain = prompt | llm
    response = chain.invoke({"query": query, "measures": ", ".join(measure_list)})

    try:
        cleaned = clean_json_string(response.content)
        response_dict = json.loads(cleaned)
        print("Main prompt parsed successfully")
    except Exception as e:
        print("Failed to parse main prompt response")
        print("Raw content:", response.content)
        return {"error": "Parsing failed", "raw_response": response.content}

    top_matches = response_dict.get("measure", [])
    user_measure = response_dict.get("user_measure", "")
    dimensions = response_dict.get("dimensions", [])
    location = response_dict.get("location", None)
    location_type = response_dict.get("location_level", None)
    compare_by = response_dict.get("comparison", None)
    dates = response_dict.get("dates", None)

    from_date = None
    to_date = None

    if dates:
        if " to " in dates:
            from_date, to_date = dates.split(" to ", 1)
        else:
            from_date = dates
            to_date = dates

    exact_match = bool(top_matches)
    
    if not exact_match:
        exact_match = False
        print("No measure matches found. Using backup prompt...")
        fallback_chain = backup_prompt | llm
        fallback_response = fallback_chain.invoke({"query": query, "measures": ", ".join(measure_list)})
        try:
            cleaned = clean_json_string(fallback_response.content)
            response_dict = json.loads(cleaned)
            print("Fallback prompt parsed successfully")
        except Exception as e:
            print("Fallback prompt parsing failed")
            return {"error": "Fallback parsing failed", "raw_response": fallback_response.content}

        top_matches = response_dict.get("measure", [])
        user_measure = response_dict.get("user_measure", "")
        dimensions = response_dict.get("dimensions", [])
        location = response_dict.get("location", None)
        location_type = response_dict.get("location_level", None)

    # Weed out ones where "value" is None
    cleaned_dimensions = []
    discarded_dimensions = []

    for d in dimensions:
        if "value" in d and d["value"] is None:
            discarded_dimensions.append(d)
        else:
            cleaned_dimensions.append(d)

    # Print discarded dimensions
    if discarded_dimensions:
        print("\n⚠️ Discarded dimensions with null 'value':")
        for d in discarded_dimensions:
            print(d)    

    race_value = get_race_value(dimensions)
    has_race = race_value is not None

    location_type_for_check = None
    if isinstance(location, list) and len(location) > 0:
        location_lower = location[0].lower()
        if "county" in location_lower:
            location_type_for_check = "county"
        elif "," in location_lower:
            location_type_for_check = "place"
        elif 'united states' not in location_lower and 'national' not in location_lower:
            location_type_for_check = 'state'
        else:
            location_type_for_check = "national"
    else:
        location_type_for_check = "national"

    enriched_matches = []

    for match in top_matches:
        # Ensure match is a string before splitting
        if not isinstance(match, str):
            print(f"Skipping non-string match: {match}")
            continue

        parts = match.split(' | ')
        if len(parts) < 3:
            print(f"Unexpected measure format: {match}")
            continue

        match_metric_id = parts[2]
        matching_rows = df[df["metric_id"] == match_metric_id]

        if matching_rows.empty:
            print(f"No entries found in CSV for: \"{match}\"")
            continue

        for _, row in matching_rows.iterrows():
            calc_choice = get_calculation(row.get("calculation", ""))
            score, matched_dimensions, location_types_list = score_record(row, cleaned_dimensions, has_race, llm)
            if len(location) > 0:
                location_for_check = location[0]
            else:
                location_for_check = "United States"

            matched_location, matched_location_type, final_score = location_checker(row, location_types_list, location_for_check, location_type_for_check, score)

            # Check for a race dimension that isn't Black or African American, if this exists, we do compare by race
            race_value = None
            
            for d in dimensions:
                if d.get("dimension").lower() == "race":
                    race_value = d.get("value").lower()
                    break
            print(race_value)
            if race_value != 'black' and race_value != 'african-american' and race_value != 'african american':
                compare_by = 'race/ethnicity'

            enriched_matches.append({
                "metric_id": row["metric_id"],
                "calculation": calc_choice,
                "source_id": row["source_id"],
                "is_race_disaggregated": row["is_race_disaggregated"],
                'matched_location': matched_location,
                'matched_location_type': matched_location_type,
                "score": final_score,
                "matched_dimensions": matched_dimensions,
                "compare_by": compare_by,
                # Can add a check on the dates at one point
                "from_date": from_date,
                "to_date": to_date,
            })

    enriched_matches = sorted(enriched_matches, key=lambda x: x["score"], reverse=True)

    # Remove measure list before returning object
    del response_dict['measure']
    # Matches from the query, use the highest scoring
    response_dict["measure_matches"] = enriched_matches
    # Lets you know if the first prompt matched or if it had to go to the second prompt
    response_dict["exact_match"] = exact_match
    # "We think you are looking for..."
    response_dict["user_measure"] = user_measure
    # Exact user query
    response_dict["user_query"] = query

    print("\nFinal enriched matches:")
    for em in enriched_matches:
        print(f"- {em['metric_id']} ({em['calculation']}) [score: {em['score']}]")

    end_time = time.time()  
    execution_time = end_time - start_time  # Calculate elapsed time
    print(f"\nQuery execution time: {execution_time:.4f} seconds")

    return response_dict
