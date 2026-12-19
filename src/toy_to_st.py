import string
import st
import ctypes
from dataclasses import dataclass, field


def parse_ast(src: str):
    functions = list[st.DefinedFunction | st.ExternalFunction]()
    structs = list[st.Struct]()

    cursor = SrcCursor(_src=src)

    while True:
        cursor.try_skip_whitespaces()
        if cursor.remaining() == 0:
            break

        tmp = cursor.copy()
        try:
            function = try_parse_function(cursor, structs)
            functions.append(function)
        except ParsingException:
            cursor._pos = tmp._pos
            struct = try_parse_struct(cursor, structs)
            structs.append(struct)

    return st.AST(functions=functions, structs=structs)


class ParsingException(Exception):
    ...


class UnknownTypeException(Exception):
    ...


@dataclass
class SrcCursor():
    _src: str
    _pos: int = field(default=0)

    def remaining(self):
        return len(self._src) - self._pos

    def copy(self):
        return SrcCursor(_src=self._src, _pos=self._pos)

    def try_skip_whitespaces(self):
        skipped = 0
        for ch in self._src[self._pos:]:
            if ch in string.whitespace:
                skipped += 1
            else:
                break
        if skipped:
            self._pos += skipped
            return True
        else:
            return False

    @property
    def current_line(self):
        try:
            end = self._src.index('\n', self._pos)
            return self._src[self._pos:end]
        except ValueError:
            ...
        return self._src[self._pos:]

    def skip_whitespaces(self):
        if not self.try_skip_whitespaces():
            raise ParsingException()

    def try_pop_digits_str(self):
        digits = str()
        for ch in self._src[self._pos:]:
            if ch in string.digits:
                digits += ch
            else:
                break
        self._pos += len(digits)
        return digits

    def pop_digits_str(self):
        digits = self.try_pop_digits_str()
        if len(digits) == 0:
            raise ParsingException(f'Expected digits, got "{''.join(self._src[self._pos:][:15])}..."')
        return digits

    def parse_identifier(self):
        name = str()
        for ch in self._src[self._pos:]:
            if ch in string.ascii_letters + string.digits + '_':
                name += ch
            else:
                break
        if len(name) == 0:
            raise ParsingException(f'Expected identifier, got "{''.join(self._src[self._pos:][:15])}..."')
        self._pos += len(name)
        return name

    def try_pop(self, s: str):
        ln = len(s)
        if self._src[self._pos:][:ln] == s:
            self._pos += ln
            return s
        else:
            return None

    def starts_with(self, s: str):
        ln = len(s)
        return self._src[self._pos:][:ln] == s

    def pop(self, s: str):
        ln = len(s)
        if self._src[self._pos:][:ln] == s:
            self._pos += ln
        else:
            raise ParsingException(f'Expected "{s}", got "{''.join(self._src[self._pos:][:15])}..."')


def try_parse_expression(cursor: SrcCursor, structs: list[st.Struct]) -> st.Expression:
    cursor.try_skip_whitespaces()

    if cursor.try_pop('('):
        tmp = cursor.copy()
        try:
            dst_type = try_parse_type(cursor, structs)
        except UnknownTypeException:
            cursor._pos = tmp._pos
        else:
            cursor.try_skip_whitespaces()
            cursor.pop(')')
            expression = try_parse_expression(cursor, structs)
            return st.Cast(expression, dst_type=dst_type)

        expression = try_parse_expression(cursor, structs)
        cursor.try_skip_whitespaces()
        cursor.pop(')')
        return expression

    if cursor.try_pop('"'):
        start = cursor._pos
        prev_char = None
        while True:
            cur_char = cursor._src[cursor._pos]
            cursor._pos += 1
            if cur_char == '"' and prev_char != '\\':
                break
            prev_char = cur_char
        str_bytes = bytes(cursor._src[start:cursor._pos-1].encode('utf-8')) + b'\0'
        cursor.pop('c')
        return st.CStringLiteral(str_bytes)

    minus_sign = cursor.try_pop('-')

    dereference = bool(cursor.try_pop('*'))
    pointer = not dereference and bool(cursor.try_pop('&'))

    digits = cursor.try_pop_digits_str()

    if len(digits) > 0:
        value = int(digits)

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

        expression = st.NumericLiteral(type(value))
    elif cursor.try_pop('['):
        elements = list[st.Expression]()

        first = True
        cursor.try_skip_whitespaces()

        while not cursor.try_pop(']'):
            if first:
                first = False
            else:
                cursor.pop(',')
                cursor.try_skip_whitespaces()

            exp = try_parse_expression(cursor, structs)
            elements.append(exp)
            cursor.try_skip_whitespaces()

        expression = st.Array(elements=tuple(elements))
    else:
        id = cursor.parse_identifier()
        if cursor.try_pop('('):
            args = list[st.Expression]()
            first = True
            cursor.try_skip_whitespaces()
            while not cursor.try_pop(')'):
                if first:
                    first = False
                else:
                    cursor.pop(',')
                    cursor.try_skip_whitespaces()

                exp = try_parse_expression(cursor, structs)
                args.append(exp)
                cursor.try_skip_whitespaces()

            struct = next((s for s in structs), None)
            if struct:
                expression = st.InstanceCreation(args=args, dst_type=struct.ctypes_type)
            else:
                expression = st.FunctionCall(name=id, arguments=tuple(args))
        else:
            expression = st.VariableReference(name=id)
            if dereference:
                expression = st.PointerDereference(variable_name=expression.name)
            elif pointer:
                expression = st.VariablePointer(variable_name=expression.name)

    cursor.try_skip_whitespaces()

    while True:
        if cursor.try_pop('['):
            cursor.try_skip_whitespaces()
            index = try_parse_expression(cursor, structs)
            cursor.try_skip_whitespaces()
            cursor.pop(']')
            expression = st.ArrayAccess(expression, index)
            cursor.try_skip_whitespaces()
        elif cursor.try_pop('.'):
            cursor.try_skip_whitespaces()
            member_name = cursor.parse_identifier()
            cursor.try_skip_whitespaces()
            expression = st.StructMemberAccess(variable=expression, member_name=member_name)
        else:
            break

    op = (
        cursor.try_pop('==') or cursor.try_pop('>>') or cursor.try_pop('<<') or
        cursor.try_pop('+') or cursor.try_pop('-') or cursor.try_pop('*') or cursor.try_pop('/') or
        cursor.try_pop('>') or cursor.try_pop('<') or cursor.try_pop('&') or cursor.try_pop('|')
    )

    if op:
        cursor.try_skip_whitespaces()
        right = try_parse_expression(cursor, structs)
        expression = st.BinaryOp(left=expression, right=right, op=op)

    return expression


def try_parse_statement(cursor: SrcCursor, structs: list[st.Struct]) -> st.Statement:
    cursor.try_skip_whitespaces()

    if cursor.starts_with('{'):
        body = try_parse_statements_body(cursor, structs)
        return st.Scope(body=body)

    if cursor.try_pop('if'):
        cursor.try_skip_whitespaces()
        cursor.pop('(')
        expression = try_parse_expression(cursor, structs)
        cursor.try_skip_whitespaces()
        cursor.pop(')')

        true_body = try_parse_statements_body(cursor, structs)

        cursor.try_skip_whitespaces()

        if cursor.try_pop('else'):
            false_body = try_parse_statements_body(cursor, structs)
        else:
            false_body = []

        return st.Conditional(expression=expression, true_body=true_body, false_body=false_body)

    if cursor.try_pop('while'):
        cursor.try_skip_whitespaces()
        cursor.pop('(')
        expression = try_parse_expression(cursor, structs)
        cursor.try_skip_whitespaces()
        cursor.pop(')')

        body = try_parse_statements_body(cursor, structs)

        cursor.try_skip_whitespaces()

        if cursor.try_pop('else'):
            false_body = try_parse_statements_body(cursor, structs)
        else:
            false_body = []

        return st.WhileLoop(expression=expression, body=body, false_body=false_body)

    if cursor.try_pop('do'):
        cursor.try_skip_whitespaces()
        body = try_parse_statements_body(cursor, structs)
        cursor.try_skip_whitespaces()

        id = cursor.parse_identifier()
        assert id == 'while'
        cursor.try_skip_whitespaces()
        cursor.pop('(')
        expression = try_parse_expression(cursor, structs)

        cursor.try_skip_whitespaces()
        cursor.pop(')')

        cursor.try_skip_whitespaces()
        cursor.pop(';')

        return st.DoWhileLoop(body=body, expression=expression)

    if cursor.try_pop('break'):
        cursor.try_skip_whitespaces()
        cursor.pop(';')
        return st.LoopBreak()

    if cursor.try_pop('continue'):
        cursor.try_skip_whitespaces()
        cursor.pop(';')
        return st.LoopContinue()

    if cursor.try_pop('return'):
        cursor.try_skip_whitespaces()
        expression = try_parse_expression(cursor, structs)
        cursor.try_skip_whitespaces()
        cursor.pop(';')
        return st.Return(expression=expression)

    tmp = cursor.copy()

    try:
        tmp_before_func = cursor.copy()

        first_id = cursor.parse_identifier()
        cursor.try_skip_whitespaces()

        if cursor.try_pop('('):
            args = list[st.Expression]()
            first = True
            while True:
                cursor.try_skip_whitespaces()
                if cursor.try_pop(')'):
                    break

                if first:
                    first = False
                else:
                    cursor.pop(',')
                    cursor.try_skip_whitespaces()

                exp = try_parse_expression(cursor, structs)
                args.append(exp)
                cursor.try_skip_whitespaces()

            cursor.try_skip_whitespaces()
            cursor.pop(';')
            return st.FunctionCall(name=first_id, arguments=tuple(args))

        cursor._pos = tmp_before_func._pos

        try:
            var_type = try_parse_type(cursor, structs)
        except UnknownTypeException as e:
            raise ParsingException(e)

        cursor.try_skip_whitespaces()
        name = cursor.parse_identifier()
        cursor.try_skip_whitespaces()
        cursor.pop('=')
        cursor.try_skip_whitespaces()
        expression = try_parse_expression(cursor, structs)

        cursor.try_skip_whitespaces()
        cursor.pop(';')

        return st.VariableDeclaration(type=var_type, name=name, value_expression=expression)

    except ParsingException:
        cursor._pos = tmp._pos

        result = try_parse_expression(cursor, structs)
        cursor.try_skip_whitespaces()

        if cursor.try_pop('='):
            assert isinstance(
                result,
                st.VariableReference | st.ArrayAccess | st.PointerDereference | st.StructMemberAccess
            ), type(result)

            cursor.try_skip_whitespaces()
            value_expression = try_parse_expression(cursor, structs)

            if isinstance(result, st.VariableReference):
                result = st.VariableAssignment(result.name, value_expression=value_expression)
            elif isinstance(result, st.ArrayAccess):
                assert isinstance(result.variable, st.VariableReference)
                result = st.ArrayAssignment(
                    variable_name=result.variable.name, index=result.index, value_expression=value_expression
                )
            elif isinstance(result, st.PointerDereference):
                result = st.PointerAssignment(
                    variable_name=result.variable_name, value_expression=expression
                )
            elif isinstance(result, st.StructMemberAccess):
                assert isinstance(result.variable, st.VariableReference)
                result = st.StructMemberAssignment(
                    variable_name=result.variable.name,
                    memeber_name=result.member_name,
                    value_expression=value_expression
                )
            else:
                raise NotImplementedError(type(result))

            cursor.try_skip_whitespaces()

        cursor.pop(';')
        return result


def try_parse_statements_body(cursor: SrcCursor, structs: list[st.Struct]) -> list[st.Statement]:
    cursor.try_skip_whitespaces()
    cursor.pop('{')

    cursor.try_skip_whitespaces()

    body = list[st.Statement]()
    while not cursor.try_pop('}'):
        statement = try_parse_statement(cursor, structs)
        body.append(statement)
        cursor.try_skip_whitespaces()

    return body


def parse_simple_type(
    type: str,
    structs: list[st.Struct]
) -> type[ctypes._SimpleCData | ctypes._Pointer | ctypes.Structure]:
    if type == 'i64u':
        return ctypes.c_uint64
    if type == 'i64s':
        return ctypes.c_int64

    if type == 'i32u':
        return ctypes.c_uint32
    if type == 'i32s':
        return ctypes.c_int32

    if type == 'i16u':
        return ctypes.c_uint16
    if type == 'i16s':
        return ctypes.c_int16

    if type == 'i8u':
        return ctypes.c_uint8
    if type == 'i8s':
        return ctypes.c_int8

    struct = next((s for s in structs if s.name == type), None)
    if struct:
        return struct.ctypes_type

    raise UnknownTypeException(type)


def try_parse_type(
    cursor: SrcCursor,
    structs: list[st.Struct]
) -> type[ctypes._SimpleCData | ctypes._Pointer | ctypes.Array | ctypes.Structure]:
    size = None
    result = parse_simple_type(cursor.parse_identifier(), structs)

    if cursor.try_pop('['):
        cursor.try_skip_whitespaces()
        size = int(cursor.pop_digits_str())
        cursor.try_skip_whitespaces()
        cursor.pop(']')
        result = result * size

    if cursor.try_pop('*'):
        result = ctypes.POINTER(result)

    return result


def try_parse_function(cursor: SrcCursor, structs: list[st.Struct]):
    cursor.try_skip_whitespaces()

    external = False
    if cursor.try_pop('extern'):
        external = True
        cursor.skip_whitespaces()

    if cursor.try_pop('void'):
        return_type = None
    else:
        try:
            return_type = try_parse_type(cursor, structs)
        except Exception as e:
            raise ParsingException from e
        assert not issubclass(return_type, ctypes.Array)
    cursor.skip_whitespaces()
    function_name = cursor.parse_identifier()
    cursor.try_skip_whitespaces()

    cursor.pop('(')
    cursor.try_skip_whitespaces()

    parameters = list[st.NameAndType]()
    first = True

    while not cursor.try_pop(')'):
        if first:
            first = False
        else:
            cursor.pop(',')
            cursor.try_skip_whitespaces()

        type = try_parse_type(cursor, structs)
        assert not issubclass(type, ctypes.Array)
        cursor.skip_whitespaces()

        name = cursor.parse_identifier()
        cursor.try_skip_whitespaces()

        parameters.append(st.NameAndType(name=name, type=type))

    if not external:
        body = try_parse_statements_body(cursor, structs)
        return st.DefinedFunction(
            name=function_name,
            return_type=return_type,
            parameters=parameters,
            body=body
        )
    else:
        cursor.try_skip_whitespaces()
        cursor.pop(';')
        return st.ExternalFunction(
            name=function_name,
            return_type=return_type,
            parameters=parameters
        )


def try_parse_struct(cursor: SrcCursor, structs: list[st.Struct]) -> st.Struct:
    cursor.try_skip_whitespaces()
    cursor.pop('struct')
    cursor.skip_whitespaces()
    struct_name = cursor.parse_identifier()
    cursor.try_skip_whitespaces()
    cursor.pop('{')

    data_members = list[st.NameAndType]()

    while True:
        cursor.try_skip_whitespaces()
        if cursor.try_pop('}'):
            break

        type = try_parse_type(cursor, structs)
        assert not issubclass(type, ctypes.Array)
        cursor.skip_whitespaces()
        name = cursor.parse_identifier()
        cursor.try_skip_whitespaces()
        cursor.pop(';')
        data_members.append(st.NameAndType(name=name, type=type))

    class S(ctypes.Structure):
        _fields_ = [(m.name, m.type) for m in data_members]

    return st.Struct(name=struct_name, ctypes_type=S, data_members=data_members)
