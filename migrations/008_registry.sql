SET LOCAL ROLE aegis_owner;
SET LOCAL search_path = pg_catalog,aegis;
ALTER TABLE aegis.investigation DROP CONSTRAINT investigation_profile_check,
    ADD CHECK(profile IN ('offline-trigger-v1','offline-evidence-v2')),
    ADD COLUMN registry_next text CHECK(profile='offline-evidence-v2' AND registry_next IN
        ('read_window','find_passages','read_evidence') OR registry_next IS NULL);
ALTER TABLE aegis.run_request DROP CONSTRAINT run_request_profile_check,
    ADD CHECK(profile IN ('offline-trigger-v1','offline-evidence-v2'));
ALTER TABLE aegis.offline_report DROP CONSTRAINT offline_report_graph_version_check,
    ADD CHECK(graph_version IN ('offline-trigger-graph.v1','offline-evidence-graph.v2'));
CREATE TABLE aegis.registry_read (
    tenant_id uuid NOT NULL,run_id uuid NOT NULL,tool text NOT NULL CHECK(tool IN ('read_window','find_passages','read_evidence')),
    fence uuid NOT NULL DEFAULT gen_random_uuid(),lease_until timestamptz NOT NULL,
    outcome text CHECK(outcome IN ('ok','unavailable')),receipt_sha256 aegis.sha256_hex,evidence_ref uuid,
    PRIMARY KEY(tenant_id,run_id,tool),
    FOREIGN KEY(tenant_id,run_id) REFERENCES aegis.investigation(tenant_id,run_id),
    CHECK ((outcome IS NOT DISTINCT FROM 'ok')=(receipt_sha256 IS NOT NULL)),
    CHECK (evidence_ref IS NULL OR (tool='find_passages' AND receipt_sha256 IS NOT NULL))
);
ALTER TABLE aegis.registry_read ENABLE ROW LEVEL SECURITY;
ALTER TABLE aegis.registry_read FORCE ROW LEVEL SECURITY;
CREATE POLICY registry_scope ON aegis.registry_read USING (
    (tenant_id,run_id) IN (SELECT tenant_id,run_id FROM aegis.investigation)
);
GRANT SELECT(tenant_id,run_id,tool) ON aegis.registry_read TO aegis_reader,aegis_ingestor;
CREATE OR REPLACE FUNCTION aegis.submit_run(p_incident uuid,p_revision integer,p_profile text,p_key aegis.sha256_hex)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE i aegis.incident%ROWTYPE; existing aegis.run_request%ROWTYPE; key uuid; response jsonb; prior aegis.investigation%ROWTYPE;
BEGIN
    SELECT * INTO i FROM aegis.incident WHERE incident_id=p_incident;
    IF NOT FOUND THEN RETURN NULL; END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended(i.tenant_id::text,507));
    SELECT * INTO existing FROM aegis.run_request WHERE tenant_id=i.tenant_id AND actor=session_user AND key_sha256=p_key;
    IF FOUND THEN
        IF (existing.incident_id,existing.expected_revision,existing.profile)
            IS DISTINCT FROM (p_incident,p_revision,p_profile) THEN
            RAISE EXCEPTION 'key conflict' USING ERRCODE='AE001';
        END IF;
        RETURN existing.receipt;
    END IF;
    SELECT * INTO prior FROM aegis.investigation
        WHERE tenant_id=i.tenant_id AND incident_id=p_incident AND incident_revision=i.revision FOR UPDATE;
    IF p_profile IS NULL OR p_profile NOT IN ('offline-trigger-v1','offline-evidence-v2')
        OR prior.profile<>p_profile OR p_revision IS DISTINCT FROM i.revision
        OR prior.reads>0 OR prior.state<>'ready' OR prior.deadline<=clock_timestamp() THEN
        RAISE EXCEPTION 'stale or unsupported request' USING ERRCODE='AE001';
    END IF;
    IF (SELECT count(*) FROM aegis.run_request WHERE tenant_id=i.tenant_id AND actor=session_user
        AND requested_at>clock_timestamp()-interval '1 minute')>=5 THEN
        RAISE EXCEPTION 'request rate' USING ERRCODE='AE002';
    END IF;
    key := aegis.begin_investigation(p_incident,p_revision);
    IF prior.run_id IS NULL AND p_profile='offline-evidence-v2' THEN
        UPDATE aegis.investigation SET profile=p_profile,registry_next='read_window'
            WHERE tenant_id=i.tenant_id AND run_id=key;
    END IF;
    response := jsonb_build_object('run_id',key,'status_url','/v1/runs/'||key::text,
        'budget',jsonb_build_object('model_requests',0,'read_attempts',CASE WHEN p_profile='offline-evidence-v2' THEN 5 ELSE 2 END,'deadline_seconds',90));
    INSERT INTO aegis.run_request(tenant_id,resource_id,source_id,actor,key_sha256,incident_id,expected_revision,profile,run_id,receipt)
        VALUES(i.tenant_id,i.resource_id,i.source_id,session_user,p_key,p_incident,p_revision,p_profile,key,response)
        ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN RAISE EXCEPTION 'key conflict' USING ERRCODE='AE001'; END IF;
    RETURN response;
END
$$;
CREATE FUNCTION aegis.registry_step(p_run uuid,p_tool text,p_fence uuid,p_digest aegis.sha256_hex,p_ref uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE r aegis.investigation%ROWTYPE; op aegis.registry_read%ROWTYPE; next_tool text;
    result text; observed_at timestamptz;
BEGIN
    SELECT * INTO r FROM aegis.investigation WHERE run_id=p_run FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'denied' USING ERRCODE='42501'; END IF;
    IF r.profile<>'offline-evidence-v2' OR r.state<>'observed' OR p_tool IS NULL
        OR p_tool NOT IN ('read_window','find_passages','read_evidence') THEN
        RAISE EXCEPTION 'invalid checkpoint' USING ERRCODE='AE001';
    END IF;
    observed_at := clock_timestamp();
    IF r.deadline<=observed_at OR EXISTS (SELECT FROM aegis.offline_report
        WHERE tenant_id=r.tenant_id AND run_id=p_run) THEN RETURN '{"state":"unavailable"}'; END IF;
    SELECT * INTO op FROM aegis.registry_read WHERE tenant_id=r.tenant_id AND run_id=p_run AND tool=p_tool;
    IF op.outcome IS NOT NULL THEN
        RETURN jsonb_build_object('state',op.outcome,'evidence_ref',op.evidence_ref);
    END IF;
    IF r.registry_next IS DISTINCT FROM p_tool THEN
        RAISE EXCEPTION 'out of sequence' USING ERRCODE='AE001';
    END IF;
    IF op.fence IS NULL THEN
        IF p_fence IS NOT NULL OR p_digest IS NOT NULL OR p_ref IS NOT NULL THEN
            RAISE EXCEPTION 'invalid reservation' USING ERRCODE='AE001';
        END IF;
        INSERT INTO aegis.registry_read(tenant_id,run_id,tool,lease_until)
            VALUES(r.tenant_id,p_run,p_tool,least(r.deadline,observed_at+interval '10 seconds')) RETURNING * INTO op;
        PERFORM aegis.append_audit(r.case_id,'tool.reserved');
        RETURN jsonb_build_object('state','reserved','fence',op.fence,
            'seconds',extract(epoch FROM op.lease_until-observed_at));
    END IF;
    IF op.lease_until>observed_at THEN
        IF p_fence IS DISTINCT FROM op.fence THEN RETURN '{"state":"busy"}'; END IF;
        IF p_ref IS NOT NULL AND (p_tool<>'find_passages' OR p_digest IS NULL) THEN
            RAISE EXCEPTION 'invalid receipt' USING ERRCODE='AE001';
        END IF;
        IF p_ref IS NOT NULL AND NOT EXISTS (SELECT FROM aegis.visible_passages(r.incident_id,p_ref)) THEN
            p_digest := NULL;
        END IF;
        IF p_digest IS NOT NULL AND clock_timestamp()<least(op.lease_until,r.deadline) THEN
            result := 'ok';
            next_tool := CASE WHEN p_tool='read_window' THEN 'find_passages'
                WHEN p_tool='find_passages' AND p_ref IS NOT NULL THEN 'read_evidence' END;
        END IF;
    END IF;
    result := coalesce(result,'unavailable');
    UPDATE aegis.registry_read SET outcome=result,
        receipt_sha256=CASE WHEN result='ok' THEN p_digest END,
        evidence_ref=CASE WHEN result='ok' THEN p_ref END
        WHERE tenant_id=r.tenant_id AND run_id=p_run AND tool=p_tool;
    UPDATE aegis.investigation SET registry_next=next_tool WHERE tenant_id=r.tenant_id AND run_id=p_run;
    PERFORM aegis.append_audit(r.case_id,'tool.'||result);
    RETURN jsonb_build_object('state',result,'evidence_ref',CASE WHEN result='ok' THEN p_ref END);
END
$$;
REVOKE ALL ON FUNCTION aegis.registry_step(uuid,text,uuid,aegis.sha256_hex,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION aegis.registry_step(uuid,text,uuid,aegis.sha256_hex,uuid) TO aegis_worker;
CREATE OR REPLACE FUNCTION aegis.close_offline_report(p_run uuid,p_observation text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE r aegis.investigation%ROWTYPE;
BEGIN
    SELECT * INTO r FROM aegis.investigation WHERE run_id=p_run FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'denied' USING ERRCODE='42501'; END IF;
    IF EXISTS(SELECT FROM aegis.offline_report WHERE tenant_id=r.tenant_id AND run_id=p_run) THEN RETURN; END IF;
    IF (r.registry_next IS NOT NULL AND r.deadline>clock_timestamp()) OR r.state <> 'observed' OR p_observation NOT IN ('supported','abstained') OR p_observation IS NULL THEN
        RAISE EXCEPTION 'invalid checkpoint' USING ERRCODE='AE001';
    END IF;
    IF r.registry_next IS NOT NULL THEN
        UPDATE aegis.registry_read SET outcome='unavailable'
            WHERE tenant_id=r.tenant_id AND run_id=p_run AND outcome IS NULL;
        IF FOUND THEN PERFORM aegis.append_audit(r.case_id,'tool.unavailable'); END IF;
        UPDATE aegis.investigation SET registry_next=NULL WHERE tenant_id=r.tenant_id AND run_id=p_run;
    END IF;
    INSERT INTO aegis.offline_report(tenant_id,resource_id,source_id,run_id,graph_version,observation)
        VALUES(r.tenant_id,r.resource_id,r.source_id,p_run,
            CASE WHEN r.profile='offline-evidence-v2' THEN 'offline-evidence-graph.v2' ELSE 'offline-trigger-graph.v1' END,
            CASE WHEN r.deadline<=clock_timestamp() THEN 'abstained' ELSE p_observation END);
    PERFORM aegis.append_audit(r.case_id,'incident.reported');
END
$$;
RESET ROLE;
