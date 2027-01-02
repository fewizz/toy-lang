import hir
import ctypes
import asm_x86_64
import hir_format
import math
from asm_x86_64 import (
    RAX, RBX, RDI, RSP, RBP, RSI, RDX, RCX, XMM0, XMM1, XMM2, XMM3, R8, R9, get_a, get_b, get_c,
    MemRef, Constant, Register
)
from typing import Any
from dataclasses import dataclass


def ctype_is_int(type: type[Any]):
    return type in (
        ctypes.c_int64, ctypes.c_int32, ctypes.c_int16, ctypes.c_int8,
        ctypes.c_uint64, ctypes.c_uint32, ctypes.c_uint16, ctypes.c_uint8
    )


def translate_function(f: hir.DefinedFunction, asm: asm_x86_64.x86_64_ASMFunctionBuilder):

    @dataclass
    class StackAllocInfo:
        rsp_offset: int
        size: int
        count: int

    def stack_alloc(size: int, count: int = 1):
        offset = 0
        if stack_allocs:
            offset = stack_allocs[-1].rsp_offset
        offset += size * count
        result = StackAllocInfo(
            rsp_offset=offset,
            size=size,
            count=count
        )
        stack_allocs.append(result)
        return result

    stack_allocs = list[StackAllocInfo]()
    alloc_info_by_var = dict[str, StackAllocInfo]()

    rbp_offset = stack_alloc(8).rsp_offset
    asm.mov(MemRef(RSP, -rbp_offset, size=8), RBP)
    asm.mov(RBP, RSP)

    # Перекидываем аргументы на стек
    int_arg_idx = 0

    for param in f.parameters:
        param_size = ctypes.sizeof(param.type)
        if ctype_is_int(param.type):
            alloc_info = stack_alloc(param_size)
            asm.mov(RAX, {
                0: RDI,
                1: RSI,
                2: RDX,
                3: RCX,
                4: R8,
                5: R9
            }[int_arg_idx])
            asm.mov(MemRef(RSP, -alloc_info.rsp_offset, param_size), get_a(param_size))
            alloc_info_by_var[param.name] = alloc_info
            int_arg_idx += 1
        else:
            raise NotImplementedError(param)

    def label(bb: hir.BaseBlock):
        idx = f.base_blocks.index(bb)
        return f'.L{idx}'

    def function_call(insn: hir.ProcedureCall):
        int_args = list[Register | Constant | MemRef]()
        float_args = list[MemRef | Register]()

        for arg in insn.arguments:
            arg_type = arg.result_type()
            asm_arg = literal_or_var(arg)
            if ctype_is_int(arg_type) or issubclass(arg_type, ctypes._Pointer | ctypes.Array):
                int_args.append(asm_arg)
            elif arg_type in (ctypes.c_float, ctypes.c_double):
                if isinstance(asm_arg, Constant):
                    offset = stack_alloc(4).rsp_offset
                    new_asm_arg = MemRef(RSP, -offset, size=4)
                    asm.mov(new_asm_arg, asm_arg)
                    asm_arg = new_asm_arg
                float_args.append(asm_arg)
            else:
                raise NotImplementedError(arg_type)

        for int_arg_idx, int_arg in enumerate(int_args):
            asm.mov({
                0: RDI,
                1: RSI,
                2: RDX,
                3: RCX,
                4: R8,
                5: R9
            }[int_arg_idx], int_arg)

        if len(float_args) >= 1:
            asm.movd(XMM0, float_args[0])
        if len(float_args) >= 2:
            asm.movd(XMM1, float_args[1])
        if len(float_args) >= 3:
            asm.movd(XMM2, float_args[2])
        if len(float_args) >= 4:
            asm.movd(XMM3, float_args[3])
        if len(float_args) >= 5:
            raise NotImplementedError()

        stack_end = stack_allocs[-1].rsp_offset + 8
        if stack_end % 16 > 0:
            stack_end += 16 - (stack_end % 16)
        asm.sub(RSP, Constant(stack_end+8, size=8))
        asm.call(insn.name)
        asm.mov(RSP, RBP)

    def literal_or_var(e: hir.Expression, dst_opnd: MemRef | None = None) -> Register | Constant | MemRef:
        if isinstance(e, hir.UnaryOperator):
            var = literal_or_var(e.operand)
            if e.op == '&':
                dst_offset = stack_alloc(8).rsp_offset
                assert isinstance(var, MemRef)
                asm.mov(RAX, var.operand)
                asm.sub(RAX, Constant(-var.offset, size=8))
                result = MemRef(RSP, -dst_offset, size=8)
                asm.mov(result, RAX)
            elif e.op == '*':
                dst_offset = stack_alloc(var.size).rsp_offset
                assert isinstance(e.operand, hir.Variable)
                element_type = e.result_type()
                element_size = ctypes.sizeof(element_type)
                a = get_a(element_size)
                asm.mov(RAX, var)
                asm.mov(a, MemRef(RAX, 0, element_size))
                result = MemRef(RSP, -dst_offset, element_size)
                asm.mov(result, a)
            else:
                raise NotImplementedError(e.op)

            return result

        elif isinstance(e, hir.BinaryOperator):
            left = literal_or_var(e.left_operand)
            right = literal_or_var(e.right_operand)

            left_operand_ctype = e.left_operand.result_type()
            right_operand_ctype = e.right_operand.result_type()
            left_operand_ptype = type(left_operand_ctype().value)
            right_operand_ptype = type(right_operand_ctype().value)
            assert left_operand_ptype is right_operand_ptype

            assert left.size == right.size, (left, right)

            if dst_opnd is None:
                dst_offset = stack_alloc(left.size).rsp_offset
                dst_opnd = MemRef(RSP, -dst_offset, left.size)

            if e.op == '+':
                if issubclass(left_operand_ptype, int):
                    a = get_a(left.size)
                    asm.mov(a, left)
                    asm.add(a, right)
                    asm.mov(dst_opnd, a)
                elif issubclass(left_operand_ptype, float):
                    if isinstance(left, Constant):
                        asm.mov(get_a(left.size), left)
                        left = get_a(left.size)
                    if isinstance(right, Constant):
                        asm.mov(get_b(right.size), right)
                        right = get_b(right.size)

                    if issubclass(left_operand_ctype, ctypes.c_float):
                        asm.movd(XMM0, left)
                        asm.movd(XMM1, right)
                        asm.addss(XMM0, XMM1)
                        asm.movd(dst_opnd, XMM0)
                    elif issubclass(left_operand_ctype, ctypes.c_double):
                        asm.movq(XMM0, left)
                        asm.movq(XMM1, right)
                        asm.addsd(XMM0, XMM1)
                        asm.movq(dst_opnd, XMM0)
                    else:
                        raise NotImplementedError(left_operand_ctype)
                else:
                    raise NotImplementedError(left_operand_ptype)
            elif e.op == '-':
                assert issubclass(left_operand_ptype, int), e.left_operand
                a = get_a(left.size)
                asm.mov(a, left)
                asm.sub(a, right)
                asm.mov(dst_opnd, a)
            elif e.op == '*':
                assert issubclass(left_operand_ptype, int), e.left_operand
                a = get_a(left.size)
                asm.mov(a, left)
                if isinstance(right, Constant):
                    b = get_b(left.size)
                    asm.mov(b, right)
                    right = b
                if e.left_operand.result_type() in (ctypes.c_int8, ctypes.c_int16, ctypes.c_int32, ctypes.c_int64):
                    asm.imul(right)
                else:
                    asm.mul(right)
                asm.mov(dst_opnd, a)
            elif e.op == '/':
                assert issubclass(left_operand_ptype, int), e.left_operand
                a = get_a(left.size)
                asm.mov(a, left)
                if isinstance(right, Constant):
                    b = get_b(left.size)
                    asm.mov(b, right)
                    right = b
                if e.left_operand.result_type() in (ctypes.c_int8, ctypes.c_int16, ctypes.c_int32, ctypes.c_int64):
                    asm.idiv(right)
                else:
                    asm.div(right)
                asm.mov(dst_opnd, a)
            elif e.op == '!=':
                assert issubclass(left_operand_ptype, int), e.left_operand
                asm.mov(RAX, Constant(0, size=4))
                asm.cmp(left, right)
                asm.set_ne('al')
                asm.mov(dst_opnd, get_a(dst_opnd.size))
            elif e.op == '==':
                assert issubclass(left_operand_ptype, int), e.left_operand
                asm.mov(RAX, Constant(0, size=4))
                asm.cmp(left, right)
                asm.set_e('al')
                asm.mov(dst_opnd, get_a(dst_opnd.size))
            elif e.op == '<':
                assert issubclass(left_operand_ptype, int), e.left_operand
                asm.mov(RAX, Constant(0, size=4))
                asm.mov(get_b(left.size), left)
                asm.cmp(get_b(left.size), right)
                asm.set_l('al')
                asm.mov(dst_opnd, get_a(dst_opnd.size))
            elif e.op == '>':
                assert issubclass(left_operand_ptype, int), e.left_operand
                asm.mov(RAX, Constant(0, size=4))
                asm.mov(get_b(left.size), left)
                asm.cmp(get_b(left.size), right)
                asm.set_g('al')
                asm.mov(dst_opnd, get_a(dst_opnd.size))
            else:
                raise NotImplementedError(e.op)
            return dst_opnd

        elif isinstance(e, hir.Cast):
            src_opnd = literal_or_var(e.expression)

            src_type = e.expression.result_type()
            dst_type = e.result_type()

            src_size = ctypes.sizeof(src_type)
            dst_size = ctypes.sizeof(dst_type)

            assert src_opnd.size == src_size, (src_opnd, src_type)

            a = get_a(src_size)
            b = get_b(dst_size)

            if dst_opnd is None:
                result_offset = stack_alloc(dst_size).rsp_offset
                dst_opnd = MemRef(RSP, -result_offset, dst_size)

            if src_size < dst_size:
                asm.mov(a, src_opnd)
                asm.movsx(b, a)
            elif src_size > dst_size:
                asm.mov(get_b(src_size), src_opnd)
            else:
                raise RuntimeError()

            asm.mov(dst_opnd, b)
            return dst_opnd

        elif isinstance(e, hir.Literal):
            value = e.value.value
            if isinstance(value, float):
                if isinstance(e.value, ctypes.c_float):
                    ptr = ctypes.cast(ctypes.pointer(e.value), ctypes.POINTER(ctypes.c_uint32))
                elif isinstance(e.value, ctypes.c_double):
                    ptr = ctypes.cast(ctypes.pointer(e.value), ctypes.POINTER(ctypes.c_uint64))
                else:
                    raise NotImplementedError(e.value)
                value = ptr.contents.value
            assert isinstance(value, int), type(value)
            return Constant(value, ctypes.sizeof(e.value))

        elif isinstance(e, hir.Variable):
            alloc_info = alloc_info_by_var[e.name]
            return MemRef(RSP, -alloc_info.rsp_offset, alloc_info.size)

        elif isinstance(e, hir.Array):
            data_offset = stack_alloc(ctypes.sizeof(e.element_type), e.length).rsp_offset
            if dst_opnd is None:
                ptr_offset = stack_alloc(8).rsp_offset
                dst_opnd = MemRef(RSP, -ptr_offset, size=8)
            asm.mov(RAX, RSP)
            asm.sub(RAX, Constant(data_offset, size=8))
            asm.mov(dst_opnd, RAX)
            return dst_opnd

        elif isinstance(e, hir.StructInstanceCreation):
            instance_offset = stack_alloc(ctypes.sizeof(e.tp)).rsp_offset
            if dst_opnd is None:
                ptr_dst = stack_alloc(8).rsp_offset
                dst_opnd = MemRef(RSP, -ptr_dst, size=8)
            asm.mov(RAX, RSP)
            asm.sub(RAX, Constant(instance_offset, size=8))
            asm.mov(dst_opnd, RAX)
            return dst_opnd

        elif isinstance(e, hir.StructMemberAccess):
            struct_type = e.variable.result_type()
            assert issubclass(struct_type, ctypes.Structure)
            field: ctypes._CField = getattr(struct_type, e.member_name)
            element_type = e.result_type()

            instance_ptr_opnd = literal_or_var(e.variable)
            asm.mov(RAX, instance_ptr_opnd)

            if issubclass(element_type, ctypes.Structure | ctypes.Array):
                if dst_opnd is None:
                    result_ptr_offset = stack_alloc(8).rsp_offset
                    dst_opnd = MemRef(RSP, -result_ptr_offset, 8)
                asm.add(RAX, Constant(field.offset, 8))
                asm.mov(dst_opnd, RAX)
                return dst_opnd
            else:
                if dst_opnd is None:
                    result_offset = stack_alloc(field.size).rsp_offset
                    dst_opnd = MemRef(RSP, -result_offset, field.size)
                b = get_b(field.size)
                asm.mov(b, MemRef(RAX, field.offset, field.size))
                asm.mov(dst_opnd, b)
                return dst_opnd

        elif isinstance(e, hir.ArrayAccess):
            array_opnd = literal_or_var(e.varialbe)
            index_opnd = literal_or_var(e.index)

            element_type = e.result_type()
            element_size = ctypes.sizeof(element_type)
            assert element_size.bit_count() == 1  # power of 2

            b = get_b(index_opnd.size)
            if b is not RBX:
                asm.mov(RBX, Constant(0, size=8))
            asm.mov(b, index_opnd)
            asm.shl(RBX, int(math.log2(element_size)))

            assert array_opnd.size == 8

            asm.mov(RAX, array_opnd)
            asm.add(RAX, RBX)
            b = get_b(element_size)
            asm.mov(b, MemRef(RAX, 0, size=element_size))

            if dst_opnd is None:
                dst_offset = stack_alloc(element_size).rsp_offset
                dst_opnd = MemRef(RSP, -dst_offset, size=element_size)

            asm.mov(dst_opnd, b)
            return dst_opnd

        elif isinstance(e, hir.FunctionCall):
            return_type_size = ctypes.sizeof(e.return_tp)
            dst_offset = stack_alloc(return_type_size).rsp_offset

            function_call(e)

            result = MemRef(RSP, -dst_offset, return_type_size)
            asm.mov(result, get_a(return_type_size))
            return result
        else:
            raise NotImplementedError(type(e))

    for bb in f.base_blocks:
        asm.label(label(bb))

        for insn in bb.instructions:
            asm.comment(hir_format.format_instruction(insn))

            if isinstance(insn, hir.Assignment):
                alloc_info = alloc_info_by_var.get(insn.dst.name)
                if alloc_info is None:
                    if issubclass(insn.dst.result_type(), (ctypes.Array, ctypes.Structure)):
                        size = 8
                    else:
                        size = ctypes.sizeof(insn.dst.result_type())
                    alloc_info = stack_alloc(size)
                    alloc_info_by_var[insn.dst.name] = alloc_info

                dst_opnd = MemRef(RSP, -alloc_info.rsp_offset, alloc_info.size)
                src_opnd = literal_or_var(insn.value, dst_opnd=dst_opnd)

                if src_opnd != dst_opnd:
                    # Нельзя mov'ать между memory ref'ами
                    if isinstance(dst_opnd, MemRef) and isinstance(src_opnd, MemRef):
                        a = get_a(src_opnd.size)
                        asm.mov(a, src_opnd)
                        src_opnd = a

                    asm.mov(dst_opnd, src_opnd)
            elif isinstance(insn, hir.ArrayAssignment):
                array_opnd = literal_or_var(insn.variable)
                index_opnd = literal_or_var(insn.index)
                value_opnd = literal_or_var(insn.value)

                element_type = insn.value.result_type()
                element_size = ctypes.sizeof(element_type)

                if isinstance(index_opnd, Constant):
                    asm.mov(RAX, array_opnd)
                    asm.mov(MemRef(RAX, index_opnd.value*element_size, value_opnd.size), value_opnd)
                else:
                    assert array_opnd.size == 8
                    asm.mov(RAX, index_opnd)
                    asm.shl(RAX, int(math.log2(element_size)))
                    asm.add(RAX, array_opnd)
                    asm.mov(MemRef(RAX, 0, value_opnd.size), value_opnd)
            elif isinstance(insn, hir.PointerAssignment):
                ptr_opnd = literal_or_var(insn.variable)
                value_opnd = literal_or_var(insn.value)

                element_type = insn.value.result_type()
                element_size = ctypes.sizeof(element_type)
                b = get_b(element_size)

                asm.mov(RAX, ptr_opnd)
                asm.mov(b, value_opnd)
                asm.mov(MemRef(RAX, 0, element_size), b)
            elif isinstance(insn, hir.FunctionCall | hir.ProcedureCall):
                function_call(insn)
            elif isinstance(insn, hir.StructMemberAssignment):
                struct_type = insn.variable.result_type()
                assert issubclass(struct_type, ctypes.Structure)
                field: ctypes._CField = getattr(struct_type, insn.member_name)
                member_type = insn.value.result_type()
                assert member_type is not None, insn

                instance_ptr_opnd = literal_or_var(insn.variable)
                value_opnd = literal_or_var(insn.value)

                asm.mov(RAX, instance_ptr_opnd)

                if issubclass(member_type, (ctypes.Structure, ctypes.Array)):
                    asm.mov(RBX, value_opnd)  # Указатель
                    value_size = field.size
                    copied_size = 0
                    while copied_size < value_size:
                        size = min(8, value_size - copied_size)
                        size = 1 << int(math.log2(size))
                        assert size
                        c = get_c(size)
                        asm.mov(c, MemRef(RBX, offset=copied_size, size=size))
                        asm.mov(MemRef(RAX, field.offset + copied_size, size=size), c)
                        copied_size += size
                else:
                    b = get_b(field.size)
                    asm.mov(b, value_opnd)
                    asm.mov(MemRef(RAX, field.offset, field.size), b)
            else:
                raise NotImplementedError(type(insn))

        asm.comment(hir_format.format_jump(f, bb.jump))

        if isinstance(bb.jump, hir.Return):
            value = bb.jump.value
            if value is not None:
                value = literal_or_var(value)
                asm.mov(get_a(value.size), value)
            asm.mov(RBP, MemRef(RSP, -rbp_offset, size=8))
            asm.ret()
        elif isinstance(bb.jump, hir.ConditionalJump):
            src_opnd = literal_or_var(bb.jump.value)
            asm.cmp(src_opnd, Constant(1, src_opnd.size))
            asm.jge(label(bb.jump.true_bb))
            asm.jmp(label(bb.jump.false_bb))
        elif isinstance(bb.jump, hir.UnconditionalJump):
            asm.jmp(label(bb.jump.bb))
        else:
            raise NotImplementedError(type(insn))


def hir_to_asm(h: hir.Hir, asm: asm_x86_64.x86_64_ASMBuilder) -> str:

    for function in h.functions:
        if isinstance(function, hir.ExternalFunction):
            asm.external_function(function.name)
            continue

        with asm.function(function.name) as function_asm:
            translate_function(function, function_asm)

    return asm.build()
