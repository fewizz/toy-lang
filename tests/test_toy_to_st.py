import st
import ctypes
import toy_to_st


def test_operator_precedence_add_sub_mul_div():
    expr = toy_to_st.parse_expression(toy_to_st.SrcCursor('''
        1 + 2 * 3 * 4 + 5 / 6 - 7 + 8
    '''), structs=[])

    # ((((1 + ((2 * 3) * 4)) + (5 / 6)) - 7) + 8)
    assert expr == (
        st.BinaryOp(
            left=st.BinaryOp(
                left=st.BinaryOp(
                    left=st.BinaryOp(
                        left=st.NumericLiteral(value=ctypes.c_int(1)),
                        op='+',
                        right=st.BinaryOp(
                            left=st.BinaryOp(
                                left=st.NumericLiteral(value=ctypes.c_int(2)),
                                op='*',
                                right=st.NumericLiteral(value=ctypes.c_int(3))
                            ),
                            op='*',
                            right=st.NumericLiteral(value=ctypes.c_int(4))
                        )
                    ),
                    op='+',
                    right=st.BinaryOp(
                        left=st.NumericLiteral(value=ctypes.c_int(5)),
                        op='/',
                        right=st.NumericLiteral(value=ctypes.c_int(6))
                    )
                ),
                op='-',
                right=st.NumericLiteral(value=ctypes.c_int(7))
            ),
            op='+',
            right=st.NumericLiteral(value=ctypes.c_int(8))
        )
    )


def test_operator_precedence_casts():
    expr = toy_to_st.parse_expression(toy_to_st.SrcCursor('''
        ((i32s) 1i8s) + ((i32s) (2i16s + 3i16s + 4i16s)) + ((i32s) 5i64u)
    '''), structs=[])

    assert expr == st.BinaryOp(
        left=st.BinaryOp(
            left=st.Cast(
                expression=st.NumericLiteral(value=ctypes.c_byte(1)),
                dst_type=st.BuiltinType(ctype=ctypes.c_int)
            ),
            op='+',
            right=st.Cast(
                expression=st.BinaryOp(
                    left=st.BinaryOp(
                        left=st.NumericLiteral(value=ctypes.c_short(2)),
                        op='+',
                        right=st.NumericLiteral(value=ctypes.c_short(3))
                    ),
                    op='+',
                    right=st.NumericLiteral(value=ctypes.c_short(4))
                ),
                dst_type=st.BuiltinType(ctype=ctypes.c_int)
            )
        ),
        op='+',
        right=st.Cast(
            expression=st.NumericLiteral(value=ctypes.c_ulong(5)),
            dst_type=st.BuiltinType(ctype=ctypes.c_int)
        )
    )
