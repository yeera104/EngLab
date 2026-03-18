diff --git a/app.py b/app.py
new file mode 100644
index 0000000000000000000000000000000000000000..26bee29ef9268bc87ffce3a60123aa89a460d44a
--- /dev/null
+++ b/app.py
@@ -0,0 +1,285 @@
+import hashlib
+import json
+import os
+import secrets
+import sqlite3
+from http.server import BaseHTTPRequestHandler, HTTPServer
+from pathlib import Path
+from urllib.parse import urlparse
+
+ROOT = Path(__file__).parent
+DB_PATH = Path(os.environ.get("DB_PATH", str(ROOT / "englab.db")))
+HOST = os.environ.get("HOST", "0.0.0.0")
+PORT = int(os.environ.get("PORT", "4173"))
+SESSION_COOKIE = "englab_session"
+
+
+def legacy_hash_password(password: str) -> str:
+    return hashlib.sha256(password.encode("utf-8")).hexdigest()
+
+
+def hash_password(password: str, salt: str) -> str:
+    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
+    return digest.hex()
+
+
+def table_columns(conn: sqlite3.Connection, table_name: str):
+    cur = conn.cursor()
+    cur.execute(f"PRAGMA table_info({table_name})")
+    return {row[1] for row in cur.fetchall()}
+
+
+def init_db():
+    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
+    with sqlite3.connect(DB_PATH) as conn:
+        cur = conn.cursor()
+        cur.execute(
+            """
+            CREATE TABLE IF NOT EXISTS users (
+                id INTEGER PRIMARY KEY AUTOINCREMENT,
+                name TEXT NOT NULL,
+                email TEXT UNIQUE NOT NULL,
+                password_hash TEXT NOT NULL,
+                level TEXT NOT NULL,
+                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
+            )
+            """
+        )
+        cols = table_columns(conn, "users")
+        if "password_salt" not in cols:
+            cur.execute("ALTER TABLE users ADD COLUMN password_salt TEXT NOT NULL DEFAULT ''")
+
+        cur.execute(
+            """
+            CREATE TABLE IF NOT EXISTS sessions (
+                token TEXT PRIMARY KEY,
+                user_id INTEGER NOT NULL,
+                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
+                FOREIGN KEY(user_id) REFERENCES users(id)
+            )
+            """
+        )
+        cur.execute(
+            """
+            CREATE TABLE IF NOT EXISTS results (
+                id INTEGER PRIMARY KEY AUTOINCREMENT,
+                user_id INTEGER NOT NULL,
+                lesson_id TEXT NOT NULL,
+                score INTEGER NOT NULL,
+                notes TEXT,
+                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
+                FOREIGN KEY(user_id) REFERENCES users(id)
+            )
+            """
+        )
+        conn.commit()
+
+
+def create_session(user_id: int) -> str:
+    token = secrets.token_urlsafe(32)
+    with sqlite3.connect(DB_PATH) as conn:
+        cur = conn.cursor()
+        cur.execute("INSERT INTO sessions(token, user_id) VALUES(?, ?)", (token, user_id))
+        conn.commit()
+    return token
+
+
+def user_from_cookie(cookie_header: str):
+    if not cookie_header:
+        return None
+    token = None
+    for part in cookie_header.split(";"):
+        part = part.strip()
+        if part.startswith(f"{SESSION_COOKIE}="):
+            token = part.split("=", 1)[1]
+            break
+    if not token:
+        return None
+
+    with sqlite3.connect(DB_PATH) as conn:
+        cur = conn.cursor()
+        cur.execute(
+            """
+            SELECT u.id, u.name, u.email, u.level
+            FROM sessions s
+            JOIN users u ON u.id = s.user_id
+            WHERE s.token = ?
+            """,
+            (token,),
+        )
+        row = cur.fetchone()
+    if not row:
+        return None
+    return {"id": row[0], "name": row[1], "email": row[2], "level": row[3]}
+
+
+class EngLabHandler(BaseHTTPRequestHandler):
+    def _json(self, code, payload, headers=None):
+        body = json.dumps(payload).encode("utf-8")
+        self.send_response(code)
+        self.send_header("Content-Type", "application/json; charset=utf-8")
+        self.send_header("Content-Length", str(len(body)))
+        if headers:
+            for key, value in headers.items():
+                self.send_header(key, value)
+        self.end_headers()
+        self.wfile.write(body)
+
+    def _read_json(self):
+        length = int(self.headers.get("Content-Length", "0"))
+        raw = self.rfile.read(length) if length > 0 else b"{}"
+        return json.loads(raw.decode("utf-8"))
+
+    def _current_user(self):
+        return user_from_cookie(self.headers.get("Cookie", ""))
+
+    def do_GET(self):
+        path = urlparse(self.path).path
+
+        if path == "/healthz":
+            return self._json(200, {"status": "ok"})
+
+        if path == "/api/me":
+            user = self._current_user()
+            if not user:
+                return self._json(401, {"error": "Not authenticated"})
+            return self._json(200, {"user": user})
+
+        if path == "/api/results":
+            user = self._current_user()
+            if not user:
+                return self._json(401, {"error": "Сначала войдите"})
+            with sqlite3.connect(DB_PATH) as conn:
+                cur = conn.cursor()
+                cur.execute(
+                    "SELECT lesson_id, score, notes, created_at FROM results WHERE user_id = ? ORDER BY id DESC",
+                    (user["id"],),
+                )
+                rows = cur.fetchall()
+            items = [{"lessonId": r[0], "score": r[1], "notes": r[2] or "", "createdAt": r[3]} for r in rows]
+            return self._json(200, {"results": items})
+
+        file_path = ROOT / ("index.html" if path == "/" else path.lstrip("/"))
+        if file_path.exists() and file_path.is_file():
+            ctype = "text/plain"
+            if file_path.suffix == ".html":
+                ctype = "text/html; charset=utf-8"
+            elif file_path.suffix == ".css":
+                ctype = "text/css; charset=utf-8"
+            elif file_path.suffix == ".js":
+                ctype = "application/javascript; charset=utf-8"
+            data = file_path.read_bytes()
+            self.send_response(200)
+            self.send_header("Content-Type", ctype)
+            self.send_header("Content-Length", str(len(data)))
+            self.end_headers()
+            self.wfile.write(data)
+            return
+        self.send_error(404, "Not found")
+
+    def do_POST(self):
+        path = urlparse(self.path).path
+        try:
+            data = self._read_json()
+        except json.JSONDecodeError:
+            return self._json(400, {"error": "Invalid JSON"})
+
+        if path == "/api/register":
+            required = ["name", "email", "password", "level"]
+            if any(not data.get(k) for k in required):
+                return self._json(400, {"error": "Заполни все поля"})
+            salt = secrets.token_hex(16)
+            pwd_hash = hash_password(data["password"], salt)
+            try:
+                with sqlite3.connect(DB_PATH) as conn:
+                    cur = conn.cursor()
+                    cur.execute(
+                        "INSERT INTO users(name, email, password_hash, password_salt, level) VALUES(?,?,?,?,?)",
+                        (data["name"], data["email"].lower(), pwd_hash, salt, data["level"]),
+                    )
+                    conn.commit()
+                    user_id = cur.lastrowid
+            except sqlite3.IntegrityError:
+                return self._json(409, {"error": "Email уже зарегистрирован"})
+
+            token = create_session(user_id)
+            return self._json(
+                201,
+                {"user": {"id": user_id, "name": data["name"], "email": data["email"], "level": data["level"]}},
+                headers={"Set-Cookie": f"{SESSION_COOKIE}={token}; Path=/; HttpOnly; SameSite=Lax"},
+            )
+
+        if path == "/api/login":
+            if not data.get("email") or not data.get("password"):
+                return self._json(400, {"error": "Нужны email и пароль"})
+            with sqlite3.connect(DB_PATH) as conn:
+                cur = conn.cursor()
+                cur.execute(
+                    "SELECT id, name, email, level, password_salt, password_hash FROM users WHERE email = ?",
+                    (data["email"].lower(),),
+                )
+                row = cur.fetchone()
+            if not row:
+                return self._json(401, {"error": "Неверные данные"})
+
+            salt = row[4] or ""
+            if salt:
+                ok = hash_password(data["password"], salt) == row[5]
+            else:
+                ok = legacy_hash_password(data["password"]) == row[5]
+                if ok:
+                    new_salt = secrets.token_hex(16)
+                    new_hash = hash_password(data["password"], new_salt)
+                    with sqlite3.connect(DB_PATH) as conn:
+                        cur = conn.cursor()
+                        cur.execute("UPDATE users SET password_salt = ?, password_hash = ? WHERE id = ?", (new_salt, new_hash, row[0]))
+                        conn.commit()
+
+            if not ok:
+                return self._json(401, {"error": "Неверные данные"})
+
+            token = create_session(row[0])
+            return self._json(
+                200,
+                {"user": {"id": row[0], "name": row[1], "email": row[2], "level": row[3]}},
+                headers={"Set-Cookie": f"{SESSION_COOKIE}={token}; Path=/; HttpOnly; SameSite=Lax"},
+            )
+
+        if path == "/api/logout":
+            cookie = self.headers.get("Cookie", "")
+            token = None
+            for part in cookie.split(";"):
+                part = part.strip()
+                if part.startswith(f"{SESSION_COOKIE}="):
+                    token = part.split("=", 1)[1]
+            if token:
+                with sqlite3.connect(DB_PATH) as conn:
+                    cur = conn.cursor()
+                    cur.execute("DELETE FROM sessions WHERE token = ?", (token,))
+                    conn.commit()
+            return self._json(200, {"ok": True}, headers={"Set-Cookie": f"{SESSION_COOKIE}=; Path=/; Max-Age=0"})
+
+        if path == "/api/results":
+            user = self._current_user()
+            if not user:
+                return self._json(401, {"error": "Сначала войдите"})
+            required = ["lessonId", "score"]
+            if any(data.get(k) in (None, "") for k in required):
+                return self._json(400, {"error": "Неполные данные результата"})
+            with sqlite3.connect(DB_PATH) as conn:
+                cur = conn.cursor()
+                cur.execute(
+                    "INSERT INTO results(user_id, lesson_id, score, notes) VALUES(?,?,?,?)",
+                    (user["id"], data["lessonId"], int(data["score"]), data.get("notes", "")),
+                )
+                conn.commit()
+            return self._json(201, {"ok": True})
+
+        self._json(404, {"error": "Unknown endpoint"})
+
+
+if __name__ == "__main__":
+    init_db()
+    server = HTTPServer((HOST, PORT), EngLabHandler)
+    print(f"EngLab server running on http://{HOST}:{PORT}")
+    server.serve_forever()
