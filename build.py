#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Сборщик офлайн-PWA для декабрьских тестов (macOS / Windows / Linux).
Использование:
  1. Положите .xlsx файлы в папку tests/
  2. Установите openpyxl (один раз): pip install openpyxl
  3. Запустите:
     - на macOS / Linux: python3 build.py
     - на Windows:       py build.py  (или python build.py)
  4. Готовый index.html можно открывать двойным кликом на Windows/Mac
     или залить папку целиком на GitHub Pages / Netlify.
"""

import hashlib
import json
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

try:
    import openpyxl
except ImportError:
    print("Ошибка: не установлена библиотека openpyxl.")
    print("Установите её командой: pip install openpyxl")
    sys.exit(1)

BASE_DIR = Path(__file__).resolve().parent
TESTS_DIR = BASE_DIR / "tests"
TOTAL_PLANNED_TESTS = 9
KEY_TO_INDEX = {"A": 0, "B": 1, "C": 2, "D": 3}

PALETTE = [
    {"accent": "#E60023", "soft": "#FFF0F2"},
    {"accent": "#2563EB", "soft": "#EFF6FF"},
    {"accent": "#059669", "soft": "#ECFDF5"},
    {"accent": "#7C3AED", "soft": "#F5F3FF"},
    {"accent": "#D97706", "soft": "#FFFBEB"},
    {"accent": "#0891B2", "soft": "#ECFEFF"},
    {"accent": "#DB2777", "soft": "#FDF2F8"},
    {"accent": "#4F46E5", "soft": "#EEF2FF"},
    {"accent": "#EA580C", "soft": "#FFF7ED"},
]


def clean_text(value) -> str:
    if value is None:
        return ""
    text = str(value)
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\xa0", " ").replace("\u200b", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s*\n\s*", "\n", text)
    return text.strip()


def strip_leading_number(question: str) -> str:
    return re.sub(r"^\s*\d+\s*[\.\)]\s*", "", question).strip()


def make_test_title(filename: str) -> str:
    stem = unicodedata.normalize("NFC", Path(filename).stem)
    stem = re.sub(r"[_\-\s]*test$", "", stem, flags=re.IGNORECASE)
    stem = stem.replace("_", " ").strip()
    return stem


def make_stable_id(text: str) -> str:
    norm = unicodedata.normalize("NFC", text).lower().strip()
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()[:10]


def parse_xlsx(filepath: Path, color_idx: int) -> dict:
    wb = openpyxl.load_workbook(filepath, data_only=True, read_only=True)
    ws = wb.active

    title = make_test_title(filepath.name)
    test_id = f"t_{make_stable_id(title)}"
    questions = []
    skipped = 0

    for row_num, row in enumerate(ws.iter_rows(values_only=True), start=1):
        if row_num == 1:
            continue  # Пропускаем заголовок
        if not row or len(row) < 6:
            continue

        raw_q = clean_text(row[0])
        if not raw_q:
            continue

        q_text = strip_leading_number(raw_q)
        options = [clean_text(row[i]) for i in range(1, 5)]
        raw_key = clean_text(row[5]).upper()

        # Поддержка латиницы и случайной кириллицы (А, В, С)
        cyr_map = {"А": "A", "В": "B", "С": "C"}
        raw_key = cyr_map.get(raw_key, raw_key)

        if raw_key not in KEY_TO_INDEX or not any(options):
            skipped += 1
            continue

        q_id = f"q_{row_num - 1}_{make_stable_id(q_text + '|' + '|'.join(options))[:6]}"
        questions.append({
            "id": q_id,
            "n": len(questions) + 1,
            "q": q_text,
            "opts": options,
            "a": KEY_TO_INDEX[raw_key],
        })

    wb.close()
    palette = PALETTE[color_idx % len(PALETTE)]
    return {
        "id": test_id,
        "title": title,
        "file": unicodedata.normalize("NFC", filepath.name),
        "accent": palette["accent"],
        "soft": palette["soft"],
        "count": len(questions),
        "skipped": skipped,
        "questions": questions,
    }


def generate_icon_svg() -> str:
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect width="512" height="512" rx="116" fill="#E60023"/>
  <rect x="76" y="76" width="360" height="360" rx="72" fill="#FFFFFF" fill-opacity="0.14"/>
  <path d="M168 264l58 58 122-132" fill="none" stroke="#FFFFFF" stroke-width="44" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def generate_manifest() -> str:
    manifest = {
        "name": "Декабрьские тесты — Подготовка",
        "short_name": "Тесты Дек",
        "description": "Офлайн PWA-тренажёр для подготовки к декабрьским экзаменам",
        "start_url": "./index.html",
        "display": "standalone",
        "background_color": "#F7F7F5",
        "theme_color": "#E60023",
        "lang": "ru",
        "icons": [
            {
                "src": "./icon.svg",
                "sizes": "any",
                "type": "image/svg+xml",
                "purpose": "any maskable",
            }
        ],
    }
    return json.dumps(manifest, ensure_ascii=False, indent=2)


def generate_sw(version: str) -> str:
    return f"""const CACHE_NAME = 'dec-tests-pwa-{version}';
const ASSETS = [
  './',
  './index.html',
  './manifest.json',
  './icon.svg'
];

self.addEventListener('install', (event) => {{
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(ASSETS))
  );
  self.skipWaiting();
}});

self.addEventListener('activate', (event) => {{
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
}});

self.addEventListener('fetch', (event) => {{
  if (event.request.method !== 'GET') return;
  event.respondWith(
    caches.match(event.request).then((cached) => {{
      const networkFetch = fetch(event.request).then((response) => {{
        if (response && response.status === 200) {{
          const clone = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
        }}
        return response;
      }}).catch(() => cached);
      return cached || networkFetch;
    }})
  );
}});
"""


def generate_html(tests_data: list, build_stamp: str) -> str:
    tests_json = json.dumps(tests_data, ensure_ascii=False)
    # Безопасное экранирование </script> на случай если встретится в вопросах
    tests_json = tests_json.replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
  <meta name="theme-color" content="#E60023">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-status-bar-style" content="default">
  <meta name="apple-mobile-web-app-title" content="Тесты Дек">
  <title>Декабрьские тесты — PWA Тренажёр</title>
  <link rel="manifest" href="./manifest.json">
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='16' fill='%23E60023'/%3E%3Cpath d='M20 33l8 8 16-18' fill='none' stroke='%23fff' stroke-width='6' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E">
  <style>
    :root {{
      --bg: #F6F6F4;
      --surface: #FFFFFF;
      --surface-soft: #F1F1EE;
      --border: #E6E6E1;
      --text: #18181B;
      --text-muted: #66666E;
      --accent: #E60023;
      --accent-hover: #C8001E;
      --accent-soft: #FFF0F2;
      --green: #15803D;
      --green-bg: #ECFDF5;
      --green-border: #86EFAC;
      --red: #DC2626;
      --red-bg: #FEF2F2;
      --red-border: #FCA5A5;
      --amber: #B45309;
      --amber-bg: #FFFBEB;
      --amber-border: #FCD34D;
      --blue: #2563EB;
      --blue-bg: #EFF6FF;
      --blue-border: #93C5FD;
      --shadow-sm: 0 2px 8px rgba(0, 0, 0, 0.04);
      --shadow-md: 0 8px 24px rgba(0, 0, 0, 0.07);
      --radius-lg: 22px;
      --radius-md: 16px;
      --radius-sm: 12px;
      --radius-pill: 999px;
    }}

    * {{
      box-sizing: border-box;
      -webkit-tap-highlight-color: transparent;
    }}

    html, body {{
      margin: 0;
      padding: 0;
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      line-height: 1.48;
      min-height: 100vh;
    }}

    button {{
      font-family: inherit;
      cursor: pointer;
      border: none;
      background: none;
      color: inherit;
    }}

    button:disabled {{
      opacity: 0.45;
      cursor: not-allowed;
    }}

    .app-shell {{
      max-width: 1040px;
      margin: 0 auto;
      padding: 18px 16px 48px;
    }}

    /* Top bar */
    .topbar {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
      margin-bottom: 20px;
    }}

    .brand {{
      display: flex;
      align-items: center;
      gap: 12px;
    }}

    .brand-logo {{
      width: 42px;
      height: 42px;
      border-radius: 14px;
      background: var(--accent);
      display: flex;
      align-items: center;
      justify-content: center;
      color: #fff;
      font-weight: 800;
      font-size: 20px;
      box-shadow: 0 6px 16px rgba(230, 0, 35, 0.25);
      flex-shrink: 0;
    }}

    .brand-title {{
      font-size: 20px;
      font-weight: 800;
      letter-spacing: -0.02em;
      margin: 0;
    }}

    .brand-sub {{
      font-size: 13px;
      color: var(--text-muted);
      margin: 2px 0 0;
    }}

    .top-actions {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }}

    /* Pill buttons */
    .btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 7px;
      padding: 10px 16px;
      border-radius: var(--radius-pill);
      font-size: 14px;
      font-weight: 600;
      transition: transform 0.12s ease, background 0.15s ease, box-shadow 0.15s ease;
      white-space: nowrap;
    }}

    .btn:active:not(:disabled) {{
      transform: scale(0.97);
    }}

    .btn-primary {{
      background: var(--accent);
      color: #fff;
      box-shadow: 0 4px 12px rgba(230, 0, 35, 0.22);
    }}

    .btn-primary:hover:not(:disabled) {{
      background: var(--accent-hover);
    }}

    .btn-dark {{
      background: var(--text);
      color: #fff;
    }}

    .btn-dark:hover:not(:disabled) {{
      background: #2f2f35;
    }}

    .btn-soft {{
      background: var(--surface);
      color: var(--text);
      border: 1px solid var(--border);
      box-shadow: var(--shadow-sm);
    }}

    .btn-soft:hover:not(:disabled) {{
      background: var(--surface-soft);
    }}

    .btn-danger-soft {{
      background: var(--red-bg);
      color: var(--red);
      border: 1px solid var(--red-border);
    }}

    .btn-danger-soft:hover:not(:disabled) {{
      background: #FEE2E2;
    }}

    .btn-sm {{
      padding: 7px 13px;
      font-size: 13px;
    }}

    /* Stats strip */
    .stats-strip {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
      gap: 12px;
      margin-bottom: 22px;
    }}

    .stat-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-md);
      padding: 14px 16px;
      box-shadow: var(--shadow-sm);
    }}

    .stat-label {{
      font-size: 12px;
      font-weight: 600;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }}

    .stat-value {{
      font-size: 24px;
      font-weight: 800;
      margin-top: 4px;
      letter-spacing: -0.02em;
    }}

    .stat-hint {{
      font-size: 12px;
      color: var(--text-muted);
      margin-top: 2px;
    }}

    /* Subject cards grid (Pinterest style) */
    .cards-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(305px, 1fr));
      gap: 16px;
    }}

    .subject-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      padding: 18px;
      box-shadow: var(--shadow-sm);
      display: flex;
      flex-direction: column;
      gap: 14px;
      transition: transform 0.16s ease, box-shadow 0.16s ease;
      position: relative;
      overflow: hidden;
    }}

    .subject-card:hover {{
      transform: translateY(-2px);
      box-shadow: var(--shadow-md);
    }}

    .subject-accent-bar {{
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      height: 5px;
    }}

    .subject-head {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 10px;
      padding-top: 4px;
    }}

    .subject-title {{
      font-size: 17px;
      font-weight: 700;
      margin: 0;
      line-height: 1.32;
    }}

    .pill-badge {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 4px 10px;
      border-radius: var(--radius-pill);
      font-size: 12px;
      font-weight: 700;
      flex-shrink: 0;
    }}

    .pill-neutral {{
      background: var(--surface-soft);
      color: var(--text-muted);
    }}

    .pill-red {{
      background: var(--red-bg);
      color: var(--red);
    }}

    .pill-green {{
      background: var(--green-bg);
      color: var(--green);
    }}

    .pill-amber {{
      background: var(--amber-bg);
      color: var(--amber);
    }}

    .pill-blue {{
      background: var(--blue-bg);
      color: var(--blue);
    }}

    .progress-wrap {{
      display: flex;
      flex-direction: column;
      gap: 6px;
    }}

    .progress-meta {{
      display: flex;
      justify-content: space-between;
      font-size: 13px;
      color: var(--text-muted);
      font-weight: 500;
    }}

    .progress-track {{
      height: 8px;
      background: var(--surface-soft);
      border-radius: var(--radius-pill);
      overflow: hidden;
    }}

    .progress-fill {{
      height: 100%;
      border-radius: var(--radius-pill);
      transition: width 0.25s ease;
    }}

    .card-badges {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }}

    .card-actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: auto;
      padding-top: 4px;
    }}

    .card-actions .btn-primary {{
      flex: 1 1 130px;
    }}

    /* Placeholder slot card */
    .slot-note {{
      margin-top: 18px;
      background: var(--surface);
      border: 1px dashed #D4D4CE;
      border-radius: var(--radius-md);
      padding: 14px 16px;
      color: var(--text-muted);
      font-size: 13px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
    }}

    /* Quiz / Study / Mistakes / Exam screen */
    .quiz-container {{
      max-width: 780px;
      margin: 0 auto;
    }}

    .quiz-header {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
      margin-bottom: 14px;
    }}

    .quiz-title-group {{
      display: flex;
      align-items: center;
      gap: 10px;
      min-width: 0;
      flex: 1;
    }}

    .quiz-subject-name {{
      font-size: 16px;
      font-weight: 700;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}

    .quiz-progress-bar {{
      height: 6px;
      background: var(--border);
      border-radius: var(--radius-pill);
      overflow: hidden;
      margin-bottom: 16px;
    }}

    .quiz-progress-inner {{
      height: 100%;
      background: var(--accent);
      transition: width 0.2s ease;
    }}

    .question-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      padding: 22px;
      box-shadow: var(--shadow-md);
    }}

    .q-meta-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
      margin-bottom: 14px;
    }}

    .q-text {{
      font-size: 19px;
      font-weight: 700;
      line-height: 1.42;
      margin: 0 0 20px;
      white-space: pre-line;
    }}

    /* Streak indicator (2 dots) */
    .streak-pill {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 5px 11px;
      border-radius: var(--radius-pill);
      font-size: 12px;
      font-weight: 700;
    }}

    .streak-dots {{
      display: inline-flex;
      gap: 4px;
    }}

    .s-dot {{
      width: 9px;
      height: 9px;
      border-radius: 50%;
      border: 2px solid currentColor;
      display: inline-block;
    }}

    .s-dot.filled {{
      background: currentColor;
    }}

    /* Pinterest-style answer tiles */
    .options-list {{
      display: flex;
      flex-direction: column;
      gap: 10px;
    }}

    .option-tile {{
      width: 100%;
      text-align: left;
      display: flex;
      align-items: flex-start;
      gap: 12px;
      padding: 14px 16px;
      border-radius: var(--radius-md);
      background: var(--surface);
      border: 2px solid var(--border);
      transition: border-color 0.14s ease, background 0.14s ease, transform 0.1s ease;
      font-size: 15px;
      line-height: 1.42;
    }}

    .option-tile:hover:not(:disabled) {{
      border-color: #C7C7C0;
      background: #FAFAFA;
    }}

    .option-tile:active:not(:disabled) {{
      transform: scale(0.992);
    }}

    .opt-letter {{
      width: 30px;
      height: 30px;
      border-radius: 10px;
      background: var(--surface-soft);
      color: var(--text);
      font-weight: 800;
      font-size: 14px;
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      margin-top: 1px;
    }}

    .opt-text {{
      flex: 1;
      padding-top: 3px;
      white-space: pre-line;
    }}

    .option-tile.correct {{
      background: var(--green-bg);
      border-color: var(--green);
      color: #14532D;
    }}

    .option-tile.correct .opt-letter {{
      background: var(--green);
      color: #fff;
    }}

    .option-tile.wrong {{
      background: var(--red-bg);
      border-color: var(--red);
      color: #7F1D1D;
    }}

    .option-tile.wrong .opt-letter {{
      background: var(--red);
      color: #fff;
    }}

    .option-tile.selected-exam {{
      background: var(--blue-bg);
      border-color: var(--blue);
      color: #1E3A8A;
    }}

    .option-tile.selected-exam .opt-letter {{
      background: var(--blue);
      color: #fff;
    }}

    /* Feedback banner */
    .feedback-banner {{
      margin-top: 16px;
      padding: 12px 15px;
      border-radius: var(--radius-sm);
      font-size: 14px;
      font-weight: 600;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
    }}

    .fb-green {{
      background: var(--green-bg);
      color: var(--green);
      border: 1px solid var(--green-border);
    }}

    .fb-amber {{
      background: var(--amber-bg);
      color: var(--amber);
      border: 1px solid var(--amber-border);
    }}

    .fb-red {{
      background: var(--red-bg);
      color: var(--red);
      border: 1px solid var(--red-border);
    }}

    /* Bottom controls */
    .quiz-footer {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-top: 16px;
      flex-wrap: wrap;
    }}

    .kbd-hint {{
      margin-top: 14px;
      text-align: center;
      font-size: 12px;
      color: var(--text-muted);
    }}

    /* Question navigator drawer */
    .nav-grid-panel {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-md);
      padding: 14px;
      margin-bottom: 16px;
      box-shadow: var(--shadow-sm);
    }}

    .nav-grid-head {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 10px;
      font-size: 13px;
      font-weight: 700;
    }}

    .nav-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(40px, 1fr));
      gap: 6px;
      max-height: 210px;
      overflow-y: auto;
      padding-right: 4px;
    }}

    .nav-cell {{
      height: 34px;
      border-radius: 9px;
      font-size: 12px;
      font-weight: 700;
      border: 1px solid var(--border);
      background: var(--surface-soft);
      color: var(--text-muted);
      display: flex;
      align-items: center;
      justify-content: center;
    }}

    .nav-cell.current {{
      outline: 2px solid var(--text);
      outline-offset: 1px;
    }}

    .nav-cell.st-ok {{
      background: var(--green-bg);
      border-color: var(--green-border);
      color: var(--green);
    }}

    .nav-cell.st-bad {{
      background: var(--red-bg);
      border-color: var(--red-border);
      color: var(--red);
    }}

    .nav-cell.st-amber {{
      background: var(--amber-bg);
      border-color: var(--amber-border);
      color: var(--amber);
    }}

    .nav-cell.st-exam {{
      background: var(--blue-bg);
      border-color: var(--blue-border);
      color: var(--blue);
    }}

    /* Summary / Results view */
    .summary-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      padding: 26px 22px;
      box-shadow: var(--shadow-md);
      text-align: center;
    }}

    .score-ring {{
      width: 116px;
      height: 116px;
      border-radius: 50%;
      margin: 0 auto 14px;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      font-weight: 800;
      border: 7px solid var(--green);
      background: var(--green-bg);
      color: var(--green);
    }}

    .score-ring.low {{
      border-color: var(--red);
      background: var(--red-bg);
      color: var(--red);
    }}

    .score-ring.mid {{
      border-color: var(--amber);
      background: var(--amber-bg);
      color: var(--amber);
    }}

    .score-pct {{
      font-size: 28px;
      line-height: 1;
    }}

    .score-sub {{
      font-size: 12px;
      margin-top: 4px;
    }}

    .review-list {{
      margin-top: 20px;
      display: flex;
      flex-direction: column;
      gap: 12px;
      text-align: left;
    }}

    .review-item {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-md);
      padding: 15px 16px;
    }}

    .review-item.is-wrong {{
      border-left: 4px solid var(--red);
    }}

    .review-item.is-right {{
      border-left: 4px solid var(--green);
    }}

    /* Modal */
    .modal-backdrop {{
      position: fixed;
      inset: 0;
      background: rgba(24, 24, 27, 0.48);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 16px;
      z-index: 50;
    }}

    .modal-box {{
      background: var(--surface);
      border-radius: var(--radius-lg);
      max-width: 440px;
      width: 100%;
      padding: 22px;
      box-shadow: 0 20px 50px rgba(0, 0, 0, 0.22);
    }}

    .modal-title {{
      font-size: 18px;
      font-weight: 800;
      margin: 0 0 8px;
    }}

    .modal-desc {{
      font-size: 14px;
      color: var(--text-muted);
      margin: 0 0 16px;
    }}

    .choice-pills {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-bottom: 18px;
    }}

    .choice-pill {{
      padding: 9px 15px;
      border-radius: var(--radius-pill);
      border: 2px solid var(--border);
      font-weight: 700;
      font-size: 14px;
    }}

    .choice-pill.active {{
      border-color: var(--accent);
      background: var(--accent-soft);
      color: var(--accent);
    }}

    .footer-bar {{
      margin-top: 32px;
      padding-top: 16px;
      border-top: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      font-size: 12px;
      color: var(--text-muted);
    }}

    .hidden {{
      display: none !important;
    }}

    @media (max-width: 600px) {{
      .app-shell {{
        padding: 12px 12px 36px;
      }}
      .question-card {{
        padding: 16px;
      }}
      .q-text {{
        font-size: 17px;
      }}
      .kbd-hint {{
        display: none;
      }}
    }}
  </style>
</head>
<body>
  <div class="app-shell">
    <div id="app"></div>
  </div>

  <input type="file" id="importFileInput" accept=".json" class="hidden">

  <script>
    const BUILD_STAMP = "{build_stamp}";
    const TOTAL_PLANNED_TESTS = {TOTAL_PLANNED_TESTS};
    const STORAGE_KEY = "december_pwa_tests_state_v1";
    const LETTERS = ["A", "B", "C", "D"];
    const TESTS_DATA = {tests_json};

    // Безопасное хранилище (работает и через file:// на Windows, и через HTTPS)
    const memoryFallback = {{}};
    let storageAvailable = true;

    function loadState() {{
      const empty = {{ subjects: {{}} }};
      try {{
        const raw = window.localStorage.getItem(STORAGE_KEY);
        if (!raw) return empty;
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed === "object" && parsed.subjects) return parsed;
        return empty;
      }} catch (e) {{
        storageAvailable = false;
        return memoryFallback.state || empty;
      }}
    }}

    function saveState() {{
      try {{
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
      }} catch (e) {{
        storageAvailable = false;
        memoryFallback.state = state;
      }}
    }}

    let state = loadState();

    function getSubjectState(testId) {{
      if (!state.subjects[testId]) {{
        state.subjects[testId] = {{
          answers: {{}},      // qId -> selectedOptionIndex
          mistakes: {{}},     // qId -> streak (0 or 1; deleted at 2)
          currentIndex: 0
        }};
      }}
      return state.subjects[testId];
    }}

    function getTestById(testId) {{
      return TESTS_DATA.find((t) => t.id === testId);
    }}

    function escapeHtml(str) {{
      return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }}

    function shuffleArray(arr) {{
      const copy = arr.slice();
      for (let i = copy.length - 1; i > 0; i--) {{
        const j = Math.floor(Math.random() * (i + 1));
        [copy[i], copy[j]] = [copy[j], copy[i]];
      }}
      return copy;
    }}

    function formatDuration(sec) {{
      const m = Math.floor(sec / 60);
      const s = sec % 60;
      return String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
    }}

    // Глобальное состояние UI
    let view = "home"; // home | study | mistakes | mistakes_done | exam | exam_done
    let activeTestId = null;
    let showNavGrid = false;
    let modal = null; // {{ type: 'exam_setup' | 'reset', testId, examCount }}

    // Сессия «Работа над ошибками»
    let mistakeSession = null;
    // {{ queue: [qId], idx: 0, answered: {{}}, feedback: null, mastered: 0, progressed: 0, failed: 0 }}

    // Сессия «Пробный экзамен»
    let examSession = null;
    let examTimerHandle = null;
    // {{ questions: [qObj], idx: 0, answers: {{}}, startedAt: ms, elapsedSec: 0, filter: 'wrong' }}

    function stopExamTimer() {{
      if (examTimerHandle) {{
        clearInterval(examTimerHandle);
        examTimerHandle = null;
      }}
    }}

    // Запись ответа в систему «2 подряд»
    function applyMistakeRule(subState, qId, isCorrect) {{
      const inMistakes = Object.prototype.hasOwnProperty.call(subState.mistakes, qId);
      if (!isCorrect) {{
        subState.mistakes[qId] = 0;
        return {{ status: "reset", streak: 0 }};
      }}
      if (inMistakes) {{
        const nextStreak = (subState.mistakes[qId] || 0) + 1;
        if (nextStreak >= 2) {{
          delete subState.mistakes[qId];
          return {{ status: "mastered", streak: 2 }};
        }} else {{
          subState.mistakes[qId] = nextStreak;
          return {{ status: "progress", streak: nextStreak }};
        }}
      }}
      return {{ status: "clean", streak: 0 }};
    }}

    // Подсчёт статистики по предмету
    function getSubjectStats(test) {{
      const sub = getSubjectState(test.id);
      const total = test.questions.length;
      let answered = 0;
      let correct = 0;
      for (const q of test.questions) {{
        if (Object.prototype.hasOwnProperty.call(sub.answers, q.id)) {{
          answered++;
          if (sub.answers[q.id] === q.a) correct++;
        }}
      }}
      const mistakeIds = Object.keys(sub.mistakes).filter((id) =>
        test.questions.some((q) => q.id === id)
      );
      const streak1 = mistakeIds.filter((id) => sub.mistakes[id] === 1).length;
      const pct = answered > 0 ? Math.round((correct / answered) * 100) : 0;
      return {{ total, answered, correct, pct, mistakes: mistakeIds.length, streak1 }};
    }}

    // Переходы
    function goHome() {{
      stopExamTimer();
      view = "home";
      showNavGrid = false;
      modal = null;
      render();
    }}

    function startStudy(testId) {{
      const test = getTestById(testId);
      if (!test) return;
      activeTestId = testId;
      const sub = getSubjectState(testId);
      if (sub.currentIndex < 0 || sub.currentIndex >= test.questions.length) {{
        sub.currentIndex = 0;
      }}
      showNavGrid = false;
      view = "study";
      render();
    }}

    function startMistakes(testId) {{
      const test = getTestById(testId);
      if (!test) return;
      const sub = getSubjectState(testId);
      const ids = Object.keys(sub.mistakes).filter((id) =>
        test.questions.some((q) => q.id === id)
      );
      if (ids.length === 0) return;

      activeTestId = testId;
      mistakeSession = {{
        queue: shuffleArray(ids),
        idx: 0,
        answered: {{}},
        feedback: null,
        mastered: 0,
        progressed: 0,
        failed: 0
      }};
      view = "mistakes";
      render();
    }}

    function openExamModal(testId) {{
      const test = getTestById(testId);
      if (!test) return;
      const defaultCount = Math.min(30, test.questions.length);
      modal = {{ type: "exam_setup", testId, examCount: defaultCount }};
      render();
    }}

    function launchExam(testId, count) {{
      const test = getTestById(testId);
      if (!test) return;
      stopExamTimer();
      activeTestId = testId;
      modal = null;
      const picked = shuffleArray(test.questions).slice(0, Math.min(count, test.questions.length));
      examSession = {{
        questions: picked,
        idx: 0,
        answers: {{}},
        startedAt: Date.now(),
        elapsedSec: 0,
        filter: "wrong"
      }};
      showNavGrid = false;
      view = "exam";
      examTimerHandle = setInterval(() => {{
        if (!examSession || view !== "exam") return;
        examSession.elapsedSec = Math.floor((Date.now() - examSession.startedAt) / 1000);
        const el = document.getElementById("examTimerText");
        if (el) el.textContent = formatDuration(examSession.elapsedSec);
      }}, 1000);
      render();
    }}

    function finishExam() {{
      if (!examSession) return;
      stopExamTimer();
      const test = getTestById(activeTestId);
      const sub = getSubjectState(activeTestId);
      examSession.elapsedSec = Math.floor((Date.now() - examSession.startedAt) / 1000);

      let correctCount = 0;
      let wrongCount = 0;
      for (const q of examSession.questions) {{
        const chosen = examSession.answers[q.id];
        const isCorrect = chosen === q.a;
        if (isCorrect) {{
          correctCount++;
          applyMistakeRule(sub, q.id, true);
        }} else {{
          wrongCount++;
          applyMistakeRule(sub, q.id, false);
        }}
      }}
      saveState();
      examSession.correctCount = correctCount;
      examSession.wrongCount = wrongCount;
      examSession.filter = wrongCount > 0 ? "wrong" : "all";
      view = "exam_done";
      render();
    }}

    // Обработка ответа в режиме обучения
    function answerStudy(optIndex) {{
      const test = getTestById(activeTestId);
      const sub = getSubjectState(activeTestId);
      const q = test.questions[sub.currentIndex];
      if (Object.prototype.hasOwnProperty.call(sub.answers, q.id)) return;

      sub.answers[q.id] = optIndex;
      const isCorrect = optIndex === q.a;
      const ruleRes = applyMistakeRule(sub, q.id, isCorrect);
      sub.lastFeedback = {{ qId: q.id, isCorrect, ruleRes }};
      saveState();
      render();
    }}

    // Обработка ответа в режиме работы над ошибками
    function answerMistake(optIndex) {{
      if (!mistakeSession) return;
      const test = getTestById(activeTestId);
      const sub = getSubjectState(activeTestId);
      const qId = mistakeSession.queue[mistakeSession.idx];
      if (Object.prototype.hasOwnProperty.call(mistakeSession.answered, qId)) return;

      const q = test.questions.find((item) => item.id === qId);
      const isCorrect = optIndex === q.a;
      const ruleRes = applyMistakeRule(sub, qId, isCorrect);

      mistakeSession.answered[qId] = {{ chosen: optIndex, isCorrect, ruleRes }};
      if (ruleRes.status === "mastered") mistakeSession.mastered++;
      else if (ruleRes.status === "progress") mistakeSession.progressed++;
      else mistakeSession.failed++;

      saveState();
      render();
    }}

    // Обработка ответа в режиме экзамена
    function answerExam(optIndex) {{
      if (!examSession) return;
      const q = examSession.questions[examSession.idx];
      examSession.answers[q.id] = optIndex;
      render();
    }}

    function resetSubjectProgress(testId, includeMistakes) {{
      const sub = getSubjectState(testId);
      sub.answers = {{}};
      sub.currentIndex = 0;
      sub.lastFeedback = null;
      if (includeMistakes) {{
        sub.mistakes = {{}};
      }}
      saveState();
      modal = null;
      render();
    }}

    // Экспорт / Импорт прогресса между Mac, Windows и телефоном
    function exportProgress() {{
      const blob = new Blob([JSON.stringify(state, null, 2)], {{ type: "application/json;charset=utf-8" }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "december_tests_progress.json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    }}

    document.getElementById("importFileInput").addEventListener("change", (ev) => {{
      const file = ev.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {{
        try {{
          const parsed = JSON.parse(reader.result);
          if (parsed && parsed.subjects) {{
            state = parsed;
            saveState();
            alert("Прогресс и список ошибок успешно загружены!");
            render();
          }} else {{
            alert("Файл не похож на резервную копию прогресса.");
          }}
        }} catch (e) {{
          alert("Ошибка чтения файла JSON.");
        }}
      }};
      reader.readAsText(file, "utf-8");
      ev.target.value = "";
    }});

    // Горячие клавиши для Windows и Mac
    document.addEventListener("keydown", (e) => {{
      if (modal) {{
        if (e.key === "Escape") {{
          modal = null;
          render();
        }}
        return;
      }}

      const key = e.key.toLowerCase();
      const mapOpt = {{ "1": 0, "2": 1, "3": 2, "4": 3, "a": 0, "b": 1, "c": 2, "d": 3, "ф": 0, "и": 1, "с": 2, "в": 3 }};

      if (view === "study") {{
        const test = getTestById(activeTestId);
        const sub = getSubjectState(activeTestId);
        if (Object.prototype.hasOwnProperty.call(mapOpt, key)) {{
          answerStudy(mapOpt[key]);
        }} else if (e.key === "ArrowRight" || e.key === "Enter") {{
          if (sub.currentIndex < test.questions.length - 1) {{
            sub.currentIndex++;
            saveState();
            render();
          }}
        }} else if (e.key === "ArrowLeft") {{
          if (sub.currentIndex > 0) {{
            sub.currentIndex--;
            saveState();
            render();
          }}
        }}
      }} else if (view === "mistakes" && mistakeSession) {{
        if (Object.prototype.hasOwnProperty.call(mapOpt, key)) {{
          answerMistake(mapOpt[key]);
        }} else if (e.key === "ArrowRight" || e.key === "Enter") {{
          const qId = mistakeSession.queue[mistakeSession.idx];
          if (Object.prototype.hasOwnProperty.call(mistakeSession.answered, qId)) {{
            if (mistakeSession.idx < mistakeSession.queue.length - 1) {{
              mistakeSession.idx++;
              render();
            }} else {{
              view = "mistakes_done";
              render();
            }}
          }}
        }}
      }} else if (view === "exam" && examSession) {{
        if (Object.prototype.hasOwnProperty.call(mapOpt, key)) {{
          answerExam(mapOpt[key]);
        }} else if (e.key === "ArrowRight") {{
          if (examSession.idx < examSession.questions.length - 1) {{
            examSession.idx++;
            render();
          }}
        }} else if (e.key === "ArrowLeft") {{
          if (examSession.idx > 0) {{
            examSession.idx--;
            render();
          }}
        }}
      }}
    }});

    // ==================== RENDER ====================

    function renderHome() {{
      let totalQuestions = 0;
      let totalAnswered = 0;
      let totalCorrect = 0;
      let totalMistakes = 0;

      const cardsHtml = TESTS_DATA.map((test) => {{
        const st = getSubjectStats(test);
        totalQuestions += st.total;
        totalAnswered += st.answered;
        totalCorrect += st.correct;
        totalMistakes += st.mistakes;
        const progressPct = st.total > 0 ? Math.round((st.answered / st.total) * 100) : 0;

        return `
          <div class="subject-card">
            <div class="subject-accent-bar" style="background:${{test.accent}}"></div>
            <div class="subject-head">
              <h3 class="subject-title">${{escapeHtml(test.title)}}</h3>
              <span class="pill-badge pill-neutral">${{st.total}} вопр.</span>
            </div>

            <div class="progress-wrap">
              <div class="progress-meta">
                <span>Пройдено: <strong>${{st.answered}} / ${{st.total}}</strong></span>
                <span>${{st.answered > 0 ? "Точность: " + st.pct + "%" : "Не начат"}}</span>
              </div>
              <div class="progress-track">
                <div class="progress-fill" style="width:${{progressPct}}%; background:${{test.accent}}"></div>
              </div>
            </div>

            <div class="card-badges">
              ${{
                st.mistakes > 0
                  ? `<span class="pill-badge pill-red">Ошибки: ${{st.mistakes}}</span>` +
                    (st.streak1 > 0 ? `<span class="pill-badge pill-amber">Почти выучено (1/2): ${{st.streak1}}</span>` : "")
                  : st.answered > 0
                    ? `<span class="pill-badge pill-green">Ошибок нет</span>`
                    : `<span class="pill-badge pill-neutral">Готов к старту</span>`
              }}
            </div>

            <div class="card-actions">
              <button class="btn btn-primary" onclick="startStudy('${{test.id}}')">
                ${{st.answered > 0 && st.answered < st.total ? "Продолжить" : "Учить"}}
              </button>
              <button class="btn btn-danger-soft" onclick="startMistakes('${{test.id}}')" ${{st.mistakes === 0 ? "disabled" : ""}}>
                Ошибки (${{st.mistakes}})
              </button>
              <button class="btn btn-soft" onclick="openExamModal('${{test.id}}')">
                Экзамен
              </button>
            </div>
          </div>
        `;
      }}).join("");

      const overallAcc = totalAnswered > 0 ? Math.round((totalCorrect / totalAnswered) * 100) : 0;
      const remainingSlots = Math.max(0, TOTAL_PLANNED_TESTS - TESTS_DATA.length);

      return `
        <header class="topbar">
          <div class="brand">
            <div class="brand-logo">✓</div>
            <div>
              <h1 class="brand-title">Декабрьские тесты</h1>
              <p class="brand-sub">Офлайн PWA-тренажёр · Ошибки снимаются после 2 верных подряд</p>
            </div>
          </div>
          <div class="top-actions">
            <button class="btn btn-soft btn-sm" onclick="exportProgress()" title="Скачать файл с прогрессом для переноса между Mac и Windows">Экспорт прогресса</button>
            <button class="btn btn-soft btn-sm" onclick="document.getElementById('importFileInput').click()">Импорт</button>
          </div>
        </header>

        <section class="stats-strip">
          <div class="stat-card">
            <div class="stat-label">Предметов в базе</div>
            <div class="stat-value">${{TESTS_DATA.length}} <span style="font-size:15px;color:var(--text-muted);font-weight:600">/ ${{TOTAL_PLANNED_TESTS}}</span></div>
            <div class="stat-hint">${{totalQuestions}} вопросов всего</div>
          </div>
          <div class="stat-card">
            <div class="stat-label">Пройдено вопросов</div>
            <div class="stat-value">${{totalAnswered}}</div>
            <div class="stat-hint">Точность: ${{overallAcc}}%</div>
          </div>
          <div class="stat-card">
            <div class="stat-label">В работе над ошибками</div>
            <div class="stat-value" style="color:${{totalMistakes > 0 ? 'var(--red)' : 'var(--green)'}}">${{totalMistakes}}</div>
            <div class="stat-hint">Снимается за 2 верных подряд</div>
          </div>
        </section>

        <section class="cards-grid">
          ${{cardsHtml}}
        </section>

        ${{remainingSlots > 0 ? `
          <div class="slot-note">
            <span><strong>Свободные слоты:</strong> ещё ${{remainingSlots}} из ${{TOTAL_PLANNED_TESTS}} тестов можно добавить позже — просто положите новые <code>.xlsx</code> в папку <code>tests/</code> и запустите <code>build.py</code>.</span>
          </div>
        ` : ""}}

        <footer class="footer-bar">
          <span>Сборка: ${{BUILD_STAMP}} · Работает офлайн на Windows, macOS, iOS и Android</span>
          <span>${{storageAvailable ? "Автосохранение активно" : "Режим памяти (браузер ограничил localStorage)"}}</span>
        </footer>
      `;
    }}

    function renderStreakPill(streak, isMastered) {{
      if (isMastered) {{
        return `
          <span class="streak-pill pill-green">
            <span class="streak-dots"><span class="s-dot filled"></span><span class="s-dot filled"></span></span>
            Закреплено (2/2)
          </span>
        `;
      }}
      const cls = streak === 1 ? "pill-amber" : "pill-red";
      return `
        <span class="streak-pill ${{cls}}">
          <span class="streak-dots">
            <span class="s-dot ${{streak >= 1 ? 'filled' : ''}}"></span>
            <span class="s-dot ${{streak >= 2 ? 'filled' : ''}}"></span>
          </span>
          Ошибки: ${{streak}}/2 подряд
        </span>
      `;
    }}

    function renderStudy() {{
      const test = getTestById(activeTestId);
      const sub = getSubjectState(activeTestId);
      const q = test.questions[sub.currentIndex];
      const answered = Object.prototype.hasOwnProperty.call(sub.answers, q.id);
      const chosen = sub.answers[q.id];
      const inMistakes = Object.prototype.hasOwnProperty.call(sub.mistakes, q.id);
      const streak = inMistakes ? sub.mistakes[q.id] : 0;
      const pct = Math.round(((sub.currentIndex + 1) / test.questions.length) * 100);

      let navHtml = "";
      if (showNavGrid) {{
        const cells = test.questions.map((item, i) => {{
          let stClass = "";
          if (Object.prototype.hasOwnProperty.call(sub.mistakes, item.id)) {{
            stClass = sub.mistakes[item.id] === 1 ? "st-amber" : "st-bad";
          }} else if (Object.prototype.hasOwnProperty.call(sub.answers, item.id)) {{
            stClass = sub.answers[item.id] === item.a ? "st-ok" : "st-bad";
          }}
          const cur = i === sub.currentIndex ? "current" : "";
          return `<button class="nav-cell ${{stClass}} ${{cur}}" onclick="jumpStudy(${{i}})">${{i + 1}}</button>`;
        }}).join("");

        navHtml = `
          <div class="nav-grid-panel">
            <div class="nav-grid-head">
              <span>Навигация по вопросам (${{test.questions.length}})</span>
              <button class="btn btn-soft btn-sm" onclick="toggleNavGrid()">Скрыть</button>
            </div>
            <div class="nav-grid">${{cells}}</div>
          </div>
        `;
      }}

      const optionsHtml = q.opts.map((optText, i) => {{
        let cls = "";
        if (answered) {{
          if (i === q.a) cls = "correct";
          else if (i === chosen) cls = "wrong";
        }}
        return `
          <button class="option-tile ${{cls}}" onclick="answerStudy(${{i}})" ${{answered ? "disabled" : ""}}>
            <span class="opt-letter">${{LETTERS[i]}}</span>
            <span class="opt-text">${{escapeHtml(optText)}}</span>
          </button>
        `;
      }}).join("");

      let feedbackHtml = "";
      if (answered) {{
        const isCorrect = chosen === q.a;
        const justMastered = sub.lastFeedback && sub.lastFeedback.qId === q.id && sub.lastFeedback.ruleRes.status === "mastered";
        if (justMastered) {{
          feedbackHtml = `<div class="feedback-banner fb-green"><span>Верно! Вопрос закреплён (2/2) и удалён из списка ошибок.</span></div>`;
        }} else if (isCorrect && inMistakes) {{
          feedbackHtml = `<div class="feedback-banner fb-amber"><span>Верно! Прогресс закрепления: 1 из 2 подряд. Ответьте верно ещё раз в «Работе над ошибками».</span></div>`;
        }} else if (isCorrect) {{
          feedbackHtml = `<div class="feedback-banner fb-green"><span>Правильно!</span></div>`;
        }} else {{
          feedbackHtml = `<div class="feedback-banner fb-red"><span>Неверно. Правильный ответ: ${{LETTERS[q.a]}}. Вопрос добавлен в «Работу над ошибками» (0/2).</span></div>`;
        }}
      }}

      return `
        <div class="quiz-container">
          <div class="quiz-header">
            <div class="quiz-title-group">
              <button class="btn btn-soft btn-sm" onclick="goHome()">← Предметы</button>
              <span class="quiz-subject-name" title="${{escapeHtml(test.title)}}">${{escapeHtml(test.title)}}</span>
            </div>
            <div class="top-actions">
              <button class="btn btn-soft btn-sm" onclick="toggleNavGrid()">Сетка (${{sub.currentIndex + 1}}/${{test.questions.length}})</button>
              <button class="btn btn-soft btn-sm" onclick="openResetModal('${{test.id}}')">Сброс</button>
            </div>
          </div>

          <div class="quiz-progress-bar">
            <div class="quiz-progress-inner" style="width:${{pct}}%; background:${{test.accent}}"></div>
          </div>

          ${{navHtml}}

          <div class="question-card">
            <div class="q-meta-row">
              <span class="pill-badge pill-neutral">Вопрос #${{sub.currentIndex + 1}} из ${{test.questions.length}}</span>
              ${{inMistakes ? renderStreakPill(streak, false) : ""}}
            </div>
            <h2 class="q-text">${{escapeHtml(q.q)}}</h2>
            <div class="options-list">${{optionsHtml}}</div>
            ${{feedbackHtml}}
          </div>

          <div class="quiz-footer">
            <button class="btn btn-soft" onclick="stepStudy(-1)" ${{sub.currentIndex === 0 ? "disabled" : ""}}>← Назад</button>
            <button class="btn btn-soft" onclick="jumpFirstUnanswered()">К первому новому</button>
            <button class="btn btn-dark" onclick="stepStudy(1)" ${{sub.currentIndex >= test.questions.length - 1 ? "disabled" : ""}}>Далее →</button>
          </div>

          <div class="kbd-hint">Клавиатура: 1–4 или A–D для ответа · ← / → или Enter для перехода</div>
        </div>
      `;
    }}

    function renderMistakes() {{
      const test = getTestById(activeTestId);
      const sub = getSubjectState(activeTestId);
      const qId = mistakeSession.queue[mistakeSession.idx];
      const q = test.questions.find((item) => item.id === qId);
      const ansRecord = mistakeSession.answered[qId];
      const answered = Boolean(ansRecord);
      const inMistakes = Object.prototype.hasOwnProperty.call(sub.mistakes, qId);
      const currentStreak = inMistakes ? sub.mistakes[qId] : 2;
      const isMasteredNow = answered && ansRecord.ruleRes.status === "mastered";
      const pct = Math.round(((mistakeSession.idx + 1) / mistakeSession.queue.length) * 100);

      const optionsHtml = q.opts.map((optText, i) => {{
        let cls = "";
        if (answered) {{
          if (i === q.a) cls = "correct";
          else if (i === ansRecord.chosen) cls = "wrong";
        }}
        return `
          <button class="option-tile ${{cls}}" onclick="answerMistake(${{i}})" ${{answered ? "disabled" : ""}}>
            <span class="opt-letter">${{LETTERS[i]}}</span>
            <span class="opt-text">${{escapeHtml(optText)}}</span>
          </button>
        `;
      }}).join("");

      let feedbackHtml = "";
      if (answered) {{
        if (ansRecord.ruleRes.status === "mastered") {{
          feedbackHtml = `<div class="feedback-banner fb-green"><span>Отлично! 2 из 2 подряд — вопрос полностью закреплён и убран из ошибок.</span></div>`;
        }} else if (ansRecord.ruleRes.status === "progress") {{
          feedbackHtml = `<div class="feedback-banner fb-amber"><span>Верно! Засчитано 1 из 2 подряд. Ещё один верный ответ в следующем круге — и вопрос исчезнет.</span></div>`;
        }} else {{
          feedbackHtml = `<div class="feedback-banner fb-red"><span>Сброшено (0/2). Правильный ответ: ${{LETTERS[q.a]}}. Нужно ответить правильно 2 раза подряд.</span></div>`;
        }}
      }}

      const isLast = mistakeSession.idx >= mistakeSession.queue.length - 1;

      return `
        <div class="quiz-container">
          <div class="quiz-header">
            <div class="quiz-title-group">
              <button class="btn btn-soft btn-sm" onclick="goHome()">← Предметы</button>
              <span class="quiz-subject-name">Работа над ошибками · ${{escapeHtml(test.title)}}</span>
            </div>
            <span class="pill-badge pill-red">${{mistakeSession.idx + 1}} / ${{mistakeSession.queue.length}}</span>
          </div>

          <div class="quiz-progress-bar">
            <div class="quiz-progress-inner" style="width:${{pct}}%; background:var(--red)"></div>
          </div>

          <div class="question-card">
            <div class="q-meta-row">
              <span class="pill-badge pill-neutral">Вопрос #${{q.n}} из базы</span>
              ${{renderStreakPill(currentStreak, isMasteredNow)}}
            </div>
            <h2 class="q-text">${{escapeHtml(q.q)}}</h2>
            <div class="options-list">${{optionsHtml}}</div>
            ${{feedbackHtml}}
          </div>

          <div class="quiz-footer">
            <span class="pill-badge pill-neutral">Закреплено в раунде: ${{mistakeSession.mastered}}</span>
            <button class="btn btn-primary" onclick="nextMistakeStep()" ${{!answered ? "disabled" : ""}}>
              ${{isLast ? "Итоги раунда →" : "Следующая ошибка →"}}
            </button>
          </div>
          <div class="kbd-hint">Клавиатура: 1–4 или A–D для ответа · Enter для перехода</div>
        </div>
      `;
    }}

    function renderMistakesDone() {{
      const test = getTestById(activeTestId);
      const st = getSubjectStats(test);
      const allCleared = st.mistakes === 0;

      return `
        <div class="quiz-container">
          <div class="summary-card">
            <div class="score-ring ${{allCleared ? '' : 'mid'}}">
              <div class="score-pct">${{allCleared ? "✓" : st.mistakes}}</div>
              <div class="score-sub">${{allCleared ? "Чисто!" : "осталось"}}</div>
            </div>
            <h2 style="margin:0 0 8px">${{allCleared ? "Все ошибки закрыты!" : "Раунд завершён"}}</h2>
            <p style="color:var(--text-muted);margin:0 0 20px">${{escapeHtml(test.title)}}</p>

            <div class="stats-strip" style="text-align:left">
              <div class="stat-card">
                <div class="stat-label">Убрано из ошибок (2/2)</div>
                <div class="stat-value" style="color:var(--green)">${{mistakeSession.mastered}}</div>
              </div>
              <div class="stat-card">
                <div class="stat-label">Дошли до 1/2</div>
                <div class="stat-value" style="color:var(--amber)">${{mistakeSession.progressed}}</div>
              </div>
              <div class="stat-card">
                <div class="stat-label">Сброшены на 0/2</div>
                <div class="stat-value" style="color:var(--red)">${{mistakeSession.failed}}</div>
              </div>
            </div>

            <div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin-top:16px">
              ${{!allCleared ? `<button class="btn btn-primary" onclick="startMistakes('${{test.id}}')">Следующий круг (осталось ${{st.mistakes}})</button>` : ""}}
              <button class="btn btn-soft" onclick="goHome()">К списку предметов</button>
            </div>
          </div>
        </div>
      `;
    }}

    function renderExam() {{
      const test = getTestById(activeTestId);
      const q = examSession.questions[examSession.idx];
      const chosen = examSession.answers[q.id];
      const answeredCount = Object.keys(examSession.answers).length;
      const total = examSession.questions.length;
      const pct = Math.round((answeredCount / total) * 100);

      const navCells = examSession.questions.map((item, i) => {{
        const isAns = Object.prototype.hasOwnProperty.call(examSession.answers, item.id);
        return `<button class="nav-cell ${{isAns ? 'st-exam' : ''}} ${{i === examSession.idx ? 'current' : ''}}" onclick="jumpExam(${{i}})">${{i + 1}}</button>`;
      }}).join("");

      const optionsHtml = q.opts.map((optText, i) => {{
        const cls = chosen === i ? "selected-exam" : "";
        return `
          <button class="option-tile ${{cls}}" onclick="answerExam(${{i}})">
            <span class="opt-letter">${{LETTERS[i]}}</span>
            <span class="opt-text">${{escapeHtml(optText)}}</span>
          </button>
        `;
      }}).join("");

      return `
        <div class="quiz-container">
          <div class="quiz-header">
            <div class="quiz-title-group">
              <button class="btn btn-soft btn-sm" onclick="if(confirm('Прервать пробный экзамен?')) goHome()">← Выход</button>
              <span class="quiz-subject-name">Экзамен · ${{escapeHtml(test.title)}}</span>
            </div>
            <div class="top-actions">
              <span class="pill-badge pill-blue" id="examTimerText">${{formatDuration(examSession.elapsedSec)}}</span>
              <span class="pill-badge pill-neutral">Ответов: ${{answeredCount}}/${{total}}</span>
            </div>
          </div>

          <div class="quiz-progress-bar">
            <div class="quiz-progress-inner" style="width:${{pct}}%; background:var(--blue)"></div>
          </div>

          <div class="nav-grid-panel">
            <div class="nav-grid" style="max-height:110px">${{navCells}}</div>
          </div>

          <div class="question-card">
            <div class="q-meta-row">
              <span class="pill-badge pill-blue">Билет: вопрос ${{examSession.idx + 1}} из ${{total}}</span>
              <span class="pill-badge pill-neutral">Без подсказок до финиша</span>
            </div>
            <h2 class="q-text">${{escapeHtml(q.q)}}</h2>
            <div class="options-list">${{optionsHtml}}</div>
          </div>

          <div class="quiz-footer">
            <button class="btn btn-soft" onclick="stepExam(-1)" ${{examSession.idx === 0 ? "disabled" : ""}}>← Назад</button>
            <button class="btn btn-primary" onclick="confirmFinishExam()">Завершить экзамен</button>
            <button class="btn btn-dark" onclick="stepExam(1)" ${{examSession.idx >= total - 1 ? "disabled" : ""}}>Далее →</button>
          </div>
          <div class="kbd-hint">Клавиатура: 1–4 или A–D для выбора · ← / → для переключения</div>
        </div>
      `;
    }}

    function renderExamDone() {{
      const test = getTestById(activeTestId);
      const total = examSession.questions.length;
      const pct = Math.round((examSession.correctCount / total) * 100);
      const ringCls = pct >= 80 ? "" : pct >= 55 ? "mid" : "low";
      const st = getSubjectStats(test);

      const items = examSession.questions
        .map((q, idx) => {{
          const chosen = examSession.answers[q.id];
          const isRight = chosen === q.a;
          return {{ q, idx, chosen, isRight }};
        }})
        .filter((it) => examSession.filter === "all" || !it.isRight);

      const reviewHtml = items.map((it) => `
        <div class="review-item ${{it.isRight ? 'is-right' : 'is-wrong'}}">
          <div style="font-size:12px;font-weight:700;color:var(--text-muted);margin-bottom:4px">
            Вопрос ${{it.idx + 1}} · ${{it.isRight ? "Верно" : "Ошибка (добавлено в работу над ошибками)"}}
          </div>
          <div style="font-weight:700;margin-bottom:8px">${{escapeHtml(it.q.q)}}</div>
          ${{!it.isRight ? `
            <div style="font-size:14px;color:var(--red);margin-bottom:4px">
              Ваш ответ: ${{it.chosen !== undefined ? LETTERS[it.chosen] + ") " + escapeHtml(it.q.opts[it.chosen]) : "не выбран"}}
            </div>
          ` : ""}}
          <div style="font-size:14px;color:var(--green);font-weight:600">
            Правильный ответ: ${{LETTERS[it.q.a]}}) ${{escapeHtml(it.q.opts[it.q.a])}}
          </div>
        </div>
      `).join("");

      return `
        <div class="quiz-container">
          <div class="summary-card">
            <div class="score-ring ${{ringCls}}">
              <div class="score-pct">${{pct}}%</div>
              <div class="score-sub">${{examSession.correctCount}} из ${{total}}</div>
            </div>
            <h2 style="margin:0 0 6px">Результат пробного экзамена</h2>
            <p style="color:var(--text-muted);margin:0 0 16px">
              ${{escapeHtml(test.title)}} · Время: ${{formatDuration(examSession.elapsedSec)}}
            </p>
            ${{examSession.wrongCount > 0 ? `
              <div class="feedback-banner fb-red" style="justify-content:center;margin-bottom:16px">
                Ошибок: ${{examSession.wrongCount}} — все они автоматически добавлены в «Работу над ошибками» (нужно 2 верных подряд).
              </div>
            ` : `
              <div class="feedback-banner fb-green" style="justify-content:center;margin-bottom:16px">
                Идеальный результат — ни одной ошибки!
              </div>
            `}}

            <div style="display:flex;gap:8px;justify-content:center;flex-wrap:wrap;margin-bottom:18px">
              ${{st.mistakes > 0 ? `<button class="btn btn-primary" onclick="startMistakes('${{test.id}}')">Проработать ошибки (${{st.mistakes}})</button>` : ""}}
              <button class="btn btn-dark" onclick="openExamModal('${{test.id}}')">Новый экзамен</button>
              <button class="btn btn-soft" onclick="goHome()">К предметам</button>
            </div>

            <div style="display:flex;gap:8px;justify-content:center;flex-wrap:wrap">
              <button class="btn btn-sm ${{examSession.filter === 'wrong' ? 'btn-dark' : 'btn-soft'}}" onclick="setExamFilter('wrong')">
                Только ошибки (${{examSession.wrongCount}})
              </button>
              <button class="btn btn-sm ${{examSession.filter === 'all' ? 'btn-dark' : 'btn-soft'}}" onclick="setExamFilter('all')">
                Все вопросы (${{total}})
              </button>
            </div>

            <div class="review-list">
              ${{reviewHtml || '<p style="text-align:center;color:var(--text-muted)">В этом фильтре вопросов нет.</p>'}}
            </div>
          </div>
        </div>
      `;
    }}

    function renderModal() {{
      if (!modal) return "";
      const test = getTestById(modal.testId);
      if (modal.type === "exam_setup") {{
        const options = [20, 30, 40, test.questions.length].filter((v, i, a) => v <= test.questions.length && a.indexOf(v) === i);
        const pills = options.map((n) => `
          <button class="choice-pill ${{modal.examCount === n ? 'active' : ''}}" onclick="setExamCount(${{n}})">
            ${{n === test.questions.length ? "Все (" + n + ")" : n + " вопросов"}}
          </button>
        `).join("");

        return `
          <div class="modal-backdrop" onclick="if(event.target===this){{modal=null;render();}}">
            <div class="modal-box">
              <h3 class="modal-title">Пробный экзамен</h3>
              <p class="modal-desc">${{escapeHtml(test.title)}}. Случайные вопросы без подсказок до конца, ошибки автоматически попадут в «Работу над ошибками».</p>
              <div class="choice-pills">${{pills}}</div>
              <div style="display:flex;gap:8px;justify-content:flex-end">
                <button class="btn btn-soft" onclick="modal=null;render()">Отмена</button>
                <button class="btn btn-primary" onclick="launchExam('${{test.id}}', ${{modal.examCount}})">Начать экзамен</button>
              </div>
            </div>
          </div>
        `;
      }}

      if (modal.type === "reset") {{
        return `
          <div class="modal-backdrop" onclick="if(event.target===this){{modal=null;render();}}">
            <div class="modal-box">
              <h3 class="modal-title">Сбросить прогресс?</h3>
              <p class="modal-desc">${{escapeHtml(test.title)}}. Выберите, что именно очистить:</p>
              <div style="display:flex;flex-direction:column;gap:8px">
                <button class="btn btn-soft" onclick="resetSubjectProgress('${{test.id}}', false)">Сбросить только ответы (ошибки оставить)</button>
                <button class="btn btn-danger-soft" onclick="resetSubjectProgress('${{test.id}}', true)">Сбросить всё вместе со списком ошибок</button>
                <button class="btn btn-dark" onclick="modal=null;render()">Отмена</button>
              </div>
            </div>
          </div>
        `;
      }}
      return "";
    }}

    // Вспомогательные UI-обработчики
    function toggleNavGrid() {{ showNavGrid = !showNavGrid; render(); }}
    function jumpStudy(idx) {{
      const sub = getSubjectState(activeTestId);
      sub.currentIndex = idx;
      saveState();
      render();
    }}
    function stepStudy(delta) {{
      const test = getTestById(activeTestId);
      const sub = getSubjectState(activeTestId);
      const next = sub.currentIndex + delta;
      if (next >= 0 && next < test.questions.length) {{
        sub.currentIndex = next;
        saveState();
        render();
      }}
    }}
    function jumpFirstUnanswered() {{
      const test = getTestById(activeTestId);
      const sub = getSubjectState(activeTestId);
      const idx = test.questions.findIndex((q) => !Object.prototype.hasOwnProperty.call(sub.answers, q.id));
      if (idx !== -1) {{
        sub.currentIndex = idx;
        saveState();
        render();
      }} else {{
        alert("Все вопросы в этом предмете уже пройдены!");
      }}
    }}
    function openResetModal(testId) {{
      modal = {{ type: "reset", testId }};
      render();
    }}
    function nextMistakeStep() {{
      if (mistakeSession.idx < mistakeSession.queue.length - 1) {{
        mistakeSession.idx++;
        render();
      }} else {{
        view = "mistakes_done";
        render();
      }}
    }}
    function setExamCount(n) {{ modal.examCount = n; render(); }}
    function jumpExam(idx) {{ examSession.idx = idx; render(); }}
    function stepExam(delta) {{
      const next = examSession.idx + delta;
      if (next >= 0 && next < examSession.questions.length) {{
        examSession.idx = next;
        render();
      }}
    }}
    function confirmFinishExam() {{
      const answered = Object.keys(examSession.answers).length;
      const total = examSession.questions.length;
      if (answered < total) {{
        if (!confirm(`Вы ответили на ${{answered}} из ${{total}} вопросов. Неотвеченные засчитаются как ошибки. Завершить?`)) {{
          return;
        }}
      }}
      finishExam();
    }}
    function setExamFilter(f) {{ examSession.filter = f; render(); }}

    function render() {{
      const root = document.getElementById("app");
      let html = "";
      if (view === "home") html = renderHome();
      else if (view === "study") html = renderStudy();
      else if (view === "mistakes") html = renderMistakes();
      else if (view === "mistakes_done") html = renderMistakesDone();
      else if (view === "exam") html = renderExam();
      else if (view === "exam_done") html = renderExamDone();
      root.innerHTML = html + renderModal();
    }}

    // Регистрация Service Worker (только по HTTP/HTTPS, чтобы на file:// на Windows не было ошибок)
    if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost" || location.hostname === "127.0.0.1")) {{
      window.addEventListener("load", () => {{
        navigator.serviceWorker.register("./sw.js").catch(() => {{}});
      }});
    }}

    render();
  </script>
</body>
</html>
"""


def main():
    if not TESTS_DIR.exists():
        TESTS_DIR.mkdir(parents=True)
        print(f"Создана папка {TESTS_DIR}. Положите туда .xlsx файлы и запустите скрипт снова.")
        sys.exit(0)

    xlsx_files = sorted(
        [p for p in TESTS_DIR.glob("*.xlsx") if not p.name.startswith("~$")],
        key=lambda p: unicodedata.normalize("NFC", p.name).lower(),
    )

    if not xlsx_files:
        print(f"В папке {TESTS_DIR} не найдено .xlsx файлов.")
        sys.exit(1)

    tests_data = []
    total_q = 0
    for idx, filepath in enumerate(xlsx_files):
        parsed = parse_xlsx(filepath, idx)
        tests_data.append(parsed)
        total_q += parsed["count"]
        print(f"  [OK] {parsed['title']} — {parsed['count']} вопросов (пропущено: {parsed['skipped']})")

    build_stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    sw_version = datetime.now().strftime("%Y%m%d%H%M%S")

    (BASE_DIR / "icon.svg").write_text(generate_icon_svg(), encoding="utf-8", newline="\n")
    (BASE_DIR / "manifest.json").write_text(generate_manifest(), encoding="utf-8", newline="\n")
    (BASE_DIR / "sw.js").write_text(generate_sw(sw_version), encoding="utf-8", newline="\n")
    (BASE_DIR / "index.html").write_text(generate_html(tests_data, build_stamp), encoding="utf-8", newline="\n")

    print("\nСборка завершена успешно!")
    print(f"Всего тестов: {len(tests_data)} | Всего вопросов: {total_q}")
    print(f"Файлы готовы в: {BASE_DIR}")


if __name__ == "__main__":
    main()
