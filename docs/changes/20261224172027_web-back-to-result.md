---
type: Change
title: Offer a way back to a result from its requirement's options
description: After going from a result to its requirement's options, a floating pill in the web experience returns to that result.
tags: [feature, web, results, navigation]
status: stable
generated: { by: claude-code/claude-opus-5-6, at: 2026-12-24T17:20:27Z }
resource: src/RepoAuditorWeb/web_experience_impl/page.py
---

# Summary

Going from a result to its requirement's options in the web experience displays a "Back to result" pill at the bottom of the window. Clicking it scrolls to the result, which is focused and briefly highlighted. The pill can also be closed without leaving the options.

# Motivation

Each result has a button that goes to its requirement's options, but there was no way back. The result can be several screens beneath the options, among many others, so returning to it meant scrolling and searching for it.

# Changes

- The pill is displayed only while the result is below the window. It is withdrawn once it is used or closed, and when the results are discarded by a reset or a new run.
- The pill shares the toast's appearance and position. Going to a requirement's options closes the toast so that the two do not overlap.
- The result is highlighted the same way as the options are when they are reached.
- The close button's cross, in the toast as well as the pill, is level with the text beside it.
