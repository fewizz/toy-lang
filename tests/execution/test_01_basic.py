import ctypes
from execution.conftest import Backend, assert_ctypes_are_equal


def test_return_integer(backend: Backend):
    for type, type_str in (
        (ctypes.c_int64, 'i64s'), (ctypes.c_uint64, 'i64u'),
        (ctypes.c_int32, 'i32s'), (ctypes.c_uint32, 'i32u'),
        (ctypes.c_int16, 'i16s'), (ctypes.c_uint16, 'i16u'),
        (ctypes.c_int8, 'i8s'), (ctypes.c_uint8, 'i8u'),
    ):
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                return 42{type_str};
            }}
        '''), type(42))


def test_int_parameter(backend: Backend):
    for type, type_str in (
        (ctypes.c_int64, 'i64s'), (ctypes.c_uint64, 'i64u'),
        (ctypes.c_int32, 'i32s'), (ctypes.c_uint32, 'i32u'),
        (ctypes.c_int16, 'i16s'), (ctypes.c_uint16, 'i16u'),
        (ctypes.c_int8, 'i8s'), (ctypes.c_uint8, 'i8u'),
    ):
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main({type_str} i) {{
                return i + 1{type_str};
            }}
        ''', args=[type(42)]), type(43))


def test_assignment(backend: Backend):
    for type, type_str in (
        (ctypes.c_int64, 'i64s'), (ctypes.c_uint64, 'i64u'),
        (ctypes.c_int32, 'i32s'), (ctypes.c_uint32, 'i32u'),
        (ctypes.c_int16, 'i16s'), (ctypes.c_uint16, 'i16u'),
        (ctypes.c_int8, 'i8s'), (ctypes.c_uint8, 'i8u'),
    ):
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                {type_str} a = 2{type_str};
                {type_str} b = 1{type_str};
                a = 1{type_str};
                return a;
            }}
        '''), type(1))


def test_var_shadowing(backend: Backend):
    for type, type_str in (
        (ctypes.c_int64, 'i64s'), (ctypes.c_uint64, 'i64u'),
        (ctypes.c_int32, 'i32s'), (ctypes.c_uint32, 'i32u'),
        (ctypes.c_int16, 'i16s'), (ctypes.c_uint16, 'i16u'),
        (ctypes.c_int8, 'i8s'), (ctypes.c_uint8, 'i8u'),
    ):
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                {type_str} a = 2{type_str};
                a = 3{type_str};
                {{
                    {type_str} a = 4{type_str};
                    {{
                        {type_str} a = 5{type_str};
                        a = 6{type_str};
                    }}
                }}
                a = a + 10{type_str};
                return a;
            }}
        '''), type(3 + 10))


def test_return_from_multiple_scopes(backend: Backend):
    for type, type_str in (
        (ctypes.c_int64, 'i64s'), (ctypes.c_uint64, 'i64u'),
        (ctypes.c_int32, 'i32s'), (ctypes.c_uint32, 'i32u'),
        (ctypes.c_int16, 'i16s'), (ctypes.c_uint16, 'i16u'),
        (ctypes.c_int8, 'i8s'), (ctypes.c_uint8, 'i8u'),
    ):
        for i, result in ((0, 2), (1, 3), (2, 5)):
            assert_ctypes_are_equal(backend.run('main', f'''
                {type_str} main({type_str} i) {{
                    {type_str} a = 1{type_str};
                    a = 2{type_str};
                    {{
                        {type_str} a = 3{type_str};
                        {{
                            {type_str} a = 4{type_str};
                            a = 5{type_str};
                            if (i == 2{type_str}) {{
                                return a;
                            }}
                        }}
                        if (i == 1{type_str}) {{
                            return a;
                        }}
                    }}
                    return a;
                }}
            ''', args=[type(i)]), type(result))
