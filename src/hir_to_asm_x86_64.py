import hir
import ctypes
import asm_x86_64_nasm
import hir_format
from asm_x86_64_nasm import RAX, EAX, RBX, EBX, RSP, MemRef, OperandSize, Operand, Constant, Register
from dataclasses import dataclass, field


@dataclass
class X:
    size_bits: int
    m: str
    element_size_bits: int | None = field(default=None)

    def to_operand(self) -> MemRef | Constant | Register:
        def get_register(x: str):
            if x == 'rax':
                return RAX
            if x == 'eax':
                return EAX
            if x == 'rbx':
                return RBX
            if x == 'ebx':
                return EBX
            if x == 'rsp':
                return RSP
            raise NotImplementedError(x)

        if self.m.endswith(']'):
            opening_idx = self.m.index('[')
            assert opening_idx >= 0
            x = self.m[opening_idx+1:-1]

            mid = -1
            try:
                mid = x.index('-')
            except ValueError:
                try:
                    mid = x.index('+')
                except ValueError:
                    ...

            offset = 0

            if mid > 0:
                offset = int(x[mid+1:])
                if x[mid] == '-':
                    offset *= -1
                x = x[:mid]

            return MemRef(get_register(x), offset=offset, size=OperandSize.from_value(self.size_bits))

        try:
            c = int(self.m)
            return Constant(value=c, size=OperandSize.from_value(self.size_bits))
        except ValueError:
            ...

        return get_register(self.m)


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
        # array_offset_to_data_offset = dict[int, int]()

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

        def literal_or_var(e: hir.Expression) -> X:
            if isinstance(e, hir.BinaryOperator):
                left = literal_or_var(e.left_operand)
                right = literal_or_var(e.right_operand)

                assert left.size_bits == right.size_bits

                left_size = left.size_bits

                dst_offset = stack_alloc(left.size_bits//8).rsp_offset
                if e.op == '+':
                    if not isinstance(e.left_operand, hir.Literal):
                        if left.size_bits == 64:
                            asm.mov(RAX, left.to_operand())
                            assert right.size_bits == 64
                            asm.mov(RBX, right.to_operand())
                            left = RAX
                            right = RBX
                        elif left.size_bits == 32:
                            asm.mov(EAX, left.to_operand())
                            assert right.size_bits == 32
                            asm.mov(EBX, right.to_operand())
                            left = EAX
                            right = EBX
                        else:
                            raise NotImplementedError(left.size_bits)

                    if not isinstance(left, Operand):
                        left = left.to_operand()
                    if not isinstance(right, Operand):
                        right = right.to_operand()

                    asm.mov(MemRef(RSP, -dst_offset, OperandSize.from_value(left_size)), left)
                    asm.add(MemRef(RSP, -dst_offset, OperandSize.from_value(left_size)), right)
                elif e.op == '<':
                    asm.mov(EAX, Constant(0, OperandSize._32))
                    asm.cmp(left.to_operand(), right.to_operand())
                    asm.set_l('al')
                    asm.mov(MemRef(RSP, -dst_offset, OperandSize._32), EAX)
                else:
                    raise NotImplementedError(e.op)
                return X(left_size, MemRef(RSP, -dst_offset, OperandSize.from_value(left_size)).to_asm())
            elif isinstance(e, hir.Literal):
                if type(e.value) is ctypes.c_int32:
                    return X(32, str(e.value.value))
                else:
                    raise NotImplementedError(type(e.value))
            elif isinstance(e, hir.Variable):
                alloc_info = alloc_info_by_var[e.name]
                size = alloc_info.element_size_bytes * 8
                element_size_bytes = elements_size_bytes.get(e.name)
                element_size_bits = element_size_bytes * 8 if element_size_bytes else None
                return X(
                    size,
                    MemRef(RSP, -alloc_info.rsp_offset, OperandSize.from_value(size)).to_asm(),
                    element_size_bits=element_size_bits
                )
            elif isinstance(e, hir.Array):
                element_size_bytes = ctypes.sizeof(e.type)
                data_offset = stack_alloc(element_size_bytes, e.size).rsp_offset
                ptr_offset = stack_alloc(element_size_bytes, e.size).rsp_offset
                asm.mov(RAX, RSP)
                asm.sub(RAX, Constant(data_offset, OperandSize._64))
                asm.mov(MemRef(RSP, -ptr_offset, OperandSize._64), RAX)
                result = MemRef(RSP, -ptr_offset, OperandSize._64)
                return X(64, result.to_asm(), element_size_bits=element_size_bytes*8)
            elif isinstance(e, hir.ArrayAccess):
                array_opnd = literal_or_var(e.varialbe)
                index_opnd = literal_or_var(e.index)
                dst_offset = stack_alloc(8).rsp_offset

                # array_alloc_info = alloc_info_by_var[e.varialbe.name]
                # element_bits = array_alloc_info.element_size_bytes / array_alloc_info.element_count * 8
                assert array_opnd.element_size_bits is not None, array_opnd

                if array_opnd.element_size_bits == 64:
                    shift = 3
                elif array_opnd.element_size_bits == 32:
                    shift = 2
                else:
                    raise NotImplementedError()

                if index_opnd.size_bits == 64:
                    asm.mov(RBX, index_opnd.to_operand())
                    asm.shl(RBX, shift)
                elif index_opnd.size_bits == 32:
                    asm.mov(EBX, index_opnd.to_operand())
                    asm.shl(EBX, shift)
                else:
                    raise NotImplementedError(index_opnd.size_bits)

                if array_opnd.size_bits == 64:
                    asm.mov(RAX, array_opnd.to_operand())
                    asm.add(RAX, RBX)
                    result = X(64, f'QWORD [rsp-{dst_offset}]')
                    asm.mov(RBX, result.to_operand())
                    asm.mov(RBX, MemRef(RAX, 0, OperandSize._64))
                    asm.mov(result.to_operand(), RBX)
                    return result
                elif array_opnd.size_bits == 32:
                    asm.mov(EAX, array_opnd.to_operand())
                    asm.add(RAX, EBX)
                    result = X(32, f'DWORD [rsp-{dst_offset}]')
                    asm.mov(result.to_operand(), MemRef(EAX, 0, OperandSize._32))
                    return result
                else:
                    raise NotImplementedError(array_opnd.size_bits)
            else:
                raise NotImplementedError(type(insn))

        for bb in f.base_blocks:
            asm.label(label(bb))

            for insn in bb.instructions:
                asm.comment(hir_format.format_instruction(insn))

                if isinstance(insn, hir.Assignment):
                    src = literal_or_var(insn.value)

                    if src.element_size_bits is not None:
                        elements_size_bytes[insn.dst.name] = src.element_size_bits // 8

                    src = src.to_operand()

                    alloc_info = alloc_info_by_var.get(insn.dst.name)
                    if alloc_info is None:
                        size = src.size.value // 8
                        alloc_info = stack_alloc(size)
                        alloc_info_by_var[insn.dst.name] = alloc_info

                    offset = alloc_info.rsp_offset

                    if src.size.value == 64:
                        dst = MemRef(RSP, -offset, OperandSize._64)
                    elif src.size.value == 32:
                        dst = MemRef(RSP, -offset, OperandSize._32)
                    else:
                        raise NotImplementedError(src.size.value)

                    if src != dst:
                        # Нельзя mov'ать между memory ref'ами
                        if isinstance(dst, MemRef) and isinstance(src, MemRef):
                            if src.size == OperandSize._64:
                                asm.mov(RAX, src)
                                src = RAX
                            elif src.size == OperandSize._32:
                                asm.mov(EAX, src)
                                src = EAX
                            else:
                                raise NotImplementedError(src.size)

                        asm.mov(dst, src)
                elif isinstance(insn, hir.ArrayAssignment):
                    dst = literal_or_var(insn.variable)

                    index = literal_or_var(insn.index)

                    value = literal_or_var(insn.value)
                    if value.element_size_bits is not None:
                        elements_size_bytes[insn.variable.name] = value.element_size_bits // 8

                    array_opnd = dst.to_operand()
                    index = index.to_operand()
                    value = value.to_operand()

                    if value.size.value == 64:
                        shift = 3
                    elif value.size.value == 32:
                        shift = 2
                    else:
                        raise NotImplementedError()

                    if array_opnd.size.value == 64:
                        asm.mov(RAX, array_opnd)
                    elif array_opnd.size.value == 32:
                        asm.mov(EAX, array_opnd)
                    else:
                        raise NotImplementedError(array_opnd.size.value)

                    asm.mov(RBX, index)
                    asm.shl(RBX, shift)
                    asm.add(RAX, RBX)
                    asm.mov(MemRef(RAX, 0, value.size), value)
                else:
                    raise NotImplementedError(type(insn))

            asm.comment(hir_format.format_jump(f, bb.jump))

            if isinstance(bb.jump, hir.Return):
                v = bb.jump.value
                if v is not None:
                    v = literal_or_var(v)
                    if v.size_bits == 64:
                        asm.mov(RAX, v.to_operand())
                    elif v.size_bits == 32:
                        asm.mov(EAX, v.to_operand())
                    else:
                        raise NotImplementedError(v.size_bits)
                asm.ret()
            elif isinstance(bb.jump, hir.ConditionalJump):
                src = literal_or_var(bb.jump.value)
                asm.cmp(src.to_operand(), Constant(1, OperandSize.from_value(src.size_bits)))
                asm.jge(label(bb.jump.true_bb))
                asm.jmp(label(bb.jump.false_bb))
            elif isinstance(bb.jump, hir.UnconditionalJump):
                asm.jmp(label(bb.jump.bb))
            else:
                raise NotImplementedError(type(insn))

    return asm.build()
