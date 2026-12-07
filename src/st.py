from dataclasses import dataclass


class Statement:
    ...


class Expression(Statement):
    ...


@dataclass(unsafe_hash=True)
class BinaryOp(Expression):
    left: Expression
    right: Expression
    op: str


@dataclass(unsafe_hash=True)
class Literal(Expression):
    value: int


@dataclass(unsafe_hash=True)
class VariableReference(Expression):
    name: str


@dataclass(unsafe_hash=True)
class FunctionCall(Expression):
    name: str
    arguments: tuple[Expression, ...]


@dataclass
class VariableDeclaration(Statement):
    type: str
    name: str
    expression: Expression


@dataclass
class Assignment(Statement):
    name: str
    expression: Expression


@dataclass
class Conditional(Statement):
    expression: Expression
    true_body: list[Statement]
    false_body: list[Statement]


@dataclass
class Scope(Statement):
    body: list[Statement]


@dataclass
class WhileLoop(Statement):
    expression: Expression
    body: list[Statement]
    false_body: list[Statement]


@dataclass
class DoWhileLoop(Statement):
    body: list[Statement]
    expression: Expression


@dataclass
class LoopBreak(Statement):
    ...


@dataclass
class LoopContinue(Statement):
    ...


@dataclass
class Return(Statement):
    expression: Expression | None


@dataclass
class ParameterNameAndType():
    name: str
    type: str


@dataclass
class Function():
    name: str
    return_type: str
    parameters: list[ParameterNameAndType]
    body: list[Statement]


@dataclass
class AST():
    functions: list[Function]
