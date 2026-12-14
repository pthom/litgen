from __future__ import annotations


from codemanip import code_utils

import litgen


def test_repeated_namespace_rendering() -> None:
    options = litgen.LitgenOptions()
    options.class_expose_protected_methods__regex = "^Base$"
    options.class_override_virtual_methods_in_python__regex = "^Base$"
    options.custom_bindings.add_custom_bindings_to_main_module(
        "def extra() -> int: ...", 'LG_MODULE.def("extra", Extra);'
    )
    unit = litgen.code_to_adapted_unit(
        options, "namespace A { void First(); class Base { protected: virtual void Run(); }; }"
    )
    stub, pydef = unit.str_stub(), unit.str_pydef()
    assert stub.count("def first(") == stub.count("def extra(") == 1
    assert pydef.count('"first"') == pydef.count('"extra"') == 1
    assert unit.str_stub() == stub
    assert unit.str_pydef() == pydef
    assert unit.lg_context.protected_methods_glue_code.count("class Base_publicist") == 1
    assert unit.lg_context.virtual_methods_glue_code.count("class Base_trampoline") == 1


def test_synthesized_constructor_shared_by_both_outputs() -> None:
    from unittest.mock import patch
    import srcmlcpp

    for backend in litgen.BindLibraryType:
        options = litgen.LitgenOptions()
        options.bind_library = backend
        unit = litgen.code_to_adapted_unit(options, "struct Point { int x; int y; };")
        with patch.object(srcmlcpp, "code_to_cpp_unit", wraps=srcmlcpp.code_to_cpp_unit) as parse:
            assert "def __init__(" in unit.str_stub()
            assert "r_ctor_->x" in unit.str_pydef()
            assert parse.call_count == 1


def test_overloads_across_blocks_and_headers() -> None:
    first = "namespace A { void F(int x); void Other(); }"
    second = "namespace A { void F(double x); }"
    for backend in litgen.BindLibraryType:
        options = litgen.LitgenOptions()
        options.bind_library = backend
        for headers in ([first + second], [first, second]):
            generator = litgen.LitgenGenerator(options)
            for i, header in enumerate(headers):
                generator.process_cpp_code(header, f"{i}.h")
            stub, pydef = generator.stub_code(), generator.pydef_code()
            assert pydef.count("::overload_cast<") == 2
            assert stub.count("class a:") == 1
            assert stub.count("@overload") == 2
            assert stub.index("def f(x: int)") < stub.index("def f(x: float)") < stub.index("def other(")


def test_overload_excluded_from_stub_still_needs_cast() -> None:
    options = litgen.LitgenOptions()
    options.fn_exclude_by_name_and_signature = {"F": "double"}
    generator = litgen.LitgenGenerator(options)
    generator.process_cpp_code("void F(int x);", "first.h")
    assert "overload_cast" not in generator.pydef_code()
    generator.process_cpp_code("void F(double x);", "second.h")
    assert "py::overload_cast<int>(F)" in generator.pydef_code()
    assert generator.stub_code().count("def f(") == 1
    assert "@overload" not in generator.stub_code()


def test_header_options_and_nested_namespaces() -> None:
    options = litgen.LitgenOptions()
    options.namespaces_root = ["Root"]
    generator = litgen.LitgenGenerator(options)
    generator.process_cpp_code("namespace Root { namespace A { void F(int x); } }", "first.h")
    other = litgen.LitgenOptions()
    other.namespaces_root = ["Root"]
    other.type_replacements.add_first_replacement(r"\bScalar\b", "float")
    generator.lg_context.options = other
    generator.process_cpp_code(
        "namespace Root { namespace A { void F(Scalar x); void Other(); } namespace B { void F(int x); } }",
        "second.h",
    )
    stub = generator.stub_code()
    assert stub.count("class a:") == stub.count("class b:") == 1
    assert "def f(x: float)" in stub
    assert stub.count("@overload") == 2
    assert generator.pydef_code().count("::overload_cast<") == 2
    assert generator.options() is other


def test_split_overloads_with_same_python_signature() -> None:
    generator = litgen.LitgenGenerator(litgen.LitgenOptions())
    generator.process_cpp_code("void F(int x);", "first.h")
    generator.process_cpp_code("void F(unsigned int x);", "second.h")
    assert generator.pydef_code().count("::overload_cast<") == 2
    assert generator.stub_code().count("def f(") == 1
    assert "@overload" not in generator.stub_code()


def test_scoping_no_root_namespace():
    """
    In this example, the pydef code should use fully qualified types,
    and the stub code should use loosely qualified types (i.e. minimal typing according to the scope)
    """
    code = """
        namespace N
        {
            struct S {};
            enum class EC { a = 0 };
            enum E { E_a = 0 };

            MY_API EC Foo(EC e = EC::a);
            MY_API E Foo(E e = E_a);
            MY_API S Foo(E e = E_a, S s = S());
        }
    """

    options = litgen.LitgenOptions()
    options.fn_params_adapt_mutable_param_with_default_value__regex = r".*"
    options.srcmlcpp_options.functions_api_prefixes = "MY_API"
    generated_code = litgen.generate_code(options, code)

    # print(generated_code.pydef_code)
    code_utils.assert_are_codes_equal(
        generated_code.pydef_code,
        """
        { // <namespace N>
            py::module_ pyNsN = m.def_submodule("n", "");
            auto pyNsN_ClassS =
                py::class_<N::S>
                    (pyNsN, "S", "")
                .def(py::init<>()) // implicit default constructor
                ;


            auto pyEnumEC =
                py::enum_<N::EC>(pyNsN, "EC", py::arithmetic(), "")
                    .value("a", N::EC::a, "");


            auto pyEnumE =
                py::enum_<N::E>(pyNsN, "E", py::arithmetic(), "")
                    .value("a", N::E_a, "");


            pyNsN.def("foo",
                py::overload_cast<N::EC>(N::Foo), py::arg("e") = N::EC::a);

            pyNsN.def("foo",
                py::overload_cast<N::E>(N::Foo), py::arg("e") = N::E_a);

            pyNsN.def("foo",
                [](N::E e = N::E_a, const std::optional<const N::S> & s = std::nullopt) -> N::S
                {
                    auto Foo_adapt_mutable_param_with_default_value = [](N::E e = N::E_a, const std::optional<const N::S> & s = std::nullopt) -> N::S
                    {

                        const N::S& s_or_default = [&]() -> const N::S {
                            if (s.has_value())
                                return s.value();
                            else
                                return N::S();
                        }();

                        auto lambda_result = N::Foo(e, s_or_default);
                        return lambda_result;
                    };

                    return Foo_adapt_mutable_param_with_default_value(e, s);
                },
                py::arg("e") = N::E_a, py::arg("s") = py::none(),
                "Python bindings defaults:\\n    If s is None, then its default value will be: N.S()");
        } // </namespace N>
      """,
    )

    # print(generated_code.stub_code)
    code_utils.assert_are_codes_equal(
        generated_code.stub_code,
        '''
        # <submodule n>
        class n:  # Proxy class that introduces typings for the *submodule* n
            pass  # (This corresponds to a C++ namespace. All methods are static!)
            class S:
                def __init__(self) -> None:
                    """Auto-generated default constructor"""
                    pass
            class EC(enum.IntEnum):
                a = enum.auto() # (= 0)
            class E(enum.IntEnum):
                a = enum.auto() # (= 0)

            @staticmethod
            @overload
            def foo(e: EC = EC.a) -> EC:
                pass
            @staticmethod
            @overload
            def foo(e: E = E.a) -> E:
                pass
            @staticmethod
            @overload
            def foo(e: E = E.a, s: Optional[S] = None) -> S:
                """Python bindings defaults:
                    If s is None, then its default value will be: N.S()
                """
                pass

        # </submodule n>

    ''',
    )


def test_scoping_enum_in_stub() -> None:
    code = """
    namespace Root
    {
        enum class EC { a = 0, b };

        struct Foo {
            EC e = EC::a;
        };
    }
    """
    options = litgen.LitgenOptions()
    options.fn_params_adapt_mutable_param_with_default_value__regex = r""
    options.namespaces_root = ["Root"]
    generated_code = litgen.generate_code(options, code)
    # print(generated_code.stub_code)
    code_utils.assert_are_codes_equal(
        generated_code.stub_code,
        '''
        class EC(enum.IntEnum):
            a = enum.auto() # (= 0)
            b = enum.auto() # (= 1)

        class Foo:
            e: EC = EC.a
            def __init__(self, e: EC = EC.a) -> None:
                """Auto-generated default constructor with named params"""
                pass
        ''',
    )


def test_namespace_adapt_in_stub() -> None:
    code = """

    namespace CamelCase { // should be converted to snake_case in Python
        enum Foo { a };
    }

    // should have this signature in Python:
    //    def use_foo(f: camel_case.Foo = camel_case.Foo.a) -> None:
    void UseFoo(CamelCase::Foo f = CamelCase::Foo::a);
    """
    options = litgen.LitgenOptions()
    options.fn_params_adapt_mutable_param_with_default_value__regex = r".*"
    generated_code = litgen.generate_code(options, code)
    # print(generated_code.stub_code)
    code_utils.assert_are_codes_equal(
        generated_code.stub_code,
        '''
        def use_foo(f: camel_case.Foo = camel_case.Foo.a) -> None:
            """ should have this signature in Python:
                def use_foo(f: camel_case.Foo = camel_case.Foo.a) -> None:
            """
            pass

        # <submodule camel_case>
        class camel_case:  # Proxy class that introduces typings for the *submodule* camel_case
            pass  # (This corresponds to a C++ namespace. All methods are static!)
            class Foo(enum.IntEnum):
                """ should be converted to snake_case in Python"""
                a = enum.auto() # (= 0)

        # </submodule camel_case>
        ''',
    )
