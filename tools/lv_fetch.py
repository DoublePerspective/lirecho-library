import json, time, urllib.request
UA={'User-Agent':'LirechoLibraryBuilder/1.0 (doubleperspective.contact@gmail.com)'}
allb=[]; off=0
while True:
    u=f'https://librivox.org/api/feed/audiobooks?format=json&limit=500&offset={off}'
    for t in range(3):
        try:
            d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=120)); break
        except Exception as e:
            print('retry',off,e); time.sleep(10); d=None
    if not d or 'books' not in d: break
    allb+=d['books']; print(off,len(allb),flush=True); off+=500; time.sleep(2)
json.dump(allb,open('lv_all.json','w')); print('total',len(allb))
