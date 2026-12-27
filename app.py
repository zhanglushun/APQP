"""APQP local prototype. Python 3.10+, stdlib only; binds loopback."""
from __future__ import annotations
import argparse, base64, csv, hashlib, json, mimetypes, os, re, secrets, shutil, threading, time, uuid, webbrowser
from datetime import datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse
from threading import RLock
ROOT=Path(__file__).resolve().parent
NAMES=["客户提交清单 / Check List","设计记录 / 图纸","工程变更文件","客户工程批准","DFMEA（适用时）","过程流程图","PFMEA","控制计划","测量系统分析 MSA","全尺寸检验报告","材料及性能试验报告","初始过程研究 SPC","实验室资质","外观批准报告（适用时）","样品","标准样件","检具 / 检测辅助装置","客户特殊要求","零件提交保证书 PSW","作业指导书","检验指导书","试验计划 DVP&R","来料检验及供应商资料"]
def now(): return datetime.now().astimezone().isoformat(timespec="seconds")
def uid(): return uuid.uuid4().hex
def safe(s): return re.sub(r'[<>:"/\\|?*\x00-\x1f]',"_",str(s)).strip(" .")[:100] or "未命名"
def default_project(name="示例项目（虚构）", part="DEMO-001", customer="示例客户",family="卡箍家族"):
    return {"id":uid(),"name":name,"part":part,"customer":customer,"family":family,"revision":"A","material":"示例材料","operator":"","created":now(),"checklist":[{"id":uid(),"title":n,"required":True,"state":"待准备","template":None,"evidence":[],"note":""} for n in NAMES],"characteristics":[],"changes":[],"exports":[]}
def initial():
    p=default_project()
    p["characteristics"]=[
       {"id":uid(),"code":"D01","process":"OP20 装配","name":"孔径","spec":"Ø8.0 ±0.1 mm","special":"SC","method":"塞规（示例）","frequency":"每批（示例）","source":"虚构图纸 A / 气泡1","links":[x["id"] for x in p["checklist"] if x["title"] in ["PFMEA","控制计划","全尺寸检验报告","检验指导书"]]},
       {"id":uid(),"code":"D02","process":"OP20 装配","name":"刻字","spec":"按图纸（示例）","special":"","method":"目视（示例）","frequency":"按批准要求","source":"虚构图纸 A / 气泡2","links":[x["id"] for x in p["checklist"] if x["title"] in ["PFMEA","控制计划","作业指导书","检验指导书"]]}]
    return {"schema":1,"projects":[p],"templates":[],"files":{}}
class Store:
    def __init__(self, directory):
        self.root=Path(directory).resolve(); self.root.mkdir(parents=True,exist_ok=True)
        self.blobs=self.root/"files";self.blobs.mkdir(exist_ok=True)
        self.out=self.root/"exports";self.out.mkdir(exist_ok=True)
        self.snap=self.root/"history";self.snap.mkdir(exist_ok=True)
        self.path=self.root/"state.json"; self.lock=RLock()
        if not self.path.exists(): self._write(initial())
    def _write(self,s):
        tmp=self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding="utf-8")
        os.replace(tmp,self.path)
    def read(self): return json.loads(self.path.read_text(encoding="utf-8"))
    def get(self,s,id):
        return next((p for p in s["projects"] if p["id"]==id),None)
    def getp(self,s,id):
        p=self.get(s,id)
        if p is None: raise ValueError("项目不存在")
        return p
    def add_file(self,s,name,content,kind):
        b=base64.b64decode(content,validate=True)
        if len(b)>30*1024*1024: raise ValueError("初版单文件限制30 MB")
        digest=hashlib.sha256(b).hexdigest(); f=self.blobs/digest
        if not f.exists(): f.write_bytes(b)
        id=uid(); record={"id":id,"name":safe(name),"size":len(b),"sha256":digest,"kind":kind,"added":now()}
        s["files"][id]=record;return id
    def change_preview(self,p,cid,field,value):
        c=next((c for c in p["characteristics"] if c["id"]==cid),None)
        if not c or field not in ("spec","name","special","method","frequency","source","process","code"): raise ValueError("无效特性或字段")
        doc=[{"id":x["id"],"title":x["title"]} for x in p["checklist"] if x["id"] in c["links"]]
        return {"old":c[field],"new":value,"links":doc,"code":c["code"]}
    def action(self,a,d):
        with self.lock:
            s=self.read()
            if a=="project_new":
                if not d.get("part","").strip() or not d.get("customer","").strip():raise ValueError("客户和料号不能为空")
                p=default_project(d.get("name") or d["part"],d["part"],d["customer"],d.get("family",""))
                p["revision"]=d.get("revision","A");p["material"]=d.get("material","");p["operator"]=d.get("operator","")
                s["projects"].append(p);result={"project":p["id"]}
            elif a=="template_add":
                if not d.get("title") or not d.get("version"):raise ValueError("填写模板名称、版本")
                if any(t["title"]==d["title"] and t["customer"]==d["customer"] and t["version"]==d["version"] for t in s["templates"]):raise ValueError("此模板版本已存在；请指定新版本")
                f=self.add_file(s,d["filename"],d["content"],"template")
                t={"id":uid(),"title":d["title"],"customer":d["customer"],"version":d["version"],"file":f,"created":now(),"mapping":"待配置"}
                s["templates"].append(t);result={"template":t["id"]}
            else:
                p=self.getp(s,d["project"]);result={}
                if a=="character_add":
                    if not d["code"].strip() or not d["name"].strip() or not d["spec"].strip():raise ValueError("填写特性编号、名称、规格")
                    if any(c["code"]==d["code"] for c in p["characteristics"]):raise ValueError("特性编号已存在")
                    c={k:str(d.get(k,"")) for k in ("code","name","spec","process","special","method","frequency","source")}
                    c.update(id=uid(),links=[x["id"] for x in p["checklist"] if x["id"] in d.get("links",[])])
                    p["characteristics"].append(c)
                    for x in p["checklist"]:
                        if x["id"] in c["links"]:x["state"]="待复核"
                elif a=="check_add":
                    if not d["title"].strip():raise ValueError("输入文件名称")
                    p["checklist"].append({"id":uid(),"title":d["title"],"required":True,"state":"待准备","template":None,"evidence":[],"note":""})
                elif a=="check_reorder":
                    i=next((i for i,x in enumerate(p["checklist"]) if x["id"]==d["id"]),None)
                    if i is None:raise ValueError("清单项不存在")
                    j=i+int(d.get("direction",0))
                    if j<0 or j>=len(p["checklist"]):raise ValueError("已到清单边界")
                    p["checklist"][i],p["checklist"][j]=p["checklist"][j],p["checklist"][i]
                elif a=="check_update":
                    x=next((x for x in p["checklist"] if x["id"]==d["id"]),None)
                    if not x:raise ValueError("清单项不存在")
                    state=d.get("state",x["state"])
                    if state not in ("待准备","待复核","已人工确认","不适用"):raise ValueError("无效状态")
                    note=d.get("note",x["note"])
                    if state=="已人工确认" and (not x["evidence"] or not note.strip()):raise ValueError("需关联证据并填写人工确认依据")
                    if state=="不适用" and not note.strip():raise ValueError("请记录不适用依据")
                    template=d.get("template",x["template"])
                    if template and not any(t["id"]==template and t["customer"] in ("通用",p["customer"]) for t in s["templates"]):raise ValueError("模板与客户不匹配")
                    x.update(state=state,note=note,template=template,required=bool(d.get("required",x["required"])))
                elif a=="evidence_add":
                    x=next((x for x in p["checklist"] if x["id"]==d["id"]),None)
                    if not x:raise ValueError("清单项不存在")
                    f=self.add_file(s,d["filename"],d["content"],"evidence")
                    x["evidence"].append(f);x["state"]="待复核"
                elif a=="change_preview":
                    return self.change_preview(p,d["character"],d["field"],d["value"])
                elif a=="change_apply":
                    v=self.change_preview(p,d["character"],d["field"],d["value"])
                    if d.get("expected_old")!=v["old"]:raise ValueError("原值已变化，请重新预览")
                    if not d.get("reason","").strip() or not d.get("operator","").strip() or d.get("confirmed") is not True:raise ValueError("填写变更人、原因并确认")
                    if v["old"]==v["new"]:raise ValueError("没有实际变更")
                    if d["field"] in ("code","name","spec") and not str(v["new"]).strip():raise ValueError("特性编号、名称和规格不能为空")
                    if d["field"]=="code" and any(c["id"]!=d["character"] and c["code"]==v["new"] for c in p["characteristics"]):raise ValueError("特性编号重复")
                    log={**v,"id":uid(),"time":now(),"reason":d["reason"],"operator":d["operator"],"field":d["field"],"character":d["character"]}
                    (self.snap/(log["id"]+".json")).write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding="utf-8")
                    c=next(c for c in p["characteristics"] if c["id"]==d["character"]);c[d["field"]]=v["new"]
                    ids={x["id"] for x in v["links"]}
                    for x in p["checklist"]:
                        if x["id"] in ids:x["state"]="待复核"
                    p["changes"].append(log)
                elif a=="export":
                    result=self.export(s,p)
                    p["exports"].append(result)
                else:raise ValueError("未知操作")
            self._write(s);return result
    def export(self,s,p):
        # Draft export only: do not rename evidence as approvals or stamp files.
        folder=self.out/(safe(p["part"])+"_"+safe(p["revision"])+"_"+datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uid()[:6]+"_草稿")
        folder.mkdir()
        (folder/"项目快照.json").write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding="utf-8")
        def writecsv(path,head,rows):
            with path.open("w",encoding="utf-8-sig",newline="") as f:
                g=csv.writer(f);g.writerow(head);g.writerows(rows)
        # Block spreadsheet formula execution from untrusted imported/user-entered strings.
        def val(x):
            s=str(x)
            return "'"+s if s.lstrip().startswith(("=","+","-","@")) else s
        writecsv(folder/"00_交付清单_草稿.csv",["序号","文件名称","必需","状态","模板","证据","备注"],[[i,val(x["title"]),x["required"],x["state"],x["template"] or "未关联",len(x["evidence"]),val(x["note"])] for i,x in enumerate(p["checklist"],1)])
        fields=["code","process","name","spec","special","method","frequency","source"]
        writecsv(folder/"特性主数据.csv",["编号","工序","特性","规格","特殊特性","检验方法","频次","来源"],[[val(c[f]) for f in fields] for c in p["characteristics"]])
        for i,x in enumerate(p["checklist"],1):
            sub=folder/(f"{i:02d}_"+safe(x["title"]));sub.mkdir()
            if x["template"]:
                t=next((t for t in s["templates"] if t["id"]==x["template"]),None)
                if t:
                    f=s["files"][t["file"]]
                    shutil.copyfile(self.blobs/f["sha256"],sub/("未填充模板_"+f["name"]))
            for j,fid in enumerate(x["evidence"],1):
                f=s["files"][fid];shutil.copyfile(self.blobs/f["sha256"],sub/(f"证据{j:02d}_"+f["name"]))
            chars=[c for c in p["characteristics"] if x["id"] in c["links"]]
            if chars:writecsv(sub/"关联特性_草稿.csv",["编号","工序","特性","规格","特殊特性","检验方法","频次","来源"],[[val(c[f]) for f in fields] for c in chars])
        missing=[x["title"] for x in p["checklist"] if x["required"] and x["state"] not in ("已人工确认","不适用")]
        (folder/"阅读说明.txt").write_text("框架试用版：此目录仅为草稿，不是批准的PPAP。\n未映射模板只复制原件；未执行OCR、PDF转换、签章或客户提交。\n待确认项目：\n"+"\n".join(missing),encoding="utf-8")
        return {"time":now(),"folder":str(folder),"missing":len(missing),"status":"草稿"}
def serve(store,port=0,open_browser=True):
    token=secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def sendb(self,data,typ="application/json; charset=utf-8",status=200,extra=None):
            self.send_response(status);self.send_header("Content-Type",typ);self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer")
            if extra:
                for k,v in extra.items(): self.send_header(k,v)
            self.end_headers();self.wfile.write(data)
        def js(self,data,status=200):self.sendb(json.dumps(data,ensure_ascii=False).encode(),status=status)
        def valid(self):
            return self.headers.get("Host")==f"127.0.0.1:{self.server.server_port}"
        def do_GET(self):
            if not self.valid():return self.js({"error":"Invalid host"},403)
            path=urlparse(self.path).path
            if path=="/":
                html=(ROOT/"index.html").read_text(encoding="utf-8").replace("__TOKEN__",token)
                return self.sendb(html.encode(),"text/html; charset=utf-8",extra={"Content-Security-Policy":"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; frame-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"})
            if path=="/api/state" and self.headers.get("X-Local-Token")==token:return self.js({**store.read(),"dataRoot":str(store.root)})
            if path.startswith("/file/"):
                fid=path.split("/")[-1]; f=store.read()["files"].get(fid)
                if f:
                    from urllib.parse import quote
                    return self.sendb((store.blobs/f["sha256"]).read_bytes(),"application/octet-stream",extra={"Content-Disposition":"attachment; filename*=UTF-8''"+quote(f["name"])})
            return self.js({"error":"Not found"},404)
        def do_POST(self):
            if not self.valid() or self.headers.get("X-Local-Token")!=token or self.headers.get("Origin") not in (None,f"http://127.0.0.1:{self.server.server_port}"):return self.js({"error":"来源未授权"},403)
            try:
                n=int(self.headers.get("Content-Length","0"))
                if n>45*1024*1024:return self.js({"error":"文件超过试用版限制"},413)
                d=json.loads(self.rfile.read(n)); a=self.path.removeprefix("/api/")
                if a=="quit":
                    self.js({"ok":True});threading.Thread(target=self.server.shutdown,daemon=True).start();return
                self.js({"ok":True,"result":store.action(a,d)})
            except Exception as e:self.js({"error":str(e)},400)
    httpd=ThreadingHTTPServer(("127.0.0.1",port),Handler)
    url=f"http://127.0.0.1:{httpd.server_port}/"
    if open_browser: threading.Timer(.3,lambda:webbrowser.open(url)).start()
    print(url,flush=True);httpd.serve_forever()
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--data-dir",default=str(ROOT/"data"));p.add_argument("--port",type=int,default=0);p.add_argument("--no-browser",action="store_true")
    a=p.parse_args();serve(Store(a.data_dir),a.port,not a.no_browser)
