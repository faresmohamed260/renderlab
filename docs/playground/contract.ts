// P1 design-only DTOs; not a deployed HTTP interface.
// Keep the existing workflow-registry types and native history writer authoritative.
export type Variant = "full" | "lite";
export type MediaKind = "image" | "video" | "audio";
export type Scalar = string | number | boolean | null;
export type FieldValue = Scalar | readonly Scalar[] | Record<string, unknown>;
export type Rule =
  | { field: string; op: "eq"; value: Scalar }
  | { field: string; op: "count"; min?: number; max?: number }
  | { field: string; op: "present" }
  | { op: "all" | "any"; rules: readonly Rule[] }
  | { op: "not"; rule: Rule };
export interface Field {
  id: string;
  label: string;
  type: "text" | "textarea" | "number" | "slider" | "seed" | "select" | "toggle" | "json" | MediaKind;
  default?: FieldValue;
  help?: string;
  required?: boolean;
  visibleWhen?: Rule;
  requiredWhen?: Rule;
  advanced?: boolean;
  min?: number;
  max?: number;
  step?: number;
  maxLength?: number;
  presentation?: "tiles";
  scaleLabels?: readonly string[];
  options?: readonly { label: string; value: Scalar; description?: string }[];
  media?: { minCount?: number; maxCount: number; ordered: boolean; mime: readonly string[]; maxBytes?: number; maxPixels?: number; paintOver?: string };
}
export interface CatalogMode {
  batch?: {maxCount:number;seedField?:string;sharedPreparation?:{seedValue:string}};
  id: string;
  label: string;
  workflowIds: readonly string[];
  fields: readonly Field[];
  outputKinds: readonly MediaKind[];
  variants: readonly { id: Variant; label: string; pack: string; staged: "ready" | "missing" | "unknown"; qualification: "verified" | "partial" | "unknown"; note?: string }[];
  defaultVariant: Variant;
  status: "ready" | "draft";
}
export interface CatalogModel {
  id: string;
  name: string;
  modes: readonly CatalogMode[];
}
export interface CatalogResponse {
  contractVersion: 1;
  registryRevision: string;
  models: readonly CatalogModel[];
  preparationMaxBodyBytes: number;
}
export interface MediaReference {
  field: string;
  index?: number;
  originalId: string;
  source: { part: string } | { runId: string; file: string };
}
// Multipart JSON envelope; original bytes are separate parts or owned archived references.
export interface SubmitRequest {
  actionId: string;
  modelId: string;
  modeId: string;
  batchCount?: number; // omitted or 1 preserves single-run behavior
  variant?: Variant;
  values: Record<string, FieldValue>;
  media: readonly MediaReference[];
}
export type Phase = "received" | "dispatching" | "preparing_or_waiting" | "starting" | "queued" | "running" | "archiving" | "cancel_requested" | "succeeded" | "failed" | "canceled" | "recoverable" | "uncertain" | "partial" | "deleting" | "deleted" | "planned" | "skipped";
export interface Progress {
  fraction: number | null;
  step: number | null;
  steps: number | null;
  node: string | null;
  queuePosition: number | null;
}
export interface SafeError {
  code: string;
  message: string;
  recovery: "none" | "recover_same_action" | "operator_review";
}
export interface BatchChildView {
  index: number;
  seed: number | null;
  runId: string | null;
  jobId: string | null;
  phase: Phase;
  outputs: readonly {file:string;name:string;type:MediaKind;sizeBytes:number;sha256:string;archiveFile:string;runId:string}[];
}
export interface ActionView {
  actionId: string;
  runId: string | null;
  jobId: string | null;
  phase: Phase;
  createdAt: string;
  updatedAt: string;
  progress: Progress | null;
  cancelAvailable: boolean;
  batchCount?: number;
  completedCount?: number;
  activeChildIndex?: number;
  deleteAvailable?: boolean;
  children?: readonly BatchChildView[];
  error: SafeError | null;
}
export interface MediaFile {
  file: string;
  name: string;
  type: MediaKind;
  contentType?: string;
  sizeBytes?: number;
  sha256?: string;
  url: string; // local owner-checked archive route only
}
export interface RunView {
  id: string;
  appId: string;
  modelId: string;
  variant: Variant | "legacy_int8" | "unknown";
  phase: Phase;
  jobId: string | null;
  createdAt: string;
  startedAt: string | null;
  finishedAt: string | null;
  executionSeconds: number | null;
  managedSeconds: number | null;
  endToEndSeconds: number | null;
  gpu: string | null;
  inputs: readonly MediaFile[];
  outputs: readonly MediaFile[];
  error: SafeError | null;
}
export type LiveEvent =
  | { type: "snapshot"; action: ActionView }
  | { type: "progress"; progress: Progress }
  | { type: "preview"; url: string; sequence: number }
  | { type: "connection"; state: "connected" | "reconnecting" | "unavailable" };
export interface CancelResponse {
  requested: boolean;
  confirmed: boolean;
  reason?: string;
}
export interface Diagnostics {
  registryRevision: string;
  preparation: "reachable" | "unreachable" | "unknown";
  history: "reachable" | "unreachable" | "unknown";
  gpu: "active" | "idle" | "unknown";
  checkedAt: string;
}
