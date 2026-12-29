import re,json,io,html,time,datetime,urllib.request,subprocess,sys
try: import pdfplumber
except ImportError:
    subprocess.check_call([sys.executable,'-m','pip','install','-q','pdfplumber']); import pdfplumber
V=2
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
        if len(v)<2 or not re.match(r'(ZRT|ZDT|ZIT|CTR|TMA|LF-?R|ZENA)',nom) or not re.fullmatch(r'(?:\s*'+C+r'\s*[,;\-–]?)+',bloc): continue
        p=[pt(m.groups()) for m in re.finditer(C,bloc)]
        if len(p)<4 or p[0]!=p[-1] or croise(p): continue
        lim=v[1].strip(' :\n').split('\n')[0].strip()
        out.append({'nom':nom,'lim':lim,'pts':p})
    return out,len(morceaux)-1
SEULES=r'(?:\s*'+C+r'\s*[,;\-–]?)+\s*'
def polygone(txt):
    if not re.fullmatch(SEULES,txt): return None
    p=[pt(m.groups()) for m in re.finditer(C,txt)]
    return p if len(p)>=4 and p[0]==p[-1] and not croise(p) else None
def tableaux(tables):
    out=[];total=0
    for t in tables:
        for j in range(max(map(len,t),default=0)):
            col=[(l[j] or '').strip() if j<len(l) else '' for l in t]
            for i,c in enumerate(col):
                if not re.search(C,c): continue
                total+=1
                # la cellule peut commencer par son titre : il est retire, rien d'autre
                p=polygone(re.sub(r'(?i)^\s*limites\s+lat[ée]rales\s*:?','',c))
                if not p: continue
                haut=[x for x in col[:i] if re.search(r'ZRT|ZDT|ZIT|ZENA|LF-?R|CTR|TMA',x)]
                lim=[x for x in col if re.search(r'SFC|FL ?\d|\bft\b',x) and not re.search(C,x)]
                out.append({'nom':haut[-1].split('\n')[0] if haut else 'Zone','lim':' '.join(lim[0].split()) if lim else '','pts':p})
    return out,total
def lire(data):
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        tables=[t for p in pdf.pages for t in p.extract_tables()]
        texte='\n'.join(p.extract_text() or '' for p in pdf.pages)
    texte='\n'.join(l for l in texte.split('\n') if not re.search(r'Date de publication|©|^\s*SUP AIP \d',l))
    z,total=tableaux(tables); z2,total2=zones(texte)
    vus=[o['pts'] for o in z]
    z+=[o for o in z2 if o['pts'] not in vus]
    return z,max(total,total2,len(z))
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
        if cache.get(k,{}).get('url')==u and cache[k].get('v')==V: res[k]=cache[k]; continue
        try:
            z,total=lire(get(u)); res[k]={'url':u,'zones':z,'total':total,'v':V}; print(k,len(z),'/',total); time.sleep(1)
        except Exception as e: print(k,e)
    json.dump(res,open('zones.json','w'))
    json.dump({'maj':datetime.date.today().isoformat(),'liens':liens},open('supaip.json','w'))
    print(len(liens),'SUP AIP,',sum(len(x['zones']) for x in res.values()),'zones')
if __name__=='__main__': main()
