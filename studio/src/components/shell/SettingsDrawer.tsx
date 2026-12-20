import { useEffect, useState } from "react";
import { ApiError, getByok, putByok, testByok } from "@/api/client";
import type { ByokSettings, ByokTestResult, Provider } from "@/api/types";
import { PROVIDER_PRESETS, presetFor } from "@/lib/providers";
import { formatLatency } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger } from "@/components/ui/select";

interface SettingsDrawerProps {
  open: boolean;
  onClose: () => void;
}

const fieldClass =
  "h-8 w-full rounded-[6px] border border-border bg-card px-2.5 text-[13px] text-foreground outline-none focus:border-[#4F46E5] focus:ring-2 focus:ring-[#4F46E5]/20";

export function SettingsDrawer({ open, onClose }: SettingsDrawerProps) {
  const [provider, setProvider] = useState<Provider>("nvidia_nim");
  const [baseUrl, setBaseUrl] = useState(presetFor("nvidia_nim").baseUrl);
  const [model, setModel] = useState(presetFor("nvidia_nim").model);
  const [apiKey, setApiKey] = useState("");
  const [keyHint, setKeyHint] = useState<string | null>(null);
  const [keySet, setKeySet] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<ByokTestResult | null>(null);

  useEffect(() => {
    if (!open) return;
    getByok()
      .then((s: ByokSettings) => {
        setProvider(s.provider);
        setBaseUrl(s.base_url);
        setModel(s.model);
        setKeySet(s.api_key_set);
        setKeyHint(s.api_key_hint);
      })
      .catch((err: unknown) => setMessage(err instanceof Error ? err.message : "Could not load settings"));
  }, [open]);

  if (!open) return null;

  const onProviderChange = (next: string) => {
    const p = presetFor(next as Provider);
    setProvider(p.id);
    setBaseUrl(p.baseUrl);
    setModel(p.model);
  };

  const save = async () => {
    setSaving(true);
    setMessage(null);
    try {
      const saved = await putByok({
        provider,
        base_url: baseUrl,
        model,
        ...(apiKey ? { api_key: apiKey } : {}),
      });
      setKeySet(saved.api_key_set);
      setKeyHint(saved.api_key_hint);
      setApiKey("");
      setMessage("Saved.");
    } catch (err) {
      setMessage(err instanceof ApiError ? err.message : "Save failed");
    } finally {
      setSaving(false);
    }
  };

  const test = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      setTestResult(await testByok());
    } catch (err) {
      setTestResult({
        ok: false,
        latency_ms: 0,
        model,
        error: err instanceof Error ? err.message : "Test failed",
      });
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <button type="button" aria-label="Close settings" className="absolute inset-0 bg-black/10" onClick={onClose} />
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="byok-title"
        className="relative flex h-full w-[380px] flex-col gap-4 border-l border-border bg-card p-5 shadow-[0_1px_2px_rgba(0,0,0,0.04)]"
      >
        <header className="flex items-start justify-between">
          <div>
            <h2 id="byok-title" className="text-[15px] font-medium text-foreground">
              Model access (BYOK)
            </h2>
            <p className="mt-0.5 text-[12px] text-muted-foreground">
              Keys stay on the local backend. Nothing is sent to the browser after save.
            </p>
          </div>
          <Button variant="ghost" size="sm" onClick={onClose}>
            Close
          </Button>
        </header>

        <div className="flex flex-col gap-1.5">
          <label className="text-[12px] text-muted-foreground" htmlFor="byok-provider">Provider</label>
          <Select value={provider} onValueChange={onProviderChange}>
            <SelectTrigger id="byok-provider" />
            <SelectContent>
              {PROVIDER_PRESETS.map((p, index) => (
                <SelectItem key={p.id} index={index} value={p.id}>
                  {p.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="flex flex-col gap-1.5">
          <label className="text-[12px] text-muted-foreground" htmlFor="byok-base">Base URL</label>
          <input id="byok-base" className={fieldClass} value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} spellCheck={false} />
        </div>

        <div className="flex flex-col gap-1.5">
          <label className="text-[12px] text-muted-foreground" htmlFor="byok-model">Model id</label>
          <input id="byok-model" className={fieldClass} value={model} onChange={(e) => setModel(e.target.value)} spellCheck={false} />
        </div>

        <div className="flex flex-col gap-1.5">
          <label className="text-[12px] text-muted-foreground" htmlFor="byok-key">API key</label>
          <input
            id="byok-key"
            type="password"
            autoComplete="off"
            className={`${fieldClass} font-mono-ui`}
            value={apiKey}
            placeholder={keySet ? `Stored${keyHint ? ` (${keyHint})` : ""}. Enter to replace.` : "Not set"}
            onChange={(e) => setApiKey(e.target.value)}
          />
        </div>

        <div className="flex items-center gap-2">
          <Button variant="primary" size="sm" onClick={save} disabled={saving}>
            {saving ? "Saving" : "Save"}
          </Button>
          <Button variant="secondary" size="sm" onClick={test} disabled={testing}>
            {testing ? "Testing" : "Test connection"}
          </Button>
        </div>

        {message ? <p className="text-[12px] text-muted-foreground">{message}</p> : null}
        {testResult ? (
          <div className="rounded-[6px] border border-border px-3 py-2 text-[12px]">
            {testResult.ok ? (
              <p className="text-[#059669]">
                <span className="font-mono-ui">{formatLatency(testResult.latency_ms)}</span> on{" "}
                <span className="font-mono-ui">{testResult.model}</span>
              </p>
            ) : (
              <p className="text-[#DC2626]">{testResult.error ?? "Connection failed"}</p>
            )}
          </div>
        ) : null}
      </section>
    </div>
  );
}
