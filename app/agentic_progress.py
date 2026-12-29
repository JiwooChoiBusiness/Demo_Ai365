"""Detect repeated work, using the result and cursor as well as the operation."""
from dataclasses import dataclass, field


def recovery(fact):
    if fact.get("action") and fact["status"] != "acknowledged":
        return "외부 변경 결과 미확정 또는 거절. 재발송·우회 금지. 조회 도구로 상태만 확인하거나 사용자에게 알리세요."
    if fact.get("missing"):
        return "폴더와 실제 이름·확장자를 먼저 확인한 뒤 경로를 고치세요."
    if fact.get("test") and fact["status"] != "verified":
        return "실패 항목과 원인을 확인하고 허용된 범위에서 수정한 뒤 해당 시험을 다시 실행하세요."
    return {
        "pending": "시작은 완료가 아닙니다. 기존 작업의 task_output 또는 조회 도구로 종료 상태를 확인하세요.",
        "partial": "일부만 확인했습니다. 필요한 나머지 범위·페이지·커서를 지정하세요.",
        "empty": "자료가 비었습니다. 요청 범위·검색 조건을 확인하고 없는 값을 만들지 마세요.",
        "blocked": "거절된 작업을 반복하거나 다른 도구로 우회하지 마세요.",
        "failed": "오류 원인과 입력을 확인하고 다른 안전한 방법을 선택하세요.",
        "unknown": "근거 부족. 실제 결과를 확인할 수 없으면 미확인으로 보고하세요.",
        "written": "생성만 확인됐습니다. 요청한 산출물을 다시 열어 내용과 수치를 점검하세요.",
        "reported": "자식의 보고문과 실제 실행 근거를 대조하세요.",
    }.get(fact["status"], "")


@dataclass
class Progress:
    seen: dict = field(default_factory=dict)
    repeats: int = 0
    hint: str = ""
    stalled: bool = False

    def record(self, fact):
        key = fact["key"]
        identity = (fact["result"], fact["status"])
        if self.seen.get(key) == identity:
            self.repeats += 1
        else:
            self.repeats = 0
            self.seen[key] = identity
        if len(self.seen) > 64:
            self.seen.pop(next(iter(self.seen)))
        self.hint = recovery(fact)
        limit = 12 if fact["status"] == "pending" else (4 if fact["status"] in ("failed", "empty", "blocked") else 8)
        if self.repeats >= 2:
            self.hint = "같은 결과가 반복됩니다. 같은 호출을 멈추고 조건·경로·검증 방법을 바꾸세요. " + self.hint
        self.stalled = self.repeats >= limit
