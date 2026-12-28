# pyright: strict, reportPrivateUsage=false

import ctypes
from abc import abstractmethod, ABC
from dataclasses import dataclass, field
from typing import Generator, Any, override


class Expression(ABC):

    @abstractmethod
    def result_type(self) -> 'type[ctypes._SimpleCData[Any] | ctypes._Pointer[Any] | ctypes.Array[Any] | ctypes.Structure]':  # noqa
        ...

    @abstractmethod
    def variable_refs(self) -> Generator['Variable', None, None]:
        ...

    @abstractmethod
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        ...


@dataclass
class Variable(Expression):
    name: str
    tp: 'type[ctypes._SimpleCData[Any] | ctypes._Pointer[Any] | ctypes.Array[Any] | ctypes.Structure]'

    @override
    def result_type(self):
        return self.tp

    def __str__(self) -> str:
        return self.name

    @override
    def variable_refs(self) -> Generator['Variable', None, None]:
        yield self

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        if a is self:
            raise RuntimeError('can\'t replace self')


@dataclass
class Array(Expression):
    tp: type[ctypes.Array[Any]]

    @override
    def result_type(self):
        return self.tp

    @property
    def length(self) -> int:
        len = self.tp._length_
        assert isinstance(len, int)
        return len

    @property
    def element_type(self) -> 'type[ctypes._SimpleCData[Any]]':
        tp = self.tp._type_
        assert issubclass(tp, ctypes._SimpleCData)  # type: ignore
        return tp  # type: ignore

    @override
    def variable_refs(self) -> Generator['Variable', None, None]:
        raise NotImplementedError()

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        raise NotImplementedError()


@dataclass
class ArrayAccess(Expression):
    varialbe: 'Variable'
    index: 'Literal | Variable'

    @override
    def result_type(self) -> 'type[ctypes._SimpleCData[Any] | ctypes._Pointer[Any] | ctypes.Array[Any]]':
        tp = self.varialbe.result_type()
        assert issubclass(tp, ctypes.Array)
        return tp._type_  # type: ignore

    @override
    def variable_refs(self) -> Generator['Variable', None, None]:
        yield self.varialbe
        yield from self.index.variable_refs()

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        self.varialbe.replace_variable_ref(a, b)
        self.index.replace_variable_ref(a, b)


@dataclass
class StructMemberAccess(Expression):
    variable: 'Variable'
    member_name: str

    @override
    def result_type(self) -> 'type[ctypes._SimpleCData[Any] | ctypes._Pointer[Any] | ctypes.Array[Any]]':
        tp = self.variable.result_type()
        assert issubclass(tp, ctypes.Structure)
        return next(type for (name, type) in tp._fields_ if name == self.member_name)  # type: ignore

    @override
    def variable_refs(self) -> Generator['Variable', None, None]:
        raise NotImplementedError()

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        raise NotImplementedError()


@dataclass
class Literal(Expression):
    value: 'ctypes._SimpleCData[Any]'

    def __str__(self) -> str:
        return str(self.value)

    @override
    def result_type(self):
        return type(self.value)

    @override
    def variable_refs(self) -> Generator['Variable', None, None]:
        yield from []

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        ...


@dataclass
class Cast(Expression):
    expression: Variable | Literal
    dst_type: 'type[ctypes._SimpleCData[Any] | ctypes._Pointer[Any] | ctypes.Array[Any] | ctypes.Structure]'

    @override
    def result_type(self):
        return self.dst_type

    @override
    def variable_refs(self) -> Generator[Variable, None, None]:
        yield from self.expression.variable_refs()

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        self.expression.replace_variable_ref(a, b)


@dataclass
class UnaryOperator(Expression):
    op: str
    operand: Literal | Variable

    @override
    def result_type(self):
        tp = self.operand.result_type()
        if self.op == '*':
            assert issubclass(tp, ctypes._Pointer), tp
            return tp._type_  # type: ignore
        if self.op == '&':
            return ctypes.POINTER(tp)
        return tp

    @override
    def variable_refs(self) -> Generator[Variable, None, None]:
        if isinstance(self.operand, Variable):
            yield self.operand

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        if self.operand is a:
            self.operand = b


@dataclass
class BinaryOperator(Expression):
    left_operand: Literal | Variable
    op: str
    right_operand: Literal | Variable

    @override
    def result_type(self):
        return self.left_operand.result_type()

    @override
    def variable_refs(self) -> Generator[Variable, None, None]:
        if isinstance(self.left_operand, Variable):
            yield self.left_operand
        if isinstance(self.right_operand, Variable):
            yield self.right_operand

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        if self.left_operand is a:
            self.left_operand = b
        if self.right_operand is a:
            self.right_operand = b


class Instruction(ABC):

    @abstractmethod
    def variable_refs(self) -> Generator[Variable, None, None]:
        ...

    @abstractmethod
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        ...


@dataclass
class ProcedureCall(Instruction):
    name: str
    arguments: list[Literal | Variable]

    @override
    def variable_refs(self) -> Generator[Variable, None, None]:
        yield from [a for a in self.arguments if isinstance(a, Variable)]

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        for i in range(len(self.arguments)):
            arg = self.arguments[i]
            if arg is a:
                self.arguments[i] = b
            else:
                arg.replace_variable_ref(a, b)


@dataclass
class FunctionCall(ProcedureCall, Expression):
    return_tp: 'type[ctypes._SimpleCData[Any] | ctypes._Pointer[Any] | ctypes.Array[Any] | ctypes.Structure]'

    @override
    def result_type(self):
        return self.return_tp


@dataclass
class StructInstanceCreation(Expression):
    tp: type[ctypes.Structure]
    arguments: list[Literal | Variable]

    @override
    def result_type(self):
        return self.tp

    @override
    def variable_refs(self) -> Generator[Variable, None, None]:
        raise NotImplementedError()

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        raise NotImplementedError()


@dataclass
class Assignment(Instruction):
    dst: Variable
    value: Expression

    @override
    def variable_refs(self) -> Generator[Variable, None, None]:
        yield from self.value.variable_refs()

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        if self.value is a:
            self.value = b
        else:
            self.value.replace_variable_ref(a, b)


@dataclass
class ArrayAssignment(Instruction):
    variable: Variable
    index: Expression
    value: Expression

    @override
    def variable_refs(self) -> Generator[Variable, None, None]:
        yield from self.variable.variable_refs()
        yield from self.index.variable_refs()
        yield from self.value.variable_refs()

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        if self.variable is a:
            self.variable = b
        else:
            self.variable.replace_variable_ref(a, b)
        if self.index is a:
            self.index = b
        else:
            self.index.replace_variable_ref(a, b)
        if self.value is a:
            self.value = b
        else:
            self.value.replace_variable_ref(a, b)


@dataclass
class PointerAssignment(Instruction):
    variable: Variable
    value: Expression

    @override
    def variable_refs(self) -> Generator[Variable, None, None]:
        yield from self.variable.variable_refs()
        yield from self.value.variable_refs()

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        if self.variable is a:
            self.variable = b
        else:
            self.variable.replace_variable_ref(a, b)
        if self.value is a:
            self.value = b
        else:
            self.value.replace_variable_ref(a, b)


@dataclass
class StructMemberAssignment(Instruction):
    variable: Variable
    member_name: str
    value: Literal | Variable

    @override
    def variable_refs(self) -> Generator[Variable, None, None]:
        raise NotImplementedError()

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        raise NotImplementedError()


class Jump(ABC):

    @abstractmethod
    def variable_refs(self) -> Generator[Variable, None, None]:
        ...

    @abstractmethod
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        ...


@dataclass
class BaseBlock:
    instructions: list[Instruction]
    jump: Jump

    def last_variable_defs(self) -> list[Variable]:
        result = dict[str, Variable]()
        for insn in self.instructions:
            if isinstance(insn, Assignment):
                if insn.dst.name not in result:
                    result[insn.dst.name] = insn.dst
        return list(result.values())

    def variable_refs(self):
        result = list[Variable]()
        for insn in self.instructions:
            for v in insn.variable_refs():
                if v not in result:
                    result.append(v)
        for v in self.jump.variable_refs():
            if v not in result:
                result.append(v)
        return result

    def variable_refs_before_assignment(self):
        result = list[Variable]()
        assigned = set[str]()

        for insn in self.instructions:
            for v in insn.variable_refs():
                if v not in result:
                    if v.name not in assigned:
                        result.append(v)

            if isinstance(insn, Assignment):
                assigned.add(insn.dst.name)

        for v in self.jump.variable_refs():
            if v not in result:
                if v.name not in assigned:
                    result.append(v)

        return result

    def replace_variable_refs_before_assignment(self, a: Variable, b: Variable):
        for insn in self.instructions:
            insn.replace_variable_ref(a, b)
            if isinstance(insn, Assignment) and insn.dst is a:
                return
        self.jump.replace_variable_ref(a, b)

    def replace_last_variable_def_and_refs(self, a: Variable, b: Variable):
        insn_idx = None

        for idx, insn in reversed(list(enumerate(self.instructions))):
            if isinstance(insn, Assignment) and insn.dst is a:
                insn_idx = idx
                insn.dst = b
                break

        if insn_idx is None:
            raise RuntimeError()

        for insn in self.instructions[insn_idx:]:
            insn.replace_variable_ref(a, b)

        self.jump.replace_variable_ref(a, b)


@dataclass
class ConditionalJump(Jump):
    value: Literal | Variable
    true_bb: BaseBlock
    false_bb: BaseBlock

    @override
    def variable_refs(self) -> Generator[Variable, None, None]:
        yield from self.value.variable_refs()

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        if self.value is a:
            self.value = b


@dataclass
class UnconditionalJump(Jump):
    bb: BaseBlock

    @override
    def variable_refs(self) -> Generator[Variable, None, None]:
        yield from []

    @override
    def replace_variable_ref(self, a: Variable, b: Variable) -> None:
        ...


@dataclass
class Return(Jump):
    value: Literal | Variable | None = field(default=None)

    @override
    def variable_refs(self) -> Generator[Variable, None, None]:
        if self.value is not None:
            yield from self.value.variable_refs()

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        if self.value is a:
            self.value = b


@dataclass
class ParameterNameAndType():
    name: str
    type: 'type[ctypes._SimpleCData[Any] | ctypes._Pointer[Any] | ctypes.Array[Any] | ctypes.Structure]'


@dataclass
class Function:
    name: str
    parameters: list[ParameterNameAndType]
    return_type: 'type[ctypes._SimpleCData[Any] | ctypes._Pointer[Any] | ctypes.Array[Any] | ctypes.Structure] | None'


@dataclass
class DefinedFunction(Function):
    base_blocks: list[BaseBlock]

    def last_variable_defs(self):
        result = list[Variable]()
        for bb in self.base_blocks:
            for v in bb.last_variable_defs():
                if v not in result:
                    result.append(v)
        return result


@dataclass
class ExternalFunction(Function):
    ...


@dataclass
class Hir:
    functions: list[DefinedFunction | ExternalFunction]
