from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import Popen,PIPE
import sys
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parent
with TemporaryDirectory() as t:
 p=Popen([sys.executable,str(ROOT/"app.py"),"--data-dir",t,"--no-browser"],stdout=PIPE,text=True)
 try:
  url=p.stdout.readline().strip()
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path="/usr/bin/chromium",headless=True)
   page=browser.new_page(viewport={"width":1440,"height":950})
   errors=[];page.on("pageerror",lambda err:errors.append(str(err)))
   page.goto(url)
   expect(page.get_by_role("heading",name="完整文件清单")).to_be_visible()
   expect(page.locator("tbody tr")).to_have_count(23)
   page.get_by_role("button",name="新建项目").click()
   page.locator('input[name=customer]').fill("虚构客户")
   page.locator('input[name=part]').fill("TEST-1")
   page.locator('input[name=family]').fill("测试家族")
   page.get_by_role("button",name="确认",exact=True).click()
   expect(page.locator("#projectSelect")).to_contain_text("TEST-1")
   page.get_by_role("button",name="模板库",exact=True).click()
   page.get_by_role("button",name="导入模板").click()
   page.locator('input[name=title]').fill("模板测试")
   f=Path(t)/"模拟.xlsx";f.write_bytes(b"synthetic placeholder")
   page.locator('input[type=file]').set_input_files(str(f))
   page.get_by_role("button",name="确认",exact=True).click()
   expect(page.get_by_text("模板测试",exact=True)).to_be_visible()
   page.get_by_role("button",name="特性与工序",exact=True).click()
   page.get_by_role("button",name="新增特性").click()
   page.locator('input[name=code]').fill("X01")
   page.locator('input[name=process]').fill("OP20装配")
   page.locator('input[name=name]').fill("孔径")
   page.locator('input[name=spec]').fill("8±0.1")
   page.locator('input[name=links]').nth(7).check()
   page.get_by_role("button",name="确认",exact=True).click()
   expect(page.get_by_text("8±0.1",exact=True)).to_be_visible()
   page.get_by_role("button",name="变更",exact=True).click()
   page.locator('input[name=value]').fill("8±0.2")
   page.locator('input[name=operator]').fill("测试人")
   page.locator('textarea[name=reason]').fill("虚构测试")
   page.once("dialog",lambda d:d.accept())
   page.get_by_role("button",name="确认",exact=True).click()
   expect(page.get_by_text("8±0.2",exact=True)).to_be_visible()
   page.get_by_role("button",name="变更记录",exact=True).click()
   expect(page.get_by_text("虚构测试",exact=True)).to_be_visible()
   page.get_by_role("button",name="检查与导出",exact=True).click()
   page.once("dialog",lambda d:d.accept())
   page.get_by_role("button",name="生成草稿目录",exact=True).click()
   expect(page.get_by_text("草稿",exact=False).last).to_be_visible()
   page.wait_for_timeout(500)
   assert len(list((Path(t)/"exports").glob("*/特性主数据.csv")))==1
   assert not errors,errors
   page.get_by_role("button",name="总览",exact=True).click()
   page.screenshot(path=str(ROOT/"preview.png"),full_page=False)
   browser.close()
   print("Browser acceptance: project, template, character, change, export, no JS errors. PASS")
 finally:
  p.terminate();p.wait(timeout=5);p.stdout.close()
