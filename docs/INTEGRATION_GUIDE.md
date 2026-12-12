# Integrating an incident source

For the current single-owner adapters, see [monitoring and deployment setup](INTEGRATION.md). This broader onboarding specification remains a separate future operating gate.

This onboarding specification uses an owned sample service. Use the same acceptance record for a future consenting partner.

1. Agree on the resource owner, permitted services, sources, time range, retention, licensed purpose and who may approve a change. Register separate ingestion and read identities. Default the integration to read-only.
2. Obtain a short permitted sample and known clock/unit specification. Map service namespace/name/instance, timestamp/timezone, metric definition and unit, trace/span relationship, log severity and stable event identity. Record every alias and unknown value. Use opaque case IDs and a separate evaluation-only truth file.
3. Configure the adapter for the appropriate profile. Send an instrumented known-good request and confirm that a span, timestamp, resource and metric arrive at the correct tenant. Check clock skew against the registered source tolerance. Validate schema, duplicates, gaps and permission denials.
4. Replay the same sample twice. Require one logical case and unchanged hashes. Run a known degraded fixture and a healthy negative control. Walk through ranking, evidence, abstention and the scope/ACL checks with the operator. Record all missing modalities.
5. Only an isolated demonstration resource may enter the live action flow. Test expired approval, a refused action, observer silence, successful recovery, rollback and access revocation. Keep the read-only integration enabled only for the approved scope.
6. Hand off source/version/rights manifest, validation report, named operator and escalation owner, dashboards, retention dates, backup/restore evidence, rollback instructions and known failure modes. Obtain a signed acceptance or record open questions. Customer participation and production integration are unverified.
