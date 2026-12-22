"""Shared web/API service. The worker is a separate process."""
import asyncio
import json
import logging
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import tornado.httpserver
import tornado.web

from model import preview
from profiling import MAX_FILE
from storage import Store
from workflow import Conflict, create, delete_history, delete_version, item, queue, raw, update_input

STATIC=Path(__file__).with_name("static")
ID=r"([0-9a-f]{32})"


class Handler(tornado.web.RequestHandler):
    @property
    def store(self):
        return self.settings["store"]

    def set_default_headers(self):
        self.set_header("X-Content-Type-Options","nosniff")
        self.set_header("Referrer-Policy","no-referrer")
        self.set_header("Cache-Control","no-store")
        self.set_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self'; "
                        "connect-src 'self' https://storage.googleapis.com; object-src 'none'; "
                        "frame-ancestors 'none'; base-uri 'none'")

    async def prepare(self):
        if self.store.cloud:
            token=self.request.headers.get("X-Goog-IAP-JWT-Assertion","")
            if not token:
                raise tornado.web.HTTPError(403)
            try:
                from google.auth.transport.requests import Request
                from google.oauth2.id_token import verify_token
                claims=await asyncio.to_thread(verify_token,token,Request(),audience=os.environ["IAP_AUDIENCE"],
                                               certs_url="https://www.gstatic.com/iap/verify/public_key")
                if claims.get("iss")!="https://cloud.google.com/iap" or not claims.get("sub"):
                    raise ValueError()
            except Exception:
                raise tornado.web.HTTPError(403)
        elif self.request.host_name not in ("localhost","127.0.0.1","::1"):
            raise tornado.web.HTTPError(403)
        if self.request.method in ("POST","PUT","DELETE"):
            origin=self.request.headers.get("Origin")
            if self.request.headers.get("X-Trust-Client")!="workspace" or (origin and urlsplit(origin).netloc!=self.request.host):
                raise tornado.web.HTTPError(403)

    def body(self):
        if len(self.request.body)>256*1024:
            raise tornado.web.HTTPError(413)
        try:
            value=json.loads(self.request.body or b"{}")
        except ValueError:
            self.problem(400,"JSON không hợp lệ.")
        if not isinstance(value,dict):
            raise tornado.web.HTTPError(400)
        return value

    async def call(self,fn,*args,**kwargs):
        try:
            return await asyncio.to_thread(fn,*args,**kwargs)
        except (Conflict,FileExistsError) as exc:
            self.problem(409,str(exc))
        except KeyError:
            raise tornado.web.HTTPError(404)
        except ValueError as exc:
            self.problem(400,str(exc))

    def problem(self,status,message):
        self.error_message=message
        raise tornado.web.HTTPError(status)

    def write_error(self,status_code,**kwargs):
        self.set_header("Content-Type","application/json")
        self.finish({"error":getattr(self,"error_message",self._reason) if status_code<500 else "Lỗi dịch vụ. Kiểm tra nhật ký."})


class Static(Handler):
    def get(self,file="index.html"):
        selected=STATIC/(file or "index.html")
        self.set_header("Content-Type",{"html":"text/html","css":"text/css","js":"text/javascript"}[selected.suffix[1:]]+"; charset=utf-8")
        self.finish(selected.read_bytes())


class Versions(Handler):
    async def get(self):
        vs=await self.call(self.store.recent)
        self.finish({"versions":[{k:v[k] for k in ("id","title","created","state")} for v in vs]})

    async def post(self):
        b=self.body()
        v=await self.call(create,self.store,b.get("title"),b.get("files"),b.get("source_url",""),b.get("sheets"),b.get("json_field",""),b.get("comparison_key",""),
                          industry_code=b.get("industry_code") or ("" if "industry_code" in b else None),
                          relative_paths=b.get("relative_paths"),domain=b.get("domain"),domain_description=b.get("domain_description",""))
        self.set_status(201); self.finish(v)


class Version(Handler):
    async def get(self,id):
        self.finish(await self.call(self.store.get,id))

    async def delete(self,id):
        await self.call(delete_version,self.store,id)
        self.finish({"deleted":id})


class VersionInput(Handler):
    async def put(self,id):
        b=self.body()
        v=await self.call(update_input,self.store,id,b.get("title"),b.get("files"),b.get("source_url",""),b.get("sheets"),b.get("json_field",""),b.get("comparison_key",""),
                          domain=b.get("domain"),domain_description=b.get("domain_description",""))
        self.finish(v)


class HistoryItem(Handler):
    async def delete(self,id,run_id):
        self.finish(await self.call(delete_history,self.store,id,run_id))


class Session(Handler):
    async def post(self,id,index):
        f=await self.call(item,self.store,id,int(index))
        if await self.call(self.store.blob_size,raw(id,f["name"]))==f["size"]:
            self.finish({"complete":True})
            return
        if self.store.cloud:
            origin=self.request.headers.get("Origin")
            url=await self.call(self.store.session,raw(id,f["name"]),f["size"],origin)
            self.finish({"url":url,"direct":True,"chunked":True,"chunk_size":32*1024*1024,"offset":0})
        else:
            offset=await self.call(self.store.partial_size,raw(id,f["name"]))
            self.finish({"url":f"/api/versions/{id}/files/{index}","direct":False,"chunked":True,"chunk_size":16*1024*1024,"offset":offset})


@tornado.web.stream_request_body
class Upload(Handler):
    async def prepare(self):
        self.upload=None
        await super().prepare()
        if self.store.cloud:
            raise tornado.web.HTTPError(405)
        id,index=self.path_args
        self.file=await self.call(item,self.store,id,int(index))
        self.received=0
        self.chunk=None
        cr=self.request.headers.get("Content-Range")
        if cr:
            m=re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",cr.strip())
            if not m:
                self.problem(400,"Content-Range không hợp lệ.")
            start,end,total=map(int,m.groups())
            if total!=self.file["size"] or not 0<=start<=end<total:
                self.problem(400,"Phạm vi chunk không khớp manifest.")
            self.chunk=(start,end-start+1,total)
        self.upload=tempfile.TemporaryFile()

    def data_received(self,chunk):
        self.received+=len(chunk)
        limit=self.chunk[1] if self.chunk else self.file["size"]
        if self.received>limit:
            raise tornado.web.HTTPError(413)
        self.upload.write(chunk)

    async def put(self,id,index):
        if self.chunk:
            start,expected,total=self.chunk
            if self.received!=expected:
                self.problem(400,"Kích thước chunk không khớp Content-Range.")
            self.upload.seek(0)
            complete=await self.call(self.store.put_chunk,raw(id,self.file["name"]),self.upload,start,expected,total)
            self.set_status(201 if complete else 200)
            self.finish({"complete":complete,"received":start+expected})
            return
        if self.received!=self.file["size"]:
            self.problem(400,"Kích thước tệp khác manifest.")
        self.upload.seek(0)
        await self.call(self.store.put,raw(id,self.file["name"]),self.upload)
        self.set_status(201); self.finish({})

    def on_finish(self):
        if getattr(self,"upload",None):
            self.upload.close()

    def on_connection_close(self):
        self.on_finish()


class Runs(Handler):
    async def post(self,id,kind):
        b=self.body()
        self.finish(await self.call(queue,self.store,id,kind,b.get("request_id"),b.get("form"),b.get("profile"),
                                    upload_seconds=b.get("upload_seconds")))


class Result(Handler):
    async def get(self,id,kind):
        v=await self.call(self.store.get,id)
        if kind in ("profile","latest"):
            key=v[kind]
        else:
            key=next((r["key"] for r in v["history"] if r["id"]==kind),None)
        if not key:
            raise tornado.web.HTTPError(404)
        data=await self.call(self.store.read_json,key)
        if "engine" in data and "manifest" in data and "industry_code" not in data:
            data.setdefault("storage_backend","gcs" if self.store.cloud else "local")
            data.update(preview(data))
        self.finish(data)


def application(store):
    base="/api/versions/"+ID
    return tornado.web.Application([(r"/",Static),(r"/(app\.js|style\.css)",Static),
        ("/api/versions",Versions),(base,Version),(base+"/input",VersionInput),
        (base+"/history/([0-9a-f]{32})",HistoryItem),(base+"/files/([0-9]+)/session",Session),
        (base+"/files/([0-9]+)",Upload),(base+"/runs/(profile|score)",Runs),
        (base+"/results/(profile|latest|[0-9a-f]{32})",Result)],store=store)


async def main():
    store=Store()
    if store.cloud and not os.environ.get("IAP_AUDIENCE"):
        raise RuntimeError("Set IAP_AUDIENCE for the team service.")
    port=int(os.getenv("PORT","8080"))
    srv=tornado.httpserver.HTTPServer(application(store),max_body_size=MAX_FILE,max_buffer_size=64*1024*1024,
                                     body_timeout=3600)
    srv.listen(port,address=os.getenv("HOST","127.0.0.1"))
    logging.warning("Trust Workspace listening on port %s",port)
    await asyncio.Event().wait()


if __name__=="__main__":
    asyncio.run(main())

