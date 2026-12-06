# Framework compatibility · 6 December 2026

Use an explicit CPython 3.12 environment on Apple Silicon. The default interpreter here is 3.15.2. The 3.12 selection has direct evidence for the CPU and MPS pipeline, native vector search and persistent workflow probes. Startup of an integrated application remains open. [Host evidence](HARDWARE_AUDIT.md) · [Commands and results](../experiments/feasibility/README.md)

## Candidate pins and evidence

A fresh wheel-only resolution against PyPI on CPython 3.12 targeting `aarch64-apple-darwin` selected 76 distributions. The [request](../experiments/feasibility/framework-inputs.in) and [version snapshot](../experiments/feasibility/framework-resolution.txt) are research records. Re-resolve, hash and scan the final environment during implementation. The current stable candidates below reflect the observed compatible solve and upstream release channels. Separate package versions apply to server extensions and Python adapters.

| Component | Version | Evidence and remaining integration gate |
|---|---|---|
| [PostgreSQL](https://www.postgresql.org/support/versioning/) | Current major 19.0. Target 16.16, supported until 9 Nov 2028 | Native 16.16 Unix socket transaction and real extension query passed. Recheck migrations, isolation and restore on deployment targets. |
| [pgvector extension](https://github.com/pgvector/pgvector/tree/v0.8.7) | 0.8.7 | Upstream supports PG 13+. Built against 16.16, staged into an isolated Homebrew tree, loaded and queried. Verify image architecture and exact retrieval before any approximate index. |
| [pgvector Python](https://pypi.org/project/pgvector/) and [psycopg](https://pypi.org/project/psycopg/) | 0.5.1 and 3.3.9 | Resolved. Query used psql. Check vector registration, transactions, pool limits and type round trips. |
| [FastAPI](https://pypi.org/project/fastapi/) and [Pydantic](https://pypi.org/project/pydantic/) | 0.165.2 and 2.14.4 | Resolved with Starlette 1.10.0. Strict Pydantic tests ran separately under Python 3.11.15. Verify generated schema and real ASGI requests. |
| [LangGraph](https://pypi.org/project/langgraph/) | 1.2.25, checkpoint 4.3.2, SQLite 3.1.3, [Postgres adapter](https://pypi.org/project/langgraph-checkpoint-postgres/) 3.2.1 | SQLite persisted an interrupt across interpreter restarts. PostgreSQL checkpoint migration, isolation and duplicate resume protection await integration. [Persistence semantics](https://docs.langchain.com/oss/python/langgraph/persistence) |
| [DuckDB](https://pypi.org/project/duckdb/) | 2.0.1 | Wheel resolved. Check Parquet schema, timestamp units, memory and restricted file access on admitted partitions. |
| [MLflow](https://mlflow.org/docs/latest/ml/tracking/) | mlflow-skinny 3.18.0 | Stored and retrieved a run across processes using temporary opt-in legacy file storage. SQL backend, server, artifact authorization and promotion remain separate gates. |
| [OpenTelemetry](https://opentelemetry.io/docs/languages/python/) | SDK/API 1.46.1 resolved. SDK 1.45.2 exercised separately | In-memory linked spans and counter passed. Validate OTLP delivery, loss accounting, redaction and Collector receipt. |
| Local ML | NumPy 2.3.5, scikit-learn 1.9.1, PyTorch 2.14.1, sentence-transformers 6.1.0 | Existing compatible wheels and bundled Python ran separately from the backend. Preserve an independent ML environment until a joint lock and clean install are tested. [Model revision](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/c9745ed1d9f207416be6d2e6f8de32d1f16199bf) |

## Model routing decision

Ollama 0.40.14 declared tool support for the cached `qwen2.5-coder:1.5b`. The strict native path produced zero qualifying selections out of 50. A schema-constrained route envelope parsed 50/50 and selected 32/50 correctly, including zero of ten required abstentions. The two interfaces use different prompting and decoding. These fixtures provide no basis for autonomous tool dispatch. Accept only independently authorized, typed, bounded requests, retain a deterministic abstention path and expose no mutation capability to the model. [Per-case outcomes](../experiments/feasibility/routing-results.json) · [Ollama tools](https://docs.ollama.com/capabilities/tool-calling) · [Structured outputs](https://docs.ollama.com/capabilities/structured-outputs)

Only one local generation model was available. The original three-model comparison remains partial. For each additional preapproved candidate pin its digest and template, repeat both modes on the frozen fixture set, retain token-limit and parse failures, separately evaluate typed arguments and invalid targets, then evaluate held-out paraphrases and adversarial refusals. The generation test sent no hosted model requests. [Provider IDs, pricing and limits](../../docs/COST_AND_RESOURCE_BUDGET.md)

The default laptop workflow uses native tools, one sequential worker and replay. Docker VM and live profile validation remain blocked. Revisit the container path after the resource gate in the [hardware audit](HARDWARE_AUDIT.md).
