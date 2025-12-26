"""
FastAPI application for the trading system.
Provides REST API endpoints for portfolio management, strategy monitoring, and system health.
"""

import sys
from pathlib import Path

# Add lib to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import make_asgi_app
import structlog

from lib.config import get_settings
from lib.database import init_database, close_database

# Initialize structured logging
logger = structlog.get_logger()
settings = get_settings()

# Create FastAPI app
app = FastAPI(
    title="Trading System API",
    description="Institutional-grade trading system REST API",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add Prometheus metrics endpoint
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)


@app.on_event("startup")
async def startup_event():
    """Initialize resources on startup"""
    logger.info("Starting API server", environment=settings.environment)
    init_database()
    logger.info("API server started successfully")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup resources on shutdown"""
    logger.info("Shutting down API server")
    close_database()
    logger.info("API server shut down successfully")


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "name": "Trading System API",
        "version": "0.1.0",
        "environment": settings.environment,
        "status": "operational"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring"""
    from lib.database import get_db

    try:
        db = get_db()
        # Test database connection
        with db.get_session() as session:
            session.execute("SELECT 1")

        # Test Redis connection
        db.redis.ping()

        return {
            "status": "healthy",
            "database": "connected",
            "redis": "connected"
        }
    except Exception as e:
        logger.error("Health check failed", error=str(e))
        raise HTTPException(status_code=503, detail="Service unhealthy")


# Router imports (to be implemented)
# from routers import strategies, portfolio, monitoring

# Include routers
# app.include_router(strategies.router, prefix="/strategies", tags=["strategies"])
# app.include_router(portfolio.router, prefix="/portfolio", tags=["portfolio"])
# app.include_router(monitoring.router, prefix="/monitoring", tags=["monitoring"])


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.environment == "development"
    )
