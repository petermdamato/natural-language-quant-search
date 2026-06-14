# Explore Data Search API

This repository provides a Flask-based backend service that uses natural language processing to extract structured variables (like measures, locations, dates, and demographic dimensions) from user queries and aligns them with datasets indexed in Algolia.

## Features

- **Natural Language Parsing**: Uses LangChain and OpenAI (`gpt-3.5-turbo`) to interpret complex user queries about demographic data and statistics (e.g., "homeownership rate for Black residents of Boston").
- **Structured Data Extraction**: Automatically extracts the target `measure`, `location`, `location_level`, `dates`, demographic `dimensions` (e.g., race, gender, age), and `comparison` metrics from plain English.
- **Algolia Integration**: Streams data and available dimensions from Algolia and dynamically scores dataset records to find the best match for the user's intent.
- **Geographic Shifting**: Intelligently handles geographic granularity (shifting between national, state, county, place, tract, and zip code levels) based on what the underlying dataset supports.
- **Simple JSON API**: Exposes a single POST endpoint (`/search`) for easy integration into front-end applications or other backend services.

## Prerequisites

Before running the application, make sure you have the required API keys. You will need to create a `.env` file in the root of the project with the following environment variables:

```env
OPENAI_API_KEY=your_openai_api_key_here
ALGOLIA_APP_ID=your_algolia_app_id_here
ALGOLIA_API_KEY=your_algolia_api_key_here
```

## Installation

1. Create and activate a Python virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows use: venv\Scripts\activate
   ```

2. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Running the Server

Start the Flask application by running:

```bash
python app_files/app.py
```

The service will start running locally at `http://0.0.0.0:5000`.

## Usage

You can hit the `/search` endpoint by sending a `POST` request with a JSON payload containing a `query` string.

### Example Request using `curl`

```bash
curl -X POST http://127.0.0.1:5000/search \
     -H "Content-Type: application/json" \
     -d '{"query": "homeownership rate for Black residents of Boston"}'
```

### Example Response

The API will return a structured JSON response breaking down the parsed query and the best-matching metrics found in your Algolia index:

```json
{
  "location": ["Boston"],
  "location_level": "place",
  "dates": null,
  "dimensions": [
    {
      "dimension": "race",
      "value": "Black"
    }
  ],
  "comparison": null,
  "user_measure": "homeownership rate",
  "measure_matches": [
    {
      "metric_id": "example_metric_id",
      "calculation": "percentage",
      "source_id": "example_source",
      "is_race_disaggregated": true,
      "matched_location": "Boston city, Massachusetts",
      "matched_location_type": "place",
      "score": 5,
      "matched_dimensions": [],
      "compare_by": null,
      "from_date": null,
      "to_date": null
    }
  ],
  "exact_match": true,
  "user_query": "homeownership rate for Black residents of Boston"
}
```
