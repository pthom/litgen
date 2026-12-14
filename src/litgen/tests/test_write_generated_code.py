import os
from pathlib import Path

import pytest

import litgen

PYDEF = "    // <litgen_pydef>\n    old\n    // </litgen_pydef>\n"
GLUE = "// <litgen_glue_code>\nold\n// </litgen_glue_code>\n"
STUB = "# <litgen_stub>\nold\n# </litgen_stub>\n"
TAIL = "// handwritten code\n"


def _generator() -> litgen.LitgenGenerator:
    options = litgen.LitgenOptions()
    options.python_run_black_formatter = False
    options.fn_params_replace_modifiable_immutable_by_boxed__regex = ".*"
    generator = litgen.LitgenGenerator(options)
    generator.process_cpp_code("void Increment(int &x);", "example.h")
    return generator


def test_invalid_target_leaves_all_files_untouched(tmp_path: Path) -> None:
    cases = [
        (PYDEF.replace("</litgen_pydef>", "") + GLUE, STUB, None),
        (PYDEF + GLUE.replace("</litgen_glue_code>", ""), STUB, None),
        (PYDEF + GLUE, "# missing markers", None),
        (PYDEF + GLUE, STUB + STUB, None),
        (PYDEF + GLUE, "# </litgen_stub>\n" + STUB, None),
        (PYDEF + GLUE, "# </litgen_stub>\n# <litgen_stub>\n", None),
        (PYDEF + GLUE, "# <litgen_stub> <litgen_stub>\n# </litgen_stub>\n", None),
        (PYDEF.replace("old", GLUE), STUB, None),
        (PYDEF, STUB, "// missing markers"),
        (PYDEF, STUB, ""),
    ]
    generator = _generator()
    for i, (cpp, stub, glue) in enumerate(cases):
        folder = tmp_path / str(i)
        folder.mkdir()
        pydef_file = folder / "module.cpp"
        stub_file = folder / "module.pyi"
        glue_file = folder / "glue.cpp"
        pydef_file.write_text(cpp + TAIL)
        stub_file.write_text(stub)
        if glue:
            glue_file.write_text(glue)
        before = {p: p.read_bytes() for p in folder.iterdir()}
        with pytest.raises(FileNotFoundError if glue == "" else RuntimeError):
            generator.write_generated_code(str(pydef_file), str(stub_file), "" if glue is None else str(glue_file))
        assert {p: p.read_bytes() for p in folder.iterdir()} == before


def test_write_generated_code(tmp_path: Path) -> None:
    _check_generated_files(tmp_path, separate_glue=False)
    _check_generated_files(tmp_path, separate_glue=True)


def _check_generated_files(tmp_path: Path, separate_glue: bool) -> None:
    pydef_file = tmp_path / "module.cpp"
    stub_file = tmp_path / "module.pyi"
    glue_file = tmp_path / "glue.cpp" if separate_glue else pydef_file
    glue_file.write_text(GLUE)
    pydef_file.write_text(("" if separate_glue else GLUE) + PYDEF + TAIL)
    stub_file.write_text(STUB)
    generator = _generator()
    generator.write_generated_code(str(pydef_file), str(stub_file), str(glue_file))
    assert "struct BoxedInt" in glue_file.read_text()
    assert '    m.def("increment"' in pydef_file.read_text()
    assert pydef_file.read_text().endswith(TAIL)
    assert "def increment(" in stub_file.read_text()

    for p in tmp_path.iterdir():
        os.utime(p, (1000, 1000))
    generator.write_generated_code(str(pydef_file), str(stub_file), str(glue_file))
    assert all(p.stat().st_mtime == 1000 for p in tmp_path.iterdir())


def test_write_only_after_last_header(tmp_path: Path) -> None:
    first, second = tmp_path / "first.h", tmp_path / "second.h"
    first.write_text("void First();")
    cpp, stub = tmp_path / "module.cpp", tmp_path / "module.pyi"
    cpp.write_text(GLUE + PYDEF)
    stub.write_text(STUB)
    options = litgen.LitgenOptions()
    options.python_run_black_formatter = False
    litgen.write_generated_code_for_files(options, [], str(cpp), str(stub))
    assert cpp.read_text() == GLUE + PYDEF
    assert stub.read_text() == STUB

    with pytest.raises((AssertionError, FileNotFoundError)):
        litgen.write_generated_code_for_files(options, [str(first), str(second)], str(cpp), str(stub))
    assert cpp.read_text() == GLUE + PYDEF
    assert stub.read_text() == STUB

    second.write_text("void Second();")
    litgen.write_generated_code_for_files(options, [str(first), str(second)], str(cpp), str(stub))
    assert "def first(" in stub.read_text() and "def second(" in stub.read_text()
