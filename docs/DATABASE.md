# Database relationships and operations

## Entity graph

```mermaid
erDiagram
    USER ||--o{ TICKET : creates
    USER ||--o{ TICKET_COMMENT : writes
    USER ||--o{ KNOWLEDGE_ARTICLE : authors
    USER ||--o{ AI_RESPONSE_REVIEW : reviews
    TICKET ||--o{ TICKET_COMMENT : contains
    TICKET ||--o{ AI_RESPONSE : receives
    TICKET ||--o{ AI_GENERATION_AUDIT : records
    AI_RESPONSE ||--o{ AI_RESPONSE_SOURCE : cites
    KNOWLEDGE_ARTICLE ||--o{ AI_RESPONSE_SOURCE : referenced_by
    AI_RESPONSE ||--o| AI_RESPONSE_REVIEW : reviewed_by
    AI_RESPONSE ||--o| AI_GENERATION_AUDIT : generated_with
```

There are currently no attachment, assignment, or separate workflow-event tables. Ticket status,
priority, category, AI flags, and escalation state are columns on `tickets`. Administrator
responses are role-attributed `ticket_comments`; administrator AI assessments are
`ai_response_reviews`.

## Permanent ticket deletion

Deleting a ticket removes ticket-owned rows in one transaction:

| Record | Behavior |
|---|---|
| `ticket_comments` | Ticket ORM delete-orphan and FK `ON DELETE CASCADE` |
| `ai_responses` | Ticket ORM delete-orphan and FK `ON DELETE CASCADE` |
| `ai_response_sources` | AI response delete-orphan and FK `ON DELETE CASCADE` |
| `ai_response_reviews` | AI response delete-orphan and FK `ON DELETE CASCADE` |
| `ai_generation_audits` | Ticket delete-orphan and FK `ON DELETE CASCADE` |

The creator, comment/review authors, and shared knowledge articles use restrictive/shared
relationships and remain. Tests verify every dependent table, list/detail disappearance, shared
article preservation, authorization, not-found behavior, and rollback.

## Migrations

From `backend/`:

```text
alembic upgrade head
alembic current
alembic history
```

`alembic/env.py` reads the validated `MIGRATION_DATABASE_URL` in production without loading the
web application's settings. The production GitHub environment is the only runtime that receives
that owner credential. FastAPI and the demo account synchronization on Render receive only the
restricted `DATABASE_URL`. Local development may omit `MIGRATION_DATABASE_URL`, in which case
Alembic falls back to `DATABASE_URL`. Production migrations reject a missing, non-PostgreSQL, or
non-TLS migration URL; production application startup independently rejects a non-PostgreSQL or
non-TLS application URL.

Production never calls `create_all` or drops tables. The production workflow runs tests and
`alembic upgrade head`, revokes application-role access to `public.alembic_version`, then calls the
secret Render deploy hook for that exact commit. A test, migration, or permission-isolation failure
prevents deployment. Render auto-deploy is disabled so it cannot race this gate. Hook acceptance
does not prove the Render instance is healthy; verify the Render deployment and readiness endpoint.

## Hosted PostgreSQL

- Neon and Render PostgreSQL URLs using `postgres://` or `postgresql://` normalize to
  `postgresql+psycopg://`.
- Keep provider-supplied TLS query parameters such as `sslmode=require`.
- Use a pooled Neon URL for the restricted application role in Render's `DATABASE_URL` and a
  direct Neon URL for the owner/migrator role in the GitHub production environment's
  `MIGRATION_DATABASE_URL` secret. Never copy the owner URL into Render.
- The application engine uses pool pre-ping, pool size 5, overflow 5, and 300-second recycle by
  default. All are environment-configurable within validated bounds.
- Alembic uses a `NullPool` in the isolated CI job and never shares the application engine or
  process environment.
- Grant the restricted role `CONNECT`, schema `USAGE`, table DML, sequence usage, and any required
  type/function access. Set matching default privileges for objects created later by the migration
  owner. Do not grant schema/database `CREATE`, `CREATEDB`, `CREATEROLE`, replication, superuser,
  row-security bypass, or blanket function-execution privileges. The deployment workflow removes
  all runtime-role privileges from `public.alembic_version` after each migration.

## Demo accounts, backup, and restoration

After migrations, the production start script runs this idempotent, accounts-only operation:

```text
python -m app.cli sync-demo-accounts
```

It creates or updates the two reserved demo identities by exact email, using passwords supplied
through Render's environment. It does not delete tickets, seed articles, create duplicate users,
or alter unrelated accounts. The two addresses are reserved for synthetic use and must not be
assigned to real users. GitHub confirms migration and permission-isolation success; fixed Render
startup messages confirm account-sync success. Neither prints environment values.

Use provider backups/branches plus encrypted `pg_dump` exports. Test restores in a separate
database. The full demo-data command remains intentionally narrow and is not a backup substitute:

```text
python -m app.cli seed-demo --reset
```

Run that reset only as a deliberate operation from a trusted local environment connected to the
intended database. It replaces only records owned by the two exact synthetic demo users and the
demo knowledge article, does not touch other users or their tickets, and never runs automatically
during deployment.
