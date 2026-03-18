diff --git a/script.js b/script.js
new file mode 100644
index 0000000000000000000000000000000000000000..4b03e1c7c91803d8db9374218acde14a2f47b79b
--- /dev/null
+++ b/script.js
@@ -0,0 +1,117 @@
+const levelData = {
+  A1: ["A1-01 Greetings", "A1-02 Family", "A1-03 Numbers", "A1-04 Food", "A1-05 Home", "A1-06 Daily verbs", "A1-07 Colors", "A1-08 Time"],
+  A2: ["A2-01 Travel", "A2-02 Shopping", "A2-03 Restaurants", "A2-04 Health", "A2-05 Weather", "A2-06 City", "A2-07 Hobbies", "A2-08 Past simple"],
+  B1: ["B1-01 Work communication", "B1-02 Technology", "B1-03 Education", "B1-04 Social media", "B1-05 News", "B1-06 Problem solving", "B1-07 Phrasal verbs", "B1-08 Storytelling"],
+  B2: ["B2-01 Debates", "B2-02 Business emails", "B2-03 Negotiation", "B2-04 Culture", "B2-05 Presentations", "B2-06 Idioms", "B2-07 Interview", "B2-08 Project planning"],
+  C1: ["C1-01 Academic writing", "C1-02 Advanced listening", "C1-03 Rhetoric", "C1-04 Argumentation", "C1-05 Nuance", "C1-06 Cross-cultural", "C1-07 Research", "C1-08 Leadership"],
+  C2: ["C2-01 Precision vocabulary", "C2-02 Native-like fluency", "C2-03 Complex syntax", "C2-04 Public speaking", "C2-05 Critical analysis", "C2-06 Literature", "C2-07 Diplomacy", "C2-08 Masterclass"],
+};
+
+let currentUser = null;
+const authMessage = document.getElementById("authMessage");
+const resultMessage = document.getElementById("resultMessage");
+
+function renderLevels() {
+  const grid = document.getElementById("levelsGrid");
+  grid.innerHTML = Object.entries(levelData).map(([level, lessons]) => `
+    <article class="level-card">
+      <h3>${level} — ${lessons.length} занятий</h3>
+      <ul class="lessons">${lessons.map((x) => `<li>${x}</li>`).join("")}</ul>
+    </article>
+  `).join("");
+}
+
+async function api(path, payload) {
+  const res = await fetch(path, {
+    method: "POST",
+    headers: { "Content-Type": "application/json" },
+    credentials: "include",
+    body: JSON.stringify(payload),
+  });
+  const data = await res.json();
+  if (!res.ok) throw new Error(data.error || "Ошибка");
+  return data;
+}
+
+async function fetchMe() {
+  const res = await fetch("/api/me", { credentials: "include" });
+  if (!res.ok) return null;
+  const data = await res.json();
+  return data.user;
+}
+
+document.getElementById("registerForm").addEventListener("submit", async (e) => {
+  e.preventDefault();
+  try {
+    const user = (await api("/api/register", {
+      name: regName.value.trim(),
+      email: regEmail.value.trim(),
+      password: regPassword.value,
+      level: regLevel.value,
+    })).user;
+    currentUser = user;
+    authMessage.textContent = `Добро пожаловать, ${user.name}! Аккаунт создан.`;
+    loadHistory();
+  } catch (err) {
+    authMessage.textContent = err.message;
+  }
+});
+
+document.getElementById("loginForm").addEventListener("submit", async (e) => {
+  e.preventDefault();
+  try {
+    const user = (await api("/api/login", { email: loginEmail.value.trim(), password: loginPassword.value })).user;
+    currentUser = user;
+    authMessage.textContent = `С возвращением, ${user.name}. Уровень: ${user.level}.`;
+    loadHistory();
+  } catch (err) {
+    authMessage.textContent = err.message;
+  }
+});
+
+document.getElementById("resultForm").addEventListener("submit", async (e) => {
+  e.preventDefault();
+  if (!currentUser) return resultMessage.textContent = "Сначала войди в аккаунт.";
+  try {
+    await api("/api/results", {
+      lessonId: lessonId.value.trim(),
+      score: Number(score.value),
+      notes: notes.value.trim(),
+    });
+    resultMessage.textContent = "Результат сохранен в базе данных.";
+    loadHistory();
+  } catch (err) {
+    resultMessage.textContent = err.message;
+  }
+});
+
+async function loadHistory() {
+  if (!currentUser) return;
+  const res = await fetch("/api/results", { credentials: "include" });
+  const data = await res.json();
+  const history = document.getElementById("history");
+  history.innerHTML = `<h3>История результатов</h3>` + (data.results.length
+    ? data.results.map(r => `<div class="history-item"><strong>${r.lessonId}</strong> — ${r.score}/100 (${r.createdAt}) ${r.notes ? "• " + r.notes : ""}</div>`).join("")
+    : "<p>Пока нет результатов.</p>");
+}
+
+document.getElementById("generateMission").addEventListener("click", () => {
+  const interest = document.getElementById("interestInput").value.trim() || "lifestyle";
+  const variants = [
+    `You join a ${interest} meetup and introduce yourself in English.`,
+    `You prepare a short pitch about ${interest} for your international team.`,
+    `You record a vlog about ${interest} using 5 new words.`
+  ];
+  const words = [`${interest}`, `improve ${interest}`, `${interest} challenge`, `${interest} goals`, `${interest} strategy`];
+  const mission = document.getElementById("missionResult");
+  mission.classList.add("visible");
+  mission.innerHTML = `<h3>Glow Mission: ${interest}</h3><p><strong>Слова:</strong> ${words.join(", ")}</p><p><strong>Сценарий:</strong> ${variants[Math.floor(Math.random()*variants.length)]}</p>`;
+});
+
+renderLevels();
+fetchMe().then((user) => {
+  if (!user) return;
+  currentUser = user;
+  authMessage.textContent = `Ты уже в системе, ${user.name}.`;
+  loadHistory();
+});
