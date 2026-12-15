from fastapi import FastAPI

app = FastAPI(
    title="DataHub API",
    description="Multi-tenant workplace data integration platform",
    version="0.1.0"
)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "service": "DataHub",
        "version": "0.1.0",
        
    }
