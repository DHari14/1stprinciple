# Teaching Rules & Examples

This guide shows how to turn any real codebase into a complete, multi-branch, beginner-friendly `NEED -> HOW -> STEP -> CODE` tree.

## Good vs. Bad Output

### Bad (Do NOT produce this)
- **Single-branch collapse:** Only 1 `NEED` -> 1 `HOW` -> 1 `STEP` -> 1 `CODE` node. This leaves most of the app unexplained.
- **Inventing unbuilt features from docs:** Claiming "parses files with tree-sitter" when the actual `.py`/`.ts` files use a hardcoded sample list. Always describe what the code *really* executes.
- **Skipping files or symbols:** Mapping `Chunk` in `code/main.py` and ignoring `DenseIndex`, `BM25Index`, `rrf`, `rerank`, `server.ts`, or `main.ts`.
- **Missing fields or wrong lines:** Omitting `plain_explanation` on `CODE` nodes, using old `line_by_line_story` instead of `line_explanations`, or guessing line numbers outside the symbol.
- **Unexplained jargon:** Writing "computes cosine similarity over TF-IDF/BM25 vectors via RRF" without explaining what those mean in everyday words.

### Good (Target Standard)
- **3–6 distinct `NEED` branches** covering every major responsibility of the codebase.
- **Natural sub-branching** when one Need uses multiple strategies (`HOW`), steps (`STEP`), or implementations (`CODE`, e.g., Python script + TypeScript API).
- **100% coverage** of core source files and their top-level functions/classes/routes/schemas.
- **Exact `line_explanations`** matching the real line numbers of each extracted symbol.

---

## Multi-Branch Example (Mini Search App)

Notice how the root splits into multiple `NEED`s, a `NEED` can split into multiple `HOW`s or `STEP`s, and a `STEP` can point to multiple `CODE` nodes:

```json
{
  "project_title": "Mini Code Search",
  "big_picture": "Indexes sample code snippets by meaning and exact words, merges both rankings, and serves results over an HTTP endpoint.",
  "nodes": [
    {
      "id": "need-1",
      "level": "NEED",
      "title": "Store Code Snippets with Clear Locations",
      "plain_explanation": "Before searching anything, the app needs a standard card format for each code snippet so results can link back to the exact repo, file, and line range.",
      "children": [
        {
          "id": "how-1a",
          "level": "HOW",
          "title": "Use a Standard Snippet Card + Sample Deck",
          "plain_explanation": "Like library index cards: every code snippet stores its repo name, file path, line numbers, function name, and code text in one uniform shape.",
          "children": [
            {
              "id": "step-1a-1",
              "level": "STEP",
              "title": "Define the snippet card shape and location label",
              "plain_explanation": "Bundle snippet metadata together and format a 'repo/file:start-end' citation string.",
              "children": [
                {
                  "id": "code-1a-1",
                  "level": "CODE",
                  "title": "Snippet card class: Chunk",
                  "plain_explanation": "Defines each searchable code snippet and builds its 'repo/path:start-end' citation anchor.",
                  "file_path": "code/main.py",
                  "symbol_name": "Chunk",
                  "line_explanations": [
                    { "lines": "26-34", "explanation": "Uses `@dataclass` to store `repo`, `path`, `start_line`, `end_line`, `symbol`, `body`, and optional `summary`." },
                    { "lines": "36-37", "explanation": "`anchor()` builds a short citation string like `uploader/services/retry.go:122-148`." }
                  ]
                }
              ]
            }
          ]
        }
      ]
    },
    {
      "id": "need-2",
      "level": "NEED",
      "title": "Search by Meaning and by Exact Keywords",
      "plain_explanation": "Searching by meaning catches related concepts even with different words, while exact keyword search catches exact function or error names.",
      "children": [
        {
          "id": "how-2a",
          "level": "HOW",
          "title": "Turn Text into Fingerprints (Vectors) for Meaning Search",
          "plain_explanation": "Like plotting books on a map by topic: similar text produces fingerprints pointing in a similar direction, measured by cosine similarity (angle overlap).",
          "children": [
            {
              "id": "step-2a-1",
              "level": "STEP",
              "title": "Convert text into normalized number lists",
              "plain_explanation": "Hash each word into buckets and scale the list to length 1 so long and short texts compare fairly.",
              "children": [
                {
                  "id": "code-2a-1",
                  "level": "CODE",
                  "title": "Fingerprint builder: fake_embed()",
                  "plain_explanation": "Deterministically converts text into a 64-number fingerprint vector without external AI APIs.",
                  "file_path": "code/main.py",
                  "symbol_name": "fake_embed",
                  "line_explanations": [
                    { "lines": "66-68", "explanation": "Creates a list of 64 zeros to hold the fingerprint." },
                    { "lines": "69-72", "explanation": "Splits text into lowercase words, hashes each word with MD5, and adds weights to two buckets." },
                    { "lines": "73-74", "explanation": "Divides every number by the vector length so scores stay comparable." }
                  ]
                }
              ]
            }
          ]
        },
        {
          "id": "how-2b",
          "level": "HOW",
          "title": "Score Exact Word Matches Using Rarity (BM25)",
          "plain_explanation": "Like a smart book index: rare words like `rank_fusion` earn much higher points than common words like `return`, and matches in the symbol name count extra.",
          "children": [
            {
              "id": "step-2b-1",
              "level": "STEP",
              "title": "Split text into lowercase search words",
              "plain_explanation": "Extract clean lowercase alphanumeric tokens before indexing or searching.",
              "children": [
                {
                  "id": "code-2b-1",
                  "level": "CODE",
                  "title": "Word splitter: tokenize()",
                  "plain_explanation": "Extracts lowercase word tokens from any string.",
                  "file_path": "code/main.py",
                  "symbol_name": "tokenize",
                  "line_explanations": [
                    { "lines": "100-101", "explanation": "Lowercases `text` and returns all `\\w+` word matches." }
                  ]
                }
              ]
            }
          ]
        }
      ]
    },
    {
      "id": "need-3",
      "level": "NEED",
      "title": "Merge Results and Answer User Queries",
      "plain_explanation": "Combine both search lists fairly and return the highest-confidence snippets with citations.",
      "children": [
        {
          "id": "how-3a",
          "level": "HOW",
          "title": "Combine Rankings by Position, Not Raw Score",
          "plain_explanation": "Because meaning scores and keyword scores use different scales, rank fusion awards points based on rank (`1 / (60 + rank)`) so items near the top of both lists win.",
          "children": [
            {
              "id": "step-3a-1",
              "level": "STEP",
              "title": "Fuse dense and sparse rankings",
              "plain_explanation": "Loop through both ranked lists, add each item's rank score by citation anchor, and sort highest first.",
              "children": [
                {
                  "id": "code-3a-1",
                  "level": "CODE",
                  "title": "Rank merger: rrf()",
                  "plain_explanation": "Applies Reciprocal Rank Fusion to merge dense and BM25 hit lists.",
                  "file_path": "code/main.py",
                  "symbol_name": "rrf",
                  "line_explanations": [
                    { "lines": "150-153", "explanation": "Initializes score totals and lookup maps keyed by each chunk's citation anchor." },
                    { "lines": "154-159", "explanation": "Adds `1 / (k_rrf + rank + 1)` from both `dense` and `sparse` lists." },
                    { "lines": "160-161", "explanation": "Sorts anchors by combined score descending and returns `(Chunk, score)` pairs." }
                  ]
                }
              ]
            }
          ]
        }
      ]
    }
  ]
}
```

---

## Level Cheat Sheet

- **NEED (Level 1):** *"What human job must this app do?"* — Plain everyday purpose, zero library or folder names.
- **HOW (Level 2):** *"What strategy solves that job?"* — High-level approach + real-world analogy.
- **STEP (Level 3):** *"What concrete action executes part of that strategy?"* — Focused sub-step leading straight to code.
- **CODE (Level 4):** *"Which exact symbol runs it, and what does every line do?"* — Real `file_path`, `symbol_name`, `plain_explanation`, and complete `line_explanations`.
