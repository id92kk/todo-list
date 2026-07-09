"""
email_utils.py
-------------------
담당자에게 업무 알림 이메일을 보내는 기능을 모아둔 파일입니다.

이메일 계정/비밀번호 같은 민감한 정보는 코드에 직접 적지 않고,
환경변수(TODO_EMAIL_ADDRESS, TODO_EMAIL_PASSWORD)로부터 읽어옵니다.
아직 환경변수를 설정하지 않았다면 이메일 발송은 실패 메시지만 반환하고,
프로그램이 멈추지는 않습니다.

[사용 방법 - Gmail 기준]
1. 구글 계정에서 '앱 비밀번호'를 발급받는다. (2단계 인증 필요)
2. PowerShell에서 아래처럼 환경변수를 설정한 뒤 앱을 실행한다.
   $env:TODO_EMAIL_ADDRESS = "내이메일@gmail.com"
   $env:TODO_EMAIL_PASSWORD = "발급받은 앱 비밀번호"
   python app.py
"""

import os
import smtplib
from email.mime.text import MIMEText


def send_task_reminder(to_email, task_title, priority, due_date):
    """담당자(to_email)에게 업무 알림 이메일을 보낸다.

    반환값: (성공 여부: bool, 사용자에게 보여줄 메시지: str)
    """
    sender = os.environ.get("TODO_EMAIL_ADDRESS")
    password = os.environ.get("TODO_EMAIL_PASSWORD")
    smtp_server = os.environ.get("TODO_SMTP_SERVER", "smtp.gmail.com")
    smtp_port = int(os.environ.get("TODO_SMTP_PORT", "587"))

    if not sender or not password:
        return False, (
            "이메일 발송 설정이 되어있지 않습니다. "
            "환경변수 TODO_EMAIL_ADDRESS, TODO_EMAIL_PASSWORD를 설정한 뒤 다시 시도해주세요."
        )

    if not to_email:
        return False, "담당자의 이메일 주소가 없습니다."

    subject = f"[TODO 알림] {task_title} (우선순위: {priority})"
    body = (
        f"업무: {task_title}\n"
        f"우선순위: {priority}\n"
        f"마감일: {due_date or '지정 안됨'}\n\n"
        f"TODO LIST에서 확인 후 처리해주세요."
    )

    message = MIMEText(body)
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = to_email

    try:
        with smtplib.SMTP(smtp_server, smtp_port, timeout=10) as server:
            server.starttls()
            server.login(sender, password)
            server.sendmail(sender, [to_email], message.as_string())
        return True, f"{to_email} 으로 알림 이메일을 보냈습니다."
    except Exception as error:
        return False, f"이메일 발송에 실패했습니다: {error}"