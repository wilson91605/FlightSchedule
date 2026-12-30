import json, subprocess, time, re, threading, os, sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent
def fetch(url):return json.loads(raw(url))
import csv,io,math,datetime as dt
ports=json.loads((root/'ports.json').read_text())
tz=dt.timezone(dt.timedelta(hours=8))
icao=dict(x.split(':') for x in 'BR:EVA CI:CAL JX:SJX IT:TTW CX:CPA MM:APJ TR:TGW AK:AXM CA:CCA KE:KAL VZ:TVJ GK:JJP ZE:ESR FD:AIQ HX:CRK NX:AMU UO:HKE CZ:CSN MU:CES VJ:VJC 7C:JJA LJ:JNA SL:TLM TG:THA VN:HVN RF:EOK UA:UAL Z2:APG 5J:CEB BX:ABL JL:JAL MF:CXA NU:JTA PR:PAL SQ:SIA TW:TWB HB:HGB AE:MDA DL:DAL EK:UAE EY:ETD HU:CHH MH:MAS ZH:CSZ KL:KLM TK:THY 9C:CQH B7:UIA BI:RBA HO:DKH NZ:ANZ OD:MXD SC:CDG NH:ANA FM:CSH'.split())
sources={'TPE':'https://odp.taoyuan-airport.com/dataset/2025102001?format=csv'}
for k,v in zip(('國內離站','國內到站','國際到站','國際離站'),('c0f7d5b4-ba73-46d2-8485-6595c64c4e17','3057d52f-7a71-49e1-a0d4-87ffa3449a6a','7dc1379a-9485-4491-866d-fc4f9590ffcf','42879f51-f47f-4d26-8b2b-5535c652cbde')):
    sources[k]='https://www.tsa.gov.tw/api/publicDataArea/GetFormaterData?id='+v
def raw(url):
    return subprocess.check_output(['curl.exe' if os.name=='nt' else 'curl','-fsSL','--compressed','--connect-timeout','12','--max-time','20',url],creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).decode('utf-8-sig')
def board(k):
    path=root/(k+'.cache')
    try:
        s=raw(sources[k])
        if k=='TPE':
            if dt.datetime.now(tz).date().isoformat() not in s:raise ValueError('stale TPE source')
            if '航空公司代碼' not in s or len(s.splitlines())<2:raise ValueError()
        elif not isinstance(json.loads(s),list):raise ValueError()
        path.write_text(s,'utf8')
        return k,s,True
    except Exception:
        if path.exists() and time.time()-path.stat().st_mtime<1800:
            return k,path.read_text('utf8'),False
        if k=='TPE':
            return k,fallback_tpe(time.time()),False
        return k,'',False
def fallback_tpe(now):
    """Reconstruct scheduled times only. Never invent actual departure/arrival states."""
    reference=json.loads((root/'tpe_schedule.json').read_text('utf8'))
    today=dt.datetime.fromtimestamp(now,tz).date()
    out=io.StringIO()
    writer=csv.writer(out)
    for offset in (-1,0,1):
        day=today+dt.timedelta(days=offset)
        date=day.isoformat()
        for direction,air,num,other,carrier,city,model,times,days in reference:
            exact=date in times
            if not exact and (date in ('2026-12-29','2026-12-30','2026-12-31') or day.isoweekday() not in days):
                continue
            clock=times.get(date) or list(times.values())[-1]
            writer.writerow(['',direction,air,carrier,num,'',date,clock,'','',other,'',city,'','','',
                             '備援表定' if exact else '週期推估','Reference',model])
    return out.getvalue()


def coords(p):return math.radians(p['latitude']),math.radians(p['longitude'])
def distance(a,b):
    x,y=coords(a);u,v=coords(b)
    return math.acos(max(-1,min(1,math.sin(x)*math.sin(u)+math.cos(x)*math.cos(u)*math.cos(y-v))))*6371
def estimate(a,b,t):
    x,y=coords(a);u,v=coords(b);d=distance(a,b)/6371
    m=math.sin(d*(1-t));n=math.sin(d*t)
    i=m*math.cos(x)*math.cos(y)+n*math.cos(u)*math.cos(v)
    j=m*math.cos(x)*math.sin(y)+n*math.cos(u)*math.sin(v)
    return math.degrees(math.atan2(m*math.sin(x)+n*math.sin(u),math.hypot(i,j))),math.degrees(math.atan2(j,i))
def norm(s):return re.sub('^([A-Z]{3})0+(?=[0-9])',r'\1',s.strip())
def candidates(boards,now):
    result={}
    def add(air,num,company,model,origin,dest,stamp,dep,icao_code='',city=''):
        num=num.strip().lstrip('0')
        call=(icao_code or icao.get(air,air))+num
        if not re.fullmatch('[0-9A-Z]+',call):return
        o,b=ports[origin].copy(),ports[dest].copy()
        if city:(b if dep else o)['municipality']=city
        dist=distance(o,b)
        duration=(dist/(585 if dist<500 else 840 if dep else 795)+.43)*3600
        start=stamp if dep else stamp-duration
        frac=(now-start)/duration
        if not -max(2700,duration*.25)<now-start<duration+max(3600,duration*.15):return
        result[call]=dict(call=call,no=air+num,airline=company,o=o,b=b,t=model if model!='-' else None,start=start,end=start+duration,dist=dist)
    for k,s,ok in boards:
        if not s:continue
        if k=='TPE':
            for a in csv.reader(io.StringIO(s)):
                if len(a)<19 or not a[18].strip() or a[1] not in ('A','D'):continue
                dep=a[1]=='D'
                if dep and a[13]!='出發' and a[17] not in ('Flew','Reference') or a[13] in ('已到','取消') or a[17] in ('To Gate','Cancelled','Landed'):continue
                try:
                    stamp=dt.datetime.fromisoformat((a[8] or a[6])+'T'+(a[9] or a[7])).replace(tzinfo=tz).timestamp()
                    add(a[2],a[4],a[3],a[18],'TPE' if dep else a[10],a[10] if dep else 'TPE',stamp,dep,city=a[12])
                    if dep and a[17] not in ('Flew','Reference'):
                        key=icao.get(a[2],a[2])+a[4].strip().lstrip('0')
                        if key in result:result[key]['observedOnly']=True
                except (ValueError,KeyError):continue
        else:
            for a in json.loads(s):
                dep=a['UpAirportCode']=='TSA'
                if a['Master']!='1' or a['AirFlyStatus'][:2] in ('已到','取消') or dep and '已飛' not in a['AirFlyStatus']:continue
                try:
                    attr='DepartureTime' if dep else 'ArrivalTime'
                    t=a['Real'+attr] or a['Expect'+attr]
                    day=dt.datetime.fromtimestamp(now,tz)
                    stamp=min([dt.datetime.strptime(str(day.year+i)+a['AirFlyDate']+t,'%Y%m%d%H%M').replace(tzinfo=tz).timestamp() for i in (-1,0,1)],key=lambda x:abs(x-now))
                    add(a['AirLineIATA'],a['AirLineNum'],a['AirLineName'],a['AirPlaneType'],a['UpAirportCode'],a['GoalAirportCode'],stamp,dep,a['AirLineCode'])
                except (KeyError,ValueError):continue
    return result
def extras(states,flights,now):
    path=root/'routes.json'
    routes=json.loads(path.read_text('utf8')) if path.exists() else {}
    def lookup(c):
        key=norm(c)
        if key in routes and now-routes[key][0]<86400:return
        try:r=fetch('https://api.adsbdb.com/v0/callsign/'+c)['response']['flightroute']
        except Exception:r=None
        routes[key]=[now,r]
    wanted={a[1].strip() for a in states if a[1] and not a[8] and a[3] and now-a[3]<1100 and re.fullmatch('(CAL|EVA|SJX|UIA|MDA|TTW)[0-9]+',a[1].strip()) and norm(a[1]) not in flights}
    with ThreadPoolExecutor(6) as pool:list(pool.map(lookup,sorted(wanted)[:30]))
    path.write_text(json.dumps({k:v for k,v in routes.items() if now-v[0]<86400}),'utf8')
    for c in wanted:
        key=norm(c)
        r=routes.get(key,[0,None])[1]
        if not r:continue
        a,b=r['origin']['iata_code'],r['destination']['iata_code']
        if not {a,b}.intersection({'TSA','TPE'}) or a not in ports or b not in ports:continue
        flights[key]=dict(call=key,no=r.get('callsign_iata') or c,airline=(r.get('airline') or {}).get('name',c[:3]),o=ports[a],b=ports[b],dist=distance(ports[a],ports[b]),observedOnly=True,inferred=True)
def write_airport(boards,now,observations):
    events=[]
    def add(site,no,airline,dep,other,city,stamp,status,model):
        if abs(stamp-now)>7200:return
        events.append(dict(site=site,no=no,airline=airline,dep=dep,other=other,city=city,stamp=round(stamp),status=status,model=model))
    for k,s,ok in boards:
        if not s:continue
        if k=='TPE':
            for a in csv.reader(io.StringIO(s)):
                if len(a)<19 or not a[18].strip() or a[1] not in ('A','D') or a[13]=='取消' or a[17]=='Cancelled':continue
                try:
                    stamp=dt.datetime.fromisoformat((a[8] or a[6])+'T'+(a[9] or a[7])).replace(tzinfo=tz).timestamp()
                    add(k,a[2]+a[4].strip().lstrip('0'),a[3],a[1]=='D',a[10],a[12],stamp,a[16] or a[13],a[18])
                except ValueError:continue
        else:
            for a in json.loads(s):
                if a.get('Master')!='1' or '取消' in a.get('AirFlyStatus',''):continue
                dep=a['UpAirportCode']=='TSA'
                pref='GoalAirport' if dep else 'UpAirport'
                attr='DepartureTime' if dep else 'ArrivalTime'
                try:
                    t=a.get('Real'+attr) or a['Expect'+attr]
                    day=dt.datetime.fromtimestamp(now,tz)
                    stamp=min([dt.datetime.strptime(str(day.year+i)+a['AirFlyDate']+t,'%Y%m%d%H%M').replace(tzinfo=tz).timestamp() for i in (-1,0,1)],key=lambda x:abs(x-now))
                    add('TSA',a['AirLineIATA']+a['AirLineNum'].lstrip('0'),a['AirLineName'],dep,a[pref+'Code'],a[pref+'Name'],stamp,a['AirFlyStatus'][:2],a['AirPlaneType'])
                except (ValueError,KeyError,TypeError):continue
    points=[]
    for a in observations:
        if a.get('seen_pos',999)>90 or 'lat' not in a or 'lon' not in a:continue
        for site in ('TPE','TSA'):
            if distance(ports[site],dict(latitude=a['lat'],longitude=a['lon']))>8:continue
            call=norm(a.get('flight',''))
            for e in events:
                if e['site']!=site or icao.get(e['no'][:2],e['no'][:2])+e['no'][2:]!=call:continue
                points.append(dict(site=site,no=e['no'],lat=a['lat'],lon=a['lon'],track=a.get('track'),ts=a['ts'],ground=a.get('alt_baro')=='ground'))
                break
    payload=dict(now=round(now),events=sorted(events,key=lambda e:e['stamp']),points=points,warnings=[('桃園備援班表' if 'Reference' in s else '桃園快取') if k=='TPE' else k for k,s,ok in boards if not ok])
    (root/'surface.tmp').write_text('window.surface='+json.dumps(payload),'utf8')
    os.replace(root/'surface.tmp',root/'surface.js')

def update():
    now=time.time()
    with ThreadPoolExecutor(5) as pool:boards=list(pool.map(board,sources))
    if not any(ok for _,_,ok in boards):
        raise ValueError('No current airport feeds; keep last good deployment')
    flights=candidates(boards,now)
    warnings=[('桃園備援班表' if 'Reference' in s else '桃園快取') if k=='TPE' else k for k,s,ok in boards if not ok]
    history=root/'previous.json'
    if history.exists():
        for k,f in json.loads(history.read_text()).items():
            if f['o']['iata_code'] in ('TPE','TSA') and now<f['end']+1800:flights.setdefault(k,f)
    if not flights and len(warnings)==5:raise ValueError('airport feeds unavailable')
    history.write_text(json.dumps(flights))
    hits={};ground=set()
    sky=root/'opensky.cache'
    if not sky.exists() or now-sky.stat().st_mtime>960:
        try:
            s=raw('https://opensky-network.org/api/states/all')
            if json.loads(s)['states']:sky.write_text(s,'utf8')
        except Exception:warnings.append('OpenSky')
    if sky.exists():
        states=json.loads(sky.read_text('utf8'))['states']
        extras(states,flights,now)
        for a in states:
            if not a[1] or not a[3] or now-a[3]>1100 or a[8] or None in a[5:7]:continue
            key=norm(a[1])
            if key in flights:
                hits[key]=dict(lon=a[5],lat=a[6],alt_baro=a[7]/.3048 if a[7]!=None else None,gs=a[9]/.514444 if a[9]!=None else None,track=a[10],ts=a[3],source='OpenSky')
    observations=[]
    codes=set()
    for k,f in flights.items():
        if re.fullmatch('[A-Z]{3}[0-9]+',k):
            codes.add(k)
            if k[:3] in ('EVA','CAL','SJX','JAL','ANA'):codes.add(k[:3]+k[3:].zfill(3))
    try:
        d=fetch('https://api.adsb.lol/v2/callsign/'+','.join(sorted(codes)))
        for a in d['ac']:
            observations.append(dict(a,ts=d['now']/1000-a.get('seen_pos',0)))
            key=norm(a.get('flight',''))
            if key not in flights:continue
            if a.get('alt_baro')=='ground':ground.add(key);continue
            if 'lat' not in a or 'lon' not in a or a.get('seen_pos',999)>120:continue
            hits[key]=dict(**{k:a.get(k) for k in ('lat','lon','track','alt_baro','gs','r')},ts=d['now']/1000-a.get('seen_pos',0),source='adsb.lol')
            if a.get('t'):flights[key]['t']=a['t']
    except Exception as e:warnings.append('ADS-B');print(e,flush=True)
    write_airport(boards,now,observations)
    result=[]
    for k,f in flights.items():
        if k in ground:continue
        hit=hits.get(k)
        if hit:
            p=dict(latitude=hit['lat'],longitude=hit['lon'])
            if distance(f['o'],p)+distance(p,f['b'])>f['dist']*1.25+300:hit=None
        if hit:
            if hit['ts']>now+120 or now-hit['ts']>1100:hit=None
        if hit:
            f.update(hit);f['seen_pos']=now-hit['ts']
        elif not f.get('observedOnly') and f['start']<=now<f['end']:
            frac=(now-f['start'])/(f['end']-f['start'])
            f['lat'],f['lon']=estimate(f['o'],f['b'],frac)
            f['estimated']=True;f['source']='班表推估'
        else:continue
        result.append(f)
    result.sort(key=lambda f:-f['dist'])
    data=json.dumps(dict(now=int(now*1000),flights=result,warnings=warnings))
    (root/'tmp.js').write_text('window.snapshot='+data,'utf8')
    os.replace(root/'tmp.js',root/'snapshot.js')
    print(len(result),'flights',len(hits),'hits',len(codes),'codes',warnings,flush=True)

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        name=self.path.split('?')[0][1:] or 'index.html'
        if name not in ['index.html','app.js','snapshot.js','earth.jpg','schedule.html','airport.html','airport.js','surface.js']:return self.send_error(404)
        if not (root/name).exists():return self.send_error(503)
        body=(root/name).read_bytes()
        self.send_response(200)
        self.send_header('Content-Type',{'js':'application/javascript','html':'text/html; charset=utf-8','jpg':'image/jpeg'}[name.split('.')[-1]])
        self.send_header('Cache-Control','no-store' if name in ('snapshot.js','surface.js') else 'no-cache')
        self.end_headers()
        self.wfile.write(body)
def loop():
    while True:
        started=time.monotonic()
        try:update()
        except Exception as e:print(e,flush=True)
        time.sleep(max(5,300-(time.monotonic()-started)))
if __name__=='__main__':
    if '--once' in sys.argv:update()
    else:
        srv=ThreadingHTTPServer(('127.0.0.1',8776),Handler)
        threading.Thread(target=loop,daemon=True).start()
        srv.serve_forever()



