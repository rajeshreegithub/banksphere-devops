# BankSphere — Containerized Banking Demo

A mock banking application built with React, TypeScript, FastAPI, and PostgreSQL, containerized using Docker and Docker Compose.

**Project type:** Hands-on DevOps project  
**Deployment:** Local Docker Compose environment  
**Data:** Mock data only. Not for real banking transactions.

## 1. Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| Web server | Nginx |
| Backend | Python, FastAPI |
| Database | PostgreSQL 16 |
| Containerization | Docker |
| Multi-container management | Docker Compose |
| Database migrations | Alembic |

## 2. Architecture

The application runs as three separate containers.

```mermaid
flowchart TD
    A[User Browser] --> B[Frontend - Nginx]
    B --> C[Backend - FastAPI]
    C --> D[PostgreSQL Database]
    D --> E[Persistent Docker Volume]
```

### Services

- **Frontend:** Serves the production-built React application using Nginx.
- **Backend:** Runs the FastAPI application and handles application logic.
- **Database:** Stores application data using PostgreSQL.
- **Docker Volume:** Preserves database data when containers are removed and recreated.
- **Docker Network:** Allows services to communicate internally using service names.

### Port Mapping

| Service | Host Port | Container Port |
|---|---:|---:|
| Frontend | 5173 | 80 |
| Backend | 8000 | 8000 |
| PostgreSQL | Not published | 5432 |

PostgreSQL is accessible to other services through the Docker Compose network.

The backend uses the database service hostname `db` and internal port `5432`.

## 3. Prerequisites

Install the following:

- Docker Desktop
- Docker Compose
- Git
- Visual Studio Code (optional)

For Windows users, Docker Desktop WSL integration can be used with Ubuntu.

## 4. Run the Application

Clone the repository:

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd banksphere
```

Create your local environment file:

```bash
cp .env.example .env
```

Configure the required environment variables in `.env`.

Do not commit `.env` or expose passwords, JWT secrets, or other credentials.

Build the images and start all services:

```bash
docker compose up -d --build
```

Check container status:

```bash
docker compose ps
```

## 5. Access the Application

| Resource | URL |
|---|---|
| Frontend | http://localhost:5173 |
| Backend API documentation | http://localhost:8000/docs |
| Backend health check | http://localhost:8000/health |
| Backend readiness check | http://localhost:8000/health/ready |

## 6. Useful Docker Commands

### Container lifecycle

Start services:

```bash
docker compose up -d
```

Build images and start services:

```bash
docker compose up -d --build
```

Stop and remove containers:

```bash
docker compose down
```

Check running containers:

```bash
docker compose ps
```

### Logs

View backend logs:

```bash
docker compose logs --tail=50 backend
```

View frontend logs:

```bash
docker compose logs --tail=50 frontend
```

Follow backend logs continuously:

```bash
docker compose logs -f backend
```

### Images, volumes and networks

List Docker images:

```bash
docker images
```

List Docker volumes:

```bash
docker volume ls
```

List Docker networks:

```bash
docker network ls
```

Inspect the application network:

```bash
docker network inspect banksphere_default
```

**Important:** `docker compose down` preserves named volumes. Avoid `docker compose down -v` unless you intentionally want to remove the database volume and its stored data.

## 7. Database Persistence

PostgreSQL uses the named Docker volume:

`banksphere_pgdata`

This volume stores database data independently of the database container lifecycle.

Removing and recreating the database container does not normally remove the data stored in the named volume.

## 8. Application Design

- Double-entry ledger using `ledger_entries`.
- Deposits and withdrawals post against SYSTEM-CASH.
- Account balance is calculated as credits minus debits.
- `/admin/ledger-check` verifies that debits and credits balance.
- Transfers use a single database transaction and row locking.
- Overdrafts are rejected with HTTP 422.
- Money endpoints require an `Idempotency-Key` header.
- Passwords are hashed using bcrypt.
- JWT authentication uses HS256.
- Customer and admin roles are supported.
- Ownership checks and audit logging are implemented.
- Statements support CSV downloads, with optional S3 storage when configured.

## 9. Database Schema

Main tables:

- users
- accounts
- transactions
- ledger_entries
- beneficiaries
- audit_logs

Refer to `backend/app/models.py` and the Alembic migration files for implementation details.

## 10. Tests

Run backend tests locally:

```bash
cd backend
pip install -r requirements.txt
pytest
```

## 11. Security Considerations

- Never commit `.env` files or credentials.
- Use strong secrets for local configuration.
- Do not use mock banking applications for real financial transactions.
- Restrict database access in production.
- Use HTTPS for production deployments.
- Apply least-privilege permissions to cloud services.
- Review database authentication settings before production use.

## 12. Future Improvements — AWS Deployment

The following are planned improvements, not part of the completed local deployment:

1. Push frontend and backend images to Amazon ECR.
2. Provision AWS infrastructure using Terraform.
3. Use RDS PostgreSQL in private subnets.
4. Store application secrets in AWS Secrets Manager.
5. Deploy containers using ECS Fargate.
6. Configure an Application Load Balancer and HTTPS using ACM.
7. Host the frontend using S3 and CloudFront, or a separate service.
8. Configure health checks, networking, IAM roles, and monitoring.

## 13. Learning Outcomes

Through this project, the following DevOps concepts were practised:

- Docker image creation using Dockerfiles.
- Container lifecycle management.
- Multi-container application deployment using Docker Compose.
- Docker networking and service-name-based communication.
- Persistent storage using Docker volumes.
- Container logs and troubleshooting.
- Git version control and GitHub publishing.

---

**Note:** BankSphere is a mock banking demo created for application development and DevOps learning.