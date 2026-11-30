export default function Home() {
  const slots = ["09:00", "10:00", "11:00", "12:00", "15:00", "16:00"];
  return (
    <main>
      <h1>Book a slot</h1>
      <ul>
        {slots.map((s) => (
          <li key={s}>
            <button type="button">{s}</button>
          </li>
        ))}
      </ul>
    </main>
  );
}
