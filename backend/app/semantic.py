"""Local MiniLM embeddings. Only matched excerpts leave this service on opt-in."""
from functools import lru_cache
import json
from pathlib import Path
import threading

from fastapi import HTTPException
from app.database import db, current_database_url
from app.github import source_allowed

MODEL = Path(__file__).resolve().parents[1] / "data" / "minilm"
lock = threading.Lock()


@lru_cache(maxsize=1)
def model():
    try:
        import onnxruntime as ort
        from tokenizers import Tokenizer
        config = ort.SessionOptions()
        config.intra_op_num_threads = 2
        tokenizer = Tokenizer.from_file(str(MODEL / "tokenizer.json"))
        tokenizer.enable_padding()
        tokenizer.enable_truncation(max_length=256)
        return tokenizer, ort.InferenceSession(str(MODEL / "model_quantized.onnx"), config, providers=["CPUExecutionProvider"])
    except Exception as exc:
        raise HTTPException(503, "Install backend requirements and run python download_embeddings.py first.") from exc


def encode(texts):
    tokenizer, session = model()
    import numpy as np
    tokens = tokenizer.encode_batch(texts)
    values = {"input_ids": [t.ids for t in tokens], "attention_mask":[t.attention_mask for t in tokens],
              "token_type_ids":[t.type_ids for t in tokens]}
    feeds = {item.name:np.array(values[item.name], dtype=np.int64) for item in session.get_inputs()}
    vectors = session.run(None, feeds)[0]
    mask = feeds["attention_mask"][:, :, None]
    pooled = (vectors * mask).sum(axis=1) / mask.sum(axis=1)
    return (pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9)).round(6).tolist()


def chunks(file):
    text = file["content"]
    for offset in range(0, min(len(text), 5400), 900):
        yield {"start":offset, "text":text[offset:offset+1050]}


def search(project, question, repo=None, limit=5):
    args = [project]
    where = "r.project_id=?"
    if repo:
        args.append(repo)
        where += " AND r.id=?"
    with lock:
        with db() as c:
            files = c.execute("""SELECT f.id,f.path,f.content,f.embedding,r.full_name
                                 FROM repository_files f JOIN repositories r ON r.id=f.repository_id
                                 WHERE """ + where + " ORDER BY r.indexed_at DESC LIMIT 200", args).mappings().all()
        files = [f for f in files if source_allowed(f["path"])]
        if not files:
            return []
        query = encode([question])[0]
        scores = []
        missing = [f for f in files if not f["embedding"]]
        for i in range(0, len(missing), 4):
            batch = missing[i:i+4]
            passages = [f["path"] + "\n" + part["text"] for f in batch for part in chunks(f)]
            vectors = iter(encode(passages) if passages else [])
            with db() as c:
                for file in batch:
                    data = [next(vectors) for _ in chunks(file)]
                    c.execute("UPDATE repository_files SET embedding=? WHERE id=?", (json.dumps(data),file["id"]))
        with db() as c:
            if current_database_url().startswith("postgresql") and c.execute("SELECT 1 FROM pg_extension WHERE extname='vector'").first():
                result = c.execute("""SELECT f.id, part.n-1 AS pos, 1-(CAST(CAST(part.vec AS text) AS vector) <=> CAST(? AS vector)) AS score
                                      FROM repository_files f JOIN repositories r ON f.repository_id=r.id
                                      CROSS JOIN LATERAL jsonb_array_elements(CAST(NULLIF(f.embedding,'') AS jsonb)) WITH ORDINALITY part(vec,n)
                                      WHERE """+where+" ORDER BY score DESC LIMIT 50", [json.dumps(query),*args]).mappings()
                lookup = {f["id"]: f for f in files}
                for item in result:
                    if item["id"] in lookup:
                        file = lookup[item["id"]]
                        scores.append((item["score"], file, list(chunks(file))[item["pos"]]))
            else:
                stored = dict(c.execute("SELECT f.id,f.embedding FROM repository_files f JOIN repositories r ON f.repository_id=r.id WHERE "+where,args).fetchall())
                for file in files:
                    for vector, part in zip(json.loads(stored.get(file["id"]) or "[]"), chunks(file)):
                        scores.append((sum(a*b for a,b in zip(vector,query)), file, part))
        hits = []
        seen = set()
        for score, file, part in sorted(scores,key=lambda item:item[0],reverse=True):
            if file["id"] in seen:
                continue
            seen.add(file["id"])
            start = file["content"].count("\n",0,part["start"])+1
            hits.append({"path":file["full_name"]+"/"+file["path"]+"#L"+str(start),
                         "score":round(score,3),"snippet":part["text"]})
            if len(hits) == limit:
                break
        return hits
