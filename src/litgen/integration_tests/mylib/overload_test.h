#include "api_marker.h"

//
// litgen is able to detect automatically the presence of overloads that require
// to use `py::overload_cast<...>` when publishing
//

//
// overload on free functions
//

MY_API int add_overload(int a, int b) { return a + b; } // type: ignore
MY_API int add_overload(int a, int b, int c) { return a + b + c; } // type: ignore

// Overloads may be declared in separate blocks of the same namespace.
namespace Reopened
{
    MY_API int Twice(int x) { return x * 2; }
}

namespace Reopened
{
    MY_API double Twice(double x) { return x * 2; }
}

//
// overload on methods
//

struct FooOverload
{
    MY_API int add_overload(int a, int b) { return a + b; } // type: ignore
    MY_API int add_overload(int a, int b, int c) { return a + b + c; } // type: ignore
};
