/** The only place that inserts HTML; the server has cleaned it before. */
export default function ServerHtml({ html, ...props }) {
  return <div {...props} dangerouslySetInnerHTML={{ __html: html }} />;
}
