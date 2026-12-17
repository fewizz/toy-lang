import hir
import ctypes
import asm_x86_64_nasm
import hir_format
from asm_x86_64_nasm import RAX, EAX, RBX, EBX, RSP, RCX, MemRef, OperandSize, Operand, Constant, Register
from dataclasses import dataclass


@dataclass
class StackAllocInfo:
    rsp_offset: int
    element_size_bytes: int
    element_count: int


def hir_to_asm(functions: list[hir.Function]) -> str:
    asm = asm_x86_64_nasm.x86_64_ASMBuilder()

    for f in functions:
        asm.function(f.name)

        stack_allocs = list[StackAllocInfo]()

        alloc_info_by_var = dict[str, StackAllocInfo]()
        elements_size_bytes = dict[str, int]()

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

        def label(bb: hir.BaseBlock):
            idx = f.base_blocks.index(bb)
            return f'.L{idx}'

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
                    element_size_bits = elements_size_bytes[e.operand.name] * 8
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
                elif e.op == '<':
                    asm.mov(EAX, Constant(0, OperandSize(32)))
                    asm.cmp(left, right)
                    asm.set_l('al')
                    asm.mov(MemRef(RSP, -dst_offset, OperandSize(32)), EAX)
                else:
                    raise NotImplementedError(e.op)
                return MemRef(RSP, -dst_offset, left.size)
            elif isinstance(e, hir.Literal):
                if type(e.value) is ctypes.c_int32:
                    return Constant(e.value.value, OperandSize(32))
                else:
                    raise NotImplementedError(type(e.value))
            elif isinstance(e, hir.Variable):
                alloc_info = alloc_info_by_var[e.name]
                size = alloc_info.element_size_bytes * 8
                return MemRef(RSP, -alloc_info.rsp_offset, OperandSize(size))
            elif isinstance(e, hir.Array):
                element_size_bytes = ctypes.sizeof(e.type)
                data_offset = stack_alloc(element_size_bytes, e.size).rsp_offset
                ptr_offset = stack_alloc(8).rsp_offset
                asm.mov(RAX, RSP)
                asm.sub(RAX, Constant(data_offset, OperandSize(64)))
                asm.mov(MemRef(RSP, -ptr_offset, OperandSize(64)), RAX)
                return MemRef(RSP, -ptr_offset, OperandSize(64))
            elif isinstance(e, hir.ArrayAccess):
                array_opnd = literal_or_var(e.varialbe)
                index_opnd = literal_or_var(e.index)
                dst_offset = stack_alloc(8).rsp_offset

                element_size_bits = elements_size_bytes[e.varialbe.name] * 8

                if element_size_bits == 64:
                    shift = 3
                elif element_size_bits == 32:
                    shift = 2
                else:
                    raise NotImplementedError()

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
            else:
                raise NotImplementedError(type(insn))

        for bb in f.base_blocks:
            asm.label(label(bb))

            for insn in bb.instructions:
                asm.comment(hir_format.format_instruction(insn))

                if isinstance(insn, hir.Assignment):
                    src_opnd = literal_or_var(insn.value)

                    if isinstance(insn.value, hir.Array):
                        elements_size_bytes[insn.dst.name] = ctypes.sizeof(insn.value.type)
                    if isinstance(insn.value, hir.UnaryOperator) and insn.value.op == '&':
                        assert isinstance(insn.value.operand, hir.Variable)
                        elements_size_bytes[insn.dst.name] = 4  # TODO

                    alloc_info = alloc_info_by_var.get(insn.dst.name)
                    if alloc_info is None:
                        size = src_opnd.size.value // 8
                        alloc_info = stack_alloc(size)
                        alloc_info_by_var[insn.dst.name] = alloc_info

                    offset = alloc_info.rsp_offset

                    if src_opnd.size.value == 64:
                        dst_opnd = MemRef(RSP, -offset, OperandSize(64))
                    elif src_opnd.size.value == 32:
                        dst_opnd = MemRef(RSP, -offset, OperandSize(32))
                    else:
                        raise NotImplementedError(src_opnd.size.value)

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

                    element_size_bits = elements_size_bytes[insn.variable.name] * 8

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

                    element_size_bits = elements_size_bytes[insn.variable.name] * 8
                    if element_size_bits == 64:
                        bx = RBX
                    elif element_size_bits == 32:
                        bx = EBX
                    else:
                        raise NotImplementedError(element_size_bits)

                    asm.mov(RAX, ptr_opnd)
                    # asm.mov(RCX, MemRef(RAX, 0, OperandSize(64)))
                    asm.mov(bx, value_opnd)
                    asm.mov(MemRef(RAX, 0, OperandSize(element_size_bits)), bx)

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
