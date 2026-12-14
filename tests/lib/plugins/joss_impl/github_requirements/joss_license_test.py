import textwrap

import pytest

from RepoAuditorWeb.lib.plugins.joss_impl.github_requirements.license import LicenseRequirement
from RepoAuditorWeb.lib.plugins.joss_impl.module import JOSSModule
from RepoAuditorWeb.lib.plugins.shared.github_license import GetUndetectableLicenseContext
from RepoAuditorWeb.lib.requirement import EvaluateResult, EvaluateResultValue


# ----------------------------------------------------------------------
_HTML_URL = "https://github.com/o/r"


# ----------------------------------------------------------------------
def _Evaluate(
    license_info: dict | None,
    repository: dict[str, object] | None = None,
    branch: str = "develop",
) -> EvaluateResult:
    return LicenseRequirement().Evaluate(
        JOSSModule(),
        {
            "repository": repository or {"default_branch": "develop", "license": None, "html_url": _HTML_URL},
            "license": license_info,
            "branch": branch,
        },
        {"skip": False},
    )


# ----------------------------------------------------------------------
def _ExpectedResolution(branch: str, branch_url: str) -> str:
    return textwrap.dedent(
        f"""\
        Add a LICENSE file to the root of the [`{branch}`]({branch_url}) branch that contains the unmodified text of an
        [OSI-approved license](https://opensource.org/licenses), such as the
        [MIT License](https://choosealicense.com/licenses/mit/),
        [Apache License 2.0](https://choosealicense.com/licenses/apache-2.0/), or
        [GNU General Public License v3.0](https://choosealicense.com/licenses/gpl-3.0/).
        """,
    )


# ----------------------------------------------------------------------
@pytest.mark.parametrize(
    ("license_info", "expected_result", "expected_context"),
    [
        (
            {"spdx_id": "MIT"},
            EvaluateResultValue.Success,
            "GitHub detected the OSI-approved license `MIT`.",
        ),
        (None, EvaluateResultValue.Error, "GitHub did not detect a license in the repository."),
        (
            {"spdx_id": "NOASSERTION"},
            EvaluateResultValue.Error,
            "GitHub found a license file but could not identify the license within it.",
        ),
        (
            {"spdx_id": "CC0-1.0"},
            EvaluateResultValue.Error,
            "GitHub detected the license `CC0-1.0`, which is not approved by the OSI.",
        ),
    ],
)
def test_Evaluate(license_info, expected_result, expected_context):
    result = _Evaluate(license_info)

    assert result.result == expected_result
    assert result.context == expected_context
    assert (result.resolution is None) is (expected_result == EvaluateResultValue.Success)
    assert result.rationale is not None


# ----------------------------------------------------------------------
# The license is detected on the evaluated branch, so that is where the resolution adds it.
def test_ErrorResolution():
    result = _Evaluate(None)

    assert result.resolution == _ExpectedResolution("develop", f"{_HTML_URL}/tree/develop")


# ----------------------------------------------------------------------
# Characters that git permits in branch names, such as '#', would otherwise end the link's path.
def test_ErrorResolutionEncodesBranch():
    result = _Evaluate(
        None,
        {"default_branch": "fix/#132", "license": None, "html_url": _HTML_URL},
        branch="fix/#132",
    )

    assert result.resolution == _ExpectedResolution("fix/#132", f"{_HTML_URL}/tree/fix/%23132")


# ----------------------------------------------------------------------
# GitHub detects no license on other branches while the default branch has none, so the absence
# found there is not reported as a missing license, and the resolution adds the license to the default branch.
def test_UndetectableLicense():
    repository: dict[str, object] = {"default_branch": "main", "license": None, "html_url": _HTML_URL}

    result = _Evaluate(None, repository)

    assert result.result == EvaluateResultValue.Error
    assert result.context == GetUndetectableLicenseContext(repository, "develop")
    assert result.resolution == _ExpectedResolution("main", f"{_HTML_URL}/tree/main")
    assert result.rationale is not None
