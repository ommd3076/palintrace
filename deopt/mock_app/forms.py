"""Generic form renderer with the four drift injectors applied.

Drift behaviour (the heart of the benchmark):
- none: fields in order, then a submit button.
- label_change: a submit label of exactly "Save" becomes "Update record".
- tab_move: the first field moves into a hidden second panel reached via a tab.
- confirm_dialog: a "Save" submit button opens a confirm dialog before submitting.
"""
from __future__ import annotations

import html
from dataclasses import dataclass, field
from typing import Literal

from deopt.schema import Drift

FieldKind = Literal["text", "textarea", "select", "date", "time"]

_CONFIRM_SCRIPT = """
(function () {
  var form = document.getElementById(%(form_id)s);
  var trigger = document.getElementById(%(trigger_id)s);
  var dialog = document.getElementById(%(dialog_id)s);
  if (!form || !trigger || !dialog) { return; }
  trigger.addEventListener("click", function () { dialog.hidden = false; });
  dialog.querySelector("[data-action=cancel]").addEventListener("click", function () {
    dialog.hidden = true;
  });
  dialog.querySelector("[data-action=confirm]").addEventListener("click", function () {
    dialog.hidden = true;
    form.requestSubmit();
  });
})();
"""

_TAB_SCRIPT = """
(function () {
  var tabs = document.querySelectorAll("[data-tabgroup=%(group)s] [role=tab]");
  tabs.forEach(function (tab) {
    tab.addEventListener("click", function () {
      tabs.forEach(function (other) {
        var active = other === tab;
        other.setAttribute("aria-selected", active ? "true" : "false");
        var panel = document.getElementById(other.getAttribute("aria-controls"));
        if (panel) { panel.hidden = !active; }
      });
    });
  });
})();
"""


@dataclass(frozen=True)
class FieldSpec:
    label: str
    name: str
    kind: FieldKind
    options: list[str] = field(default_factory=list)
    value: str = ""
    required: bool = True


def _esc(value: str) -> str:
    return html.escape(value, quote=True)


def _field_html(spec: FieldSpec, element_id: str) -> str:
    label = f'<label for="{_esc(element_id)}">{_esc(spec.label)}</label>'
    name = _esc(spec.name)
    eid = _esc(element_id)
    required = " required" if spec.required else ""
    if spec.kind == "textarea":
        control = (
            f'<textarea id="{eid}" name="{name}"{required} rows="4">'
            f"{_esc(spec.value)}</textarea>"
        )
    elif spec.kind == "select":
        options = []
        for option in spec.options:
            selected = " selected" if option == spec.value else ""
            options.append(f'<option value="{_esc(option)}"{selected}>{_esc(option)}</option>')
        control = f'<select id="{eid}" name="{name}"{required}>{"".join(options)}</select>'
    else:
        input_type = "text" if spec.kind == "text" else spec.kind
        control = (
            f'<input id="{eid}" name="{name}" type="{input_type}" '
            f'value="{_esc(spec.value)}"{required}>'
        )
    return f'<div class="field">{label}{control}</div>'


def render_form(
    action_url: str,
    fields: list[FieldSpec],
    submit_label: str,
    drift: Drift,
    form_id: str,
    method: str = "post",
) -> str:
    """Render one form. `form_id` prefixes every element id and scopes the scripts."""
    fid = _esc(form_id)
    is_save = submit_label == "Save"
    label = submit_label
    if drift is Drift.LABEL_CHANGE and is_save:
        label = "Update record"

    def element_id(spec: FieldSpec) -> str:
        return f"{form_id}-{spec.name}"

    parts: list[str] = [
        f'<form id="{fid}" class="deopt-form" method="{_esc(method)}" action="{_esc(action_url)}">'
    ]

    if drift is Drift.TAB_MOVE and fields:
        moved, remaining = fields[0], fields[1:]
        group = f"{form_id}-tabs"
        main_id = f"{form_id}-panel-main"
        more_id = f"{form_id}-panel-more"
        parts.append(f'<div id="{_esc(main_id)}" role="tabpanel" class="panel">')
        for spec in remaining:
            parts.append(_field_html(spec, element_id(spec)))
        parts.append("</div>")
        parts.append(f'<div class="tabs" role="tablist" data-tabgroup="{_esc(group)}">')
        parts.append(
            f'<button type="button" role="tab" id="{_esc(form_id)}-tab-main" '
            f'aria-controls="{_esc(main_id)}" aria-selected="true">Main</button>'
        )
        parts.append(
            f'<button type="button" role="tab" id="{_esc(form_id)}-tab-more" '
            f'aria-controls="{_esc(more_id)}" aria-selected="false">More details</button>'
        )
        parts.append("</div>")
        parts.append(f'<div id="{_esc(more_id)}" role="tabpanel" class="panel" hidden>')
        parts.append(_field_html(moved, element_id(moved)))
        parts.append("</div>")
        parts.append(f'<script>{_TAB_SCRIPT % {"group": group}}</script>')
    else:
        for spec in fields:
            parts.append(_field_html(spec, element_id(spec)))

    if drift is Drift.CONFIRM_DIALOG and is_save:
        trigger_id = f"{form_id}-submit"
        dialog_id = f"{form_id}-confirm"
        parts.append(
            f'<button type="button" id="{_esc(trigger_id)}" class="primary">{_esc(label)}</button>'
        )
        parts.append(
            f'<div id="{_esc(dialog_id)}" role="dialog" aria-label="Confirm save" class="dialog" hidden>'
            "<p>Save this change to the chart?</p>"
            '<div class="actions">'
            '<button type="button" data-action="cancel">Cancel</button>'
            '<button type="button" data-action="confirm" class="primary">Confirm</button>'
            "</div></div>"
        )
        script = _CONFIRM_SCRIPT % {
            "form_id": f'"{form_id}"',
            "trigger_id": f'"{trigger_id}"',
            "dialog_id": f'"{dialog_id}"',
        }
        parts.append(f"<script>{script}</script>")
    else:
        parts.append(f'<button type="submit" class="primary">{_esc(label)}</button>')

    parts.append("</form>")
    return "".join(parts)
