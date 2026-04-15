from .. import ast
from .src import hir


def ast_to_hir(a: ast.AST):
    result = list[hir.Function]()

    for f in a.functions:
        base_blocks = list[hir.BaseBlock]()

        def create_base_block_for_expression(
            e: ast.Expression,
            dst: hir.BaseBlock
        ):
            if isinstance(e, ast.Literal):
                return hir.BaseBlock(
                    operations=[hir.Operation(
                        dst=hir.Variable(name='t'),
                        left_operand=hir.Literal(e.value),
                        op='+',
                        right_operand=hir.Literal(0)
                    )],
                    jump=hir.UnconditionalJump(bb=dst)
                )

        for s in f.body:
            bb = hir.BaseBlock()

            if isinstance(s, ast.Assignment):
                ...
