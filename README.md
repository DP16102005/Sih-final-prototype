FloatChat AI - Conversational ARGO Data Explorer (PoC)
FloatChat AI is a Proof of Concept (PoC) for an AI-powered conversational system designed to democratize access to Indian ARGO float data. It transforms complex, scientific NetCDF ocean data into an intuitive, interactive dashboard where users can ask questions in natural language and receive summaries and visualizations in response.

This project is built to address the challenges of accessing and interpreting oceanographic data by leveraging a Retrieval-Augmented Generation (RAG) pipeline with Google's Gemini API, a robust backend, and an interactive frontend.

✨ Features
Conversational Queries: Ask questions like "Show me temperature profiles in the Arabian Sea" instead of writing complex code.

AI-Powered RAG Pipeline: Uses an LLM to understand user intent, extract query parameters, and generate human-readable summaries from the retrieved data.

Secure by Design: The backend is architected to be safe from SQL injection vulnerabilities by using the LLM for parameter extraction, not direct SQL generation.

Interactive Dashboard:

2D Map: See the geographical locations of ARGO floats using Folium.

Data Plots: Visualize temperature and salinity profiles against depth with Plotly.

3D Globe: View float trajectories on an interactive 3D globe powered by CesiumJS.

Automated Data Pipeline: Scripts included to automatically fetch the latest data and ingest it into a local database.

🏗️ Project Structure
The project is organized into a modular structure to separate concerns, making it easy to manage and extend.

floatchat_poc/
│
├── data/
│   └── nc_files/               # Stores raw .nc ARGO float data files.
│
├── templates/
│   └── cesium_template.html    # HTML template for the CesiumJS 3D globe.
│
├── .env                        # Securely stores API keys and environment variables.
│
├── api_server.py               # FastAPI backend server.
│
├── app.py                      # Streamlit frontend web application.
│
├── etl_and_ingest.py           # ETL script to process .nc files into the SQLite DB.
│
├── fetch_data.py               # Script to download ARGO data from the NOAA server.
│
├── mcp_server_logic.py         # The core RAG pipeline and business logic.
│
├── requirements.txt            # Python project dependencies.
│
└── argo_poc.db                 # (Generated) The SQLite database.

🚀 Getting Started: Setup and Installation
Follow these steps to set up and run the application on your local machine.

1. Prerequisites
Python 3.8+

An internet connection to download data and access the Gemini API.

2. Clone the Repository & Setup Environment
First, clone this repository (or set up the project folder) and navigate into it. It is highly recommended to use a virtual environment.

# Navigate to your project directory
cd floatchat_poc

# Create a virtual environment
python -m venv .venv

# Activate the virtual environment
# On Windows:
.venv\Scripts\activate
# On macOS/Linux:
source .venv/bin/activate

3. Install Dependencies
Install all the necessary Python libraries using the requirements.txt file.

pip install -r requirements.txt

4. Configure Environment Variables
You need API keys for Google Gemini and CesiumJS.

Create the .env file: Copy the contents of the provided .env file or create a new one in the root of the project.

Get API Keys:

Google Gemini API Key: Get your key from Google AI Studio.

Cesium Ion Token: Get a "Default" access token from Cesium Ion.

Add Keys to .env file:

GOOGLE_API_KEY="YOUR_GOOGLE_GEMINI_API_KEY"
CESIUM_ION_TOKEN="YOUR_CESIUM_ION_ACCESS_TOKEN"

▶️ Running the Application
The application consists of two main parts that need to be run in parallel: the backend API and the frontend Streamlit app.

Step 1: Fetch the Data
Run the fetch_data.py script to download the sample ARGO .nc files from the NOAA server into the data/nc_files/ directory.

python fetch_data.py

Step 2: Run the ETL and Ingestion Process
Execute the etl_and_ingest.py script. This will process the downloaded .nc files and create the argo_poc.db SQLite database with the structured data. This only needs to be done once after fetching new data.

python etl_and_ingest.py

Step 3: Start the Backend API Server
In your terminal, start the FastAPI server. It will handle the AI logic and database queries.

uvicorn api_server:app --reload

Keep this terminal window open. You should see a message indicating the server is running on http://127.0.0.1:8000.

Step 4: Start the Frontend Streamlit App
Open a new terminal window, activate the virtual environment again, and run the Streamlit app.

streamlit run app.py

Your web browser should automatically open with the FloatChat AI dashboard, ready for you to start asking questions!

🛠️ How to Use
Ask a question: Type a question in the chat input at the bottom of the page (e.g., "show floats near the bay of bengal").

View Results: The AI will respond with a summary, and the dashboard below will update with maps and charts based on the data retrieved for your query.

Interact with Visuals: Zoom in on the map, pan around the 3D globe, and hover over data points on the charts for more details.

💻 Technology Stack
Backend: FastAPI, Python

Frontend: Streamlit

Database: SQLite

AI & NLP: Google Gemini API (via google-generativeai)

Data Processing: netCDF4, pandas

Visualizations: Plotly, Folium, CesiumJS