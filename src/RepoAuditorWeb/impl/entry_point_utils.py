import copy
import inspect
import secrets
import socket
import sys

from typing import Annotated, get_args, get_origin, TYPE_CHECKING

import typer

from typer_config import use_yaml_config

from RepoAuditorWeb import __version__, APP_NAME
from RepoAuditorWeb.lib.dynamic_parameters import TyperParameter

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from typer.models import CommandFunctionType


# ----------------------------------------------------------------------
def GetUnusedPort() -> int:
    """Return an unused port number on the local machine."""

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


# ----------------------------------------------------------------------
def ResolvePort(port: int | None) -> int:
    """Resolve the port number to use for the server."""

    return port or GetUnusedPort()


# ----------------------------------------------------------------------
def ResolveToken(token: str | None) -> str:
    """Resolve the token to use for the server."""

    return token or secrets.token_urlsafe(32)


# ----------------------------------------------------------------------
def VersionCallback(value: bool) -> None:  # noqa: FBT001
    """Display the version number and exit."""

    if value:
        sys.stdout.write(f"{APP_NAME} v{__version__}\n")
        raise typer.Exit()


# ----------------------------------------------------------------------
def dynamic_command(
    app: typer.Typer,
    dynamic_parameters: dict[str, TyperParameter],
    **app_command_kwargs,
) -> Callable[[CommandFunctionType], CommandFunctionType]:
    """Decorate a function to create a Typer command that supports dynamic parameters.

    Example:
        @dynamic_command(app, dynamic_parameters, help="My command help text")
        def my_command(fixed_param: str, **kwargs):
            # Command implementation here
            pass

    """

    dynamic_annotations = {name: _CreateAnnotation(name, param) for name, param in dynamic_parameters.items()}

    # ----------------------------------------------------------------------
    def Wrapper(original_func: CommandFunctionType) -> CommandFunctionType:

        signature = inspect.signature(original_func)

        original_params = {
            name: param
            for name, param in signature.parameters.items()
            if param.kind not in (inspect.Parameter.VAR_KEYWORD, inspect.Parameter.VAR_POSITIONAL)
        }

        fixed_names = tuple(original_params)
        fixed_parameters = {name: _CreateTyperParameter(param) for name, param in original_params.items()}
        fixed_annotations = {
            name: param.type if param.info is None else Annotated[param.type, param.info]  # ty: ignore[invalid-type-form]
            for name, param in fixed_parameters.items()
        }

        # ----------------------------------------------------------------------
        def Invoker(**all_kwargs) -> object:
            fixed = {name: all_kwargs.pop(name) for name in fixed_names}
            return original_func(**fixed, **all_kwargs)

        # ----------------------------------------------------------------------

        Invoker.__name__ = original_func.__name__  # ty: ignore[unresolved-attribute]
        Invoker.__doc__ = original_func.__doc__
        Invoker.__signature__ = inspect.Signature(  # ty: ignore[unresolved-attribute]
            parameters=_CreateSignatureParameters(fixed_parameters, fixed_annotations)
            + _CreateSignatureParameters(dynamic_parameters, dynamic_annotations),
        )
        Invoker.__annotations__ = {**fixed_annotations, **dynamic_annotations}

        # The config decorator is applied to the synthesized signature because appending its
        # parameter to the original function would place it after '**kwargs'.
        configured_invoker = use_yaml_config()(Invoker)

        # The config parameter is appended by the decorator, but is moved first so that it is the
        # first option listed in help. All parameters are keyword-only, so the order is otherwise
        # insignificant.
        configured_signature = inspect.signature(configured_invoker)
        *other_params, config_param = configured_signature.parameters.values()

        configured_invoker.__signature__ = configured_signature.replace(  # ty: ignore[unresolved-attribute]
            parameters=[config_param, *other_params],
        )

        return app.command(**app_command_kwargs)(configured_invoker)  # ty: ignore[invalid-return-type]

    # ----------------------------------------------------------------------

    return Wrapper


# ----------------------------------------------------------------------
def ParseDynamicArguments(
    dynamic_parameters: dict[str, TyperParameter],
    values: dict[str, object],
) -> dict[str, object]:
    """Return values, keyed by dynamic parameter name, validated and converted as they are from a config file.

    Raises typer.BadParameter for an invalid value.
    """

    annotations = {name: _CreateAnnotation(name, param) for name, param in dynamic_parameters.items()}

    # ----------------------------------------------------------------------
    def Parser(**kwargs) -> dict[str, object]:
        return {name: kwargs[name] for name in values}

    # ----------------------------------------------------------------------

    Parser.__signature__ = inspect.Signature(  # ty: ignore[unresolved-attribute]
        parameters=_CreateSignatureParameters(dynamic_parameters, annotations),
    )
    Parser.__annotations__ = annotations

    parser_app = typer.Typer(add_completion=False, pretty_exceptions_enable=False)
    parser_app.command()(Parser)

    # The values are provided as defaults, which are converted like those of a config file.
    return typer.main.get_command(parser_app).main([], default_map=values, standalone_mode=False)


# ----------------------------------------------------------------------
# ----------------------------------------------------------------------
# ----------------------------------------------------------------------
def _CreateSignatureParameters(
    parameters: dict[str, TyperParameter],
    annotations: Mapping[str, object],
) -> list[inspect.Parameter]:
    return [
        inspect.Parameter(
            name,
            inspect.Parameter.KEYWORD_ONLY,
            default=parameter.default,
            annotation=annotations[name],
        )
        for name, parameter in parameters.items()
    ]


# ----------------------------------------------------------------------
def _CreateTyperParameter(param: inspect.Parameter) -> TyperParameter:
    annotation = param.annotation

    # Typer injects the context rather than creating an option for it, so the function can read
    # config file values that do not correspond to an option.
    if annotation is typer.Context:
        return TyperParameter(annotation)

    if get_origin(annotation) is Annotated:
        args = get_args(annotation)
        param_type = args[0]
        info = next((a for a in args[1:] if isinstance(a, typer.models.ParameterInfo)), None)
        if info is not None:
            return TyperParameter(param_type, param.default, info)

    if annotation is not inspect.Parameter.empty:
        param_type = annotation
    elif param.default is not inspect.Parameter.empty and param.default is not None:
        param_type = type(param.default)
    else:
        param_type = str

    typer_help = f"Set {param.name}."

    if param.default is inspect.Parameter.empty:
        info = typer.Argument(help=typer_help)
    else:
        info = typer.Option(help=typer_help)

    return TyperParameter(param_type, param.default, info)


# ----------------------------------------------------------------------
def _CreateAnnotation(name: str, param: TyperParameter) -> object:
    # Copy the plugin-provided info so the option declaration ('--<name>') can be
    # populated without mutating the object owned by the plugin. For an Annotated-style
    # OptionInfo, typer reads the option name from the info's `default` attribute (see
    # typer.utils.get_params_from_function); a synthesized signature has no decorated
    # parameter name for typer to fall back on, so it must be supplied explicitly. The
    # plugins leave `default` as None (not the Ellipsis typer treats as "unset"), so
    # both are checked here.
    if param.info is None:
        msg = f"Parameter '{name}' does not define typer info."
        raise ValueError(msg)

    info = copy.copy(param.info)
    if info.default in (None, ...) and not info.param_decls:
        info.default = f"--{name.replace('_', '-')}"

    return Annotated[param.type, info]  # ty: ignore[invalid-type-form]
