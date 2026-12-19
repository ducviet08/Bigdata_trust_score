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

from model import AUTOMATIC, MANUAL, METADATA_LABELS, WEIGHTS, evaluate, validate_new_rating_levels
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
        self.req(base+"/runs/profile",{"request_id":run, "upload_seconds":1.25})
        self.req(base+"/runs/profile",{"request_id":run})
        self.assertTrue(execute(self.store,v["id"],run))
        self.assertFalse(execute(self.store,v["id"],run))
        p=self.req(base+"/results/profile")
        self.assertEqual(p["performance"]["upload_seconds"], 1.25)
        self.assertIn("profile", p["performance"]["stage_seconds"])
        orders,items=p["tables"]
        self.assertEqual(orders["columns"][1]["suggested_type"],"text")
        self.assertEqual(orders["key_passed"],1)
        self.assertEqual(items["refs"][0]["passed"],1)
        self.assertIsNotNone(p["automatic"]["score"])
        self.assertTrue(p["automatic"]["complete"])
        self.assertEqual(set(p["automatic"]["dimensions"]),set(AUTOMATIC))
        self.assertEqual(set(p["manual_criteria"]),set(MANUAL))
        expected_shares={"healthcare":50,"finance":55,"public_data":60,"research":75,
                         "commerce":50,"iot":50,"other":55}
        self.assertEqual({key:d["automatic_share"] for key,d in p["domains"].items()},expected_shares)
        self.assertTrue(all(sum(d["weights"].values())==100 for d in p["domains"].values()))
        default_weights=dict(quality=30,lineage=10,provenance=10,freshness=10,security=10,
                             access=10,ownership=5,documentation=5,incidents=10)
        self.assertEqual(p["domains"]["other"]["weights"],default_weights)
        self.assertEqual(p["default_domain"]["automatic_share"],55)
        self.assertEqual(p["domains"]["healthcare"]["weights"],dict(zip(
            WEIGHTS,(25,10,10,10,15,15,5,5,5),strict=True)))
        self.assertEqual(p["domains"]["finance"]["weights"],dict(zip(
            WEIGHTS,(25,15,10,15,10,10,5,5,5),strict=True)))
        self.assertEqual(p["domains"]["commerce"]["weights"],dict(zip(
            WEIGHTS,(25,10,10,15,10,10,5,5,10),strict=True)))
        for key,vector in {
            "public_data":(25,10,20,15,5,5,10,5,5),
            "research":(30,15,20,5,5,5,5,10,5),
            "iot":(30,10,5,25,5,5,5,5,10),
            "other":(30,10,10,10,10,10,5,5,10),
        }.items():
            self.assertEqual(p["domains"][key]["weights"],dict(zip(WEIGHTS,vector,strict=True)))
        form={"domain":"other","domain_description":"Giáo dục","freshness":"static",
              "tables":{ORDERS:{"key":"@olist","required":["order_id"]},ITEMS:{"check_refs":True}}}
        handle=self.req(base)["profile"]
        def score(form):
            run=uid()
            self.req(base+"/runs/score",{"request_id":run,"form":form,"profile":handle})
            self.assertTrue(execute(self.store,v["id"],run))
            return self.req(base+"/results/"+run)
        first=score(form)
        self.assertEqual(first["weighting"]["domain"],"other")
        self.assertEqual(first["weighting"]["domain_description"],"Giáo dục")
        self.assertEqual(first["status"],"blocked")
        self.assertEqual(len(first["dataset"]["dimensions"]),9)
        self.assertIsNone(first["dataset"]["score"])
        self.assertEqual(first["manual"]["coverage"],0)
        form["ratings"]={key:100 for key in MANUAL}
        form["ratings"]["security"]=0
        form["ratings"]["quality"]=0
        second=score(form)
        self.assertGreater(second["dataset"]["coverage"],first["dataset"]["coverage"])
        self.assertEqual(second["status"],"blocked")
        self.assertEqual(second["manual"]["score"],77.78)
        self.assertNotIn("quality",second["evidence"]["ratings"])
        self.assertEqual(second["automatic"],first["automatic"])
        self.assertEqual(second["automatic"],p["automatic"])
        self.assertEqual(second["dataset"]["score"],round(second["automatic"]["score"]*.55+77.78*.45,2))
        self.assertTrue(second["comparison"]["comparable"])
        self.assertGreater(second["comparison"]["coverage_delta"],0)
        self.assertTrue(any(change["scope"] == "manual" and change["coverages"] == [0, 100]
                            for change in second["comparison"]["changes"]))
        self.assertEqual(len(self.req(base)["history"]),3)
        self.assertEqual(self.req(base+"/results/"+first["run"]),first)
        form["manual_weights"]={"freshness":75,"security":0,"access":25,"ownership":0,"incidents":0}
        form["label_ratings"]={key:dict.fromkeys(labels,50) for key,labels in METADATA_LABELS.items()}
        form["label_ratings"]["security"]["uniform_access"]=100
        form["label_ratings"]["access"]={"bucket_iam":0,"license":100}
        weighted=score(form)
        self.assertEqual(weighted["weighting"]["criteria"],default_weights)
        self.assertEqual(weighted["weighting"]["manual_share"],45)
        self.assertEqual(weighted["manual"]["score"],61.11)
        self.assertEqual(weighted["manual"]["coverage"],100)
        self.assertEqual(weighted["manual"]["dimensions"]["access"]["score"],50)
        self.assertEqual(weighted["dataset"]["score"],round(weighted["automatic"]["score"]*.55+61.11*.45,2))
        self.assertTrue(weighted["comparison"]["comparable"])
        self.assertEqual(weighted["evidence"]["manual_weights"],{key:default_weights[key] for key in MANUAL})
        self.assertEqual(weighted["automatic"],p["domain_automatic"])
        custom={**form,"domain":"other","domain_description":"Một lĩnh vực khác"}
        changed_context=score(custom)
        self.assertFalse(changed_context["comparison"]["comparable"])
        del form["label_ratings"]["access"]["license"]
        incomplete=score(form)
        self.assertEqual(incomplete["manual"]["dimensions"]["access"]["coverage"],50)
        self.assertEqual(incomplete["dataset"]["coverage"],95)
        self.assertIsNone(incomplete["dataset"]["score"])
        form["label_ratings"]["access"]["bucket_iam"]=25
        self.req(base+"/runs/score",{"request_id":uid(),"form":form,"profile":handle},400)
        del form["label_ratings"]
        form.update(domain="finance",ratings={key:100 for key in MANUAL})
        finance=score(form)
        self.assertEqual(finance["weighting"]["automatic_share"],55)
        self.assertEqual(finance["weighting"]["manual_share"],45)
        self.assertEqual(finance["weighting"]["criteria"]["lineage"],15)
        self.assertEqual(finance["evidence"]["manual_weights"]["access"],10)
        self.assertEqual(finance["dataset"]["score"],round(finance["automatic"]["score"]*.55+100*.45,2))
        self.assertFalse(finance["comparison"]["comparable"])
        form["label_ratings"]={key:dict.fromkeys(labels,50) for key,labels in METADATA_LABELS.items()}
        form["label_ratings"]["security"]["uniform_access"]=100
        form["label_ratings"]["access"]={"bucket_iam":0,"license":100}
        labeled=score(form)
        self.assertEqual(labeled["manual"]["dimensions"]["access"]["score"],50)
        self.assertEqual(labeled["manual"]["score"],61.11)
        active=labeled["automatic"]["dimensions"]["quality"]["rules"]
        by_label={}
        for rule in active:
            if not rule["na"]:
                by_label[rule["label"]]=by_label.get(rule["label"],0)+rule["weight"]
        self.assertGreater(len(by_label),2)
        self.assertEqual(set(by_label.values()),{1})
        del form["label_ratings"]["access"]["license"]
        pending=score(form)
        self.assertEqual(pending["manual"]["dimensions"]["access"]["coverage"],50)
        self.assertIsNone(pending["dataset"]["score"])
        form["label_ratings"]["access"]["unknown"]=40
        self.req(base+"/runs/score",{"request_id":uid(),"form":form,"profile":handle},400)
        form["domain"]="unknown"
        self.req(base+"/runs/score",{"request_id":uid(),"form":form,"profile":handle},400)
        self.req(base+"/runs/score",{"request_id":uid(),"form":form,"profile":"stale"},409)

    def test_invalid_manifest_and_request(self):
        self.req("/api/versions",{"title":"x","files":[{"name":"folder/x.csv","size":4}]},400)
        self.req("/api/versions",{"title":"x","files":[{"name":"x.csv","size":4},{"name":"X.csv","size":4}]},400)
        self.assertEqual(self.fetch("/api/versions",method="POST",body="{}").code,403)
        self.assertEqual(self.fetch("/").code,200)
        self.assertEqual(self.fetch("/app.js").code,200)
        self.assertEqual(self.fetch("/style.css").code,200)


class WorkerTests(unittest.TestCase):
    def test_nonstandard_ratings_can_only_be_reused_unchanged(self):
        saved = {"label_ratings": {"access": {"license": 80, "bucket_iam": 20}}}
        self.assertTrue(validate_new_rating_levels(saved["label_ratings"], saved))
        self.assertTrue(validate_new_rating_levels({"freshness": {"date_range": 40}},
                                                   {"ratings": {"freshness": 40}}))
        self.assertFalse(validate_new_rating_levels({"access": {"license": 75, "bucket_iam": 100}}, saved))
        for proposed in ({"access": {"license": 82}}, {"access": {"bucket_iam": 25}}):
            with self.assertRaises(ValueError):
                validate_new_rating_levels(proposed, saved)

    def test_foreign_key_failure_reduces_dataset_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            forms={"domain":"other","domain_description":"Kiểm thử",
                   "tables":{"person.csv":{"key":"person_id"},"events.csv":{"check_refs":True}}}
            def measure(folder, child, previous=None):
                folder.mkdir()
                a=folder/"person.csv"; b=folder/"events.csv"
                a.write_text("person_id\n001\n002\n")
                b.write_text(child)
                p=profile([a,b],folder,os.getenv("TEST_ENGINE","sqlite"),previous=previous)
                return p, dict(evaluate(p,forms), run=folder.name,
                               evidence={**forms, "purpose":"", "freshness":"unknown"})
            reference,good=measure(root/"a","person_id,event\n001,x\n002,y\n001,z\n")
            child="person_id,event\n001,x\n003,y\n001,z\n"
            cached,bad=measure(root/"b",child,reference)
            fresh,_=measure(root/"c",child)
            self.assertEqual([t["statistics_reused"] for t in cached["tables"]],[True,False])
            cached["tables"][0]["statistics_reused"]=False
            self.assertEqual(cached,fresh)
        self.assertEqual(good["automatic"]["coverage"],bad["automatic"]["coverage"])
        self.assertGreater(good["automatic"]["score"],bad["automatic"]["score"])
        comparison = compare(good, bad)
        self.assertTrue(comparison["comparable"])
        changes = comparison["changes"]
        self.assertTrue(any(item["scope"] == "table" and item["label"] == "events.csv" for item in changes))
        self.assertTrue(any(item["scope"] == "automatic" and item["scores"][1] < item["scores"][0]
                            for item in changes if None not in item["scores"]))

    def test_missing_and_mismatched_source_have_different_scores(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            path=root/"rows.csv"
            path.write_text("id\n1\n")
            data=profile([path],root,os.getenv("TEST_ENGINE","sqlite"))
            data.update(version="v",run="r",manifest=[{"sha256":"recorded"}],
                        source_verification={"url":"https://example.org/rows.csv"})
            form={"domain":"other","domain_description":"Kiểm thử","ratings":{key:100 for key in MANUAL}}
            missing=evaluate(data,form)
            self.assertIsNone(missing["dataset"]["score"])
            self.assertLess(missing["automatic"]["coverage"],100)
            data["tables"][0]["source_evidence"]={"expected_sha":"0"*64}
            mismatch=evaluate(data,form)
            self.assertEqual(mismatch["status"],"assessed")
            self.assertEqual(mismatch["automatic"]["coverage"],100)
            self.assertEqual(mismatch["automatic"]["dimensions"]["provenance"]["rules"][-1]["score"],0)
            self.assertEqual(mismatch["dataset"]["score"],round(mismatch["automatic"]["score"]*.55+45,2))

    def test_numeric_validity_and_unverified_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); p=root/"olist_order_payments_dataset.csv"
            p.write_text("payment_value\n20\n-1\ninvalid\n")
            data=profile([p],root,os.getenv("TEST_ENGINE","sqlite"))
            rule=data["tables"][0]["validity"][0]
            self.assertEqual((rule["passed"],rule["total"]),(1,3))
            with self.assertRaises(ValueError):
                evaluate(data,{"domain":"other","domain_description":"Kiểm thử","access":{"state":"pass","ref":""}})
            with self.assertRaises(ValueError):
                evaluate(data,{"domain":"other","domain_description":"Kiểm thử","minor":1,"open_minor":2})
        for ratings in ({"quality":101},{"quality":True},{"unknown":50}):
            with self.assertRaises(ValueError):
                evaluate(data,{"domain":"other","domain_description":"Kiểm thử","ratings":ratings})
        for form in ({"domain":"other"},{"domain":""},{"domain":"unknown"},
                     {"domain_description":"Không có domain"}):
            with self.assertRaises(ValueError):
                evaluate(data,form)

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
            ev=evaluate(data,{"domain":"other","domain_description":"Kiểm thử",
                              "tables":{"table.csv":{"key":"id","required":["x"]}}})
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

