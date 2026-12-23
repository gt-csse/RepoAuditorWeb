import inspect
import socket

from enum import StrEnum
from typing import Annotated, get_args

import pytest
import typer

from typer.models import ArgumentInfo, OptionInfo
from typer.testing import CliRunner

from RepoAuditorWeb import __version__, APP_NAME
from RepoAuditorWeb.impl.entry_point_utils import (
    dynamic_command,
    GetUnusedPort,
    ParseDynamicArguments,
    ResolvePort,
    ResolveToken,
    VersionCallback,
)
from RepoAuditorWeb.lib.dynamic_parameters import TyperParameter


# ----------------------------------------------------------------------
class TestGetUnusedPort:
    # ----------------------------------------------------------------------
    def test_InRange(self):
        port = GetUnusedPort()

        assert 1024 <= port <= 65535

    # ----------------------------------------------------------------------
    def test_IsBindable(self):
        port = GetUnusedPort()

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", port))

    # ----------------------------------------------------------------------
    def test_ProbeSocketIsClosed(self):
        # The port is only usable by a caller if the probe socket released it.
        port = GetUnusedPort()

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", port))
            sock.listen(1)

            assert sock.getsockname()[1] == port

    # ----------------------------------------------------------------------
    def test_SkipsPortsInUse(self, monkeypatch):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            sock.listen(1)

            used_port = sock.getsockname()[1]
            unused_port = GetUnusedPort()

            # GetUnusedPort binds to port 0, so it will never return a port already in use.
            assert unused_port != used_port


# ----------------------------------------------------------------------
class TestResolvePort:
    # ----------------------------------------------------------------------
    def test_ExplicitValue(self):
        assert ResolvePort(1234) == 1234

    # ----------------------------------------------------------------------
    def test_None(self):
        assert 1024 <= ResolvePort(None) <= 65535


# ----------------------------------------------------------------------
class TestResolveToken:
    # ----------------------------------------------------------------------
    def test_ExplicitValue(self):
        assert ResolveToken("my_token") == "my_token"

    # ----------------------------------------------------------------------
    def test_None(self):
        token = ResolveToken(None)

        assert token
        assert ResolveToken(None) != token


# ----------------------------------------------------------------------
class TestVersionCallback:
    # ----------------------------------------------------------------------
    def test_False(self):
        assert VersionCallback(False) is None  # noqa: FBT003

    # ----------------------------------------------------------------------
    def test_True(self, capsys):
        with pytest.raises(typer.Exit):
            VersionCallback(True)  # noqa: FBT003

        assert capsys.readouterr().out == f"{APP_NAME} v{__version__}\n"


# ----------------------------------------------------------------------
class TestDynamicCommand:
    # ----------------------------------------------------------------------
    @staticmethod
    def _CreateApp(dynamic_parameters, func):
        app = typer.Typer(pretty_exceptions_enable=False)
        dynamic_command(app, dynamic_parameters, no_args_is_help=False)(func)

        return app

    # ----------------------------------------------------------------------
    def test_DynamicDefaults(self):
        observed = {}

        def Func(**kwargs) -> None:
            observed.update(kwargs)

        app = self._CreateApp({"Module_one": TyperParameter(int, 1, OptionInfo(help="One"))}, Func)

        result = CliRunner().invoke(app, [])

        assert result.exit_code == 0, result.output
        assert observed == {"Module_one": 1}

    # ----------------------------------------------------------------------
    def test_DynamicValueOnCommandLine(self):
        observed = {}

        def Func(**kwargs) -> None:
            observed.update(kwargs)

        app = self._CreateApp({"Module_one": TyperParameter(int, 1, OptionInfo(help="One"))}, Func)

        result = CliRunner().invoke(app, ["--Module-one", "100"])

        assert result.exit_code == 0, result.output
        assert observed == {"Module_one": 100}

    # ----------------------------------------------------------------------
    def test_FixedAndDynamicParameters(self):
        observed = {}

        def Func(
            value: Annotated[str, typer.Option("--value", help="Value.")] = "default",
            **kwargs,
        ) -> None:
            observed["value"] = value
            observed.update(kwargs)

        app = self._CreateApp({"Module_one": TyperParameter(int, 1, OptionInfo(help="One"))}, Func)

        result = CliRunner().invoke(app, ["--value", "explicit", "--Module-one", "50"])

        assert result.exit_code == 0, result.output
        assert observed == {"value": "explicit", "Module_one": 50}

    # ----------------------------------------------------------------------
    def test_ParameterInfoProvidedByPluginIsNotMutated(self):
        info = OptionInfo(help="One")

        self._CreateApp({"Module_one": TyperParameter(int, 1, info)}, lambda **kwargs: None)

        assert info.default is None

    # ----------------------------------------------------------------------
    def test_ExistingParamDeclsAreNotOverridden(self):
        info = OptionInfo(param_decls=["--custom"], help="One")

        app = typer.Typer(pretty_exceptions_enable=False)
        invoker = dynamic_command(app, {"Module_one": TyperParameter(int, 1, info)})(lambda **kwargs: None)

        annotation_info = get_args(inspect.signature(invoker).parameters["Module_one"].annotation)[1]

        # The plugin's own declarations are preserved rather than replaced with '--Module-one'.
        assert annotation_info.param_decls == ["--custom"]

        # `default` is left as None, which typer cannot render into a click option.
        assert annotation_info.default is None

        with pytest.raises(AttributeError):
            CliRunner().invoke(app, ["--custom", "7"], catch_exceptions=False)

    # ----------------------------------------------------------------------
    def test_UnderscoresBecomeDashes(self):
        app = self._CreateApp(
            {"Module_one_two": TyperParameter(int, 1, OptionInfo(help="One"))},
            lambda **kwargs: None,
        )

        # Asserted against the registered names rather than help text, which rich reflows and
        # colors according to the ambient terminal.
        assert "--Module-one-two" in {
            decl for param in typer.main.get_command(app).params for decl in param.opts
        }

    # ----------------------------------------------------------------------
    def test_NameAndDocstringArePreserved(self):
        def MyCommand(**kwargs) -> None:
            """My command help text."""

        app = self._CreateApp({}, MyCommand)

        assert "My command help text." in CliRunner().invoke(app, ["--help"]).output

    # ----------------------------------------------------------------------
    def test_UnannotatedParameterWithDefault(self):
        observed = {}

        def Func(value="default", **kwargs) -> None:  # noqa: ANN001
            observed["value"] = value

        app = self._CreateApp({}, Func)

        result = CliRunner().invoke(app, ["--value", "explicit"])

        assert result.exit_code == 0, result.output
        assert observed == {"value": "explicit"}

    # ----------------------------------------------------------------------
    def test_UnannotatedParameterWithoutDefaultIsAnArgument(self):
        observed = {}

        def Func(value, **kwargs) -> None:  # noqa: ANN001
            observed["value"] = value

        app = self._CreateApp({}, Func)

        result = CliRunner().invoke(app, ["explicit"])

        assert result.exit_code == 0, result.output
        assert observed == {"value": "explicit"}

    # ----------------------------------------------------------------------
    def test_UnannotatedParameterDefaultingToNone(self):
        observed = {}

        def Func(value=None, **kwargs) -> None:  # noqa: ANN001
            observed["value"] = value

        app = self._CreateApp({}, Func)

        result = CliRunner().invoke(app, [])

        assert result.exit_code == 0, result.output
        assert observed == {"value": None}

    # ----------------------------------------------------------------------
    def test_AnnotatedWithoutParameterInfo(self):
        observed = {}

        def Func(value: Annotated[str, "not parameter info"] = "default", **kwargs) -> None:
            observed["value"] = value

        app = self._CreateApp({}, Func)

        result = CliRunner().invoke(app, ["--value", "explicit"])

        assert result.exit_code == 0, result.output
        assert observed == {"value": "explicit"}

    # ----------------------------------------------------------------------
    def test_SignatureIsSynthesized(self):
        def Func(value: Annotated[str, typer.Option("--value")] = "default", **kwargs) -> None:
            pass

        app = typer.Typer(pretty_exceptions_enable=False)
        invoker = dynamic_command(app, {"Module_one": TyperParameter(int, 1, OptionInfo())})(Func)

        parameters = inspect.signature(invoker).parameters

        assert list(parameters.keys()) == ["config", "value", "Module_one"]
        assert all(param.kind == inspect.Parameter.KEYWORD_ONLY for param in parameters.values())
        assert parameters["value"].default == "default"
        assert parameters["Module_one"].default == 1

    # ----------------------------------------------------------------------
    def test_ConfigFile(self, tmp_path):
        observed = {}

        def Func(
            value: Annotated[str, typer.Option("--value", help="Value.")] = "default",
            **kwargs,
        ) -> None:
            observed["value"] = value
            observed.update(kwargs)

        app = self._CreateApp(
            {
                "Module_one": TyperParameter(int, 1, OptionInfo(help="One")),
                "Module_two": TyperParameter(int, 2, OptionInfo(help="Two")),
            },
            Func,
        )

        config_filename = tmp_path / "config.yaml"
        config_filename.write_text("value: from_config\nModule_one: 100\n", encoding="utf-8")

        result = CliRunner().invoke(app, ["--config", str(config_filename)])

        assert result.exit_code == 0, result.output
        assert observed == {"value": "from_config", "Module_one": 100, "Module_two": 2}

    # ----------------------------------------------------------------------
    def test_CommandLineTakesPrecedenceOverConfigFile(self, tmp_path):
        observed = {}

        def Func(**kwargs) -> None:
            observed.update(kwargs)

        app = self._CreateApp({"Module_one": TyperParameter(int, 1, OptionInfo(help="One"))}, Func)

        config_filename = tmp_path / "config.yaml"
        config_filename.write_text("Module_one: 100\n", encoding="utf-8")

        result = CliRunner().invoke(app, ["--config", str(config_filename), "--Module-one", "50"])

        assert result.exit_code == 0, result.output
        assert observed == {"Module_one": 50}

    # ----------------------------------------------------------------------
    # The context is injected rather than being an option, so config file values that do not
    # correspond to an option can be read from it.
    def test_Context(self, tmp_path):
        observed = {}

        def Func(ctx: typer.Context, **kwargs) -> None:
            observed["default_map"] = ctx.default_map
            observed.update(kwargs)

        app = self._CreateApp({"Module_one": TyperParameter(int, 1, OptionInfo(help="One"))}, Func)

        config_filename = tmp_path / "config.yaml"
        config_filename.write_text("section:\n  one: 100\n", encoding="utf-8")

        result = CliRunner().invoke(app, ["--config", str(config_filename)])

        assert result.exit_code == 0, result.output
        assert observed == {"default_map": {"section": {"one": 100}}, "Module_one": 1}

    # ----------------------------------------------------------------------
    def test_ErrorInvalidConfigValue(self, tmp_path):
        app = self._CreateApp(
            {"Module_one": TyperParameter(int, 1, OptionInfo(help="One"))},
            lambda **kwargs: None,
        )

        config_filename = tmp_path / "config.yaml"
        config_filename.write_text("Module_one: not_an_int\n", encoding="utf-8")

        result = CliRunner().invoke(app, ["--config", str(config_filename)])

        assert result.exit_code != 0

    # ----------------------------------------------------------------------
    def test_ErrorMissingParameterInfo(self):
        with pytest.raises(ValueError, match="Parameter 'Module_one' does not define typer info."):
            dynamic_command(typer.Typer(), {"Module_one": TyperParameter(int, 1)})


# ----------------------------------------------------------------------
class TestParseDynamicArguments:
    # ----------------------------------------------------------------------
    class Color(StrEnum):
        Red = "red"
        Blue = "blue"

    # ----------------------------------------------------------------------
    _PARAMETERS = {
        "Module_one": TyperParameter(int, 1, OptionInfo(help="One")),
        "Module_color": TyperParameter(Color, Color.Red, OptionInfo(help="Color")),
        "Module_flag": TyperParameter(bool, True, OptionInfo(help="Flag")),  # noqa: FBT003
        "Module_names": TyperParameter(list[str], [], OptionInfo(help="Names")),
    }

    # ----------------------------------------------------------------------
    # Values are converted as they are from a config file, and parameters without a value are omitted.
    def test_ValuesAreConverted(self):
        assert ParseDynamicArguments(
            self._PARAMETERS,
            {"Module_color": "blue", "Module_flag": "false", "Module_names": ["a", "b"]},
        ) == {"Module_color": self.Color.Blue, "Module_flag": False, "Module_names": ["a", "b"]}

    # ----------------------------------------------------------------------
    def test_ErrorInvalidValue(self):
        with pytest.raises(typer.BadParameter) as ex:
            ParseDynamicArguments(self._PARAMETERS, {"Module_one": "x"})

        assert ex.value.format_message() == "Invalid value for '--Module-one': 'x' is not a valid int."
