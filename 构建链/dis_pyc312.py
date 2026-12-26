import marshal, dis, sys
p = sys.argv[1]
out = sys.argv[2]
raw = open(p, 'rb').read()
co = marshal.loads(raw)
with open(out, 'w', encoding='utf-8') as f:
    dis.dis(co, file=f)
print('OK', p, '->', out)
