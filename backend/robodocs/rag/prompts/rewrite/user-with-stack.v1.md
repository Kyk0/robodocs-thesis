---
name: rewrite/user-with-stack
version: v1
description: >-
  User message for the follow-up rewrite when a stack is selected.
variables:
  stack: The stack the user selected, such as "ROS 2 Jazzy".
  turns: The earlier turns, each rendered with rewrite/turn, joined with a blank line.
  question: The last question, as the user wrote it.
---

Selected stack: {stack}

Conversation so far:
{turns}

Last question: {question}

Standalone question:
