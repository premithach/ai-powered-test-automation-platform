"""Opt-in integrations. Destinations and credentials are managed by the server owner."""
import json
import os
import smtplib
import ssl
from email.message import EmailMessage

import httpx

from app.database import db


def channels():
    required={"Slack":["SLACK_WEBHOOK_URL"], "Email":["SMTP_HOST","SMTP_FROM","TESTFLOW_NOTIFY_TO"],
              "Jira":["JIRA_SITE","JIRA_PROJECT","JIRA_EMAIL","JIRA_TOKEN"]}
    return [name for name,keys in required.items() if all(os.getenv(k) for k in keys)]


def deliver(eid):
    with db() as c:
        row=c.execute("""SELECT p.plan,p.owner_id,e.status FROM executions e JOIN projects p ON p.id=e.project_id
             WHERE e.id=? AND e.delivery='' AND e.status IN ('failed','runner_error','timed_out')""",(eid,)).first()
        if not row or row.owner_id not in (os.getenv("TESTFLOW_ACTIONS_OWNER"),os.getenv("LOCAL_RUNNER_USER_ID")):
            return
        selected=set(json.loads(row.plan).get("alerts",[]))
        if not selected or not c.execute("UPDATE executions SET delivery='Sending' WHERE id=? AND delivery=''",(eid,)).rowcount:
            return
    message=f"Testflow run {eid} ended with status {row.status}. Open Executions for the log and screenshot."
    results=[]
    env=os.environ
    for name in sorted(selected):
        try:
            if name=="Slack":
                url=env["SLACK_WEBHOOK_URL"]
                if not url.startswith("https://hooks.slack.com/services/"):
                    raise ValueError
                httpx.post(url,json={"text":message},timeout=10).raise_for_status()
            elif name=="Email":
                mail=EmailMessage()
                mail["Subject"]="Testflow execution failure"
                mail["From"],mail["To"]=env["SMTP_FROM"],env["TESTFLOW_NOTIFY_TO"]
                mail.set_content(message)
                with smtplib.SMTP(env["SMTP_HOST"],int(env.get("SMTP_PORT","587")),timeout=10) as smtp:
                    smtp.starttls(context=ssl.create_default_context())
                    if env.get("SMTP_USER"):
                        smtp.login(env["SMTP_USER"],env["SMTP_PASSWORD"])
                    smtp.send_message(mail)
            elif name=="Jira":
                url=env["JIRA_SITE"].rstrip("/")
                if not url.startswith("https://"):
                    raise ValueError
                issue=httpx.post(url+"/rest/api/3/issue",auth=(env["JIRA_EMAIL"],env["JIRA_TOKEN"]),
                    json={"fields":{"project":{"key":env["JIRA_PROJECT"]},"issuetype":{"name":"Bug"},
                                    "summary":message}},timeout=10).raise_for_status().json()
                results.append("Jira "+issue["key"])
                continue
            results.append(name+" sent")
        except Exception:
            results.append(name+" failed")
    with db() as c:
        c.execute("UPDATE executions SET delivery=? WHERE id=?",(" / ".join(results),eid))
