# agent_core/workflow_matcher.py
from __future__ import annotations
import json, os, re
from typing import Any, Dict, List, Optional
import numpy as np

# Optional deps
try:
    from sentence_transformers import SentenceTransformer  # type: ignore
except Exception:
    SentenceTransformer = None

try:
    from openai import OpenAI  # type: ignore
except Exception:
    OpenAI = None


_JSON_BLOCK = re.compile(r"\{[\s\S]*\}$")


def _load_items(path: str) -> List[Dict[str, Any]]:
    """Load workflow examples from JSON, preserving the full workflow structure."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("Workflow JSON must be a list")

    items = []
    for rec in data:
        if not isinstance(rec, dict):
            continue
        
        # Get the query
        q = rec.get("query")
        
        # Get the workflow list using the key "workflow"
        wf = rec.get("workflow")

        # Validate the new, rich format and keep it intact
        if isinstance(q, str) and isinstance(wf, list):
            # The rest of the script will use the "query" for matching, 
            # and the agent will use the full "workflow" for guidance.
            items.append({"query": q, "workflow": wf})

    if not items:
        raise ValueError("No valid workflow items found")
    return items


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.dot(a, b) / denom) if denom else 0.0


class WorkflowMatcher:
    """Match queries to workflows using embeddings (local/OpenAI) or LLM reasoning."""

    def __init__(self, mode: str = "local", api_key: Optional[str] = None,
                 match_model: str = "intfloat/e5-base-v2", llm_client: Any = None):
        mode = mode.strip().lower()
        if mode not in {"local", "openai", "llm", "llm+embed"}:
            raise ValueError("mode must be 'local', 'openai', 'llm', or 'llm+embed'")
        self.mode, self.match_model, self.llm_client = mode, match_model, llm_client

        self._st = self._oa = None
        self._oa_model = "text-embedding-3-small"

        if mode in {"local", "llm+embed"}:
            if SentenceTransformer is None:
                raise RuntimeError("sentence-transformers not installed")
            self._st = SentenceTransformer(match_model)
        elif mode == "openai":
            key = api_key or os.getenv("OPENAI_API_KEY")
            if not key or OpenAI is None:
                raise RuntimeError("OpenAI embeddings require OPENAI_API_KEY and openai package")
            self._oa = OpenAI(api_key=key)
            if match_model.startswith("text-embedding"):
                self._oa_model = match_model
        elif mode == "llm" and not llm_client:
            raise RuntimeError("llm mode requires llm_client (e.g., BaseClient)")
        elif mode == "llm+embed" and not llm_client:
            raise RuntimeError("llm+embed mode requires llm_client (e.g., BaseClient)")

    # ---- Embedding helpers ----
    def _embed_local(self, texts: List[str]) -> List[np.ndarray]:
        embs = self._st.encode(texts, normalize_embeddings=True)  # type: ignore
        return [np.asarray(e, dtype=np.float32) for e in (embs if isinstance(embs, list) else embs)]

    def _embed_openai(self, texts: List[str]) -> List[np.ndarray]:
        resp = self._oa.embeddings.create(model=self._oa_model, input=texts)  # type: ignore
        return [np.asarray(d.embedding, dtype=np.float32) for d in resp.data]

    def _embed(self, texts: List[str]) -> List[np.ndarray]:
        return self._embed_local(texts) if self.mode in {"local", "llm+embed"} else self._embed_openai(texts)

    # ---- LLM helpers ----
    def _llm_elaborate(self, text: str) -> str:
        """Use LLM to rewrite a query/workflow-query into a clear descriptive sentence."""
        sys_msg = (
            "You are a simplifier for distribution grid analysis queries.\n"
            "Rewrite the following text into one clear standalone sentence "
            "that captures its intent. Do not add commentary."
        )
        user_msg = text

        if hasattr(self.llm_client, "chat"):
            raw = self.llm_client.chat([
                {"role": "system", "content": sys_msg},
                {"role": "user", "content": user_msg}
            ])
        elif hasattr(self.llm_client, "complete"):
            raw = self.llm_client.complete(sys_msg + "\n\n" + user_msg)
        elif hasattr(self.llm_client, "get_response"):
            raw = self.llm_client.get_response([
                {"role": "system", "content": sys_msg},
                {"role": "user", "content": user_msg}
            ])
        else:
            raise RuntimeError("Unsupported LLM client: need .chat, .complete, or .get_response")

        return raw if isinstance(raw, str) else getattr(raw, "text", None) or getattr(raw, "content", None) or str(raw)

    # ---- Ranking / Matching ----
    def rank_indices(self, query: str, prompts: List[str], top_k: int = 5) -> List[int]:
        if self.mode in {"local", "openai"}:
            embs = self._embed([query] + prompts)
            scores = [_cosine(embs[0], e) for e in embs[1:]]
            ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
            return ranked if not top_k or top_k >= len(ranked) else ranked[:top_k]

        elif self.mode == "llm":
            return self._llm_pick_topk(query, prompts, top_k)

        elif self.mode == "llm+embed":
            # Use LLM to elaborate both query and prompts, then embed and rank
            elaborated_query = self._llm_elaborate(query)
            elaborated_prompts = [self._llm_elaborate(p) for p in prompts]
            embs = self._embed([elaborated_query] + elaborated_prompts)
            scores = [_cosine(embs[0], e) for e in embs[1:]]
            ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
            return ranked if not top_k or top_k >= len(ranked) else ranked[:top_k]

        else:
            raise RuntimeError(f"Unsupported mode {self.mode}")

    def _llm_pick_topk(self, query: str, prompts: List[str], top_k: int) -> List[int]:
        numbered = "\n".join(f"{i}: {p}" for i, p in enumerate(prompts))
        sys_msg = (
            "You are a reasoning engine for workflow selection in a power-systems assistant.\n"
            "Your task:\n"
            "1. Read the USER QUERY carefully and expand it.\n"
            "2. Expand each CANDIDATE WORKFLOW query in the same way.\n"
            "3. Perform similarity matching between the expanded user query and the expanded candidate workflows.\n"
            "4. Think step by step about which subset of candidates best aligns with the intent.\n"
            "5. Select the top matches and output their indices in order of best fit.\n\n"
            "Output STRICT JSON ONLY in the form: {\"indices\": [int,...]}"
        )

        user_msg = f"Task: {query}\n\nCandidates:\n{numbered}\n\nSelect the best {top_k} indices."

        if hasattr(self.llm_client, "chat"):
            raw = self.llm_client.chat([{"role": "system", "content": sys_msg},
                                        {"role": "user", "content": user_msg}])
        elif hasattr(self.llm_client, "complete"):
            raw = self.llm_client.complete(sys_msg + "\n\n" + user_msg)
        elif hasattr(self.llm_client, "get_response"):
            raw = self.llm_client.get_response([{"role": "system", "content": sys_msg},
                                                {"role": "user", "content": user_msg}])
        else:
            raise RuntimeError("Unsupported LLM client: need .chat, .complete, or .get_response")

        print(f"LLM raw response: {raw}")  # debugging

        text = raw if isinstance(raw, str) else getattr(raw, "text", None) or getattr(raw, "content", None) or str(raw)
        payload_str = _JSON_BLOCK.search(text.strip()).group(0) if _JSON_BLOCK.search(text.strip()) else text
        payload = json.loads(payload_str)

        if not isinstance(payload.get("indices"), list):
            raise RuntimeError("LLM JSON missing 'indices'")
        valid = [i for i in payload["indices"] if isinstance(i, int) and 0 <= i < len(prompts)]
        if not valid:
            raise RuntimeError("LLM did not return valid indices")
        return valid[:top_k]

    def match_workflow(self, query: str, workflow_json_path: str, top_k: int = 1) -> List[Dict[str, Any]]:
        items = _load_items(workflow_json_path)
        idxs = self.rank_indices(query, [it["query"] for it in items], top_k=top_k)
        return [items[i] for i in idxs]


def get_workflow(
    prompt: str,
    use_workflow: bool,
    use_matcher: bool,
    workflow_file: str,
    match_mode: str = "local",
    match_model: str = "intfloat/e5-base-v2",
    top_k: int = 5,
    llm_client: Any = None,
) -> List[Dict[str, Any]]:
    if not use_workflow:
        return None

    items = _load_items(workflow_file)

    if not use_matcher:
        print("[workflow] Using all workflows (matcher disabled)")
        return items

    matcher = WorkflowMatcher(mode=match_mode, match_model=match_model, llm_client=llm_client)
    matches = matcher.match_workflow(prompt, workflow_file, top_k=top_k)
    if not matches:
        raise RuntimeError("No workflow match found")
    return matches
