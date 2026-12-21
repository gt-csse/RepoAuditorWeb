---
type: Change
title: Export the web settings to a config file
description: An Export Settings button saves the form's changed values as a YAML file that --config loads.
tags: [feature, web, ui, yaml, config]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: 2026-12-18T15:23:57Z }
resource: src/RepoAuditorWeb/web_experience_impl/server.py
---

# Summary

An "Export Settings" button at the right end of the web form's action bar saves the form's module settings as a YAML configuration file that `--config` loads, with a default filename of `<RepoName>_Settings.yaml` (e.g. `MyRepo_Settings.yaml`). Only settings that differ from their defaults are written; omitted settings take their defaults when the file is loaded. The common values (`url`, `pat`, and `branch`) are not written. The window opens a save dialog; a browser downloads the file instead.

# Motivation

Reusing settings in a later audit meant applying them manually again or writing a configuration file by hand. Exporting lets settings be configured once in the web experience and applied to future audits by passing the file to `--config`. A file listing every default would hide the few settings that were changed, so only changes are exported.

# Changes

- A new `/api/config` endpoint, guarded by the page's token like `/api/execute`, converts the submitted values as a run would and returns the YAML and its filename. Invalid values are reported to the page rather than saved.
- `ParseChangedValues` returns the module values keyed by their config file names, omitting those equal to their defaults. Both a value and its default are converted to what the file holds before comparing, so a plugin default such as a `Path` or a tuple is not mistaken for a change, whether it is entered or restored by clearing its field.
- Module settings passed on the command line when the page is launched only seed the form, so they are exported unless set back to their defaults.
- The common values are omitted because they identify and access a single repository: the file can then be shared and used with any repository, and holds neither credentials nor paths specific to one machine. The `url` only names the file.
- The YAML keeps the form's order (each module, then its requirements), writes choices by their values, and leaves non-ASCII characters unescaped so the file stays readable.
- The filename has no timestamp, unlike the results export, as a settings file is reused and replaced rather than kept per run.
- The page's file saving and request helpers are shared by the results and settings exports.
- The button sits on the same line as Execute and Reset, rather than beside the results' Export JSON, as it exports the form's settings rather than the results.
- The README describes the button and its filename.
- Updated the form, page, and server tests.

# Compatibility

- No changes to the command line, the console experience, or the json experience.
