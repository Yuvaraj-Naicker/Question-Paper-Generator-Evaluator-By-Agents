from langchain_ollama import ChatOllama
import os
from dotenv import load_dotenv
load_dotenv()

import requests

def warmup_models():
    """Pre-load all models into RAM before pipeline starts."""
    models = ["qwen2.5:7b", "llama3.1:8b", "mistral:7b"]
    for model in models:
        try:
            requests.post("http://localhost:11434/api/generate",
                json={"model": model, "prompt": "hi", "stream": False},
                timeout=60
            )
            print(f"[Warmup] {model} loaded ✅")
        except:
            print(f"[Warmup] {model} skipped")

def get_teacher_llm():
    return ChatOllama(
        model=os.getenv("TEACHER_MODEL", "qwen2.5:14b"),
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        temperature=0.3,
        format="json",
        num_gpu=0  # Force CPU — prevents CUDA OOM crash
    )

def get_student_llm():
    return ChatOllama(
        model=os.getenv("STUDENT_MODEL", "llama3.1:8b"),
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        temperature=0.7,
        format="json",
        num_gpu=0
    )

def get_grader_llm():
    return ChatOllama(
        model=os.getenv("GRADER_MODEL", "mistral:7b"),
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        temperature=0.1,
        format="json",
        num_gpu=0
    )
