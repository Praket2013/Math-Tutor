from datasets import load_dataset
import random
import re

DATASET_NAME = "qwedsacf/competition_math"

# Load once at import time so question requests can filter the in-memory dataset.
print("Loading math dataset...")

dataset = load_dataset(
    DATASET_NAME,
    split="train"
)

print(f"Loaded {len(dataset)} questions!")


def extract_answer(solution):
    """
    Extract the final answer from the last \\boxed{...} in the solution.

    Counting nested braces lets boxed answers contain LaTeX groups of their own.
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

    # Apply both optional filters before choosing so each returned question matches them.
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
    # Deduplicate dataset labels and sort them for a stable dropdown order.
    return sorted(set(dataset["type"]))


def get_levels():
    # Keep difficulty options stable regardless of dataset row order.
    return sorted(set(dataset["level"]))