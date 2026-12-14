from __future__ import annotations
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from litgen.internal.context.namespaces_code_tree import (
    NamespacesCodeTree,
    PydefOrStub,
)
from litgen.internal.context.replacements_cache import ReplacementsCache
from litgen.internal.context.type_synonyms import CppTypeName
from litgen.internal.context.type_synonyms import CppNamespaceName, CppQualifiedNamespaceName
from srcmlcpp.cpp_types.cpp_enum import CppEnum
from srcmlcpp.cpp_types.scope.cpp_scope import CppScope

if TYPE_CHECKING:
    from litgen.internal.custom_bindings import CustomBindings
    from litgen.options import LitgenOptions


@dataclass
class ScopeMembers:
    """Tracks the Python names defined inside a C++ scope (namespace or class).

    Used to qualify sibling references in nested classes. For example,
    inside TextEditor.CursorSelection, a reference to CursorPosition
    must be qualified as TextEditor.CursorPosition.

    python_scope_name: the Python name for the scope itself.
        Stored at registration time because the scope type reported by
        srcmlcpp can be unreliable for auto-generated constructors
        (they may report Namespace instead of ClassOrStruct), making
        it impossible to reliably recompute the Python name later.
        E.g., "snippets" for namespace Snippets, "TextEditor" for class TextEditor.
    member_names: Python names of types (classes, enums) and functions
        defined directly in this scope.
    """

    python_scope_name: str
    member_names: set[str] = field(default_factory=set)


@dataclass
class LitgenContext:
    """
    This context store the options, as well as some infos on the encountered types and namespace
    for post-process generation.
    """

    options: LitgenOptions
    encountered_cpp_boxed_types: set[CppTypeName]
    encountered_cpp_enums: list[CppEnum]
    namespaces_stub: NamespacesCodeTree
    namespaces_pydef: NamespacesCodeTree
    # A generator can switch between different sets of custom bindings as it processes headers.
    emitted_main_module_bindings: set[tuple[CustomBindings, PydefOrStub]]
    # Per-scope replacement caches for default value translation.
    # Key: CppScope.str_cpp (e.g., "" for root, "Snippets" for a namespace).
    _scoped_replacements: dict[str, ReplacementsCache]

    # Registry of members defined in each scope, keyed by C++ scope name.
    # See ScopeMembers for details.
    scope_members: dict[str, ScopeMembers]

    # The Python name of each C++ name met in this module, for the comments (see comments_python_names_in_backticks).
    # None when a name has two Python forms (e.g. a class and a function both named Image).
    python_names: dict[str, str | None]
    # The C++ names of enum values: alone in backticks, they convert even when they are a plain word (`Metal`)
    enum_value_names: set[str]

    # cf https://pybind11.readthedocs.io/en/stable/advanced/classes.html#binding-protected-member-functions
    protected_glue_by_class: dict[str, str]
    # cf https://pybind11.readthedocs.io/en/stable/advanced/classes.html#overriding-virtual-functions-in-python
    virtual_glue_by_class: dict[str, str]

    current_parsed_filename: str = ""

    def __init__(self, options: LitgenOptions):
        self.options = options
        self.encountered_cpp_boxed_types = set()
        self.encountered_cpp_enums = []
        self.protected_glue_by_class = {}
        self.virtual_glue_by_class = {}
        self.emitted_main_module_bindings = set()
        self.namespaces_stub = NamespacesCodeTree(self.options, PydefOrStub.Stub)
        self.namespaces_pydef = NamespacesCodeTree(self.options, PydefOrStub.Pydef)
        self._scoped_replacements = {}
        self.scope_members = {}
        self.python_names = {}
        self.enum_value_names = set()

    @property
    def protected_methods_glue_code(self) -> str:
        return "".join(self.protected_glue_by_class.values())

    @property
    def virtual_methods_glue_code(self) -> str:
        return "".join(self.virtual_glue_by_class.values())

    @contextmanager
    def use_options(self, options: LitgenOptions) -> Iterator[None]:
        """Use a declaration's header settings while rendering it in a shared module."""
        previous = self.options
        self.options = options
        try:
            yield
        finally:
            self.options = previous

    def register_python_name(self, cpp_name: str, python_name: str) -> None:
        if self.python_names.get(cpp_name, python_name) == python_name:
            self.python_names[cpp_name] = python_name
        else:
            self.python_names[cpp_name] = None

    def clear_namespaces_code_tree(self) -> None:
        self.namespaces_stub = NamespacesCodeTree(self.options, PydefOrStub.Stub)
        self.namespaces_pydef = NamespacesCodeTree(self.options, PydefOrStub.Pydef)

    def qualified_stub_namespaces(self) -> set[CppQualifiedNamespaceName]:
        return self.namespaces_stub.qualified_namespaces()

    def unqualified_stub_namespaces(self) -> set[CppNamespaceName]:
        return self.namespaces_stub.unqualified_namespaces()

    def get_scoped_replacements(self, scope: CppScope) -> ReplacementsCache:
        """Get (or create) the ReplacementsCache for a given scope."""
        key = scope.str_cpp
        if key not in self._scoped_replacements:
            self._scoped_replacements[key] = ReplacementsCache()
        return self._scoped_replacements[key]

    def apply_scoped_var_value_replacements(self, s: str, cpp_scope: CppScope | None) -> str:
        """Apply var value replacements from all scopes in the hierarchy.

        For scope A::B::C, applies replacements from A::B::C, A::B, A, and root ("").
        """
        if cpp_scope is None:
            cpp_scope = CppScope([])
        for scope in cpp_scope.scope_hierarchy_list:
            key = scope.str_cpp
            if key in self._scoped_replacements:
                s = self._scoped_replacements[key].apply(s)
        return s
