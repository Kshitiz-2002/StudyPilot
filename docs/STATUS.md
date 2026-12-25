# Status

As of 24 December 2026. All planned features are built. Nothing has run against the real AI model yet, so answer quality is unknown. [BLOCKED](BLOCKED.md) lists what that needs.

## Test output

Backend, against a real Postgres with a fake AI provider:

```text
........................................................................ [ 49%]
........................................................................ [ 98%]
..                                                                       [100%]
146 passed in 8.16s
```

Frontend:

```text
 Test Files  1 passed (1)
      Tests  5 passed (5)
```

Types and style:

```text
Success: no issues found in 55 source files
I001 [*] Import block is un-sorted or un-formatted
  --> tests\test_agent.py:1:1
   |
 1 | / from collections.abc import Callable
 2 | | from uuid import uuid4
 3 | |
 4 | | import pytest
 5 | | from fastapi.testclient import TestClient
 6 | | from sqlalchemy import select
 7 | | from sqlalchemy.orm import Session
 8 | | from tests.pdfs import make_pdf
 9 | | from tests.replies import final_answer, grade_reply, quiz_reply, use_tool
10 | |
11 | | from app.agent.budget import Budget, Limits
12 | | from app.agent.loop import AgentResult, run_agent
13 | | from app.agent.trace import get_run
14 | | from app.models import AgentRun, AgentStep, Document
15 | | from app.providers.base import ProviderError, Usage
16 | | from app.providers.fake import FakeProvider
   | |___________________________________________^
17 |
18 |   AddDocument = Callable[..., Document]
   |
help: Organize imports
   |
7  | from sqlalchemy.orm import Session
   - from tests.pdfs import make_pdf
   - from tests.replies import final_answer, grade_reply, quiz_reply, use_tool
8  |
--------------------------------------------------------------------------------
14 | from app.providers.fake import FakeProvider
15 + from tests.pdfs import make_pdf
16 + from tests.replies import final_answer, grade_reply, quiz_reply, use_tool
17 |
   |

I001 [*] Import block is un-sorted or un-formatted
  --> tests\test_ask.py:1:1
   |
 1 | / from collections.abc import Callable
 2 | |
 3 | | import pytest
 4 | | from fastapi.testclient import TestClient
 5 | | from sqlalchemy import select
 6 | | from sqlalchemy.orm import Session
 7 | | from tests.pdfs import make_pdf
 8 | |
 9 | | from app.models import Document, QueryLog
10 | | from app.providers.base import ProviderError
11 | | from app.providers.fake import FakeProvider
12 | | from app.rate_limit import llm_limiter
13 | | from app.services.ask import answer_question
   | |____________________________________________^
14 |
15 |   ASK = "/api/v1/ask"
   |
help: Organize imports
   |
6  | from sqlalchemy.orm import Session
   - from tests.pdfs import make_pdf
7  |
--------------------------------------------------------------------------------
12 | from app.services.ask import answer_question
13 + from tests.pdfs import make_pdf
14 |
   |

I001 [*] Import block is un-sorted or un-formatted
 --> tests\test_documents.py:1:1
  |
1 | / from collections.abc import Callable
2 | |
3 | | import pytest
4 | | from fastapi.testclient import TestClient
5 | | from tests.pdfs import make_pdf
6 | |
7 | | from app.routes.documents import MAX_UPLOAD_BYTES, title_from
  | |_____________________________________________________________^
8 |
9 |   DOCUMENTS = "/api/v1/documents"
  |
help: Organize imports
  |
4 | from fastapi.testclient import TestClient
  - from tests.pdfs import make_pdf
5 |
6 | from app.routes.documents import MAX_UPLOAD_BYTES, title_from
7 + from tests.pdfs import make_pdf
8 |
  |

I001 [*] Import block is un-sorted or un-formatted
  --> tests\test_eval.py:1:1
   |
 1 | / import json
 2 | |
 3 | | import pytest
 4 | | from sqlalchemy.orm import Session
 5 | | from tests.replies import final_answer, use_tool
 6 | |
 7 | | from app.providers.base import ProviderError
 8 | | from app.providers.fake import FakeProvider
 9 | | from app.tracing import Tracer
10 | | from eval.check_regression import find_regressions
11 | | from eval.data import FOLDER, Question, load_corpus, load_questions
12 | | from eval.metrics import Report, Summary, percentile, to_markdown
13 | | from eval.run_eval import evaluate
   | |__________________________________^
14 |
15 |   QUESTIONS = load_questions(FOLDER / "questions.jsonl")
   |
help: Organize imports
   |
4  | from sqlalchemy.orm import Session
   - from tests.replies import final_answer, use_tool
5  |
--------------------------------------------------------------------------------
12 | from eval.run_eval import evaluate
13 + from tests.replies import final_answer, use_tool
14 |
   |

I001 [*] Import block is un-sorted or un-formatted
  --> tests\test_ingest.py:1:1
   |
 1 | / from collections.abc import Callable
 2 | | from pathlib import Path
 3 | |
 4 | | import pytest
 5 | | from fastapi.testclient import TestClient
 6 | | from sqlalchemy import select, text
 7 | | from tests.pdfs import make_pdf
 8 | |
 9 | | from app.db import SessionLocal
10 | | from app.models import Chunk, Document, User
11 | | from app.providers.base import ProviderError
12 | | from app.providers.fake import FakeProvider
13 | | from app.services.ingest import fail_interrupted_documents, ingest_document
   | |___________________________________________________________________________^
14 |
15 |   DOCUMENTS = "/api/v1/documents"
   |
help: Organize imports
   |
6  | from sqlalchemy import select, text
   - from tests.pdfs import make_pdf
7  |
--------------------------------------------------------------------------------
12 | from app.services.ingest import fail_interrupted_documents, ingest_document
13 + from tests.pdfs import make_pdf
14 |
   |

I001 [*] Import block is un-sorted or un-formatted
  --> tests\test_injection.py:7:1
   |
 5 |   """
 6 |
 7 | / from collections.abc import Callable
 8 | | from uuid import uuid4
 9 | |
10 | | from sqlalchemy.orm import Session
11 | | from tests.replies import final_answer, quiz_reply, use_tool
12 | |
13 | | from app.agent.loop import run_agent
14 | | from app.agent.trace import get_run
15 | | from app.models import Document
16 | | from app.providers.fake import FakeProvider
   | |___________________________________________^
17 |
18 |   AddDocument = Callable[..., Document]
   |
help: Organize imports
   |
10 | from sqlalchemy.orm import Session
   - from tests.replies import final_answer, quiz_reply, use_tool
11 |
--------------------------------------------------------------------------------
15 | from app.providers.fake import FakeProvider
16 + from tests.replies import final_answer, quiz_reply, use_tool
17 |
   |

I001 [*] Import block is un-sorted or un-formatted
  --> tests\test_mcp.py:3:1
   |
 1 |   """Uses the real MCP client against the real app, with HTTP calls handled in memory."""
 2 |
 3 | / from collections.abc import AsyncIterator, Callable
 4 | | from contextlib import asynccontextmanager
 5 | | from typing import Any
 6 | |
 7 | | import anyio
 8 | | import httpx2
 9 | | import pytest
10 | | from fastapi.testclient import TestClient
11 | | from mcp import Client
12 | | from mcp.client.streamable_http import streamable_http_client
13 | | from sqlalchemy import select
14 | | from sqlalchemy.orm import Session
15 | | from tests.replies import grade_reply, quiz_reply
16 | |
17 | | from app.main import app
18 | | from app.mcp_server import mcp_endpoint
19 | | from app.models import AccessToken, Document
20 | | from app.providers.fake import FakeProvider
21 | | from app.rate_limit import llm_limiter
22 | | from app.services.tokens import create_token
   | |____________________________________________^
23 |
24 |   AddDocument = Callable[..., Document]
   |
help: Organize imports
   |
14 | from sqlalchemy.orm import Session
   - from tests.replies import grade_reply, quiz_reply
15 |
--------------------------------------------------------------------------------
21 | from app.services.tokens import create_token
22 + from tests.replies import grade_reply, quiz_reply
23 |
   |

I001 [*] Import block is un-sorted or un-formatted
  --> tests\test_memory.py:1:1
   |
 1 | / from collections.abc import Callable
 2 | | from uuid import uuid4
 3 | |
 4 | | import pytest
 5 | | from fastapi.testclient import TestClient
 6 | | from sqlalchemy import func, select
 7 | | from sqlalchemy.orm import Session
 8 | | from tests.replies import final_answer, quiz_reply, use_tool
 9 | |
10 | | from app.agent.loop import run_agent
11 | | from app.models import Document, QuizAttempt, QuizQuestion
12 | | from app.providers.base import Usage
13 | | from app.providers.fake import FakeProvider
14 | | from app.services.memory import record_attempt, topic_progress
15 | | from app.services.quiz import Grade, Rubric, generate_questions
16 | | from app.tools.context import ToolContext
17 | | from app.tools.registry import ToolError, call_tool
   | |___________________________________________________^
18 |
19 |   AddDocument = Callable[..., Document]
   |
help: Organize imports
   |
7  | from sqlalchemy.orm import Session
   - from tests.replies import final_answer, quiz_reply, use_tool
8  |
--------------------------------------------------------------------------------
16 | from app.tools.registry import ToolError, call_tool
17 + from tests.replies import final_answer, quiz_reply, use_tool
18 |
   |

I001 [*] Import block is un-sorted or un-formatted
 --> tests\test_pdf.py:1:1
  |
1 | / from pathlib import Path
2 | |
3 | | import pytest
4 | | from tests.pdfs import make_pdf
5 | |
6 | | from app.services.pdf import PdfError, extract_pages
  | |____________________________________________________^
help: Organize imports
  |
3 | import pytest
  - from tests.pdfs import make_pdf
4 |
5 | from app.services.pdf import PdfError, extract_pages
6 + from tests.pdfs import make_pdf
7 |
  |

I001 [*] Import block is un-sorted or un-formatted
  --> tests\test_quiz.py:1:1
   |
 1 | / import json
 2 | | from collections.abc import Callable
 3 | |
 4 | | import pytest
 5 | | from sqlalchemy.orm import Session
 6 | | from tests.replies import grade_reply, quiz_reply
 7 | |
 8 | | from app.models import Document
 9 | | from app.providers.base import Usage
10 | | from app.providers.fake import FakeProvider
11 | | from app.services.quiz import Grade, QuizQuestion, generate_questions, grade
12 | | from app.services.structured import BadOutputError
   | |__________________________________________________^
13 |
14 |   AddDocument = Callable[..., Document]
   |
help: Organize imports
   |
5  | from sqlalchemy.orm import Session
   - from tests.replies import grade_reply, quiz_reply
6  |
--------------------------------------------------------------------------------
11 | from app.services.structured import BadOutputError
12 + from tests.replies import grade_reply, quiz_reply
13 |
   |

I001 [*] Import block is un-sorted or un-formatted
  --> tests\test_tools.py:1:1
   |
 1 | / from collections.abc import Callable
 2 | | from typing import Any
 3 | |
 4 | | import pytest
 5 | | from sqlalchemy.orm import Session
 6 | | from tests.replies import grade_reply, quiz_reply
 7 | |
 8 | | from app.models import Document
 9 | | from app.providers.base import ProviderError
10 | | from app.providers.fake import FakeProvider
11 | | from app.services.chunker import chunk_page
12 | | from app.tools.context import ToolContext
13 | | from app.tools.registry import TOOLS, ToolError, call_tool
   | |__________________________________________________________^
14 |
15 |   AddDocument = Callable[..., Document]
   |
help: Organize imports
   |
5  | from sqlalchemy.orm import Session
   - from tests.replies import grade_reply, quiz_reply
6  |
--------------------------------------------------------------------------------
12 | from app.tools.registry import TOOLS, ToolError, call_tool
13 + from tests.replies import grade_reply, quiz_reply
14 |
   |

I001 [*] Import block is un-sorted or un-formatted
  --> tests\test_tracing.py:3:1
   |
 1 |   """Tests with the real Langfuse client, but with spans caught in memory instead of sent."""
 2 |
 3 | / from collections.abc import Callable
 4 | | from uuid import uuid4
 5 | |
 6 | | import langfuse
 7 | | import pytest
 8 | | from opentelemetry.sdk.trace import TracerProvider
 9 | | from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
10 | | from sqlalchemy.orm import Session
11 | | from tests.replies import final_answer, use_tool
12 | |
13 | | from app.agent.loop import run_agent
14 | | from app.models import Document
15 | | from app.providers.base import ProviderError
16 | | from app.providers.fake import FakeProvider
17 | | from app.services.ask import answer_question
18 | | from app.tracing import LangfuseTracer, Tracer, cost, get_tracer, shorten
   | |_________________________________________________________________________^
19 |
20 |   AddDocument = Callable[..., Document]
   |
help: Organize imports
   |
10 | from sqlalchemy.orm import Session
   - from tests.replies import final_answer, use_tool
11 |
--------------------------------------------------------------------------------
17 | from app.tracing import LangfuseTracer, Tracer, cost, get_tracer, shorten
18 + from tests.replies import final_answer, use_tool
19 |
   |

Found 12 errors.
[*] 12 fixable with `--fix`.
```

## What has been checked

| Area | How |
|---|---|
| Upload, search, `/ask`, login | in a browser and over HTTP, with real PDFs and the fake AI provider |
| Agent, quizzes, grading, memory | automated tests with scripted model replies |
| MCP | automated tests with the official client |
| Prompt injection limits | tests in which the model obeys the attacker |
| Langfuse | tests with the real client, but nothing was sent to the service |
| Evaluation | tests with scripted replies; there are no results |
| Production stack | built and started locally over HTTP; pages, API and security headers checked |

## Load test

20 users for 45 seconds against the production stack on a laptop, with fake AI replies and 8 pages per user. This says nothing about real AI latency or a small server.

| Request | Count | Failures | p50 | p95 |
|---|---|---|---|---|
| Search | 199 | 0 | 50 ms | 54 ms |
| Ask | 139 | 0 | 57 ms | 72 ms |
| List documents | 91 | 0 | 5 ms | 7 ms |

About 40 ms of the first two seems to come from how the load tool sends requests. The same search sent with curl took 8 ms.

## Not checked

- Anything with real Gemini or Langfuse accounts
- HTTPS certificates, the server setup script and the deploy workflow
- Rollback, backup and restore
- The CI result on GitHub after the latest pushes

## Known limits

- All 50 evaluation questions are drafts that need a human check.
- With `LLM_PROVIDER=fake` the tutor page can't finish a request, because the fake model can't choose actions. Quick answers work.
- Scanned PDFs without text are rejected.
- Restarting the API fails documents that are still being read.
- The rate limit is per process, so the API must run as one process.
- Other limits are in the [design](design/DESIGN.md#scaling-limits).
