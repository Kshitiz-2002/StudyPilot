# StudyPilot: product requirements

**Status:** draft

## Summary

StudyPilot is a study tutor that works from the student's own PDFs. It answers questions with page references, writes quizzes, grades written answers, and remembers which topics the student finds hard. An agent decides which of these steps a request needs.

## Problem

Students revise from several long PDFs at once. Finding one explanation means searching each file by hand, and keyword search fails when the student doesn't know the author's wording. General chatbots answer quickly, but they may not match the course material and rarely show where an answer came from.

Two needs go further than a single search:

- Some questions need several passages, such as comparing two methods from different chapters.
- Revising well means knowing what you're weak at. Textbooks have few exercises, written answers get no feedback, and nothing keeps track of progress.

## Users

- **Primary:** a university student revising from textbooks and lecture notes in PDF form.
- **Secondary:** a self-learner working through an open textbook without an instructor.
- **Secondary:** a student who already uses an AI assistant and wants it to work with their StudyPilot notes.

## Goals

1. Answer questions from the user's own documents, with a document and page for every answer.
2. Say so when the documents don't contain the answer.
3. Handle requests that need several steps, and show the student what was done.
4. Quiz the student, grade written answers, and track mastery by topic.
5. Offer the same tools to other AI assistants through MCP.
6. Measure whether the agent beats a simple fixed pipeline, and what it costs, and publish the result either way.

## Non-goals

- Replacing an instructor or giving official grades.
- Acting outside StudyPilot: the agent can't browse the web, send messages or delete anything.
- Multiple cooperating agents.
- Sharing documents between users, or classroom and team features.
- Reading scanned PDFs (no OCR) or formats other than PDF.
- Answering from general knowledge.
- Native mobile apps. The web UI should work on a phone.

## User stories and acceptance criteria

**1. Account.** As a student, I want my own account so that my documents stay private.
- I can register with an email and password, then log in.
- Another user can't see, search or delete my documents, quizzes or progress.

**2. Upload.** As a student, I want to upload course PDFs so that I can study from them.
- PDFs up to 20 MB are accepted. Other file types and larger files get a clear error.
- Upload returns straight away, and I can see the status change to ready or failed.
- A failed document shows a reason.
- Deleting a document also removes it from search.

**3. Ask.** As a student, I want answers with page references so that I can check them.
- Each answer cites at least one document and page, and I can view the supporting snippet.
- If the documents don't cover the question, the app says so and gives no answer.

**4. Multi-step help.** As a student, I want to ask for something that takes several steps so that I don't have to break it down myself.
- "Compare X and Y" can use passages from different pages or documents, and cites each one.
- I can see which steps the tutor took.
- If it reaches its limits, it tells me it couldn't finish and doesn't guess.

**5. Quiz and feedback.** As a student, I want to be quizzed and graded so that I know what I missed.
- I can ask for questions on a document, with a topic, number and difficulty.
- The reference answer stays hidden until I've answered.
- I get a score from 0 to 5, a rubric breakdown, and feedback that quotes the reference.

**6. Progress.** As a student, I want to see my weak topics so that I know what to revise.
- Each graded answer updates my mastery of its topic.
- "What should I revise?" uses my own results.
- With no graded answers yet, it says so.

**7. Other assistants.** As a student, I want to connect my AI assistant to StudyPilot so that it can use my notes.
- I can create a named access token, and revoke it at any time.
- A connected assistant can reach only my data.

## Success metrics

These are targets set before any measurement. Real results will be published next to them, including any that miss.

The **baseline** is a fixed pipeline: one search, one prompt, one answer. The agent has to justify its extra cost against it, on the same questions with the same model.

| Metric | Measured on | Target |
|---|---|---|
| Accuracy, multi-step questions | about 12 questions | agent at least 15 points above baseline |
| Accuracy, all answerable questions | about 42 questions | agent at least 0.80, and no worse than baseline |
| Citation correctness | all answered questions | at least 0.90 |
| Refusal accuracy | about 8 unanswerable questions | at least 7 of 8 |
| Cost per answer | all questions | agent at most 5 times the baseline |
| Latency, p95 | all questions | baseline under 5 s, agent under 20 s |
| Search latency, p95 | 10 concurrent users, no LLM call | under 300 ms |
| Access to another user's data | automated tests, including injected instructions | zero cases |

The evaluation sets are small, so treat the results as indicative.

## Constraints

- Runs on one small server (1-2 GB RAM), so no local ML models in production.
- Uses a free-tier LLM API, so requests are rate limited. An agent run makes several LLM calls, so this matters more than it did for the baseline.
- The public demo contains only openly available textbooks and course notes.
