

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import os
import google.generativeai as genai


genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

router = APIRouter()

class ScopeRequest(BaseModel):
    scope: str
    target: str
    depth: str = "medium"
    output_format: str = "yaml"   

def build_prompt(data: ScopeRequest):
    if data.output_format == "yaml":
        return f"""
        You are a config generator for a modular security scanner.
        Generate a valid YAML configuration file.

        Scope: {data.scope}
        Target: {data.target}
        Depth: {data.depth}

        Output only YAML, no explanation.
        """
    else:
        return f"""
        You are a config generator for a modular security scanner.
        Generate a Python script that runs the scan.

        Scope: {data.scope}
        Target: {data.target}
        Depth: {data.depth}

        Output only Python code, no explanation.
        """

@router.post("/generate-scope-config")
async def generate_scope_config(req: ScopeRequest):
    try:
        model = genai.GenerativeModel("gemini-1.5-pro")
        response = model.generate_content(build_prompt(req))

        if not response or not response.candidates:
            raise HTTPException(status_code=500, detail="Gemini returned no response")

        config_text = response.candidates[0].content.parts[0].text.strip()

        file_ext = "yaml" if req.output_format == "yaml" else "py"
        filename = f"scanner/configs/scope_config.{file_ext}"

        
        os.makedirs("scanner/configs", exist_ok=True)

        with open(filename, "w", encoding="utf-8") as f:
            f.write(config_text)

        return {
            "message": f"{file_ext.upper()} config generated successfully",
            "file": filename,
            "content": config_text
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
