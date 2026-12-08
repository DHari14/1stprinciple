# 1stprinciple

An AI agent skill that explains any codebase as an interactive, beginner-friendly visual tree starting from project needs down to the exact code.

## How It Works

1. **AI Agent** reads your codebase and designs a beginner-friendly explanation tree
2. Outputs a clean `.tree-temp.json` file with explanations and file/function targets
3. **Python script** (`build_viewer.py`) fetches the exact real code from repository files (100% accurate) and injects it into a pre-built HTML template
4. Generates a single interactive webpage (`project-guide.html`) with a collapsible tree + side code panel

## Installation

### For Claude Code / Cursor / Codex

Copy the `1stprinciple` folder into your agent's skills directory:

```bash
# Claude Code
cp -r first-principles-tree ~/.claude/skills/1stprinciple

# Cursor
cp -r first-principles-tree ~/.cursor/skills/1stprinciple

# Codex
cp -r first-principles-tree ~/.codex/skills/1stprinciple
```

### For Other Agents

Follow the Agent Skills specification for your specific agent.

## Usage

Simply ask your AI coding agent:

> "Explain this codebase using 1stprinciple"

The agent will:
1. Explore the codebase
2. Generate `.tree-temp.json`
3. Run `python scripts/build_viewer.py .tree-temp.json project-guide.html`
4. Tell you to open `project-guide.html` in your browser

## Project Structure

```
first-principles-tree/
├── SKILL.md                  # Instructions that teach the AI how to explain code
├── scripts/
│   └── build_viewer.py       # Reads tree.json, extracts real code, builds final HTML
├── assets/
│   └── viewer_template.html  # Interactive collapsible graph/tree UI (D3.js)
├── references/
│   ├── schema.json           # Exact JSON structure the AI must output
│   └── teaching_rules.md     # Examples of "Needs -> How -> Code" transformations
└── README.md                 # How to install & use your skill
```

## Requirements

- Python 3 (for the build script)
- Modern web browser (for viewing the output HTML)

## License

MIT
