import ctypes
from conftest import Backend, assert_ctypes_are_equal


def test_assignment(backend: Backend):
    assert_ctypes_are_equal(backend.run('''
        i32s main() {
            i32s a = 0;
            i32s b = 1;
            a = 1;
            return a;
        }
    '''), ctypes.c_int(1))
