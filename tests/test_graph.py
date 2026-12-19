import hir
import ctypes
import hir_graph


def test_dominance_loop():
    bb = [
        hir.BaseBlock([], hir.Return()) for _ in range(4)
    ]

    bb[0].jump = hir.UnconditionalJump(bb[1])
    bb[1].jump = hir.UnconditionalJump(bb[2])
    bb[2].jump = hir.ConditionalJump(value=hir.Literal(ctypes.c_int32(1)), true_bb=bb[1], false_bb=bb[3])
    bb[3].jump = hir.Return()

    func = hir.DefinedFunction(name='a', parameters=[], return_type=None, base_blocks=bb)

    info = hir_graph.get_edges_info(func)
    assert info.succs_by_pred == {
        -1: [0],
        0: [1],
        1: [2],
        2: [1, 3],
        3: [4]
    }

    assert hir_graph.get_dominance_info(info).dominators_by_dominated == {
        0: [0],
        1: [1, 0],
        2: [2, 1, 0],
        3: [3, 2, 1, 0]
    }


def test_dominance_diverged():
    bb = [
        hir.BaseBlock([], hir.Return()) for _ in range(6)
    ]

    bb[0].jump = hir.ConditionalJump(value=hir.Literal(ctypes.c_int32(1)), true_bb=bb[1], false_bb=bb[3])

    # left
    bb[1].jump = hir.UnconditionalJump(bb[2])
    bb[2].jump = hir.UnconditionalJump(bb[5])

    # right
    bb[3].jump = hir.UnconditionalJump(bb[4])
    bb[4].jump = hir.UnconditionalJump(bb[5])

    bb[5].jump = hir.Return()

    func = hir.DefinedFunction(name='a', parameters=[], return_type=None, base_blocks=bb)

    info = hir_graph.get_edges_info(func)
    assert hir_graph.get_dominance_info(info).dominators_by_dominated == {
        0: [0],
        1: [1, 0],
        2: [2, 1, 0],
        3: [3, 0],
        4: [4, 3, 0],
        5: [5, 0]
    }


def test_dominance_cross():
    bb = [
        hir.BaseBlock([], hir.Return()) for _ in range(6)
    ]

    bb[0].jump = hir.UnconditionalJump(bb[1])

    # left
    bb[1].jump = hir.ConditionalJump(value=hir.Literal(ctypes.c_int32(1)), false_bb=bb[2], true_bb=bb[3])
    bb[2].jump = hir.UnconditionalJump(bb[5])

    # right
    bb[3].jump = hir.ConditionalJump(value=hir.Literal(ctypes.c_int32(1)), false_bb=bb[2], true_bb=bb[4])
    bb[4].jump = hir.UnconditionalJump(bb[5])

    bb[5].jump = hir.Return()

    func = hir.DefinedFunction(name='a', parameters=[], return_type=None, base_blocks=bb)

    info = hir_graph.get_edges_info(func)
    assert hir_graph.get_dominance_info(info).dominators_by_dominated == {
        0: [0],
        1: [1, 0],
        2: [2, 1, 0],
        3: [3, 1, 0],
        4: [4, 3, 1, 0],
        5: [5, 1, 0]
    }
