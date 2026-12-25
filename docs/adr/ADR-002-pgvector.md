# ADR-002: pgvector over Dedicated Vector Database

**Date:** 2026-05-02
**Status:** Accepted

## Context

The matching engine needs vector similarity search over ~1,000 catalog course embeddings. Options considered: Qdrant, Pinecone, Weaviate (dedicated vector DBs), or pgvector (PostgreSQL extension).

## Decision

Embeddings stored in PostgreSQL via the pgvector extension with an HNSW index (`ef_construction=128`, `m=16`). No separate vector database.

## Consequences

- Eliminates a separate infrastructure component — one DB serves both relational and vector workloads.
- Transactional consistency between decision records and their embedding references is trivially maintained (same transaction).
- pgvector HNSW achieves <10ms query latency at catalog scale (100K–500K vectors).
- Migration path: move to Qdrant if catalog exceeds 2M vectors or if filter-heavy queries (by department, level, credit-hour band) degrade below 50ms P95.
