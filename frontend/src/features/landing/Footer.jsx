/** The end of the public pages. */
import { Link } from "react-router";
import { Logo } from "../../components/ui/Logo.jsx";
import { AUTHOR } from "../../lib/evaluation.js";

export default function Footer() {
  return (
    <footer className="border-t border-line">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-10 gap-y-5 px-4 py-10 text-sm sm:px-8">
        <Logo className="text-base" />
        <p className="text-muted">
          {AUTHOR.name}, {AUTHOR.year}
        </p>
        <nav aria-label="Footer" className="flex gap-6">
          <Link className="hover:underline" to="/sources">
            Browse sources
          </Link>
          <Link className="hover:underline" to="/results">
            Read the results
          </Link>
          <Link className="hover:underline" to="/contact">
            Contact
          </Link>
        </nav>
      </div>
    </footer>
  );
}
