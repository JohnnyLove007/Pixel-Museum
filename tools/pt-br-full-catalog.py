"""Experimental complete PT-BR catalog; machine-translated fields require editorial review."""
import argparse
import collections
import gzip
import hashlib
import json
import os
import re
import runpy
import shutil
import zipfile
from pathlib import Path

FIELDS = ("title", "subtitle", "summary", "body", "story_headings")
MODEL = "Helsinki-NLP/opus-mt-en-ROMANCE"
REVISION = "f8f3a28e8b6272d0ccc0290b832f699e154ae431"
TAG = ">>pt_BR<< "
NAMED_KINDS = {"game", "console", "accessory", "peripheral", "organization", "person", "computer", "hardware", "software", "publication", "company"}
SHARDS = 12

def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))

def dump(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")

def prepare():
    root = Path(".")
    row = next(x for x in load(root/"source-data.json")["compressed_files"] if x["path"] == "content/catalog.json")
    raw = gzip.decompress((root/row["archive"]).read_bytes())
    assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
    catalogs = [json.loads(raw), load(root/"content/human-history.json")]
    projection = runpy.run_path("tools/project-reviewed-locales.py")
    seed = load("content/museum-locales/pt.json")
    owners = {}
    for catalog in catalogs:
        for entry in catalog["entries"]:
            for index, owner in enumerate([entry, *entry.get("editorial_features", [])]):
                key = owner["id"]
                assert key not in owners
                kind = owner.get("kind", entry.get("kind", ""))
                fields = projection["source_fields"](owner)
                owners[key] = {"id":key,"kind":kind,"feature":index>0,"fields":fields,"sha":projection["source_hash"](owner)}
    assert owners, "Empty catalog"
    for key,v in seed["entries"].items():
        assert key in owners and v["provenance"]["source_fields_sha256"] == owners[key]["sha"], key
    # Balance shard weights by source length instead of entry count.
    shards = [[] for _ in range(SHARDS)]
    loads = [0]*SHARDS
    def size(o):
        return sum(len(x) for v in o["fields"].values() for x in (v if isinstance(v,list) else [v]))
    for owner in sorted(owners.values(), key=size, reverse=True):
        i = min(range(SHARDS), key=lambda i: loads[i])
        loads[i] += size(owner)
        shards[i].append(owner["id"])
    dump("input/source.json", {"owners":owners,"seed":seed,"shards":shards})
    shutil.copy2("tools/project-reviewed-locales.py","input/project-reviewed-locales.py")
    shutil.copy2(__file__,"input/translate.py")
    print("Owners",len(owners),"by kind",dict(collections.Counter(v["kind"] for v in owners.values())),"shard chars",loads,flush=True)

def model():
    from huggingface_hub import snapshot_download
    from ctranslate2.converters import TransformersConverter
    from transformers import MarianTokenizer
    local = snapshot_download(MODEL,revision=REVISION,allow_patterns=["config.json","pytorch_model.bin","source.spm","target.spm","vocab.json","tokenizer_config.json","generation_config.json"])
    tokenizer = MarianTokenizer.from_pretrained(local)
    assert ">>pt_BR<<" in tokenizer.get_vocab()
    path = Path("model")
    path.mkdir(exist_ok=True)
    tokenizer.save_pretrained(str(path/"tokenizer"))
    TransformersConverter(local,load_as_float16=False).convert(str(path/"ct2"),quantization="int8",force=True)
    print("Converted pinned model",MODEL,REVISION,flush=True)

class Translator:
    def __init__(self,path):
        from transformers import MarianTokenizer
        import ctranslate2
        self.tok = MarianTokenizer.from_pretrained(str(path/"tokenizer"))
        self.engine = ctranslate2.Translator(str(path/"ct2"),device="cpu",compute_type="int8",intra_threads=min(4,os.cpu_count() or 2),inter_threads=1)
    def tokens(self,s):
        return self.tok.convert_ids_to_tokens(self.tok.encode(TAG+s, truncation=False))
    def split(self,s):
        # Split only when needed; retain full paragraphs as separate output slots.
        if len(self.tokens(s)) <= 160:
            return [s]
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ“‘])",s)
        words=[]
        for sentence in sentences:
            if len(self.tokens(sentence)) <= 160:
                words.append(sentence+" ")
            else:
                words.extend(re.findall(r"\S+\s*",sentence+" "))
        parts, current = [], ""
        for word in words:
            if current and len(self.tokens(current+word)) > 160:
                parts.append(current.strip())
                current = ""
            current += word
        if current.strip():
            parts.append(current.strip())
        if any(len(self.tokens(t))>160 for t in parts):
            raise ValueError("Unusually long token; refusing truncation")
        return parts
    def batch(self,texts,beam=2):
        encoded=[self.tokens(t) for t in texts]
        return self.engine.translate_batch(encoded,max_batch_size=1200,batch_type="tokens",
            beam_size=beam,max_decoding_length=512,return_scores=False,
            no_repeat_ngram_size=4,repetition_penalty=1.05)
    def decode(self,src,res):
        seq=res.hypotheses[0]
        value=self.tok.decode(self.tok.convert_tokens_to_ids(seq),skip_special_tokens=True).strip()
        if len(seq)>=512 or not value or "\0" in value or re.search(r">>[a-zA-Z_]+<<",value):
            return None
        # Excessive expansion is symptomatic of repetition in Marian outputs.
        if len(seq)>max(30,3*len(self.tokens(src))+12):
            return None
        return value
    def retry(self,s):
        # Never keep a truncated result: bisect the source text and translate again.
        result=self.decode(s,self.batch([s],beam=1)[0])
        if result is not None:
            return result
        words=s.split()
        if len(words)>1:
            midpoint=len(words)//2
            a,b=" ".join(words[:midpoint])," ".join(words[midpoint:])
            return self.retry(a)+" "+self.retry(b)
        # A single untranslatable product name, code or punctuation is preserved.
        print("Review single-token fallback:",repr(s),flush=True)
        return s
    def translate(self,texts):
        out={}
        for start in range(0,len(texts),96):
            batch=texts[start:start+96]
            results=self.batch(batch)
            for src,res in zip(batch,results):
                value=self.decode(src,res)
                if value is None:
                    value=self.retry(src)
                assert value and "\0" not in value
                out[src]=value
        return out

def translate(shard):
    source=load("input/source.json")
    owners=source["owners"]
    seed=source["seed"]["entries"]
    trans=Translator(Path("model"))
    # Sanity check actual target language with representative common sentence.
    check=trans.translate(["The game was released in Brazil."])["The game was released in Brazil."]
    print("Portuguese model smoke:",check,flush=True)
    assert "Brasil" in check and ("jogo" in check.lower() or "lançado" in check.lower()), check
    result={}
    keys=source["shards"][shard]
    for offset in range(0,len(keys),15):
        group=keys[offset:offset+15]
        pending={}
        queues={}
        for key in group:
            owner=owners[key]; original=owner["fields"]
            reviewed=seed.get(key,{})
            row={}
            for field in FIELDS:
                value=original[field]
                if field in reviewed:
                    row[field]=reviewed[field]
                    continue
                if field=="title" and not owner["feature"] and (owner["kind"].lower() in NAMED_KINDS or value.casefold() in {"nes zapper", "power glove"}):
                    row[field]=value
                    continue
                if not value:
                    row[field]=value
                    continue
                values=value if isinstance(value,list) else [value]
                positions=[]
                for s in values:
                    if not s.strip():
                        positions.append((s,[]))
                    else:
                        parts=trans.split(s)
                        positions.append((s,parts))
                        for part in parts: pending[part]=None
                queues[(key,field)]=(isinstance(value,list),positions)
            row["provenance"]={"source_fields_sha256":owner["sha"],"mode":"Machine translation (PT-BR, editorial review pending); exact source-bound pilot fields retained","model":MODEL,"model_revision":REVISION}
            result[key]=row
        translated=trans.translate(list(pending))
        for (key,field),(is_array,positions) in queues.items():
            vals=[" ".join(translated[p] for p in parts) if parts else original for original,parts in positions]
            result[key][field]=vals if is_array else vals[0]
        print("Shard",shard,"completed",min(offset+15,len(keys)),"/",len(keys),flush=True)
    dump(f"parts/part-{shard:02}.json",result)

def finalize():
    source=load("input/source.json")
    owners=source["owners"]
    seed=source["seed"]
    result={}
    for p in sorted(Path("parts").rglob("part-*.json")):
        part=load(p)
        assert not(set(part)&set(result)),"Duplicate owner"
        result.update(part)
    assert set(result)==set(owners),("Missing or extra owners",len(result),len(owners))
    unchanged=[]; suspicious=[]; fields=collections.Counter()
    for key,owner in owners.items():
        tr=result[key]
        assert tr["provenance"]["source_fields_sha256"]==owner["sha"]
        for field in FIELDS:
            src=owner["fields"][field]; dst=tr[field]
            assert type(src)==type(dst),(key,field)
            if field in seed["entries"].get(key,{}):
                assert dst==seed["entries"][key][field],(key,field,"Seed overwritten")
            if isinstance(src,list): assert len(src)==len(dst),(key,field)
            for i,(s,t) in enumerate(zip(src,dst) if isinstance(src,list) else [(src,dst)]):
                if not s.strip(): continue
                assert isinstance(t,str) and t.strip() and "\0" not in t,(key,field,i)
                fields[field]+=1
                if field!="title" and len(s.split())>=12 and s.strip()==t.strip(): unchanged.append([key,field,i])
                if len(s)>100 and not 0.45<=len(t)/len(s)<=2.8: suspicious.append([key,field,i,round(len(t)/len(s),2)])
    document={"schema_version":2,"locale":"pt","default_locale":"en","source_language":"en","entries":result}
    project=runpy.run_path("input/project-reviewed-locales.py")
    catalog={"entries":[{"id":k,**v["fields"]} for k,v in owners.items()]}
    runtime,audit=project["project"](document,[catalog],"pt")
    assert not audit["stale"] and not audit["not_in_package"] and set(runtime["entries"])==set(owners)
    assert len(json.dumps(runtime,ensure_ascii=False).encode("utf-8")) <= 64*1024*1024
    samples={key:{"title":tr["title"],"summary":tr["summary"]} for key,tr in result.items() if any(x in tr["title"].lower() for x in ("nes zapper","power glove","mega drive"))}
    report={"owners":len(owners),"translated_records":len(result),"fields_nonempty":dict(fields),"unchanged_long_prose":unchanged,"unusual_length_ratio":suspicious,"samples":samples,"seed_records":len(seed["entries"]),"editorial_review":"pending","model":MODEL,"revision":REVISION}
    # Unchanged long prose must be explicitly surfaced; do not silently claim full linguistic coverage.
    dump("output/pt-source.json",document)
    dump("output/pt.json",runtime)
    dump("output/translation-validation.json",report)
    readme="""PIXEL MUSEUM 0.1.8 — CATÁLOGO COMPLETO PT-BR (TRADUÇÃO AUTOMÁTICA EXPERIMENTAL)
Feche o aplicativo. Faça backup do pt.json anterior.
Copie o arquivo PPSA70421/content/locales/pt.json deste ZIP para
/data/homebrew/PPSA70421/content/locales/pt.json via FTP.
Abra o aplicativo e selecione Português (Brasil).
Não é necessário substituir o EBOOT. Nomes oficiais de jogos e produtos podem
permanecer em inglês. A tradução automática ainda necessita revisão editorial.
Os campos já traduzidos no primeiro lote foram preservados.
"""
    with zipfile.ZipFile("output/Pixel_Museum_PT_BR_Catalogo_Completo.zip","w",zipfile.ZIP_DEFLATED,compresslevel=8) as z:
        z.write("output/pt.json","PPSA70421/content/locales/pt.json")
        z.writestr("README.txt",readme)
        z.write("output/translation-validation.json","translation-validation.json")
    with zipfile.ZipFile("output/Pixel_Museum_PT_BR_Catalogo_Completo.zip") as z:
        assert z.testzip() is None and z.read("PPSA70421/content/locales/pt.json")==Path("output/pt.json").read_bytes()
    print(json.dumps({**report,"unchanged_long_prose":len(unchanged),"unusual_length_ratio":len(suspicious)},ensure_ascii=False),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["prepare","model","translate","finalize"])
    p.add_argument("--shard",type=int)
    args=p.parse_args()
    if args.command=="translate": translate(args.shard)
    else: globals()[args.command]()
