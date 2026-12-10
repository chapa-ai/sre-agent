# Workflow: Performance Audit

Systematic performance investigation and optimization for Python/FastAPI/PostgreSQL/Qdrant/LangGraph stack.

> Not yet wired as a `.claude/commands/*.md` slash command — run this manually by following the phases below. Agent names referenced here map to real Claude Code subagents/skills per `agents.md`'s Binding Strategy section (e.g. `implementer` → built-in `implementer` subagent, `code-reviewer` → built-in `reviewer` subagent).

## Trigger

- Response time regression detected
- DB CPU spike in monitoring
- Qdrant query latency growing
- LLM token usage spike (Groq TPM limit)
- User-reported slowness

---

## Phase 1: Measure Baseline

Before any optimization:
1. Record current metrics (p50, p95, p99 response times)
2. Identify the slow path via profiling or tracing
3. Set a clear target (e.g., "reduce p95 from 800ms to 200ms")

Tools:
- `EXPLAIN ANALYZE` for PostgreSQL
- Qdrant `/telemetry` and `/collections/{name}` for vector store stats
- Langfuse traces — latency per node, token counts per step
- `py-spy` or `cProfile` for Python CPU profiling

Output: `docs/perf-baseline.md` — current numbers, target numbers, identified bottleneck

Gate: Do not optimize without a measured baseline. Gut-feel optimization is prohibited.

---

## Phase 2: Root Cause

**Agent**: `debugger`
**Skill**: [`../skills/debugger.md`](../skills/debugger.md)

Categories to check:
- **DB**: N+1 queries, missing indexes, sequential scans, lock contention
- **Cache**: Cache miss rate too high, no caching for hot data, cache stampede
- **API**: Synchronous calls that could be parallel, missing pagination
- **Frontend**: Bundle size, render blocking, unnecessary re-renders, large images

Output: `docs/perf-analysis.md` — ranked list of bottlenecks with estimated impact

---

## Phase 3: Optimize (Highest Impact First)

**Agent**: `implementer`
**Skill**: [`../skills/implementer.md`](../skills/implementer.md)

One optimization at a time. Measure after each:
- If improvement matches estimate → continue
- If no improvement → revert and re-analyze

Common fixes for this stack:
- Add PostgreSQL index
- Convert sequential `await` to `asyncio.gather` where independent
- Parallel supervisor subagent calls (ask_law + ask_leave simultaneously)
- Trim conversation history passed to LLM (reduce tokens)
- Smaller model for router/extractor nodes
- Qdrant payload index for frequently filtered fields
- fastembed `cache_dir` from settings (prevent re-downloads)

---

## Phase 4: Verify & Document

1. Re-measure all baseline metrics
2. Confirm target was met
3. Write `docs/perf-results.md` — before/after numbers
4. Add performance regression test if possible (e.g., assert query count < N)
