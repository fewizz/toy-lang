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

        def parse_statement(s: front.Statement):
            nonlocal variables_idx
            nonlocal base_block

            if isinstance(s, front.Literal):
                mapping[s] = hir.Literal(value=s.value)
            elif isinstance(s, front.VariableDeclaration) or isinstance(s, front.Assignment):
                parse_statement(s.expression)
                variable = hir.Variable(name=s.name)
                base_block.operations.append(hir.Assignment(
                    dst=variable,
                    value=mapping[s.expression]
                ))
            elif isinstance(s, front.FunctionCall):
                for a in s.arguments:
                    parse_statement(a)
                variable = hir.Variable(name=f'%{variables_idx}')
                variables_idx += 1
                mapping[s] = variable
                base_block.operations.append(hir.FunctionCall(
                    dst=variable,
                    name=s.name,
                    arguments=[mapping[a] for a in s.arguments]
                ))
            elif isinstance(s, front.VariableReference):
                mapping[s] = hir.Variable(name=s.name)
            elif isinstance(s, front.Return):
                if s.expression:
                    parse_statement(s.expression)
                    base_block.jump = hir.Return(value=mapping[s.expression])
                else:
                    base_block.jump = hir.Return()
            elif isinstance(s, front.BinaryOp):
                parse_statement(s.left)
                parse_statement(s.right)
                variable = hir.Variable(name=f'%{variables_idx}')
                variables_idx += 1
                mapping[s] = variable
                base_block.operations.append(hir.BinaryOperation(
                    dst=variable,
                    left_operand=mapping[s.left],
                    op=s.op,
                    right_operand=mapping[s.right]
                ))
            elif isinstance(s, front.WhileLoop):
                condition_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                loop_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                post_loop_bb = hir.BaseBlock(operations=[], jump=hir.Jump())

                base_block.jump = hir.UnconditionalJump(condition_bb)

                base_blocks.append(condition_bb)
                base_block = condition_bb
                parse_statement(s.expression)
                base_block.jump = hir.ConditionalJump(
                    value=mapping[s.expression],
                    true_bb=loop_bb,
                    false_bb=post_loop_bb
                )

                base_blocks.append(loop_bb)
                base_block = loop_bb
                parse_statements(s.body)
                base_block.jump = hir.UnconditionalJump(condition_bb)

                base_blocks.append(post_loop_bb)
                base_block = post_loop_bb
            elif isinstance(s, front.DoWhileLoop):
                loop_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                post_loop_bb = hir.BaseBlock(operations=[], jump=hir.Jump())

                base_block.jump = hir.UnconditionalJump(loop_bb)
                base_blocks.append(loop_bb)
                base_block = loop_bb
                parse_statements(s.body)
                base_block.jump = hir.UnconditionalJump(loop_bb)

                parse_statement(s.expression)
                base_block.jump = hir.ConditionalJump(
                    value=mapping[s.expression],
                    true_bb=loop_bb,
                    false_bb=post_loop_bb
                )

                base_blocks.append(post_loop_bb)
                base_block = post_loop_bb
            elif isinstance(s, front.Conditional):
                post_conditional_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                true_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                if s.false_body:
                    false_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                else:
                    false_bb = None

                # base_block.jump = hir.UnconditionalJump(condition_bb)

                # base_blocks.append(condition_bb)
                # base_block = condition_bb
                parse_statement(s.expression)
                base_block.jump = hir.ConditionalJump(
                    value=mapping[s.expression],
                    true_bb=true_bb,
                    false_bb=false_bb if false_bb is not None else post_conditional_bb
                )

                base_blocks.append(true_bb)
                base_block = true_bb
                parse_statements(s.true_body)
                if not isinstance(base_block.jump, hir.Return):
                    base_block.jump = hir.UnconditionalJump(post_conditional_bb)

                if false_bb:
                    base_blocks.append(false_bb)
                    base_block = false_bb
                    parse_statements(s.false_body)
                    if not isinstance(base_block.jump, hir.Return):
                        base_block.jump = hir.UnconditionalJump(post_conditional_bb)

                base_block = post_conditional_bb
                base_blocks.append(post_conditional_bb)
            else:
                raise NotImplementedError(type(s))

        def parse_statements(statements: list[front.Statement]):
            for s in statements:
                parse_statement(s)

        parse_statements(f.body)
        if not isinstance(base_block.jump, hir.Return):
            base_block.jump = hir.Return()

        result.append(hir.Function(base_blocks))

    return result


def print_function_hir(function: hir.Function):
    def print_op(o: hir.Operation):
        if isinstance(o, hir.FunctionCall):
            return f'{o.dst} = {o.name}({', '.join(print_expr(a) for a in o.arguments)})'
        elif isinstance(o, hir.BinaryOperation):
            return f'{o.dst} = {print_expr(o.left_operand)} {o.op} {print_expr(o.right_operand)}'
        elif isinstance(o, hir.Assignment):
            return f'{o.dst} = {print_expr(o.value)}'
        else:
            raise NotImplementedError(type(o))

    def print_expr(e: hir.Expression):
        if isinstance(e, hir.Variable):
            return e.name
        elif isinstance(e, hir.Literal):
            return str(e.value)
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
