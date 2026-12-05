import string
from typing import Any
from dataclasses import dataclass


class Statement:
    ...


class Expression(Statement):
    ...


@dataclass(unsafe_hash=True)
class BinaryOp(Expression):
    left: Expression
    right: Expression
    op: str


@dataclass(unsafe_hash=True)
class Literal(Expression):
    value: int


@dataclass(unsafe_hash=True)
class VariableReference(Expression):
    name: str


@dataclass(unsafe_hash=True)
class FunctionCall(Expression):
    name: str
    arguments: tuple[Expression, ...]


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
class Scope(Statement):
    body: list[Statement]


@dataclass
class WhileLoop(Statement):
    expression: Expression
    body: list[Statement]


@dataclass
class DoWhileLoop(Statement):
    body: list[Statement]
    expression: Expression


@dataclass
class LoopBreak(Statement):
    ...


@dataclass
class Return(Statement):
    expression: Expression | None


@dataclass
class ParameterNameAndType():
    name: str
    type: str


@dataclass
class Function():
    name: str
    return_type: str
    parameters: list[ParameterNameAndType]
    body: list[Statement]


@dataclass
class AST():
    functions: list[Function]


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


def try_parse_expression(chars: list[str]) -> tuple[Expression, list[str]]:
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
        expression = Literal(value)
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
            expression = FunctionCall(name=id, arguments=tuple(args))
        else:
            expression = VariableReference(name=id)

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
        expression = BinaryOp(left=expression, right=right, op=op)

    return expression, chars


def try_parse_statement(chars: list[str]) -> tuple[Statement, list[str]]:
    initial_chars = chars

    try:
        chars = try_skip_whitespaces(chars, allow_empty=True)

        if chars[0] == '{':
            body, chars = try_parse_statements_body(chars)
            return Scope(body=body), chars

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

            return Conditional(expression=expression, true_body=true_body, false_body=false_body), chars

        if first_id == 'while':
            assert chars[0] == '('
            chars = chars[1:]
            expression, chars = try_parse_expression(chars)
            chars = try_skip_whitespaces(chars, allow_empty=True)
            assert chars[0] == ')', chars[0]
            chars = chars[1:]

            body, chars = try_parse_statements_body(chars)

            return WhileLoop(expression=expression, body=body), chars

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

            return DoWhileLoop(body=body, expression=expression), chars

        if first_id == 'break':
            chars = try_skip_whitespaces(chars, allow_empty=True)
            assert chars[0] == ';', chars[0]
            chars = chars[1:]

            return LoopBreak(), chars

        if first_id == 'return':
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

            return Assignment(name=first_id, expression=expression), chars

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

            return VariableDeclaration(type=first_id, name=name, expression=expression), chars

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

    body = list[Statement]()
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

    parameters = list[ParameterNameAndType]()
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

        parameters.append(ParameterNameAndType(name=name, type=type))

    chars = chars[1:]

    body, chars = try_parse_statements_body(chars)

    return Function(name=function_name, return_type=function_return_type, parameters=parameters, body=body), chars


def parse_ast(chars: list[str]):
    functions = list[Function]()
    while True:
        chars = try_skip_whitespaces(chars, allow_empty=True)
        if len(chars) == 0:
            break
        function, chars = try_parse_function(chars)
        functions.append(function)
    return AST(functions=functions)


def interpret_expression(ast: AST, expression: Expression, scopes: list[dict[str, Any]]) -> Any:
    if isinstance(expression, Literal):
        return expression.value
    elif isinstance(expression, VariableReference):
        for vars in reversed(scopes):
            if expression.name in vars:
                return vars[expression.name]
        raise RuntimeError(f'No variable "{expression.name}" is defined')
    elif isinstance(expression, BinaryOp):
        left_value = interpret_expression(ast, expression.left, scopes)
        right_value = interpret_expression(ast, expression.right, scopes)
        assert isinstance(left_value, int)
        assert isinstance(right_value, int)
        if expression.op == '+':
            return left_value + right_value
        elif expression.op == '-':
            return left_value - right_value
        elif expression.op == '*':
            return left_value * right_value
        elif expression.op == '/':
            return left_value // right_value
        elif expression.op == '>':
            return left_value > right_value
        elif expression.op == '<':
            return left_value < right_value
        elif expression.op == '==':
            return left_value == right_value
        elif expression.op == '>>':
            return left_value >> right_value
        elif expression.op == '<<':
            return left_value << right_value
        elif expression.op == '&':
            return left_value & right_value
        elif expression.op == '|':
            return left_value | right_value
        raise NotImplementedError()
    elif isinstance(expression, FunctionCall):
        if expression.name == 'print':
            print(*[interpret_expression(ast, a, scopes) for a in expression.arguments])
            return
        else:
            return interpret_function(
                ast=ast,
                function_name=expression.name,
                args=[interpret_expression(ast, a, scopes) for a in expression.arguments]
            )
    else:
        raise NotImplementedError(type(expression))


class ReturnValue(Exception):
    ...


def interpret_statements(ast: AST, statements: list[Statement], scopes: list[dict[str, Any]]):
    scopes.append(dict[str, Any]())

    for s in statements:
        if isinstance(s, VariableDeclaration):
            if s.name in scopes[-1]:
                raise RuntimeError(f'Variable "{s.name}" is already defined')
            scopes[-1][s.name] = interpret_expression(ast, s.expression, scopes)
        elif isinstance(s, Scope):
            interpret_statements(ast, s.body, scopes)
        elif isinstance(s, Conditional):
            if interpret_expression(ast, s.expression, scopes):
                interpret_statements(ast, s.true_body, scopes)
            else:
                interpret_statements(ast, s.false_body, scopes)
        elif isinstance(s, Assignment):
            for vars in reversed(scopes):
                if s.name in vars:
                    vars[s.name] = interpret_expression(ast, s.expression, scopes)
                    break
            else:
                raise RuntimeError(f'No variable "{s.name}" is defined')
        elif isinstance(s, WhileLoop):
            while interpret_expression(ast, s.expression, scopes):
                interpret_statements(ast, s.body, scopes)
        elif isinstance(s, DoWhileLoop):
            while True:
                interpret_statements(ast, s.body, scopes)
                if not interpret_expression(ast, s.expression, scopes):
                    break
        elif isinstance(s, Expression):
            interpret_expression(ast, s, scopes)
        elif isinstance(s, Return):
            if s.expression:
                raise ReturnValue(interpret_expression(ast, s.expression, scopes))
            else:
                raise ReturnValue()
        else:
            raise NotImplementedError(type(s))

    scopes.pop()


def interpret_function(
    ast: AST,
    function_name: str,
    args: list[Any] | None = None
) -> Any | None:
    func = next((f for f in ast.functions if f.name == function_name), None)
    if func is None:
        raise RuntimeError(f'Couldn\'t find function "{function_name}"')

    variables: dict[str, Any] = {
        k: v for k, v in
        zip([p.name for p in func.parameters], args)
    } if args else dict[str, Any]()

    try:
        interpret_statements(ast, func.body, [variables])
    except ReturnValue as e:
        return e.args[0]
