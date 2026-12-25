#!/usr/bin/env python3
"""Сборка ZIP расширения и публикация релиза на GitHub.

Что делает скрипт:
  1. Читает версию из manifest.json расширения.
  2. Собирает dist/rusttypos-ru.zip (стабильное имя для кнопки «Скачать»)
     и dist/rusttypos-ru-<версия>.zip только из файлов готового расширения
     (без engine-src/, test/ и прочего исходного кода).
  3. Обновляет version.json, site-config.js и версию в index.html.
  4. Создаёт/обновляет GitHub Release v<версия> и загружает в него оба архива
     (существующие ассеты с теми же именами заменяются).
  5. Делает коммит обновлённых файлов сайта и (если есть origin) push,
     чтобы GitHub Pages показал новую версию.

Использование:
  export GITHUB_TOKEN=...            # PAT с правом Contents: Read and write
  python3 scripts/release.py --push

Флаги:
  --dry-run        собрать zip и обновить файлы, не трогать GitHub и git
  --skip-release   не загружать релиз (только собрать zip и обновить файлы)
  --no-push        закоммитить, но не делать git push
  --extension DIR  папка расширения (по умолчанию ../rust-typo-extension)
  --repo OWNER/REPO  переопределить репозиторий из site-config.js
  --token TOKEN    GitHub-токен (иначе GITHUB_TOKEN / GH_TOKEN / gh auth token)
  --notes TEXT     дополнительный текст к описанию релиза
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

SITE_ROOT = Path(__file__).resolve().parent.parent
API = "https://api.github.com"
UPLOADS = "https://uploads.github.com"
ARCHIVE_ROOT = "rusttypos-ru"
STABLE_ASSET = "rusttypos-ru.zip"

# Только то, что нужно для работы расширения в браузере. Исходники движка
# (engine-src/) и тестовые страницы (test/) в архив не попадают.
RUNTIME_ITEMS = [
    "manifest.json",
    "config.js",
    "background.js",
    "content.js",
    "popup.html",
    "popup.css",
    "popup.js",
    "popup-core.js",
    "options.html",
    "options.css",
    "options.js",
    "engine",
    "data",
    "icons",
    "LICENSE",
    "NOTICE.md",
    "README.md",
    "LOCAL-SERVER.md",
    "LOCAL-SERVER-WINDOWS.md",
]
SKIP_NAMES = {".DS_Store", "Thumbs.db", "__pycache__"}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def run(cmd, cwd=None, check=False):
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=check)


def parse_site_config(site_root: Path) -> dict:
    text = read_text(site_root / "site-config.js")

    def grab(key: str, default: str = "") -> str:
        m = re.search(rf"{key}\s*:\s*'([^']*)'", text)
        return m.group(1) if m else default

    return {
        "owner": grab("owner"),
        "repo": grab("repo"),
        "assetName": grab("assetName", STABLE_ASSET),
        "version": grab("version"),
        "updated": grab("updated"),
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_zip(ext_dir: Path, out_zip: Path, version: str) -> None:
    manifest = json.loads(read_text(ext_dir / "manifest.json"))
    if manifest.get("version") != version:
        raise SystemExit("Версия в manifest.json не совпадает с ожидаемой")

    missing = [item for item in RUNTIME_ITEMS if not (ext_dir / item).exists()]
    if missing:
        raise SystemExit("В расширении не найдены файлы: " + ", ".join(missing))

    out_zip.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_zip.with_suffix(".zip.tmp")
    count = 0
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for item in RUNTIME_ITEMS:
            src = ext_dir / item
            if src.is_dir():
                files = sorted(p for p in src.rglob("*") if p.is_file() and p.name not in SKIP_NAMES)
                if not files:
                    raise SystemExit(f"Папка {item} пуста")
                for p in files:
                    arc = f"{ARCHIVE_ROOT}/{p.relative_to(ext_dir).as_posix()}"
                    zf.write(p, arc)
                    count += 1
            else:
                zf.write(src, f"{ARCHIVE_ROOT}/{item}")
                count += 1
    tmp.replace(out_zip)
    print(f"ZIP собран: {out_zip} ({out_zip.stat().st_size / 1e6:.2f} МБ, файлов: {count})")
    # Быстрая проверка, что в архиве нет исходников и тестов
    with zipfile.ZipFile(out_zip) as zf:
        names = zf.namelist()
        bad = [n for n in names if "/engine-src/" in n or "/test/" in n or n.endswith(".rs")]
        if bad:
            raise SystemExit("В архив попали лишние файлы: " + ", ".join(bad[:5]))
        if f"{ARCHIVE_ROOT}/manifest.json" not in names:
            raise SystemExit("В архиве нет manifest.json на верхнем уровне")


def update_site_files(site_root: Path, version: str, updated: str, zip_path: Path, asset_name: str) -> None:
    size = zip_path.stat().st_size
    digest = sha256_file(zip_path)

    version_data = {
        "version": version,
        "updated": updated,
        "asset": asset_name,
        "sizeBytes": size,
        "sha256": digest,
    }
    (site_root / "version.json").write_text(json.dumps(version_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    cfg_path = site_root / "site-config.js"
    cfg = read_text(cfg_path)
    cfg = re.sub(r"(version\s*:\s*')[^']*(')", rf"\g<1>{version}\g<2>", cfg, count=1)
    cfg = re.sub(r"(updated\s*:\s*')[^']*(')", rf"\g<1>{updated}\g<2>", cfg, count=1)
    cfg_path.write_text(cfg, encoding="utf-8")

    index_path = site_root / "index.html"
    html = read_text(index_path)
    html = re.sub(r"(<span data-version>)[^<]*(</span>)", rf"\g<1>{version}\g<2>", html)
    display_date = dt.date.fromisoformat(updated).strftime("%d.%m.%Y")
    html = re.sub(r"(<span data-updated>)[^<]*(</span>)", rf"\g<1>{display_date}\g<2>", html)
    index_path.write_text(html, encoding="utf-8")

    print(f"Сайт обновлён: версия {version}, дата {updated}, sha256 {digest[:12]}…")


def api_request(method: str, url: str, token: str, payload=None, data_bytes=None, content_type=None, timeout=90):
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "rusttypos-release-script",
    }
    if payload is not None:
        data_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    if content_type:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            body = None
            if raw:
                try:
                    body = json.loads(raw.decode("utf-8"))
                except Exception:
                    body = raw
            return resp.status, body
    except urllib.error.HTTPError as e:
        raw = e.read()
        body = None
        try:
            body = json.loads(raw.decode("utf-8"))
        except Exception:
            body = raw.decode("utf-8", "replace")
        return e.code, body
    except urllib.error.URLError as e:
        raise SystemExit(f"Нет связи с GitHub API: {e.reason}")


def resolve_token(arg_token: str | None) -> str | None:
    if arg_token:
        return arg_token.strip()
    for key in ("GITHUB_TOKEN", "GH_TOKEN"):
        val = os.environ.get(key)
        if val and val.strip():
            return val.strip()
    if shutil.which("gh"):
        r = run(["gh", "auth", "token"])
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    return None


def release_notes(version: str, repo: str, digest: str, extra: str, asset_name: str) -> str:
    lines = [
        f"## RustTypos RU v{version}",
        "",
        "- Опечатки и орфография — Rust/WASM, офлайн, без сервера и лимитов",
        "- Грамматика, пунктуация, регистр и стиль — через LanguageTool (локальный сервер или публичный API)",
        "- Ошибки раскладки и смешанной латиницы: `дhуга → друга`, `cлово → слово`, `ghbdtn → привет`",
        "- Автоисправление при пробеле, одна панель для обоих движков, работа в iframe-редакторах",
        "",
        f"**Скачать:** [`{asset_name}`](https://github.com/{repo}/releases/latest/download/{asset_name}) — эта ссылка всегда отдаёт последнюю версию.",
        "",
        f"Версия файла: `rusttypos-ru-{version}.zip`",
        f"SHA-256: `{digest}`",
    ]
    if extra:
        lines += ["", extra.strip()]
    return "\n".join(lines) + "\n"


def create_or_update_release(repo: str, token: str, version: str, zip_path: Path, versioned_zip: Path,
                             asset_name: str, digest: str, extra_notes: str) -> None:
    tag = f"v{version}"
    notes = release_notes(version, repo, digest, extra_notes, asset_name)

    status, repo_info = api_request("GET", f"{API}/repos/{repo}", token)
    if status != 200:
        msg = repo_info.get("message") if isinstance(repo_info, dict) else repo_info
        raise SystemExit(f"Не удалось открыть репозиторий {repo} (HTTP {status}): {msg}")
    if not repo_info.get("permissions", {}).get("push", True):
        print("Предупреждение: у токена может не быть прав на запись в репозиторий.")
    default_branch = repo_info.get("default_branch") or "main"

    status, release = api_request("GET", f"{API}/repos/{repo}/releases/tags/{tag}", token)
    if status == 404:
        payload = {
            "tag_name": tag,
            "target_commitish": default_branch,
            "name": f"RustTypos RU v{version}",
            "body": notes,
            "draft": False,
            "prerelease": False,
            "make_latest": "true",
        }
        status, release = api_request("POST", f"{API}/repos/{repo}/releases", token, payload=payload)
        if status not in (200, 201):
            msg = release.get("message") if isinstance(release, dict) else release
            raise SystemExit(f"Не удалось создать релиз {tag} (HTTP {status}): {msg}")
        print(f"Создан релиз {tag}: {release.get('html_url')}")
    elif status == 200:
        payload = {
            "name": f"RustTypos RU v{version}",
            "body": notes,
            "draft": False,
            "prerelease": False,
            "make_latest": "true",
        }
        patch_status, patched = api_request("PATCH", f"{API}/repos/{repo}/releases/{release['id']}", token, payload=payload)
        if patch_status == 200:
            release = patched
            print(f"Обновлён существующий релиз {tag}: {release.get('html_url')}")
        else:
            print(f"Предупреждение: не удалось обновить описание релиза (HTTP {patch_status}), продолжаю загрузку файлов.")
    else:
        msg = release.get("message") if isinstance(release, dict) else release
        raise SystemExit(f"Не удалось получить релиз {tag} (HTTP {status}): {msg}")

    release_id = release["id"]

    status, assets = api_request("GET", f"{API}/repos/{repo}/releases/{release_id}/assets?per_page=100", token)
    if status != 200 or not isinstance(assets, list):
        raise SystemExit(f"Не удалось получить список файлов релиза (HTTP {status})")
    existing = {a["name"]: a["id"] for a in assets}

    uploads = [(asset_name, zip_path), (f"rusttypos-ru-{version}.zip", versioned_zip)]
    for upload_name, local_path in uploads:
        if upload_name in existing:
            del_status, del_body = api_request("DELETE", f"{API}/repos/{repo}/releases/assets/{existing[upload_name]}", token)
            if del_status not in (200, 204, 404):
                raise SystemExit(f"Не удалось заменить старый файл {upload_name} (HTTP {del_status})")
            print(f"Удалён старый ассет {upload_name}")
        data = local_path.read_bytes()
        qs = urllib.parse.urlencode({"name": upload_name})
        status, body = api_request(
            "POST",
            f"{UPLOADS}/repos/{repo}/releases/{release_id}/assets?{qs}",
            token,
            data_bytes=data,
            content_type="application/zip",
            timeout=180,
        )
        if status not in (200, 201):
            msg = body.get("message") if isinstance(body, dict) else body
            raise SystemExit(f"Не удалось загрузить {upload_name} (HTTP {status}): {msg}")
        print(f"Загружен ассет {upload_name} ({len(data) / 1e6:.2f} МБ)")

    # Проверяем, что кнопка «Скачать» (releases/latest/download/...) отдаёт новый файл.
    release_url = f"https://github.com/{repo}/releases/latest/download/{urllib.parse.quote(asset_name)}"
    expected_size = zip_path.stat().st_size
    for attempt in range(1, 7):
        try:
            req = urllib.request.Request(release_url, method="HEAD", headers={"User-Agent": "rusttypos-release-script"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                length = resp.headers.get("Content-Length")
                if resp.status == 200 and (length is None or int(length) == expected_size):
                    print(f"Проверка ссылки «Скачать»: OK ({release_url})")
                    break
        except Exception as e:
            if attempt == 6:
                print(f"Предупреждение: не удалось сразу проверить ссылку ({e}). URL: {release_url}")
                break
        time.sleep(2)
    print(f"Страница релиза: https://github.com/{repo}/releases/tag/{tag}")
    print(f"Ссылка для кнопки «Скачать»: {release_url}")


def git_commit_and_push(site_root: Path, version: str, do_push: bool) -> None:
    if run(["git", "-C", str(site_root), "rev-parse", "--is-inside-work-tree"]).returncode != 0:
        print("Папка сайта не является git-репозиторием — коммит и push пропущены.")
        return

    files = ["version.json", "site-config.js", "index.html"]
    run(["git", "-C", str(site_root), "add", "--"] + files)
    diff = run(["git", "-C", str(site_root), "diff", "--cached", "--quiet"])
    if diff.returncode == 0:
        print("Файлы сайта не изменились — коммит не нужен.")
    else:
        commit = run(["git", "-C", str(site_root), "commit", "-m", f"Release v{version}"])
        if commit.returncode != 0:
            print("Не удалось сделать коммит:", (commit.stderr or commit.stdout).strip())
        else:
            print(f"Коммит «Release v{version}» создан.")

    if not do_push:
        print("Push пропущен (--no-push).")
        return
    remote = run(["git", "-C", str(site_root), "remote", "get-url", "origin"])
    if remote.returncode != 0:
        print("Remote origin не настроен — push пропущен.")
        print("  Добавьте его: git remote add origin https://github.com/<owner>/<repo>.git && git push -u origin main")
        return
    push = run(["git", "-C", str(site_root), "push"])
    if push.returncode == 0:
        print("Изменения сайта отправлены в GitHub (git push).")
    else:
        print("Не удалось сделать git push:", (push.stderr or push.stdout).strip())
        print("  Выполните вручную: git push")


def main() -> int:
    ap = argparse.ArgumentParser(description="Собрать ZIP расширения и опубликовать релиз на GitHub")
    ap.add_argument("--extension", default=os.environ.get("EXTENSION_DIR", str(SITE_ROOT.parent / "rust-typo-extension")),
                    help="папка с исходным расширением (manifest.json)")
    ap.add_argument("--repo", default="", help="OWNER/REPO (по умолчанию из site-config.js)")
    ap.add_argument("--token", default="", help="GitHub token (по умолчанию GITHUB_TOKEN / GH_TOKEN / gh auth token)")
    ap.add_argument("--notes", default="", help="дополнительный текст к описанию релиза")
    ap.add_argument("--dry-run", action="store_true", help="собрать zip и обновить файлы без GitHub и git")
    ap.add_argument("--skip-release", action="store_true", help="не загружать релиз на GitHub")
    ap.add_argument("--no-push", action="store_true", help="закоммитить, но не пушить")
    args = ap.parse_args()

    ext_dir = Path(args.extension).resolve()
    manifest_path = ext_dir / "manifest.json"
    if not manifest_path.exists():
        raise SystemExit(f"Не найден {manifest_path}. Укажите папку расширения через --extension.")
    manifest = json.loads(read_text(manifest_path))
    version = str(manifest.get("version") or "").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?", version):
        raise SystemExit(f"Некорректная версия в manifest.json: {version!r}")
    updated = dt.date.today().isoformat()

    cfg = parse_site_config(SITE_ROOT)
    owner = cfg["owner"]
    repo_name = cfg["repo"]
    asset_name = cfg["assetName"] or STABLE_ASSET
    if args.repo:
        if "/" not in args.repo:
            raise SystemExit("--repo должен быть в формате OWNER/REPO")
        owner, repo_name = args.repo.split("/", 1)
    repo = f"{owner}/{repo_name}"

    dist = SITE_ROOT / "dist"
    stable_zip = dist / asset_name
    versioned_zip = dist / f"rusttypos-ru-{version}.zip"

    build_zip(ext_dir, stable_zip, version)
    shutil.copyfile(stable_zip, versioned_zip)
    update_site_files(SITE_ROOT, version, updated, stable_zip, asset_name)
    digest = sha256_file(stable_zip)

    if args.dry_run:
        print("--dry-run: GitHub и git не трогаем.")
        print(f"Было бы опубликовано: {repo}, тег v{version}, файлы {asset_name} и {versioned_zip.name}")
        return 0

    if not args.skip_release:
        if owner.startswith("YOUR_") or repo_name.startswith("YOUR_") or not owner or not repo_name:
            raise SystemExit("Укажите owner/repo в site-config.js (или --repo OWNER/REPO) перед публикацией.")
        token = resolve_token(args.token or None)
        if not token:
            raise SystemExit(
                "Нужен GitHub-токен: export GITHUB_TOKEN=... (fine-grained PAT с правом Contents: Read and write) "
                "или установите gh и выполните gh auth login. Либо запустите с --dry-run."
            )
        create_or_update_release(repo, token, version, stable_zip, versioned_zip, asset_name, digest, args.notes)
    else:
        print("--skip-release: релиз на GitHub не загружается.")

    git_commit_and_push(SITE_ROOT, version, do_push=not args.no_push)
    pages_url = f"https://{owner.lower()}.github.io/{repo_name}/"
    print(f"Готово. Сайт (после включения GitHub Pages): {pages_url}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
