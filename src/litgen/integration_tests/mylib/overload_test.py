from __future__ import annotations
import lg_mylib


def test_overload():
    assert lg_mylib.add_overload(3, 4) == 7
    assert lg_mylib.add_overload(3, 4, 3) == 10

    foo = lg_mylib.FooOverload()
    assert foo.add_overload(3, 4) == 7
    assert foo.add_overload(3, 4, 3) == 10


def test_reopened_namespace() -> None:
    assert lg_mylib.reopened.twice(3) == 6
    assert lg_mylib.reopened.twice(1.25) == 2.5
