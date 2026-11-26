import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.scenarios import router as scenarios_router
from app.api.media import router as media_router
from app.api.vlsm import router as vlsm_router
from app.api.routing import router as routing_router
from app.api.topology import router as topology_router
from app.api.config import router as config_router

app = FastAPI(
    title="NetArchitect Backend",
    version="0.1.0",
    description="Network Recommendation and Configuration Engine API",
)

allowed_origins_env = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
origins = [origin.strip() for origin in allowed_origins_env.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
app.include_router(scenarios_router)
app.include_router(media_router)
app.include_router(vlsm_router)
app.include_router(routing_router)
app.include_router(topology_router)
app.include_router(config_router)


@app.get("/api/health")
def get_health():
    """Basic health check endpoint."""
    return {
        "status": "healthy",
        "service": "NetArchitect Backend",
        "version": "0.1.0",
    }
