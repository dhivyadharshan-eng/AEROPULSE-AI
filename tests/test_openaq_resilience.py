import pytest

from modules.openaq_client import OpenAQClient, OpenAQClientError


class FakeResponse:
    def __init__(self, status_code, payload=None, text="provider diagnostic"):
        self.status_code = status_code
        self.headers = {}
        self.text = text
        self._payload = payload or {"results": []}

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0

    def get(self, *args, **kwargs):
        self.calls += 1
        return self.responses.pop(0)


def test_transient_server_error_is_retried(monkeypatch):
    client = OpenAQClient(api_key="test-key")
    session = FakeSession([
        FakeResponse(503),
        FakeResponse(200, {"results": [{"id": 1}]}),
    ])
    client._get_session = lambda: session
    monkeypatch.setattr("modules.openaq_client.time.sleep", lambda _: None)
    try:
        result = client.get("/locations")
    finally:
        client.close()
    assert result["results"] == [{"id": 1}]
    assert session.calls == 2


def test_client_error_does_not_echo_remote_body():
    client = OpenAQClient(api_key="test-key")
    session = FakeSession([FakeResponse(400, text="api_key=provider-secret")])
    client._get_session = lambda: session
    try:
        with pytest.raises(OpenAQClientError) as error:
            client.get("/locations")
    finally:
        client.close()
    assert "provider-secret" not in str(error.value)
    assert "HTTP 400" in str(error.value)


def test_request_timeout_configuration_is_bounded(monkeypatch):
    monkeypatch.setenv("OPENAQ_REQUEST_TIMEOUT_SECONDS", "999")
    with pytest.raises(ValueError, match="between 1 and 120"):
        OpenAQClient(api_key="test-key")
