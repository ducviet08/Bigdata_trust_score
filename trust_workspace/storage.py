"""Immutable blobs for raw data and reports; transactional version state in SQLite or Firestore."""
import json
import os
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


class Store:
    def __init__(self, root=None):
        self.cloud = root is None and os.getenv("BACKEND","local")=="gcp"
        if self.cloud:
            from google.cloud import firestore, storage
            self.fs = firestore.Client()
            self.docs = self.fs.collection("trust_versions_v1")
            self.bucket = storage.Client().bucket(os.environ["RAW_BUCKET"])
        else:
            self.root=Path(root or os.getenv("TRUST_DATA","runtime")).resolve()
            self.root.mkdir(parents=True,exist_ok=True)
            with closing(self.connect()) as db:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("CREATE TABLE IF NOT EXISTS versions(id TEXT PRIMARY KEY, body TEXT NOT NULL)")
                db.commit()

    def connect(self):
        return sqlite3.connect(self.root/"metadata.sqlite",timeout=30)

    def create(self,v):
        if self.cloud:
            self.docs.document(v["id"]).create(v)
        else:
            with closing(self.connect()) as db, db:
                db.execute("INSERT INTO versions VALUES(?,?)",(v["id"],json.dumps(v)))

    def get(self,id):
        if self.cloud:
            v=self.docs.document(id).get().to_dict()
        else:
            with closing(self.connect()) as db:
                row=db.execute("SELECT body FROM versions WHERE id=?",(id,)).fetchone()
                v=json.loads(row[0]) if row else None
        if v is None:
            raise KeyError(id)
        return v

    def recent(self):
        if self.cloud:
            return [s.to_dict() for s in self.docs.order_by("created",direction="DESCENDING").limit(100).stream()]
        with closing(self.connect()) as db:
            return [json.loads(r[0]) for r in db.execute("SELECT body FROM versions ORDER BY rowid DESC LIMIT 100")]

    def pending_local(self):
        with closing(self.connect()) as db:
            return [json.loads(r[0]) for r in db.execute(
                "SELECT body FROM versions WHERE json_extract(body,'$.state') IN ('queued','running') ORDER BY rowid")]

    def previous_score(self,v):
        return self.previous_result(v, "latest")

    def previous_result(self,v,field):
        if v.get(field):
            return v[field]
        if self.cloud:
            from google.cloud.firestore_v1.base_query import FieldFilter
            versions=(s.to_dict() for s in self.docs.where(
                filter=FieldFilter("dataset","==",v["dataset"])).stream())
        else:
            with closing(self.connect()) as db:
                versions=[json.loads(r[0]) for r in db.execute(
                    "SELECT body FROM versions WHERE json_extract(body,'$.dataset')=?",
                    (v["dataset"],))]
        prior=max((x for x in versions if x["created"]<v["created"] and x.get(field)),
                  key=lambda x:x["created"],default=None)
        return prior[field] if prior else None

    def mutate(self,id,fn):
        if self.cloud:
            from google.cloud import firestore
            ref=self.docs.document(id)
            @firestore.transactional
            def update(tx):
                v=ref.get(transaction=tx).to_dict()
                if v is None:
                    raise KeyError(id)
                result=fn(v)
                tx.set(ref,v)
                return result
            return update(self.fs.transaction())
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT body FROM versions WHERE id=?",(id,)).fetchone()
            if not row:
                raise KeyError(id)
            v=json.loads(row[0]); result=fn(v)
            db.execute("UPDATE versions SET body=? WHERE id=?",(json.dumps(v),id))
            return result

    def put(self,key,src):
        if self.cloud:
            self.bucket.blob(key).upload_from_file(src,if_generation_match=0)
            return
        target=self.root/key
        target.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as f:
            tmp=Path(f.name)
            try:
                shutil.copyfileobj(src,f)
            except BaseException:
                f.close(); tmp.unlink(missing_ok=True); raise
        try:
            if os.name=="nt":
                os.rename(tmp,target)
            else:
                os.link(tmp,target)
        finally:
            tmp.unlink(missing_ok=True)

    def blob_size(self,key):
        if self.cloud:
            blob=self.bucket.get_blob(key)
            return blob.size if blob else None
        p=self.root/key
        return p.stat().st_size if p.is_file() else None

    def partial_size(self,key):
        if self.cloud:
            return 0
        p=self.root/(key+".part")
        return p.stat().st_size if p.is_file() else 0

    def put_chunk(self,key,src,offset,length,total_size):
        if self.cloud:
            raise NotImplementedError("Cloud uploads go directly to GCS.")
        target=self.root/key
        target.parent.mkdir(parents=True,exist_ok=True)
        part=self.root/(key+".part")
        if offset==0 and part.exists():
            part.unlink()
        mode="r+b" if part.exists() else "wb"
        with part.open(mode) as dst:
            dst.seek(0,os.SEEK_END)
            if dst.tell()!=offset:
                raise ValueError("Offset chunk không khớp dữ liệu đã nhận.")
            remaining=length
            while remaining>0:
                buf=src.read(min(1024*1024,remaining))
                if not buf:
                    raise ValueError("Dữ liệu chunk bị thiếu.")
                dst.write(buf)
                remaining-=len(buf)
            dst.flush()
        if offset+length==total_size:
            os.replace(part,target)
            return True
        return False

    def delete(self,key):
        if self.cloud:
            from google.api_core.exceptions import NotFound
            try:
                self.bucket.blob(key).delete()
            except NotFound:
                pass
            return
        (self.root/key).unlink(missing_ok=True)
        (self.root/(key+".part")).unlink(missing_ok=True)

    def delete_prefix(self,prefix):
        if self.cloud:
            blobs=list(self.bucket.list_blobs(prefix=prefix))
            if blobs:
                self.bucket.delete_blobs(blobs)
            return
        p=self.root/prefix.rstrip("/")
        if p.exists():
            shutil.rmtree(p,ignore_errors=True)

    def delete_version(self,id):
        if self.cloud:
            if not self.docs.document(id).get().exists:
                raise KeyError(id)
            for prefix in (f"raw/{id}/",f"results/{id}/",f"forms/{id}/"):
                self.delete_prefix(prefix)
            self.docs.document(id).delete()
            return
        with closing(self.connect()) as db, db:
            cur=db.execute("DELETE FROM versions WHERE id=?",(id,))
            if cur.rowcount==0:
                raise KeyError(id)
        for prefix in (f"raw/{id}/",f"results/{id}/",f"forms/{id}/"):
            self.delete_prefix(prefix)

    def fetch(self,key,path):
        if self.cloud:
            self.bucket.blob(key).download_to_filename(str(path))
        else:
            shutil.copyfile(self.root/key,path)

    def read_json(self,key):
        if self.cloud:
            return json.loads(self.bucket.blob(key).download_as_bytes())
        return json.loads((self.root/key).read_bytes())

    def put_json(self,key,value):
        import io
        self.put(key,io.BytesIO(json.dumps(value,ensure_ascii=False,allow_nan=False).encode()))

    def session(self,key,size,origin):
        return self.bucket.blob(key).create_resumable_upload_session(
            content_type="application/octet-stream",size=size,origin=origin,if_generation_match=0)

    def observed_controls(self):
        if not self.cloud:
            return {}
        from google.api_core.exceptions import Forbidden
        controls={}
        try:
            self.bucket.reload()
            controls["uniform_access"]=bool(self.bucket.iam_configuration.uniform_bucket_level_access_enabled)
        except Forbidden:
            pass
        try:
            policy=self.bucket.get_iam_policy(requested_policy_version=3)
            controls["no_public_binding"]=not any(
                {"allUsers","allAuthenticatedUsers"}.intersection(b["members"]) for b in policy.bindings)
        except Forbidden:
            pass
        return controls

