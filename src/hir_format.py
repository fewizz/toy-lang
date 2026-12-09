import hir


def format_expression(expression: hir.Expression) -> str:
    if isinstance(expression, hir.Variable):
        return expression.name
    elif isinstance(expression, hir.Literal):
        return str(expression.value)
    if isinstance(expression, hir.FunctionCall):
        args_str = ', '.join(format_expression(a) for a in expression.arguments)
        return f'{expression.name}({args_str})'
    elif isinstance(expression, hir.BinaryOperator):
        left = format_expression(expression.left_operand)
        right = format_expression(expression.right_operand)
        return f'{left} {expression.op} {right}'
    else:
        raise NotImplementedError(type(expression))


def format_instruction(instruction: hir.Instruction):
    if isinstance(instruction, hir.FunctionCall):
        args_str = ', '.join(format_expression(a) for a in instruction.arguments)
        return f'{instruction.name}({args_str})'
    elif isinstance(instruction, hir.Assignment):
        return f'{instruction.dst} = {format_expression(instruction.value)}'
    else:
        raise NotImplementedError(type(instruction))


def format_function(function: hir.Function):
    result = list[str]()
    result.append(f'{function.name}({', '.join(p.name for p in function.parameters)}):')

    for idx, bb in enumerate(function.base_blocks):
        result.append(f'  {idx}:')
        for insn in bb.instructions:
            result.append('    '+format_instruction(insn))

        if isinstance(bb.jump, hir.ConditionalJump):
            true_bb_idx = function.base_blocks.index(bb.jump.true_bb)
            false_bb_idx = function.base_blocks.index(bb.jump.false_bb)
            result.append(f'    goto {format_expression(bb.jump.value)} ? @{true_bb_idx} : @{false_bb_idx}')
        elif isinstance(bb.jump, hir.UnconditionalJump):
            result.append(f'    goto @{function.base_blocks.index(bb.jump.bb)}')
        elif isinstance(bb.jump, hir.Return):
            if bb.jump.value is not None:
                result.append(f'    return {format_expression(bb.jump.value)}')
            else:
                result.append('    return')
        else:
            raise NotImplementedError(type(bb.jump))

    return '\n'.join(result)
