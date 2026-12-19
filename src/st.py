import ctypes
from dataclasses import dataclass, field


class Statement:
    ...


class Expression(Statement):
    ...


@dataclass
class BinaryOp(Expression):
    left: Expression
    right: Expression
    op: str


@dataclass
class NumericLiteral(Expression):
    value: ctypes._SimpleCData


@dataclass
class CStringLiteral(Expression):
    value: bytes


@dataclass
class VariableReference(Expression):
    name: str


@dataclass
class FunctionCall(Expression):
    name: str
    arguments: tuple[Expression, ...]


@dataclass
class Array(Expression):
    elements: tuple[Expression, ...]


@dataclass
class ArrayAccess(Expression):
    variable: Expression
    index: Expression


@dataclass
class StructMemberAccess(Expression):
    variable: Expression
    member_name: str


@dataclass
class Cast(Expression):
    expression: Expression
    dst_type: type[ctypes._SimpleCData | ctypes._Pointer | ctypes.Array | ctypes.Structure]


@dataclass
class InstanceCreation(Expression):
    args: list[Expression]
    dst_type: type[ctypes.Structure]


@dataclass
class VariableDeclaration(Statement):
    type: type[ctypes._SimpleCData | ctypes._Pointer | ctypes.Array | ctypes.Structure]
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
class StructMemberAssignment(Statement):
    variable_name: str
    memeber_name: str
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
class NameAndType():
    name: str
    type: type[ctypes._SimpleCData | ctypes._Pointer | ctypes.Structure]


@dataclass
class Function():
    name: str
    return_type: type[ctypes._SimpleCData | ctypes._Pointer | ctypes.Structure] | None
    parameters: list[NameAndType]


@dataclass
class DefinedFunction(Function):
    body: list[Statement]


@dataclass
class ExternalFunction(Function):
    ...


@dataclass
class Struct():
    name: str
    ctypes_type: type[ctypes.Structure]
    data_members: list[NameAndType]


@dataclass
class AST():
    functions: list[DefinedFunction | ExternalFunction]
    structs: list[Struct] = field(default_factory=list)
