# agent_web_rag.py
from __future__ import annotations
from pathlib import Path
from typing import List, Tuple, Optional
import os, time, re, math, html
import requests

from agent_core.modules.toolset import agent_tool


try:
    import trafilatura
    HAS_TRAFILATURA = True
except Exception:
    HAS_TRAFILATURA = False

try:
    from bs4 import BeautifulSoup  # pip install beautifulsoup4
    HAS_BS4 = True
except Exception:
    HAS_BS4 = False

# --- Optional high-quality search ---
try:
    from tavily import TavilyClient
    HAS_TAVILY = True
except Exception:
    HAS_TAVILY = False

# --- No-key search fallback ---
try:
    from duckduckgo_search import DDGS
    HAS_DDGS = True
except Exception:
    HAS_DDGS = False

import trafilatura

from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.docstore.document import Document


def _strip_ws(s: str) -> str:
    return re.sub(r"\s+\n", "\n", re.sub(r"[ \t]+", " ", s)).strip()

def _extract_readable(html_text: str) -> str | None:
    # Prefer trafilatura
    if HAS_TRAFILATURA:
        try:
            txt = trafilatura.extract(html_text, include_comments=False, include_tables=False)
            if txt and txt.strip():
                return _strip_ws(txt)
        except Exception:
            pass
    # Fallback: crude BS4 cleaning
    if HAS_BS4:
        try:
            soup = BeautifulSoup(html_text, "lxml")
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            text = soup.get_text(separator=" ")
            return _strip_ws(text)
        except Exception:
            pass
    return None

def _fetch_url(url: str, timeout: int = 12) -> Optional[str]:
    try:
        r = requests.get(url, timeout=timeout, headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code != 200 or not r.text:
            return None
        return _extract_readable(r.text)
    except Exception:
        return None

def _search_urls_tavily(query: str, api_key: str, max_results: int) -> List[Tuple[str, str]]:
    """Return list of (title, url)."""
    client = TavilyClient(api_key=api_key)
    res = client.search(query=query, max_results=max_results)
    out = []
    for item in res.get("results", []):
        title = item.get("title") or item.get("url") or ""
        url = item.get("url") or ""
        if url:
            out.append((title, url))
    return out


def _search_urls_ddg(query: str, max_results: int) -> List[Tuple[str, str]]:
    """Return list of (title, url) using DuckDuckGo (no key)."""
    out = []
    if not HAS_DDGS:
        return out
    with DDGS() as ddgs:
        for r in ddgs.text(query, max_results=max_results):
            title = r.get("title") or r.get("href") or ""
            url = r.get("href") or ""
            if url:
                out.append((title, url))
    return out


class WebRAGToolset:
    """
    Web RAG toolset:
      - web_rag_search(query, ...)  -> builds a transient FAISS index from top-N web pages and returns top-k chunks.
    Design:
      * Per-call ephemeral index (fresh results every time, no stale cache).
      * Optional Tavily API for better ranking; falls back to DuckDuckGo if missing.
    """
    def __init__(
        self,
        tavily_api_key: Optional[str] = None,
        max_results: int = 6,
        chunk_size: int = 600,
        chunk_overlap: int = 120,
        per_source_char_cap: int = 8000,
        force_ddg: bool = True,   # <-- NEW if true, skip Tavily even if key present
    ):
        self.max_results = max_results
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.per_source_char_cap = per_source_char_cap
        self.force_ddg = force_ddg
        self.tavily_api_key = tavily_api_key if (tavily_api_key and HAS_TAVILY) else None


    # === Agent-callable tool ===
    @agent_tool
    def web_rag_search(self, query: str, k: int = 6) -> str:
        """
        1) Search the web (Tavily -> DuckDuckGo fallback)
        2) Fetch & clean articles with trafilatura
        3) Split -> embed -> FAISS
        4) Return top-k chunks with source URLs
        """
        urls = []

        # If force_ddg is set, skip Tavily entirely
        if not self.force_ddg and self.tavily_api_key:
            urls = _search_urls_tavily(query, self.tavily_api_key, self.max_results)

        if not urls:  # either force_ddg=True OR Tavily returned nothing
            urls = _search_urls_ddg(query, self.max_results)


        splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size, chunk_overlap=self.chunk_overlap
        )
        docs: List[Document] = []

        for title, url in urls:
            text = _fetch_url(url)
            if not text:
                continue
            if self.per_source_char_cap and len(text) > self.per_source_char_cap:
                text = text[: self.per_source_char_cap]
            meta = {"source": url, "title": title}
            docs.extend(splitter.create_documents([text], metadatas=[meta]))

        if not docs:
            return "[WebRAG] Could not extract text from candidate URLs."

        emb = OpenAIEmbeddings(model="text-embedding-3-small")
        vs = FAISS.from_documents(docs, emb)
        hits = vs.similarity_search(query, k=k)

        blocks = []
        for i, d in enumerate(hits, 1):
            url = d.metadata.get("source", "")
            title = d.metadata.get("title", "") or url
            snippet = d.page_content.strip()
            blocks.append(
                f"[{i}] {title}\nURL: {url}\n{snippet}\n"
            )

        # (Optional) tiny console preview for your stdout logs
        print("\n[WebRAG Retrieved]")
        for b in blocks:
            print(b[:400] + ("..." if len(b) > 400 else ""))

        return "\n".join(blocks)
