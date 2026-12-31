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
def main():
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
    previous=json.loads(Path('metrics.json').read_text()) if Path('metrics.json').exists() else {}
    saved=scholar() or previous.get('scholar')
    if saved: result['scholar']=saved
    Path('metrics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__': main()
