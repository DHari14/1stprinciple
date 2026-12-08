#!/usr/bin/env python3
"""
build_viewer.py

Reads a .tree-temp.json file, validates structure, line alignment, and full
codebase coverage, extracts real source code snippets from the repository, and
injects everything into assets/viewer_template.html to produce project-guide.html.

Usage:
    python scripts/build_viewer.py --scan [--root <project_root>]
    python scripts/build_viewer.py <input.json> <output.html> [--root <project_root>] [--no-strict]
"""

import argparse
import ast
import fnmatch
import json
import os
import re
import sys

SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
    ".next",
    ".turbo",
    "coverage",
    "tests",
    "test",
    "__tests__",
    "spec",
    "specs",
    "notebook",
    "notebooks",
    "docs",
    "assets",
    "outputs",
    "terraform",
}

SKIP_FILE_GLOBS = (
    "*.test.*",
    "*.spec.*",
    "test_*.py",
    "*_test.py",
    "conftest.py",
    "setup.py",
    "*.d.ts",
    "*.config.*",
)

CODE_EXTS = {".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".rs", ".java"}
CLOSING_TOKENS = {"}", "]", "}", ");", "};", "];", "});", "})"}
NEXT_LEVEL = {"NEED": "HOW", "HOW": "STEP", "STEP": "CODE"}
LINE_RANGE_RE = re.compile(r"^(\d+)(?:-(\d+))?$")


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def is_ignored_file(rel_path):
    name = os.path.basename(rel_path)
    return any(fnmatch.fnmatch(name, pat) for pat in SKIP_FILE_GLOBS)


def extract_symbol_code(file_path, symbol_name):
    """Extract exact source lines for symbol_name from file_path.

    Returns (numbered_code, start_line, end_line, error_msg).
    """
    if not os.path.exists(file_path):
        return None, None, None, f"File not found: {file_path}"

    try:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except Exception as e:
        return None, None, None, f"Error reading {file_path}: {e}"

    if not symbol_name or not symbol_name.strip():
        return None, None, None, f"Empty symbol_name for {file_path}"

    search_start = 0
    search_end = len(lines)
    target_symbol = symbol_name.strip()
    in_class = False

    if "." in target_symbol:
        cls_name, target_symbol = target_symbol.split(".", 1)
        cls_pat = rf"^\s*(?:export\s+(?:default\s+)?)?(?:abstract\s+)?class\s+{re.escape(cls_name)}\b"
        cls_idx = None
        for i, line in enumerate(lines):
            if re.search(cls_pat, line):
                cls_idx = i
                break
        if cls_idx is None:
            return None, None, None, f"Class '{cls_name}' not found in {file_path}"
        cls_indent = len(lines[cls_idx]) - len(lines[cls_idx].lstrip())
        search_start = cls_idx + 1
        in_class = True
        for i in range(search_start, len(lines)):
            stripped = lines[i].strip()
            if not stripped or stripped.startswith(("#", "//", "/*", "*", "@")):
                continue
            indent = len(lines[i]) - len(lines[i].lstrip())
            if indent <= cls_indent:
                search_end = i + (1 if stripped in CLOSING_TOKENS else 0)
                break

    patterns = [
        rf"^\s*(?:async\s+)?(?:def|class)\s+{re.escape(target_symbol)}\b",
        rf"^\s*(?:export\s+(?:default\s+)?)?(?:async\s+)?(?:abstract\s+)?(?:function|class|const|let|var|type|interface|enum)\s+{re.escape(target_symbol)}\b",
        rf"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:fn|func|struct|enum|trait|impl|type)\s+{re.escape(target_symbol)}\b",
        rf"^\s*{re.escape(target_symbol)}\s*(?::[^=]+)?=",
    ]
    if in_class:
        patterns.insert(
            1,
            rf"^\s*(?:(?:public|private|protected|static|async|readonly|override)\s+)*(?:get\s+|set\s+)?{re.escape(target_symbol)}\s*(?:<[^>]*>)?\s*\(",
        )

    def_idx = None
    for i in range(search_start, search_end):
        for pat in patterns:
            if re.search(pat, lines[i]):
                def_idx = i
                break
        if def_idx is not None:
            break

    if def_idx is None:
        return None, None, None, f"Symbol '{symbol_name}' not found in {file_path}"

    def_indent = len(lines[def_idx]) - len(lines[def_idx].lstrip())

    # Include immediately preceding Python/TS decorators at the same indentation
    start_idx = def_idx
    while start_idx > search_start:
        prev = lines[start_idx - 1]
        prev_stripped = prev.lstrip()
        prev_indent = len(prev) - len(prev_stripped)
        if prev_stripped.startswith("@") and prev_indent == def_indent:
            start_idx -= 1
        else:
            break

    is_python = file_path.lower().endswith(".py")
    next_def_re = re.compile(
        r"^\s*(?:@|export\s+|async\s+|def\s+|class\s+|function\s+|const\s+|let\s+|var\s+|type\s+|interface\s+|enum\s+|pub\s+|fn\s+|func\s+|#\s*-{3,}|//\s*-{3,})"
    )

    collected = []
    for i in range(start_idx, len(lines)):
        line = lines[i]
        if i > def_idx:
            stripped = line.strip()
            if stripped and (len(line) - len(line.lstrip())) <= def_indent:
                if stripped in CLOSING_TOKENS:
                    collected.append(line)
                    break
                if next_def_re.match(line):
                    break
                if is_python and not stripped.startswith((")", "]", "}", "elif ", "else:", "except", "finally:")):
                    # Check that the definition header didn't leave brackets open before ending
                    header_text = "\n".join(lines[def_idx:i])
                    if header_text.count("(") <= header_text.count(")") and header_text.count("[") <= header_text.count("]"):
                        break
        collected.append(line)
        if i == def_idx and line.strip().endswith(";") and line.count("{") == line.count("}"):
            break

    # Trim trailing blank lines and inter-symbol separator comments at indent <= def_indent
    while collected:
        tail = collected[-1]
        tail_stripped = tail.strip()
        tail_indent = len(tail) - len(tail.lstrip())
        if not tail_stripped or (tail_indent <= def_indent and tail_stripped.startswith(("#", "//"))):
            collected.pop()
        else:
            break

    start_line = start_idx + 1
    end_line = start_idx + len(collected)
    numbered = [f"{start_idx + idx + 1:4d} | {line}" for idx, line in enumerate(collected)]
    return "\n".join(numbered), start_line, end_line, None


def process_node(node, project_root, errors):
    """Recursively process nodes, attaching extracted code to CODE-level nodes."""
    result = dict(node)

    if node.get("level") == "CODE":
        file_path = node.get("file_path", "")
        symbol_name = node.get("symbol_name", "")
        if file_path:
            full_path = file_path if os.path.isabs(file_path) else os.path.normpath(os.path.join(project_root, file_path))
            abs_root = os.path.abspath(project_root)
            abs_file = os.path.abspath(full_path)
            if os.path.commonpath([abs_root, abs_file]) != abs_root:
                msg = f"file_path escapes project root: {file_path}"
                errors.append(f"CODE node '{node.get('id', '?')}': {msg}")
                result["extracted_code"] = f"// {msg}"
            else:
                code, start_line, end_line, err = extract_symbol_code(full_path, symbol_name)
                if err:
                    errors.append(f"CODE node '{node.get('id', '?')}': {err}")
                    result["extracted_code"] = f"// {err}"
                else:
                    result["extracted_code"] = code
                    result["_line_bounds"] = (start_line, end_line)
                result["resolved_file_path"] = full_path

    if "children" in node and isinstance(node["children"], list):
        result["children"] = [process_node(child, project_root, errors) for child in node["children"]]

    if "nodes" in node and isinstance(node["nodes"], list):
        result["nodes"] = [process_node(child, project_root, errors) for child in node["nodes"]]

    return result


def discover_core_symbols(project_root):
    """Discover core source files and their top-level required symbols.

    Returns dict: {norm_rel_path: {"symbols": [...], "classes": {cls_name: [method_names]}}}
    """
    inventory = {}
    for root_dir, dirs, files in os.walk(project_root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for fname in sorted(files):
            if os.path.splitext(fname)[1].lower() not in CODE_EXTS:
                continue
            full_path = os.path.join(root_dir, fname)
            rel = os.path.relpath(full_path, project_root).replace("\\", "/")
            if is_ignored_file(rel):
                continue

            symbols = []
            classes = {}
            ext = os.path.splitext(fname)[1].lower()
            try:
                with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
            except OSError:
                inventory[rel] = {"symbols": [], "classes": {}}
                continue

            lines = content.splitlines()
            if ext == ".py":
                try:
                    tree = ast.parse(content)
                    for item in tree.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            symbols.append(item.name)
                        elif isinstance(item, ast.ClassDef):
                            symbols.append(item.name)
                            methods = []
                            for m in item.body:
                                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and not m.name.startswith("__"):
                                    span = (getattr(m, "end_lineno", m.lineno) - m.lineno + 1)
                                    if span >= 4:
                                        methods.append(m.name)
                            classes[item.name] = methods
                        elif isinstance(item, (ast.Assign, ast.AnnAssign)):
                            span = (getattr(item, "end_lineno", item.lineno) - item.lineno + 1)
                            if span >= 3:
                                targets = item.targets if isinstance(item, ast.Assign) else [item.target]
                                for t in targets:
                                    if isinstance(t, ast.Name) and t.id.isupper():
                                        symbols.append(t.id)
                except SyntaxError:
                    pass
            elif ext in {".ts", ".tsx", ".js", ".jsx"}:
                fn_cls_re = re.compile(r"^(?:export\s+(?:default\s+)?)?(?:async\s+)?(?:abstract\s+)?(?:function|class)\s+([A-Za-z_]\w*)")
                exp_re = re.compile(r"^export\s+(?:type|interface|enum|const)\s+([A-Za-z_]\w*)")
                const_re = re.compile(r"^const\s+([A-Z][A-Z0-9_]{2,})\s*[:=]")
                cls_re = re.compile(r"^(?:export\s+(?:default\s+)?)?(?:abstract\s+)?class\s+([A-Za-z_]\w*)")
                method_re = re.compile(r"^  (?:(?:public|private|protected|static|async|readonly|override)\s+)*(?:get\s+|set\s+)?([A-Za-z_]\w*)\s*(?:<[^>]*>)?\s*\(")
                cur_cls = None
                for idx, line in enumerate(lines):
                    if cur_cls:
                        if line.strip() == "}" and not line.startswith(" "):
                            cur_cls = None
                        else:
                            mm = method_re.match(line)
                            if mm and mm.group(1) not in {"constructor", "if", "for", "while", "switch", "catch"}:
                                classes[cur_cls].append(mm.group(1))
                    cm = cls_re.match(line)
                    if cm:
                        cur_cls = cm.group(1)
                        classes[cur_cls] = []
                        symbols.append(cur_cls)
                        continue
                    m = fn_cls_re.match(line) or exp_re.match(line)
                    if m:
                        symbols.append(m.group(1))
                        continue
                    mc = const_re.match(line)
                    if mc and idx + 1 < len(lines) and not line.strip().endswith(";"):
                        symbols.append(mc.group(1))
            elif ext == ".go":
                for m in re.finditer(r"^(?:func|type)\s+(?:\([^)]+\)\s+)?([A-Za-z_]\w*)", content, re.M):
                    symbols.append(m.group(1))
            elif ext == ".rs":
                for m in re.finditer(r"^(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:fn|struct|enum|trait)\s+([A-Za-z_]\w*)", content, re.M):
                    symbols.append(m.group(1))

            line_ranges = {}
            for sym in symbols:
                _, s_line, e_line, err = extract_symbol_code(full_path, sym)
                if not err:
                    line_ranges[sym] = f"{s_line}-{e_line}"
            method_ranges = {}
            for cls_name, methods in classes.items():
                for m_name in methods:
                    key = f"{cls_name}.{m_name}"
                    _, s_line, e_line, err = extract_symbol_code(full_path, key)
                    if not err:
                        method_ranges[key] = f"{s_line}-{e_line}"

            inventory[rel] = {
                "symbols": symbols,
                "classes": classes,
                "line_ranges": line_ranges,
                "method_ranges": method_ranges,
            }
    return inventory


def lang_family(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".py":
        return "py"
    if ext in {".ts", ".tsx", ".js", ".jsx"}:
        return "js"
    return ext


def compute_code_links(processed_tree, project_root):
    """Build cross-reference links between CODE nodes based on symbol usage."""
    code_nodes = []

    def collect(node):
        if not isinstance(node, dict):
            return
        if node.get("level") == "CODE" and node.get("id") and node.get("extracted_code"):
            code_nodes.append(node)
        for k in ("children", "nodes"):
            for c in node.get(k, []) or []:
                collect(c)

    collect(processed_tree)

    file_texts = {}
    for n in code_nodes:
        fp = n.get("file_path", "")
        if fp and fp not in file_texts:
            full = fp if os.path.isabs(fp) else os.path.normpath(os.path.join(project_root, fp))
            try:
                with open(full, "r", encoding="utf-8", errors="replace") as f:
                    file_texts[fp] = f.read()
            except OSError:
                file_texts[fp] = ""

    sym_counts_by_lang = {}
    for n in code_nodes:
        fam = lang_family(n.get("file_path", ""))
        base = n.get("symbol_name", "").split(".")[-1]
        sym_counts_by_lang[(fam, base)] = sym_counts_by_lang.get((fam, base), 0) + 1

    links = []
    seen = set()
    for src in code_nodes:
        src_fp = src.get("file_path", "")
        src_fam = lang_family(src_fp)
        src_file_text = file_texts.get(src_fp, "")
        code_body = "\n".join(
            l.split("|", 1)[1] if "|" in l else l
            for l in src.get("extracted_code", "").splitlines()
        )
        for dst in code_nodes:
            if src["id"] == dst["id"]:
                continue
            dst_fp = dst.get("file_path", "")
            if lang_family(dst_fp) != src_fam:
                continue
            dst_sym = dst.get("symbol_name", "")
            base = dst_sym.split(".")[-1]
            if len(base) < 3:
                continue
            if src_fp != dst_fp:
                dst_stem = os.path.splitext(os.path.basename(dst_fp))[0]
                imported = bool(
                    re.search(rf"""(?:from|import|require)\b[^\n]*\b{re.escape(dst_stem)}\b""", src_file_text)
                )
                if not imported:
                    continue
            if base == "main" and src_fp != dst_fp:
                continue
            if re.search(rf"\b{re.escape(base)}\b", code_body):
                edge = (src["id"], dst["id"])
                if edge not in seen:
                    seen.add(edge)
                    links.append({"source": src["id"], "target": dst["id"], "symbol": dst_sym})
    return links


def is_trivial_code_line(code_part):
    s = code_part.strip()
    if not s or s in CLOSING_TOKENS:
        return True
    if s.startswith(("#", "//", "/*", "*", "*/", '"""', "'''")):
        return True
    return False


def validate_tree(tree_data, processed_tree, project_root):
    """Run strict schema, hierarchy, line-alignment, and coverage checks."""
    errors = []

    if not isinstance(tree_data, dict):
        return ["Root JSON value must be an object."]

    for field in ("project_title", "big_picture"):
        val = tree_data.get(field)
        if not isinstance(val, str) or len(val.strip()) < 2:
            errors.append(f"Root field '{field}' must be a non-empty string.")

    nodes = tree_data.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        errors.append("Root field 'nodes' must be a non-empty array of NEED nodes.")
        return errors

    inventory = discover_core_symbols(project_root)
    total_symbols = sum(len(v["symbols"]) for v in inventory.values())
    min_needs = 3 if (len(inventory) > 1 or total_symbols >= 6) else (2 if total_symbols >= 2 else 1)
    if len(nodes) < min_needs:
        errors.append(
            f"Too few NEED branches: found {len(nodes)}, require at least {min_needs} "
            f"(codebase has {len(inventory)} core files and {total_symbols} symbols; never collapse into 1 branch)."
        )

    seen_ids = set()
    mapped_by_file = {}

    def walk(node, proc_node, expected_level):
        if not isinstance(node, dict):
            errors.append(f"Expected {expected_level} object, got {type(node).__name__}.")
            return

        nid = node.get("id")
        if not isinstance(nid, str) or not nid.strip():
            errors.append(f"{expected_level} node is missing a non-empty string 'id'.")
            nid = "?"
        elif nid in seen_ids:
            errors.append(f"Duplicate node id '{nid}'.")
        else:
            seen_ids.add(nid)

        level = node.get("level")
        if level != expected_level:
            errors.append(f"Node '{nid}' has level '{level}', expected '{expected_level}'.")

        for req_text in ("title", "plain_explanation"):
            txt = node.get(req_text)
            if not isinstance(txt, str) or not txt.strip():
                errors.append(f"{expected_level} node '{nid}' is missing non-empty '{req_text}'.")

        if expected_level == "CODE":
            if node.get("children"):
                errors.append(f"CODE node '{nid}' must not have children.")
            fp = node.get("file_path")
            sym = node.get("symbol_name")
            if not isinstance(fp, str) or not fp.strip():
                errors.append(f"CODE node '{nid}' is missing 'file_path'.")
            if not isinstance(sym, str) or not sym.strip():
                errors.append(f"CODE node '{nid}' is missing 'symbol_name'.")
            if isinstance(fp, str) and fp.strip() and isinstance(sym, str) and sym.strip():
                norm_fp = os.path.normpath(fp).replace("\\", "/")
                mapped_by_file.setdefault(norm_fp, set()).add(sym.strip())

            line_exps = node.get("line_explanations")
            if not isinstance(line_exps, list) or not line_exps:
                errors.append(f"CODE node '{nid}' must have a non-empty 'line_explanations' array.")
            else:
                bounds = proc_node.get("_line_bounds")
                covered_lines = set()
                for idx, entry in enumerate(line_exps):
                    if not isinstance(entry, dict):
                        errors.append(f"CODE node '{nid}' line_explanations[{idx}] must be an object.")
                        continue
                    lines_spec = str(entry.get("lines", "")).strip()
                    exp = entry.get("explanation")
                    if not isinstance(exp, str) or not exp.strip():
                        errors.append(f"CODE node '{nid}' line_explanations[{idx}] has empty 'explanation'.")
                    m = LINE_RANGE_RE.match(lines_spec)
                    if not m:
                        errors.append(f"CODE node '{nid}' line_explanations[{idx}] has invalid 'lines': '{lines_spec}'.")
                        continue
                    start_l = int(m.group(1))
                    end_l = int(m.group(2) or start_l)
                    if start_l > end_l:
                        errors.append(f"CODE node '{nid}' line_explanations[{idx}] has start > end: '{lines_spec}'.")
                        continue
                    if bounds:
                        ext_start, ext_end = bounds
                        if start_l < ext_start or end_l > ext_end:
                            errors.append(
                                f"CODE node '{nid}' line_explanations[{idx}] range '{lines_spec}' is outside "
                                f"extracted symbol lines {ext_start}-{ext_end} ({fp}:{sym})."
                            )
                    covered_lines.update(range(start_l, end_l + 1))

                if bounds and proc_node.get("extracted_code"):
                    uncovered_code_lines = []
                    for raw_line in proc_node["extracted_code"].splitlines():
                        if "|" not in raw_line:
                            continue
                        num_str, code_part = raw_line.split("|", 1)
                        line_no = int(num_str.strip())
                        if line_no not in covered_lines and not is_trivial_code_line(code_part):
                            uncovered_code_lines.append(line_no)
                    if uncovered_code_lines:
                        preview = ", ".join(str(x) for x in uncovered_code_lines[:10])
                        extra = "..." if len(uncovered_code_lines) > 10 else ""
                        errors.append(
                            f"CODE node '{nid}' ({fp}:{sym}) leaves lines [{preview}{extra}] uncovered by line_explanations."
                        )
        else:
            children = node.get("children")
            proc_children = proc_node.get("children", [])
            if not isinstance(children, list) or not children:
                errors.append(f"{expected_level} node '{nid}' must have at least one {NEXT_LEVEL[expected_level]} child.")
            else:
                for c, pc in zip(children, proc_children):
                    walk(c, pc, NEXT_LEVEL[expected_level])

    for n, pn in zip(nodes, processed_tree.get("nodes", [])):
        walk(n, pn, "NEED")

    # Full core file & symbol coverage check
    uncovered_files = sorted(f for f in inventory if f not in mapped_by_file)
    if uncovered_files:
        errors.append(
            f"Unreferenced core source files ({len(uncovered_files)}): {', '.join(uncovered_files)}"
        )

    for rel_file, info in sorted(inventory.items()):
        if rel_file not in mapped_by_file:
            continue
        mapped_syms = mapped_by_file[rel_file]
        missing_syms = []
        for sym in info["symbols"]:
            if sym in mapped_syms:
                continue
            if sym in info["classes"]:
                methods = info["classes"][sym]
                if methods and all(f"{sym}.{m}" in mapped_syms for m in methods):
                    continue
                if not methods and any(s.startswith(f"{sym}.") for s in mapped_syms):
                    continue
            missing_syms.append(sym)
        if missing_syms:
            errors.append(f"Unmapped symbols in {rel_file}: {', '.join(missing_syms)}")

    return errors


def strip_internal_fields(node):
    if isinstance(node, dict):
        return {
            k: strip_internal_fields(v)
            for k, v in node.items()
            if not k.startswith("_")
        }
    if isinstance(node, list):
        return [strip_internal_fields(x) for x in node]
    return node


def build_html(tree_data, template_path):
    """Read the template and inject the tree data as JSON."""
    with open(template_path, "r", encoding="utf-8") as f:
        template = f.read()

    tree_json = json.dumps(strip_internal_fields(tree_data), indent=2, ensure_ascii=False)
    placeholder = "__TREE_DATA__"
    if placeholder not in template:
        print("Warning: placeholder not found in template", file=sys.stderr)

    return template.replace(placeholder, tree_json)


def main():
    parser = argparse.ArgumentParser(description="Scan repo, validate tree JSON, and build interactive code tree viewer")
    parser.add_argument("input_json", nargs="?", help="Path to .tree-temp.json")
    parser.add_argument("output_html", nargs="?", help="Path to output HTML file")
    parser.add_argument("--root", default=None, help="Project root directory (default: cwd)")
    parser.add_argument("--scan", action="store_true", help="Print JSON inventory of core files, symbols, and line ranges and exit")
    parser.add_argument("--no-strict", action="store_true", help="Skip strict validation checks (warnings only)")
    args = parser.parse_args()

    project_root = os.path.abspath(args.root or os.getcwd())

    if args.scan:
        inventory = discover_core_symbols(project_root)
        payload = {
            "project_root": project_root.replace("\\", "/"),
            "core_files_count": len(inventory),
            "total_symbols": sum(len(v["symbols"]) for v in inventory.values()),
            "files": {
                rel: [
                    {
                        "symbol": sym,
                        "lines": info["line_ranges"].get(sym, ""),
                        **(
                            {
                                "methods": [
                                    {"symbol": f"{sym}.{m}", "lines": info["method_ranges"].get(f"{sym}.{m}", "")}
                                    for m in info["classes"][sym]
                                ]
                            }
                            if sym in info["classes"] and info["classes"][sym]
                            else {}
                        ),
                    }
                    for sym in info["symbols"]
                ]
                for rel, info in sorted(inventory.items())
            },
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return

    if not args.input_json or not args.output_html:
        parser.error("input_json and output_html are required unless --scan is set")

    input_path = args.input_json if os.path.isabs(args.input_json) else os.path.join(project_root, args.input_json)
    output_path = args.output_html if os.path.isabs(args.output_html) else os.path.join(project_root, args.output_html)

    script_dir = os.path.dirname(os.path.abspath(__file__))
    template_path = os.path.normpath(os.path.join(script_dir, "..", "assets", "viewer_template.html"))
    if not os.path.exists(template_path):
        print(f"Error: Template not found at {template_path}", file=sys.stderr)
        sys.exit(1)

    try:
        tree_data = load_json(input_path)
    except Exception as e:
        print(f"Error: Failed to parse JSON '{input_path}': {e}", file=sys.stderr)
        sys.exit(1)

    extract_errors = []
    processed = process_node(tree_data, project_root, extract_errors)
    validation_errors = validate_tree(tree_data, processed, project_root)
    all_errors = extract_errors + validation_errors

    if all_errors:
        print(f"Validation failed with {len(all_errors)} issue(s):", file=sys.stderr)
        for err in all_errors:
            print(f"  - {err}", file=sys.stderr)
        if not args.no_strict:
            sys.exit(1)

    processed["code_links"] = compute_code_links(processed, project_root)
    html = build_html(processed, template_path)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Generated: {output_path}")


if __name__ == "__main__":
    main()
