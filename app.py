from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
JOBS_DIR = DATA_DIR / "jobs"
CONFIG_PATH = DATA_DIR / "config.json"
OUTPUT_ROOT = BASE_DIR / "output"
HOME_DIR = BASE_DIR / "home"
INDEX_HTML = BASE_DIR / "index.html"

DATA_DIR.mkdir(parents=True, exist_ok=True)
JOBS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
HOME_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="论文译读 · DeepSeek")


@dataclass
class TranslationJob:
    job_id: str
    filename: str
    model: str
    lang_in: str
    lang_out: str
    status: Literal["queued", "running", "done", "error"] = "queued"
    progress: int = 0
    stage: str = "准备启动..."
    logs: list[str] = field(default_factory=list)
    dual_file: str | None = None
    mono_file: str | None = None
    other_files: list[str] = field(default_factory=list)
    error: str | None = None


JOBS: dict[str, TranslationJob] = {}
JOBS_LOCK = threading.Lock()


class ConfigPayload(BaseModel):
    api_key: str
    model: str = "deepseek-chat"


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        return {"api_key": "", "model": "deepseek-chat"}
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return {
            "api_key": str(data.get("api_key", "")).strip(),
            "model": str(data.get("model", "deepseek-chat")).strip() or "deepseek-chat",
        }
    except Exception:
        return {"api_key": "", "model": "deepseek-chat"}


def save_config(api_key: str, model: str) -> None:
    CONFIG_PATH.write_text(
        json.dumps(
            {"api_key": api_key.strip(), "model": model.strip() or "deepseek-chat"},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 10:
        return "*" * len(key)
    return f"{key[:5]}••••{key[-4:]}"


def parse_progress(line: str, current: int) -> tuple[int, str | None]:
    lower = line.lower()
    if "warmup" in lower:
        return max(current, 8), "正在检查排版模型与字体..."
    if "parse" in lower or "layout" in lower:
        return max(current, 22), "正在识别双栏排版、公式与图表..."
    if "translat" in lower and "%" in line:
        m = re.search(r"(\d{1,3})\s*%", line)
        if m:
            pct = min(92, max(25, int(m.group(1))))
            return max(current, pct), f"DeepSeek 正在翻译正文 ({pct}%)..."
    if "rate" in lower and "retry" in lower:
        return current, "触发接口限流，正在自动重试..."
    if "sav" in lower or "render" in lower or "writ" in lower:
        return max(current, 94), "正在合成保留原排版的双语 PDF..."
    return current, None


def run_translation_job(job: TranslationJob, input_pdf: Path, api_key: str) -> None:
    work_out = JOBS_DIR / job.job_id / "out"
    work_out.mkdir(parents=True, exist_ok=True)

    with JOBS_LOCK:
        job.status = "running"
        job.progress = 5
        job.stage = "正在启动翻译引擎..."

    cmd = [
        sys.executable,
        "-m",
        "pdf2zh_next.main",
        str(input_pdf),
        "--deepseek",
        "--deepseek-api-key",
        api_key,
        "--deepseek-model",
        job.model,
        "--lang-in",
        job.lang_in,
        "--lang-out",
        job.lang_out,
        "--qps",
        "4",
        "--output",
        str(work_out),
    ]

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONNOUSERSITE"] = "1"
    env["USERPROFILE"] = str(HOME_DIR)
    env["HOME"] = str(HOME_DIR)
    env["NO_PROXY"] = "127.0.0.1,localhost,0.0.0.0"
    env["no_proxy"] = "127.0.0.1,localhost,0.0.0.0"

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            cwd=str(work_out),
            creationflags=creationflags,
        )
        assert proc.stdout is not None
        for raw_line in proc.stdout:
            line = raw_line.strip()
            if not line:
                continue
            with JOBS_LOCK:
                job.logs.append(line)
                if len(job.logs) > 250:
                    job.logs = job.logs[-250:]
                new_prog, new_stage = parse_progress(line, job.progress)
                job.progress = new_prog
                if new_stage:
                    job.stage = new_stage

        rc = proc.wait()
        pdfs = sorted(work_out.glob("*.pdf"))
        if rc != 0 or not pdfs:
            with JOBS_LOCK:
                job.status = "error"
                job.stage = "翻译失败"
                tail = "\n".join(job.logs[-8:]) if job.logs else "无日志输出"
                job.error = f"进程退出码 {rc}。\n{tail}"
            return

        for pdf in pdfs:
            dest = OUTPUT_ROOT / pdf.name
            shutil.copy2(pdf, dest)
            name_lower = pdf.name.lower()
            with JOBS_LOCK:
                if "dual" in name_lower:
                    job.dual_file = pdf.name
                elif "mono" in name_lower:
                    job.mono_file = pdf.name
                else:
                    job.other_files.append(pdf.name)

        with JOBS_LOCK:
            job.status = "done"
            job.progress = 100
            job.stage = "翻译完成！"
    except Exception as exc:
        with JOBS_LOCK:
            job.status = "error"
            job.stage = "运行异常"
            job.error = str(exc)


@app.get("/", response_class=HTMLResponse)
def home() -> HTMLResponse:
    return HTMLResponse(INDEX_HTML.read_text(encoding="utf-8"))


@app.get("/api/config")
def get_config() -> dict:
    cfg = load_config()
    return {
        "has_key": bool(cfg["api_key"]),
        "masked_key": mask_key(cfg["api_key"]),
        "model": cfg["model"],
        "output_dir": str(OUTPUT_ROOT),
    }


@app.post("/api/config")
def update_config(payload: ConfigPayload) -> dict:
    key = payload.api_key.strip()
    if not key.startswith("sk-"):
        raise HTTPException(status_code=400, detail="API Key 格式不正确，通常以 sk- 开头")
    save_config(key, payload.model)
    return {"ok": True, "masked_key": mask_key(key), "model": payload.model}


@app.post("/api/translate")
async def start_translate(
    file: UploadFile = File(...),
    api_key: str = Form(""),
    model: str = Form("deepseek-chat"),
    lang_in: str = Form("en"),
    lang_out: str = Form("zh"),
) -> dict:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="请上传 .pdf 格式的文件")

    cfg = load_config()
    effective_key = api_key.strip() or cfg["api_key"]
    if not effective_key:
        raise HTTPException(status_code=400, detail="请先填入你的 DeepSeek API Key")

    effective_model = model.strip() or cfg["model"] or "deepseek-chat"
    if api_key.strip():
        save_config(effective_key, effective_model)

    job_id = uuid.uuid4().hex[:12]
    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(file.filename).name
    input_path = job_dir / safe_name
    input_path.write_bytes(await file.read())

    job = TranslationJob(
        job_id=job_id,
        filename=safe_name,
        model=effective_model,
        lang_in=lang_in.strip() or "en",
        lang_out=lang_out.strip() or "zh",
    )
    with JOBS_LOCK:
        JOBS[job_id] = job

    t = threading.Thread(
        target=run_translation_job,
        args=(job, input_path, effective_key),
        daemon=True,
    )
    t.start()
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> dict:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="任务不存在")
        return {
            "job_id": job.job_id,
            "filename": job.filename,
            "status": job.status,
            "progress": job.progress,
            "stage": job.stage,
            "dual_file": job.dual_file,
            "mono_file": job.mono_file,
            "other_files": job.other_files,
            "error": job.error,
            "logs": job.logs[-40:],
        }


@app.get("/api/original/{job_id}")
def get_original_pdf(job_id: str) -> FileResponse:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="任务不存在")
        target = JOBS_DIR / job.job_id / job.filename
    if not target.exists():
        raise HTTPException(status_code=404, detail="原始文件不存在")
    return FileResponse(
        path=target,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline"},
    )


@app.get("/api/download/{filename}")
def download_file(filename: str, inline: bool = False) -> FileResponse:
    safe_name = Path(filename).name
    target = OUTPUT_ROOT / safe_name
    if not target.exists():
        raise HTTPException(status_code=404, detail="文件不存在")
    if inline:
        return FileResponse(
            path=target,
            media_type="application/pdf",
            headers={"Content-Disposition": "inline"},
        )
    return FileResponse(path=target, filename=safe_name, media_type="application/pdf")


@app.post("/api/open-folder")
def open_output_folder() -> dict:
    subprocess.Popen(["explorer", str(OUTPUT_ROOT)])
    return {"ok": True}
