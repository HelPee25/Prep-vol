import re,json,io,html,time,datetime,urllib.request,pypdf
LISTE='https://www.sia.aviation-civile.gouv.fr/documents/supaip/aip/id/6'
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=90).read()
C=r"""(\d\d)\s*°\s*(\d\d)\s*['’′]\s*(\d\d(?:[.,]\d+)?)\s*(?:''|’’|″|")\s*([NS])\s*[,\-–]?\s*(\d{3})\s*°\s*(\d\d)\s*['’′]\s*(\d\d(?:[.,]\d+)?)\s*(?:''|’’|″|")\s*([EW])"""
def pt(g):
    v=lambda d,m,s,h:round((int(d)+int(m)/60+float(s.replace(',','.'))/3600)*(-1 if h in 'SW' else 1),6)
    return [v(*g[:4]),v(*g[4:])]
def croise(p):
    o=lambda a,b,c:(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    s=list(zip(p,p[1:]))
    return any(o(a,b,c)*o(a,b,d)<0 and o(c,d,a)*o(c,d,b)<0 for i,(a,b) in enumerate(s) for c,d in s[i+2:])
def zones(t):
    morceaux=re.split(r'(?i)limites\s+lat[ée]rales',t); out=[]
    for avant,apres in zip(morceaux,morceaux[1:]):
        v=re.split(r'(?i)limites\s+verticales',apres)
        bloc=v[0].strip(' :\n')
        noms=[l.strip() for l in avant.strip().split('\n') if l.strip()]
        nom=noms[-1] if noms else ''
        # le bloc ne doit contenir QUE des coordonnees, et se refermer
        if len(v)<2 or not re.match(r'(ZRT|ZDT|ZIT|CTR|TMA)\b',nom) or not re.fullmatch(r'(?:\s*'+C+r'\s*[,;\-–]?)+',bloc): continue
        p=[pt(m.groups()) for m in re.finditer(C,bloc)]
        if len(p)<4 or p[0]!=p[-1] or croise(p): continue
        lim=v[1].strip(' :\n').split('\n')[0].strip()
        out.append({'nom':nom,'lim':lim,'pts':p})
    return out,len(morceaux)-1
def main():
    page=get(LISTE).decode('utf-8','replace'); liens={}
    for u,txt in re.findall(r'<a[^>]+href="([^"]*documents/download/f/d/\d+/?)"[^>]*>(.*?)</a>',page,re.S):
        n=re.search(r'\b(\d{3}/20\d\d)\b',html.unescape(re.sub('<[^>]+>','',txt)))
        if n: liens[n[1]]=u
    if len(liens)<50: raise SystemExit('Liste SIA illisible : ancienne table conservee')
    try: cache=json.load(open('zones.json'))
    except Exception: cache={}
    res={}
    for k,u in liens.items():
        if cache.get(k,{}).get('url')==u: res[k]=cache[k]; continue
        try:
            t='\n'.join(p.extract_text() or '' for p in pypdf.PdfReader(io.BytesIO(get(u))).pages)
            z,total=zones(t); res[k]={'url':u,'zones':z,'total':total}; time.sleep(1)
        except Exception as e: print(k,e)
    json.dump(res,open('zones.json','w'))
    json.dump({'maj':datetime.date.today().isoformat(),'liens':liens},open('supaip.json','w'))
    print(len(liens),'SUP AIP,',sum(len(x['zones']) for x in res.values()),'zones')
if __name__=='__main__': main()
