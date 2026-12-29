import re,json,io,html,time,datetime,signal,urllib.request,pypdf
V=4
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
    morceaux=re.split(r'(?i)limites\s+lat[ée]rales(?!\s+et\b)',t); n=len(morceaux)-1; out=[]
    if not n: return out,0
    avant=(morceaux[0].strip().split('\n') or [''])[-1]
    noms=re.findall(r'\b(?:LF-?R ?\d+[A-Z]*|(?:ZRT|ZDT|ZIT) [^\n]+)',avant)
    lims=[l.strip() for l in re.findall(r'(?i)limites\s+verticales\s*:?[ \t]*\n?[ \t]*([^\n]+)',t) if re.search(r'SFC|FL ?\d|\bft\b|UNL',l)]
    for i,apres in enumerate(morceaux[1:]):
        bloc=re.split(r'(?i)limites\s+verticales',apres)[0].strip(' :\n')
        # le bloc ne doit contenir QUE des coordonnees, et se refermer
        if not re.fullmatch(r'(?:\s*'+C+r'\s*[,;\-–]?)+',bloc): continue
        p=[pt(m.groups()) for m in re.finditer(C,bloc)]
        if len(p)<4 or p[0]!=p[-1] or croise(p): continue
        out.append({'nom':noms[i] if len(noms)==n else 'Zone %d'%(i+1),'lim':lims[i] if len(lims)==n else '','pts':p})
    return out,n
def lire(data):
    t='\n'.join(p.extract_text() or '' for p in pypdf.PdfReader(io.BytesIO(data)).pages)
    return zones('\n'.join(l for l in t.split('\n') if not re.search(r'Date de publication|©|^\s*SUP AIP \d',l)))
class TropLong(BaseException): pass
def stop(*a): raise TropLong()
def main():
    signal.signal(signal.SIGALRM,stop); debut=time.time()
    page=get(LISTE).decode('utf-8','replace'); liens={}
    for u,txt in re.findall(r'<a[^>]+href="([^"]*documents/download/f/d/\d+/?)"[^>]*>(.*?)</a>',page,re.S):
        n=re.search(r'\b(\d{3}/20\d\d)\b',html.unescape(re.sub('<[^>]+>','',txt)))
        if n: liens[n[1]]=u
    if len(liens)<50: raise SystemExit('Liste SIA illisible : ancienne table conservee')
    json.dump({'maj':datetime.date.today().isoformat(),'liens':liens},open('supaip.json','w'))
    try: cache=json.load(open('zones.json'))
    except Exception: cache={}
    res={}
    for i,(k,u) in enumerate(liens.items(),1):
        ancien=cache.get(k,{})
        if ancien.get('url')==u:
            res[k]=ancien
            if ancien.get('v')==V: continue
        if time.time()-debut>900: continue   # au-dela de 15 min : la suite au prochain passage
        try:
            signal.alarm(60)                 # 60 s au plus par document
            z,total=lire(get(u)); signal.alarm(0)
            res[k]={'url':u,'zones':z,'total':total,'v':V}
            print(i,'/',len(liens),k,':',len(z),'zone(s) sur',total,flush=True)
        except (Exception,TropLong) as e:
            signal.alarm(0); print(k,'non lu :',type(e).__name__,e,flush=True)
    json.dump(res,open('zones.json','w'))
    print(len(liens),'SUP AIP,',sum(len(x['zones']) for x in res.values()),'zones')
if __name__=='__main__': main()
