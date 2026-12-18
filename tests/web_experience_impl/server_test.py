import asyncio
import enum
import json
import re
import textwrap
import threading

from datetime import datetime
from pathlib import Path
from typing import cast, override

import pytest

from fastapi import HTTPException
from fastapi.routing import APIRoute
from typer.models import OptionInfo

from RepoAuditorWeb.lib.dynamic_parameters import DynamicParameters, TyperParameter
from RepoAuditorWeb.lib.requirement import EvaluateResultValue
from RepoAuditorWeb.web_experience_impl import server
from RepoAuditorWeb.web_experience_impl.server import CreateApp
from RepoAuditorWeb.web_experience_impl.stream_sink import StreamSink

from conftest import EvaluateValues, MyModule, MyQuery, MyRequirement


# ----------------------------------------------------------------------
_CONFIG_REGEX = re.compile(
    r'<script id="config" type="application/json">(?P<config>.*?)</script>',
    re.DOTALL,
)

_TOKEN = "my_token"


# ----------------------------------------------------------------------
# starlette's TestClient requires a dependency that the package does not take, so the route's
# handler is invoked through the app's route table instead.
def _GetEndpoint(app, path: str):
    return next(route.endpoint for route in app.routes if route.path == path)


# ----------------------------------------------------------------------
def _GetIndex(app) -> dict[str, object]:
    match = _CONFIG_REGEX.search(_GetEndpoint(app, "/")(_TOKEN))
    assert match is not None

    return json.loads(match.group("config"))


# ----------------------------------------------------------------------
def _CreateApp(*, execute: bool) -> object:
    return CreateApp([], DynamicParameters([]), {}, {}, _TOKEN, execute=execute)


# ----------------------------------------------------------------------
def _CreateModule(
    name: str = "MyModule",
    evaluate_values: EvaluateValues | None = None,
) -> MyModule:
    requirement = MyRequirement(
        "MyRequirement",
        "My requirement description.",
        evaluate_values=evaluate_values,
    )

    return MyModule(
        name,
        "My description.",
        [MyQuery("MyQuery", [requirement], query_data={})],
        parameters={"one": TyperParameter(str, "default", OptionInfo(help="One"))},
    )


# ----------------------------------------------------------------------
# StreamingResponse adapts the generator it is given to the async iteration that serving a request
# performs, so consuming it requires an event loop.
def _Consume(response) -> list[dict[str, object]]:
    # ----------------------------------------------------------------------
    async def Collect() -> list[str]:
        return [chunk async for chunk in response.body_iterator]

    # ----------------------------------------------------------------------

    return [json.loads(chunk.removeprefix("data: ").rstrip("\n")) for chunk in asyncio.run(Collect())]


# ----------------------------------------------------------------------
# The execution runs on a thread of its own, so the events it produces are collected by consuming
# the stream until the run closes the sink.
def _Execute(app, arguments: dict[str, object]) -> list[dict[str, object]]:
    assert _GetEndpoint(app, "/api/execute")(arguments, _TOKEN) == {"status": "started"}

    return _Consume(_GetEndpoint(app, "/api/stream")(_TOKEN))


# ----------------------------------------------------------------------
# The events arrive as decoded JSON, so the values they carry are asserted to be the strings the
# tests compare against.
def _GetContent(events: list[dict[str, object]], event_type: str, key: str) -> list[str]:
    values = [event[key] for event in events if event["type"] == event_type]

    assert all(isinstance(value, str) for value in values), values

    return cast("list[str]", values)


# ----------------------------------------------------------------------
def test_NoExecuteByDefault():
    assert _GetIndex(CreateApp([], DynamicParameters([]), {}, {}, _TOKEN))["execute"] is False


# ----------------------------------------------------------------------
def test_DisplayCheckboxesReflectTheCommandLine():
    app = CreateApp(
        [],
        DynamicParameters([]),
        {},
        {},
        _TOKEN,
        display_resolution=False,
        display_rationale=False,
    )

    page = _GetEndpoint(app, "/")(_TOKEN)

    assert '<input type="checkbox" id="show-resolution">' in page
    assert '<input type="checkbox" id="show-rationale">' in page


# ----------------------------------------------------------------------
def test_Execute():
    assert _GetIndex(_CreateApp(execute=True))["execute"] is True


# ----------------------------------------------------------------------
# A reload must not run again on the user's behalf.
def test_ExecuteAppliesToInitialDisplayOnly():
    app = _CreateApp(execute=True)

    assert _GetIndex(app)["execute"] is True
    assert _GetIndex(app)["execute"] is False


# ----------------------------------------------------------------------
def test_TokenIsSuppliedToThePage():
    assert _GetIndex(_CreateApp(execute=False))["token"] == _TOKEN


# ----------------------------------------------------------------------
def test_Icon():
    response = _GetEndpoint(_CreateApp(execute=False), "/icon.svg")()

    assert response.media_type == "image/svg+xml"
    assert Path(response.path).read_text().startswith('<svg xmlns="http://www.w3.org/2000/svg"')


# ----------------------------------------------------------------------
# The handler is invoked directly by the tests below, which bypasses the validation FastAPI
# performs against the body, so the name the page submits under is asserted against the name the
# route declares.
def test_ExecuteBodyMatchesWhatThePageSubmits():
    app = CreateApp([], DynamicParameters([]), {}, {}, _TOKEN)

    route = next(
        route for route in app.routes if isinstance(route, APIRoute) and route.path == "/api/execute"
    )
    names = [field.alias for field in route.dependant.body_params]

    assert names == ["arguments"]
    assert "JSON.stringify({ arguments: CollectArguments() })" in _GetEndpoint(app, "/")(_TOKEN)


# ----------------------------------------------------------------------
class TestFields:
    # ----------------------------------------------------------------------
    def test_Empty(self):
        app = CreateApp([], DynamicParameters([]), {}, {}, _TOKEN)

        assert _GetEndpoint(app, "/api/fields")(_TOKEN) == {
            "common": {
                "name": "Common",
                "fields": [],
                "description": "Values applied to every module that uses them.",
                "toggle": None,
                "toggle_includes": False,
            },
            "groups": [],
        }

    # ----------------------------------------------------------------------
    def test_CommonIsDisplayedOnThePage(self):
        dynamic_parameters = DynamicParameters([], {"url": TyperParameter(str | None, None)})
        app = CreateApp([], dynamic_parameters, {}, {"url": "my_url"}, _TOKEN)

        assert _GetIndex(app)["common"] == {
            "name": "Common",
            "fields": [
                {
                    "name": "url",
                    "label": "url",
                    "type": "text",
                    "value": "my_url",
                    "help": "",
                    "choices": [],
                    "minimum": None,
                    "maximum": None,
                    "required": False,
                },
            ],
            "description": "Values applied to every module that uses them.",
            "toggle": None,
            "toggle_includes": False,
        }

    # ----------------------------------------------------------------------
    def test_Groups(self):
        module = _CreateModule()
        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN)

        groups = _GetEndpoint(app, "/api/fields")(_TOKEN)["groups"]

        assert len(groups) == 1
        assert groups[0]["name"] == "MyModule"
        assert [field["name"] for field in groups[0]["fields"]] == ["MyModule_skip", "MyModule_one"]

        assert [section["name"] for section in groups[0]["sections"]] == ["MyRequirement"]
        assert [field["name"] for field in groups[0]["sections"][0]["fields"]] == [
            "MyModule_MyRequirement_skip",
        ]

    # ----------------------------------------------------------------------
    def test_Descriptions(self):
        module = _CreateModule()
        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN)

        groups = _GetEndpoint(app, "/api/fields")(_TOKEN)["groups"]

        assert groups[0]["description"] == "My description."
        assert groups[0]["sections"][0]["description"] == "My requirement description."

    # ----------------------------------------------------------------------
    def test_ValuesAreDisplayed(self):
        module = _CreateModule()
        app = CreateApp(
            [module],
            DynamicParameters([module]),
            {"MyModule": {None: {"one": "provided"}}},
            {},
            _TOKEN,
        )

        fields = _GetEndpoint(app, "/api/fields")(_TOKEN)["groups"][0]["fields"]

        assert next(field for field in fields if field["name"] == "MyModule_one")["value"] == "provided"


# ----------------------------------------------------------------------
# The server is reachable by any process on the machine, so the endpoints that execute work are
# gated by a token that only this process and the window it opened know about.
class TestToken:
    # ----------------------------------------------------------------------
    @pytest.mark.parametrize("token", ["other_token", None])
    # The page embeds the token and the values entered, so it is gated as well.
    @pytest.mark.parametrize("path", ["/", "/api/fields", "/api/stream"])
    def test_ErrorInvalidToken(self, path, token):
        app = _CreateApp(execute=False)

        with pytest.raises(HTTPException) as exc_info:
            _GetEndpoint(app, path)(token)

        assert exc_info.value.status_code == 401
        assert exc_info.value.detail == "Invalid token."

    # ----------------------------------------------------------------------
    @pytest.mark.parametrize("token", ["other_token", None])
    @pytest.mark.parametrize("path", ["/api/execute", "/api/config"])
    def test_ErrorInvalidTokenOnPost(self, path, token):
        app = _CreateApp(execute=False)

        with pytest.raises(HTTPException) as exc_info:
            _GetEndpoint(app, path)({}, token)

        assert exc_info.value.status_code == 401
        assert exc_info.value.detail == "Invalid token."

    # ----------------------------------------------------------------------
    # A token presented by the page does not satisfy a check against a different one.
    def test_ErrorTokenIsAPrefix(self):
        with pytest.raises(HTTPException) as exc_info:
            _GetEndpoint(_CreateApp(execute=False), "/")(_TOKEN[:-1])

        assert exc_info.value.status_code == 401


# ----------------------------------------------------------------------
# A page on another site could reach the server through a hostname that it rebinds to the loopback
# address, so requests that name any other host are rejected before reaching a route.
class TestHost:
    # ----------------------------------------------------------------------
    @staticmethod
    def _GetStatus(host: str) -> int:
        app = _CreateApp(execute=False)
        messages: list[dict[str, object]] = []

        # ----------------------------------------------------------------------
        async def Receive() -> dict[str, object]:
            return {"type": "http.request", "body": b"", "more_body": False}

        # ----------------------------------------------------------------------
        async def Send(message: dict[str, object]) -> None:
            messages.append(message)

        # ----------------------------------------------------------------------

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/icon.svg",
            "raw_path": b"/icon.svg",
            "root_path": "",
            "query_string": b"",
            "headers": [(b"host", host.encode())],
            "client": ("127.0.0.1", 1234),
            "server": ("127.0.0.1", 8080),
        }

        asyncio.run(app(scope, Receive, Send))  # ty: ignore[call-non-callable]

        return cast(
            int, next(message["status"] for message in messages if message["type"] == "http.response.start")
        )

    # ----------------------------------------------------------------------
    def test_Loopback(self):
        assert self._GetStatus("127.0.0.1:8080") == 200

    # ----------------------------------------------------------------------
    @pytest.mark.parametrize("host", ["attacker.example:8080", "localhost:8080"])
    def test_ErrorOtherHost(self, host):
        assert self._GetStatus(host) == 400


# ----------------------------------------------------------------------
class TestStream:
    # ----------------------------------------------------------------------
    def test_ErrorWhenNothingIsRunning(self):
        app = _CreateApp(execute=False)

        with pytest.raises(HTTPException) as exc_info:
            _GetEndpoint(app, "/api/stream")(_TOKEN)

        assert exc_info.value.status_code == 409
        assert exc_info.value.detail == "No execution is in progress."

    # ----------------------------------------------------------------------
    # Buffering an event stream defeats its purpose, so the intermediaries that would do so are
    # instructed not to.
    def test_Headers(self):
        module = _CreateModule()
        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN)

        assert _GetEndpoint(app, "/api/execute")({}, _TOKEN) == {"status": "started"}

        response = _GetEndpoint(app, "/api/stream")(_TOKEN)

        assert response.media_type == "text/event-stream"
        assert response.headers["cache-control"] == "no-cache"
        assert response.headers["x-accel-buffering"] == "no"

        # Consume the stream so that the run releases the lock before the test ends.
        _Consume(response)

    # ----------------------------------------------------------------------
    # The enumeration is terminated by an event of its own so that the page knows the run finished
    # rather than inferring it from the connection closing.
    def test_DoneIsTheFinalEvent(self):
        module = _CreateModule()
        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN)

        assert _Execute(app, {})[-1] == {"type": "done"}


# ----------------------------------------------------------------------
class TestExecution:
    # ----------------------------------------------------------------------
    def test_OutputIsStreamed(self):
        module = _CreateModule()
        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN)

        output = "".join(_GetContent(_Execute(app, {}), "output", "content"))

        assert "Executing module 'MyModule' (1 of 1)..." in output

    # ----------------------------------------------------------------------
    # The page renders the console's colors, so the output carries them.
    def test_OutputIsColored(self):
        module = _CreateModule(evaluate_values=EvaluateValues(EvaluateResultValue.Error))
        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN)

        output = "".join(_GetContent(_Execute(app, {}), "output", "content"))

        assert "Evaluating requirement 'MyRequirement' (1 of 1)...DONE! (\x1b[31;1m-1\x1b[0m, " in output

    # ----------------------------------------------------------------------
    def test_ResultsAreRendered(self):
        module = _CreateModule(evaluate_values=EvaluateValues(EvaluateResultValue.Error))
        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN)

        results = _GetContent(_Execute(app, {}), "results", "html")

        assert len(results) == 1
        assert '<span class="module">MyModule</span>' in results[0]

    # ----------------------------------------------------------------------
    @pytest.mark.parametrize(
        ("url", "name"),
        [
            ("https://github.com/my_owner/my_repo.git", "my_repo"),
            ("file:///my/path/my_repo/", "my_repo"),
            (None, "RepoAuditor"),
        ],
    )
    def test_ResultsAreExportable(self, url, name):
        module = _CreateModule(evaluate_values=EvaluateValues(EvaluateResultValue.Error))
        dynamic_parameters = DynamicParameters([module], {"url": TyperParameter(str | None, None)})
        app = CreateApp([module], dynamic_parameters, {}, {}, _TOKEN)

        event = next(event for event in _Execute(app, {"url": url}) if event["type"] == "results")
        content = cast("str", event["content"])
        document = json.loads(content)

        assert content == json.dumps(document, indent=2) + "\n"

        assert [result["requirement"] for result in document["repositories"][0]["results"]] == [
            "MyRequirement"
        ]

        created = datetime.strptime(document["created"], "%Y-%m-%dT%H:%M:%SZ")
        assert event["filename"] == f"{name}_Audit_{created:%Y%m%dT%H%M%SZ}.json"

    # ----------------------------------------------------------------------
    # The page reports whether the run had errors from the result code that accompanies the results,
    # which is negative for errors and positive for warnings.
    @pytest.mark.parametrize(
        ("result_value", "expected"),
        [
            (EvaluateResultValue.Success, 0),
            (EvaluateResultValue.Warning, 1),
            (EvaluateResultValue.Error, -1),
        ],
    )
    def test_ResultCodeIsSent(self, result_value, expected):
        module = _CreateModule(evaluate_values=EvaluateValues(result_value))
        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN)

        assert [event["result"] for event in _Execute(app, {}) if event["type"] == "results"] == [expected]

    # ----------------------------------------------------------------------
    # Successful requirements are rendered only when everything was requested.
    def test_Verbose(self):
        module = _CreateModule()

        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN, verbose=True)

        html = _GetContent(_Execute(app, {}), "results", "html")[0]

        assert '<span class="module">MyModule</span>' in html

    # ----------------------------------------------------------------------
    def test_Debug(self):
        module = _CreateModule()
        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN, debug=True)

        assert _Execute(app, {})[-1] == {"type": "done"}

    # ----------------------------------------------------------------------
    # The run happens on a thread of its own, so a failure is reported to the page rather than
    # terminating the thread silently.
    def test_ErrorIsStreamed(self):
        requirement = MyRequirement("MyRequirement", "My requirement description.")
        module = MyModule(
            "MyModule",
            "My description.",
            [MyQuery("MyQuery", [requirement], query_data={})],
            parameters={"one": TyperParameter(int, 0, OptionInfo(help="One"))},
        )

        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN)

        errors = _GetContent(_Execute(app, {"MyModule_one": "not_a_number"}), "error", "message")

        assert len(errors) == 1
        assert "not_a_number" in errors[0]

    # ----------------------------------------------------------------------
    # A failure still terminates the stream so that the page stops waiting for output.
    def test_StreamIsClosedAfterAnError(self):
        requirement = MyRequirement("MyRequirement", "My requirement description.")
        module = MyModule(
            "MyModule",
            "My description.",
            [MyQuery("MyQuery", [requirement], query_data={})],
            parameters={"one": TyperParameter(int, 0, OptionInfo(help="One"))},
        )

        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN)

        assert _Execute(app, {"MyModule_one": "not_a_number"})[-1] == {"type": "done"}

    # ----------------------------------------------------------------------
    # A reload restores what the user entered rather than reverting to the values the experience
    # started with.
    def test_SubmittedValuesAreRetained(self):
        module = _CreateModule()
        values: dict[str, dict[str | None, dict[str, object]]] = {}
        app = CreateApp([module], DynamicParameters([module]), values, {}, _TOKEN)

        _Execute(app, {"MyModule_one": "provided"})

        fields = _GetEndpoint(app, "/api/fields")(_TOKEN)["groups"][0]["fields"]

        assert next(field for field in fields if field["name"] == "MyModule_one")["value"] == "provided"

    # ----------------------------------------------------------------------
    def test_CommonValuesAreAppliedAndRetained(self):
        module = MyModule(
            "MyModule",
            "My description.",
            [MyQuery("MyQuery", [], query_data={})],
            parameters={"url": TyperParameter(str | None, None)},
        )
        dynamic_parameters = DynamicParameters([module], {"url": TyperParameter(str | None, None)})
        app = CreateApp([module], dynamic_parameters, {}, {}, _TOKEN)

        _Execute(app, {"url": "common_url", "MyModule_skip": False})

        assert module.module_data_args == {None: {"skip": False, "url": "common_url"}}

        fields = _GetEndpoint(app, "/api/fields")(_TOKEN)["common"]["fields"]

        assert [(field["name"], field["value"]) for field in fields] == [("url", "common_url")]

    # ----------------------------------------------------------------------
    # A page served while a run replaces the retained values renders the submitted values rather
    # than the defaults left by the partial replacement.
    def test_PageWaitsForRetainedValuesToBeReplaced(self):
        updating = threading.Event()
        release = threading.Event()

        # ----------------------------------------------------------------------
        class BlockingDict(dict):
            @override
            def update(self, *args, **kwargs) -> None:
                updating.set()
                assert release.wait(timeout=5)

                super().update(*args, **kwargs)

        # ----------------------------------------------------------------------

        module = _CreateModule()
        values = BlockingDict()
        app = CreateApp([module], DynamicParameters([module]), values, {}, _TOKEN)

        assert _GetEndpoint(app, "/api/execute")({"MyModule_one": "provided"}, _TOKEN) == {
            "status": "started",
        }
        assert updating.wait(timeout=5)

        fields: list[dict[str, object]] = []
        reader = threading.Thread(
            target=lambda: fields.extend(_GetEndpoint(app, "/api/fields")(_TOKEN)["groups"][0]["fields"]),
        )
        reader.start()

        try:
            # Gives an unsynchronized read the opportunity to observe the cleared values.
            reader.join(timeout=0.5)
        finally:
            release.set()

        reader.join(timeout=5)
        _Consume(_GetEndpoint(app, "/api/stream")(_TOKEN))

        assert next(field for field in fields if field["name"] == "MyModule_one")["value"] == "provided"

    # ----------------------------------------------------------------------
    # A submission that cannot be parsed leaves the values of the previous one in place.
    def test_SubmittedValuesAreRetainedAfterAnError(self):
        requirement = MyRequirement("MyRequirement", "My requirement description.")
        module = MyModule(
            "MyModule",
            "My description.",
            [MyQuery("MyQuery", [requirement], query_data={})],
            parameters={"one": TyperParameter(int, 0, OptionInfo(help="One"))},
        )

        values: dict[str, dict[str | None, dict[str, object]]] = {"MyModule": {None: {"one": 1}}}
        app = CreateApp([module], DynamicParameters([module]), values, {}, _TOKEN)

        _Execute(app, {"MyModule_one": "not_a_number"})

        assert values == {"MyModule": {None: {"one": 1}}}

    # ----------------------------------------------------------------------
    # A reconnecting page receives the whole run rather than the remainder of a split stream.
    def test_StreamIsReplayedToEachSubscriber(self):
        module = _CreateModule()
        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN)

        first = _Execute(app, {})
        second = _Consume(_GetEndpoint(app, "/api/stream")(_TOKEN))

        assert second == first

    # ----------------------------------------------------------------------
    # A second request must not interleave its output into the stream of the first.
    def test_ErrorWhenAlreadyRunning(self):
        # The lock is held only while a run is underway, so the module blocks the first run until
        # the second request has been rejected.
        release = threading.Event()
        started = threading.Event()

        # ----------------------------------------------------------------------
        class BlockingQuery(MyQuery):
            @override
            def GetQueryData(self, module_data: dict[str, object]) -> dict[str, object]:
                started.set()
                assert release.wait(timeout=5)

                return {}

        # ----------------------------------------------------------------------

        requirement = MyRequirement("MyRequirement", "My requirement description.")
        module = MyModule(
            "MyModule",
            "My description.",
            [BlockingQuery("MyQuery", [requirement])],
        )

        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN)
        endpoint = _GetEndpoint(app, "/api/execute")

        assert endpoint({}, _TOKEN) == {"status": "started"}
        assert started.wait(timeout=5)

        try:
            with pytest.raises(HTTPException) as exc_info:
                endpoint({}, _TOKEN)

            assert exc_info.value.status_code == 409
            assert exc_info.value.detail == "An execution is already in progress."
        finally:
            release.set()

        # Consume the stream so that the run releases the lock before the test ends.
        _Consume(_GetEndpoint(app, "/api/stream")(_TOKEN))

    # ----------------------------------------------------------------------
    # A run that fails to start must not hold the lock, or every later request would be rejected.
    def test_LockIsReleasedWhenStartFails(self, monkeypatch):
        module = _CreateModule()
        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN)

        # ----------------------------------------------------------------------
        def RaiseError():
            raise RuntimeError("My error.")

        # ----------------------------------------------------------------------

        with monkeypatch.context() as patch:
            patch.setattr(server, "StreamSink", RaiseError)

            with pytest.raises(RuntimeError, match="My error."):
                _GetEndpoint(app, "/api/execute")({}, _TOKEN)

        assert _Execute(app, {})[-1] == {"type": "done"}

    # ----------------------------------------------------------------------
    # The lock is released once a run completes, so the next one is admitted.
    def test_RunsAreSequential(self):
        module = _CreateModule()
        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN)

        assert _Execute(app, {})[-1] == {"type": "done"}
        assert _Execute(app, {})[-1] == {"type": "done"}

    # ----------------------------------------------------------------------
    # Closing the sink is what tells a subscriber that the run is done, so a run requested at that
    # moment is admitted rather than rejected as overlapping the one that just ended.
    def test_RunIsAdmittedWhenSinkCloses(self, monkeypatch):
        module = _CreateModule()
        app = CreateApp([module], DynamicParameters([module]), {}, {}, _TOKEN)

        probed = threading.Event()
        statuses: list[object] = []

        # ----------------------------------------------------------------------
        class ProbingSink(StreamSink):
            @override
            def Close(self) -> None:
                # The probe's own run closes a sink too, so only the first close probes.
                if not probed.is_set():
                    probed.set()

                    try:
                        statuses.append(_GetEndpoint(app, "/api/execute")({}, _TOKEN))
                    except HTTPException as ex:
                        statuses.append(ex.status_code)

                super().Close()

        # ----------------------------------------------------------------------

        monkeypatch.setattr(server, "StreamSink", ProbingSink)

        assert _Execute(app, {})[-1] == {"type": "done"}
        assert statuses == [{"status": "started"}]

        # Consume the probe's stream so that its run releases the lock before the test ends.
        assert _Consume(_GetEndpoint(app, "/api/stream")(_TOKEN))[-1] == {"type": "done"}


# ----------------------------------------------------------------------
# The values entered on the page are exported as a config file that '--config' loads.
class TestConfig:
    # ----------------------------------------------------------------------
    class MyChoice(enum.StrEnum):
        One = "one"
        Two = "two"

    # ----------------------------------------------------------------------
    @staticmethod
    def _CreateApp() -> object:
        module = MyModule(
            "MyModule",
            "My description.",
            [MyQuery("MyQuery", [MyRequirement("MyRequirement", "My requirement description.")])],
            parameters={
                "choice": TyperParameter(TestConfig.MyChoice, TestConfig.MyChoice.One, OptionInfo()),
                "items": TyperParameter(list[TestConfig.MyChoice], [], OptionInfo()),
                "count": TyperParameter(int, 1, OptionInfo()),
            },
        )

        dynamic_parameters = DynamicParameters(
            [module],
            {"url": TyperParameter(str | None, None), "pat": TyperParameter(Path | None, None)},
        )

        return CreateApp([module], dynamic_parameters, {}, {}, _TOKEN)

    # ----------------------------------------------------------------------
    @pytest.mark.parametrize(
        ("url", "name", "url_line"),
        [
            (
                "https://github.com/my_owner/my_repo.git",
                "my_repo",
                "url: https://github.com/my_owner/my_repo.git\n",
            ),
            ("", "RepoAuditor", ""),
            ("file:///repos/café", "café", "url: file:///repos/café\n"),
        ],
    )
    def test_Export(self, url, name, url_line):
        result = _GetEndpoint(self._CreateApp(), "/api/config")(
            {
                "url": url,
                "MyModule_skip": True,
                "MyModule_choice": "two",
                "MyModule_items": "one, two",
                "MyModule_count": "3",
                "MyModule_MyRequirement_skip": False,
            },
            _TOKEN,
        )

        # The empty url and the requirement's skip are left at their defaults, so they are omitted.
        assert result["content"] == url_line + textwrap.dedent(
            """\
            MyModule_skip: true
            MyModule_choice: two
            MyModule_items:
            - one
            - two
            MyModule_count: 3
            """,
        )

        assert result["filename"] == f"{name}_Settings.yaml"

    # ----------------------------------------------------------------------
    def test_ErrorInvalidValue(self):
        with pytest.raises(HTTPException) as exc_info:
            _GetEndpoint(self._CreateApp(), "/api/config")({"MyModule_count": "many"}, _TOKEN)

        assert exc_info.value.status_code == 400
        assert exc_info.value.detail == "invalid literal for int() with base 10: 'many'"

    # ----------------------------------------------------------------------
    def test_ExportPat(self, pat_filename):
        result = _GetEndpoint(self._CreateApp(), "/api/config")({"pat": pat_filename}, _TOKEN)

        assert result["content"] == f"pat: {pat_filename}\n"

    # ----------------------------------------------------------------------
    # A token entered in place of its file's path is not written to the file.
    def test_ErrorPatNotAFile(self):
        with pytest.raises(HTTPException) as exc_info:
            _GetEndpoint(self._CreateApp(), "/api/config")({"pat": "my_pat"}, _TOKEN)

        assert exc_info.value.status_code == 400
        assert exc_info.value.detail == "'pat' must be the path to a file containing a Personal Access Token."
