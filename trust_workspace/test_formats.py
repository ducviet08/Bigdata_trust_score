import importlib.util
import csv
import io
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from formats import prepare
from model import evaluate
from profiling import expand,profile
from sources import validate_url,verify
from storage import Store
from workflow import create,delete_history,delete_version,execute,queue,raw,uid,update_input


class FormatTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)

    def test_zip_sources_and_no_link(self):
        store=Store(self.root/"store")
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:
            z.writestr("codes.tsv","id\tcode\n1\t001\n")
            z.writestr("records.jsonl",'{"id":"1","name":"one"}\n{"id":"2","extra":3}\n')
            z.writestr("array.json",'{"items":[{"x":5}]}')
            z.writestr("README.md", "# Dataset documentation\n")
        data=b.getvalue()
        v=create(store,"mixed",[dict(name="all.zip",size=len(data))],json_field="items")
        store.put(raw(v["id"],"all.zip"),io.BytesIO(data)); run=uid()
        queue(store,v["id"],"profile",run)
        with patch.dict(os.environ,PROFILE_ENGINE=os.getenv("TEST_ENGINE","sqlite")):
            self.assertTrue(execute(store,v["id"],run))
        p=store.read_json(store.get(v["id"])["profile"])
        self.assertEqual([t["rows"] for t in p["tables"]],[1,2,1])
        self.assertEqual(p["source_verification"]["state"],"no_source")
        self.assertEqual(p["documentation_files"],[{"name":"README.md","archive":"all.zip"}])
        other={"domain":"other","domain_description":"Giáo dục"}
        result=evaluate(p,other)
        self.assertEqual(len(result["tables"]),3)
        self.assertEqual(result["automatic"]["dimensions"]["documentation"]["score"],100)
        p["documentation_files"]=[]
        self.assertEqual(evaluate(p,other)["automatic"]["dimensions"]["documentation"]["score"],50)

    def test_direct_reference_and_equivalence(self):
        t=self.root/"orders.tsv";t.write_text("id\tcode\n2\t002\n1\t001\n")
        local=prepare([t],self.root/"local")
        def grab(url,path,allowed,limit):
            path.write_text("code,id\n001,1\n002,2\n")
        with patch("sources.download",side_effect=grab):
            result=verify("https://raw.githubusercontent.com/test/orders.csv",local,self.root/"ref","id")
        r=result["files"][0]
        self.assertEqual((r["status"],r["table_comparison"]),("different","equivalent"))

    def test_unavailable_source_keeps_profile(self):
        with patch("sources.download",side_effect=TimeoutError):
            r=verify("https://raw.githubusercontent.com/test/a.csv",[],self.root/"ref")
        self.assertEqual(r["state"],"unavailable")
        self.assertEqual(verify("https://example.org/card",[],self.root/"card")["state"],"reference_only")

    def test_kaggle_metadata_and_matched_hash(self):
        t=self.root/"x.csv";t.write_bytes(b"key\n001\n")
        local=prepare([t],self.root/"local")
        def grab(url,path,allowed,limit):
            if "/view/" in url:
                path.write_text(json.dumps(dict(currentVersionNumber=4,title="Example")))
            else:
                self.assertIn("datasetVersionNumber=4",url)
                with zipfile.ZipFile(path,"w") as z:
                    z.write(t,t.name)
        with patch("sources.download",side_effect=grab):
            r=verify("https://www.kaggle.com/datasets/test/example",local,self.root/"ref")
        self.assertEqual(r["files"][0]["status"],"matched")
        self.assertEqual(r["metadata"]["version"],4)

    def test_invalid_inputs(self):
        for url in ("file:///tmp/x","https://user@host/a","https://example.org:8080/data"):
            with self.assertRaises(ValueError):
                validate_url(url)
        p=self.root/"bad.json";p.write_text('[{"nested":[1]}]')
        prepared=prepare([p],self.root/"nested_json")
        with prepared[0][0].open(encoding="utf-8",newline="") as stream:
            self.assertEqual(list(csv.reader(stream)),[["nested"],["[1]"]])
        jl=self.root/"bad.jsonl";jl.write_text('{"a":1}\n{bad}\n')
        with self.assertRaises(ValueError) as ctx2:
            prepare([jl],self.root/"bad_jl")
        self.assertIn("dòng 2",str(ctx2.exception))
        zpath=self.root/"nested.zip"
        with zipfile.ZipFile(zpath,"w") as z:
            z.writestr("sub/a.csv","id\n1\n")
        with self.assertRaises(ValueError) as ctx3:
            expand([zpath],self.root/"exp")
        self.assertIn("sub/a.csv",str(ctx3.exception))

    def test_nested_jsonl_flattens_objects_preserves_arrays_and_profiles(self):
        path=self.root/"people.jsonl"
        path.write_text(
            '{"id":"001","address":{"city":"Hà Nội","postal":{"code":"10000"}},"tags":["a","b"]}\n'
            '{"id":"002","address":{"city":"Huế"},"tags":[]}\n'
            '{"id":"003","tags":[{"name":"c"}]}\n',encoding="utf-8")
        work=self.root/"profile";work.mkdir()
        result=profile([path],work,engine=os.getenv("TEST_ENGINE","sqlite"))
        table=result["tables"][0]
        self.assertEqual(table["rows"],3)
        names=[column["name"] for column in table["columns"]]
        self.assertEqual(names,["id","address.city","address.postal.code","tags"])
        prepared=prepare([path],self.root/"prepared")
        with prepared[0][0].open(encoding="utf-8",newline="") as stream:
            rows=list(csv.reader(stream))
        self.assertEqual(rows[1][3],'["a","b"]')
        self.assertEqual(rows[3][3],'[{"name":"c"}]')

    def test_nested_json_array_uses_same_flattening(self):
        path=self.root/"people.json"
        path.write_text('[{"id":1,"address":{"city":"Đà Nẵng"}}]',encoding="utf-8")
        work=self.root/"profile_array";work.mkdir()
        result=profile([path],work,engine=os.getenv("TEST_ENGINE","sqlite"))
        self.assertEqual(result["tables"][0]["rows"],1)
        self.assertEqual([c["name"] for c in result["tables"][0]["columns"]],["id","address.city"])

    @unittest.skipUnless(importlib.util.find_spec("openpyxl"),"requires openpyxl")
    def test_excel_selection(self):
        from openpyxl import Workbook
        wb=Workbook();wb.active.title="First";wb.active.append(["x"]);wb.active.append([1])
        wb.create_sheet("Second").append(["y"])
        src=self.root/"demo.xlsx";wb.save(src);wb.close()
        p=prepare([src],self.root/"sheets",["First"])
        self.assertEqual(len(p),1);self.assertEqual(p[0][3],"First")
        self.assertIn("1",p[0][0].read_text())

    @unittest.skipUnless(importlib.util.find_spec("duckdb"), "requires duckdb")
    def test_json_parquet_preserves_duckdb_statistics(self):
        path = self.root / "people.jsonl"
        path.write_text(
            '{"id":"001","address":{"city":"Huế"},"tags":["a"],"active":true}\n'
            '{"id":"002","address":{"city":""},"tags":[],"active":false}\n'
            '{"id":"002","address":{"city":null},"tags":[],"active":false}\n', encoding="utf-8")
        results = []
        for mode in ("csv", "parquet"):
            work = self.root / mode
            prepared = prepare([path], work, native_duckdb=True, json_parquet=mode=="parquet")
            self.assertEqual(prepared[0][0].suffix, "." + mode)
            report = profile([path], work, "duckdb", prepared=prepared)
            results.append({key: value for key, value in report["tables"][0].items() if key != "reader"})
        self.assertEqual(*results)

    @unittest.skipUnless(importlib.util.find_spec("duckdb"),"requires duckdb")
    def test_parquet(self):
        import duckdb
        path=self.root/"data.parquet"
        with duckdb.connect() as db:
            db.execute("COPY (SELECT '001' AS id) TO ? (FORMAT PARQUET)",[str(path)])
        p=profile([path],self.root,"duckdb")["tables"][0]
        self.assertEqual((p["name"],p["rows"]),("data.parquet",1))

    def test_update_input_and_delete_history_and_version(self):
        store=Store(self.root/"store_ops")
        bad=b"id,id\n1,2\n"
        v=create(store,"bad_data",[dict(name="a.csv",size=len(bad))])
        store.put(raw(v["id"],"a.csv"),io.BytesIO(bad))
        run1=uid()
        queue(store,v["id"],"profile",run1)
        with patch.dict(os.environ,PROFILE_ENGINE="sqlite"):
            self.assertFalse(execute(store,v["id"],run1))
        self.assertEqual(store.get(v["id"])["state"],"failed")
        good=b"id,val\n1,10\n"
        v=update_input(store,v["id"],"fixed_data",[dict(name="b.csv",size=len(good))])
        self.assertEqual(v["state"],"uploading")
        self.assertIsNone(store.blob_size(raw(v["id"],"a.csv")))
        store.put(raw(v["id"],"b.csv"),io.BytesIO(good))
        run2=uid()
        queue(store,v["id"],"profile",run2)
        with patch.dict(os.environ,PROFILE_ENGINE="sqlite"):
            self.assertTrue(execute(store,v["id"],run2))
        run3=uid()
        queue(store,v["id"],"score",run3,{"domain":"other","domain_description":"Kiểm thử"},
              store.get(v["id"])["profile"])
        self.assertTrue(execute(store,v["id"],run3))
        v=store.get(v["id"])
        self.assertEqual(len(v["history"]),2)
        score_key=v["latest"]
        v=delete_history(store,v["id"],run3)
        self.assertEqual(len(v["history"]),1)
        self.assertIsNone(v["latest"])
        self.assertIsNone(store.blob_size(score_key))
        delete_version(store,v["id"])
        with self.assertRaises(KeyError):
            store.get(v["id"])
        self.assertIsNone(store.blob_size(raw(v["id"],"b.csv")))

