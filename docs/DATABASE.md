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

`alembic/env.py` reads the same validated `DATABASE_URL` as the application. Production never
calls `create_all` or drops tables. On the Render free-plan service, `scripts/start.sh` runs
`alembic upgrade head` before any account synchronization or API startup. A migration failure
aborts the remaining startup sequence.

## Hosted PostgreSQL

- Neon and Render PostgreSQL URLs using `postgres://` or `postgresql://` normalize to
  `postgresql+psycopg://`.
- Keep provider-supplied TLS query parameters such as `sslmode=require`.
- A single application engine uses pool pre-ping, pool size 5, overflow 5, and 300-second recycle
  by default. All are environment-configurable within validated bounds.
- Alembic uses a `NullPool` for migration connections.

## Demo accounts, backup, and restoration

After migrations, the production start script runs this idempotent, accounts-only operation:

```text
python -m app.cli sync-demo-accounts
```

It creates or updates the two reserved demo identities by exact email, using passwords supplied
through Render's environment. It does not delete tickets, seed articles, create duplicate users,
or alter unrelated accounts. The two addresses are reserved for synthetic use and must not be
assigned to real users. Fixed startup messages confirm migration and account-sync success without
printing environment values.

Use provider backups/branches plus encrypted `pg_dump` exports. Test restores in a separate
database. The full demo-data command remains intentionally narrow and is not a backup substitute:

```text
python -m app.cli seed-demo --reset
```

Run that reset only as a deliberate operation from a trusted local environment connected to the
intended database. It replaces only records owned by the two exact synthetic demo users and the
demo knowledge article, does not touch other users or their tickets, and never runs automatically
during deployment.
