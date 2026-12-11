# Scoped evidence filters

From this directory run `npm ci --ignore-scripts` and `npm run build` before starting the local viewer. TypeScript checks the React source and esbuild emits the offline bundle in dist. The viewer reads it once at startup and serves those bytes to authenticated viewers with a matching script hash. Filtering operates on the current scoped evidence tables in browser memory. The server-rendered view also works without a bundle or JavaScript.

Use `AEGIS_TEST_REACT=1` together with the existing Chrome and Playwright test settings to verify keyboard filtering and clearing.
