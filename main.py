import os
import re
from pathlib import Path
from mcp.server.fastmcp import FastMCP

# Initialize the MCP server
mcp = FastMCP("lenny-insights")

# Path to the data folder containing markdown files
DATA_DIR = Path(__file__).parent / "data"


def load_markdown_files() -> dict[str, str]:
    """Load all markdown files from the data directory."""
    files = {}
    for md_file in DATA_DIR.rglob("*.md"):
        try:
            content = md_file.read_text(encoding="utf-8")
            # Use relative path from data dir as key
            rel_path = md_file.relative_to(DATA_DIR)
            files[str(rel_path)] = content
        except Exception as e:
            print(f"Error reading {md_file}: {e}")
    return files


def extract_snippets(content: str, query: str, context_chars: int = 500) -> list[str]:
    """Extract relevant snippets from content based on query terms."""
    snippets = []
    query_terms = query.lower().split()
    content_lower = content.lower()

    # Find positions where query terms appear
    positions = set()
    for term in query_terms:
        start = 0
        while True:
            pos = content_lower.find(term, start)
            if pos == -1:
                break
            positions.add(pos)
            start = pos + 1

    # Extract snippets around each position
    used_ranges = []
    for pos in sorted(positions):
        # Check if this position overlaps with an existing snippet
        overlaps = False
        for start, end in used_ranges:
            if start <= pos <= end:
                overlaps = True
                break

        if not overlaps:
            # Extract snippet with context
            start = max(0, pos - context_chars // 2)
            end = min(len(content), pos + context_chars // 2)

            # Adjust to word boundaries
            if start > 0:
                space_pos = content.find(" ", start)
                if space_pos != -1 and space_pos < pos:
                    start = space_pos + 1
            if end < len(content):
                space_pos = content.rfind(" ", pos, end)
                if space_pos != -1:
                    end = space_pos

            snippet = content[start:end].strip()
            if snippet:
                snippets.append(snippet)
                used_ranges.append((start, end))

    return snippets


def score_file(content: str, query: str) -> int:
    """Score a file based on how many query terms it contains."""
    query_terms = query.lower().split()
    content_lower = content.lower()
    score = 0
    for term in query_terms:
        score += content_lower.count(term)
    return score


@mcp.tool()
def search_lenny_insights(query: str, max_results: int = 5) -> str:
    """
    Search through Lenny's Podcast transcripts and notes for relevant insights.

    Args:
        query: The search query (keywords or phrase to search for)
        max_results: Maximum number of file results to return (default: 5)

    Returns:
        Relevant text snippets from the markdown files matching the query
    """
    if not query or not query.strip():
        return "Please provide a search query."

    # Load all markdown files
    files = load_markdown_files()

    if not files:
        return "No markdown files found in the data directory."

    # Score and rank files by relevance
    scored_files = []
    for filepath, content in files.items():
        score = score_file(content, query)
        if score > 0:
            scored_files.append((filepath, content, score))

    if not scored_files:
        return f"No results found for query: '{query}'"

    # Sort by score (highest first)
    scored_files.sort(key=lambda x: x[2], reverse=True)

    # Build response with top results
    results = []
    for filepath, content, score in scored_files[:max_results]:
        snippets = extract_snippets(content, query)
        if snippets:
            result = f"## Source: {filepath}\n\n"
            for i, snippet in enumerate(snippets[:3], 1):  # Max 3 snippets per file
                result += f"**Snippet {i}:**\n{snippet}\n\n"
            results.append(result)

    if not results:
        return f"Found matches but could not extract snippets for: '{query}'"

    header = f"# Search Results for: '{query}'\n\n"
    header += f"Found relevant content in {len(scored_files)} files. Showing top {min(max_results, len(results))} results:\n\n"

    return header + "---\n\n".join(results)


if __name__ == "__main__":
    mcp.run()
