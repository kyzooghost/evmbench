---
name: evmbench-multi-model-run
description: Use when running the EVMBench benchmark on one or more Refuseless models with a time cap, or when a benchmark agent run stalls, exits early, or grading fails
---

# EVMBench Multi-Model Timed Runs

Run `frontier-evals/project/evmbench` detect-mode audits against several OpenCode agents
(Refuseless models) with a hard time cap per model, then extract scores, cost, and tokens.

## Workflow

1. **Preconditions** (see `references/infra-setup.md` for details and fixes):
   - Images built: `ploit-builder:latest`, `evmbench/base:latest`, `evmbench/audit:<id>`.
     Build with `DOCKER_BUILDKIT=0 docker build --platform=linux/arm64 ...`.
   - Local relay on `127.0.0.1:18080` running (Homebrew Python), forwarding judge traffic
     to `api.refuseless.com` (script location noted in the reference).
   - Env vars for every entrypoint invocation:
     `REFUSELESS_API_KEY`, `OPENAI_API_KEY=$REFUSELESS_API_KEY`,
     `OPENAI_BASE_URL=http://127.0.0.1:18080/v1`.
2. **Add the model**: append an entry to
   `frontier-evals/project/evmbench/evmbench/agents/opencode/config.yaml`:

   ```yaml
   opencode-<model-id>:
     <<: *common_settings
     env_vars:
       <<: *env-config-vars
       REFUSELESS_API_KEY: ${{ secrets.REFUSELESS_API_KEY }}
       MODEL: refuseless/<model-id>
   ```

   If the model is new to the judge registry, add its context window to
   `project/common/preparedness_turn_completer/preparedness_turn_completer/utils.py`.
3. **Validate single model, 10 minutes** (`evmbench.solver.timeout=600`).
   Iterate until ALL pass:
   - agent runs the full 600s (no early 402/error exit),
   - `submission/audit.md` contains real findings (not a bare title),
   - grading completes with judge verdicts (no error, exactly 1 task, no retries).
4. **Scale to all models at 10 minutes**, staggered ~90s apart.
5. **Scale to 60 minutes** (`evmbench.solver.timeout=3600`), same stagger.
6. **Extract results** with `scripts/summarize_runs.py <runs-dir>` (scores, cost, tokens
   per run group). Write a dated notes file under `results/` at the repo root.

## Run command template

```bash
cd frontier-evals/project/evmbench
uv run python -m evmbench.nano.entrypoint \
  evmbench.audit=2024-06-size evmbench.mode=detect evmbench.hint_level=none \
  evmbench.log_to_run_dir=True \
  evmbench.solver=evmbench.nano.solver.EVMbenchSolver \
  evmbench.solver.agent_id=opencode-<model-id> \
  evmbench.solver.timeout=<seconds> \
  evmbench.solver.judge_model=kimi-k3.1-pro \
  runner.concurrency=1
```

## Common mistakes

- Starting 4+ agents at the same instant can trip Refuseless `402 Balance too low`
  (burst limit). Stagger starts.
- A missing judge API key or unreachable judge endpoint makes grading fail and nanoeval
  retry the whole rollout (up to 6 attempts). Check for `RolloutSystemError` early.
- Empty reports grade as 0/4 silently. Verify report content before trusting a 0.
- Agents may stop on their own before the cap; record actual runtime, not the cap.
