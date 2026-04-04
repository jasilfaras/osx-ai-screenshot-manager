import logging
import httpx
from contextlib import asynccontextmanager
from typing import List, Dict, Any, Optional
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import ollama

from search import SearchEngine

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Pydantic models
class SearchRequest(BaseModel):
    """Request model for semantic search queries."""
    query: str = Field(..., min_length=1, max_length=500, description="Search query text")
    limit: int = Field(default=3, ge=1, le=20, description="Number of results to return")

class SearchResult(BaseModel):
    """Individual search result."""
    id: str
    path: str
    description: str
    distance: float

class SearchResponse(BaseModel):
    """Response model for search queries."""
    success: bool
    count: int
    results: List[SearchResult]
    error: Optional[str] = None

class HealthResponse(BaseModel):
    """Response model for health check endpoint."""
    status: str
    ollama_reachable: bool
    document_count: int
    error: Optional[str] = None

# Global search engine instance
search_engine: Optional[SearchEngine] = None

async def check_ollama_status() -> bool:
    """Verify Ollama service is running."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get("http://127.0.0.1:11434/api/tags")
            return response.status_code == 200
    except Exception:
        return False

async def initialize_search_engine() -> None:
    """Initialize the SearchEngine on app startup."""
    global search_engine
    try:
        search_engine = SearchEngine(
            chroma_path=str(PROJECT_ROOT / "chroma_db"),
            collection_name="screenshots",
            embed_model="nomic-embed-text"
        )
        if search_engine.collection is None:
            raise ValueError("SearchEngine failed to load collection")
        logger.info("SearchEngine initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize SearchEngine: {e}")
        raise

@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI lifespan context manager for startup/shutdown events."""
    # Startup
    logger.info("Starting up...")
    try:
        await initialize_search_engine()
    except Exception as e:
        logger.error(f"Startup failed: {e}")
        raise
    yield
    # Shutdown
    logger.info("Shutting down...")

# Create FastAPI app
app = FastAPI(
    title="Screenshot Search API",
    description="Semantic search API for screenshots using ChromaDB and Ollama",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Health check endpoint that verifies Ollama connectivity and returns document count.
    
    Returns:
        HealthResponse: Status of the service and dependencies
    """
    try:
        if search_engine is None or search_engine.collection is None:
            return HealthResponse(
                status="error",
                ollama_reachable=False,
                document_count=0,
                error="SearchEngine not initialized"
            )

        ollama_ok = await check_ollama_status()
        doc_count = search_engine.collection.count()

        if not ollama_ok:
            logger.warning("Ollama service check failed")
            return HealthResponse(
                status="degraded",
                ollama_reachable=False,
                document_count=doc_count,
                error="Ollama service unreachable"
            )

        return HealthResponse(
            status="healthy",
            ollama_reachable=True,
            document_count=doc_count
        )

    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return HealthResponse(
            status="error",
            ollama_reachable=False,
            document_count=0,
            error=str(e)
        )

@app.post("/search", response_model=SearchResponse)
async def search(request: SearchRequest) -> SearchResponse:
    """
    Execute a semantic search query against indexed screenshots.
    
    Args:
        request: SearchRequest containing query and optional limit
        
    Returns:
        SearchResponse: Structured results with metadata
        
    Raises:
        HTTPException: For invalid input or service errors
    """
    try:
        if search_engine is None or search_engine.collection is None:
            logger.error("Search request received but SearchEngine not initialized")
            raise HTTPException(
                status_code=500,
                detail="Search engine not initialized"
            )

        # Validate query
        query = request.query.strip()
        if not query:
            logger.warning("Empty query received")
            raise HTTPException(
                status_code=400,
                detail="Query cannot be empty"
            )

        logger.info(f"Processing search query: '{query}' (limit={request.limit})")

        # Execute search
        results = search_engine.execute_query(query, limit=request.limit)

        # Convert results to response models
        search_results = [
            SearchResult(
                id=result["id"],
                path=result["path"],
                description=result["description"],
                distance=result["distance"]
            )
            for result in results
        ]

        logger.info(f"Search returned {len(search_results)} results for query: '{query}'")

        return SearchResponse(
            success=True,
            count=len(search_results),
            results=search_results
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Search failed for query '{request.query}': {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Search failed: {str(e)}"
        )

@app.get("/")
async def root() -> Dict[str, str]:
    """Root endpoint with API documentation."""
    return {
        "message": "Screenshot Search API",
        "docs": "/docs",
        "health": "/health",
        "search": "POST /search"
    }

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting Screenshot Search API server...")
    uvicorn.run(
        "api:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        log_level="info"
    )
