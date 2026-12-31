// Purpose: Tab 2 of the Jurisdiction Rule Studio—lets Legal Admins configure Agent 2's required extraction fields across Groups A–D (Parties, Authority, Effectiveness, Execution), including is_critical, is_pii, and requires_bbox_citation flags.

"use client";

import React, { useState } from "react";
import { FieldGroup, RequiredFieldDef } from "@/types/contracts";

interface RequiredFieldsTabProps {
  fields: RequiredFieldDef[];
  onChange: (updated: RequiredFieldDef[]) => void;
  readOnly?: boolean;
}

const GROUP_LABELS: Record<FieldGroup, string> = {
  A: "Group A: Parties (Principal, Agents, Successors)",
  B: "Group B: Authority (Powers & Scope)",
  C: "Group C: Effectiveness (Dates, Durability, Revocation)",
  D: "Group D: Execution (Signatures, Witnesses, Notary)",
};

export default function RequiredFieldsTab({
  fields,
  onChange,
  readOnly = false,
}: RequiredFieldsTabProps) {
  const [fieldKey, setFieldKey] = useState("");
  const [label, setLabel] = useState("");
  const [group, setGroup] = useState<FieldGroup>("A");
  const [dataType, setDataType] = useState<RequiredFieldDef["data_type"]>("string");
  const [isPii, setIsPii] = useState(false);
  const [isCritical, setIsCritical] = useState(true);

  const toggleFlag = (
    key: string,
    flag: "required" | "is_critical" | "is_pii" | "requires_bbox_citation"
  ) => {
    onChange(
      fields.map((f) => (f.field_key === key ? { ...f, [flag]: !f[flag] } : f))
    );
  };

  const handleRemove = (key: string) => {
    onChange(fields.filter((f) => f.field_key !== key));
  };

  const handleAdd = (e: React.FormEvent) => {
    e.preventDefault();
    const cleanedKey = fieldKey.trim().toLowerCase().replace(/\s+/g, "_");
    if (!cleanedKey || !label.trim()) return;

    onChange([
      ...fields,
      {
        field_key: cleanedKey,
        label: label.trim(),
        group,
        data_type: dataType,
        required: true,
        is_critical: isCritical,
        is_pii: isPii,
        requires_bbox_citation: true,
      },
    ]);
    setFieldKey("");
    setLabel("");
    setIsPii(false);
  };

  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-lg font-semibold text-slate-900">
          Agent 2 Required Extraction Fields
        </h3>
        <p className="text-sm text-slate-600">
          Define which fields Agent 2 extracts per group, which ones trigger
          Presidio PII masking, and which require bounding-box proof.
        </p>
      </div>

      {(Object.keys(GROUP_LABELS) as FieldGroup[]).map((g) => {
        const groupFields = fields.filter((f) => f.group === g);
        return (
          <section
            key={g}
            className="rounded-lg border border-slate-200 bg-white p-4"
          >
            <h4 className="mb-3 text-sm font-semibold text-slate-800">
              {GROUP_LABELS[g]}
            </h4>
            {groupFields.length === 0 ? (
              <p className="text-xs text-slate-500">No fields in this group.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="py-2 pr-3">Field Key</th>
                      <th className="py-2 pr-3">Label</th>
                      <th className="py-2 pr-3">Type</th>
                      <th className="py-2 pr-3">Required</th>
                      <th className="py-2 pr-3">Critical</th>
                      <th className="py-2 pr-3">PII</th>
                      <th className="py-2 pr-3">BBox</th>
                      {!readOnly && <th className="py-2">Action</th>}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {groupFields.map((f) => (
                      <tr key={f.field_key}>
                        <td className="py-2 pr-3 font-mono text-slate-900">
                          {f.field_key}
                        </td>
                        <td className="py-2 pr-3 text-slate-800">{f.label}</td>
                        <td className="py-2 pr-3 text-slate-600">{f.data_type}</td>
                        {(
                          [
                            "required",
                            "is_critical",
                            "is_pii",
                            "requires_bbox_citation",
                          ] as const
                        ).map((flag) => (
                          <td key={flag} className="py-2 pr-3">
                            <input
                              type="checkbox"
                              disabled={readOnly}
                              checked={f[flag]}
                              onChange={() => toggleFlag(f.field_key, flag)}
                            />
                          </td>
                        ))}
                        {!readOnly && (
                          <td className="py-2">
                            <button
                              type="button"
                              onClick={() => handleRemove(f.field_key)}
                              className="font-medium text-red-600 hover:underline"
                            >
                              Remove
                            </button>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        );
      })}

      {!readOnly && (
        <form
          onSubmit={handleAdd}
          className="space-y-3 rounded-lg border border-dashed border-slate-300 bg-slate-50 p-4"
        >
          <h4 className="text-sm font-semibold text-slate-800">
            Add Required Field
          </h4>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
            <input
              type="text"
              value={fieldKey}
              onChange={(e) => setFieldKey(e.target.value)}
              placeholder="field_key (e.g. witness_count)"
              className="rounded border border-slate-300 bg-white px-3 py-1.5 text-sm font-mono"
            />
            <input
              type="text"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              placeholder="Display label"
              className="rounded border border-slate-300 bg-white px-3 py-1.5 text-sm"
            />
            <select
              value={group}
              onChange={(e) => setGroup(e.target.value as FieldGroup)}
              className="rounded border border-slate-300 bg-white px-3 py-1.5 text-sm"
            >
              <option value="A">Group A: Parties</option>
              <option value="B">Group B: Authority</option>
              <option value="C">Group C: Effectiveness</option>
              <option value="D">Group D: Execution</option>
            </select>
            <select
              value={dataType}
              onChange={(e) =>
                setDataType(e.target.value as RequiredFieldDef["data_type"])
              }
              className="rounded border border-slate-300 bg-white px-3 py-1.5 text-sm"
            >
              <option value="string">string</option>
              <option value="date">date</option>
              <option value="boolean">boolean</option>
              <option value="list">list</option>
              <option value="enum">enum</option>
            </select>
          </div>
          <div className="flex items-center gap-4 text-xs text-slate-700">
            <label className="flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={isCritical}
                onChange={(e) => setIsCritical(e.target.checked)}
              />
              Critical Field
            </label>
            <label className="flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={isPii}
                onChange={(e) => setIsPii(e.target.checked)}
              />
              Contains PII (Mask pre-VLM)
            </label>
            <button
              type="submit"
              className="ml-auto rounded-md bg-slate-900 px-4 py-1.5 text-sm font-medium text-white hover:bg-slate-800"
            >
              Add Field
            </button>
          </div>
        </form>
      )}
    </div>
  );
}