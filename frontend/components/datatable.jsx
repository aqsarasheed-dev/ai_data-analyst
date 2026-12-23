export default function DataTable({ rows, title }) {
  if (!rows || rows.length === 0) return null;
  const cols = rows[0];
  const body = rows.slice(1);
  return (
    <div>
      {title && <h3 className="font-semibold mb-2">{title}</h3>}
      <div className="overflow-x-auto rounded-xl border">
        <table className="min-w-full text-sm">
          <thead className="bg-[#EAE4D6]">
            <tr>
              {cols.map((c, i) => (
                <th key={i} className="px-3 py-2 text-left font-semibold">{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {body.map((row, i) => (
              <tr key={i} className="border-t">
                {row.map((cell, j) => (
                  <td key={j} className="px-3 py-2">{cell === null ? "—" : String(cell)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}