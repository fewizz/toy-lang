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


def test_struct_with_nested_struct(backend: Backend):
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


A = ('''
    struct A {
        i8s f0;
        i16s[3] f1;
        i32s f2;
    }
''')


def test_struct_with_nested_array(backend: Backend):
    assert_ctypes_are_equal(backend.run('main', f'''
        i32s main() {{
            A a = A(1i8s, [2i16s, 3i16s, 4i16s], 5i32s);
            return (i32s) a.f0;
        }}
        {A}
    '''), ctypes.c_int(1))

    assert_ctypes_are_equal(backend.run('main', f'''
        i32s main() {{
            A a = A(1i8s, [2i16s, 3i16s, 4i16s], 5i32s);
            return (i32s) (a.f1[0] + a.f1[1] + a.f1[2]);
        }}
        {A}
    '''), ctypes.c_int(2 + 3 + 4))

    assert_ctypes_are_equal(backend.run('main', f'''
        i32s main() {{
            A a = A(1i8s, [2i16s, 3i16s, 4i16s], 5i32s);
            return
                ((i32s) a.f0) +
                ((i32s) (a.f1[0] + a.f1[1] + a.f1[2])) +
                ((i32s) /*same type, cast should be skipped*/ a.f2);
        }}
        {A}
    '''), ctypes.c_int(1 + 2 + 3 + 4 + 5))
