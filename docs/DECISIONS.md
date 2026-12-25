# Decisions

Changes to the evaluation and to the code it measures, with the reason for each. Older results are never edited.

## 25 December 2026: before evaluation v2

All of these were made before the first v2 run, and committed together.

### Code

| Change | Reason |
|---|---|
| A bracket may name several pages: `[A, p. 2, B, p. 8]`, with `,` or `;` between them. `[A, p. 2, p. 5]` means two pages of A. The student sees one bracket per page. | A correct agent answer to q32 was rejected only for this format. |
| If one page in a bracket was not shown to the model, the whole bracket is dropped. | A bracket that is partly invented can't be trusted. As before, an answer with another valid citation is still accepted, without the bad bracket. |
| Both systems get one retry after an answer without a valid citation. Before, the baseline got none, and the agent could try until it reached its limit of three errors in a row. | The comparison was unfair to the baseline. |
| A second rejected answer is a refusal in both systems. | Same rule, same result. |
| The model's own refusal is never retried. | It is an answer, not a format slip. |
| Tokens and time of a retry count towards cost and latency. | A retry is not free, for us or for the student. |
| A rejected citation no longer counts towards the agent's three errors in a row. | Otherwise earlier tool errors could take away its retry. |
| The evaluation can compare several runs: average, range and changed verdicts. | One run can't show how much results vary. |

### Prompts

| Change | Reason |
|---|---|
| Both systems get the same text after a rejected citation. It says how to write a label, and how to refuse. | Different hints would be a hidden advantage. The agent's old text also told it to search, which the baseline can't do. |

The rules, the tool descriptions and the judge's prompt did not change.

### Questions

| Question | Change | Reason |
|---|---|---|
| q27 | Removed "so they can interleave" from the expected answer. | The notes don't say it. |
| q34 | "...and what is the structure involved?" became "...which cache can it empty, and what does that cache store?" | "Structure" could also mean the address space or the page table. |
| q36 | "What does an index speed up..." became "Which kinds of searches does an index speed up..." | The expected answer lists kinds of searches, but the question didn't ask for them. |

### Left alone on purpose

- **Search and top-k:** q42 fails for the baseline because page 1 is ranked 6th and it reads 5 pages. Changing search to fix one known question would be tuning on the test set.
- **The judge:** it is still the same model as the one that answers, and it gives no certainty.
- **q01, q17, q23, q33 and q39:** their verdicts were flagged for a human check. Only a human should settle them.

### What this means for the numbers

- v2 can't be compared directly with the first evaluation: three questions, the citation check and the retry rule are different.
- The changes to q34 and q36 came from reading the first results, so v2 is not an independent test.
