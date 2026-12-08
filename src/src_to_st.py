import string
import st


class ParsingException(Exception):
    ...


def try_parse_identifier(chars: list[str]):
    name = str()
    for ch in chars:
        if ch in string.ascii_letters + string.digits + '_':
            name += ch
        else:
            break
    if len(name) == 0:
        raise ParsingException(f'Expected identifier, got "{''.join(chars[:15])}..."')
    return name, chars[len(name):]


def try_skip_whitespaces(chars: list[str], /, allow_empty: bool):
    skipped = 0
    for ch in chars:
        if ch in string.whitespace:
            skipped += 1
        else:
            break
    if not allow_empty and skipped == 0:
        raise ParsingException()
    return chars[skipped:]


def try_parse_expression(chars: list[str]) -> tuple[st.Expression, list[str]]:
    chars = try_skip_whitespaces(chars, allow_empty=True)

    minus_sign = chars[0] == '-'
    if minus_sign:
        chars = chars[1:]

    digits_count = 0
    for ch in chars:
        if ch in string.digits:
            digits_count += 1
        else:
            break

    if digits_count > 0:
        value = int(''.join(chars[:digits_count]))
        if minus_sign:
            value = -value
        expression = st.Literal(value)
        chars = chars[digits_count:]
    elif chars[0] == '(':
        chars = chars[1:]
        expression, chars = try_parse_expression(chars)
        chars = try_skip_whitespaces(chars, allow_empty=True)
        assert chars[0] == ')'
        chars = chars[1:]
    else:
        id, chars = try_parse_identifier(chars)
        if chars[0] == '(':
            chars = chars[1:]

            args = list[st.Expression]()
            first = True
            while True:
                chars = try_skip_whitespaces(chars, allow_empty=True)
                if chars[0] == ')':
                    break

                if first:
                    first = False
                else:
                    assert chars[0] == ',', chars[:5]
                    chars = chars[1:]
                    chars = try_skip_whitespaces(chars, allow_empty=True)

                exp, chars = try_parse_expression(chars)
                args.append(exp)
                chars = try_skip_whitespaces(chars, allow_empty=True)

            chars = chars[1:]
            expression = st.FunctionCall(name=id, arguments=tuple(args))
        else:
            expression = st.VariableReference(name=id)

    possible_chars = try_skip_whitespaces(chars, allow_empty=True)
    op = None
    if ''.join(possible_chars[:2]) in ('==', '>>', '<<'):
        op = ''.join(possible_chars[:2])
        chars = possible_chars[2:]
    elif (possible_chars and possible_chars[0] in ('+', '-', '*', '/', '>', '<', '&', '|')):
        op = possible_chars[0]
        chars = possible_chars[1:]

    if op:
        chars = try_skip_whitespaces(chars, allow_empty=True)
        right, chars = try_parse_expression(chars)
        expression = st.BinaryOp(left=expression, right=right, op=op)

    return expression, chars


def try_parse_statement(chars: list[str]) -> tuple[st.Statement, list[str]]:
    initial_chars = chars

    try:
        chars = try_skip_whitespaces(chars, allow_empty=True)

        if chars[0] == '{':
            body, chars = try_parse_statements_body(chars)
            return st.Scope(body=body), chars

        first_id, chars = try_parse_identifier(chars=chars)
        chars = try_skip_whitespaces(chars, allow_empty=True)

        if first_id == 'if':
            assert chars[0] == '('
            chars = chars[1:]
            expression, chars = try_parse_expression(chars)
            chars = try_skip_whitespaces(chars, allow_empty=True)
            assert chars[0] == ')', chars[0]
            chars = chars[1:]

            true_body, chars = try_parse_statements_body(chars)

            chars = try_skip_whitespaces(chars, allow_empty=True)

            has_else = False
            false_body = []

            try:
                next_id, next_chars = try_parse_identifier(chars)
                if next_id == 'else':
                    chars = next_chars
                    has_else = True
            except ParsingException:
                ...

            if has_else:
                false_body, chars = try_parse_statements_body(chars)

            return st.Conditional(expression=expression, true_body=true_body, false_body=false_body), chars

        if first_id == 'while':
            assert chars[0] == '('
            chars = chars[1:]
            expression, chars = try_parse_expression(chars)
            chars = try_skip_whitespaces(chars, allow_empty=True)
            assert chars[0] == ')', chars[0]
            chars = chars[1:]

            body, chars = try_parse_statements_body(chars)

            chars = try_skip_whitespaces(chars, allow_empty=True)

            has_else = False
            false_body = []

            try:
                next_id, next_chars = try_parse_identifier(chars)
                if next_id == 'else':
                    chars = next_chars
                    has_else = True
            except ParsingException:
                ...

            if has_else:
                false_body, chars = try_parse_statements_body(chars)

            return st.WhileLoop(expression=expression, body=body, false_body=false_body), chars

        if first_id == 'do':
            body, chars = try_parse_statements_body(chars)
            chars = try_skip_whitespaces(chars, allow_empty=True)

            id, chars = try_parse_identifier(chars=chars)
            assert id == 'while'
            chars = try_skip_whitespaces(chars, allow_empty=True)
            assert chars[0] == '('
            chars = chars[1:]
            expression, chars = try_parse_expression(chars)

            chars = try_skip_whitespaces(chars, allow_empty=True)
            assert chars[0] == ')', chars[0]
            chars = chars[1:]

            chars = try_skip_whitespaces(chars, allow_empty=True)
            assert chars[0] == ';', chars[0]
            chars = chars[1:]

            return st.DoWhileLoop(body=body, expression=expression), chars

        if first_id == 'break':
            chars = try_skip_whitespaces(chars, allow_empty=True)
            assert chars[0] == ';', chars[0]
            chars = chars[1:]

            return st.LoopBreak(), chars

        if first_id == 'continue':
            chars = try_skip_whitespaces(chars, allow_empty=True)
            assert chars[0] == ';', chars[0]
            chars = chars[1:]

            return st.LoopContinue(), chars

        if first_id == 'return':
            expression, chars = try_parse_expression(chars)
            chars = try_skip_whitespaces(chars, allow_empty=True)
            assert chars[0] == ';', chars[0]
            chars = chars[1:]
            return st.Return(expression=expression), chars

        if chars[0] == '=':
            chars = chars[1:]
            chars = try_skip_whitespaces(chars, allow_empty=True)

            expression, chars = try_parse_expression(chars)
            chars = try_skip_whitespaces(chars, allow_empty=True)
            if chars[0] != ';':
                raise ParsingException()
            chars = chars[1:]

            return st.Assignment(name=first_id, expression=expression), chars

        else:
            name, chars = try_parse_identifier(chars=chars)
            chars = try_skip_whitespaces(chars, allow_empty=True)
            if chars[0] != '=':
                raise ParsingException(f'Expected "=", got "{''.join(chars[:5])}..."')
            chars = chars[1:]
            chars = try_skip_whitespaces(chars, allow_empty=True)
            expression, chars = try_parse_expression(chars)
            chars = try_skip_whitespaces(chars, allow_empty=True)
            if chars[0] != ';':
                raise ParsingException()
            chars = chars[1:]

            return st.VariableDeclaration(type=first_id, name=name, expression=expression), chars

    except ParsingException:
        expression, chars = try_parse_expression(initial_chars)
        assert chars[0] == ';', chars[:20]
        chars = chars[1:]
        return expression, chars


def try_parse_statements_body(chars: list[str]):
    chars = try_skip_whitespaces(chars, allow_empty=True)
    if chars[0] != '{':
        raise ParsingException(f'expected "|", got "{''.join(chars[:5])}..."')
    chars = chars[1:]
    chars = try_skip_whitespaces(chars, allow_empty=True)

    body = list[st.Statement]()
    while chars[0] != '}':
        statement, chars = try_parse_statement(chars)
        body.append(statement)
        chars = try_skip_whitespaces(chars, allow_empty=True)

    chars = chars[1:]
    return body, chars


def try_parse_function(chars: list[str]):
    chars = try_skip_whitespaces(chars, allow_empty=True)
    function_return_type, chars = try_parse_identifier(chars)
    chars = try_skip_whitespaces(chars, allow_empty=False)
    function_name, chars = try_parse_identifier(chars)
    chars = try_skip_whitespaces(chars, allow_empty=True)

    if chars[0] != '(':
        raise ParsingException()

    chars = chars[1:]
    chars = try_skip_whitespaces(chars, allow_empty=True)

    parameters = list[st.ParameterNameAndType]()
    first = True

    while chars[0] != ')':
        if first:
            first = False
        else:
            if chars[0] != ',':
                raise ParsingException()
            chars = chars[1:]
            chars = try_skip_whitespaces(chars, allow_empty=True)

        type, chars = try_parse_identifier(chars)
        chars = try_skip_whitespaces(chars, allow_empty=False)

        name, chars = try_parse_identifier(chars)
        chars = try_skip_whitespaces(chars, allow_empty=True)

        parameters.append(st.ParameterNameAndType(name=name, type=type))

    chars = chars[1:]

    body, chars = try_parse_statements_body(chars)

    return st.Function(name=function_name, return_type=function_return_type, parameters=parameters, body=body), chars


def parse_ast(chars: list[str]):
    functions = list[st.Function]()
    while True:
        chars = try_skip_whitespaces(chars, allow_empty=True)
        if len(chars) == 0:
            break
        function, chars = try_parse_function(chars)
        functions.append(function)
    return st.AST(functions=functions)
