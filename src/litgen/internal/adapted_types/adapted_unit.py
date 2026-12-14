from __future__ import annotations
from typing import cast

from codemanip.parse_progress_bar import global_progress_bars

from srcmlcpp.cpp_types import CppUnit

from litgen.internal.adapted_types.adapted_block import AdaptedBlock
from litgen.internal.adapted_types.adapted_element import (
    _PROGRESS_BAR_TITLE_ADAPTED_ELEMENTS,
    _PROGRESS_BAR_TITLE_PYDEF,
    _PROGRESS_BAR_TITLE_STUB,
    AdaptedElement,
)
from litgen.internal.context.litgen_context import LitgenContext
from litgen.internal.context.namespaces_code_tree import NamespacesCodeTree
from litgen.internal.context.type_synonyms import PydefOrStub


class AdaptedUnit(AdaptedBlock):
    def __init__(self, lg_context: LitgenContext, unit: CppUnit):
        global_progress_bars().start_progress_bar(_PROGRESS_BAR_TITLE_ADAPTED_ELEMENTS)
        super().__init__(lg_context, unit)
        self.options.check_options_consistency()
        self._custom_stub = self._main_module_custom_code(PydefOrStub.Stub)
        self._custom_pydef = self._main_module_custom_code(PydefOrStub.Pydef)
        global_progress_bars().stop_progress_bar(_PROGRESS_BAR_TITLE_ADAPTED_ELEMENTS)

    # override
    def cpp_element(self) -> CppUnit:
        return cast(CppUnit, self._cpp_element)

    def _main_module_custom_code(self, output: PydefOrStub) -> str:
        bindings = self.options.custom_bindings
        key = (bindings, output)
        if key in self.lg_context.emitted_main_module_bindings:
            return ""
        code = bindings._pub_make_main_module_custom_code(
            is_pydef=output == PydefOrStub.Pydef, pydef_main_module_var_name="m"
        )
        if code is None:
            return ""
        self.lg_context.emitted_main_module_bindings.add(key)
        return code

    def str_stub(self) -> str:
        global_progress_bars().start_progress_bar(_PROGRESS_BAR_TITLE_STUB)
        self.lg_context.namespaces_stub = NamespacesCodeTree(self.options, PydefOrStub.Stub)
        r = AdaptedElement.str_stub(self)

        context_namespaces_code = self.lg_context.namespaces_stub.full_tree_code(self.options._indent_python_spaces())
        r += context_namespaces_code

        r += self._custom_stub

        global_progress_bars().stop_progress_bar(_PROGRESS_BAR_TITLE_STUB)
        return r

    def str_pydef(self) -> str:
        global_progress_bars().start_progress_bar(_PROGRESS_BAR_TITLE_PYDEF)
        self.lg_context.namespaces_pydef = NamespacesCodeTree(self.options, PydefOrStub.Pydef)
        r = AdaptedElement.str_pydef(self)

        context_namespaces_code = self.lg_context.namespaces_pydef.full_tree_code(self.options._indent_cpp_spaces())
        r += context_namespaces_code

        r += self._custom_pydef

        global_progress_bars().stop_progress_bar(_PROGRESS_BAR_TITLE_PYDEF)
        return r
