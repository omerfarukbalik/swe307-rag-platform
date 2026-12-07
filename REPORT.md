# SWE 307 – Project 4: RAG-AI Platform with a Vector DB
### Explained like you're 5, without dropping the technical terms

**Due:** Thursday 10.12.2026, in class

---

## 0. The one-paragraph story

Imagine a very smart robot friend (the **LLM**, Llama 3.2). It has read a lot of books, but it has **never read your university's rulebook** (the *SAÜ Ön Lisans ve Lisans Eğitim-Öğretim ve Sınav Yönetmeliği*). If you ask it "what grade do I need to pass?", it will **make something up**. That is called a **hallucination**.

So we build a **library** for the robot. We cut the rulebook into small cards (**chunks**). For each card we write a secret "meaning code" made of numbers (an **embedding vector**). We put all the cards in a magic box that can find cards by *meaning* instead of exact words (the **vector database**, ChromaDB). When you ask a question, we:
1. turn your question into a meaning code too,
2. ask the magic box for the cards whose codes are closest,
3. give those cards to the robot and say: *"answer only from these cards."*

That is **RAG = Retrieval-Augmented Generation**:
- **Retrieval**: find the right cards.
- **Augmented**: add them to the question.
- **Generation**: the LLM writes the answer.

---

## 1. The architecture (Figure 1 from the assignment)

```
                ── INGESTION PIPELINE (done once, "offline") ──
 ┌──────────┐   ┌────────────┐   ┌──────────┐   ┌───────────┐
 │ PDF file │──▶│ Conversion │──▶│ Chunking │──▶│ Embedding │──┐
 └──────────┘   │ PDF→Markdn │   └──────────┘   └───────────┘  │ vectorization
                │ (Docling)  │   (LangChain)    (qwen3-emb.)   │ & ingestion
                └────────────┘                                 ▼
                ── QUERY PIPELINE (every question, "online") ── ┌──────────┐
 Query ──▶ Embedding (same qwen3 model) ──────────────────────▶ │ VectorDB │
                                                                │ ChromaDB │
                                                                └────┬─────┘
                                                      top-k chunks   ▼
                                                            ┌───────────────┐
                                                            │ LLM llama3.2  │──▶ Response
                                                            │ via Ollama    │
                                                            └───────────────┘
```

There are **two pipelines**:

| Pipeline | When it runs | Steps |
|---|---|---|
| **Ingestion / indexing pipeline** | Once, or whenever the PDFs change | Extract → Convert → Chunk → Embed → Store |
| **Query / inference pipeline** | Every time a user asks something | Embed the query → Similarity search → Build the prompt → LLM generates |

**Golden rule:** the query must be embedded with the **same embedding model** used during ingestion. Otherwise the "meaning codes" use different alphabets and nothing matches.

---

## 2. The required tech stack, and what is installed now

| # | Spec | Tool | What it does (ELI5) | Installed |
|---|---|---|---|---|
| 1 | Input | `SAU-EğitimÖğretimYönetmeliği.pdf` | The rulebook | ✅ `data/SAU-EğitimÖğretimYönetmeliği.pdf` (12 pages, 655 KB) |
| 2 | Conversion | **Docling** (IBM) | Reads the PDF like a human and rewrites it as clean Markdown | ✅ `docling 2.156.0` (+ `torch 2.15.0`) |
| 3 | Chunking | **LangChain** (or LlamaIndex) | Scissors that cut the text into cards | ✅ `langchain 1.5.2`, `langchain-text-splitters 1.2.0` |
| 4 | Embedding | **qwen3-embedding** | Turns text into a list of 1024 numbers | ✅ `qwen3-embedding:0.6b` in Ollama (639 MB) |
| 5 | Vector DB | **ChromaDB** | The magic box that searches by meaning | ✅ `chromadb 1.5.9`, `langchain-chroma 1.2.0` |
| 6 | LLM server | **Ollama** | The app that runs AI models on your own PC | ✅ already installed, serves at `http://localhost:11434` |
| 7 | LLM model | **Llama 3.2** | The robot that writes the answer | ✅ `llama3.2:latest` (3B params, 2.0 GB) |
| – | Glue | `langchain-ollama`, `ollama` (Python) | Lets Python talk to Ollama | ✅ `langchain-ollama 1.2.0`, `ollama 0.6.5` |

**Where everything lives**

```
RAG/
├── .venv/                  ← Python 3.11 virtual environment (all packages are here)
├── data/
│   ├── SAU-EğitimÖğretimYönetmeliği.pdf     ← the source document
│   └── markdown/           ← Docling output (.md) + the exact chunks embedded (.chunks.jsonl)
├── chroma_db/              ← the vector database on disk (made by ingest.py)
├── config.py               ← every setting in one place
├── rag_core.py             ← shared code: embeddings, ChromaDB, hybrid retrieval, prompt
├── ingest.py               ← ingestion pipeline  (PDF → … → ChromaDB)
├── query.py                ← query pipeline / chat (question → … → answer)
├── evaluate.py             ← automatic test with 11 known-answer questions
├── requirements.txt / README.md
├── pro4-26.pdf             ← the assignment
└── REPORT.md / REPORT.pdf  ← this report
```

**No Docker anywhere:** ChromaDB runs *embedded* (a library inside the Python process that saves to the `chroma_db/` folder, like SQLite), and Ollama is a normal Windows app.

Activate the environment with `.\.venv\Scripts\Activate.ps1` (PowerShell).

> **Download note:** the kaysis.gov.tr link uses an ASP.NET trick called `AspxAutoDetectCookieSupport`. It redirects forever unless your client keeps **cookies**. A browser handles this by itself. With `curl` you need a cookie jar (`-c`/`-b`).

---

## 3. Each stage in detail

### Stage 1 – Input files (the "source of truth")
- **ELI5:** the book we want the robot to know.
- **Technical:** this is your **knowledge base** / **corpus**. It is **unstructured data**: a PDF stores *where letters go on a page*, not "this is a heading" or "this is a table". That is why we need a converter.
- Our document has 12 pages, **MADDE 1–…** (articles), sections (*BİRİNCİ BÖLÜM*…), bullet lists such as `a) b) c) ç)`, and a **grading table** (AA…FF).

### Stage 2 – Conversion: PDF → Markdown with **Docling**
- **ELI5:** a robot with eyes. It looks at each page, sees "that's a title, that's a list, that's a table", and rewrites it neatly.
- **Technical terms:**
  - **Document parsing / extraction**: getting text out of the PDF (`docling-parse` reads the PDF's text layer).
  - **Layout analysis**: a computer-vision model (from `docling-ibm-models`, trained on IBM's *DocLayNet* dataset) labels regions as title, paragraph, list, table, header or footer.
  - **TableFormer**: Docling's table-structure-recognition model. It rebuilds rows and columns.
  - **Reading order**: putting blocks in the order a human would read them.
  - **OCR (Optical Character Recognition)**: used only for scanned images. Our PDF already has real text.
  - **`DoclingDocument`**: Docling's internal structured format. We call `export_to_markdown()` on it.
  - **Markdown**: lightweight text formatting (`## Heading`, `- list`, `| table |`). LLMs understand it well, and it keeps **structure**.
- **Real result on your PDF:** 42,111 characters of Markdown in ~72 s on CPU (the first run also downloads Docling's models from Hugging Face). The grading table came out perfectly:

```
| Başarı Derecesi | Başarı Notu    | Harfli Başarı Notu | Katsayı |
| Pekiyi          | 90,00 - 100,00 | AA                 | 4.00    |
| Zayıf           | 50,00 - 57,99  | DD                 | 1.00    |
| Başarısız       | 0 - 39,99      | FF                 | 0.00    |
```

- **Why not just `PyPDF`?** Plain text extraction flattens tables into word soup and loses the headings. Bad input means bad chunks, which means bad answers (**garbage in, garbage out**).

```python
from docling.document_converter import DocumentConverter
md = DocumentConverter().convert("data/SAU-EğitimÖğretimYönetmeliği.pdf").document.export_to_markdown()
```

> The warning *"To support symlinks on Windows…"* is harmless. It comes from the Hugging Face model cache. Turning on Windows **Developer Mode** silences it and saves disk space.

### Stage 3 – Chunking with **LangChain**
- **ELI5:** cutting the long book into index cards. Big cards hold too much noise. Tiny cards lose the meaning. We want "one idea per card".
- **Why chunk at all?**
  1. Embedding models have a maximum input length (**context window**, measured in **tokens**, roughly word pieces).
  2. One vector for a whole book is a blurry average. Small chunks give **precise retrieval**.
  3. The LLM's **context window** is limited, so we only send the few relevant chunks.
- **Technical terms:**
  - **`chunk_size`**: the maximum length of a chunk (we used 1000 characters).
  - **`chunk_overlap`**: how much neighbouring chunks share (we used 150). This stops a sentence from being cut in half and lost.
  - **`RecursiveCharacterTextSplitter`**: tries to split on `\n\n`, then `\n`, then spaces, so splits happen at natural boundaries.
  - **`MarkdownHeaderTextSplitter`**: splits on `#`/`##` headings first and stores the heading as **metadata**. This is **structure-aware chunking**, and it is why converting to Markdown pays off.
  - Other strategies you can mention: **fixed-size**, **semantic chunking** (split where the meaning changes), and Docling's own **`HybridChunker`** (token-aware and structure-aware).
  - **LlamaIndex** is the alternative the assignment allows. It calls chunks **Nodes** and splitters **NodeParsers**.
- **Real result:** 43 heading sections → **70 chunks**.

### Stage 4 – Embedding with **qwen3-embedding**
- **ELI5:** every card gets a "GPS coordinate in meaning-land". Cards about similar things sit close together, even when they use different words ("geçme notu" ≈ "başarılı sayılma").
- **Technical terms:**
  - **Embedding**: a dense **vector** (list of floats) that represents meaning.
  - **Dimension**: the length of that list. `qwen3-embedding:0.6b` gives **1024 dimensions** (we measured this). The 4b and 8b variants are bigger and better but slower.
  - **Semantic similarity**: closeness of meaning, measured with **cosine similarity** (the angle between vectors), the **dot product**, or **L2 / Euclidean distance**.
  - **Multilingual**: Qwen3-Embedding (from Alibaba's Qwen team) supports 100+ languages, including **Turkish**. That matters, because the document is in Turkish.
  - **Bi-encoder**: the question and the documents are embedded *separately*, so documents can be embedded ahead of time.
  - Served by Ollama, so it runs **locally** (no API key, data stays on your PC).
- **Vectorization & ingestion** (the arrow label in Figure 1): computing all these vectors and **upserting** them into the DB. Real result: 70 vectors in ~25 s.

```python
from langchain_ollama import OllamaEmbeddings
emb = OllamaEmbeddings(model="qwen3-embedding:0.6b")
```

### Stage 5 – Vector database: **ChromaDB**
- **ELI5:** a toy box that, when you hold up a card, instantly hands back the 4 cards most like it.
- **Technical terms:**
  - **Vector database / vector store**: stores `(id, vector, document text, metadata)`.
  - **Collection**: a named group of vectors, like a table in SQL (ours: `"sau"`).
  - **Persistence**: `persist_directory="chroma_db"` saves to disk, so you don't re-embed every run.
  - **ANN (Approximate Nearest Neighbour) search**: finding the closest vectors fast without comparing against every vector.
  - **HNSW (Hierarchical Navigable Small World)**: the graph index Chroma uses for ANN.
  - **Distance metric**: Chroma defaults to **L2**. You can set **cosine** via collection metadata `{"hnsw:space": "cosine"}`, which is common for text.
  - **Top-k**: how many results come back (we used `k=4`).
  - **Metadata filtering**: e.g. "only chunks from heading X".
  - **Similarity search** vs. **MMR (Maximal Marginal Relevance)**: MMR picks results that are relevant *and* different from each other, so you avoid 4 near-duplicates.

```python
from langchain_chroma import Chroma
db = Chroma.from_documents(chunks, emb, collection_name="sau", persist_directory="chroma_db")
hits = db.similarity_search("Geçme notu nedir?", k=4)
```

### Stage 6 – LLM server: **Ollama**
- **ELI5:** the "game console" that runs AI models on your own computer.
- **Technical terms:**
  - **Local inference / self-hosted LLM**: no cloud, data stays private, free to use.
  - **REST API** at `http://localhost:11434` (`/api/chat`, `/api/generate`, `/api/embed`).
  - **Model pulling**: `ollama pull llama3.2` downloads a model.
  - **Quantization**: models are shrunk (e.g. 4-bit **GGUF** format) so they fit in normal RAM/VRAM. That is why Llama 3.2 is only 2 GB.
  - Ollama serves **both** models in this project: the embedder *and* the LLM.

### Stage 7 – LLM: **Llama 3.2** (Meta)
- **ELI5:** the robot that reads the 4 cards and writes a nice answer.
- **Technical terms:**
  - **LLM (Large Language Model)**: a **Transformer** neural network that predicts the next **token**.
  - `llama3.2` = the **3B-parameter**, instruction-tuned model, with a **128K-token context window**. It is **open-weight** (you can download it).
  - **Prompt / prompt template**: we build `system instructions + retrieved context + question`.
  - **Grounding**: forcing the answer to come from the context, which reduces **hallucination**.
  - **`temperature`**: randomness. Use `0` for factual Q&A.
  - **Generation**: the answer text, ideally with **citations** (which article/MADDE).

```python
from langchain_ollama import ChatOllama
llm = ChatOllama(model="llama3.2", temperature=0)
```

---

## 4. The finished project, and what we learned building it

### How to run it

```powershell
.\.venv\Scripts\Activate.ps1
python ingest.py              # build the vector DB  (≈ 20 s)
python query.py               # chat with the regulation
python evaluate.py            # automatic score
```

`ingest.py` output on your PDF:

```
▶ SAU-EğitimÖğretimYönetmeliği.pdf
  ✔ 42,111 characters of Markdown in 15.0s
  ✔ 68 chunks (avg 878 chars, max 1511)
  ✔ stored 68 vectors in 5.3s
```

`query.py` answer (it shows its **evidence** first, then the answer, then the sources):

```
❓ Sınav sonuçlarına itiraz süresi nedir?
🤖 KANIT: "Öğrenci sınav sonuçlarına itirazını sınav sonuçlarının ilanını izleyen
          5 iş günü içinde kayıtlı olduğu Bölüm Başkanına dilekçeyle yapar." (MADDE 19)
   CEVAP: 5 iş günü.
📚 Sources:  [1] rrf 0.033  MADDE 18, MADDE 19 · …
```

### Lesson 1: the first version hallucinated

The first quick test asked *"Bir dersten başarılı sayılmak için harf notu en az ne olmalıdır?"* and Llama answered **AA** ❌. The correct answer is **DD**. MADDE 16's list of letter grades says *"Bir dersten AA, BA, BB, CB, CC, DC ve DD notlarından birini alan öğrenci, o dersi başarmıştır."* The **retriever** had brought back the wrong chunk (one about YT/YZ grades), so the LLM filled the gap by guessing. In RAG, *retrieval quality limits answer quality*.

### What the final version does about it

| Fix | Kid version | Technical |
|---|---|---|
| **Contextual chunk headers** | Every card gets a sticker saying which chapter, section and article it belongs to | Each chunk's text starts with `Bölüm / Başlık / Madde`, and that header is embedded too |
| **Structure-aware chunking** | Cut along the book's own headings, not at random | `MarkdownHeaderTextSplitter` → `RecursiveCharacterTextSplitter` (1200 chars, 200 overlap) |
| **Qwen3 query instruction** | Tell the meaning-machine *what kind* of search this is | Query = `Instruct: <task>` + new line + `Query: <question>`; documents get no prefix |
| **Cosine distance** | Compare arrow directions, not lengths | `hnsw:space = cosine` in ChromaDB |
| **Hybrid search** | Two librarians, one who understands meaning and one who matches exact words, vote together | Vector search + **BM25** keyword search, merged with **Reciprocal Rank Fusion** (score = Σ 1/(60+rank)) |
| **Evidence-first prompt** | "Show me the sentence before you answer" | The model must output `KANIT:` (quote) then `CEVAP:` (answer) |
| **Best chunk last** | Put the most important card right next to the question | Context in reverse rank order (the **lost-in-the-middle** effect) |
| **Honest "I don't know"** | If it's not in the cards, say so | "Bu bilgi yönetmelikte bulunamadı." rule in the system prompt |

### Measured results (`evaluate.py`, 11 questions, k = 6)

| Retrieval mode | Right article found |
|---|---|
| vector only | 10/11 (91%) |
| MMR | 10/11 (91%) |
| **hybrid (vector + BM25)** | **11/11 (100%)** |

| Generation (with hybrid retrieval) | Correct answers |
|---|---|
| plain prompt | 8/11 (73%) |
| evidence-first prompt + best-chunk-last | 8/11 (73%) |

The evidence-first prompt did **not** raise the score on this test set. We keep it because it makes every answer **checkable**: you can see the exact sentence the model relied on, so a wrong answer is easy to catch.

### Lesson 2: retrieval is solved, the small LLM is the new bottleneck

The remaining mistakes happen **even though the correct chunk is in the prompt**. For example, Llama 3.2 (3B) reads "AA, BA, … DD" and still answers "AA". Two reasons:
- **Model size**: 3 billion parameters is small, and its reasoning over lists is weak.
- **Language**: Turkish is not one of Llama 3.2's officially supported languages.

**Next upgrades** (good ideas for the presentation): a bigger LLM (e.g. `llama3.1:8b`, switched with one setting), a bigger embedder (`qwen3-embedding:4b`), or a **cross-encoder reranker**.

---

## 5. Glossary (quick reference)

| Term | Kid version | Real meaning |
|---|---|---|
| **RAG** | Open-book exam for the robot | Retrieve relevant docs, add them to the prompt, generate |
| **LLM** | Talking robot | Large Transformer model that predicts tokens |
| **Hallucination** | Robot makes stuff up | Fluent but false output that isn't grounded in data |
| **Token** | Word piece | Unit of text the model reads (≈ ¾ of a word) |
| **Context window** | How much the robot can read at once | Max tokens per request |
| **Corpus / knowledge base** | The library | The set of source documents |
| **Extraction / parsing** | Reading the PDF | Pulling text and structure out of a file |
| **OCR** | Reading pictures of text | Optical Character Recognition |
| **Layout analysis** | Spotting titles vs tables | CV model classifying page regions |
| **Markdown** | Neat notebook format | Lightweight markup (`#`, `-`, `|`) |
| **Chunk** | Index card | Small piece of a document |
| **Chunk size / overlap** | Card size / shared edge | Max length / repeated characters between chunks |
| **Metadata** | Sticker on the card | Extra fields (source, page, heading) |
| **Embedding / vector** | Meaning-GPS coordinates | Dense float array representing semantics |
| **Dimension** | Number of coordinates | Vector length (1024 here) |
| **Cosine similarity** | How much two arrows point the same way | Similarity = cos(angle between vectors) |
| **Vector DB** | Magic card box | DB optimized for nearest-neighbour search |
| **Collection** | One drawer of the box | Named set of vectors in Chroma |
| **ANN / HNSW** | Shortcut map for finding neighbours | Approximate nearest-neighbour graph index |
| **Top-k** | How many cards to grab | Number of retrieved results |
| **Ingestion** | Filling the box | Embedding and storing documents |
| **Retriever** | Card finder | Component that runs similarity search |
| **Prompt template** | The note we hand the robot | Structured input: instructions + context + question |
| **Grounding** | "Only use these cards!" | Constraining output to provided context |
| **Reranker** | Second, pickier card judge | Cross-encoder that re-scores retrieved chunks |
| **Quantization** | Shrinking the robot's brain | Lower-precision weights (e.g. 4-bit) |
| **Ollama** | AI game console | Local model server with a REST API |
| **Open-weight** | Recipe is public | Model weights downloadable (Llama, Qwen) |

---

## 6. Ideas to go further

1. A web interface with **Streamlit** or **Gradio** for a nicer in-class demo.
2. Add more PDFs to `data/` (other SAÜ regulations) and re-run `ingest.py`. The pipeline handles several documents, and re-ingesting a file replaces its old chunks.
3. Grow the evaluation set in `evaluate.py`, and compare settings: `python evaluate.py --mode vector` vs `--mode hybrid`, or different `--k` values.
4. Try `$env:LLM_MODEL="llama3.1:8b"` (after `ollama pull llama3.1:8b`) to see how much a bigger generator helps.
