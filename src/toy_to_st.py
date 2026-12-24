import string
import st
import ctypes
from dataclasses import dataclass, field
from contextlib import contextmanager
from typing import Callable


class ParsingException(Exception):
    ...


class UnknownTypeException(Exception):
    ...


@dataclass
class SrcCursor():
    _src: str
    _pos: int = field(default=0)

    @property
    def is_done(self):
        return self._pos >= len(self._src)

    @property
    def current_line(self):
        try:
            end = self._src.index('\n', self._pos)
            return self._src[self._pos:end]
        except ValueError:
            ...
        return self._src[self._pos:]

    def try_pop(self, s: str):
        ln = len(s)
        if self._src[self._pos:][:ln] == s:
            self._pos += ln
            return s
        else:
            return None

    def pop(self, s: str):
        ln = len(s)
        if self._src[self._pos:][:ln] == s:
            self._pos += ln
        else:
            raise ParsingException(f'Expected "{s}", got "{''.join(self._src[self._pos:][:15])}..."')

    def starts_with(self, s: str):
        ln = len(s)
        return self._src[self._pos:][:ln] == s

    def try_pop_while(self, condition: Callable[[str], bool]):
        result = ''
        while self._pos < len(self._src):
            char = self._src[self._pos]
            if not condition(char):
                break
            result += char
            self._pos += 1
        return result

    @contextmanager
    def checkpoint(self):
        prev_pos = self._pos
        cursor = self

        class Checkpoint:

            @staticmethod
            def restore():
                cursor._pos = prev_pos

        yield Checkpoint


def try_pop_identifier(cursor: SrcCursor):
    if cursor._src[cursor._pos] not in (string.ascii_letters + '_'):
        return ''
    return cursor.try_pop_while(lambda char: char in string.ascii_letters + string.digits + '_')


def pop_identifier(cursor: SrcCursor):
    if not (identifier := try_pop_identifier(cursor)):
        raise ParsingException(f'Expected identifier, got "{''.join(cursor._src[cursor._pos:][:15])}..."')
    return identifier


def try_skip_spaces_or_comments(cursor: SrcCursor):
    def try_skip_multi_comment():
        if cursor.try_pop('/*'):
            prev_char = None

            def on_char(char: str):
                nonlocal prev_char
                result = not (prev_char == '*' and char == '/')
                prev_char = char
                return result

            cursor.try_pop_while(on_char)
            cursor.pop('/')

    def try_skip_line_comment():
        if cursor.try_pop('//'):
            cursor.try_pop_while(lambda char: char != '\n')
            cursor.pop('\n')

    def try_skip_whitespaces():
        return cursor.try_pop_while(lambda char: char in string.whitespace)

    result = False

    while True:
        result |= len(try_skip_whitespaces()) > 0
        if try_skip_multi_comment() or try_skip_line_comment():
            result = True
            continue
        break
    return result


def skip_spaces_or_comments(cursor: SrcCursor):
    if not try_skip_spaces_or_comments(cursor):
        raise ParsingException('Couldn\'t skip spaces or comments')


def try_parse_numberic_literal(cursor: SrcCursor) -> ctypes._SimpleCData[int] | ctypes._SimpleCData[float] | None:
    minus_sign = cursor.try_pop('-')

    if cursor.try_pop('0x'):
        if not (digits := cursor.try_pop_while(lambda char: char in string.hexdigits)):
            raise ParsingException('Expected hex digits')
        base = 16
    elif cursor.try_pop('0b'):
        if not (digits := cursor.try_pop_while(lambda char: char in ('0', '1'))):
            raise ParsingException('Expected binary digits')
        base = 2
    else:
        if not (digits := cursor.try_pop_while(lambda char: char in string.digits)):
            if minus_sign:
                raise ParsingException('Expected digits')
            else:
                return None
        if cursor.try_pop('.'):
            digits += '.' + cursor.try_pop_while(lambda char: char in string.digits)

        base = 10

    if '.' not in digits:
        value = int(digits, base=base)
        if minus_sign:
            value = -value
        if cursor.try_pop('i64s'):
            type = ctypes.c_int64
        elif cursor.try_pop('i64u'):
            type = ctypes.c_uint64
        elif cursor.try_pop('i32s'):
            type = ctypes.c_int32
        elif cursor.try_pop('i32u'):
            type = ctypes.c_uint32
        elif cursor.try_pop('i16s'):
            type = ctypes.c_int16
        elif cursor.try_pop('i16u'):
            type = ctypes.c_uint16
        elif cursor.try_pop('i8s'):
            type = ctypes.c_int8
        elif cursor.try_pop('i8u'):
            type = ctypes.c_uint8
        else:
            type = ctypes.c_int32
        return type(value)
    else:
        value = float(digits)
        if minus_sign:
            value = -value
        if cursor.try_pop('f32'):
            type = ctypes.c_float
        elif cursor.try_pop('f64'):
            type = ctypes.c_double
        else:
            type = ctypes.c_float
        return type(value)


def try_parse_string_literal(cursor: SrcCursor):
    if not cursor.try_pop('"'):
        return None
    prev_char = None

    def on_char(char: str):
        nonlocal prev_char
        result = not (char == '"' and prev_char != '\\')
        prev_char = char
        return result

    string = cursor.try_pop_while(on_char)

    cursor.pop('"')

    str_bytes = string.encode('utf-8') + b'\0'
    cursor.pop('c')
    return st.CStringLiteral(str_bytes)


def parse_type(
    cursor: SrcCursor,
    structs: list[st.Struct]
) -> type[ctypes._SimpleCData | ctypes._Pointer | ctypes.Array | ctypes.Structure]:
    size = None
    type_name = pop_identifier(cursor)

    if type_name == 'i64u':
        result = ctypes.c_uint64
    elif type_name == 'i64s':
        result = ctypes.c_int64
    elif type_name == 'i32u':
        result = ctypes.c_uint32
    elif type_name == 'i32s':
        result = ctypes.c_int32
    elif type_name == 'i16u':
        result = ctypes.c_uint16
    elif type_name == 'i16s':
        result = ctypes.c_int16
    elif type_name == 'i8u':
        result = ctypes.c_uint8
    elif type_name == 'i8s':
        result = ctypes.c_int8
    elif type_name == 'f32':
        result = ctypes.c_float
    elif type_name == 'f64':
        result = ctypes.c_double
    elif struct := next((s for s in structs if s.name == type_name), None):
        result = struct.ctypes_type
    else:
        raise UnknownTypeException(type_name)

    if cursor.try_pop('['):
        try_skip_spaces_or_comments(cursor)
        size = try_parse_numberic_literal(cursor)
        assert size
        try_skip_spaces_or_comments(cursor)
        cursor.pop(']')
        assert isinstance(size.value, int)
        result = result * size.value

    if cursor.try_pop('*'):
        result = ctypes.POINTER(result)

    return result


def parse_expression(
    cursor: SrcCursor,
    structs: list[st.Struct],
    left_op_precedence: int | None = None
) -> st.Expression:
    try_skip_spaces_or_comments(cursor)

    if cursor.try_pop('('):
        with cursor.checkpoint() as checkpoint:
            try:
                dst_type = parse_type(cursor, structs)
            except (UnknownTypeException, ParsingException):
                checkpoint.restore()
            else:
                try_skip_spaces_or_comments(cursor)
                cursor.pop(')')
                expression = parse_expression(cursor, structs)
                return st.Cast(expression, dst_type=dst_type)

        expression = parse_expression(cursor, structs)
        try_skip_spaces_or_comments(cursor)
        cursor.pop(')')
        return expression

    if string_literal := try_parse_string_literal(cursor):
        return string_literal

    dereference = bool(cursor.try_pop('*'))
    pointer = not dereference and bool(cursor.try_pop('&'))

    if (number := try_parse_numberic_literal(cursor)) is not None:
        expression = st.NumericLiteral(number)
    elif cursor.try_pop('['):
        elements = list[st.Expression]()

        try_skip_spaces_or_comments(cursor)

        while not cursor.try_pop(']'):
            if elements:
                cursor.pop(',')
                try_skip_spaces_or_comments(cursor)

            exp = parse_expression(cursor, structs)
            elements.append(exp)
            try_skip_spaces_or_comments(cursor)

        expression = st.Array(elements=tuple(elements))
    else:
        name = pop_identifier(cursor)
        if cursor.try_pop('('):
            args = list[st.Expression]()
            try_skip_spaces_or_comments(cursor)
            while not cursor.try_pop(')'):
                if args:
                    cursor.pop(',')
                    try_skip_spaces_or_comments(cursor)

                exp = parse_expression(cursor, structs)
                args.append(exp)
                try_skip_spaces_or_comments(cursor)

            struct = next((s for s in structs), None)
            if struct:
                expression = st.InstanceCreation(args=args, dst_type=struct.ctypes_type)
            else:
                expression = st.FunctionCall(name=name, arguments=tuple(args))
        else:
            expression = st.VariableReference(name=name)
            if dereference:
                expression = st.PointerDereference(variable_name=expression.name)
            elif pointer:
                expression = st.VariablePointer(variable_name=expression.name)

    try_skip_spaces_or_comments(cursor)

    while True:
        if cursor.try_pop('['):
            try_skip_spaces_or_comments(cursor)
            index = parse_expression(cursor, structs)
            cursor.pop(']')
            expression = st.ArrayAccess(expression, index)
        elif cursor.try_pop('.'):
            try_skip_spaces_or_comments(cursor)
            member_name = pop_identifier(cursor)
            expression = st.StructMemberAccess(variable=expression, member_name=member_name)
        else:
            break

    precede_per_op: dict[str, int] = {
        op: level
        for level, ops in
        {
            0: ('*', '/', '%'),
            1: ('+', '-'),
            2: ('>>', '<<'),
            3: ('>', '>=', '>=', '<', '<='),
            4: ('==', '!='),
            5: ('&',),
            6: ('^',),
            7: ('|',),
            8: ('&&',),
            9: ('||',),
        }.items()
        for op in ops
    }

    left_op_precedence = left_op_precedence if left_op_precedence is not None else 9000

    # 9000   1    1    1
    #    ((1 + 2) - 3) - 4

    # 9000   1    0    1
    #      1 + (2 * 3) - 4

    while True:
        try_skip_spaces_or_comments(cursor)

        with cursor.checkpoint() as checkpoint:
            op = (
                cursor.try_pop('==') or cursor.try_pop('!=') or cursor.try_pop('>>') or cursor.try_pop('<<') or
                cursor.try_pop('+') or cursor.try_pop('-') or cursor.try_pop('*') or cursor.try_pop('/') or
                cursor.try_pop('>') or cursor.try_pop('<') or cursor.try_pop('&') or cursor.try_pop('|')
            )
            if not op:
                break

            precedence = precede_per_op[op]
            if left_op_precedence <= precedence:
                checkpoint.restore()
                break

        right = parse_expression(cursor, structs, left_op_precedence=precedence)
        expression = st.BinaryOp(left=expression, right=right, op=op)

    return expression


def parse_statement(cursor: SrcCursor, structs: list[st.Struct]) -> st.Statement:
    try_skip_spaces_or_comments(cursor)

    if cursor.starts_with('{'):
        body = parse_statements_scope(cursor, structs)
        return st.Scope(body=body)

    with cursor.checkpoint() as checkpoint:
        identifier = try_pop_identifier(cursor)
        try_skip_spaces_or_comments(cursor)

        if identifier == 'if':
            expression = parse_expression(cursor, structs)
            try_skip_spaces_or_comments(cursor)

            true_body = parse_statements_scope(cursor, structs)

            try_skip_spaces_or_comments(cursor)

            if cursor.try_pop('else'):
                false_body = parse_statements_scope(cursor, structs)
            else:
                false_body = []

            return st.Conditional(expression=expression, true_body=true_body, false_body=false_body)

        if identifier == 'while':
            expression = parse_expression(cursor, structs)
            try_skip_spaces_or_comments(cursor)

            body = parse_statements_scope(cursor, structs)

            try_skip_spaces_or_comments(cursor)

            if cursor.try_pop('else'):
                false_body = parse_statements_scope(cursor, structs)
            else:
                false_body = []

            return st.WhileLoop(expression=expression, body=body, false_body=false_body)

        if identifier == 'do':
            body = parse_statements_scope(cursor, structs)
            try_skip_spaces_or_comments(cursor)

            cursor.pop('while')
            try_skip_spaces_or_comments(cursor)
            expression = parse_expression(cursor, structs)
            try_skip_spaces_or_comments(cursor)
            cursor.pop(';')
            return st.DoWhileLoop(body=body, expression=expression)

        if identifier == 'break':
            cursor.pop(';')
            return st.LoopBreak()

        if identifier == 'continue':
            cursor.pop(';')
            return st.LoopContinue()

        if identifier == 'return':
            expression = parse_expression(cursor, structs)
            try_skip_spaces_or_comments(cursor)
            cursor.pop(';')
            return st.Return(expression=expression)

        checkpoint.restore()

    with cursor.checkpoint() as checkpoint:
        try:
            function_name = pop_identifier(cursor)
            try_skip_spaces_or_comments(cursor)

            cursor.pop('(')
            try_skip_spaces_or_comments(cursor)
            args = list[st.Expression]()
            while not cursor.try_pop(')'):
                try_skip_spaces_or_comments(cursor)

                if args:
                    cursor.pop(',')
                    try_skip_spaces_or_comments(cursor)

                exp = parse_expression(cursor, structs)
                args.append(exp)
                try_skip_spaces_or_comments(cursor)

            try_skip_spaces_or_comments(cursor)
            cursor.pop(';')
            return st.FunctionCall(name=function_name, arguments=tuple(args))
        except ParsingException:
            checkpoint.restore()

    with cursor.checkpoint() as checkpoint:
        try:
            try:
                var_type = parse_type(cursor, structs)
            except UnknownTypeException as e:
                raise ParsingException from e

            try_skip_spaces_or_comments(cursor)
            name = pop_identifier(cursor)
            try_skip_spaces_or_comments(cursor)
            cursor.pop('=')
            try_skip_spaces_or_comments(cursor)
            expression = parse_expression(cursor, structs)

            try_skip_spaces_or_comments(cursor)
            cursor.pop(';')
            return st.VariableDefinition(type=var_type, name=name, value_expression=expression)
        except ParsingException:
            checkpoint.restore()

    expression = parse_expression(cursor, structs)
    try_skip_spaces_or_comments(cursor)

    if cursor.try_pop('='):
        assert isinstance(
            expression,
            st.VariableReference | st.ArrayAccess | st.PointerDereference | st.StructMemberAccess
        ), type(expression)

        try_skip_spaces_or_comments(cursor)
        value_expression = parse_expression(cursor, structs)

        expression = st.Assignment(dst_expression=expression, value_expression=value_expression)

    cursor.pop(';')
    return expression


def parse_statements_scope(cursor: SrcCursor, structs: list[st.Struct]) -> list[st.Statement]:
    try_skip_spaces_or_comments(cursor)
    cursor.pop('{')

    try_skip_spaces_or_comments(cursor)

    body = list[st.Statement]()
    while not cursor.try_pop('}'):
        statement = parse_statement(cursor, structs)
        body.append(statement)
        try_skip_spaces_or_comments(cursor)

    return body


def parse_function(cursor: SrcCursor, structs: list[st.Struct]):
    try_skip_spaces_or_comments(cursor)

    external = False
    if cursor.try_pop('extern'):
        external = True
        skip_spaces_or_comments(cursor)

    with cursor.checkpoint() as checkpoint:
        try:
            return_type = parse_type(cursor, structs)
        except UnknownTypeException:
            checkpoint.restore()
            return_type = None
        else:
            assert not issubclass(return_type, ctypes.Array)
            skip_spaces_or_comments(cursor)

    function_name = pop_identifier(cursor)
    try_skip_spaces_or_comments(cursor)

    cursor.pop('(')
    try_skip_spaces_or_comments(cursor)

    parameters = list[st.NameAndType]()

    while not cursor.try_pop(')'):
        if parameters:
            cursor.pop(',')
            try_skip_spaces_or_comments(cursor)

        type = parse_type(cursor, structs)
        assert not issubclass(type, ctypes.Array)
        skip_spaces_or_comments(cursor)

        name = pop_identifier(cursor)
        try_skip_spaces_or_comments(cursor)

        parameters.append(st.NameAndType(name=name, type=type))

    if not external:
        body = parse_statements_scope(cursor, structs)
        return st.DefinedFunction(
            name=function_name,
            return_type=return_type,
            parameters=parameters,
            body=body
        )
    else:
        try_skip_spaces_or_comments(cursor)
        cursor.pop(';')
        return st.ExternalFunction(
            name=function_name,
            return_type=return_type,
            parameters=parameters
        )


def parse_struct(cursor: SrcCursor, structs: list[st.Struct]) -> st.Struct:
    try_skip_spaces_or_comments(cursor)
    cursor.pop('struct')
    skip_spaces_or_comments(cursor)
    struct_name = pop_identifier(cursor)
    try_skip_spaces_or_comments(cursor)
    cursor.pop('{')

    data_members = list[st.NameAndType]()

    while True:
        try_skip_spaces_or_comments(cursor)
        if cursor.try_pop('}'):
            break

        type = parse_type(cursor, structs)
        assert not issubclass(type, ctypes.Array)
        skip_spaces_or_comments(cursor)
        name = pop_identifier(cursor)
        try_skip_spaces_or_comments(cursor)
        cursor.pop(';')
        data_members.append(st.NameAndType(name=name, type=type))

    class S(ctypes.Structure):
        _fields_ = [(m.name, m.type) for m in data_members]

    return st.Struct(name=struct_name, ctypes_type=S, data_members=data_members)


def toy_to_st(src: str):
    functions = list[st.DefinedFunction | st.ExternalFunction]()
    structs = list[st.Struct]()

    cursor = SrcCursor(_src=src)

    while True:
        try_skip_spaces_or_comments(cursor)
        if cursor.is_done:
            break

        with cursor.checkpoint() as checkpoint:
            try:
                function = parse_function(cursor, structs)
                functions.append(function)
            except ParsingException:
                checkpoint.restore()
                struct = parse_struct(cursor, structs)
                structs.append(struct)

    return st.AST(functions=functions, structs=structs)
