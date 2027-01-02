from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import override
from contextlib import AbstractContextManager


class Operand(ABC):

    @abstractmethod
    def to_asm(self) -> str:
        ...


@dataclass
class Register(Operand):
    name: str
    size: int

    @override
    def to_asm(self) -> str:
        return self.name


@dataclass
class Constant(Operand):
    value: int
    size: int

    @override
    def to_asm(self) -> str:
        return str(self.value)


@dataclass
class MemRef(Operand):
    operand: Register
    offset: int
    size: int

    @override
    def to_asm(self) -> str:
        if self.size == 8:
            size_str = 'QWORD'
        elif self.size == 4:
            size_str = 'DWORD'
        elif self.size == 2:
            size_str = 'WORD'
        elif self.size == 1:
            size_str = 'BYTE'
        else:
            raise NotImplementedError(self.size)

        offset_str = ''
        if self.offset > 0:
            offset_str = f'+{self.offset}'
        if self.offset < 0:
            offset_str = f'{self.offset}'

        return f'{size_str} [{self.operand.to_asm()}{offset_str}]'


RAX = Register('rax', 8)
EAX = Register('eax', 4)
AX = Register('ax', 2)
AL = Register('al', 1)

RBX = Register('rbx', 8)
EBX = Register('ebx', 4)
BX = Register('bx', 2)
BL = Register('bl', 1)

RCX = Register('rcx', 8)
ECX = Register('ecx', 4)
CX = Register('cx', 2)
CL = Register('cl', 1)

RDX = Register('rdx', 8)
EDX = Register('edx', 4)

R8 = Register('r8', 8)
R9 = Register('r9', 8)

XMM0 = Register('xmm0', 8)
XMM1 = Register('xmm1', 8)
XMM2 = Register('xmm2', 8)
XMM3 = Register('xmm3', 8)

RDI = Register('rdi', 8)
EDI = Register('edi', 4)
RSI = Register('rsi', 8)
ESI = Register('esi', 4)

RSP = Register('rsp', 8)
RBP = Register('rbp', 8)


def get_a(size: int):
    if size == 8:
        return RAX
    if size == 4:
        return EAX
    if size == 2:
        return AX
    if size == 1:
        return AL
    raise NotImplementedError(size)


def get_b(size: int):
    if size == 8:
        return RBX
    if size == 4:
        return EBX
    if size == 2:
        return BX
    if size == 1:
        return BL
    raise NotImplementedError(size)


def get_c(size: int):
    if size == 8:
        return RCX
    if size == 4:
        return ECX
    if size == 2:
        return CX
    if size == 1:
        return CL
    raise NotImplementedError(size)


@dataclass
class x86_64_ASMFunctionBuilder(ABC):

    @abstractmethod
    def label(self, name: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def comment(self, text: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def cmp(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef) -> None:
        raise NotImplementedError()

    @abstractmethod
    def set_ne(self, v: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def set_e(self, v: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def set_l(self, v: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def set_g(self, v: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def jge(self, v: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def jmp(self, v: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def add(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef) -> None:
        raise NotImplementedError()

    @abstractmethod
    def addss(self, a: Register, b: Register | MemRef) -> None:
        raise NotImplementedError()

    @abstractmethod
    def addsd(self, a: Register, b: Register | MemRef) -> None:
        raise NotImplementedError()

    @abstractmethod
    def mul(self, multiplier: Register | Constant | MemRef) -> None:
        raise NotImplementedError()

    @abstractmethod
    def imul(self, multiplier: Register | Constant | MemRef) -> None:
        raise NotImplementedError()

    @abstractmethod
    def div(self, multiplier: Register | Constant | MemRef) -> None:
        raise NotImplementedError()

    @abstractmethod
    def idiv(self, multiplier: Register | Constant | MemRef) -> None:
        raise NotImplementedError()

    @abstractmethod
    def sub(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef) -> None:
        raise NotImplementedError()

    @abstractmethod
    def shl(self, v: Register | Constant | MemRef, shift: int) -> None:
        raise NotImplementedError()

    @abstractmethod
    def mov(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef) -> None:
        raise NotImplementedError()

    @abstractmethod
    def movd(self, a: Register | MemRef, b: Register | MemRef) -> None:
        raise NotImplementedError()

    @abstractmethod
    def movq(self, a: Register | MemRef, b: Register | MemRef) -> None:
        raise NotImplementedError()

    @abstractmethod
    def movsx(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef) -> None:
        raise NotImplementedError()

    @abstractmethod
    def ret(self) -> None:
        raise NotImplementedError()

    @abstractmethod
    def call(self, function_name: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def syscall(self) -> None:
        raise NotImplementedError()

    @abstractmethod
    def build(self) -> list[str]:
        raise NotImplementedError()


@dataclass
class x86_64_ASMBuilder(ABC):

    @abstractmethod
    def external_function(self, name: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def function(self, name) -> AbstractContextManager[x86_64_ASMFunctionBuilder]:
        raise NotImplementedError()

    @abstractmethod
    def build(self) -> str:
        raise NotImplementedError()
