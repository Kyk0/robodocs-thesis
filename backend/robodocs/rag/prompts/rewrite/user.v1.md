---
name: rewrite/user
version: v1
description: >-
  User message for the follow-up rewrite when no stack is selected.
variables:
  turns: The earlier turns, each rendered with rewrite/turn, joined with a blank line.
  question: The last question, as the user wrote it.
---

Conversation so far:
{turns}

Last question: {question}

Standalone question:
