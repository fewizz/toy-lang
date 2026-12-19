import st
import hir
import toy_to_st
import st_to_hir
import ctypes


def test_hir_while_loop_continue():
    function = toy_to_st.try_parse_function(toy_to_st.SrcCursor("""
    i32s f() {
        i32s i = 0;
        while (i < 2) {
            i = i + 1;
            if (i > 0) {
                continue;
            }
            i = i + 2;
        }
        return i;
    }
    """), [])

    f = st_to_hir.ast_to_hir(st.AST(functions=[function])).functions[0]
    assert isinstance(f, hir.DefinedFunction)
    bb = f.base_blocks

    op, = bb[0].instructions
    assert isinstance(op, hir.Assignment)
    assert op.value.value.value == 0  # type: ignore

    op, = bb[1].instructions  # `continue` should jump here
    assert isinstance(op, hir.Assignment)
    assert isinstance(op.value, hir.BinaryOperator)

    op_0, op_1 = bb[2].instructions
    assert isinstance(op_0, hir.Assignment)
    assert isinstance(op_1, hir.Assignment)

    op = bb[3].instructions
    assert len(bb[3].instructions) == 0
    jump = bb[3].jump
    assert isinstance(jump, hir.UnconditionalJump)
    assert jump.bb is bb[1]


def test_hir_return_from_while_loop():
    function = toy_to_st.try_parse_function(toy_to_st.SrcCursor("""
    i32s f() {
        while (1) {
            return 0;
        }
        return 1;
    }
    """), [])

    f = st_to_hir.ast_to_hir(st.AST(functions=[function])).functions[0]
    assert isinstance(f, hir.DefinedFunction)
    bb = f.base_blocks

    assert len(bb[0].instructions) == 0
    assert isinstance(bb[0].jump, hir.ConditionalJump)

    assert len(bb[1].instructions) == 0
    assert isinstance(bb[1].jump, hir.Return)

    assert len(bb[2].instructions) == 0
    assert isinstance(bb[2].jump, hir.Return)


def test_hir_while_loop_break():
    function = toy_to_st.try_parse_function(toy_to_st.SrcCursor("""
    i32s f() {
        i32s i = 0;
        while (1) {
            i = 42;
            break;
        }
        return i;
    }
    """), [])

    f = st_to_hir.ast_to_hir(st.AST(functions=[function])).functions[0]
    assert isinstance(f, hir.DefinedFunction)
    bb = f.base_blocks

    op, = bb[0].instructions
    assert isinstance(op, hir.Assignment)

    assert len(bb[1].instructions) == 0
    assert isinstance(bb[1].jump, hir.ConditionalJump)

    op, = bb[2].instructions
    assert isinstance(op, hir.Assignment)
    assert isinstance(bb[2].jump, hir.UnconditionalJump)

    assert len(bb[3].instructions) == 0
    assert isinstance(bb[3].jump, hir.Return)


def test_hir_if_else_inside_do_while_loop():
    function = toy_to_st.try_parse_function(toy_to_st.SrcCursor("""
    i32s f() {
        i32s i = 0;
        do {
            if (i == 0) {
                i = i + 4;
            }
            else {
                break;
            }

            i = i + 2;
        } while(1);

        i = i + 2;

        return i;
    }
    """), [])

    f = st_to_hir.ast_to_hir(st.AST(functions=[function])).functions[0]
    assert isinstance(f, hir.DefinedFunction)
    bb = f.base_blocks

    insn, = bb[0].instructions
    assert isinstance(insn, hir.Assignment)
    assert bb[0].jump == hir.UnconditionalJump(bb[1])

    insn = bb[1].instructions
    assert bb[1].jump == hir.ConditionalJump(value=hir.Variable('%0', tp=ctypes.c_int), true_bb=bb[2], false_bb=bb[3])

    # true body
    insn, = bb[2].instructions
    assert isinstance(insn, hir.Assignment)
    assert bb[2].jump == hir.UnconditionalJump(bb[4])  # после else

    # false body
    assert len(bb[3].instructions) == 0
    assert bb[3].jump == hir.UnconditionalJump(bb[5])  # после цикла


def test_st_to_hir_array():
    function = toy_to_st.try_parse_function(toy_to_st.SrcCursor("""
    i32s f() {
        i32s[4] x = [2, 3, 4, 5];
        return 0;
    }
    """), [])

    f = st_to_hir.ast_to_hir(st.AST(functions=[function])).functions[0]
    assert isinstance(f, hir.DefinedFunction)
    bb = f.base_blocks

    assert len(bb[0].instructions) == 5

    insn = bb[0].instructions[0]
    assert isinstance(insn, hir.Assignment)
    assert insn.dst.name == 'x'
    assert isinstance(insn.value, hir.Array)
    assert insn.value.length == 4

    insn = bb[0].instructions[1]
    assert isinstance(insn, hir.ArrayAssignment)
    insn = bb[0].instructions[2]
    assert isinstance(insn, hir.ArrayAssignment)
    insn = bb[0].instructions[3]
    assert isinstance(insn, hir.ArrayAssignment)
    insn = bb[0].instructions[4]
    assert isinstance(insn, hir.ArrayAssignment)
