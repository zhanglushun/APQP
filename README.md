# APQP 质量工程工作台

**v0.1 · 本地试用框架**（2026-12-25）

这是程序源码的私有备份，不包含客户原始文件、图纸、实测报告、签章、工作台运行数据或凭据。

## 重装 Windows 后恢复

1. 安装官方 Python 3.10 或更高版本（Windows x64），确保 Python Launcher 或 Python 在 PATH 上。无需第三方库或 AI API。
2. 克隆本私有仓库，或在 GitHub 下载 ZIP 后解压。
3. 双击 `start_windows.cmd`，或在命令行执行 `python app.py`。若希望沿用固定地址，执行 `python app.py --port 18765`，打开 http://127.0.0.1:18765/。
4. 若已另行备份旧工作台的数据目录，将完整数据目录恢复至可信本机位置后，执行 `python app.py --data-dir "D:\APQP工作区" --port 18765`（路径按实际位置调整）。不要把运行数据放进 Git。
5. 客户模板及证据需从获得批准的独立备份恢复；仅凭本仓库不能恢复之前导入的客户资料。

## 检查与状态

- 后端：`python -m unittest test_workbench.py`（虚构样例）。
- 功能、验收记录与后续计划见 `README.txt`、`验收记录.md`、`规划.md`。
- 本版仅用于试用；OCR、Office 精确映射、正式 PDF、签章、Orca MCP 尚未实现。勿将草稿当作正式 PPAP 提交。
