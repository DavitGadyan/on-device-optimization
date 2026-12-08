import type { ButtonHTMLAttributes } from "react";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  tone?: "light" | "dark";
  pressed?: boolean;
  busy?: boolean;
}

export function Button({ tone = "light", pressed, busy, className, type = "button", children, ...rest }: ButtonProps) {
  return (
    <button
      type={type}
      className={`ek-btn${className ? ` ${className}` : ""}`}
      data-tone={tone}
      data-pressed={pressed}
      data-busy={busy}
      aria-pressed={pressed}
      aria-busy={busy}
      {...rest}
    >
      {children}
    </button>
  );
}
