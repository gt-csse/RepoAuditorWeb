---
type: Change
title: Evaluate the specified branch's license
description: The GitHub and JOSS License requirements now evaluate the license GitHub detects on the specified branch instead of the default branch's, and explain when GitHub cannot detect it.
tags: [bug, github, joss, license, branch]
status: stable
generated: { by: claude-code/claude-opus-5-5, at: 2026-12-15T17:00:00Z }
resource: src/RepoAuditorWeb/lib/plugins/shared/github_license.py
---

# Summary

The GitHub and JOSS License requirements evaluate the license GitHub detects on the branch being evaluated, which is the default branch unless `--branch` is specified. Their resolutions link to that branch, or to the default branch when the license could not be checked. When the evaluated branch is not the default and the default branch has no license, they report an error explaining that the branch's license could not be checked, rather than reporting it as missing.

# Motivation

The license was read from the repository's metadata, which describes only the default branch. A license on the evaluated branch was ignored, so the default branch's license was reported instead, or "No license value was set" when the default branch had none (#132).

GitHub detects each branch's license separately, but, undocumented, it detects none on any branch while the default branch has none. A missing license on another branch therefore cannot be attributed to that branch. It remains an error, because the branch's license cannot be verified until the default branch has one.

# Changes

- New `shared/github_license.py`:
  - `GetLicense` fetches the license from `license?ref=<branch>`. GitHub also responds with 404 when the branch does not exist, so a 404 is followed by a branch lookup, and a nonexistent branch raises an error rather than being reported as a missing license.
  - `GetUndetectableLicenseContext` explains when the evaluated branch's license cannot be detected; both License requirements report it as an error whose resolution adds a license to the default branch.
- The GitHub License requirement moved from `StandardQuery` to a new `LicenseQuery`, since the branch's license needs a separate, branch-specific request. A nonexistent branch therefore fails only the License requirement, not the Standard requirements.
- The resolutions link to the evaluated branch and direct the user to add the `LICENSE` there, or link to the default branch when the license could not be checked.

# Unchanged

Requirements should evaluate the specified branch. These were left as is because they concern the default branch by definition:

- `DefaultBranch` validates the default branch's name.
- `ProtectedDefaultBranch` validates the default branch's protection; the specified branch's protection is evaluated by the ruleset and classic branch protection requirements.

JOSS `Contributors` still counts the default branch's contributors, because GitHub lists contributors for the default branch only; counting another branch's would require reading every commit on it. Whether to change this is left to a separate decision.

The ruleset, classic branch protection, JOSS `DevelopmentHistory`, and cloned-repository requirements already evaluated the specified branch; the remaining requirements evaluate repository-wide settings.
