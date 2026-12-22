"""Minimal SMTP delivery for QQ Mail / 163 / Gmail (SSL + STARTTLS fallback)."""
from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from email.utils import formataddr, formatdate


def smtp_configured() -> bool:
    return all(os.environ.get(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS", "MAIL_TO"))


def env_diagnostics() -> str:
    """Masked description of SMTP_* env vars (lengths/flags only - never values)."""
    def v(name):
        return os.environ.get(name) or ""

    import hashlib

    host, port, user, pw, to, frm = v("SMTP_HOST"), v("SMTP_PORT"), v("SMTP_USER"), v("SMTP_PASS"), v("MAIL_TO"), v("MAIL_FROM")
    pw_hash = hashlib.sha256(pw.encode("utf-8", "ignore")).hexdigest()[:8] if pw else "-"
    return (
        f"SMTP_HOST={host!r} SMTP_PORT={port!r} "
        f"SMTP_USER[len={len(user)} at={'@' in user} space={any(c.isspace() for c in user)} qq={user.strip().lower().endswith('@qq.com')} 163={user.strip().lower().endswith('@163.com')}] "
        f"SMTP_PASS[len={len(pw)} space={any(c.isspace() for c in pw)} ascii={pw.isascii()} alpha={pw.isalpha()} alnum={pw.isalnum()} h={pw_hash}] "
        f"MAIL_TO[len={len(to)} at={'@' in to} space={any(c.isspace() for c in to)}] "
        f"MAIL_FROM[len={len(frm)} at={'@' in frm} space={any(c.isspace() for c in frm)}]"
    )


def _send_via(host: str, port: int, user: str, password: str, msg: EmailMessage, timeout: int = 30) -> None:
    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=timeout) as s:
            s.login(user, password)
            s.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=timeout) as s:
            s.ehlo()
            s.starttls()
            s.ehlo()
            s.login(user, password)
            s.send_message(msg)


def send_email(subject: str, html: str, text: str) -> None:
    host = os.environ["SMTP_HOST"]
    port = int(os.environ.get("SMTP_PORT", "465"))
    user = os.environ["SMTP_USER"]
    password = os.environ["SMTP_PASS"]
    mail_to = os.environ.get("MAIL_TO") or user
    mail_from = os.environ.get("MAIL_FROM") or user

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr(("百合新刊雷达", mail_from))
    msg["To"] = mail_to
    msg["Date"] = formatdate(localtime=True)
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")

    ports = [port]
    if port == 465:
        ports.append(587)  # fallback: QQ Mail sometimes drops the SSL login from overseas runner IPs

    last_exc = None
    for p in ports:
        try:
            _send_via(host, p, user, password, msg)
            return
        except smtplib.SMTPAuthenticationError as exc:
            raise RuntimeError(
                "SMTP 登录被拒（认证失败）：请确认 SMTP_USER 是完整邮箱、SMTP_PASS 是最新生成的 16 位 QQ 邮箱授权码"
            ) from exc
        except (smtplib.SMTPException, OSError) as exc:
            last_exc = exc
    raise RuntimeError(
        "SMTP 发信失败（已尝试端口 %s）：%s: %s。常见原因：授权码不是最新/填错，"
        "或 QQ 邮箱把 POP3/SMTP 服务关了；重新生成授权码并更新 SMTP_PASS 后再试。"
        % (ports, type(last_exc).__name__, last_exc)
    ) from last_exc
