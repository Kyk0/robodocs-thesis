/** Sample data: one question answered with and without the documentation. */

const answer = (rag, text) => ({
  answer: text,
  answer_html: `<p>${text}</p>`,
  rag,
  finish_reason: "stop",
});

export const askBoth = {
  rag: answer(true, "Sample answer with documentation: the value is taken from the cited page."),
  no_rag: answer(false, "Sample answer without documentation: the model answers from memory."),
};
