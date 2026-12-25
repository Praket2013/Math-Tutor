import unittest

from app.evaluator import check_answer, generate_feedback


class CheckAnswerTests(unittest.TestCase):
    def test_equivalent_fraction_formats(self):
        self.assertTrue(check_answer("0.625", r"\frac{5}{8}"))
        self.assertTrue(check_answer(r"\dfrac{3}{4}", "0.75"))

    def test_spelled_out_numbers(self):
        self.assertTrue(check_answer("five", "5"))
        self.assertTrue(check_answer("Four", "4"))
        self.assertTrue(check_answer("twenty-one", "21"))
        self.assertTrue(check_answer("one hundred and five", "105"))
        self.assertTrue(check_answer("negative five", "-5"))
        self.assertTrue(check_answer("five point two five", "5.25"))
        self.assertTrue(check_answer("five point zero", "5"))
        self.assertFalse(check_answer("five and four", "9"))

    def test_coordinate_tuples(self):
        self.assertTrue(
            check_answer(r"\left(\frac{3}{4}, 5\right)", "(0.75, 5)")
        )
        self.assertFalse(check_answer("(3, -1)", "(-1, 3)"))

    def test_intervals_and_unions(self):
        self.assertTrue(check_answer("[0,3)", "[0, 3)"))
        self.assertTrue(
            check_answer(
                r"(-\infty,-27)\cup(-27,\infty)",
                r"(-\infty,-27)\cup(-27,\infty)"
            )
        )
        self.assertFalse(check_answer("[0,3)", "[0,3]"))

    def test_matrices(self):
        answer = r"\begin{pmatrix}1&0\\0&3\end{pmatrix}"
        self.assertTrue(
            check_answer(answer, r"\begin{pmatrix}1&0\\0&3\end{pmatrix}")
        )

    def test_currency_and_boxed_answers(self):
        self.assertTrue(check_answer(r"\$42,409", "$42409"))
        self.assertTrue(check_answer(r"\boxed{3}", "3"))

    def test_incorrect_or_unparseable_answers_are_not_correct(self):
        self.assertFalse(check_answer("not a number", "3"))
        self.assertFalse(check_answer("4", "3"))

    def test_incorrect_feedback_uses_model_explanation(self):
        explanation = "You may have subtracted the terms instead of combining them."

        feedback = generate_feedback(
            correct_answer="5",
            solution="Add 2 and 3 to get 5.",
            is_correct=False,
            incorrect_explanation=explanation
        )

        self.assertEqual(feedback["explanation"], explanation)
        self.assertEqual(feedback["possible_mistakes"], [])

    def test_incorrect_feedback_replaces_contradictory_answer_claim(self):
        feedback = generate_feedback(
            correct_answer="80",
            solution="The correct angle is 80 degrees.",
            is_correct=False,
            incorrect_explanation=(
                "Your final answer is correct. The derivation is also correct."
            )
        )

        self.assertEqual(
            feedback["explanation"],
            "Your response was marked incorrect. Recheck the problem's "
            "relationships and verify each step of your calculation."
        )

    def test_incorrect_feedback_keeps_explicit_negative_claim(self):
        explanation = "Your answer is not correct; recheck the final calculation."

        feedback = generate_feedback(
            correct_answer="80",
            solution="The correct angle is 80 degrees.",
            is_correct=False,
            incorrect_explanation=explanation
        )

        self.assertEqual(feedback["explanation"], explanation)


if __name__ == "__main__":
    unittest.main()
