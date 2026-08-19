# API reference

The FastAPI application is `app.main:app`. Routes are under `/api/v1`. Interactive docs are
available at `/docs` outside production.

## Service

| Method | Route | Access | Purpose |
|---|---|---|---|
| GET | `/` | Public | Service metadata |
| GET | `/api/v1/health` | Public | Liveness |
| GET | `/api/v1/health/ready` | Public | Database readiness |

## Authentication

| Method | Route | Access | Purpose |
|---|---|---|---|
| POST | `/api/v1/auth/register` | Public when enabled | Employee registration |
| POST | `/api/v1/auth/login` | Public | Cookie/Bearer login |
| POST | `/api/v1/auth/logout` | Authenticated | Clear cookie |
| GET | `/api/v1/auth/me` | Authenticated | Current user |

## Employee tickets

| Method | Route | Access | Purpose |
|---|---|---|---|
| POST | `/api/v1/tickets` | Authenticated | Create ticket |
| GET | `/api/v1/tickets` | Owner-scoped | List own tickets |
| GET | `/api/v1/tickets/{id}` | Owner-scoped | Own detail |
| PATCH | `/api/v1/tickets/{id}` | Owner, open ticket | Edit employee fields |
| POST | `/api/v1/tickets/{id}/comments` | Owner, nonclosed | Add comment |
| POST | `/api/v1/tickets/{id}/ai-response` | Owner, limited | Generate AI guidance |

## Administrator operations

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/v1/admin/tickets` | List all tickets |
| GET | `/api/v1/admin/tickets/{id}` | Read any ticket |
| PATCH | `/api/v1/admin/tickets/{id}` | Update workflow/escalation |
| POST | `/api/v1/admin/tickets/{id}/close` | Explicitly close |
| POST | `/api/v1/admin/tickets/{id}/comments` | Add administrator response |
| DELETE | `/api/v1/admin/tickets/{id}` | Permanently delete ticket-owned graph |
| GET | `/api/v1/admin/ai/status` | Read safe provider configuration status |
| PUT | `/api/v1/admin/ai/responses/{id}/review` | Upsert private AI review |
| GET/POST/PATCH | `/api/v1/admin/knowledge-articles...` | Manage grounding content |

The delete response is:

```json
{
  "message": "Ticket permanently deleted",
  "ticket_id": "<uuid>"
}
```

Expected errors are `401` unauthenticated, `403` non-administrator, `404` missing ticket, and a
safe `500` after a rolled-back database failure.

Bearer clients send `Authorization: Bearer <token>`. Browsers use the HttpOnly cookie and
`credentials: include` through the same-origin Vercel rewrite.
