"""Optional local trigger when Render does not have a repository-scoped dispatch token."""
from pathlib import Path
import subprocess
import time
import uuid

import httpx

API = "https://testflow-k0bn.onrender.com/api/v1/"
DISPATCH = ("https://api.github.com/repos/premithach/ai-powered-test-automation-platform/"
            "actions/workflows/testflow.yml/dispatches")


def trigger(eid):
    execution = str(uuid.UUID(eid))
    response = subprocess.run(["git","credential","fill"],input="protocol=https\nhost=github.com\n\n",
                              text=True,capture_output=True,check=True,timeout=30)
    token = dict(line.split("=",1) for line in response.stdout.splitlines() if "=" in line)["password"]
    result = httpx.post(DISPATCH,headers={"Authorization":"Bearer "+token},
                        json={"ref":"main","inputs":{"execution":execution}},timeout=20)
    result.raise_for_status()
    print("Dispatched",execution,flush=True)


def main():
    email,password = Path(__file__).with_name("hosted-demo.local").read_text().splitlines()
    with httpx.Client(base_url=API,timeout=60) as client:
        login = client.post("auth/login",json={"email":email,"password":password})
        login.raise_for_status()
        client.headers["Authorization"] = "Bearer " + login.json()["token"]
        sent = set()
        try:
            while True:
                try:
                    response = client.get("dispatch-queue")
                    response.raise_for_status()
                    queue = response.json()
                    if queue["direct"]:
                        print("Direct dispatch is configured.",flush=True)
                        break
                    for eid in queue["ids"]:
                        if eid not in sent:
                            trigger(eid)
                            sent.add(eid)
                except httpx.HTTPStatusError as error:
                    print("Dispatch HTTP error",error.response.status_code,flush=True)
                    if error.response.status_code in (401,403,404):
                        break
                except httpx.TransportError:
                    print("Connection interrupted. Retrying.",flush=True)
                time.sleep(8)
        finally:
            client.post("auth/logout")


if __name__ == "__main__":
    main()
