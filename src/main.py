
def main():
    from st_to_hir import ast_to_hir
    from src_to_st import parse_ast
    from hir_print import print_function_hir

    with open('programs/ssa_example.lang') as f:
        chars = list(f.read())

        tree = parse_ast(chars)
        # interpret_function(tree, 'main')

        hir = ast_to_hir(tree)

        for f in hir:
            print(f'{f.name}():')
            print_function_hir(f)
            print('')


if __name__ == '__main__':
    main()
