from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Literal, Optional, TypedDict


ValidAnswer = Literal["A", "B", "C", "D"]


class AnswerKeyRecord(TypedDict):
    questions: list[str]
    answers: list[ValidAnswer]


class StudentRecord(TypedDict, total=False):
    name: str
    id: str
    answers: list[ValidAnswer]


class GradeData(TypedDict):
    answer_key: AnswerKeyRecord
    students: list[StudentRecord]


@dataclass(frozen=True)
class StudentResult:
    name: str
    student_id: str
    score_percent: float
    grade: str
    correct: int
    total: int


@dataclass(frozen=True)
class StudentError:
    name: str
    student_id: str
    errors: list[str]


def load_grade_data(json_path: Path) -> GradeData:
    """
    Load grading input from a JSON file.

    Expected schema:
    {
      "answer_key": {"questions": [...], "answers": ["A","B","C","D", ...]},
      "students": [{"name": "...", "id": "...", "answers": ["A", ...]}, ...]
    }
    """
    raw = json.loads(json_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Top-level JSON must be an object.")
    if "answer_key" not in raw or "students" not in raw:
        raise ValueError('JSON must contain "answer_key" and "students".')
    return raw  # type: ignore[return-value]


def is_valid_answer(value: Any) -> bool:
    return value in {"A", "B", "C", "D"}


def validate_answer_key(answer_key: Any) -> tuple[list[str], list[ValidAnswer], list[str]]:
    errors: list[str] = []
    if not isinstance(answer_key, dict):
        return [], [], ["answer_key must be an object"]

    questions = answer_key.get("questions")
    answers = answer_key.get("answers")

    if not isinstance(questions, list) or not all(isinstance(q, str) and q for q in questions):
        errors.append("answer_key.questions must be a non-empty list of strings")
        questions_list: list[str] = []
    else:
        questions_list = questions

    if not isinstance(answers, list) or not all(is_valid_answer(a) for a in answers):
        errors.append('answer_key.answers must be a list of "A"/"B"/"C"/"D" values')
        answers_list: list[ValidAnswer] = []
    else:
        answers_list = answers  # type: ignore[assignment]

    if questions_list and answers_list and len(questions_list) != len(answers_list):
        errors.append("answer_key.questions and answer_key.answers must have the same length")

    return questions_list, answers_list, errors


def validate_student(
    student: Any, *, question_count: int, student_index: int
) -> tuple[Optional[str], Optional[str], Optional[list[ValidAnswer]], list[str]]:
    errors: list[str] = []

    if not isinstance(student, dict):
        return None, None, None, [f"student[{student_index}] must be an object"]

    name = student.get("name")
    student_id = student.get("id")
    answers = student.get("answers")

    if not isinstance(name, str) or not name.strip():
        errors.append("missing/invalid name")
        name_value: Optional[str] = None
    else:
        name_value = name.strip()

    if not isinstance(student_id, str) or not student_id.strip():
        errors.append("missing/invalid id")
        id_value: Optional[str] = None
    else:
        id_value = student_id.strip()

    if not isinstance(answers, list):
        errors.append("missing/invalid answers (must be a list)")
        answers_value: Optional[list[ValidAnswer]] = None
    else:
        invalid = [a for a in answers if not is_valid_answer(a)]
        if invalid:
            errors.append('answers contain invalid responses (allowed: "A", "B", "C", "D")')
        if len(answers) != question_count:
            errors.append(f"answers must contain exactly {question_count} responses")
        answers_value = answers if not invalid else None  # type: ignore[assignment]

    return name_value, id_value, answers_value, errors


def calculate_score(student_answers: list[ValidAnswer], answer_key: list[ValidAnswer]) -> tuple[int, int, float]:
    total = len(answer_key)
    correct = sum(1 for s, k in zip(student_answers, answer_key, strict=True) if s == k)
    percent = (correct / total) * 100.0 if total else 0.0
    return correct, total, percent


def letter_grade(score_percent: float) -> str:
    if score_percent >= 90.0:
        return "A"
    if score_percent >= 80.0:
        return "B"
    if score_percent >= 70.0:
        return "C"
    if score_percent >= 60.0:
        return "D"
    return "F"


def grade_students(
    students: Iterable[Any], *, answer_key: list[ValidAnswer], question_count: int
) -> tuple[list[StudentResult], list[StudentError]]:
    results: list[StudentResult] = []
    errors: list[StudentError] = []

    for idx, student in enumerate(students):
        name, student_id, answers, validation_errors = validate_student(
            student, question_count=question_count, student_index=idx
        )

        display_name = name or f"<unknown name #{idx + 1}>"
        display_id = student_id or "<unknown id>"

        if validation_errors or answers is None or name is None or student_id is None:
            errors.append(StudentError(name=display_name, student_id=display_id, errors=validation_errors))
            continue

        correct, total, percent = calculate_score(answers, answer_key)
        results.append(
            StudentResult(
                name=name,
                student_id=student_id,
                score_percent=percent,
                grade=letter_grade(percent),
                correct=correct,
                total=total,
            )
        )

    return results, errors


def compute_statistics(results: list[StudentResult]) -> dict[str, Any]:
    if not results:
        return {
            "count": 0,
            "average": None,
            "high": None,
            "low": None,
            "distribution": {"A": 0, "B": 0, "C": 0, "D": 0, "F": 0},
        }

    scores = [r.score_percent for r in results]
    distribution = {"A": 0, "B": 0, "C": 0, "D": 0, "F": 0}
    for r in results:
        distribution[r.grade] += 1

    high = max(results, key=lambda r: r.score_percent)
    low = min(results, key=lambda r: r.score_percent)
    average = sum(scores) / len(scores)

    return {
        "count": len(results),
        "average": average,
        "high": (high.name, high.student_id, high.score_percent, high.grade),
        "low": (low.name, low.student_id, low.score_percent, low.grade),
        "distribution": distribution,
    }


def format_report(
    *,
    question_count: int,
    results: list[StudentResult],
    errors: list[StudentError],
    stats: dict[str, Any],
) -> str:
    lines: list[str] = []
    lines.append("Grade Report")
    lines.append("=" * 60)
    lines.append(f"Questions: {question_count}")
    lines.append("")

    lines.append("Individual Results")
    lines.append("-" * 60)
    if results:
        for r in sorted(results, key=lambda x: (x.name.lower(), x.student_id)):
            lines.append(
                f"{r.name} (ID: {r.student_id}) - {r.correct}/{r.total} "
                f"({r.score_percent:.1f}%) - Grade: {r.grade}"
            )
    else:
        lines.append("No valid student submissions to grade.")
    lines.append("")

    if errors:
        lines.append("Entries With Errors (skipped from statistics)")
        lines.append("-" * 60)
        for e in errors:
            lines.append(f"{e.name} (ID: {e.student_id})")
            for msg in e.errors:
                lines.append(f"  - {msg}")
        lines.append("")

    lines.append("Class Statistics (valid submissions only)")
    lines.append("-" * 60)
    lines.append(f"Count graded: {stats['count']}")
    avg = stats["average"]
    lines.append(f"Average: {avg:.1f}%" if isinstance(avg, (int, float)) else "Average: N/A")

    high = stats["high"]
    low = stats["low"]
    if high is None:
        lines.append("High: N/A")
    else:
        n, sid, pct, g = high
        lines.append(f"High: {n} (ID: {sid}) - {pct:.1f}% ({g})")
    if low is None:
        lines.append("Low: N/A")
    else:
        n, sid, pct, g = low
        lines.append(f"Low: {n} (ID: {sid}) - {pct:.1f}% ({g})")

    dist = stats["distribution"]
    lines.append("")
    lines.append("Grade Distribution")
    lines.append("-" * 60)
    for grade in ["A", "B", "C", "D", "F"]:
        lines.append(f"{grade}: {dist.get(grade, 0)}")

    lines.append("")
    return "\n".join(lines)


def run(input_json: Path, output_txt: Path) -> int:
    try:
        data = load_grade_data(input_json)
    except Exception as exc:
        output_txt.write_text(f"ERROR: Failed to read input JSON: {exc}\n", encoding="utf-8")
        return 2

    questions, key_answers, key_errors = validate_answer_key(data.get("answer_key"))
    if key_errors:
        output_txt.write_text(
            "ERROR: Invalid answer key:\n" + "\n".join(f"- {e}" for e in key_errors) + "\n",
            encoding="utf-8",
        )
        return 2

    students = data.get("students")
    if not isinstance(students, list):
        output_txt.write_text('ERROR: "students" must be a list.\n', encoding="utf-8")
        return 2

    results, student_errors = grade_students(students, answer_key=key_answers, question_count=len(questions))
    stats = compute_statistics(results)
    report = format_report(
        question_count=len(questions),
        results=results,
        errors=student_errors,
        stats=stats,
    )
    output_txt.write_text(report, encoding="utf-8")
    return 0


def main() -> None:
    input_json = Path(__file__).with_name("grades_input.json")
    output_txt = Path(__file__).with_name("output.txt")
    raise SystemExit(run(input_json=input_json, output_txt=output_txt))


if __name__ == "__main__":
    main()
