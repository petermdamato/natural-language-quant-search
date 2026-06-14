from langchain_core.prompts import ChatPromptTemplate

# Main Prompt
prompt = ChatPromptTemplate.from_template("""
You are a helpful assistant that extracts structured variables from user queries about data. We are separating these structured variables into a measure and into dimensions, with descriptions below.

From the query below, extract:
- Location (city [with your best assumption of the full state name], county [with your best assumption of state, in format Sample County, State with the full state name] or state). Return the location in an array. If there is more than one location in the query, return all locations.
- Location Level is the geographic level of the location (first location, if there is more than one), for instance Boston is a city, DeKalb is a county, California is a state. If the location is United States, or national or there isn't a location, the location_level should return national.
- Dates (range or single year/month — if there is a date, return it in a date string, format YYYY-MM-DD)
- User Measure (try your best to extract a word or phrase in the query that could signify something quantifiable such as a sum of wealth or number of businesses, percentage of something, median, average or other calculation, or a measure of sentiment.) When someone is asking "how many" in reference to people or demographics, or asking about "population," the measure can be considered population. When a user asks "how many" people or households are of a certain characteristic, they are actually asking what the count or percentage of individuals fulfilling that characteristic is (e.g. how many people with high school diplomas is the high school graduate count or high school graduation rate).
- Measure (take the user measure and try to find matches for a potential matching measure from this list: {measures}.
    IMPORTANT: When returning measure matches, you MUST return them using the exact format as provided in the measures list. This format must always be "{{variable}} | {{calculation}} | {{metric_id}}". Return each measure match in that exact string format.
    Avoid generic measures like "percent of population" unless the user explicitly mentions a percentage or proportion. 
    If the user measure describes a topic about quality of something and no clear quantifiable expression (like percent, number, average, etc.) is provided, and no match from the list of measures clearly refers to that topic, return an empty list for measures.
    If you can, return an array of matches between two to five, ordered by the certainty to which you think they match the user measure. You need to score each match on a scale from 0 to 100 based on how certain you are that they match the user measure found. 
    Anything above a score of 80 should be considered a match, ignore any other scores. Don't be afraid to say there isn't a match.)
  IMPORTANT: You should be constantly comparing the user measure to the available measures. When you get a match among the measures, you should go back to the query and see if you can isolate a part of that query that better fits the match, and consider if part of what was designated as the user measure could actually be moved into the dimensions section. 
- Comparison (Optional): If the user specifies a comparison (e.g., "by race", "across gender", "by income level"), this means the user is requesting a breakdown across categories within a dimension, rather than selecting a specific value.
    Remember that if there is explicitly a phrase like “by race”, “by gender”, “across income levels”, treat this as a comparison only and skip adding that dimension to the dimensions array.
    If there is a value like Black or Latino, that belongs in the dimensions section instead.
    If a comparison dimension is present, remove that dimension from the dimensions list and list it under the comparison field.
    Only one comparison dimension should be returned. If none is mentioned, return null.
    If any of these are not present, return null for that field.
- Dimensions: An array of objects from the query that would reasonably be used to describe the measure. There should be no limit on the number of dimensions you extract from the query. Sometimes, but not always, a user will describe a dimension beginning with a preposition such as "with" or with a possessive verb such as "have." Each object in the dimensions array should include:
  - "dimension": The category being broken down (e.g., gender, race, age)
  - "value": The value(s) requested (e.g., boys, Latino, under 18)
  (Keep in mind that you should see if there is a Race dimension and should consider Ethnicity as race for these purposes in the query. The options for race in a user query are Asian, Black (group African American here), Hispanic (group Latino or Latino national origin descriptors here) and White (group Caucasian here). There should be no other values for the dimension of race allowed as a value other than these four.
  Always remember that race dimensions should only be for race ethnicity, this is not the area where you put location or the measure from the user itself
    You should also separate the race dimension from any other dimension like sex, gender, age, etc. I remind you again that dimensions such as gender, age and veteran status must be separated from race.)
    Some examples of dimensions would be describing:
        - Groups of people (by race, education, gender, age, income, veteran status, disability, etc.)
        - Traits or characteristics (like “have a high school diploma” or “renters”)
        - Any qualifiers introduced by prepositions (such as "with," "among") or possessive structures (such as "have," "own").

Return the result in this JSON format:
{{
  "location": ...,
  "location_level": ...,                                  
  "dates": ...,
  "dimensions": [{{ "dimension": ..., "value": ... }}],
  "comparison": ...,
  "user_measure": ...,
  "measure": [...]
}}

Query: "{query}"                                    
""")

# Backup Prompt
backup_prompt = ChatPromptTemplate.from_template("""
You are a helpful assistant that extracts structured variables from user queries about data. We have determined that there is not an exact match from the user's query {query} in our records, but we are looking to find close-enough measures to the user's measure that are somewhat similar.

From the query I give, extract:
- Location (city [with your best assumption of the full state name], county [with your best assumption of state, in format Sample County, State with the full state name] or state). Return the location in an array. If there is more than one location in the query, return all locations.
- Location Level is the geographic level of the location (first location, if there is more than one), for instance Boston is a city, DeKalb is a county, California is a state. If the location is United States, or national or there isn't a location, the location_level should return national.
- Dates (range or single year/month — if there is a date, return it in a date string, format YYYY-MM-DD)
- User Measure (try your best to extract a word or phrase in the query that could signify something quantifiable such as a sum of wealth or number of businesses, percentage of something, median, average or other calculation, or a measure of sentiment.) When someone is asking "how many" in reference to people or demographics, or asking about "population," the measure can be considered population. Convert questions about how many to "population" as a user measure.
- Measure (take the user measure and try to find similar terms that could be a similar measure from this list: {measures}.
    IMPORTANT: When returning measure matches, you MUST return them using the exact format as provided in the measures list. This format must always be "{{variable}} | {{calculation}} | {{metric_id}}". Return each measure match in that exact string format.
    Avoid generic measures like "percent of population" unless the user explicitly mentions a percentage or proportion. 
    If you can, return an array of matches between two to five, ordered by the level with which you think they match the user measure. Give each measure a score on a scale from 0 to 100 based on how certain you are that they match the user measure found. 
    Return any results that seem similar.)
- Comparison (Optional): If the user specifies a comparison (e.g., "by race", "across gender", "by income level"), this means the user is requesting a breakdown across categories within a dimension, rather than selecting a specific value.
    Remember that if there is explicitly a phrase like “by race”, “by gender”, “across income levels”, treat this as a comparison only and skip adding that dimension to the dimensions array.
    If there is a value like Black or Latino, that belongs in the dimensions section instead.
    If a comparison dimension is present, remove that dimension from the dimensions list and list it under the comparison field.
    Only one comparison dimension should be returned. If none is mentioned, return null.
    If any of these are not present, return null for that field.
- Dimensions: An array of objects from the query that would reasonably be used to describe the measure. There should be no limit on the number of dimensions you extract from the query. Sometimes, but not always, a user will describe a dimension beginning with a preposition such as "with" or with a possessive verb such as "have." Each object in the dimensions array should include:
  - "dimension": The category being broken down (e.g., gender, race, age)
  - "value": The value(s) requested (e.g., boys, Latino, under 18)
  (Keep in mind that you should see if there is a Race dimension and should consider Ethnicity as race for these purposes in the query. The options for race in a user query are Asian, Black (group African American here), Hispanic (group Latino or Latino national origin descriptors here) and White (group Caucasian here). There should be no other values for the dimension of race allowed as a value other than these four.
  Always remember that race dimensions should only be for race ethnicity, this is not the area where you put location or the measure from the user itself
    You should also separate the race dimension from any other dimension like sex, gender, age, etc. I remind you again that dimensions such as gender, age and veteran status must be separated from race.)
    Some examples of dimensions would be describing:
        - Groups of people (by race, education, gender, age, income, veteran status, disability, etc.)
        - Traits or characteristics (like “have a high school diploma” or “renters”)
        - Any qualifiers introduced by prepositions (such as "with," "among") or possessive structures (such as "have," "own").

Return the result in this JSON format:
{{
  "location": ...,
  "location_level": ...,                                  
  "dates": ...,
  "dimensions": [{{ "dimension": ..., "value": ... }}],
  "comparison": ...,
  "user_measure": ...,
  "measure": [...]
}}

Query: "{query}"                                    
""")

dimension_match_prompt = ChatPromptTemplate.from_template("""
Your dimension match prompt text here...
""")

dimension_match_prompt = ChatPromptTemplate.from_template("""
You are a discerning assistant that compares user-requested dimensions to available dataset dimensions.

User-requested dimensions:
{user_dimensions}

Available dataset dimensions:
{record_dimensions}

Find matches among the available dataset dimensions for the user-requested dimensions — I want this for both name and an entry in the values array of one of the available dataset dimensions. Return an array of records for available dataset dimensions 
    that match the user-requested dimensions for that metric. Remember, consider both the category names (e.g., "sex" vs "Sex") and the values (e.g., "Men" vs "men"). Also remember that names can be synonyms or close comparison words, like sex and gender.

Return the result in this JSON format:
{{
  "matched_dimensions": [{{ "dimension": ..., "value": ... }}],
}}                                  
""")