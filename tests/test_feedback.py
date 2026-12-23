from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from backend.app.api import create_app
from backend.app.jobs import Settings


@pytest.fixture
def client(tmp_path,monkeypatch):
    for key,value in {"SMTP_HOST":"smtp.invalid","SMTP_USER":"user","SMTP_PASSWORD":"private-test",
                      "SMTP_FROM":"sender@example.org","FEEDBACK_TO":"receiver@example.org"}.items():
        monkeypatch.setenv("EYES_"+key,value)
    return TestClient(create_app(Settings(tmp_path,b"t"*32,"http://testserver",False)),
                      headers={"Origin":"http://testserver"})


NOTE={"category":"Bug report","message":"The button is clipped."}


def test_send_and_failure(client):
    with patch("backend.app.feedback.smtplib.SMTP_SSL") as smtp:
        mail=smtp.return_value.__enter__.return_value
        response=client.post("/api/feedback",json={**NOTE,"email":"writer@example.org"})
        assert response.json()=={"sent":True}
        msg=mail.send_message.call_args.args[0]
        assert msg["Reply-To"]=="writer@example.org" and msg["To"]=="receiver@example.org"
        assert msg.get_content().strip()==NOTE["message"]
        assert client.post("/api/feedback",json=NOTE).status_code==200
        assert not mail.send_message.call_args.args[0]["Reply-To"]
        mail.send_message.side_effect=OSError("private-test")
        failed=client.post("/api/feedback",json=NOTE)
        assert failed.status_code==503 and "private-test" not in failed.text
        assert client.post("/api/feedback",json=NOTE).status_code==429


@pytest.mark.parametrize("bad",[{"message":" "},{"message":"x"*3001},{"email":"foo"},
    {"email":"x@example.org\r\nBcc: bad@example.org"},{"website":"bot"},{"category":"unknown"}])
def test_invalid(client,bad):
    assert client.post("/api/feedback",json={**NOTE,**bad}).status_code==422


def test_disabled_and_cross_origin(client,monkeypatch):
    assert client.post("/api/feedback",json=NOTE,headers={"Origin":"https://elsewhere.invalid"}).status_code==403
    assert client.post("/api/feedback",json={**NOTE,"message":"x"*17000}).status_code==413
    monkeypatch.delenv("EYES_SMTP_PASSWORD")
    assert client.get("/api/config").json()["feedback"] is False
    assert client.post("/api/feedback",json=NOTE).status_code==503
