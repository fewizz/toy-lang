import pytest
import toy_to_st
import st_interpret
import st_to_hir
import hir_interpret
import asm_x86_64_nasm
import hir_to_asm_x86_64
import ctypes
import tempfile
import subprocess
from abc import ABC, abstractmethod
from typing import Any, override


class Backend(ABC):

    @abstractmethod
    def run(self, entrypoint: str, src: str, args: list[Any] | None = None) -> Any:
        raise NotImplementedError()


class STInterpreterBackend(Backend):

    @override
    def run(self, entrypoint: str, src: str, args: list[Any] | None = None) -> Any:
        ast = toy_to_st.toy_to_st(src)
        return st_interpret.interpret_ast(ast, entrypoint=entrypoint, args=args)


class HIRInterpreterBackend(Backend):

    @override
    def run(self, entrypoint: str, src: str, args: list[Any] | None = None) -> Any:
        ast = toy_to_st.toy_to_st(src)
        hir = st_to_hir.st_to_hir(ast)
        return hir_interpret.interpret_hir(hir, entrypoint=entrypoint, args=args or [])


class x86_64_NASMBackend(Backend):

    @override
    def run(self, entrypoint: str, src: str, args: list[Any] | None = None) -> Any:
        ast = toy_to_st.toy_to_st(src)
        hir = st_to_hir.st_to_hir(ast)
        entrypoint_hir_function = next(f for f in hir.functions if f.name == entrypoint)
        return_type = entrypoint_hir_function.return_type

        asm = hir_to_asm_x86_64.hir_to_asm(hir, asm_x86_64_nasm.x86_64_ASMBuilderNASM())

        with tempfile.NamedTemporaryFile('w') as asm_file:
            asm_file.write(asm)
            asm_file.seek(0)

            with tempfile.NamedTemporaryFile() as obj_file:

                try:
                    subprocess.check_output(['nasm', '-f', 'elf64', '-o', obj_file.name, asm_file.name])
                except subprocess.CalledProcessError:
                    # Добавлены номера строк
                    asm = '\n'.join([f'{line_num}\t{line}' for line_num, line in enumerate(asm.splitlines(), start=1)])
                    print(asm)
                    raise

                with tempfile.NamedTemporaryFile() as shared_lib_file:
                    subprocess.check_output([
                        'ld',
                        '-z', 'noexecstack',
                        '-o', shared_lib_file.name,
                        '-shared',
                        obj_file.name
                    ])

                    lib = ctypes.CDLL(shared_lib_file.name)
                    func = getattr(lib, entrypoint)
                    func.argtypes = [p.type for p in entrypoint_hir_function.parameters]
                    func.restype = return_type
                    result = func(*(args or []))
                    if return_type:
                        return return_type(result)


@pytest.fixture(params=[
    STInterpreterBackend(),
    HIRInterpreterBackend(),
    x86_64_NASMBackend()
])
def backend(request: pytest.FixtureRequest):
    return request.param


def assert_ctypes_are_equal(a: Any, b: Any):
    assert type(a) is type(b), (type(a), (type(b)))

    if isinstance(a, ctypes._SimpleCData):
        assert a.value == b.value
    else:
        raise NotImplementedError(type(a))
