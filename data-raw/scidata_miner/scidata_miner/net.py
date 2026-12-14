"""HTTP layer: polite pooling, back-off, per-host throttling, on-disk cache,
and a per-host circuit breaker so a dead endpoint costs seconds, not days."""

from __future__ import annotations

import gzip
import hashlib
import json
import logging
import random
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit

import requests

from . import __version__
from .config import DEFAULT_MIN_INTERVAL, MIN_INTERVAL

log = logging.getLogger(__name__)

RETRY_STATUS = {408, 425, 429, 500, 502, 503, 504}
USER_AGENT_TEMPLATE = "scidata-miner/" + __version__ + " (research metadata harvesting; mailto:{mailto})"
BREAKER_THRESHOLD = 8        # consecutive failures on one host ...
BREAKER_COOLDOWN = 300.0     # ... open the breaker for this many seconds


class HostUnavailable(RuntimeError):
    """Raised immediately (no network call) while a host's breaker is open."""


class PoliteSession:
    def __init__(self, mailto: str, cache_dir: str | Path | None = ".cache", timeout: float = 45.0,
                 max_retries: int = 4, use_cache: bool = True) -> None:
        if not mailto or "@" not in mailto:
            raise ValueError("A valid contact e-mail is required (OpenAlex/Crossref polite pool).")
        self.mailto = mailto
        self.timeout = timeout
        self.max_retries = max_retries
        self.use_cache = use_cache and cache_dir is not None
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        if self.use_cache:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT_TEMPLATE.format(mailto=mailto),
                                     "Accept": "application/json", "From": mailto})
        self.host_headers: dict[str, dict[str, str]] = {}   # e.g. {"zenodo.org": {"Authorization": "Bearer …"}}
        self._last_call: dict[str, float] = {}
        self._failures: dict[str, int] = {}
        self._breaker_until: dict[str, float] = {}
        self.n_requests = 0
        self.n_cache_hits = 0

    # ------------------------------------------------------------------ #
    @staticmethod
    def _render(url: str, params: dict[str, Any] | None) -> str:
        if not params:
            return url
        clean = {k: v for k, v in params.items() if v is not None}
        return f"{url}{'&' if '?' in url else '?'}{urlencode(clean)}"

    def _cache_path(self, rendered: str) -> Path:
        key = hashlib.sha1(rendered.encode("utf-8")).hexdigest()
        return self.cache_dir / key[:2] / f"{key}.json.gz"

    def _throttle(self, host: str) -> None:
        interval = MIN_INTERVAL.get(host, DEFAULT_MIN_INTERVAL)
        last = self._last_call.get(host)
        if last is not None:
            wait = interval - (time.monotonic() - last)
            if wait > 0:
                time.sleep(wait)
        self._last_call[host] = time.monotonic()

    def _check_breaker(self, host: str) -> None:
        until = self._breaker_until.get(host, 0.0)
        if until > time.monotonic():
            raise HostUnavailable(f"{host} breaker open for {until - time.monotonic():.0f}s more")

    def _record(self, host: str, ok: bool) -> None:
        if ok:
            self._failures[host] = 0
            return
        self._failures[host] = self._failures.get(host, 0) + 1
        if self._failures[host] >= BREAKER_THRESHOLD:
            self._breaker_until[host] = time.monotonic() + BREAKER_COOLDOWN
            self._failures[host] = 0
            log.error("%s: %d consecutive failures -> skipping this host for %.0f s",
                      host, BREAKER_THRESHOLD, BREAKER_COOLDOWN)

    def breaker_remaining(self, host: str) -> float:
        """Seconds until the breaker for ``host`` closes (0 when it is closed)."""
        return max(0.0, self._breaker_until.get(host, 0.0) - time.monotonic())

    def host_is_open(self, url: str) -> bool:
        return self._breaker_until.get(urlsplit(url).netloc, 0.0) > time.monotonic()

    def _request_text(self, rendered: str, accept: str, max_retries: int | None) -> str | None:
        host = urlsplit(rendered).netloc
        retries = self.max_retries if max_retries is None else max_retries
        self._check_breaker(host)
        last_err = "unknown"
        for attempt in range(retries + 1):
            self._throttle(host)
            try:
                headers = {"Accept": accept, **self.host_headers.get(host, {})}
                resp = self.session.get(rendered, timeout=self.timeout, headers=headers)
                self.n_requests += 1
            except requests.RequestException as exc:
                last_err = f"{type(exc).__name__}"
                self._record(host, ok=False)
                if attempt >= retries:
                    break
                self._sleep_backoff(attempt, last_err, host)
                continue
            if resp.status_code == 404:
                self._record(host, ok=True)
                return None
            if resp.status_code in RETRY_STATUS:
                last_err = f"HTTP {resp.status_code}"
                self._record(host, ok=False)
                if attempt >= retries:
                    break
                retry_after = resp.headers.get("Retry-After")
                delay = float(retry_after) if (retry_after or "").isdigit() else None
                if resp.status_code == 429 and delay is None:
                    delay = 20.0 * (attempt + 1)          # rate limit: back off hard
                self._sleep_backoff(attempt, last_err, host, delay)
                continue
            if resp.status_code >= 400:                    # 4xx other than 404/429: not retryable
                self._record(host, ok=True)                # the host is fine, the request is wrong
                snippet = (resp.text or "")[:300].replace("\n", " ")
                raise requests.HTTPError(f"HTTP {resp.status_code} for {rendered} :: {snippet}", response=resp)
            self._record(host, ok=True)
            return resp.text
        raise RuntimeError(f"{last_err} after {retries + 1} attempts: {rendered[:120]}")

    def _sleep_backoff(self, attempt: int, reason: str, host: str, delay: float | None = None) -> None:
        wait = delay if delay is not None else (2.0 ** attempt) + random.uniform(0, 0.5)
        level = logging.WARNING if attempt == 0 else logging.DEBUG
        log.log(level, "%s: %s, retry %d in %.0fs (%d consecutive failures)", host, reason,
                attempt + 1, wait, self._failures.get(host, 0))
        time.sleep(wait)

    # ------------------------------------------------------------------ #
    def get_json(self, url: str, params: dict[str, Any] | None = None,
                 max_retries: int | None = None) -> dict | list | None:
        rendered = self._render(url, params)
        if self.use_cache:
            path = self._cache_path(rendered)
            if path.exists():
                self.n_cache_hits += 1
                with gzip.open(path, "rt", encoding="utf-8") as fh:
                    return json.load(fh)
        text = self._request_text(rendered, "application/json", max_retries)
        if text is None:
            return None
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"non-JSON response from {rendered[:120]}: {exc}") from exc
        if self.use_cache:
            path = self._cache_path(rendered)
            path.parent.mkdir(parents=True, exist_ok=True)
            with gzip.open(path, "wt", encoding="utf-8") as fh:
                json.dump(payload, fh)
        return payload

    def get_text(self, url: str, params: dict[str, Any] | None = None, accept: str = "application/xml",
                 max_retries: int | None = None) -> str | None:
        rendered = self._render(url, params)
        if self.use_cache:
            path = self._cache_path(rendered + "#text")
            if path.exists():
                self.n_cache_hits += 1
                with gzip.open(path, "rt", encoding="utf-8") as fh:
                    return fh.read() or None
        text = self._request_text(rendered, accept, max_retries)
        if self.use_cache:
            path = self._cache_path(rendered + "#text")
            path.parent.mkdir(parents=True, exist_ok=True)
            with gzip.open(path, "wt", encoding="utf-8") as fh:
                fh.write(text or "")
        return text

    def set_token(self, host: str, token: str | None) -> None:
        """Attach a bearer token for one host (sent as a header, never in the URL)."""
        if token:
            self.host_headers[host] = {"Authorization": f"Bearer {token}"}

    def stats(self) -> str:
        return f"{self.n_requests} network requests, {self.n_cache_hits} cache hits"
