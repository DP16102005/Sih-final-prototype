import os
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from pathlib import Path
import logging

# --- Configuration ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# The URL of the directory containing the ARGO data
URL = "https://www.ncei.noaa.gov/data/oceans/argo/gadr/data/indian/2019/01/"

# The directory where the files will be saved
# This constructs a path to '.../project_root/data/nc_files/'
SAVE_DIR = Path(__file__).resolve().parent / "data" / "nc_files"

# Number of files to download for the PoC
FILE_LIMIT = 10

def get_nc_file_links(directory_url):
    """
    Scrapes the provided URL to find links to all .nc files.
    """
    logging.info(f"Scanning for .nc files at: {directory_url}")
    try:
        response = requests.get(directory_url)
        response.raise_for_status()  # Raise an exception for bad status codes
        
        soup = BeautifulSoup(response.text, 'html.parser')
        links = [urljoin(directory_url, a['href']) for a in soup.find_all('a', href=True) if a['href'].endswith('.nc')]
        
        logging.info(f"Found {len(links)} .nc files available for download.")
        return links
        
    except requests.exceptions.RequestException as e:
        logging.error(f"Could not connect to the URL: {e}")
        return []

def download_files(file_links, save_directory, limit):
    """
    Downloads a limited number of files from the provided links.
    """
    # Ensure the save directory exists
    save_directory.mkdir(parents=True, exist_ok=True)
    logging.info(f"Files will be saved to: {save_directory}")
    
    files_to_download = file_links[:limit]
    
    if not files_to_download:
        logging.warning("No files to download.")
        return

    logging.info(f"Starting download of {len(files_to_download)} files...")
    
    for i, file_url in enumerate(files_to_download):
        filename = file_url.split('/')[-1]
        save_path = save_directory / filename
        
        # Skip if the file already exists
        if save_path.exists():
            logging.info(f"[{i+1}/{limit}] Skipping '{filename}', already exists.")
            continue
        
        try:
            logging.info(f"[{i+1}/{limit}] Downloading '{filename}'...")
            file_response = requests.get(file_url, stream=True)
            file_response.raise_for_status()
            
            with open(save_path, 'wb') as f:
                for chunk in file_response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
        except requests.exceptions.RequestException as e:
            logging.error(f"Failed to download {filename}: {e}")

if __name__ == "__main__":
    nc_links = get_nc_file_links(URL)
    
    if nc_links:
        download_files(nc_links, SAVE_DIR, FILE_LIMIT)
        logging.info("Data fetching process complete.")
