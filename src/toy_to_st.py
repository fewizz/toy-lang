import string
import st
import ctypes
from dataclasses import dataclass, field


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
        end = self._src.index('\n', self._pos)
        if end >= 0:
            return self._src[self._pos:end]
        else:
            return self._src[self._pos]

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


def try_parse_expression(cursor: SrcCursor) -> st.Expression:
    cursor.try_skip_whitespaces()

    minus_sign = cursor.try_pop('-')

    dereference = bool(cursor.try_pop('*'))
    pointer = not dereference and bool(cursor.try_pop('&'))

    digits = cursor.try_pop_digits_str()

    if len(digits) > 0:
        value = int(digits)

        if minus_sign:
            value = -value
        expression = st.Literal(ctypes.c_int32(value))
    elif cursor.try_pop('('):
        expression = try_parse_expression(cursor)
        cursor.try_skip_whitespaces()
        cursor.pop(')')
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

            exp = try_parse_expression(cursor)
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

                exp = try_parse_expression(cursor)
                args.append(exp)
                cursor.try_skip_whitespaces()

            expression = st.FunctionCall(name=id, arguments=tuple(args))
        else:
            expression = st.VariableReference(name=id)
            if dereference:
                expression = st.PointerDereference(variable_name=expression.name)
            elif pointer:
                expression = st.VariablePointer(variable_name=expression.name)

    cursor.try_skip_whitespaces()

    if cursor.try_pop('['):
        cursor.try_skip_whitespaces()
        index = try_parse_expression(cursor)
        cursor.try_skip_whitespaces()
        cursor.pop(']')
        expression = st.ArrayAccess(expression, index)
        cursor.try_skip_whitespaces()

    op = (
        cursor.try_pop('==') or cursor.try_pop('>>') or cursor.try_pop('<<') or
        cursor.try_pop('+') or cursor.try_pop('-') or cursor.try_pop('*') or cursor.try_pop('/') or
        cursor.try_pop('>') or cursor.try_pop('<') or cursor.try_pop('&') or cursor.try_pop('|')
    )

    if op:
        cursor.try_skip_whitespaces()
        right = try_parse_expression(cursor)
        expression = st.BinaryOp(left=expression, right=right, op=op)

    return expression


def try_parse_statement(cursor: SrcCursor) -> st.Statement:
    cursor.try_skip_whitespaces()

    if cursor.starts_with('{'):
        body = try_parse_statements_body(cursor)
        return st.Scope(body=body)

    if cursor.try_pop('if'):
        cursor.try_skip_whitespaces()
        cursor.pop('(')
        expression = try_parse_expression(cursor)
        cursor.try_skip_whitespaces()
        cursor.pop(')')

        true_body = try_parse_statements_body(cursor)

        cursor.try_skip_whitespaces()

        if cursor.try_pop('else'):
            false_body = try_parse_statements_body(cursor)
        else:
            false_body = []

        return st.Conditional(expression=expression, true_body=true_body, false_body=false_body)

    if cursor.try_pop('while'):
        cursor.try_skip_whitespaces()
        cursor.pop('(')
        expression = try_parse_expression(cursor)
        cursor.try_skip_whitespaces()
        cursor.pop(')')

        body = try_parse_statements_body(cursor)

        cursor.try_skip_whitespaces()

        if cursor.try_pop('else'):
            false_body = try_parse_statements_body(cursor)
        else:
            false_body = []

        return st.WhileLoop(expression=expression, body=body, false_body=false_body)

    if cursor.try_pop('do'):
        cursor.try_skip_whitespaces()
        body = try_parse_statements_body(cursor)
        cursor.try_skip_whitespaces()

        id = cursor.parse_identifier()
        assert id == 'while'
        cursor.try_skip_whitespaces()
        cursor.pop('(')
        expression = try_parse_expression(cursor)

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
        expression = try_parse_expression(cursor)
        cursor.try_skip_whitespaces()
        cursor.pop(';')
        return st.Return(expression=expression)

    tmp = cursor.copy()

    try:

        # cursor_copy = cursor.copy()
        # try:
        #     type = try_parse_type(cursor_copy)
        # except UnknownTypeException:
        #     ...
        # else:
        #     cursor.try_skip_whitespaces()
        #     variable_name = cursor.parse_identifier()
        #     cursor.skip_whitespaces()
        #     cursor.pop('=')
        #     expression = try_parse_expression(cursor)
        #     cursor.try_skip_whitespaces()
        #     cursor.pop(';')
        #     return st.Assignment(name=first_id, expression=expression)

        first_id = cursor.parse_identifier()
        cursor.try_skip_whitespaces()

        # if cursor.try_pop('='):
        #     cursor.try_skip_whitespaces()

        #     expression = try_parse_expression(cursor)
        #     cursor.try_skip_whitespaces()
        #     cursor.pop(';')
        #     return st.Assignment(name=first_id, expression=expression)

        # tmp_array = cursor.copy()

        # if cursor.try_pop('['):
        #     try:
        #         cursor.try_skip_whitespaces()
        #         index = try_parse_expression(cursor)
        #         cursor.try_skip_whitespaces()
        #         cursor.pop(']')
        #         cursor.try_skip_whitespaces()
        #         cursor.pop('=')
        #     except ParsingException:
        #         cursor._pos = tmp_array._pos
        #     else:
        #         cursor.try_skip_whitespaces()
        #         expression = try_parse_expression(cursor)
        #         cursor.try_skip_whitespaces()
        #         cursor.pop(';')
        #         return st.ArrayAssignment(name=first_id, index=index, value_expression=expression)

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

                exp = try_parse_expression(cursor)
                args.append(exp)
                cursor.try_skip_whitespaces()

            cursor.try_skip_whitespaces()
            cursor.pop(';')
            return st.FunctionCall(name=first_id, arguments=tuple(args))

        type_str = first_id

        if cursor.try_pop('*'):  # указатель
            type_str += '*'
            cursor.try_skip_whitespaces()

        if cursor.try_pop('['):
            size = cursor.pop_digits_str()
            type_str += f'[{size}]'
            cursor.pop(']')
            cursor.skip_whitespaces()

        name = cursor.parse_identifier()
        cursor.try_skip_whitespaces()
        cursor.pop('=')
        cursor.try_skip_whitespaces()
        expression = try_parse_expression(cursor)

        cursor.try_skip_whitespaces()
        cursor.pop(';')

        return st.VariableDeclaration(type=parse_type(first_id), name=name, value_expression=expression)

    except ParsingException:
        cursor._pos = tmp._pos

        result = try_parse_expression(cursor)
        cursor.try_skip_whitespaces()

        if cursor.try_pop('='):
            assert isinstance(result, st.VariableReference | st.ArrayAccess | st.PointerDereference), type(result)
            cursor.try_skip_whitespaces()
            expression = try_parse_expression(cursor)
            if isinstance(result, st.VariableReference):
                result = st.VariableAssignment(result.name, value_expression=expression)
            elif isinstance(result, st.ArrayAccess):
                assert isinstance(result.variable, st.VariableReference)
                result = st.ArrayAssignment(
                    variable_name=result.variable.name, index=result.index, value_expression=expression
                )
            elif isinstance(result, st.PointerDereference):
                result = st.PointerAssignment(
                    variable_name=result.variable_name, value_expression=expression
                )
            else:
                raise NotImplementedError(type(result))
            cursor.try_skip_whitespaces()

        cursor.pop(';')
        return result


def try_parse_statements_body(cursor: SrcCursor) -> list[st.Statement]:
    cursor.try_skip_whitespaces()
    cursor.pop('{')

    cursor.try_skip_whitespaces()

    body = list[st.Statement]()
    while not cursor.try_pop('}'):
        statement = try_parse_statement(cursor)
        body.append(statement)
        cursor.try_skip_whitespaces()

    return body


def parse_simple_type(type: str) -> type[ctypes._SimpleCData | ctypes._Pointer]:
    if type == 'int':
        return ctypes.c_int32
    else:
        raise UnknownTypeException(type)


def try_parse_type(cursor: SrcCursor) -> type[ctypes._SimpleCData | ctypes._Pointer | ctypes.Array]:
    size = None
    result = parse_simple_type(cursor.parse_identifier())

    if cursor.try_pop('['):
        cursor.try_skip_whitespaces()
        size = int(cursor.pop_digits_str())
        cursor.try_skip_whitespaces()
        result = result * size

    if cursor.try_pop('*'):
        cursor.try_skip_whitespaces()
        result = ctypes.POINTER(result)

    return result


def parse_type(type: str) -> type[ctypes._SimpleCData | ctypes._Pointer | ctypes.Array]:
    size = None
    element_type_str = type

    if type.endswith(']'):
        start_idx = type.index('[')
        size_str = type[start_idx+1:-1]
        size = int(size_str)
        element_type_str = type[:start_idx]
    elif type.endswith('*'):
        element_type_str = type[:-1]

    element_type = parse_simple_type(element_type_str)

    return element_type * size if size is not None else element_type


def try_parse_function(cursor: SrcCursor):
    cursor.try_skip_whitespaces()
    return_type = cursor.parse_identifier()
    cursor.skip_whitespaces()
    function_name = cursor.parse_identifier()
    cursor.try_skip_whitespaces()

    cursor.pop('(')
    cursor.try_skip_whitespaces()

    parameters = list[st.ParameterNameAndType]()
    first = True

    while not cursor.try_pop(')'):
        if first:
            first = False
        else:
            cursor.pop(',')
            cursor.try_skip_whitespaces()

        type = cursor.parse_identifier()
        cursor.skip_whitespaces()

        name = cursor.parse_identifier()
        cursor.try_skip_whitespaces()

        parameters.append(st.ParameterNameAndType(name=name, type=parse_simple_type(type)))

    body = try_parse_statements_body(cursor)

    return st.Function(name=function_name, return_type=parse_simple_type(return_type), parameters=parameters, body=body)


def parse_ast(src: str):
    functions = list[st.Function]()
    cursor = SrcCursor(_src=src)

    while True:
        cursor.try_skip_whitespaces()
        if cursor.remaining() == 0:
            break
        function = try_parse_function(cursor)
        functions.append(function)
    return st.AST(functions=functions)
