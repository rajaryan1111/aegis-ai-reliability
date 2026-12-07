SET LOCAL ROLE aegis_owner;
SET LOCAL search_path = pg_catalog,aegis;
CREATE TABLE aegis.run_request (
    tenant_id uuid NOT NULL, resource_id uuid NOT NULL, source_id uuid NOT NULL,
    actor name NOT NULL, key_sha256 aegis.sha256_hex NOT NULL, incident_id uuid NOT NULL,
    expected_revision integer NOT NULL, profile text NOT NULL CHECK(profile='offline-trigger-v1'),
    run_id uuid NOT NULL, receipt jsonb NOT NULL, requested_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(tenant_id,actor,key_sha256),
    FOREIGN KEY(tenant_id,run_id) REFERENCES aegis.investigation(tenant_id,run_id)
);
CREATE INDEX run_request_rate ON aegis.run_request(tenant_id,actor,requested_at);
ALTER TABLE aegis.run_request ENABLE ROW LEVEL SECURITY;
ALTER TABLE aegis.run_request FORCE ROW LEVEL SECURITY;
CREATE POLICY request_actor ON aegis.run_request USING (
    actor=session_user AND (tenant_id,resource_id,source_id) IN
    (SELECT tenant_id,resource_id,source_id FROM aegis.identity_scope() WHERE authority='ingestor')
);
CREATE FUNCTION aegis.submit_run(p_incident uuid,p_revision integer,p_profile text,p_key aegis.sha256_hex)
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
    IF p_profile IS DISTINCT FROM 'offline-trigger-v1' OR p_revision IS DISTINCT FROM i.revision
        OR prior.reads>0 OR prior.state<>'ready' OR prior.deadline<=clock_timestamp() THEN
        RAISE EXCEPTION 'stale or unsupported request' USING ERRCODE='AE001';
    END IF;
    IF (SELECT count(*) FROM aegis.run_request WHERE tenant_id=i.tenant_id AND actor=session_user
        AND requested_at>clock_timestamp()-interval '1 minute')>=5 THEN
        RAISE EXCEPTION 'request rate' USING ERRCODE='AE002';
    END IF;
    key := aegis.begin_investigation(p_incident,p_revision);
    response := jsonb_build_object('run_id',key,'status_url','/v1/runs/'||key::text,
        'budget',jsonb_build_object('model_requests',0,'read_attempts',2,'deadline_seconds',90));
    INSERT INTO aegis.run_request(tenant_id,resource_id,source_id,actor,key_sha256,incident_id,expected_revision,profile,run_id,receipt)
        VALUES(i.tenant_id,i.resource_id,i.source_id,session_user,p_key,p_incident,p_revision,p_profile,key,response)
        ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN RAISE EXCEPTION 'key conflict' USING ERRCODE='AE001'; END IF;
    RETURN response;
END
$$;
REVOKE ALL ON FUNCTION aegis.submit_run(uuid,integer,text,aegis.sha256_hex) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION aegis.submit_run(uuid,integer,text,aegis.sha256_hex) TO aegis_ingestor;

-- Retain the slot between observing the trigger and finishing verification.
CREATE FUNCTION aegis.hold_observed_slot() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,pg_temp AS $$
BEGIN
    IF OLD.deadline>clock_timestamp() AND EXISTS (
        SELECT FROM aegis.investigation WHERE tenant_id=OLD.tenant_id AND run_id=OLD.run_id AND state='observed')
        AND NOT EXISTS (SELECT FROM aegis.offline_report WHERE tenant_id=OLD.tenant_id AND run_id=OLD.run_id) THEN
        RETURN NULL;
    END IF;
    RETURN OLD;
END
$$;
CREATE TRIGGER hold_observed_slot BEFORE DELETE ON aegis.run_slot
    FOR EACH ROW EXECUTE FUNCTION aegis.hold_observed_slot();
CREATE FUNCTION aegis.release_report_slot() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,pg_temp AS $$
BEGIN
    DELETE FROM aegis.run_slot WHERE tenant_id=NEW.tenant_id AND run_id=NEW.run_id;
    RETURN NEW;
END
$$;
CREATE TRIGGER release_report_slot AFTER INSERT ON aegis.offline_report
    FOR EACH ROW EXECUTE FUNCTION aegis.release_report_slot();
RESET ROLE;
