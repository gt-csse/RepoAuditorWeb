import pytest
import typer

from typer.models import OptionInfo

from RepoAuditorWeb.impl.repositories import RepositoryOverrides
from RepoAuditorWeb.impl.repository_overrides import ParseRepositoryOverrides
from RepoAuditorWeb.lib.dynamic_parameters import DynamicParameters, TyperParameter
from RepoAuditorWeb.lib.module import Module

from conftest import MyModule


# ----------------------------------------------------------------------
_MODULES: list[Module] = [
    MyModule(
        "Module",
        "description",
        [],
        parameters={
            "url": TyperParameter(str, None, OptionInfo(help="Url")),
            "count": TyperParameter(int, 0, OptionInfo(help="Count")),
            "names": TyperParameter(list[str], [], OptionInfo(help="Names")),
        },
    ),
    MyModule(
        "WithoutUrl",
        "description",
        [],
        parameters={"count": TyperParameter(int, 0, OptionInfo(help="Count"))},
    ),
]

_DYNAMIC_PARAMETERS = DynamicParameters(_MODULES)


# ----------------------------------------------------------------------
def _Parse(section: object) -> RepositoryOverrides:
    return ParseRepositoryOverrides(section, _MODULES, _DYNAMIC_PARAMETERS)


# ----------------------------------------------------------------------
def _ParseError(section: object) -> str:
    with pytest.raises(typer.BadParameter) as ex:
        _Parse(section)

    return ex.value.format_message()


# ----------------------------------------------------------------------
class TestParseRepositoryOverrides:
    # ----------------------------------------------------------------------
    # A config file without the section overrides nothing.
    def test_NoSection(self):
        assert _Parse(None) == {}

    # ----------------------------------------------------------------------
    # Names are matched case-insensitively.
    def test_SettingsAreGroupedByRepository(self):
        overrides = _Parse(
            {
                "My-Repo": {"Module_count": 1, "Module_names": ["a", "b"]},
                "other": {"Module_count": 2},
            },
        )

        assert overrides == {
            "my-repo": {"Module": {None: {"count": 1, "names": ["a", "b"]}}},
            "other": {"Module": {None: {"count": 2}}},
        }

    # ----------------------------------------------------------------------
    def test_LastNameForRepositoryWins(self):
        overrides = _Parse(
            {
                "My-Repo": {"Module_count": 1, "Module_names": ["a", "b"]},
                "my-repo": {"Module_count": 2},
            },
        )

        assert overrides == {"my-repo": {"Module": {None: {"count": 2}}}}

    # ----------------------------------------------------------------------
    # A null value leaves the setting as it is for every other repository.
    def test_NullIsNotOverridden(self):
        overrides = _Parse(
            {"repo": {"Module_count": None, "Module_names": ["a"]}},
        )

        assert overrides == {"repo": {"Module": {None: {"names": ["a"]}}}}

    # ----------------------------------------------------------------------
    @pytest.mark.parametrize("section", ["repo", ["repo"]])
    def test_ErrorSection(self, section):
        assert (
            _ParseError(section)
            == "Invalid value for '--config': 'overrides' must map each repository name to a mapping of settings to values."
        )

    # ----------------------------------------------------------------------
    # Local directory names are not limited to the characters GitHub allows.
    def test_RepositoryNames(self):
        assert _Parse({"My Project+": {"Module_count": 1}}) == {
            "my project+": {"Module": {None: {"count": 1}}},
        }

    # ----------------------------------------------------------------------
    # YAML reads an unquoted name such as '2024' as a number and 'yes' as True.
    @pytest.mark.parametrize(
        ("repository", "expected"),
        [
            (
                2024,
                "Invalid value for '--config': 'overrides' has a repository name that YAML reads as int '2024' rather than text; quote the name as written.",
            ),
            (
                True,
                "Invalid value for '--config': 'overrides' has a repository name that YAML reads as bool 'True' rather than text; quote the name as written.",
            ),
        ],
    )
    def test_ErrorRepositoryNameNotText(self, repository, expected):
        assert _ParseError({repository: {"Module_count": 1}}) == expected

    # ----------------------------------------------------------------------
    def test_ErrorSettings(self):
        assert (
            _ParseError({"repo": ["Module_count"]})
            == "Invalid value for '--config': 'overrides.repo' must map settings to values."
        )

    # ----------------------------------------------------------------------
    def test_ErrorUnknownSetting(self):
        assert (
            _ParseError({"Repo": {"Bogus": 1}})
            == "Invalid value for '--config': 'overrides.Repo.Bogus' is not a setting."
        )

    # ----------------------------------------------------------------------
    def test_ErrorInvalidValue(self):
        assert (
            _ParseError({"repo": {"Module_count": "x"}})
            == "Invalid value for '--config': 'overrides.repo.Module_count': 'x' is not a valid int."
        )

    # ----------------------------------------------------------------------
    def test_ErrorModuleWithoutUrl(self):
        assert (
            _ParseError({"repo": {"WithoutUrl_count": 1}})
            == "Invalid value for '--config': 'overrides.repo.WithoutUrl_count' cannot be overridden, as its module runs only with the first repository."
        )
