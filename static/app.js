"use strict";

const initialTracks = JSON.parse(
  document.getElementById("initial-tracks").textContent || "[]"
);

let tracks = initialTracks;
let currentIndex = 0;
let looping = true;
let toastTimer = null;

const audio = document.getElementById("audio");
const el = {
  queue: document.getElementById("queue-list"),
  empty: document.getElementById("empty-state"),
  count: document.getElementById("track-count"),
  title: document.getElementById("np-title"),
  artist: document.getElementById("np-artist"),
  album: document.getElementById("np-album"),
  play: document.getElementById("btn-play"),
  prev: document.getElementById("btn-prev"),
  next: document.getElementById("btn-next"),
  loop: document.getElementById("btn-loop"),
  seek: document.getElementById("seek"),
  volume: document.getElementById("volume"),
  curTime: document.getElementById("cur-time"),
  durTime: document.getElementById("dur-time"),
  toast: document.getElementById("toast"),
};

/* ------------------------------- utils ---------------------------------- */
function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[c]);
}

function fmt(seconds) {
  if (!isFinite(seconds) || seconds < 0) return "0:00";
  const total = Math.floor(seconds);
  const mins = Math.floor(total / 60);
  return `${mins}:${String(total % 60).padStart(2, "0")}`;
}

function toast(message) {
  el.toast.textContent = message;
  el.toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.toast.hidden = true; }, 3000);
}

async function api(url, options = {}) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Ошибка ${response.status}`);
  return data;
}

/* ----------------------------- rendering -------------------------------- */
function renderQueue() {
  el.queue.innerHTML = "";
  tracks.forEach((track, index) => {
    const item = document.createElement("li");
    item.className = "queue-item" + (index === currentIndex ? " active" : "");
    item.dataset.id = track.id;
    const sub = [track.artist, track.album].filter(Boolean).map(esc).join(" · ");
    item.innerHTML = `
      <span class="num">${index + 1}</span>
      <span class="meta">
        <span class="q-title">${esc(track.title)}</span>
        <span class="q-sub">${sub || "без исполнителя"}</span>
      </span>
      <span class="q-actions">
        <button type="button" data-act="up" title="Выше" ${index === 0 ? "disabled" : ""}>↑</button>
        <button type="button" data-act="down" title="Ниже" ${index === tracks.length - 1 ? "disabled" : ""}>↓</button>
        <button type="button" data-act="edit" title="Редактировать">✎</button>
        <button type="button" data-act="delete" class="danger" title="Удалить">✕</button>
      </span>`;
    el.queue.appendChild(item);
  });

  el.count.textContent = `${tracks.length} треков`;
  el.empty.hidden = tracks.length > 0;
}

function updateNowPlaying() {
  const track = tracks[currentIndex];
  el.title.textContent = track ? track.title : "Ничего не играет";
  el.artist.textContent = track ? track.artist : "";
  el.album.textContent = track ? track.album : "";
  document.title = track ? `${track.title} — Music Queue` : "Music Queue";
}

/* ----------------------------- playback --------------------------------- */
function playTrack(index) {
  if (!tracks.length) return;
  currentIndex = (index + tracks.length) % tracks.length;
  const track = tracks[currentIndex];

  audio.src = track.url;
  audio.load();
  el.seek.value = 0;
  el.curTime.textContent = "0:00";
  el.durTime.textContent = "0:00";
  updateNowPlaying();
  renderQueue();

  audio.play().catch(() => toast("Нажмите ▶, чтобы начать воспроизведение"));
}

function togglePlay() {
  if (!tracks.length) { toast("Сначала добавьте музыку"); return; }
  if (!audio.src) { playTrack(currentIndex); return; }
  if (audio.paused) audio.play().catch(() => toast("Не удалось запустить трек"));
  else audio.pause();
}

function nextTrack() {
  if (!tracks.length) return;
  if (currentIndex < tracks.length - 1) playTrack(currentIndex + 1);
  else if (looping) playTrack(0);
  else { audio.pause(); audio.currentTime = 0; }
}

function prevTrack() {
  if (!tracks.length) return;
  if (audio.currentTime > 3) { audio.currentTime = 0; return; }
  if (currentIndex > 0) playTrack(currentIndex - 1);
  else if (looping) playTrack(tracks.length - 1);
  else audio.currentTime = 0;
}

audio.addEventListener("ended", nextTrack);
audio.addEventListener("play", () => { el.play.textContent = "❚❚"; });
audio.addEventListener("pause", () => { el.play.textContent = "▶"; });
audio.addEventListener("loadedmetadata", () => {
  el.seek.max = isFinite(audio.duration) ? audio.duration : 0;
  el.durTime.textContent = fmt(audio.duration);
});
audio.addEventListener("timeupdate", () => {
  el.seek.value = audio.currentTime;
  el.curTime.textContent = fmt(audio.currentTime);
});

el.play.addEventListener("click", togglePlay);
el.next.addEventListener("click", nextTrack);
el.prev.addEventListener("click", prevTrack);
el.loop.addEventListener("click", () => {
  looping = !looping;
  el.loop.classList.toggle("on", looping);
  el.loop.setAttribute("aria-pressed", String(looping));
  toast(looping ? "Очередь повторяется" : "Очередь остановится в конце");
});
el.seek.addEventListener("input", () => { audio.currentTime = Number(el.seek.value); });
el.volume.addEventListener("input", () => { audio.volume = Number(el.volume.value); });

document.addEventListener("keydown", (event) => {
  if (event.code === "Space" && !["INPUT", "BUTTON", "TEXTAREA"].includes(event.target.tagName)) {
    event.preventDefault();
    togglePlay();
  }
});

/* ------------------------- keep state in sync ---------------------------- */
function applyQueue(newTracks, playingId = null) {
  tracks = newTracks;
  if (!tracks.length) {
    audio.removeAttribute("src");
    audio.load();
    currentIndex = 0;
    updateNowPlaying();
    renderQueue();
    return;
  }

  const wasPlaying = !audio.paused;
  let index = playingId == null ? -1 : tracks.findIndex((t) => t.id === playingId);
  if (index === -1) index = Math.min(currentIndex, tracks.length - 1);
  currentIndex = index;

  const currentSrc = tracks[currentIndex].url;
  if (audio.getAttribute("src") !== currentSrc) {
    audio.src = currentSrc;
    audio.load();
    if (wasPlaying) audio.play().catch(() => {});
  }
  updateNowPlaying();
  renderQueue();
}

/* -------------------------- queue interactions --------------------------- */
el.queue.addEventListener("click", async (event) => {
  const item = event.target.closest(".queue-item");
  if (!item) return;
  const id = Number(item.dataset.id);
  const index = tracks.findIndex((t) => t.id === id);
  if (index === -1) return;
  const action = event.target.closest("button")?.dataset.act;

  if (!action) { playTrack(index); return; } // clicking a row jumps to it

  try {
    if (action === "up" || action === "down") {
      const data = await api(`/api/tracks/${id}/move`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ direction: action }),
      });
      applyQueue(data.tracks, id);
    } else if (action === "edit") {
      const track = tracks[index];
      document.getElementById("edit-id").value = id;
      document.getElementById("edit-title").value = track.title;
      document.getElementById("edit-artist").value = track.artist;
      document.getElementById("edit-album").value = track.album;
      editDialog.showModal();
    } else if (action === "delete") {
      if (!confirm(`Удалить «${tracks[index].title}» из очереди?`)) return;
      const playingId = tracks[currentIndex]?.id ?? null;
      const data = await api(`/api/tracks/${id}`, { method: "DELETE" });
      applyQueue(data.tracks, playingId);
      toast("Трек удалён");
    }
  } catch (error) {
    toast(error.message);
  }
});

/* ------------------------------- editing --------------------------------- */
const editDialog = document.getElementById("edit-dialog");
document.getElementById("edit-cancel").addEventListener("click", () => editDialog.close());
document.getElementById("edit-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const id = Number(document.getElementById("edit-id").value);
  const payload = {
    title: document.getElementById("edit-title").value,
    artist: document.getElementById("edit-artist").value,
    album: document.getElementById("edit-album").value,
  };
  try {
    await api(`/api/tracks/${id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const playingId = tracks[currentIndex]?.id ?? null;
    const data = await api("/api/tracks");
    applyQueue(data.tracks, playingId);
    editDialog.close();
    toast("Изменения сохранены");
  } catch (error) {
    toast(error.message);
  }
});

/* ------------------------------- upload ---------------------------------- */
const fileInput = document.getElementById("file-input");
const fileHint = document.getElementById("file-hint");
const titleInput = document.getElementById("up-title");
const dropZone = document.getElementById("drop-zone");

function describeFiles() {
  const count = fileInput.files.length;
  fileHint.textContent = count
    ? (count === 1 ? fileInput.files[0].name : `Выбрано файлов: ${count}`)
    : "Выберите аудиофайлы или перетащите их сюда";
  // One free-form title only makes sense for a single upload.
  titleInput.disabled = count > 1;
}

fileInput.addEventListener("change", describeFiles);
["dragenter", "dragover"].forEach((type) =>
  dropZone.addEventListener(type, (event) => {
    event.preventDefault();
    dropZone.classList.add("dragging");
  })
);
["dragleave", "drop"].forEach((type) =>
  dropZone.addEventListener(type, (event) => {
    event.preventDefault();
    dropZone.classList.remove("dragging");
  })
);
dropZone.addEventListener("drop", (event) => {
  if (!event.dataTransfer.files.length) return;
  fileInput.files = event.dataTransfer.files;
  describeFiles();
});

document.getElementById("upload-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!fileInput.files.length) { toast("Выберите файлы"); return; }

  const form = new FormData(event.currentTarget);
  const button = event.currentTarget.querySelector('button[type="submit"]');
  button.disabled = true;
  button.textContent = "Загрузка…";
  try {
    const data = await api("/api/tracks", { method: "POST", body: form });
    applyQueue(data.tracks);
    event.currentTarget.reset();
    describeFiles();
    toast(`Добавлено треков: ${data.added.length}`);
  } catch (error) {
    toast(error.message);
  } finally {
    button.disabled = false;
    button.textContent = "Добавить в конец очереди";
  }
});

renderQueue();
updateNowPlaying();
