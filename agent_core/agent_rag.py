from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from pathlib import Path
from agent_core.modules.toolset import agent_tool
import config


class RAG_PDF:
    """
    Minimal PDF RAG Toolset:
    - Build a FAISS index from all PDFs under `rag_dir`
    - Expose a `rag_search(query: str, k: int = 4)` tool for the agent
    Notes:
      * Uses OpenAIEmbeddings(model="text-embedding-3-small")
      * Keeps document metadata: source path + page for traceability
    """
    def __init__(self, rag_dir: Path):
        self.rag_dir = Path(rag_dir)
        self.vs = None
        self._init_index()

    def _init_index(self):
        if not self.rag_dir.exists():
            print(f"[RAG] PDF directory not found: {self.rag_dir}. Skip building index.")
            return

        pdf_files = sorted([p for p in self.rag_dir.glob("**/*.pdf") if p.is_file()])
        if not pdf_files:
            print(f"[RAG] No PDFs found under: {self.rag_dir}. Skip building index.")
            return

        print(f"[RAG] Loading {len(pdf_files)} PDF(s) from {self.rag_dir} ...")
        all_docs = []
        splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=100)
        for pdf in pdf_files:
            try:
                loader = PyPDFLoader(str(pdf))
                docs = loader.load()
                docs = splitter.split_documents(docs)
                # keep source metadata (PyPDFLoader puts path in metadata['source'], page in ['page'])
                all_docs.extend(docs)
            except Exception as e:
                print(f"[RAG] Failed to load {pdf}: {e}")

        if not all_docs:
            print("[RAG] No chunks produced. Skip building index.")
            return

        print(f"[RAG] Building FAISS index over {len(all_docs)} chunks ...")
        emb = OpenAIEmbeddings(model="text-embedding-3-small")
        self.vs = FAISS.from_documents(all_docs, emb)
        print("[RAG] FAISS index ready.")

    # === Agent-callable tool ===
    @agent_tool
    def rag_search(self, query: str, k: int = 4) -> str:
        """
        Retrieve top-k chunks and return a compact reference context.
        Returns a single string (the agent can paste into its working context).
        """
        if self.vs is None:
            return "[RAG] No index is available. Provide PDFs under the configured directory and restart."

        docs = self.vs.similarity_search(query, k=k)
        # Format: include brief headers for traceability
        blocks = []
        for i, d in enumerate(docs, 1):
            src = d.metadata.get("source", "unknown.pdf")
            page = d.metadata.get("page", "unknown")
            blocks.append(f"[{i}] SOURCE: {src} (page {page})\n{d.page_content.strip()}\n")
        context = "\n".join(blocks)
        return context