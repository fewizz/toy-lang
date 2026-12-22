import hir
import ctypes
import asm_x86_64
import hir_format
from asm_x86_64 import (
    RAX, EAX, RBX, EBX, RDI, RSP, RBP, RSI, RDX, RCX, XMM0, XMM1, XMM2, XMM3, R8, R9, get_a, get_b,
    MemRef, OperandSize, Operand, Constant, Register
)
from dataclasses import dataclass


@dataclass
class StackAllocInfo:
    rsp_offset: int
    element_size_bytes: int
    element_count: int


def hir_to_asm(h: hir.Hir, asm: asm_x86_64.x86_64_ASMBuilder) -> str:

    for f0 in h.functions:
        if isinstance(f0, hir.ExternalFunction):
            asm.external_function(f0.name)
            continue

        f = f0

        asm.function(f.name)

        stack_allocs = list[StackAllocInfo]()

        def stack_end_offset():
            return stack_allocs[-1].rsp_offset

        alloc_info_by_var = dict[str, StackAllocInfo]()

        def stack_alloc(element_size_bytes: int, element_count: int = 1):
            offset = 0
            if stack_allocs:
                offset = stack_allocs[-1].rsp_offset
            offset += element_size_bytes * element_count
            result = StackAllocInfo(
                rsp_offset=offset,
                element_size_bytes=element_size_bytes,
                element_count=element_count
            )
            stack_allocs.append(result)
            return result

        rbp_offset = stack_alloc(8).rsp_offset
        asm.mov(MemRef(RSP, -rbp_offset, OperandSize(64)), RBP)

        def label(bb: hir.BaseBlock):
            idx = f.base_blocks.index(bb)
            return f'.L{idx}'

        def function_call(insn: hir.ProcedureCall):
            integer_args = list[Register | Constant | MemRef]()
            float_args = list[MemRef | Register]()

            for arg in insn.arguments:
                arg_type = arg.result_type()
                asm_arg = literal_or_var(arg)
                if arg_type in (
                    ctypes.c_int64, ctypes.c_int32, ctypes.c_int16, ctypes.c_int8,
                    ctypes.c_uint64, ctypes.c_uint32, ctypes.c_uint16, ctypes.c_uint8
                ) or issubclass(arg_type, ctypes._Pointer | ctypes.Array):
                    integer_args.append(asm_arg)
                elif arg_type in (ctypes.c_float,):
                    if isinstance(asm_arg, Constant):
                        offset = stack_alloc(4).rsp_offset
                        new_asm_arg = MemRef(RSP, -offset, OperandSize(32))
                        asm.mov(new_asm_arg, asm_arg)
                        asm_arg = new_asm_arg
                    float_args.append(asm_arg)
                else:
                    raise NotImplementedError(arg_type)

            if len(integer_args) >= 1:
                asm.mov(RDI, integer_args[0])
            if len(integer_args) >= 2:
                asm.mov(RSI, integer_args[1])
            if len(integer_args) >= 3:
                asm.mov(RDX, integer_args[2])
            if len(integer_args) >= 4:
                asm.mov(RCX, integer_args[3])
            if len(integer_args) >= 5:
                asm.mov(R8, integer_args[4])
            if len(integer_args) >= 6:
                asm.mov(R9, integer_args[5])
            if len(integer_args) >= 7:
                raise NotImplementedError()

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

            asm.mov(RBX, RSP)
            stack_end = stack_end_offset() + 8
            if stack_end % 16 > 0:
                stack_end += 16 - (stack_end % 16)
            asm.sub(RSP, Constant(stack_end, OperandSize(64)))
            asm.mov(RBP, RSP)
            asm.sub(RSP, Constant(8, OperandSize(64)))

            asm.call(insn.name)
            asm.mov(RSP, RBX)

        def literal_or_var(e: hir.Expression) -> Register | Constant | MemRef:
            if isinstance(e, hir.UnaryOperator):
                var = literal_or_var(e.operand)
                if e.op == '&':
                    dst_offset = stack_alloc(8).rsp_offset
                    assert isinstance(var, MemRef)
                    asm.mov(RAX, var.operand)
                    asm.sub(RAX, Constant(-var.offset, OperandSize._64))
                    result = MemRef(RSP, -dst_offset, OperandSize._64)
                    asm.mov(result, RAX)
                elif e.op == '*':
                    dst_offset = stack_alloc(var.size_bits()//8).rsp_offset
                    assert isinstance(e.operand, hir.Variable)
                    element_type = e.result_type()
                    element_size_bits = ctypes.sizeof(element_type) * 8
                    assert isinstance(var, MemRef)
                    if element_size_bits == 64:
                        ax = RAX
                    elif element_size_bits == 32:
                        ax = EAX
                    else:
                        raise NotImplementedError(element_size_bits)
                    asm.mov(RAX, var)
                    asm.mov(ax, MemRef(RAX, 0, OperandSize(element_size_bits)))
                    result = MemRef(RSP, -dst_offset, OperandSize(element_size_bits))
                    asm.mov(result, ax)
                else:
                    raise NotImplementedError(e.op)

                return result

            elif isinstance(e, hir.BinaryOperator):
                left = literal_or_var(e.left_operand)
                right = literal_or_var(e.right_operand)

                assert left.size_bits() == right.size_bits(), (left, right)

                dst_offset = stack_alloc(left.size_bits()//8).rsp_offset
                if e.op == '+':
                    if not isinstance(e.left_operand, hir.Literal):
                        if left.size_bits() == 64:
                            asm.mov(RAX, left)
                            assert right.size_bits() == 64
                            asm.mov(RBX, right)
                            left = RAX
                            right = RBX
                        elif left.size_bits() == 32:
                            asm.mov(EAX, left)
                            assert right.size_bits() == 32
                            asm.mov(EBX, right)
                            left = EAX
                            right = EBX
                        else:
                            raise NotImplementedError(left.size_bits())

                    if not isinstance(left, Operand):
                        left = left.to_operand()
                    if not isinstance(right, Operand):
                        right = right.to_operand()

                    asm.mov(MemRef(RSP, -dst_offset, left.size), left)
                    asm.add(MemRef(RSP, -dst_offset, left.size), right)
                elif e.op == '!=':
                    asm.mov(EAX, Constant(0, OperandSize(32)))
                    asm.cmp(left, right)
                    asm.set_ne('al')
                    asm.mov(MemRef(RSP, -dst_offset, OperandSize(32)), EAX)
                elif e.op == '==':
                    asm.mov(EAX, Constant(0, OperandSize(32)))
                    asm.cmp(left, right)
                    asm.set_e('al')
                    asm.mov(MemRef(RSP, -dst_offset, OperandSize(32)), EAX)
                elif e.op == '<':
                    asm.mov(EAX, Constant(0, OperandSize(32)))
                    asm.mov(get_b(left.size_bits()), left)
                    asm.cmp(get_b(left.size_bits()), right)
                    asm.set_l('al')
                    asm.mov(MemRef(RSP, -dst_offset, OperandSize(32)), EAX)
                else:
                    raise NotImplementedError(e.op)
                return MemRef(RSP, -dst_offset, left.size)

            elif isinstance(e, hir.Cast):
                src = literal_or_var(e.expression)
                src_type = e.expression.result_type()
                dst_type = e.result_type()

                src_bytes = ctypes.sizeof(src_type)
                dst_bytes = ctypes.sizeof(dst_type)

                a = get_a(src_bytes*8)
                b = get_b(dst_bytes*8)

                result_offset = stack_alloc(dst_bytes).rsp_offset

                if src_bytes < dst_bytes:
                    asm.mov(a, src)
                    asm.movsx(b, a)
                elif src_bytes > dst_bytes:
                    b_big = get_b(src_bytes*8)
                    asm.mov(b_big, Constant(0, b_big.size))
                    asm.mov(b, a)
                else:
                    raise RuntimeError()

                result = MemRef(RSP, -result_offset, OperandSize(dst_bytes*8))
                asm.mov(result, b)
                return result

            elif isinstance(e, hir.Literal):
                value = e.value.value
                if isinstance(value, float):
                    assert isinstance(e.value, ctypes.c_float)
                    ptr = ctypes.cast(ctypes.pointer(e.value), ctypes.POINTER(ctypes.c_uint32))
                    value = ptr.contents.value
                assert isinstance(value, int), type(value)
                return Constant(value, OperandSize(ctypes.sizeof(e.value)*8))

            elif isinstance(e, hir.Variable):
                alloc_info = alloc_info_by_var[e.name]
                size = alloc_info.element_size_bytes * 8
                return MemRef(RSP, -alloc_info.rsp_offset, OperandSize(size))

            elif isinstance(e, hir.Array):
                data_offset = stack_alloc(ctypes.sizeof(e.element_type), e.length).rsp_offset
                ptr_offset = stack_alloc(8).rsp_offset
                asm.mov(RAX, RSP)
                asm.sub(RAX, Constant(data_offset, OperandSize(64)))
                asm.mov(MemRef(RSP, -ptr_offset, OperandSize(64)), RAX)
                return MemRef(RSP, -ptr_offset, OperandSize(64))

            elif isinstance(e, hir.ArrayAccess):
                array_opnd = literal_or_var(e.varialbe)
                index_opnd = literal_or_var(e.index)
                dst_offset = stack_alloc(8).rsp_offset

                element_type = e.result_type()
                element_size_bits = ctypes.sizeof(element_type) * 8

                if element_size_bits == 64:
                    shift = 3
                elif element_size_bits == 32:
                    shift = 2
                else:
                    raise NotImplementedError(element_size_bits)

                if index_opnd.size_bits() == 64:
                    asm.mov(RBX, index_opnd)
                    asm.shl(RBX, shift)
                elif index_opnd.size_bits() == 32:
                    asm.mov(EBX, index_opnd)
                    asm.shl(EBX, shift)
                else:
                    raise NotImplementedError(index_opnd.size_bits)

                assert array_opnd.size_bits() == 64

                asm.mov(RAX, array_opnd)
                asm.add(RAX, RBX)
                asm.mov(RAX, MemRef(RAX, 0, OperandSize(64)))

                result = MemRef(RSP, -dst_offset, OperandSize(64))
                asm.mov(result, RAX)
                return result

            elif isinstance(e, hir.FunctionCall):
                return_type_size = ctypes.sizeof(e.return_tp)
                dst_offset = stack_alloc(return_type_size).rsp_offset

                function_call(e)

                bits = return_type_size*8
                result = MemRef(RSP, -dst_offset, OperandSize(bits))
                asm.mov(result, get_a(bits))
                return result
            else:
                raise NotImplementedError(type(e))

        for bb in f.base_blocks:
            asm.label(label(bb))

            for insn in bb.instructions:
                asm.comment(hir_format.format_instruction(insn))

                if isinstance(insn, hir.Assignment):
                    src_opnd = literal_or_var(insn.value)

                    alloc_info = alloc_info_by_var.get(insn.dst.name)
                    if alloc_info is None:
                        size = src_opnd.size.value // 8
                        alloc_info = stack_alloc(size)
                        alloc_info_by_var[insn.dst.name] = alloc_info

                    offset = alloc_info.rsp_offset

                    dst_opnd = MemRef(RSP, -offset, src_opnd.size)

                    if src_opnd != dst_opnd:
                        # Нельзя mov'ать между memory ref'ами
                        if isinstance(dst_opnd, MemRef) and isinstance(src_opnd, MemRef):
                            if src_opnd.size == OperandSize(64):
                                asm.mov(RAX, src_opnd)
                                src_opnd = RAX
                            elif src_opnd.size == OperandSize(32):
                                asm.mov(EAX, src_opnd)
                                src_opnd = EAX
                            else:
                                raise NotImplementedError(src_opnd.size)

                        asm.mov(dst_opnd, src_opnd)
                elif isinstance(insn, hir.ArrayAssignment):
                    array_opnd = literal_or_var(insn.variable)
                    index_opnd = literal_or_var(insn.index)
                    value_opnd = literal_or_var(insn.value)

                    element_type = insn.value.result_type()
                    element_size_bits = ctypes.sizeof(element_type) * 8

                    if isinstance(index_opnd, Constant):
                        asm.mov(RAX, array_opnd)
                        asm.mov(MemRef(RAX, index_opnd.value*element_size_bits//8, value_opnd.size), value_opnd)
                    else:
                        if element_size_bits == 64:
                            shift = 3
                        elif element_size_bits == 32:
                            shift = 2
                        else:
                            raise NotImplementedError(element_size_bits)

                        assert array_opnd.size.value == 64
                        asm.mov(RAX, array_opnd)

                        asm.mov(RBX, index_opnd)
                        asm.shl(RBX, shift)
                        asm.add(RAX, RBX)
                        asm.mov(MemRef(RAX, 0, value_opnd.size), value_opnd)
                elif isinstance(insn, hir.PointerAssignment):
                    ptr_opnd = literal_or_var(insn.variable)
                    value_opnd = literal_or_var(insn.value)

                    element_type = insn.value.result_type()
                    element_size_bits = ctypes.sizeof(element_type) * 8
                    if element_size_bits == 64:
                        bx = RBX
                    elif element_size_bits == 32:
                        bx = EBX
                    else:
                        raise NotImplementedError(element_size_bits)

                    asm.mov(RAX, ptr_opnd)
                    asm.mov(bx, value_opnd)
                    asm.mov(MemRef(RAX, 0, OperandSize(element_size_bits)), bx)
                elif isinstance(insn, hir.FunctionCall | hir.ProcedureCall):
                    function_call(insn)
                else:
                    raise NotImplementedError(type(insn))

            asm.comment(hir_format.format_jump(f, bb.jump))

            if isinstance(bb.jump, hir.Return):
                v = bb.jump.value
                if v is not None:
                    v = literal_or_var(v)
                    if v.size_bits() == 64:
                        asm.mov(RAX, v)
                    elif v.size_bits() == 32:
                        asm.mov(EAX, v)
                    else:
                        raise NotImplementedError(v.size_bits())
                asm.mov(RBP, MemRef(RSP, -rbp_offset, OperandSize(64)))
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

    return asm.build()
