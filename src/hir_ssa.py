import hir
import hir_graph
from dataclasses import dataclass


@dataclass
class BBIdxAndVariable:
    bb_idx: int
    var: hir.Variable


@dataclass
class VarialbeUsageInfo:
    defs: list[hir.Variable]
    refs: list[hir.Variable]
    sees: list[BBIdxAndVariable]


def hir_function_ssa(function: hir.Function):
    edges_info = hir_graph.get_edges_info(function)
    # dominance_info = hir_graph.get_dominance_info(edges_info)
    # df = hir_graph.get_dominance_frontier_info(edges_info, dominance_info)

    variables_per_bb = dict[int, VarialbeUsageInfo]()

    for bb_idx, bb in enumerate(function.base_blocks):
        variables_per_bb[bb_idx] = VarialbeUsageInfo(
            defs=bb.last_variable_defs(),
            refs=bb.variable_refs_before_assignment(),
            sees=[]
        )

    all_defined_variables = function.last_variable_defs()

    for b_idx, bb in enumerate(function.base_blocks):

        b_vars = variables_per_bb[b_idx]

        for v in all_defined_variables:
            handled = set[int]()

            for a_idx in edges_info.preds(b_idx, skip_predecessors_of=lambda idx: idx in handled):
                a_vars = variables_per_bb[a_idx]
                d = next((a_var for a_var in a_vars.defs if a_var.name == v.name), None)
                if d is not None:
                    handled.add(a_idx)
                    b_vars.sees.append(BBIdxAndVariable(a_idx, d))

    for bb_idx, bb_vars in variables_per_bb.items():
        vars_by_name = dict[str, list[BBIdxAndVariable]]()
        used_variables = {v.name for v in bb_vars.refs}

        for sees in bb_vars.sees:
            if sees.var.name in used_variables:
                vars_by_name.setdefault(sees.var.name, []).append(sees)

        for v in vars_by_name.values():
            if len(v) < 1:
                continue

            function.base_blocks[bb_idx].instructions.insert(0, hir.Assignment(
                dst=hir.Variable(name=v[0].var.name),
                value=hir.FunctionCall(
                    name='φ', arguments=[hir.Variable(f'{v.var.name}@{v.bb_idx}') for v in v]
                )
            ))

    from pprint import pprint
    pprint(variables_per_bb)
