import os

import uvicorn

services = {"profile-service": "profiles", "job-service": "jobs", "automation-service": "automation"}
service = services[os.environ["SERVICE"]]
uvicorn.run(f"jobhunter.{service}.app:app", host="0.0.0.0", port=int(os.getenv("PORT", "8080")), workers=1)
