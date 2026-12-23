export default function CleaningReport({ report }) {
  const cards = [
  { label: "Original rows", value: report.original_rows, color: "bg-[#EAE4D6]" },
  { label: "Duplicates removed", value: report.duplicates_removed, color: "bg-[#F6DCCE]" },
  { label: "Missing values fixed", value: report.missing_values_fixed, color: "bg-[#F3E7C9]" },
  { label: "Clean rows", value: report.cleaned_rows, color: "bg-[#E2E8D9]" },
];
  return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
      {cards.map((c) => (
        <div key={c.label} className={`${c.color} rounded-xl p-4 text-center`}>
          <p className="text-2xl font-bold">{c.value}</p>
          <p className="text-xs text-gray-600">{c.label}</p>
        </div>
      ))}
    </div>
  );
}