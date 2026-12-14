import pytest
import requests

from RepoAuditorWeb.lib.plugins.github_impl.license_query import LicenseQuery

from conftest import FakeGitHubSession


# ----------------------------------------------------------------------
_LICENSE = {"name": "MIT License"}
_REPOSITORY = {"default_branch": "main", "license": None}


# ----------------------------------------------------------------------
def _CreateSession(branch: str) -> FakeGitHubSession:
    return FakeGitHubSession(
        {
            "": (200, _REPOSITORY),
            f"license?ref={branch}": (200, {"license": _LICENSE}),
        },
    )


# ----------------------------------------------------------------------
def test_Construct():
    query = LicenseQuery()

    assert query.name == "License"
    assert [requirement.name for requirement in query.requirements] == ["License"]


# ----------------------------------------------------------------------
# Without a specified branch, the license is detected on the default branch.
def test_DefaultBranch():
    session = _CreateSession("main")
    module_data: dict[str, object] = {"session": session, "branch": None}

    query_data = LicenseQuery().GetQueryData(module_data)

    assert query_data is module_data
    assert query_data == {
        "session": session,
        "repository": _REPOSITORY,
        "branch": "main",
        "license": _LICENSE,
    }
    assert session.requested_urls == ["", "license?ref=main"]


# ----------------------------------------------------------------------
# The license is detected on the specified branch rather than on the default branch.
def test_SpecifiedBranch():
    session = _CreateSession("develop")

    query_data = LicenseQuery().GetQueryData({"session": session, "branch": "develop"})

    assert query_data is not None
    assert query_data["branch"] == "develop"
    assert query_data["license"] == _LICENSE
    assert session.requested_urls == ["", "license?ref=develop"]


# ----------------------------------------------------------------------
def test_ErrorResponseStatus():
    session = FakeGitHubSession({"": (404, None)})

    with pytest.raises(requests.HTTPError):
        LicenseQuery().GetQueryData({"session": session, "branch": None})
