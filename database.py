"""
database.py
-------------
TODO LIST 앱에서 사용하는 데이터베이스(SQLite) 관련 함수들을 모아둔 파일입니다.
- SQLite는 파이썬 표준 라이브러리(sqlite3)만으로 사용할 수 있어서 별도 설치가 필요 없습니다.
- 데이터는 이 폴더의 todolist.db 파일에 저장됩니다.
"""

import sqlite3
from datetime import datetime, date

# DB 파일 경로 (이 파일과 같은 폴더에 todolist.db 생성)
DB_PATH = "todolist.db"

# 우선순위 정렬 순서 (숫자가 작을수록 먼저 보여줌)
PRIORITY_ORDER = {"높음": 0, "중간": 1, "낮음": 2}


def get_connection():
    """DB 연결을 만들어서 반환한다. row를 딕셔너리처럼 다룰 수 있게 설정한다."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # 결과를 row['컬럼명']처럼 꺼낼 수 있게 함
    return conn


def init_db():
    """앱을 처음 실행할 때 테이블이 없으면 만들어준다."""
    conn = get_connection()
    cur = conn.cursor()

    # 팀원(프로필) 테이블: 함께 업무를 진행할 사람의 이름/이메일을 저장
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    # 업무(할일) 테이블
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            assignee_id INTEGER,
            priority TEXT NOT NULL DEFAULT '중간',
            due_date TEXT,
            is_daily INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT '대기',
            created_at TEXT NOT NULL,
            completed_at TEXT,
            FOREIGN KEY (assignee_id) REFERENCES members(id)
        )
        """
    )

    # 이메일 템플릿 테이블: 알람 메일 제목/본문을 미리 만들어두고 재사용
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS email_templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            subject TEXT NOT NULL,
            body TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    conn.commit()

    # 템플릿이 하나도 없으면, 사용법을 보여주는 기본 예시 템플릿을 하나 넣어준다.
    if conn.execute("SELECT COUNT(*) AS c FROM email_templates").fetchone()["c"] == 0:
        conn.execute(
            "INSERT INTO email_templates (name, subject, body, created_at) VALUES (?, ?, ?, ?)",
            (
                "기본 알람 템플릿(예시)",
                "[알림] {{업무명}} 확인 요청",
                (
                    "{{이름}}님, 안녕하세요.\n\n"
                    "아래 업무를 확인해주세요.\n"
                    "- 업무명: {{업무명}}\n"
                    "- 우선순위: {{우선순위}}\n"
                    "- 마감일: {{마감일}}\n\n"
                    "감사합니다."
                ),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        conn.commit()

    conn.close()


# ---------------------------------------------------------------
# 팀원(프로필) 관련 함수
# ---------------------------------------------------------------

def add_member(name, email):
    """새 팀원 프로필을 추가한다."""
    conn = get_connection()
    conn.execute(
        "INSERT INTO members (name, email, created_at) VALUES (?, ?, ?)",
        (name, email, datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    conn.close()


def get_members():
    """등록된 모든 팀원을 반환한다."""
    conn = get_connection()
    rows = conn.execute("SELECT * FROM members ORDER BY name").fetchall()
    conn.close()
    return rows


def delete_member(member_id):
    """팀원을 삭제한다. 이미 배정된 업무는 담당자 없음(NULL) 상태가 된다."""
    conn = get_connection()
    conn.execute("UPDATE tasks SET assignee_id = NULL WHERE assignee_id = ?", (member_id,))
    conn.execute("DELETE FROM members WHERE id = ?", (member_id,))
    conn.commit()
    conn.close()


def get_member(member_id):
    """팀원 한 명을 id로 조회한다."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    conn.close()
    return row


# ---------------------------------------------------------------
# 업무(할일) 관련 함수
# ---------------------------------------------------------------

def add_task(title, description, assignee_id, priority, due_date, is_daily):
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO tasks (title, description, assignee_id, priority, due_date, is_daily, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, '대기', ?)
        """,
        (
            title,
            description,
            assignee_id if assignee_id else None,
            priority,
            due_date if due_date else None,
            1 if is_daily else 0,
            datetime.now().isoformat(timespec="seconds"),
        ),
    )
    conn.commit()
    conn.close()


def get_all_tasks_with_assignee():
    """업무 목록을 담당자 이름/이메일과 함께 가져온다."""
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT tasks.*, members.name AS assignee_name, members.email AS assignee_email
        FROM tasks
        LEFT JOIN members ON tasks.assignee_id = members.id
        """
    ).fetchall()
    conn.close()
    return rows


def sort_by_priority(tasks):
    """업무 리스트를 우선순위(높음 -> 중간 -> 낮음) 순서로 정렬한다."""
    return sorted(tasks, key=lambda t: PRIORITY_ORDER.get(t["priority"], 99))


def get_daily_checklist():
    """매일 아침 체크리스트 업무를 '오늘 완료 여부'로 나눠서 반환한다.

    매일 반복되는 업무는 완료해도 다음날이 되면 자동으로 다시 '미완료'로 보인다.
    (completed_at의 날짜가 오늘인지 아닌지로 판단하기 때문)
    """
    today = date.today().isoformat()
    tasks = [t for t in get_all_tasks_with_assignee() if t["is_daily"] == 1]

    pending, done_today = [], []
    for t in tasks:
        completed_date = (t["completed_at"] or "")[:10]
        if completed_date == today:
            done_today.append(t)
        else:
            pending.append(t)

    return sort_by_priority(pending), sort_by_priority(done_today)


def get_regular_tasks():
    """매일 체크리스트가 아닌 일반 업무를 진행중/완료로 나눠서 반환한다."""
    tasks = [t for t in get_all_tasks_with_assignee() if t["is_daily"] == 0]
    active = sort_by_priority([t for t in tasks if t["status"] != "완료"])
    done = [t for t in tasks if t["status"] == "완료"]
    return active, done


def get_task(task_id):
    conn = get_connection()
    row = conn.execute(
        """
        SELECT tasks.*, members.name AS assignee_name, members.email AS assignee_email
        FROM tasks LEFT JOIN members ON tasks.assignee_id = members.id
        WHERE tasks.id = ?
        """,
        (task_id,),
    ).fetchone()
    conn.close()
    return row


def complete_task(task_id):
    """업무를 완료 처리한다. (매일 체크리스트 업무는 '오늘 완료'로 기록됨)"""
    conn = get_connection()
    conn.execute(
        "UPDATE tasks SET status = '완료', completed_at = ? WHERE id = ?",
        (datetime.now().isoformat(timespec="seconds"), task_id),
    )
    conn.commit()
    conn.close()


def delete_task(task_id):
    conn = get_connection()
    conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()


def get_completion_rate():
    """전체 업무 중 완료된 업무의 비율(%)을 계산한다. 원형 그래프에 사용."""
    conn = get_connection()
    total = conn.execute("SELECT COUNT(*) AS c FROM tasks").fetchone()["c"]
    done = conn.execute("SELECT COUNT(*) AS c FROM tasks WHERE status = '완료'").fetchone()["c"]
    conn.close()
    if total == 0:
        return 0
    return round(done / total * 100)


def get_overdue_high_priority_count():
    """마감일이 지났고 우선순위가 '높음'인, 아직 완료 안 된 업무 개수 (대시보드 경고용)."""
    today = date.today().isoformat()
    conn = get_connection()
    count = conn.execute(
        """
        SELECT COUNT(*) AS c FROM tasks
        WHERE priority = '높음' AND status != '완료'
          AND due_date IS NOT NULL AND due_date < ?
        """,
        (today,),
    ).fetchone()["c"]
    conn.close()
    return count


def get_week_range():
    """이번 주 월요일 ~ 일요일 날짜(문자열)를 반환한다."""
    today = date.today()
    monday = today.fromordinal(today.toordinal() - today.weekday())
    sunday = monday.fromordinal(monday.toordinal() + 6)
    return monday.isoformat(), sunday.isoformat()


def get_weekly_completed_tasks():
    """이번 주(월~일) 안에 완료된 업무 목록을 완료일 기준으로 정렬해서 반환한다."""
    start, end = get_week_range()
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT tasks.*, members.name AS assignee_name
        FROM tasks LEFT JOIN members ON tasks.assignee_id = members.id
        WHERE tasks.status = '완료'
          AND substr(tasks.completed_at, 1, 10) BETWEEN ? AND ?
        ORDER BY tasks.completed_at DESC
        """,
        (start, end),
    ).fetchall()
    conn.close()
    return rows


# ---------------------------------------------------------------
# 이메일 템플릿 관련 함수 (알람 메일 제목/본문 관리)
# ---------------------------------------------------------------

def add_email_template(name, subject, body):
    conn = get_connection()
    conn.execute(
        "INSERT INTO email_templates (name, subject, body, created_at) VALUES (?, ?, ?, ?)",
        (name, subject, body, datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    conn.close()


def get_email_templates():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM email_templates ORDER BY id DESC").fetchall()
    conn.close()
    return rows


def get_email_template(template_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM email_templates WHERE id = ?", (template_id,)).fetchone()
    conn.close()
    return row


def delete_email_template(template_id):
    conn = get_connection()
    conn.execute("DELETE FROM email_templates WHERE id = ?", (template_id,))
    conn.commit()
    conn.close()