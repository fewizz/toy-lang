import hir
import ctypes


# def test_hir_interpret_array():
#     arr = hir.Variable(name='arr')
#     bb = hir.BaseBlock(
#         [
#             hir.Array(arr, type=)
#         ],
#         jump=hir.Return()
#     )
#     bb.jump = hir.ConditionalJump(value=a, true_bb=bb, false_bb=bb)