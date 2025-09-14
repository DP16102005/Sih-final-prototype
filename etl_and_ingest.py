import os
import sqlite3
import json
import logging
from pathlib import Path
import netCDF4 as nc
from tqdm import tqdm

# --- Configuration ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
# Use Path for robust, OS-agnostic paths
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "nc_files"
DB_NAME = BASE_DIR / "argo_poc.db"
TABLE_NAME = "argo_profiles"
RESET_DATABASE = True # Set to True to clear the database on each run

# --- Database Setup ---
def setup_database():
    """Creates/resets the SQLite database and table."""
    if RESET_DATABASE and DB_NAME.exists():
        DB_NAME.unlink() # Delete the old database file
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(f'''
    CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        platform_id TEXT NOT NULL,
        cycle_number INTEGER NOT NULL,
        lat REAL,
        lon REAL,
        juld REAL,
        pres TEXT,
        temp TEXT,
        psal TEXT
    )
    ''')
    cursor.execute(f'CREATE INDEX IF NOT EXISTS idx_location ON {TABLE_NAME} (lat, lon);')
    conn.commit()
    conn.close()
    if RESET_DATABASE:
        logging.info(f"Database '{DB_NAME}' and table '{TABLE_NAME}' have been reset.")
    else:
        logging.info(f"Database '{DB_NAME}' and table '{TABLE_NAME}' are ready.")

# --- ETL Process ---
def process_and_ingest(file_path: Path, conn: sqlite3.Connection):
    """
    Processes a single NetCDF file and ingests its profile into the database.
    This function is designed to be robust and handle potential data issues.
    """
    cursor = conn.cursor()
    
    try:
        with nc.Dataset(file_path, 'r') as ds:
            # --- Data Extraction ---
            # BUG FIX: Use netCDF4.chartostring to correctly handle character arrays.
            # This converts the NumPy array of characters into a proper Python string.
            platform_id_arr = nc.chartostring(ds.variables['platform_number'][:])
            platform_id = platform_id_arr[0].strip() if len(platform_id_arr) > 0 else "UNKNOWN"

            # Extract single values, checking for existence and taking the first element
            cycle_number = int(ds.variables['cycle_number'][0])
            lat = float(ds.variables['latitude'][0])
            lon = float(ds.variables['longitude'][0])
            juld = float(ds.variables['juld'][0])

            # Extract profile arrays, using .compressed() to remove masked/fill values
            pres = ds.variables['pres_adjusted'][0, :].compressed().tolist()
            temp = ds.variables['temp_adjusted'][0, :].compressed().tolist()
            psal = ds.variables['psal_adjusted'][0, :].compressed().tolist()

            # --- Data Validation ---
            if not all([pres, temp, psal]):
                logging.warning(f"Skipping {file_path.name}: Contains empty profile data.")
                return

            # --- Load to Database ---
            cursor.execute(f'''
            INSERT INTO {TABLE_NAME} (platform_id, cycle_number, lat, lon, juld, pres, temp, psal)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                platform_id, cycle_number, lat, lon, juld,
                json.dumps(pres), json.dumps(temp), json.dumps(psal)
            ))
            
    except Exception as e:
        logging.error(f"Failed to process {file_path}: {e}")

# --- Main Execution ---
if __name__ == "__main__":
    if not DATA_DIR.exists():
        logging.error(f"Data directory not found at '{DATA_DIR}'.")
        logging.info("Please run `python fetch_data.py` first to download the data.")
    else:
        nc_files = list(DATA_DIR.glob('*.nc'))
        if not nc_files:
            logging.warning(f"No .nc files found in '{DATA_DIR}'. Nothing to ingest.")
        else:
            setup_database()
            conn = sqlite3.connect(DB_NAME)
            
            logging.info(f"Starting ingestion of {len(nc_files)} files...")
            # Use tqdm for a user-friendly progress bar
            for file in tqdm(nc_files, desc="Ingesting Profiles"):
                process_and_ingest(file, conn)
            
            conn.commit()
            conn.close()
            logging.info("ETL process finished.")

