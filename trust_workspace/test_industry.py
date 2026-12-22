import csv
import tempfile
import unittest
from pathlib import Path
from fractions import Fraction

from formats import prepare
from industry import PROFILES, aggregate, counts
from retail import assess, mapping, evidence_metrics
from workflow import create


class IndustryTests(unittest.TestCase):
    def test_profiles(self):
        for industry, code, expected in [
            ("BL","N1",91.30),("TC","N2",94.51),("SX","N3",92.54),
            ("VC","N5",91.74),("YT","N6",94.74),("GD","N7",93.55)]:
            profile=PROFILES[industry]
            measurements={key:counts(1,1) for key in profile}
            full=aggregate(industry,measurements)
            self.assertEqual((full["coverage"],full["published_score"]),(100,100))
            self.assertIsNone(aggregate(industry,{})["observed_dts"])
            _,a,b,_=profile[code]
            measurements[code]=dict(x=Fraction(a+b,2),c=1)
            self.assertEqual(aggregate(industry,measurements)["observed_dts"],expected)
            del measurements[code]
            self.assertIsNone(aggregate(industry,measurements)["published_score"])

    def test_thresholds_and_priority(self):
        for value,expected in [(75,"REVIEW"),(90,"PASS"),(Fraction(89999,1000),"REVIEW"),(74,"FAIL")]:
            m={k:dict(x=a+(b-a)*Fraction(value,100),c=1) for k,(_,a,b,_) in PROFILES["BL"].items()}
            self.assertEqual(aggregate("BL",m)["final_status"],expected)
        self.assertEqual(aggregate("BL",m,critical=["Q5"],errors=["Q2"])["final_status"],"CRITICAL")
        self.assertEqual(aggregate("BL",{},errors=["Q2"])["final_status"],"ERROR")
        self.assertEqual(counts(4,3)["c"],Fraction(3,4))
        self.assertEqual(counts(4,3,1)["x"],75)

    def test_evidence(self):
        item=dict(issuer="demo",ref="registry",snapshot_id="test",
                  valid_from="1970-01-01T00:00:00Z",valid_to="1970-01-03T00:00:00Z",
                  collected_at="1970-01-01T01:00:00Z",complete_through="1970-01-01T00:00:00Z")
        fields=dict(source_id="S",issuer="demo",export_id="E")
        item.update(expected=dict.fromkeys("abcd",fields),records=dict.fromkeys("abc",fields))
        data={"F3":item,"P1":item}
        result=evidence_metrics(data,"test",108000)
        self.assertEqual(result["F3"]["x"],75)
        self.assertEqual(result["P1"]["c"],Fraction(3,4))
        self.assertEqual(evidence_metrics(data,"other",108000),{})
        self.assertEqual(evidence_metrics(data,"test",0),{})
        self.assertEqual(evidence_metrics(data,"test",172800),{})
        item["records"]["d"]=dict(fields,issuer="other")
        self.assertEqual(evidence_metrics(data,"test",108000)["P1"]["x"],75)

    def test_upload(self):
        for code,error in [("","INDUSTRY_REQUIRED"),(["BL"],"INVALID_INDUSTRY"),("XXX","INVALID_INDUSTRY"),("BL","FILES_REQUIRED")]:
            with self.assertRaisesRegex(ValueError,error):
                create(None,"demo",[],industry_code=code)
        self.assertEqual(mapping("a",["org_id","txn_id","amount","posted_at"],"TC",{})["role"],"unknown")

    def test_industry_change_creates_separate_snapshot(self):
        from storage import Store
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp))
            files=[dict(name="grades.csv",size=22)]
            before=create(store,"Example",files,industry_code="BL")
            after=create(store,"Example",files,industry_code="GD")
            self.assertNotEqual(before["id"],after["id"])
            self.assertEqual(store.get(before["id"])["industry_code"],"BL")
            columns=["student_id","class_id","attempt","exam"]
            self.assertEqual(mapping("grades",columns,"BL",{})["role"],"outside")
            self.assertEqual(mapping("grades",columns,"GD",{})["role"],"grades")

    def test_standard(self):
        m=dict(Q2=counts(700,699,1),Q4=counts(200,199,1),Q5=counts(100,99,1),N1=counts(100,99,1))
        for extra,score,coverage in [({},86.86,54.78),({"Q7":counts(99,98,1)},86.06,61.74),
                (dict(F3=dict(x=75,c=1),A1=counts(50,49,1),P1=counts(4,4),
                      L2=counts(10,9,1),D1=counts(7,6,1),O1=counts(4,3,1)),80.63,100)]:
            m.update(extra)
            r=aggregate("BL",m,critical=["Q5"])
            self.assertEqual((r["observed_dts"],r["coverage"],r["final_status"]),(score,coverage,"CRITICAL"))


class RetailTests(unittest.TestCase):
    def check_case(self, case):
        import openpyxl
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            header=["Đơn","Dòng","SKU","SL","Đơn giá","Thành tiền","currency"]
            first=["DH1",1,"SP1",2,100,200,"VND"]
            if case==4:
                header.append("total")
                first.append(200)
            with (root/"a.csv").open("w",encoding="utf8",newline="") as f:
                csv.writer(f).writerows([header,first,["DH1",2,"SP2",1,80,80,"VND"]+([80] if case==4 else [])])
            wb=openpyxl.Workbook()
            wb.active.append(header[:7])
            wb.active.append(["DH2",1,"SP1",3,100,300,"VND"])
            wb.active.append(["DH3",1,"SP3",1,50,50,"VND"])
            if case==3:
                wb.active.append(first)
            wb.save(root/"b.xlsx")
            if case!=2:
                (root/"products.csv").write_text("product_id\nSP1\nSP2\n")
            if case==7:
                (root/"products.csv").write_text("product_id\nSP1\nSP1\nSP2\n")
            if case==6:
                (root/"grades.csv").write_text("student_id,class_id,attempt,exam\n1,A,1,8\n")
            files=sorted(root.iterdir(),reverse=case==5)
            prepared=prepare(files,root/"tables",native_duckdb=True)
            options={}
            return assess(prepared,root,dict(industry_code="BL",dataset="test",id="1"),options,0)

    def test_ambiguous_parent(self):
        q7=self.check_case(7)["criteria"]["Q7"]
        self.assertEqual((q7["P"],q7["B"],q7["U"]),(1,1,2))

    def test_BL01_to_BL06(self):
        for case in (1,2,3,4,5,6):
            with self.subTest(case=case):
                r=self.check_case(case)
                self.assertIsNone(r["published_score"])
                if case==3:
                    self.assertEqual(r["final_status"],"CRITICAL")
                    self.assertEqual(r["criteria"]["Q5"]["raw_score"],80)
                elif case==4:
                    self.assertIsNone(r["criteria"]["N1"]["value"])
                    self.assertEqual(r["criteria"]["Q5"]["value"],100)
                else:
                    self.assertEqual(r["final_status"],"INSUFFICIENT_EVIDENCE")
                    expected=(54.78,100) if case==2 else (61.74,88.73)
                    self.assertEqual((r["coverage"],r["observed_dts"]),expected)
