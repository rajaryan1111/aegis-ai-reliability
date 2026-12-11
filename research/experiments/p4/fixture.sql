-- Install only in a newly created disposable database. No links to an action service.
CREATE SCHEMA p4;
REVOKE ALL ON SCHEMA p4 FROM PUBLIC;
CREATE TABLE p4.target (
 id uuid PRIMARY KEY, tenant uuid NOT NULL, incident uuid NOT NULL, revision integer NOT NULL DEFAULT 1,
 generation integer NOT NULL DEFAULT 1, policy integer NOT NULL DEFAULT 1, fault boolean NOT NULL DEFAULT true,
 tick integer NOT NULL DEFAULT 0 CHECK(tick >= 0)
);
-- One scoped identity per duty. Only the fixture administrator advances the simulation clock.
CREATE TABLE p4.member (
 login name NOT NULL, target uuid REFERENCES p4.target,
 duty text NOT NULL CHECK(duty IN ('investigator','approver','runner','observer','officer','viewer')),
 PRIMARY KEY(login,target), UNIQUE(target,duty)
);
CREATE TABLE p4.sample (
 target uuid REFERENCES p4.target, generation integer NOT NULL, minute integer NOT NULL,
 requests integer NOT NULL CHECK(requests >= 0), errors integer NOT NULL CHECK(errors BETWEEN 0 AND requests),
 p95_ms integer NOT NULL CHECK(p95_ms > 0), guard integer NOT NULL CHECK(guard >= 0),
 observer name NOT NULL, PRIMARY KEY(target,generation,minute)
);
CREATE TABLE p4.proposal (
 id uuid PRIMARY KEY, target uuid REFERENCES p4.target, proposer name NOT NULL, envelope jsonb NOT NULL,
 digest text NOT NULL, state text NOT NULL, decision_by name, granted_until integer, wall_grant_until timestamptz
);
CREATE UNIQUE INDEX one_active ON p4.proposal(target)
 WHERE state IN ('AWAITING_APPROVAL','QUEUED','VERIFYING','UNCERTAIN');
CREATE TABLE p4.outbox (id uuid PRIMARY KEY REFERENCES p4.proposal);
CREATE TABLE p4.receipt (id uuid PRIMARY KEY REFERENCES p4.outbox, target uuid NOT NULL,
 prior boolean NOT NULL, applied boolean NOT NULL, generation integer NOT NULL, minute integer NOT NULL, runner name NOT NULL);
CREATE TABLE p4.audit (seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, proposal uuid NOT NULL,
 actor name NOT NULL DEFAULT session_user, event text NOT NULL, receipt_sha text, at timestamptz NOT NULL DEFAULT clock_timestamp());

CREATE FUNCTION p4.authorize(t uuid, d text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
 PERFORM 1 FROM p4.member WHERE target=t AND login=session_user AND duty=d FOR SHARE;
 IF NOT FOUND THEN RAISE EXCEPTION 'scope_denied' USING ERRCODE='42501'; END IF;
END $$;

-- Integers, booleans, null and ASCII strings only. Keys sort in byte order.
CREATE FUNCTION p4.digest(e jsonb) RETURNS text LANGUAGE sql IMMUTABLE AS $$
 SELECT encode(sha256(convert_to('{'||string_agg(to_json(key)::text||':'||value::text,',' ORDER BY key COLLATE "C")||'}','UTF8')),'hex')
 FROM jsonb_each(e)
$$;

-- Reconcile three independent records: exact consent, committed receipt and fixture state.
CREATE FUNCTION p4.receipt_matches(p p4.proposal,x p4.receipt,r p4.target) RETURNS boolean
LANGUAGE sql STABLE AS $$
 SELECT p.digest=p4.digest(p.envelope) AND x.id=p.id AND x.target=p.target AND r.id=p.target
 AND (p.envelope->>'target')::uuid=r.id AND (p.envelope->>'incident')::uuid=r.incident
 AND (p.envelope->>'tenant')::uuid=r.tenant AND x.prior=(p.envelope->>'current')::boolean
 AND x.applied=(p.envelope->>'desired')::boolean AND x.generation=(p.envelope->>'generation')::int+1
 AND x.generation=r.generation AND x.applied=r.fault AND x.minute>=(p.envelope->>'minute')::int
 AND x.minute<p.granted_until AND EXISTS(SELECT FROM p4.audit a WHERE a.proposal=p.id
 AND a.event='TARGET_COMMIT' AND a.actor=x.runner AND a.receipt_sha=p4.digest(to_jsonb(x)))
$$;

CREATE FUNCTION p4.parent_matches(p p4.proposal,r p4.target) RETURNS boolean
LANGUAGE sql STABLE AS $$
 SELECT CASE WHEN p.envelope->>'operation'='set_demo_fault' THEN p.envelope->>'parent' IS NULL
 ELSE p.envelope->>'operation'='restore_demo_flag' AND EXISTS(
    SELECT FROM p4.receipt x JOIN p4.proposal original ON original.id=x.id
    WHERE x.id=(p.envelope->>'parent')::uuid AND original.state='MANUAL'
    AND original.digest=p.envelope->>'evidence' AND p4.receipt_matches(original,x,r)
    AND x.prior=(p.envelope->>'desired')::boolean) END
$$;

CREATE FUNCTION p4.observe(t uuid,m integer,n integer,err integer,lat integer,g integer) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,p4,pg_temp AS $$
DECLARE r p4.target%ROWTYPE;
BEGIN
 SELECT * INTO STRICT r FROM target WHERE id=t FOR SHARE; PERFORM authorize(t,'observer');
 IF EXISTS(SELECT FROM receipt WHERE target=t AND generation=r.generation AND runner=session_user) THEN
   RAISE EXCEPTION 'independent_observer_required' USING ERRCODE='42501'; END IF;
 IF m<>r.tick THEN RAISE EXCEPTION 'stale_sample'; END IF;
 INSERT INTO sample VALUES(t,r.generation,m,n,err,lat,g,session_user);
END $$;

-- Five consecutive healthy minutes and an immediately following degraded minute.
CREATE FUNCTION p4.baseline(t uuid,gen integer,m integer) RETURNS TABLE(lat integer, guard_max integer, evidence text)
LANGUAGE sql AS $$
 SELECT max(s.p95_ms),max(s.guard),encode(sha256(convert_to(string_agg(row_to_json(s)::text,'/' ORDER BY s.minute)
 ||'/'||(SELECT row_to_json(d)::text FROM p4.sample d WHERE d.target=t AND d.generation=gen AND d.minute=m),'UTF8')),'hex')
 FROM p4.sample s WHERE s.target=t AND s.generation=gen AND s.minute BETWEEN m-5 AND m-1
 HAVING count(*)=5 AND bool_and(s.requests>=30 AND s.errors*100::bigint<=s.requests)
 AND EXISTS(SELECT FROM p4.sample d WHERE d.target=t AND d.generation=gen AND d.minute=m AND d.requests>=30
 AND (d.errors*100::bigint>d.requests OR d.p95_ms>1.2*(SELECT max(v.p95_ms) FROM p4.sample v
 WHERE v.target=t AND v.generation=gen AND v.minute BETWEEN m-5 AND m-1)))
$$;

CREATE FUNCTION p4.propose(t uuid,parent uuid DEFAULT NULL) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,p4,pg_temp AS $$
DECLARE r target%ROWTYPE; e jsonb; k uuid:=gen_random_uuid(); prior receipt%ROWTYPE;
 basis record; desired boolean:=false;
BEGIN
 SELECT * INTO STRICT r FROM target WHERE id=t FOR UPDATE; PERFORM authorize(t,'investigator');
 IF parent IS NULL THEN
   SELECT * INTO STRICT basis FROM baseline(t,r.generation,r.tick);
   IF NOT r.fault THEN RAISE EXCEPTION 'fault_absent'; END IF;
 ELSE
   SELECT x.* INTO STRICT prior FROM receipt x JOIN proposal p ON p.id=x.id
   WHERE x.id=parent AND p.state='MANUAL' AND receipt_matches(p,x,r)
   AND p.envelope->>'operation'='set_demo_fault' AND r.fault=x.applied;
   SELECT (p.envelope->>'baseline_ms')::integer AS lat,(p.envelope->>'guard_max')::integer AS guard_max,
     p.digest AS evidence INTO STRICT basis FROM proposal p WHERE id=parent;
   IF NOT EXISTS(SELECT FROM sample WHERE target=t AND generation=r.generation AND minute=r.tick AND requests>=30) THEN
     RAISE EXCEPTION 'fresh_rollback_observation_required';
   END IF;
   desired:=prior.prior;
 END IF;
 e:=jsonb_build_object('mode','simulation','tenant',r.tenant,'target',t,'incident',r.incident,'revision',r.revision,
 'proposal',k,'generation',r.generation,'policy',r.policy,'operation',CASE WHEN parent IS NULL THEN 'set_demo_fault' ELSE 'restore_demo_flag' END,
 'version',1,'current',r.fault,'desired',desired,'parent',parent,'evidence',basis.evidence,'baseline_ms',basis.lat,
 'guard_max',basis.guard_max,'expires_epoch',floor(extract(epoch FROM clock_timestamp()))::bigint+300,'audience','fixture_runner','nonce',gen_random_uuid(),'minute',r.tick,'expires',r.tick+5);
 INSERT INTO proposal VALUES(k,t,session_user,e,digest(e),'AWAITING_APPROVAL',NULL,NULL,NULL);
 INSERT INTO audit(proposal,event) VALUES(k,'PROPOSED'); RETURN k;
END $$;

CREATE FUNCTION p4.review(k uuid) RETURNS TABLE(envelope jsonb,digest text,state text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,p4,pg_temp AS $$
DECLARE p proposal%ROWTYPE;
BEGIN
 SELECT * INTO STRICT p FROM proposal WHERE id=k; PERFORM authorize(p.target,'approver');
 RETURN QUERY SELECT p.envelope,p.digest,p.state;
END $$;

CREATE FUNCTION p4.decide(k uuid,seen text,approve boolean) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,p4,pg_temp AS $$
DECLARE p proposal%ROWTYPE; r target%ROWTYPE; outcome text;
BEGIN
 SELECT * INTO STRICT p FROM proposal WHERE id=k FOR UPDATE;
 PERFORM authorize(p.target,'approver'); SELECT * INTO STRICT r FROM target WHERE id=p.target FOR UPDATE;
 IF session_user=p.proposer OR seen IS DISTINCT FROM p.digest OR approve IS NULL OR
 clock_timestamp()-(SELECT backend_start FROM pg_stat_activity WHERE pid=pg_backend_pid())>=interval '5 minutes'
 THEN RAISE EXCEPTION 'fresh_exact_consent_required'; END IF;
 IF p.state<>'AWAITING_APPROVAL' THEN RETURN p.state; END IF;
 outcome:=CASE WHEN approve AND parent_matches(p,r) AND digest(p.envelope)=p.digest AND clock_timestamp()<to_timestamp((p.envelope->>'expires_epoch')::bigint) AND r.tenant=(p.envelope->>'tenant')::uuid AND r.incident=(p.envelope->>'incident')::uuid AND r.generation=(p.envelope->>'generation')::int AND r.policy=(p.envelope->>'policy')::int
 AND ((p.envelope->>'operation'='restore_demo_flag' AND EXISTS(SELECT FROM sample WHERE target=r.id AND generation=r.generation AND minute=r.tick AND requests>=30)) OR EXISTS(SELECT FROM sample WHERE target=r.id AND generation=r.generation AND minute=r.tick AND requests>=30 AND (errors*100::bigint>requests OR p95_ms>1.2*(p.envelope->>'baseline_ms')::int)))
 AND r.revision=(p.envelope->>'revision')::int AND r.tick<(p.envelope->>'expires')::int THEN 'QUEUED' ELSE 'MANUAL' END;
 UPDATE proposal SET state=outcome,decision_by=session_user,wall_grant_until=least(clock_timestamp()+interval '5 minutes',to_timestamp((p.envelope->>'expires_epoch')::bigint)),granted_until=least(r.tick+5,(p.envelope->>'expires')::int) WHERE id=k;
 IF outcome='QUEUED' THEN INSERT INTO outbox VALUES(k); END IF;
 INSERT INTO audit(proposal,event) VALUES(k,CASE WHEN approve THEN outcome ELSE 'DECLINED' END);
 RETURN outcome;
END $$;

CREATE FUNCTION p4.dispatch(k uuid) RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,p4,pg_temp AS $$
DECLARE p proposal%ROWTYPE; r target%ROWTYPE; desired boolean;
BEGIN
 SELECT * INTO STRICT p FROM proposal WHERE id=k FOR UPDATE; PERFORM authorize(p.target,'runner');
 SELECT * INTO STRICT r FROM target WHERE id=p.target FOR UPDATE;
 IF EXISTS(SELECT FROM receipt WHERE id=k) THEN RETURN 'RECEIPT_EXISTS'; END IF;
 IF p.state<>'QUEUED' OR NOT EXISTS(SELECT FROM outbox WHERE id=k) THEN RAISE EXCEPTION 'dispatch_denied'; END IF;
 PERFORM 1 FROM member WHERE target=r.id AND login=p.decision_by AND duty='approver' FOR SHARE;
 IF NOT FOUND OR parent_matches(p,r) IS NOT TRUE OR r.tenant<>(p.envelope->>'tenant')::uuid OR r.incident<>(p.envelope->>'incident')::uuid OR session_user IN(p.proposer,p.decision_by) OR digest(p.envelope)<>p.digest OR clock_timestamp()>=p.wall_grant_until OR r.fault IS DISTINCT FROM (p.envelope->>'current')::boolean OR r.tick>=p.granted_until OR r.generation<>(p.envelope->>'generation')::int
 OR r.policy<>(p.envelope->>'policy')::int OR r.revision<>(p.envelope->>'revision')::int OR
 (p.envelope->>'operation'='restore_demo_flag' AND NOT EXISTS(SELECT FROM sample WHERE target=r.id AND generation=r.generation AND minute=r.tick AND requests>=30)) OR
 (p.envelope->>'operation'='set_demo_fault' AND NOT EXISTS(SELECT FROM sample WHERE target=r.id AND generation=r.generation
 AND minute=r.tick AND requests>=30 AND (errors*100::bigint>requests OR p95_ms>1.2*(p.envelope->>'baseline_ms')::int))) THEN
 UPDATE proposal SET state='MANUAL' WHERE id=k; INSERT INTO audit(proposal,event) VALUES(k,'DISPATCH_DENIED'); RETURN 'MANUAL'; END IF;
 desired:=(p.envelope->>'desired')::boolean;
 INSERT INTO receipt VALUES(k,r.id,r.fault,desired,r.generation+1,r.tick,session_user);
 UPDATE target SET fault=desired,generation=generation+1 WHERE id=r.id;
 UPDATE proposal SET state='UNCERTAIN' WHERE id=k;
 INSERT INTO audit(proposal,event) VALUES(k,'TARGET_COMMIT'); RETURN 'RECEIPT_EXISTS';
END $$;

CREATE FUNCTION p4.reconcile(k uuid) RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,p4,pg_temp AS $$
DECLARE p proposal%ROWTYPE;
BEGIN
 SELECT * INTO STRICT p FROM proposal WHERE id=k FOR UPDATE; PERFORM authorize(p.target,'officer');
 IF p.state='UNCERTAIN' AND EXISTS(SELECT FROM receipt x JOIN target t ON x.target=t.id WHERE x.id=k
 AND receipt_matches(p,x,t) AND session_user<>x.runner) THEN
 UPDATE proposal SET state='VERIFYING' WHERE id=k; INSERT INTO audit(proposal,event) VALUES(k,'RECONCILED'); RETURN 'VERIFYING'; END IF;
 RETURN p.state;
END $$;

CREATE FUNCTION p4.verdict(k uuid) RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,p4,pg_temp AS $$
DECLARE p proposal%ROWTYPE; x receipt%ROWTYPE; r target%ROWTYPE; ok boolean; outcome text;
BEGIN
 SELECT * INTO STRICT p FROM proposal WHERE id=k FOR UPDATE; PERFORM authorize(p.target,'observer');
 IF p.state<>'VERIFYING' THEN RETURN p.state; END IF;
 SELECT * INTO x FROM receipt WHERE id=k; SELECT * INTO STRICT r FROM target WHERE id=p.target FOR SHARE;
 IF x.runner=session_user THEN RAISE EXCEPTION 'independent_observer_required' USING ERRCODE='42501'; END IF;
 IF receipt_matches(p,x,r) IS NOT TRUE THEN
   UPDATE proposal SET state='UNCERTAIN' WHERE id=k; INSERT INTO audit(proposal,event) VALUES(k,'RECEIPT_MISMATCH');
   RETURN 'UNCERTAIN'; END IF;
 SELECT count(*)=3 AND bool_and(s.requests>=30 AND s.errors*100::bigint<=s.requests AND
 s.p95_ms<=1.2*(p.envelope->>'baseline_ms')::int AND s.guard<=(p.envelope->>'guard_max')::int)
 INTO ok FROM sample s WHERE s.target=r.id AND s.generation=x.generation AND s.minute BETWEEN r.tick-2 AND r.tick;
 IF r.generation=x.generation AND r.tick BETWEEN x.minute+3 AND x.minute+5 AND ok THEN outcome:='RESOLVED';
 ELSIF r.tick>=x.minute+5 OR r.generation<>x.generation THEN outcome:='MANUAL'; ELSE RETURN 'VERIFYING'; END IF;
 UPDATE proposal SET state=outcome WHERE id=k; INSERT INTO audit(proposal,event) VALUES(k,outcome); RETURN outcome;
END $$;

ALTER TABLE p4.audit ADD COLUMN tenant uuid NOT NULL, ADD COLUMN position bigint NOT NULL,
 ADD COLUMN envelope_sha text NOT NULL, ADD COLUMN previous text NOT NULL, ADD COLUMN hash text NOT NULL, ADD UNIQUE(tenant,position);
CREATE FUNCTION p4.chain_event() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,p4,pg_temp AS $$
DECLARE prior audit%ROWTYPE;
BEGIN
 SELECT t.tenant,p.digest INTO STRICT NEW.tenant,NEW.envelope_sha FROM target t JOIN proposal p ON p.target=t.id WHERE p.id=NEW.proposal;
 PERFORM pg_advisory_xact_lock(hashtextextended(NEW.tenant::text,0));
 SELECT * INTO prior FROM audit WHERE tenant=NEW.tenant ORDER BY position DESC LIMIT 1;
 NEW.position:=coalesce(prior.position,0)+1; NEW.previous:=coalesce(prior.hash,repeat('0',64));
 IF NEW.event='TARGET_COMMIT' THEN SELECT digest(to_jsonb(x)) INTO STRICT NEW.receipt_sha FROM receipt x WHERE x.id=NEW.proposal; END IF;
 NEW.hash:=digest(jsonb_build_object('previous',NEW.previous,'tenant',NEW.tenant,'position',NEW.position,
 'proposal',NEW.proposal,'envelope_sha',NEW.envelope_sha,'receipt_sha',NEW.receipt_sha,'actor',NEW.actor,'event',NEW.event,'time_us',(extract(epoch FROM NEW.at)*1000000)::bigint));
 RETURN NEW;
END $$;
CREATE TRIGGER chain_event BEFORE INSERT ON p4.audit FOR EACH ROW EXECUTE FUNCTION p4.chain_event();

REVOKE ALL ON ALL FUNCTIONS IN SCHEMA p4 FROM PUBLIC;
