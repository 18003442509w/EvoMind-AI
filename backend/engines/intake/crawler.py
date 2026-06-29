import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

import httpx


@dataclass
class CrawledContent:
    url: str
    source_type: str  # web | arxiv | pdf | youtube
    title: str
    authors: list[str]
    published: str | None
    text_content: str  # cleaned markdown
    raw_html: str | None
    metadata: dict


USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


async def fetch_url_content(url: str) -> CrawledContent:
    """Download and extract content from a web URL using readability heuristic."""
    async with httpx.AsyncClient(timeout=30.0, headers={"User-Agent": USER_AGENT}) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        html = resp.text

    title = _extract_title(html) or url
    text = _extract_readable_text(html)

    return CrawledContent(
        url=url,
        source_type="web",
        title=title,
        authors=[],
        published=None,
        text_content=text,
        raw_html=html,
        metadata={"content_type": "article"},
    )


async def fetch_arxiv(arxiv_id: str) -> CrawledContent:
    """Fetch paper metadata and abstract from arXiv API."""
    api_url = f"http://export.arxiv.org/api/query?id_list={arxiv_id}&max_results=1"

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(api_url)
        resp.raise_for_status()
        xml_data = resp.text

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(xml_data)
    entry = root.find("atom:entry", ns)

    if entry is None:
        raise ValueError(f"No arXiv entry found for ID: {arxiv_id}")

    title_el = entry.find("atom:title", ns)
    title = title_el.text.strip() if title_el is not None else arxiv_id

    authors = [
        author.find("atom:name", ns).text.strip()
        for author in entry.findall("atom:author", ns)
        if author.find("atom:name", ns) is not None
    ]

    summary_el = entry.find("atom:summary", ns)
    abstract = summary_el.text.strip() if summary_el is not None else ""

    published_el = entry.find("atom:published", ns)
    published = published_el.text.strip()[:10] if published_el is not None else None

    return CrawledContent(
        url=f"https://arxiv.org/abs/{arxiv_id}",
        source_type="arxiv",
        title=title,
        authors=authors,
        published=published,
        text_content=f"# {title}\n\n**Authors:** {', '.join(authors)}\n\n## Abstract\n\n{abstract}",
        raw_html=None,
        metadata={"arxiv_id": arxiv_id, "published": published},
    )


async def fetch_pdf(url: str) -> CrawledContent:
    """Download PDF and extract text (delegated to an external service or local parser)."""
    async with httpx.AsyncClient(timeout=60.0, headers={"User-Agent": USER_AGENT}) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        content = resp.content

    text = _extract_pdf_text(content)

    return CrawledContent(
        url=url,
        source_type="pdf",
        title="",
        authors=[],
        published=None,
        text_content=text,
        raw_html=None,
        metadata={"file_size_bytes": len(content)},
    )


async def fetch_youtube(url: str) -> CrawledContent:
    """Download YouTube transcript/subtitles."""
    async with httpx.AsyncClient(timeout=30.0, headers={"User-Agent": USER_AGENT}) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        html = resp.text

    title = _extract_title(html) or url
    text = f"# {title}\n\n(Transcript extraction requires youtube-transcript-api or yt-dlp integration)"

    return CrawledContent(
        url=url,
        source_type="youtube",
        title=title,
        authors=[],
        published=None,
        text_content=text,
        raw_html=html,
        metadata={},
    )


def _extract_title(html: str) -> str | None:
    match = re.search(r"<title>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    if match:
        return match.group(1).strip()
    return None


def _extract_readable_text(html: str) -> str:
    """Naive readability: remove scripts/styles and get text from common article containers."""
    cleaned = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"<style[^>]*>.*?</style>", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"<nav[^>]*>.*?</nav>", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"<footer[^>]*>.*?</footer>", "", cleaned, flags=re.DOTALL | re.IGNORECASE)

    for tag in ["article", "main", "body"]:
        match = re.search(
            rf"<{tag}[^>]*>(.*?)</{tag}>", cleaned, re.DOTALL | re.IGNORECASE
        )
        if match:
            cleaned = match.group(1)
            break

    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    cleaned = re.sub(r"&[a-z]+;", " ", cleaned)
    return cleaned.strip()


def _extract_pdf_text(content: bytes) -> str:
    """Minimal PDF text extraction using basic string extraction from raw bytes."""
    decoded = content.decode("latin-1", errors="ignore")

    text_parts = []
    for match in re.finditer(r"\(([^)]{5,})\)", decoded):
        text = match.group(1)
        if len(text) > 10 and not text.startswith(" ") and not text.startswith("/"):
            text_parts.append(text)

    if not text_parts:
        for match in re.finditer(r"BT\s*(.*?)\s*ET", decoded, re.DOTALL):
            tj = match.group(1)
            texts = re.findall(r"\(([^)]+)\)", tj)
            text_parts.extend(t for t in texts if len(t) > 2)

    return "\n".join(text_parts) if text_parts else "(PDF text extraction produced no result — consider using PyMuPDF or pypdf for full support)"
