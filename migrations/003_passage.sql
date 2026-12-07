-- Operators load only reviewed, scoped runbook revisions. Runtime roles can
-- resolve passages exclusively through the incident-bound projection below.
SET LOCAL ROLE aegis_owner;
SET LOCAL search_path = pg_catalog, aegis;
CREATE TABLE aegis.passage (
    tenant_id uuid NOT NULL, resource_id uuid NOT NULL, source_id uuid NOT NULL,
    passage_id uuid NOT NULL DEFAULT gen_random_uuid(), document_id uuid NOT NULL,
    revision integer NOT NULL CHECK (revision > 0),
    body text NOT NULL CHECK (octet_length(body) BETWEEN 1 AND 8192),
    offset_start integer NOT NULL CHECK (offset_start >= 0),
    acquired_at timestamptz NOT NULL, valid_from timestamptz NOT NULL,
    valid_until timestamptz NOT NULL CHECK (valid_until > valid_from),
    revoked_at timestamptz,
    PRIMARY KEY (tenant_id,passage_id),
    UNIQUE (tenant_id,resource_id,source_id,document_id,revision,offset_start)
);
ALTER TABLE aegis.passage ENABLE ROW LEVEL SECURITY;
ALTER TABLE aegis.passage FORCE ROW LEVEL SECURITY;
CREATE POLICY passage_scope ON aegis.passage FOR SELECT USING (
    revoked_at IS NULL AND (tenant_id,resource_id,source_id) IN
    (SELECT tenant_id,resource_id,source_id FROM aegis.identity_scope()
     WHERE authority IN ('reader','ingestor'))
);

CREATE FUNCTION aegis.visible_passages(p_incident uuid, p_passage uuid)
RETURNS TABLE(passage_id uuid,document_id uuid,revision integer,body text,
    offset_start integer,offset_end integer,content_sha256 text,
    acquired_at timestamptz,valid_from timestamptz,valid_until timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    WITH envelope AS (
        SELECT i.tenant_id,i.resource_id,i.source_id,
            CASE WHEN i.cutoff + interval '15 seconds' <= (m.snapshot->>'window_end')::timestamptz
                 THEN i.cutoff + interval '15 seconds' ELSE i.cutoff END AS decision_time
        FROM aegis.incident i JOIN aegis.case_manifest m
            USING (tenant_id,resource_id,source_id,case_id)
        WHERE i.incident_id=p_incident AND i.state='open'
    )
    SELECT p.passage_id,p.document_id,p.revision,p.body,p.offset_start,
        p.offset_start+octet_length(p.body),encode(sha256(convert_to(p.body,'UTF8')),'hex'),
        p.acquired_at,p.valid_from,p.valid_until
    FROM envelope e JOIN aegis.passage p USING (tenant_id,resource_id,source_id)
    WHERE (p_passage IS NULL OR p.passage_id=p_passage)
        AND p.acquired_at<=e.decision_time AND p.valid_from<=e.decision_time
        AND e.decision_time<p.valid_until AND p.revoked_at IS NULL
    ORDER BY p.passage_id LIMIT 501
$$;
REVOKE ALL ON FUNCTION aegis.visible_passages(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION aegis.visible_passages(uuid,uuid) TO aegis_reader,aegis_ingestor;
RESET ROLE;
