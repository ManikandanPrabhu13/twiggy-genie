
from fastapi import FastAPI

# Create the FastAPI application
app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering platform",
    version="1.0.0"
)


# First API endpoint
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "project": "Twiggy Genie"
    }
