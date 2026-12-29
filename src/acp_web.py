"""Dört bileşenli yerel web arayüzü (Python stdlib http.server + SSE)."""
import csv
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import queue
import sys
import threading
import uuid

from src.acp_cekirdek import ACPError, load_chain_config, terminal_text, trace_input
from src.acp_zincir import build_cost_template_csv, normalize_cost_csv_text, run_chain

EYLEM_ETIKETLERI = {
    "fiyati_artir": "Artır",
    "fiyati_koru": "Koru",
    "kampanya_test_et": "Düşür",
    "veri_topla": "Veri Topla",
}


def _to_number(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).strip())
    except (ValueError, TypeError):
        return None


def build_decision_rows(ajan2_cikti, nihai_rapor=None, fiyat_satirlari=None):
    """Ajan 2/3 çıktılarından 3 yönlü karar ve yan yana fiyat tablosu satırlarını üret."""
    a2_items = ajan2_cikti.get("urunler", []) if isinstance(ajan2_cikti, dict) else []
    if not isinstance(a2_items, list):
        a2_items = []
    fiyat_map = {}
    for row in (fiyat_satirlari or []):
        if isinstance(row, dict) and row.get("urun"):
            fiyat_map[str(row["urun"])] = row
    rapor_map = {}
    rapor_items = nihai_rapor.get("urunler", []) if isinstance(nihai_rapor, dict) else []
    if isinstance(rapor_items, list):
        for item in rapor_items:
            if isinstance(item, dict) and item.get("urun"):
                rapor_map[str(item["urun"])] = item

    rows = []
    if a2_items:
        for item in a2_items:
            if not isinstance(item, dict) or not item.get("urun"):
                continue
            urun = str(item["urun"])
            oneri = item.get("oneri") if isinstance(item.get("oneri"), dict) else {}
            eylem = str(oneri.get("eylem") or "veri_topla")
            etiket = EYLEM_ETIKETLERI.get(eylem, eylem)
            mevcut = _to_number(item.get("bizim_liste_fiyati"))
            medyan = _to_number(item.get("rakip_medyan_fiyati"))
            fark = _to_number(item.get("fiyat_farki_yuzde"))
            rapor_item = rapor_map.get(urun) or {}
            fiyat_item = fiyat_map.get(urun) or {}
            onerilen = _to_number(rapor_item.get("onerilen_fiyat_tl"))
            if onerilen is None:
                onerilen = _to_number(fiyat_item.get("onerilen_fiyat_tl"))
            if onerilen is None:
                if eylem == "fiyati_koru":
                    onerilen = mevcut
                elif eylem in ("fiyati_artir", "kampanya_test_et"):
                    onerilen = medyan
            maliyet = _to_number(rapor_item.get("birim_maliyet_tl"))
            kar = _to_number(rapor_item.get("birim_kar_tl")) if maliyet is not None else None
            boy = rapor_item["karsilastirilan_boy"] if "karsilastirilan_boy" in rapor_item else item.get("boy")
            rakip_sayisi = (
                rapor_item["karsilastirilan_rakip_sayisi"]
                if "karsilastirilan_rakip_sayisi" in rapor_item
                else item.get("kullanilan_rakip_sayisi")
            )
            denenen_fiyatlar = rapor_item.get("denenen_fiyatlar_tl")
            if not isinstance(denenen_fiyatlar, list):
                denenen_fiyatlar = None
            gerekce = str(oneri.get("gerekce") or rapor_item.get("gerekce") or "")
            rows.append({
                "urun": urun,
                "eylem": eylem,
                "karar_etiketi": etiket,
                "karsilastirilan_boy": boy,
                "karsilastirilan_rakip_sayisi": rakip_sayisi,
                "mevcut_fiyat_tl": mevcut,
                "onerilen_fiyat_tl": onerilen,
                "denenen_fiyatlar_tl": denenen_fiyatlar,
                "rakip_medyan_tl": medyan,
                "fiyat_farki_yuzde": fark,
                "birim_maliyet_tl": maliyet,
                "birim_kar_tl": kar,
                "denetim_karari": rapor_item.get("karar"),
                "gerekce": gerekce,
            })
        return rows

    # Ajan 2 özetinde ürün listesi yoksa (ör. minimal mock test) nihai rapor satırlarını göster.
    for urun, rapor_item in rapor_map.items():
        eylem = str(rapor_item.get("eylem") or "fiyati_koru")
        maliyet = _to_number(rapor_item.get("birim_maliyet_tl"))
        rows.append({
            "urun": urun,
            "eylem": eylem,
            "karar_etiketi": EYLEM_ETIKETLERI.get(eylem, eylem),
            "karsilastirilan_boy": rapor_item.get("karsilastirilan_boy"),
            "karsilastirilan_rakip_sayisi": rapor_item.get("karsilastirilan_rakip_sayisi"),
            "mevcut_fiyat_tl": _to_number(rapor_item.get("mevcut_fiyat_tl")),
            "onerilen_fiyat_tl": _to_number(rapor_item.get("onerilen_fiyat_tl")),
            "denenen_fiyatlar_tl": rapor_item.get("denenen_fiyatlar_tl") if isinstance(rapor_item.get("denenen_fiyatlar_tl"), list) else None,
            "rakip_medyan_tl": _to_number(rapor_item.get("rakip_medyan_tl")),
            "fiyat_farki_yuzde": _to_number(rapor_item.get("fiyat_farki_yuzde")),
            "birim_maliyet_tl": maliyet,
            "birim_kar_tl": _to_number(rapor_item.get("birim_kar_tl")) if maliyet is not None else None,
            "denetim_karari": rapor_item.get("karar"),
            "gerekce": str(rapor_item.get("gerekce") or ""),
        })
    return rows

HTML_PAGE = """<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sepetix Analitik · ACP Zincir Arayüzü</title>
<style>
  :root { --bg: #0f172a; --card: #1e293b; --muted: #94a3b8; --text: #f8fafc; --accent: #38bdf8; --ok: #22c55e; --warn: #f59e0b; --err: #ef4444; --border: #334155; }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: var(--bg); color: var(--text); padding: 20px; }
  .wrap { max-width: 1020px; margin: 0 auto; display: grid; gap: 16px; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px; }
  h1 { margin: 0 0 4px; font-size: 20px; }
  h2 { margin: 0 0 10px; font-size: 15px; color: var(--accent); text-transform: uppercase; letter-spacing: .04em; }
  .muted { color: var(--muted); font-size: 13px; }
  .row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
  textarea, select, button { font: inherit; border-radius: 8px; border: 1px solid var(--border); background: #0b1220; color: var(--text); padding: 10px 12px; }
  textarea { width: 100%; min-height: 70px; resize: vertical; }
  button { cursor: pointer; font-weight: 600; background: var(--accent); color: #082f49; border: none; }
  button:disabled { opacity: .5; cursor: not-allowed; }
  button.ok { background: var(--ok); color: #052e16; }
  button.err { background: var(--err); color: #fff; }
  button.sec { background: #334155; color: var(--text); }
  .steps { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
  .step { border: 1px solid var(--border); border-radius: 8px; padding: 10px; background: #0b1220; }
  .step.active { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }
  .step.done { border-color: var(--ok); }
  .logbox { background: #020617; border: 1px solid var(--border); border-radius: 8px; padding: 12px; height: 220px; overflow: auto; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; white-space: pre-wrap; }
  .perm { border: 2px solid var(--warn); background: #1c1917; }
  .badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 12px; font-weight: 600; background: #334155; }
  .badge.onay { background: #14532d; color: #bbf7d0; }
  .badge.red, .badge.red_ust_sinir, .badge.hata { background: #7f1d1d; color: #fecaca; }
  .badge.beklemede { background: #78350f; color: #fde68a; }
  .badge.fiyati_artir { background: #065f46; color: #a7f3d0; }
  .badge.fiyati_koru { background: #1e3a5f; color: #bae6fd; }
  .badge.kampanya_test_et { background: #7c2d12; color: #fed7aa; }
  .badge.veri_topla { background: #334155; color: #cbd5e1; }
  .table-wrap { overflow-x: auto; margin-top: 10px; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }
  th { color: var(--muted); font-weight: 600; background: #0b1220; white-space: nowrap; }
  .num { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
  a.btn-link { display: inline-block; text-decoration: none; font-weight: 600; padding: 8px 12px; border-radius: 8px; background: #334155; color: var(--text); font-size: 13px; }
  input[type="file"] { font-size: 13px; color: var(--muted); }
  .hidden { display: none; }
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <h1>Sepetix Analitik · Zed ACP Zinciri</h1>
    <div class="muted" id="subtitle">Ajan 1 → Ajan 2 → Ajan 3 · Geri gönderme ve birleşik oturum kaydı</div>
  </div>

  <div class="card">
    <h2>1. İş Girişi ve Zed ACP Aracı</h2>
    <div style="display:grid; gap:10px;">
      <textarea id="gorev" placeholder="Görev girin (ör. Gratis ve IKEA verilerini topla, analiz et ve denetle)"></textarea>
      <div class="row">
        <label class="muted" for="ajanSelect">ACP Aracı:</label>
        <select id="ajanSelect"></select>
        <button id="startBtn">Zinciri Başlat</button>
        <span class="badge" id="runStateBadge">hazır</span>
      </div>
      <div class="row" style="border-top:1px solid var(--border); padding-top:10px;">
        <label class="muted" for="maliyetFile">Maliyet CSV (isteğe bağlı):</label>
        <input type="file" id="maliyetFile" accept=".csv,text/csv">
        <button type="button" class="sec" id="maliyetClearBtn" style="padding:6px 10px; font-size:12px;">Temizle</button>
        <a class="btn-link" id="maliyetTemplateLink" href="/api/maliyet-sablonu" download="maliyet-sablonu.csv">Boş Maliyet Şablonu İndir</a>
      </div>
      <div class="muted" id="maliyetStatus">Maliyet dosyası seçilmedi (kârlılık denetlenmez).</div>
    </div>
  </div>

  <div class="card">
    <h2>2. Canlı İlerleme</h2>
    <div class="row" style="margin-bottom:10px;">
      <span class="muted" id="turnInfo">Tur: - · Geri gönderme: 0</span>
    </div>
    <div class="steps" style="margin-bottom:12px;">
      <div class="step" id="step-ajan1"><strong>Ajan 1</strong><div class="muted">Toplama</div></div>
      <div class="step" id="step-ajan2"><strong>Ajan 2</strong><div class="muted">Analiz</div></div>
      <div class="step" id="step-ajan3"><strong>Ajan 3</strong><div class="muted">Denetim</div></div>
    </div>
    <div class="logbox" id="streamBox"></div>
  </div>

  <div class="card perm hidden" id="permCard">
    <h2>3. İzin Onay Ekranı</h2>
    <div id="permTitle" style="font-weight:600; margin-bottom:6px;"></div>
    <div class="logbox" id="permDetail" style="height:90px; margin-bottom:10px;"></div>
    <div class="row" id="permButtons"></div>
  </div>

  <div class="card">
    <h2>4. Son Sonuç ve Birleşik Oturum Kaydı</h2>
    <div id="resultSummary" class="muted">Henüz bir koşu tamamlanmadı.</div>
    <div id="decisionSummary" class="row" style="margin-top:8px;"></div>
    <div class="table-wrap hidden" id="decisionTableWrap">
      <table id="decisionTable">
        <thead>
          <tr>
            <th>Ürün</th>
            <th>Karar</th>
            <th>Boy / Rakip</th>
            <th class="num">Mevcut Fiyat</th>
            <th class="num">Önerilen Fiyat</th>
            <th class="num">Rakip Ortancası</th>
            <th class="num">Fark</th>
            <th>Maliyet / Kâr</th>
            <th>Gerekçe</th>
          </tr>
        </thead>
        <tbody id="decisionTableBody"></tbody>
      </table>
    </div>
    <pre class="logbox" id="resultReport" style="height:130px; margin-top:10px;"></pre>
    <pre class="logbox" id="resultJson" style="height:170px; margin-top:10px;"></pre>
  </div>
</div>
<script>
const gorevEl = document.getElementById("gorev");
const ajanEl = document.getElementById("ajanSelect");
const startBtn = document.getElementById("startBtn");
const maliyetFile = document.getElementById("maliyetFile");
const maliyetClearBtn = document.getElementById("maliyetClearBtn");
const maliyetStatus = document.getElementById("maliyetStatus");
const badgeEl = document.getElementById("runStateBadge");
const turnEl = document.getElementById("turnInfo");
const streamBox = document.getElementById("streamBox");
const permCard = document.getElementById("permCard");
const permTitle = document.getElementById("permTitle");
const permDetail = document.getElementById("permDetail");
const permButtons = document.getElementById("permButtons");
const resultSummary = document.getElementById("resultSummary");
const decisionSummary = document.getElementById("decisionSummary");
const decisionTableWrap = document.getElementById("decisionTableWrap");
const decisionTableBody = document.getElementById("decisionTableBody");
const resultReport = document.getElementById("resultReport");
const resultJson = document.getElementById("resultJson");

function fmtTl(val) {
  if (typeof val !== "number" || !Number.isFinite(val)) return "-";
  return val.toFixed(2).replace(".", ",") + " TL";
}

function fmtPct(val) {
  if (typeof val !== "number" || !Number.isFinite(val)) return "-";
  const sign = val > 0 ? "+" : "";
  return sign + "%" + val.toFixed(2).replace(".", ",");
}

function renderDecisionTable(rows) {
  decisionSummary.textContent = "";
  decisionTableBody.textContent = "";
  if (!Array.isArray(rows) || rows.length === 0) {
    decisionTableWrap.classList.add("hidden");
    return;
  }
  const counts = { fiyati_artir: 0, fiyati_koru: 0, kampanya_test_et: 0, veri_topla: 0 };
  for (const r of rows) {
    if (Object.prototype.hasOwnProperty.call(counts, r.eylem)) counts[r.eylem] += 1;
    const tr = document.createElement("tr");

    const tdUrun = document.createElement("td");
    tdUrun.textContent = r.urun || "-";
    tr.appendChild(tdUrun);

    const tdKarar = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = "badge " + (r.eylem || "veri_topla");
    badge.textContent = r.karar_etiketi || r.eylem || "-";
    tdKarar.appendChild(badge);
    tr.appendChild(tdKarar);

    const tdBoy = document.createElement("td");
    const boyTxt = r.karsilastirilan_boy ? String(r.karsilastirilan_boy) : "boy yok";
    if (typeof r.karsilastirilan_rakip_sayisi === "number") {
      tdBoy.textContent = boyTxt + " · n=" + r.karsilastirilan_rakip_sayisi;
    } else if (r.karsilastirilan_boy) {
      tdBoy.textContent = boyTxt;
    } else {
      tdBoy.textContent = "-";
      tdBoy.className = "muted";
    }
    tr.appendChild(tdBoy);

    const tdMevcut = document.createElement("td");
    tdMevcut.className = "num";
    tdMevcut.textContent = fmtTl(r.mevcut_fiyat_tl);
    tr.appendChild(tdMevcut);

    const tdOnerilen = document.createElement("td");
    tdOnerilen.className = "num";
    tdOnerilen.textContent = fmtTl(r.onerilen_fiyat_tl);
    if (Array.isArray(r.denenen_fiyatlar_tl) && r.denenen_fiyatlar_tl.length > 0) {
      const hist = document.createElement("div");
      hist.className = "muted";
      hist.style.fontSize = "11px";
      hist.textContent = "Denenen: " + r.denenen_fiyatlar_tl.map(fmtTl).join(" → ");
      tdOnerilen.appendChild(hist);
    }
    tr.appendChild(tdOnerilen);

    const tdMedyan = document.createElement("td");
    tdMedyan.className = "num";
    tdMedyan.textContent = fmtTl(r.rakip_medyan_tl);
    tr.appendChild(tdMedyan);

    const tdFark = document.createElement("td");
    tdFark.className = "num";
    tdFark.textContent = fmtPct(r.fiyat_farki_yuzde);
    tr.appendChild(tdFark);

    const tdMaliyet = document.createElement("td");
    if (typeof r.birim_maliyet_tl === "number" && Number.isFinite(r.birim_maliyet_tl)) {
      tdMaliyet.textContent = fmtTl(r.birim_maliyet_tl) +
        (typeof r.birim_kar_tl === "number" ? " / Kâr: " + fmtTl(r.birim_kar_tl) : "");
    } else {
      tdMaliyet.textContent = "Maliyet girilmedi";
      tdMaliyet.className = "muted";
    }
    tr.appendChild(tdMaliyet);

    const tdGerekce = document.createElement("td");
    tdGerekce.textContent = r.gerekce || "";
    tr.appendChild(tdGerekce);

    decisionTableBody.appendChild(tr);
  }
  const labels = [
    ["fiyati_artir", "Artır"],
    ["fiyati_koru", "Koru"],
    ["kampanya_test_et", "Düşür"],
    ["veri_topla", "Veri Topla"],
  ];
  for (const [key, label] of labels) {
    const b = document.createElement("span");
    b.className = "badge " + key;
    b.textContent = label + ": " + counts[key];
    decisionSummary.appendChild(b);
  }
  decisionTableWrap.classList.remove("hidden");
}

maliyetFile.onchange = () => {
  const f = maliyetFile.files && maliyetFile.files[0];
  maliyetStatus.textContent = f
    ? "Seçilen maliyet dosyası: " + f.name
    : "Maliyet dosyası seçilmedi (kârlılık denetlenmez).";
};
maliyetClearBtn.onclick = () => {
  maliyetFile.value = "";
  maliyetStatus.textContent = "Maliyet dosyası seçilmedi (kârlılık denetlenmez).";
};

function appendLog(line) {
  streamBox.textContent += line;
  streamBox.scrollTop = streamBox.scrollHeight;
}

function renderState(st) {
  badgeEl.textContent = st.durum || "hazır";
  badgeEl.className = "badge " + (st.durum || "");
  startBtn.disabled = st.durum === "calisiyor";
  turnEl.textContent = "Adım: " + (st.adim || 0) + " · Aktif rol: " + (st.aktif_rol || "-") +
    " · Geri gönderme: " + (st.geri_gonderme || 0) + "/" + (st.max_geri_gonderme ?? 2);

  for (const r of ["ajan1", "ajan2", "ajan3"]) {
    const el = document.getElementById("step-" + r);
    el.classList.remove("active", "done");
    if (st.aktif_rol === r && st.durum === "calisiyor") el.classList.add("active");
    else if ((st.tamamlanan_roller || []).includes(r)) el.classList.add("done");
  }

  if (st.bekleyen_izin) {
    const p = st.bekleyen_izin;
    permCard.classList.remove("hidden");
    permTitle.textContent = "[" + (p.rol || "") + "] " + (p.baslik || "İzin isteği");
    permDetail.textContent = JSON.stringify(p.ayrinti || {}, null, 2);
    permButtons.textContent = "";
    const labels = { allow_once: "Bir kez izin ver", reject_once: "Bir kez reddet" };
    for (const opt of p.secenekler || []) {
      const btn = document.createElement("button");
      btn.textContent = labels[opt.kind] || opt.kind;
      btn.className = opt.kind === "allow_once" ? "ok" : "err";
      btn.onclick = () => sendPermission(p.istek_id, opt.optionId);
      permButtons.appendChild(btn);
    }
    const cancelBtn = document.createElement("button");
    cancelBtn.textContent = "İptal";
    cancelBtn.className = "sec";
    cancelBtn.onclick = () => sendPermission(p.istek_id, null);
    permButtons.appendChild(cancelBtn);
  } else {
    permCard.classList.add("hidden");
  }

  if (st.ozet) {
    const maliyetTxt = st.ozet.maliyet_dosyasi ? " · Maliyet: " + (st.maliyet_dosya_adi || st.ozet.maliyet_dosyasi) : " · Maliyet: girilmedi";
    resultSummary.textContent = "Durum: " + st.ozet.durum + " · Oturum: " + st.ozet.oturum_klasoru +
      " · Geri gönderme: " + st.ozet.geri_gonderme_sayisi + maliyetTxt;
    renderDecisionTable(st.karar_tablosu || []);
    if (st.nihai_rapor) {
      resultReport.textContent = JSON.stringify(st.nihai_rapor, null, 2);
    } else if (st.ara_rapor) {
      resultReport.textContent = JSON.stringify(st.ara_rapor, null, 2);
    } else if (st.ozet.son_zarf) {
      resultReport.textContent = JSON.stringify(st.ozet.son_zarf, null, 2);
    }
    resultJson.textContent = JSON.stringify(st.ozet, null, 2);
  } else if (st.durum === "hata" || st.hata) {
    resultSummary.textContent = "Hata: " + (st.hata || "Zincir hatayla durdu.");
    renderDecisionTable([]);
    resultReport.textContent = "";
    resultJson.textContent = JSON.stringify({ durum: st.durum, hata: st.hata }, null, 2);
  } else {
    renderDecisionTable(st.karar_tablosu || []);
  }
}

async function sendPermission(istekId, optionId) {
  for (const btn of permButtons.querySelectorAll("button")) btn.disabled = true;
  const res = await fetch("/api/permission", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ istek_id: istekId, option_id: optionId })
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    appendLog("\\n[İzin hatası] " + (err.hata || res.status) + "\\n");
    for (const btn of permButtons.querySelectorAll("button")) btn.disabled = false;
  }
}

async function loadInitial() {
  const cfg = await (await fetch("/api/config")).json();
  ajanEl.textContent = "";
  for (const name of cfg.ajanlar || []) {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name;
    if (name === cfg.ajan) opt.selected = true;
    ajanEl.appendChild(opt);
  }
  const st = await (await fetch("/api/state")).json();
  renderState(st);
  const src = new EventSource("/api/events");
  src.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.tur === "durum") renderState(msg.veri);
    else if (msg.tur === "metin") appendLog(msg.veri);
    else if (msg.tur === "log") appendLog("\\n" + msg.veri + "\\n");
  };
  src.onerror = () => {
    appendLog("\\n[Bağlantı uyarısı] Olay akışı kesildi, yeniden bağlanılıyor...\\n");
  };
}

startBtn.onclick = async () => {
  const gorev = gorevEl.value.trim();
  if (!gorev) { alert("Lütfen bir görev girin."); return; }
  startBtn.disabled = true;
  streamBox.textContent = "";
  renderDecisionTable([]);
  resultReport.textContent = "";
  resultJson.textContent = "";
  resultSummary.textContent = "Çalışıyor...";
  const payload = { gorev, ajan: ajanEl.value };
  const f = maliyetFile.files && maliyetFile.files[0];
  if (f) {
    payload.maliyet_dosya_adi = f.name;
    payload.maliyet_csv = await f.text();
  }
  const res = await fetch("/api/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    startBtn.disabled = false;
    resultSummary.textContent = "Başlatılamadı: " + (err.hata || res.status);
    alert(err.hata || "Başlatılamadı");
  }
};

loadInitial();
</script>
</body>
</html>
"""


class ChainSessionManager:
    """Web arayüzü ve SSE istemcileri için iş parçacığı güvenli oturum yöneticisi."""

    def __init__(self, config_path, cwd, spawn_agent=None):
        self.config_path = Path(config_path)
        self.cwd = Path(cwd).resolve()
        self.spawn_agent = spawn_agent
        self._lock = threading.Lock()
        self._subscribers = []
        self._pending_event = None
        self._pending_selection = None
        self._pending_id = None
        self._state = {
            "durum": "hazir",
            "adim": 0,
            "aktif_rol": None,
            "geri_gonderme": 0,
            "max_geri_gonderme": 2,
            "tamamlanan_roller": [],
            "bekleyen_izin": None,
            "maliyet_dosya_adi": None,
            "ajan2_cikti": None,
            "karar_tablosu": [],
            "ozet": None,
            "nihai_rapor": None,
            "ara_rapor": None,
            "hata": None,
        }

    def snapshot(self):
        with self._lock:
            return json.loads(json.dumps(self._state, ensure_ascii=False))

    def subscribe(self):
        q = queue.Queue(maxsize=256)
        with self._lock:
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q):
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def _broadcast(self, kind, payload):
        with self._lock:
            subs = list(self._subscribers)
        msg = json.dumps({"tur": kind, "veri": payload}, ensure_ascii=False)
        for q in subs:
            try:
                q.put_nowait(msg)
            except queue.Full:
                if kind == "durum":
                    try:
                        q.get_nowait()
                        q.put_nowait(msg)
                    except (queue.Empty, queue.Full):
                        continue
                continue

    def start(self, gorev, ajan=None, maliyet_csv_icerik=None, maliyet_dosya_adi=None):
        try:
            config = load_chain_config(self.config_path, selected_agent=ajan)
            normalized_cost = None
            if maliyet_csv_icerik is not None and str(maliyet_csv_icerik).strip():
                normalized_cost = normalize_cost_csv_text(str(maliyet_csv_icerik))
        except ACPError as err:
            return False, str(err), HTTPStatus.BAD_REQUEST

        with self._lock:
            if self._state["durum"] == "calisiyor":
                return False, "Zaten çalışan bir zincir oturumu var.", HTTPStatus.CONFLICT
            self._state = {
                "durum": "calisiyor",
                "adim": 0,
                "aktif_rol": "ajan1",
                "geri_gonderme": 0,
                "max_geri_gonderme": config["max_geri_gonderme"],
                "tamamlanan_roller": [],
                "bekleyen_izin": None,
                "maliyet_dosya_adi": maliyet_dosya_adi if normalized_cost is not None else None,
                "ajan2_cikti": None,
                "karar_tablosu": [],
                "ozet": None,
                "nihai_rapor": None,
                "ara_rapor": None,
                "hata": None,
            }
        self._broadcast("durum", self.snapshot())
        t = threading.Thread(
            target=self._run_worker,
            args=(config, gorev, normalized_cost),
            daemon=True,
        )
        t.start()
        return True, "baslatildi", HTTPStatus.ACCEPTED

    def _permission_callback(self, tool, options, timeout):
        if not options or timeout <= 0:
            return None
        req_id = uuid.uuid4().hex[:12]
        waiter = threading.Event()
        title = terminal_text(str(tool.get("title", "Araç isteği")))
        detail = {}
        if isinstance(tool.get("rawInput"), dict) and tool["rawInput"]:
            detail = {
                str(k): terminal_text(str(v))[:500]
                for k, v in tool["rawInput"].items()
            }
        if not detail:
            detail = trace_input(tool)
        with self._lock:
            self._pending_id = req_id
            self._pending_event = waiter
            self._pending_selection = None
            aktif_rol = self._state["aktif_rol"]
            self._state["bekleyen_izin"] = {
                "istek_id": req_id,
                "rol": aktif_rol,
                "baslik": title,
                "ayrinti": detail,
                "secenekler": [{"kind": o["kind"], "optionId": o["optionId"]} for o in options],
            }
        self._broadcast("durum", self.snapshot())
        self._broadcast("log", f"[İzin isteği · {aktif_rol}] {title}")
        waiter.wait(timeout=max(0.0, timeout))
        with self._lock:
            selected = self._pending_selection
            valid_ids = {o["optionId"] for o in options}
            if selected not in valid_ids:
                selected = None
            self._pending_id = None
            self._pending_event = None
            self._pending_selection = None
            self._state["bekleyen_izin"] = None
        self._broadcast("durum", self.snapshot())
        return selected

    def resolve_permission(self, request_id, option_id):
        with self._lock:
            if not self._pending_event or self._pending_id != request_id:
                return False, "Bekleyen eşleşen izin isteği yok."
            allowed = {o["optionId"] for o in (self._state["bekleyen_izin"] or {}).get("secenekler", [])}
            if option_id is not None and option_id not in allowed:
                return False, "Geçersiz izin seçeneği."
            self._pending_selection = option_id
            self._pending_event.set()
            return True, "ok"

    def _on_chain_event(self, ev):
        olay = ev.get("olay")
        if olay == "metin_parcasi":
            self._broadcast("metin", ev.get("metin", ""))
            return
        if olay == "arac_durumu":
            self._broadcast("log", f"[Araç {ev.get('sira')}] {ev.get('etiket', 'araç')} · {ev.get('durum', '')}")
            return
        changed = False
        log_line = None
        with self._lock:
            if olay == "ajan_basladi":
                self._state["adim"] = ev.get("adim", self._state["adim"])
                self._state["aktif_rol"] = ev.get("rol")
                self._state["geri_gonderme"] = max(0, (ev.get("tur", 1) or 1) - 1)
                changed = True
                log_line = f"=== Adım {ev.get('adim')} · {ev.get('rol')} (Tur {ev.get('tur')}) ==="
            elif olay == "ajan_tamamlandi":
                rol = ev.get("rol")
                if rol and rol not in self._state["tamamlanan_roller"]:
                    self._state["tamamlanan_roller"].append(rol)
                changed = True
            elif olay == "geri_gonderme":
                hedef = ev.get("hedef")
                reset_map = {
                    "ajan1": {"ajan1", "ajan2", "ajan3"},
                    "ajan2": {"ajan2", "ajan3"},
                    "ajan3": {"ajan3"},
                }
                temizle = reset_map.get(hedef, set())
                self._state["tamamlanan_roller"] = [
                    r for r in self._state["tamamlanan_roller"] if r not in temizle
                ]
                changed = True
                log_line = f"[Geri gönderme] {ev.get('kaynak')} → {hedef}: {ev.get('gerekce')}"
        if log_line:
            self._broadcast("log", log_line)
        if changed:
            self._broadcast("durum", self.snapshot())

    def _run_worker(self, config, gorev, maliyet_csv_icerik=None):
        try:
            ozet = run_chain(
                cwd=self.cwd,
                config=config,
                gorev=gorev,
                permission=self._permission_callback,
                on_event=self._on_chain_event,
                stream_stdout=False,
                spawn_agent=self.spawn_agent,
                maliyet_csv_icerik=maliyet_csv_icerik,
            )
            nihai_rapor = None
            nihai_yolu = ozet.get("nihai_rapor_yolu")
            if nihai_yolu:
                try:
                    nihai_rapor = json.loads((self.cwd / nihai_yolu).read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    nihai_rapor = None
            ara_rapor = None
            ara_yolu = ozet.get("ara_rapor_yolu")
            if ara_yolu:
                try:
                    ara_rapor = json.loads((self.cwd / ara_yolu).read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    ara_rapor = None
            ajan2_cikti = None
            a2_yolu = ozet.get("ajan2_cikti_yolu")
            if a2_yolu:
                try:
                    ajan2_cikti = json.loads((self.cwd / a2_yolu).read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    ajan2_cikti = None
            fiyat_satirlari = []
            fiyat_yolu = ozet.get("ajan2_fiyat_yolu")
            if fiyat_yolu:
                try:
                    with open(self.cwd / fiyat_yolu, encoding="utf-8", newline="") as fh:
                        fiyat_satirlari = list(csv.DictReader(fh))
                except (OSError, UnicodeDecodeError, csv.Error):
                    fiyat_satirlari = []
            karar_tablosu = build_decision_rows(ajan2_cikti, nihai_rapor, fiyat_satirlari)
            with self._lock:
                self._state["durum"] = ozet["durum"]
                self._state["ozet"] = ozet
                self._state["ajan2_cikti"] = ajan2_cikti
                self._state["karar_tablosu"] = karar_tablosu
                self._state["nihai_rapor"] = nihai_rapor
                self._state["ara_rapor"] = ara_rapor
                self._state["geri_gonderme"] = ozet["geri_gonderme_sayisi"]
                self._state["bekleyen_izin"] = None
        except Exception as err:
            with self._lock:
                self._state["durum"] = "hata"
                self._state["hata"] = str(err)
                self._state["bekleyen_izin"] = None
            self._broadcast("log", f"[Hata] {err}")
        self._broadcast("durum", self.snapshot())


def create_web_server(config_path, cwd, host="127.0.0.1", port=8765, spawn_agent=None):
    manager = ChainSessionManager(config_path, cwd, spawn_agent=spawn_agent)
    stop_event = threading.Event()
    allowed_hosts = {"127.0.0.1", "localhost", host}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format, *args):
            return

        def _is_local_request(self):
            host_hdr = (self.headers.get("Host") or "").split(":", 1)[0].strip().lower()
            if host_hdr and host_hdr not in allowed_hosts:
                return False
            origin = (self.headers.get("Origin") or "").strip().lower()
            if origin:
                for allowed in allowed_hosts:
                    if origin == f"http://{allowed}" or origin.startswith(f"http://{allowed}:"):
                        return True
                return False
            return True

        def _send_json(self, code, payload):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self):
            ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
            if ctype != "application/json":
                return "bad_ctype", None
            try:
                length = int(self.headers.get("Content-Length", "0") or 0)
            except ValueError:
                return "bad_json", None
            if length <= 0 or length > 1024 * 1024:
                return "bad_json", None
            raw = self.rfile.read(length)
            try:
                return "ok", json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                return "bad_json", None

        def do_GET(self):
            if not self._is_local_request():
                self._send_json(HTTPStatus.FORBIDDEN, {"hata": "Yalnız yerel istekler kabul edilir."})
                return
            path = self.path.split("?", 1)[0]
            if path == "/":
                body = HTML_PAGE.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path == "/api/config":
                try:
                    cfg = load_chain_config(manager.config_path)
                    self._send_json(HTTPStatus.OK, cfg)
                except ACPError as err:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"hata": str(err)})
                return
            if path == "/api/state":
                self._send_json(HTTPStatus.OK, manager.snapshot())
                return
            if path == "/api/maliyet-sablonu":
                body = build_cost_template_csv(manager.cwd).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="maliyet-sablonu.csv"')
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            if path == "/api/events":
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                q = manager.subscribe()
                try:
                    init_msg = json.dumps({"tur": "durum", "veri": manager.snapshot()}, ensure_ascii=False)
                    self.wfile.write(f"data: {init_msg}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    ticks = 0
                    while not stop_event.is_set():
                        try:
                            data = q.get(timeout=1)
                            self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
                            self.wfile.flush()
                            ticks = 0
                        except queue.Empty:
                            ticks += 1
                            if ticks >= 15:
                                self.wfile.write(b": ping\n\n")
                                self.wfile.flush()
                                ticks = 0
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
                finally:
                    manager.unsubscribe(q)
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"hata": "Bulunamadı"})

        def do_POST(self):
            if not self._is_local_request():
                self._send_json(HTTPStatus.FORBIDDEN, {"hata": "Yalnız yerel istekler kabul edilir."})
                return
            path = self.path.split("?", 1)[0]
            if path == "/api/start":
                status_tag, data = self._read_json()
                if status_tag == "bad_ctype":
                    self._send_json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"hata": "Content-Type application/json olmalı."})
                    return
                gorev = (data or {}).get("gorev") if isinstance(data, dict) else None
                if not isinstance(gorev, str) or not gorev.strip():
                    self._send_json(HTTPStatus.BAD_REQUEST, {"hata": "gorev alanı zorunludur."})
                    return
                ajan = data.get("ajan") if isinstance(data.get("ajan"), str) else None
                maliyet_csv = data.get("maliyet_csv")
                if maliyet_csv is not None and not isinstance(maliyet_csv, str):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"hata": "maliyet_csv metin olmalıdır."})
                    return
                maliyet_dosya_adi = data.get("maliyet_dosya_adi")
                if maliyet_dosya_adi is not None and not isinstance(maliyet_dosya_adi, str):
                    maliyet_dosya_adi = None
                ok, msg, status = manager.start(
                    gorev.strip(),
                    ajan=ajan,
                    maliyet_csv_icerik=maliyet_csv,
                    maliyet_dosya_adi=maliyet_dosya_adi,
                )
                self._send_json(status, {"ok": ok, "mesaj": msg} if ok else {"hata": msg})
                return
            if path == "/api/permission":
                status_tag, data = self._read_json()
                if status_tag == "bad_ctype":
                    self._send_json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"hata": "Content-Type application/json olmalı."})
                    return
                if not isinstance(data, dict) or not isinstance(data.get("istek_id"), str):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"hata": "istek_id zorunludur."})
                    return
                ok, msg = manager.resolve_permission(data["istek_id"], data.get("option_id"))
                if not ok:
                    self._send_json(HTTPStatus.NOT_FOUND, {"hata": msg})
                    return
                self._send_json(HTTPStatus.OK, {"ok": True})
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"hata": "Bulunamadı"})

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    server.manager = manager
    server.stop_event = stop_event
    return server


def serve_web(config_path, cwd, host="127.0.0.1", port=8765):
    try:
        load_chain_config(config_path)
    except ACPError as err:
        print(f"Hata: {err}", file=sys.stderr)
        return 1
    server = create_web_server(config_path, cwd, host=host, port=port)
    actual_port = server.server_address[1]
    print(f"Sepetix ACP Web Arayüzü: http://{host}:{actual_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nWeb arayüzü kapatıldı.", flush=True)
        return 0
    finally:
        server.stop_event.set()
        server.server_close()
    return 0
