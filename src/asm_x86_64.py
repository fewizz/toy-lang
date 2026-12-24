from abc import ABC, abstractmethod
from enum import Enum
from dataclasses import dataclass
from typing import override


class OperandSize(Enum):
    _64 = 64
    _32 = 32
    _16 = 16
    _8 = 8


class Operand(ABC):

    @abstractmethod
    def to_asm(self) -> str:
        ...

    @abstractmethod
    def size_bits(self) -> int:
        ...

    def size_bytes(self) -> int:
        return self.size_bits() // 8


@dataclass
class Register(Operand):
    size: OperandSize
    register: str

    @override
    def to_asm(self) -> str:
        return self.register

    @override
    def size_bits(self) -> int:
        return self.size.value


@dataclass
class Constant(Operand):
    value: int
    size: OperandSize

    @override
    def to_asm(self) -> str:
        return str(self.value)

    @override
    def size_bits(self) -> int:
        return self.size.value


@dataclass
class MemRef(Operand):
    operand: Register
    offset: int
    size: OperandSize

    @override
    def to_asm(self) -> str:
        if self.size.value == 64:
            size_str = 'QWORD'
        elif self.size.value == 32:
            size_str = 'DWORD'
        elif self.size.value == 16:
            size_str = 'WORD'
        elif self.size.value == 8:
            size_str = 'BYTE'
        else:
            raise NotImplementedError(self.size)

        offset_str = ''
        if self.offset > 0:
            offset_str = f'+{self.offset}'
        if self.offset < 0:
            offset_str = f'{self.offset}'

        return f'{size_str} [{self.operand.to_asm()}{offset_str}]'

    @override
    def size_bits(self) -> int:
        return self.size.value

    # @override
    # def __str__(self) -> str:
    #     return self.to_asm()


RAX = Register(OperandSize(64), 'rax')
EAX = Register(OperandSize(32), 'eax')
AX = Register(OperandSize(16), 'ax')
AL = Register(OperandSize(8), 'al')

RBX = Register(OperandSize(64), 'rbx')
EBX = Register(OperandSize(32), 'ebx')
BX = Register(OperandSize(16), 'bx')
BL = Register(OperandSize(8), 'bl')

RCX = Register(OperandSize(64), 'rcx')
ECX = Register(OperandSize(32), 'ecx')

RDX = Register(OperandSize(64), 'rdx')
EDX = Register(OperandSize(32), 'edx')

R8 = Register(OperandSize(64), 'r8')
R9 = Register(OperandSize(64), 'r9')

XMM0 = Register(OperandSize(64), 'xmm0')
XMM1 = Register(OperandSize(64), 'xmm1')
XMM2 = Register(OperandSize(64), 'xmm2')
XMM3 = Register(OperandSize(64), 'xmm3')

RDI = Register(OperandSize(64), 'rdi')
RSI = Register(OperandSize(64), 'rsi')

RSP = Register(OperandSize(64), 'rsp')
RBP = Register(OperandSize(64), 'rbp')


def get_a(bits: int):
    if bits == 64:
        return RAX
    if bits == 32:
        return EAX
    if bits == 16:
        return AX
    if bits == 8:
        return AL
    raise NotImplementedError()


def get_b(bits: int):
    if bits == 64:
        return RBX
    if bits == 32:
        return EBX
    if bits == 16:
        return BX
    if bits == 8:
        return BL
    raise NotImplementedError()


@dataclass
class x86_64_ASMBuilder(ABC):

    @abstractmethod
    def function(self, name: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def external_function(self, name: str) -> None:
        raise NotImplementedError()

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
    def jge(self, v: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def jmp(self, v: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def add(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef) -> None:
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
    def movd(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef) -> None:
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
    def build(self) -> str:
        raise NotImplementedError()
