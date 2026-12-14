from __future__ import annotations
import os
import sys

from codemanip import code_utils

import srcmlcpp
from srcmlcpp import srcmlcpp_main
from srcmlcpp.cpp_types import CppElement, CppElementComments, CppElementAndComment
from srcmlcpp.internal import srcml_comments, srcml_utils
from srcmlcpp.srcmlcpp_options import SrcmlcppOptions

_THIS_DIR = os.path.dirname(__file__)
sys.path.append(_THIS_DIR + "/../..")


def as_dict_cpp_element(cpp_element: CppElement) -> dict[str, str]:
    as_dict = {
        "tag": cpp_element.tag(),
        "name": code_utils.str_or_none_token(cpp_element.extract_name_from_xml()),
        "text": code_utils.str_or_none_token(cpp_element.text()),
        "start": str(cpp_element.start()),
        "end": str(cpp_element.end()),
    }
    return as_dict


def as_dict_cpp_element_comments(cpp_element_comments: CppElementComments) -> dict[str, str]:
    r = {
        "comment_top": cpp_element_comments.comment_on_previous_lines,
        "comment_eol": cpp_element_comments.comment_end_of_line,
    }
    return r


def as_dict_cpp_element_and_comment(cpp_element_and_comment: CppElementAndComment):  # type: ignore
    as_dict = code_utils.merge_dicts(
        as_dict_cpp_element(cpp_element_and_comment),
        as_dict_cpp_element_comments(cpp_element_and_comment.cpp_element_comments),
    )
    return as_dict


def test_mark_empty_lines():
    code = srcml_comments._EXAMPLE_COMMENTS_TO_GROUPS
    code2 = srcml_comments.mark_empty_lines(code)
    lines2 = code2.split("\n")
    lines2_empty = list(filter(lambda line: line == srcml_comments.EMPTY_LINE_COMMENT, lines2))
    assert len(lines2_empty) > 4


def test_group_consecutive_comment():
    options = SrcmlcppOptions()
    code = srcml_comments.mark_empty_lines(srcml_comments._EXAMPLE_COMMENTS_TO_GROUPS)
    srcml_code = srcmlcpp.code_to_srcml_wrapper(options, code)  # srcmlcpp.internal.code_to_srcml.code_to_srcml(code)
    srcml_grouped = srcml_comments._group_consecutive_comments(srcml_code)
    grouped_str = srcml_utils.srcml_to_str_readable(srcml_grouped.srcml_xml)
    # logging.warning("\n" + grouped_str)
    code_utils.assert_are_codes_equal(grouped_str, srcml_comments._EXPECTED_COMMENTS_GROUPED)


def test_iterate_children_simple():
    code = """

    void Boo1();
    void Boo2(); // get y
    void Boo3();

    """
    options = SrcmlcppOptions()
    code = srcml_comments.mark_empty_lines(code)
    srcml_code = srcmlcpp.code_to_srcml_wrapper(options, code)  # srcmlcpp.internal.code_to_srcml.code_to_srcml(code)
    children_and_comments = srcml_comments.get_children_with_comments(srcml_code)
    msgs = [str(as_dict_cpp_element_and_comment(child)) for child in children_and_comments]
    msg = "\n".join(msgs)
    # logging.warning("\n" + msg)
    expected = """
        {'tag': 'comment', 'name': '__NONE__', 'text': ' _SRCML_EMPTY_LINE_', 'start': '1:1', 'end': '1:21', 'comment_top': '', 'comment_eol': ''}
        {'tag': 'comment', 'name': '__NONE__', 'text': ' _SRCML_EMPTY_LINE_', 'start': '2:1', 'end': '2:21', 'comment_top': '', 'comment_eol': ''}
        {'tag': 'function_decl', 'name': 'Boo1', 'text': '__NONE__', 'start': '3:5', 'end': '3:16', 'comment_top': '', 'comment_eol': ''}
        {'tag': 'function_decl', 'name': 'Boo2', 'text': '__NONE__', 'start': '4:5', 'end': '4:16', 'comment_top': '', 'comment_eol': ' get y'}
        {'tag': 'function_decl', 'name': 'Boo3', 'text': '__NONE__', 'start': '5:5', 'end': '5:16', 'comment_top': '', 'comment_eol': ''}
        {'tag': 'comment', 'name': '__NONE__', 'text': ' _SRCML_EMPTY_LINE_', 'start': '6:1', 'end': '6:21', 'comment_top': '', 'comment_eol': ''}
        {'tag': 'comment', 'name': '__NONE__', 'text': ' _SRCML_EMPTY_LINE_', 'start': '7:1', 'end': '7:21', 'comment_top': '', 'comment_eol': ''}
    """

    code_utils.assert_are_codes_equal(msg, expected)


def test_iterate_children_with_comments():
    options = SrcmlcppOptions()
    xml_wrapper = srcmlcpp_main.code_to_srcml_wrapper(options, srcml_comments._EXAMPLE_COMMENTS_TO_GROUPS)
    children_and_comments = srcml_comments.get_children_with_comments(xml_wrapper)
    msgs = [str(as_dict_cpp_element_and_comment(child)) for child in children_and_comments]
    msg = "\n".join(msgs)
    # logging.warning("\n" + msg)
    code_utils.assert_are_codes_equal(msg, srcml_comments._EXPECTED_CHILDREN_WITH_COMMENTS)


def test_group_comment():
    code = """
    // A comment about
    // several functions
    MY_API void Foo();
    MY_API void Foo2();
    MY_API void Foo3();
    """[1:]
    options = SrcmlcppOptions()
    xml_wrapper = srcmlcpp_main.code_to_srcml_wrapper(options, code)
    children_and_comments = srcml_comments.get_children_with_comments(xml_wrapper)
    assert children_and_comments[0].tag() == "comment"
    assert children_and_comments[1].tag() == "function_decl"
    assert children_and_comments[2].tag() == "function_decl"
    assert children_and_comments[3].tag() == "function_decl"


def test_comment_above_is_doc_when_next_has_eol_comment():
    code = """
    // Doc of Foo
    MY_API void Foo();
    MY_API void Foo2(); // Doc of Foo2
    """[1:]
    options = SrcmlcppOptions()

    # By default, the comment is about the group (Foo and Foo2): it stays standalone
    xml_wrapper = srcmlcpp_main.code_to_srcml_wrapper(options, code)
    children_and_comments = srcml_comments.get_children_with_comments(xml_wrapper)
    assert children_and_comments[0].tag() == "comment"

    # With the option, it documents Foo, since Foo2 documents itself with an end-of-line comment
    options.comment_above_is_doc_when_next_has_eol_comment = True
    xml_wrapper = srcmlcpp_main.code_to_srcml_wrapper(options, code)
    children_and_comments = srcml_comments.get_children_with_comments(xml_wrapper)
    assert children_and_comments[0].tag() == "function_decl"
    assert children_and_comments[0].cpp_element_comments.comment_on_previous_lines == " Doc of Foo"
    assert children_and_comments[1].tag() == "function_decl"
    assert children_and_comments[1].cpp_element_comments.comment_end_of_line == " Doc of Foo2"


def test_multiline_c_style_comment():
    code = code_utils.unindent_code(
        """
    /**
    Multiline comment about Foo1

    With empty lines inside.
    **/
    class Foo1
    {
    };
    """,
        flag_strip_empty_lines=True,
    )
    options = SrcmlcppOptions()
    xml_wrapper = srcmlcpp_main.code_to_srcml_wrapper(options, code)
    children_and_comments = srcml_comments.get_children_with_comments(xml_wrapper)
    assert len(children_and_comments) == 1
    assert (
        children_and_comments[0].cpp_element_comments.comment_on_previous_lines
        == "*\nMultiline comment about Foo1\n\nWith empty lines inside.\n*"
    )
    assert children_and_comments[0].cpp_element_comments.is_c_style_comment


def test_simple_comment():
    code = """
    // A simple comment
    void foo();
    """
    options = SrcmlcppOptions()
    xml_wrapper = srcmlcpp_main.code_to_srcml_wrapper(options, code)
    children_and_comments = srcml_comments.get_children_with_comments(xml_wrapper)
    assert len(children_and_comments) == 3  # Empty line, function_decl + comment, empty line
    assert children_and_comments[1].cpp_element_comments.comment_on_previous_lines == " A simple comment"
    assert not children_and_comments[1].cpp_element_comments.is_c_style_comment


def test_grouping_isolates_comment_edits_and_reuses_declarations() -> None:
    code = "// First\n// Second\nvoid Run();"
    source = srcmlcpp.code_to_srcml_wrapper(SrcmlcppOptions(), code)
    before = srcml_utils.srcml_to_str(source.srcml_xml)
    grouped = srcml_comments._group_consecutive_comments(source)
    assert len(grouped.srcml_xml) == 2
    assert grouped.srcml_xml[0] is not source.srcml_xml[0]
    assert grouped.srcml_xml[1] is source.srcml_xml[2]
    srcml_comments.get_children_with_comments(source)
    assert srcml_utils.srcml_to_str(source.srcml_xml) == before
