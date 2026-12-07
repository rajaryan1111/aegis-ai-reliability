# Native foundation implementation plan

P1 uses a disposable native PostgreSQL cluster for acceptance and a persistent local cluster for the operator. The API accepts registered fixture handles. Tenant and resource scope come from restricted database sessions. Keep labels in an independent evaluation boundary.

- [x] Create the Python 3.12 lock and a socket-only, password-authenticated lab. Rehearse a fresh migration and restart.
- [x] Validate owned fixture bytes and provenance, normalize observations with masks, verify immutable partitions and reject conflicts. T01/T02.
- [x] Exercise migrations and durable, atomic ingestion under non-owner logins. Test concurrent replay, denied writes, label isolation and audit rollback. T09/T14.
- [x] Drive the API through real sessions, reject unregistered input and check logs for canaries. T01/T09/T18.
- [x] Run a clean locked install, integration tests, static/security checks and resource measurements. Update scope and traceability with the results. Advance only after the gate.
