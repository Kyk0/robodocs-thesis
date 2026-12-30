/** The first screen of the start page. */
import { Link } from "react-router";
import { buttonClass } from "../../components/ui/Button.jsx";
import CallToAction from "./CallToAction.jsx";
import HeroChat from "./HeroChat.jsx";

export default function Hero() {
  return (
    <section className="overflow-hidden bg-subtle">
      <div className="mx-auto grid max-w-6xl items-center gap-x-14 gap-y-10 px-4 py-14 sm:px-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)] lg:py-20">
        <div>
          <h1 className="text-[3.2rem] leading-[0.96] font-bold tracking-[-0.035em] text-balance sm:text-[4.8rem]">
            Ask the robotics docs
          </h1>
          <p className="mt-6 max-w-lg text-lg leading-relaxed text-pretty sm:text-xl">
            RoboDocs finds the right page in the documentation of 36 robotics tools, for the
            versions you use, and answers with the source.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <CallToAction />
            <Link to="/results" className={buttonClass({ size: "lg" })}>
              See the results
            </Link>
          </div>
        </div>
        <HeroChat />
      </div>
    </section>
  );
}
