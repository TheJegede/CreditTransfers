# ADR-001: Modular Monolith over Microservices

**Date:** 2026-05-02
**Status:** Accepted

## Context

The matching engine, decision policy, and review API all share tight data dependencies. A microservices split would require serialized inter-service calls for every matching decision, adding latency and complexity at no benefit for a single-institution demo workload.

## Decision

The backend is a single FastAPI application. Service boundaries exist only at natural I/O seams: Celery workers (async OCR + embedding jobs), MinIO (transcript storage), and Redis (task queue + cache). These are decoupled via message passing, not HTTP.

## Consequences

- Zero-latency in-process calls between matching engine, calibration, and routing logic.
- Simpler deployment: one Docker image for the API, one for the worker.
- In a production multi-tenant SaaS context: extract the matching engine to a separate service behind an API gateway when horizontal scaling is required.
