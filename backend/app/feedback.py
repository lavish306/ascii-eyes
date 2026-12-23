"""Plain-text feedback, with a fixed sender and recipient and no message store."""
import os
import re
from email.message import EmailMessage
import smtplib
import ssl
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def mailbox(value):
    if (len(value)>254 or ".." in value or
            not re.fullmatch(r"[A-Za-z0-9_+%-][A-Za-z0-9_.+%-]{0,63}(?<!\.)@"
                             r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}",value)):
        raise ValueError("Invalid email")
    return value


class Feedback(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    category: Literal["Feedback / suggestion","Bug report","Appreciation","Collaboration / other"]
    message: str=Field(min_length=1,max_length=3000)
    email: str=""
    website: str=Field(default="",max_length=0)

    @field_validator("email")
    @classmethod
    def check_email(cls,value):
        return mailbox(value) if value else ""


def configured():
    return all(os.environ.get("EYES_"+k) for k in (
        "FEEDBACK_TO","SMTP_HOST","SMTP_USER","SMTP_PASSWORD","SMTP_FROM"))


def deliver(note):
    env=os.environ
    msg=EmailMessage()
    msg["To"]=mailbox(env["EYES_FEEDBACK_TO"])
    msg["From"]=mailbox(env["EYES_SMTP_FROM"])
    msg["Subject"]="ASCII EYES: "+note.category
    if note.email:
        msg["Reply-To"]=note.email
    msg.set_content(note.message)
    with smtplib.SMTP_SSL(env["EYES_SMTP_HOST"],int(env.get("EYES_SMTP_PORT","465")),
                          timeout=10,context=ssl.create_default_context()) as server:
        server.login(env["EYES_SMTP_USER"],env["EYES_SMTP_PASSWORD"])
        server.send_message(msg)
