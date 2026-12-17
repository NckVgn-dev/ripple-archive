import httpx

USER_AGENT = "Tuby/0.1 (archive video tool; +https://github.com/topics/archive)"


def http_client() -> httpx.Client:
    return httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True)
