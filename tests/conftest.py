"""Test doubles for the abstract Module, Query, and Requirement classes, the GitHub session, and the PAT file."""

from dataclasses import dataclass
from typing import override
from urllib.parse import urlencode

import pytest
import requests

from RepoAuditorWeb.lib.dynamic_parameters import TyperParameter
from RepoAuditorWeb.lib.module import Module
from RepoAuditorWeb.lib.query import Query
from RepoAuditorWeb.lib.requirement import (
    EvaluateResult,
    EvaluateResultValue,
    Markdown,
    Requirement,
)


# ----------------------------------------------------------------------
@dataclass(frozen=True)
class EvaluateValues:
    """The values a MyRequirement produces, minus the module that is only known once evaluated."""

    result: EvaluateResultValue = EvaluateResultValue.Success
    context: Markdown | None = None
    resolution: Markdown | None = None
    rationale: Markdown | None = None


# ----------------------------------------------------------------------
class MyRequirement(Requirement):
    def __init__(
        self,
        *args,
        parameters: dict[str, TyperParameter] | None = None,
        evaluate_values: EvaluateValues | None = None,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)

        self.parameters = {} if parameters is None else parameters
        self.evaluate_values = evaluate_values

        # Captures the arguments of the most recent _EvaluateImpl invocation so tests can assert
        # what Evaluate forwarded to the derived class.
        self.evaluate_args: tuple[Module, dict[str, object], dict[str, object]] | None = None
        self.evaluate_all: bool | None = None

    @override
    def _GetParametersImpl(self) -> dict[str, TyperParameter]:
        return self.parameters

    @override
    def _EvaluateImpl(
        self,
        module: Module,
        query_data: dict[str, object],
        requirement_data: dict[str, object],
        *,
        evaluate_all: bool,
    ) -> EvaluateResult:
        self.evaluate_args = (module, query_data, requirement_data)
        self.evaluate_all = evaluate_all

        values = EvaluateValues() if self.evaluate_values is None else self.evaluate_values

        return EvaluateResult(
            values.result,
            values.context,
            values.resolution,
            values.rationale,
            self,
            module,
        )


# ----------------------------------------------------------------------
class MyQuery(Query):
    def __init__(
        self,
        *args,
        query_data: dict[str, object] | None = None,
        raise_exception: Exception | None = None,
        raise_cleanup_exception: Exception | None = None,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)

        self.query_data = query_data
        self.raise_exception = raise_exception
        self.raise_cleanup_exception = raise_cleanup_exception

        # Captures the module data most recently passed to GetQueryData.
        self.module_data: dict[str, object] | None = None

        # Captures the query data most recently passed to CleanupQueryData.
        self.cleanup_query_data: dict[str, object] | None = None

    @override
    def GetQueryData(self, module_data: dict[str, object]) -> dict[str, object] | None:
        if self.raise_exception is not None:
            raise self.raise_exception

        self.module_data = module_data
        return self.query_data

    @override
    def CleanupQueryData(self, query_data: dict[str, object]) -> None:
        self.cleanup_query_data = query_data

        if self.raise_cleanup_exception is not None:
            raise self.raise_cleanup_exception


# ----------------------------------------------------------------------
class MyModule(Module):
    def __init__(
        self,
        *args,
        parameters: dict[str, TyperParameter] | None = None,
        module_data: dict[str | None, dict[str, object]] | None = None,
        raise_exception: Exception | None = None,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)

        self.parameters = {} if parameters is None else parameters
        self.module_data = module_data
        self.raise_exception = raise_exception

        # Captures the arguments most recently passed to _GetModuleDataImpl.
        self.module_data_args: dict[str | None, dict[str, object]] | None = None

        # Captures the module data most recently passed to CleanupModuleData.
        self.cleanup_module_data: dict[str | None, dict[str, object]] | None = None

    @override
    def _GetParametersImpl(self) -> dict[str, TyperParameter]:
        return self.parameters

    @override
    def _GetModuleDataImpl(
        self,
        arguments: dict[str | None, dict[str, object]],
    ) -> dict[str | None, dict[str, object]]:
        if self.raise_exception is not None:
            raise self.raise_exception

        self.module_data_args = arguments

        return arguments if self.module_data is None else self.module_data

    @override
    def CleanupModuleData(self, module_data: dict[str | None, dict[str, object]]) -> None:
        self.cleanup_module_data = module_data


# ----------------------------------------------------------------------
# The surrounding whitespace verifies that the PAT is stripped.
@pytest.fixture
def pat_filename(tmp_path) -> str:
    filename = tmp_path / "pat.txt"
    filename.write_text("  my_pat\n", encoding="utf-8")

    return str(filename)


# ----------------------------------------------------------------------
class FakeGitHubSession:
    """Stands in for the GitHub session by returning a canned response for each relative url, including its query string."""

    # ----------------------------------------------------------------------
    def __init__(self, responses: dict[str, tuple[int, object]]) -> None:
        self.responses = responses
        self.requested_urls: list[str] = []
        self.closed = False

    # ----------------------------------------------------------------------
    def close(self) -> None:
        self.closed = True

    # ----------------------------------------------------------------------
    def get(self, url: str, params: dict[str, object] | None = None) -> requests.Response:
        if params:
            url = f"{url}?{urlencode(params)}"

        self.requested_urls.append(url)

        status_code, payload = self.responses[url]

        response = requests.Response()
        response.status_code = status_code
        response.url = f"https://api.github.com/repos/username/repo/{url}"
        response.json = lambda: payload  # ty: ignore[invalid-assignment]

        return response
