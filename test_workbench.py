import base64, json, os, re, subprocess, sys, tempfile, time, unittest, urllib.request, urllib.error, hashlib
from pathlib import Path
from app import Store, ROOT
class WorkbenchTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.s=Store(self.tmp.name)
        self.p=self.s.read()["projects"][0]
    def tearDown(self):self.tmp.cleanup()
    def call(self,a,d):return self.s.action(a,{"project":self.p["id"],**d})
    def test_project_create(self):
        r=self.s.action("project_new",{"name":"虚构项目2","customer":"客户B","part":"B-002","family":"F","revision":"B"})
        p=self.s.getp(self.s.read(),r["project"]);self.assertEqual(p["family"],"F");self.assertEqual(len(p["checklist"]),23)
    def test_checklist(self):
        r=self.p["checklist"][0]
        with self.assertRaises(ValueError):self.call("check_update",{"id":r["id"],"state":"已人工确认","note":"演示"})
        self.call("check_add",{"title":"客户额外要求"})
        self.call("check_reorder",{"id":r["id"],"direction":1})
        p=self.s.getp(self.s.read(),self.p["id"]);self.assertEqual(p["checklist"][1]["id"],r["id"]);self.assertEqual(len(p["checklist"]),24)
    def test_template_evidence_and_export(self):
        b=b"fictional template";content=base64.b64encode(b).decode()
        t=self.s.action("template_add",{"title":"控制计划","customer":"示例客户","version":"A","filename":"test.xlsx","content":content})["template"]
        with self.assertRaises(ValueError):self.s.action("template_add",{"title":"控制计划","customer":"示例客户","version":"A","filename":"test.xlsx","content":content})
        x=next(x for x in self.p["checklist"] if x["title"]=="控制计划")
        self.call("check_update",{"id":x["id"],"template":t})
        self.call("evidence_add",{"id":x["id"],"filename":"mock.txt","content":base64.b64encode(b"fictional evidence").decode()})
        self.call("check_update",{"id":x["id"],"state":"已人工确认","note":"仅演示"})
        e=self.call("export",{});e2=self.call("export",{})
        self.assertNotEqual(e["folder"],e2["folder"])
        f=Path(e["folder"]);self.assertEqual(list(f.glob("*/未填充模板_test.xlsx"))[0].read_bytes(),b)
        self.assertTrue((f/"阅读说明.txt").exists())
        self.assertTrue(list(f.glob("*/关联特性_草稿.csv")))
    def test_change(self):
        c=self.p["characteristics"][0]
        d={"character":c["id"],"field":"spec","value":"Ø8.1 ±0.1"}
        v=self.call("change_preview",d);self.assertEqual(v["old"],c["spec"]);self.assertEqual(len(v["links"]),4)
        with self.assertRaises(ValueError):self.call("change_apply",{**d,"reason":"对照","operator":"测试","expected_old":v["old"],"confirmed":False})
        self.call("change_apply",{**d,"reason":"脱敏演示","operator":"测试","expected_old":v["old"],"confirmed":True})
        p=self.s.getp(self.s.read(),self.p["id"]);self.assertEqual(p["characteristics"][0]["spec"],d["value"]);self.assertEqual(len(p["changes"]),1)
        self.assertTrue(all(x["state"]=="待复核" for x in p["checklist"] if x["id"] in c["links"]))
        self.assertEqual(json.loads(next(self.s.snap.glob("*.json")).read_text())["characteristics"][0]["spec"],c["spec"])
        with self.assertRaises(ValueError):self.call("change_apply",{**d,"reason":"重试","operator":"测试","expected_old":v["old"],"confirmed":True})
    def test_http_entrypoint(self):
        proc=subprocess.Popen([sys.executable,str(ROOT/"app.py"),"--no-browser","--data-dir",self.tmp.name],stdout=subprocess.PIPE,text=True)
        try:
            url=proc.stdout.readline().strip();self.assertTrue(url.startswith("http://127.0.0.1:"))
            html=urllib.request.urlopen(url,timeout=5).read().decode()
            token=re.search(r"const TOKEN='([^']+)'",html).group(1)
            def request(path,data=None,tok=token):
                req=urllib.request.Request(url+path,data=json.dumps(data).encode() if data is not None else None,headers={"X-Local-Token":tok,"Content-Type":"application/json"})
                return json.loads(urllib.request.urlopen(req,timeout=5).read())
            self.assertEqual(len(request("api/state")["projects"]),1)
            with self.assertRaises(urllib.error.HTTPError):request("api/state",tok="")
            r=request("api/project_new",{"customer":"HTTP测试","part":"P-100","name":"HTTP","family":"F"})
            self.assertTrue(r["ok"])
            self.assertEqual(len(request("api/state")["projects"]),2)
            request("api/quit",{});proc.wait(timeout=5)
        finally:
            if proc.poll() is None:proc.terminate();proc.wait()
            proc.stdout.close()
if __name__=="__main__":unittest.main(verbosity=2)
