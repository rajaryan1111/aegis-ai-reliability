-- Projection for the dedicated offline viewer identity.
CREATE FUNCTION p4.visible_fixtures() RETURNS TABLE(target uuid,incident uuid,generation integer)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,p4,pg_temp AS $$
 SELECT t.id,t.incident,t.generation FROM target t JOIN member m ON m.target=t.id
 WHERE m.login=session_user AND m.duty='viewer' ORDER BY t.id
$$;

CREATE FUNCTION p4.case_history(t uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,p4,pg_temp AS $$
DECLARE report jsonb;
BEGIN
 PERFORM authorize(t,'viewer');
 SELECT jsonb_build_object('incident',r.incident,'target',r.id,'generation',r.generation,'fault',r.fault,'minute',r.tick,
 'trigger',(SELECT jsonb_build_object('minute',s.minute,'generation',s.generation,
   'requests',s.requests,'errors',s.errors,'latency',s.p95_ms,'baseline',b.lat,'evidence',b.evidence)
   FROM sample s CROSS JOIN LATERAL baseline(s.target,s.generation,s.minute) b
   WHERE s.target=r.id AND s.minute<=r.tick ORDER BY s.minute DESC,s.generation DESC LIMIT 1),
 'actions',coalesce((SELECT jsonb_agg(jsonb_build_object('id',p.id,'operation',p.envelope->>'operation','digest',p.digest,
 'desired',p.envelope->'desired','state',p.state,'approver',p.decision_by,'parent',p.envelope->'parent',
 'minute',p.envelope->'minute','evidence',p.envelope->>'evidence',
 'stale',p.state IN ('AWAITING_APPROVAL','QUEUED') AND (r.tick>=(p.envelope->>'expires')::int
   OR clock_timestamp()>=to_timestamp((p.envelope->>'expires_epoch')::bigint)
   OR r.generation<>(p.envelope->>'generation')::int OR r.revision<>(p.envelope->>'revision')::int
   OR r.policy<>(p.envelope->>'policy')::int OR r.fault<>(p.envelope->>'current')::boolean),
 'prior',x.prior,'applied',x.applied,'generation',x.generation) ORDER BY (p.envelope->>'minute')::int,p.id)
 FROM proposal p LEFT JOIN receipt x ON x.id=p.id AND x.target=r.id WHERE p.target=r.id),'[]'::jsonb),
 'samples',coalesce((SELECT jsonb_agg(jsonb_build_object('minute',s.minute,'generation',s.generation,'requests',s.requests,
 'errors',s.errors,'latency',s.p95_ms,'guard',s.guard,'observer',s.observer) ORDER BY s.minute,s.generation)
 FROM sample s WHERE s.target=r.id),'[]'::jsonb),
 'audit',coalesce((SELECT jsonb_agg(jsonb_build_object('position',a.position,'event',a.event,'actor',a.actor,
 'at',a.at,'hash',a.hash,'proposal',a.proposal) ORDER BY a.position)
 FROM audit a JOIN proposal p ON p.id=a.proposal WHERE p.target=r.id AND a.tenant=r.tenant),'[]'::jsonb))
 INTO report FROM target r WHERE r.id=t;
 RETURN report;
END $$;
REVOKE ALL ON FUNCTION p4.visible_fixtures(),p4.case_history(uuid) FROM PUBLIC;
