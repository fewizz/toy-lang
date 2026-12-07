import st
import st_interpret
import src_to_st


def test_assignment():
    s, _ = src_to_st.try_parse_statement(list('x = 0;'))
    assert isinstance(s, st.Assignment)
    assert s.name == 'x'
    assert s.expression == st.Literal(value=0)


def test_variable_declaration():
    s, _ = src_to_st.try_parse_statement(list('int x = 0;'))
    assert isinstance(s, st.VariableDeclaration)
    assert s.type == 'int'
    assert s.name == 'x'
    assert s.expression == st.Literal(value=0)


def test_function_call():
    s, _ = src_to_st.try_parse_expression(list('f()'))
    assert isinstance(s, st.FunctionCall)
    assert s.name == 'f'
    assert s.arguments == tuple()

    s, _ = src_to_st.try_parse_expression(list('f(x)'))
    assert isinstance(s, st.FunctionCall)
    assert s.name == 'f'
    assert s.arguments == (st.VariableReference('x'),)

    s, _ = src_to_st.try_parse_expression(list('f(0, 2)'))
    assert isinstance(s, st.FunctionCall)
    assert s.name == 'f'
    assert s.arguments == (st.Literal(0), st.Literal(2))


def test_inner_scopes():
    function, _ = src_to_st.try_parse_function(list("""
    int f() {
        int i = 1;
        int result = i;

        {
            result = result + i;
            int i = 2;
            result = result + i;

            {
                result = result + i;
                int i = 3;
                result = result + i;
            }

            result = result + i;
        }

        result = result + i;

        return result;
    }
    """))

    result = st_interpret.interpret_function(st.AST(functions=[function]), 'f')
    assert result == (1+1+2+2+3+2+1)


def test_do_while():
    function, _ = src_to_st.try_parse_function(list("""
    int f() {
        int i = 0;
        do {
            i = i + 2;
        } while (i < 5);
        return i;
    }
    """))

    result = st_interpret.interpret_function(st.AST(functions=[function]), 'f')
    assert result == (0+2+2+2)


def test_break_from_loop_middle():
    function, _ = src_to_st.try_parse_function(list("""
    int f() {
        int i = 1;
        int l = 0;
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
    """))

    result = st_interpret.interpret_function(st.AST(functions=[function]), 'f')
    assert result == 42


def test_continue_in_while_loop():
    function, _ = src_to_st.try_parse_function(list("""
    int f() {
        int i = 0;
        int l = 0;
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
    """))

    result = st_interpret.interpret_function(st.AST(functions=[function]), 'f')
    assert result == 3


def test_while_loop_else():
    function, _ = src_to_st.try_parse_function(list("""
    int f() {
        int i = 0;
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
    """))

    result = st_interpret.interpret_function(st.AST(functions=[function]), 'f')
    assert result == 42
