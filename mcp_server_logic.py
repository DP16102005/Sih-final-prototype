import os
import sqlite3
import json
import logging
from typing import List, Dict, Any
from datetime import datetime, timedelta, timezone
import google.generativeai as genai
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

# --- Configuration ---
load_dotenv()
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
DB_NAME = "argo_poc.db"
TABLE_NAME = "argo_profiles"
FAISS_INDEX_PATH = "vector_store.faiss"
EMBEDDING_MODEL = 'all-MiniLM-L6-v2'
JULD_REFERENCE_DATE = datetime(1950, 1, 1, tzinfo=timezone.utc)

# --- API & Model Setup ---
try:
    genai.configure(api_key=os.environ["GOOGLE_API_KEY"])
    classifier_model = genai.GenerativeModel('gemini-1.5-flash')
    summary_model = genai.GenerativeModel('gemini-1.5-flash')
    logging.info("Google Gemini API configured successfully.")
    
    embedding_model = SentenceTransformer(EMBEDDING_MODEL)
    logging.info(f"Embedding model '{EMBEDDING_MODEL}' loaded successfully.")

    if os.path.exists(FAISS_INDEX_PATH):
        faiss_index = faiss.read_index(FAISS_INDEX_PATH)
        logging.info(f"FAISS index loaded successfully from '{FAISS_INDEX_PATH}' with {faiss_index.ntotal} vectors.")
    else:
        faiss_index = None
        logging.warning(f"FAISS index not found at '{FAISS_INDEX_PATH}'. Semantic search will be disabled. Run `build_vector_store.py` to create it.")

except Exception as e:
    logging.error(f"Error during initialization: {e}")
    classifier_model, summary_model, embedding_model, faiss_index = None, None, None, None

# --- Core Logic ---

def classify_intent(query: str) -> str:
    """Uses Gemini to classify the user's intent as 'structured' or 'semantic'."""
    if not classifier_model:
        return "structured"

    prompt = f"""
    Classify the user's query about ARGO ocean data into one of two categories: 'structured' or 'semantic'.

    - 'structured': For queries asking for specific, factual data like locations, dates, or float IDs.
      Examples: "show floats in the Arabian Sea", "find data from January 2019", "what did float 1901049 find?"

    - 'semantic': For queries asking about concepts, characteristics, or patterns.
      Examples: "find profiles with a sharp temperature drop", "show me floats in unusually salty water", "are there any profiles with a strong thermocline?"

    User's Query: "{query}"
    Classification:
    """
    try:
        response = classifier_model.generate_content(prompt)
        intent = response.text.strip().lower()
        logging.info(f"Classified intent as: '{intent}'")
        return "semantic" if "semantic" in intent and faiss_index is not None else "structured"
    except Exception as e:
        logging.error(f"Intent classification failed: {e}. Defaulting to 'structured'.")
        return "structured"

# --- Structured Search Functions ---
def convert_date_to_juld(dt_obj: datetime) -> float:
    return (dt_obj - JULD_REFERENCE_DATE).total_seconds() / (24 * 3600)

def extract_structured_params(query: str) -> Dict[str, Any]:
    """Uses Gemini to extract parameters for a structured search."""
    today = datetime.now(timezone.utc)
    prompt = f"""
    You are an expert system that extracts structured data from a user's query about ARGO ocean floats.
    Return a SINGLE, FLAT JSON object with keys for geographic regions or relative date ranges.
    Today's date is: {today.strftime('%Y-%m-%d')}.
    Recognized Regions:
    - Bay of Bengal: "lat_range": [5, 22], "lon_range": [80, 100]
    - Arabian Sea: "lat_range": [5, 25], "lon_range": [55, 75]
    Recognized Dates:
    - "last 7 days": "relative_days": 7
    - "last 30 days": "relative_days": 30
    User's Question: "{query}"
    JSON Output:
    """
    try:
        response = classifier_model.generate_content(prompt)
        cleaned_response = response.text.strip().replace("```json", "").replace("```", "").strip()
        params = json.loads(cleaned_response)
        logging.info(f"Extracted Structured Parameters: {params}")
        return params
    except Exception as e:
        logging.error(f"Parameter extraction failed: {e}")
        return {}

def process_and_validate_structured_params(params: Dict[str, Any]) -> Dict[str, Any]:
    """Processes and validates extracted structured parameters."""
    validated_params = {}
    # Recursive search for keys in case the AI returns a nested structure
    def find_keys(d):
        if isinstance(d, dict):
            for key, value in d.items():
                if key in ["lat_range", "lon_range"] and isinstance(value, list) and len(value) == 2:
                    validated_params[key] = sorted(value)
                elif key == "relative_days" and isinstance(value, int):
                    validated_params[key] = value
                else:
                    find_keys(value)
    find_keys(params)
    
    if "relative_days" in validated_params:
        today = datetime.now(timezone.utc)
        start_date = today - timedelta(days=validated_params.pop("relative_days"))
        validated_params["juld_range"] = [convert_date_to_juld(start_date), convert_date_to_juld(today)]
    
    logging.info(f"Processed and Validated Parameters: {validated_params}")
    return validated_params

# --- Database Execution ---
def execute_sql_query(params: Dict[str, Any] = None, ids: List[int] = None) -> List[Dict[str, Any]]:
    """Executes SQL either by parameters (structured) or by a list of IDs (semantic)."""
    base_query = f"SELECT * FROM {TABLE_NAME}"
    conditions = []
    sql_params = []
    
    if ids is not None:
        if not ids: return [] # Return empty if no IDs are provided
        placeholders = ','.join('?' for _ in ids)
        base_query += f" WHERE id IN ({placeholders})"
        sql_params = ids
    elif params:
        if "lat_range" in params:
            conditions.append("lat BETWEEN ? AND ?"); sql_params.extend(params["lat_range"])
        if "lon_range" in params:
            conditions.append("lon BETWEEN ? AND ?"); sql_params.extend(params["lon_range"])
        if "juld_range" in params:
            conditions.append("juld BETWEEN ? AND ?"); sql_params.extend(params["juld_range"])
        if conditions:
            base_query += " WHERE " + " AND ".join(conditions)

    logging.info(f"Executing SQL: {base_query} with params: {sql_params}")
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    try:
        cursor.execute(base_query, sql_params)
        results = [dict(row) for row in cursor.fetchall()]
        for row in results:
            for key in ['pres', 'temp', 'psal']:
                if key in row and isinstance(row[key], str):
                    row[key] = json.loads(row[key])
        logging.info(f"Query returned {len(results)} results.")
        return results
    except sqlite3.Error as e:
        logging.error(f"Database error: {e}")
        return []
    finally:
        conn.close()

# --- Semantic Search ---
def execute_semantic_search(query: str, top_k: int = 5) -> List[Dict[str, Any]]:
    """Performs a semantic search using FAISS."""
    if not faiss_index or not embedding_model:
        raise ConnectionError("Semantic search components are not available.")
    
    logging.info(f"Performing semantic search for query: '{query}'")
    query_embedding = embedding_model.encode([query])
    
    distances, ids = faiss_index.search(query_embedding, top_k)
    retrieved_db_ids = [int(id) for id in ids[0] if id != -1]
    
    if not retrieved_db_ids:
        logging.info("Semantic search returned no matching profiles.")
        return []
        
    logging.info(f"Semantic search found top IDs: {retrieved_db_ids}")
    return execute_sql_query(ids=retrieved_db_ids)

# --- Summary and Main Pipeline ---
def generate_final_summary(query: str, data: List[Dict[str, Any]], params: Dict[str, Any]) -> str:
    """Generates a final summary of the data using Gemini."""
    if not summary_model:
        return "Summary generation service is not available."
    if not data:
        if params:
            return f"I found 0 profiles matching your query for the specified criteria."
        return "I couldn't find any data matching your query."

    sample_data = data[:3]
    num_profiles = len(data)
    num_unique_floats = len(set(p['platform_id'] for p in data))

    # ENHANCED PROMPT to be more robust and directive
    prompt = f"""
    As an expert oceanographer from INCOIS, analyze the provided ARGO float data and generate a summary that DIRECTLY and PRECISELY ANSWERS the user's specific question.

    User's original question: "{query}"

    CONTEXT:
    - Total profiles found: {num_profiles}
    - Total unique floats found: {num_unique_floats}
    - Here is a JSON sample of the first {len(sample_data)} profiles:
      {json.dumps(sample_data, indent=2, default=str)}

    INSTRUCTIONS:
    1.  **ALWAYS** start your response by stating the "Total number of profiles found...".
    2.  **DIRECTLY** answer the user's question using the provided JSON sample.
    3.  **BE SPECIFIC:**
        - If the user asks for "coordinates", "location", "latitude", or "longitude", you MUST list the 'lat' and 'lon' for each profile in the sample.
        - If the user asks for "salinity" or "psal", you MUST analyze the 'psal' array for each profile in the sample and describe the range (min/max) or surface value.
        - If the user asks for "depth" or "pressure", you MUST analyze the 'pres' array for each profile in the sample and describe the range.
        - If the user makes a generic request like "show me argos", provide a general summary and mention the number of unique floats vs. profiles.
    4.  Keep the language accessible to a non-expert. Do not make up information not present in the sample.
    """
    try:
        response = summary_model.generate_content(prompt)
        logging.info("Generated final summary.")
        
        # Check for empty or invalid response from the API
        if hasattr(response, 'text') and response.text and response.text.strip():
            return response.text.strip()
        else:
            logging.warning("Gemini returned an empty or invalid summary. Falling back to a default message.")
            return f"A total of {num_profiles} profiles were found, but I encountered an issue generating a specific summary for your query. You can view the raw data in the dashboard below."
            
    except Exception as e:
        logging.error(f"Summary generation failed: {e}")
        return "An error occurred while generating the summary. Please check the server logs for details."

def process_query(query: str) -> Dict[str, Any]:
    """Main RAG pipeline with hybrid search logic."""
    if not all([classifier_model, summary_model, embedding_model]):
        return {"summary": "An error occurred during initialization. Please check server logs.", "data": [], "filters": {}}

    intent = classify_intent(query)
    retrieved_data = []
    validated_params = {}

    if intent == "structured":
        logging.info("Handling as a structured query.")
        raw_params = extract_structured_params(query)
        validated_params = process_and_validate_structured_params(raw_params)
        retrieved_data = execute_sql_query(params=validated_params)
    elif intent == "semantic":
        logging.info("Handling as a semantic query.")
        retrieved_data = execute_semantic_search(query)

    summary = generate_final_summary(query, retrieved_data, validated_params)
    
    return {
        "summary": summary,
        "data": retrieved_data,
        "filters": validated_params
    }

