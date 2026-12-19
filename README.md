# PaperBridge · 论文译读

> **Pre-release (`v0.1.0-pre`)** — 面向医学与科研论文的极简 **DeepSeek** PDF 翻译与左右对照阅读工具。

基于 [PDFMathTranslate-next (`pdf2zh-next`)](https://github.com/PDFMathTranslate-next/PDFMathTranslate-next) 与 [BabelDOC](https://github.com/funstory-ai/BabelDOC) 构建。去掉了繁琐的多引擎配置与沉重的 Gradio 前端，只保留最核心的流程：**填入一次 DeepSeek API Key → 拖入英文 PDF → 保留排版、公式与原图翻译 → 自动展开「左英右中」并排阅读窗口。**

---

## 核心特性

- **极简零冗余**：仅接入 DeepSeek（默认 `deepseek-chat`，可选 `deepseek-reasoner`），首次保存密钥后本地自动记住，后续打开直接拖入论文。
- **保留原排版、公式与原图**：底层调用 `pdf2zh_next` / `BabelDOC`，针对双栏期刊、数学公式、表格与插图进行解析与回填，无需重新绘制图片。
- **左英右中并排阅读窗口**：翻译完成后自动进入全屏对照阅读界面，左侧显示英文原文，右侧默认显示纯中文译文（可一键切换为双语合并版），中间分割线支持拖动调节比例，窄屏自动切换为标签页。
- **温暖纸感界面**：米白纸张底色与克制的小圆角排版，零外部 CDN 依赖，本地直连秒开。
- **避开常见环境坑**：启动器自动设置 `NO_PROXY=127.0.0.1,localhost,0.0.0.0`，避免本机代理拦截导致回退到慢速公网 `gradio.live`。
- **Windows 无黑框桌面启动器**：提供轻量 C# 启动器源码（[`launcher/Launcher.cs`](./launcher/Launcher.cs)），双击后以独立应用窗口打开，关闭窗口自动退出后台进程。

---

## 快速开始（从源码运行）

推荐使用 **Python 3.12** 与 [`uv`](https://docs.astral.sh/uv/)（注意：`pdf2zh-next 2.10.2` 要求 Python `<3.14,>=3.10`）：

```powershell
# 1. 创建并激活独立环境
uv venv --python 3.12 .venv
.venv\Scripts\activate

# 2. 安装兼容依赖（已锁定避免 gradio / huggingface-hub 冲突）
uv pip install -r requirements.txt

# 3. 预下载 BabelDOC 排版模型与中文字体（可选，也可首次翻译时自动下载）
python -m pdf2zh_next.main --warmup

# 4. 启动本地服务
python -m uvicorn app:app --host 127.0.0.1 --port 7865
```

浏览器打开 `http://127.0.0.1:7865`，填入你自己的 DeepSeek API Key（`sk-` 开头）并保存即可使用。

> **关于 Windows 便携启动器：** 如果你使用 `runtime/python/` 内置运行环境布局，可运行 [`build_launcher.ps1`](./build_launcher.ps1) 编译生成无黑框 `论文译读.exe`。

---

## 项目结构

```text
PaperBridge/
├── app.py                    # FastAPI 后端（封装 pdf2zh_next DeepSeek 翻译与 PDF 在线预览）
├── index.html                # 米白纸感单页前端 + 可拖动分栏中英对照阅读器
├── launcher/
│   └── Launcher.cs           # Windows 无黑框独立窗口启动器源码
├── build_launcher.ps1        # 使用系统自带 csc.exe 编译启动器
├── requirements.txt          # 已验证兼容的 Python 依赖版本
├── 使用说明.txt               # 面向便携版用户的简明说明
├── TODOLIST.md               # 后续功能设想与待研究清单
├── THIRD_PARTY_NOTICES.md    # 上游依赖开源致谢与许可证说明
└── LICENSE                   # GNU AGPL-3.0 许可证全文
```

---

## 未来规划（To-Do List）

查看 [`TODOLIST.md`](./TODOLIST.md) 了解双栏同步滚动、专有名词高亮解释、缓存命中 AI 问答与多篇论文向量对比等后续设想。

---

## 开源许可与致谢

本项目底层直接依赖并调用以下开源项目：

- **[PDFMathTranslate-next](https://github.com/PDFMathTranslate-next/PDFMathTranslate-next)**（`pdf2zh-next 2.10.2`）— **AGPL-3.0**
- **[BabelDOC](https://github.com/funstory-ai/BabelDOC)**（`babeldoc 0.7.1`）— **AGPL-3.0**

因此本项目遵循 **GNU Affero General Public License v3.0（AGPL-3.0）** 开源（详见 [`LICENSE`](./LICENSE) 与 [`THIRD_PARTY_NOTICES.md`](./THIRD_PARTY_NOTICES.md)）。

## 免责声明

- 本项目为 **Pre-release** 早期版本，仅供学习与科研阅读辅助使用。
- 翻译请求直接从你的本机发送至 DeepSeek API，本项目不收集、不上传你的 API Key 或论文文件；请自行保管密钥，勿上传涉密文档。
