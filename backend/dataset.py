from datasets import load_dataset
import random
import re

DATASET_NAME = "qwedsacf/competition_math"

print("Loading math dataset...")

dataset = load_dataset(
    DATASET_NAME,
    split="train"
)

print(f"Loaded {len(dataset)} questions!")


def extract_answer(solution):
    """
    Extract the final answer from the
    last \\boxed{...} in the solution.
    """

    matches = list(re.finditer(r"\\boxed\s*\{", solution))

    if not matches:
        return None

    start = matches[-1].end()
    depth = 1

    for i in range(start, len(solution)):
        if solution[i] == "{":
            depth += 1
        elif solution[i] == "}":
            depth -= 1

            if depth == 0:
                return solution[start:i]

    return None


def get_question(level=None, subject=None):

    candidates = []

    for item in dataset:

        if level and item["level"] != level:
            continue

        if subject and item["type"] != subject:
            continue

        candidates.append(item)

    if not candidates:
        return None

    question = random.choice(candidates)

    return {
        "problem": question["problem"],
        "solution": question["solution"],
        "answer": extract_answer(question["solution"]),
        "level": question["level"],
        "subject": question["type"]
    }


def get_subjects():
    return sorted(set(dataset["type"]))


def get_levels():
    return sorted(set(dataset["level"]))