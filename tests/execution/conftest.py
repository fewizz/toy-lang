import pytest
import toy_to_st
import st_interpret
import st_to_hir
import hir_interpret
import ctypes
from abc import ABC, abstractmethod
from typing import Any, override


class Backend(ABC):

    @abstractmethod
    def run(self, src: str) -> Any:
        raise NotImplementedError()


class STInterpreterBackend(Backend):

    @override
    def run(self, src: str) -> Any:
        ast = toy_to_st.toy_to_st(src)
        return st_interpret.interpret_ast(ast, entrypoint='main')


class HIRInterpreterBackend(Backend):

    @override
    def run(self, src: str) -> Any:
        ast = toy_to_st.toy_to_st(src)
        hir = st_to_hir.st_to_hir(ast)
        return hir_interpret.interpret_hir(hir, entrypoint='main', args=[])


@pytest.fixture(params=[STInterpreterBackend(), HIRInterpreterBackend()])
def backend(request: pytest.FixtureRequest):
    return request.param


def assert_ctypes_are_equal(a: Any, b: Any):
    assert type(a) is type(b), (type(a), (type(b)))

    if isinstance(a, ctypes._SimpleCData):
        assert a.value == b.value
    else:
        raise NotImplementedError(type(a))
