/** Fixed, slowly drifting colour field that every glass layer refracts. */
export default function Backdrop() {
  return (
    <div className="backdrop" aria-hidden>
      <div className="orb o1" />
      <div className="orb o2" />
      <div className="orb o3" />
      <div className="orb o4" />
      <div className="grain" />
    </div>
  );
}
