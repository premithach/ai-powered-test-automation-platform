from conftest import register, create_project, create_requirement
from app.plans import Suite


def test_lab(client):
    _, h = register(client, "lab@example.test")
    pid = create_project(client,h)["id"]
    rid = create_requirement(client,h,pid)["id"]
    path = "/api/v1/projects/"+pid+"/lab"
    board = "/api/v1/auth/board/"+pid
    for kind in ["Page","API","Recording"]:
        body=dict(requirement=rid,kind=kind,title="Demo check",url="https://example.org",
                  source="import { test, expect } from '@playwright/test'; test('check', async ({page})=>{await expect(page.locator('body')).toBeVisible()})")
        assert client.post(path+"/draft",headers=h,json=body).status_code==200
    assert len(client.get(path+"/matrix",headers=h).json())==3
    for typ, magic in [('pdf',b'%PDF'),('xlsx',b'PK')]:
        assert client.get(path+"/report/"+typ,headers=h).content.startswith(magic)
    issue = client.post(board,headers=h,json=dict(title="Broken")).json()["issue"]
    assert client.post(board,headers=h,json=dict(issue=issue,status="Resolved",comment="Done")).is_success
    assert len(client.get(board,headers=h).json()["events"])==2
    _, other = register(client,"guest@example.test")
    assert client.get(board,headers=other).status_code==404
    assert Suite(name="Smoke",scripts=["one"],dataset="city\nParis",ci=True).ci
