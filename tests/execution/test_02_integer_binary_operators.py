import ctypes
from execution.conftest import Backend, assert_ctypes_are_equal


def test_integer_addition(backend: Backend):
    for type, type_str in (
        (ctypes.c_int64, 'i64s'), (ctypes.c_uint64, 'i64u'),
        (ctypes.c_int32, 'i32s'), (ctypes.c_uint32, 'i32u'),
        (ctypes.c_int16, 'i16s'), (ctypes.c_uint16, 'i16u'),
        (ctypes.c_int8, 'i8s'), (ctypes.c_uint8, 'i8u'),
    ):
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                {type_str} x = 5{type_str};
                return 3{type_str} + x;
            }}
        '''), type(8))


def test_integer_subtraction(backend: Backend):
    for type, type_str in (
        (ctypes.c_int64, 'i64s'), (ctypes.c_uint64, 'i64u'),
        (ctypes.c_int32, 'i32s'), (ctypes.c_uint32, 'i32u'),
        (ctypes.c_int16, 'i16s'), (ctypes.c_uint16, 'i16u'),
        (ctypes.c_int8, 'i8s'), (ctypes.c_uint8, 'i8u'),
    ):
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                {type_str} x = 5{type_str};
                return 3{type_str} - x;
            }}
        '''), type(-2))


def test_integer_addition_subtraction_wrap(backend: Backend):
    for type, type_str, min_v, max_v in (
        (ctypes.c_int64, 'i64s', -(1 << 63), (1 << 63) - 1),
        (ctypes.c_uint64, 'i64u', 0, (1 << 64) - 1),
        (ctypes.c_int32, 'i32s', -(1 << 31), (1 << 31) - 1),
        (ctypes.c_uint32, 'i32u', 0, (1 << 32) - 1),
        (ctypes.c_int16, 'i16s', -(1 << 15), (1 << 15) - 1),
        (ctypes.c_uint16, 'i16u', 0, (1 << 16) - 1),
        (ctypes.c_int8, 'i8s', -(1 << 8), (1 << 8) - 1),
        (ctypes.c_uint8, 'i8u', 0, (1 << 8) - 1),
    ):
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                return {max_v}{type_str} + 1{type_str};
            }}
        '''), type(min_v))

        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                return {min_v}{type_str} - 1{type_str};
            }}
        '''), type(max_v))


def test_integer_multiplication(backend: Backend):
    for type, type_str in (
        (ctypes.c_int64, 'i64s'), (ctypes.c_uint64, 'i64u'),
        (ctypes.c_int32, 'i32s'), (ctypes.c_uint32, 'i32u'),
        (ctypes.c_int16, 'i16s'), (ctypes.c_uint16, 'i16u'),
        (ctypes.c_int8, 'i8s'), (ctypes.c_uint8, 'i8u'),
    ):
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                return 2{type_str} * 3{type_str};
            }}
        '''), type(6))


def test_integer_division(backend: Backend):
    for type, type_str in (
        (ctypes.c_int64, 'i64s'), (ctypes.c_uint64, 'i64u'),
        (ctypes.c_int32, 'i32s'), (ctypes.c_uint32, 'i32u'),
        (ctypes.c_int16, 'i16s'), (ctypes.c_uint16, 'i16u'),
        (ctypes.c_int8, 'i8s'), (ctypes.c_uint8, 'i8u'),
    ):
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                return 21{type_str} / 7{type_str};
            }}
        '''), type(3))


def test_integer_logical_or(backend: Backend):
    for type, type_str in (
        (ctypes.c_int64, 'i64s'), (ctypes.c_uint64, 'i64u'),
        (ctypes.c_int32, 'i32s'), (ctypes.c_uint32, 'i32u'),
        (ctypes.c_int16, 'i16s'), (ctypes.c_uint16, 'i16u'),
        (ctypes.c_int8, 'i8s'), (ctypes.c_uint8, 'i8u'),
    ):
        # true true
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                return (1{type_str} > 0{type_str}) || (2{type_str} > 1{type_str});
            }}
        '''), type(1))

        # false false
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                return (1{type_str} > 1{type_str}) || (0{type_str} > 0{type_str});
            }}
        '''), type(0))

        # true false
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                return (1{type_str} > 0{type_str}) || (0{type_str} > 0{type_str});
            }}
        '''), type(1))

        # false true
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                return (1{type_str} > 1{type_str}) || (1{type_str} > 0{type_str});
            }}
        '''), type(1))

        # Проверяем что второй операнд не вычисляется
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} f() {{
                return 0{type_str}/0{type_str};
            }}

            {type_str} main() {{
                return (1{type_str} > 0{type_str}) || (f() > 0{type_str});
            }}
        '''), type(1))


def test_integer_logical_and(backend: Backend):
    for type, type_str in (
        (ctypes.c_int64, 'i64s'), (ctypes.c_uint64, 'i64u'),
        (ctypes.c_int32, 'i32s'), (ctypes.c_uint32, 'i32u'),
        (ctypes.c_int16, 'i16s'), (ctypes.c_uint16, 'i16u'),
        (ctypes.c_int8, 'i8s'), (ctypes.c_uint8, 'i8u'),
    ):
        # true true
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                return (1{type_str} > 0{type_str}) && (2{type_str} > 1{type_str});
            }}
        '''), type(1))

        # false false
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                return (1{type_str} > 1{type_str}) && (0{type_str} > 0{type_str});
            }}
        '''), type(0))

        # true false
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                return (1{type_str} > 0{type_str}) && (0{type_str} > 0{type_str});
            }}
        '''), type(0))

        # false true
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} main() {{
                return (1{type_str} > 1{type_str}) && (1{type_str} > 0{type_str});
            }}
        '''), type(0))

        # Проверяем что второй операнд не вычисляется
        assert_ctypes_are_equal(backend.run('main', f'''
            {type_str} f() {{
                return 0{type_str}/0{type_str};
            }}

            {type_str} main() {{
                return (0{type_str} > 0{type_str}) && (f() == 0{type_str});
            }}
        '''), type(0))
