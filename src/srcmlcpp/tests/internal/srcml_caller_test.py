from __future__ import annotations
import os
import sys

from codemanip import code_utils

from srcmlcpp.internal import code_to_srcml, srcml_utils

_THIS_DIR = os.path.dirname(__file__)
sys.path.append(_THIS_DIR + "/../..")


def assert_code_unmodified_by_srcml(code: str) -> None:
    """
    We transform the code to xml (srcML), and assert that it can safely be translated back to the same code
    """
    root = code_to_srcml.code_to_srcml(code)
    code2 = code_to_srcml.srcml_to_code(root)
    assert code2 == code


def test_srcml_xml():
    code = "int a = 1"
    element = code_to_srcml.code_to_srcml(code, False)
    xml_str = srcml_utils.srcml_to_str(element)
    expected_xml_str = """
        <?xml version="1.0" ?>
        <unit xmlns="http://www.srcML.org/srcML/src" revision="1.0.0" language="C++">
           <decl>
              <type>
                 <name>int</name>
              </type>

              <name>a</name>

              <init>
                 =
                 <expr>
                    <literal type="number">1</literal>
                 </expr>
              </init>
           </decl>
        </unit>
    """

    def remove_xmlns_lines(s: str) -> str:
        lines = s.split("\n")

        def not_is_xmlns(line: str) -> bool:
            return "unit xmlns" not in line

        lines = list(filter(not_is_xmlns, lines))
        r = "\n".join(lines)
        return r

    xml_str2 = remove_xmlns_lines(xml_str)
    expected_xml_str2 = remove_xmlns_lines(expected_xml_str)
    code_utils.assert_are_codes_equal(xml_str2, expected_xml_str2)


def test_srcml_does_not_modify_code():
    assert_code_unmodified_by_srcml("int a    =    1;   // With utf8 and special chars: 😜 Héloïse € ")
    assert_code_unmodified_by_srcml("void foo(int x, int y=5){};")
    assert_code_unmodified_by_srcml("""
    #include <nonexistingfile.h>
    #define TRUC
    // A super nice function
    template<typename T> constexpr T add(const T& a, T b) { return a + b;}

    /* A dummy comment */
                            ;;TRUC;;TRUC; TRUC TRUC   ;;;; // and some gratuitous elements
    // A lambda
    auto fnSub = [](int a, int b) { return b - a;};
    """)


def test_extract_source_without_serializing_xml() -> None:
    from unittest.mock import patch
    from xml.etree import ElementTree as ET

    unit = ET.fromstring("<unit><expr>a &lt; b &amp;&amp; <name>café</name></expr>;\n</unit>")
    with patch.object(ET, "tostring", side_effect=AssertionError("unexpected XML serialization")):
        assert code_to_srcml.srcml_to_code(unit) == "a < b && café;\n"
        assert code_to_srcml.srcml_to_code(unit[0]) == "a < b && café;\n"
        assert code_to_srcml.srcml_to_code(ET.Element("block")) == ""


def test_srcml_escape_and_newlines() -> None:
    from xml.etree import ElementTree as ET

    element = ET.fromstring('<name>a<escape char="0x09"/>b</name>')
    assert code_to_srcml.srcml_to_code(element) == "a\tb"
    element = ET.fromstring("<name>a&#13;b</name>")
    assert code_to_srcml.srcml_to_code(element) == "a\nb"


def test_control_characters_rejected_before_native_parse() -> None:
    from unittest.mock import patch
    import pytest
    import srcmlcpp

    with patch.object(code_to_srcml._SRCML_CALLER, "_make_xml_str_by_module") as native:
        for char in ("\x00", "\x01", "\x0b", "\x0c", "\x1f"):
            with pytest.raises(srcmlcpp.SrcmlcppException) as error:
                srcmlcpp.code_to_cpp_unit(srcmlcpp.SrcmlcppOptions(), f"int x;\n// {char}", filename="bad.h")
            assert "bad.h:2:4" in str(error.value)
            assert f"U+{ord(char):04X}" in str(error.value)
        native.assert_not_called()

    assert_code_unmodified_by_srcml('const char* s = "\\x01";\t// escaped\n')
