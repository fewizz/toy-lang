import front
import hir


def ast_to_hir(a: front.AST):
    result = list[hir.Function]()

    for f in a.functions:
        base_blocks = list[hir.BaseBlock]()

        mapping = dict[front.Expression, hir.Expression]()
        variables_idx = 0

        base_block = hir.BaseBlock(operations=[], jump=hir.Jump())
        base_blocks.append(base_block)

        def var_or_literal(e: hir.Expression):
            nonlocal variables_idx
            if not isinstance(e, hir.Variable) and not isinstance(e, hir.Literal):
                var = hir.Variable(name=f'%{variables_idx}')
                variables_idx += 1
                base_block.operations.append(hir.Assignment(var, e))
                e = var
            return e

        def parse_expression(s: front.Expression) -> hir.Expression:
            if isinstance(s, front.Literal):
                result = hir.Literal(value=s.value)
                mapping[s] = result
                return result
            elif isinstance(s, front.VariableReference):
                result = hir.Variable(name=s.name)
                mapping[s] = result
                return result
            elif isinstance(s, front.BinaryOp):
                left_expression = var_or_literal(parse_expression(s.left))
                right_expression = var_or_literal(parse_expression(s.right))
                return hir.BinaryOperation(
                    left_operand=left_expression,
                    op=s.op,
                    right_operand=right_expression
                )
            elif isinstance(s, front.FunctionCall):
                args = [var_or_literal(parse_expression(a)) for a in s.arguments]
                return hir.FunctionCall(
                    name=s.name,
                    arguments=args
                )
            else:
                raise NotImplementedError(type(s))

        def parse_statement(s: front.Statement, post_loop_bb: hir.BaseBlock | None = None):
            nonlocal base_block

            if isinstance(s, front.VariableDeclaration) or isinstance(s, front.Assignment):
                variable = hir.Variable(name=s.name)
                mapping[s.expression] = variable
                expression = parse_expression(s.expression)
                base_block.operations.append(hir.Assignment(
                    dst=variable,
                    value=expression
                ))
            elif isinstance(s, front.FunctionCall):
                args = [var_or_literal(parse_expression(a)) for a in s.arguments]
                base_block.operations.append(hir.FunctionCall(
                    name=s.name,
                    arguments=args
                ))
            elif isinstance(s, front.Return):
                if s.expression:
                    expression = parse_expression(s.expression)
                    base_block.jump = hir.Return(value=expression)
                else:
                    base_block.jump = hir.Return()
            elif isinstance(s, front.WhileLoop):
                condition_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                loop_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                _post_loop_bb = hir.BaseBlock(operations=[], jump=hir.Jump())

                base_block.jump = hir.UnconditionalJump(condition_bb)

                base_blocks.append(condition_bb)
                base_block = condition_bb
                base_block.jump = hir.ConditionalJump(
                    value=parse_expression(s.expression),
                    true_bb=loop_bb,
                    false_bb=_post_loop_bb
                )

                base_blocks.append(loop_bb)
                base_block = loop_bb
                parse_statements(s.body, post_loop_bb=_post_loop_bb)
                base_block.jump = hir.UnconditionalJump(condition_bb)

                base_blocks.append(_post_loop_bb)
                base_block = _post_loop_bb
            elif isinstance(s, front.DoWhileLoop):
                loop_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                _post_loop_bb = hir.BaseBlock(operations=[], jump=hir.Jump())

                base_block.jump = hir.UnconditionalJump(loop_bb)
                base_blocks.append(loop_bb)
                base_block = loop_bb
                parse_statements(s.body, post_loop_bb=_post_loop_bb)
                base_block.jump = hir.UnconditionalJump(loop_bb)

                base_block.jump = hir.ConditionalJump(
                    value=parse_expression(s.expression),
                    true_bb=loop_bb,
                    false_bb=_post_loop_bb
                )

                base_blocks.append(_post_loop_bb)
                base_block = _post_loop_bb
            elif isinstance(s, front.LoopBreak):
                assert post_loop_bb
                base_block.jump = hir.UnconditionalJump(post_loop_bb)
                base_block = hir.BaseBlock(operations=[], jump=hir.Jump())
            elif isinstance(s, front.Conditional):
                post_conditional_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                true_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                if s.false_body:
                    false_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                else:
                    false_bb = None

                base_block.jump = hir.ConditionalJump(
                    value=parse_expression(s.expression),
                    true_bb=true_bb,
                    false_bb=false_bb if false_bb is not None else post_conditional_bb
                )

                base_blocks.append(true_bb)
                base_block = true_bb
                parse_statements(s.true_body, post_loop_bb=post_loop_bb)
                if not isinstance(base_block.jump, hir.Return):
                    base_block.jump = hir.UnconditionalJump(post_conditional_bb)

                if false_bb:
                    base_blocks.append(false_bb)
                    base_block = false_bb
                    parse_statements(s.false_body, post_loop_bb=post_loop_bb)
                    if not isinstance(base_block.jump, hir.Return):
                        base_block.jump = hir.UnconditionalJump(post_conditional_bb)

                base_block = post_conditional_bb
                base_blocks.append(post_conditional_bb)
            else:
                raise NotImplementedError(type(s))

        def parse_statements(statements: list[front.Statement], post_loop_bb: hir.BaseBlock | None):
            for s in statements:
                parse_statement(s, post_loop_bb=post_loop_bb)

        parse_statements(f.body, None)
        if not isinstance(base_block.jump, hir.Return):
            base_block.jump = hir.Return()

        result.append(hir.Function(base_blocks))

    return result


def print_function_hir(function: hir.Function):
    def print_op(o: hir.Operation):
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
        elif isinstance(e, hir.BinaryOperation):
            return f'{print_expr(e.left_operand)} {e.op} {print_expr(e.right_operand)}'
        else:
            raise NotImplementedError(type(e))

    for idx, bb in enumerate(function.base_blocks):
        print(f'BB{idx}:')
        for op in bb.operations:
            print('\t'+print_op(op))

        if isinstance(bb.jump, hir.ConditionalJump):
            true_bb_idx = function.base_blocks.index(bb.jump.true_bb)
            false_bb_idx = function.base_blocks.index(bb.jump.false_bb)
            print(f'\tgoto {print_expr(bb.jump.value)} ? BB{true_bb_idx} : BB{false_bb_idx}')
        elif isinstance(bb.jump, hir.UnconditionalJump):
            print(f'\tgoto BB{function.base_blocks.index(bb.jump.bb)}')
        elif isinstance(bb.jump, hir.Return):
            if bb.jump.value is not None:
                print(f'\treturn {print_expr(bb.jump.value)}')
            else:
                print('\treturn')
        else:
            raise NotImplementedError(type(bb.jump))
