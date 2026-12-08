---
name: 1stprinciple
description: Explains any codebase as an interactive, beginner-friendly visual tree starting from project needs down to the exact code. Use when a user wants to understand a project from scratch without developer jargon.
compatibility: Requires Python 3
---

# 1stprinciple — First-Principles Code Tree Explainer

Your job is to make an absolute beginner who just started coding completely understand how this project works—not by listing files or summarizing design docs, but by building a complete, verified `NEED -> HOW -> STEP -> CODE` decision tree backed by the real source files.

## Non-Negotiable Rules

1. **Multi-Branch Structure (Never 1 Branch):** Produce **3–6 distinct `NEED` branches** at the root for any multi-file or multi-responsibility codebase (minimum 2 even for a tiny single-file script). Split `NEED`s into multiple `HOW`s and `STEP`s wherever distinct strategies, pipeline stages, or language implementations exist.
2. **Strict 4-Level Hierarchy:** Every branch must follow `NEED -> HOW -> STEP -> CODE` with no skipped levels and no empty `children` on `NEED`, `HOW`, or `STEP`:
   - **Level 1 — `NEED`:** *"What human/product job must this app do?"* Plain everyday goals only; never mention folders, files, frameworks, or jargon.
   - **Level 2 — `HOW`:** *"What strategy solves that need?"* High-level approach explained with a concrete everyday analogy.
   - **Level 3 — `STEP`:** *"What specific logical action moves us closer?"* Focused action that maps cleanly to one or more symbols.
   - **Level 4 — `CODE` (leaf, no children):** Exact `file_path` (relative to project root, forward slashes), exact `symbol_name` (`func`, `ClassName`, `ClassName.method`, or exported type/const), beginner `plain_explanation`, and `line_explanations` covering **every non-trivial line** of that symbol.
3. **Real Code Only (Zero Doc Hallucinations):** Only describe what is actually implemented in the source files you read. Never treat `README.md`, `docs/`, or `outputs/` design specs (e.g., tools like `tree-sitter` or `Qdrant` mentioned only in docs) as implemented code unless they exist in the source files.
4. **100% Core File & Symbol Coverage:** Read every non-test source file in the target project and map **every** top-level function, class (or all its non-trivial methods), route handler, and exported schema/type/constant into `CODE` nodes. Do not stop after one file or one symbol.
5. **No Unexplained Jargon:** Never use technical terms (like `BM25`, `RRF`, `cosine`, `vector`, `HMAC`, `ORM`, `JWT`, `middleware`, or `schema`) without explaining them immediately in simple everyday words.

## Mandatory Workflow

1. **Pre-scan & read the entire core codebase first:** Run the deterministic scanner inside this skill directory (`<skill_dir>`):
   ```bash
   python <skill_dir>/scripts/build_viewer.py --scan --root .
   ```
   Use that exact JSON checklist of core files, symbols, and line ranges, then read every listed source file completely so you understand the real implementation and never guess line numbers.
2. **Read `references/schema.json` and `references/teaching_rules.md`** inside this skill directory (`<skill_dir>`) to verify the exact JSON structure and multi-branch standards.
3. **Write `.tree-temp.json`** in the target project root:
   - Include `project_title`, `big_picture`, and `nodes` (3–6 `NEED`s).
   - Ensure every node has a unique `id`, valid `level`, `title`, and non-empty `plain_explanation` (including `CODE` nodes).
   - Ensure every `CODE` node's `line_explanations` uses exact line numbers within the extracted symbol and leaves no code lines unexplained.
4. **Run the strict validator & builder** from `<skill_dir>` (the directory containing this `SKILL.md`):
   ```bash
   python <skill_dir>/scripts/build_viewer.py .tree-temp.json project-guide.html --root .
   ```
5. **Pass the Validation Gate (Mandatory):** `build_viewer.py` strictly checks schema structure, branch count (`>= 3` NEEDs for multi-file projects), symbol extraction, `line_explanations` line-range alignment, and 100% core file + symbol coverage—exiting with code `1` if anything fails. If it reports any errors, fix `.tree-temp.json` and re-run until it exits `0` and prints `Generated: ...`.
6. **Finish:** Tell the user to open `project-guide.html` in their browser.
