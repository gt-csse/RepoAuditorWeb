import textwrap

import pytest

from RepoAuditorWeb.lib.plugins.github_impl.license_requirements.license import LicenseRequirement
from RepoAuditorWeb.lib.plugins.shared.github_license import GetUndetectableLicenseContext
from RepoAuditorWeb.lib.plugins.shared.github_session import GitHubSession
from RepoAuditorWeb.lib.requirement import EvaluateResult, EvaluateResultValue

from conftest import MyModule, MyQuery


# ----------------------------------------------------------------------
_DOCUMENTATION_URL = (
    "https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features"
    "/customizing-your-repository/licensing-a-repository"
)


# ----------------------------------------------------------------------
_RATIONALE = textwrap.dedent(
    """\
    The default behavior is to require that the repository is licensed under the MIT License.

    ## Reasons for this Default

    - Without a license, default copyright law applies and the author retains all rights; no
      one may reproduce, distribute, or create derivative works from the code. Publishing a
      repository does not by itself grant anyone permission to use it.
    - The MIT License is short, permissive, and widely recognized, which minimizes the review
      burden on anyone deciding whether they may adopt the code.

    ## Reasons to Override this Default

    - The organization standardizes on a different license.
    - The repository incorporates code under a license that requires derived works to carry the
      same terms (for example, the GNU General Public License), which the MIT License cannot
      satisfy.
    - The project intends to require that modifications be shared, which a permissive license
      does not do.

    Note that GitHub identifies the license by comparing the `LICENSE` file against a list of
    known licenses, so an accurate copy of the chosen license is what causes it to be reported.
    """,
)


# ----------------------------------------------------------------------
def _CreateModule(requirement: LicenseRequirement) -> MyModule:
    return MyModule("MyModule", "My description.", [MyQuery("MyQuery", [requirement])])


# ----------------------------------------------------------------------
def _Evaluate(
    license_info: dict | None,
    acceptable_values: list[str] | None = None,
    url: str = "https://github.com/gt-csse/RepoAuditorWeb",
    repository: dict[str, object] | None = None,
    branch: str = "develop",
) -> EvaluateResult:
    requirement = LicenseRequirement()

    return requirement.Evaluate(
        _CreateModule(requirement),
        {
            "repository": repository or {"default_branch": "develop", "license": None},
            "license": license_info,
            "branch": branch,
            "session": GitHubSession(url, None),
        },
        {"skip": False, "value": ["MIT License"] if acceptable_values is None else acceptable_values},
    )


# ----------------------------------------------------------------------
def _ExpectedResolution(branch: str, branch_url: str, licenses: str = "'MIT License'") -> str:
    return textwrap.dedent(
        f"""\
        1) Open the repository's [`{branch}`]({branch_url}) branch.
        2) Add or replace the repository's `LICENSE` file with the text of one of these licenses: {licenses}.
        3) Commit the change to the `{branch}` branch.

        GitHub detects the license from the `LICENSE` file's contents, so the file must contain
        the license text verbatim.

        See [Licensing a repository]({_DOCUMENTATION_URL})
        for more information.
        """,
    )


# ----------------------------------------------------------------------
def test_Construct():
    requirement = LicenseRequirement()

    assert requirement.name == "License"
    assert (
        requirement.description
        == "Validates the license GitHub detects from the repository's LICENSE file; without one, default copyright law reserves all rights to the author."
    )
    assert requirement.requires_explicit_include is False


# ----------------------------------------------------------------------
def test_GetParameters():
    parameters = LicenseRequirement().GetParameters()

    assert list(parameters.keys()) == ["skip", "value"]
    assert parameters["value"].type == list[str]
    assert parameters["value"].default == ["MIT License"]


# ----------------------------------------------------------------------
def test_AcceptableLicense():
    result = _Evaluate({"name": "MIT License"})

    assert result.result == EvaluateResultValue.Success
    assert result.context == (
        "The license 'MIT License' is in the list of acceptable licenses ('MIT License')."
    )
    assert result.resolution is None


# ----------------------------------------------------------------------
# The rationale explains the default whether it passes or fails.
def test_SuccessRationale():
    result = _Evaluate({"name": "MIT License"})

    assert result.rationale == _RATIONALE


# ----------------------------------------------------------------------
def test_ErrorRationale():
    result = _Evaluate({"name": "GPL-3.0"})

    assert result.rationale == _RATIONALE


# ----------------------------------------------------------------------
# The rationale justifies the default, so it does not apply once the requirement is overridden.
def test_ErrorNoRationaleWithNonDefaultValue():
    result = _Evaluate({"name": "GPL-3.0"}, ["Apache License 2.0"])

    assert result.rationale is None


# ----------------------------------------------------------------------
def test_AcceptableLicenseAmongMultiple():
    result = _Evaluate({"name": "Apache License 2.0"}, ["MIT License", "Apache License 2.0"])

    assert result.result == EvaluateResultValue.Success


# ----------------------------------------------------------------------
def test_UnacceptableLicense():
    result = _Evaluate({"name": "GPL-3.0"})

    assert result.result == EvaluateResultValue.Error
    assert result.context == (
        "The license 'GPL-3.0' is not in the list of acceptable licenses ('MIT License')."
    )


# ----------------------------------------------------------------------
def test_UnacceptableLicenseListsAllAcceptableValues():
    result = _Evaluate({"name": "GPL-3.0"}, ["MIT License", "Apache License 2.0"])

    assert result.context == (
        "The license 'GPL-3.0' is not in the list of acceptable licenses"
        " ('MIT License', 'Apache License 2.0')."
    )


# ----------------------------------------------------------------------
def test_UnacceptableLicenseResolution():
    result = _Evaluate({"name": "GPL-3.0"})

    assert result.resolution == _ExpectedResolution(
        "develop", "https://github.com/gt-csse/RepoAuditorWeb/tree/develop"
    )


# ----------------------------------------------------------------------
# A missing license produces the same resolution as an unacceptable one, since both are fixed by
# committing an acceptable LICENSE file.
def test_NoLicenseResolution():
    result = _Evaluate(None, ["MIT License", "Apache License 2.0"])

    assert result.resolution == _ExpectedResolution(
        "develop",
        "https://github.com/gt-csse/RepoAuditorWeb/tree/develop",
        "'MIT License', 'Apache License 2.0'",
    )


# ----------------------------------------------------------------------
# The repository url is derived from the repository under audit rather than hard-coded, so it
# points at an Enterprise host when one is being audited.
def test_ResolutionUsesEnterpriseUrl():
    result = _Evaluate({"name": "GPL-3.0"}, None, "https://github.example.com/o/r")

    assert result.resolution == _ExpectedResolution("develop", "https://github.example.com/o/r/tree/develop")


# ----------------------------------------------------------------------
# Characters that git permits in branch names, such as '#', would otherwise end the link's path.
def test_ResolutionEncodesBranch():
    result = _Evaluate(
        {"name": "GPL-3.0"},
        repository={"default_branch": "fix/#132", "license": None},
        branch="fix/#132",
    )

    assert result.resolution == _ExpectedResolution(
        "fix/#132", "https://github.com/gt-csse/RepoAuditorWeb/tree/fix/%23132"
    )


# ----------------------------------------------------------------------
@pytest.mark.parametrize(
    "license_info",
    [
        None,
        {},
        {"name": None},
    ],
)
def test_NoLicense(license_info):
    result = _Evaluate(license_info)

    assert result.result == EvaluateResultValue.Error
    assert result.context == "No license value was set."


# ----------------------------------------------------------------------
# GitHub detects no license on other branches while the default branch has none, so the absence
# found there is not reported as a missing license, and the resolution adds the license to the default branch.
def test_UndetectableLicense():
    repository: dict[str, object] = {"default_branch": "main", "license": None}

    result = _Evaluate(None, repository=repository)

    assert result.result == EvaluateResultValue.Error
    assert result.context == GetUndetectableLicenseContext(repository, "develop")
    assert result.resolution == _ExpectedResolution(
        "main", "https://github.com/gt-csse/RepoAuditorWeb/tree/main"
    )
    assert result.rationale == _RATIONALE


# ----------------------------------------------------------------------
def test_EmptyAcceptableValues():
    result = _Evaluate({"name": "MIT License"}, [])

    assert result.result == EvaluateResultValue.Error
    assert result.context == "The license 'MIT License' is not in the list of acceptable licenses ()."


# ----------------------------------------------------------------------
def test_Skip():
    requirement = LicenseRequirement()

    result = requirement.Evaluate(_CreateModule(requirement), {}, {"skip": True, "value": ["MIT License"]})

    assert result.result == EvaluateResultValue.Skipped
