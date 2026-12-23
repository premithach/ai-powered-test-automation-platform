"""Project evidence, reviewed script drafts and role-scoped defect activity."""
import json
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, HttpUrl

from app.database import db

router = APIRouter()
ROOT = "/api/v1/projects/{project_id}/lab"
BOARD = "/api/v1/auth/board/{project_id}"


def stamp():
    return datetime.now(timezone.utc).isoformat()


def member(c, pid, uid):
    user = c.execute("""SELECT u.name FROM projects p JOIN users u ON u.id=?
        LEFT JOIN project_viewers v ON v.project_id=p.id AND v.user_id=u.id
        WHERE p.id=? AND p.archived_at='' AND (p.owner_id=u.id OR v.role='Reviewer')""",
        (uid,pid)).scalar()
    if not user:
        raise HTTPException(404,"Board unavailable")
    return user


def members(c,pid):
    return c.execute("""SELECT u.name FROM users u JOIN projects p ON p.id=?
        LEFT JOIN project_viewers v ON v.project_id=p.id AND v.user_id=u.id
        WHERE p.owner_id=u.id OR v.role='Reviewer' ORDER BY u.name""",(pid,)).scalars().all()


class Update(BaseModel):
    issue: str = Field("",max_length=40)
    title: str = Field("",max_length=150)
    run: str = Field("",max_length=40)
    assignee: str | None = Field(None,max_length=80)
    status: Literal["Open","Investigating","Resolved"] | None = None
    comment: str = Field("",max_length=2000)


@router.get(BOARD)
def board(project_id: str,request: Request):
    with db() as c:
        name=member(c,project_id,request.state.user_id)
        events=[json.loads(r) for r in c.execute(
            "SELECT payload FROM review_events WHERE project_id=? ORDER BY created_at DESC,id DESC",
            (project_id,)).scalars()]
        return {"events":events,"members":members(c,project_id),"me":name}


@router.post(BOARD)
def post(project_id: str,body: Update,request: Request):
    with db() as c:
        c.execute("UPDATE projects SET name=name WHERE id=?", (project_id,))
        author=member(c,project_id,request.state.user_id)
        if body.assignee and body.assignee not in members(c,project_id):
            raise HTTPException(422,"Choose a current reviewer")
        eid=str(uuid.uuid4())
        if body.issue:
            raw=c.execute("SELECT payload FROM review_events WHERE project_id=? AND id=?",
                (project_id,body.issue)).scalar()
            if not raw or json.loads(raw)["issue"]!=body.issue:
                raise HTTPException(404,"Unknown defect")
            if not body.comment.strip() and body.status is None and body.assignee is None:
                raise HTTPException(422,"Enter a comment or change the status")
            body.run=""
            body.title=""
        else:
            if not body.title.strip():
                raise HTTPException(422,"Enter a defect title")
            if body.run and not c.execute("SELECT id FROM executions WHERE id=? AND project_id=?",
                (body.run,project_id)).first():
                raise HTTPException(404,"Run unavailable")
            body.issue=eid
            body.status="Open"
        event=dict(**body.model_dump(),author=author,at=stamp(),id=eid)
        c.execute("INSERT INTO review_events(id,project_id,created_at,payload) VALUES(?,?,?,?)",
            (eid,project_id,event["at"],json.dumps(event)))
    return event


class Draft(BaseModel):
    requirement: str
    title: str = Field(min_length=3,max_length=150)
    kind: Literal["API","Recording","Page"]
    url: HttpUrl | None = None
    method: Literal["GET","POST","PUT","PATCH","DELETE"]="GET"
    status: int = Field(200,ge=100,le=599)
    payload: str = Field("",max_length=8000)
    source: str = Field("",max_length=40000)


def build(body):
    if body.kind=="Recording":
        from app.main import validate_playwright_script
        try:
            return validate_playwright_script(body.source)
        except ValueError as err:
            raise HTTPException(422,str(err))
    url=body.url
    if not url or url.username or url.password or url.fragment or len(str(url))>1500:
        raise HTTPException(422,"Enter an HTTP(S) URL without credentials or fragment")
    arg=json.dumps(str(url))
    start="import {test, expect} from '@playwright/test'\ntest("+json.dumps(body.title)+", async "
    if body.kind=="Page":
        return start+"""({page}) => {
  await page.goto("""+arg+""")
  await expect(page.locator('body')).toBeVisible()
  const labels = await page.locator('h1,h2,button,label,a').allTextContents()
  console.log('[page-outline]', JSON.stringify(labels.map(x=>x.trim().slice(0,80)).filter(Boolean).slice(0,35)))
  await expect(page).toHaveTitle(/.+/)
})
"""
    config={"method":body.method,"maxRedirects":0}
    if body.payload.strip():
        try:
            config["data"]=json.loads(body.payload)
        except ValueError:
            raise HTTPException(422,"Use a JSON request body")
    return start+"""({request}) => {
  const response = await request.fetch("""+arg+", "+json.dumps(config)+""")
  console.log('HTTP', response.status(), response.statusText())
  expect(response.status()).toBe("""+str(body.status)+""")
})
"""


@router.post(ROOT+"/draft")
def draft(project_id: str,body: Draft):
    from app.main import check_syntax
    code=build(body)
    check_syntax(code)
    cid,sid=str(uuid.uuid4()),str(uuid.uuid4())
    with db() as c:
        if not c.execute("SELECT id FROM requirements WHERE id=? AND project_id=?",
                         (body.requirement,project_id)).first():
            raise HTTPException(404,"Choose a project requirement")
        expected=f"HTTP {body.status}" if body.kind=="API" else "All recorded assertions pass"
        c.execute("""INSERT INTO test_cases(id,requirement_id,title,description,steps,expected_result,status,created_at)
          VALUES(?,?,?,?,?,?,?,?)""",(cid,body.requirement,body.title,body.kind+" check",
          json.dumps([body.method+" "+str(body.url) if body.url else "Replay recording"]),expected,"Draft",stamp()))
        c.execute("INSERT INTO scripts(id,test_case_id,code,status,created_at) VALUES(?,?,?,?,?)",
            (sid,cid,code,"Draft",stamp()))
    return {"case":cid,"script":sid}


@router.get(ROOT+"/matrix")
def matrix(project_id: str):
    with db() as c:
        rows=c.execute("""SELECT r.id requirement_id,r.title requirement,t.title test_case,t.status approval,s.id script,
            e.id run,e.browser,e.status,e.duration_ms,e.created_at FROM requirements r
            LEFT JOIN test_cases t ON t.requirement_id=r.id LEFT JOIN scripts s ON s.test_case_id=t.id
            LEFT JOIN executions e ON e.script_id=s.id WHERE r.project_id=?
            ORDER BY r.title,t.title,e.created_at DESC""",(project_id,)).mappings().all()
        return [dict(row) for row in rows]


@router.get(ROOT+"/report/{kind}")
def report(project_id: str,kind: Literal["xlsx","pdf"]):
    from fastapi import Response
    import io
    import xlsxwriter
    import pymupdf

    rows=matrix(project_id)
    headers=["requirement","test_case","approval","script","run","browser","status","duration_ms","created_at"]
    if kind=="xlsx":
        buffer=io.BytesIO()
        with xlsxwriter.Workbook(buffer,{"in_memory":True,"strings_to_formulas":False,"strings_to_urls":False}) as book:
            sheet=book.add_worksheet("Traceability")
            sheet.freeze_panes(1,1)
            sheet.set_column(0,8,23)
            sheet.set_column(0,1,50)
            sheet.write_row(0,0,headers,book.add_format({"bold":True,"bg_color":"#DBEAFE"}))
            for i,item in enumerate(rows,1):
                sheet.write_row(i,0,[item[key] for key in headers])
            sheet.autofilter(0,0,len(rows),len(headers)-1)
        data=buffer.getvalue()
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        with pymupdf.open() as doc:
            for start in range(0,max(len(rows),1),18):
                page=doc.new_page(width=842,height=595)
                page.insert_text((30,40),"Testflow   /   Coverage and execution history",fontsize=19)
                for i,item in enumerate([dict(zip(headers,headers))]+rows[start:start+18]):
                    for x,key,size in zip([30,232,450,525,615,710],
                            ["requirement","test_case","approval","browser","status","duration_ms"],[31,33,11,13,14,12]):
                        label=str(item[key] or "-").replace("\n"," ")[:size]
                        page.insert_text((x,76+i*26),label,fontsize=9,fontname="cour")
            data=doc.tobytes()
        mime="application/pdf"
    return Response(data,media_type=mime,headers={"Cache-Control":"no-store",
        "Content-Disposition":"attachment; filename=coverage."+kind})
