import sys
sys.path.insert(0, r'G:/_从坏盘救回/_重建_1.3.15/源码补丁')
import ad_popup
wins = ad_popup.default_enumerator()
print('EMBEDDED enumerate count:', len(wins))
for w in wins[:12]:
    print(' ', w[3], '|', w[1][:40])
