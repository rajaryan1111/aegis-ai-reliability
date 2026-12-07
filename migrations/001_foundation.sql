-- Run once per database in a transaction. Cluster-wide group roles may already
-- exist when a second database on the same PostgreSQL cluster is initialized.
DO $roles$
DECLARE role_name text;
BEGIN
    FOREACH role_name IN ARRAY ARRAY['aegis_owner','aegis_reader','aegis_ingestor','aegis_evaluator']
    LOOP
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = role_name) THEN
            EXECUTE format('CREATE ROLE %I NOLOGIN NOSUPERUSER NOBYPASSRLS', role_name);
        ELSIF EXISTS (SELECT FROM pg_roles WHERE rolname = role_name AND
            (rolcanlogin OR rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication)) THEN
            RAISE EXCEPTION 'incompatible existing AEGIS group role';
        END IF;
    END LOOP;
END
$roles$;

CREATE SCHEMA aegis AUTHORIZATION aegis_owner;
SET LOCAL ROLE aegis_owner;
SET LOCAL search_path = pg_catalog, aegis;
REVOKE ALL ON SCHEMA aegis FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE aegis_owner REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

CREATE TABLE aegis.principal_scope (
    login_name name PRIMARY KEY,
    tenant_id uuid NOT NULL,
    resource_id uuid NOT NULL,
    source_id uuid NOT NULL
);

-- SESSION_USER stays bound to the authenticated login across SET ROLE and
-- SECURITY DEFINER calls. Return no row for unknown, revoked or privileged users.
CREATE FUNCTION aegis.identity_scope()
RETURNS TABLE (tenant_id uuid, resource_id uuid, source_id uuid, authority text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT s.tenant_id, s.resource_id, s.source_id,
        CASE WHEN memberships.ingest THEN 'ingestor'
             WHEN memberships.read_only THEN 'reader'
             ELSE 'evaluator' END
    FROM aegis.principal_scope s
    JOIN pg_roles r ON r.rolname = s.login_name
    CROSS JOIN LATERAL (SELECT pg_has_role(r.oid, 'aegis_reader','USAGE') AS read_only,
        pg_has_role(r.oid, 'aegis_ingestor','USAGE') AS ingest,
        pg_has_role(r.oid, 'aegis_evaluator','USAGE') AS evaluate) memberships
    WHERE s.login_name = session_user AND r.rolcanlogin AND NOT r.rolsuper
      AND NOT r.rolbypassrls AND NOT r.rolcreaterole AND NOT r.rolcreatedb
      AND NOT r.rolreplication AND NOT pg_has_role(r.oid, 'aegis_owner','MEMBER')
      AND memberships.read_only::int + memberships.ingest::int + memberships.evaluate::int = 1
$$;

CREATE DOMAIN aegis.sha256_hex AS text CHECK (VALUE ~ '^[0-9a-f]{64}$');
CREATE TABLE aegis.case_manifest (
    tenant_id uuid NOT NULL, resource_id uuid NOT NULL, source_id uuid NOT NULL,
    case_id uuid NOT NULL DEFAULT gen_random_uuid(),
    external_case_id text NOT NULL CHECK (length(external_case_id) BETWEEN 1 AND 200),
    revision integer NOT NULL CHECK (revision > 0),
    manifest_sha256 aegis.sha256_hex NOT NULL, source_sha256 aegis.sha256_hex NOT NULL,
    observation_sha256 aegis.sha256_hex NOT NULL, partition_sha256 aegis.sha256_hex NOT NULL,
    partition_path text NOT NULL CHECK (partition_path = tenant_id::text || '/' || partition_sha256 || '.parquet'),
    manifest jsonb NOT NULL CHECK (jsonb_typeof(manifest) = 'object'),
    snapshot jsonb NOT NULL CHECK (jsonb_typeof(snapshot) = 'object'),
    PRIMARY KEY (tenant_id,case_id),
    UNIQUE (tenant_id,resource_id,source_id,case_id),
    CONSTRAINT case_source_revision UNIQUE (tenant_id,source_id,external_case_id,revision)
);

CREATE TABLE aegis.job (
    tenant_id uuid NOT NULL, resource_id uuid NOT NULL, source_id uuid NOT NULL,
    job_id uuid NOT NULL DEFAULT gen_random_uuid(), case_id uuid NOT NULL,
    state text NOT NULL DEFAULT 'ready' CHECK (state = 'ready'),
    PRIMARY KEY (tenant_id,job_id), UNIQUE (tenant_id,case_id),
    FOREIGN KEY (tenant_id,resource_id,source_id,case_id)
      REFERENCES aegis.case_manifest (tenant_id,resource_id,source_id,case_id)
);

CREATE TABLE aegis.sealed_label (
    tenant_id uuid NOT NULL, resource_id uuid NOT NULL, source_id uuid NOT NULL,
    case_id uuid NOT NULL, label jsonb NOT NULL CHECK (jsonb_typeof(label) = 'object'),
    PRIMARY KEY (tenant_id,case_id),
    FOREIGN KEY (tenant_id,resource_id,source_id,case_id)
      REFERENCES aegis.case_manifest (tenant_id,resource_id,source_id,case_id)
);

CREATE TABLE aegis.audit_head (
    tenant_id uuid PRIMARY KEY, sequence bigint NOT NULL DEFAULT 0,
    digest aegis.sha256_hex NOT NULL DEFAULT repeat('0',64)
);
CREATE TABLE aegis.audit_event (
    tenant_id uuid NOT NULL, resource_id uuid NOT NULL, source_id uuid NOT NULL,
    sequence bigint NOT NULL, case_id uuid NOT NULL, name text NOT NULL,
    actor name NOT NULL, created_at timestamptz NOT NULL,
    previous_digest aegis.sha256_hex NOT NULL, digest aegis.sha256_hex NOT NULL,
    PRIMARY KEY (tenant_id,sequence),
    FOREIGN KEY (tenant_id,resource_id,source_id,case_id)
      REFERENCES aegis.case_manifest (tenant_id,resource_id,source_id,case_id)
);

DO $policies$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['case_manifest','job','sealed_label','audit_event'] LOOP
        EXECUTE format('ALTER TABLE aegis.%I ENABLE ROW LEVEL SECURITY',t);
        EXECUTE format('ALTER TABLE aegis.%I FORCE ROW LEVEL SECURITY',t);
        EXECUTE format('CREATE POLICY principal_scope ON aegis.%I
          USING ((tenant_id,resource_id,source_id) IN
             (SELECT tenant_id,resource_id,source_id FROM aegis.identity_scope()))
          WITH CHECK ((tenant_id,resource_id,source_id) IN
             (SELECT tenant_id,resource_id,source_id FROM aegis.identity_scope()))',t);
    END LOOP;
END
$policies$;

CREATE FUNCTION aegis.append_audit(p_case uuid, event_name text) RETURNS void
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    s record; head aegis.audit_head%ROWTYPE; event_time timestamptz := clock_timestamp();
    next_digest text;
BEGIN
    SELECT * INTO STRICT s FROM aegis.identity_scope();
    INSERT INTO aegis.audit_head(tenant_id) VALUES(s.tenant_id) ON CONFLICT DO NOTHING;
    SELECT * INTO STRICT head FROM aegis.audit_head WHERE tenant_id=s.tenant_id FOR UPDATE;
    next_digest := encode(sha256(convert_to(jsonb_build_array(head.digest, head.sequence+1,
        s.tenant_id, s.resource_id, s.source_id, p_case, event_name, session_user,
        extract(epoch FROM event_time))::text,'UTF8')),'hex');
    INSERT INTO aegis.audit_event VALUES(s.tenant_id,s.resource_id,s.source_id,head.sequence+1,
        p_case,event_name,session_user,event_time,head.digest,next_digest);
    UPDATE aegis.audit_head SET sequence=head.sequence+1,digest=next_digest WHERE tenant_id=s.tenant_id;
END
$$;

CREATE FUNCTION aegis.publish_case(p_tenant uuid,p_resource uuid,p_source uuid,p_external text,
    p_revision integer,p_manifest_hash aegis.sha256_hex,p_source_hash aegis.sha256_hex,
    p_observation_hash aegis.sha256_hex,p_partition_hash aegis.sha256_hex,
    p_path text,p_manifest jsonb,p_snapshot jsonb)
RETURNS TABLE (case_id uuid,job_id uuid,state text,replayed boolean,resource_id uuid,revision integer)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    stored aegis.case_manifest%ROWTYPE; work aegis.job%ROWTYPE; inserted boolean;
BEGIN
    IF NOT EXISTS (SELECT FROM aegis.identity_scope() s WHERE
        (s.tenant_id,s.resource_id,s.source_id,s.authority)=(p_tenant,p_resource,p_source,'ingestor')) THEN
        RAISE EXCEPTION 'denied' USING ERRCODE='42501';
    END IF;
    INSERT INTO aegis.case_manifest(tenant_id,resource_id,source_id,external_case_id,revision,
        manifest_sha256,source_sha256,observation_sha256,partition_sha256,partition_path,manifest,snapshot)
    VALUES(p_tenant,p_resource,p_source,p_external,p_revision,p_manifest_hash,p_source_hash,
        p_observation_hash,p_partition_hash,p_path,p_manifest,p_snapshot)
    ON CONFLICT ON CONSTRAINT case_source_revision DO NOTHING RETURNING * INTO stored;
    inserted := FOUND;
    IF inserted THEN
        INSERT INTO aegis.job(tenant_id,resource_id,source_id,case_id)
        VALUES(p_tenant,p_resource,p_source,stored.case_id) RETURNING * INTO work;
        PERFORM aegis.append_audit(stored.case_id,'case.ready');
    ELSE
        SELECT m.* INTO STRICT stored FROM aegis.case_manifest m WHERE m.tenant_id=p_tenant
        AND m.resource_id=p_resource AND m.source_id=p_source AND m.external_case_id=p_external
        AND m.revision=p_revision;
        IF (stored.manifest_sha256,stored.source_sha256,stored.observation_sha256,stored.partition_sha256,
            stored.partition_path,stored.manifest,stored.snapshot) IS DISTINCT FROM
            (p_manifest_hash,p_source_hash,p_observation_hash,p_partition_hash,p_path,p_manifest,p_snapshot) THEN
            RAISE EXCEPTION 'source revision already contains different data' USING ERRCODE='AE001';
        END IF;
        SELECT j.* INTO STRICT work FROM aegis.job j WHERE j.tenant_id=p_tenant AND j.case_id=stored.case_id;
    END IF;
    RETURN QUERY SELECT stored.case_id,work.job_id,work.state,NOT inserted,stored.resource_id,stored.revision;
END
$$;

CREATE FUNCTION aegis.seal_label(p_case uuid,p_label jsonb) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE s record; existing jsonb;
BEGIN
    SELECT * INTO s FROM aegis.identity_scope() WHERE authority='evaluator';
    IF NOT FOUND OR NOT EXISTS(SELECT FROM aegis.case_manifest m WHERE m.tenant_id=s.tenant_id AND m.case_id=p_case) THEN
        RAISE EXCEPTION 'denied' USING ERRCODE='42501';
    END IF;
    INSERT INTO aegis.sealed_label VALUES (s.tenant_id,s.resource_id,s.source_id,p_case,p_label)
      ON CONFLICT DO NOTHING;
    IF FOUND THEN
        PERFORM aegis.append_audit(p_case,'label.sealed');
    ELSE
        SELECT label INTO STRICT existing FROM aegis.sealed_label WHERE tenant_id=s.tenant_id AND case_id=p_case;
        IF existing IS DISTINCT FROM p_label THEN
            RAISE EXCEPTION 'label conflict' USING ERRCODE='AE001';
        END IF;
    END IF;
END
$$;

GRANT USAGE ON SCHEMA aegis TO aegis_reader,aegis_ingestor,aegis_evaluator;
GRANT EXECUTE ON FUNCTION aegis.identity_scope() TO aegis_reader,aegis_ingestor,aegis_evaluator;
GRANT EXECUTE ON FUNCTION aegis.publish_case(uuid,uuid,uuid,text,integer,aegis.sha256_hex,aegis.sha256_hex,
  aegis.sha256_hex,aegis.sha256_hex,text,jsonb,jsonb) TO aegis_ingestor;
GRANT EXECUTE ON FUNCTION aegis.seal_label(uuid,jsonb) TO aegis_evaluator;
GRANT SELECT (tenant_id,resource_id,source_id,case_id,external_case_id,revision,manifest_sha256,
  source_sha256,observation_sha256,partition_sha256,snapshot) ON aegis.case_manifest TO aegis_reader,aegis_ingestor;
GRANT SELECT ON aegis.job,aegis.audit_event TO aegis_reader,aegis_ingestor;
GRANT SELECT ON aegis.sealed_label TO aegis_evaluator;
RESET ROLE;

-- Keep only opaque rejection metadata. Never persist untrusted payload fragments.
SET LOCAL ROLE aegis_owner;
CREATE TABLE aegis.quarantine (
    tenant_id uuid NOT NULL, resource_id uuid NOT NULL, source_id uuid NOT NULL,
    manifest_sha256 aegis.sha256_hex NOT NULL,
    reason text NOT NULL CHECK (reason ~ '^[a-z_]{1,48}$'),
    observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, resource_id, source_id, manifest_sha256, reason)
);
ALTER TABLE aegis.quarantine ENABLE ROW LEVEL SECURITY;
ALTER TABLE aegis.quarantine FORCE ROW LEVEL SECURITY;
CREATE POLICY registered_ingestor ON aegis.quarantine TO aegis_ingestor
    USING ((tenant_id,resource_id,source_id) IN
        (SELECT tenant_id,resource_id,source_id FROM aegis.identity_scope() WHERE authority='ingestor'));
GRANT SELECT, INSERT (tenant_id,resource_id,source_id,manifest_sha256,reason)
    ON aegis.quarantine TO aegis_ingestor;
RESET ROLE;
