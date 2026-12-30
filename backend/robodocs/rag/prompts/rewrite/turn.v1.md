---
name: rewrite/turn
version: v1
description: >-
  One earlier turn of the conversation in the rewrite request. Turns are joined with a blank
  line.
variables:
  question: The question of that turn.
  answer: The answer of that turn, cut to HISTORY_ANSWER_CHARS.
---

User: {question}
Assistant: {answer}
