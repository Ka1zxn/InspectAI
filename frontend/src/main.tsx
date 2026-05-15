import { useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ScanLine,
  Maximize,
  Minus,
  Plus,
  Cloud,
  ScanSearch,
  ArrowDownToLine,
  ArrowUpFromLine,
  Check,
  ChevronRight,
  CircleAlert,
  Clock3,
  FileImage,
  FilePlus2,
  FolderOpen,
  Gauge,
  Image as ImageIcon,
  Info,
  Layers3,
  LoaderCircle,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import "./style.css";

type Item = {
  id: string;
  request_id: string;
  image_id: string;
  name: string;
  category: string;
  created: string;
  score: number | null;
  threshold: number | null;
  decision: "normal" | "anomalous" | null;
  status: string;
  version?: string;
  duration_ms?: number | null;
  assets?: Record<string, string>;
};

type Dashboard = {
  total: number;
  normal: number;
  anomalous: number;
  pending: number;
  defect_rate: number | null;
  recent: Item[];
};

type Metric = {
  available?: boolean;
  model?: {
    version: string;
    method: string;
    category: string;
    config: { smoke: boolean };
  };
  metrics?: Record<string, number>;
  confusion?: number[][];
  roc?: number[][];
  pr?: number[][];
};

type Model = Record<string, unknown> & {
  category?: string;
  version?: string;
  method?: string;
};

type Page = "Inspect" | "History" | "Evaluation" | "Models";

const API_ROOT =
  import.meta.env.VITE_API_ROOT ??
  (window.location.port === "5174" ? "" : "http://127.0.0.1:8002");
const API = `${API_ROOT}/api/v1`;
const MAX_FILES = 20;
const MAX_IMAGE_BYTES = 12 * 1024 * 1024;
const CATEGORIES = [
  "bottle",
  "cable",
  "capsule",
  "carpet",
  "grid",
  "hazelnut",
  "leather",
  "metal_nut",
  "pill",
  "screw",
  "tile",
  "toothbrush",
  "transistor",
  "wood",
  "zipper",
];

async function get<T>(path: string): Promise<T> {
  const response = await fetch(API + path, {
    signal: AbortSignal.timeout(12000),
  });
  if (!response.ok) throw new Error(await readError(response));
  return response.json() as Promise<T>;
}

async function post<T>(path: string, body: BodyInit): Promise<T> {
  const response = await fetch(API + path, { method: "POST", body });
  if (!response.ok) throw new Error(await readError(response));
  return response.json() as Promise<T>;
}

function sendImages(body: FormData, progress: (percent: number) => void) {
  return new Promise<{ request_id: string; count: number }>(
    (resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", API + "/inspections");
      xhr.responseType = "json";
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable)
          progress(Math.round((100 * e.loaded) / e.total));
      };
      xhr.onerror = () =>
        reject(
          new Error("Upload interrupted. Check your local API and retry."),
        );
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300 && xhr.response?.request_id)
          resolve(xhr.response);
        else {
          const detail = xhr.response?.detail;
          reject(
            new Error(
              detail?.message ??
                (typeof detail === "string"
                  ? detail
                  : "Request failed. Check the selected images and retry."),
            ),
          );
        }
      };
      xhr.send(body);
    },
  );
}

async function readError(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (Array.isArray(body.detail))
      return body.detail.map((issue: { msg: string }) => issue.msg).join(" · ");
    return body.detail?.message ?? body.detail ?? response.statusText;
  } catch {
    return response.statusText || `Request failed (${response.status})`;
  }
}

function formatScore(value: number | null | undefined) {
  return value == null ? "—" : value.toFixed(4);
}

function formatDate(value: string) {
  return new Date(value).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function fileSize(bytes: number) {
  return bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function assetUrl(path: string) {
  return path.startsWith("http") ? path : API_ROOT + path;
}

function App() {
  const selection = useRef(0);
  const [mode, setMode] = useState("colab");
  const [page, setPage] = useState<Page>("Inspect");
  const [dashboard, setDashboard] = useState<Dashboard>();
  const [items, setItems] = useState<Item[]>([]);
  const [metric, setMetric] = useState<Metric>();
  const [models, setModels] = useState<Model[]>([]);
  const [category, setCategory] = useState("bottle");
  const [files, setFiles] = useState<File[]>([]);
  const [selectedFile, setSelectedFile] = useState(0);
  const [selectedItem, setSelectedItem] = useState<Item>();
  const [notice, setNotice] = useState("");
  const [noticeKind, setNoticeKind] = useState<"info" | "error" | "success">(
    "info",
  );
  const [upload, setUpload] = useState<number>();
  const [busy, setBusy] = useState(false);
  const [apiState, setApiState] = useState<"checking" | "online" | "offline">(
    "checking",
  );
  const [dragging, setDragging] = useState(false);
  const [filter, setFilter] = useState("all");

  const previews = useMemo(
    () => files.map((file) => URL.createObjectURL(file)),
    [files],
  );
  useEffect(
    () => () => previews.forEach((url) => URL.revokeObjectURL(url)),
    [previews],
  );

  async function refresh() {
    try {
      const [nextDashboard, nextItems, nextMetric, nextModels] =
        await Promise.all([
          get<Dashboard>("/dashboard"),
          get<Item[]>("/inspections?limit=500"),
          get<Metric>("/metrics"),
          get<Model[]>("/models"),
        ]);
      while (nextItems.length < nextDashboard.total) {
        const more = await get<Item[]>(
          "/inspections?limit=500&offset=" + nextItems.length,
        );
        if (!more.length) break;
        nextItems.push(...more);
      }
      setDashboard(nextDashboard);
      setItems(nextItems);
      setMetric(nextMetric);
      setModels(nextModels);
      setApiState("online");
      return nextItems;
    } catch (error) {
      setApiState("offline");
      setNotice(error instanceof Error ? error.message : String(error));
      setNoticeKind("error");
      throw error;
    }
  }

  useEffect(() => {
    void refresh().catch(() => {});
  }, []);

  function showNotice(
    message: string,
    kind: "info" | "error" | "success" = "info",
  ) {
    setNotice(message);
    setNoticeKind(kind);
  }

  function nav(nextPage: Page) {
    selection.current++;
    setPage(nextPage);
    setNotice("");
    if (nextPage !== "Inspect") setSelectedItem(undefined);
  }

  function addFiles(incoming: FileList | File[]) {
    if (busy) return;
    const candidates = Array.from(incoming);
    const supported = candidates.filter((file) =>
      ["image/png", "image/jpeg"].includes(file.type),
    );
    const oversized = supported.filter((file) => file.size > MAX_IMAGE_BYTES);
    const valid = supported.filter((file) => file.size <= MAX_IMAGE_BYTES);
    const remaining = Math.max(0, MAX_FILES - files.length);
    const accepted = valid.slice(0, remaining);
    if (supported.length !== candidates.length) {
      showNotice("Only PNG and JPEG images are accepted.", "error");
    } else if (oversized.length) {
      showNotice("Each image must be 12 MB or smaller.", "error");
    } else if (valid.length > remaining) {
      showNotice(
        `You can add up to ${MAX_FILES} images to one request.`,
        "error",
      );
    } else if (accepted.length) {
      showNotice(
        `${accepted.length} image${accepted.length === 1 ? "" : "s"} added to the queue.`,
        "success",
      );
    }
    if (accepted.length) {
      selection.current++;
      setFiles((current) => [...current, ...accepted]);
      setSelectedFile(files.length);
      setSelectedItem(undefined);
    }
  }

  function removeFile(index: number) {
    setFiles((current) => current.filter((_, i) => i !== index));
    setSelectedFile((current) =>
      current > index
        ? current - 1
        : Math.max(0, Math.min(current, files.length - 2)),
    );
  }

  async function createRequest() {
    if (!files.length || busy) return;
    setBusy(true);
    showNotice("Preparing and validating the request images…");
    try {
      const payload = new FormData();
      payload.set("category", category);
      files.forEach((file) => payload.append("files", file));
      setUpload(0);
      const created = await sendImages(payload, setUpload);
      setFiles([]);
      setSelectedFile(0);
      await showRequest(created.request_id);
      showNotice(
        `Request created for ${created.count} image${created.count === 1 ? "" : "s"}. Select a workflow to run the inspection.`,
        "success",
      );
    } catch (error) {
      showNotice(
        error instanceof Error ? error.message : String(error),
        "error",
      );
    } finally {
      setUpload(undefined);
      setBusy(false);
    }
  }

  async function showRequest(requestId: string) {
    const nextItems = await refresh();
    const match =
      nextItems.find((row) => row.request_id === requestId) ??
      (
        await get<Item[]>(
          "/inspections?request_id=" + encodeURIComponent(requestId),
        )
      )[0];
    if (!match) throw new Error("Request saved. Refresh History to reopen it.");
    await openItem(match, false);
  }

  async function openItem(item: Item, announce = true) {
    const current = ++selection.current;
    setSelectedItem(item);
    setPage("Inspect");
    try {
      const detail = await get<Item>(`/inspections/${item.id}`);
      if (current !== selection.current) return;
      setSelectedItem(detail);
      if (announce) setNotice("");
    } catch (error) {
      if (current !== selection.current) return;
      if (!announce) throw error;
      showNotice(
        error instanceof Error ? error.message : String(error),
        "error",
      );
    }
  }

  async function downloadRequest(requestId: string) {
    try {
      const response = await fetch(
        API +
          "/inspections/export?attachment=false&request_id=" +
          encodeURIComponent(requestId),
      );
      if (!response.ok) throw new Error(await readError(response));
      const blob = await response.blob();
      if (!blob.size || !blob.type.includes("application/zip"))
        throw new Error(
          "The request ZIP was empty or invalid. Check the API and retry.",
        );
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "inspectai-request-" + requestId + ".zip";
      document.body.append(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 30000);
    } catch (error) {
      showNotice(
        error instanceof Error ? error.message : String(error),
        "error",
      );
    }
  }

  async function importFile(
    path: "/results/import" | "/evaluations/import",
    file?: File,
  ) {
    if (!file || busy) return;
    setBusy(true);
    try {
      const body = new FormData();
      body.set("file", file);
      const result = await post<{
        request_id: string;
        imported?: number;
        available?: boolean;
        duplicate?: boolean;
      }>(path, body);
      if (path === "/results/import") {
        await showRequest(result.request_id);
        showNotice(
          result.duplicate
            ? "This result package was already imported."
            : `Imported ${result.imported ?? 0} verified result${result.imported === 1 ? "" : "s"}.`,
          "success",
        );
      } else {
        const nextMetric = await get<Metric>("/metrics");
        const nextModels = await get<Model[]>("/models");
        setMetric(nextMetric);
        setModels(nextModels);
        setPage("Evaluation");
        showNotice("Evaluation package imported and verified.", "success");
      }
    } catch (error) {
      showNotice(
        error instanceof Error ? error.message : String(error),
        "error",
      );
    } finally {
      setBusy(false);
    }
  }

  const menu: { label: Page; icon: typeof Activity; hint: string }[] = [
    { label: "Inspect", icon: ImageIcon, hint: "Upload and review" },
    { label: "History", icon: Clock3, hint: "Previous requests" },
    { label: "Evaluation", icon: Gauge, hint: "Measured metrics" },
    { label: "Models", icon: Layers3, hint: "Imported metadata" },
  ];

  const pendingRequests = Array.from(
    new Map(
      items
        .filter((item) => item.status === "pending")
        .map((item) => [item.request_id, item]),
    ).values(),
  );

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a
          className="brand"
          href="#inspect"
          onClick={(event) => {
            event.preventDefault();
            nav("Inspect");
          }}
        >
          <span className="brand-mark">
            <ScanLine size={22} />
          </span>
          <span>
            Inspect<span className="brand-light">AI</span>
          </span>
        </a>

        <nav aria-label="Main navigation">
          {menu.map(({ label, icon: Icon, hint }) => (
            <button
              key={label}
              title={hint}
              aria-current={page === label ? "page" : undefined}
              aria-label={label}
              disabled={busy}
              className={`nav-item ${page === label ? "active" : ""}`}
              onClick={() => nav(label)}
            >
              <Icon size={18} />
              {label}
            </button>
          ))}
          <a className="demo-link" href="./trained-model/InspectAI.html">
            <ScanSearch size={18} />
            Demo
          </a>
        </nav>
        <div className="sidebar-bottom">
          <div className={`api-indicator ${apiState}`}>
            <span />
            {apiState === "online"
              ? "Local API connected"
              : apiState === "offline"
                ? "API unavailable"
                : "Connecting to API"}
          </div>
          <span className={"connection " + apiState}>
            <i />{" "}
            {apiState === "online"
              ? "Connected"
              : apiState === "checking"
                ? "Connecting"
                : "Offline"}
          </span>
          <button
            className="icon-button"
            aria-label="Refresh data"
            onClick={async () => {
              setNotice("");
              try {
                await refresh();
                if (selectedItem) await openItem(selectedItem);
              } catch {
                /* refresh displays the error */
              }
            }}
          >
            <RefreshCw size={16} />
          </button>
        </div>
      </aside>
      <main className="main-area">
        <div className="page-content">
          {notice && (
            <div className={`notice ${noticeKind}`} role="status">
              <span>{notice}</span>
              <button aria-label="Dismiss notice" onClick={() => setNotice("")}>
                <X size={16} />
              </button>
            </div>
          )}

          {page === "Inspect" && (
            <InspectPage
              mode={mode}
              setMode={setMode}
              upload={upload}
              category={category}
              dashboard={dashboard}
              setCategory={setCategory}
              files={files}
              previews={previews}
              selectedFile={selectedFile}
              setSelectedFile={(index) => {
                selection.current++;
                setSelectedItem(undefined);
                setSelectedFile(index);
              }}
              addFiles={addFiles}
              removeFile={removeFile}
              clearFiles={() => {
                setFiles([]);
                setSelectedFile(0);
              }}
              selectedItem={selectedItem}
              batch={items.filter(
                (row) => row.request_id === selectedItem?.request_id,
              )}
              pendingRequests={pendingRequests}
              busy={busy}
              dragging={dragging}
              setDragging={setDragging}
              createRequest={createRequest}
              downloadRequest={downloadRequest}
              importFile={importFile}
              onOpenItem={openItem}
            />
          )}

          {page === "History" && (
            <HistoryPage
              items={items}
              filter={filter}
              setFilter={setFilter}
              onOpenItem={openItem}
            />
          )}

          {page === "Evaluation" && (
            <EvaluationPage
              metric={metric}
              importFile={importFile}
              busy={busy}
            />
          )}

          {page === "Models" && <ModelsPage models={models} />}

          <footer className="page-footer">
            InspectAI · Scores measure distance from normal examples. Lower
            scores indicate a closer match.
          </footer>
        </div>
      </main>
    </div>
  );
}

type InspectPageProps = {
  upload?: number;
  mode: string;
  setMode: (mode: string) => void;
  dashboard?: Dashboard;
  category: string;
  setCategory: (category: string) => void;
  files: File[];
  previews: string[];
  selectedFile: number;
  setSelectedFile: (index: number) => void;
  addFiles: (files: FileList | File[]) => void;
  removeFile: (index: number) => void;
  clearFiles: () => void;
  batch: Item[];
  selectedItem?: Item;
  pendingRequests: Item[];
  busy: boolean;
  dragging: boolean;
  setDragging: (dragging: boolean) => void;
  createRequest: () => void;
  downloadRequest: (requestId: string) => void;
  importFile: (
    path: "/results/import" | "/evaluations/import",
    file?: File,
  ) => void;
  onOpenItem: (item: Item) => void;
};

function InspectPage(props: InspectPageProps) {
  const {
    dashboard,
    category,
    setCategory,
    files,
    previews,
    selectedFile,
    setSelectedFile,
    addFiles,
    removeFile,
    clearFiles,
    selectedItem,
    pendingRequests,
    busy,
    dragging,
    setDragging,
    createRequest,
    downloadRequest,
    importFile,
    onOpenItem,
  } = props;
  const apiNotice = useRef<HTMLDialogElement>(null);
  const subject = (selectedItem?.category ?? category).replace("_", " ");
  const fileInputId = "inspection-files";
  const resultInputId = "result-package";
  const activeFile = files[selectedFile];
  const activePreview = previews[selectedFile];
  const isComplete = selectedItem?.status === "complete";
  const resultNames = Object.keys(selectedItem?.assets ?? {}).filter(
    (name) => name !== "original",
  );
  const tabs = [
    { id: "original", label: "Original" },
    ...["heatmap", "overlay", "region"]
      .filter((name) => resultNames.includes(name))
      .map((name) => ({
        id: name,
        label:
          name === "heatmap"
            ? "Heatmap"
            : name === "overlay"
              ? "Overlay"
              : "Region",
      })),
  ];
  const activeTab =
    tabs.some((tab) => tab.id === "overlay") && isComplete
      ? "overlay"
      : "original";
  const [viewerTab, setViewerTab] = useState(activeTab);

  useEffect(
    () => setViewerTab(activeTab),
    [selectedItem?.id, activeFile?.name, activeTab],
  );

  let displayedImage: string | undefined;
  if (viewerTab === "original") {
    displayedImage = selectedItem
      ? selectedItem.assets?.original
        ? assetUrl(selectedItem.assets.original)
        : undefined
      : activePreview;
  } else {
    const path = selectedItem?.assets?.[viewerTab];
    if (path) displayedImage = assetUrl(path);
  }

  const [zoom, setZoom] = useState(1);
  useEffect(() => {
    setZoom(1);
  }, [selectedItem?.id, activePreview]);
  const [failedUrl, setFailedUrl] = useState<string>();
  return (
    <>
      <div className="page-heading">
        <div>
          <h1>{subject[0].toUpperCase() + subject.slice(1)} inspection</h1>
          <p>Check product images against normal examples with PatchCore.</p>
        </div>
        <div className="stats-strip">
          <Stat
            label="Inspections"
            value={dashboard?.total ?? 0}
            icon={FileImage}
            tone="teal"
          />
          <Stat
            label="Normal"
            value={dashboard?.normal ?? 0}
            icon={ShieldCheck}
            tone="green"
          />
          <Stat
            label="Anomalies"
            value={dashboard?.anomalous ?? 0}
            icon={CircleAlert}
            tone="coral"
          />
          <Stat
            label="Pending"
            value={dashboard?.pending ?? 0}
            icon={Clock3}
            tone="amber"
          />
        </div>
      </div>
      <div className="inspection-layout">
        <div className="inputs">
          <section className="panel upload-panel">
            <div className="panel-heading">
              <div>
                <h2>Upload images</h2>
              </div>
              <label className="category-control">
                Category
                <select
                  value={category}
                  onChange={(event) => setCategory(event.target.value)}
                >
                  {CATEGORIES.map((value) => (
                    <option key={value} value={value}>
                      {value.replace("_", " ")}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <div
              className={`dropzone ${dragging ? "dragging" : ""} ${files.length ? "compact" : ""}`}
              onDragOver={(event) => {
                event.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(event) => {
                event.preventDefault();
                setDragging(false);
                addFiles(event.dataTransfer.files);
              }}
            >
              <div className="drop-icon">
                <Upload size={21} />
              </div>
              <div>
                <strong>Drop {category.replace("_", " ")} images here</strong>
                <span>PNG or JPEG · 12 MB each · Up to 20 images</span>
              </div>
              <label className="button-secondary" htmlFor={fileInputId}>
                <FolderOpen size={16} /> Browse files
              </label>
              <input
                id={fileInputId}
                className="visually-hidden"
                type="file"
                accept="image/png,image/jpeg"
                multiple
                disabled={busy}
                onChange={(event) => {
                  if (event.target.files) addFiles(event.target.files);
                  event.currentTarget.value = "";
                }}
              />
            </div>

            {files.length > 0 && (
              <div className="queue-section">
                <div className="queue-heading">
                  <div>
                    <strong>
                      Uploads <b className="count-chip">{files.length}</b>
                    </strong>
                    <span>
                      {fileSize(
                        files.reduce((total, file) => total + file.size, 0),
                      )}{" "}
                      total{" "}
                      {props.upload !== undefined && " · " + props.upload + "%"}
                    </span>
                  </div>
                  <button
                    className="text-button"
                    disabled={busy}
                    onClick={clearFiles}
                  >
                    Clear queue
                  </button>
                </div>
                {props.upload !== undefined && (
                  <progress
                    aria-label="Request upload"
                    max={100}
                    value={props.upload}
                  />
                )}
                <div className="queue-list">
                  {files.map((file, index) => (
                    <div
                      className={`queue-row ${!selectedItem && selectedFile === index ? "selected" : ""}`}
                      key={`${file.name}-${index}`}
                    >
                      <button
                        className="queue-file"
                        onClick={() => setSelectedFile(index)}
                      >
                        <img src={previews[index]} alt="" />
                        <span className="queue-name">
                          <strong>{file.name}</strong>
                          <small>{fileSize(file.size)}</small>
                        </span>
                      </button>
                      <span className="queue-ready">
                        {props.upload === undefined ? (
                          <>
                            <Check size={14} /> Ready
                          </>
                        ) : (
                          "Sending"
                        )}
                      </span>
                      <button
                        className="queue-remove"
                        aria-label={`Remove ${file.name}`}
                        disabled={busy}
                        onClick={() => removeFile(index)}
                      >
                        <Trash2 size={15} />
                      </button>
                    </div>
                  ))}
                </div>
                <div className="queue-actions">
                  <span className="privacy-note">
                    <ShieldCheck size={14} /> Images stay local until you share
                    the ZIP.
                  </span>
                  <button
                    className="button-primary"
                    disabled={busy || !files.length}
                    onClick={createRequest}
                  >
                    {busy ? (
                      <LoaderCircle size={16} className="spin" />
                    ) : (
                      <FilePlus2 size={16} />
                    )}
                    {busy
                      ? "Creating request…"
                      : `Create request${files.length > 1 ? ` · ${files.length} images` : ""}`}
                  </button>
                </div>
              </div>
            )}

            {files.length === 0 && selectedItem && (
              <div className="existing-request">
                <div className="existing-icon">
                  <FileImage size={19} />
                </div>
                <div>
                  <strong>{selectedItem.name}</strong>
                  <span>
                    {selectedItem.category} ·{" "}
                    {selectedItem.status === "complete"
                      ? "Result imported"
                      : "Waiting for Colab result"}
                  </span>
                </div>
                {selectedItem.request_id && (
                  <button
                    className="button-secondary"
                    onClick={() => downloadRequest(selectedItem.request_id)}
                  >
                    <ArrowDownToLine size={15} /> Export request ZIP
                  </button>
                )}
              </div>
            )}
          </section>

          <section className="panel handoff-card">
            <h2>Inspection workflow</h2>
            <div className="modes">
              {[
                ["local", "Local CPU"],
                ["api", "API"],
                ["colab", "Colab ZIP"],
              ].map(([key, name]) => (
                <button
                  key={key}
                  disabled={busy}
                  aria-pressed={props.mode === key}
                  aria-haspopup={key === "api" ? "dialog" : undefined}
                  onClick={() =>
                    key === "api"
                      ? apiNotice.current?.showModal()
                      : props.setMode(key)
                  }
                >
                  {name}
                </button>
              ))}
            </div>
            <dialog
              ref={apiNotice}
              className="api-dialog"
              aria-labelledby="api-title"
              id="unavailable"
            >
              <div className="api-inner">
                <span className="api-symbol" aria-hidden="true">
                  <Cloud size={22} />
                </span>
                <b id="api-title">API unavailable</b>
                <p>
                  This model isn’t hosted online. Use the offline version
                  instead.
                </p>
                <form method="dialog">
                  <button onClick={() => props.setMode("local")}>
                    Use offline version
                  </button>
                </form>
              </div>
            </dialog>
            {props.mode === "local" ? (
              <div>
                <p>
                  Inspect Bottle images offline in your browser using the saved model. Choose aligned images inside the demo.
                </p>
                <a
                  className="button-primary"
                  href="./trained-model/InspectAI.html"
                >
                  Open offline demo
                </a>
              </div>
            ) : (
              <>
                <div className="nodes" aria-label="Request progress">
                  <span
                    className={
                      selectedItem ? "done" : activeFile ? "current" : ""
                    }
                  >
                    {selectedItem ? <Check /> : <FileImage />}Request
                  </span>
                  <svg
                    className={selectedItem ? "lit" : ""}
                    viewBox="0 0 60 30"
                    preserveAspectRatio="none"
                    aria-hidden
                  >
                    <path d="M0 29C30 29 30 1 60 1" />
                  </svg>
                  <span
                    className={
                      isComplete ? "done" : selectedItem ? "current" : ""
                    }
                  >
                    {isComplete ? <Check /> : <Cloud />}Colab
                  </span>
                  <svg
                    className={isComplete ? "lit" : ""}
                    viewBox="0 0 60 30"
                    preserveAspectRatio="none"
                    aria-hidden
                  >
                    <path d="M0 1C30 1 30 29 60 29" />
                  </svg>
                  <span className={isComplete ? "done" : ""}>
                    {isComplete ? <Check /> : <ScanSearch />}Result
                  </span>
                </div>
                <p>
                  Export the request ZIP, run it in Colab with the matching
                  category model, then import the result here.
                </p>
                <label
                  className={`button-import ${busy ? "disabled" : ""}`}
                  htmlFor={resultInputId}
                >
                  <ArrowUpFromLine size={15} /> Import Colab result ZIP
                </label>
                <input
                  id={resultInputId}
                  className="visually-hidden"
                  type="file"
                  accept=".zip,application/zip"
                  disabled={busy}
                  onChange={(event) => {
                    void importFile("/results/import", event.target.files?.[0]);
                    event.currentTarget.value = "";
                  }}
                />
              </>
            )}
          </section>
        </div>
        <section className="panel result-panel">
          <div className="panel-heading result-heading">
            <div>
              <h2>Image review</h2>
            </div>
            {selectedItem ? (
              <DecisionBadge item={selectedItem} />
            ) : (
              <span className="review-state">
                {activeFile ? "Preview" : "No image selected"}
              </span>
            )}
          </div>
          <div className="tray">
            <div className="file-heading">
              <span className="file-mark">
                <FileImage size={20} />
              </span>
              <div>
                <strong>
                  {selectedItem?.name ??
                    activeFile?.name ??
                    "Inspection canvas"}
                </strong>
                <small>
                  {selectedItem
                    ? formatDate(selectedItem.created) +
                      "  ·  " +
                      selectedItem.request_id.slice(0, 8)
                    : activeFile
                      ? fileSize(activeFile.size) + "  ·  " + activeFile.type
                      : "Original image and anomaly maps"}
                </small>
              </div>
            </div>
            {selectedItem && (props.batch.length > 1 || isComplete) && (
              <div className="batch-selector">
                {props.batch.length > 1 ? (
                  <select
                    aria-label="Request image"
                    value={selectedItem.id}
                    onChange={(event) => {
                      const chosen = props.batch.find(
                        (row) => row.id === event.target.value,
                      );
                      if (chosen) onOpenItem(chosen);
                    }}
                  >
                    {props.batch.map((row) => (
                      <option key={row.id} value={row.id}>
                        {row.name}
                      </option>
                    ))}
                  </select>
                ) : null}
                {isComplete && (
                  <a href={API + "/reports/" + selectedItem.id}>
                    Download report
                  </a>
                )}
              </div>
            )}
            <div className={`image-stage ${busy ? "scanning" : ""}`}>
              {displayedImage && failedUrl !== displayedImage ? (
                <img
                  style={{ width: zoom * 100 + "%", height: zoom * 100 + "%" }}
                  onError={() => setFailedUrl(displayedImage)}
                  src={displayedImage}
                  alt={`${selectedItem?.name ?? activeFile?.name ?? "Selected image"} — ${viewerTab}`}
                />
              ) : (
                <div className="stage-placeholder">
                  <svg
                    className="target"
                    viewBox="0 0 200 160"
                    fill="none"
                    stroke="currentColor"
                    aria-hidden
                  >
                    <circle
                      cx="100"
                      cy="80"
                      r="73"
                      strokeDasharray="1 5"
                      strokeWidth="3"
                    />
                    <circle
                      cx="100"
                      cy="80"
                      r="57"
                      fill="#edf0ff"
                      stroke="#cad3ff"
                    />
                    <circle
                      cx="100"
                      cy="80"
                      r="45"
                      strokeWidth="8"
                      stroke="#dce1ff"
                    />
                    <path
                      d="M48 24H34V38M152 24H166V38M48 136H34V122M152 136H166V122"
                      strokeWidth="3"
                      strokeLinecap="round"
                    />
                    <g transform="translate(78 58) scale(1.83)">
                      <ScanSearch width={24} height={24} />
                    </g>
                  </svg>
                  <strong>
                    {selectedItem || activeFile
                      ? "Image unavailable"
                      : "Ready to preview"}
                  </strong>
                  <span>
                    {selectedItem || activeFile
                      ? "Check the file or select another image."
                      : "Choose an image to review it here."}
                  </span>
                </div>
              )}

              {viewerTab === "heatmap" && displayedImage && (
                <div className="heat-legend">
                  <i /> low <i /> high anomaly signal
                </div>
              )}
            </div>

            {displayedImage && failedUrl !== displayedImage && (
              <>
                <div className="tools">
                  <button
                    aria-label="Zoom out"
                    disabled={zoom <= 1}
                    onClick={() => setZoom(zoom - 0.5)}
                  >
                    <Minus size={15} />
                  </button>
                  <output aria-label="Zoom">{zoom * 100}%</output>
                  <button
                    aria-label="Zoom in"
                    disabled={zoom >= 4}
                    onClick={() => setZoom(zoom + 0.5)}
                  >
                    <Plus size={15} />
                  </button>
                  <button aria-label="Fit image" onClick={() => setZoom(1)}>
                    <Maximize size={15} />
                  </button>
                </div>
                <Palette key={displayedImage} url={displayedImage} />
              </>
            )}
            {tabs.length > 1 && (
              <div
                className="viewer-tabs"
                role="tablist"
                aria-label="Image view"
              >
                {tabs.map((tab) => (
                  <button
                    key={tab.id}
                    className={viewerTab === tab.id ? "active" : ""}
                    role="tab"
                    aria-selected={viewerTab === tab.id}
                    onClick={() => setViewerTab(tab.id)}
                    disabled={
                      tab.id !== "original" && !selectedItem?.assets?.[tab.id]
                    }
                  >
                    <img alt="" src={assetUrl(selectedItem!.assets![tab.id])} />
                    <span>{tab.label}</span>
                  </button>
                ))}
              </div>
            )}

            {selectedItem?.status === "complete" ? (
              <div className={`score-card ${selectedItem.decision}`}>
                <div className="score-icon">
                  {selectedItem.decision === "anomalous" ? (
                    <CircleAlert size={19} />
                  ) : (
                    <ShieldCheck size={19} />
                  )}
                </div>
                <div className="score-copy">
                  <strong>
                    {selectedItem.decision === "anomalous"
                      ? "Visual anomaly found"
                      : "No anomaly detected"}
                  </strong>
                  <span>
                    Model {selectedItem.version} · Calibrated on normal images
                  </span>
                </div>
                <div className="score-numbers">
                  <span>
                    Anomaly score <b>{formatScore(selectedItem.score)}</b>
                  </span>
                  <span>
                    Threshold <b>{formatScore(selectedItem.threshold)}</b>
                  </span>
                </div>
              </div>
            ) : selectedItem ? (
              <div className="pending-card">
                <Clock3 size={18} />
                <div>
                  <strong>Waiting for a result</strong>
                  <span>
                    {props.mode === "colab"
                      ? "Use notebook 10 with the request ZIP, or section 8 with the matching model loaded."
                      : "The standalone demo runs separately. Use Colab ZIP to complete this request."}
                  </span>
                </div>
              </div>
            ) : null}
          </div>
        </section>
      </div>

      {pendingRequests.length > 0 && (
        <section className="panel pending-list-panel">
          <div className="panel-heading">
            <div>
              <span className="section-kicker">READY TO PROCESS</span>
              <h2>Pending request packages</h2>
            </div>
            <span className="count-chip">
              {pendingRequests.length} request
              {pendingRequests.length === 1 ? "" : "s"}
            </span>
          </div>
          <div className="pending-list">
            {pendingRequests.slice(0, 4).map((item) => (
              <div className="pending-row" key={item.request_id}>
                <button
                  className="queue-file"
                  disabled={busy}
                  onClick={() => onOpenItem(item)}
                >
                  <span className="pending-thumb">
                    <FileImage size={17} />
                  </span>
                  <span className="pending-row-copy">
                    <strong>{item.name}</strong>
                    <small>
                      {item.category} · {formatDate(item.created)}
                    </small>
                  </span>
                  <span className="pending-pill">Pending</span>
                </button>
                <button
                  className="row-download"
                  aria-label={`Download request for ${item.name}`}
                  onClick={(event) => {
                    event.stopPropagation();
                    downloadRequest(item.request_id);
                  }}
                >
                  <ArrowDownToLine size={16} />
                </button>
              </div>
            ))}
          </div>
        </section>
      )}
    </>
  );
}

function Palette({ url }: { url: string }) {
  const [colors, setColors] = useState<{ hex: string; percent: number }[]>([]);
  useEffect(() => {
    const image = new Image();
    image.crossOrigin = "anonymous";
    image.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = 64;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.drawImage(image, 0, 0, 64, 64);
      const data = ctx.getImageData(0, 0, 64, 64).data;
      const buckets = new Map<number, number[]>();
      let total = 0;
      for (let i = 0; i < data.length; i += 4) {
        if (data[i + 3] < 128) continue;
        total++;
        const key =
          (data[i] >> 5) * 64 + (data[i + 1] >> 5) * 8 + (data[i + 2] >> 5);
        const b = buckets.get(key) ?? [0, 0, 0, 0];
        b[0]++;
        for (let j = 0; j < 3; j++) b[j + 1] += data[i + j];
        buckets.set(key, b);
      }
      setColors(
        [...buckets.values()]
          .sort((a, b) => b[0] - a[0])
          .slice(0, 5)
          .map((b) => ({
            hex:
              "#" +
              b
                .slice(1)
                .map((v) =>
                  Math.round(v / b[0])
                    .toString(16)
                    .padStart(2, "0"),
                )
                .join("")
                .toUpperCase(),
            percent: (b[0] * 100) / total,
          })),
      );
    };
    image.src = url;
    return () => {
      image.onload = null;
    };
  }, [url]);
  if (!colors.length) return null;
  return (
    <details className="palette">
      <summary>
        Image colors
        <span>
          {colors.map((c) => (
            <i key={c.hex} style={{ background: c.hex, flex: c.percent }} />
          ))}
        </span>
      </summary>
      <div>
        {colors.map((c) => (
          <span key={c.hex}>
            <i style={{ background: c.hex }} />
            {c.hex} · {c.percent.toFixed(1)}%
          </span>
        ))}
      </div>
      <small>
        Most common sampled colors in this view. Percentages describe pixels
        only.
      </small>
    </details>
  );
}

function Stat({
  label,
  value,
  icon: Icon,
  tone,
}: {
  label: string;
  value: number | string;
  icon: typeof Activity;
  tone: string;
}) {
  return (
    <div className="stat-card">
      <span className={`stat-icon ${tone}`}>
        <Icon size={17} />
      </span>
      <div>
        <span>{label}</span>
        <strong>{value}</strong>
      </div>
    </div>
  );
}

function HistoryPage({
  items,
  filter,
  setFilter,
  onOpenItem,
}: {
  items: Item[];
  filter: string;
  setFilter: (filter: string) => void;
  onOpenItem: (item: Item) => void;
}) {
  const visible =
    filter === "all"
      ? items
      : items.filter(
          (item) => item.status === filter || item.decision === filter,
        );
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">WORKSPACE / RECORDS</div>
          <h1>Inspection history</h1>
          <p>Review local requests and results imported from Colab.</p>
        </div>
        <span className="count-chip">{items.length} records</span>
      </div>
      <section className="panel history-panel">
        <div className="history-toolbar">
          <div>
            <strong>All inspections</strong>
            <span>Open a row to inspect image evidence.</span>
          </div>
          <select
            aria-label="Filter inspections"
            value={filter}
            onChange={(event) => setFilter(event.target.value)}
          >
            <option value="all">All statuses</option>
            <option value="pending">Pending</option>
            <option value="normal">Normal</option>
            <option value="anomalous">Anomalous</option>
          </select>
        </div>
        {visible.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Image</th>
                  <th>Category</th>
                  <th>Result</th>
                  <th>Anomaly score</th>
                  <th>Created</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {visible.map((item) => (
                  <tr key={item.id} onClick={() => void onOpenItem(item)}>
                    <td>
                      <span className="table-image">
                        <FileImage size={16} />
                        <button className="row-open">{item.name}</button>
                      </span>
                    </td>
                    <td className="category-cell">{item.category}</td>
                    <td>
                      <DecisionBadge item={item} />
                    </td>
                    <td className="mono">{formatScore(item.score)}</td>
                    <td>{formatDate(item.created)}</td>
                    <td>
                      <ChevronRight size={15} className="table-chevron" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            title="No inspections match this filter"
            body="Create a request from the Inspect page, then return here to review it."
          />
        )}
      </section>
    </>
  );
}

function EvaluationPage({
  metric,
  importFile,
  busy,
}: {
  metric?: Metric;
  importFile: (
    path: "/results/import" | "/evaluations/import",
    file?: File,
  ) => void;
  busy: boolean;
}) {
  const values = metric?.metrics;
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">MEASURED OUTPUT</div>
          <h1>Model evaluation</h1>
          <p>
            Only metrics imported from a verified Colab evaluation package
            appear here.
          </p>
        </div>
        <label
          className={`button-primary file-button ${busy ? "disabled" : ""}`}
        >
          <ArrowUpFromLine size={16} /> Import evaluation ZIP
          <input
            type="file"
            accept=".zip,application/zip"
            disabled={busy}
            onChange={(event) => {
              void importFile("/evaluations/import", event.target.files?.[0]);
              event.currentTarget.value = "";
            }}
          />
        </label>
      </div>
      {values ? (
        <section className="panel evaluation-panel">
          <div className="panel-heading">
            <div>
              <span className="section-kicker">
                {metric?.model?.category ?? "MODEL"} /{" "}
                {metric?.model?.method ?? "EVALUATION"}
              </span>
              <h2>Imported evaluation metrics</h2>
            </div>
            <span className="result-status normal">
              {metric?.model?.config.smoke ? "Smoke run" : "Full run"} ·{" "}
              {metric?.model?.version}
            </span>
          </div>
          {metric?.confusion?.length === 2 && (
            <div className="summary-line">
              <strong>
                {metric.confusion.flat().reduce((a, b) => a + b, 0)} test images
              </strong>
              <span>{metric.confusion[0][0]} true negatives</span>
              <span>{metric.confusion[1][1]} true positives</span>
              <span>{metric.confusion[0][1]} false positives</span>
              <span>{metric.confusion[1][0]} false negatives</span>
            </div>
          )}
          <div className="metric-grid">
            {Object.entries(values).map(([key, value]) => (
              <div className="metric-cell" key={key}>
                <span>{key.replaceAll("_", " ")}</span>
                <strong>{value.toFixed(4)}</strong>
              </div>
            ))}
          </div>
          <div className="evaluation-footnote">
            <Info size={15} /> Evaluation scores describe the imported run.
            Smoke results must not be presented as full benchmark results.
          </div>
        </section>
      ) : (
        <section className="panel evaluation-empty">
          <div className="empty-icon">
            <Gauge size={22} />
          </div>
          <h2>No evaluation imported yet</h2>
          <p>
            Choose the evaluation ZIP saved by the Colab pipeline. This package
            contains measured metrics and model metadata.
          </p>
        </section>
      )}
    </>
  );
}

function ModelsPage({ models }: { models: Model[] }) {
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">ARTIFACT METADATA</div>
          <h1>Model registry</h1>
          <p>
            Model metadata is imported from verified inference or evaluation
            packages. Weight files stay in Drive.
          </p>
        </div>
      </div>
      {models.length ? (
        <div className="model-grid">
          {models.map((model, index) => (
            <article
              className="panel model-card"
              key={`${model.version ?? "model"}-${index}`}
            >
              <div className="model-card-top">
                <span className="model-artifact-icon">
                  <Layers3 size={18} />
                </span>
                <span className="result-status normal">
                  {model.smoke ? "Smoke run" : "Full run"}
                </span>
              </div>
              <h2>{String(model.category ?? "Model")} inspection model</h2>
              <div className="model-meta">
                <span>
                  Method <b>{String(model.method ?? "PatchCore-inspired")}</b>
                </span>
                <span>
                  Version <b className="mono">{String(model.version ?? "—")}</b>
                </span>
              </div>
              <p>
                Scores are anomaly distances calibrated against normal images,
                not probabilities.
              </p>
            </article>
          ))}
        </div>
      ) : (
        <section className="panel model-empty">
          <div className="empty-icon">
            <Layers3 size={22} />
          </div>
          <h2>No local model metadata</h2>
          <p>
            Run inference in Colab and import the result package, or import an
            evaluation ZIP to show its model metadata here.
          </p>
        </section>
      )}
    </>
  );
}

function DecisionBadge({ item }: { item: Item }) {
  if (!item.decision)
    return (
      <span className="decision-badge pending">
        <Clock3 size={13} /> Pending
      </span>
    );
  return item.decision === "anomalous" ? (
    <span className="decision-badge anomalous">
      <CircleAlert size={13} /> Anomaly
    </span>
  ) : (
    <span className="decision-badge normal">
      <Check size={13} /> Normal
    </span>
  );
}

function EmptyState({ title, body }: { title: string; body: string }) {
  return (
    <div className="empty-state">
      <span className="empty-icon">
        <FileImage size={22} />
      </span>
      <strong>{title}</strong>
      <span>{body}</span>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
