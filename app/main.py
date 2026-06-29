from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.endpoints import auth, devices, telemetry, events, members, local_users
from app.core.config import settings

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",  # Vite dev server (admin dashboard)
        "http://localhost:19006",  # React Native web
        "https://fondantdev-i-vault-backend.hf.space",  # HuggingFace production
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Auth routes
app.include_router(auth.router, prefix=f"{settings.API_V1_STR}/auth", tags=["auth"])

# Device management routes
app.include_router(devices.router, prefix=settings.API_V1_STR, tags=["devices"])

# ESP32 communication routes
app.include_router(telemetry.router, prefix=settings.API_V1_STR, tags=["telemetry"])
app.include_router(events.router, prefix=settings.API_V1_STR, tags=["events"])

# User management routes
app.include_router(members.router, prefix=settings.API_V1_STR, tags=["members"])
app.include_router(local_users.router, prefix=settings.API_V1_STR, tags=["local-users"])


@app.get("/")
def read_root():
    return {"message": "Welcome to i-Vault API", "version": "2.0.0"}


@app.get("/health")
def health_check():
    return {"status": "ok"}
