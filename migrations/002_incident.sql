-- One first-breach incident per immutable case and detector revision.
SET LOCAL ROLE aegis_owner;
SET LOCAL search_path = pg_catalog, aegis;
CREATE TABLE aegis.incident (
    tenant_id uuid NOT NULL, resource_id uuid NOT NULL, source_id uuid NOT NULL,
    case_id uuid NOT NULL, incident_id uuid NOT NULL DEFAULT gen_random_uuid(),
    revision integer NOT NULL DEFAULT 1 CHECK (revision = 1),
    state text NOT NULL DEFAULT 'open' CHECK (state = 'open'),
    detector text NOT NULL DEFAULT 'latency-70-v1' CHECK (detector = 'latency-70-v1'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    cutoff timestamptz NOT NULL, service text NOT NULL CHECK (service ~ '^[a-z][a-z0-9-]{0,63}$'),
    latency_ms double precision NOT NULL CHECK (latency_ms > 70 AND latency_ms < 'Infinity'),
    sample_count integer NOT NULL CHECK (sample_count BETWEEN 1 AND 10000),
    PRIMARY KEY (tenant_id,incident_id), UNIQUE (tenant_id,case_id,detector),
    FOREIGN KEY (tenant_id,resource_id,source_id,case_id)
        REFERENCES aegis.case_manifest (tenant_id,resource_id,source_id,case_id)
);
CREATE INDEX incident_timeline ON aegis.incident (tenant_id,state,created_at,incident_id);
ALTER TABLE aegis.incident ENABLE ROW LEVEL SECURITY;
ALTER TABLE aegis.incident FORCE ROW LEVEL SECURITY;
CREATE POLICY incident_scope ON aegis.incident
    USING ((tenant_id,resource_id,source_id) IN
        (SELECT tenant_id,resource_id,source_id FROM aegis.identity_scope()
         WHERE authority IN ('reader','ingestor')));

CREATE FUNCTION aegis.open_incident(p_case uuid,p_cut timestamptz,p_service text,
    p_mean double precision,p_count integer) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    m aegis.case_manifest%ROWTYPE;
    item aegis.incident%ROWTYPE;
    window_start timestamptz;
BEGIN
    SELECT c.* INTO m FROM aegis.case_manifest c
        JOIN aegis.identity_scope() s USING (tenant_id,resource_id,source_id)
        WHERE c.case_id=p_case AND s.authority='ingestor';
    IF NOT FOUND THEN
        RAISE EXCEPTION 'denied' USING ERRCODE='42501';
    END IF;
    window_start := (m.snapshot->>'window_start')::timestamptz;
    IF (p_cut BETWEEN window_start + interval '60 seconds' AND (m.snapshot->>'window_end')::timestamptz
        AND mod(extract(epoch FROM p_cut-window_start),15)=0
        AND m.snapshot->>'availability_basis' IN ('simulated','measured')
        AND EXISTS (SELECT FROM jsonb_array_elements(m.snapshot->'channels') channel
            WHERE channel->>'service'=p_service AND channel->>'metric'='latency'
              AND (channel->>'row_count')::integer >= p_count)) IS NOT TRUE THEN
        RAISE EXCEPTION 'invalid incident evidence' USING ERRCODE='23514';
    END IF;
    INSERT INTO aegis.incident(tenant_id,resource_id,source_id,case_id,cutoff,service,latency_ms,sample_count)
        VALUES(m.tenant_id,m.resource_id,m.source_id,p_case,p_cut,p_service,p_mean,p_count)
        ON CONFLICT (tenant_id,case_id,detector) DO NOTHING RETURNING * INTO item;
    IF FOUND THEN
        PERFORM aegis.append_audit(p_case,'incident.opened');
    ELSE
        SELECT * INTO STRICT item FROM aegis.incident
            WHERE tenant_id=m.tenant_id AND case_id=p_case AND detector='latency-70-v1';
        IF (item.cutoff,item.service,item.latency_ms,item.sample_count)
            IS DISTINCT FROM (p_cut,p_service,p_mean,p_count) THEN
            RAISE EXCEPTION 'incident conflict' USING ERRCODE='AE001';
        END IF;
    END IF;
    RETURN item.incident_id;
END
$$;
REVOKE ALL ON FUNCTION aegis.open_incident(uuid,timestamptz,text,double precision,integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION aegis.open_incident(uuid,timestamptz,text,double precision,integer) TO aegis_ingestor;
GRANT SELECT ON aegis.incident TO aegis_reader,aegis_ingestor;
RESET ROLE;
