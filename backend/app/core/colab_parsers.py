import posixpath
import re

from app.schemas import RemoteFileItem, SessionInfo

IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".webp"})
VIDEO_EXTENSIONS = frozenset({".mp4", ".webm"})

_BALANCE_RE = re.compile(r"Current balance:\s*([0-9]+(?:\.[0-9]+)?)\s*compute units", re.IGNORECASE)
_RATE_RE = re.compile(r"Usage rate:\s*([0-9]+(?:\.[0-9]+)?)/hr", re.IGNORECASE)
_ASSIGN_RE = re.compile(r"Active assignments:\s*([0-9]+)", re.IGNORECASE)

_SESSION_LINE_RE = re.compile(
    r"^\[(?P<name>[^\]]+)\]\s+(?P<endpoint>\S+)\s+\|\s+"
    r"Hardware:\s*(?P<hardware>[^|]+?)\s+\|\s+"
    r"Shape:\s*(?P<shape>[^|]+?)\s+\|\s+"
    r"Variant:\s*(?P<variant>[^|]+?)"
    r"(?:\s+\|\s+Status:\s*(?P<status>.+?))?$"
)


def parse_whoami(output: str) -> dict[str, str | None]:
    """Parse `colab whoami` output into provider, email, and expires_in."""
    provider: str | None = None
    email: str | None = None
    expires_in: str | None = None

    for raw_line in output.splitlines():
        line = raw_line.strip()
        if line.startswith("Auth provider:"):
            provider = line.split(":", 1)[1].strip() or None
        elif line.startswith("Email:"):
            val = line.split(":", 1)[1].strip()
            email = None if not val or val.startswith("<unavailable") else val
        elif line.startswith("Expires in:"):
            expires_in = line.split(":", 1)[1].strip() or None

    return {
        "provider": provider,
        "email": email,
        "expires_in": expires_in,
    }


def parse_usage(output: str) -> tuple[float, float, int]:
    """Parse `colab usage` output into (balance, rate_hourly, assignments_count)."""
    bal_m = _BALANCE_RE.search(output)
    rate_m = _RATE_RE.search(output)
    assign_m = _ASSIGN_RE.search(output)

    if not (bal_m and rate_m and assign_m):
        raise ValueError(f"Saida inesperada de `colab usage`: {output.strip()!r}")

    return float(bal_m.group(1)), float(rate_m.group(1)), int(assign_m.group(1))


def parse_sessions(output: str) -> list[SessionInfo]:
    """Parse `colab sessions` or `colab status` lines into SessionInfo models."""
    items: list[SessionInfo] = []
    for raw_line in output.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("[colab]"):
            continue
        if raw_line.startswith("  Last Execution:") and items:
            items[-1] = items[-1].model_copy(
                update={"last_execution": raw_line.split(":", 1)[1].strip()}
            )
            continue
        match = _SESSION_LINE_RE.match(stripped)
        if not match:
            continue
        name = match.group("name").strip()
        status = (match.group("status") or "ACTIVE").strip()
        items.append(
            SessionInfo(
                name=name,
                endpoint=match.group("endpoint").strip(),
                hardware=match.group("hardware").strip(),
                shape=match.group("shape").strip(),
                variant=match.group("variant").strip(),
                status=status,
                is_orphan=(name == "?"),
            )
        )
    return items


def merge_sessions_and_status(
    sessions: list[SessionInfo], statuses: list[SessionInfo]
) -> list[SessionInfo]:
    """Merge server-side `colab sessions` list with detailed `colab status` entries."""
    by_endpoint = {item.endpoint: item for item in statuses}
    merged: list[SessionInfo] = []
    seen_endpoints: set[str] = set()

    for sess in sessions:
        seen_endpoints.add(sess.endpoint)
        st = by_endpoint.get(sess.endpoint)
        if st is not None:
            merged.append(
                sess.model_copy(
                    update={
                        "status": st.status,
                        "last_execution": st.last_execution,
                    }
                )
            )
        else:
            merged.append(sess)

    for st in statuses:
        if st.endpoint not in seen_endpoints:
            merged.append(st)

    return merged


def normalize_remote_path(remote_path: str) -> str:
    """Validate and normalize a Colab remote path, rejecting traversal or control chars."""
    raw = remote_path.strip()
    if not raw:
        raise ValueError("Caminho remoto vazio.")
    if any(ord(ch) < 32 for ch in raw) or "\\" in raw:
        raise ValueError(f"Caminho remoto invalido: {remote_path!r}")

    parts = [p for p in raw.split("/") if p]
    if any(p in (".", "..") for p in parts):
        raise ValueError(f"Path traversal nao permitido: {remote_path!r}")

    cleaned = "/" + "/".join(parts) if raw.startswith("/") else "/".join(parts)
    if not cleaned:
        raise ValueError("Caminho remoto invalido.")
    return cleaned


def parse_ls(output: str, base_path: str) -> list[RemoteFileItem]:
    """Parse `colab ls` output into RemoteFileItem entries."""
    normalized_base = normalize_remote_path(base_path).rstrip("/")
    results: list[RemoteFileItem] = []

    for raw_line in output.splitlines():
        entry = raw_line.strip()
        if not entry or entry.startswith("[colab]"):
            continue
        is_dir = entry.endswith("/")
        name = entry[:-1] if is_dir else entry
        if not name or "/" in name or name in (".", ".."):
            continue
        full_path = f"{normalized_base}/{name}" if normalized_base else name
        ext = posixpath.splitext(name.lower())[1]
        results.append(
            RemoteFileItem(
                name=name,
                path=full_path,
                is_dir=is_dir,
                is_image=(not is_dir and ext in IMAGE_EXTENSIONS),
                is_video=(not is_dir and ext in VIDEO_EXTENSIONS),
            )
        )
    return results
