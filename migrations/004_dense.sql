-- Optional local profile. Requires the verified pgvector 0.8.7 installation.
CREATE SCHEMA aegis_vector AUTHORIZATION aegis_owner;
REVOKE ALL ON SCHEMA aegis_vector FROM PUBLIC;
CREATE EXTENSION vector WITH SCHEMA aegis_vector VERSION '0.8.7';
SET LOCAL ROLE aegis_owner;
SET LOCAL search_path = pg_catalog, aegis;
CREATE TABLE aegis.passage_vector (
    tenant_id uuid NOT NULL, passage_id uuid NOT NULL,
    content_sha256 aegis.sha256_hex NOT NULL,
    model_sha256 aegis.sha256_hex NOT NULL CHECK (
        model_sha256='53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db'),
    embedding aegis_vector.vector(384) NOT NULL
        CHECK (abs(aegis_vector.vector_norm(embedding)-1)<0.00001),
    PRIMARY KEY(tenant_id,passage_id),
    FOREIGN KEY(tenant_id,passage_id) REFERENCES aegis.passage(tenant_id,passage_id)
);
ALTER TABLE aegis.passage_vector ENABLE ROW LEVEL SECURITY;
ALTER TABLE aegis.passage_vector FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped_vector ON aegis.passage_vector FOR SELECT USING (
    EXISTS (SELECT FROM aegis.passage p
        WHERE p.tenant_id=passage_vector.tenant_id AND p.passage_id=passage_vector.passage_id)
);
CREATE FUNCTION aegis.nearest_passages(p_incident uuid, p_query text)
RETURNS TABLE(passage_id uuid, distance double precision)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    WITH allowed AS MATERIALIZED (
        SELECT p.passage_id,v.embedding FROM aegis.visible_passages(p_incident,NULL) p
        JOIN aegis.passage_vector v ON v.passage_id=p.passage_id AND v.content_sha256=p.content_sha256
        JOIN aegis.identity_scope() s ON s.tenant_id=v.tenant_id
    )
    SELECT a.passage_id, a.embedding OPERATOR(aegis_vector.<=>) p_query::aegis_vector.vector(384) AS distance
    FROM allowed a ORDER BY distance,a.passage_id LIMIT 20
$$;
REVOKE ALL ON FUNCTION aegis.nearest_passages(uuid,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION aegis.nearest_passages(uuid,text) TO aegis_reader,aegis_ingestor;
RESET ROLE;
