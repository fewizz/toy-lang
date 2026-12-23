import st
import ctypes
import toy_to_st


def test_operator_precedence_add_mul_div_():
    expr = toy_to_st.try_parse_expression(toy_to_st.SrcCursor('''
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
