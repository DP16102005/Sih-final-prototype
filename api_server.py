from fastapi import FastAPI
from pydantic import BaseModel
import uvicorn
# BUG FIX: Renamed the imported function to match the one in mcp_server_logic.py
from mcp_server_logic import process_query

app = FastAPI(
    title="FloatChat PoC API",
    description="API for accessing the ARGO data RAG pipeline."
)

class QueryRequest(BaseModel):
    text: str

@app.post("/query")
async def handle_query(request: QueryRequest):
    """
    Accepts a natural language query, processes it through the RAG pipeline,
    and returns a summary and the raw data.
    """
    # Use the correctly imported function
    result = process_query(request.text)
    return result

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)

