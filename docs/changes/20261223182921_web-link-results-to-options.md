---
type: Change
title: Link each web result to its requirement's options
description: Each result in the web experience has a button that opens its requirement's options in the form.
tags: [feature, web, results, navigation]
status: stable
generated: { by: claude-code/claude-opus-5-6, at: 2026-12-23T18:29:21Z }
resource: src/RepoAuditorWeb/web_experience_impl/page.py
---

# Summary

Each result in the web experience has a sliders button that goes to its requirement's options in the form. The module and query containing the options are expanded, and the options are scrolled into view beneath the header, focused, and briefly highlighted.

# Motivation

A result is often what prompts a change to its requirement's options. Those options can be several screens above the result, collapsed within their module and query, so changing one meant scrolling back and searching for it.

# Changes

- A result finds its options by the module and requirement it names. A result without options in the form has no button.
- Clicking the button does not expand or collapse the result that contains it.
- The button is an icon so that repeating it on every result adds little clutter; a tooltip and accessible label describe it.
- The scroll is immediate rather than smooth when the user prefers reduced motion, as it already was when a run begins.
- The icon markup is shared with the file picker's existing button, whose appearance is unchanged.
