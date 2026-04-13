from front import interpret_ast, parse_ast


def main():
    with open('set_idx.lang') as f:
        chars = list(f.read())

        tree = parse_ast(chars)
        interpret_ast(tree, 'main')


if __name__ == '__main__':
    main()
