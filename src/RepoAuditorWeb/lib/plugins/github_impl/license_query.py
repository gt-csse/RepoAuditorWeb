from typing import cast, override

import requests

from RepoAuditorWeb.lib.plugins.github_impl.license_requirements.license import LicenseRequirement
from RepoAuditorWeb.lib.plugins.shared.github_license import GetLicense
from RepoAuditorWeb.lib.query import Query


# ----------------------------------------------------------------------
class LicenseQuery(Query):
    """Query with Requirements that operate on the license GitHub detects on the evaluated branch."""

    # ----------------------------------------------------------------------
    def __init__(self) -> None:
        super().__init__(
            "License",
            [
                LicenseRequirement(),
            ],
        )

    # ----------------------------------------------------------------------
    @override
    def GetQueryData(self, module_data: dict[str, object]) -> dict[str, object] | None:
        session = cast(requests.Session, module_data["session"])

        response = session.get("")
        response.raise_for_status()

        repository = response.json()
        branch = cast(str | None, module_data["branch"]) or repository["default_branch"]

        module_data["repository"] = repository
        module_data["branch"] = branch
        module_data["license"] = GetLicense(session, branch)

        return module_data

    # ----------------------------------------------------------------------
    @override
    def CleanupQueryData(self, query_data: dict[str, object]) -> None:
        pass  # No cleanup necessary
