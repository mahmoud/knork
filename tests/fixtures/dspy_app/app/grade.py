import dspy


def grade(answer: str) -> str:
    return dspy.Predict("answer -> grade")(answer=answer).grade
