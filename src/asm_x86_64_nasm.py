from dataclasses import dataclass, field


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

    def cmp(self, a: str, b: str):
        assert self._function is not None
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

    def add(self, a: str, b: str):
        assert self._function is not None
        self._function.append(f'  add {a}, {b}')

    def sub(self, a: str, b: str):
        assert self._function is not None
        self._function.append(f'  sub {a}, {b}')

    def shl(self, v: str, shift: int):
        assert self._function is not None
        self._function.append(f'  shl {v}, {shift}')

    def mov(self, a: str, b: str):
        assert self._function is not None
        self._function.append(f'  mov {a}, {b}')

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
