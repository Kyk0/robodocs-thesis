/** The public start page. */
import SiteHeader from "../../app/SiteHeader.jsx";
import Duel from "./Duel.jsx";
import Footer from "./Footer.jsx";
import Hero from "./Hero.jsx";
import HowItWorks from "./HowItWorks.jsx";
import LogoBand from "./LogoBand.jsx";
import SideBySide from "./SideBySide.jsx";
import Tools from "./Tools.jsx";

export default function LandingPage() {
  return (
    <div className="min-h-dvh bg-canvas">
      <SiteHeader />
      <main>
        <Hero />
        <LogoBand />
        <SideBySide />
        <HowItWorks />
        <Tools />
        <Duel />
      </main>
      <Footer />
    </div>
  );
}
