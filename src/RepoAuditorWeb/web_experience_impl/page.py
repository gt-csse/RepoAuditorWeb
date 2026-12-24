"""Generates the HTML page displayed by the web experience."""

import dataclasses
import json
import textwrap

from typing import TYPE_CHECKING

from RepoAuditorWeb.lib.summary import RESULT_VALUE_NAMES

if TYPE_CHECKING:
    from RepoAuditorWeb.lib.form import FormContainer, FormGroup


# ----------------------------------------------------------------------
def CreatePage(
    groups: list[FormGroup],
    token: str,
    *,
    common: FormContainer | None = None,
    execute: bool = False,
    display_resolution: bool = True,
    display_rationale: bool = True,
) -> str:
    """Create the page that displays the form, the execution output, and the results."""

    # The form is built by the page from this data rather than being rendered here so that a single
    # description of each field drives both the initial display and the values that are submitted.
    config = json.dumps(
        {
            "token": token,
            "execute": execute,
            "common": None if common is None else dataclasses.asdict(common),
            "groups": [dataclasses.asdict(group) for group in groups],
            # The values are declared with those needing attention last; sorting by result value
            # leads with them so that what needs attention comes first.
            "result_values": list(reversed(RESULT_VALUE_NAMES.values())),
        },
        # A value containing '</script>' would otherwise end the element and run as markup.
    ).replace("<", "\\u003c")

    return textwrap.dedent(
        """\
        <!DOCTYPE html>
        <html lang="en">
        <head>
        <meta charset="utf-8">
        <title>RepoAuditor</title>
        <link rel="icon" type="image/svg+xml" href="/icon.svg">
        <style>
        {style}
        </style>
        </head>
        <body>
        <header><h1><img src="/icon.svg" alt="">RepoAuditor</h1></header>
        <main>
        <section id="arguments">
        <h2>Options</h2>
        <form id="form" autocomplete="off"></form>
        <div class="actions">
        <button type="button" id="execute">Execute</button>
        <button type="button" id="reset">Reset</button>
        <span id="status"></span>
        <button type="button" id="export-config">Export Settings</button>
        </div>
        </section>
        <div id="run">
        <section id="output-section" hidden>
        <h2>Output</h2>
        <pre id="output"></pre>
        </section>
        <section id="results-section" hidden>
        <h2>Results</h2>
        <button type="button" id="export" hidden>Export JSON</button>
        <div class="results-filters" role="group" aria-labelledby="results-filters-title">
        <span id="results-filters-title">Filters</span>
        <label><input type="checkbox" id="show-resolution"{resolution_checked}>Resolution</label>
        <label><input type="checkbox" id="show-rationale"{rationale_checked}>Rationale</label>
        <label class="results-order">Sort by
        <select id="results-order">
        <option value="run" selected>Run order</option>
        <option value="result_value">Kind</option>
        </select>
        </label>
        </div>
        <div id="results"></div>
        </section>
        </div>
        </main>
        <div id="link-status" hidden></div>
        <div id="back" hidden>
        <button type="button" id="back-go">Back to result</button>
        <button type="button" id="back-close" aria-label="Close">&times;</button>
        </div>
        <div id="toast" role="status" hidden>
        <button type="button" id="toast-go" title="Go to the output"><span id="toast-text"></span></button>
        <button type="button" id="toast-close" aria-label="Close">&times;</button>
        </div>
        <script id="config" type="application/json">{config}</script>
        <script>
        {script}
        </script>
        </body>
        </html>
        """,
    ).format(
        style=_STYLE,
        script=_SCRIPT,
        config=config,
        resolution_checked=" checked" if display_resolution else "",
        rationale_checked=" checked" if display_rationale else "",
    )


# ----------------------------------------------------------------------
# ----------------------------------------------------------------------
# ----------------------------------------------------------------------
_STYLE = textwrap.dedent(
    """\
    :root {
      color-scheme: light dark;
      --bg: #ffffff;
      --fg: #1c1c1e;
      --muted: #6b6b70;
      --border: #d8d8dc;
      --panel: #f6f6f8;
      --accent: #0b5fff;
      --success: #1a7f37;
      --warning: #9a6700;
      --error: #c1121f;
      --skipped: #6b6b70;
      /* Distinguishes the rationale from the resolution without implying a result value. */
      --rationale: #7c4dcc;
    }

    @media (prefers-color-scheme: dark) {
      :root {
        --bg: #1c1c1e;
        --fg: #f2f2f7;
        --muted: #9a9aa0;
        --border: #3a3a3c;
        --panel: #262629;
        --accent: #4f8bff;
        --success: #3fb950;
        --warning: #d29922;
        --error: #ff6b6b;
        --skipped: #9a9aa0;
        --rationale: #b48ef5;
      }
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      background: var(--bg);
      color: var(--fg);
      font: 14px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif;
    }

    header {
      padding: 12px 20px;
      border-bottom: 1px solid var(--border);
      position: sticky;
      top: 0;
      background: var(--bg);
      /* Above the form's buttons, which also stay in view and pass beneath it on their way out. */
      z-index: 2;
    }

    header h1 {
      display: flex;
      align-items: center;
      gap: 8px;
      margin: 0;
      font-size: 16px;
      letter-spacing: 0.02em;
    }

    header h1 img { width: 24px; height: 24px; }

    main { --gutter: 20px; --header-clearance: 64px; padding: var(--gutter); max-width: 1100px; margin: 0 auto; }

    section { margin-bottom: 24px; }

    /* Scrolled into view when a run begins, the log stops beneath the header rather than behind it, as
       do a requirement's options and its result when one is reached from the other. */
    #output-section, .requirement-fields, .requirement { scroll-margin-top: var(--header-clearance); }

    /* The log starts empty and is last on the page, so the run reserves a window's height beneath the
       header; otherwise the page is too short for it to be scrolled to the top when a run begins. The
       results share the reservation so that they arrive in view, directly beneath the log. */
    #run:has(> #output-section:not([hidden])) { min-height: calc(100vh - var(--header-clearance)); }

    /* The page's sections are larger than the queries nested within them, which share their
       uppercase style, so that the page's structure reads from the outside in. */
    section > h2 {
      font-size: 15px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--muted);
      margin: 0 0 10px;
    }

    .module-fields {
      border: 1px solid var(--border);
      border-radius: 6px;
      margin: 0 0 12px;
      padding: 0 14px 12px;
      background: var(--panel);
    }

    /* A collapsed module leaves only its summary behind, so the padding that separates the summary
       from the border belongs to the summary rather than to the container. */
    .module-fields:not([open]) { padding-bottom: 0; }

    /* The module is the outermost grouping, so its name is set larger than the query names nested
       within it. */
    .module-fields > summary { font-size: 17px; padding: 10px 0; }

    /* The label column is as wide as the widest label on the page, measured once the form is built,
       so that labels are not truncated while space is available and the controls of every module
       still line up in a single column. The fallback applies until that measurement is made. */
    #form { --label-width: 220px; }

    /* The label carries the field's description beneath its name, which makes it taller than the
       control it names. Centering the two against each other keeps the description beside its
       control rather than trailing below it. */
    .field {
      display: grid;
      grid-template-columns: minmax(0, var(--label-width)) minmax(0, 1fr);
      column-gap: 24px;
      align-items: center;
      padding: 6px 0;
    }

    .field > label { color: var(--fg); }

    .field .help { display: block; color: var(--muted); font-size: 12px; }

    /* A field that must be provided is marked so that it is apparent before the form is submitted. */
    .field .required {
      color: var(--error);
      font-weight: 600;
      margin-left: 3px;
    }

    /* A query's and a requirement's contents are indented beneath its name so that they read as
       belonging to it rather than to the container that holds it. */
    .query-fields,
    .requirement-fields {
      border-top: 1px solid var(--border);
      margin-top: 6px;
      padding-left: 12px;
    }

    /* The query's summary already divides it from what precedes it, so its first requirement does
       not draw a second rule immediately beneath it. */
    .query-fields > summary + .requirement-fields {
      border-top: none;
      margin-top: 0;
    }

    .query-fields > summary {
      margin-left: -12px;
      padding: 8px 0;
      /* Uppercase distinguishes a query from the requirements it holds without competing with the
         module name in size. */
      font-size: 13px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }

    .requirement-fields > summary { margin-left: -12px; padding: 7px 0; }

    /* Measuring the labels opens and closes every section, after which WebKit (the engine behind
       the window) keeps reserving the height of a collapsed section's contents. */
    #form details:not([open]) > :not(summary) { display: none; }

    .module-fields > summary,
    .query-fields > summary,
    .requirement-fields > summary {
      display: flex;
      align-items: center;
      gap: 8px;
      font-weight: 600;
      cursor: pointer;
      list-style: none;
    }

    .module-fields > summary,
    .query-fields > summary { font-weight: 700; }

    .module-fields > summary::-webkit-details-marker,
    .query-fields > summary::-webkit-details-marker,
    .requirement-fields > summary::-webkit-details-marker { display: none; }

    .module-fields > summary::before,
    .query-fields > summary::before,
    .requirement-fields > summary::before {
      content: "";
      width: 0;
      height: 0;
      border-left: 5px solid currentColor;
      border-top: 4px solid transparent;
      border-bottom: 4px solid transparent;
      color: var(--muted);
      transition: transform 0.15s;
    }

    .module-fields[open] > summary::before,
    .query-fields[open] > summary::before,
    .requirement-fields[open] > summary::before { transform: rotate(90deg); }

    /* The description accompanies the name rather than competing with it, and yields its width to
       the name and the switch so that neither is displaced by a long one. */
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

    /* A collapsed container is a single row that the summaries above and below it are read against,
       so a long description is truncated there. Once the container is expanded it is the one being
       read, and the whole description matters more than the height of the row it occupies. */
    .module-fields[open] > summary .description,
    .requirement-fields[open] > summary .description {
      overflow: visible;
      white-space: normal;
    }

    /* The marker, the name and the switch remain on the first line of a wrapped description rather
       than being centered against the block it becomes. */
    .module-fields[open] > summary,
    .requirement-fields[open] > summary { align-items: baseline; }

    .module-fields[open] > summary::before,
    .requirement-fields[open] > summary::before { align-self: center; }

    /* The switch is pushed to the trailing edge so that the state of every module and requirement can
       be read down a single column rather than at the end of names of differing length. Requirement
       switches are faded so that a long list of them stays quiet beside the module's. */
    input[type="checkbox"].switch {
      --size: 16px;
      position: relative;
      flex: none;
      width: calc(var(--size) * 2 + 4px);
      height: calc(var(--size) + 4px);
      margin: 0 0 0 auto;
      border: 1px solid var(--muted);
      border-radius: var(--size);
      background: transparent;
      appearance: none;
      cursor: pointer;
      transition: background 0.15s, border-color 0.15s;
    }

    input[type="checkbox"].switch::after {
      content: "";
      position: absolute;
      top: 1px;
      left: 1px;
      width: var(--size);
      height: var(--size);
      border-radius: 50%;
      background: var(--muted);
      transition: transform 0.15s;
    }

    input[type="checkbox"].switch:checked {
      border-color: transparent;
      background: color-mix(in srgb, var(--success) 40%, var(--bg));
    }

    input[type="checkbox"].switch:checked::after {
      background: #fff;
      box-shadow: 0 1px 2px rgba(0, 0, 0, 0.25);
      transform: translateX(var(--size));
    }

    .module-fields > summary > input[type="checkbox"].switch { --size: 18px; }

    .module-fields > summary > input[type="checkbox"].switch:checked { background: var(--success); }

    /* A switch inside a module that does not run has no effect, so it is gray rather than green. */
    input[type="checkbox"].switch:disabled { cursor: default; }

    input[type="checkbox"].switch:disabled:checked { background: color-mix(in srgb, var(--muted) 50%, var(--bg)); }

    /* A module or requirement that does not run is muted, so that its state reads at a glance rather
       than only from its switch. Colors are muted rather than the opacity lowered, since the disabled
       controls within it are already dimmed and would otherwise be dimmed twice. */
    .module-fields.disabled { background: transparent; border-style: dashed; }

    .module-fields.disabled > summary .name,
    .module-fields.disabled .query-fields > summary,
    .requirement-fields.disabled > summary .name { color: var(--skipped); }

    input[type="text"], input[type="number"], select {
      width: 100%;
      /* Widening a control past what its value can occupy makes it harder to read, not easier. */
      max-width: 60ch;
      padding: 6px 8px;
      border: 1px solid var(--border);
      border-radius: 4px;
      background: var(--bg);
      color: var(--fg);
      font: inherit;
    }

    /* The row centers the control against its label, so the checkbox needs no offset of its own. */
    input[type="checkbox"] { width: 16px; height: 16px; margin: 0; }

    /* The form can be several screens long, so its buttons stay at the bottom of the window while
       it is scrolled, the way the header stays at the top. They are held within the form's section,
       so they are left behind rather than covering the output and results beneath it. */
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

    button {
      padding: 7px 16px;
      border: 1px solid transparent;
      border-radius: 4px;
      background: var(--accent);
      color: #fff;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
    }

    button#reset,
    button#export-config,
    button#export,
    .file-path > button { background: transparent; color: var(--fg); border-color: var(--border); }

    /* Exporting does not run the audit, so it is set apart from the buttons that do. */
    button#export-config { margin-left: auto; }

    button#export {
      padding: 3px 10px;
      background: linear-gradient(color-mix(in srgb, var(--fg) 4%, var(--bg)), color-mix(in srgb, var(--fg) 12%, var(--bg)));
      box-shadow: 0 1px 2px rgb(0 0 0 / 0.2), inset 0 1px 0 rgb(255 255 255 / 0.12);
      font-weight: normal;
    }

    button#export:active {
      background: color-mix(in srgb, var(--fg) 12%, var(--bg));
      box-shadow: inset 0 1px 2px rgb(0 0 0 / 0.2);
    }

    .file-path { display: flex; gap: 8px; }

    .file-path > input { flex: 1; min-width: 0; }

    .file-path > button { padding: 7px 10px; }

    /* An inline icon would otherwise sit on the text baseline, leaving space beneath it. */
    button > svg { display: block; }

    button:disabled { opacity: 0.5; cursor: default; }

    /* A control that has no effect is dimmed so that it reads as inert rather than as one that
       happens to be ignored. The label is dimmed with it, since a label naming a control that
       cannot be set is what makes the row look editable. */
    .field :disabled { opacity: 0.5; cursor: default; }

    .field:has(:disabled) > label { opacity: 0.5; }

    #status { color: var(--muted); }

    #status.error { color: var(--error); }

    #output {
      margin: 0;
      padding: 12px;
      border: 1px solid var(--border);
      border-radius: 6px;
      background: var(--panel);
      max-height: 420px;
      overflow: auto;
      white-space: pre-wrap;
      word-break: break-word;
      font: 12px/1.45 ui-monospace, "Cascadia Mono", monospace;
    }

    /* The log is colored where the console colors it, in bold as the console does, using the
       page's colors rather than the terminal's. */
    #output .error, #output .warning, #output .success { font-weight: 600; }
    #output .error { color: var(--error); }
    #output .warning { color: var(--warning); }
    #output .success { color: var(--success); }

    /* The webview disables selection across the page so that it behaves like an application, but
       the output and results are meant to be copied elsewhere. */
    #output, #results {
      -webkit-user-select: text;
      user-select: text;
      cursor: auto;
    }

    /* Setting 'display' overrides the 'hidden' attribute, so the row only applies once the section is shown. */
    #results-section:not([hidden]) { display: flex; flex-wrap: wrap; align-items: baseline; }

    #results-section > h2 { flex-grow: 1; }

    #results { flex-basis: 100%; }

    /* The filters sit within the results, which allow selection, but are controls rather than content. */
    .results-filters {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      column-gap: 16px;
      width: fit-content;
      margin-bottom: 18px;
      padding: 8px 14px;
      border: 1px solid var(--border);
      border-radius: 8px;
      background: var(--panel);
      color: var(--muted);
      white-space: nowrap;
      -webkit-user-select: none;
      user-select: none;
      cursor: default;
    }

    #results-filters-title { font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.08em; }

    .results-order { display: flex; align-items: baseline; gap: 8px; }

    .results-order > select { width: auto; }

    /* A flex label would take its baseline from the checkbox's bottom edge, raising the text above the
       order's; laid out inline, the text is the baseline and the checkbox is centered against it. */
    .results-filters > label > input { vertical-align: middle; margin: 0 6px 0 0; }

    /* Only requirements are sorted or have sections to show, so a failed run or one with nothing to
       report has nothing to control. */
    #results-section:not(:has(.requirement)) .results-filters { display: none; }

    /* Sections are hidden rather than omitted so that showing them again does not require another run. */
    #results-section:has(#show-resolution:not(:checked)) .resolution,
    #results-section:has(#show-rationale:not(:checked)) .rationale { display: none; }

    table.summary { border-collapse: collapse; margin-bottom: 18px; }

    table.summary th, table.summary td {
      border: 1px solid var(--border);
      padding: 5px 12px;
      text-align: left;
    }

    table.summary td { text-align: right; font-variant-numeric: tabular-nums; }

    table.summary tr.success th { color: var(--success); }
    table.summary tr.warning th { color: var(--warning); }
    table.summary tr.error th { color: var(--error); }
    table.summary tr.skipped th, table.summary tr.does_not_apply th { color: var(--skipped); }

    .requirement {
      border: 1px solid var(--border);
      border-left-width: 4px;
      border-radius: 6px;
      padding: 12px 16px;
      margin-bottom: 12px;
      background: var(--panel);
    }

    .requirement.error { border-left-color: var(--error); }
    .requirement.warning { border-left-color: var(--warning); }
    .requirement.success { border-left-color: var(--success); }
    .requirement.skipped, .requirement.does_not_apply { border-left-color: var(--skipped); }

    .requirement > summary {
      font-size: 15px;
      font-weight: 600;
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      cursor: pointer;
      list-style: none;
    }

    /* The default triangle cannot be styled consistently across engines, so it is replaced with a
       marker that rotates to reflect the open state. */
    .requirement > summary::-webkit-details-marker { display: none; }

    .requirement > summary::before {
      content: "";
      width: 0;
      height: 0;
      border-left: 5px solid currentColor;
      border-top: 4px solid transparent;
      border-bottom: 4px solid transparent;
      color: var(--muted);
      transition: transform 0.15s;
    }

    .requirement[open] > summary::before { transform: rotate(90deg); }

    .requirement > summary .name { font-family: ui-monospace, monospace; }

    .requirement > summary > button.edit {
      margin-left: auto;
      padding: 5px 7px;
      border-color: var(--border);
      background: var(--bg);
      color: var(--fg);
    }

    .requirement > summary > button.edit:hover { border-color: var(--muted); }

    /* The module a requirement came from is displayed ahead of its name so that results drawn from
       several modules remain attributable. */
    .requirement > summary .module {
      font-size: 11px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
      padding: 2px 8px;
      border: 1px solid var(--border);
      border-radius: 10px;
      background: var(--bg);
    }

    .requirement > summary .badge {
      font-size: 11px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      padding: 2px 8px;
      border-radius: 10px;
      border: 1px solid currentColor;
    }

    .requirement.error > summary .badge { color: var(--error); }
    .requirement.warning > summary .badge { color: var(--warning); }
    .requirement.success > summary .badge { color: var(--success); }
    .requirement.skipped > summary .badge,
    .requirement.does_not_apply > summary .badge { color: var(--skipped); }

    .requirement > .body { margin-top: 10px; }

    /* 'Resolution' (what to do) and 'Rationale' (why it matters) are different kinds of guidance,
       so each is enclosed in its own block. The content is authored as Markdown and brings its own
       headings and emphasis, which a label alone cannot compete with. */
    .requirement .resolution,
    .requirement .rationale {
      margin-top: 14px;
      border: 1px solid var(--border);
      border-left: 3px solid var(--section-accent);
      border-radius: 5px;
      background: var(--bg);
      /* Clips the header's tint to the rounded corners so it meets the border on both edges. */
      overflow: hidden;
    }

    .requirement .resolution { --section-accent: var(--accent); }
    .requirement .rationale { --section-accent: var(--rationale); }

    .requirement .resolution > summary,
    .requirement .rationale > summary {
      font-size: 11px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.10em;
      color: var(--section-accent);
      /* The header spans the block so that it reads as a title bar rather than a first line. */
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 5px 14px;
      border-bottom: 1px solid var(--border);
      background: var(--panel);
      cursor: pointer;
      list-style: none;
    }

    .requirement .resolution > summary::-webkit-details-marker,
    .requirement .rationale > summary::-webkit-details-marker { display: none; }

    .requirement .resolution > summary::before,
    .requirement .rationale > summary::before {
      content: "";
      width: 0;
      height: 0;
      border-left: 5px solid currentColor;
      border-top: 4px solid transparent;
      border-bottom: 4px solid transparent;
      transition: transform 0.15s;
    }

    .requirement .resolution[open] > summary::before,
    .requirement .rationale[open] > summary::before { transform: rotate(90deg); }

    /* A collapsed section leaves no content behind, so the padding belongs to the content itself. */
    .requirement .resolution > .content,
    .requirement .rationale > .content { padding: 10px 14px; }

    /* Markdown headings within the content must stay subordinate to the section title. */
    .requirement .content > :where(h4, h5, h6):first-of-type { margin-top: 0; }

    .requirement h4, .requirement h5, .requirement h6 {
      font-size: 13px;
      margin: 12px 0 4px;
    }

    .requirement p { margin: 6px 0; }

    .requirement ul, .requirement ol { margin: 6px 0; padding-left: 22px; }

    .requirement li { margin: 3px 0; }

    .requirement table { border-collapse: collapse; margin: 8px 0; }

    .requirement th, .requirement td { border: 1px solid var(--border); padding: 4px 10px; }

    .requirement code {
      font-family: ui-monospace, monospace;
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 3px;
      padding: 1px 4px;
    }

    .requirement a { color: var(--accent); }

    .error-message {
      border: 1px solid var(--error);
      border-radius: 6px;
      padding: 10px 14px;
      color: var(--error);
    }

    /* The webview draws no chrome of its own, so the destination of a link is displayed the way a
       browser would display it. */
    #link-status {
      position: fixed;
      bottom: 0;
      left: 0;
      max-width: 90vw;
      padding: 3px 8px;
      border: 1px solid var(--border);
      border-left: none;
      border-bottom: none;
      border-top-right-radius: 4px;
      background: var(--panel);
      color: var(--muted);
      font-size: 12px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      pointer-events: none;
    }

    /* A run often ends out of sight, so the toast is pinned to the window rather than the page, clear
       of the buttons held at the bottom of the window and above everything that stays in view. The
       offset is the buttons' 62px bar plus a 14px gap. The way back to a result is reached from
       anywhere in the form, so it is displayed the same way. */
    #toast:not([hidden]), #back:not([hidden]) {
      position: fixed;
      bottom: 76px;
      left: 0;
      right: 0;
      width: fit-content;
      margin-inline: auto;
      z-index: 3;
      display: flex;
      align-items: center;
      border: 1px solid var(--border);
      border-radius: 999px;
      background: var(--bg);
      box-shadow: 0 8px 24px rgb(0 0 0 / 0.18);
    }

    /* The outcome text in the toast is itself the link to the output, so it needs no separate button. */
    #toast-go, #back-go {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 6px 4px 6px 8px;
      background: transparent;
      color: var(--fg);
      font-weight: 500;
    }

    #back-go { padding-left: 16px; }

    #toast-go::before {
      content: var(--toast-icon);
      width: 20px;
      height: 20px;
      border-radius: 50%;
      background: var(--toast-color);
      color: #fff;
      font-size: 12px;
      font-weight: 700;
      line-height: 20px;
      text-align: center;
    }

    #toast-go::after, #back-go::after { content: "\\2193"; color: var(--muted); }
    #toast.reached #toast-go::after { content: none; }

    #toast.error { --toast-color: var(--error); --toast-icon: "\\2715"; }
    #toast.warning { --toast-color: var(--warning); --toast-icon: "!"; }
    #toast.success { --toast-color: var(--success); --toast-icon: "\\2713"; }

    /* The font draws the cross low in its line, so the padding raises it level with the text. */
    #toast-close, #back-close { padding: 3px 10px 6px 6px; background: transparent; color: var(--muted); font-size: 16px; line-height: 1; }
    """,
)


# ----------------------------------------------------------------------
_SCRIPT = textwrap.dedent(
    """\
    const config = JSON.parse(document.getElementById("config").textContent);

    const form = document.getElementById("form");
    const executeButton = document.getElementById("execute");
    const resetButton = document.getElementById("reset");
    const status = document.getElementById("status");
    const outputSection = document.getElementById("output-section");
    const output = document.getElementById("output");
    const outputTail = output.appendChild(document.createElement("span"));
    // The unfinished last line is kept as received, since rendering it drops the codes that color it.
    let outputTailText = "";
    const resultsSection = document.getElementById("results-section");
    const results = document.getElementById("results");
    const resultsFilters = document.querySelector(".results-filters");
    const resultsOrder = document.getElementById("results-order");
    const exportButton = document.getElementById("export");
    const exportConfigButton = document.getElementById("export-config");
    let exportFile = null;
    // Results arrive in the order they ran, which is recorded so that it can be restored after
    // sorting by result value.
    let runOrder = [];
    const linkStatus = document.getElementById("link-status");

    // A result names its module and requirement, which is how it finds the requirement's options.
    const requirementFields = new Map();

    // The result whose options were last reached, until it is returned to, dismissed, or discarded.
    let backResult = null;
    const backPill = document.getElementById("back");

    // Null until the results arrive; a run that ends without them is reported as having errors.
    let runResult = null;

    const outcomeText = { error: "Done with errors", warning: "Done with warnings", success: "Done" };

    const toastMilliseconds = 5000;
    let toastTimer;
    const toast = document.getElementById("toast");
    const toastGo = document.getElementById("toast-go");
    const toastText = document.getElementById("toast-text");

    // Every control is registered with a reader so that collecting the arguments does not depend on
    // the type of control that was created for a field.
    const readers = new Map();

    // A module disables the sections it holds, which do not exist until the caller has appended
    // them, so the wiring is collected while the tree is built and run once it is complete.
    const pendingDisabling = [];

    // A run ending re-enables every control, so the state is refreshed again rather than rewired,
    // which would add another set of listeners each time.
    const refreshDisabling = [];

    function CreateControl(field) {
      if (field.type === "boolean") {
        const input = document.createElement("input");
        input.type = "checkbox";
        input.checked = Boolean(field.value);
        readers.set(field.name, () => input.checked);
        return input;
      }

      if (field.type === "choice" || field.type === "optional_boolean") {
        const select = document.createElement("select");

        for (const choice of field.choices) {
          const option = document.createElement("option");
          option.value = choice;
          option.textContent = choice;
          option.selected = choice === field.value;
          select.appendChild(option);
        }

        readers.set(field.name, () => select.value);
        return select;
      }

      const input = document.createElement("input");

      if (field.type === "list") {
        input.type = "text";
        // The value is split on commas by the server, so what separates the items is displayed
        // rather than left to be inferred from the value the field started with.
        input.placeholder = "Comma-delimited values";
      } else if (field.type === "integer" || field.type === "number") {
        input.type = "number";
        if (field.type === "integer") input.step = "1";
        if (field.minimum !== null) input.min = field.minimum;
        if (field.maximum !== null) input.max = field.maximum;
      } else {
        input.type = "text";
      }

      input.value = field.value === null || field.value === undefined ? "" : field.value;
      input.required = field.required;
      readers.set(field.name, () => input.value);

      return input;
    }

    function CreateRow(field) {
      const row = document.createElement("div");
      row.className = `field ${field.type}`;

      const label = document.createElement("label");
      label.htmlFor = field.name;
      label.textContent = field.label;

      if (field.required) {
        const marker = document.createElement("span");
        marker.className = "required";
        marker.textContent = "*";
        marker.title = "Required";
        label.appendChild(marker);
      }

      if (field.help) {
        const help = document.createElement("span");
        help.className = "help";
        help.textContent = field.help;
        label.appendChild(help);
      }

      const control = CreateControl(field);
      control.id = field.name;
      control.name = field.name;

      row.appendChild(label);
      row.appendChild(field.type === "file_path" ? CreateFilePicker(control) : control);

      return row;
    }

    // Only the window can open a native dialog that reveals the chosen file's path, so the button is
    // hidden in a browser. The window injects its API after the page loads and announces it.
    function CreateFilePicker(input) {
      const button = document.createElement("button");
      button.type = "button";
      // An icon leaves more of the narrow field for the path; the label names it for tooltips and screen readers.
      button.title = "Browse...";
      button.setAttribute("aria-label", "Browse...");
      button.innerHTML = Icon('<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>');
      button.hidden = !window.pywebview?.api;
      window.addEventListener("pywebviewready", () => { button.hidden = false; }, { once: true });

      button.addEventListener("click", async () => {
        const path = await window.pywebview.api.SelectFile();
        if (path) input.value = path;
      });

      const wrapper = document.createElement("div");
      wrapper.className = "file-path";
      wrapper.append(input, button);

      return wrapper;
    }

    // Whether a module or requirement runs is worth changing while it is collapsed, so its toggle is
    // a switch in the summary. The switch is on while the container runs, whichever way the field
    // behind it is phrased.
    function CreateSwitch(container, field) {
      const input = document.createElement("input");
      input.type = "checkbox";
      input.className = "switch";
      input.id = field.name;
      input.name = field.name;
      input.title = `Run ${container.name}`;
      input.setAttribute("role", "switch");
      input.setAttribute("aria-label", input.title);
      input.checked = container.toggle_includes === Boolean(field.value);

      readers.set(field.name, () => container.toggle_includes === input.checked);

      return input;
    }

    // What a module or requirement expects has no effect while it does not run, so its remaining
    // controls are disabled rather than left to be set to no purpose. The toggle itself stays
    // enabled, since it is what reverses the state.
    function AddDisabling(details, toggle) {
      const Refresh = () => {
        // A skipped module runs none of its requirements, so a container inside a disabled one
        // stays disabled whatever its own toggle says.
        const inherited = details.dataset.inherited === "disabled";
        const disabled = inherited || !toggle.checked;

        for (const element of details.querySelectorAll("input, select")) {
          // A control governed by a nested container is disabled by that container's own refresh,
          // which runs after this one and accounts for what it inherits from here.
          if (element.closest("details") !== details) continue;

          // The toggle is what reverses the state it decides, so it stays enabled while it is the
          // thing doing the disabling. Once the container is disabled from above, reversing it
          // would achieve nothing, so the toggle is disabled with the rest.
          element.disabled = element === toggle ? inherited : disabled;
        }

        // Requirement sections read this rather than the module's toggle, so that a section is
        // disabled by its module without having to know which control governs it. A query has no
        // toggle of its own, so the sections it holds are reached through it.
        for (const nested of details.querySelectorAll(":scope > details, :scope > .query-fields > details")) {
          nested.dataset.inherited = disabled ? "disabled" : "";
          nested.dispatchEvent(new Event("refresh-disabling"));
        }

        details.classList.toggle("disabled", disabled);
      };

      toggle.addEventListener("change", Refresh);

      // A module refreshes its sections by dispatching this, which is what a section listens for.
      details.addEventListener("refresh-disabling", Refresh);

      Refresh();
      return Refresh;
    }

    // A module and a requirement are displayed the same way; they differ in how prominent they are
    // and in whether the fields they hold are worth showing before they are asked for.
    function CreateContainer(container, className, open) {
      const details = document.createElement("details");
      details.className = className;
      details.open = open;

      const summary = document.createElement("summary");

      const name = document.createElement("span");
      name.className = "name";
      name.textContent = container.name;
      summary.appendChild(name);

      // The description belongs to the summary rather than to the body so that what a module or
      // requirement does is apparent without expanding it.
      if (container.description) {
        const description = document.createElement("span");
        description.className = "description";
        description.textContent = container.description;
        summary.appendChild(description);
      }

      details.appendChild(summary);

      for (const field of container.fields) {
        if (field.name !== container.toggle) {
          details.appendChild(CreateRow(field));
          continue;
        }

        const toggle = summary.appendChild(CreateSwitch(container, field));

        // Deferred so that a module disables the sections it holds, which are appended by the
        // caller after this returns.
        pendingDisabling.push(() => AddDisabling(details, toggle));
      }

      return details;
    }

    // A label is only as informative as the part of it that is displayed, so the column is widened
    // to hold the longest one instead of truncating them all at a width chosen in advance. The
    // labels of collapsed requirements are measured too, so that expanding one does not shift the
    // column. The share of the form the column may claim is bounded so that the controls remain
    // usable when a label is unreasonably long.
    function RefreshLabelWidth() {
      const available = form.clientWidth;
      if (available === 0) return;

      // A collapsed section does not lay its contents out, so every section is opened for the
      // duration of the measurement and restored afterwards.
      const collapsed = [...form.querySelectorAll("details:not([open])")];
      for (const details of collapsed) details.open = true;

      let widest = 0;

      for (const label of form.querySelectorAll(".field > label")) {
        // 'max-content' reports the width the text wants; the property is set on the element so
        // that the value reflects the styles the label is actually displayed with.
        label.style.width = "max-content";
        widest = Math.max(widest, label.getBoundingClientRect().width);
        label.style.width = "";
      }

      for (const details of collapsed) details.open = false;

      // Rounded up because a fractional measurement can round down to less than the text occupies.
      form.style.setProperty(
        "--label-width",
        `${Math.min(Math.ceil(widest) + 1, Math.round(available * 0.6))}px`,
      );
    }

    function BuildForm() {
      form.textContent = "";
      readers.clear();
      requirementFields.clear();
      pendingDisabling.length = 0;
      refreshDisabling.length = 0;

      // Common values apply to every module, so they are displayed ahead of the modules.
      if (config.common && config.common.fields.length) {
        form.appendChild(CreateContainer(config.common, "module-fields", true));
      }

      for (const group of config.groups) {
        // A module is displayed expanded; the requirements it holds are collapsed until one is the
        // one the user is interested in.
        const details = CreateContainer(group, "module-fields", true);

        let query = null;
        let parent = details;

        for (const section of group.sections) {
          // The requirements of a query are contiguous, so they are enclosed by a single container
          // that is collapsed until the query is the one the user is interested in.
          if (section.query && section.query !== query) {
            query = section.query;
            parent = CreateContainer({ name: query, fields: [] }, "query-fields", false);
            details.appendChild(parent);
          }

          const fields = parent.appendChild(CreateContainer(section, "requirement-fields", false));
          requirementFields.set(RequirementKey(group.name, section.name), fields);
        }

        form.appendChild(details);
      }

      // A module is wired before the sections it holds, so that disabling a module is what the
      // sections then inherit.
      for (const Wire of pendingDisabling) refreshDisabling.push(Wire());

      RefreshLabelWidth();
    }

    // There is nothing to reset until a run has produced something to discard.
    function RefreshResetButton() {
      resetButton.disabled = outputSection.hidden && resultsSection.hidden;
    }

    // The form retains what the user entered; only what a run produced is discarded.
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

    function CollectArguments() {
      const args = {};
      for (const [name, Read] of readers) args[name] = Read();
      return args;
    }

    function PostArguments(path) {
      return fetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Auditor-Token": config.token },
        body: JSON.stringify({ arguments: CollectArguments() }),
      });
    }

    async function ReadError(response) {
      const body = await response.json().catch(() => ({}));
      return body.detail || `The request failed (${response.status}).`;
    }

    // A run without a module produces no results, which would read as a clean audit rather than
    // as nothing having been audited.
    function RefreshExecuteButton() {
      const noModule = !config.groups.some(
        (group) => !group.toggle || document.getElementById(group.toggle).checked
      );

      executeButton.disabled = noModule;
      status.classList.toggle("error", noModule);
      status.textContent = noModule ? "Include at least one module to execute." : "";
    }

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

      for (const element of form.elements) element.disabled = running;

      // Enabling every control is what a run ending would otherwise do, which would revive the
      // controls of a module or requirement that does not run, so the disabling is applied again.
      if (!running) for (const Refresh of refreshDisabling) Refresh();

      if (running) resetButton.disabled = true;
      else RefreshResetButton();
    }

    function ShowError(message) {
      resultsSection.hidden = false;
      results.textContent = "";

      const div = document.createElement("div");
      div.className = "error-message";
      div.textContent = message;
      results.appendChild(div);
    }

    // The output carries the console's ANSI color codes, so the page colors whatever the console
    // colors. Codes for anything other than these colors (e.g. inverse video) are dropped.
    const ansiClasses = { 31: "error", 32: "success", 33: "warning" };

    function RenderLine(line) {
      const parts = line.split(/\\x1b\\[([0-9;]*)m/);

      const nodes = [];
      let className = null;

      for (const [index, part] of parts.entries()) {
        if (index % 2) className = ansiClasses[part.split(";")[0]] ?? null;
        else if (part)
          nodes.push(
            className ? Object.assign(document.createElement("span"), { className, textContent: part }) : part,
          );
      }

      return nodes;
    }

    // Output arrives in chunks that may end mid-line, so only the unfinished
    // last line is redrawn; redrawing the whole log would slow a long run with every chunk.
    function AppendOutput(content) {
      const lines = (outputTailText + content).split("\\n");
      outputTailText = lines.pop();

      outputTail.before(...lines.flatMap((line) => [...RenderLine(line), "\\n"]));
      // A chunk may also end mid-code, which would show until the next chunk completes it.
      outputTail.replaceChildren(...RenderLine(outputTailText.replace(/\\x1b(\\[[0-9;]*)?$/, "")));
    }

    function Icon(shapes) {
      return `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${shapes}</svg>`;
    }

    function RequirementKey(module, requirement) {
      return JSON.stringify([module, requirement]);
    }

    // A result is often what prompts a change to its requirement's options, which are otherwise
    // several screens away, collapsed within their module and query.
    function AddEditButton(requirement) {
      const summary = requirement.querySelector(":scope > summary");
      const fields = requirementFields.get(
        RequirementKey(summary.querySelector(".module").textContent, summary.querySelector(".name").textContent),
      );
      if (!fields) return;

      const button = document.createElement("button");
      button.type = "button";
      button.className = "edit";
      button.title = "View and edit this requirement's options";
      button.setAttribute("aria-label", button.title);
      button.innerHTML = Icon('<path d="M3 7h9M18 7h3M3 17h3M12 17h9"/><circle cx="15" cy="7" r="3"/><circle cx="9" cy="17" r="3"/>');
      button.addEventListener("click", () => GoToFields(fields, requirement));

      summary.appendChild(button);
    }

    function GoToFields(fields, requirement) {
      for (let details = fields; details; details = details.parentElement.closest("details")) details.open = true;

      // Both occupy the same place in the window.
      HideToast();
      SetBackResult(requirement);
      GoTo(fields);
    }

    function SetBackResult(requirement) {
      backResult = requirement;
      RefreshBackPill();
    }

    // The way back is only of use while the result is below the window.
    function RefreshBackPill() {
      backPill.hidden = !backResult || backResult.getBoundingClientRect().top < innerHeight;
    }

    function GoTo(details) {
      details.scrollIntoView({ behavior: ScrollBehavior(), block: "start" });
      details.querySelector(":scope > summary").focus({ preventScroll: true });

      // The flash draws the eye. The tint holds before it fades, as it would otherwise be gone by the
      // end of a long scroll.
      const background = "color-mix(in srgb, var(--accent) 20%, transparent)";
      details.animate([{ background }, { background, offset: 0.6, easing: "ease-out" }, {}], 3000);
    }

    function ResultValueRank(requirement) {
      return config.result_values.findIndex((value) => requirement.classList.contains(value));
    }

    function ShowResults(message) {
      resultsSection.hidden = false;
      results.innerHTML = message.html;
      // The filters sit above the requirements they show and sort, apart from the export, which they do
      // not affect. Replacing the results detaches them, so they are reinserted after every run.
      results.querySelector("table.summary").after(resultsFilters);
      runOrder = [...results.querySelectorAll(":scope > .requirement")];
      for (const requirement of runOrder) AddEditButton(requirement);

      exportFile = { content: message.content, filename: message.filename };
      exportButton.hidden = false;

      OrderResults();
    }

    // pywebview cannot download files.
    async function SaveFile(filename, content, type) {
      if (window.pywebview?.api) {
        await window.pywebview.api.SaveFile(filename, content);
        return;
      }

      const link = document.createElement("a");
      link.href = URL.createObjectURL(new Blob([content], { type }));
      link.download = filename;
      link.click();
      // Revoking synchronously can cancel the download in some browsers.
      setTimeout(() => URL.revokeObjectURL(link.href));
    }

    // An alert keeps the results visible so the export can be retried.
    function ExportResults() {
      SaveFile(exportFile.filename, exportFile.content, "application/json").catch((error) =>
        alert(`The results could not be exported.\\n\\n${error.message}`)
      );
    }

    // The server converts the values as a run would, so the file holds what executing would audit.
    async function ExportConfig() {
      try {
        const response = await PostArguments("/api/config");
        if (!response.ok) throw new Error(await ReadError(response));

        const { filename, content } = await response.json();
        await SaveFile(filename, content, "application/yaml");
      } catch (error) {
        alert(`The settings could not be exported.\\n\\n${error.message}`);
      }
    }

    // The sort is stable, so requirements of the same result value remain in the order they ran.
    function OrderResults() {
      let ordered = runOrder;

      if (resultsOrder.value === "result_value")
        ordered = [...runOrder].sort((a, b) => ResultValueRank(a) - ResultValueRank(b));

      results.append(...ordered);
    }

    function IsSelectingOutput() {
      const selection = getSelection();
      return !selection.isCollapsed && output.contains(selection.anchorNode);
    }

    function ScrollBehavior() {
      return matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
    }

    // The form can be several screens long, so a run would otherwise begin out of sight.
    function ScrollToOutput() {
      outputSection.scrollIntoView({ behavior: ScrollBehavior(), block: "start" });
    }

    function HideToast() {
      toast.hidden = true;
    }

    // The arrow shows while the end of the output is below the window.
    function RefreshToast() {
      toast.classList.toggle("reached", output.getBoundingClientRect().bottom <= innerHeight);
    }

    function Stream() {
      const source = new EventSource(`/api/stream?token=${encodeURIComponent(config.token)}`);

      source.onmessage = (event) => {
        const message = JSON.parse(event.data);

        if (message.type === "output") {
          const atBottom = output.scrollHeight - output.scrollTop - output.clientHeight < 40;
          AppendOutput(message.content);
          // Scrolling would move selected text away before it is copied, or extend a selection in
          // progress by moving the text beneath the pointer.
          if (atBottom && !IsSelectingOutput()) output.scrollTop = output.scrollHeight;
        } else if (message.type === "results") {
          ShowResults(message);
          // The result reports errors as negative and warnings as positive, as the exit code does on
          // the command line.
          runResult = message.result;
        } else if (message.type === "error") {
          ShowError(message.message);
        } else if (message.type === "done") {
          source.close();
          SetRunning(false);
        }
      };

      source.onerror = () => {
        source.close();
        SetRunning(false);
      };
    }

    async function Execute() {
      if (executeButton.disabled) return;

      Reset();
      outputSection.hidden = false;
      ScrollToOutput();

      SetRunning(true);

      try {
        const response = await PostArguments("/api/execute");

        if (!response.ok) {
          ShowError(await ReadError(response));
          SetRunning(false);
          return;
        }
      } catch (ex) {
        ShowError(String(ex));
        SetRunning(false);
        return;
      }

      Stream();
    }

    function FindLink(target) {
      return target instanceof Element ? target.closest("a[href]") : null;
    }

    // The window has no address bar, so a link's destination is displayed on hover.
    document.addEventListener("mouseover", (event) => {
      const link = FindLink(event.target);
      if (!link) return;

      linkStatus.textContent = link.href;
      linkStatus.hidden = false;
    });

    // Following a link moves focus to the browser, so 'mouseout' may never fire.
    function HideLinkStatus(event) {
      if (FindLink(event.target)) linkStatus.hidden = true;
    }

    document.addEventListener("mouseout", HideLinkStatus);
    document.addEventListener("click", HideLinkStatus);

    executeButton.addEventListener("click", Execute);
    resetButton.addEventListener("click", Reset);
    resultsOrder.addEventListener("change", OrderResults);
    exportButton.addEventListener("click", ExportResults);
    exportConfigButton.addEventListener("click", ExportConfig);
    form.addEventListener("change", RefreshExecuteButton);

    // The page does not move when a run ends, so the toast offers a way to its output.
    toastGo.addEventListener("click", () => {
      HideToast();
      ScrollToOutput();
    });
    document.getElementById("toast-close").addEventListener("click", HideToast);

    document.getElementById("back-go").addEventListener("click", () => {
      const requirement = backResult;
      SetBackResult(null);
      GoTo(requirement);
    });
    document.getElementById("back-close").addEventListener("click", () => SetBackResult(null));

    for (const Refresh of [RefreshToast, RefreshBackPill]) {
      window.addEventListener("scroll", Refresh, { passive: true });
      window.addEventListener("resize", Refresh);
    }

    // The share of the form the column may claim depends on how wide the form is.
    window.addEventListener("resize", RefreshLabelWidth);

    BuildForm();
    RefreshResetButton();
    RefreshExecuteButton();

    // The form must exist before its values can be submitted.
    if (config.execute) Execute();
    """,
)
