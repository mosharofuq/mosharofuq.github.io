import urllib.error
import json, datetime, re, urllib.request, urllib.parse, time
from pathlib import Path
author = 'A5036848898'
orcid = '0000-0001-9584-7076'
def get(path):
    for i in range(3):
        try:
            with urllib.request.urlopen('https://api.openalex.org/'+path, timeout=25) as f:
                return json.load(f)
        except Exception:
            if i==2: raise
            time.sleep(5)
def ident(x): return (x or '').split('/')[-1]
def scholar():
    import os
    key=os.environ.get('SERPAPI_KEY','').strip()
    if not key: return None
    params=urllib.parse.urlencode(dict(engine='google_scholar_author',author_id='vmFi0EsAAAAJ',hl='en',api_key=key))
    try:
        with urllib.request.urlopen('https://serpapi.com/search.json?'+params,timeout=30) as f:
            d=json.load(f)
        if d['search_parameters']['author_id']!='vmFi0EsAAAAJ': return None
        table={k:v['all'] for row in d['cited_by']['table'] for k,v in row.items() if k in ('citations','h_index')}
        if not all(type(table[k]) is int and table[k]>0 for k in ('citations','h_index')): return None
        return dict(citations=table['citations'],h=table['h_index'],date=datetime.datetime.now(datetime.timezone.utc).date().isoformat())
    except Exception:
        print('::warning::Scholar refresh unavailable. Keeping last verified values.')
        return None
def scopus():
    import os
    key=os.environ.get('SCOPUS_API_KEY','').strip()
    if not key:
        print('Scopus pending SCOPUS_API_KEY')
        return
    uid='57225206160'
    headers={'Accept':'application/json','X-ELS-APIKey':key}
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args): return None
    opener=urllib.request.build_opener(NoRedirect)
    for view in ('METRICS',):
        try:
            url='https://api.elsevier.com/content/author/author_id/'+uid+'?view='+view
            with opener.open(urllib.request.Request(url,headers=headers),timeout=25) as f:
                record=json.load(f)['author-retrieval-response'][0]
            core=record['coredata']
            if str(core['dc:identifier']).split(':')[-1]!=uid: raise ValueError()
            c=int(str(core['citation-count']))
            h=int(str(record.get('h-index',core.get('h-index'))))
            if h<1 or c<h*h: raise ValueError()
            print('Scopus author metrics refreshed')
            return dict(citations=c,h=h,date=datetime.datetime.now(datetime.timezone.utc).date().isoformat())
        except urllib.error.HTTPError as e:
            print('Scopus',view,'HTTP',e.code)
            body=e.read(8192).decode('utf8','ignore').upper()
            status=next((x for x in ('AUTHENTICATION_ERROR','AUTHORIZATION_ERROR','INVALID_API_KEY','QUOTA_EXCEEDED','INVALID_INPUT','RESOURCE_NOT_FOUND','ACCESS_DENIED') if x in body),'unspecified')
            print('Scopus status:',status)
        except Exception:
            print('Scopus',view,'unavailable or invalid response')
    print('::warning::Keeping previous Scopus data. Check Elsevier permissions.')
def badges(result,previous):
    import base64,os
    key=os.environ.get('SCOPUS_API_KEY','').strip()
    today=datetime.datetime.now(datetime.timezone.utc).date()
    valid=(today-datetime.timedelta(days=6)).isoformat()
    items={k:v for k,v in previous.get('badges',{}).items() if v['date']>=valid}
    result['badges']=items
    if not key: return
    dois=set(re.findall(r'class="pub-title" href="https://doi.org/([^"]+)"',Path('index.html').read_text().lower()))
    dois.update(row['doi'] for row in result['extra'])
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args): return None
    opener=urllib.request.build_opener(NoRedirect)
    for doi in sorted(dois):
        if items.get(doi,{}).get('date')==today.isoformat(): continue
        time.sleep(.5)
        try:
            url='https://api.elsevier.com/content/abstract/citation-count?'+urllib.parse.urlencode({'doi':doi})
            req=urllib.request.Request(url,headers={'Accept':'image/jpeg','X-ELS-APIKey':key})
            with opener.open(req,timeout=8) as f:
                img=f.read(40001)
            if img.startswith(bytes.fromhex('ffd8ff')) and img.endswith(bytes.fromhex('ffd9')) and len(img)<40000 and key.encode() not in img:
                items[doi]=dict(date=today.isoformat(),jpeg=base64.b64encode(img).decode())
        except urllib.error.HTTPError as e:
            if e.code in (401,403,429): break
        except Exception:
            break
    print('Scopus badges',len(items),'distinct images',len({x['jpeg'] for x in items.values()}))

def openalex():
    a=get('authors/'+author)
    assert ident(a['orcid'])==orcid and ident(a['id'])==author
    data=get('works?filter=author.id:'+author+'&per_page=100&sort=publication_date:desc&select=doi,display_name,authorships,publication_year,primary_location,type,is_retracted')
    assert data['meta']['count']<=100
    base=set(re.findall(r'class="pub-title" href="https://doi.org/([^"]+)"',Path('index.html').read_text().lower()))
    assert len(base)>=30
    rows=[]; matches=set(); seen=set(base)
    for w in data['results']:
        doi=(w.get('doi') or '').lower().removeprefix('https://doi.org/')
        if doi in base: matches.add(doi)
        # Earlier records omitted from the author's curated December 2026 CV
        if doi in {'10.12688/f1000research.109496.1','10.12688/f1000research.108664.1','10.20935/al1565'}: continue
        source=(w.get('primary_location') or {}).get('source') or {}
        if doi in seen or not re.fullmatch(r'10[.]\d{4,9}/\S+',doi) or w['is_retracted'] or source.get('type')!='journal' or w['type'] not in ('article','review','letter') or not w['display_name'] or not w['publication_year']: continue
        authors=w.get('authorships') or []
        own=next((x for x in authors if ident(x['author']['id'])==author),None)
        if not own or ident(own['author'].get('orcid')) not in ('',orcid): continue
        if 'mosharop hossian' not in (own['author'].get('display_name') or '').lower() and ident(own['author'].get('orcid'))!=orcid: continue
        names=[x['author']['display_name'] or '' for x in authors]
        summary=', '.join(names[:4])+(', …, Mosharop Hossian' if own not in authors[:4] else '')+(', et al.' if len(names)>4 else '')
        rows.append(dict(doi=doi,title=w['display_name'],year=w['publication_year'],journal=source.get('display_name') or '',authors=summary,first=own['author_position']=='first'))
        seen.add(doi)
    assert len(matches)>=5
    print('CV DOI matches:',len(matches),'Additional journal records:',len(rows))
    result=dict(date=datetime.datetime.now(datetime.timezone.utc).date().isoformat(),citations=a['cited_by_count'],h=a['summary_stats']['h_index'],extra=rows)
    assert all(isinstance(result[k],int) and result[k]>=0 for k in ('citations','h'))
    return result

def main():
    previous=json.loads(Path('metrics.json').read_text()) if Path('metrics.json').exists() else {}
    try:
        result=openalex()
    except Exception:
        if not previous: raise
        print('::warning::Keeping previous OpenAlex data.')
        result=previous.copy()
    sc=scopus() or previous.get('scopus')
    if sc: result['scopus']=sc
    badges(result,previous)
    saved=scholar() or previous.get('scholar')
    if saved: result['scholar']=saved
    Path('metrics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__': main()
