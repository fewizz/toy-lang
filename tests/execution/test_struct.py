import ctypes
from execution.conftest import Backend, assert_ctypes_are_equal


S = ('''
    struct S {
        i32s v0;
        i64u v1;
    }
''')

D = ('''
    struct D {
        i32s f0;
        S s;
    }
''')


def test_struct(backend: Backend):
    assert_ctypes_are_equal(backend.run('main', f'''
        i32s main() {{
            S s = S(1i32s, 2i64u);
            return s.v0;
        }}
        {S}
    '''), ctypes.c_int(1))

    assert_ctypes_are_equal(backend.run('main', f'''
        i32s main() {{
            S s = S(1i32s, 2i64u);
            return s.v0 + (i32s) s.v1;
        }}
        {S}
    '''), ctypes.c_int(3))

    assert_ctypes_are_equal(backend.run('main', f'''
        i32s main() {{
            S s = S(1i32s, 2i64u);
            i32s a = s.v0;
            s.v0 = 42;
            return a + s.v0 + (i32s) s.v1;  // 1 + 42 + 2 == 45
        }}
        {S}
    '''), ctypes.c_int(45))

    assert_ctypes_are_equal(backend.run('main', f'''
        i32s main() {{
            S s = S(1i32s, 2i64u);
            i32s a = s.v0;
            s.v0 = 42;
            return a + s.v0 + (i32s) s.v1;  // 1 + 42 + 2 == 45
        }}
        {S}
    '''), ctypes.c_int(45))


def test_nested_struct(backend: Backend):
    assert_ctypes_are_equal(backend.run('main', f'''
        i32s main() {{
            S s = S(1, 2i64u);
            D d = D(3, s);
            return d.s.v0;
        }}
        {S}
        {D}
    '''), ctypes.c_int(1))

    assert_ctypes_are_equal(backend.run('main', f'''
        i32s main() {{
            S s = S(1, 2i64u);
            D d = D(3, s);
            d.s = S(5, 6i64u);
            return d.s.v0;
        }}
        {S}
        {D}
    '''), ctypes.c_int(5))
