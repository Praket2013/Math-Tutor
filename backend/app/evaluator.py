import re

from sympy import EmptySet, Interval, Matrix, Tuple, Union, simplify
from sympy.parsing.latex import parse_latex


_SMALL_NUMBER_WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19
}
_TENS_NUMBER_WORDS = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90
}
_LARGE_NUMBER_WORDS = {
    "thousand": 1_000,
    "million": 1_000_000,
    "billion": 1_000_000_000,
    "trillion": 1_000_000_000_000
}
# This guard replaces model text that could undermine the deterministic grading result.
_INCORRECT_ANSWER_AFFIRMATION = re.compile(
    r"\b(?:your|the student's|student's)\s+(?:final\s+)?answer\s+"
    r"(?:is|was|seems|looks|appears to be)\s+"
    r"(?:(?:absolutely|actually|definitely|indeed)\s+)?"
    r"(?:correct|right|valid|accurate)\b"
    r"|\byou\s+(?:are|were)\s+"
    r"(?:(?:absolutely|definitely|indeed)\s+)?(?:correct|right)\b"
    r"|\byou\s+got\s+(?:it|the answer)\s+right\b"
    r"|\b(?:that|this)\s+(?:final\s+)?answer\s+(?:is|was)\s+"
    r"(?:(?:actually|indeed)\s+)?(?:correct|right|valid)\b",
    re.IGNORECASE
)
_SAFE_INCORRECT_EXPLANATION = (
    "Your response was marked incorrect. Recheck the problem's relationships "
    "and verify each step of your calculation."
)


def _parse_integer_words(words):
    # Build each number in groups, rejecting word orders that are not valid cardinals.
    total = 0
    current = 0
    previous_word = None
    last_scale = float("inf")
    index = 0

    while index < len(words):
        word = words[index]
        if word == "and":
            if (
                previous_word not in {"hundred", *_LARGE_NUMBER_WORDS}
                or index == len(words) - 1
            ):
                return None
            previous_word = word
            index += 1
            continue

        if word in _SMALL_NUMBER_WORDS:
            value = _SMALL_NUMBER_WORDS[word]
            remainder = current % 100

            if current == 0:
                current = value
            elif remainder == 0 and 0 < value < 100:
                current += value
            elif 20 <= remainder <= 90 and remainder % 10 == 0 and 0 < value < 10:
                current += value
            else:
                return None
        elif word in _TENS_NUMBER_WORDS:
            value = _TENS_NUMBER_WORDS[word]
            if current % 100 != 0:
                return None
            current += value
        elif word == "hundred":
            if current == 0 or current >= 100:
                return None
            current *= 100
        elif word in _LARGE_NUMBER_WORDS:
            scale = _LARGE_NUMBER_WORDS[word]
            if current == 0 or scale >= last_scale:
                return None
            total += current * scale
            current = 0
            last_scale = scale
        else:
            return None

        previous_word = word
        index += 1

    return total + current


def _number_words_to_digits(answer):
    """Convert supported English number words to digits, or return None if unsupported."""
    text = re.sub(r"[.,!?]+$", "", answer.strip().lower())
    text = re.sub(r"[-\u2010-\u2015]", " ", text)
    if not re.fullmatch(r"[a-z]+(?:\s+[a-z]+)*", text):
        return None

    words = text.split()
    sign = 1
    if words[0] in {"negative", "minus", "positive", "plus"}:
        sign = -1 if words.pop(0) in {"negative", "minus"} else 1
        if not words:
            return None

    if "point" in words:
        if words.count("point") != 1:
            return None
        point_index = words.index("point")
        integer_words = words[:point_index]
        decimal_words = words[point_index + 1:]
        if not decimal_words:
            return None

        integer_part = _parse_integer_words(integer_words) if integer_words else 0
        if integer_part is None:
            return None

        # Decimal words represent individual digits ("point two five" -> .25).
        digits = []
        for word in decimal_words:
            value = _SMALL_NUMBER_WORDS.get(word)
            if value is None or value > 9:
                return None
            digits.append(str(value))
        return f"{'-' if sign < 0 else ''}{integer_part}.{''.join(digits)}"

    value = _parse_integer_words(words)
    if value is None:
        return None
    return str(sign * value)


def normalize_answer(answer):
    # Remove common presentation-only differences before parsing mathematical meaning.
    answer = answer.strip()
    boxed = re.fullmatch(r"\\boxed\{(.*)\}", answer, re.DOTALL)
    if boxed:
        answer = boxed.group(1)

    answer = answer.replace(r"\$", "")
    answer = answer.replace("$", "")
    answer = answer.replace(r"\left", "")
    answer = answer.replace(r"\right", "")
    answer = answer.replace(r"\dfrac", r"\frac")
    answer = answer.replace(r"\tfrac", r"\frac")
    answer = answer.replace(r"\(", "")
    answer = answer.replace(r"\)", "")
    answer = answer.replace(r"\[", "")
    answer = answer.replace(r"\]", "")
    number_words = _number_words_to_digits(answer)
    if number_words is not None:
        answer = number_words
    answer = answer.replace(" ", "")

    if re.fullmatch(r"[+-]?\d{1,3}(,\d{3})+(\.\d+)?", answer):
        answer = answer.replace(",", "")

    return answer


def _split_top_level(text, separator):
    parts = []
    start = 0
    depth = 0
    index = 0

    # Track nested delimiters so separators inside fractions/tuples are not split apart.
    while index < len(text):
        char = text[index]
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif depth == 0 and text.startswith(separator, index):
            parts.append(text[start:index])
            index += len(separator)
            start = index
            continue

        index += 1

    parts.append(text[start:])
    return parts


def _outer_contents(text, left, right):
    if not (text.startswith(left) and text.endswith(right)):
        return None

    # Accept a wrapper only when its matching close delimiter is the final character.
    depth = 0
    for index, char in enumerate(text):
        if char == left:
            depth += 1
        elif char == right:
            depth -= 1
            if depth == 0 and index != len(text) - 1:
                return None

    return text[1:-1]


def _parse_interval(text):
    if len(text) < 3 or text[0] not in "[(" or text[-1] not in ")]":
        raise ValueError("Invalid interval")

    bounds = _split_top_level(text[1:-1], ",")
    if len(bounds) != 2:
        raise ValueError("An interval must have two endpoints")

    left = parse_latex(bounds[0])
    right = parse_latex(bounds[1])
    # Interval() stores endpoint openness explicitly for later comparison.
    return Interval(
        left,
        right,
        left_open=text[0] == "(",
        right_open=text[-1] == ")"
    )


def _parse_matrix(text):
    match = re.fullmatch(
        r"\\begin\{(p|b|B|v|V)?matrix\}(.*)\\end\{\1?matrix\}",
        text,
        re.DOTALL
    )
    if not match:
        raise ValueError("Invalid matrix")

    # LaTeX uses \\ between rows and & between columns.
    rows = re.split(r"\\\\", match.group(2))
    values = [
        [parse_latex(cell) for cell in row.split("&")]
        for row in rows
    ]
    if not values or any(len(row) != len(values[0]) for row in values):
        raise ValueError("Matrix rows must have the same number of entries")
    return Matrix(values)


def _parse_answer(answer, interval_context=False):
    answer = normalize_answer(answer)

    # Parse unions before commas, since each union member may itself contain endpoints.
    union_parts = _split_top_level(answer, r"\cup")
    if len(union_parts) > 1:
        return Union(*[
            _parse_interval(part)
            for part in union_parts
        ])

    if answer.startswith(r"\begin{") and "matrix}" in answer:
        return _parse_matrix(answer)

    if answer.startswith("[") or answer.endswith("]") or interval_context:
        try:
            return _parse_interval(answer)
        except ValueError:
            if interval_context:
                raise

    contents = _outer_contents(answer, "(", ")")
    if contents is not None:
        parts = _split_top_level(contents, ",")
        if len(parts) > 1:
            return Tuple(*[_parse_answer(part) for part in parts])

    parts = _split_top_level(answer, ",")
    if len(parts) > 1:
        return Tuple(*[_parse_answer(part) for part in parts])

    if answer.startswith(r"\{") and answer.endswith(r"\}"):
        contents = answer[2:-2]
        parts = _split_top_level(contents, ",")
        if len(parts) > 1:
            return Union(*[_parse_answer(part) for part in parts])

    return parse_latex(answer)


def _equivalent(left, right):
    # Preserve order for tuples and dimensions/endpoints for matrices and intervals.
    if isinstance(left, Tuple) and isinstance(right, Tuple):
        return len(left) == len(right) and all(
            _equivalent(left_item, right_item)
            for left_item, right_item in zip(left, right)
        )

    if isinstance(left, Matrix) and isinstance(right, Matrix):
        return left.shape == right.shape and all(
            simplify(left[row, col] - right[row, col]) == 0
            for row in range(left.rows)
            for col in range(left.cols)
        )

    if isinstance(left, Interval) and isinstance(right, Interval):
        return (
            _equivalent(left.start, right.start)
            and _equivalent(left.end, right.end)
            and left.left_open == right.left_open
            and left.right_open == right.right_open
        )

    if isinstance(left, Union) and isinstance(right, Union):
        # Set equality is checked by ensuring their symmetric difference is empty.
        return simplify(left.symmetric_difference(right)) == EmptySet

    return simplify(left - right) == 0


def check_answer(student_answer, correct_answer):
    if not student_answer or not correct_answer:
        return False

    student = normalize_answer(student_answer)
    correct = normalize_answer(correct_answer)

    if student == correct:
        return True

    try:
        student_expr = _parse_answer(student)
        correct_expr = _parse_answer(correct)
        return _equivalent(student_expr, correct_expr)
    # Invalid student syntax is simply incorrect; unexpected non-parser errors still surface.
    except (TypeError, ValueError, SyntaxError):
        return False
    except Exception as error:
        if error.__class__.__module__.startswith("sympy.parsing.latex"):
            return False
        raise


def generate_feedback(
    correct_answer,
    solution,
    is_correct,
    incorrect_explanation=None
):

    if is_correct:

        return {
            "status": "correct",
            "message": "Correct! Great work.",
            "explanation": solution,
            "possible_mistakes": []
        }

    if not incorrect_explanation:
        raise ValueError("An explanation is required for an incorrect answer.")

    # Prevent the language model from contradicting the answer check's verdict.
    if _INCORRECT_ANSWER_AFFIRMATION.search(incorrect_explanation):
        incorrect_explanation = _SAFE_INCORRECT_EXPLANATION

    return {
        "status": "incorrect",
        "message": "Not quite! Let's review your work.",
        "correct_answer": correct_answer,
        "explanation": incorrect_explanation,
        "possible_mistakes": []
    }
