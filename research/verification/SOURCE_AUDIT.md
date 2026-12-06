# Source audit

**Checked 6 December 2026.** The supplied register contains 236 unique IDs and 229 distinct literal URLs. There are no repeated IDs. None of the 111 distinct HTTP(S) URLs appearing in inline Markdown links in the seven volumes was missing from the register. Literal URL matching reaches 118 ID rows because six groups share destinations. The remaining 118 registrations may concern a relevant section without being cited directly. The figures count records and locators. Several locators can describe the same paper.

The [row ledger](coverage/source_audit.csv) retains each supplied ID, title, type, date, section, URL and host, along with the matching original line numbers, same-URL IDs, observed title when available, response status, media, sample bytes, endpoint, review depth, relevance and qualifications. The [supplementary register](coverage/additional_sources.csv) extends the [preserved register](../original/SOURCE-REGISTRY.md) with stable ADD identifiers. The [decision findings](coverage/decisions.csv) identify the actual evidence used for a decision.

## Access test

An anonymous HTTPS GET targeted each distinct address once, requesting bytes 0–196607. Clients stopped reading at 192 KiB, followed at most four HTTPS redirects, used a four-second connection and twelve-second request timeout, and ran up to twelve requests overall with at most two per initial host. E5 and E8 retain their historical HTTP URLs in the register. The probe upgraded the scheme to HTTPS. Only response metadata is stored. Endpoint fields omit query strings, while the supplied URLs retain their original query.

| Result per distinct address | Count | Meaning |
|---|---:|---|
| Response with content | 201 | Payload or recognizable media. Can include an empty JavaScript shell, partial document, or mismatched title. |
| Access or client challenge | 20 | Includes challenge HTML returned with HTTP 200. No challenge was bypassed. |
| Thin response | 3 | Too little material to establish document identity through this probe. |
| Unavailable | 5 | Includes transport failures (000) and HTTP errors. These results are specific to the request path and date. |

The direct probe's title and MIME fields establish limited identity evidence. A generic CSDL title, an HTTP 202 response or a PDF media type cannot confirm an article's contents. Only the 45 rows marked “specific content checked” received targeted content inspection in this source audit, including repeated URLs or inspection of the associated author abstract. Other publication, code and license checks appear independently in the [research additions](ADDITIONAL_RESEARCH.md), [implementation audit](REPOSITORY_AUDIT.md) and [security review](SECURITY_RESEARCH.md). The review depth fields are conservative. They describe this ledger only. The checked date records an attempt when access failed. The supplied date column mixes publication years, revision ranges, retrieval months and dynamically updated pages. Use the observed edition in a decision record over a catalog date.

## Identity and provenance exceptions

| Locator | Finding and disposition |
|---|---|
| C4/M33, D1/M1, D7/M6, D9/M2/N3, D17/M9, M18/N6 | Six identical-URL groups account for seven surplus registrations. Resolve via context. In particular, the same GitHub landing page is cited for software, hardware and data, each requiring independent verification. |
| D7/D8, D12–D16/M8, E8–E10, G1/M7, M15/M16 | Proceedings, index, package, manuscript, author copy and abstract can describe one study. D13 pins RCAEval v3. The audit uses v5 and distinguishes the current tree. D15 returned a challenge. D16 is an aggregator. |
| D17/M9 | Publisher challenge. The FSE authors' project page recovered the methods, counts and headline estimates. Data rights and exact scoring unit still need artifact-level verification before adoption. [Project](https://operationspai.github.io/revisiting-rca-evaluation/) |
| D19/D20/D21 | Direct probes failed. V2 §7.2 labels D19 TrainTicketTrace while the register attributes this title to D20. The dataset audit recovered D19 and D20 from their separate deposits. Both list CC BY 4.0. Verify file schema and overlap before combining systems. [Dataset cards](../dataset-cards/CANDIDATES.md) |
| E12/E17, G3/G5 | A dissertation record or preprint URL cannot establish refereeing by itself. The 10.1016 and 10.1007 DOIs are routed through an unrelated publisher host in the supplied URLs. Resolve against the publishers before citing. |
| M7, D10 | The [graph study](https://arxiv.org/abs/2609.27069) was submitted on 22 September 2026. [OpenRCA 2.0 v2](https://arxiv.org/abs/2606.27154) is dated 30 June 2026. G1’s November and D10’s July labels are unsuitable as initial publication dates. |
| J1, K2, M34 | J1 is a redirect shell. K2 moved. M34 signals a move. Follow the versioned maintainer links and check package behavior. [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence) |
| M11/M12, A4–A8, N11/N21/N22, L1–L22 | Case-study databases, vendor surveys, job listings and media are contextual evidence. Employer pages provide narrow role examples. Aggregators cannot validate AEGIS demand, savings, competitive accuracy, salary forecasts or hiring outcomes. |

## Recheck

Rebuild the URL set by splitting the six cells of each registry table row whose first cell matches a capital letter and digits. Preserve exact URLs as keys before any normalization. To inspect an individual public locator, a bounded equivalent is `curl -q -LsS --proto '=https' --proto-redir '=https' --max-redirs 4 --connect-timeout 4 --max-time 12 --range 0-196607 --max-filesize 196608 -D - -o /dev/null URL`. The extra size cap can reject servers that ignore Range. A refreshed adjudication should identify any new artifact revision, date and passage used, keep the old finding visible, and count a changed page as a new observation.
