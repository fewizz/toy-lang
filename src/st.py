import ctypes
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
    value: ctypes._SimpleCData


@dataclass(unsafe_hash=True)
class VariableReference(Expression):
    name: str


@dataclass(unsafe_hash=True)
class FunctionCall(Expression):
    name: str
    arguments: tuple[Expression, ...]


@dataclass(unsafe_hash=True)
class Array(Expression):
    elements: tuple[Expression, ...]


@dataclass(unsafe_hash=True)
class ArrayAccess(Expression):
    expression: Expression
    index: Expression


@dataclass
class VariableDeclaration(Statement):
    type: type[ctypes._SimpleCData | ctypes.Array]
    name: str
    expression: Expression


@dataclass
class Assignment(Statement):
    name: str
    expression: Expression


@dataclass
class ArrayAssignment(Statement):
    name: str
    index: Expression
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
    type: type[ctypes._SimpleCData | ctypes.Array]


@dataclass
class Function():
    name: str
    return_type: type[ctypes._SimpleCData | ctypes.Array]
    parameters: list[ParameterNameAndType]
    body: list[Statement]


@dataclass
class AST():
    functions: list[Function]
