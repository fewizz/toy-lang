import hir
import ctypes
from typing import Any


class NotReturned(Exception):
    ...


def interpret_hir(functions: list[hir.Function], entrypoint: str, args: list[Any]):
    main = next(f for f in functions if f.name == entrypoint)
    interpret_function(main, args, functions)


def interpret_function(function: hir.Function, args: list[Any], functions: list[hir.Function]) -> Any:
    vars = dict[str, Any]()
    for p, a in zip(function.parameters, args):
        vars[p.name] = a

    def interpret_expression(expression: hir.Expression):
        if isinstance(expression, hir.UnaryOperator):
            operand = interpret_expression(expression.operand)

            if expression.op == '*':
                assert isinstance(operand, ctypes._Pointer)
                return operand.contents
            elif expression.op == '&':
                assert isinstance(operand, ctypes._SimpleCData)
                return ctypes.pointer(operand)
            else:
                raise NotImplementedError()
        elif isinstance(expression, hir.BinaryOperator):
            left = interpret_expression(expression.left_operand)
            right = interpret_expression(expression.right_operand)

            assert isinstance(left, ctypes._SimpleCData)
            assert type(left) is type(right)
            result_type = type(left)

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
            raise NotImplementedError()
        elif isinstance(expression, hir.Variable):
            return vars[expression.name]
        elif isinstance(expression, hir.Literal):
            return type(expression.value)(expression.value.value)
        elif isinstance(expression, hir.Array):
            return (expression.type * expression.size)()
        elif isinstance(expression, hir.ArrayAccess):
            array = interpret_expression(expression.varialbe)
            assert isinstance(array, ctypes.Array)
            index = interpret_expression(expression.index)
            assert isinstance(index, ctypes.c_int32)
            return array[index.value]
        elif isinstance(expression, hir.FunctionCall):
            ...
        else:
            raise NotImplementedError(type(expression))

    bb = function.base_blocks[0]

    while True:
        for insn in bb.instructions:
            if isinstance(insn, hir.Assignment):
                vars[insn.dst.name] = interpret_expression(insn.value)
            elif isinstance(insn, hir.ArrayAssignment):
                array = interpret_expression(insn.variable)
                assert isinstance(array, ctypes.Array)
                index = interpret_expression(insn.index)
                assert isinstance(index, ctypes.c_int32)
                value = interpret_expression(insn.value)
                array[index.value] = value
            elif isinstance(insn, hir.PointerAssignment):
                ptr = vars[insn.variable.name]
                value = interpret_expression(insn.value)
                assert isinstance(ptr, ctypes._Pointer)
                assert isinstance(value, ctypes._SimpleCData)
                ptr.contents.value = value.value
            elif isinstance(insn, hir.FunctionCall):
                args = [interpret_expression(a) for a in insn.arguments]
                if insn.name == 'print':
                    print(*args)
                else:
                    interpret_function(next(f for f in functions if f.name == insn.name), args, functions)
            else:
                raise NotImplementedError()

        if isinstance(bb.jump, hir.UnconditionalJump):
            bb = bb.jump.bb
        elif isinstance(bb.jump, hir.ConditionalJump):
            if interpret_expression(bb.jump.value):
                bb = bb.jump.true_bb
            else:
                bb = bb.jump.false_bb
        elif isinstance(bb.jump, hir.Return):
            if bb.jump.value is not None:
                return interpret_expression(bb.jump.value)
            return
        else:
            raise NotImplementedError()

    raise NotReturned()
