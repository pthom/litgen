import litgen
from codemanip import code_utils


def test_main_module_custom_code_once_per_generator() -> None:
    options = litgen.LitgenOptions()
    options.custom_bindings.add_custom_bindings_to_main_module(
        stub_code="def added() -> int: ...", pydef_code='LG_MODULE.def("added", [](){ return 1; });'
    )
    other = litgen.LitgenOptions()
    other.custom_bindings.add_custom_bindings_to_main_module(
        stub_code="def other() -> int: ...", pydef_code='LG_MODULE.def("other", [](){ return 2; });'
    )
    for _ in range(2):
        generator = litgen.LitgenGenerator(options)
        generator.process_cpp_code("void First();", "first.h")
        generator.lg_context.options = other
        generator.process_cpp_code("void Second();", "second.h")
        generator.lg_context.options = options
        generator.process_cpp_code("void Third();", "third.h")
        for name in ("added", "other"):
            assert generator.stub_code().count(f"def {name}(") == 1
            assert generator.pydef_code().count(f'm.def("{name}"') == 1


def test_custom_code():
    code = """
    namespace RootNs{
    struct Foo
    {
        int mValue = 0;
    };
    }
    """
    options = litgen.LitgenOptions()
    options.bind_library = litgen.BindLibraryType.nanobind

    options.custom_bindings.add_custom_bindings_to_class(
        qualified_class="RootNs::Foo",
        stub_code='''
            def get_value(self) -> int:
                """Get the value"""
                ...
            def set_value(self, value: int) -> None:
                """Set the value"""
                ...
        ''',
        pydef_code="""
            LG_CLASS.def("get_value", [](const RootNs::Foo& self){ return self.mValue; });
            LG_CLASS.def("set_value", [](RootNs::Foo& self, int value){ self.mValue = value; }, nb::arg("value"));
        """,
    )

    options.custom_bindings.add_custom_bindings_to_submodule(
        qualified_namespace="RootNs",
        stub_code='''
        @staticmethod
        def foo_namespace_function() -> None:
            """A custom function in the submodule"""
            ...
        ''',
        pydef_code="""
        // Example of adding a custom function to the submodule
        LG_SUBMODULE.def("foo_namespace_function", [](){ std::cout << "Hello from foo_namespace_function!" << std::endl; });
        """,
    )

    options.custom_bindings.add_custom_bindings_to_main_module(
        stub_code='''
        def global_function() -> None:
            """A custom function in the global namespace"""
            ...
        ''',
        pydef_code="""
        // Example of adding a custom function to the main module
        LG_MODULE.def("global_function", [](){ std::cout << "Hello from global_function!" << std::endl; });
        """,
    )

    generated_code = litgen.generate_code(options, code)

    # print("\n" + generated_code.stub_code)
    code_utils.assert_are_codes_equal(
        generated_code.stub_code,
        '''
            # <submodule root_ns>
            class root_ns:  # Proxy class that introduces typings for the *submodule* root_ns
                pass  # (This corresponds to a C++ namespace. All methods are static!)
                class Foo:
                    m_value: int = 0
                    def __init__(self, m_value: int = 0) -> None:
                        """Auto-generated default constructor with named params"""
                        pass

                    def get_value(self) -> int:
                        """Get the value"""
                        ...
                    def set_value(self, value: int) -> None:
                        """Set the value"""
                        ...


                @staticmethod
                def foo_namespace_function() -> None:
                    """A custom function in the submodule"""
                    ...
            # </submodule root_ns>

            # <custom_bindings>
            def global_function() -> None:
                """A custom function in the global namespace"""
                ...
            # </custom_bindings>
    ''',
    )

    # print("\n" + generated_code.pydef_code)
    code_utils.assert_are_codes_equal(
        generated_code.pydef_code,
        """
            { // <namespace RootNs>
                nb::module_ pyNsRootNs = m.def_submodule("root_ns", "");
                auto pyNsRootNs_ClassFoo =
                    nb::class_<RootNs::Foo>
                        (pyNsRootNs, "Foo", "")
                    .def("__init__", [](RootNs::Foo * self, int mValue = 0)
                    {
                        new (self) RootNs::Foo();  // placement new
                        auto r_ctor_ = self;
                        r_ctor_->mValue = mValue;
                    },
                    nb::arg("m_value") = 0
                    )
                    .def_rw("m_value", &RootNs::Foo::mValue, "")
                    ;

                pyNsRootNs_ClassFoo.def("get_value", [](const RootNs::Foo& self){ return self.mValue; });
                pyNsRootNs_ClassFoo.def("set_value", [](RootNs::Foo& self, int value){ self.mValue = value; }, nb::arg("value"));



                // Example of adding a custom function to the submodule
                pyNsRootNs.def("foo_namespace_function", [](){ std::cout << "Hello from foo_namespace_function!" << std::endl; });
            } // </namespace RootNs>

            // Example of adding a custom function to the main module
            m.def("global_function", [](){ std::cout << "Hello from global_function!" << std::endl; });
    """,
    )


def test_custom_code_on_template_class_specializations():
    code = "template<typename T> struct ImVector { int Size; T* Data; };"
    options = litgen.LitgenOptions()
    options.bind_library = litgen.BindLibraryType.nanobind
    options.class_template_options.add_specialization(
        name_regex="^ImVector$", cpp_types_list_str=["int", "ImVec2"], cpp_synonyms_list_str=[]
    )
    options.custom_bindings.add_custom_bindings_to_class(
        qualified_class="ImVector",
        stub_code="def data_address(self) -> int: ...",
        pydef_code='LG_CLASS.def("data_address", [](LG_CPP_CLASS_NAME& self) { return (size_t)self.Data; });',
    )
    generated_code = litgen.generate_code(options, code)
    # The custom code is emitted once per specialization, with the concrete C++ type
    assert (
        'pyClassImVector_int.def("data_address", [](ImVector<int>& self) { return (size_t)self.Data; });'
        in generated_code.pydef_code
    )
    assert (
        'pyClassImVector_ImVec2.def("data_address", [](ImVector<ImVec2>& self) { return (size_t)self.Data; });'
        in generated_code.pydef_code
    )
    assert generated_code.stub_code.count("def data_address(self) -> int:") == 2
