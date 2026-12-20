import type { Provider } from "@/api/types";

export interface ProviderPreset {
  id: Provider;
  label: string;
  baseUrl: string;
  model: string;
}

export const PROVIDER_PRESETS: ProviderPreset[] = [
  { id: "nvidia_nim", label: "NVIDIA NIM", baseUrl: "https://integrate.api.nvidia.com/v1", model: "qwen/qwen4-35b-a3b" },
  { id: "groq", label: "Groq", baseUrl: "https://api.groq.com/openai/v1", model: "llama-3.3-70b-versatile" },
  { id: "openai", label: "OpenAI", baseUrl: "https://api.openai.com/v1", model: "gpt-4o-mini" },
  { id: "gemini", label: "Gemini", baseUrl: "https://generativelanguage.googleapis.com/v1beta/openai/", model: "gemini-2.0-flash" },
  { id: "custom", label: "Custom", baseUrl: "", model: "" },
  { id: "mock", label: "Mock (offline)", baseUrl: "", model: "mock" },
];

export function presetFor(provider: Provider): ProviderPreset {
  return PROVIDER_PRESETS.find((p) => p.id === provider) ?? PROVIDER_PRESETS[0];
}

export const DRIFT_LABELS: Record<string, string> = {
  none: "none",
  label_change: "label_change",
  tab_move: "tab_move",
  confirm_dialog: "confirm_dialog",
};
