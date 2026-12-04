import io
import json
import os
import tempfile
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from tornado.testing import AsyncHTTPTestCase

from model import evaluate
from profiling import expand, profile
from server import application
from storage import Store
from workflow import Conflict, compare, create, execute, queue, raw, uid

ORDERS="olist_orders_dataset.csv"
ITEMS="olist_order_items_dataset.csv"
DATA={ORDERS:b"order_id,customer_zip_code_prefix\nA,01234\nA,01234\nB,00101\n",
      ITEMS:b"order_id,order_item_id,product_id\nA,1,P\nC,1,Q\n"}


class ApiTests(AsyncHTTPTestCase):
    def get_app(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env=patch.dict(os.environ,PROFILE_ENGINE=os.environ.get("TEST_ENGINE","sqlite"))
        self.env.start();self.addCleanup(self.env.stop)
        self.store=Store(self.tmp.name)
        return application(self.store)

    def req(self,path,payload=None,code=200):
        r=self.fetch(path,method="POST" if payload is not None else "GET",
                     headers={"X-Trust-Client":"workspace"},
                     body=json.dumps(payload) if payload is not None else None)
        self.assertEqual(r.code,code,r.body)
        return json.loads(r.body)

    def test_end_to_end_zip_and_rescore(self):
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,"w") as z:
            for name,data in DATA.items():
                z.writestr(name,data)
        body=buffer.getvalue()
        v=self.req("/api/versions",{"title":"Olist","files":[{"name":"Olist.zip","size":len(body)}]},201)
        base="/api/versions/"+v["id"]
        self.req(base+"/runs/profile",{"request_id":uid()},409)
        self.assertFalse(self.req(base+"/files/0/session",{})["direct"])
        put=self.fetch(base+"/files/0",method="PUT",body=body,headers={"X-Trust-Client":"workspace"})
        self.assertEqual(put.code,201,put.body)
        self.assertTrue(self.req(base+"/files/0/session",{})["complete"])
        run=uid()
        self.req(base+"/runs/profile",{"request_id":run})
        self.req(base+"/runs/profile",{"request_id":run})
        self.assertTrue(execute(self.store,v["id"],run))
        self.assertFalse(execute(self.store,v["id"],run))
        p=self.req(base+"/results/profile")
        orders,items=p["tables"]
        self.assertEqual(orders["columns"][1]["suggested_type"],"text")
        self.assertEqual(orders["key_passed"],1)
        self.assertEqual(items["refs"][0]["passed"],1)
        form={"freshness":"static","tables":{ORDERS:{"key":"@olist","required":["order_id"]},ITEMS:{"check_refs":True}}}
        handle=self.req(base)["profile"]
        def score(form):
            run=uid()
            self.req(base+"/runs/score",{"request_id":run,"form":form,"profile":handle})
            self.assertTrue(execute(self.store,v["id"],run))
            return self.req(base+"/results/"+run)
        first=score(form)
        self.assertEqual(first["status"],"blocked")
        self.assertEqual(len(first["dataset"]["dimensions"]),9)
        self.assertIsNone(first["dataset"]["dimensions"]["freshness"]["coverage"])
        form["security"]={"state":"fail","ref":"audit 001"}
        second=score(form)
        self.assertGreater(second["dataset"]["coverage"],first["dataset"]["coverage"])
        self.assertLess(second["dataset"]["score"],first["dataset"]["score"])
        self.assertEqual(second["dataset"]["verified_coverage"],first["dataset"]["verified_coverage"])
        self.assertEqual(second["dataset"]["verified_score"],first["dataset"]["verified_score"])
        self.assertTrue(second["comparison"]["comparable"])
        self.assertGreater(second["comparison"]["coverage_delta"],0)
        self.assertEqual(len(self.req(base)["history"]),3)
        self.assertEqual(self.req(base+"/results/"+first["run"]),first)
        self.req(base+"/runs/score",{"request_id":uid(),"form":form,"profile":"stale"},409)

    def test_invalid_manifest_and_request(self):
        self.req("/api/versions",{"title":"x","files":[{"name":"folder/x.csv","size":4}]},400)
        self.req("/api/versions",{"title":"x","files":[{"name":"x.csv","size":4},{"name":"X.csv","size":4}]},400)
        self.assertEqual(self.fetch("/api/versions",method="POST",body="{}").code,403)
        self.assertEqual(self.fetch("/").code,200)
        self.assertEqual(self.fetch("/app.js").code,200)
        self.assertEqual(self.fetch("/style.css").code,200)


class WorkerTests(unittest.TestCase):
    def test_foreign_key_failure_reduces_dataset_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            forms={"tables":{"person.csv":{"key":"person_id"},"events.csv":{"check_refs":True}}}
            def measure(folder, child):
                folder.mkdir()
                a=folder/"person.csv"; b=folder/"events.csv"
                a.write_text("person_id\n001\n002\n")
                b.write_text(child)
                p=profile([a,b],folder,os.getenv("TEST_ENGINE","sqlite"))
                return evaluate(p,forms)
            good=measure(root/"a","person_id,event\n001,x\n002,y\n001,z\n")
            bad=measure(root/"b","person_id,event\n001,x\n003,y\n001,z\n")
            self.assertEqual(good["dataset"]["coverage"],bad["dataset"]["coverage"])
            self.assertGreater(good["dataset"]["score"],bad["dataset"]["score"])

    def test_numeric_validity_and_unverified_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); p=root/"olist_order_payments_dataset.csv"
            p.write_text("payment_value\n20\n-1\ninvalid\n")
            data=profile([p],root,os.getenv("TEST_ENGINE","sqlite"))
            rule=data["tables"][0]["validity"][0]
            self.assertEqual((rule["passed"],rule["total"]),(1,3))
            with self.assertRaises(ValueError):
                evaluate(data,{"access":{"state":"pass","ref":""}})
            with self.assertRaises(ValueError):
                evaluate(data,{"minor":1,"open_minor":2})

    def test_bad_zip_is_rejected_and_raw_is_preserved(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); z=root/"bad.zip"
            with zipfile.ZipFile(z,"w") as archive:
                archive.writestr("../outside.csv","a,b\n1,2")
            store=Store(root/"state")
            v=create(store,"bad",[{"name":"bad.zip","size":z.stat().st_size}])
            with z.open("rb") as f:
                store.put(raw(v["id"],"bad.zip"),f)
            run=uid(); queue(store,v["id"],"profile",run)
            self.assertFalse(execute(store,v["id"],run))
            self.assertEqual(store.get(v["id"])["state"],"failed")
            self.assertFalse((root/"outside.csv").exists())
            self.assertEqual(store.blob_size(raw(v["id"],"bad.zip")),z.stat().st_size)

    def test_empty_and_duplicates(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            p=root/"table.csv"; p.write_text("id,x\n",encoding="utf-8")
            data=profile([p],root,os.getenv("TEST_ENGINE","sqlite"))
            ev=evaluate(data,{"tables":{"table.csv":{"key":"id","required":["x"]}}})
            self.assertIsNone(ev["tables"]["table.csv"]["dimensions"]["quality"]["score"])

    def test_immutable_upload_and_concurrent_queue(self):
        with tempfile.TemporaryDirectory() as t:
            store=Store(t); v=create(store,"one",[{"name":"x.csv","size":4}])
            k=raw(v["id"],"x.csv");store.put(k,io.BytesIO(b"x\n1\n"))
            with self.assertRaises(FileExistsError):
                store.put(k,io.BytesIO(b"x\n2\n"))
            def submit(_):
                try:
                    queue(store,v["id"],"profile",uid())
                    return True
                except Conflict:
                    return False
            with ThreadPoolExecutor(max_workers=4) as pool:
                self.assertEqual(sum(pool.map(submit,range(4))),1)


if __name__=="__main__":
    unittest.main()

