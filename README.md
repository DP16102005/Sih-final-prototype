 Proof of Concept (PoC) for an AI-powered conversational system designed to democratize access to Indian ARGO float data. It transforms complex, scientific NetCDF ocean data into an intuitive, interactive dashboard where users can ask questions in natural language and receive summaries and visualizations in response.

✨ Features
Conversational Queries: Ask questions like "Show me temperature profiles in the Arabian Sea" instead of writing complex code.

AI-Powered RAG Pipeline: Uses an LLM to understand user intent, extract query parameters, and generate human-readable summaries from the retrieved data.

Secure by Design: The backend is architected to be safe from SQL injection vulnerabilities by using the LLM for parameter extraction, not direct SQL generation.

Interactive Dashboard:

2D Map: See the geographical locations of ARGO floats using Folium.

Data Plots: Visualize temperature and salinity profiles against depth with Plotly.

3D Globe: View float trajectories on an interactive 3D globe powered by CesiumJS.

Automated Data Pipeline: Scripts included to automatically fetch the latest data and ingest it into a local database.


🛠️ How to Use
Ask a question: Type a question in the chat input at the bottom of the page (e.g., "show floats near the bay of bengal").

View Results: The AI will respond with a summary, and the dashboard below will update with maps and charts based on the data retrieved for your query.

Interact with Visuals: Zoom in on the map, pan around the 3D globe, and hover over data points on the charts for more details.

💻 Technology Stack
Backend: FastAPI, Python

Frontend: Streamlit

Database: SQLite/Postgre

AI & NLP: LLM(Meta llama / qwen / mistral)

Data Processing: netCDF4, pandas, Xarray

Visualizations: Plotly, Folium, CesiumJS
