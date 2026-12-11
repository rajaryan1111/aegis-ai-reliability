SET LOCAL ROLE aegis_owner;
SET LOCAL search_path = pg_catalog, aegis;
CREATE TABLE aegis.offline_report (
    tenant_id uuid NOT NULL, resource_id uuid NOT NULL, source_id uuid NOT NULL,
    run_id uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    graph_version text NOT NULL DEFAULT 'offline-trigger-graph.v1' CHECK(graph_version='offline-trigger-graph.v1'),
    decision text NOT NULL DEFAULT 'abstained' CHECK(decision='abstained'),
    observation text NOT NULL CHECK(observation IN ('supported','abstained')),
    PRIMARY KEY(tenant_id,run_id),
    FOREIGN KEY(tenant_id,run_id) REFERENCES aegis.investigation(tenant_id,run_id)
);
ALTER TABLE aegis.offline_report ENABLE ROW LEVEL SECURITY;
ALTER TABLE aegis.offline_report FORCE ROW LEVEL SECURITY;
CREATE POLICY report_scope ON aegis.offline_report USING (
    (tenant_id,resource_id,source_id) IN (SELECT tenant_id,resource_id,source_id
       FROM aegis.identity_scope() WHERE authority IN ('reader','ingestor'))
);
CREATE FUNCTION aegis.close_offline_report(p_run uuid,p_observation text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE r aegis.investigation%ROWTYPE;
BEGIN
    SELECT * INTO r FROM aegis.investigation WHERE run_id=p_run FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'denied' USING ERRCODE='42501'; END IF;
    IF EXISTS(SELECT FROM aegis.offline_report WHERE tenant_id=r.tenant_id AND run_id=p_run) THEN RETURN; END IF;
    IF r.state <> 'observed' OR p_observation NOT IN ('supported','abstained') OR p_observation IS NULL THEN
        RAISE EXCEPTION 'invalid checkpoint' USING ERRCODE='AE001';
    END IF;
    INSERT INTO aegis.offline_report(tenant_id,resource_id,source_id,run_id,observation)
        VALUES(r.tenant_id,r.resource_id,r.source_id,p_run,
            CASE WHEN r.deadline<=clock_timestamp() THEN 'abstained' ELSE p_observation END);
    PERFORM aegis.append_audit(r.case_id,'incident.reported');
END
$$;
REVOKE ALL ON FUNCTION aegis.close_offline_report(uuid,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION aegis.close_offline_report(uuid,text) TO aegis_worker;
GRANT SELECT(tenant_id) ON aegis.investigation TO aegis_ingestor,aegis_reader;
GRANT SELECT(tenant_id,run_id,graph_version,decision,observation,created_at) ON aegis.offline_report
    TO aegis_ingestor,aegis_reader;
RESET ROLE;
