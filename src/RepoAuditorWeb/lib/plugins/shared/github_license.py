from urllib.parse import quote

import requests


# ----------------------------------------------------------------------
def GetLicense(
    session: requests.Session,
    branch: str,
) -> dict[str, object] | None:
    """Return the license GitHub detects on the branch, or None when it detects none."""

    # The repository's own license field describes only the default branch.
    response = session.get("license", params={"ref": branch})

    if response.status_code == requests.codes.not_found:
        # GitHub also responds with 404 when the branch does not exist, which must not be reported as a missing license.
        session.get(f"branches/{quote(branch)}").raise_for_status()

        return None

    response.raise_for_status()

    return response.json()["license"]


# ----------------------------------------------------------------------
def GetUndetectableLicenseContext(repository: dict[str, object], branch: str) -> str | None:
    """Return why GitHub cannot detect the branch's license, or None when it can."""

    default_branch = repository["default_branch"]

    # Undocumented, but observed: while the default branch has no license, GitHub reports none on
    # every other branch, so a missing license there says nothing about the branch itself.
    if branch == default_branch or repository["license"] is not None:
        return None

    return (
        f"The license on the `{branch}` branch could not be checked: GitHub only detects licenses on other "
        f"branches when the default branch (`{default_branch}`) has one, and it does not."
    )
