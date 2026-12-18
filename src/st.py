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
class NumericLiteral(Expression):
    value: ctypes._SimpleCData


@dataclass(unsafe_hash=True)
class CStringLiteral(Expression):
    value: bytes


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
    variable: Expression
    index: Expression


@dataclass(unsafe_hash=True)
class Cast(Expression):
    expression: Expression
    dst_type: type[ctypes._SimpleCData | ctypes._Pointer | ctypes.Array]


@dataclass
class VariableDeclaration(Statement):
    type: type[ctypes._SimpleCData | ctypes._Pointer | ctypes.Array]
    name: str
    value_expression: Expression


@dataclass
class VariableAssignment(Statement):
    variable_name: str
    value_expression: Expression


@dataclass
class ArrayAssignment(Statement):
    variable_name: str
    index: Expression
    value_expression: Expression


@dataclass
class PointerAssignment(Statement):
    variable_name: str
    value_expression: Expression


@dataclass
class Conditional(Statement):
    expression: Expression
    true_body: list[Statement]
    false_body: list[Statement]


@dataclass
class PointerDereference(Expression):
    variable_name: str


@dataclass
class VariablePointer(Expression):
    variable_name: str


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
    type: type[ctypes._SimpleCData | ctypes._Pointer]


@dataclass
class Function():
    name: str
    return_type: type[ctypes._SimpleCData | ctypes._Pointer] | None
    parameters: list[ParameterNameAndType]
    body: list[Statement]


@dataclass
class AST():
    functions: list[Function]
