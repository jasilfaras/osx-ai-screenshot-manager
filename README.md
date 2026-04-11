<div align="center">

# Screenshot Manager

### Stop searching folders. Start searching your mind.

> [!NOTE]
> **Work in Progress**: This project is currently under active development. Core features are functional, but expect breaking changes as we stabilize the API.

[![macOS](https://img.shields.io/badge/Platform-macOS-000000?style=for-the-badge&logo=apple&logoColor=white)](https://apple.com)
[![Tauri v2](https://img.shields.io/badge/Framework-Tauri_v2-FFC131?style=for-the-badge&logo=tauri&logoColor=white)](https://tauri.app)
[![Rust](https://img.shields.io/badge/Language-Rust-dea584?style=for-the-badge&logo=rust&logoColor=white)](https://rust-lang.org)
[![Svelte](https://img.shields.io/badge/Frontend-SvelteKit-ff3e00?style=for-the-badge&logo=svelte&logoColor=white)](https://kit.svelte.dev)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](https://opensource.org/licenses/MIT)

<br/>

**Screenshot Manager** is a lightning-fast, privacy-first utility that allows you to search through your screenshots using natural language and high-fidelity OCR. Everything happens directly on your machine.

</div>

---

## Key Features

<table align="center" style="width: 100%; border: none; border-collapse: collapse;">
  <tr style="border: none;">
    <td style="border: none; width: 33%; padding: 20px;" align="center">
      <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#2563eb" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/><path d="M11 8v6"/><path d="M8 11h6"/></svg>
      <h4>Hybrid Search</h4>
      <p>Search by literal text (Apple Vision OCR) or visual concepts (Moondream VLM).</p>
    </td>
    <td style="border: none; width: 33%; padding: 20px;" align="center">
      <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#7c3aed" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10"/><path d="m9 12 2 2 4-4"/></svg>
      <h4>Privacy First</h4>
      <p>Your screenshots never leave your disk. Indexing and inference are 100% offline.</p>
    </td>
    <td style="border: none; width: 33%; padding: 20px;" align="center">
      <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#dc2626" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/></svg>
      <h4>Native Performance</h4>
      <p>Built with Tauri v2 and Rust for a tiny footprint and blazing speed.</p>
    </td>
  </tr>
</table>

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | SvelteKit, TailwindCSS, Lucide Icons |
| **App Framework** | Tauri v2 (Rust) |
| **Backend API** | FastAPI |
| **Vector DB** | ChromaDB (HNSW with Cosine Similarity) |
| **Vision Model** | Moondream2 (via Ollama) |
| **Embeddings** | Nomic-Embed-Text (via Ollama) |
| **OCR Engine** | Apple Vision Framework (Native macOS) |

---

## Architecture

The app uses a **Dual-Engine Pipeline** to ensure you find exactly what you're looking for:

1.  **The Crawler:** A specialized background worker that audits your screenshots folder.
2.  **The Hybrid Indexer:**
    *   **Apple Vision** extracts high-fidelity literal text for 1:1 matching.
    *   **Moondream** analyzes the UI context (e.g., "A VS Code window with Python code").
3.  **The Search Engine:** Uses **Cosine Similarity** to match your natural language searches against a 768-dimensional vector space.

---

## Technical Highlight: Handling "Ghost Spaces"

Recent versions of macOS save screenshots with **Narrow No-Break Spaces** (`U+202F`) in the filenames. This results in standard Webkit asset protocols failing to resolve the paths in Tauri. 

Screenshot Manager handles this by using a custom **Memory Blob Pattern**: it reads raw binary bytes directly through a Rust-to-JS bridge, bypassing the local asset protocol and ensuring 100% rendering reliability for Apple's default naming conventions.

---

## Getting Started

### Prerequisites
*   [Ollama](https://ollama.com/) installed and running.
*   Python 3.12+ and Node.js.
*   macOS (for native Apple Vision OCR support).

### Installation

1.  **Clone and install dependencies:**
    ```bash
    git clone https://github.com/yourusername/screenshot-manager.git
    cd screenshot-manager
    npm install
    pip install -r requirements.txt
    ```

2.  **Pull local AI models:**
    ```bash
    ollama pull moondream
    ollama pull nomic-embed-text
    ```

3.  **Launch:**
    ```bash
    npm run tauri dev
    ```

---

## License

Distributed under the MIT License. See `LICENSE` for more information.

---

<div align="center">
Built with ❤️ and Local AI.
</div>
