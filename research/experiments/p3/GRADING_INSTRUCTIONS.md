# Independent retrieval grading

You will judge how well each passage answers the query beside it. The packet contains eight queries and six passages per query. Use only this sheet and the [blank CSV](retrieval_grading.csv). Work independently, without rankings, answer keys or model assistance.

1. Save a private copy of the CSV outside the repository. Open it as UTF-8 text or import all columns as text in a spreadsheet.
2. Read the query and passage together. In the last column, enter one digit for that pair.

   | Grade | When to assign it |
   |---|---|
   | 2 | The passage directly answers the query. |
   | 1 | The passage provides relevant information but leaves part of the query unanswered. |
   | 0 | The passage provides no useful evidence for this query. |

3. Grade all 48 pairs. Several passages can earn the same grade, and all six can receive zero. Preserve the header, query text, passage text and identifiers. Save as UTF-8 CSV.
4. Return the completed CSV privately to the evaluator. Separately provide your reviewer identifier, completion date, role in developing the corpus, queries or retrieval system, and whether you saw rankings or expected answers. Disclose any involvement or prior exposure so the evaluator can assess independence before using the grades.

**Evaluator handoff.** Give the reviewer only these instructions and the blank CSV. Keep reviewer information, the completed CSV and the resulting receipt outside Git. Verify reviewer independence separately, then use the [freeze and scoring protocol](README.md#independent-retrieval-grading). The blank CSV SHA-256 is `e4b53237f6486b7e1033913d5a80c8e31abfb8375a0cf33c83cc8672f73d5aa1`.
