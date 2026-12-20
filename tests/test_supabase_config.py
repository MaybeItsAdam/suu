"""Tests for Supabase and custom self-hosted PostgREST URL/key resolution."""

from unittest.mock import patch

import pytest

from suu.scrape.plugins.supabase_upload import SupabasePlugin
from suu.seed import db


_ENV_KEYS = (
    "NEXT_PUBLIC_SUPABASE_URL",
    "SUPABASE_URL",
    "SUPABASE_SERVICE_ROLE_KEY",
    "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_DEFAULT_KEY",
    "SUPABASE_KEY",
)


@pytest.fixture(autouse=True)
def _clean_supabase_env(monkeypatch):
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, None),
        ("", None),
        ("  \n ", None),
        ("https://proj.supabase.co", "https://proj.supabase.co/"),
        ("https://api.example.org", "https://api.example.org/"),
        ("https://api.example.org/", "https://api.example.org/"),
        ("https://api.example.org/rest/v1", "https://api.example.org/"),
        ("https://api.example.org/rest/v1/", "https://api.example.org/"),
        ("  https://api.example.org/REST/V1/ \n", "https://api.example.org/"),
        ("http://localhost:8080/rest/v1", "http://localhost:8080/"),
    ],
)
def test_normalize_supabase_url(raw, expected):
    assert db.normalize_supabase_url(raw) == expected


def test_seed_get_client_accepts_custom_postgrest_origin(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://api.example.org/rest/v1\n")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "eyJ.service.jwt\n")

    fake_client = object()
    with patch("suu.seed.db.create_client", return_value=fake_client) as mock_create:
        assert db.get_client() is fake_client
        mock_create.assert_called_once_with("https://api.example.org/", "eyJ.service.jwt")


def test_seed_get_client_raises_when_missing():
    with pytest.raises(RuntimeError, match="Missing Supabase/PostgREST credentials"):
        db.get_client()


def test_supabase_upload_plugin_supports_supabase_url_and_key_on_custom_origin(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://api.example.org/rest/v1/")
    monkeypatch.setenv("SUPABASE_KEY", "eyJ.service.jwt")

    fake_client = object()
    plugin = SupabasePlugin()
    with patch(
        "suu.scrape.plugins.supabase_upload.create_client", return_value=fake_client
    ) as mock_create:
        plugin.setup({})
        assert plugin.client is fake_client
        assert plugin.supabase_url == "https://api.example.org/"
        assert plugin.supabase_key == "eyJ.service.jwt"
        mock_create.assert_called_once_with("https://api.example.org/", "eyJ.service.jwt")


def test_supabase_upload_plugin_skips_gracefully_without_credentials():
    plugin = SupabasePlugin()
    plugin.setup({})
    assert plugin.client is None


def test_real_supabase_client_targets_rest_v1_on_custom_origin(monkeypatch):
    fake_jwt = (
        "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
        "eyJyb2xlIjoic2VydmljZV9yb2xlIiwiaXNzIjoiYWN0LXNlbGZob3N0In0."
        "signature"
    )
    monkeypatch.setenv("SUPABASE_URL", "https://api.example.org/rest/v1")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", fake_jwt)

    client = db.get_client()
    assert str(client.rest_url) == "https://api.example.org/rest/v1"
