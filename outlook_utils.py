"""
outlook_utils.py
------------------
Windows에 설치된 Outlook '데스크톱 앱'과 연동해서 메일을 보내는 기능을 모아둔 파일입니다.

- SMTP 계정/비밀번호를 따로 저장할 필요가 없습니다. 지금 이 컴퓨터에 로그인되어 있는
  Outlook 앱을 win32com(파이썬에서 윈도우 프로그램을 조작하는 라이브러리)으로 그대로
  조작해서 메일을 보내기 때문입니다. (Outlook 앱이 실행되어 있거나, 실행할 수 있어야 합니다)
- 이 방식은 Outlook이 설치된 '이 컴퓨터에서 실행할 때만' 동작합니다. (Windows 전용)
"""

import win32com.client
import pythoncom

# CreateItem에 넘기는 값. 0은 '메일 항목(olMailItem)'을 의미하는 Outlook 고유 번호이다.
OL_MAIL_ITEM = 0


def get_outlook_status():
    """Outlook에 연결 가능한지 확인한다.

    반환값: (연결 성공 여부: bool, 화면에 보여줄 안내 메시지: str)
    """
    try:
        pythoncom.CoInitialize()
        outlook = win32com.client.Dispatch("Outlook.Application")
        namespace = outlook.GetNamespace("MAPI")
        account = namespace.Session.Accounts.Item(1)
        return True, f"Outlook 연동됨 (현재 계정: {account.SmtpAddress})"
    except Exception as error:
        return False, (
            "Outlook에 연결할 수 없습니다. Outlook 앱이 설치되어 있고 로그인되어 있는지 확인해주세요. "
            f"(에러: {error})"
        )
    finally:
        pythoncom.CoUninitialize()


def send_mail(to_email, subject, body):
    """Outlook을 통해 메일 한 통을 발송한다.

    반환값: (성공 여부: bool, 화면에 보여줄 안내 메시지: str)
    """
    if not to_email:
        return False, "받는 사람 이메일 주소가 없습니다."

    try:
        pythoncom.CoInitialize()
        outlook = win32com.client.Dispatch("Outlook.Application")
        mail = outlook.CreateItem(OL_MAIL_ITEM)
        mail.To = to_email
        mail.Subject = subject
        mail.Body = body
        mail.Send()
        return True, f"{to_email} 으로 메일을 보냈습니다."
    except Exception as error:
        return False, f"메일 발송 실패 ({to_email}): {error}"
    finally:
        pythoncom.CoUninitialize()
