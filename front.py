import string
from typing import Any
from dataclasses import dataclass


class Statement:
    ...


class Expression(Statement):
    ...


@dataclass
class BinaryOp(Expression):
    left: Expression
    right: Expression
    op: str


@dataclass
class Literal(Expression):
    value: int


@dataclass
class VariableReference(Expression):
    name: str


@dataclass
class VariableDeclaration(Statement):
    type: str
    name: str
    expression: Expression


@dataclass
class Assignment(Statement):
    name: str
    expression: Expression


@dataclass
class Conditional(Statement):
    expression: Expression
    true_body: list[Statement]
    false_body: list[Statement]


@dataclass
class WhileLoop(Statement):
    expression: Expression
    body: list[Statement]


@dataclass
class Return(Statement):
    expression: Expression


@dataclass
class Function():
    name: str
    return_type: str
    parameters: list[tuple[str, str]]
    body: list[Statement]


@dataclass
class AST():
    functions: list[Function]


@dataclass
class FunctionCall(Expression):
    name: str
    arguments: list[Expression]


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
        raise ParsingException(
            f'Expected identifier, got "{''.join(chars[:5])}..."'
        )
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


def try_parse_expression(chars: list[str]) -> tuple[Expression, list[str]]:
    chars = try_skip_whitespaces(chars, allow_empty=True)

    digits_count = 0
    for ch in chars:
        if ch in string.digits:
            digits_count += 1
        else:
            break

    if digits_count > 0:
        expression = Literal(
            value=int(''.join(chars[:digits_count]))
        )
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

            args = list[Expression]()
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
            expression = FunctionCall(name=id, arguments=args)
        else:
            expression = VariableReference(name=id)

    possible_chars = try_skip_whitespaces(chars, allow_empty=True)
    op = None
    if ''.join(possible_chars[:2]) in ('==', '>>', '<<'):
        op = ''.join(possible_chars[:2])
        chars = possible_chars[2:]
    elif possible_chars[0] in ('+', '-', '*', '/', '>', '<', '&', '|'):
        op = possible_chars[0]
        chars = possible_chars[1:]

    if op:
        chars = try_skip_whitespaces(chars, allow_empty=True)
        right, chars = try_parse_expression(chars)
        expression = BinaryOp(left=expression, right=right, op=op)

    return expression, chars


def try_parse_statement(chars: list[str]) -> tuple[Statement, list[str]]:
    initial_chars = chars

    try:
        chars = try_skip_whitespaces(chars, allow_empty=True)
        id_0, chars = try_parse_identifier(chars=chars)
        chars = try_skip_whitespaces(chars, allow_empty=True)

        if id_0 == 'if':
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

            return Conditional(
                expression=expression,
                true_body=true_body, false_body=false_body
            ), chars

        if id_0 == 'while':
            assert chars[0] == '('
            chars = chars[1:]
            expression, chars = try_parse_expression(chars)
            chars = try_skip_whitespaces(chars, allow_empty=True)
            assert chars[0] == ')', chars[0]
            chars = chars[1:]

            body, chars = try_parse_statements_body(chars)
            return WhileLoop(expression=expression, body=body), chars

        if id_0 == 'return':
            expression, chars = try_parse_expression(chars)
            chars = try_skip_whitespaces(chars, allow_empty=True)
            assert chars[0] == ';', chars[0]
            chars = chars[1:]
            return Return(expression=expression), chars

        if chars[0] == '=':
            chars = chars[1:]
            chars = try_skip_whitespaces(chars, allow_empty=True)

            expression, chars = try_parse_expression(chars)
            chars = try_skip_whitespaces(chars, allow_empty=True)
            if chars[0] != ';':
                raise ParsingException()
            chars = chars[1:]

            return Assignment(name=id_0, expression=expression), chars

        else:
            name, chars = try_parse_identifier(chars=chars)
            chars = try_skip_whitespaces(chars, allow_empty=True)
            if chars[0] != '=':
                raise ParsingException(f'Expected "=", got "{''.join(chars[:5])}..."')  # noqa
            chars = chars[1:]
            chars = try_skip_whitespaces(chars, allow_empty=True)
            expression, chars = try_parse_expression(chars)
            chars = try_skip_whitespaces(chars, allow_empty=True)
            if chars[0] != ';':
                raise ParsingException()
            chars = chars[1:]

            return VariableDeclaration(
                type=id_0, name=name, expression=expression
            ), chars

    except ParsingException:
        expression, chars = try_parse_expression(initial_chars)
        assert chars[0] == ';', chars[:10]
        chars = chars[1:]
        return expression, chars


def try_parse_statements_body(chars: list[str]):
    chars = try_skip_whitespaces(chars, allow_empty=True)
    if chars[0] != '{':
        raise ParsingException(f'expected "|", got "{''.join(chars[:5])}..."')
    chars = chars[1:]
    chars = try_skip_whitespaces(chars, allow_empty=True)

    body = list[Statement]()
    while chars[0] != '}':
        statement, chars = try_parse_statement(chars)
        body.append(statement)
        chars = try_skip_whitespaces(chars, allow_empty=True)

    chars = chars[1:]
    return body, chars


def try_parse_function(chars: list[str]):
    function_return_type, chars = try_parse_identifier(chars)
    chars = try_skip_whitespaces(chars, allow_empty=False)
    function_name, chars = try_parse_identifier(chars)
    chars = try_skip_whitespaces(chars, allow_empty=True)

    if chars[0] != '(':
        raise ParsingException()

    chars = chars[1:]
    chars = try_skip_whitespaces(chars, allow_empty=True)

    parameters = list[tuple[str, str]]()
    first = True

    while chars[0] != ')':
        if first:
            first = False
        else:
            if chars[0] != ',':
                raise ParsingException()
            chars = chars[1:]
            chars = try_skip_whitespaces(chars, allow_empty=True)

        name, chars = try_parse_identifier(chars)
        chars = try_skip_whitespaces(chars, allow_empty=False)
        type, chars = try_parse_identifier(chars)
        chars = try_skip_whitespaces(chars, allow_empty=True)

        parameters.append((name, type))

    chars = chars[1:]

    body, chars = try_parse_statements_body(chars)

    return chars, Function(
        name=function_name, return_type=function_return_type,
        parameters=parameters, body=body
    )


def parse_ast(chars: list[str]):
    functions = list[Function]()
    while True:
        chars = try_skip_whitespaces(chars, allow_empty=True)
        if len(chars) == 0:
            break
        chars, function = try_parse_function(chars)
        functions.append(function)
    return AST(functions=functions)


def interpret_ast(
    ast: AST,
    function_name: str,
    args: list[Any] | None = None
) -> Any | None:
    func = next((f for f in ast.functions if f.name == function_name), None)
    if func is None:
        raise RuntimeError(f'Couldn\'t find function "{function_name}"')

    variables: dict[str, Any] = {
        k: v for k, v in zip([p[1] for p in func.parameters], args)
    } if args else dict[str, Any]()

    class ReturnValue(Exception):
        ...

    def run_statements(statements: list[Statement]):
        for s in statements:
            def compute_expression(e: Expression) -> int | None:
                if isinstance(e, Literal):
                    return e.value
                elif isinstance(e, VariableReference):
                    return variables[e.name]
                elif isinstance(e, BinaryOp):
                    left_value = compute_expression(e.left)
                    right_value = compute_expression(e.right)
                    assert isinstance(left_value, int)
                    assert isinstance(right_value, int)
                    if e.op == '+':
                        return left_value + right_value
                    elif e.op == '-':
                        return left_value - right_value
                    elif e.op == '*':
                        return left_value * right_value
                    elif e.op == '/':
                        return left_value // right_value
                    elif e.op == '>':
                        return left_value > right_value
                    elif e.op == '<':
                        return left_value < right_value
                    elif e.op == '==':
                        return left_value == right_value
                    elif e.op == '>>':
                        return left_value >> right_value
                    elif e.op == '<<':
                        return left_value << right_value
                    elif e.op == '&':
                        return left_value & right_value
                    elif e.op == '|':
                        return left_value | right_value
                    raise NotImplementedError()
                elif isinstance(e, FunctionCall):
                    if e.name == 'print':
                        print(*[compute_expression(a) for a in e.arguments])
                        return
                    else:
                        return interpret_ast(
                            ast=ast,
                            function_name=e.name,
                            args=[compute_expression(a) for a in e.arguments]
                        )
                else:
                    raise NotImplementedError(type(e))

            if isinstance(s, VariableDeclaration):
                variables[s.name] = compute_expression(s.expression)
            elif isinstance(s, Conditional):
                if compute_expression(s.expression):
                    run_statements(s.true_body)
                else:
                    run_statements(s.false_body)
            elif isinstance(s, Assignment):
                variables[s.name] = compute_expression(s.expression)
            elif isinstance(s, WhileLoop):
                while compute_expression(s.expression):
                    run_statements(s.body)
            elif isinstance(s, Expression):
                compute_expression(s)
            elif isinstance(s, Return):
                raise ReturnValue(compute_expression(s.expression))
            else:
                raise NotImplementedError(type(s))

    try:
        run_statements(func.body)
    except ReturnValue as e:
        return e.args[0]
