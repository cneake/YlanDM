import sys
try:
    import n_nn_data as nn
except ImportError:
    import nn_data as nn
print('module:', getattr(nn,'__name__','?'))
for c in nn.CATS:
    print('CAT name=%r tabs=%r' % (c.get('name'), c.get('tabs')))
