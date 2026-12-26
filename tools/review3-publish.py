import base64,gzip,hashlib,json,runpy
from pathlib import Path
root=Path('target')
ci=Path('ci/tools')
doc=json.loads(Path('candidate/pt-source-review3.json').read_text(encoding='utf-8'))
delta=json.loads(gzip.decompress(base64.b64decode((ci/'review3-final-delta.b64').read_bytes())))
for k,f,i,sha,new in delta:
 e=doc['entries'][k]
 old=e[f][i] if isinstance(e[f],list) else e[f]
 assert hashlib.sha256(old.encode()).hexdigest()==sha,(k,f,i)
 if isinstance(e[f],list):e[f][i]=new
 else:e[f]=new
projection=runpy.run_path(str(root/'tools/project-reviewed-locales.py'))
catalog=json.loads(gzip.decompress((root/'content/catalog.json.gz').read_bytes()))
history=json.loads((root/'content/human-history.json').read_text(encoding='utf-8'))
runtime,audit=projection['project'](doc,[catalog,history],'pt')
assert not audit['stale'] and not audit['not_in_package']
sha=hashlib.sha256(json.dumps(runtime,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
assert sha=='9052fcab475f7f768324e17168d295a54b2e5a8e253f3b65e94ac1d801c6ba93',sha
(root/'content/museum-locales/pt.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
dest=root/'tests/localization/verify-pt-catalog-review.py'
dest.parent.mkdir(parents=True,exist_ok=True)
dest.write_bytes((ci/'verify-pt-catalog-review.py').read_bytes())
print('Verified canonical runtime SHA-256:',sha,'; delta fields:',len(delta))
