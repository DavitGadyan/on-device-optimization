import type { ReactNode } from "react";

export interface SectionTitleProps {
  children: ReactNode;
  as?: "h2" | "h3";
  size?: "lg" | "md";
  tone?: "light" | "dark";
  id?: string;
}

export function SectionTitle({ children, as: Tag = "h2", size = "lg", tone = "light", id }: SectionTitleProps) {
  return (
    <Tag className="ek-title" data-size={size} data-tone={tone} id={id}>
      {children}
    </Tag>
  );
}
