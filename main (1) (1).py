import uvicorn
import os
import logging
import uuid
import json
import re
import asyncio
from typing import Optional, Literal
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import google.generativeai as genai
from datetime import datetime

# ============================================
# ENV
# ============================================
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise Exception("Set GEMINI_API_KEY as environment variable")

genai.configure(api_key=GEMINI_API_KEY)

# ============================================
# LOGGING
# ============================================
logging.basicConfig(level=logging.INFO)

# ============================================
# FASTAPI INIT
# ============================================
app = FastAPI(
    title="CodeRefine AI GOD Engine",
    version="5.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================
# REQUEST MODEL
# ============================================
class CodeRequest(BaseModel):
    code: str
    mode: Literal[
        "review",
        "optimize",
        "security",
        "complexity",
        "full_analysis"
    ]
    language: Optional[str] = "auto"

# ============================================
# STATIC PRE-ANALYSIS ENGINE
# ============================================
def static_analysis(code: str):
    findings = []

    if "eval(" in code:
        findings.append("Use of eval() detected – high security risk")

    if "exec(" in code:
        findings.append("Use of exec() detected – remote execution risk")

    if "password" in code.lower():
        findings.append("Hardcoded password pattern detected")

    if len(code.splitlines()) > 300:
        findings.append("Large file – possible maintainability issue")

    return findings

# ============================================
# LANGUAGE DETECTOR
# ============================================
def detect_language(code: str):
    if "import java" in code:
        return "Java"
    if "#include" in code:
        return "C/C++"
    if "def " in code:
        return "Python"
    return "Unknown"

# ============================================
# PROMPT GENERATOR
# ============================================
def build_prompt(code: str, mode: str, language: str):

    return f"""
You are a senior software architect.

Perform deep professional {mode} analysis on the following {language} code.

Return STRICT JSON:

{{
  "summary": "",
  "issues": [],
  "optimizations": [],
  "security_risks": [],
  "complexity_analysis": "",
  "improved_code": "",
  "confidence": 0
}}

Code:
{code}
"""

# ============================================
# GEMINI CALL WITH RETRY
# ============================================
async def call_ai(prompt: str):

    model = genai.GenerativeModel("gemini-1.5-flash")

    for attempt in range(2):
        response = model.generate_content(prompt)
        try:
            return json.loads(response.text)
        except:
            logging.warning("Retrying AI JSON parse...")
            continue

    return {"error": "Invalid AI JSON", "raw": response.text}

# ============================================
# SCORE ENGINE
# ============================================
def compute_score(ai_result, static_findings):

    base_score = 100

    penalty = len(static_findings) * 5
    penalty += len(ai_result.get("issues", [])) * 3
    penalty += len(ai_result.get("security_risks", [])) * 7

    score = max(0, base_score - penalty)

    if score > 85:
        risk = "LOW"
    elif score > 60:
        risk = "MEDIUM"
    elif score > 40:
        risk = "HIGH"
    else:
        risk = "CRITICAL"

    return score, risk

# ============================================
# MAIN ENDPOINT
# ============================================
@app.post("/analyze")
async def analyze(body: CodeRequest):

    request_id = str(uuid.uuid4())
    start_time = datetime.utcnow()

    language = body.language
    if language == "auto":
        language = detect_language(body.code)

    # Stage 1 – Static scan
    static_findings = static_analysis(body.code)

    # Stage 2 – AI deep scan
    prompt = build_prompt(body.code, body.mode, language)
    ai_result = await call_ai(prompt)

    # Stage 3 – Score synthesis
    score, risk = compute_score(ai_result, static_findings)

    # Stage 4 – Health index
    health_index = round((score * 0.6) + (ai_result.get("confidence", 80) * 0.4), 2)

    processing_time = (datetime.utcnow() - start_time).total_seconds()

    return {
        "request_id": request_id,
        "engine_version": "5.0-GOD",
        "processing_time": processing_time,
        "language_detected": language,
        "static_analysis_findings": static_findings,
        "risk_level": risk,
        "composite_score": score,
        "health_index": health_index,
        "ai_analysis": ai_result,
        "analysis_stages": [
            "Static Analysis",
            "AI Deep Audit",
            "Risk Computation",
            "Health Index Synthesis"
        ]
    }

# ============================================
# HEALTH
# ============================================
@app.get("/health")
def health():
    return {
        "status": "GOD Engine Online",
        "version": "5.0",
        "architecture": "Multi-Stage AI Pipeline"
    }

# ============================================
# RUN
# ============================================
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)