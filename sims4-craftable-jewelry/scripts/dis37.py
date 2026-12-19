import marshal, dis, sys, types
data = open(sys.argv[1], 'rb').read()[16:]
code = marshal.loads(data)
want = sys.argv[2:]
def walk(c, prefix=''):
    for k in c.co_consts:
        if isinstance(k, types.CodeType):
            q = prefix + k.co_name
            if not want or any(w in q for w in want):
                print('=' * 10, q)
                dis.dis(k)
            walk(k, q + '.')
walk(code)
