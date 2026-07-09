"""
app.py
-------
TODO LIST 웹앱의 메인 실행 파일입니다.
Flask를 사용해서 웹 서버를 띄우고, 각 페이지(라우트)를 연결합니다.

실행 방법: python app.py
브라우저에서 http://127.0.0.1:5000 접속
"""

import sys
sys.stdout.reconfigure(encoding='utf-8')  # 한글 출력을 위한 인코딩 설정

from datetime import date

from flask import Flask, render_template, request, redirect, url_for, flash

import database
import email_utils
import outlook_utils

app = Flask(__name__)
app.secret_key = "todo-list-secret-key"  # flash 메시지 사용을 위한 키 (로컬용 임시 값)

# 앱이 시작될 때 DB 테이블이 없으면 만들어준다.
database.init_db()


def fill_placeholders(text, context):
    """템플릿 문자열 안의 {{이름}}, {{업무명}} 같은 자리표시자를 실제 값으로 바꿔준다."""
    for key, value in context.items():
        text = text.replace("{{" + key + "}}", value or "")
    return text


@app.context_processor
def inject_today():
    """모든 템플릿에서 '오늘 날짜'를 사용할 수 있게 해준다. (마감 지남 여부 계산용)"""
    return {"today": date.today().isoformat()}


@app.route("/")
def index():
    """대시보드: 원형 완료율 그래프, 아침 체크리스트, 오늘의 업무를 보여준다."""
    daily_pending, daily_done = database.get_daily_checklist()
    active_tasks, _ = database.get_regular_tasks()
    completion_rate = database.get_completion_rate()
    overdue_count = database.get_overdue_high_priority_count()

    return render_template(
        "index.html",
        daily_pending=daily_pending,
        daily_done=daily_done,
        active_tasks=active_tasks,
        completion_rate=completion_rate,
        overdue_count=overdue_count,
    )


@app.route("/tasks/new", methods=["GET", "POST"])
def new_task():
    """업무 추가 페이지 및 처리."""
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        assignee_id = request.form.get("assignee_id") or None
        priority = request.form.get("priority", "중간")
        due_date = request.form.get("due_date") or None
        is_daily = request.form.get("is_daily") == "on"

        if not title:
            flash("업무 제목을 입력해주세요.")
            return redirect(url_for("new_task"))

        database.add_task(title, description, assignee_id, priority, due_date, is_daily)
        flash(f"'{title}' 업무를 추가했습니다.")
        return redirect(url_for("index"))

    members = database.get_members()
    return render_template("task_form.html", members=members)


@app.route("/tasks/<int:task_id>/complete", methods=["POST"])
def complete_task(task_id):
    database.complete_task(task_id)
    flash("업무를 완료 처리했습니다.")
    return redirect(request.referrer or url_for("index"))


@app.route("/tasks/<int:task_id>/delete", methods=["POST"])
def delete_task(task_id):
    database.delete_task(task_id)
    flash("업무를 삭제했습니다.")
    return redirect(request.referrer or url_for("index"))


@app.route("/tasks/<int:task_id>/notify", methods=["POST"])
def notify_task(task_id):
    """담당자에게 알림 이메일을 보낸다."""
    task = database.get_task(task_id)
    if task is None:
        flash("업무를 찾을 수 없습니다.")
        return redirect(url_for("index"))

    ok, message = email_utils.send_task_reminder(
        task["assignee_email"], task["title"], task["priority"], task["due_date"]
    )
    flash(message)
    return redirect(request.referrer or url_for("index"))


@app.route("/members", methods=["GET", "POST"])
def members():
    """팀원(프로필) 관리 페이지: 함께 업무 할 사람을 추가/조회한다."""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()

        if not name or not email:
            flash("이름과 이메일을 모두 입력해주세요.")
            return redirect(url_for("members"))

        database.add_member(name, email)
        flash(f"'{name}' 님을 팀원으로 추가했습니다.")
        return redirect(url_for("members"))

    return render_template("members.html", members=database.get_members())


@app.route("/members/<int:member_id>/delete", methods=["POST"])
def delete_member(member_id):
    database.delete_member(member_id)
    flash("팀원을 삭제했습니다.")
    return redirect(url_for("members"))


@app.route("/weekly")
def weekly():
    """주간 업무 리스트: 이번 주(월~일)에 완료한 업무를 보여준다."""
    start, end = database.get_week_range()
    tasks = database.get_weekly_completed_tasks()
    return render_template("weekly.html", tasks=tasks, start=start, end=end)


@app.route("/templates", methods=["GET", "POST"])
def templates_page():
    """알람 메일 템플릿 관리 페이지: 제목/본문을 미리 만들어두고 재사용한다."""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        subject = request.form.get("subject", "").strip()
        body = request.form.get("body", "").strip()

        if not name or not subject or not body:
            flash("템플릿 이름, 제목, 본문을 모두 입력해주세요.")
            return redirect(url_for("templates_page"))

        database.add_email_template(name, subject, body)
        flash(f"'{name}' 템플릿을 추가했습니다.")
        return redirect(url_for("templates_page"))

    return render_template("templates.html", templates=database.get_email_templates())


@app.route("/templates/<int:template_id>/delete", methods=["POST"])
def delete_template(template_id):
    database.delete_email_template(template_id)
    flash("템플릿을 삭제했습니다.")
    return redirect(url_for("templates_page"))


@app.route("/notify", methods=["GET", "POST"])
def notify():
    """알람 메일 보내기: 등록된 생산처(팀원) 프로필에게 템플릿을 골라 한번에 발송한다.

    SMTP 계정 설정 없이, 이 컴퓨터에 로그인된 Outlook 데스크톱 앱을 통해 발송한다.
    """
    outlook_ok, outlook_message = outlook_utils.get_outlook_status()

    if request.method == "POST":
        template_id = request.form.get("template_id")
        task_id = request.form.get("task_id") or None
        recipient_ids = request.form.getlist("recipient_ids")

        template = database.get_email_template(template_id) if template_id else None
        if not template:
            flash("보낼 템플릿을 선택해주세요.")
            return redirect(url_for("notify"))

        if not recipient_ids:
            flash("받는 사람을 한 명 이상 선택해주세요.")
            return redirect(url_for("notify"))

        task = database.get_task(task_id) if task_id else None
        context = {
            "업무명": task["title"] if task else "",
            "우선순위": task["priority"] if task else "",
            "마감일": (task["due_date"] if task and task["due_date"] else ""),
        }

        success_count = 0
        fail_messages = []
        for member_id in recipient_ids:
            member = database.get_member(member_id)
            if not member:
                continue
            member_context = dict(context, 이름=member["name"])
            subject = fill_placeholders(template["subject"], member_context)
            body = fill_placeholders(template["body"], member_context)

            ok, message = outlook_utils.send_mail(member["email"], subject, body)
            if ok:
                success_count += 1
            else:
                fail_messages.append(message)

        flash(f"{success_count}명에게 알람 메일을 보냈습니다.")
        for message in fail_messages:
            flash(message)
        return redirect(url_for("notify"))

    return render_template(
        "notify.html",
        outlook_ok=outlook_ok,
        outlook_message=outlook_message,
        templates=database.get_email_templates(),
        members=database.get_members(),
        tasks=[t for t in database.get_all_tasks_with_assignee() if t["status"] != "완료"],
    )


if __name__ == "__main__":
    app.run(debug=True)