from fastapi import FastAPI

app = FastAPI(
    title="AI-Powered Test Automation Platform",
    description="AI-powered QA automation platform",
    version="0.1.0",
)


@app.get("/health")
def health_check():
    return {"status": "healthy"}

@app.get("/api/health")
def api_health_check():
    return {"message": "Frontend connected to backend!"}