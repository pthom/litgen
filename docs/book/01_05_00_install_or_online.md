# Installation or online usage

You can either use litgen online, or install it locally.

## Use litgen online

You can try Litgen without installing anything.

1. Set some conversion options
2. Paste the API of the code for which you want to generate bindings
3. Generate the binding code (C++ and python stubs), which you can then copy and paste into your project.

[Access the online tool](https://mybinder.org/v2/gh/pthom/litgen/main?urlpath=lab/tree/litgen-book/01_05_05_online.ipynb)

## Install litgen locally

To generate C++ bindings and Python stubs as part of your build, install the latest release from PyPI.

```bash
pip install litgen
```

If you already use Litgen, upgrade both packages to get the latest parser fixes.

```bash
pip install --upgrade litgen srcml-caller
```

Follow the [Quickstart](01_10_00_quickstart.md) to generate your first bindings.
