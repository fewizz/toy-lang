from abc import abstractmethod, ABC
from dataclasses import dataclass, field
from typing import Generator, override


class Expression:

    @abstractmethod
    def variable_refs(self) -> Generator['Variable', None, None]:
        ...

    @abstractmethod
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        ...


@dataclass
class Variable(Expression):
    name: str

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
class Literal(Expression):
    value: int

    def __str__(self) -> str:
        return str(self.value)

    @override
    def variable_refs(self) -> Generator['Variable', None, None]:
        yield from []

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        ...


@dataclass
class BinaryOperator(Expression):
    left_operand: Literal | Variable
    op: str
    right_operand: Literal | Variable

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
class FunctionCall(Instruction, Expression):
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
class Assignment(Instruction):
    dst: Variable
    value: Expression

    @override
    def variable_refs(self) -> Generator[Expression, None, None]:
        yield from self.value.variable_refs()

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        if self.value is a:
            self.value = b
        else:
            self.value.replace_variable_ref(a, b)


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

    def defined_variables(self):
        result = list[Variable]()
        for insn in self.instructions:
            if isinstance(insn, Assignment):
                if insn.dst not in result:
                    result.append(insn.dst)
        return result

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
    value: Expression | None = field(default=None)

    @override
    def variable_refs(self) -> Generator[Expression, None, None]:
        if self.value is not None:
            yield from self.value.variable_refs()

    @override
    def replace_variable_ref(self, a: 'Variable', b: 'Variable') -> None:
        if self.value is a:
            self.value = b


@dataclass
class Function:
    name: str
    base_blocks: list[BaseBlock]

    def defined_varialbles(self):
        result = list[Variable]()
        for bb in self.base_blocks:
            for v in bb.defined_variables():
                if v not in result:
                    result.append(v)
        return result
