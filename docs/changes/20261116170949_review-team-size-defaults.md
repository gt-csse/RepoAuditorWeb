---
type: Change
title: Team-size defaults in the review requirements' help
description: The RequiredApprovals, RequireReviewFromSpecificTeams, and RequireReviewFromCodeOwners options state the value each expects for every team size in their help.
tags: [text, requirements, team-size]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: 2026-11-16T17:09:49Z }
resource: src/RepoAuditorWeb/lib/plugins/github_impl/ruleset_requirements
---

# Summary

The options of the three requirements whose default value depends on the GitHub module's team size now state that value in their help, which appears in both the command line help and the web form. RequiredApprovals and RequireReviewFromSpecificTeams list the value for each team size, and RequireReviewFromCodeOwners states that it is required only for large teams.

# Motivation

The help said only that the option overrode "the value implied by the team size" without saying what that value was, so it was revealed only in the rationale after a run.

# Changes

- Each option's help states its default for each team size:
  - RequiredApprovals: `0` for `solo`, `1` for `small`, and `2` for `large`.
  - RequireReviewFromSpecificTeams: `0` for `solo`, `0` for `small`, and `1` for `large`.
  - RequireReviewFromCodeOwners: required only for `large`.
- Updated the tests to assert the help.

# Compatibility

- No changes to evaluation, defaults, descriptions, or the command line options; only help text changed.
