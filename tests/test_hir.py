import hir
import ctypes


def test_hir_variable_refs():
    a = hir.Variable('a', ctypes.c_int)
    b = hir.Variable('b', ctypes.c_int)
    c = hir.Variable('c', ctypes.c_int)

    bb = hir.BaseBlock(
        [
            hir.Assignment(dst=a, value=hir.BinaryOperator(b, '+', a)),
            hir.ProcedureCall('f', [b, c, a, b])
        ],
        jump=hir.Return()
    )

    bb.jump = hir.ConditionalJump(value=a, true_bb=bb, false_bb=bb)

    assert list(bb.variable_refs()) == [
        hir.Variable('b', ctypes.c_int),
        hir.Variable('a', ctypes.c_int),
        hir.Variable('c', ctypes.c_int),
    ]


def test_hir_replace_variable_refs():
    a = hir.Variable('a', ctypes.c_int)
    b = hir.Variable('b', ctypes.c_int)
    c = hir.Variable('c', ctypes.c_int)

    d = hir.Variable('d', ctypes.c_int)

    bb = hir.BaseBlock(
        [
            hir.ProcedureCall('f', [b, c, a, b, a]),
            hir.Assignment(dst=b, value=hir.BinaryOperator(c, '-', a)),
            hir.ProcedureCall('f0', [a, b]),
        ],
        jump=hir.Return()
    )
    bb.jump = hir.ConditionalJump(value=a, true_bb=bb, false_bb=bb)

    bb.replace_variable_refs_before_assignment(a=a, b=d)

    assert bb.instructions == [
        hir.ProcedureCall('f', [b, c, d, b, d]),
        hir.Assignment(dst=b, value=hir.BinaryOperator(c, '-', d)),
        hir.ProcedureCall('f0', arguments=[d, b])
    ]
    assert bb.jump == hir.ConditionalJump(value=d, true_bb=bb, false_bb=bb)


def test_hir_replace_variable_refs_before_assignment():
    a = hir.Variable('a', ctypes.c_int)
    b = hir.Variable('b', ctypes.c_int)
    c = hir.Variable('c', ctypes.c_int)

    d = hir.Variable('d', ctypes.c_int)

    bb = hir.BaseBlock(
        [
            hir.ProcedureCall('f', [b, c, a, b, a]),
            hir.Assignment(dst=b, value=hir.BinaryOperator(c, '-', a)),
            hir.Assignment(dst=a, value=hir.BinaryOperator(b, '+', a)),
            hir.ProcedureCall('f0', [a, b]),
        ],
        jump=hir.Return()
    )
    bb.jump = hir.ConditionalJump(value=a, true_bb=bb, false_bb=bb)

    bb.replace_variable_refs_before_assignment(a=a, b=d)

    assert bb.instructions == [
        hir.ProcedureCall('f', [b, c, d, b, d]),
        hir.Assignment(dst=b, value=hir.BinaryOperator(c, '-', d)),
        hir.Assignment(dst=a, value=hir.BinaryOperator(b, '+', d)),
        hir.ProcedureCall('f0', arguments=[a, b])
    ]
    assert bb.jump == hir.ConditionalJump(value=a, true_bb=bb, false_bb=bb)


def test_hir_replace_last_variable_def_and_refs():
    a = hir.Variable('a', ctypes.c_int)
    b = hir.Variable('b', ctypes.c_int)
    c = hir.Variable('c', ctypes.c_int)

    d = hir.Variable('d', ctypes.c_int)

    bb = hir.BaseBlock(
        [
            hir.ProcedureCall('f', [b, c, a, b, a]),
            hir.Assignment(dst=b, value=hir.BinaryOperator(c, '-', a)),
            hir.Assignment(dst=a, value=hir.BinaryOperator(b, '+', a)),
            hir.ProcedureCall('f0', [a, b]),
        ],
        jump=hir.Return()
    )
    bb.jump = hir.ConditionalJump(value=a, true_bb=bb, false_bb=bb)

    bb.replace_last_variable_def_and_refs(a, d)

    assert bb.instructions == [
        hir.ProcedureCall('f', [b, c, a, b, a]),
        hir.Assignment(dst=b, value=hir.BinaryOperator(c, '-', a)),
        hir.Assignment(dst=d, value=hir.BinaryOperator(b, '+', d)),
        hir.ProcedureCall('f0', arguments=[d, b])
    ]
    assert bb.jump == hir.ConditionalJump(value=d, true_bb=bb, false_bb=bb)
