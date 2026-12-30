/** An on/off switch with a label, built on Radix. */
import * as SwitchPrimitive from "@radix-ui/react-switch";
import { cn } from "../../lib/cn.js";

export function Switch({ id, label, checked, onCheckedChange, className }) {
  return (
    <span className={cn("inline-flex items-center gap-2", className)}>
      <SwitchPrimitive.Root
        id={id}
        checked={checked}
        onCheckedChange={onCheckedChange}
        className="relative h-[18px] w-8 shrink-0 rounded-full bg-line-strong transition-colors data-[state=checked]:bg-accent"
      >
        <SwitchPrimitive.Thumb className="block size-3.5 translate-x-0.5 rounded-full bg-white shadow-card transition-transform data-[state=checked]:translate-x-4" />
      </SwitchPrimitive.Root>
      <label htmlFor={id} className="cursor-pointer select-none">
        {label}
      </label>
    </span>
  );
}
