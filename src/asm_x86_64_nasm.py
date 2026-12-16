from abc import ABC, abstractmethod
from enum import Enum
from dataclasses import dataclass, field
from typing import override


class OperandSize(Enum):
    _64 = 64
    _32 = 32

    @staticmethod
    def from_value(v: int):
        if v == 64:
            return OperandSize._64
        if v == 32:
            return OperandSize._32
        raise NotImplementedError(v)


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
class MemRef[Op: Operand](Operand):
    operand: Op
    offset: int
    size: OperandSize

    @override
    def to_asm(self) -> str:
        size_str = 'DWORD'
        if self.size == OperandSize._64:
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


RAX = Register(OperandSize._64, 'rax')
EAX = Register(OperandSize._32, 'eax')

RBX = Register(OperandSize._64, 'rbx')
EBX = Register(OperandSize._32, 'ebx')

RSP = Register(OperandSize._64, 'rsp')


@dataclass
class x86_64_ASMBuilder():
    _globals: list[str] = field(default_factory=list)
    _functions: dict[str, list[str]] = field(default_factory=dict)

    _function: list[str] | None = field(default=None)

    def function(self, name: str):
        insns = list[str]()
        self._functions[name] = insns
        self._function = insns

    def label(self, name: str):
        assert self._function is not None
        self._function.append(f'{name}:')

    def comment(self, text: str):
        assert self._function is not None
        self._function.append(f'  ; {text}')

    def cmp(self, a: str | Register | Constant | MemRef[Register], b: str | Register | Constant | MemRef[Register]):
        assert self._function is not None
        if isinstance(a, Operand):
            a = a.to_asm()
        if isinstance(b, Operand):
            b = b.to_asm()
        self._function.append(f'  cmp {a}, {b}')

    def set_l(self, v: str):
        assert self._function is not None
        self._function.append(f'  setl {v}')

    def jge(self, v: str):
        assert self._function is not None
        self._function.append(f'  jge {v}')

    def jmp(self, v: str):
        assert self._function is not None
        self._function.append(f'  jmp {v}')

    def add(self, a: str | Register | Constant | MemRef[Register], b: str | Register | Constant | MemRef[Register]):
        assert self._function is not None
        if isinstance(a, Operand):
            a = a.to_asm()
        if isinstance(b, Operand):
            b = b.to_asm()
        self._function.append(f'  add {a}, {b}')

    def sub(self, a: str | Register | Constant | MemRef[Register], b: str | Register | Constant | MemRef[Register]):
        assert self._function is not None
        if isinstance(a, Operand):
            a = a.to_asm()
        if isinstance(b, Operand):
            b = b.to_asm()
        self._function.append(f'  sub {a}, {b}')

    def shl(self, v: Register | Constant | MemRef[Register], shift: int):
        assert self._function is not None
        v_str = v.to_asm()
        self._function.append(f'  shl {v_str}, {shift}')

    def mov(self, a: Register | Constant | MemRef[Register], b: Register | Constant | MemRef[Register]):
        assert self._function is not None
        a_str = a.to_asm()
        b_str = b.to_asm()
        self._function.append(f'  mov {a_str}, {b_str}')

    def ret(self):
        assert self._function is not None
        self._function.append('  ret')

    def syscall(self):
        assert self._function is not None
        self._function.append('  syscall')

    def build(self):
        result = list[str]()
        result.append('section .text')

        for name, insns in self._functions.items():
            self._globals.append(name)
            result.append(f'{name}:')
            for insn in insns:
                result.append(f'  {insn}')
            result.append('')

        for name in self._functions:
            result.insert(0, f'global {name}')

        return '\n'.join(result)
