# Hardware audit · 6 December 2026

The development host is an **8 GiB Apple M3 Mac**. Use native, sequential replay as the first milestone. The supplied 16 GB co-residency estimates cannot establish a safe operating envelope here. [Measured experiments](../experiments/feasibility/README.md) · [Budget](../../docs/COST_AND_RESOURCE_BUDGET.md)

## Host observations

| Check | Direct result | Recheck |
|---|---|---|
| Local OS and CPU | macOS 26.1 build 25B78, arm64, Mac15,12, Apple M3, 8 physical and 8 logical cores | `sw_vers`, `uname -m`, `sysctl hw.model hw.memsize hw.physicalcpu hw.logicalcpu machdep.cpu.brand_string` |
| Physical memory | 8,589,934,592 bytes, shared with GPU | Host sysctl required permission. No cloud machine substituted. |
| Data volume | 228 GiB reported size, initially 17 GiB available, later 19,985,536 KiB available. APFS free space varies. | `df -h .`, `df -k .` before each run |
| Runtimes | Default Python 3.15.2. Also observed 3.9.6, 3.10.19, 3.11.15, 3.12.4, 3.12.16, 3.13.18 and 3.14.0. Node v26.13.1, uv 0.13.10. | `python3 --version`, `uv python list --only-installed`, `node --version`, `uv --version`. Sandbox hid macOS version from some Homebrew Python probes. |
| GitHub | Git 2.56.1, gh 2.106.0, read-only remote HEAD returned `51952979393699b00adc0978e1497052cd082fed` when network permission was granted | `git --version`, `gh --version`, `git ls-remote origin HEAD`. This records connectivity at sampling time. |
| Containers | Docker and Compose absent from PATH, no Docker.app at the normal location. Default socket symlink points to an absent target. Daemon ping failed even with host access. Retained Docker Desktop settings had no memory field. No usable Podman or Colima command found. | `command -v docker`, `command -v docker-compose`, `ls -l /var/run/docker.sock`, `curl --max-time 3 --unix-socket /var/run/docker.sock http://localhost/_ping` |
| ML hardware | PyTorch 2.14.1 built with MPS. Sandbox reported unavailable. Approved host run successfully trained on MPS. CPU training also passed. | See [experiment 6](../experiments/feasibility/README.md). [MPS availability](https://docs.pytorch.org/docs/2.15/notes/mps.html) |
| Development tooling | Found PostgreSQL 16.16, Ollama, clang, make, Ruff, Pyright, Semgrep, Gitleaks, pre-commit, RTK, ast-grep and Agent Reach. The installed PostgreSQL has no vector extension. A private copy loaded the staged extension. | `command -v` for each executable and `pg_config --version`. Presence alone leaves quality gates and integrations unverified. |

## Docker and OpenTelemetry limits

The official prerequisites specify Compose v2+, about 3 GB of application RAM in minimal mode, 6 GB in full mode and 14 GB of disk space. These are upstream requirements. VM allocation, local working set, disk growth, peak and ten-minute steady state remain **unmeasured**. The initial free disk margin after a nominal 14 GB allocation would be too small for the project reserve. [Deployment prerequisites](https://opentelemetry.io/docs/demo/docker-deployment/)

Inspected upstream revision `2f1422df0fc348e9302fc3a196af4df9244e60e7`. The Makefile's `start-minimal` includes core, observability and the empty extras overlay, totaling 25 unique services. `start` adds three for 28. `start-minimal-no-o11y` has 20. All use `.env` plus `.env.override`. Existing service patches in the overlays leave their base limits intact. The separate agent, test and profiling targets are outside these counts. [Makefile](https://github.com/open-telemetry/opentelemetry-demo/blob/2f1422df0fc348e9302fc3a196af4df9244e60e7/Makefile#L314-L352) · [Extras](https://github.com/open-telemetry/opentelemetry-demo/blob/2f1422df0fc348e9302fc3a196af4df9244e60e7/compose.extras.yaml)

| Compose source | Services grouped by declared `deploy.resources.limits.memory` |
|---|---|
| [Core](https://github.com/open-telemetry/opentelemetry-demo/blob/2f1422df0fc348e9302fc3a196af4df9244e60e7/compose.yaml) | 20M each for checkout, currency, product-catalog, shipping, valkey-cart. 40M quote. 75M flagd. 80M astronomy-db. 90M frontend-proxy. 100M each for email and telemetry-docs. 120M image-provider. 140M payment. 160M cart. 200M flagd-ui. 250M frontend. 300M ad. 400M otel-collector. 500M recommendation. 1500M load-generator. |
| [Observability](https://github.com/open-telemetry/opentelemetry-demo/blob/2f1422df0fc348e9302fc3a196af4df9244e60e7/compose.observability.yaml) | 65M opamp-server. 200M prometheus. 500M grafana. 1G opensearch. 1200M jaeger. |
| [Full additions](https://github.com/open-telemetry/opentelemetry-demo/blob/2f1422df0fc348e9302fc3a196af4df9244e60e7/compose.full.yaml) | 250M accounting. 300M fraud-detection. 620M kafka. |

Caps permit burst usage. Actual enforcement and concurrent resident memory require a running engine. Verify only on a dedicated authorized machine with free disk above the reserve plus image and working space. Record the engine's `docker info --format '{{.MemTotal}}'`, `docker system df -v`, exact image digests and `docker compose config` for the selected files, excluding resolved secrets from retained output. On a clean isolated project start the minimal target, measure readiness, sample project-scoped `docker stats --no-stream` at five-second intervals through ten minutes under fixed load, report peak aggregate and last-minute median, VM RSS, memory pressure, swap delta and final disk delta. Stop only the dedicated fixtures. Abort on sustained pressure, exhaustion, unhealthy services or the agreed time limit. Until then use the in-process SDK and replay fixtures.

Chaos Mesh requires Kubernetes and introduces a privileged component. Keep it outside the laptop path. Evaluate OpenRCA and ITBench through the [dataset audit](DATASET_AUDIT.md) before any resource allocation. [Chaos Mesh architecture](https://chaos-mesh.org/docs/)
