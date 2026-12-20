from conftest import register, create_project, create_requirement, create_test_case, sample_generated_cases
from app import providers
import json


def test_account(client):
    _, h = register(client, "account@example.test")
    auth = "/api/v1/auth"
    data = {"name":"Updated", "password":"safe-password-123", "issue_code":True}
    result = client.patch(auth+"/me", headers=h, json=data).json()
    assert result["user"]["name"] == "Updated"
    reset = {"email":"account@example.test", "recovery_code":result["recovery_code"], "password":"new-long-password"}
    assert client.post(auth+"/reset", json=reset).status_code == 204
    assert client.post(auth+"/reset", json=reset).status_code == 400
    assert client.get(auth+"/me", headers=h).status_code == 401
    assert client.post(auth+"/login", json=reset).status_code == 200


def test_project_workspace(client, monkeypatch):
    _, h = register(client, "owner@example.test")
    viewer, v = register(client, "viewer@example.test")
    p = create_project(client, h)
    url = "/api/v1/projects/" + p["id"]
    req = create_requirement(client,h,p["id"])
    path = "/api/v1/requirements/" + req["id"]
    assert client.patch(path, headers=h, json={"business_rules":"Adults only"}).status_code == 200
    assert client.get(path+"/history",headers=h).json()[0]["business_rules"] == ""
    assert client.get(path+"/history",headers=v).status_code == 404
    case = create_test_case(client,h,req["id"])
    caseurl = "/api/v1/test-cases/" + case["id"]
    monkeypatch.setattr(providers, "complete", lambda *a: json.dumps(sample_generated_cases()[0]))
    assert client.post(caseurl+"/regenerate",headers=h).json()["status"] == "Draft"
    assert client.get(path+"/test-cases",headers=h).json()[0]["title"] == case["title"]
    assert client.patch(caseurl,headers=h,json={"severity":"High","test_data":"sample"}).json()["severity"] == "High"
    upload = client.post(url+"/requirements/upload",headers=h,files={"file":("req.md",b"A valid requirement")}).json()
    assert client.get("/api/v1/requirements/"+upload["id"]+"/attachment",headers=h).content == b"A valid requirement"
    assert client.post(url+"/viewers",headers=h,json={"email":"viewer@example.test"}).status_code == 200
    assert client.get("/api/v1/auth/shared",headers=v).json()[0]["cases"] == 1
    assert client.get(url+"/requirements",headers=v).status_code == 404
    assert client.post(url+"/archive",headers=h).json()["archived"]
    assert client.get("/api/v1/auth/shared",headers=v).json() == []
    assert client.get("/api/v1/auth/archives",headers=h).json()[0]["id"] == p["id"]
    assert not client.post(url+"/archive?restore=true",headers=h).json()["archived"]
    assert client.delete(url+"/viewers/"+viewer["user"]["id"],headers=h).json() == []



def test_semantic_search(client):
    from app import semantic
    from app.database import db
    import pytest
    if not (semantic.MODEL / "model_quantized.onnx").is_file():
        pytest.skip("Install local embeddings with python download_embeddings.py")
    _, h = register(client, "vectors@example.test")
    p = create_project(client,h)
    with db() as c:
        c.execute("INSERT INTO repositories VALUES(?,?,?,?,?)",("local",p["id"],"demo/example","main","today"))
        for path,content in [("session.ts","Log in with email and password. Authenticate a registered customer."),
                             ("cart.ts","Add a product to the shopping basket and calculate tax.")]:
            c.execute("INSERT INTO repository_files(id,repository_id,path,content) VALUES(?,?,?,?)",(path,"local",path,content))
    for query,expected in [("Sign in to my account","session.ts"),("How much do items cost at checkout?","cart.ts")]:
        response=client.get("/api/v1/repositories/local/search",params={"meaning":"true","q":query},headers=h)
        assert expected in response.json()[0]["path"], response.text


def test_device_authorization(client, monkeypatch):
    from app import github
    account, headers = register(client, "git@example.test")
    _, other = register(client,"outsider@example.test")
    user = account["user"]["id"]
    def reply(path, **kwargs):
        if path == "device/code":
            return {"device_code":"device-test","user_code":"fixture","expires_in":600}
        return {"access_token":"private-fixture"}
    monkeypatch.setattr(github,"device_post",reply)
    url = "/api/v1/auth/github"
    assert client.post(url+"/start", headers=headers).json() == {"code":"fixture"}
    assert client.post(url+"/verify", headers=other).status_code == 409
    github.pending[user]["next"] = 0
    assert client.post(url+"/verify",headers=headers).json()["linked"]
    assert github.owner_token(user) == "private-fixture"
    assert "private-fixture" not in client.get("/api/v1/ai-settings",headers=headers).text
    assert client.delete(url,headers=headers).status_code == 204
    assert not github.saved(user)


def test_image_review_payload(client,monkeypatch):
    from app.database import db
    from conftest import select_openai
    select_openai(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY","fixture")
    _, h = register(client, "failure@example.test")
    project = create_project(client,h)
    with db() as c:
        c.execute("""INSERT INTO executions(id,project_id,status,passed,failed,total,summary,created_at,screenshot,script_snapshot)
                     VALUES(?,?,?,?,?,?,?,?,?,?)""", ("sample",project["id"],"failed",0,1,1,"Timeout","2026-12-19",b"image","MATCHED SCRIPT"))
    seen=[]
    def post(url,payload,headers,timeout):
        seen.append(payload["input"])
        answer = {"classification":"Unknown","evidence":["Timeout"],"probable_cause":"Waiting",
                  "uncertainty":"Unknown","investigation_steps":["Check"],"suggested_fix":"Retry"}
        return {"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":json.dumps(answer)}]}]}
    monkeypatch.setattr(providers,"_post",post)
    url = "/api/v1/projects/"+project["id"]+"/executions"
    review = url+"/sample/investigate"
    assert client.post(review,headers=h).status_code == 200
    assert "MATCHED SCRIPT" not in seen[0] and isinstance(seen[0],str)
    assert client.post(review+"?screenshot=true&source=true",headers=h).status_code == 200
    assert seen[-1][0]["content"][1]["type"] == "input_image"
    assert "MATCHED SCRIPT" in seen[-1][0]["content"][0]["text"]
    assert "Timeout" in client.get(url,headers=h).json()[0]["investigation"]


def test_provider_usage_is_scoped(client):
    import time
    _, h = register(client,"metrics@example.test")
    _, other = register(client,"private@example.test")
    service = providers.resolve(client.get("/api/v1/auth/me",headers=h).json()["id"])
    providers.record_usage(service,{"usageMetadata":{"totalTokenCount":123}},time.monotonic())
    providers.record_usage(service,{},time.monotonic())
    totals = client.get("/api/v1/ai-settings",headers=h).json()["usage"][service.provider]
    assert (totals["calls"],totals["reported"],totals["tokens"]) == (2,1,123)
    assert client.get("/api/v1/ai-settings",headers=other).json()["usage"] == {}
