import json
from unittest.mock import MagicMock
from app import main, plans, delivery, providers
from runner import worker
from conftest import register,create_project,create_requirement,create_test_case


def setup_plan(client,monkeypatch):
    user,h=register(client,"owner@example.test")
    monkeypatch.setenv("LOCAL_RUNNER_USER_ID",user["user"]["id"])
    monkeypatch.setenv("EXECUTION_RUNNER_ENABLED","true")
    pid=create_project(client,h)["id"]
    req=create_requirement(client,h,pid)
    case=create_test_case(client,h,req["id"])
    path="/api/v1/test-cases/"+case["id"]
    client.patch(path,headers=h,json={"status":"Approved"})
    code="""import { test, expect } from '@playwright/test'
test('retry', async ({page}, info) => {
  await page.setContent('<h1>Ready</h1>')
  await expect(page.getByRole('heading')).toHaveText('Ready')
  expect(process.env.TEST_BASE_URL).toBe('https://qa.example.test')
  expect(info.retry).toBe(1)
})
"""
    sid=client.post(path+"/scripts",headers=h,json={"code":code}).json()["id"]
    assert client.post("/api/v1/scripts/"+sid+"/approve",headers=h).status_code==200
    return h,"/api/v1/projects/"+pid,dict(name="Sign in",scripts=[sid],hour=0,retries=1,record=True)


def test_daily_retry_and_recordings(client,monkeypatch):
    h,url,suite=setup_plan(client,monkeypatch)
    plan=dict(suites=[suite],urls={"QA":"https://qa.example.test"})
    assert client.put(url+"/plan",headers=h,json=plan).status_code==200
    assert plans.tick(False)==1
    assert plans.tick(False)==0
    assert worker.process_one()
    run=client.get(url+"/executions",headers=h).json()[0]
    assert run["status"]=="passed",run["logs"]
    assert run["flaky"]==1
    assert client.get(url+"/reports",headers=h).json()["flaky"][0]["count"]==1
    path=url+"/executions/"+run["id"]+"/artifact/"
    assert client.get(path+"video",headers=h).content.startswith(b"\x1aE")
    assert client.get(path+"trace",headers=h).content.startswith(b"PK")
    user,v=register(client,"viewer@example.test")
    assert client.post(url+"/viewers",headers=h,json={"email":user["user"]["email"],"role":"Analyst"}).is_success
    assert client.get("/api/v1/auth/shared",headers=v).json()[0]["passes"]==1
    assert client.get(path+"trace",headers=v).status_code==404
    assert client.post(url+"/batch",headers=v,json=suite).status_code==404
    assert client.post(url+"/batch",headers=h,json={**suite,"scripts":suite["scripts"]+["unknown"]}).status_code==409
    assert len(client.get(url+"/executions",headers=h).json())==1
    assert client.post("/actions/schedule").status_code==403


def test_integrations_and_review(client,monkeypatch):
    h,url,suite=setup_plan(client,monkeypatch)
    for key in ["SMTP_HOST","SMTP_FROM","TESTFLOW_NOTIFY_TO","JIRA_SITE","JIRA_TOKEN","JIRA_EMAIL","JIRA_PROJECT"]:
        monkeypatch.setenv(key,"https://example.test")
    monkeypatch.setenv("SLACK_WEBHOOK_URL","https://hooks.slack.com/services/test")
    smtp=MagicMock()
    post=MagicMock()
    post.return_value.raise_for_status.return_value.json.return_value={"key":"QA-1"}
    monkeypatch.setattr(delivery.smtplib,"SMTP",smtp)
    monkeypatch.setattr(delivery.httpx,"post",post)
    assert client.put(url+"/plan",headers=h,json={"alerts":["Slack","Email","Jira"]}).is_success
    eid=client.post(url+"/batch",headers=h,json=suite).json()[0]
    with main.db() as c:
        c.execute("UPDATE executions SET status='failed' WHERE id=?",(eid,))
    delivery.deliver(eid)
    delivery.deliver(eid)
    smtp.return_value.__enter__.return_value.send_message.assert_called_once()
    assert post.call_count==2
    assert "QA-1" in client.get(url+"/executions",headers=h).json()[0]["delivery"]
    monkeypatch.setattr(providers,"complete",lambda *a:json.dumps({"old":"getByRole('heading')","new":"page.getByText('Ready')"}))
    proposal=client.post(url+"/executions/"+eid+"/repair",headers=h).json()
    path="/api/v1/scripts/"+suite["scripts"][0]+"/repair"
    assert client.post(path,headers=h,json=proposal).json()["status"]=="Draft"
    assert client.post(path,headers=h,json=proposal).status_code==409
    assert client.post(url+"/batch",headers=h,json=suite).status_code==409


def test_private_key_scope(client,monkeypatch):
    from app import github
    account,h=register(client,"member@example.test")
    other,_=register(client,"unrelated@example.test")
    token="github_pat_"+"f"*51
    monkeypatch.setattr(github,"fetch",lambda path,key: [])
    path="/api/v1/auth/github"
    assert client.post(path+"/token",headers=h,json={"token":token}).json()=={"linked":True}
    assert github.owner_token(account["user"]["id"])==token
    assert not github.owner_token(other["user"]["id"])
    assert client.delete(path,headers=h).is_success
    assert not github.owner_token(account["user"]["id"])
