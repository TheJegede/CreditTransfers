# ADR-003: LLM as Judge, Not Classifier

**Date:** 2026-05-02
**Status:** Accepted

## Context

The system needs a confidence-routed equivalency decision for each course pair. Two architectural choices: (A) LLM produces the primary classification, or (B) a cross-encoder reranker produces the classification and the LLM explains it.

## Decision

The cross-encoder (BAAI/bge-reranker-v2-m3), calibrated via temperature scaling against synthetic ground truth, produces the equivalency classification and confidence score. The LLM (Claude Haiku) receives the top-1 candidate and generates a structured rationale with evidence spans. The LLM does not determine the decision class.

## Consequences

- Cross-encoders are well-understood probabilistic classifiers with calibratable confidence distributions. LLMs are not.
- LLM hallucination risk is contained: the LLM explains a decision already made by a calibrated model, rather than making the decision itself.
- Reranker quality is the critical success factor for accuracy, not LLM quality.
- Citation validation (all evidence_spans must string-match back to source documents) further limits hallucination risk.
- Fallback: if Claude API unavailable, emit cross-encoder-only decision with `fallback_mode=true` and confidence capped at 0.72.
