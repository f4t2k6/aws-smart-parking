/*
 * All communication with the backend. Two versions with the same four functions:
 *   realApi: calls API Gateway
 *   mockApi: sample data kept in memory, used when API_BASE is empty
 */

class ApiError extends Error {
  constructor(status) {
    super(`HTTP ${status}`);
    this.status = status;
  }
}

// Kept for this browser tab only
const accessCode = {
  get: () => sessionStorage.getItem("access-code") || "",
  set: (code) => sessionStorage.setItem("access-code", code),
};

async function getJson(path, options = {}) {
  const response = await fetch(window.API_BASE + path, {
    ...options,
    headers: { ...options.headers, "x-access-code": accessCode.get() },
  });
  if (response.status === 401) window.dispatchEvent(new Event("access-denied"));
  if (!response.ok) throw new ApiError(response.status);
  return response.json();
}

const realApi = {
  // Ask for a presigned URL: { uploadUrl, key }
  requestUpload(direction, contentType) {
    return getJson("/upload-url", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ direction, contentType }),
    });
  },

  // Send the photo straight to S3, not through API Gateway
  async uploadPhoto(uploadUrl, file) {
    const response = await fetch(uploadUrl, {
      method: "PUT",
      headers: { "Content-Type": file.type },
      body: file,
    });
    if (!response.ok) throw new ApiError(response.status);
  },

  // { action: "PENDING" } until the pipeline has finished
  getResult: (key) => getJson(`/result?key=${encodeURIComponent(key)}`),

  // { items: [{ plate, entryTime, exitTime, durationMinutes, fee, status }] }
  getSessions: () => getJson("/sessions"),

  // { inside, entries, exits, revenue, hours: [{ hour, entries, exits }] }
  getStats: (date) => getJson(`/stats?date=${date}`),
};

const mockApi = (() => {
  const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const mask = (plate) => plate.slice(0, -3) + "***";
  const minutesAgo = (minutes) => new Date(Date.now() - minutes * 60000).toISOString();

  // Made-up plates
  const sessions = [
    { plate: "59X112345", entryTime: minutesAgo(35), status: "OPEN" },
    { plate: "50AC23456", entryTime: minutesAgo(80), status: "OPEN" },
    { plate: "61B134567", entryTime: minutesAgo(150), status: "OPEN" },
    { plate: "59D145678", entryTime: minutesAgo(300), exitTime: minutesAgo(90), durationMinutes: 210, fee: 9000, status: "CLOSED" },
    { plate: "59X356789", entryTime: minutesAgo(200), exitTime: minutesAgo(110), durationMinutes: 90, fee: 5000, status: "CLOSED" },
    { plate: "63B967890", entryTime: minutesAgo(1900), exitTime: minutesAgo(1000), durationMinutes: 900, fee: 30000, status: "CLOSED" },
  ];
  const uploads = {};

  function finish(direction) {
    const now = new Date().toISOString();
    if (direction === "in") {
      const plate = "59X1" + String(Math.floor(Math.random() * 90000) + 10000);
      sessions.unshift({ plate, entryTime: now, status: "OPEN" });
      return { action: "ENTRY", plate, eventTime: now };
    }
    const session = sessions.find((item) => item.status === "OPEN");
    if (!session) return { action: "NO_OPEN_SESSION", plate: "59X199999", eventTime: now };
    const durationMinutes = Math.floor((Date.now() - new Date(session.entryTime)) / 60000);
    const fee = Math.min(30000, 5000 + Math.max(0, Math.ceil(durationMinutes / 60) - 2) * 2000);
    Object.assign(session, { exitTime: now, durationMinutes, fee, status: "CLOSED" });
    return { action: "EXIT", plate: session.plate, entryTime: session.entryTime, eventTime: now, durationMinutes, fee };
  }

  return {
    async requestUpload(direction) {
      await wait(400);
      const key = `raw-images/${direction}/mock-${Date.now()}.jpg`;
      uploads[key] = { direction, scenario: document.getElementById("scenario").value, polls: 0 };
      return { uploadUrl: key, key };
    },
    async uploadPhoto(key) {
      await wait(600);
      if (uploads[key].scenario === "network") throw new TypeError("Failed to fetch");
    },
    async getResult(key) {
      await wait(200);
      const upload = uploads[key];
      upload.polls += 1;
      if (upload.polls < 2) return { action: "PENDING" };
      if (upload.scenario === "ok") return finish(upload.direction);
      const hasPlate = ["ALREADY_INSIDE", "NO_OPEN_SESSION"].includes(upload.scenario);
      return {
        action: upload.scenario,
        plate: hasPlate ? "59X112345" : null,
        entryTime: upload.scenario === "ALREADY_INSIDE" ? minutesAgo(35) : undefined,
        eventTime: new Date().toISOString(),
      };
    },
    async getSessions() {
      await wait(300);
      return { items: sessions.map((item) => ({ ...item, plate: mask(item.plate) })) };
    },
    async getStats(date) {
      await wait(300);
      const today = new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Ho_Chi_Minh" });
      const shape = [0, 0, 0, 0, 0, 1, 4, 11, 9, 5, 4, 6, 7, 5, 3, 4, 6, 8, 5, 3, 2, 1, 0, 0];
      const seed = Number(date.slice(-2)) % 4;
      const lastHour = date === today ? new Date().getHours() : 23;
      const hours = date > today ? [] : shape
        .map((value, hour) => ({
          hour,
          entries: value ? value + seed : 0,
          exits: shape[(hour + 21) % 24] ? shape[(hour + 21) % 24] + (seed % 2) : 0,
        }))
        .filter((row) => row.hour <= lastHour);
      const sum = (field) => hours.reduce((total, row) => total + row[field], 0);
      return {
        inside: sessions.filter((item) => item.status === "OPEN").length,
        entries: sum("entries"), exits: sum("exits"), revenue: sum("exits") * 7000, hours,
      };
    },
  };
})();

window.isMock = !window.API_BASE;
window.api = window.isMock ? mockApi : realApi;
