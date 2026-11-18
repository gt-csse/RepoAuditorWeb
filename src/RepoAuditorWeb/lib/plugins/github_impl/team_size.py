"""Contains the TeamSize enum."""

from enum import StrEnum


# ----------------------------------------------------------------------
class TeamSize(StrEnum):
    """The size of the team maintaining the repository. Solo (1 engineer), Small (2-5 engineers), or Large (6+ engineers)."""

    Solo = "solo"
    Small = "small"
    Large = "large"

    # ----------------------------------------------------------------------
    @classmethod
    def DescribeDefaults(cls, default_values: dict[TeamSize, int]) -> str:
        """Describe the default value for each team size, for use in a parameter's help."""

        *others, last = (f"{default_values[team_size]} for '{team_size.value}'" for team_size in cls)

        return f"{', '.join(others)}, and {last} teams"
