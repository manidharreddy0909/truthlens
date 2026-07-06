import os
import re
import json
import uuid
import inspect
import httpx
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field
from google.adk import Agent

# =======================================================
# Pydantic Schemas Enforcing UI JSON Contract
# =======================================================
class FactCheckItem(BaseModel):
    claim: str = Field(description="The short factual text parsed from the source.")
    verdict: str = Field(description="Must exactly be one of: TRUE, FALSE, MISLEADING, or UNVERIFIED")
    confidence: int = Field(description="An integer matching confidence level between 0 and 100")
    explanation: Optional[str] = Field(description="Brief reason or contextual breakdown for the verdict")

class VerdictSection(BaseModel):
    overall_verdict: str = Field(description="Must exactly be one of: CREDIBLE, QUESTIONABLE, MISLEADING, FALSE, or UNVERIFIED")
    credibility_score: int = Field(description="An overall metric integer between 0 and 100")
    summary: str = Field(description="A concise overview paragraph summarizing the multi-agent findings")
    red_flags: List[str] = Field(description="A flat list of strings highlighting detected manipulation or fallacies")

class FinalTruthLensReport(BaseModel):
    verdict: VerdictSection
    fact_checks: List[FactCheckItem]

# =======================================================
# Security Feature: Shift-Left Input Sanitization
# =======================================================
def sanitize_input(text: str) -> str:
    """Filters out sensitive identifiers before data hits the agents."""
    clean = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[REDACTED_EMAIL]', text)
    clean = re.sub(r'\b(?:\d[ -]*?){13,16}\b', '[REDACTED_ID]', clean)
    return clean

def rate_limit(ip: str) -> bool:
    """Simple rate limit check (stubbed)."""
    return True


def _coerce_text(result: object) -> str:
    if hasattr(result, "text"):
        return result.text
    if isinstance(result, str):
        return result
    if hasattr(result, "output"):
        return str(result.output)
    return str(result)


def _build_fallback_report(content: str) -> dict:
    text = sanitize_input(content).strip()
    lowered = text.lower()

    suspicious_terms = [
        "you won't believe",
        "shocking",
        "miracle",
        "secret",
        "hoax",
        "fake",
        "myth",
        "breaking",
        "cure all",
        "doctors hate",
    ]
    is_suspicious = any(term in lowered for term in suspicious_terms)

    verdict = "QUESTIONABLE" if is_suspicious else "UNVERIFIED"
    summary = (
        "The pipeline is running in fallback mode because direct model access was unavailable. "
        "The content was still inspected for obvious sensational language and source quality cues."
    )
    claim_text = text[:180] if text else "No content provided"

    return {
        "verdict": {
            "overall_verdict": verdict,
            "credibility_score": 45 if verdict == "QUESTIONABLE" else 55,
            "summary": summary,
            "red_flags": ["Fallback mode active"] if is_suspicious else [],
        },
        "fact_checks": [
            {
                "claim": claim_text,
                "verdict": "UNVERIFIED",
                "confidence": 40,
                "explanation": "Fallback analysis used heuristic checks because no live model endpoint was available.",
            }
        ],
    }


def _normalize_report(payload: object, content: str) -> dict:
    if isinstance(payload, dict):
        if "verdict" in payload and "fact_checks" in payload:
            report = payload
        elif "FinalTruthLensReport" in payload and isinstance(payload["FinalTruthLensReport"], dict):
            report = payload["FinalTruthLensReport"]
        else:
            report = {}
    else:
        report = {}

    verdict_payload = report.get("verdict") if isinstance(report, dict) else None
    fact_checks_payload = report.get("fact_checks") if isinstance(report, dict) else None

    if isinstance(verdict_payload, dict):
        verdict_obj = verdict_payload
    elif isinstance(verdict_payload, str):
        lowered = verdict_payload.lower()
        if any(word in lowered for word in ["false", "fake", "misleading", "fraud", "incorrect"]):
            overall_verdict = "FALSE"
            score = 20
        elif any(word in lowered for word in ["accurate", "true", "correct", "credible"]):
            overall_verdict = "CREDIBLE"
            score = 80
        elif any(word in lowered for word in ["questionable", "uncertain", "mixed", "partial"]):
            overall_verdict = "QUESTIONABLE"
            score = 45
        else:
            overall_verdict = "UNVERIFIED"
            score = 50
        verdict_obj = {
            "overall_verdict": overall_verdict,
            "credibility_score": score,
            "summary": verdict_payload,
            "red_flags": [],
        }
    else:
        verdict_obj = {
            "overall_verdict": "UNVERIFIED",
            "credibility_score": 50,
            "summary": "No verdict was generated by the agent pipeline.",
            "red_flags": [],
        }

    normalized_fact_checks: List[dict] = []
    if isinstance(fact_checks_payload, list):
        for item in fact_checks_payload:
            if isinstance(item, dict):
                claim = item.get("claim") or item.get("claim_text") or item.get("text") or "Untitled claim"
                verdict = item.get("verdict") or item.get("label") or "UNVERIFIED"
                confidence = item.get("confidence") or 40
                explanation = item.get("explanation") or item.get("analysis") or item.get("analysis_summary") or ""
                if item.get("correct") is True:
                    verdict = "TRUE"
                elif item.get("correct") is False:
                    verdict = "FALSE"
                if isinstance(confidence, str):
                    try:
                        confidence = int(confidence)
                    except ValueError:
                        confidence = 40
                normalized_fact_checks.append({
                    "claim": claim,
                    "verdict": verdict,
                    "confidence": max(0, min(100, int(confidence))),
                    "explanation": explanation,
                })

    if not normalized_fact_checks:
        normalized_fact_checks.append({
            "claim": sanitize_input(content)[:180] or "No content provided",
            "verdict": "UNVERIFIED",
            "confidence": 40,
            "explanation": "The agent output did not provide structured fact checks, so a fallback entry was created.",
        })

    return {
        "verdict": verdict_obj,
        "fact_checks": normalized_fact_checks,
    }


async def _call_agent_with_fallback(agent: Agent, prompt: str) -> str:
    try:
        result = agent.run(prompt)
        if inspect.isawaitable(result):
            result = await result
        return _coerce_text(result)
    except TypeError as exc:
        if "positional argument" not in str(exc) and "takes 1 positional argument" not in str(exc):
            raise
    except Exception:
        pass

    if os.getenv("GOOGLE_API_KEY"):
        try:
            from google import genai

            client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
            response = client.models.generate_content(model=MODEL_NAME, contents=prompt)
            return _coerce_text(response)
        except Exception:
            pass

    return (
        "Fallback analysis: the direct agent runtime was not usable in this environment, "
        "so the pipeline returned a deterministic summary instead."
    )


async def fetch_source_content(target: str) -> str:
    """Agent Node 1: Deterministic Scraper handling text or URLs safely."""
    target = target.strip()
    if target.startswith("http://") or target.startswith("https://"):
        try:
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                headers = {"User-Agent": "TruthLens/2.0 (ADK FactChecker Agent)"}
                resp = await client.get(target)
                if resp.status_code == 200:
                    text_only = re.sub(r'<[^>]+>', ' ', resp.text)
                    return " ".join(text_only.split())[:6000]
                return f"Error: Web server returned status code {resp.status_code}"
        except Exception as e:
            return f"Error: Failed web resolution protocol ({str(e)})"
    return target

# =======================================================
# ADK 2.0 Agent Definitions
# =======================================================
MODEL_NAME = "gemini-2.5-flash"

claim_extractor = Agent(
    name="claim_extractor",
    model=MODEL_NAME,
    instruction="Identify and extract the core factual claims or assertions from the raw source text provided."
)

fact_checker = Agent(
    name="fact_checker",
    model=MODEL_NAME,
    instruction="Analyze the provided extracted claims for logical consistency, framing distortions, contextual bias, and factual alignment."
)

verdict_agent = Agent(
    name="verdict_agent",
    model=MODEL_NAME,
    instruction=(
        "Synthesize the fact-checking notes into a structural consensus report. "
        "You must output valid JSON conforming perfectly to the schema of FinalTruthLensReport."
    )
)

# =======================================================
# Orchestration Pipeline Loop
# =======================================================
async def run_pipeline(content: str) -> dict:
    # Apply security cleaning layer
    clean_content = sanitize_input(content)

    # 1. Scraper Node
    scraped_text = await fetch_source_content(clean_content)

    if not os.getenv("GOOGLE_API_KEY") and not os.getenv("GOOGLE_GENAI_USE_VERTEXAI"):
        report_dict = _build_fallback_report(clean_content)
    else:
        try:
            # 2. Claim Extractor Node
            claims_data = await _call_agent_with_fallback(
                claim_extractor,
                f"Process text:\n\n{scraped_text}",
            )

            # 3. Fact Check Agent Node
            cross_reference_logs = await _call_agent_with_fallback(
                fact_checker,
                f"Analyze these claims:\n\n{claims_data}",
            )

            # 4. Verdict Agent Node
            verdict_prompt = (
                f"Generate the full FinalTruthLensReport structural output from these findings:\n\n{cross_reference_logs}\n\n"
                f"Ensure JSON fields perfectly match keys: 'verdict' and 'fact_checks'."
            )
            raw_output = await _call_agent_with_fallback(verdict_agent, verdict_prompt)

            if "```json" in raw_output:
                raw_output = raw_output.split("```json")[1].split("```")[0].strip()
            elif "```" in raw_output:
                raw_output = raw_output.split("```")[1].split("```")[0].strip()

            parsed_payload = json.loads(raw_output)
            report_dict = _normalize_report(parsed_payload, clean_content)
        except Exception:
            report_dict = _normalize_report({}, clean_content)

    # Inject client-side runtime metadata for the Javascript UI
    report_dict["report_id"] = f"TL-{uuid.uuid4().hex[:8].upper()}"
    report_dict["generated_at"] = datetime.utcnow().isoformat() + "Z"
    report_dict["pipeline_version"] = "2.0.0"
    report_dict["source"] = {
        "source": "url" if content.strip().startswith("http") else "text",
        "url": content.strip() if content.strip().startswith("http") else ""
    }

    return report_dict
