student_context_store = {}
MAX_RECENT_STUDENTS = 5


def _has_value(value):
    return value is not None and value != ""


def _student_entry(student_id=None, student=None):
    if not _has_value(student_id) and not _has_value(student):
        return None

    return {
        "student_id": student_id,
        "student": student
    }


def _remember_recent_student(context, student_id=None, student=None):
    entry = _student_entry(
        student_id=student_id,
        student=student
    )

    if not entry:
        return

    recent = context.setdefault("recent_students", [])
    filtered = []

    for existing in recent:
        same_id = (
            _has_value(entry.get("student_id"))
            and existing.get("student_id") == entry.get("student_id")
        )
        same_name = (
            _has_value(entry.get("student"))
            and str(existing.get("student", "")).lower() == str(entry.get("student")).lower()
        )

        if not same_id and not same_name:
            filtered.append(existing)

    context["recent_students"] = [
        entry,
        *filtered
    ][:MAX_RECENT_STUDENTS]


def save_context(
    user_id,
    student_id=None,
    student=None,
    subject=None,
    semester=None,
    year=None,
    metric=None
):

    if user_id not in student_context_store:
        student_context_store[user_id] = {}

    context = student_context_store[user_id]

    if _has_value(student):
        context["student"] = student

    if _has_value(student_id):
        context["student_id"] = student_id

    if _has_value(student) or _has_value(student_id):
        _remember_recent_student(
            context,
            student_id=student_id or context.get("student_id"),
            student=student or context.get("student")
        )

    if _has_value(subject):
        context["subject"] = subject

    if _has_value(semester):
        context["semester"] = semester

    if _has_value(year):
        context["year"] = year

    if _has_value(metric):
        context["metric"] = metric


def save_recent_students(user_id, students):

    if user_id not in student_context_store:
        student_context_store[user_id] = {}

    context = student_context_store[user_id]

    for student in reversed(students or []):
        _remember_recent_student(
            context,
            student_id=student.get("student_id"),
            student=student.get("student")
        )


def set_current_student(user_id, student_id=None, student=None):

    save_context(
        user_id,
        student_id=student_id,
        student=student
    )


def get_context(user_id):

    return student_context_store.get(user_id, {})


def describe_context(user_id):

    context = get_context(user_id)
    student = context.get("student")
    student_id = context.get("student_id")

    if not student and not student_id:
        return "We are not talking about a specific student yet."

    parts = []

    if student:
        parts.append(str(student))

    if student_id:
        parts.append(f"student id {student_id}")

    details = []

    if context.get("subject"):
        details.append(f"subject: {context['subject']}")

    if context.get("semester"):
        details.append(f"semester: {context['semester']}")

    if context.get("year"):
        details.append(f"year: {context['year']}")

    if context.get("metric"):
        details.append(f"last topic: {context['metric']}")

    response = f"We are talking about {' - '.join(parts)}."

    if details:
        response += " " + ", ".join(details) + "."

    return response


def get_student(user_id):

    context = get_context(user_id)

    return context.get("student")


def get_subject(user_id):

    context = get_context(user_id)

    return context.get("subject")


def clear_context(user_id):

    if user_id in student_context_store:
        del student_context_store[user_id]
