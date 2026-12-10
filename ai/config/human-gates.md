# Human Approval Gates

AI proposes, human approves. Gates block the pipeline until explicit approval is received.

---

## Philosophy

Not every step needs a human. Gates exist only where:
- A wrong decision is expensive to reverse
- The AI lacks business/product context to decide alone
- The decision has cross-team impact
- The change touches security, auth, payments, or data model

Everything else runs autonomously.

---

## Gate Levels

| Level | Symbol | Meaning |
|---|---|---|
| **HARD** | 🔴 | Pipeline stops. Cannot proceed without human approval. |
| **SOFT** | 🟡 | AI proceeds with default assumption, but surfaces the decision for review. |
| **INFO** | 🟢 | AI decides autonomously, logs the decision for visibility. |

---

## Gate Locations in SDLC

### Phase 1 → 2: Requirements Approval
**Level**: 🔴 HARD

AI produces `docs/requirements.md`. Human reviews and either:
- Approves → proceed to design
- Requests changes → analyst revises

**What to check:**
- Are the user stories capturing the right problem?
- Are out-of-scope items correct?
- Are the acceptance criteria testable and business-valid?

---

### Phase 2 → 3: Design Gate (before review)
**Level**: 🟡 SOFT

Architect presents the key design decisions before full review:
1. Data model choices (new tables, schema changes)
2. API design (breaking vs non-breaking)
3. Caching strategy and invalidation approach

Human can redirect before the design reviewer spends effort reviewing something structurally wrong.

---

### Phase 3 → 4: Design Approved
**Level**: 🔴 HARD

Design review verdict must be **READY FOR PLANNING**.
If BLOCKED → human decides: fix the design issues, or accept the risk and proceed anyway (must be documented).

---

### Phase 5 → 6: Plan Approved
**Level**: 🔴 HARD

Human reviews `docs/implementation-plan.md` before implementation starts.

**What to check:**
- Does the iteration order make sense?
- Are estimates realistic?
- Any iterations that could break existing features?

---

### During Phase 6: Scope Creep Detection
**Level**: 🟡 SOFT

If implementer encounters something not in the plan:
- Surfaces it to human: "Found X — not in scope. Options: (A) add to current iteration, (B) file follow-up ticket, (C) skip."
- Human picks. Implementer does not self-expand scope.

---

### Phase 7: Final Review with Findings
**Level**: 🔴 HARD (for HIGH/CRITICAL)

If final review finds HIGH or CRITICAL issues:
- AI proposes fix
- Human approves the fix approach before implementation
- Especially important for security findings

**Level**: 🟢 INFO (for MEDIUM/LOW)
- AI fixes automatically
- Human sees a summary after

---

## Gate Format

When presenting a gate decision, AI outputs:

```
---
🔴 HUMAN GATE: [Gate Name]

**Decision needed**: [one sentence — what needs to be decided]

**AI recommendation**: [option X] because [reason]

**Options**:
A) [Option A] — [tradeoff]
B) [Option B] — [tradeoff]
C) Custom: [free input]

**Consequences of delay**: [what's blocked while waiting]
---
```

Human responds with option letter or custom input. AI continues.

---

## Emergency Override

A human can override any gate by typing `OVERRIDE: [reason]`. This is logged in `docs/decisions.md` with timestamp and reason. This creates an audit trail, not a shortcut.
