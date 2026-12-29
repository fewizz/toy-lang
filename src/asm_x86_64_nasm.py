from dataclasses import dataclass, field
from typing import override
from asm_x86_64 import x86_64_ASMBuilder, Register, Constant, MemRef


@dataclass
class x86_64_ASMBuilderNASM(x86_64_ASMBuilder):
    _globals: list[str] = field(default_factory=list)
    _functions: dict[str, list[str]] = field(default_factory=dict)
    _external_functions: list[str] = field(default_factory=list)

    _current_function: list[str] | None = field(default=None)

    @override
    def function(self, name: str):
        insns = list[str]()
        self._functions[name] = insns
        self._current_function = insns

    @override
    def external_function(self, name: str):
        self._external_functions.append(name)

    @override
    def label(self, name: str):
        assert self._current_function is not None
        self._current_function.append(f'{name}:')

    @override
    def comment(self, text: str):
        assert self._current_function is not None
        self._current_function.append(f'  ; {text}')

    @override
    def cmp(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef):
        assert self._current_function is not None
        a_str = a.to_asm()
        b_str = b.to_asm()
        self._current_function.append(f'  cmp {a_str}, {b_str}')

    @override
    def set_ne(self, v: str):
        assert self._current_function is not None
        self._current_function.append(f'  setne {v}')

    @override
    def set_e(self, v: str):
        assert self._current_function is not None
        self._current_function.append(f'  sete {v}')

    @override
    def set_l(self, v: str):
        assert self._current_function is not None
        self._current_function.append(f'  setl {v}')

    @override
    def jge(self, v: str):
        assert self._current_function is not None
        self._current_function.append(f'  jge {v}')

    @override
    def jmp(self, v: str):
        assert self._current_function is not None
        self._current_function.append(f'  jmp {v}')

    @override
    def add(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef):
        assert self._current_function is not None
        a_str = a.to_asm()
        b_str = b.to_asm()
        self._current_function.append(f'  add {a_str}, {b_str}')

    @override
    def addss(self, a: Register, b: Register | MemRef) -> None:
        assert self._current_function is not None
        a_str = a.to_asm()
        b_str = b.to_asm()
        self._current_function.append(f'  addss {a_str}, {b_str}')

    @override
    def addsd(self, a: Register, b: Register | MemRef) -> None:
        assert self._current_function is not None
        a_str = a.to_asm()
        b_str = b.to_asm()
        self._current_function.append(f'  addsd {a_str}, {b_str}')

    @override
    def sub(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef):
        assert self._current_function is not None
        a_str = a.to_asm()
        b_str = b.to_asm()
        self._current_function.append(f'  sub {a_str}, {b_str}')

    @override
    def shl(self, v: Register | Constant | MemRef, shift: int):
        assert self._current_function is not None
        v_str = v.to_asm()
        self._current_function.append(f'  shl {v_str}, {shift}')

    @override
    def mov(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef):
        assert self._current_function is not None
        a_str = a.to_asm()
        b_str = b.to_asm()
        self._current_function.append(f'  mov {a_str}, {b_str}')

    @override
    def movd(self, a: Register | MemRef, b: Register | MemRef):
        assert self._current_function is not None
        a_str = a.to_asm()
        b_str = b.to_asm()
        self._current_function.append(f'  movd {a_str}, {b_str}')

    @override
    def movq(self, a: Register | MemRef, b: Register | MemRef):
        assert self._current_function is not None
        a_str = a.to_asm()
        b_str = b.to_asm()
        self._current_function.append(f'  movq {a_str}, {b_str}')

    @override
    def movsx(self, a: Register | Constant | MemRef, b: Register | Constant | MemRef):
        assert self._current_function is not None
        a_str = a.to_asm()
        b_str = b.to_asm()
        self._current_function.append(f'  movsx {a_str}, {b_str}')

    @override
    def ret(self):
        assert self._current_function is not None
        self._current_function.append('  ret')

    @override
    def call(self, function_name: str):
        assert self._current_function is not None
        self._current_function.append(f'  call {function_name}')

    @override
    def syscall(self):
        assert self._current_function is not None
        self._current_function.append('  syscall')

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
