import ctypes
from execution.conftest import Backend, assert_ctypes_are_equal


def test_function_int_parameters_and_return(backend: Backend):
    assert_ctypes_are_equal(backend.run('main', '''
        i32s foo(i32s a, i64u b) {
            return a + ((i32s) b) + 10;
        }

        i32s main() {
            return foo(1, 2i64u);
        }
    '''), ctypes.c_int32(1 + 2 + 10))
