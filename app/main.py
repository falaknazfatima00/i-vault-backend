from fastapi import FastAPI
from app.api.v1.endpoints import auth
from app.core.config import settings

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json"
)

# Routes
app.include_router(auth.router, prefix=f"{settings.API_V1_STR}/auth", tags=["auth"])

@app.get("/")
def read_root():
    return {"message": "Welcome to i-Vault API", "version": "1.0.0"}

@app.get("/health")
def health_check():
    return {"status": "ok"}
