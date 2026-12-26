import ctypes, os, sys
DLL = r"C:/Users/Administrator/YlanDM_app/_internal/python312.dll"
py = ctypes.PyDLL(DLL)
args = sys.argv[1:]
py.Py_BytesMain.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_char_p)]
arr = (ctypes.c_char_p * (len(args) + 1))()
for i, a in enumerate(args):
    arr[i] = a.encode('utf-8')
arr[len(args)] = None
rc = py.Py_BytesMain(len(args), arr)
print('rc', rc, flush=True)
