import st
import ctypes
from typing import Any
from dataclasses import dataclass


@dataclass
class Context():
    ast: st.AST
    external_functions: dict[str, ctypes._NamedFuncPointer]
    structures: dict[str, type[ctypes.Structure]]


def interpret_ast(ast: st.AST, entrypoint: str = 'main'):
    libc = ctypes.CDLL('libc.so.6')

    def load_extern_function(f: st.ExternalFunction) -> ctypes._NamedFuncPointer:
        ef = getattr(libc, f.name)
        ef.argtypes = [p.type for p in f.parameters]
        return ef

    external_functions = {
        f.name: load_extern_function(f)
        for f in ast.functions if isinstance(f, st.ExternalFunction)
    }

    structures = dict[str, type[ctypes.Structure]]()
    for s in ast.structs:
        structures[s.name] = s.ctypes_type

    ctx = Context(ast, external_functions, structures)

    return interpret_function(ctx, entrypoint, [])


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
        return e.args[0].value


def interpret_expression(ctx: Context, expression: st.Expression, scopes: list[dict[str, Any]]) -> Any:
    if isinstance(expression, st.NumericLiteral):
        tp = type(expression.value)
        result = tp(expression.value.value)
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
        right = interpret_expression(ctx, expression.right, scopes)
        assert isinstance(left, ctypes.c_int32), type(left)
        assert isinstance(right, ctypes.c_int32), type(right)
        if expression.op == '+':
            return ctypes.c_int32(left.value + right.value)
        elif expression.op == '-':
            return ctypes.c_int32(left.value - right.value)
        elif expression.op == '*':
            return ctypes.c_int32(left.value * right.value)
        elif expression.op == '/':
            return ctypes.c_int32(left.value // right.value)
        elif expression.op == '>':
            return ctypes.c_int32(left.value > right.value)
        elif expression.op == '<':
            return ctypes.c_int32(left.value < right.value)
        elif expression.op == '==':
            return ctypes.c_int32(left.value == right.value)
        elif expression.op == '>>':
            return ctypes.c_int32(left.value >> right.value)
        elif expression.op == '<<':
            return ctypes.c_int32(left.value << right.value)
        elif expression.op == '&':
            return ctypes.c_int32(left.value & right.value)
        elif expression.op == '|':
            return ctypes.c_int32(left.value | right.value)
        raise NotImplementedError()

    elif isinstance(expression, st.Cast):
        value = interpret_expression(ctx, expression.expression, scopes)
        return expression.dst_type(value)

    elif isinstance(expression, st.InstanceCreation):
        assert issubclass(expression.dst_type, ctypes.Structure)
        args = [interpret_expression(ctx, a, scopes) for a in expression.args]
        return expression.dst_type(*args)

    elif isinstance(expression, st.FunctionCall):
        external_function = ctx.external_functions.get(expression.name)
        args = [interpret_expression(ctx, a, scopes) for a in expression.arguments]

        if external_function:
            return external_function(*args)

        return interpret_function(ctx=ctx, function_name=expression.name, args=args)

    elif isinstance(expression, st.Array):
        elements = [interpret_expression(ctx, e, scopes) for e in expression.elements]
        result = (ctypes.c_int32 * len(elements))(*elements)
        return result

    elif isinstance(expression, st.ArrayAccess):
        array = interpret_expression(ctx, expression.variable, scopes)
        index = interpret_expression(ctx, expression.index, scopes)

        assert isinstance(array, ctypes.Array)
        assert isinstance(index, ctypes.c_int32)

        return array._type_(array[index.value])

    elif isinstance(expression, st.StructMemberAccess):
        object = interpret_expression(ctx, expression.variable, scopes)
        assert isinstance(object, ctypes.Structure)
        result_type = next(f[1] for f in object._fields_ if f[0] == expression.member_name)
        return result_type(getattr(object, expression.member_name))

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
            assert type(value) is s.type, (type(value), s.type)
            if isinstance(value, ctypes._SimpleCData):
                scopes[-1][s.name] = type(value)(value.value)
            elif isinstance(value, ctypes.Array):
                scopes[-1][s.name] = type(value)(*[e for e in value])
            else:
                raise NotImplementedError()
        elif isinstance(s, st.Scope):
            interpret_statements(ctx, s.body, scopes)
        elif isinstance(s, st.Conditional):
            if interpret_expression(ctx, s.expression, scopes):
                interpret_statements(ctx, s.true_body, scopes)
            else:
                interpret_statements(ctx, s.false_body, scopes)
        elif isinstance(s, st.VariableAssignment):
            for scope in reversed(scopes):
                if s.variable_name in scope:
                    break
            else:
                raise RuntimeError(f'Variable "{s.variable_name}" is not defined')

            value = interpret_expression(ctx, s.value_expression, scopes)
            assert type(scope[s.variable_name]) is type(value)
            var = scope[s.variable_name]
            assert isinstance(var, ctypes._SimpleCData)
            var.value = value.value
        elif isinstance(s, st.ArrayAssignment):
            for vars in reversed(scopes):
                if s.variable_name in vars:
                    array = vars[s.variable_name]
                    break
            else:
                raise RuntimeError(f'No variable "{s.variable_name}" is defined')

            index = interpret_expression(ctx, s.index, scopes)
            assert isinstance(index, ctypes.c_int32)
            assert isinstance(array, ctypes.Array)
            array[index.value] = interpret_expression(ctx, s.value_expression, scopes)
        elif isinstance(s, st.PointerAssignment):
            for scope in reversed(scopes):
                if s.variable_name in scope:
                    break
            else:
                raise RuntimeError(f'No variable "{s.variable_name}" is defined')

            value = interpret_expression(ctx, s.value_expression, scopes)
            ptr_var = scope[s.variable_name]
            assert isinstance(ptr_var, ctypes._Pointer)
            ptr_var.contents.value = value.value
        elif isinstance(s, st.StructMemberAssignment):
            for scope in reversed(scopes):
                if s.variable_name in scope:
                    break
            else:
                raise RuntimeError(f'No variable "{s.variable_name}" is defined')
            value = interpret_expression(ctx, s.value_expression, scopes)
            object_var = scope[s.variable_name]
            assert isinstance(object_var, ctypes.Structure)
            setattr(object_var, s.memeber_name, value.value)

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
