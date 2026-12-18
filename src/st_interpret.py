from typing import Any
import st
import ctypes


def interpret_expression(ast: st.AST, expression: st.Expression, scopes: list[dict[str, Any]]) -> Any:
    if isinstance(expression, st.NumericLiteral):
        return type(expression.value)(expression.value.value)
    elif isinstance(expression, st.CStringLiteral):
        result = (ctypes.c_uint8 * len(expression.value))()
        result.value = expression.value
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
        left = interpret_expression(ast, expression.left, scopes)
        right = interpret_expression(ast, expression.right, scopes)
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
    elif isinstance(expression, st.FunctionCall):
        if expression.name == 'print':
            print(*[interpret_expression(ast, a, scopes) for a in expression.arguments])
            return
        else:
            return interpret_function(
                ast=ast,
                function_name=expression.name,
                args=[interpret_expression(ast, a, scopes) for a in expression.arguments]
            )
    elif isinstance(expression, st.Array):
        elements = [interpret_expression(ast, e, scopes) for e in expression.elements]
        result = (ctypes.c_int32 * len(elements))()
        result.value = elements
        return result
    elif isinstance(expression, st.ArrayAccess):
        array = interpret_expression(ast, expression.variable, scopes)
        index = interpret_expression(ast, expression.index, scopes)

        assert isinstance(array, ctypes.Array)
        assert isinstance(index, ctypes.c_int32)

        return array.value[index.value]
    else:
        raise NotImplementedError(type(expression))


class ReturnValue(Exception):
    ...


class LoopContinue(Exception):
    ...


class LoopBreak(Exception):
    ...


def interpret_statements(ast: st.AST, statements: list[st.Statement], scopes: list[dict[str, Any]]):
    scopes.append(dict[str, Any]())

    for s in statements:
        if isinstance(s, st.VariableDeclaration):
            if s.name in scopes[-1]:
                raise RuntimeError(f'Variable "{s.name}" is already defined')
            scopes[-1][s.name] = interpret_expression(ast, s.value_expression, scopes)
        elif isinstance(s, st.Scope):
            interpret_statements(ast, s.body, scopes)
        elif isinstance(s, st.Conditional):
            if interpret_expression(ast, s.expression, scopes):
                interpret_statements(ast, s.true_body, scopes)
            else:
                interpret_statements(ast, s.false_body, scopes)
        elif isinstance(s, st.VariableAssignment):
            for scope in reversed(scopes):
                if s.variable_name in scope:
                    break
            else:
                raise RuntimeError(f'Variable "{s.variable_name}" is not defined')

            value = interpret_expression(ast, s.value_expression, scopes)
            scope[s.variable_name] = value
        elif isinstance(s, st.ArrayAssignment):
            for vars in reversed(scopes):
                if s.variable_name in vars:
                    array = vars[s.variable_name]
                    break
            else:
                raise RuntimeError(f'No variable "{s.variable_name}" is defined')

            index = interpret_expression(ast, s.index, scopes)
            assert isinstance(index, ctypes.c_int32)
            assert isinstance(array, ctypes.Array)
            array.value[index.value] = interpret_expression(ast, s.value_expression, scopes)
        elif isinstance(s, st.PointerAssignment):
            for scope in reversed(scopes):
                if s.variable_name in scope:
                    break
            else:
                raise RuntimeError(f'No variable "{s.variable_name}" is defined')

            value = interpret_expression(ast, s.value_expression, scopes)
            ptr_var = scope[s.variable_name]
            assert isinstance(ptr_var, ctypes._Pointer)
            ptr_var.contents.value = value.value

        elif isinstance(s, st.WhileLoop):
            while interpret_expression(ast, s.expression, scopes):
                try:
                    interpret_statements(ast, s.body, scopes)
                except LoopContinue:
                    continue
                except LoopBreak:
                    break
            else:
                if s.false_body:
                    interpret_statements(ast, s.false_body, scopes)
        elif isinstance(s, st.DoWhileLoop):
            while True:
                try:
                    interpret_statements(ast, s.body, scopes)
                    if not interpret_expression(ast, s.expression, scopes):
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
            interpret_expression(ast, s, scopes)
        elif isinstance(s, st.Return):
            if s.expression:
                raise ReturnValue(interpret_expression(ast, s.expression, scopes))
            else:
                raise ReturnValue()
        else:
            raise NotImplementedError(type(s))

    scopes.pop()


def interpret_function(
    ast: st.AST,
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
        return e.args[0].value
