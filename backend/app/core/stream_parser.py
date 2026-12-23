import codecs
import re
from typing import NamedTuple
from urllib.parse import parse_qs, urlsplit

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
PARTIAL_ANSI_TAIL_RE = re.compile(r"\x1b(?:\[[0-9;?]*)?$")
URL_CANDIDATE_RE = re.compile(r"https://accounts\.google\.com/\S+")
CODE_PROMPT_TOKEN = "Enter the authorization code:"


class StreamEvent(NamedTuple):
    text: str
    auth_url: str | None
    awaiting_code: bool


def validate_google_oauth_url(candidate: str) -> str | None:
    """Validate that candidate is a complete Google OAuth2 authorization URL."""
    cleaned = candidate.strip().rstrip(".,);]>\"'")
    if not cleaned:
        return None
    parsed = urlsplit(cleaned)
    if parsed.scheme != "https" or parsed.netloc != "accounts.google.com":
        return None
    if not parsed.path.startswith("/o/oauth2/"):
        return None
    params = parse_qs(parsed.query)
    if "code" not in params.get("response_type", []):
        return None
    if not params.get("client_id") or not params.get("redirect_uri"):
        return None
    return cleaned


class StreamAuthDetector:
    """Incremental UTF-8 + ANSI stream parser that extracts OAuth URLs only from complete lines."""

    def __init__(self) -> None:
        self._decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        self._ansi_carry = ""
        self._line_buf = ""
        self._prompt_tail = ""
        self.auth_url_emitted = False
        self.prompt_emitted = False

    def feed(self, chunk: bytes) -> StreamEvent:
        if not chunk:
            return StreamEvent("", None, False)
        decoded = self._ansi_carry + self._decoder.decode(chunk, final=False)
        partial = PARTIAL_ANSI_TAIL_RE.search(decoded)
        if partial:
            self._ansi_carry = decoded[partial.start() :]
            decoded = decoded[: partial.start()]
        else:
            self._ansi_carry = ""
        return self._process_text(ANSI_RE.sub("", decoded), flush_remaining=False)

    def flush(self) -> StreamEvent:
        decoded = self._ansi_carry + self._decoder.decode(b"", final=True)
        self._ansi_carry = ""
        return self._process_text(ANSI_RE.sub("", decoded), flush_remaining=True)

    def _process_text(self, clean_text: str, flush_remaining: bool) -> StreamEvent:
        found_url: str | None = None
        awaiting_code = False

        if clean_text:
            self._line_buf += clean_text
            self._prompt_tail = (self._prompt_tail + clean_text)[-128:]
            if not self.prompt_emitted and CODE_PROMPT_TOKEN in self._prompt_tail:
                self.prompt_emitted = True
                awaiting_code = True

        while "\n" in self._line_buf:
            line, self._line_buf = self._line_buf.split("\n", 1)
            if not self.auth_url_emitted:
                found_url = self._extract_from_line(line)

        if flush_remaining and self._line_buf:
            tail_line = self._line_buf
            self._line_buf = ""
            if not self.auth_url_emitted and found_url is None:
                found_url = self._extract_from_line(tail_line)

        return StreamEvent(clean_text, found_url, awaiting_code)

    def _extract_from_line(self, line: str) -> str | None:
        for match in URL_CANDIDATE_RE.findall(line):
            valid = validate_google_oauth_url(match)
            if valid is not None:
                self.auth_url_emitted = True
                return valid
        return None
