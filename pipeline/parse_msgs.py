import re, json, sys
from datetime import datetime
src = sys.argv[1]
HDR = re.compile(r'^‎?\[(\d\d)/(\d\d)/(\d{4}), (\d\d):(\d\d):(\d\d)\] ([^:]+?): ?(.*)$')
msgs=[]; cur=None
for line in open(src, encoding='utf-8'):
    line=line.rstrip('\n')
    m=HDR.match(line)
    if m:
        d,mo,y,h,mi,s,sender,txt=m.groups()
        cur={'t':f'{y}-{mo}-{d}T{h}:{mi}:{s}','sender':sender.strip('~   '),'text':txt}
        msgs.append(cur)
    elif cur: cur['text']+='\n'+line
json.dump(msgs, open(sys.argv[2],'w'), ensure_ascii=False)
print(len(msgs))
