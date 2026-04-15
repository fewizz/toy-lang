from dataclasses import dataclass


class Expression:
    ...


@dataclass
class Variable(Expression):
    name: str


@dataclass
class Literal(Expression):
    value: int


@dataclass
class Operation:
    dst: Variable
    left_operand: Expression
    op: str
    right_operand: Expression


class Jump:
    ...


@dataclass
class ConditionalJump(Jump):
    left_operand: Expression
    op: str
    right_operand: Expression
    true_bb: BaseBlock
    false_bb: BaseBlock


@dataclass
class UnconditionalJump(Jump):
    bb: BaseBlock


@dataclass
class Return(Jump):
    vaule: Expression | None = None


@dataclass
class BaseBlock:
    operations: list[Operation]
    jump: Jump


@dataclass
class Function:
    base_blocks: list[BaseBlock]
