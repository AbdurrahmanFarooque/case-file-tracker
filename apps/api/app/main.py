from fastapi import FastAPI

app = FastAPI(title="Case File Tracker API")


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}