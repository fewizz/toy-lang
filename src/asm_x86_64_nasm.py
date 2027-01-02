from dataclasses import dataclass, field
from typing import override
from contextlib import contextmanager

from asm_x86_64 import x86_64_ASMBuilder, x86_64_ASMFunctionBuilder, Register, Constant, MemRef


@dataclass
class x86_64_ASMFunctionBuilderNASM(x86_64_ASMFunctionBuilder):

    _lines: list[str] = field(default_factory=list)

    @override
    def label(self, name: str):
        self._lines.append(f'{name}:')

    @override
    def comment(self, text: str):
        self._lines.append(f'  ; {text}')

    @override
    def cmp(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef):
        self._lines.append(f'  cmp {a.to_asm()}, {b.to_asm()}')

    @override
    def set_ne(self, v: str):
        self._lines.append(f'  setne {v}')

    @override
    def set_e(self, v: str):
        self._lines.append(f'  sete {v}')

    @override
    def set_l(self, v: str):
        self._lines.append(f'  setl {v}')

    @override
    def set_g(self, v: str):
        self._lines.append(f'  setg {v}')

    @override
    def jge(self, v: str):
        self._lines.append(f'  jge {v}')

    @override
    def jmp(self, v: str):
        self._lines.append(f'  jmp {v}')

    @override
    def add(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef):
        self._lines.append(f'  add {a.to_asm()}, {b.to_asm()}')

    @override
    def addss(self, a: Register, b: Register | MemRef) -> None:
        self._lines.append(f'  addss {a.to_asm()}, {b.to_asm()}')

    @override
    def addsd(self, a: Register, b: Register | MemRef) -> None:
        self._lines.append(f'  addsd {a.to_asm()}, {b.to_asm()}')

    @override
    def mul(self, multiplier: Register | Constant | MemRef) -> None:
        self._lines.append(f'  mul {multiplier.to_asm()}')

    @override
    def imul(self, multiplier: Register | Constant | MemRef) -> None:
        self._lines.append(f'  imul {multiplier.to_asm()}')

    @override
    def div(self, multiplier: Register | Constant | MemRef) -> None:
        self._lines.append(f'  div {multiplier.to_asm()}')

    @override
    def idiv(self, multiplier: Register | Constant | MemRef) -> None:
        self._lines.append(f'  idiv {multiplier.to_asm()}')

    @override
    def sub(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef):
        self._lines.append(f'  sub {a.to_asm()}, {b.to_asm()}')

    @override
    def shl(self, v: Register | Constant | MemRef, shift: int):
        self._lines.append(f'  shl {v.to_asm()}, {shift}')

    @override
    def mov(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef):
        self._lines.append(f'  mov {a.to_asm()}, {b.to_asm()}')

    @override
    def movd(self, a: Register | MemRef, b: Register | MemRef):
        self._lines.append(f'  movd {a.to_asm()}, {b.to_asm()}')

    @override
    def movq(self, a: Register | MemRef, b: Register | MemRef):
        self._lines.append(f'  movq {a.to_asm()}, {b.to_asm()}')

    @override
    def movsx(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef):
        self._lines.append(f'  movsx {a.to_asm()}, {b.to_asm()}')

    @override
    def ret(self):
        self._lines.append('  ret')

    @override
    def call(self, function_name: str):
        self._lines.append(f'  call {function_name}')

    @override
    def syscall(self):
        self._lines.append('  syscall')

    @override
    def build(self) -> list[str]:
        return self._lines


@dataclass
class x86_64_ASMBuilderNASM(x86_64_ASMBuilder):
    _globals: list[str] = field(default_factory=list)
    _functions: dict[str, list[str]] = field(default_factory=dict)
    _external_functions: list[str] = field(default_factory=list)

    @override
    @contextmanager
    def function(self, name: str):
        insns = list[str]()
        self._functions[name] = insns
        self._current_function = insns
        function_builder = x86_64_ASMFunctionBuilderNASM()
        yield function_builder
        self._functions[name] = function_builder.build()

    @override
    def external_function(self, name: str):
        self._external_functions.append(name)

    @override
    def build(self):
        result = list[str]()
        result.append('section .text')

        for name, insns in self._functions.items():
            self._globals.append(name)
            result.append(f'{name}:')
            for insn in insns:
                result.append(f'  {insn}')
            result.append('')

        for name in self._external_functions:
            result.insert(0, f'extern {name}')

        for name in self._functions:
            result.insert(0, f'global {name}')

        return '\n'.join(result)
