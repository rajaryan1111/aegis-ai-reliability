-- The offline worker may reserve and consume one registered trigger read.
DO $role$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='aegis_worker') THEN
        CREATE ROLE aegis_worker NOLOGIN IN ROLE aegis_reader;
    ELSIF EXISTS (SELECT FROM pg_roles WHERE rolname='aegis_worker' AND
         (rolcanlogin OR rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication))
         OR NOT pg_has_role('aegis_worker','aegis_reader','USAGE') THEN
        RAISE EXCEPTION 'incompatible worker role';
    END IF;
END
$role$;
SET LOCAL ROLE aegis_owner;
SET LOCAL search_path = pg_catalog, aegis;
CREATE TABLE aegis.investigation (
    tenant_id uuid NOT NULL, resource_id uuid NOT NULL, source_id uuid NOT NULL,
    case_id uuid NOT NULL, incident_id uuid NOT NULL, incident_revision integer NOT NULL,
    run_id uuid NOT NULL DEFAULT gen_random_uuid(),
    profile text NOT NULL DEFAULT 'offline-trigger-v1' CHECK(profile='offline-trigger-v1'),
    state text NOT NULL DEFAULT 'ready' CHECK(state IN ('ready','reading','observed','expired','budget_exhausted')),
    reads integer NOT NULL DEFAULT 0 CHECK(reads BETWEEN 0 AND 2),
    deadline timestamptz NOT NULL DEFAULT clock_timestamp()+interval '90 seconds',
    lease_owner uuid, lease_until timestamptz, evidence jsonb,
    CHECK ((state='reading')=(lease_until IS NOT NULL) AND (lease_until IS NULL)=(lease_owner IS NULL)),
    CHECK ((state='observed')=(evidence IS NOT NULL)),
    PRIMARY KEY(tenant_id,run_id), UNIQUE(tenant_id,incident_id,incident_revision),
    FOREIGN KEY(tenant_id,incident_id) REFERENCES aegis.incident(tenant_id,incident_id),
    FOREIGN KEY(tenant_id,resource_id,source_id,case_id) REFERENCES aegis.case_manifest(tenant_id,resource_id,source_id,case_id)
);
ALTER TABLE aegis.investigation ENABLE ROW LEVEL SECURITY;
ALTER TABLE aegis.investigation FORCE ROW LEVEL SECURITY;
CREATE POLICY investigation_scope ON aegis.investigation
    USING ((tenant_id,resource_id,source_id) IN
        (SELECT tenant_id,resource_id,source_id FROM aegis.identity_scope() WHERE authority IN ('reader','ingestor')));
-- Count across resource scopes without exposing their runs to another login.
CREATE TABLE aegis.run_slot (
    tenant_id uuid NOT NULL, slot smallint NOT NULL CHECK(slot IN (1,2)),
    run_id uuid NOT NULL, deadline timestamptz NOT NULL,
    PRIMARY KEY(tenant_id,slot), UNIQUE(tenant_id,run_id),
    FOREIGN KEY(tenant_id,run_id) REFERENCES aegis.investigation(tenant_id,run_id)
);
ALTER TABLE aegis.run_slot ENABLE ROW LEVEL SECURITY;
ALTER TABLE aegis.run_slot FORCE ROW LEVEL SECURITY;
CREATE POLICY slot_tenant ON aegis.run_slot USING (
    tenant_id IN (SELECT tenant_id FROM aegis.identity_scope() WHERE authority IN ('reader','ingestor'))
);
CREATE FUNCTION aegis.begin_investigation(p_incident uuid,p_revision integer) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE i aegis.incident%ROWTYPE; key uuid; chosen_slot smallint; expires timestamptz;
BEGIN
    SELECT * INTO i FROM aegis.incident WHERE incident_id=p_incident;
    IF NOT FOUND THEN RAISE EXCEPTION 'denied' USING ERRCODE='42501'; END IF;
    IF i.revision IS DISTINCT FROM p_revision OR i.state<>'open' THEN
        RAISE EXCEPTION 'incident revision conflict' USING ERRCODE='AE001';
    END IF;
    -- Serialize active capacity and natural-key replays for this tenant.
    PERFORM pg_advisory_xact_lock(hashtextextended(i.tenant_id::text, 507));
    SELECT run_id INTO key FROM aegis.investigation
        WHERE tenant_id=i.tenant_id AND incident_id=i.incident_id AND incident_revision=p_revision;
    IF FOUND THEN RETURN key; END IF;
    DELETE FROM aegis.run_slot WHERE tenant_id=i.tenant_id AND deadline<=clock_timestamp();
    SELECT n INTO chosen_slot FROM generate_series(1,2) n WHERE NOT EXISTS (
        SELECT FROM aegis.run_slot s WHERE s.tenant_id=i.tenant_id AND s.slot=n) ORDER BY n LIMIT 1;
    IF NOT FOUND THEN RAISE EXCEPTION 'run capacity' USING ERRCODE='AE002'; END IF;
    INSERT INTO aegis.investigation(tenant_id,resource_id,source_id,case_id,incident_id,incident_revision)
        VALUES(i.tenant_id,i.resource_id,i.source_id,i.case_id,i.incident_id,p_revision) RETURNING run_id,deadline INTO key,expires;
    INSERT INTO aegis.run_slot VALUES(i.tenant_id,chosen_slot,key,expires);
    PERFORM aegis.append_audit(i.case_id,'run.opened');
    RETURN key;
END
$$;
CREATE FUNCTION aegis.step_trigger_read(p_run uuid,p_owner uuid,p_fence integer) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE r aegis.investigation%ROWTYPE; now_at timestamptz; next_state text;
    receipt jsonb;
BEGIN
    SELECT * INTO r FROM aegis.investigation WHERE run_id=p_run FOR UPDATE;
    IF NOT FOUND OR p_owner IS NULL THEN RAISE EXCEPTION 'denied' USING ERRCODE='42501'; END IF;
    IF r.state NOT IN ('ready','reading') THEN RETURN NULL; END IF;
    now_at := clock_timestamp();
    IF now_at >= r.deadline THEN next_state := 'expired';
    ELSIF p_fence IS NULL THEN
        IF r.lease_until > now_at THEN RETURN NULL; END IF;
        IF r.reads < 2 THEN
            UPDATE aegis.investigation SET state='reading',reads=reads+1,
                lease_owner=p_owner,lease_until=least(deadline,now_at+interval '10 seconds')
                WHERE tenant_id=r.tenant_id AND run_id=r.run_id;
            PERFORM aegis.append_audit(r.case_id,'read.reserved');
            RETURN r.reads+1;
        END IF;
        next_state := 'budget_exhausted';
    ELSE
        IF r.state<>'reading' OR r.reads<>p_fence OR r.lease_owner IS DISTINCT FROM p_owner
            OR now_at>=r.lease_until THEN RETURN NULL; END IF;
        -- The caller supplies no evidence, score, label or verdict.
        SELECT jsonb_build_object('service',i.service,'latency_ms',i.latency_ms,'sample_count',i.sample_count,
            'cutoff',i.cutoff,'detector',i.detector,'observation_sha256',m.observation_sha256)
            INTO STRICT receipt FROM aegis.incident i JOIN aegis.case_manifest m USING(tenant_id,resource_id,source_id,case_id)
            WHERE i.tenant_id=r.tenant_id AND i.incident_id=r.incident_id AND i.revision=r.incident_revision AND i.state='open';
        next_state := 'observed';
    END IF;
    UPDATE aegis.investigation SET state=next_state,evidence=receipt,lease_owner=NULL,lease_until=NULL
        WHERE tenant_id=r.tenant_id AND run_id=r.run_id;
    DELETE FROM aegis.run_slot WHERE tenant_id=r.tenant_id AND run_id=r.run_id;
    PERFORM aegis.append_audit(r.case_id,CASE WHEN next_state='observed' THEN 'read.observed' ELSE 'run.'||next_state END);
    IF next_state='observed' THEN RETURN r.reads; END IF;
    RETURN NULL;
END
$$;
REVOKE ALL ON FUNCTION aegis.begin_investigation(uuid,integer),aegis.step_trigger_read(uuid,uuid,integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION aegis.begin_investigation(uuid,integer) TO aegis_ingestor;
GRANT EXECUTE ON FUNCTION aegis.step_trigger_read(uuid,uuid,integer) TO aegis_worker;
GRANT SELECT (run_id,incident_id,incident_revision,profile,state,reads,deadline,evidence)
    ON aegis.investigation TO aegis_reader,aegis_ingestor;
RESET ROLE;
