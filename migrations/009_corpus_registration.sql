-- The local lab operator owns this receipt. Runtime logins receive no table grants.
SET LOCAL ROLE aegis_owner;
CREATE TABLE aegis.corpus_registration (
    tenant_id uuid NOT NULL, resource_id uuid NOT NULL, source_id uuid NOT NULL,
    corpus_sha256 aegis.sha256_hex NOT NULL, actor name NOT NULL DEFAULT session_user,
    registered_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(tenant_id,resource_id,source_id,corpus_sha256)
);
ALTER TABLE aegis.corpus_registration ENABLE ROW LEVEL SECURITY;
ALTER TABLE aegis.corpus_registration FORCE ROW LEVEL SECURITY;
RESET ROLE;
