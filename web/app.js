const $ = (id) => document.getElementById(id);

const TIME_ZONE = "Asia/Ho_Chi_Minh";
const MAX_FILE_BYTES = 10 * 1024 * 1024;
const FILE_TYPES = ["image/jpeg", "image/png"];
const POLL_MS = 2000;
const POLL_LIMIT_MS = 90000;

/* ---------- Formatting ---------- */

const timeFormat = new Intl.DateTimeFormat("vi-VN", {
  timeZone: TIME_ZONE, hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit",
});
const formatTime = (iso) => (iso ? timeFormat.format(new Date(iso)).replace("-", "/") : "-");
const formatMoney = (amount) => (amount == null ? "-" : `${amount.toLocaleString("vi-VN")}đ`);
function formatDuration(minutes) {
  if (minutes == null) return "-";
  const hours = Math.floor(minutes / 60);
  return hours ? `${hours} giờ ${minutes % 60} phút` : `${minutes} phút`;
}
const today = () => new Date().toLocaleDateString("en-CA", { timeZone: TIME_ZONE }); // YYYY-MM-DD

// Text always goes through textContent, so data from the API can never run as HTML
function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function errorMessage(error) {
  if (error.status === 401) return "Mã truy cập không đúng.";
  if (error.status === 429 || error.status === 503) return "Hệ thống đang nhận quá nhiều yêu cầu. Chờ vài giây rồi thử lại.";
  if (error.status) return `Máy chủ báo lỗi (mã ${error.status}). Thử lại sau.`;
  return "Không kết nối được. Kiểm tra mạng rồi thử lại.";
}

/* ---------- 1. Upload a photo and wait for the result ---------- */

let photo = null;

function choosePhoto(file) {
  let error = "";
  if (!file) error = "Hãy chọn một ảnh trước khi gửi.";
  else if (!FILE_TYPES.includes(file.type)) error = "Chỉ nhận ảnh JPG hoặc PNG.";
  else if (file.size > MAX_FILE_BYTES) error = "Ảnh lớn hơn 10 MB. Hãy chọn ảnh nhỏ hơn.";

  $("photo-error").textContent = error;
  $("photo").setAttribute("aria-invalid", String(Boolean(error)));
  photo = error ? null : file;

  const preview = $("preview");
  if (preview.src) URL.revokeObjectURL(preview.src);
  preview.hidden = !photo;
  $("drop-text").hidden = Boolean(photo);
  if (photo) {
    preview.src = URL.createObjectURL(photo);
    preview.alt = `Ảnh đã chọn: ${photo.name}`;
  } else {
    preview.removeAttribute("src");
  }
  return !error;
}

function setStep(name, state) {
  document.querySelector(`[data-step="${name}"]`).className = state;
}

async function waitForResult(key) {
  const deadline = Date.now() + POLL_LIMIT_MS;
  while (Date.now() < deadline) {
    try {
      const result = await api.getResult(key);
      if (result.action !== "PENDING") return result;
    } catch (error) {
      if (error.status !== 429 && error.status !== 503) throw error; // busy: ask again
    }
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
  }
  return { action: "TIMEOUT" };
}

const RESULTS = {
  ENTRY: ["success", "Xe đã vào bãi"],
  EXIT: ["success", "Xe đã ra bãi"],
  ALREADY_INSIDE: ["warning", "Xe này đang ở trong bãi", "Không tạo phiên mới. Kiểm tra lại hướng xe."],
  NO_OPEN_SESSION: ["warning", "Không tìm thấy lượt vào của xe này", "Chưa tính phí. Cần nhân viên kiểm tra."],
  UNREADABLE: ["warning", "Không đọc được biển số", "Chụp lại gần hơn, đủ sáng và thẳng góc."],
  FAILED: ["error", "Hệ thống xử lý ảnh bị lỗi", "Ảnh đã được lưu lại để kiểm tra. Thử gửi lại."],
  TIMEOUT: ["error", "Chưa có kết quả sau 90 giây", "Xem lại danh sách phiên sau ít phút trước khi gửi lại."],
};

function showResult(result) {
  const [kind, title, hint] = RESULTS[result.action] || RESULTS.FAILED;
  const box = $("result");
  box.className = `result ${kind}`;
  box.replaceChildren(element("p", title, "result-title"));
  if (result.plate) box.append(element("p", result.plate, "plate"));
  if (hint) box.append(element("p", hint));

  const facts = element("dl", null, "facts");
  const addFact = (name, value) => facts.append(element("dt", name), element("dd", value));
  if (result.action === "ENTRY") addFact("Giờ vào", formatTime(result.eventTime));
  if (result.entryTime) addFact("Giờ vào", formatTime(result.entryTime));
  if (result.action === "EXIT") {
    addFact("Giờ ra", formatTime(result.eventTime));
    addFact("Thời gian gửi", formatDuration(result.durationMinutes));
    addFact("Phí", formatMoney(result.fee));
  }
  if (facts.children.length) box.append(facts);
}

function setBusy(busy) {
  $("submit").disabled = busy;
  $("submit").textContent = busy ? "Đang xử lý..." : "Gửi ảnh";
  for (const input of document.querySelectorAll("#upload-form input, #upload-form select")) input.disabled = busy;
}

async function submitPhoto(event) {
  event.preventDefault();
  if (!choosePhoto(photo)) {
    $("photo").focus();
    return;
  }
  const direction = document.querySelector("[name=direction]:checked").value;
  $("result").replaceChildren();
  $("steps").hidden = false;
  for (const name of ["link", "upload", "detect"]) setStep(name, "");
  setBusy(true);

  let step = "link";
  try {
    setStep(step, "active");
    const { uploadUrl, key } = await api.requestUpload(direction, photo.type);
    setStep(step, "done");

    step = "upload";
    setStep(step, "active");
    await api.uploadPhoto(uploadUrl, photo);
    setStep(step, "done");

    step = "detect";
    setStep(step, "active");
    const result = await waitForResult(key);
    setStep(step, ["FAILED", "TIMEOUT"].includes(result.action) ? "failed" : "done");
    showResult(result);
    loadSessions();
    loadStats();
  } catch (error) {
    setStep(step, "failed");
    $("result").className = "result error";
    $("result").replaceChildren(element("p", "Gửi ảnh không thành công", "result-title"), element("p", errorMessage(error)));
  } finally {
    setBusy(false);
  }
}

/* ---------- 2. Statistics ---------- */

let statHours = [];
let statsRequest = 0;

async function loadStats() {
  const date = $("stats-date").value || today();
  const request = ++statsRequest; // ignore an old answer that arrives late
  const message = $("stats-message");
  message.className = "message";
  message.textContent = "Đang tải...";
  try {
    const stats = await api.getStats(date);
    if (request !== statsRequest) return;
    $("kpi-inside").textContent = stats.inside;
    $("kpi-entries").textContent = stats.entries;
    $("kpi-exits").textContent = stats.exits;
    $("kpi-revenue").textContent = formatMoney(stats.revenue);
    statHours = Array.from({ length: 24 }, (_, hour) =>
      stats.hours.find((row) => row.hour === hour) || { hour, entries: 0, exits: 0 });
    message.textContent = stats.entries + stats.exits ? "" : "Ngày này chưa có lượt xe nào.";
  } catch (error) {
    if (request !== statsRequest) return;
    for (const id of ["inside", "entries", "exits", "revenue"]) $(`kpi-${id}`).textContent = "-";
    statHours = [];
    message.className = "message error";
    message.textContent = errorMessage(error);
  }
  drawChart();
  $("stats-rows").replaceChildren(...statHours.map((row) => {
    const line = element("tr");
    line.append(element("td", `${row.hour}:00`), element("td", row.entries, "num"), element("td", row.exits, "num"));
    return line;
  }));
}

function svg(tag, attributes, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  if (text != null) node.textContent = text;
  return node;
}

// Two thin bars per hour, drawn to fit the current width
function drawChart() {
  const box = $("chart");
  box.replaceChildren();
  $("tooltip").hidden = true;
  if (!statHours.some((row) => row.entries || row.exits)) return;

  const width = box.clientWidth;
  const height = box.clientHeight;
  const left = 28, top = 8, bottom = 24;
  const plotHeight = height - top - bottom;
  const slot = (width - left) / 24;
  const bar = Math.min(14, (slot - 4) / 2);
  const highest = Math.max(...statHours.flatMap((row) => [row.entries, row.exits]));
  const tick = Math.max(1, Math.ceil(highest / 4));
  const scale = plotHeight / (tick * 4);

  const chart = svg("svg", { role: "group", "aria-label": "Biểu đồ lượt xe vào và ra theo từng giờ" });
  for (let i = 0; i <= 4; i++) {
    const y = top + plotHeight - i * tick * scale;
    chart.append(svg("line", { x1: left, x2: width, y1: y, y2: y, class: "grid" }));
    chart.append(svg("text", { x: left - 6, y: y + 4, "text-anchor": "end" }, i * tick));
  }

  const labelEvery = slot < 24 ? 3 : 1;
  for (const row of statHours) {
    const x = left + row.hour * slot;
    const middle = x + slot / 2;
    [[row.entries, "bar-in", middle - bar - 1], [row.exits, "bar-out", middle + 1]].forEach(([value, name, barX]) => {
      if (!value) return;
      const h = value * scale;
      const y = top + plotHeight - h;
      const r = Math.min(4, bar / 2, h); // only the top corners are round
      chart.append(svg("path", {
        class: name,
        d: `M${barX},${y + h}V${y + r}Q${barX},${y} ${barX + r},${y}H${barX + bar - r}Q${barX + bar},${y} ${barX + bar},${y + r}V${y + h}Z`,
      }));
    });
    if (row.hour % labelEvery === 0) {
      chart.append(svg("text", { x: middle, y: height - 6, "text-anchor": "middle" }, `${row.hour}h`));
    }
    const label = `${row.hour}:00 - ${row.hour}:59\nVào: ${row.entries}\nRa: ${row.exits}`;
    const hit = svg("rect", {
      x, y: top, width: slot, height: plotHeight, class: "hit", role: "img",
      tabindex: row.entries || row.exits ? 0 : -1, "aria-label": label.replaceAll("\n", ", "),
    });
    hit.addEventListener("pointerenter", () => showTooltip(hit, label));
    hit.addEventListener("focus", () => showTooltip(hit, label));
    hit.addEventListener("pointerleave", () => { $("tooltip").hidden = true; });
    hit.addEventListener("blur", () => { $("tooltip").hidden = true; });
    chart.append(hit);
  }
  box.append(chart);
}

function showTooltip(target, text) {
  const tooltip = $("tooltip");
  tooltip.textContent = text;
  tooltip.hidden = false;
  const area = target.getBoundingClientRect();
  const x = Math.min(area.right + 6, document.documentElement.clientWidth - tooltip.offsetWidth - 8);
  tooltip.style.left = `${x}px`;
  tooltip.style.top = `${Math.max(8, area.top)}px`;
}

/* ---------- 3. Sessions ---------- */

let sessions = [];

// The API hides the last three digits, so "*" matches any digit the user typed there
function matchesPlate(plate, search) {
  for (let start = 0; start + search.length <= plate.length; start++) {
    if ([...search].every((char, i) => plate[start + i] === char || (plate[start + i] === "*" && /\d/.test(char)))) return true;
  }
  return false;
}

function showSessions() {
  const search = $("search").value.toUpperCase().replace(/[^A-Z0-9]/g, "");
  const status = $("status").value;
  const rows = sessions.filter((item) => (!status || item.status === status) && matchesPlate(item.plate, search));

  $("session-rows").replaceChildren(...rows.map((item) => {
    const line = element("tr");
    const add = (label, content, className) => {
      const cell = element("td", typeof content === "string" ? content : null, className);
      if (typeof content !== "string") cell.append(content);
      cell.dataset.label = label;
      line.append(cell);
    };
    const open = item.status === "OPEN";
    add("Biển số", item.plate);
    add("Giờ vào", formatTime(item.entryTime));
    add("Giờ ra", formatTime(item.exitTime));
    add("Thời gian gửi", formatDuration(item.durationMinutes), "num");
    add("Phí", formatMoney(item.fee), "num");
    add("Trạng thái", element("span", open ? "Đang gửi" : "Đã ra", `badge ${open ? "badge-open" : "badge-closed"}`));
    return line;
  }));
  $("sessions-message").className = "message";
  $("sessions-message").textContent = rows.length ? "" : sessions.length ? "Không có phiên nào khớp bộ lọc." : "Chưa có phiên gửi xe nào.";
}

async function loadSessions() {
  $("refresh").disabled = true;
  try {
    sessions = (await api.getSessions()).items;
    showSessions();
  } catch (error) {
    sessions = [];
    showSessions();
    $("sessions-message").className = "message error";
    $("sessions-message").textContent = errorMessage(error);
  } finally {
    $("refresh").disabled = false;
  }
}

/* ---------- Start ---------- */

$("mock-banner").hidden = !isMock;
$("mock-options").hidden = !isMock;
$("stats-date").value = today();
$("stats-date").max = today();

$("upload-form").addEventListener("submit", submitPhoto);
$("photo").addEventListener("change", (event) => { if (event.target.files[0]) choosePhoto(event.target.files[0]); });
for (const type of ["dragover", "dragleave", "drop"]) {
  $("drop-zone").addEventListener(type, (event) => {
    event.preventDefault();
    $("drop-zone").classList.toggle("dragging", type === "dragover");
    if (type === "drop" && !$("photo").disabled) choosePhoto(event.dataTransfer.files[0]);
  });
}
$("stats-date").addEventListener("change", loadStats);
$("search").addEventListener("input", showSessions);
$("status").addEventListener("change", showSessions);
$("refresh").addEventListener("click", () => { loadSessions(); loadStats(); });
new ResizeObserver(drawChart).observe($("chart"));

// The real API needs an access code. The page stays hidden until one is entered.
function askForCode(message) {
  $("main").hidden = true;
  $("access-form").hidden = false;
  $("access-error").textContent = message;
  $("access-code").value = "";
  $("access-code").focus();
}

function showPage() {
  $("access-form").hidden = true;
  $("main").hidden = false;
  loadSessions();
  loadStats();
}

$("access-form").addEventListener("submit", (event) => {
  event.preventDefault();
  accessCode.set($("access-code").value.trim());
  showPage();
});
window.addEventListener("access-denied", () => askForCode("Mã truy cập không đúng. Nhập lại."));

if (isMock || accessCode.get()) showPage();
else askForCode("");
