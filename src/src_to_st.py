import string
import st
from dataclasses import dataclass


class ParsingException(Exception):
    ...


@dataclass
class SrcCursor():
    chars: list[str]

    def try_skip_whitespaces(self, /, allow_empty: bool):
        skipped = 0
        for ch in self.chars:
            if ch in string.whitespace:
                skipped += 1
            else:
                break
        if not allow_empty and skipped == 0:
            raise ParsingException()
        self.chars = self.chars[skipped:]

    def try_parse_identifier(self):
        name = str()
        for ch in self.chars:
            if ch in string.ascii_letters + string.digits + '_':
                name += ch
            else:
                break
        if len(name) == 0:
            raise ParsingException(f'Expected identifier, got "{''.join(self.chars[:15])}..."')
        self.chars = self.chars[len(name):]
        return name

    def skip_n_chars(self, n: int):
        self.chars = self.chars[n:]


def try_parse_expression(cursor: SrcCursor) -> st.Expression:
    cursor.try_skip_whitespaces(allow_empty=True)

    minus_sign = cursor.chars[0] == '-'
    if minus_sign:
        cursor.skip_n_chars(1)

    digits_count = 0
    for ch in cursor.chars:
        if ch in string.digits:
            digits_count += 1
        else:
            break

    if digits_count > 0:
        value = int(''.join(cursor.chars[:digits_count]))
        if minus_sign:
            value = -value
        expression = st.Literal(value)
        cursor.skip_n_chars(digits_count)
    elif cursor.chars[0] == '(':
        cursor.skip_n_chars(1)
        expression = try_parse_expression(cursor)
        cursor.try_skip_whitespaces(allow_empty=True)
        assert cursor.chars[0] == ')'
        cursor.skip_n_chars(1)
    else:
        id = cursor.try_parse_identifier()
        if cursor.chars[0] == '(':
            cursor.skip_n_chars(1)

            args = list[st.Expression]()
            first = True
            while True:
                cursor.try_skip_whitespaces(allow_empty=True)
                if cursor.chars[0] == ')':
                    break

                if first:
                    first = False
                else:
                    assert cursor.chars[0] == ',', cursor.chars[:5]
                    cursor.skip_n_chars(1)
                    cursor.try_skip_whitespaces(allow_empty=True)

                exp = try_parse_expression(cursor)
                args.append(exp)
                cursor.try_skip_whitespaces(allow_empty=True)

            cursor.skip_n_chars(1)
            expression = st.FunctionCall(name=id, arguments=tuple(args))
        else:
            expression = st.VariableReference(name=id)

    possible_cursor = SrcCursor(cursor.chars)
    possible_cursor.try_skip_whitespaces(allow_empty=True)
    op = None
    if ''.join(possible_cursor.chars[:2]) in ('==', '>>', '<<'):
        op = ''.join(possible_cursor.chars[:2])
        possible_cursor.skip_n_chars(2)
        cursor.chars = possible_cursor.chars
    elif (possible_cursor.chars and possible_cursor.chars[0] in ('+', '-', '*', '/', '>', '<', '&', '|')):
        op = possible_cursor.chars[0]
        possible_cursor.skip_n_chars(1)
        cursor.chars = possible_cursor.chars

    if op:
        cursor.try_skip_whitespaces(allow_empty=True)
        right = try_parse_expression(cursor)
        expression = st.BinaryOp(left=expression, right=right, op=op)

    return expression


def try_parse_statement(cursor: SrcCursor) -> st.Statement:
    initial_chars = SrcCursor(cursor.chars)

    try:
        cursor.try_skip_whitespaces(allow_empty=True)

        if cursor.chars[0] == '{':
            body = try_parse_statements_body(cursor)
            return st.Scope(body=body)

        first_id = cursor.try_parse_identifier()
        cursor.try_skip_whitespaces(allow_empty=True)

        if first_id == 'if':
            assert cursor.chars[0] == '('
            cursor.skip_n_chars(1)
            expression = try_parse_expression(cursor)
            cursor.try_skip_whitespaces(allow_empty=True)
            assert cursor.chars[0] == ')', cursor.chars[0]
            cursor.skip_n_chars(1)

            true_body = try_parse_statements_body(cursor)

            cursor.try_skip_whitespaces(allow_empty=True)

            has_else = False
            false_body = []

            try:
                next_cursor = SrcCursor(cursor.chars)
                next_id = next_cursor.try_parse_identifier()
                if next_id == 'else':
                    cursor.chars = next_cursor.chars
                    has_else = True
            except ParsingException:
                ...

            if has_else:
                false_body = try_parse_statements_body(cursor)

            return st.Conditional(expression=expression, true_body=true_body, false_body=false_body)

        if first_id == 'while':
            assert cursor.chars[0] == '('
            cursor.skip_n_chars(1)
            expression = try_parse_expression(cursor)
            cursor.try_skip_whitespaces(allow_empty=True)
            assert cursor.chars[0] == ')', cursor.chars[0]
            cursor.skip_n_chars(1)

            body = try_parse_statements_body(cursor)

            cursor.try_skip_whitespaces(allow_empty=True)

            has_else = False
            false_body = []

            try:
                next_cursor = SrcCursor(cursor.chars)
                next_id = next_cursor.try_parse_identifier()
                if next_id == 'else':
                    cursor.chars = next_cursor.chars
                    has_else = True
            except ParsingException:
                ...

            if has_else:
                false_body = try_parse_statements_body(cursor)

            return st.WhileLoop(expression=expression, body=body, false_body=false_body)

        if first_id == 'do':
            body = try_parse_statements_body(cursor)
            cursor.try_skip_whitespaces(allow_empty=True)

            id = cursor.try_parse_identifier()
            assert id == 'while'
            cursor.try_skip_whitespaces(allow_empty=True)
            assert cursor.chars[0] == '('
            cursor.skip_n_chars(1)
            expression = try_parse_expression(cursor)

            cursor.try_skip_whitespaces(allow_empty=True)
            assert cursor.chars[0] == ')', cursor.chars[0]
            cursor.skip_n_chars(1)

            cursor.try_skip_whitespaces(allow_empty=True)
            assert cursor.chars[0] == ';', cursor.chars[0]
            cursor.skip_n_chars(1)

            return st.DoWhileLoop(body=body, expression=expression)

        if first_id == 'break':
            cursor.try_skip_whitespaces(allow_empty=True)
            assert cursor.chars[0] == ';', cursor.chars[0]
            cursor.skip_n_chars(1)

            return st.LoopBreak()

        if first_id == 'continue':
            cursor.try_skip_whitespaces(allow_empty=True)
            assert cursor.chars[0] == ';', cursor.chars[0]
            cursor.skip_n_chars(1)

            return st.LoopContinue()

        if first_id == 'return':
            expression = try_parse_expression(cursor)
            cursor.try_skip_whitespaces(allow_empty=True)
            assert cursor.chars[0] == ';', cursor.chars[0]
            cursor.skip_n_chars(1)
            return st.Return(expression=expression)

        if cursor.chars[0] == '=':
            cursor.skip_n_chars(1)
            cursor.try_skip_whitespaces(allow_empty=True)

            expression = try_parse_expression(cursor)
            cursor.try_skip_whitespaces(allow_empty=True)
            if cursor.chars[0] != ';':
                raise ParsingException()
            cursor.skip_n_chars(1)

            return st.Assignment(name=first_id, expression=expression)

        else:
            name = cursor.try_parse_identifier()
            cursor.try_skip_whitespaces(allow_empty=True)
            if cursor.chars[0] != '=':
                raise ParsingException(f'Expected "=", got "{''.join(cursor.chars[:5])}..."')
            cursor.skip_n_chars(1)
            cursor.try_skip_whitespaces(allow_empty=True)
            expression = try_parse_expression(cursor)
            cursor.try_skip_whitespaces(allow_empty=True)
            if cursor.chars[0] != ';':
                raise ParsingException()
            cursor.skip_n_chars(1)

            return st.VariableDeclaration(type=first_id, name=name, expression=expression)

    except ParsingException:
        cursor.chars = initial_chars.chars
        expression = try_parse_expression(cursor)
        assert cursor.chars[0] == ';', cursor.chars[:20]
        cursor.skip_n_chars(1)
        return expression


def try_parse_statements_body(cursor: SrcCursor) -> list[st.Statement]:
    cursor.try_skip_whitespaces(allow_empty=True)
    if cursor.chars[0] != '{':
        raise ParsingException(f'expected "|", got "{''.join(cursor.chars[:5])}..."')
    cursor.skip_n_chars(1)
    cursor.try_skip_whitespaces(allow_empty=True)

    body = list[st.Statement]()
    while cursor.chars[0] != '}':
        statement = try_parse_statement(cursor)
        body.append(statement)
        cursor.try_skip_whitespaces(allow_empty=True)

    cursor.skip_n_chars(1)
    return body


def try_parse_function(cursor: SrcCursor):
    cursor.try_skip_whitespaces(allow_empty=True)
    function_return_type = cursor.try_parse_identifier()
    cursor.try_skip_whitespaces(allow_empty=False)
    function_name = cursor.try_parse_identifier()
    cursor.try_skip_whitespaces(allow_empty=True)

    if cursor.chars[0] != '(':
        raise ParsingException()

    cursor.skip_n_chars(1)
    cursor.try_skip_whitespaces(allow_empty=True)

    parameters = list[st.ParameterNameAndType]()
    first = True

    while cursor.chars[0] != ')':
        if first:
            first = False
        else:
            if cursor.chars[0] != ',':
                raise ParsingException()
            cursor.skip_n_chars(1)
            cursor.try_skip_whitespaces(allow_empty=True)

        type = cursor.try_parse_identifier()
        cursor.try_skip_whitespaces(allow_empty=False)

        name = cursor.try_parse_identifier()
        cursor.try_skip_whitespaces(allow_empty=True)

        parameters.append(st.ParameterNameAndType(name=name, type=type))

    cursor.skip_n_chars(1)

    body = try_parse_statements_body(cursor)

    return st.Function(name=function_name, return_type=function_return_type, parameters=parameters, body=body)


def parse_ast(chars: list[str]):
    functions = list[st.Function]()
    cursor = SrcCursor(chars=chars)

    while True:
        cursor.try_skip_whitespaces(allow_empty=True)
        if len(cursor.chars) == 0:
            break
        function = try_parse_function(cursor)
        functions.append(function)
    return st.AST(functions=functions)
