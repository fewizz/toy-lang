from front import interpret_function, parse_ast


def main():
    with open('programs/set_idx.lang') as f:
        chars = list(f.read())

        tree = parse_ast(chars)
        interpret_function(tree, 'main')


if __name__ == '__main__':
    main()
