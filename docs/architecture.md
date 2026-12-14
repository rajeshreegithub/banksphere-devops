# BankSphere — System Architecture

## Overview

BankSphere runs as three Docker services: a React frontend, a FastAPI backend, and a PostgreSQL database.

Docker Compose manages these services and creates a network that allows them to communicate.

## Architecture Diagram

```mermaid
flowchart TD
    A[User Browser<br/>localhost:5173]
    B[Frontend<br/>React + Nginx]
    C[Backend<br/>FastAPI]
    D[Database<br/>PostgreSQL]
    E[Persistent Storage<br/>Docker Volume]

    A --> B
    B --> C
    C --> D
    D --> E
```

## Components

1. **Frontend:** Displays the application in the user's browser. Nginx serves the built frontend.
2. **Backend:** FastAPI handles application requests and business logic.
3. **Database:** PostgreSQL stores application data.
4. **Docker Volume:** Keeps database data persistent when containers are removed.
5. **Docker Network:** Allows the frontend, backend, and database services to communicate.

## Port Mapping

| Service | Host Port | Container Port |
|---|---:|---:|
| Frontend | 5173 | 80 |
| Backend | 8000 | 8000 |
| PostgreSQL | Not published | 5432 |

The backend connects to PostgreSQL using the Compose service name `db` and port `5432`.

## Deployment

All three services are managed through Docker Compose.

```bash
docker compose up -d --build
```

This builds the images if needed and starts the services in the background.