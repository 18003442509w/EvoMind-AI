import json

import httpx

USER_AGENT = "Synapse-Knowledge-Bot/1.0"


async def fetch_url(url: str) -> dict:
    """Fetch and extract readable content from a web URL."""
    try:
        async with httpx.AsyncClient(timeout=30.0, headers={"User-Agent": USER_AGENT}) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            html = resp.text
    except Exception as e:
        return {"error": str(e), "url": url}

    import re
    cleaned = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL)
    cleaned = re.sub(r"<style[^>]*>.*?</style>", "", cleaned, flags=re.DOTALL)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)

    return {
        "url": url,
        "title": _extract_title(html),
        "text": cleaned.strip()[:8000],
        "content_length": len(html),
    }


async def search_arxiv(query: str, max_results: int = 5) -> dict:
    """Search arXiv for papers."""
    api_url = f"http://export.arxiv.org/api/query?search_query=all:{query}&max_results={max_results}"

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(api_url)
            resp.raise_for_status()
            import xml.etree.ElementTree as ET

            ns = {"atom": "http://www.w3.org/2005/Atom"}
            root = ET.fromstring(resp.text)

            papers = []
            for entry in root.findall("atom:entry", ns):
                title_el = entry.find("atom:title", ns)
                summary_el = entry.find("atom:summary", ns)
                link_el = entry.find("atom:id", ns)

                papers.append({
                    "title": title_el.text.strip() if title_el is not None else "",
                    "abstract": (summary_el.text or "")[:500].strip() if summary_el is not None else "",
                    "arxiv_id": link_el.text.split("/")[-1] if link_el is not None else "",
                })

            return {"query": query, "papers": papers, "count": len(papers)}
    except Exception as e:
        return {"error": str(e)}


async def get_github_repo(url: str) -> dict:
    """Get basic info about a GitHub repository."""
    import re
    match = re.search(r"github\.com/([^/]+)/([^/]+)", url)
    if not match:
        return {"error": "Invalid GitHub URL"}

    owner, repo = match.group(1), match.group(2).replace(".git", "")
    api_url = f"https://api.github.com/repos/{owner}/{repo}"

    try:
        async with httpx.AsyncClient(timeout=30.0, headers={"User-Agent": USER_AGENT}) as client:
            resp = await client.get(api_url)
            resp.raise_for_status()
            data = resp.json()

            return {
                "name": data.get("full_name"),
                "description": data.get("description"),
                "stars": data.get("stargazers_count"),
                "language": data.get("language"),
                "topics": data.get("topics", []),
                "url": data.get("html_url"),
            }
    except Exception as e:
        return {"error": str(e)}


def _extract_title(html: str) -> str:
    import re
    match = re.search(r"<title>(.*?)</title>", html, re.IGNORECASE)
    return match.group(1).strip() if match else ""
