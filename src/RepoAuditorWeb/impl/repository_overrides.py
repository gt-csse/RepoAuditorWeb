"""Parses the 'overrides' section of a config file, which applies settings to a single repository of the run."""

from typing import cast, NoReturn, TYPE_CHECKING

import typer

from RepoAuditorWeb.impl.entry_point_utils import ParseDynamicArguments
from RepoAuditorWeb.impl.repositories import AcceptsUrl

if TYPE_CHECKING:
    from RepoAuditorWeb.impl.repositories import RepositoryOverrides
    from RepoAuditorWeb.lib.dynamic_parameters import DynamicParameters
    from RepoAuditorWeb.lib.module import Module


# ----------------------------------------------------------------------
CONFIG_SECTION = "overrides"


# ----------------------------------------------------------------------
def ParseRepositoryOverrides(
    section: object,
    modules: list[Module],
    dynamic_parameters: DynamicParameters,
) -> RepositoryOverrides:
    """Return the arguments to override for each repository."""

    if section is None:
        return {}

    if not isinstance(section, dict):
        _RaiseError(f"'{CONFIG_SECTION}' must map each repository name to a mapping of settings to values.")

    module_names_without_url = {module.name for module in modules if not AcceptsUrl(module)}
    overrides: RepositoryOverrides = {}

    for repository, settings in section.items():
        # YAML reads an unquoted name such as '2024' or 'yes' as another type, which cannot be
        # converted back to the name as written. Names are not otherwise validated, as local
        # directory names are not limited to the characters GitHub allows.
        if not isinstance(repository, str):
            _RaiseError(
                f"'{CONFIG_SECTION}' has a repository name that YAML reads as {type(repository).__name__} '{repository}' rather than text; quote the name as written."
            )

        if not isinstance(settings, dict):
            _RaiseError(f"'{CONFIG_SECTION}.{repository}' must map settings to values.")

        kwargs: dict[str, object] = {}

        for setting, value in cast("dict[str, object]", settings).items():
            path = f"{CONFIG_SECTION}.{repository}.{setting}"

            parameter = dynamic_parameters.dynamic_parameters.get(setting)
            if parameter is None:
                _RaiseError(f"'{path}' is not a setting.")

            # The module's results from the first repository stand in for every repository, so a
            # setting for one repository would be ignored or applied to all of them.
            if dynamic_parameters.argument_lookup[setting].module_name in module_names_without_url:
                _RaiseError(
                    f"'{path}' cannot be overridden, as its module runs only with the first repository."
                )

            # A null value would otherwise replace this repository's value with the built-in default,
            # rather than leave the value that applies to every repository.
            if value is None:
                continue

            # Each setting is converted on its own so that an error can name it.
            try:
                kwargs.update(ParseDynamicArguments({setting: parameter}, {setting: value}))
            except typer.BadParameter as ex:
                _RaiseError(f"'{path}': {ex.message}")

        # A later name for the same repository replaces the earlier one, as YAML does for a repeated key.
        overrides[repository.lower()] = dynamic_parameters.Parse(kwargs)

    return overrides


# ----------------------------------------------------------------------
# ----------------------------------------------------------------------
# ----------------------------------------------------------------------
def _RaiseError(msg: str) -> NoReturn:
    raise typer.BadParameter(msg, param_hint="'--config'")
