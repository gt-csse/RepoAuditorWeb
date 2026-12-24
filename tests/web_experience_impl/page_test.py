import dataclasses
import json
import re
import textwrap

from RepoAuditorWeb.lib.form import FieldType, FormField, FormGroup, FormSection
from RepoAuditorWeb.web_experience_impl.page import CreatePage


# ----------------------------------------------------------------------
_GROUPS = [
    FormGroup(
        "MyModule",
        [FormField("MyModule_value", "value", FieldType.Text, "")],
        "My module description.",
        toggle="MyModule_skip",
        sections=[
            FormSection(
                "MyRequirement",
                [FormField("MyModule_MyRequirement_value", "value", FieldType.Text, "")],
                "My requirement description.",
                toggle="MyModule_MyRequirement_skip",
                query="MyQuery",
            ),
        ],
    ),
]

# The page embeds its configuration as JSON so that the form is built by the script rather than
# rendered server-side; that block is what the assertions below inspect.
_CONFIG_REGEX = re.compile(
    r'<script id="config" type="application/json">(?P<config>.*?)</script>',
    re.DOTALL,
)


# ----------------------------------------------------------------------
def _GetConfig(page: str) -> dict[str, object]:
    match = _CONFIG_REGEX.search(page)
    assert match is not None, page

    return json.loads(match.group("config"))


# ----------------------------------------------------------------------
def test_TokenIsEmbedded():
    assert _GetConfig(CreatePage(_GROUPS, "my_token"))["token"] == "my_token"


# ----------------------------------------------------------------------
def test_GroupsAreEmbedded():
    config = _GetConfig(CreatePage(_GROUPS, "my_token"))

    assert config["groups"] == [
        {
            "name": "MyModule",
            "fields": [
                {
                    "name": "MyModule_value",
                    "label": "value",
                    "type": "text",
                    "value": "",
                    "help": "",
                    "choices": [],
                    "minimum": None,
                    "maximum": None,
                    "required": False,
                },
            ],
            "sections": [
                {
                    "name": "MyRequirement",
                    "fields": [
                        {
                            "name": "MyModule_MyRequirement_value",
                            "label": "value",
                            "type": "text",
                            "value": "",
                            "help": "",
                            "choices": [],
                            "minimum": None,
                            "maximum": None,
                            "required": False,
                        },
                    ],
                    "description": "My requirement description.",
                    "toggle": "MyModule_MyRequirement_skip",
                    "toggle_includes": False,
                    "query": "MyQuery",
                },
            ],
            "description": "My module description.",
            "toggle": "MyModule_skip",
            "toggle_includes": False,
        },
    ]


# ----------------------------------------------------------------------
# Values come from the command line, configuration files, and the form, so one that closes the
# element must not escape it.
def test_ValueCannotEndTheConfigElement():
    value = "</script><script>alert(1)</script>"
    groups = [FormGroup("MyModule", [FormField("MyModule_value", "value", FieldType.Text, value)])]

    page = CreatePage(groups, "my_token")

    assert "<script>alert(1)" not in page
    assert _GetConfig(page)["groups"] == [dataclasses.asdict(group) for group in groups]


# ----------------------------------------------------------------------
def test_NoExecuteByDefault():
    assert _GetConfig(CreatePage(_GROUPS, "my_token"))["execute"] is False


# ----------------------------------------------------------------------
def test_IconIsDisplayed():
    page = CreatePage(_GROUPS, "my_token")

    assert '<link rel="icon" type="image/svg+xml" href="/icon.svg">' in page
    assert '<header><h1><img src="/icon.svg" alt="">RepoAuditor</h1></header>' in page


# ----------------------------------------------------------------------
# Resetting discards what a run produced; the values the user entered are left alone.
def test_ResetClearsTheGeneratedContent():
    page = CreatePage(_GROUPS, "my_token")

    assert 'resetButton.addEventListener("click", Reset)' in page
    assert (
        textwrap.dedent(
            """\
            function Reset() {
              outputSection.hidden = true;
              outputTailText = "";
              outputTail.textContent = "";
              output.replaceChildren(outputTail);
              resultsSection.hidden = true;
              results.textContent = "";
              exportButton.hidden = true;
              SetBackResult(null);
              HideToast();

              RefreshResetButton();
            }
            """,
        )
        in page
    )


# ----------------------------------------------------------------------
# The form's section is named for what it is to the user rather than for the command line's
# arguments, and the page's sections are larger than the queries that share their style.
def test_SectionHeadingsLeadThePage():
    page = CreatePage(_GROUPS, "my_token")

    assert "<h2>Options</h2>" in page
    assert "<h2>Arguments</h2>" not in page
    assert "section > h2 {\n  font-size: 15px;\n" in page


# ----------------------------------------------------------------------
# A run without a module would produce no results, which reads as a clean audit, so Execute is
# disabled and an error is displayed beside the buttons until a module is included.
def test_ExecuteRequiresAModule():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.dedent(
            """\
            function RefreshExecuteButton() {
              const noModule = !config.groups.some(
                (group) => !group.toggle || document.getElementById(group.toggle).checked
              );
            """
        )
        in page
    )
    assert "executeButton.disabled = noModule;" in page
    assert 'status.classList.toggle("error", noModule);' in page
    assert 'status.textContent = noModule ? "Include at least one module to execute." : "";' in page
    assert "#status.error { color: var(--error); }" in page
    assert 'form.addEventListener("change", RefreshExecuteButton);' in page
    assert "RefreshResetButton();\nRefreshExecuteButton();\n" in page


# ----------------------------------------------------------------------
# The output carries the console's color codes, so the page colors what the console colors, with its
# own colors, and drops any other code.
def test_OutputRendersTheConsoleColors():
    page = CreatePage(_GROUPS, "my_token")

    assert 'const ansiClasses = { 31: "error", 32: "success", 33: "warning" };' in page
    assert "const parts = line.split(/\\x1b\\[([0-9;]*)m/);" in page
    assert 'if (index % 2) className = ansiClasses[part.split(";")[0]] ?? null;' in page
    assert (
        'className ? Object.assign(document.createElement("span"), { className, textContent: part }) : part,'
        in page
    )
    assert "#output .error, #output .warning, #output .success { font-weight: 600; }" in page
    assert "#output .error { color: var(--error); }" in page
    assert "#output .warning { color: var(--warning); }" in page
    assert "#output .success { color: var(--success); }" in page


# ----------------------------------------------------------------------
# Output arrives in chunks that may end mid-line, so only the unfinished last line is redrawn rather
# than the whole log, which would slow a long run with every chunk.
def test_OutputAppendsCompleteLinesAndRedrawsOnlyTheTail():
    page = CreatePage(_GROUPS, "my_token")

    assert 'const outputTail = output.appendChild(document.createElement("span"));' in page
    assert "AppendOutput(message.content);" in page
    assert 'const lines = (outputTailText + content).split("\\n");' in page
    assert "outputTailText = lines.pop();" in page
    assert 'outputTail.before(...lines.flatMap((line) => [...RenderLine(line), "\\n"]));' in page
    assert (
        'outputTail.replaceChildren(...RenderLine(outputTailText.replace(/\\x1b(\\[[0-9;]*)?$/, "")));'
        in page
    )


# ----------------------------------------------------------------------
# The form can be several screens long, so executing brings the run into view, stopping beneath the
# header rather than behind it.
def test_ExecuteScrollsToTheOutput():
    page = CreatePage(_GROUPS, "my_token")

    # A hidden section has no position, so the output is shown before it is scrolled to.
    assert (
        textwrap.dedent(
            """\
            async function Execute() {
              if (executeButton.disabled) return;

              Reset();
              outputSection.hidden = false;
              ScrollToOutput();
            """,
        )
        in page
    )
    assert '<div id="run">\n<section id="output-section" hidden>' in page
    assert '<div id="results"></div>\n</section>\n</div>\n</main>' in page
    assert (
        "#run:has(> #output-section:not([hidden])) { min-height: calc(100vh - var(--header-clearance)); }"
        in page
    )


# ----------------------------------------------------------------------
# The page does not scroll to the results, so the outcome of a run is reported in a toast that
# stays where it can be seen.
def test_RunOutcomeIsShownInAToast():
    page = CreatePage(_GROUPS, "my_token")

    assert '<div id="toast" role="status" hidden>' in page
    assert (
        textwrap.dedent(
            """\
            function SetRunning(running) {
              if (running) {
                executeButton.disabled = true;
                runResult = null;
                status.classList.remove("error");
                status.textContent = "Executing...";
              } else {
                const outcome = runResult === null || runResult < 0 ? "error" : runResult > 0 ? "warning" : "success";
                toast.className = outcome;
                toastText.textContent = outcomeText[outcome];
                toast.hidden = false;
                // A timer left by an earlier run would otherwise cut this toast short.
                clearTimeout(toastTimer);
                toastTimer = setTimeout(HideToast, toastMilliseconds);
                RefreshToast();
                RefreshExecuteButton();
              }
            """
        )
        in page
    )
    assert "const toastMilliseconds = 5000;" in page
    assert (
        "#toast:not([hidden]), #back:not([hidden]) {\n  position: fixed;\n  bottom: 76px;\n  left: 0;\n  right: 0;\n  width: fit-content;\n  margin-inline: auto;\n  z-index: 3;\n"
        in page
    )


# ----------------------------------------------------------------------
# The outcome reported by the toast follows the result code that accompanies the results; a run that
# ends without one is reported as having errors.
def test_RunOutcomeFollowsTheResult():
    page = CreatePage(_GROUPS, "my_token")

    assert "let runResult = null;\n" in page
    assert "runResult = message.result;\n" in page
    assert (
        'const outcomeText = { error: "Done with errors", warning: "Done with warnings", success: "Done" };'
        in page
    )
    assert (
        '#toast.error { --toast-color: var(--error); --toast-icon: "\\2715"; }\n'
        '#toast.warning { --toast-color: var(--warning); --toast-icon: "!"; }\n'
        '#toast.success { --toast-color: var(--success); --toast-icon: "\\2713"; }\n'
    ) in page


# ----------------------------------------------------------------------
# Nothing has been generated when the page loads, so the reset button starts out disabled and is
# only enabled once a run has produced output or results.
def test_ResetIsDisabledWhenThereIsNothingToReset():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.dedent(
            """\
            function RefreshResetButton() {
              resetButton.disabled = outputSection.hidden && resultsSection.hidden;
            }
            """,
        )
        in page
    )

    assert "BuildForm();\nRefreshResetButton();" in page

    assert "  if (running) resetButton.disabled = true;\n  else RefreshResetButton();\n" in page


# ----------------------------------------------------------------------
def test_Execute():
    assert _GetConfig(CreatePage(_GROUPS, "my_token", execute=True))["execute"] is True


# ----------------------------------------------------------------------
# The form can be several screens long, so its buttons stay at the bottom of the window while it is
# scrolled, beneath the header when they pass it.
def test_ActionsStayInViewWhileTheFormIsScrolled():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.dedent(
            """\
            .actions {
              position: sticky;
              bottom: 0;
              z-index: 1;
              display: flex;
              align-items: center;
              gap: 10px;
              margin: 0 calc(-1 * var(--gutter));
              padding: 12px var(--gutter);
              border-top: 1px solid var(--border);
              background: var(--bg);
            }
            """,
        )
        in page
    )

    assert (
        textwrap.dedent(
            """\
            header {
              padding: 12px 20px;
              border-bottom: 1px solid var(--border);
              position: sticky;
              top: 0;
              background: var(--bg);
              /* Above the form's buttons, which also stay in view and pass beneath it on their way out. */
              z-index: 2;
            }
            """,
        )
        in page
    )


# ----------------------------------------------------------------------
# A collapsed section displays its summary and nothing else, so the switch must belong to the
# summary for the state of the requirement to remain visible and changeable.
def test_ToggleIsASwitchInTheSummary():
    page = CreatePage(_GROUPS, "my_token")

    assert 'input.className = "switch";' in page
    assert "const toggle = summary.appendChild(CreateSwitch(container, field));" in page


# ----------------------------------------------------------------------
# A collapsed container displays its summary and nothing else, so the description must belong to
# the summary for it to remain visible.
def test_DescriptionIsDisplayedBySummary():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.indent(
            textwrap.dedent(
                """\
                if (container.description) {
                  const description = document.createElement("span");
                  description.className = "description";
                  description.textContent = container.description;
                  summary.appendChild(description);
                }
                """,
            ),
            "  ",
        )
        in page
    )


# ----------------------------------------------------------------------
# A long description is truncated while the container is collapsed so that the summaries read as
# rows, and displayed in full once it is expanded.
def test_DescriptionWrapsWhenTheContainerIsExpanded():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.dedent(
            """\
            .module-fields > summary .description,
            .requirement-fields > summary .description {
              font-size: 12px;
              font-weight: 400;
              color: var(--muted);
              min-width: 0;
              overflow: hidden;
              text-overflow: ellipsis;
              white-space: nowrap;
            }
            """,
        )
        in page
    )

    assert (
        textwrap.dedent(
            """\
            .module-fields[open] > summary .description,
            .requirement-fields[open] > summary .description {
              overflow: visible;
              white-space: normal;
            }
            """,
        )
        in page
    )


# ----------------------------------------------------------------------
# The switch is on while the container runs, whether its field is phrased as 'include' or 'skip'.
def test_SwitchIsOnWhileTheContainerRuns():
    page = CreatePage(_GROUPS, "my_token")

    assert "input.checked = container.toggle_includes === Boolean(field.value);" in page
    assert "readers.set(field.name, () => container.toggle_includes === input.checked);" in page


# ----------------------------------------------------------------------
# A module is displayed expanded so that its fields are apparent; the requirements it holds are
# collapsed so that a module with many of them stays legible.
def test_ModulesAreExpandedAndRequirementsAreCollapsed():
    page = CreatePage(_GROUPS, "my_token")

    assert 'CreateContainer(group, "module-fields", true)' in page
    assert 'CreateContainer(section, "requirement-fields", false)' in page
    assert 'CreateContainer({ name: query, fields: [] }, "query-fields", false)' in page
    assert "details.open = open;" in page


# ----------------------------------------------------------------------
# The requirements of a query are enclosed by a single container for the run of them, which is
# collapsed so that a module with many queries stays legible.
def test_RequirementsAreGroupedByTheirCollapsedQuery():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.indent(
            textwrap.dedent(
                """\
                if (section.query && section.query !== query) {
                  query = section.query;
                  parent = CreateContainer({ name: query, fields: [] }, "query-fields", false);
                  details.appendChild(parent);
                }

                const fields = parent.appendChild(CreateContainer(section, "requirement-fields", false));
                """,
            ),
            "      ",
        )
        in page
    )


# ----------------------------------------------------------------------
# Measuring the labels opens and closes every section, after which WebKit keeps reserving the height
# of a collapsed section's contents unless they are removed from the layout.
def test_CollapsedSectionsReserveNoSpace():
    page = CreatePage(_GROUPS, "my_token")

    assert "#form details:not([open]) > :not(summary) { display: none; }" in page


# ----------------------------------------------------------------------
# A query has no toggle of its own, so a module disables the requirements nested within its queries.
def test_ModuleDisablesRequirementsWithinQueries():
    page = CreatePage(_GROUPS, "my_token")

    assert 'details.querySelectorAll(":scope > details, :scope > .query-fields > details")' in page


# ----------------------------------------------------------------------
# The module is the outermost grouping, so its name is set at least as prominently as the queries
# nested within it.
def test_ModuleNameIsMoreProminentThanQueryName():
    page = CreatePage(_GROUPS, "my_token")

    assert ".module-fields > summary { font-size: 17px; padding: 10px 0; }" in page
    assert (
        textwrap.dedent(
            """\
            .module-fields > summary,
            .query-fields > summary { font-weight: 700; }
            """,
        )
        in page
    )
    assert (
        textwrap.dedent(
            """\
            .query-fields > summary {
              margin-left: -12px;
              padding: 8px 0;
              /* Uppercase distinguishes a query from the requirements it holds without competing with the
                 module name in size. */
              font-size: 13px;
              text-transform: uppercase;
              letter-spacing: 0.04em;
            }
            """,
        )
        in page
    )


# ----------------------------------------------------------------------
# What a module or requirement expects has no effect while it does not run, so the controls that
# state it are disabled rather than left to be set to no purpose.
def test_ControlsAreDisabledWhenTheContainerDoesNotRun():
    page = CreatePage(_GROUPS, "my_token")

    assert "const disabled = inherited || !toggle.checked;" in page
    assert 'details.classList.toggle("disabled", disabled);' in page
    assert 'details.addEventListener("refresh-disabling", Refresh);' in page


# ----------------------------------------------------------------------
# The toggle is what reverses the state it decides, so disabling it along with the rest would leave
# no way back. A container disabled by the one that holds it is past reversing, so its toggle goes
# with it.
def test_ToggleStaysEnabledUnlessItIsDisabledFromAbove():
    page = CreatePage(_GROUPS, "my_token")

    assert "element.disabled = element === toggle ? inherited : disabled;" in page


# ----------------------------------------------------------------------
# A skipped module runs none of its requirements, so the sections it holds are disabled with it.
def test_SkippedModuleDisablesItsRequirements():
    page = CreatePage(_GROUPS, "my_token")

    assert 'const inherited = details.dataset.inherited === "disabled";' in page
    assert 'nested.dataset.inherited = disabled ? "disabled" : "";' in page
    assert 'nested.dispatchEvent(new Event("refresh-disabling"));' in page


# ----------------------------------------------------------------------
# A module is wired before the sections it holds, which do not exist while it is being built.
def test_DisablingIsWiredOnceTheFormIsBuilt():
    page = CreatePage(_GROUPS, "my_token")

    assert "for (const Wire of pendingDisabling) refreshDisabling.push(Wire());" in page
    assert "pendingDisabling.length = 0;" in page
    assert "refreshDisabling.length = 0;" in page


# ----------------------------------------------------------------------
# A run disables every control and enabling them all is what ending it would otherwise do, which
# would revive the controls of a module or requirement that does not run. The state is refreshed
# rather than rewired so that listeners do not accumulate across runs.
def test_EndingARunDoesNotReviveDisabledControls():
    page = CreatePage(_GROUPS, "my_token")

    assert "if (!running) for (const Refresh of refreshDisabling) Refresh();" in page
    assert "for (const Wire of pendingDisabling) Wire();" not in page


# ----------------------------------------------------------------------
# A control that cannot be set is dimmed along with its label, since a label naming an editable
# control is what makes the row look editable.
def test_DisabledControlsAreDimmed():
    page = CreatePage(_GROUPS, "my_token")

    assert ".field :disabled { opacity: 0.5; cursor: default; }" in page
    assert ".field:has(:disabled) > label { opacity: 0.5; }" in page


# ----------------------------------------------------------------------
# A module or requirement that does not run is muted, so that its state does not have to be read
# from its switch alone.
def test_ContainersThatDoNotRunAreMuted():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.dedent(
            """\
            .module-fields.disabled { background: transparent; border-style: dashed; }

            .module-fields.disabled > summary .name,
            .module-fields.disabled .query-fields > summary,
            .requirement-fields.disabled > summary .name { color: var(--skipped); }
            """,
        )
        in page
    )


# ----------------------------------------------------------------------
# A label carries the field's description beneath its name, which makes it taller than the control
# it names, so the two are centered against each other rather than aligned at the top.
def test_ControlsAreCenteredAgainstTheirDescription():
    page = CreatePage(_GROUPS, "my_token")

    assert "align-items: center;" in page
    assert ".field > label { color: var(--fg); }" in page

    # The row centers the control, so a checkbox needs no offset of its own to line up with it.
    assert 'input[type="checkbox"] { width: 16px; height: 16px; margin: 0; }' in page


# ----------------------------------------------------------------------
# The webview disables selection across the page, so the output and results opt back in to it so
# that they can be copied.
def test_OutputAndResultsAreSelectable():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.dedent(
            """\
            #output, #results {
              -webkit-user-select: text;
              user-select: text;
              cursor: auto;
            }
            """,
        )
        in page
    )


# ----------------------------------------------------------------------
# Results are displayed in the order they ran unless sorting by result value is requested.
def test_ResultsOrderDefaultsToRunOrder():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.dedent(
            """\
            <label class="results-order">Sort by
            <select id="results-order">
            <option value="run" selected>Run order</option>
            <option value="result_value">Kind</option>
            </select>
            </label>
            """,
        )
        in page
    )


# ----------------------------------------------------------------------
# The order is drawn from the result values so that a new value cannot be left unsorted.
def test_ResultValuesAreOrderedByAttentionNeeded():
    config = _GetConfig(CreatePage(_GROUPS, "my_token"))

    assert config["result_values"] == ["error", "warning", "success", "does_not_apply", "skipped"]


# ----------------------------------------------------------------------
def test_ResultsAreOrderedWhenTheyArrive():
    page = CreatePage(_GROUPS, "my_token")

    assert 'if (message.type === "results") {\n      ShowResults(message);' in page


# ----------------------------------------------------------------------
def test_ExportFailureIsReported():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        '  SaveFile(exportFile.filename, exportFile.content, "application/json").catch((error) =>\n'
        "    alert(`The results could not be exported.\\n\\n${error.message}`)\n"
        "  );\n"
    ) in page


# ----------------------------------------------------------------------
def test_ResultsAreReorderedWhenTheOrderChanges():
    page = CreatePage(_GROUPS, "my_token")

    assert 'resultsOrder.addEventListener("change", OrderResults);' in page


# ----------------------------------------------------------------------
def test_ExportIsBesideTheHeading():
    page = CreatePage(_GROUPS, "my_token")

    assert '<h2>Results</h2>\n<button type="button" id="export" hidden>Export JSON</button>\n' in page


# ----------------------------------------------------------------------
def test_FiltersAreGrouped():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.dedent(
            """\
            <div class="results-filters" role="group" aria-labelledby="results-filters-title">
            <span id="results-filters-title">Filters</span>
            """,
        )
        in page
    )


# ----------------------------------------------------------------------
def test_FiltersAreBeneathTheSummary():
    page = CreatePage(_GROUPS, "my_token")

    assert '\n  results.querySelector("table.summary").after(resultsFilters);\n' in page


# ----------------------------------------------------------------------
def test_ResultsControlsAreHiddenWithoutRequirements():
    page = CreatePage(_GROUPS, "my_token")

    assert "#results-section:not(:has(.requirement)) .results-filters { display: none; }" in page


# ----------------------------------------------------------------------
def test_DisplayCheckboxesAreCheckedByDefault():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.dedent(
            """\
            <label><input type="checkbox" id="show-resolution" checked>Resolution</label>
            <label><input type="checkbox" id="show-rationale" checked>Rationale</label>
            """,
        )
        in page
    )


# ----------------------------------------------------------------------
def test_SectionsAreHiddenByTheirCheckbox():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.dedent(
            """\
            #results-section:has(#show-resolution:not(:checked)) .resolution,
            #results-section:has(#show-rationale:not(:checked)) .rationale { display: none; }
            """,
        )
        in page
    )


# ----------------------------------------------------------------------
# Scrolling to new output would move selected text away before it is copied, or extend a selection
# in progress.
def test_OutputDoesNotScrollWhileSelecting():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.dedent(
            """\
            function IsSelectingOutput() {
              const selection = getSelection();
              return !selection.isCollapsed && output.contains(selection.anchorNode);
            }
            """,
        )
        in page
    )
    assert "if (atBottom && !IsSelectingOutput()) output.scrollTop = output.scrollHeight;" in page


# ----------------------------------------------------------------------
# Following a link moves focus to the browser, so 'mouseout' may never fire.
def test_LinkStatusIsHiddenWhenALinkIsFollowed():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.dedent(
            """\
            function HideLinkStatus(event) {
              if (FindLink(event.target)) linkStatus.hidden = true;
            }

            document.addEventListener("mouseout", HideLinkStatus);
            document.addEventListener("click", HideLinkStatus);
            """,
        )
        in page
    )
    assert "window.open" not in page


# ----------------------------------------------------------------------
# Only the window can reveal the path of a chosen file, so the picker is hidden in a browser.
def test_FilePickerIsShownByTheWindow():
    page = CreatePage(_GROUPS, "my_token")

    assert 'row.appendChild(field.type === "file_path" ? CreateFilePicker(control) : control);' in page
    assert "button.hidden = !window.pywebview?.api;" in page
    assert (
        'window.addEventListener("pywebviewready", () => { button.hidden = false; }, { once: true });' in page
    )
    assert "const path = await window.pywebview.api.SelectFile();" in page


# ----------------------------------------------------------------------
# The button displays only an icon, so its name is provided for tooltips and screen readers.
def test_FilePickerIsLabeled():
    page = CreatePage(_GROUPS, "my_token")

    assert 'button.title = "Browse...";' in page
    assert 'button.setAttribute("aria-label", "Browse...");' in page


# ----------------------------------------------------------------------
# The switch is drawn from a checkbox, so assistive technology is told it is an on/off switch and what it runs.
def test_SwitchIsAnnounced():
    page = CreatePage(_GROUPS, "my_token")

    assert 'input.setAttribute("role", "switch");' in page
    assert 'input.setAttribute("aria-label", input.title);' in page


# ----------------------------------------------------------------------
# The page does not move when a run ends, so clicking the outcome in the toast returns to its output.
def test_ToastScrollsToTheOutput():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        '<button type="button" id="toast-go" title="Go to the output"><span id="toast-text"></span></button>'
        in page
    )
    assert '#toast-go::after, #back-go::after { content: "\\2193"; color: var(--muted); }' in page
    assert (
        textwrap.dedent(
            """\
            toastGo.addEventListener("click", () => {
              HideToast();
              ScrollToOutput();
            });
            """
        )
        in page
    )


# ----------------------------------------------------------------------
# The toast shows an arrow while the end of the output is below the window.
def test_ToastFollowsTheOutputPosition():
    page = CreatePage(_GROUPS, "my_token")

    assert "#toast.reached #toast-go::after { content: none; }" in page
    assert (
        textwrap.dedent(
            """\
            function RefreshToast() {
              toast.classList.toggle("reached", output.getBoundingClientRect().bottom <= innerHeight);
            }
            """
        )
        in page
    )
    assert (
        "for (const Refresh of [RefreshToast, RefreshBackPill]) {\n"
        '  window.addEventListener("scroll", Refresh, { passive: true });\n'
        '  window.addEventListener("resize", Refresh);\n'
        "}\n"
    ) in page


# ----------------------------------------------------------------------
# The toast can be closed before it closes on its own, without leaving the page's position.
def test_ToastCanBeClosed():
    page = CreatePage(_GROUPS, "my_token")

    assert '<button type="button" id="toast-close" aria-label="Close">&times;</button>' in page
    assert 'document.getElementById("toast-close").addEventListener("click", HideToast);' in page


# ----------------------------------------------------------------------
# The configuration is exported from what the form holds, whether or not it has been executed.
def test_ExportConfigIsAtTheEndOfTheFormActions():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.dedent(
            """\
            <span id="status"></span>
            <button type="button" id="export-config">Export Settings</button>
            </div>
            """,
        )
        in page
    )
    assert "button#export-config { margin-left: auto; }" in page
    assert 'exportConfigButton.addEventListener("click", ExportConfig);' in page


# ----------------------------------------------------------------------
def test_ExportConfigSubmitsTheFormValues():
    page = CreatePage(_GROUPS, "my_token")

    assert '    const response = await PostArguments("/api/config");\n' in page
    assert '    await SaveFile(filename, content, "application/yaml");\n' in page


# ----------------------------------------------------------------------
def test_ExportConfigFailureIsReported():
    page = CreatePage(_GROUPS, "my_token")

    assert "    alert(`The settings could not be exported.\\n\\n${error.message}`);\n" in page


# ----------------------------------------------------------------------
# A result is often what prompts a change to its requirement's options, so each result offers a way
# to them, found by the module and requirement it names.
def test_ResultsOfferToEditTheirRequirementOptions():
    page = CreatePage(_GROUPS, "my_token")

    assert "requirementFields.set(RequirementKey(group.name, section.name), fields);" in page
    assert "for (const requirement of runOrder) AddEditButton(requirement);" in page
    assert (
        textwrap.indent(
            textwrap.dedent(
                """\
                const fields = requirementFields.get(
                  RequirementKey(summary.querySelector(".module").textContent, summary.querySelector(".name").textContent),
                );
                if (!fields) return;
                """,
            ),
            "  ",
        )
        in page
    )
    assert 'button.title = "View and edit this requirement\'s options";' in page
    assert 'button.setAttribute("aria-label", button.title);' in page


# ----------------------------------------------------------------------
# The options are collapsed within their module and query, so reaching them expands what encloses
# them and brings them into view beneath the header, where they flash so that the eye lands on them.
def test_EditRevealsTheRequirementOptions():
    page = CreatePage(_GROUPS, "my_token")

    assert (
        textwrap.dedent(
            """\
            function GoTo(details) {
              details.scrollIntoView({ behavior: ScrollBehavior(), block: "start" });
              details.querySelector(":scope > summary").focus({ preventScroll: true });

              // The flash draws the eye. The tint holds before it fades, as it would otherwise be gone by the
              // end of a long scroll.
              const background = "color-mix(in srgb, var(--accent) 20%, transparent)";
              details.animate([{ background }, { background, offset: 0.6, easing: "ease-out" }, {}], 3000);
            }
            """,
        )
        in page
    )
    assert (
        'for (let details = fields; details; details = details.parentElement.closest("details")) details.open = true;'
        in page
    )
    assert (
        "#output-section, .requirement-fields, .requirement { scroll-margin-top: var(--header-clearance); }"
        in page
    )


# ----------------------------------------------------------------------
# Options reached from a result offer a way back to it, which is displayed while the result is below the
# window and is withdrawn once it is used or dismissed.
def test_ReachedOptionsOfferAWayBackToTheirResult():
    page = CreatePage(_GROUPS, "my_token")

    assert 'button.addEventListener("click", () => GoToFields(fields, requirement));' in page
    assert '<button type="button" id="back-go">Back to result</button>' in page
    assert '<button type="button" id="back-close" aria-label="Close">&times;</button>' in page
    assert "  HideToast();\n  SetBackResult(requirement);\n  GoTo(fields);\n" in page
    assert "backPill.hidden = !backResult || backResult.getBoundingClientRect().top < innerHeight;" in page
    assert (
        textwrap.dedent(
            """\
            document.getElementById("back-go").addEventListener("click", () => {
              const requirement = backResult;
              SetBackResult(null);
              GoTo(requirement);
            });
            document.getElementById("back-close").addEventListener("click", () => SetBackResult(null));
            """,
        )
        in page
    )
