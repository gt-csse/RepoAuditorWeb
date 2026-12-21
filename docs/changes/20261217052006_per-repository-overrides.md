---
type: Change
title: Add per-repository settings to the config file
description: A config file's `overrides` section applies settings to individual repositories when a run audits several repositories.
tags: [feature, config, overrides, multiple-repositories]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: 2026-12-17T05:20:06Z }
resource: src/RepoAuditorWeb/impl/repository_overrides.py
---

# Summary

A config file's `overrides` section maps a repository name to settings that apply only to that repository. The settings use the same keys and validation as the rest of the file and replace the values that apply to every other repository, including those provided on the command line. Names are matched regardless of case, and a `null` value leaves a setting unchanged.

# Motivation

Every repository in a multi-repository run received the same settings, so a repository with legitimately different needs, such as a template repository, always reported failures or had to be audited separately.

# Changes

- New `impl/repository_overrides.py`: `ParseRepositoryOverrides` validates the section before any repository is resolved, so an invalid override is a usage error. It reports an unknown setting, an invalid value, and a setting of a module that does not accept a url, which runs only with the first repository; its results stand in for all of them.
- `InvokeForEachRepository` applies a repository's overrides to its copy of the arguments; each experience passes the overrides through.
- `GetRepositoryName` identifies a repository by the last segment of its url, without a `.git` suffix, so a local directory such as `my-repo.git` matches `my-repo`.
- `Module.AcceptsUrl` is shared by `DisableModulesWithoutUrl` and the override validation.
- `entry_point_utils.ParseDynamicArguments` converts override values as Typer converts config file values, and `dynamic_command` accepts a `typer.Context` parameter so the entry point can read the section, which is not an option.

# Decisions

- Settings for a repository that is not audited are ignored without a warning, so a config file can be shared by runs that audit different repositories. This matches tools such as SSH and git config, whose conditional sections are silent when they do not match. Setting names are still validated, so a misspelled setting is an error.
- Repository names are not validated against GitHub's naming rules, as local directory names are not limited to them. When a repository is named more than once, such as `my-repo` and `My-Repo`, only the last entry's settings apply. This matches YAML, which keeps only the last of a repeated key, so the two cases behave alike; detecting a repeated key would require replacing the config file's loader. A name that YAML reads as another type, such as `2024` or `yes`, is an error rather than being converted to text, as the conversion cannot restore the name as written; `yes` becomes `True`, and `1.10` becomes `1.1`.
- Overrides apply only to repositories provided with `--url`. Without one, the web form collects the repository, so there is no name to match at the start of the run.
- A repository reached through a symlink in a local wildcard directory is named after its target, which its override must use. Naming it after the symlink was deferred, as the case is rare and the change added complexity.
