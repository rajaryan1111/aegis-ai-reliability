# Independent retrieval grading

You will judge how well each passage answers the query beside it. The packet contains eight queries and six passages per query. Use only this sheet and the [blank CSV](retrieval_grading.csv). Work independently, without rankings, answer keys or model assistance.

1. Before you start, tell the evaluator if you helped develop these passages, queries or retrieval system, or have seen expected answers or rankings. Wait for the evaluator to confirm you can review independently.
2. Save a private copy of the CSV outside the repository. Open it as UTF-8 text or import all columns as text in a spreadsheet. A CSV is a plain-text table. Each row contains a question and a passage to read. The same question appears six times. Leave the first four columns as supplied and type your judgment in the last column, named `grade`. The passage order carries no relevance information.
3. Read the query and passage together. In the last column, enter one digit for that pair.

   | Grade | When to assign it |
   |---|---|
   | 2 | The passage directly answers the query. |
   | 1 | The passage provides relevant information but leaves part of the query unanswered. |
   | 0 | The passage provides no useful evidence for this query. |

4. Grade all 48 pairs. Several passages can earn the same grade, and all six can receive zero. Preserve the header, query text, passage text and identifiers. Save as UTF-8 CSV. Reopen the saved file and check that each of the 48 rows has one digit in the grade column.
5. Return the completed CSV privately to the evaluator. Separately provide your reviewer identifier, completion date, development involvement and any prior exposure to rankings or expected answers. If you cannot finish, tell the evaluator which rows remain open. Only a complete independent submission can be scored.

Blank CSV SHA-256: `e4b53237f6486b7e1033913d5a80c8e31abfb8375a0cf33c83cc8672f73d5aa1`.
