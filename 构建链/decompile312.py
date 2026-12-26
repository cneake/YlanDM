import sys, marshal
sys.path.insert(0, r'G:/_从坏盘救回/_重建_1.3.15/构建链/tools/depyf')
import depyf
co = marshal.loads(open(sys.argv[1], 'rb').read())
out = depyf.decompile(co)
open(sys.argv[2], 'w', encoding='utf-8').write(out)
print('OK', sys.argv[2], len(out))
