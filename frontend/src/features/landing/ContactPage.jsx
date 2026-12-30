/** The contact page with the e-mail address. */
import { Check, Copy, Mail } from "lucide-react";
import SiteHeader from "../../app/SiteHeader.jsx";
import { Button, buttonClass } from "../../components/ui/Button.jsx";
import { useCopy } from "../../hooks/useCopy.js";
import { AUTHOR } from "../../lib/evaluation.js";
import Footer from "./Footer.jsx";

export default function ContactPage() {
  const { copied, copy } = useCopy();
  return (
    <div className="flex min-h-dvh flex-col bg-canvas">
      <SiteHeader />
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-20 sm:px-8 sm:py-28">
        <h1 className="text-5xl leading-none font-bold tracking-tight sm:text-7xl">Write to me</h1>
        <p className="mt-6 max-w-lg text-xl leading-relaxed text-pretty">
          Do you have a question, found a wrong answer or need an account? Send me an email.
        </p>
        <p className="mt-10 text-xl font-semibold break-words sm:text-3xl">{AUTHOR.email}</p>
        <div className="mt-6 flex flex-wrap gap-3">
          <a
            href={`mailto:${AUTHOR.email}?subject=RoboDocs`}
            className={buttonClass({ variant: "primary", size: "lg" })}
          >
            <Mail aria-hidden="true" /> Send an email
          </a>
          <Button size="lg" onClick={() => copy(AUTHOR.email)}>
            {copied ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />}
            <span aria-live="polite">{copied ? "Copied" : "Copy the address"}</span>
          </Button>
        </div>
      </main>
      <Footer />
    </div>
  );
}
