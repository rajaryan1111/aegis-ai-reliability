# Reproduce the private MVP study

Use the clean preregistration revision, the project's Python 3.12 models environment, and a new owner-private output directory outside Git. PRIVATE_PROTOCOL.md defines populations, cuts and budgets. Stage the pinned official runtime under `$runtime/runtime/llama-b13171`, its archive as `llama-b13171.tar.gz`, and the canonical JSON serialization of P3's fusion query rankings as `fusion-cache.json`. The freeze command checks the input pins. The owner-private local server key must be in `$runtime/server.key`. Never commit these artifacts.

Run the staged llama-server with the pinned GGUF and the following options: `--alias aegis-qwen --host 127.0.0.1 --port 19476 --offline --no-ui --no-ui-mcp-proxy --no-warmup -t 2 -ngl 0 -c 2048 -np 1 --api-key-file "$runtime/server.key"`. Check local health before proceeding. Use a fresh directory only for an explicitly authorized study.

```sh
set -eu
umask 077
for step in freeze prepare predict score; do
  "$python" -m research.experiments.p6.study "$step" "$runtime" "$study"
done
```

For verification of the original study reuse its sealed predictions. Recompute the score offline from its pinned design and prediction receipt. Never replace a failed response or unblind the evaluator's gold file during inference. Keep private results, replay and portfolio material out of Git.

To verify the sealed v1 results, run the following from the accepted checkout. Supply a new owner-private output filename. The verifier checks the model packets, recomputes the numerical score, rebuilds the passive replay from its registered publications and checks a temporary restore. No model server is needed.

```sh
"$python" -m research.experiments.p6.acceptance "$study" "$runtime/fixture-replay.md" \
  "$HOME/AEGIS-private/host-qualification" "$runtime/verified-portfolio.md"
```
