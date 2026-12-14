from __future__ import annotations
import os
import sys

from codemanip import code_replacements
from codemanip.code_replacements import RegexReplacementList

_THIS_DIR = os.path.dirname(__file__)
sys.path.append(_THIS_DIR + "/../..")


def test_code_replacements():
    replace_what = r"\bcv::Size\(\)"
    by_what = "(0, 0)"
    string_replacement = code_replacements.RegexReplacement(replace_what, by_what)
    s = "cv::Sizeounette cv::Size s = cv::Size()"
    r = string_replacement.apply(s)
    assert r == "cv::Sizeounette cv::Size s = (0, 0)"

    replacements_str = r"""
    \bcv::Size\(\) -> (0, 0)
    """
    replacements_list = RegexReplacementList.from_string(replacements_str)
    s = "cv::Sizeounette cv::Size s = cv::Size()"
    r = replacements_list.first_replacement().apply(s)
    assert r == "cv::Sizeounette cv::Size s = (0, 0)"

    replacements_str = r"""
    \bcv::Size\b -> Size
    """
    replacements_list = RegexReplacementList.from_string(replacements_str)
    s = "cv::Sizeounette cv::Size s = cv::Size()"
    r = replacements_list.first_replacement().apply(s)
    assert r == "cv::Sizeounette Size s = Size()"


def test_repeated_replacements_follow_rule_edits() -> None:
    import re
    from unittest.mock import patch

    rules = RegexReplacementList()
    rules.add_replacement("a", "b")
    first = rules.first_replacement()
    with patch.object(first, "apply", wraps=first.apply) as apply:
        assert rules.apply("a") == "b"
        apply.reset_mock()
        assert rules.apply("a") == "b"
        apply.assert_not_called()

    first.by_what = "c"
    assert rules.apply("a") == "c"
    first.replace_what_re = re.compile("z")
    assert rules.apply("a") == "a"
    rules.replacements[0] = code_replacements.RegexReplacement("a", "x")
    assert rules.apply("a") == "x"
    rules.add_first_replacement("a", "y")
    assert rules.apply("a") == "y"
    rules.replacements.reverse()
    assert rules.apply("a") == "x"
    rules.replacements.clear()
    assert rules.apply("a") == "a"


def test_custom_replacement_can_depend_on_external_state() -> None:
    class CustomReplacement(code_replacements.RegexReplacement):
        def apply(self, s: str) -> str:
            return value

    value = "first"
    rules = RegexReplacementList()
    rules.add_last_regex_replacement(CustomReplacement("a", "b"))
    assert rules.apply("a") == "first"
    value = "second"
    assert rules.apply("a") == "second"
