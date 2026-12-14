#!/usr/bin/env python3
import argparse
import fcntl
import resource
import stat
import time
import csv
import datetime as dt
import getpass
import html
import json
import os
import re
import ssl
import tempfile
import urllib.request
import urllib.parse
import base64
from pathlib import Path
from collections import defaultdict

GIB = 1024**3
DATE = re.compile(r'(?<!\d)(\d{4})[.-](\d{2})[.-](\d{2})(?!\d)')

def analyze(indices, start, end, today, include_today=False):
    days = defaultdict(lambda: dict(documents=0, primary_bytes=0, store_bytes=0, indices=0))
    skipped = 0
    for row in indices:
        matches = list(DATE.finditer(row['index']))
        try:
            day = dt.date(*map(int,matches[-1].groups()))
            values = [int(row[k]) for k in ('docs.count','pri.store.size','store.size')]
            if min(values)<0:
                raise ValueError()
        except (IndexError,ValueError,TypeError,KeyError):
            skipped += 1
            continue
        if day>today or (day==today and not include_today) or (start and day<start) or (end and day>end):
            continue
        d=days[day]
        for key,value in zip(('documents','primary_bytes','store_bytes'),values):
            d[key]+=value
        d['indices']+=1
    result=[]
    for day,d in sorted(days.items()):
        result.append(dict(date=day.isoformat(),**d,estimated_eps=d['documents']/86400))
    return result,skipped

def main():
    p=argparse.ArgumentParser(description='Read-only Elasticsearch index analytics')
    p.add_argument('--url')
    p.add_argument('--pattern')
    p.add_argument('--interactive',action='store_true')
    p.add_argument('--auth',choices=['none','basic','api-key'],default='none')
    p.add_argument('--username')
    p.add_argument('--ca')
    p.add_argument('--start',type=dt.date.fromisoformat)
    p.add_argument('--end',type=dt.date.fromisoformat)
    p.add_argument('--include-today',action='store_true')
    p.add_argument('--retention',type=int,default=90)
    p.add_argument('--replicas',type=int,default=0)
    p.add_argument('--free-percent',type=float,default=25)
    p.add_argument('--eps-headroom',type=float,default=25)
    p.add_argument('--output-dir',type=Path)
    p.add_argument('--version',action='version',version='1.1.0')
    p.add_argument('--timeout',type=int,default=15)
    p.add_argument('--max-response-mib',type=int,default=8)
    p.add_argument('--max-indices',type=int,default=20000)
    a=p.parse_args()
    if not (1<=a.timeout<=60 and 1<=a.max_response_mib<=16 and 1<=a.max_indices<=50000):
        p.error('Invalid request budget')
    os.umask(0o077)
    os.nice(19)
    soft,hard=resource.getrlimit(resource.RLIMIT_AS)
    resource.setrlimit(resource.RLIMIT_AS,(min(x for x in (soft,hard,256*1024*1024) if x != resource.RLIM_INFINITY),hard))
    lockdir=Path('/tmp') / f'indexpulse-lock-{os.getuid()}'
    lockdir.mkdir(mode=0o700,exist_ok=True)
    info=lockdir.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode & 0o077:
        raise OSError('Unsafe lock directory')
    lock=os.fdopen(os.open(lockdir/'scan.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600),'r+')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if a.interactive:
        a.url=a.url or input('Elasticsearch URL [https://localhost:9200]: ').strip() or 'https://localhost:9200'
        a.auth=input('Authentication [none/basic/api-key]: ').strip() or 'none'
        a.ca=a.ca or input('CA certificate path (optional): ').strip() or None
    a.url=a.url or 'https://localhost:9200'
    u=urllib.parse.urlsplit(a.url)
    if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ('','/'):
        p.error('Use a base HTTP(S) URL without credentials or path')
    if a.auth not in ('none','basic','api-key') or a.retention<1 or a.replicas<0 or not 0<=a.free_percent<100 or not 0<=a.eps_headroom<=1000 or (a.start and a.end and a.start>a.end):
        p.error('Invalid options')
    if a.auth!='none' and u.scheme!='https':
        p.error('Authentication requires HTTPS')
    headers={'Accept':'application/json'}
    if a.auth=='basic':
        user=a.username or input('Username: ')
        secret=os.environ.get('INDEXPULSE_PASSWORD') or getpass.getpass('Password: ')
        headers['Authorization']='Basic '+base64.b64encode((user+':'+secret).encode()).decode()
    elif a.auth=='api-key':
        headers['Authorization']='ApiKey '+(os.environ.get('INDEXPULSE_API_KEY') or getpass.getpass('Encoded API key: '))
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):
            return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=a.ca)))
    def get(path):
        req=urllib.request.Request(a.url.rstrip('/')+path,headers=headers,method='GET')
        deadline=time.monotonic()+a.timeout
        limit=a.max_response_mib*1024*1024
        data=bytearray()
        with opener.open(req,timeout=a.timeout) as response:
            while True:
                if time.monotonic()>=deadline:
                    raise TimeoutError('Response deadline exceeded')
                chunk=response.read1(min(65536,limit+1-len(data)))
                if not chunk:
                    break
                data.extend(chunk)
                if len(data)>limit:
                    raise ValueError('Response size limit exceeded; narrow index pattern')
        result=json.loads(data)
        if isinstance(result,list) and len(result)>a.max_indices:
            raise ValueError('Index count limit exceeded; narrow index pattern')
        return result
    try:
        info=get('/')
        health=get('/_cluster/health?level=cluster&timeout=5s&filter_path=status')
        if a.interactive and not a.pattern:
            discovered=get('/_cat/indices?format=json&h=index')
            prefixes=sorted({DATE.split(r['index'])[0] for r in discovered if DATE.search(r['index'])})
            print('Detected dated prefixes:', ', '.join(prefixes[:50]) or '(none)')
            a.pattern=input('Index pattern (required): ').strip()
        if not a.pattern:
            p.error('--pattern is required; use --interactive for discovery')
        pattern=urllib.parse.quote(a.pattern,safe='*,-_.')
        rows=get('/_cat/indices/'+pattern+'?format=json&bytes=b&h=index,docs.count,pri.store.size,store.size')
    except (OSError,ValueError) as e:
        p.exit(1,'Elasticsearch request failed: '+str(e)+'\n')
    today=dt.datetime.now(dt.timezone.utc).date()
    days,skipped=analyze(rows,a.start,a.end,today,a.include_today)
    if not days:
        p.exit(1,'No eligible dated indices with valid statistics.\n')
    n=len(days)
    docs=sum(d['documents'] for d in days)
    primary=sum(d['primary_bytes'] for d in days)
    store=sum(d['store_bytes'] for d in days)
    peak=max(days,key=lambda d:d['estimated_eps'])
    low=min(days,key=lambda d:d['estimated_eps'])
    summary=dict(cluster=info.get('cluster_name'),version=info.get('version',{}).get('number'),health=health.get('status'),pattern=a.pattern,observed_days=n,missing_days=(dt.date.fromisoformat(days[-1]['date'])-dt.date.fromisoformat(days[0]['date'])).days+1-n,skipped_invalid_indices=skipped,total_documents=docs,average_eps=docs/(n*86400),max_daily_eps=peak['estimated_eps'],max_date=peak['date'],min_daily_eps=low['estimated_eps'],min_date=low['date'],primary_gib=primary/GIB,total_store_gib=store/GIB,average_daily_primary_gib=primary/n/GIB,retention_days=a.retention,replicas=a.replicas,free_percent=a.free_percent,provisioned_gib=primary/n/GIB*a.retention*(1+a.replicas)/(1-a.free_percent/100),planning_daily_eps=peak['estimated_eps']*(1+a.eps_headroom/100))
    os.umask(0o077)
    note='Estimated document rate, not measured ingestion or licensed EPS. UTC date-name grouping; observed days only. Current day, if included, uses 86400 seconds. Forecast assumes stable primary size and replica allocation.'
    lines=['INDEXPULSE v1.1.0',note]+[f'{k}: {v:.2f}' if isinstance(v,float) else f'{k}: {v}' for k,v in summary.items()]
    daily_lines=[f"{d['date']} | {d['documents']} docs | {d['estimated_eps']:.2f} EPS | {d['store_bytes']/GIB:.2f} GiB" for d in days]
    report='\n'.join(lines+['','DAILY STATISTICS']+daily_lines)
    print(report)
    if a.output_dir:
        parent=a.output_dir / f'indexpulse-reports-{os.getuid()}'
        parent.mkdir(mode=0o700,exist_ok=True)
        info=parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode & 0o077:
            raise OSError('Unsafe report directory')
        if sum(1 for _ in parent.iterdir())>=10:
            raise OSError('Report limit reached; move old reports manually')
        out=Path(tempfile.mkdtemp(prefix='scan-',dir=parent))
        (out/'report.txt').write_text(report,encoding='utf-8')
        (out/'report.json').write_text(json.dumps(dict(summary=summary,days=days,note=note),indent=2),encoding='utf-8')
        with (out/'report.csv').open('w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=list(days[0]))
            w.writeheader()
            w.writerows(days)
        (out/'report.html').write_text('<!doctype html><meta charset="utf-8"><title>IndexPulse</title><style>body{background:#0d1117;color:#e6edf3;font:16px monospace;padding:2rem}pre{white-space:pre-wrap}</style><h1>IndexPulse</h1><pre>'+html.escape(report)+'</pre>',encoding='utf-8')
        print('Reports:',out)

if __name__=='__main__':
    try:
        main()
    except (OSError,MemoryError,EOFError) as exc:
        raise SystemExit(str(exc))
