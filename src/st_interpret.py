import st
import ctypes
from typing import Any
from dataclasses import dataclass


@dataclass
class Context():
    ast: st.AST
    external_functions: 'dict[str, ctypes._NamedFuncPointer]'
    types: dict[st.Type, type[ctypes._SimpleCData | ctypes.Array | ctypes.Structure]]


def get_c_type(type: st.Type, ctx: Context) -> type[ctypes._SimpleCData | ctypes.Array | ctypes.Structure]:
    result = ctx.types.get(type)
    if result is not None:
        return result

    if isinstance(type, st.BuiltinType):
        result = type.ctype
    elif isinstance(type, st.ArrayType):
        result = get_c_type(type.element_type, ctx) * type.size
    elif isinstance(type, st.StructType):
        struct = ctx.ast.structs[type.name]

        class S(ctypes.Structure):
            _fields_ = [
                (f.name, get_c_type(f.type, ctx)) for f in struct.data_members
            ]
        result = S
    else:
        raise NotImplementedError(type)

    ctx.types[type] = result
    return result


def interpret_ast(ast: st.AST, entrypoint: str = 'main', args: list[Any] | None = None):
    libc = ctypes.CDLL('libc.so.6')

    def load_extern_function(f: st.ExternalFunction) -> 'ctypes._NamedFuncPointer':
        ef = getattr(libc, f.name)
        ef.argtypes = [p.type for p in f.parameters]
        return ef

    external_functions = {
        f.name: load_extern_function(f)
        for f in ast.functions if isinstance(f, st.ExternalFunction)
    }

    ctx = Context(ast, external_functions, types=dict())

    return interpret_function(ctx, entrypoint, args=args)


def interpret_function(
    ctx: Context,
    function_name: str,
    args: list[Any] | None = None
) -> Any | None:
    func = next((f for f in ctx.ast.functions if f.name == function_name), None)
    if func is None:
        raise RuntimeError(f'Couldn\'t find function "{function_name}"')
    if isinstance(func, st.ExternalFunction):
        raise RuntimeError(f'Can\'t interpret external function "{function_name}"')

    variables: dict[str, Any] = {
        k: v for k, v in
        zip([p.name for p in func.parameters], args)
    } if args else dict[str, Any]()

    try:
        interpret_statements(ctx, func.body, [variables])
    except ReturnValue as e:
        return e.args[0]


def interpret_expression(ctx: Context, expression: st.Expression, scopes: list[dict[str, Any]]) -> Any:
    if isinstance(expression, st.NumericLiteral):
        value = expression.value
        result = type(value)(value.value)  # type: ignore
        return result

    elif isinstance(expression, st.CStringLiteral):
        tp = (ctypes.c_uint8 * len(expression.value))
        result = tp(*[b for b in expression.value])
        return result

    elif isinstance(expression, st.VariableReference):
        for scope in reversed(scopes):
            if expression.name in scope:
                return scope[expression.name]
        raise RuntimeError(f'No variable "{expression.name}" is defined')

    elif isinstance(expression, st.VariablePointer):
        for scope in reversed(scopes):
            if expression.variable_name in scope:
                variable = scope[expression.variable_name]
                ptr = ctypes.pointer(variable)
                return ptr
        raise RuntimeError(f'No variable "{expression.variable_name}" is defined')

    elif isinstance(expression, st.PointerDereference):
        for scope in reversed(scopes):
            if expression.variable_name in scope:
                variable = scope[expression.variable_name]
                assert isinstance(variable, ctypes._Pointer)
                return variable.contents
        raise RuntimeError(f'No variable "{expression.variable_name}" is defined')

    elif isinstance(expression, st.BinaryOp):
        left = interpret_expression(ctx, expression.left, scopes)
        assert isinstance(left, ctypes._SimpleCData), type(left)
        result_type = type(left)

        if expression.op == '||':
            if left:
                return result_type(1)
            return interpret_expression(ctx, expression.right, scopes)

        elif expression.op == '&&':
            if not left:
                return result_type(0)
            return interpret_expression(ctx, expression.right, scopes)

        right = interpret_expression(ctx, expression.right, scopes)
        assert type(left) is type(right), (type(left), type(right))

        if expression.op == '+':
            return result_type(left.value + right.value)
        elif expression.op == '-':
            return result_type(left.value - right.value)
        elif expression.op == '*':
            return result_type(left.value * right.value)
        elif expression.op == '/':
            return result_type(left.value // right.value)
        elif expression.op == '>':
            return result_type(left.value > right.value)
        elif expression.op == '<':
            return result_type(left.value < right.value)
        elif expression.op == '==':
            return result_type(left.value == right.value)
        elif expression.op == '>>':
            return result_type(left.value >> right.value)
        elif expression.op == '<<':
            return result_type(left.value << right.value)
        elif expression.op == '&':
            return result_type(left.value & right.value)
        elif expression.op == '|':
            return result_type(left.value | right.value)
        raise NotImplementedError(expression.op)

    elif isinstance(expression, st.Cast):
        value = interpret_expression(ctx, expression.expression, scopes)
        assert isinstance(expression.dst_type, st.BuiltinType)
        assert isinstance(value, ctypes._SimpleCData)
        return expression.dst_type.ctype(value.value)

        # ptr = ctypes.pointer(value)
        # ptr = ctypes.cast(ptr, ctypes.POINTER(get_c_type(expression.dst_type, ctx)))
        # return ptr.contents

    elif isinstance(expression, st.FunctionCall):
        external_function = ctx.external_functions.get(expression.name)
        args = [interpret_expression(ctx, a, scopes) for a in expression.arguments]

        if struct := ctx.ast.structs.get(expression.name):
            struct_ctype = get_c_type(st.StructType(name=struct.name), ctx)
            assert issubclass(struct_ctype, ctypes.Structure), type(struct_ctype)
            return struct_ctype(*args)

        if external_function:
            return external_function(*args)

        return interpret_function(ctx=ctx, function_name=expression.name, args=args)

    elif isinstance(expression, st.Array):
        elements = [interpret_expression(ctx, e, scopes) for e in expression.elements]
        element_type = type(elements[0])
        assert all(isinstance(e, element_type) for e in elements)
        result = (element_type * len(elements))(*elements)
        return result

    elif isinstance(expression, st.ArrayAccess):
        array = interpret_expression(ctx, expression.variable, scopes)
        index = interpret_expression(ctx, expression.index, scopes)

        assert isinstance(array, ctypes.Array)
        assert isinstance(index, ctypes.c_int32)

        element_type = array._type_
        return element_type.from_buffer(array, ctypes.sizeof(element_type)*index.value)

    elif isinstance(expression, st.StructMemberAccess):
        object_instance = interpret_expression(ctx, expression.variable, scopes)
        assert isinstance(object_instance, ctypes.Structure)

        member_type = next(f[1] for f in object_instance._fields_ if f[0] == expression.member_name)
        member_info: ctypes._CField = getattr(type(object_instance), expression.member_name)

        return member_type.from_buffer(object_instance, member_info.offset)

    else:
        raise NotImplementedError(type(expression))


class ReturnValue(Exception):
    ...


class LoopContinue(Exception):
    ...


class LoopBreak(Exception):
    ...


def interpret_statements(ctx: Context, statements: list[st.Statement], scopes: list[dict[str, Any]]):
    scopes.append(dict[str, Any]())

    for s in statements:
        if isinstance(s, st.VariableDefinition):
            if s.name in scopes[-1]:
                raise RuntimeError(f'Variable "{s.name}" is already defined')
            value = interpret_expression(ctx, s.value_expression, scopes)
            assert type(value) is get_c_type(s.type, ctx), (type(value), s.type)
            if isinstance(value, ctypes._SimpleCData):
                scopes[-1][s.name] = type(value)(value.value)
            elif isinstance(value, ctypes.Array):
                scopes[-1][s.name] = type(value)(*[e for e in value])
            elif isinstance(value, ctypes.Structure):
                scopes[-1][s.name] = value  # type(value)(*[e for e in value])
            else:
                raise NotImplementedError()
        elif isinstance(s, st.Scope):
            interpret_statements(ctx, s.body, scopes)
        elif isinstance(s, st.Conditional):
            if interpret_expression(ctx, s.expression, scopes):
                interpret_statements(ctx, s.true_body, scopes)
            else:
                interpret_statements(ctx, s.false_body, scopes)
        elif isinstance(s, st.Assignment):
            var = interpret_expression(ctx, s.dst_expression, scopes)
            value = interpret_expression(ctx, s.value_expression, scopes)

            if isinstance(var, ctypes._SimpleCData):
                var.value = value.value
            elif isinstance(var, ctypes.Structure):
                for v in var._fields_:
                    setattr(var, v[0], getattr(value, v[0]))
            else:
                raise NotImplementedError(type(var))

        elif isinstance(s, st.WhileLoop):
            while interpret_expression(ctx, s.expression, scopes):
                try:
                    interpret_statements(ctx, s.body, scopes)
                except LoopContinue:
                    continue
                except LoopBreak:
                    break
            else:
                if s.false_body:
                    interpret_statements(ctx, s.false_body, scopes)
        elif isinstance(s, st.DoWhileLoop):
            while True:
                try:
                    interpret_statements(ctx, s.body, scopes)
                    if not interpret_expression(ctx, s.expression, scopes):
                        break
                except LoopContinue:
                    continue
                except LoopBreak:
                    break
        elif isinstance(s, st.LoopContinue):
            raise LoopContinue()
        elif isinstance(s, st.LoopBreak):
            raise LoopBreak()
        elif isinstance(s, st.Expression):
            interpret_expression(ctx, s, scopes)
        elif isinstance(s, st.Return):
            if s.expression:
                raise ReturnValue(interpret_expression(ctx, s.expression, scopes))
            else:
                raise ReturnValue()
        else:
            raise NotImplementedError(type(s))

    scopes.pop()
