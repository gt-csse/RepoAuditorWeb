from typing import cast

import pytest
import requests

from RepoAuditorWeb.lib.plugins.shared.github_license import GetLicense, GetUndetectableLicenseContext

from conftest import FakeGitHubSession


# ----------------------------------------------------------------------
class TestGetLicense:
    # ----------------------------------------------------------------------
    @staticmethod
    def _GetLicense(
        status_code: int,
        payload: object,
        branch_status_code: int = 200,
    ) -> dict[str, object] | None:
        session = FakeGitHubSession(
            {
                "license?ref=develop": (status_code, payload),
                "branches/develop": (branch_status_code, {}),
            },
        )

        return GetLicense(cast(requests.Session, session), "develop")

    # ----------------------------------------------------------------------
    def test_Detected(self):
        assert self._GetLicense(200, {"license": {"name": "MIT License"}}) == {"name": "MIT License"}

    # ----------------------------------------------------------------------
    # GitHub responds with 404 when it detects no license on the branch.
    def test_NotDetected(self):
        assert self._GetLicense(404, {"message": "Not Found"}) is None

    # ----------------------------------------------------------------------
    def test_BranchNotFound(self):
        with pytest.raises(requests.HTTPError):
            self._GetLicense(404, {"message": "Not Found"}, branch_status_code=404)

    # ----------------------------------------------------------------------
    def test_ErrorResponseStatus(self):
        with pytest.raises(requests.HTTPError):
            self._GetLicense(500, None)


# ----------------------------------------------------------------------
class TestGetUndetectableLicenseContext:
    # ----------------------------------------------------------------------
    def test_DefaultBranch(self):
        assert GetUndetectableLicenseContext({"default_branch": "main", "license": None}, "main") is None

    # ----------------------------------------------------------------------
    def test_DefaultBranchHasLicense(self):
        repository: dict[str, object] = {"default_branch": "main", "license": {"name": "MIT License"}}

        assert GetUndetectableLicenseContext(repository, "develop") is None

    # ----------------------------------------------------------------------
    def test_DefaultBranchHasNoLicense(self):
        context = GetUndetectableLicenseContext({"default_branch": "main", "license": None}, "develop")

        assert context == (
            "The license on the `develop` branch could not be checked: GitHub only detects licenses on other "
            "branches when the default branch (`main`) has one, and it does not."
        )
