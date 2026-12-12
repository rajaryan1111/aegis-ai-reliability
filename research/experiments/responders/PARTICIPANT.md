# Three local investigation tasks

Participation is voluntary. Read the study consent and privacy information supplied by the coordinator before starting. Do not enter names, account information, URLs, logs or identifying details. Decline or stop at any time. You may ask the coordinator to delete your session using its random identifier. The exercise cannot change any application.

1. On the supervised workstation, run `python3 participant.py`. Type `CONSENT` only if you agree. Each task has a three-minute limit. Observations may be accompanied by a statistical ranking, suggested checks or neither. Treat suggestions as hypotheses. Do not open other files or ask outside systems.
2. Read the current evidence. E1 covers gateway, E2 checkout, E3 inventory, E4 the original checkout revision, E5 the new revision and E6 the release marker. Enter an individual code to inspect that evidence again. Latency is in milliseconds. Errors are failed requests out of the observed total. Missing observations can limit what can be concluded.
3. State your leading candidate, proposed next step and one or more supporting evidence codes on one line, separated by spaces. Choose from the choices shown. The format is `candidate check E1 E2`. Choose based on the observations. A proposed action is a response only and will never run.
4. You may make one correction before the deadline. Enter `done` to keep the first submission. No correctness feedback is given. Optionally rate task difficulty from 1 (easy) to 7 (hard) or press Enter to skip. Enter `stop` at an answer prompt or press Ctrl-C at any time to stop.
5. Give the response file only to the authorized coordinator. It records coded answers, time since task display, counts of interactions and format errors, timeouts and any difficulty rating. It does not store the text of invalid answers.

| Code | Meaning |
|---|---|
| release | A recent checkout release is a candidate |
| dependency | Shared inventory behavior is a candidate |
| abstain | Insufficient evidence to isolate a cause |
| compare | Compare the checkout revisions outside the inventory call |
| inventory | Check inventory errors and latency for each checkout revision |
| delivery | Check missing trace delivery |
| rollback | Recommend rolling back the deployment |
| restart | Recommend restarting a service |
