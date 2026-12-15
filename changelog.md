# Changelog

## [0.24.0] - 2026-12-15

Litgen generates bindings faster, handles overloads split across headers and protects handwritten code during regeneration.

### Performance

Generating the Dear ImGui bindings was roughly twice as fast in our tests. Several changes contributed to the speedup.

- **Fewer repeated lookups.** Litgen caches scope lookups, enum rules and regular expression replacements.
- **Less parsing.** Stubs and bindings share synthesized constructors and class template specializations.
- **Less copying.** `srcmlcpp` reuses XML nodes when filtering preprocessor regions and grouping comments.
- **Faster source extraction.** `srcmlcpp` reads ordinary C++ text directly from XML and calls srcML only when decoding is needed.

### Overloads across headers

Litgen now recognizes free function overloads even when they appear in different headers or separate blocks of the same namespace.

For example, one header declares `void F(int x);` and another declares `void F(double x);`.

- **C++ bindings.** Both pybind11 and nanobind get the correct casts and keep the original registration order. Even if you exclude one overload from Python, the other still gets the cast it needs to compile.
- **Python stubs.** The two signatures appear together under `@overload`. If two C++ overloads produce the same Python signature, it appears only once.

### Upgrading scripts that use different options per header

**Use a separate `LitgenOptions` object for each configuration.** If all headers use the same settings, no change is needed.

`LitgenGenerator` now waits until you request output to resolve overloads across headers. Changing a shared options object can therefore affect headers you already processed.

In this example, only `internal.h` excludes functions whose names start with `Debug`.

```python
import litgen

generator = litgen.LitgenGenerator(litgen.LitgenOptions())
generator.process_cpp_file("public.h")

internal = litgen.LitgenOptions()
internal.fn_exclude_by_name__regex = "^Debug"
generator.lg_context.options = internal
generator.process_cpp_file("internal.h")
generator.write_generated_code("bindings.cpp", "module.pyi")
```

### Safer file generation

Litgen checks all inputs and output regions before writing the first file.

- **Missing files.** If a header, binding file, stub or separate glue file is missing, `write_generated_code_for_files` leaves existing outputs untouched.
- **Invalid markers.** Each generated region needs one opening marker followed by one closing marker. Duplicate or overlapping regions stop generation.
- **Interrupted writes.** Litgen replaces each changed file atomically. A failed write leaves that file intact. Earlier replacements are not rolled back.
- **Unchanged files.** Regenerating identical content preserves the file's modification time.

### Custom bindings and repeated generation

You can reuse options across generators and render an adapted unit more than once.

- **Custom bindings.** Each generator emits the main module's custom bindings once.
- **Repeated rendering.** Rendering the same unit again no longer duplicates namespace contents, protected method helpers or virtual method trampolines.

### Warnings about skipped template specializations

Litgen now identifies the member, parameter or return type that caused it to skip a declaration.

Suppose you configured only `Box<int>` and your header contains `void Show(Box<float> arg);`. The warning names `Show` and its parameter `arg`, then points to `LitgenOptions.class_template_options`.

To silence these warnings, use the new `LitgenTemplateTypeIgnore` category.

```python
import srcmlcpp

options.srcmlcpp_options.ignored_warnings.append(srcmlcpp.WarningType.LitgenTemplateTypeIgnore)
```

This leaves the warning settings for skipped template classes and functions unchanged.

### Parsing and diagnostics

- **Source locations.** Diagnostics keep the original text even after you parse another snippet or a newer version of the same file.
- **Invalid characters.** Raw control characters forbidden in XML, including NUL and form feed, raise `SrcmlcppException` before calling srcML. The message gives the source location and Unicode code point.
- **XML edits.** Editing a method's XML now updates the enclosing class's `str_code_verbatim()`. Separate template specializations remain independent.

## [0.23.0] - 2026-12-01

### Breaking changes

- nanobind: litgen needs nanobind >= 3.0.1. The generated `NB_TRAMPOLINE(Base)` loses its size argument (deprecated in nanobind 3)
- Header filtering:
  - an `#if MACRO` or `#if defined(MACRO)` region is matched against `header_filter_acceptable__regex`, like `#ifdef MACRO`. It was always dropped ([#45](https://github.com/pthom/litgen/issues/45))
  - in an accepted region, only the first branch is kept: the `#else` and `#elif` branches are dropped. Both were kept, which published duplicate definitions ([#46](https://github.com/pthom/litgen/issues/46))
- Amalgamation: by default, only the quoted includes (`#include "..."`) are inlined. An angle-bracket include (`#include <vector>`) stays external. To also inline `#include <prefix/...>`, as before: `only_quoted_includes_are_local=False`
- `class_exclude_by_name__regex` and `enum_exclude_by_name__regex` also exclude the nested classes and enums
- Stubs: `__eq__` and `__ne__` take an `object`, per Python's convention

### Optional and None

- `fn_params_pointer_accept_none__regex` (off by default): the pointer params of the matching functions accept None. nanobind gets `.none()`, and the stub `Optional[T]`. pybind11 already accepted None: only its stub changes
- `fn_return_pointer_optional__regex` (off by default): the returned pointer of the matching functions is typed `Optional[T]` in the stub. The binding code does not change
- A pointer struct member with a `nullptr` default is typed `Optional[T] = None` in the stub. With nanobind, it can be set back to None

### Parsing (srcmlcpp)

- A brace-initialized default value in a function with a body (`void f(V v = {}) { ... }`) no longer hides the function and the declarations after it:
  - srcML mixed them in one declaration ([srcML#1833](https://github.com/srcML/srcML/issues/1833))
  - the `= {...}` default values are rewritten before srcML, and restored after (`SrcmlcppOptions.fix_brace_init_default_value`, on by default)
  - a function declared with such a value also keeps its comment
- An integer `#define` sizes a C array (`int v[MY_MACRO]`) when it is in the same parsed file, without `named_number_macros` ([#44](https://github.com/pthom/litgen/issues/44))
- An inline comment inside a declaration (`int a /* a */, b;`) no longer drops the declaration: each variable keeps its comment ([#40](https://github.com/pthom/litgen/issues/40))
- `comment_above_is_doc_when_next_has_eol_comment` (off by default): a comment above a declaration documents it, even when the next declaration has an end-of-line comment. Without it, the comment is a group comment
- Types of several words (`long long`) are translated before single words. `long long` gave `int int` ([#39](https://github.com/pthom/litgen/pull/39))
- A `std::function` with param names (`std::function<void(int line)>`) is typed `Callable[[int], None]`

### Buffers (numpy arrays)

- nanobind: a const buffer param accepts a read-only array (`writeable=False`, from pandas for example). It is bound as `nb::ndarray<nb::ro>`
- A function with several templated buffers (`PlotScatter(xs, ys)`) checks that they share one dtype, and raises an error that names both. The other buffers were reinterpreted silently. Its docstring says so
- Buffers that share one count (`foo(const T* xs, const T* ys, int count)`) must have the same length. The count came from the last array, and C++ read past the end of a shorter one
- A C string list whose count is an array's (`foo(const char* const labels[], const T* values, int count)`) must be as long as the array
- A 1D array with zero or one element is accepted whatever its stride. A single-element view such as `a[:, 0]` was rejected ([#48](https://github.com/pthom/litgen/pull/48))
- `fn_params_text_end_names__regex` (off by default): a "text end" param (`const char* text, const char* text_end`) leaves the Python signature. It receives its default value or the end of the text. A Python string could not point inside the text, so C++ read from an unrelated address

### Overloads

- Overloads are adjacent in the stubs, as mypy requires. A comment right above a moved overload moves with it
- Overloads that give the same Python signature (`int` and `unsigned int`) appear once in the stub. The pydef keeps both
- An excluded template function no longer leaves a lone `@overload` on the remaining function
- A function name replacement matches calls only: `Mode::Start` stays as is, even with a function `Start()` in scope

### Stubs and comments

- Python names in the stubs' comments:
  - `comments_python_names_in_backticks` (off by default): a C++ name in backticks becomes its Python name (`RunnerParams.callbacks.ShowMenus` becomes `RunnerParams.callbacks.show_menus`). A text that cannot be fully converted stays as is
  - `comments_python_modules` and `comments_python_names_of_other_modules`: `HelloImGui::Run()` becomes `hello_imgui.run()`, and the names of another module are checked against its stub
- `fn_docstring_additions`: a text added to the docstring of a function, by its qualified C++ name (`"ImGui::Begin"`)
- `comments_exclude_lines_regex`: the comment lines that match it leave the stubs and the docstrings
- `original_signature_flag_show`:
  - a class or an enum is preceded by the head of its C++ declaration (`struct ImGuiIO`), since its Python name may differ
  - an inline function's body is left out (one stub grew by 7,700 lines)
  - the constructor that litgen invents (named params) gets no made-up signature
- A namespace bound as a Python class: its nested classes see their siblings by a qualified name (`snippets.SnippetLanguage`)
- `namespaces_root`: a nested definition (`namespace A::B`) is a root when each of its parts is one
- Default values: nothing is translated inside a C++ string literal. A printf format such as `"%.3f"` was published as `"%.3"`
- The C++ number suffixes are stripped from comments only on numbers: `buffer_2.dtype` no longer becomes `buffer_2.type`, nor `implot3d` `implot3`
- A comment-only line that contains a `#` (a URL anchor, for example) is no longer aligned as an end-of-line comment
- Stub files are formatted with black in memory and written only when their content changes. Their mtime is kept, which matters when a build system depends on them

### Custom bindings

- New placeholder `LG_CPP_CLASS_NAME`: the C++ class name with its template arguments, for the custom bindings of a template specialization
- The main module's custom bindings are emitted once, when one generator processes several files
- In the stub, the main module's custom bindings are between `# <custom_bindings>` and `# </custom_bindings>`, as a submodule's. A doc generator can tell them from the generated stubs
- `member_exclude_by_name_and_class__regex`: documented that it also applies to methods (it already did)

### Amalgamation

- `only_quoted_includes_are_local` (see Breaking changes)
- Absolute paths to the headers are supported ([#41](https://github.com/pthom/litgen/pull/41)). `base_dir` is searched before `include_subdirs`
- The `#include` lines are stripped of their whitespace ([#43](https://github.com/pthom/litgen/pull/43))

### Build and options

- `litgen_setup_module()` (CMake):
  - the native module is deployed as a POST_BUILD step: `cmake --build . --target <module>` no longer leaves a stale module in site-packages
  - the copy to `editable_bindings_folder` is skipped when it is `""`
- `codemanip.code_utils.append_regex(current, *extra)`: a typed helper to extend a regex option. `options.xxx__regex += "|..."` does not type-check, since these options may also hold a matcher function

### Docs

- The book moved to Jupyter Book v2: https://pthom.github.io/litgen/
- New sections: `#if`, `#else` and `#elif` in header filtering, the comments and docstrings, Optional and None for pointers

### New contributors

- @martymichal: [#38](https://github.com/pthom/litgen/pull/38), [#39](https://github.com/pthom/litgen/pull/39), [#41](https://github.com/pthom/litgen/pull/41), [#43](https://github.com/pthom/litgen/pull/43)
- @claydugo: [#48](https://github.com/pthom/litgen/pull/48)
- @g-bulgarit: [#47](https://github.com/pthom/litgen/pull/47)

**Full Changelog**: https://github.com/pthom/litgen/compare/v0.22.0...v0.23.0


## [0.22.0] - 2025-11-27

- Can publish functions that return a pointer to pointer
- Improved doc
- added gil_scoped_release support to functions using a regex (thanks to @gfabiano)

## New Contributors
- @gfabiano made their first contribution in https://github.com/pthom/litgen/pull/37


## [0.21.0] - 2025-09-09

### Added
- **Custom bindings API**:
  You can now manually extend the generated bindings without modifying your C++ headers.
  - `LitgenOptions.custom_bindings.add_custom_code_to_class(...)`
  - `LitgenOptions.custom_bindings.add_custom_code_to_submodule(...)`
  - `LitgenOptions.custom_bindings.add_custom_code_to_main_module(...)`
  This allows you to inject extra methods, functions, or properties into classes, namespaces, or the main module.
  Placeholders (`LG_CLASS`, `LG_SUBMODULE`, `LG_MODULE`) are available in `pydef_code` and are replaced automatically.
  See the manual section **"Manually add custom bindings"** for details and examples.

- Added `customize-class-bases-option` feature (thanks @jnastarot, #26)

### Changed
- All options ending with the `__regex` suffix in `LitgenOptions` (e.g. `fn_exclude_by_name__regex`)
  now accept either:
  - a regex string (`str`), or
  - a callable (`Callable[[str], bool]`).
  This gives more flexibility when filtering functions, classes, or members.

### Fixed
- Enums can now derive from `enum.IntEnum` or `enum.IntFlag`
- Added `.none()` to arguments when `std::optional` is used
- Do not publish function implementations containing `::`
- Fixed case when a return value had a reference (#26, @jnastarot)

## New Contributors
- @jnastarot made their first contribution in https://github.com/pthom/litgen/pull/26

**Full Changelog**: https://github.com/pthom/litgen/compare/v0.20.0...v0.21.0
