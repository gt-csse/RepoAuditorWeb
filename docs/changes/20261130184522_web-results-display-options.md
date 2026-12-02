---
type: Change
title: Show or hide resolution and rationale beside the web results
description: Checkboxes beside the web results show or hide each requirement's resolution and rationale immediately, starting from the --no-resolution and --no-rationale flags.
tags: [feature, web, ui, results]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: 2026-11-30T18:45:22Z }
resource: src/RepoAuditorWeb/web_experience_impl/page.py
---

# Summary

"Resolution" and "Rationale" checkboxes sit beside "Sort by" in the Results heading. Clearing one hides that section in every displayed requirement, and checking it again shows the section, without another run. The `--no-resolution` and `--no-rationale` flags decide whether each checkbox starts checked.

# Motivation

The flags were fixed for the life of the web experience, so seeing results without these sections, or with them again, meant restarting with different flags. They only affect how results are displayed and are never passed to a module, so they belong with the results rather than with the options that are sent to modules, and changing them should not require re-evaluating the repository.

# Changes

- The server always renders both sections into the results HTML; `RenderResults` no longer takes `display_resolution` or `display_rationale`.
- The server passes the flags to the page, which renders each checkbox checked or not accordingly.
- CSS hides `.resolution` or `.rationale` within the results while the matching checkbox is cleared, so no script is involved.
- The checkboxes are hidden with "Sort by" when there are no requirements to display.
- Updated the page, server, and results tests.
- Updated the README's results screenshot and its description of `--no-resolution` and `--no-rationale`.

# Compatibility

- No changes to the command line, the console experience, or the json experience or its schema.
- Reloading the page restores the checkboxes to the state the flags set.
