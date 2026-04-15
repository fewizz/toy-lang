from dataclasses import dataclass, field


class Expression:
    ...


@dataclass
class Variable(Expression):
    name: str

    def __str__(self) -> str:
        return self.name


@dataclass
class Literal(Expression):
    value: int

    def __str__(self) -> str:
        return str(self.value)


class Operation:
    ...


@dataclass
class FunctionCall(Operation):
    dst: Variable
    name: str
    arguments: list[Expression]


@dataclass
class BinaryOperation(Operation):
    dst: Variable
    left_operand: Expression
    op: str
    right_operand: Expression


@dataclass
class Assignment(Operation):
    dst: Variable
    value: Expression


class Jump:
    ...


@dataclass
class BaseBlock:
    operations: list[Operation]
    jump: Jump


@dataclass
class ConditionalJump(Jump):
    value: Expression
    true_bb: BaseBlock
    false_bb: BaseBlock


@dataclass
class UnconditionalJump(Jump):
    bb: BaseBlock


@dataclass
class Return(Jump):
    value: Expression | None = field(default=None)


@dataclass
class Function:
    base_blocks: list[BaseBlock]
