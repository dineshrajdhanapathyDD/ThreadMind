# ThreadMind Project Steering

## Project Identity
ThreadMind is a scientific research knowledge reconstruction model.

## Core Objective
Reconstruct relationships between fragmented scientific research records using evidence-grounded model outputs.

## Non-negotiable principles
- Never fabricate scientific claims, papers, DOIs or citations.
- Every relationship must reference supplied source records.
- Distinguish evidence from speculation.
- Explicitly identify insufficient evidence.
- Never infer causation from correlation.
- Preserve research source attribution.
- Distinguish synthetic training data from real research data.
- Maintain dataset versioning and reproducibility.

## Adaption Integration
The Adaption integration is the `adaption` Python SDK (0.20.0). See docs/ADAPTION_INTEGRATION.md for the verified API surface.
Use only verified commands, APIs and documented capabilities. Never invent platform functionality.
Preserve existing credentials and configuration. Never print ADAPTION_API_KEY.
Quote credits with `estimate=True` and get user approval before any credit-consuming call.

## Development Principles
- Build incrementally.
- Validate every dataset.
- Maintain independent evaluation data.
- Compare customized models against their original baselines.
- Never invent training or evaluation results.
- Never publish weights without verifying the checkpoint.
- Protect API credentials and research data.

## Definition of Success
A specialized, evaluated, documented and openly released scientific knowledge reconstruction model, not merely a chatbot or frontend.
