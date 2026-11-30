"""Verificação manual do servidor já iniciado; não cria nem edita projetos."""
import json
import time
from urllib.request import Request, urlopen


def request(path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = Request("http://127.0.0.1:8765" + path, data=data,
                  headers={"Content-Type": "application/json", "X-PM-Request": "1"})
    with urlopen(req, timeout=60) as response:
        return json.load(response)


if __name__ == "__main__":
    print("Servidor:", request("/api/health"))
    print("Projetos:", len(request("/api/projetos")))
    config = request("/api/config")["config"]
    checks = request("/api/sistema", config)
    print("Diagnóstico:", json.dumps(checks, ensure_ascii=False))
    job = request("/api/jobs/teste", {})
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        state = next(item for item in request("/api/jobs") if item["id"] == job["id"])
        if state["status"] == "feito":
            break
        time.sleep(.5)
    assert state["status"] == "feito" and state["progresso"] == 100
    with urlopen("http://127.0.0.1:8765/api/jobs/" + job["id"] + "/eventos", timeout=5) as response:
        events = response.read().decode()
    assert "10/10" in events and "event: fim" in events
    print("Job real concluído: 10/10; stream SSE com histórico e evento final confirmado.")
