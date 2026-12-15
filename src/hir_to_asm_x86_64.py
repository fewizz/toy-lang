import hir
import ctypes
import asm_x86_64_nasm
import hir_format
from dataclasses import dataclass


@dataclass
class X:
    size: int
    m: str


def hir_to_asm(functions: list[hir.Function]) -> str:
    asm = asm_x86_64_nasm.x86_64_ASMBuilder()

    for f in functions:
        asm.function(f.name)

        offset_by_var = dict[str, int]()
        max_offset = 0

        def allocate(n: int):
            nonlocal max_offset
            # result = max_offset
            max_offset += n
            return max_offset

        def label(bb: hir.BaseBlock):
            idx = f.base_blocks.index(bb)
            return f'.L{idx}'

        def literal_or_var(e: hir.Expression) -> X:
            if isinstance(e, hir.BinaryOperator):
                left = literal_or_var(e.left_operand)
                right = literal_or_var(e.right_operand)

                assert left.size == right.size
                assert left.size == right.size

                type_str = 'QWORD' if left.size == 64 else 'DWORD'

                dst_offset = allocate(left.size//8)
                if e.op == '+':
                    if not isinstance(e.left_operand, hir.Literal):
                        if left.size == 64:
                            asm.mov('rax', left.m)
                            assert right.size == 64
                            asm.mov('rbx', right.m)
                            left = 'rax'
                            right = 'rbx'
                        elif left.size == 32:
                            asm.mov('eax', left.m)
                            assert right.size == 32
                            asm.mov('ebx', right.m)
                            left = 'eax'
                            right = 'ebx'
                        else:
                            raise NotImplementedError(left.size)
                    asm.mov(f'{type_str} [rsp-{dst_offset}]', f'{left}')
                    asm.add(f'{type_str} [rsp-{dst_offset}]', f'{right}')
                elif e.op == '<':
                    asm.mov('eax', '0')
                    asm.cmp(left.m, right.m)
                    asm.set_l('al')
                    asm.mov(f'DWORD [rsp-{dst_offset}]', 'eax')
                else:
                    raise NotImplementedError(e.op)
                return X(32, f'DWORD [rsp-{dst_offset}]')
            elif isinstance(e, hir.Literal):
                if type(e.value) is ctypes.c_int32:
                    return X(32, str(e.value.value))
                else:
                    raise NotImplementedError(type(e.value))
            elif isinstance(e, hir.Variable):
                offset = offset_by_var[e.name]
                return X(64, f'QWORD [rsp-{offset}]')
            elif isinstance(e, hir.Array):
                offset = allocate(e.size * ctypes.sizeof(e.type))
                return X(64, f'rsp-{offset}')
            elif isinstance(e, hir.ArrayAccess):
                var = literal_or_var(e.varialbe)
                index = literal_or_var(e.index)
                dst_offset = allocate(8)

                if index.size == 64:
                    asm.mov('rbx', index.m)
                    asm.shl('rbx', 3)
                elif index.size == 32:
                    asm.mov('ebx', index.m)
                    asm.shl('ebx', 3)
                else:
                    raise NotImplementedError(index.size)

                if var.size == 64:
                    asm.mov('rax', var.m)
                    asm.add('rax', 'rbx')
                    result = f'QWORD [rsp-{dst_offset}]'
                    asm.mov('rbx', result)
                    asm.mov('rbx', '[rax]')
                    asm.mov(result, 'rbx')
                    return X(64, result)
                elif var.size == 32:
                    asm.mov('eax', var.m)
                    asm.add('eax', 'ebx')
                    result = f'DWORD [rsp-{dst_offset}]'
                    asm.mov(result, '[eax]')
                    return X(32, result)
                else:
                    raise NotImplementedError(var.size)
            else:
                raise NotImplementedError(type(insn))

        for bb in f.base_blocks:
            asm.label(label(bb))

            for insn in bb.instructions:
                asm.comment(hir_format.format_instruction(insn))

                if isinstance(insn, hir.Assignment):
                    src = literal_or_var(insn.value)

                    offset = offset_by_var.get(insn.dst.name)
                    if offset is None:
                        offset = allocate(src.size//8)
                        offset_by_var[insn.dst.name] = offset

                    if src.size == 64:
                        dst = f'QWORD [rsp-{offset}]'
                    elif src.size == 32:
                        dst = f'DWORD [rsp-{offset}]'
                    else:
                        raise NotImplementedError(src.size)

                    if src != dst:
                        if not isinstance(insn.value, hir.Literal):
                            if src.size == 64:
                                if not src.m.endswith(']') and '-' in src.m:
                                    asm.mov('rax', src.m[:src.m.index('-')])
                                    asm.mov('rbx', src.m[src.m.index('-')+1:])
                                    asm.shl('rbx', 3)
                                    asm.sub('rax', 'rbx')
                                else:
                                    asm.mov('rax', src.m)
                                src = X(64, 'rax')
                            elif src.size == 32:
                                asm.mov('eax', src.m)
                                src = X(32, 'eax')
                            else:
                                raise NotImplementedError(src.size)

                        asm.mov(dst, src.m)
                elif isinstance(insn, hir.ArrayAssignment):
                    dst = literal_or_var(insn.variable)
                    index = literal_or_var(insn.index)
                    value = literal_or_var(insn.value)

                    if dst.size == 64:
                        asm.mov('rax', dst.m)
                    elif dst.size == 32:
                        asm.mov('eax', dst.m)
                    else:
                        raise NotImplementedError(dst.size)
                    asm.mov('rbx', index.m)
                    asm.shl('rbx', 3)
                    asm.add('rax', 'rbx')
                    asm.mov('[rax]', value.m)
                else:
                    raise NotImplementedError(type(insn))

            asm.comment(hir_format.format_jump(f, bb.jump))

            if isinstance(bb.jump, hir.Return):
                v = bb.jump.value
                if v is not None:
                    v = literal_or_var(v)
                    if v.size == 64:
                        asm.mov('rax', v.m)
                    elif v.size == 32:
                        asm.mov('eax', v.m)
                    else:
                        raise NotImplementedError(v.size)
                asm.ret()
            elif isinstance(bb.jump, hir.ConditionalJump):
                src = literal_or_var(bb.jump.value)
                asm.cmp(src.m, '1')
                asm.jge(label(bb.jump.true_bb))
                asm.jmp(label(bb.jump.false_bb))
            elif isinstance(bb.jump, hir.UnconditionalJump):
                asm.jmp(label(bb.jump.bb))
            else:
                raise NotImplementedError(type(insn))

    return asm.build()

