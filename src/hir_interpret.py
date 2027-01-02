import hir as hir
import ctypes
from typing import Any
from dataclasses import dataclass


class NotReturned(Exception):
    ...


@dataclass
class Context():
    hir: 'hir.Hir'
    external_functions: dict[str, 'ctypes._NamedFuncPointer']


def interpret_hir(h: hir.Hir, entrypoint: str, args: list[Any], libraries: list[str] | None = None):
    libraries = [f'lib{lib}.so' for lib in (libraries or [])]
    libraries.append('libc.so.6')

    loaded_libraries = {
        lib_name: ctypes.CDLL(lib_name) for lib_name in libraries
    }

    def load_extern_function(f: hir.ExternalFunction) -> 'ctypes._NamedFuncPointer':
        for lib in loaded_libraries.values():
            try:
                ef = getattr(lib, f.name)
                break
            except AttributeError:
                ...
        else:
            raise RuntimeError(f'Couldn\'t load external function \"{f.name}\"')

        ef.argtypes = [p.type for p in f.parameters]
        ef.restype = f.return_type
        return ef

    external_functions = {
        f.name: load_extern_function(f)
        for f in h.functions if isinstance(f, hir.ExternalFunction)
    }

    main = next(f for f in h.functions if f.name == entrypoint)
    if isinstance(main, hir.ExternalFunction):
        raise RuntimeError(f'Function \"{main.name}\" is external')

    ctx = Context(h, external_functions)

    return interpret_function(ctx, main, args)


def interpret_function(ctx: Context, function: hir.DefinedFunction, args: list[Any]) -> Any:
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
            elif expression.op == '!':
                assert isinstance(operand, ctypes._SimpleCData)
                return type(operand)(not operand)
            else:
                raise NotImplementedError()
        elif isinstance(expression, hir.BinaryOperator):
            left = interpret_expression(expression.left_operand)
            right = interpret_expression(expression.right_operand)

            assert isinstance(left, ctypes._SimpleCData), (type(left), expression)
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
            elif expression.op == '!=':
                return result_type(left.value != right.value)
            elif expression.op == '>>':
                return result_type(left.value >> right.value)
            elif expression.op == '<<':
                return result_type(left.value << right.value)
            elif expression.op == '&':
                return result_type(left.value & right.value)
            elif expression.op == '|':
                return result_type(left.value | right.value)
            raise NotImplementedError(expression.op)
        elif isinstance(expression, hir.Variable):
            return vars[expression.name]
        elif isinstance(expression, hir.Literal):
            return type(expression.value)(expression.value.value)
        elif isinstance(expression, hir.Array):
            return expression.tp()
        elif isinstance(expression, hir.ArrayAccess):
            array = interpret_expression(expression.varialbe)
            assert isinstance(array, ctypes.Array)
            index = interpret_expression(expression.index)
            assert isinstance(index, ctypes.c_int32)
            return array._type_(array[index.value])
        elif isinstance(expression, hir.StructMemberAccess):
            instance = interpret_expression(expression.variable)
            assert isinstance(instance, ctypes.Structure)
            element_type = expression.result_type()
            field: ctypes._CField = getattr(type(instance), expression.member_name)
            return element_type.from_buffer(instance, field.offset)
        elif isinstance(expression, hir.FunctionCall):
            args = [interpret_expression(a) for a in expression.arguments]
            f = next(f for f in ctx.hir.functions if f.name == expression.name)
            if isinstance(f, hir.ExternalFunction):
                return expression.return_tp(ctx.external_functions[f.name](*args))
            else:
                return interpret_function(ctx, f, args)
        elif isinstance(expression, hir.StructInstanceCreation):
            result = expression.tp()
            return result
        elif isinstance(expression, hir.Cast):
            value = interpret_expression(expression.expression)
            return expression.dst_type(value.value)
        else:
            raise NotImplementedError(type(expression))

    bb = function.base_blocks[0]

    while True:
        for insn in bb.instructions:
            if isinstance(insn, hir.Assignment):
                def copy_ctype(v: Any):
                    if isinstance(v, ctypes._SimpleCData):
                        return type(v)(v.value)
                    elif isinstance(v, ctypes.Array):
                        return type(v)(*[v for v in v])
                    elif isinstance(v, ctypes.Structure):
                        data_members = [
                            copy_ctype(getattr(v, f[0]))
                            if not issubclass(f[1], ctypes._SimpleCData)
                            else getattr(v, f[0])
                            for f in v._fields_
                        ]
                        return type(v)(*data_members)
                    elif isinstance(v, int | float):
                        return v
                    else:
                        raise NotImplementedError(type(v))
                value = interpret_expression(insn.value)
                vars[insn.dst.name] = copy_ctype(value)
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
            elif isinstance(insn, hir.FunctionCall | hir.ProcedureCall):
                args = [interpret_expression(a) for a in insn.arguments]
                f = next(f for f in ctx.hir.functions if f.name == insn.name)

                if isinstance(f, hir.ExternalFunction):
                    ctx.external_functions[f.name](*args)
                else:
                    interpret_function(ctx, f, args)
            elif isinstance(insn, hir.StructMemberAssignment):
                object_instance = interpret_expression(insn.variable)
                value = interpret_expression(insn.value)
                setattr(object_instance, insn.member_name, value)
            else:
                raise NotImplementedError(type(insn))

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
