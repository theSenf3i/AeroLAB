import pytest

from app.core.stream_parser import StreamAuthDetector, validate_google_oauth_url

SAMPLE_AUTH_URL = (
    "https://accounts.google.com/o/oauth2/auth"
    "?response_type=code"
    "&client_id=764086051850-6qr4p6gpi6hn506pt8ejuq83di341hur.apps.googleusercontent.com"
    "&redirect_uri=https%3A%2F%2Fsdk.cloud.google.com%2Fapplicationdefaultauthcode.html"
    "&scope=openid+https%3A%2F%2Fwww.googleapis.com%2Fauth%2Fcolaboratory"
    "&state=yxAXcPyaL6nyi7XvB7PGN7vDm8rgOJ"
    "&code_challenge=9_f31jmBu4uNYKE9ZpoCZ8t0xNEkgpu9w7orGCGFyKY"
    "&code_challenge_method=S256&prompt=consent&token_usage=remote&access_type=offline"
)

EXACT_COLAB_CLI_OUTPUT = (
    "\nTo authorize colab-cli, visit this URL in any browser:\n\n"
    f"  {SAMPLE_AUTH_URL}\n\n"
    "After approving, Google will display an authorization code.\n"
    "Enter the authorization code: "
)


class TestValidateGoogleOAuthUrl:
    def test_accepts_full_google_oauth_url(self) -> None:
        assert validate_google_oauth_url(SAMPLE_AUTH_URL) == SAMPLE_AUTH_URL

    @pytest.mark.parametrize(
        "candidate",
        [
            "",
            "   ",
            "https://accounts.google.com/o",
            "https://accounts.google.com/o/oauth2/auth?response_type=code",
            "https://accounts.google.com/o/oauth2/auth?response_type=code&client_id=abc",
            "https://evil.example.com/o/oauth2/auth?response_type=code&client_id=1&redirect_uri=x",
            "http://accounts.google.com/o/oauth2/auth?response_type=code&client_id=1&redirect_uri=x",
        ],
    )
    def test_rejects_truncated_or_untrusted_urls(self, candidate: str) -> None:
        assert validate_google_oauth_url(candidate) is None


class TestStreamAuthDetector:
    def test_byte_by_byte_torture_emits_url_once(self) -> None:
        detector = StreamAuthDetector()
        raw = EXACT_COLAB_CLI_OUTPUT.encode("utf-8")
        urls: list[str] = []
        prompt_seen = False
        rendered: list[str] = []

        for idx in range(len(raw)):
            ev = detector.feed(raw[idx : idx + 1])
            if ev.text:
                rendered.append(ev.text)
            if ev.auth_url is not None:
                urls.append(ev.auth_url)
            if ev.awaiting_code:
                prompt_seen = True

        tail = detector.flush()
        if tail.text:
            rendered.append(tail.text)
        if tail.auth_url is not None:
            urls.append(tail.auth_url)

        assert urls == [SAMPLE_AUTH_URL]
        assert prompt_seen is True
        assert "".join(rendered) == EXACT_COLAB_CLI_OUTPUT

    def test_blocks_second_url_in_same_stream(self) -> None:
        detector = StreamAuthDetector()
        second = SAMPLE_AUTH_URL + "&extra=2"
        ev1 = detector.feed(f"  {SAMPLE_AUTH_URL}\n  {second}\n".encode("utf-8"))
        assert ev1.auth_url == SAMPLE_AUTH_URL
        ev2 = detector.feed(f"  {second}\n".encode("utf-8"))
        assert ev2.auth_url is None

    def test_split_ansi_and_utf8_across_chunks(self) -> None:
        detector = StreamAuthDetector()
        payload = f"\x1b[32mSessão pronta: ação\x1b[0m\n  \x1b[36m{SAMPLE_AUTH_URL}\x1b[0m\n".encode("utf-8")
        urls: list[str] = []
        text_parts: list[str] = []
        for idx in range(0, len(payload), 2):
            ev = detector.feed(payload[idx : idx + 2])
            if ev.text:
                text_parts.append(ev.text)
            if ev.auth_url:
                urls.append(ev.auth_url)
        tail = detector.flush()
        if tail.text:
            text_parts.append(tail.text)

        joined = "".join(text_parts)
        assert urls == [SAMPLE_AUTH_URL]
        assert "Sessão pronta: ação" in joined
        assert "\x1b[" not in joined
