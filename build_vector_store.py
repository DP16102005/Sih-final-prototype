import os
import sqlite3
import json
import logging
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

# --- Configuration ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
DB_NAME = "argo_poc.db"
TABLE_NAME = "argo_profiles"
FAISS_INDEX_PATH = "vector_store.faiss"
ID_MAPPING_PATH = "id_mapping.json"
# Using a powerful but relatively small model that runs locally
EMBEDDING_MODEL = 'all-MiniLM-L6-v2'

def create_profile_summary(profile: dict) -> str:
    """Creates a concise, descriptive summary of a single ARGO profile."""
    
    temp_data = json.loads(profile['temp'])
    psal_data = json.loads(profile['psal'])
    pres_data = json.loads(profile['pres'])

    surface_temp = temp_data[0] if temp_data else 'N/A'
    deep_temp = temp_data[-1] if temp_data else 'N/A'
    
    surface_psal = psal_data[0] if psal_data else 'N/A'
    max_depth = pres_data[-1] if pres_data else 'N/A'

    summary = (
        f"ARGO float profile from platform {profile['platform_id']}, cycle {profile['cycle_number']}. "
        f"Located at latitude {profile['lat']:.2f} and longitude {profile['lon']:.2f}. "
        f"The profile measures down to a maximum depth of {max_depth:.2f} decibars. "
        f"Surface temperature is {surface_temp:.2f}°C, dropping to {deep_temp:.2f}°C at the deepest point. "
        f"Surface salinity is approximately {surface_psal:.2f} PSU."
    )
    return summary

def build_vector_store():
    """
    Reads all profiles from the SQLite DB, generates summaries and embeddings,
    and builds a FAISS index for semantic search.
    """
    if not os.path.exists(DB_NAME):
        logging.error(f"Database '{DB_NAME}' not found. Please run `etl_and_ingest.py` first.")
        return

    logging.info("Connecting to the database to fetch profiles...")
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute(f"SELECT * FROM {TABLE_NAME}")
    profiles = [dict(row) for row in cursor.fetchall()]
    conn.close()

    if not profiles:
        logging.warning("No profiles found in the database. Vector store will be empty.")
        return
    
    logging.info(f"Found {len(profiles)} profiles. Generating summaries...")
    summaries = [create_profile_summary(p) for p in profiles]
    
    logging.info(f"Loading embedding model '{EMBEDDING_MODEL}'...")
    model = SentenceTransformer(EMBEDDING_MODEL)
    
    logging.info("Creating vector embeddings for all profiles. This may take a moment...")
    embeddings = model.encode(summaries, show_progress_bar=True)
    
    embedding_dim = embeddings.shape[1]
    logging.info(f"Embeddings created with dimension: {embedding_dim}")
    
    logging.info("Building FAISS index...")
    index = faiss.IndexFlatL2(embedding_dim)  # Using a simple L2 distance index
    index = faiss.IndexIDMap(index) # Mapping FAISS index to our database IDs
    
    # We use the primary key 'id' from the database as the identifier in the FAISS index
    db_ids = np.array([p['id'] for p in profiles])
    index.add_with_ids(embeddings, db_ids)
    
    logging.info(f"FAISS index built successfully with {index.ntotal} vectors.")
    
    # Save the index and the id-to-summary mapping
    faiss.write_index(index, FAISS_INDEX_PATH)
    logging.info(f"FAISS index saved to '{FAISS_INDEX_PATH}'")

    # The mapping is now handled by the IndexIDMap, so we don't need a separate file.
    # However, you could save summaries for debugging if needed.
    
    logging.info("Vector store build process complete.")

if __name__ == "__main__":
    build_vector_store()
