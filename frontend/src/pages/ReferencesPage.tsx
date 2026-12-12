import React, { useEffect, useState } from "react";
import { ExternalLink } from "lucide-react";
import { api } from "../services/api";

const STATUS_BADGES: Record<string, string> = {
  "Directly integrated": "bg-[#EAF4EE] text-[#36754B] border-[#BBD9C6]",
  "Installed dependency": "bg-sky-50 text-[#315D78] border-sky-200",
  "Independently implemented": "bg-amber-50 text-[#926116] border-amber-200",
  "Research reference": "bg-slate-100 text-[#475569] border-[#DCE1E7]",
};

export const ReferencesPage: React.FC = () => {
  const [repos, setRepos] = useState<any[]>([]);
  const [mapping, setMapping] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .references()
      .then((res) => {
        setRepos(res.repositories || []);
        setMapping(res.module_mapping || []);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-sm text-[#64748B] py-10">Loading repository references...</div>;

  return (
    <div className="space-y-4">
      <div className="eng-card p-4">
        <h2 className="text-base font-semibold">GitHub Repositories & Open-Source Technologies</h2>
        <p className="text-xs text-[#64748B] mt-1">
          Transparent attribution distinguishing directly integrated Apache-2.0 modules, installed libraries,
          independently implemented equivalents, and research-only references.
        </p>
      </div>

      {/* Module Mapping Table */}
      <div className="eng-card overflow-hidden">
        <div className="px-4 py-3 border-b border-[#DCE1E7]">
          <h3 className="text-sm font-semibold">Repository-to-Module Mapping</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-[560px] w-full text-left text-xs">
            <thead className="bg-[#F5F6F8] text-[#64748B] border-b border-[#DCE1E7]">
              <tr>
                <th className="py-2 px-3">Repository / Library</th>
                <th className="py-2 px-3">CrackSHM Responsibility</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE1E7]">
              {mapping.map((m) => (
                <tr key={m.repo}>
                  <td className="py-2 px-3 font-semibold">{m.repo}</td>
                  <td className="py-2 px-3 text-[#1F2937]">{m.role}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Detailed Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {repos.map((r) => (
          <div key={r.id} className="eng-card p-4 space-y-2.5 flex flex-col justify-between">
            <div className="space-y-2">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <a
                    href={r.url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-sm font-semibold text-[#315D78] hover:underline inline-flex items-center gap-1"
                  >
                    <span>{r.name}</span>
                    <ExternalLink className="w-3.5 h-3.5" />
                  </a>
                  <div className="text-[11px] text-[#64748B]">
                    Author: {r.author} • License: {r.license}
                  </div>
                </div>
                <span
                  className={`px-2 py-0.5 text-[11px] font-medium rounded border ${
                    STATUS_BADGES[r.integration_status] || "bg-slate-100 text-[#475569] border-[#DCE1E7]"
                  }`}
                >
                  {r.integration_status}
                </span>
              </div>

              <p className="text-xs text-[#1F2937]">{r.description}</p>

              <div className="text-xs">
                <div className="font-semibold text-[#64748B]">CrackSHM Modules:</div>
                <ul className="list-disc pl-4 text-[11px] text-[#1F2937] mt-0.5">
                  {(r.crackshm_modules || []).map((mod: string) => (
                    <li key={mod} className="font-mono">
                      {mod}
                    </li>
                  ))}
                </ul>
              </div>
            </div>

            <div className="pt-2 border-t border-[#DCE1E7] text-[11px] text-[#64748B] space-y-0.5">
              <div>
                <b>Version / Commit:</b> <span className="font-mono">{r.commit_or_version}</span>
              </div>
              <div>
                <b>Weights:</b> {r.weights_source}
              </div>
              <div>
                <b>Limitations:</b> {r.limitations}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
