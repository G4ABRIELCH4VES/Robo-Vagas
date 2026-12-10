#!/usr/bin/env python3
"""Exercise the local deployment without any external application submission."""
import json
import sys
import uuid
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080").rstrip("/")
ROOT = Path(__file__).resolve().parent.parent

def request(method, path, body=None, expected=200, raw=False):
    req = Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                  headers={"Content-Type": "application/json"}, method=method)
    try:
        response = urlopen(req, timeout=90)
    except HTTPError as error:
        response = error
    data = response.read()
    assert response.status == expected, (method, path, response.status, data[:500])
    return data if raw else json.loads(data)

def main():
    sample = json.loads((ROOT / "docs/candidate.example.json").read_text())
    sample["name"] = "Candidato de teste local"
    sample["email"] = "smoke." + uuid.uuid4().hex + "@example.com"
    token = "smoke" + uuid.uuid4().hex
    sample["preferences"]["desiredKeywords"] = [token]
    candidate = request("POST", "/api/candidates", sample, 201)
    cid = candidate["id"]
    robot = "/api/robots/" + cid
    request("POST", "/api/candidates", sample, 409)
    for key, title, area, requirements in [
        ("java1", "Backend Java teste", "Backend", ["Java", "Spring", "PostgreSQL"]),
        ("java2", "Backend Java Cloud teste", "Backend", ["Java", "Spring", "Docker", "AWS"]),
        ("qa", "QA Java teste", "QA", ["Java", "Selenium"]),
        ("web", "Frontend teste", "Frontend", ["HTML", "CSS", "JavaScript"]),
    ]:
        request("POST", "/api/jobs", {"externalId": token+key, "title": title, "company": "Fixture CI " + token,
            "description": token + " " + " ".join(requirements), "requirements": requirements,
            "location": "Brasil", "workMode": "REMOTE", "seniority": "PLENO", "area": area,
            "url": "https://example.com/ci/"+token+"/"+key}, 201)
    request("POST", "/api/jobs/collect?source=demo", expected=400)
    request("PUT", robot, {"intervalMinutes": 60, "source": "manual"})
    cycle = request("POST", robot + "/run")
    assert cycle["lastScanned"] >= 4 and cycle["lastSelected"] == 2, cycle
    analyses = request("GET", robot + "/analyses")
    assert any(a["job"]["area"] == "QA" and a["decision"] == "DISCARDED" for a in analyses)
    apps = request("GET", "/api/applications?candidateId=" + cid)
    assert len(apps) == 2 and all(a["status"] == "AWAITING_ACTION" for a in apps)
    request("POST", robot + "/run")
    assert len(request("GET", "/api/applications?candidateId=" + cid)) == 2
    app = "/api/applications/" + apps[0]["id"]
    resume = request("GET", app + "/resume")
    assert set(resume["skills"]).issubset(sample["profile"]["skills"])
    pdf = request("GET", app + "/resume.pdf", raw=True)
    assert pdf.startswith(b"%PDF")
    request("PATCH", app + "/status", {"status": "SENT"}, 400)
    request("PATCH", app + "/status", {"status": "WITHDRAWN", "note": "Verificação local"})
    assert len(request("GET", app + "/history")) == 2
    external_id = "smoke-" + uuid.uuid4().hex
    job = {"externalId": external_id, "title": "Backend Java de teste local", "company": "Teste local " + external_id,
           "description": token + " Java e Spring para um teste local.", "requirements": ["Java", "Spring"],
           "location": "Brasil", "workMode": "REMOTE", "seniority": "PLENO",
           "url": "https://example.com/test/" + external_id, "area": "Backend"}
    vacancy = request("POST", "/api/jobs", job, 201)
    request("PUT", robot, {"intervalMinutes": 60, "source": "manual"})
    request("POST", robot + "/run")
    manual = next(a for a in request("GET", "/api/applications?candidateId=" + cid) if a["jobId"] == vacancy["id"])
    manual_path = "/api/applications/" + manual["id"]
    request("PATCH", manual_path + "/status", {"status": "SENT"}, 400)
    request("PATCH", manual_path + "/status", {"status": "SENT", "receipt": "Confirmação de teste local"})
    request("PATCH", manual_path + "/status", {"status": "INTERVIEW"})
    request("PATCH", manual_path + "/status", {"status": "HIRED"})
    request("PATCH", manual_path + "/status", {"status": "SENT", "receipt": "inválido"}, 409)
    request("POST", robot + "/start")
    request("POST", robot + "/pause")
    request("POST", robot + "/stop")
    request("POST", robot + "/run", expected=409)
    output = ROOT / "tmp"
    output.mkdir(exist_ok=True)
    (output / "smoke-resume.pdf").write_bytes(pdf)
    (output / "smoke-result.json").write_text(json.dumps({"candidateId": cid, "applicationId": apps[0]["id"]}, indent=2))
    print("Smoke OK: perfil, busca, exclusões, deduplicação, PDF, histórico e controle do robô.")

if __name__ == "__main__":
    main()

