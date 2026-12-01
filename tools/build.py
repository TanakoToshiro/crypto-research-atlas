"""Build the approved catalog into a fresh static-site directory. No dependencies or network."""
from pathlib import Path
import argparse, hashlib, html, json, re, shutil, zipfile

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=['intraday-waves.csv','hourly-funnel.json','hourly-transfers.csv','pairs-scenarios.csv','pairs-definitions.json','pairs-lags.csv','recovery-primary.csv','best-quote-flow.csv']
REPRODUCTION=['README.md','reference.py','event_rules.py','run.py','make_example.py','test_contracts.py','requirements.txt','algorithms.json','record-map.json','verification.json']

def source(name):
 p=(ROOT/name).resolve()
 if not p.is_relative_to(ROOT) or not p.is_file() or p.is_symlink():raise ValueError('Invalid public source')
 return p

def destination(url,lang):
 if re.fullmatch(r'https://[^\s]+',url):return url
 if re.fullmatch(r'[a-z-]+\.md',url):return '#/'+lang+'/document/'+url[:-3]
 if url.startswith('../evidence/'):
  name=url.split('/')[-1]
  if name not in EVIDENCE+['release-manifest.json']:raise ValueError('Unlisted evidence')
  return 'downloads/evidence/'+name
 if url.startswith('../catalog/'):
  name=url.split('/')[-1]
  if name not in ['systems.csv','results.csv','records.jsonl']:raise ValueError('Unlisted catalog download')
  return 'downloads/catalog/'+name
 raise ValueError('Unsupported document link '+url)

def inline(text,lang):
 s=html.escape(text,quote=False)
 s=re.sub(r'`([^`]+)`',r'<code>\1</code>',s)
 s=re.sub(r'\*\*([^*]+)\*\*',r'<strong>\1</strong>',s)
 def link(m):
  dest=destination(html.unescape(m[2]),lang)
  attr=' target="_blank" rel="noopener noreferrer"' if dest.startswith('https://') else ''
  return '<a href="'+html.escape(dest,quote=True)+'"'+attr+'>'+m[1]+'</a>'
 return re.sub(r'\[([^\]]+)\]\(([^)]+)\)',link,s)

def render(md,lang):
 lines=md.splitlines();i=0;out=[]
 while i<len(lines):
  s=lines[i].strip()
  if not s:i+=1;continue
  if s.startswith('# '):i+=1;continue
  if re.match(r'^#{2,3} ',s):
   level=len(s.split(' ')[0]);out.append(f'<h{level}>'+inline(s[level+1:],lang)+f'</h{level}>');i+=1;continue
  if s.startswith('|'):
   rows=[]
   while i<len(lines) and lines[i].strip().startswith('|'):
    cells=[v.strip() for v in lines[i].strip().strip('|').split('|')]
    if not all(re.fullmatch(r':?-{3,}:?',x) for x in cells):rows.append(cells)
    i+=1
   out.append('<div class="data-table-scroll"><table class="data-table"><thead><tr>'+''.join('<th scope="col">'+inline(v,lang)+'</th>' for v in rows[0])+'</tr></thead><tbody>')
   out.extend('<tr>'+''.join('<td>'+inline(v,lang)+'</td>' for v in row)+'</tr>' for row in rows[1:]);out.append('</tbody></table></div>');continue
  if s.startswith('- '):
   items=[]
   while i<len(lines) and lines[i].strip().startswith('- '):items.append('<li>'+inline(lines[i].strip()[2:],lang)+'</li>');i+=1
   out.append('<ul>'+''.join(items)+'</ul>');continue
  text=[s];i+=1
  while i<len(lines) and lines[i].strip() and not re.match(r'^(#{1,3} |\||- )',lines[i].strip()):text.append(lines[i].strip());i+=1
  out.append('<p>'+inline(' '.join(text),lang)+'</p>')
 return '\n'.join(out)

def inventory():
 docs=json.loads(source('document-index.json').read_text(encoding='utf-8'))
 studies=json.loads(source('catalog/studies.json').read_text(encoding='utf-8'))
 assert len(docs)==22
 names=['README.md','SITE_GUIDE.md','AGENTS.md','.gitignore','.gitattributes','document-index.json',
        'tools/build.py','tools/index.html','tools/style.css','tools/app.js','tools/reproduction.js','tools/favicon.svg',
        'catalog/index.json','catalog/stats.json','catalog/studies.json','catalog/records.jsonl','catalog/systems.csv','catalog/results.csv']
 for d in docs:
  assert d['lang'] in ('ru','en') and re.fullmatch(r'[a-z-]+',d['id']) and d['path']==f"{d['lang']}/{d['id']}.md"
  names.append(d['path'])
 for s in studies:
  assert re.fullmatch(r'[a-z0-9-]+',s['id'])
  names.append('catalog/records/'+s['id']+'.json')
 names.extend('evidence/'+n for n in EVIDENCE)
 names.extend('reproduction/'+n for n in REPRODUCTION)
 return docs,studies,names

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--output',default='site');args=parser.parse_args()
 out=(ROOT/args.output).resolve()
 if out.parent!=ROOT or out.exists():raise ValueError('Choose a new direct-child directory as output')
 docs,studies,names=inventory()
 files=[]
 for name in names:
  p=source(name);b=p.read_bytes();files.append({'path':name,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
 manifest={'edition':'2026-12-01-reconstruction','scope':'Approved public source, catalog, rule references and documents; generated site and this manifest excluded from the hash list.','files':files}
 (ROOT/'evidence/release-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
 names.append('evidence/release-manifest.json')
 out.mkdir();(out/'assets').mkdir();(out/'data/records').mkdir(parents=True);(out/'downloads').mkdir()
 shutil.copyfile(source('tools/index.html'),out/'index.html')
 for name in ['style.css','app.js','reproduction.js','favicon.svg']:shutil.copyfile(source('tools/'+name),out/'assets'/name)
 (out/'data/reproduction').mkdir()
 for name in ['algorithms.json','record-map.json','verification.json']:shutil.copyfile(source('reproduction/'+name),out/'data/reproduction'/name)
 for name in ['index','studies','stats']:shutil.copyfile(source('catalog/'+name+'.json'),out/'data'/f'{name}.json')
 for s in studies:shutil.copyfile(source('catalog/records/'+s['id']+'.json'),out/'data/records'/f"{s['id']}.json")
 document_payload=[]
 for d in docs:
  md=source(d['path']).read_text(encoding='utf-8');document_payload.append({**d,'text':md,'html':render(md,d['lang'])})
 (out/'data/documents.json').write_text(json.dumps(document_payload,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
 # Download inventory is explicit, including only already approved public files.
 for name in names:
  if not (name.startswith(('catalog/','evidence/','en/','ru/','reproduction/')) or name=='README.md'):continue
  dst=out/'downloads'/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source(name),dst)
 with zipfile.ZipFile(out/'downloads/catalog.zip','w',zipfile.ZIP_DEFLATED) as z:
  for name in names:
   if not (name.startswith(('catalog/','evidence/','en/','ru/','reproduction/')) or name=='README.md'):continue
   info=zipfile.ZipInfo(name,date_time=(2026,11,29,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,source(name).read_bytes())
 # Agent download includes public source and instructions, without generated
 # mirrors, working-repository files, market raw data or recursive archives.
 with zipfile.ZipFile(out/'downloads/source.zip','w',zipfile.ZIP_DEFLATED) as z:
  for name in names:
   info=zipfile.ZipInfo(name,date_time=(2026,11,29,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,source(name).read_bytes())
 with zipfile.ZipFile(out/'downloads/reproduction.zip','w',zipfile.ZIP_DEFLATED) as z:
  for name in ['reproduction/'+n for n in REPRODUCTION]+['catalog/records.jsonl']:
   info=zipfile.ZipInfo(name,date_time=(2026,12,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,source(name).read_bytes())
 (out/'.nojekyll').write_text('',encoding='utf-8')
 print(json.dumps({'site':str(out),'records':json.loads(source('catalog/stats.json').read_text(encoding='utf-8'))['records'],'studies':len(studies),'source_files':len(names)}))

if __name__=='__main__':main()
