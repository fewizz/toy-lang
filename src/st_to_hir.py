import st
import hir


def ast_to_hir(a: st.AST):
    result = list[hir.Function]()

    for f in a.functions:
        base_blocks = list[hir.BaseBlock]()

        variables = {p.name: hir.Variable(p.name) for p in f.parameters}
        variables_idx = 0

        base_block = hir.BaseBlock(operations=[], jump=hir.Jump())
        base_blocks.append(base_block)

        def var_or_literal(e: hir.Expression):
            nonlocal variables_idx
            if not isinstance(e, hir.Variable) and not isinstance(e, hir.Literal):
                name = f'%{variables_idx}'
                variable = hir.Variable(name=name)
                variables[name] = variable
                variables_idx += 1
                base_block.operations.append(hir.Assignment(variable, e))
                e = variable
            return e

        def parse_expression(s: st.Expression) -> hir.Expression:
            if isinstance(s, st.Literal):
                return hir.Literal(value=s.value)
            elif isinstance(s, st.VariableReference):
                return variables[s.name]
            elif isinstance(s, st.BinaryOp):
                left_expression = var_or_literal(parse_expression(s.left))
                right_expression = var_or_literal(parse_expression(s.right))
                return hir.BinaryOperation(
                    left_operand=left_expression,
                    op=s.op,
                    right_operand=right_expression
                )
            elif isinstance(s, st.FunctionCall):
                args = [var_or_literal(parse_expression(a)) for a in s.arguments]
                return hir.FunctionCall(
                    name=s.name,
                    arguments=args
                )
            else:
                raise NotImplementedError(type(s))

        def parse_statement(
            s: st.Statement,
            pre_loop_bb: hir.BaseBlock | None = None,
            post_loop_bb: hir.BaseBlock | None = None
        ):
            nonlocal base_block

            if isinstance(s, st.VariableDeclaration) or isinstance(s, st.Assignment):
                if isinstance(s, st.VariableDeclaration):
                    variable = hir.Variable(name=s.name)
                    variables[s.name] = variable
                else:
                    variable = variables[s.name]

                expression = parse_expression(s.expression)
                base_block.operations.append(hir.Assignment(
                    dst=variable,
                    value=expression
                ))
            elif isinstance(s, st.FunctionCall):
                args = [var_or_literal(parse_expression(a)) for a in s.arguments]
                base_block.operations.append(hir.FunctionCall(
                    name=s.name,
                    arguments=args
                ))
            elif isinstance(s, st.Return):
                if s.expression:
                    expression = parse_expression(s.expression)
                    base_block.jump = hir.Return(value=expression)
                else:
                    base_block.jump = hir.Return()
            elif isinstance(s, st.WhileLoop):
                if len(base_block.operations) == 0:
                    condition_bb = base_block
                else:
                    condition_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                    base_block.jump = hir.UnconditionalJump(condition_bb)

                    base_blocks.append(condition_bb)
                    base_block = condition_bb

                loop_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                _post_loop_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                if s.false_body:
                    false_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                else:
                    false_bb = None

                base_block.jump = hir.ConditionalJump(
                    value=var_or_literal(parse_expression(s.expression)),
                    true_bb=loop_bb,
                    false_bb=false_bb or _post_loop_bb
                )

                base_blocks.append(loop_bb)
                base_block = loop_bb
                parse_statements(s.body, pre_loop_bb=condition_bb, post_loop_bb=_post_loop_bb)
                if not isinstance(base_block.jump, hir.Return):
                    base_block.jump = hir.UnconditionalJump(condition_bb)

                if false_bb:
                    base_block = false_bb
                    parse_statements(s.false_body, pre_loop_bb=None, post_loop_bb=None)
                    base_block.jump = hir.UnconditionalJump(_post_loop_bb)
                    base_blocks.append(base_block)

                base_blocks.append(_post_loop_bb)
                base_block = _post_loop_bb
            elif isinstance(s, st.DoWhileLoop):
                loop_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                _post_loop_bb = hir.BaseBlock(operations=[], jump=hir.Jump())

                base_block.jump = hir.UnconditionalJump(loop_bb)
                base_blocks.append(loop_bb)
                base_block = loop_bb
                parse_statements(s.body, pre_loop_bb=loop_bb, post_loop_bb=_post_loop_bb)
                base_block.jump = hir.UnconditionalJump(loop_bb)

                base_block.jump = hir.ConditionalJump(
                    value=var_or_literal(parse_expression(s.expression)),
                    true_bb=loop_bb,
                    false_bb=_post_loop_bb
                )

                base_blocks.append(_post_loop_bb)
                base_block = _post_loop_bb
            elif isinstance(s, st.LoopBreak):
                assert post_loop_bb
                base_block.jump = hir.UnconditionalJump(post_loop_bb)
                base_block = hir.BaseBlock(operations=[], jump=hir.Jump())
            elif isinstance(s, st.LoopContinue):
                assert pre_loop_bb
                base_block.jump = hir.UnconditionalJump(pre_loop_bb)
                base_block = hir.BaseBlock(operations=[], jump=hir.Jump())
            elif isinstance(s, st.Conditional):
                post_conditional_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                true_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                if s.false_body:
                    false_bb = hir.BaseBlock(operations=[], jump=hir.Jump())
                else:
                    false_bb = None

                base_block.jump = hir.ConditionalJump(
                    value=var_or_literal(parse_expression(s.expression)),
                    true_bb=true_bb,
                    false_bb=false_bb if false_bb is not None else post_conditional_bb
                )

                base_blocks.append(true_bb)
                base_block = true_bb
                parse_statements(s.true_body, pre_loop_bb=pre_loop_bb, post_loop_bb=post_loop_bb)
                if not isinstance(base_block.jump, hir.Return):
                    base_block.jump = hir.UnconditionalJump(post_conditional_bb)

                if false_bb:
                    base_blocks.append(false_bb)
                    base_block = false_bb
                    parse_statements(s.false_body, pre_loop_bb=pre_loop_bb, post_loop_bb=post_loop_bb)
                    if not isinstance(base_block.jump, hir.Return):
                        base_block.jump = hir.UnconditionalJump(post_conditional_bb)

                base_block = post_conditional_bb
                base_blocks.append(post_conditional_bb)
            else:
                raise NotImplementedError(type(s))

        def parse_statements(
            statements: list[st.Statement],
            pre_loop_bb: hir.BaseBlock | None,
            post_loop_bb: hir.BaseBlock | None
        ):
            for s in statements:
                parse_statement(s, pre_loop_bb=pre_loop_bb, post_loop_bb=post_loop_bb)

        parse_statements(f.body, None, None)
        if not isinstance(base_block.jump, hir.Return):
            base_block.jump = hir.Return()

        result.append(hir.Function(name=f.name, base_blocks=base_blocks))

    return result
