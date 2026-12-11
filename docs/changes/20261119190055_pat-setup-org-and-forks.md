---
type: Change
title: Clarify PAT setup for organization-owned repositories and forks
description: The README's PAT section now explains which token type and permissions to use for organization-owned repositories, how the repository role limits an audit, and what auditing a fork evaluates.
tags: [docs, pat, readme]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: 2026-11-19T19:00:55Z }
resource: README.md
---

# Summary

The PAT Permissions section of the README now describes the minimal fine-grained token for a full audit, token setup for organization members and outside collaborators, how the repository role limits what any token can see, and how modules behave when auditing a fork.

# Motivation

The permissions table listed what each module needs but not which token type works for a private repository owned by an organization the user doesn't administer, or what to expect when auditing a fork. Users had to piece this together from GitHub's documentation (issue #119).

# Changes

- The PAT Permissions section recommends a fine-grained token and lists the permissions for a full audit.
- Added guidance for organization members and outside collaborators: the token's resource owner and administrator approval, with links to GitHub's steps for creating the token.
- Listed when a fine-grained token cannot reach a repository, and moved classic token setup to `docs/classic_token.md`.
- Explained that the user's repository role limits an audit regardless of the token's permissions, and listed the requirements that report an error for Read and Write users.
- Explained what auditing a fork evaluates compared with upstream.
- The permissions table names the branch update settings under the Write role, and its role column reads "Required repository role".

# Compatibility

- Documentation only: no behavior, option, or json schema changes.
