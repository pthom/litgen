from __future__ import annotations
from collections import Counter
from typing import cast

from codemanip.parse_progress_bar import global_progress_bars

from srcmlcpp.cpp_types import CppUnit

from litgen.internal.adapted_types.adapted_block import AdaptedBlock, group_overloaded_functions
from litgen.internal.adapted_types.adapted_function import AdaptedFunction
from litgen.internal.adapted_types.adapted_namespace import AdaptedNamespace
from litgen.internal.adapted_types.adapted_comment import AdaptedComment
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
        resolve_overloads([self])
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


def resolve_overloads(units: list[AdaptedUnit]) -> None:
    """Resolve free functions across all declarations visible to the binding translation unit."""
    declaration_counts: Counter[str] = Counter()
    # Stubs keep each proxy class and overload group at its first declaration.
    namespace_owners: dict[str, AdaptedBlock] = {}
    function_owners: dict[str, AdaptedBlock] = {}
    blocks: list[AdaptedBlock] = []

    def collect(block: AdaptedBlock) -> None:
        # Even an overload excluded from Python affects C++ function pointer resolution.
        declaration_counts.update(fn.qualified_function_name() for fn in block.cpp_element().all_functions())
        blocks.append(block)
        block.stub_elements = []
        for element in block.adapted_elements:
            owner = block
            if isinstance(element, AdaptedNamespace):
                if element.flag_shall_create_namespace_as_module():
                    name = element.cpp_element().cpp_scope_str(include_self=True)
                    owner = namespace_owners.setdefault(name, block)
                collect(element.adapted_block)
            elif isinstance(element, AdaptedFunction):
                name = element.cpp_element().qualified_function_name()
                owner = function_owners.setdefault(name, block)
                if owner is not block:
                    # Keep any preceding comment with the declaration it documents.
                    comments_start = len(block.stub_elements)
                    while comments_start and isinstance(block.stub_elements[comments_start - 1], AdaptedComment):
                        comments_start -= 1
                    owner.stub_elements.extend(block.stub_elements[comments_start:])
                    del block.stub_elements[comments_start:]
            owner.stub_elements.append(element)

    for unit in units:
        collect(unit)
    for block in blocks:
        for element in block.stub_elements:
            if isinstance(element, AdaptedFunction):
                name = element.cpp_element().qualified_function_name()
                element.is_overloaded = declaration_counts[name] > 1
        block.stub_elements = group_overloaded_functions(block.stub_elements)
