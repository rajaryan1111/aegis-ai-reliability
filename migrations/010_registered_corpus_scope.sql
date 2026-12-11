-- Readers can check a registration only in their current tenant/resource/source.
SET LOCAL ROLE aegis_owner;
CREATE POLICY registered_scope ON aegis.corpus_registration FOR SELECT TO aegis_owner
    USING ((tenant_id,resource_id,source_id) IN
        (SELECT tenant_id,resource_id,source_id FROM aegis.identity_scope() WHERE authority='reader'));
CREATE VIEW aegis.registered_corpus_scope WITH (security_barrier=true) AS
    SELECT tenant_id,resource_id,source_id,corpus_sha256 FROM aegis.corpus_registration;
GRANT SELECT ON aegis.registered_corpus_scope TO aegis_reader;
RESET ROLE;
