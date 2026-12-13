# BankSphere (mock banking demo)
FastAPI + PostgreSQL + React/TS. Mock data only.
## Run locally
    cp .env.example .env   # set strong secrets
    docker compose up --build
UI http://localhost:5173 · API docs http://localhost:8000/docs · Health /health, /health/ready
Register with ADMIN_EMAIL to get the admin role.
## Tests
    cd backend && pip install -r requirements.txt && pytest
## Design
- Double-entry ledger (`ledger_entries`); deposits/withdrawals post against SYSTEM-CASH. Balance = credits - debits; `/admin/ledger-check` verifies debits == credits.
- Transfers run in one DB transaction, row-locked in id order; overdrafts rejected (422).
- `Idempotency-Key` header required on money endpoints; unique (user_id,key) prevents duplicates.
- bcrypt hashes, JWT (HS256), roles customer/admin, ownership checks, audit_logs table, JSON logs.
- Statements: CSV download; if S3_BUCKET set, a copy is stored in S3 (SSE).
## Schema
users, accounts, transactions, ledger_entries, beneficiaries, audit_logs (see backend/app/models.py; migration alembic/versions/0001_init.py).
## AWS ECS Fargate (after local verification)
1. Push both images to ECR. 2. RDS PostgreSQL (private subnets). 3. Store DATABASE_URL/JWT_SECRET in Secrets Manager, inject via task-definition `secrets`. 4. Task role limited to the statements bucket. 5. ALB with ACM certificate (HTTPS), health check `/health`, target port 8000; frontend via S3+CloudFront or a second service. 6. Set CORS_ORIGINS and build frontend with VITE_API_URL=https://api.yourdomain.
