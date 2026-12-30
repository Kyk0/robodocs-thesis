/** The main button: sign in, or open the assistant. */
import { Link } from "react-router";
import { buttonClass } from "../../components/ui/Button.jsx";
import { useAuth } from "../../hooks/useAuth.jsx";

export default function CallToAction({ size = "lg", className }) {
  const { accounts, user } = useAuth();
  const signIn = accounts && !user;
  return (
    <Link
      to={signIn ? "/login" : "/chat"}
      className={buttonClass({ variant: "primary", size, className })}
    >
      {signIn ? "Sign in" : "Open the assistant"}
    </Link>
  );
}
