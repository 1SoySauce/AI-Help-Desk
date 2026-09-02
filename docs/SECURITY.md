# Security audit

## Implemented controls

- Secret scan covers tracked files and Git history patterns without printing candidate values.
  No committed real credential was identified; test fixtures contain deliberate fake tokens.
- `.env` and `*.env.local` are ignored; `.env.example` contains placeholders.
- Production settings reject debug mode, insecure cookies, wildcard hosts/origins, HTTP frontend
  URLs, placeholder/short JWT secrets, and an implicit AI mode.
- OpenAI and database credentials are backend-only and have no `VITE_` names.
- Argon2 password hashing, dummy-hash login timing, short-lived signed JWTs, active-user checks,
  role checks, and owner-scoped ticket queries are present.
- Request bodies are Pydantic-validated and size-limited. SQLAlchemy parameterizes database
  operations; no string-built user SQL was found.
- Employee writes accept allow-listed schema fields rather than model dictionaries, reducing
  mass-assignment risk.
- Credentialed CORS uses explicit origins; trusted-host middleware rejects unexpected hosts.
- Vercel same-origin rewriting and Secure/HttpOnly/SameSite cookies avoid browser token storage.
- Security headers cover MIME sniffing, framing, referrers, sensitive browser features, HSTS, and
  production API CSP.
- AI redaction, strict output validation, provider timeouts/failure categories, disabled storage,
  concurrency/cooldown limits, per-ticket attempts, and per-user daily limits reduce privacy and
  credit risk.
- Production docs are disabled and errors do not return stack traces/database details.
- There are no file uploads or attachments, so upload-validation risk is not currently present.
- No default administrator password or role-bearing public registration payload exists.

## Administrator deletion threat model

- Backend role dependency is authoritative; UI hiding is defense-in-depth only.
- Nonexistent and unauthorized employee-owned object reads do not disclose other users' tickets.
- Deletion uses the loaded ORM relationship graph, transaction commit, explicit rollback, and a
  safe error response.
- Shared users and knowledge articles are not cascaded.

## Residual risks

- Login and registration need a distributed rate limiter for higher traffic. For the public demo,
  keep registration disabled and add Vercel/Render edge controls if promotion generates abuse.
- JWTs are stateless until expiry; there is no server-side revocation list or refresh-token flow.
- No MFA, email verification, password reset, or sensitive-action reauthentication exists.
- The current request-size check relies on `Content-Length`; the managed proxies also enforce
  platform limits, but a future upload feature needs streaming limits, file validation, and
  storage isolation.
- The isolated GitHub production environment holds the owner credential, runs migrations, and
  removes runtime-role access to `public.alembic_version` before triggering Render. Render receives
  only the restricted application credential. Protect production-environment approvals and
  repository write access accordingly.
- Application logs should be connected to a retention/alerting policy before handling real users.
- Dependency vulnerability scanning should run in CI (for example, `pip-audit` and the selected
  Node audit service) and findings should be evaluated rather than auto-fixed blindly.

## Incident response basics

If any real secret is ever committed: revoke/rotate it immediately, update the hosting secret,
invalidate affected sessions/credentials, inspect provider logs, and remove it from history only
after rotation. Do not paste the value into tickets, commits, screenshots, or incident reports.
