import ctypes
from execution.conftest import Backend, assert_ctypes_are_equal


def test_float_addition(backend: Backend):
    for type, type_str in (
        (ctypes.c_float, 'f32'),
        (ctypes.c_double, 'f64')
    ):
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                return 1.0{type_str} + 2.0{type_str};
            }}
        '''), type(1.0 + 2.0))
