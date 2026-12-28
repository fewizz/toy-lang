import hir


def format_expression(expression: hir.Expression) -> str:
    if isinstance(expression, hir.Variable):
        return expression.name
    if isinstance(expression, hir.Literal):
        return str(expression.value.value)
    if isinstance(expression, hir.FunctionCall):
        args_str = ', '.join(format_expression(a) for a in expression.arguments)
        return f'{expression.name}({args_str})'
    if isinstance(expression, hir.Cast):
        return f'({expression.dst_type.__name__}) {format_expression(expression.expression)}'
    if isinstance(expression, hir.UnaryOperator):
        return f'{format_expression(expression.operand)}{expression.op}'
    if isinstance(expression, hir.BinaryOperator):
        left = format_expression(expression.left_operand)
        right = format_expression(expression.right_operand)
        return f'{left} {expression.op} {right}'
    if isinstance(expression, hir.Array):
        return f'{expression.element_type.__name__}[{expression.length}]'
    if isinstance(expression, hir.ArrayAccess):
        return f'{expression.varialbe.name}[{format_expression(expression.index)}]'
    if isinstance(expression, hir.StructInstanceCreation):
        args_str = ', '.join(format_expression(a) for a in expression.arguments)
        return f'{expression.tp}({args_str})'
    if isinstance(expression, hir.StructMemberAccess):
        return f'{format_expression(expression.variable)}.{expression.member_name}'
    raise NotImplementedError(type(expression))


def format_instruction(instruction: hir.Instruction):
    if isinstance(instruction, hir.FunctionCall | hir.ProcedureCall):
        args_str = ', '.join(format_expression(a) for a in instruction.arguments)
        return f'{instruction.name}({args_str})'
    elif isinstance(instruction, hir.Assignment):
        return f'{instruction.dst} = {format_expression(instruction.value)}'
    elif isinstance(instruction, hir.ArrayAssignment):
        return f'{instruction.variable}[{format_expression(instruction.index)}] = {format_expression(instruction.value)}'  # noqa
    elif isinstance(instruction, hir.PointerAssignment):
        return f'*{instruction.variable} = {format_expression(instruction.value)}'
    elif isinstance(instruction, hir.StructMemberAssignment):
        return f'{instruction.variable}.{instruction.member_name} = {format_expression(instruction.value)}'
    else:
        raise NotImplementedError(type(instruction))


def format_jump(function: hir.DefinedFunction, jump: hir.Jump):
    if isinstance(jump, hir.ConditionalJump):
        true_bb_idx = function.base_blocks.index(jump.true_bb)
        false_bb_idx = function.base_blocks.index(jump.false_bb)
        return f'goto {format_expression(jump.value)} ? @{true_bb_idx} : @{false_bb_idx}'
    elif isinstance(jump, hir.UnconditionalJump):
        return f'goto @{function.base_blocks.index(jump.bb)}'
    elif isinstance(jump, hir.Return):
        if jump.value is not None:
            return f'return {format_expression(jump.value)}'
        else:
            return 'return'
    else:
        raise NotImplementedError(type(jump))


def format_function(function: hir.DefinedFunction):
    result = list[str]()
    result.append(f'{function.name}({', '.join(p.name for p in function.parameters)}):')

    for idx, bb in enumerate(function.base_blocks):
        result.append(f'  {idx}:')
        for insn in bb.instructions:
            result.append('    '+format_instruction(insn))

        result.append('    '+format_jump(function, bb.jump))

    return '\n'.join(result)
