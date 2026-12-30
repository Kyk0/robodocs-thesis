/** The menu with everything an administrator can do with one user. */
import { MoreHorizontal } from "lucide-react";
import { Button } from "../../components/ui/Button.jsx";
import {
  Popover,
  PopoverClose,
  PopoverContent,
  PopoverTrigger,
} from "../../components/ui/Popover.jsx";
import { cn } from "../../lib/cn.js";

function Item({ danger, ...props }) {
  return (
    <PopoverClose asChild>
      <button
        type="button"
        className={cn(
          "w-full rounded-md px-2.5 py-1.5 text-left text-sm hover:bg-soft",
          danger && "text-danger",
        )}
        {...props}
      />
    </PopoverClose>
  );
}

export default function UserActions({ user, actions }) {
  const admin = user.role === "admin";
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button size="icon-sm" variant="ghost" aria-label={`Actions for ${user.username}`}>
          <MoreHorizontal aria-hidden="true" />
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-52 p-1.5">
        <Item onClick={() => actions.role(user, admin ? "user" : "admin")}>
          Make {admin ? "user" : "admin"}
        </Item>
        <Item
          onClick={() => actions.status(user, user.status === "active" ? "disabled" : "active")}
        >
          {user.status === "active" ? "Disable" : "Enable"}
        </Item>
        <Item onClick={() => actions.resetPassword(user)}>New one-time password</Item>
        <Item onClick={() => actions.resetTwoFactor(user)}>Reset 2FA</Item>
        <Item onClick={() => actions.signOut(user)}>Sign out everywhere</Item>
        <div className="my-1 border-t border-line" />
        <Item danger onClick={() => actions.remove(user)}>
          Delete user
        </Item>
      </PopoverContent>
    </Popover>
  );
}
