import ctypes
from execution.conftest import Backend, assert_ctypes_are_equal


def test_struct(backend: Backend):
    assert_ctypes_are_equal(backend.run('main', '''
        i32s main() {
            S s = S(1i32s, 2i64u);
            return s.v0;
        }

        struct S {
            i32s v0;
            i64u v1;
        }
    '''), ctypes.c_int(1))
