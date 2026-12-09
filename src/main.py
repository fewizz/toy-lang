import hir
import graphviz
from typing import Any
from hir_graph import (
    get_edges_info, get_dominance_info, get_dominance_frontier_info, EdgesInfo, DominanceInfo, DominanceFrontierInfo
)
from st_to_hir import ast_to_hir
from src_to_st import parse_ast
from hir_print import print_function_hir
from hir_interpret import interpret_hir


def bb_name(function: hir.Function, bb: hir.BaseBlock | str):
    if isinstance(bb, str):
        return f'{function.name}__{bb}'
    for idx, other_bb in enumerate(function.base_blocks):
        if other_bb is bb:
            return bb_name(function, f'{idx}')
    raise RuntimeError()


def function_graph(
    function: hir.Function, graph: graphviz.Digraph, edges_info: EdgesInfo,
    edge_attrs: dict[str, Any] | None = None
):
    end_idx = len(function.base_blocks)

    graph.edge(bb_name(function, 'entry'), bb_name(function, function.base_blocks[0]), **(edge_attrs or {}))
    for bb_idx, bb in enumerate(function.base_blocks):
        for child_bb_idx in edges_info.succs_by_pred[bb_idx]:
            if child_bb_idx == end_idx:
                graph.edge(bb_name(function, bb), bb_name(function, 'exit'), **(edge_attrs or {}))
            else:
                graph.edge(bb_name(function, bb), bb_name(function, function.base_blocks[child_bb_idx]), **(edge_attrs or {}))  # noqa
        for function_name in edges_info.funcs_by_pred.get(bb_idx) or []:
            graph.edge(bb_name(function, bb), f'{function_name}__entry', **(edge_attrs or {}))


def function_dominance_graph(function: hir.Function, graph: graphviz.Digraph, dominance_info: DominanceInfo):
    for bb_idx, bb in enumerate(function.base_blocks):
        x = dominance_info.dominators_by_dominated[bb_idx]
        if len(x) > 1:
            dominant_idx = x[1]
            graph.edge(bb_name(function, function.base_blocks[dominant_idx]), bb_name(function, bb))


def function_dominance_frontier_graph(
    function: hir.Function, graph: graphviz.Digraph, dominance_frontier_info: DominanceFrontierInfo
):
    for bb_idx, bb in enumerate(function.base_blocks):
        for frontier_idx in dominance_frontier_info.dominators_by_frontier.get(bb_idx) or []:
            graph.edge(bb_name(function, function.base_blocks[frontier_idx]), bb_name(function, bb))


def functions_graph(functions: list[hir.Function]):
    g = graphviz.Digraph()

    for function_idx, function in enumerate(functions):

        edges_info = get_edges_info(function)

        dominance_info = get_dominance_info(edges_info)
        dominance_frontier_info = get_dominance_frontier_info(edges_info, dominance_info)

        with g.subgraph(name=f'cluster_{function.name}') as sub:  # type: ignore
            sub.attr(style='filled', color='lightgrey')
            sub.attr(label=function.name)

            sub.node(bb_name(function, 'entry'), label='entry')
            for bb_idx, bb in enumerate(function.base_blocks):
                sub.node(bb_name(function, bb), label=f'{bb_idx}')
            sub.node(bb_name(function, 'exit'), label='exit')

            function_graph(
                function, sub, edges_info,
                edge_attrs={'style': 'dashed'}
            )
            # function_dominance_graph(function, sub, dominance_info)
            function_dominance_frontier_graph(function, sub, dominance_frontier_info)

            from hir_ssa import hir_function_ssa
            hir_function_ssa(function)

    # g.render(view=True)


def main():
    with open('programs/example.lang') as f:
        tree = parse_ast(f.read())
        # interpret_function(tree, 'main')

        hir = ast_to_hir(tree)

        # for f in hir:
        #     print(f'\t{f.name}():')
        #     print_function_hir(f)
        #     print('')

        # functions_graph(hir)

        # for f in hir:
        #     print(f'\t{f.name}():')
        #     print_function_hir(f)
        #     print('')

        interpret_hir(hir, entrypoint='main', args=[])


if __name__ == '__main__':
    main()
