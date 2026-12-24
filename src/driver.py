import argparse
import toy_to_st
import st_to_hir
import hir_format
import hir_to_asm_x86_64
import hir_interpret
import asm_x86_64_nasm
import tempfile
import subprocess
import pathlib
import pprint
import hir as _hir


def main():
    # TODO: сделать более gcc-like: https://gcc.gnu.org/onlinedocs/gcc-16.2.0/gcc/Overall-Options.html

    parser = argparse.ArgumentParser()

    parser.add_argument('--ast', action='store_true', help='Show AST')
    parser.add_argument('--hir', action='store_true', help='Show HIR')
    parser.add_argument('--hir-interpret', action='store_true')
    parser.add_argument('--asm', action='store_true', help='Show assembly')
    parser.add_argument('-c', '--compile', action='store_true', help='Don\'t link')

    parser.add_argument('-o', '--output', required=True)

    parser.add_argument('-l', '--library', action='append', default=[])

    parser.add_argument('file')

    args = parser.parse_args()

    output_file = pathlib.Path(args.output) if args.output else None

    def print_or_write_to_output_file(text: str):
        if output_file:
            with open(output_file, mode='w') as f:
                f.write(text)
        else:
            print(text)

    with open(args.file) as o:
        ast = toy_to_st.toy_to_st(o.read())

    if args.ast:
        ast_str = pprint.pformat(ast)
        print_or_write_to_output_file(ast_str)
        return

    hir = st_to_hir.st_to_hir(ast)

    if args.hir:
        hir_str = '\n'.join(
            hir_format.format_function(f) for f in hir.functions
            if isinstance(f, _hir.DefinedFunction)
        )
        print_or_write_to_output_file(hir_str)
        return

    if args.hir_interpret:
        result = hir_interpret.interpret_hir(hir, 'main', args=[], libraries=args.library)
        print(f'result: {result}')

    asm_str = hir_to_asm_x86_64.hir_to_asm(hir, asm_x86_64_nasm.x86_64_ASMBuilderNASM())

    if args.asm:
        print_or_write_to_output_file(asm_str)
        return

    with tempfile.NamedTemporaryFile(mode='w+') as asm_file:
        asm_file.write(asm_str)
        asm_file.seek(0)

        with (
            open(args.output, mode='wb') if args.compile else
            tempfile.NamedTemporaryFile(mode='wb')
         ) as obj_file:
            subprocess.check_output(['nasm', '-f', 'elf64', '-o', obj_file.name, asm_file.name])

            if not args.compile:
                with open(args.output, 'wb') as exe_file:
                    subprocess.check_output([
                        'ld',
                        '-L', '/usr/lib64/gcc/x86_64-pc-linux-gnu/16/',
                        '-L', '/usr/lib/',
                        '-L', '/lib/',
                        '--dynamic-linker', '/lib64/ld-linux-x86-64.so.2',
                        '-o', exe_file.name,
                        obj_file.name,
                        '/usr/lib/crt1.o',
                        '-lc',
                        '/usr/lib/crti.o',
                        '-lgcc',
                        '-lgcc_eh',
                        '-lpthread',
                        '/usr/lib/crtn.o',
                        *[f'-l{lib}' for lib in args.library]
                    ])


if __name__ == '__main__':
    main()
