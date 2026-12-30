---
name: answer/user-with-stack
version: v1
description: >-
  User message with the question when a stack is selected.
variables:
  stack: The stack the user selected, such as "ROS 2 Jazzy".
  question: The standalone question, after the follow-up rewrite.
---

Stack: {stack}
Question: {question}
