"""
validators.py
-------------
Business-rule validation for question content and workflow movement.

State machine
-------------
  Uploaded               -> Draft                      (Keep from Upload Review)
  Draft                  -> Submitted for Review
  Submitted for Review   -> Assigned for Review | Sent Back | Rejected
  Assigned for Review    -> Under Review | Sent Back
  Under Review           -> Approved | Rejected | Sent Back | Duplicate
  Approved               -> Submitted | Sent Back
  Submitted              -> Locked
  Locked                 -> (terminal)

Hard delete is allowed only for Uploaded, Draft, or Rejected rows.
Approved and Submitted rows must not be deleted (handled in crud.py).
"""

from fastapi import HTTPException

VALID_QUESTION_TYPES = {
    "MCQ-4",
    "MCQ-5",
    "MULTI_SELECT",
    "FILL_BLANK",
    "CASE_STUDY",
    "TRUE_FALSE",
    "MATCHING",
}
LEGACY_TYPE_ALIASES = {
    "MULTI": "MULTI_SELECT",
    "FILL": "FILL_BLANK",
    "CASE": "CASE_STUDY",
    "TRUE/FALSE": "TRUE_FALSE",
    "TRUE_FALSE": "TRUE_FALSE",
    "TF": "TRUE_FALSE",
    "MATCH": "MATCHING",
    "MATCH_THE_FOLLOWING": "MATCHING",
}
VALID_DIFFICULTY = {"Easy", "Medium", "Difficult", "Hard"}
VALID_DIFFICULTY_ALIASES = {"easy": "Easy", "medium": "Medium", "difficult": "Difficult", "hard": "Hard"}

VALID_STATUS = {
    "Uploaded",
    "Draft",
    "Submitted for Review",
    "Assigned for Review",
    "Under Review",
    "Approved",
    "Rejected",
    "Sent Back",
    "Duplicate",
    "Submitted",
    "Locked",
}
ALLOWED_TRANSITIONS = {
    "Uploaded": {"Draft"},
    "Draft": {"Submitted for Review", "Assigned for Review", "Rejected"},
    "Submitted for Review": {"Assigned for Review", "Sent Back", "Rejected"},
    "Assigned for Review": {"Under Review", "Sent Back", "Approved", "Rejected", "Duplicate"},
    "Under Review": {"Approved", "Rejected", "Sent Back", "Duplicate"},
    "Approved": {"Submitted", "Sent Back"},
    "Rejected": set(),
    "Sent Back": {"Draft", "Submitted for Review"},
    "Duplicate": set(),
    "Submitted": {"Locked"},
    "Locked": set(),
}

# Hard delete allowed only from these states.
DELETABLE_STATUSES = {"Uploaded", "Draft", "Rejected", "Duplicate"}


def _err(message: str):
    raise HTTPException(status_code=400, detail=message)


def clean_text(value):
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def normalize_question_type(value: str) -> str:
    raw = (value or "").strip().upper().replace(" ", "_")
    raw = LEGACY_TYPE_ALIASES.get(raw, raw)
    if raw not in VALID_QUESTION_TYPES:
        _err(f"question_type must be one of {sorted(VALID_QUESTION_TYPES)}")
    return raw


def normalize_difficulty(value: str) -> str:
    raw = (value or "Easy").strip()
    normalized = VALID_DIFFICULTY_ALIASES.get(raw.lower(), raw)
    if normalized not in VALID_DIFFICULTY:
        _err(f"difficulty must be one of {sorted(VALID_DIFFICULTY)}")
    return normalized


def normalize_status(value: str) -> str:
    raw = (value or "Draft").strip()
    for status in VALID_STATUS:
        if raw.lower() == status.lower():
            return status
    _err(f"status must be one of {sorted(VALID_STATUS)}")


def answer_value(data: dict) -> str:
    return clean_text(data.get("correct_answers")) or clean_text(data.get("correct_answer")) or ""


def available_option_keys(data: dict):
    keys = []
    for letter in ["a", "b", "c", "d", "e"]:
        if clean_text(data.get(f"option_{letter}")):
            keys.append(letter.upper())
    return keys


def require_options(data: dict, letters):
    for letter in letters:
        if not clean_text(data.get(f"option_{letter.lower()}")):
            _err(f"{data.get('question_type')} requires option_{letter.lower()}")


def set_answer_fields(data: dict, answer: str) -> None:
    data["correct_answers"] = answer
    data["correct_answer"] = answer


def validate_single_choice(data: dict, letters, label: str) -> None:
    require_options(data, letters)
    answer = answer_value(data).upper().replace(" ", "")
    if answer not in letters:
        _err(f"{label} correct_answers must be one value from {', '.join(letters)}")
    set_answer_fields(data, answer)


def validate_multi_select(data: dict, label: str = "MULTI_SELECT") -> None:
    option_keys = available_option_keys(data)
    if len(option_keys) < 2:
        _err(f"{label} requires at least two options")

    raw = answer_value(data).upper().replace(" ", "")
    if not raw:
        _err(f"{label} requires correct_answers like A,C")

    parts = [part for part in raw.split(",") if part]
    if len(set(parts)) < 2:
        _err(f"{label} correct_answers must contain more than one answer, such as A,C")

    invalid = [part for part in parts if part not in option_keys]
    if invalid:
        _err(f"{label} correct_answers contains unavailable option key(s): {', '.join(invalid)}")

    normalized = ",".join(dict.fromkeys(parts))
    set_answer_fields(data, normalized)


def validate_question(data: dict) -> None:
    for key, value in list(data.items()):
        if isinstance(value, str):
            data[key] = clean_text(value)

    qtype = normalize_question_type(data.get("question_type"))
    data["question_type"] = qtype

    if not clean_text(data.get("question_text")):
        _err("question_text is required")
    if not clean_text(data.get("subject")):
        _err("subject is required")
    if not clean_text(data.get("created_by")):
        _err("created_by is required")

    data["difficulty"] = normalize_difficulty(data.get("difficulty"))
    data["status"] = normalize_status(data.get("status"))

    if qtype == "MCQ-4":
        validate_single_choice(data, ["A", "B", "C", "D"], "MCQ-4")
        data["option_e"] = None
    elif qtype == "MCQ-5":
        validate_single_choice(data, ["A", "B", "C", "D", "E"], "MCQ-5")
    elif qtype == "MULTI_SELECT":
        validate_multi_select(data)
    elif qtype == "FILL_BLANK":
        answer = answer_value(data)
        if not answer:
            _err("FILL_BLANK correct_answers should contain a text answer")
        set_answer_fields(data, answer)
    elif qtype == "TRUE_FALSE":
        answer = answer_value(data).upper().replace(" ", "")
        allowed = {"TRUE", "FALSE", "T", "F"}
        if answer not in allowed:
            _err("TRUE_FALSE correct_answers must be True or False")
        normalized = "True" if answer in {"TRUE", "T"} else "False"
        data["option_a"] = clean_text(data.get("option_a")) or "True"
        data["option_b"] = clean_text(data.get("option_b")) or "False"
        data["option_c"] = None
        data["option_d"] = None
        data["option_e"] = None
        set_answer_fields(data, normalized)
    elif qtype == "MATCHING":
        option_keys = available_option_keys(data)
        if len(option_keys) < 2:
            _err("MATCHING requires at least two matching pairs in option_a, option_b, etc.")
        answer = answer_value(data)
        if not answer:
            _err("MATCHING requires correct_answers with the correct pair mapping")
        set_answer_fields(data, answer)
    elif qtype == "CASE_STUDY":
        if not clean_text(data.get("case_text")):
            _err("CASE_STUDY requires case_text")
        option_keys = available_option_keys(data)
        raw_answer = answer_value(data)
        if "," in raw_answer:
            validate_multi_select(data, "CASE_STUDY")
        elif option_keys:
            if len(option_keys) == 5:
                validate_single_choice(data, ["A", "B", "C", "D", "E"], "CASE_STUDY")
            else:
                validate_single_choice(data, ["A", "B", "C", "D"], "CASE_STUDY")
        elif not raw_answer:
            _err("CASE_STUDY requires correct_answers")
        else:
            set_answer_fields(data, raw_answer)


def validate_status_transition(current_status: str, new_status: str) -> str:
    current = normalize_status(current_status)
    target = normalize_status(new_status)
    if target == current:
        return target
    if target not in ALLOWED_TRANSITIONS[current]:
        allowed_list = sorted(ALLOWED_TRANSITIONS[current]) or ["no further status"]
        _err(f"Invalid status transition: {current} can move only to {allowed_list}")
    return target


def can_delete(current_status: str) -> bool:
    """Approved and Submitted rows are locked; everything else may be deleted."""
    try:
        normalized = normalize_status(current_status)
    except HTTPException:
        return False
    return normalized in DELETABLE_STATUSES
