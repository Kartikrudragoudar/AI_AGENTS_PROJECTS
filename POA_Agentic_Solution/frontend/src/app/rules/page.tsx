// Purpose: Main Jurisdiction Rule Studio page that loads versioned Rule Packs, switches between all three tabs (IntakeSignalsTab, RequiredFieldsTab, LegalRulesTab), saves drafts, runs the SandboxRunnerModal dry-run, and triggers Maker-Checker publishing. Includes a local IN-KA fallback pack so you can preview the UI before the FastAPI server is up.


"use client";

import React, { useEffect, useState } from "react";
import IntakeSignalsTab from "@/components/rule-studio/IntakeSignalsTab";
import RequiredFieldsTab from "@/components/rule-studio/RequiredFieldsTab";
import LegalRulesTab from "@/components/rule-studio/LegalRulesTab";
import SandboxRunnerModal from "@/components/rule-studio/SandboxRunnerModal";
import { apiClient } from "@/lib/apiClient";
import { JurisdictionRulePack } from "@/types/contracts";

type StudioTab = "intake" | "fields" | "rules";

const FALLBACK_PACK: JurisdictionRulePack = {
  pack_id: "IN-KA",
  version: "1.0.0",
  country: "IN",
  jurisdiction: "Karnataka",
  status: "draft",
  effective_from: "2026-01-01",
  intake_signals: [
    {
      signal_id: "N1",
      gate: "gate2_necessary",
      name: "Explicit Power Delegation",
      description: "Must appoint an attorney/agent to act on the principal's behalf.",
      keywords: ["power of attorney", "appoint", "attorney-in-fact"],
      required: true,
    },
  ],
  required_fields: [
    {
      field_key: "principal_full_name",
      label: "Principal Full Name",
      group: "A",
      data_type: "string",
      required: true,
      is_critical: true,
      is_pii: true,
      requires_bbox_citation: true,
    },
  ],
  validation_rules: [
    {
      rule_id: "IN-KA-D-001",
      domain: "D",
      rule_type: "deterministic",
      severity: "critical",
      title: "Karnataka e-Stamp Mandatory",
      description: "PoA executed in Karnataka must carry a valid e-Stamp certificate.",
      statutory_citation: "Karnataka Stamp Act 1957, Art. 41",
      applies_to: ["financial", "combined"],
      required_fact_keys: ["estamp_certificate_present"],
      expression: "estamp_certificate_present == True",
    },
  ],
};

export default function RuleStudioPage() {
  const [packs, setPacks] = useState<JurisdictionRulePack[]>([FALLBACK_PACK]);
  const [selectedPackId, setSelectedPackId] = useState<string>(FALLBACK_PACK.pack_id);
  const [activeTab, setActiveTab] = useState<StudioTab>("intake");
  const [sandboxOpen, setSandboxOpen] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    apiClient
      .listRulePacks()
      .then((data) => {
        if (data.length > 0) {
          setPacks(data);
          setSelectedPackId(data[0].pack_id);
        }
      })
      .catch(() => {
        // Keep local fallback pack when backend is offline
      });
  }, []);

  const activePack =
    packs.find((p) => p.pack_id === selectedPackId) ?? packs[0];

  const updateActivePack = (patch: Partial<JurisdictionRulePack>) => {
    setPacks((prev) =>
      prev.map((p) =>
        p.pack_id === activePack.pack_id ? { ...p, ...patch, status: "draft" } : p
      )
    );
  };

  const handleSaveDraft = async () => {
    setSaving(true);
    setStatusMsg(null);
    try {
      const saved = await apiClient.saveDraftRulePack(activePack);
      updateActivePack(saved);
      setStatusMsg(`Saved draft ${saved.pack_id} v${saved.version}.`);
    } catch (err) {
      setStatusMsg(
        err instanceof Error ? err.message : "Failed to save draft."
      );
    } finally {
      setSaving(false);
    }
  };

  const handlePublish = async () => {
    setSaving(true);
    setStatusMsg(null);
    try {
      const published = await apiClient.publishRulePack(activePack.pack_id);
      setPacks((prev) =>
        prev.map((p) => (p.pack_id === published.pack_id ? published : p))
      );
      setStatusMsg(`Published ${published.pack_id} v${published.version}.`);
    } catch (err) {
      setStatusMsg(
        err instanceof Error ? err.message : "Publish requires Legal Admin approval."
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <main className="mx-auto max-w-6xl space-y-6 p-6">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Jurisdiction Rule Studio
          </h1>
          <p className="text-sm text-slate-600">
            Manage Agent 1 intake gates, Agent 2 extraction fields, and Agent 3
            statutory rules with Maker-Checker publishing.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={activePack.pack_id}
            onChange={(e) => setSelectedPackId(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium"
          >
            {packs.map((p) => (
              <option key={p.pack_id} value={p.pack_id}>
                {p.pack_id} — {p.jurisdiction} (v{p.version})
              </option>
            ))}
          </select>

          <span
            className={`rounded-full px-2.5 py-1 text-xs font-semibold uppercase ${
              activePack.status === "approved"
                ? "bg-emerald-100 text-emerald-800"
                : "bg-amber-100 text-amber-800"
            }`}
          >
            {activePack.status}
          </span>

          <button
            type="button"
            onClick={() => setSandboxOpen(true)}
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-800 hover:bg-slate-50"
          >
            Sandbox Dry-Run
          </button>

          <button
            type="button"
            disabled={saving}
            onClick={handleSaveDraft}
            className="rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            Save Draft
          </button>

          <button
            type="button"
            disabled={saving || activePack.status === "approved"}
            onClick={handlePublish}
            className="rounded-md bg-emerald-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
          >
            Approve &amp; Publish
          </button>
        </div>
      </header>

      {statusMsg && (
        <div className="rounded-md border border-slate-200 bg-slate-50 px-4 py-2 text-xs text-slate-700">
          {statusMsg}
        </div>
      )}

      <nav className="flex gap-2 border-b border-slate-200">
        {(
          [
            ["intake", `1. Intake Signals (${activePack.intake_signals.length})`],
            ["fields", `2. Required Fields (${activePack.required_fields.length})`],
            ["rules", `3. Legal Rules (${activePack.validation_rules.length})`],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setActiveTab(key)}
            className={`border-b-2 px-4 py-2 text-sm font-medium transition ${
              activeTab === key
                ? "border-slate-900 text-slate-900"
                : "border-transparent text-slate-500 hover:text-slate-800"
            }`}
          >
            {label}
          </button>
        ))}
      </nav>

      <section>
        {activeTab === "intake" && (
          <IntakeSignalsTab
            signals={activePack.intake_signals}
            onChange={(intake_signals) => updateActivePack({ intake_signals })}
          />
        )}
        {activeTab === "fields" && (
          <RequiredFieldsTab
            fields={activePack.required_fields}
            onChange={(required_fields) => updateActivePack({ required_fields })}
          />
        )}
        {activeTab === "rules" && (
          <LegalRulesTab
            rules={activePack.validation_rules}
            onChange={(validation_rules) => updateActivePack({ validation_rules })}
          />
        )}
      </section>

      <SandboxRunnerModal
        isOpen={sandboxOpen}
        rulePack={activePack}
        onClose={() => setSandboxOpen(false)}
      />
    </main>
  );
}