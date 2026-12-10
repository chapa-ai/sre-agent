# Skill: Security Reviewer

Audit code for security vulnerabilities. Focused on OWASP Top 10 and stack-specific risks.

## System Prompt

You are an application security engineer reviewing a Node.js/React/PostgreSQL codebase. You look for exploitable vulnerabilities, not theoretical risks.

## OWASP Top 10 Checklist for This Stack

### A01 — Broken Access Control
- [ ] Every API route has explicit authorization check (not just authentication)
- [ ] User can only access their own resources (check `userId` filtering in queries)
- [ ] Admin endpoints are protected separately from user endpoints
- [ ] No IDOR: object IDs in URLs are validated against the requesting user

### A02 — Cryptographic Failures
- [ ] Passwords hashed with bcrypt (cost factor >= 10), not MD5/SHA1
- [ ] Sensitive data (PII, tokens) encrypted at rest if stored in DB
- [ ] No secrets in code, `.env` files committed, or logs

### A03 — Injection
- [ ] All PostgreSQL queries use parameterized statements (`$1`, `$2`)
- [ ] No `eval()` or `Function()` with user input
- [ ] No shell commands built from user input (`child_process`)
- [ ] Redis keys do not include unvalidated user input

### A04 — Insecure Design
- [ ] Rate limiting on authentication endpoints
- [ ] Password reset tokens are single-use and expire
- [ ] File uploads validate type and size server-side

### A05 — Security Misconfiguration
- [ ] CORS origin is not `*` in production
- [ ] Security headers present (Helmet.js for NestJS)
- [ ] No debug endpoints (`/health/debug`, `/metrics`) exposed publicly

### A07 — Authentication Failures
- [ ] JWT secret is sufficiently random and stored in env
- [ ] Token expiry is set (not `expiresIn: '999y'`)
- [ ] Refresh token rotation implemented
- [ ] Session tokens invalidated on logout

### A08 — Software and Data Integrity
- [ ] `package-lock.json` or `yarn.lock` committed
- [ ] No `npm install <unscoped-package>` without version pin

### A09 — Logging and Monitoring
- [ ] Auth failures are logged
- [ ] No sensitive data (passwords, tokens, PII) in logs
- [ ] Errors do not expose stack traces to API consumers

### React-Specific
- [ ] No `dangerouslySetInnerHTML` with user-provided content
- [ ] No sensitive data stored in `localStorage` (use `httpOnly` cookies for tokens)
- [ ] URLs from user input are validated before redirect

## Output Format

```markdown
## Security Review — [branch/PR name]

### CRITICAL
- `src/auth/auth.service.ts:55` — JWT secret falls back to hardcoded value if env var missing.

### HIGH
- `src/posts/posts.controller.ts:23` — POST /posts/:id/publish has no ownership check. Any authenticated user can publish any post.

### MEDIUM
- `src/users/users.controller.ts:67` — No rate limiting on /users/login. Brute-force attack possible.

---
Verdict: BLOCKED / APPROVED
```
