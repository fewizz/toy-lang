import hir
import asm_x86_64_nasm
import hir_format


def hir_to_assembly(functions: list[hir.Function]) -> str:
    asm = asm_x86_64_nasm.x86_64_AssemblyBuilder()

    for f in functions:
        asm.function(f.name)

        offset_by_var = dict[str, int]()
        max_offset = 0

        def allocate(n: int):
            nonlocal max_offset
            result = max_offset
            max_offset += n
            return result

        def label(bb: hir.BaseBlock):
            idx = f.base_blocks.index(bb)
            return f'.L{idx}'

        def literal_or_var(e: hir.Expression) -> str:
            if isinstance(e, hir.BinaryOperator):
                left = literal_or_var(e.left_operand)
                right = literal_or_var(e.right_operand)
                dst_offset = allocate(4)
                if e.op == '+':
                    if not isinstance(e.left_operand, hir.Literal):
                        asm.mov('eax', left)
                        left = 'eax'
                    asm.mov(f'DWORD [rsp-{dst_offset}]', f'{left}')
                    asm.add(f'DWORD [rsp-{dst_offset}]', f'{right}')
                elif e.op == '<':
                    asm.mov('eax', '0')
                    asm.cmp(left, right)
                    asm.set_l('al')
                    asm.mov(f'DWORD [rsp-{dst_offset}]', 'eax')
                else:
                    raise NotImplementedError(e.op)
                return f'DWORD [rsp-{dst_offset}]'
            elif isinstance(e, hir.Literal):
                return str(e.value)
            elif isinstance(e, hir.Variable):
                offset = offset_by_var[e.name]
                return f'DWORD [rsp-{offset}]'
            else:
                raise NotImplementedError(type(insn))

        for bb in f.base_blocks:
            asm.label(label(bb))

            for insn in bb.instructions:
                asm.comment(hir_format.format_instruction(insn))

                if isinstance(insn, hir.Assignment):
                    offset = offset_by_var.get(insn.dst.name)

                    if offset is None:
                        offset = max_offset + 4
                        max_offset = offset
                        offset_by_var[insn.dst.name] = offset

                    src = literal_or_var(insn.value)
                    dst = f'DWORD [rsp-{offset}]'
                    if src != dst:
                        if not isinstance(insn.value, hir.Literal):
                            asm.mov('eax', src)
                            src = 'eax'

                        asm.mov(dst, src)
                else:
                    raise NotImplementedError(type(insn))

            asm.comment(hir_format.format_jump(f, bb.jump))

            if isinstance(bb.jump, hir.Return):
                if f.name == 'main':
                    assert isinstance(bb.jump.value, hir.Variable), type(bb.jump.value)
                    asm.mov('rdi', f'[rsp-{offset}]')
                    asm.mov('rax', '60')
                    asm.syscall()  # exit
                else:
                    raise NotImplementedError(type(insn))
            elif isinstance(bb.jump, hir.ConditionalJump):
                src = literal_or_var(bb.jump.value)
                asm.cmp(src, '1')
                asm.jge(label(bb.jump.true_bb))
                asm.jmp(label(bb.jump.false_bb))
            elif isinstance(bb.jump, hir.UnconditionalJump):
                asm.jmp(label(bb.jump.bb))
            else:
                raise NotImplementedError(type(insn))

    return asm.build()
