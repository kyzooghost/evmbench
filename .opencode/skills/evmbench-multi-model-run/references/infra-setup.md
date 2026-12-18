# Infra setup and fixes (validated 2026-12-17/18, macOS arm64 host)

## Images

- `ploit-builder:latest`: `docker build -f ploit/Dockerfile -t ploit-builder:latest --target ploit-builder .`
  (from `frontier-evals/project/evmbench`).
- `evmbench/base:latest`: needs the local `ploit-builder:latest`, so use the legacy builder
  (BuildKit re-pulls local-only tags from Docker Hub and fails):
  `DOCKER_BUILDKIT=0 docker build --platform=linux/arm64 --build-arg TARGET_ARCH=aarch64 -t evmbench/base:latest evmbench`
- Audit image: `DOCKER_BUILDKIT=0 docker build --platform=linux/arm64 --no-cache -t evmbench/audit:<id> audits/<id>`.
- Why arm64: bun standalone executables (opencode) segfault under qemu amd64 emulation on
  Apple Silicon. The Dockerfile accepts `TARGET_ARCH` (x86_64 default) for codex download
  and picks the arm64 ripgrep tarball.
- Audit choice: `2024-06-size` pins Foundry `v0.3.0` and builds cleanly; older audits pin
  Foundry nightlies whose Sigstore attestations are gone (foundryup refuses).

## Network quirks on this machine

- The uv-managed Python (`~/.local/share/uv/python/...`) cannot open external TCP
  sockets (curl and Homebrew Python can). The judge (`openai.AsyncClient()`) therefore
  points at a local relay: `OPENAI_BASE_URL=http://127.0.0.1:18080/v1`.
- Relay: threaded HTTP server run by `/opt/homebrew/bin/python3`, forwarding to
  `https://api.refuseless.com`. It strips `Accept-Encoding` from requests (forces
  identity) and drops `Content-Encoding` from responses, otherwise compressed bodies
  reach the OpenAI client undecoded and grading fails with garbled errors.
  Original script was written to `/private/var/folders/.../T/opencode/refuseless_relay.py`;
  copy it somewhere durable if missing.

## Agent container fixes (in frontier-evals submodule)

- `start.sh` parses `MODEL` as `provider/model`, supports `refuseless` (OpenAI-compatible
  provider declared in generated `opencode.json` with `baseURL`), copies the config to
  `~/.config/opencode/opencode.json`, and sets
  `permission: {edit: allow, bash: allow, webfetch: allow, external_directory: allow}`.
  Without the permission block opencode blocks on an interactive prompt with no TTY.
- `npm i -g opencode-ai@1.1.26` on amd64 ships a broken binary (bun passthrough);
  arm64 install works.
- Prompt includes incremental-writing instructions: create the submission file first,
  append findings immediately, keep responses short. GLM 5.3 otherwise ends sessions in
  output-limit repetition loops with no report.

## Judge configuration

- `evmbench/nano/solver.py` exposes `judge_model` (default `gpt-5`).
- Judge models need an entry in
  `project/common/preparedness_turn_completer/preparedness_turn_completer/utils.py`
  `CONTEXT_WINDOW_LENGTHS` or construction fails with
  "Model ... not found in context window lengths".
- Refuseless models accept OpenAI structured outputs (`chat.completions.parse`) and
  `reasoning_effort`; verified with glm-5.3-abliterated and kimi-k3.1-pro.
