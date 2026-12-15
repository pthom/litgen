# Optional srcML command line tool

Litgen installs [srcml-caller](https://pypi.org/project/srcml-caller/) as a dependency. Its wheels include the native parser, so you can generate bindings without installing the srcML command line tool.

To inspect the XML produced by the parser installed with Litgen, run this in the same Python environment.

```python
import srcml_caller

print(srcml_caller.cpp_to_srcml("void Foo(int x);"))
```

For a standalone command, [download srcML](https://www.srcml.org/#download) or follow the [upstream build instructions](https://github.com/srcML/srcML/blob/develop/BUILD.md). The command line tool may use a different parser revision from your Python package.
