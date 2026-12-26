import marshal, types, sys
co = marshal.loads(open(sys.argv[1], 'rb').read())

def walk(c, depth=0):
    pad = '  ' * depth
    print(pad + 'CODE', c.co_name, 'args=', c.co_varnames[:c.co_argcount], 'names=', c.co_names)
    consts = []
    for x in c.co_consts:
        if not isinstance(x, types.CodeType):
            consts.append(repr(x)[:240])
    print(pad + ' CONSTS', ' | '.join(consts))
    for x in c.co_consts:
        if isinstance(x, types.CodeType):
            walk(x, depth + 1)
walk(co)
