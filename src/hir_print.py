import hir


def print_function_hir(function: hir.Function):
    def print_insn(o: hir.Instruction):
        if isinstance(o, hir.FunctionCall):
            args_str = ', '.join(print_expr(a) for a in o.arguments)
            return f'{o.name}({args_str})'
        elif isinstance(o, hir.Assignment):
            return f'{o.dst} = {print_expr(o.value)}'
        else:
            raise NotImplementedError(type(o))

    def print_expr(e: hir.Expression):
        if isinstance(e, hir.Variable):
            return e.name
        elif isinstance(e, hir.Literal):
            return str(e.value)
        if isinstance(e, hir.FunctionCall):
            args_str = ', '.join(print_expr(a) for a in e.arguments)
            return f'{e.name}({args_str})'
        elif isinstance(e, hir.BinaryOperator):
            return f'{print_expr(e.left_operand)} {e.op} {print_expr(e.right_operand)}'
        else:
            raise NotImplementedError(type(e))

    for idx, bb in enumerate(function.base_blocks):
        print(f'{idx}:')
        for insn in bb.instructions:
            print('\t'+print_insn(insn))

        if isinstance(bb.jump, hir.ConditionalJump):
            true_bb_idx = function.base_blocks.index(bb.jump.true_bb)
            false_bb_idx = function.base_blocks.index(bb.jump.false_bb)
            print(f'\tgoto {print_expr(bb.jump.value)} ? @{true_bb_idx} : @{false_bb_idx}')
        elif isinstance(bb.jump, hir.UnconditionalJump):
            print(f'\tgoto @{function.base_blocks.index(bb.jump.bb)}')
        elif isinstance(bb.jump, hir.Return):
            if bb.jump.value is not None:
                print(f'\treturn {print_expr(bb.jump.value)}')
            else:
                print('\treturn')
        else:
            raise NotImplementedError(type(bb.jump))
