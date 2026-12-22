import st
import st_interpret
import toy_to_st
import ctypes


def test_assignment():
    s = toy_to_st.try_parse_statement(toy_to_st.SrcCursor('x = 0;'), [])
    assert isinstance(s, st.Assignment)
    assert s.dst_expression == st.VariableReference('x')
    assert isinstance(s.value_expression, st.NumericLiteral) and s.value_expression.value.value == 0


def test_variable_declaration():
    s = toy_to_st.try_parse_statement(toy_to_st.SrcCursor('i32s x = 0;'), [])
    assert isinstance(s, st.VariableDefinition)
    assert s.type == ctypes.c_int32
    assert s.name == 'x'
    assert isinstance(s.value_expression, st.NumericLiteral) and s.value_expression.value.value == 0


def test_function_call():
    s = toy_to_st.try_parse_expression(toy_to_st.SrcCursor('f()'), [])
    assert isinstance(s, st.FunctionCall)
    assert s.name == 'f'
    assert s.arguments == tuple()

    s = toy_to_st.try_parse_expression(toy_to_st.SrcCursor('f(x)'), [])
    assert isinstance(s, st.FunctionCall)
    assert s.name == 'f'
    assert s.arguments == (st.VariableReference('x'),)

    s = toy_to_st.try_parse_expression(toy_to_st.SrcCursor('f(0, 2)'), [])
    assert isinstance(s, st.FunctionCall)
    assert s.name == 'f'
    assert [a.value.value for a in s.arguments] == [  # type: ignore
        0, 2
    ]


def test_inner_scopes():
    function = toy_to_st.try_parse_function(toy_to_st.SrcCursor("""
    i32s f() {
        i32s i = 1;
        i32s result = i;

        {
            result = result + i;
            i32s i = 2;
            result = result + i;

            {
                result = result + i;
                i32s i = 3;
                result = result + i;
            }

            result = result + i;
        }

        result = result + i;

        return result;
    }
    """), [])

    result = st_interpret.interpret_ast(st.AST(functions=[function]), 'f')
    assert result is not None
    assert result.value == (1+1+2+2+3+2+1)


def test_do_while():
    function = toy_to_st.try_parse_function(toy_to_st.SrcCursor("""
    i32s f() {
        i32s i = 0;
        do {
            i = i + 2;
        } while (i < 5);
        return i;
    }
    """), [])

    result = st_interpret.interpret_ast(st.AST(functions=[function]), 'f')
    assert result is not None
    assert result.value == (0+2+2+2)


def test_break_from_loop_middle():
    function = toy_to_st.try_parse_function(toy_to_st.SrcCursor("""
    i32s f() {
        i32s i = 1;
        i32s l = 0;
        while (1) {
            if (l == 0) {
                i = 40;
            }
            if (l == 1) {
                return i;
            }
            l = l + 1;
            i = i + 2;
        }
        return 0;
    }
    """), [])

    result = st_interpret.interpret_ast(st.AST(functions=[function]), 'f')
    assert result is not None
    assert result.value == 42


def test_continue_in_while_loop():
    function = toy_to_st.try_parse_function(toy_to_st.SrcCursor("""
    i32s f() {
        i32s i = 0;
        i32s l = 0;
        while (l < 2) {
            if (l == 0) {
                l = l + 1;
                i = i + 1;
                continue;
            }

            if (l == 1) {
                l = l + 2;
                i = i + 2;
                continue;
            }
        }
        return i;
    }
    """), [])

    result = st_interpret.interpret_ast(st.AST(functions=[function]), 'f')
    assert result is not None
    assert result.value == 3


def test_while_loop_else():
    function = toy_to_st.try_parse_function(toy_to_st.SrcCursor("""
    i32s f() {
        i32s i = 0;
        while (i < 2) {
            i = i + 1;

            if (i == 3) {
                break;
            }
        }
        else {
            i = i + 40;
        }

        return i;
    }
    """), [])

    result = st_interpret.interpret_ast(st.AST(functions=[function]), 'f')
    assert result is not None
    assert result.value == 42


def test_if_else_inside_do_while_loop():
    function = toy_to_st.try_parse_function(toy_to_st.SrcCursor("""
    i32s f() {
        i32s i = 0;
        do {
            if (i == 0) {
                i = i + 4;
            }
            else {
                break;
            }

            i = i + 2;
        } while(1);

        i = i + 2;

        return i;
    }
    """), [])

    result = st_interpret.interpret_ast(st.AST(functions=[function]), 'f')
    assert result is not None
    assert result.value == 8


def test_array():
    function = toy_to_st.try_parse_function(toy_to_st.SrcCursor("""
    i32s f() {
        i32s[5] a = [4, 5, 6, 7, 8];
        a[1] = 42;
        return a[1] + a[2];
    }
    """), [])

    result = st_interpret.interpret_ast(st.AST(functions=[function]), 'f')
    assert result is not None
    assert result.value == 42 + 6
