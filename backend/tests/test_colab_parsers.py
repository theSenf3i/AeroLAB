import pytest

from app.core.colab_parsers import (
    merge_sessions_and_status,
    normalize_remote_path,
    parse_ls,
    parse_sessions,
    parse_usage,
    parse_whoami,
)


class TestColabParsers:
    def test_parse_whoami_extracts_fields(self) -> None:
        sample = (
            "Auth provider: oauth2\n"
            "Email:         dev@example.com\n"
            "Audience:      764086051850-abc.apps.googleusercontent.com\n"
            "Expires in:    54m\n"
            "Scopes:\n"
            "  - openid\n"
        )
        parsed = parse_whoami(sample)
        assert parsed == {
            "provider": "oauth2",
            "email": "dev@example.com",
            "expires_in": "54m",
        }

    def test_parse_whoami_handles_unavailable_email(self) -> None:
        sample = "Auth provider: adc\nEmail:         <unavailable: token has no userinfo.email scope>\n"
        parsed = parse_whoami(sample)
        assert parsed["provider"] == "adc"
        assert parsed["email"] is None

    def test_parse_usage_valid(self) -> None:
        sample = (
            "Current balance: 84.50 compute units\n"
            "Usage rate: 2.10/hr\n"
            "Active assignments: 1\n"
        )
        balance, rate, count = parse_usage(sample)
        assert balance == 84.50
        assert rate == 2.10
        assert count == 1

    def test_parse_usage_invalid_raises(self) -> None:
        with pytest.raises(ValueError):
            parse_usage("unexpected output")

    def test_parse_sessions_and_status_with_orphan_and_empty(self) -> None:
        assert parse_sessions("[colab] No active sessions found on server.\n") == []
        assert parse_sessions("[colab] No active sessions.\n") == []

        sessions_out = (
            "[main-t4] m-s-abc123 | Hardware: T4 | Shape: Standard | Variant: GPU\n"
            "[?] m-s-orphan99 | Hardware: CPU | Shape: High-RAM | Variant: DEFAULT\n"
        )
        status_out = (
            "[main-t4] m-s-abc123 | Hardware: T4 | Shape: Standard | Variant: GPU | Status: BUSY (train.py)\n"
            "  Last Execution: train.py | Cell: 2 at 2026-12-11T03:00:00Z\n"
        )
        sessions = parse_sessions(sessions_out)
        statuses = parse_sessions(status_out)
        merged = merge_sessions_and_status(sessions, statuses)

        assert len(merged) == 2
        assert merged[0].name == "main-t4"
        assert merged[0].status == "BUSY (train.py)"
        assert merged[0].last_execution == "train.py | Cell: 2 at 2026-12-11T03:00:00Z"
        assert merged[0].is_orphan is False
        assert merged[1].name == "?"
        assert merged[1].is_orphan is True

    def test_parse_ls_and_path_normalization(self) -> None:
        ls_out = "models/\nsample_data/\nrender_01.png\nnotes.txt\nphoto.webp\n"
        items = parse_ls(ls_out, "/content/outputs/")
        assert [i.name for i in items] == ["models", "sample_data", "render_01.png", "notes.txt", "photo.webp"]
        assert items[0].is_dir is True
        assert items[2].is_image is True
        assert items[2].path == "/content/outputs/render_01.png"
        assert items[3].is_image is False
        assert items[4].is_image is True

    @pytest.mark.parametrize("bad_path", ["", "../etc/passwd", "/content/../secret", "foo\\bar", "bad\x00name"])
    def test_normalize_remote_path_rejects_traversal(self, bad_path: str) -> None:
        with pytest.raises(ValueError):
            normalize_remote_path(bad_path)
