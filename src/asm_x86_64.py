from abc import ABC, abstractmethod
from enum import Enum
from dataclasses import dataclass
from typing import override


class OperandSize(Enum):
    _64 = 64
    _32 = 32


class Operand(ABC):

    @abstractmethod
    def to_asm(self) -> str:
        ...

    @abstractmethod
    def size_bits(self) -> int:
        ...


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
        size_str = 'DWORD'
        if self.size == OperandSize(64):
            size_str = 'QWORD'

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

RBX = Register(OperandSize(64), 'rbx')
EBX = Register(OperandSize(32), 'ebx')

RCX = Register(OperandSize(64), 'rcx')
ECX = Register(OperandSize(32), 'ecx')

RSP = Register(OperandSize(64), 'rsp')


@dataclass
class x86_64_ASMBuilder(ABC):

    @abstractmethod
    def function(self, name: str):
        raise NotImplementedError()

    @abstractmethod
    def label(self, name: str):
        raise NotImplementedError()

    @abstractmethod
    def comment(self, text: str):
        raise NotImplementedError()

    @abstractmethod
    def cmp(self, a: str | Register | Constant | MemRef, b: str | Register | Constant | MemRef):
        raise NotImplementedError()

    @abstractmethod
    def set_l(self, v: str):
        raise NotImplementedError()

    @abstractmethod
    def jge(self, v: str):
        raise NotImplementedError()

    @abstractmethod
    def jmp(self, v: str):
        raise NotImplementedError()

    @abstractmethod
    def add(self, a: str | Register | Constant | MemRef, b: str | Register | Constant | MemRef):
        raise NotImplementedError()

    @abstractmethod
    def sub(self, a: str | Register | Constant | MemRef, b: str | Register | Constant | MemRef):
        raise NotImplementedError()

    @abstractmethod
    def shl(self, v: Register | Constant | MemRef, shift: int):
        raise NotImplementedError()

    @abstractmethod
    def mov(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef):
        raise NotImplementedError()

    @abstractmethod
    def ret(self):
        raise NotImplementedError()

    @abstractmethod
    def syscall(self):
        raise NotImplementedError()

    @abstractmethod
    def build(self) -> str:
        raise NotImplementedError()
