import { NOT_MEASURED } from "../format";

/** A number that came from a record, or the words saying it has not been measured. Never an estimate. */
export function Measured({ value, unit }: { value: string | null | undefined; unit?: string }) {
  if (value == null) return <span className="ek-notmeasured">{NOT_MEASURED}</span>;
  return (
    <>
      {value}
      {unit ? ` ${unit}` : ""}
    </>
  );
}
