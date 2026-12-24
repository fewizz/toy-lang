import ctypes
from execution.conftest import Backend, assert_ctypes_are_equal


def test_assignment(backend: Backend):
    for type, type_str in (
        (ctypes.c_int64, 'i64s'), (ctypes.c_uint64, 'i64u'),
        (ctypes.c_int32, 'i32s'), (ctypes.c_uint32, 'i32u'),
        (ctypes.c_int16, 'i16s'), (ctypes.c_uint16, 'i16u'),
        (ctypes.c_int8, 'i8s'), (ctypes.c_uint8, 'i8u'),
    ):
        for index in range(5):
            assert_ctypes_are_equal(backend.run('main', f'''
                {type_str} main() {{
                    {type_str}[5] array = [1{type_str}, 2{type_str}, 3{type_str}, 4{type_str}, 5{type_str}];
                    return array[{index}];
                }}
            '''), type(index+1))

        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                {type_str}[5] array = [1{type_str}, 2{type_str}, 3{type_str}, 4{type_str}, 5{type_str}];
                array[1] = 42{type_str};
                return array[2] + array[1];
            }}
        '''), type(42 + 3))
