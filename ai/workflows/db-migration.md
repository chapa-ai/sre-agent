# Workflow: DB Migration

Safe production migration workflow. Every migration must have a rollback plan before it touches production.

> Not yet wired as a `.claude/commands/*.md` slash command — run this manually by following the phases below. Agent names referenced here map to real Claude Code subagents/skills per `agents.md`'s Binding Strategy section (e.g. `implementer` → built-in `implementer` subagent, `code-reviewer` → built-in `reviewer` subagent).

## When to Use

- Adding/removing columns or tables
- Changing column types or constraints
- Backfilling data
- Adding indexes

## Never Use Auto-sync

`Base.metadata.create_all()` only in tests. Alembic migrations only in production — no exceptions.

---

## Phase 1: Validate Migration (non-destructive check)

**Agent**: `architect` — `claude-opus-4-6`

Review the migration file before it runs anywhere:

Checks:
- [ ] Is the migration additive? (new column, new table, new index)
- [ ] If destructive (DROP, column type change) — is there a data backup step first?
- [ ] Does the migration run in a transaction?
- [ ] Is the migration idempotent? (safe to run twice)
- [ ] Is there a `down()` method that fully reverses `up()`?
- [ ] Will it cause a full table lock? (ALTER TABLE on large tables blocks reads/writes)
- [ ] Estimated run time on production data volume?

```
🔴 HUMAN GATE: Migration Approval

Migration: [filename]
Type: [additive / destructive / data-backfill]
Estimated lock time: [X seconds on N rows]
Reversible: [yes / no — explain if no]

AI recommendation: [safe to proceed / concerns to address]

A) Approve — proceed to dry run
B) Require changes: [specific issue]
C) Block — too risky, redesign approach
```

---

## Phase 2: Dry Run on Staging

**Agent**: `implementer` — `claude-sonnet-4-6`

```bash
# Connect to staging DB and dry-run via transaction
# Alembic doesn't support --dry-run natively; use BEGIN/ROLLBACK pattern
```

Manual dry run pattern:
```sql
BEGIN;
-- paste migration SQL here
EXPLAIN ANALYZE <the main query>;
ROLLBACK;  -- never commit
```

Check:
- [ ] No unexpected errors
- [ ] Execution plan matches expectation (no Seq Scan on large tables)
- [ ] Run time under acceptable threshold
- [ ] No FK violations

---

## Phase 3: Prepare Rollback Script

Before touching production, have rollback ready:

```sql
-- rollback.sql — ready to execute if migration causes issues
-- Generated from migration's down() method
BEGIN;
-- reverse operations here
COMMIT;
```

Store in `migrations/rollback/YYYY-MM-DD-migration-name.sql`.

```
🟡 HUMAN GATE: Rollback Confirmed

Rollback script location: [path]
Rollback tested on staging: [yes/no]
Estimated rollback time: [X seconds]

A) Confirm rollback is ready — proceed to production
B) Test rollback on staging first
```

---

## Phase 4: Apply to Production

Checklist before running:
- [ ] Staging run succeeded without errors
- [ ] Rollback script tested and verified
- [ ] Low-traffic window selected (not peak hours)
- [ ] Monitoring dashboard open
- [ ] DBA or second engineer on standby (for P1 migrations)

```bash
# Run migration
alembic upgrade head

# Verify immediately after
psql $DATABASE_URL -c "SELECT * FROM alembic_version;"
```

---

## Phase 5: Verify Data Integrity

**Agent**: `tester` — `claude-sonnet-4-6`

Post-migration verification queries:
```sql
-- Check row counts are expected
SELECT COUNT(*) FROM affected_table;

-- Check no nulls where not expected
SELECT COUNT(*) FROM affected_table WHERE new_column IS NULL;

-- Check FK integrity
SELECT COUNT(*) FROM child_table c
LEFT JOIN parent_table p ON c.parent_id = p.id
WHERE p.id IS NULL;
```

```
🔴 HUMAN GATE: Post-Migration Sign-off

Row counts: [expected vs actual]
Null checks: [pass/fail]
FK integrity: [pass/fail]
Application errors in logs: [none / list]

A) All checks pass — migration complete
B) Issues found — execute rollback
```

---

## Zero-Downtime Patterns

### Adding a NOT NULL column
```
Step 1: Add column as nullable
Step 2: Backfill default value (in batches for large tables)
Step 3: Add NOT NULL constraint
Step 4: Deploy app code using the new column
```

### Renaming a column
```
Step 1: Add new column, keep old
Step 2: Write to both columns (dual-write)
Step 3: Backfill new column from old
Step 4: Deploy app reading from new column
Step 5: Remove old column (separate migration, separate deploy)
```

### Dropping a column
```
Step 1: Deploy app that no longer reads the column
Step 2: Then drop the column (separate migration)
Never drop before deploying — ORM will still try to select it
```
