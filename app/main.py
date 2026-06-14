import sys
import os
import pandas as pd
import json
from flask import Flask, request, jsonify

# Add parent directory to the import path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from semantic_search import extract_query_variables
from stream_and_process import stream_from_algolia

app = Flask(__name__)

# Stream in Algolia data
df_algolia = stream_from_algolia()

@app.route("/search", methods=["POST"])
def search():
    """
    Expects a JSON body with a 'query' key.
    Returns the parsed query variables and matches.
    """
    data = request.get_json()
    if not data or "query" not in data:
        return jsonify({"error": "No query provided in the request body"}), 400

    user_input = data["query"]
    
    try:
        output = extract_query_variables(user_input, df_algolia)
        return jsonify(output)

    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    # Exposed on port 5000 for backend service access
    app.run(debug=True, host="0.0.0.0", port=5000)
