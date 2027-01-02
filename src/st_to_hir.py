import st
import hir
import ctypes
from typing import Generator, final, override
from dataclasses import dataclass, field


@final
class _JumpNotSet(hir.Jump):

    @override
    def variable_refs(self) -> Generator[hir.Variable, None, None]:
        raise RuntimeError()

    @override
    def replace_variable_ref(self, a: hir.Variable, b: hir.Variable) -> None:
        raise RuntimeError()


@dataclass
class Context:
    ast: st.AST
    types: dict[st.Type, type[ctypes._SimpleCData | ctypes._Pointer | ctypes.Array | ctypes.Structure]] \
        = field(default_factory=dict)


def get_c_type(
    type: st.Type, ctx: Context
) -> type[ctypes._SimpleCData | ctypes._Pointer | ctypes.Array | ctypes.Structure]:
    result = ctx.types.get(type)
    if result is not None:
        return result

    if isinstance(type, st.BuiltinType):
        result = type.ctype
    elif isinstance(type, st.ArrayType):
        result = get_c_type(type.element_type, ctx) * type.size
    elif isinstance(type, st.PointerType):
        result = ctypes.POINTER(get_c_type(type.element_type, ctx))
    elif isinstance(type, st.StructType):
        struct = ctx.ast.structs[type.name]

        class S(ctypes.Structure):
            _fields_ = [
                (f.name, get_c_type(f.type, ctx)) for f in struct.data_members
            ]
        result = S
    else:
        raise NotImplementedError(type)

    ctx.types[type] = result
    return result


def st_function_to_hir(ctx: Context, function: st.DefinedFunction):
    base_blocks = list[hir.BaseBlock]()

    scopes = [{p.name: hir.Variable(p.name, get_c_type(p.type, ctx)) for p in function.parameters}]
    next_tmp_var_idx = 0

    base_block = hir.BaseBlock(instructions=[], jump=_JumpNotSet())
    base_blocks.append(base_block)

    def get_var(name: str):
        for scope in reversed(scopes):
            var = scope.get(name)
            if var is not None:
                return var
        else:
            raise RuntimeError(f'"{name}" is not defined')

    def var_or_temp(e: hir.Expression):
        if isinstance(e, hir.Variable):
            return e

        nonlocal next_tmp_var_idx
        name = f'%{next_tmp_var_idx}'
        variable = hir.Variable(name=name, tp=e.result_type())
        scopes[-1][name] = variable
        next_tmp_var_idx += 1
        base_block.instructions.append(hir.Assignment(variable, e))
        return variable

    def var_or_literal(e: hir.Expression):
        if not isinstance(e, hir.Variable) and not isinstance(e, hir.Literal):
            e = var_or_temp(e)
        return e

    def parse_expression(s: st.Expression, dst_var: hir.Variable | None = None) -> hir.Expression:
        nonlocal base_block

        if isinstance(s, st.NumericLiteral):
            return hir.Literal(value=s.value)
        elif isinstance(s, st.CStringLiteral):
            array_expression = hir.Array(tp=ctypes.c_uint8*len(s.value))
            if dst_var:
                var = dst_var
                base_block.instructions.append(hir.Assignment(dst=var, value=array_expression))
            else:
                var = var_or_temp(array_expression)

            for i, char in enumerate(s.value):
                base_block.instructions.append(hir.ArrayAssignment(
                    variable=var,
                    index=hir.Literal(ctypes.c_int32(i)),
                    value=hir.Literal(ctypes.c_uint8(char))
                ))
            return var
        elif isinstance(s, st.VariableReference):
            return get_var(s.name)
        elif isinstance(s, st.VariablePointer):
            return hir.UnaryOperator(op='&', operand=get_var(s.variable_name))
        elif isinstance(s, st.Cast):
            expression_var = var_or_temp(parse_expression(s.expression))
            assert isinstance(s.dst_type, st.BuiltinType)
            if expression_var.result_type() is s.dst_type.ctype:
                return expression_var
            else:
                return hir.Cast(expression_var, dst_type=get_c_type(s.dst_type, ctx))
        elif isinstance(s, st.PointerDereference):
            return hir.UnaryOperator(op='*', operand=get_var(s.variable_name))
        elif isinstance(s, st.BinaryOp):
            left = var_or_literal(parse_expression(s.left))
            left_type = left.result_type()

            if s.op == '||' or s.op == '&&':
                if s.op == '||':
                    left = var_or_literal(hir.BinaryOperator(left, '==', hir.Literal(left_type(0))))
                    value = var_or_temp(hir.Literal(left_type(1)))
                else:
                    value = var_or_temp(hir.Literal(left_type(0)))

                bb_on_true = hir.BaseBlock([], _JumpNotSet())
                bb_end = hir.BaseBlock([], _JumpNotSet())
                base_block.jump = hir.ConditionalJump(left, true_bb=bb_on_true, false_bb=bb_end)

                base_blocks.append(bb_on_true)
                base_block = bb_on_true
                right = var_or_literal(parse_expression(s.right, dst_var=value))
                if right != value:
                    base_block.instructions.append(hir.Assignment(value, right))
                base_block.jump = hir.UnconditionalJump(bb_end)

                base_blocks.append(bb_end)
                base_block = bb_end

                return value

            right = var_or_literal(parse_expression(s.right))
            right_type = right.result_type()
            assert left_type is right_type, (left_type, right_type)
            return hir.BinaryOperator(
                left_operand=left,
                op=s.op,
                right_operand=right
            )
        elif isinstance(s, st.FunctionCall):
            args = [var_or_literal(parse_expression(a)) for a in s.arguments]
            if ctx.ast.structs.get(s.name):
                c_type = get_c_type(st.StructType(name=s.name), ctx)
                assert issubclass(c_type, ctypes.Structure), type(c_type)
                instance_creation_expression = hir.StructInstanceCreation(tp=c_type)
                if dst_var:
                    var = dst_var
                    base_block.instructions.append(hir.Assignment(dst=var, value=instance_creation_expression))
                else:
                    var = var_or_temp(instance_creation_expression)
                for member_name, arg in zip([f[0] for f in c_type._fields_], args):
                    base_block.instructions.append(hir.StructMemberAssignment(
                        variable=var,
                        member_name=member_name,
                        value=arg
                    ))
                return var
            function = next(f for f in ctx.ast.functions if f.name == s.name)
            if function.return_type is None:
                raise RuntimeError(f'Function \"{function.name}\" doesn\'t return value')
            return hir.FunctionCall(
                name=s.name,
                arguments=args,
                return_tp=get_c_type(function.return_type, ctx)
            )
        elif isinstance(s, st.Array):
            elements = [parse_expression(e) for e in s.elements]
            element_type = elements[0].result_type()
            array_expression = hir.Array(tp=element_type*len(s.elements))
            if dst_var:
                var = dst_var
                base_block.instructions.append(hir.Assignment(dst=var, value=array_expression))
            else:
                var = var_or_temp(array_expression)

            for i, element in enumerate(elements):
                base_block.instructions.append(hir.ArrayAssignment(
                    variable=var,
                    index=hir.Literal(ctypes.c_int32(i)),
                    value=element
                ))
            return var
        elif isinstance(s, st.ArrayAccess):
            array = var_or_temp(parse_expression(s.variable))
            index = var_or_literal(parse_expression(s.index))
            return hir.ArrayAccess(varialbe=array, index=index)
        elif isinstance(s, st.StructMemberAccess):
            var = var_or_temp(parse_expression(s.variable))
            return hir.StructMemberAccess(var, member_name=s.member_name)
        else:
            raise NotImplementedError(type(s))

    def parse_statement(
        s: st.Statement,
        pre_loop_bb: hir.BaseBlock | None = None,
        post_loop_bb: hir.BaseBlock | None = None
    ):
        nonlocal base_block

        if isinstance(s, st.VariableDefinition):
            if s.name in scopes[-1]:
                raise RuntimeError(f'variable "{s.name}" is already defined')

            hir_name = s.name

            for scope_idx, scope in reversed(list(enumerate(scopes[:-1]))):
                # variable is defined in outer scope, add suffix
                if hir_name in scope:
                    hir_name = f'{hir_name}%{scope_idx}'
                    break

            variable = hir.Variable(name=hir_name, tp=get_c_type(s.type, ctx))
            scopes[-1][s.name] = variable
            value_expression = parse_expression(s.value_expression, variable)
            expression_type = value_expression.result_type()
            variable_type = variable.result_type()

            assert expression_type is variable_type, (expression_type, variable_type)

            if value_expression is not variable:
                base_block.instructions.append(hir.Assignment(
                    dst=variable,
                    value=value_expression
                ))

        elif isinstance(s, st.Assignment):
            if isinstance(s.dst_expression, st.VariableReference):
                variable = get_var(s.dst_expression.name)
                value_expression = parse_expression(s.value_expression)

                expression_type = value_expression.result_type()
                variable_type = variable.result_type()

                assert expression_type is variable_type, (expression_type, variable_type)

                # No need to assign self
                if value_expression is not variable:
                    base_block.instructions.append(hir.Assignment(
                        dst=variable,
                        value=value_expression
                    ))
            elif isinstance(s.dst_expression, st.ArrayAccess):
                var = s.dst_expression.variable
                assert isinstance(var, st.VariableReference)
                variable = get_var(var.name)
                index = var_or_literal(parse_expression(s.dst_expression.index))
                value = var_or_literal(parse_expression(s.value_expression))
                base_block.instructions.append(hir.ArrayAssignment(
                    variable=variable,
                    index=index,
                    value=value
                ))
            elif isinstance(s.dst_expression, st.PointerDereference):
                variable = get_var(s.dst_expression.variable_name)
                value = var_or_literal(parse_expression(s.value_expression))
                base_block.instructions.append(hir.PointerAssignment(
                    variable=variable,
                    value=value
                ))
            elif isinstance(s.dst_expression, st.StructMemberAccess):
                var = s.dst_expression.variable
                assert isinstance(var, st.VariableReference)
                variable = get_var(var.name)
                value = var_or_literal(parse_expression(s.value_expression))
                base_block.instructions.append(hir.StructMemberAssignment(
                    variable=variable,
                    member_name=s.dst_expression.member_name,
                    value=value
                ))
            else:
                raise NotImplementedError(type(s.dst_expression))
        elif isinstance(s, st.FunctionCall):
            args = [var_or_literal(parse_expression(a)) for a in s.arguments]
            if ctx.ast.structs.get(s.name):
                parse_expression(s)  # New instance is created, but not assigned?
                # c_type = get_c_type(st.StructType(name=s.name), ctx)
                # assert isinstance(c_type, ctypes.Structure)
                # instance_cre
                # base_block.instructions.append(hir.StructInstanceCreation(
                #     tp=c_type,
                #     arguments=args
                # ))
            else:
                f = next(f for f in ctx.ast.functions if f.name == s.name)
                if f.return_type is None:
                    base_block.instructions.append(hir.ProcedureCall(
                        name=s.name,
                        arguments=args
                    ))
                else:
                    base_block.instructions.append(hir.FunctionCall(
                        name=s.name,
                        arguments=args,
                        return_tp=get_c_type(f.return_type, ctx)
                    ))
        elif isinstance(s, st.Return):
            if s.expression:
                expression = parse_expression(s.expression)
                expression_type = expression.result_type()
                assert (
                    expression_type is get_c_type(function.return_type, ctx) if function.return_type else None
                ), (expression_type, function.return_type)
                base_block.jump = hir.Return(value=var_or_literal(expression))
            else:
                base_block.jump = hir.Return()

        elif isinstance(s, st.WhileLoop):
            if len(base_block.instructions) == 0:
                condition_bb = base_block
            else:
                condition_bb = hir.BaseBlock(instructions=[], jump=_JumpNotSet())
                base_block.jump = hir.UnconditionalJump(condition_bb)

                base_blocks.append(condition_bb)
                base_block = condition_bb

            loop_bb = hir.BaseBlock(instructions=[], jump=_JumpNotSet())
            _post_loop_bb = hir.BaseBlock(instructions=[], jump=_JumpNotSet())
            if s.false_body:
                false_bb = hir.BaseBlock(instructions=[], jump=_JumpNotSet())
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
            loop_bb = hir.BaseBlock(instructions=[], jump=_JumpNotSet())
            _post_loop_bb = hir.BaseBlock(instructions=[], jump=_JumpNotSet())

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
            base_block = hir.BaseBlock(instructions=[], jump=_JumpNotSet())
        elif isinstance(s, st.LoopContinue):
            assert pre_loop_bb
            base_block.jump = hir.UnconditionalJump(pre_loop_bb)
            base_block = hir.BaseBlock(instructions=[], jump=_JumpNotSet())
        elif isinstance(s, st.Conditional):
            post_conditional_bb = hir.BaseBlock(instructions=[], jump=_JumpNotSet())
            true_bb = hir.BaseBlock(instructions=[], jump=_JumpNotSet())

            if s.false_body:
                false_bb = hir.BaseBlock(instructions=[], jump=_JumpNotSet())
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
        elif isinstance(s, st.Scope):
            parse_statements(s.body, pre_loop_bb=pre_loop_bb, post_loop_bb=post_loop_bb)
        else:
            raise NotImplementedError(type(s))

    def parse_statements(
        statements: list[st.Statement],
        pre_loop_bb: hir.BaseBlock | None,
        post_loop_bb: hir.BaseBlock | None
    ):
        scopes.append({})
        for s in statements:
            parse_statement(s, pre_loop_bb=pre_loop_bb, post_loop_bb=post_loop_bb)
        scopes.pop()

    parse_statements(function.body, None, None)
    if not isinstance(base_block.jump, hir.Return):
        base_block.jump = hir.Return()

    params = [hir.ParameterNameAndType(name=p.name, type=get_c_type(p.type, ctx)) for p in function.parameters]

    return hir.DefinedFunction(
        name=function.name,
        parameters=params,
        return_type=get_c_type(function.return_type, ctx) if function.return_type is not None else None,
        base_blocks=base_blocks
    )


def st_to_hir(a: st.AST):
    result = hir.Hir(functions=[])

    ctx = Context(ast=a)

    for f in a.functions:
        if isinstance(f, st.DefinedFunction):
            result.functions.append(st_function_to_hir(ctx, f))
        else:
            result.functions.append(hir.ExternalFunction(
                name=f.name,
                parameters=[hir.ParameterNameAndType(p.name, get_c_type(p.type, ctx)) for p in f.parameters],
                return_type=get_c_type(f.return_type, ctx) if f.return_type else None
            ))

    return result
