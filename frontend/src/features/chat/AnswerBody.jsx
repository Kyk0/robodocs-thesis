/** The text of an answer with working citations and a bar above every code block. */
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import ServerHtml from "../../components/ServerHtml.jsx";
import CodeBar from "./CodeBar.jsx";

export default function AnswerBody({ html, text, streaming, onCite, sourceTitles = {} }) {
  const ref = useRef(null);
  const [codeBlocks, setCodeBlocks] = useState([]);

  useEffect(() => {
    if (!html || !ref.current) return undefined;
    const blocks = [...ref.current.querySelectorAll("pre")].map((pre) => {
      const holder = document.createElement("div");
      holder.className = "code-bar";
      pre.before(holder);
      return { pre, holder };
    });
    for (const link of ref.current.querySelectorAll('a[href^="http"]')) {
      link.target = "_blank";
      link.rel = "noopener noreferrer";
    }
    for (const link of ref.current.querySelectorAll('a[href^="#a"]')) {
      const title = sourceTitles[link.getAttribute("href").slice(2)];
      if (title) link.title = title;
    }
    setCodeBlocks(blocks);
    return () => blocks.forEach(({ holder }) => holder.remove());
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the titles arrive together with html
  }, [html]);

  function onClick(event) {
    const match = event.target
      .closest("a")
      ?.getAttribute("href")
      ?.match(/^#a(\d+)$/);
    if (match) {
      event.preventDefault();
      onCite(Number(match[1]));
    }
  }

  if (!html)
    return (
      <div className={`answer whitespace-pre-wrap ${streaming ? "answer-streaming" : ""}`}>
        {text}
      </div>
    );
  return (
    <>
      <ServerHtml ref={ref} html={html} className="answer" onClick={onClick} />
      {codeBlocks.map(({ pre, holder }, i) => createPortal(<CodeBar pre={pre} />, holder, i))}
    </>
  );
}
