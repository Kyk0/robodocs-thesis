/** Joins class names; a later Tailwind class wins over an earlier one of the same kind. */
import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export const cn = (...parts) => twMerge(clsx(parts));
