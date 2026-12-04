---
type: Change
title: Cap opentelemetry-api below 1.46 to fix the startup crash under uvx
description: RepoAuditorWeb now requires opentelemetry-api<1.46, so fresh installs no longer crash on the first request with a get_logger() TypeError.
tags: [bug, dependencies, packaging]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: 2026-12-04T20:40:42Z }
resource: pyproject.toml
---

# Summary

`pyproject.toml` declares `opentelemetry-api<1.46` as a direct dependency, and `uv.lock` pins it to 1.45.3.

# Motivation

`uvx RepoAuditorWeb` v0.84.0 crashed on the first HTTP request (#137). `uvx` ignores `uv.lock`, so it installed FastAPI 0.165, whose telemetry middleware calls `get_logger()` with positional arguments, alongside opentelemetry-api 1.46, which made those arguments keyword-only. The lock pins FastAPI 0.141.1, which does not use opentelemetry-api, so `uv run` was unaffected.

# Changes

- Added `opentelemetry-api<1.46` to the project dependencies.
- Regenerated `uv.lock`.

# Compatibility

- Remove the cap once FastAPI passes these arguments by keyword or opentelemetry-api accepts them positionally again.
- Users of `uvx RepoAuditorWeb` receive the fix only after a new release is published.
