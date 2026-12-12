"""End-to-end API tests. Run from backend/:  python -m pytest -q"""
import io
import os
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

os.environ.pop("MONGODB_URL", None)  # always test against the in-memory store

from app.main import app  # noqa: E402

SAMPLES = Path(__file__).resolve().parent.parent.parent / "samples"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def token(client):
    r = client.post("/auth/register", json={"name": "Test Doctor", "email": "doc@example.com", "password": "secret123"})
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def png_bytes(arr):
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return buf.getvalue()


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_register_duplicate_and_login(client, token):
    r = client.post("/auth/register", json={"name": "X Y", "email": "DOC@example.com", "password": "secret123"})
    assert r.status_code == 409
    assert client.post("/auth/login", json={"email": "doc@example.com", "password": "wrong-pass"}).status_code == 401
    assert client.post("/auth/login", json={"email": "nobody@example.com", "password": "secret123"}).status_code == 401
    r = client.post("/auth/login", json={"email": "doc@example.com", "password": "secret123"})
    assert r.status_code == 200 and r.json()["user"]["name"] == "Test Doctor"


def test_weak_password_rejected(client):
    r = client.post("/auth/register", json={"name": "Weak", "email": "weak@example.com", "password": "123"})
    assert r.status_code == 422


def test_predict_requires_login(client):
    assert client.post("/predict", files={"file": ("a.png", b"x", "image/png")}).status_code == 401


def test_rejects_non_image_and_colour_photo(client, token):
    r = client.post("/predict", headers=auth(token), files={"file": ("a.png", b"not an image", "image/png")})
    assert r.status_code == 422
    colour = np.zeros((128, 128, 3), np.uint8)
    colour[..., 0] = 220
    colour[..., 1] = 40
    r = client.post("/predict", headers=auth(token), files={"file": ("c.png", png_bytes(colour), "image/png")})
    assert r.status_code == 422 and "colour" in r.json()["detail"]


@pytest.mark.parametrize("expected", ["glioma", "meningioma", "notumor", "pituitary"])
def test_predict_sample_scans(client, token, expected):
    path = next(SAMPLES.glob(f"{expected}*.jpg"))
    r = client.post("/predict", headers=auth(token),
                    files={"file": (path.name, path.read_bytes(), "image/jpeg")},
                    data={"patient_name": "Jane <Doe> & Co", "patient_age": "42", "patient_gender": "Female"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["prediction"] == expected
    assert abs(sum(body["probabilities"].values()) - 1) < 1e-3
    assert body["heatmap"] and body["explanation"]
    pdf = client.get(f"/predictions/{body['id']}/report", headers=auth(token))
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_history_is_per_user(client, token):
    hist = client.get("/predictions", headers=auth(token)).json()
    assert len(hist) >= 4
    other = client.post("/auth/register", json={"name": "Other", "email": "o@example.com", "password": "secret123"})
    other_token = other.json()["access_token"]
    assert client.get("/predictions", headers=auth(other_token)).json() == []
    assert client.get(f"/predictions/{hist[0]['id']}/report", headers=auth(other_token)).status_code == 404
