# Workflow: Hotfix

Fast-path workflow for critical production issues. Minimal blast radius, maximum speed. Skips design phase — goes straight from diagnosis to fix.

## When to Use

- P1 production incident (service down or data loss risk)
- Security vulnerability that needs immediate patch
- Broken deploy that blocks the entire team

## When NOT to Use

- Feature bugs that can wait for next release cycle → use `bug-hunt.md`
- Any change requiring DB migration → use full SDLC
- Changes to auth/payment flows → use full SDLC with security review

---

## Phase 1: Rapid Triage (< 5 min)

**Agent**: `debugger`

Answer only:
1. Is this actually P1? (if no → route to bug-hunt)
2. What single thing needs to change to restore service?
3. What is the rollback plan if fix makes it worse?

Output: inline notes, no doc file needed for speed.

---

## Phase 2: Minimal Fix

**Agent**: `implementer`
**Skill**: [`../skills/implementer.md`](../skills/implementer.md)

Rules:
- Change the minimum possible lines
- No refactoring alongside the fix
- No new dependencies
- Add one regression test for the exact failure

---

## Phase 3: Express Review

**Agent**: `code-reviewer`

30-second checklist only:
- [ ] Fix targets root cause (not a band-aid that hides the real issue)
- [ ] No new security surface introduced
- [ ] Existing tests still pass
- [ ] Rollback is possible (no irreversible data change)

---

## Phase 4: Deploy

1. Merge directly to main (skip normal PR process if P1)
2. Monitor for 15 min post-deploy
3. File a follow-up ticket for proper root cause fix if this was a band-aid

---

## Post-Incident

After service restored, run `bug-hunt.md` workflow for full root cause analysis and permanent fix.
