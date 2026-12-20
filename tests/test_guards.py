from deopt.guards import (
    check_exists,
    check_field_value,
    check_text_equals,
    check_url_matches,
    evaluate,
    evaluate_all,
    resolve,
)
from deopt.schema import Element, Guard, Snapshot


def snap() -> Snapshot:
    return Snapshot(
        url="http://127.0.0.1:9000/patients/1/allergies",
        title="Ana Silva",
        elements=[
            Element(ref="e1", role="link", name="Allergies"),
            Element(ref="e2", role="textbox", name="Substance", value="Penicillin"),
            Element(ref="e3", role="button", name="Save"),
            Element(ref=None, role="button", name="Save", visible=False),
            Element(ref=None, role="textbox", name="Hidden", value=None, visible=False),
            Element(ref="e4", role="combobox", name="Severity", value="Severe", options=["Mild", "Severe"]),
        ],
    )


def test_resolve_by_ref_and_by_locator() -> None:
    s = snap()
    assert resolve(s, "e2") is s.elements[1]
    assert resolve(s, 'textbox "Substance"') is s.elements[1]
    assert resolve(s, 'button "Save"') is s.elements[2]  # visible preferred over hidden duplicate


def test_resolve_misses_and_bad_targets() -> None:
    s = snap()
    assert resolve(s, "e99") is None
    assert resolve(s, 'link "Nope"') is None
    assert resolve(s, "not a locator") is None


def test_exists_true_false_and_hidden() -> None:
    s = snap()
    assert check_exists(s, 'button "Save"') is True
    assert check_exists(s, "e1") is True
    assert check_exists(s, 'link "Nope"') is False
    assert check_exists(s, 'textbox "Hidden"') is False


def test_text_equals_true_false_none() -> None:
    s = snap()
    assert check_text_equals(s, "e1", "  Allergies ") is True
    assert check_text_equals(s, "e1", "Vitals") is False
    assert check_text_equals(s, "e99", "Allergies") is None


def test_url_matches_true_false_and_invalid_regex() -> None:
    s = snap()
    assert check_url_matches(s, r"/patients/1/allergies$") is True
    assert check_url_matches(s, r"/patients/2") is False
    assert check_url_matches(s, "([unclosed") is None


def test_field_value_true_false_none() -> None:
    s = snap()
    assert check_field_value(s, 'textbox "Substance"', "Penicillin") is True
    assert check_field_value(s, "e2", "Latex") is False
    assert check_field_value(s, 'button "Save"', "x") is None  # no value attribute
    assert check_field_value(s, 'textbox "Nope"', "x") is None  # missing element


def test_evaluate_dispatch_and_observed_values() -> None:
    s = snap()
    guards = [
        Guard(kind="exists", target="e3", expected=""),
        Guard(kind="text_equals", target="e1", expected="Allergies"),
        Guard(kind="url_matches", target="", expected="allergies"),
        Guard(kind="field_value", target="e4", expected="Severe"),
    ]
    results = evaluate_all(guards, s, "post")
    assert [r.result for r in results] == [True, True, True, True]
    assert results[0].observed == "Save"
    assert results[2].observed == s.url
    assert results[3].observed == "Severe"
    assert all(r.phase == "post" for r in results)
    assert evaluate(Guard(kind="url_matches", target="", expected="["), s) is None


def test_evaluate_all_records_none_for_missing_element() -> None:
    results = evaluate_all([Guard(kind="text_equals", target='link "Ghost"', expected="x")], snap(), "pre")
    assert results[0].result is None
    assert results[0].observed is None


def test_guard_check_method_delegates() -> None:
    assert Guard(kind="exists", target="e1", expected="").check(snap()) is True
