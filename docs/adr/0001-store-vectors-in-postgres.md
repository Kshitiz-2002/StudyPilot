# 1. Store vectors in Postgres with pgvector

**Status:** accepted

## Context

Search needs three things: relational data (users, documents), keyword search, and nearest-neighbour search over embeddings. A dedicated vector database such as Qdrant or Pinecone would handle only the last one. The app runs on one small server with 1-2 GB of RAM and expects thousands of chunks, not millions.

## Decision

Use PostgreSQL 16 with the pgvector extension for everything.

## Consequences

**Good**
- One system to run, secure and back up.
- Chunks, their vectors and the document status are saved in one transaction, so they can't disagree.
- Deleting a document removes its vectors through a foreign key, with no second system to sync.
- Vector search, keyword search and filtering by user all happen in SQL.

**Bad**
- Vector search competes with everything else for the same memory and CPU.
- The HNSW index filters after scanning, so a user who owns few of the chunks may get fewer results than requested.
- It can't be scaled separately from the rest of the database.

## Revisit when

The index no longer fits in memory, or search latency misses its target because of index size.
