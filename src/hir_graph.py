import hir
from dataclasses import dataclass
from typing import Callable


@dataclass
class EdgesInfo:
    function: hir.DefinedFunction

    succs_by_pred: dict[int, list[int]]  # Для прохождения от начала до конца
    preds_by_succ: dict[int, list[int]]  # Для прохождения от конца до начала
    funcs_by_pred: dict[int, list[str]]  # Вызов функций

    def succs(self, bb_idx: int, skip_successors_of: Callable[[int], bool] | None = None):
        handled = set[int]()

        end_idx = len(self.function.base_blocks)

        succs = self.succs_by_pred.get(bb_idx) or []

        while succs:
            next_succs = list[int]()

            for succ in succs:
                handled.add(succ)

                if succ == end_idx:
                    continue
                yield succ

                if skip_successors_of and skip_successors_of(succ):
                    continue

                for next_succ in (self.succs_by_pred.get(succ) or []):
                    if next_succ not in handled and next_succ != end_idx:
                        next_succs.append(next_succ)

            succs = next_succs

    def preds(self, bb_idx: int, skip_predecessors_of: Callable[[int], bool] | None = None):
        handled = set[int]()

        preds = self.preds_by_succ.get(bb_idx) or []

        while preds:
            next_preds = list[int]()

            for pred in preds:
                handled.add(pred)

                if pred == -1:
                    continue
                yield pred

                if skip_predecessors_of and skip_predecessors_of(pred):
                    continue

                for next_pred in (self.preds_by_succ.get(pred) or []):
                    if next_pred not in handled and next_pred != -1:
                        next_preds.append(next_pred)

            preds = next_preds


@dataclass
class DominanceInfo:
    function: hir.Function
    dominators_by_dominated: dict[int, list[int]]
    dominateds_by_dominator: dict[int, list[int]]

    def dominateds(self, bb_idx: int):

        succs = [v for v in self.dominateds_by_dominator[bb_idx] if v != bb_idx]

        while succs:
            yield from succs
            succs = [
                s1
                for s0 in succs
                for s1 in [v for v in self.dominateds_by_dominator[s0] if v != s0]
            ]


@dataclass
class DominanceFrontierInfo:
    function: hir.Function
    dominators_by_frontier: dict[int, list[int]]


def get_edges_info(function: hir.DefinedFunction) -> EdgesInfo:
    info = EdgesInfo(function, {}, {}, {})

    info.succs_by_pred.setdefault(-1, []).append(0)
    info.preds_by_succ.setdefault(0, []).append(-1)

    end_idx = len(function.base_blocks)

    def bb_idx(bb: hir.BaseBlock):
        for idx, other_bb in enumerate(function.base_blocks):
            if other_bb is bb:
                return idx
        raise RuntimeError()

    for bb in function.base_blocks:
        for insn in bb.instructions:
            if isinstance(insn, hir.Function):
                info.funcs_by_pred.setdefault(bb_idx(bb), []).append(insn.name)
            elif isinstance(insn, hir.Assignment) and isinstance(insn.value, hir.FunctionCall):
                info.funcs_by_pred.setdefault(bb_idx(bb), []).append(insn.value.name)

        if isinstance(bb.jump, hir.ConditionalJump):
            info.succs_by_pred.setdefault(bb_idx(bb), []).append(bb_idx(bb.jump.true_bb))
            info.preds_by_succ.setdefault(bb_idx(bb.jump.true_bb), []).append(bb_idx(bb))

            info.succs_by_pred.setdefault(bb_idx(bb), []).append(bb_idx(bb.jump.false_bb))
            info.preds_by_succ.setdefault(bb_idx(bb.jump.false_bb), []).append(bb_idx(bb))

        elif isinstance(bb.jump, hir.UnconditionalJump):
            info.succs_by_pred.setdefault(bb_idx(bb), []).append(bb_idx(bb.jump.bb))
            info.preds_by_succ.setdefault(bb_idx(bb.jump.bb), []).append(bb_idx(bb))

        elif isinstance(bb.jump, hir.Return):
            info.succs_by_pred.setdefault(bb_idx(bb), []).append(end_idx)
            info.preds_by_succ.setdefault(end_idx, []).append(bb_idx(bb))

        else:
            raise RuntimeError()

    # info.start_to_end.setdefault(end_idx-1, []).append(end_idx)
    # info.end_to_start.setdefault(end_idx, []).append(end_idx-1)

    return info


def _can_see_a_from_b(edges_info: EdgesInfo, a: int, b: int):
    if a == b:
        return True

    parents = edges_info.preds_by_succ.get(b) or []

    handled_indices = set[int]()

    while parents:
        next_parents = set[int]()

        for idx in parents:
            handled_indices.add(idx)

            if idx == -1:
                return False
            elif idx == a:
                ...
            else:
                next_parents.update(edges_info.preds_by_succ.get(idx) or [])

        next_parents = {i for i in next_parents if i not in handled_indices}
        parents = next_parents

    return True


def get_dominance_info(edges_info: EdgesInfo) -> DominanceInfo:
    dominators_by_dominated = dict[int, list[int]]()
    dominateds_by_dominator = dict[int, list[int]]()

    for b_idx, b_bb in enumerate(edges_info.function.base_blocks):
        parents = [b_idx]

        handled_indices = set[int]()

        while parents:
            next_parents = set[int]()

            for a_idx in parents:
                handled_indices.add(a_idx)
                if _can_see_a_from_b(edges_info, a_idx, b_idx):
                    lst = dominators_by_dominated.setdefault(b_idx, [])
                    if a_idx not in lst:
                        lst.append(a_idx)

                    lst = dominateds_by_dominator.setdefault(a_idx, [])
                    if b_idx not in lst:
                        lst.append(b_idx)
                next_parents.update(edges_info.preds_by_succ.get(a_idx) or [])

            next_parents = {i for i in next_parents if i not in handled_indices and i != -1}
            parents = next_parents

    return DominanceInfo(
        function=edges_info.function,
        dominators_by_dominated=dominators_by_dominated,
        dominateds_by_dominator=dominateds_by_dominator
    )


def get_dominance_immediate_info(dominance_info: DominanceInfo):
    return {k: v[1] for k, v in dominance_info.dominators_by_dominated.items() if len(v) > 1}


def get_dominance_strong_info(dominance_info: DominanceInfo):
    return {k: [v0 for v0 in v if v0 != k] for k, v in dominance_info.dominators_by_dominated.items() if len(v) > 1}


def get_dominance_frontier_info(info: EdgesInfo, dominance_info: DominanceInfo) -> DominanceFrontierInfo:
    strong_dominance_info = get_dominance_strong_info(dominance_info)

    result = dict[int, list[int]]()

    for b_idx in range(len(info.function.base_blocks)):
        b_parents = info.preds_by_succ.get(b_idx) or []

        handled_indices = set[int]()

        parents = [b_idx]

        while parents:
            next_parents = set[int]()

            for a_idx in parents:
                handled_indices.add(a_idx)

                has_dominated_b_parents = any(
                    a_idx in (dominance_info.dominators_by_dominated.get(b_parent_idx) or [])
                    for b_parent_idx in b_parents
                )
                b_is_not_strongly_dominated = a_idx not in (strong_dominance_info.get(b_idx) or [])

                if has_dominated_b_parents and b_is_not_strongly_dominated:
                    lst = result.setdefault(b_idx, [])
                    if a_idx not in lst:
                        lst.append(a_idx)

                next_parents.update(info.preds_by_succ.get(a_idx) or [])

            next_parents = {i for i in next_parents if i not in handled_indices and i != -1}
            parents = next_parents

    return DominanceFrontierInfo(function=info.function, dominators_by_frontier=result)
