import math,re,json,io,html,time,datetime,signal,subprocess,sys,urllib.request,pypdf
V=11
LISTE='https://www.sia.aviation-civile.gouv.fr/documents/supaip/aip/id/6'
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=90).read()
C=r"""(\d\d)\s*°\s*(\d\d)\s*['’′]\s*(\d\d(?:[.,]\d+)?)\s*(?:''|’’|″|")\s*([NS])\s*[,\-–]?\s*(\d{2,3})\s*°\s*(\d\d)\s*['’′]\s*(\d\d(?:[.,]\d+)?)\s*(?:''|’’|″|")\s*([EW])"""
def pt(g):
    v=lambda d,m,s,h:round((int(d)+int(m)/60+float(s.replace(',','.'))/3600)*(-1 if h in 'SW' else 1),6)
    return [v(*g[:4]),v(*g[4:])]
def croise(p):
    o=lambda a,b,c:(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    s=list(zip(p,p[1:]))
    return any(o(a,b,c)*o(a,b,d)<0 and o(c,d,a)*o(c,d,b)<0 for i,(a,b) in enumerate(s) for c,d in s[i+2:])
NB=r'(\d+(?:[.,]\d+)?)\s*(NM|km)'
ARC=r'(?i:arc\s+(anti[- ]?horaire|horaire)\s+de\s+'+NB+r'\s+de\s+rayon\s+centr[ée]\s+sur)\s*'+C
CERCLE=r'(?i:cercle\s+de\s+(?:'+NB+r'\s+de\s+rayon|rayon\s+'+NB+r')\s*,?\s*centr[ée]\s+sur)\s*'+C
def contour(bloc):
    nm=lambda v,u:float(v.replace(',','.'))/(1.852 if u.lower()=='km' else 1)
    def xy(p,o): return ((p[1]-o[1])*60*math.cos(math.radians(o[0])),(p[0]-o[0])*60)
    def point(o,r,a): return [round(o[0]+r*math.cos(a)/60,6),round(o[1]+r*math.sin(a)/60/math.cos(math.radians(o[0])),6)]
    m=re.fullmatch(r'\s*'+CERCLE+r'\s*\.?\s*',bloc)
    if m:
        g=m.groups(); r=nm(g[0] or g[2],g[1] or g[3]); o=pt(g[4:])
        p=[point(o,r,i*math.pi/36) for i in range(72)]; return p+p[:1]
    p=[];arc=None;pos=0
    for m in re.finditer(r'\s*(?:'+ARC+r'|'+C+r')\s*[,;\-–]?\s*',bloc):
        if m.start()!=pos: return None          # texte non compris : rien n'est trace
        pos=m.end();g=m.groups()
        if g[0]:
            if arc or not p: return None
            arc=(g[0].lower().startswith('anti'),nm(g[1],g[2]),pt(g[3:11]));continue
        q=pt(g[11:])
        if arc:
            anti,r,o=arc;arc=None
            (x1,y1),(x2,y2)=xy(p[-1],o),xy(q,o)
            # les deux extremites doivent etre a la distance annoncee du centre
            if any(abs(math.hypot(x,y)-r)>0.05+0.02*r for x,y in ((x1,y1),(x2,y2))): return None
            a1=math.atan2(x1,y1);d=(math.atan2(x2,y2)-a1)%(2*math.pi)
            if anti: d-=2*math.pi
            k=max(2,int(abs(d)*18/math.pi))
            p+=[point(o,r,a1+d*i/k) for i in range(1,k)]
        p.append(q)
    if pos!=len(bloc) or arc or len(p)<4 or p[0]!=p[-1] or croise(p): return None
    return p
def zones(t,rejets=None):
    t=t.replace('º','°')
    t=re.sub(r'(?<=[EW])[ \t]+\d{1,2}(?:°\d?)?[ \t]*(?=\n|$)','',t)
    t=re.sub(r'(?m)^[ \t]*(?:L|LI|Lim)[ \t]*$\n?','',t)
    t=re.sub(r'(?m)^IMITES VERTICALES','LIMITES VERTICALES',t)
    t=re.sub(r'(?i)identiques?\s+aux\s+limites\s+lat[ée]rales\s+(?:de\s+)?','identiques à ',t)
    morceaux=re.split(r'(?i)limites\s+lat[ée]rales(?!\s+et\b)',t); n=len(morceaux)-1; out=[]
    if not n: return out,0
    avant=(morceaux[0].strip().split('\n') or [''])[-1]
    noms=re.findall(r'\b(?:LF-?R ?\d+[A-Z]*|(?:ZRT|ZDT|ZIT) (?:(?!ZRT|ZDT|ZIT)[^\n])+)',avant)
    lims=[l.strip() for l in re.findall(r'(?i)limites\s+verticales\s*:?[ \t]*\n?[ \t]*([^\n]+)',t) if re.search(r'SFC|FL ?\d|\bft\b|UNL',l)]
    for i,apres in enumerate(morceaux[1:]):
        bloc=re.split(r'(?i)limites\s+verticales',apres)[0].strip(' :\n')
        excl=re.search(r'(?is)\b[àa]\s+l[’\']exclusion\b.*$',bloc)
        if excl: bloc=bloc[:excl.start()].strip()
        if len(bloc)<160 and re.match(r'(?i)\s*identi',bloc) and not re.search(C,bloc) and re.search(r'\b(CTR|RMZ|TMZ|LF-?[RPD])\b',bloc):
            out.append({'nom':noms[i].strip() if len(noms)==n else 'Zone %d'%(i+1),'lim':lims[i] if len(lims)==n else '','ref':' '.join(bloc.split())}); continue
        # coordonnees explicites suivies d'un rappel "identiques a ..." : les coordonnees font foi
        rappel=re.search(r'(?is)\bidentiques?\b.*$',bloc)
        if rappel and re.search(C,bloc[:rappel.start()]) and not re.search(C,rappel[0]): bloc=bloc[:rappel.start()].strip()
        p=contour(bloc)
        if not p:
            if rejets is not None and bloc[:3000] not in rejets: rejets.append(bloc[:3000])
            continue
        out.append({'nom':noms[i].strip() if len(noms)==n else 'Zone %d'%(i+1),'lim':(lims[i] if len(lims)==n else '')+(' · non dessiné, voir PDF : '+re.split(r'\.|\s*\b[Ii]den',' '.join(excl[0].split()))[0][:140] if excl else ''),'pts':p})
    return out,n
def colonnes(data,pages):
    try: import pdfplumber
    except ImportError:
        subprocess.check_call([sys.executable,'-m','pip','install','-q','pdfplumber']); import pdfplumber
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for i in pages:
            p=pdf.pages[i]; lignes={}; mots=p.extract_words()
            # decoupage juste avant chaque colonne de latitudes (le plus sur)
            groupes=[]
            for x0 in sorted(w['x0'] for w in mots if re.match(r'\d\d[°º]',w['text'])):
                if groupes and x0-groupes[-1][-1]<8: groupes[-1].append(x0)
                else: groupes.append([x0])
            departs=[]
            for g in groupes:
                if len(g)>=3 and (not departs or g[0]-departs[-1]>100): departs.append(g[0])
            if len(departs)>1:
                x=[0]+[d-4 for d in departs[1:]]+[p.width]
                for a,b in zip(x,x[1:]): yield p.crop((a,0,b,p.height)).extract_text() or ''
            for w in mots:
                if re.fullmatch(r'(?i)lat[ée]rales:?',w['text']): lignes.setdefault(round(w['top']/4),[]).append(w)
            for l in lignes.values():
                if len(l)<2: continue
                l.sort(key=lambda w:w['x0'])
                # deux decoupages : au milieu des titres, puis a leur bord gauche
                for bords in ([(a['x0']+b['x1'])/2 for a,b in zip(l,l[1:])],[w['x0']-60 for w in l[1:]]):
                    x=[0]+bords+[p.width]
                    for a,b in zip(x,x[1:]):
                        if b-a>40: yield p.crop((a,0,b,p.height)).extract_text() or ''
def propre(t): return '\n'.join(l for l in t.split('\n') if not re.search(r'Date de publication|©|^\s*SUP AIP \d',l))
def lire(data,rejets=None):
    pages=[p.extract_text() or '' for p in pypdf.PdfReader(io.BytesIO(data)).pages]
    z=[];total=0;vus=[]
    def ajoute(t):
        nonlocal total
        trouve,n=zones(propre(t),rejets); total=max(total,n)
        for o in trouve:
            cle=str(o.get('pts') or o['ref'].upper())
            if cle not in vus: vus.append(cle); z.append(o)
    try:
        for t in colonnes(data,[i for i,t in enumerate(pages) if re.search(r'(?i)lat[ée]rales',t)]): ajoute(t)
    except (Exception,TropLong) as e: print('colonnes non lues :',type(e).__name__,flush=True)
    ajoute('\n'.join(pages))
    # aucune rubrique reconnue : on garde un extrait pour comprendre pourquoi
    if rejets is not None and not total:
        brut='\n'.join(pages); m=re.search(r'(?i)limites|coordonn',brut); rejets.append(brut[m.start() if m else 0:][:600])
    return z,max(total,len(z))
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
            rejets=[]; z,total=lire(get(u),rejets); signal.alarm(0)
            res[k]={'url':u,'zones':z,'total':total,'v':V,'rejets':rejets[:20]}
            print(i,'/',len(liens),k,':',len(z),'zone(s) sur',total,flush=True)
        except (Exception,TropLong) as e:
            signal.alarm(0); print(k,'non lu :',type(e).__name__,e,flush=True)
    json.dump(res,open('zones.json','w'))
    print(len(liens),'SUP AIP,',sum(len(x['zones']) for x in res.values()),'zones')
if __name__=='__main__': main()
