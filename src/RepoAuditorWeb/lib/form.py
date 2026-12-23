"""Translates dynamic parameters into form fields and form values back into arguments."""

import enum
import inspect

from dataclasses import dataclass, field
from pathlib import Path
from types import GenericAlias, UnionType
from typing import get_args, get_origin, TYPE_CHECKING

if TYPE_CHECKING:
    from RepoAuditorWeb.lib.dynamic_parameters import DynamicParameters, TyperParameter


# ----------------------------------------------------------------------
class FieldType(enum.StrEnum):
    """The control used to display a field."""

    Boolean = "boolean"
    # A checkbox has no empty state, so a bool that may also be None needs a control that can
    # express the absent value alongside the two it may hold.
    OptionalBoolean = "optional_boolean"
    Integer = "integer"
    Number = "number"
    Text = "text"
    FilePath = "file_path"
    Choice = "choice"
    List = "list"


# ----------------------------------------------------------------------
@dataclass(frozen=True)
class FormField:
    """A single dynamic parameter as displayed within the form."""

    name: str
    label: str
    type: FieldType
    value: object
    help: str = ""
    choices: list[str] = field(default_factory=list)
    minimum: float | None = None
    maximum: float | None = None
    required: bool = False


# ----------------------------------------------------------------------
@dataclass(frozen=True)
class FormContainer:
    """Fields displayed under a name, along with the field that governs whether they are run."""

    name: str
    fields: list[FormField] = field(default_factory=list)
    description: str = ""

    # Modules and requirements alike are governed by a single field, which the display indicates
    # alongside the name so that it is apparent without expanding the container. One that must be
    # asked for names that field 'include'; one that runs by default names it 'skip'.
    toggle: str | None = None
    toggle_includes: bool = False


# ----------------------------------------------------------------------
@dataclass(frozen=True)
class FormSection(FormContainer):
    """The fields of a single requirement within a module."""

    # Requirements of the same query are displayed together under its name, since what a requirement
    # is asking about is decided by the data its query collects.
    query: str = ""


# ----------------------------------------------------------------------
@dataclass(frozen=True)
class FormGroup(FormContainer):
    """The fields of a module, followed by a section for each of its requirements."""

    sections: list[FormSection] = field(default_factory=list)


# ----------------------------------------------------------------------
def CreateGroups(
    dynamic_parameters: DynamicParameters,
    arguments: dict[str, dict[str | None, dict[str, object]]],
) -> list[FormGroup]:
    """Create the form's display groups from the dynamic parameters and their current values."""

    # A requirement name of None indicates a parameter of the module itself, which is displayed
    # ahead of the requirements rather than in a section of its own.
    groups: dict[str, dict[str | None, list[FormField]]] = {}

    # The query a requirement belongs to is a property of the requirement rather than of any of its
    # parameters, so it is collected once alongside the fields.
    query_lookup: dict[tuple[str, str | None], str] = {}

    for name, parameter in dynamic_parameters.dynamic_parameters.items():
        argument_info = dynamic_parameters.argument_lookup[name]

        value = (
            arguments.get(argument_info.module_name, {})
            .get(argument_info.requirement_name, {})
            .get(argument_info.parameter_name, parameter.default)
        )

        fields = groups.setdefault(argument_info.module_name, {}).setdefault(
            argument_info.requirement_name,
            [],
        )

        if argument_info.query_name is not None:
            query_lookup[(argument_info.module_name, argument_info.requirement_name)] = (
                argument_info.query_name
            )

        # A control is addressed by a single string, so the name that identifies the parameter
        # among all modules is what the page submits its value under.
        fields.append(_CreateField(name, argument_info.parameter_name, parameter, value))

    descriptions = dynamic_parameters.description_lookup

    return [
        _CreateContainer(
            FormGroup,
            name,
            fields.get(None, []),
            descriptions[name][None],
            sections=[
                _CreateContainer(
                    FormSection,
                    requirement_name,
                    requirement_fields,
                    descriptions[name][requirement_name],
                    query=query_lookup.get((name, requirement_name), ""),
                )
                for requirement_name, requirement_fields in fields.items()
                if requirement_name is not None
            ],
        )
        for name, fields in groups.items()
    ]


# ----------------------------------------------------------------------
def CreateCommonContainer(
    dynamic_parameters: DynamicParameters,
    common_arguments: dict[str, object],
) -> FormContainer:
    """Create the container of fields whose values apply to every module that accepts them."""

    return FormContainer(
        _COMMON_CONTAINER_NAME,
        [
            _CreateField(name, name, parameter, common_arguments.get(name, parameter.default))
            for name, parameter in dynamic_parameters.common_parameters.items()
        ],
        _COMMON_CONTAINER_DESCRIPTION,
    )


# ----------------------------------------------------------------------
def ParseCommonValues(
    dynamic_parameters: DynamicParameters,
    values: dict[str, object],
) -> dict[str, object]:
    """Convert values submitted by the form's common fields into arguments of the declared types."""

    return {
        name: _ParseValue(name, parameter, values)
        for name, parameter in dynamic_parameters.common_parameters.items()
    }


# ----------------------------------------------------------------------
def ParseChangedValues(
    dynamic_parameters: DynamicParameters,
    values: dict[str, object],
) -> dict[str, object]:
    """Convert module values that differ from their defaults into the values a config file holds.

    Common values identify and access a single repository, so they are omitted to keep the file reusable.
    """

    results: dict[str, object] = {}

    for name, parameter in dynamic_parameters.dynamic_parameters.items():
        value = _ToConfigValue(_ParseValue(name, parameter, values))

        # An omitted value takes its default when the file is loaded, so only changes are written.
        # A restored default keeps its declared type (e.g. a tuple or a Path), so both sides are
        # converted before comparing.
        if value != _ToConfigValue(parameter.default):
            results[name] = value

    return results


# ----------------------------------------------------------------------
def ParseValues(
    dynamic_parameters: DynamicParameters,
    values: dict[str, object],
) -> dict[str, dict[str | None, dict[str, object]]]:
    """Convert values submitted by the form into structured arguments of the declared types."""

    results: dict[str, dict[str | None, dict[str, object]]] = {}

    for name, parameter in dynamic_parameters.dynamic_parameters.items():
        argument_info = dynamic_parameters.argument_lookup[name]

        results.setdefault(argument_info.module_name, {}).setdefault(
            argument_info.requirement_name,
            {},
        )[argument_info.parameter_name] = _ParseValue(name, parameter, values)

    return results


# ----------------------------------------------------------------------
# ----------------------------------------------------------------------
# ----------------------------------------------------------------------
_INCLUDE_PARAMETER_NAME = "include"
_SKIP_PARAMETER_NAME = "skip"

_LIST_DELIMITER = ","

_COMMON_CONTAINER_NAME = "Common"
_COMMON_CONTAINER_DESCRIPTION = "Values applied to every module that uses them."

# The states of a tri-state boolean, named so that the control reads as the choice being made rather
# than as a value that happens to be empty.
_OPTIONAL_BOOLEAN_NONE = "default"
_OPTIONAL_BOOLEAN_TRUE = "yes"
_OPTIONAL_BOOLEAN_FALSE = "no"

_OPTIONAL_BOOLEAN_VALUES = {True: _OPTIONAL_BOOLEAN_TRUE, False: _OPTIONAL_BOOLEAN_FALSE}

# A parameter that a module requires but declares a default for (so that its absence is reported by
# the module rather than by the command line) says so at the beginning of its help text.
_REQUIRED_HELP_PREFIX = "[REQUIRED]"


# ----------------------------------------------------------------------
def _CreateContainer[ContainerT: FormContainer](
    container_type: type[ContainerT],
    name: str,
    fields: list[FormField],
    description: str,
    **kwargs: object,
) -> ContainerT:
    # Modules and requirements alike contribute exactly one of these.
    toggle = next(
        (
            field
            for field in fields
            if field.label in (_INCLUDE_PARAMETER_NAME, _SKIP_PARAMETER_NAME)
            and field.type == FieldType.Boolean
        ),
        None,
    )

    return container_type(
        name,
        fields,
        description,
        toggle=None if toggle is None else toggle.name,
        toggle_includes=toggle is not None and toggle.label == _INCLUDE_PARAMETER_NAME,
        **kwargs,
    )


# ----------------------------------------------------------------------
def _CreateField(
    name: str,
    label: str,
    parameter: TyperParameter,
    value: object,
) -> FormField:
    resolved_type = _ResolveType(parameter.type)
    field_type = _ResolveFieldType(resolved_type, allows_none=_AllowsNone(parameter.type))
    info = parameter.info

    help_text = getattr(info, "help", None) or ""

    # The display decorates the field rather than repeating the prefix within the help text.
    required = help_text.startswith(_REQUIRED_HELP_PREFIX)
    if required:
        help_text = help_text[len(_REQUIRED_HELP_PREFIX) :].strip()

    choices: list[str] = []

    if field_type == FieldType.Choice:
        assert isinstance(resolved_type, type), resolved_type
        assert issubclass(resolved_type, enum.Enum), resolved_type

        choices = [member.value for member in resolved_type]
        value = value.value if isinstance(value, enum.Enum) else value
    elif field_type == FieldType.List:
        # A control is addressed by a single string, so the items of a list are displayed and
        # submitted as one comma-delimited value.
        value = _LIST_DELIMITER.join(str(item) for item in value) if isinstance(value, list | tuple) else ""
    elif field_type == FieldType.Boolean:
        value = bool(value)
    elif field_type == FieldType.OptionalBoolean:
        # The three states are displayed as the strings that identify them, so the control submits
        # the absent value rather than collapsing it to one of the other two.
        choices = [_OPTIONAL_BOOLEAN_NONE, _OPTIONAL_BOOLEAN_TRUE, _OPTIONAL_BOOLEAN_FALSE]
        value = _OPTIONAL_BOOLEAN_NONE if value is None else _OPTIONAL_BOOLEAN_VALUES[bool(value)]
    elif value is None:
        value = ""

    return FormField(
        name=name,
        label=label,
        type=field_type,
        value=value,
        help=help_text,
        choices=choices,
        minimum=getattr(info, "min", None),
        maximum=getattr(info, "max", None),
        # A parameter with no default cannot be satisfied by omitting it.
        required=required or parameter.default is inspect.Parameter.empty,
    )


# ----------------------------------------------------------------------
def _ResolveType(parameter_type: type | UnionType | GenericAlias) -> type | GenericAlias:
    """Return the meaningful type of an optional parameter (e.g. 'str' for 'str | None')."""

    if isinstance(parameter_type, UnionType):
        return next(
            (arg for arg in get_args(parameter_type) if arg is not type(None)),
            str,
        )

    return parameter_type


# ----------------------------------------------------------------------
def _ResolveFieldType(resolved_type: type | GenericAlias, *, allows_none: bool = False) -> FieldType:
    if get_origin(resolved_type) in (list, tuple):
        return FieldType.List

    if isinstance(resolved_type, type) and issubclass(resolved_type, enum.Enum):
        return FieldType.Choice

    if resolved_type is bool:
        # Every other type recovers None from an empty control, which a checkbox does not have.
        return FieldType.OptionalBoolean if allows_none else FieldType.Boolean

    if resolved_type is int:
        return FieldType.Integer

    if resolved_type is float:
        return FieldType.Number

    if resolved_type is Path:
        return FieldType.FilePath

    return FieldType.Text


# ----------------------------------------------------------------------
def _CoerceValue(parameter: TyperParameter, value: object) -> object:
    resolved_type = _ResolveType(parameter.type)
    field_type = _ResolveFieldType(resolved_type, allows_none=_AllowsNone(parameter.type))

    if field_type == FieldType.Boolean:
        return bool(value)

    if field_type == FieldType.OptionalBoolean:
        # A value that names none of the states is the absent one, so a control that was never set
        # resolves to None rather than to one of the values it could have held.
        if value in (True, False):
            return value

        return {
            _OPTIONAL_BOOLEAN_TRUE: True,
            _OPTIONAL_BOOLEAN_FALSE: False,
        }.get(str(value))

    if field_type == FieldType.List:
        items = (
            list(value)
            if isinstance(value, list | tuple)
            else [item for item in (item.strip() for item in str(value).split(_LIST_DELIMITER)) if item]
        )

        # An empty control means the value was not provided, which is distinct from an empty list.
        if not items:
            if _AllowsNone(parameter.type):
                return None

            if parameter.default is not inspect.Parameter.empty:
                return parameter.default

        item_types = get_args(resolved_type)
        item_type = item_types[0] if item_types else str

        return [item_type(item) for item in items]

    # An empty control means the value was not provided. Modules distinguish a missing value from
    # the empty string (raising when a required value is absent), so the parameter's own default is
    # restored rather than coercing the empty string to the parameter's type.
    if value in (None, ""):
        if _AllowsNone(parameter.type):
            return None

        if parameter.default is not inspect.Parameter.empty:
            return parameter.default

    if field_type == FieldType.Choice:
        assert isinstance(resolved_type, type), resolved_type
        return resolved_type(value)

    # The form submits every value as a string, so the string is what is converted; a value that is
    # not a number raises, which is reported to the page.
    if field_type == FieldType.Integer:
        return int(str(value))

    if field_type == FieldType.Number:
        return float(str(value))

    return str(value)


# ----------------------------------------------------------------------
def _ParseValue(name: str, parameter: TyperParameter, values: dict[str, object]) -> object:
    if name not in values:
        return parameter.default

    value = _CoerceValue(parameter, values[name])
    _VerifyRange(name, parameter, value)

    return value


# ----------------------------------------------------------------------
def _ToConfigValue(value: object) -> object:
    # A YAML safe dump only represents builtin types, and the config file names a choice by its value.
    if isinstance(value, list | tuple):
        return [_ToConfigValue(item) for item in value]

    if isinstance(value, enum.Enum):
        return value.value

    return str(value) if isinstance(value, Path) else value


# ----------------------------------------------------------------------
def _VerifyRange(name: str, parameter: TyperParameter, value: object) -> None:
    # Typer enforces the bounds on the command line, but submitted values never pass through it.
    if not isinstance(value, int | float) or isinstance(value, bool):
        return

    minimum = getattr(parameter.info, "min", None)
    maximum = getattr(parameter.info, "max", None)

    if minimum is not None and value < minimum:
        msg = f"'{name}' must be greater than or equal to {minimum}; '{value}' was provided."
        raise ValueError(msg)

    if maximum is not None and value > maximum:
        msg = f"'{name}' must be less than or equal to {maximum}; '{value}' was provided."
        raise ValueError(msg)


# ----------------------------------------------------------------------
def _AllowsNone(parameter_type: type | UnionType | GenericAlias) -> bool:
    return isinstance(parameter_type, UnionType) and type(None) in get_args(parameter_type)
