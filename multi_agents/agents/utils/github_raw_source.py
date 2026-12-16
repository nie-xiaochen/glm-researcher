"""Only rewrite GitHub *text-file blob* URLs to their raw source form.

The original citation URL remains in fact-check/evidence records. This helper
never fetches anything: fetch_public_page independently applies its HTTPS,
public-IP, response-size, no-proxy and redirect checks to the mapped URL.
Other GitHub page types must fail closed if they cannot be fetched safely.
"""
from urllib.parse import urlsplit
import re

_NAME = re.compile(r"[A-Za-z0-9_.-]{1,100}\Z")
_COMPONENT = re.compile(r"[A-Za-z0-9_.+@-]{1,200}\Z")
_TEXT_SUFFIXES = (
    ".md", ".mdx", ".markdown", ".rst", ".txt", ".py", ".yaml",
    ".yml", ".toml", ".json", ".js", ".ts", ".tsx", ".html",
    ".csv", ".go", ".rs", ".java", ".cpp", ".h", ".sh",
)


def github_raw_text_url(url):
    """Map https://github.com/owner/repo/blob/ref/path.md when unambiguous.

    No arbitrary host rewriting, URL decoding, path traversal, or redirects.
    No assumption that a repository index/tree page is a document.
    """
    preferred = official_langchain_markdown_url(url)
    if preferred != url:
        return preferred
    if not isinstance(url, str):
        return url
    try:
        parts = urlsplit(url)
        if (
            parts.scheme != "https"
            or parts.hostname != "github.com"
            or parts.port not in (None, 443)
            or parts.username or parts.password
        ):
            return url
    except ValueError:
        return url

    path = parts.path.split("/")
    # ['', owner, repository, 'blob', ref, path/to/file.md]
    if len(path) < 6 or path[0] != "" or path[3] != "blob":
        return url
    if not (_NAME.fullmatch(path[1]) and _NAME.fullmatch(path[2])):
        return url
    if path[1] in (".", "..") or path[2] in (".", ".."):
        return url
    if any(
        p in ("", ".", "..") or not _COMPONENT.fullmatch(p)
        for p in path[4:]
    ):
        return url
    if not path[-1].lower().endswith(_TEXT_SUFFIXES):
        return url

    raw_path = "/".join((path[1], path[2], *path[4:]))
    return "https://raw.githubusercontent.com/" + raw_path


def official_langchain_markdown_url(url):
    """Choose .md only for explicit canonical LangChain documentation paths.

    This function does not fetch; the existing fetch_public_page still enforces
    DNS public-IP checks, HTTPS-only, download size, no proxy and redirects.
    Never maps third-party hosts, query-bearing URLs, or encoded paths.
    """
    import re
    from urllib.parse import urlsplit

    if not isinstance(url, str):
        return url
    try:
        p = urlsplit(url)
        if (p.scheme != "https" or p.hostname != "docs.langchain.com"
                or p.port not in (None, 443) or p.username or p.password
                or p.query or p.fragment):
            return url
    except ValueError:
        return url

    # Don't rewrite indexes, API routes, encoded traversal, or file extensions.
    if not re.fullmatch(r"/oss/(?:python|javascript)/[A-Za-z0-9/_-]{1,300}", p.path):
        return url
    if p.path.endswith('/') or '//' in p.path or '/./' in p.path or '/../' in p.path:
        return url
    return 'https://docs.langchain.com' + p.path + '.md'
