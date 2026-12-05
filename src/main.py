from front import interpret_function, parse_ast
from ast_to_hir import ast_to_hir, print_function_hir


def main():
    with open('programs/ssa_example.lang') as f:
        chars = list(f.read())

        tree = parse_ast(chars)
        # interpret_function(tree, 'main')

        hir = ast_to_hir(tree)

        for f in hir:
            print('||||||||||||||||||||||||')
            print_function_hir(f)


if __name__ == '__main__':
    main()
