---
title: i-Vault Backend
emoji: 🔐
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# i-Vault Backend API

This is the FastAPI backend for the i-Vault project, hosted on Hugging Face Spaces using Docker.

## Configuration
The application connects to a Neon.tech PostgreSQL database. Ensure the following secrets are configured in your Hugging Face Space settings:

- `DATABASE_URL`: Your Neon PostgreSQL connection string.
- `SECRET_KEY`: A secure random string for JWT signing.
- `ALGORITHM`: Usually `HS256`.
- `ACCESS_TOKEN_EXPIRE_MINUTES`: e.g., `1440`.

## Local Development
To run this locally with Docker:
```bash
docker compose up --build
```
