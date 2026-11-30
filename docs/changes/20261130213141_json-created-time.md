---
type: Change
title: Add UTC creation time to the json experience document
description: The json experience document now includes a top-level created field holding the UTC time the document was written, and its schema version is incremented to 5.
tags: [feature, json, schema]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: 2026-11-30T21:31:41Z }
resource: src/RepoAuditorWeb/json_experience.py
---

# Summary

The json experience document includes `created`, the time the document was written, as a UTC ISO 8601 timestamp with second precision (e.g. `2026-11-30T18:45:22Z`). The schema version is incremented to 5, with a new `json_experience_v5.schema.json`.

# Motivation

Meant to support integration with RepoRemedy, a companion tool in development that consumes the document and needs to know when the audit results were produced. UTC keeps the value unambiguous no matter where the audit ran.

# Changes

- `_WriteDocument` writes `created` from `datetime.now(UTC)`, formatted as `%Y-%m-%dT%H:%M:%SZ`.
- `_SCHEMA_VERSION` is 5, and `json_experience_v5.schema.json` requires `created`. Validators don't check `format: date-time` by default, so the schema also constrains `created` with an anchored pattern that matches the emitted format exactly.
- The README example shows `created` and references the v5 schema.
- Tests fix the clock to assert the exact document content, check unmocked that `created` is the current UTC time, and validate unmocked output against the v5 schema.

# Compatibility

- Breaking for consumers that validate against the v4 schema, which disallows additional properties; they must move to v5.
