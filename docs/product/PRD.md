# StudyPilot: product requirements

**Status:** draft

## Problem

Students revise from several long PDFs at once. Finding one explanation means searching each file by hand, and keyword search fails when the student doesn't know the author's exact wording. General chatbots answer quickly, but they may not match the course material and rarely show where an answer came from, so the student can't check it.

Practising has a similar gap: textbooks have few exercises, and written answers get no feedback without an instructor.

## Users

- **Primary:** a university student revising from textbooks and lecture notes in PDF form.
- **Secondary:** a self-learner working through an open textbook without an instructor.

## Goals

1. Answer questions from the user's own documents, with a document and page for every answer.
2. Say so when the documents don't contain the answer.
3. Generate practice questions with reference answers from a chosen document.
4. Grade a written answer against a reference using a visible rubric.
5. Measure the quality of retrieval, answers and grading, and publish the results.

## Non-goals

- Replacing an instructor or giving official grades.
- Sharing documents between users, or classroom and team features.
- Reading scanned PDFs (no OCR) or formats other than PDF.
- Answering from general knowledge or the web.
- Native mobile apps. The web UI should work on a phone.

## User stories and acceptance criteria

**1. Account.** As a student, I want my own account so that my documents stay private.
- I can register with an email and password, then log in.
- Another user can't see, search or delete my documents.

**2. Upload.** As a student, I want to upload course PDFs so that I can ask about them.
- PDFs up to 20 MB are accepted. Other file types and larger files get a clear error.
- Upload returns straight away, and I can see the status change to ready or failed.
- A failed document shows a reason.
- Deleting a document also removes it from search.

**3. Ask.** As a student, I want answers with page references so that I can check them.
- Each answer cites at least one document and page, and I can view the supporting snippet.
- If the documents don't cover the question, the app says so and gives no answer.
- I can limit a question to selected documents.

**4. Practise.** As a student, I want practice questions from a document so that I can test myself.
- I choose the document, number of questions and difficulty.
- Each question comes with a reference answer.

**5. Grade.** As a student, I want feedback on a written answer so that I know what I missed.
- I get a score from 0 to 5, a rubric breakdown, and feedback that quotes the reference.

## Success metrics

These are targets set before any measurement. Real results will be published next to them, including any that miss.

| Metric | Measured on | Target |
|---|---|---|
| Retrieval hit rate@5 (hybrid) | about 42 answerable questions | at least 0.85 |
| Refusal accuracy | about 8 unanswerable questions | at least 7 of 8 |
| Faithfulness, scored by an LLM judge | all answered questions | at least 0.90 |
| Grader agreement with a human (quadratic-weighted kappa) | about 40 graded answers | at least 0.60 |
| Search latency, p95 | 10 concurrent users, no LLM call | under 300 ms |

The evaluation sets are small, so treat the results as indicative.

## Constraints

- Runs on one small server (1-2 GB RAM), so no local ML models in production.
- Uses a free-tier LLM API, so requests are rate limited.
- The public demo contains only openly available textbooks and course notes.
