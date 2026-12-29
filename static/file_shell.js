/* 파일 창(2026-12-01, docs/file-shell.md) — 채팅 오른쪽 #artifactPanel 을 탭 뷰어로 쓴다(Codex 파일 뷰어 꼴).
   탭 줄 · 경로 줄과 도구([변경 요청][맞춤][Present][다운로드][공유][⋯]) · 왼쪽 쪽 썸네일 · 가운데 뷰어 · 오른쪽 '이 채팅의 파일'.
   adapter.js 의 문서 생성 패널(ai365DocOpenPanel · ai365DcPaint) · 지식 원본 미리보기(ai365OpenKnowledgePreview) ·
   로컬 문서 미리보기(ai365OpenLocalPreview)를 감싸 탭 하나로 연다. 그 함수들의 몸체는 그대로 두고(테스트가 소스를 떼어 쓴다)
   전역 이름만 바꿔 끼운다. 리소스 목록 · 탐색 · 리포트는 자기 화면 그대로이고, 그 화면이 열리면 파일 창은 물러난다(탭은 남는다).
   File shell (2026-12-01, docs/file-shell.md): the chat's right-hand #artifactPanel becomes a tabbed viewer (the Codex file-viewer
   shape): a tab strip, a path row with tools ([Request change][Fit][Present][Download][Share][⋯]), page thumbnails on the left,
   the viewer in the middle and "Files in this chat" on the right. It wraps adapter.js's document-generation panel
   (ai365DocOpenPanel, ai365DcPaint), the knowledge-source preview (ai365OpenKnowledgePreview) and the local-document preview
   (ai365OpenLocalPreview) so each opens as a tab. Their bodies stay untouched (tests lift their source); only the global names are
   swapped. The resource list, explore and report keep their own screens; when one opens, the shell steps aside (tabs are kept). */
(function () {
  'use strict';
  if (window.AI365_FS) return;
  var panel = document.getElementById('artifactPanel');
  var body = document.getElementById('artifactBody');
  if (!panel || !body || typeof closeArtifact !== 'function') return;

  /* ── 작은 도구 / small helpers ── */
  function isEn() { try { return typeof ai365CurrentLang === 'function' && ai365CurrentLang() === 'en'; } catch (e) { return false; } }
  function L(ko, en) { return isEn() ? en : ko; }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function say(m) { try { if (typeof toast === 'function') toast(m); } catch (e) { /* noop */ } }
  function g(name) { try { return window[name]; } catch (e) { return undefined; } }
  // adapter 의 최상위 let/const 는 window 속성이 아니다 — 이름으로 읽는다 / adapter top-level let/const are not window properties
  function docPanel() { try { return AI365_DOC_PANEL; } catch (e) { return null; } }
  function setDocPanel(p) { try { AI365_DOC_PANEL = p; } catch (e) { /* noop */ } }
  function docData() { try { return AI365_DOC_DATA; } catch (e) { return {}; } }
  function srcReg() { try { return AI365_SRC_REG; } catch (e) { return {}; } }
  function canvasOf(fmt) { try { return AI365_DOC_CANVAS[fmt] || [1280, 720]; } catch (e) { return [1280, 720]; } }
  function chatKey() { try { return (typeof currentChatId !== 'undefined' && currentChatId) ? String(currentChatId) : '_'; } catch (e) { return '_'; } }

  var LS_KEY = 'ai365_fs_v1';
  function lsGet() { try { return JSON.parse(localStorage.getItem(LS_KEY) || '{}') || {}; } catch (e) { return {}; } }
  function lsSet(o) { try { localStorage.setItem(LS_KEY, JSON.stringify(o)); } catch (e) { /* noop */ } }

  var FMT = {
    pptx: { L: 'P', cls: 'pptx', name: 'PowerPoint' }, pdf: { L: 'F', cls: 'pdf', name: 'PDF' }, docx: { L: 'W', cls: 'docx', name: 'Word' },
    xlsx: { L: 'X', cls: 'xlsx', name: 'Excel' }, mp4: { L: 'M', cls: 'mp4', name: 'MP4' }, image: { L: 'I', cls: 'img', name: 'Image' },
  };
  function fmtOf(name) { var m = /\.([a-z0-9]+)$/i.exec(String(name || '')); var x = m ? m[1].toLowerCase() : ''; return x === 'png' ? 'image' : x; }

  var IC = {
    plus: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
    wide: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/></svg>',
    narrow: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 14h6v6M20 10h-6V4M14 10l7-7M3 21l7-7"/></svg>',
    tree: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="3"/><path d="M15 4v16"/></svg>',
    x: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    chev: '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>',
    edit: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/></svg>',
    play: '<svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor"><path d="M7 4v16l13-8z"/></svg>',
    dl: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v12M6 11l6 6 6-6M5 20h14"/></svg>',
    share: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 15V3M7 8l5-5 5 5"/><path d="M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6"/></svg>',
    more: '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><circle cx="5" cy="12" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="19" cy="12" r="1.8"/></svg>',
    ext: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 4h6v6M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>',
    prev: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 6l-6 6 6 6"/></svg>',
    next: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg>',
    folder: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
    search: '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    reload: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/></svg>',
    lock: '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>',
    globe: '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></svg>',
    info: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16h.01"/></svg>',
    undo: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/></svg>',
    back: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5M11 6l-6 6 6 6"/></svg>',
  };

  /* ── 상태 / state ──
     FS.chats[chatKey] = { tabs: [tab], cur: tabKey }
     tab = { key, kind: 'doc'|'kn'|'local', title, ... }
       doc   : docId, fmt, p (AI365_DOC_PANEL 모양 / the AI365_DOC_PANEL shape), view: 'page'|'code'|'video', zoom
       kn    : doc, page, sid
       local : agentId, docId, page, sid
       web   : url, mode('probe'|'frame'|'reader'|'blank'|'error'), hist, hi, reader, err, direct */
  var pref = (lsGet().ui) || {};
  var FS = { chats: {}, active: false, suppress: false, wide: !!pref.wide, tree: pref.tree !== false, treeNarrow: false, ref: null };
  // 패널이 좁으면(960px 미만) 파일 목록은 겹쳐 여는 서랍이고 기본은 닫힘 / a narrow panel (under 960px) shows the file list as an overlay drawer, closed by default
  function isNarrow() { var w = panel.clientWidth || 0; return w > 0 && w < 960; }
  function treeOn() { return isNarrow() ? FS.treeNarrow : FS.tree; }

  function bag(key) {
    var k = key || chatKey();
    // 새 채팅: 서버 id 가 생기기 전 '_' 에 열린 탭을 그 채팅으로 옮긴다 / a new chat: tabs opened under '_' move to the chat once it has an id
    if (k !== '_' && FS.chats._ && FS.chats._.tabs.length && !FS.chats[k]) { FS.chats[k] = FS.chats._; delete FS.chats._; }
    if (!FS.chats[k]) FS.chats[k] = restoreBag(k) || { tabs: [], cur: null };
    return FS.chats[k];
  }
  function curTab() { var b = bag(); return b.tabs.find(function (t) { return t.key === b.cur; }) || null; }

  /* 탭 기억(브라우저 편의) — 채팅마다 탭 설명만 저장(문서 내용은 다시 불러온다), 최근 40개 채팅
     Tab memory (a browser convenience): per chat, only tab descriptors (contents reload), the 40 most recent chats */
  function descOf(t) {
    if (t.kind === 'doc') return { k: 'doc', id: t.docId, t: t.title, f: t.fmt };
    if (t.kind === 'kn') return { k: 'kn', doc: t.doc, page: t.page };
    if (t.kind === 'local') return { k: 'local', agent: t.agentId, id: t.docId, t: t.title, page: t.page };
    if (t.kind === 'web' && t.url) return { k: 'web', url: t.url, t: t.title };
    return null;
  }
  function persist() {
    var k = chatKey();
    if (k === '_') return;
    var b = FS.chats[k];
    var all = lsGet();
    all.chats = all.chats || {};
    if (!b || !b.tabs.length) delete all.chats[k];
    else {
      var kept = b.tabs.filter(function (t) { return !!descOf(t); });
      all.chats[k] = { tabs: kept.map(descOf), cur: Math.max(0, kept.findIndex(function (t) { return t.key === b.cur; })), ts: Date.now() };
    }
    var keys = Object.keys(all.chats).sort(function (a, c) { return (all.chats[c].ts || 0) - (all.chats[a].ts || 0); });
    keys.slice(40).forEach(function (x) { delete all.chats[x]; });
    lsSet(all);
  }
  function savePref() { var all = lsGet(); all.ui = { wide: FS.wide, tree: FS.tree }; lsSet(all); }
  function restoreBag(k) {
    if (k === '_') return null;
    var s = ((lsGet().chats) || {})[k];
    if (!s || !Array.isArray(s.tabs) || !s.tabs.length) return null;
    var tabs = s.tabs.map(function (d) {
      if (d.k === 'doc' && d.id) return { key: 'doc:' + d.id, kind: 'doc', docId: d.id, title: d.t || '', fmt: d.f || fmtOf(d.t), p: null, view: 'page', zoom: 'fit' };
      if (d.k === 'kn' && d.doc) return { key: 'kn:' + d.doc, kind: 'kn', doc: d.doc, title: d.doc, page: d.page || 1, sid: '' };
      if (d.k === 'local' && d.agent && d.id) return { key: 'lo:' + d.agent + ':' + d.id, kind: 'local', agentId: d.agent, docId: d.id, title: d.t || d.id, page: d.page || 0, sid: '' };
      if (d.k === 'web' && /^https?:\/\//i.test(d.url || '')) return webTab(d.url, d.t);
      return null;
    }).filter(Boolean);
    if (!tabs.length) return null;
    var ci = typeof s.cur === 'number' ? s.cur : tabs.findIndex(function (t) { return t.key === s.cur; });
    return { tabs: tabs, cur: (tabs[ci] || tabs[tabs.length - 1]).key };
  }

  /* ── 문서 탭의 상태 / document-tab state ── */
  function docStatus(t) {
    var p = t.p;
    if (!p) return 'loading';
    if (p.status === 'generating') {
      var d = docData()[p.docId];
      if (d && d.doc && d.doc.status && d.doc.status !== 'generating') p.status = d.doc.status;
    }
    return p.status;
  }
  function pagesOf(t) { return (t.p && t.p.pages ? t.p.pages : []).filter(Boolean); }
  function downloadable(t) { var s = docStatus(t); return s === 'done' || s === 'partial'; }

  /* 지난 문서 불러오기(복원 · 다시 열기) — adapter 의 ai365DocReopen 과 같은 모양
     Load an earlier document (restore or reopen), the same shape as adapter's ai365DocReopen */
  function loadDoc(t) {
    if (t.loading) return;
    var snap = docData()[t.docId];
    if (snap) { fillDoc(t, snap); return; }
    t.loading = true;
    var f = g('ai365Fetch') || function (u) { return fetch(u).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }); };
    f('/api/docgen/' + encodeURIComponent(t.docId)).then(function (d) {
      var s = {
        doc: { id: d.doc.id, format: d.doc.format, filename: d.doc.filename, topic: d.doc.topic, total: d.doc.total, status: d.doc.status },
        pages: (d.pages || []).map(function (pg) {
          return { idx: pg.idx, title: pg.title, html: pg.html, sheet: (pg.data && pg.data.sheet) || null, csv: (pg.data && pg.data.csv) || '' };
        }),
      };
      try { AI365_DOC_DATA[t.docId] = s; } catch (e) { /* noop */ }
      t.loading = false;
      fillDoc(t, s);
      if (FS.active && curTab() === t) { if (t.p) setDocPanel(t.p); renderAll(); }
    }).catch(function () {
      t.loading = false;
      t.failed = true;
      if (FS.active && curTab() === t) renderStage();
    });
  }
  // 생성 중에 채팅을 떠났다 돌아온 탭(검토 2026-12-01): 서버가 끝났다고 하면 그 내용으로 바꾼다(아직이면 그대로)
  // a tab left mid-generation (review 2026-12-01): when the server says it finished, take its contents (otherwise leave it)
  function refreshStale(t) {
    if (t.loading) return;
    t.loading = true;
    getJson('/api/docgen/' + encodeURIComponent(t.docId)).then(function (d) {
      t.loading = false;
      if (!d || !d.doc || d.doc.status === 'generating') return;
      fillDoc(t, { doc: { id: d.doc.id, format: d.doc.format, filename: d.doc.filename, topic: d.doc.topic, total: d.doc.total, status: d.doc.status },
        pages: (d.pages || []).map(function (pg) { return { idx: pg.idx, title: pg.title, html: pg.html, sheet: (pg.data && pg.data.sheet) || null, csv: (pg.data && pg.data.csv) || '' }; }) });
      if (FS.active && curTab() === t) { setDocPanel(t.p); renderAll(); }
    }).catch(function () { t.loading = false; });
  }
  function fillDoc(t, snap) {
    var d = snap.doc;
    t.fmt = d.format || t.fmt;
    t.title = d.filename || t.title;
    t.p = { docId: d.id, format: d.format, filename: d.filename, pages: snap.pages, total: d.total || snap.pages.length,
      cur: 0, tab: 'preview', userNav: false, status: d.status || 'done' };
  }

  /* ── 열기 · 닫기 / open and close ── */
  function openTab(spec) {
    var b = bag();
    var t = b.tabs.find(function (x) { return x.key === spec.key; });
    if (!t) { t = spec; b.tabs.push(t); }
    else Object.keys(spec).forEach(function (k) { if (spec[k] !== undefined && k !== 'view' && k !== 'zoom') t[k] = spec[k]; });
    b.cur = t.key;
    activate();
    selectTab(t.key);
    return t;
  }
  function selectTab(key) {
    var b = bag();
    var t = b.tabs.find(function (x) { return x.key === key; });
    if (!t) return;
    b.cur = key;
    if (t.kind === 'doc') {
      // 내용이 없는 탭(기억에서 되살린 탭 · 파일 목록에서 연 탭)만 불러온다 — 생성 · 재열기는 adapter 가 채운다
      // Only a tab without contents (restored from memory or opened from the file list) loads; generation and reopen are filled by the adapter
      if (!t.p) loadDoc(t);
      else if (docStatus(t) === 'generating' && docPanel() !== t.p) refreshStale(t);
      if (t.p) setDocPanel(t.p);
      loadVersions(t);
    }
    persist();
    renderAll();
  }
  function closeTab(key) {
    var b = bag();
    var i = b.tabs.findIndex(function (x) { return x.key === key; });
    if (i < 0) return;
    var t = b.tabs[i];
    b.tabs.splice(i, 1);
    if (t.kind === 'doc' && docPanel() === t.p) setDocPanel(null);
    if (b.cur === key) { var n = b.tabs[i] || b.tabs[i - 1]; b.cur = n ? n.key : null; }
    persist();
    if (!b.tabs.length) { hide(); return; }
    selectTab(b.cur);
  }

  /* 파일 창을 #artifactPanel 에 올린다 — 다른 화면(리포트 · 탐색 · 리소스 목록)은 closeArtifact 로 정리
     Mount the shell into #artifactPanel; other screens (report, explore, resource list) are cleared through closeArtifact */
  function activate() {
    if (!FS.active) {
      FS.suppress = true;
      try { closeArtifact(); } catch (e) { /* noop */ }
      FS.suppress = false;
      panel.classList.remove('ai365-res-narrow', 'ai365-explore', 'ai365-doc', 'ai365-rd-mode');
      body.innerHTML = shellHtml();
      FS.active = true;
      panel.classList.add('open', 'ai365-fs-mode');
      applyWide(FS.wide);
    } else if (!document.getElementById('ai365Fs')) {
      body.innerHTML = shellHtml();
    }
    panel.classList.add('open', 'ai365-fs-mode');
    try { if (typeof updateScrollBtn === 'function') updateScrollBtn(); } catch (e) { /* noop */ }
  }
  function deactivate() {
    if (!FS.active) return;
    FS.active = false;
    panel.classList.remove('ai365-fs-mode', 'ai365-fs-wide');
    applyWide(false);
    closePresent();
  }
  /* 넓게 보기 — 패널을 넓히고(채팅 400px 남김) 앱 왼쪽 사이드바를 접는다. 접은 것은 파일 창이 펼쳐 되돌린다
     Wider view: the panel widens (the chat keeps 400px) and the app's left sidebar collapses; the shell re-expands what it collapsed */
  function applyWide(on) {
    panel.classList.toggle('ai365-fs-wide', !!on);
    var sb = document.querySelector('.sidebar');
    if (!sb) return;
    if (on && !sb.classList.contains('collapsed')) { sb.classList.add('collapsed'); FS.sbAuto = true; }
    else if (!on && FS.sbAuto) { sb.classList.remove('collapsed'); FS.sbAuto = false; }
  }
  function hide() {
    // 닫기 = adapter 정리 경로 전체(closeArtifact) — 문서 패널 상태도 비운다. 탭은 남는다
    // Close = the whole adapter cleanup path (closeArtifact), which also clears the doc-panel state. Tabs stay
    try { closeArtifact(); } catch (e) { deactivate(); panel.classList.remove('open'); }
  }

  /* ── 그리기 / rendering ── */
  function shellHtml() {
    return '<div class="ai365-fs" id="ai365Fs">'
      + '<div class="ai365-fs-tabbar"><div class="ai365-fs-tabs" role="tablist" id="ai365FsTabs"></div>'
      + '<button type="button" class="ai365-fs-tb" data-fs="newtab" title="' + esc(L('새 브라우저 탭', 'New browser tab')) + '" aria-label="' + esc(L('새 브라우저 탭', 'New browser tab')) + '">' + IC.plus + '</button>'
      + '<span class="ai365-fs-sp"></span>'
      + '<button type="button" class="ai365-fs-tb" data-fs="wide" id="ai365FsWide"></button>'
      + '<button type="button" class="ai365-fs-tb" data-fs="tree" id="ai365FsTreeBtn" title="' + esc(L('파일 목록', 'File list')) + '" aria-label="' + esc(L('파일 목록', 'File list')) + '">' + IC.tree + '</button>'
      + '<button type="button" class="ai365-fs-tb" data-fs="close" title="' + esc(L('닫기', 'Close')) + '" aria-label="' + esc(L('닫기', 'Close')) + '">' + IC.x + '</button></div>'
      + '<div class="ai365-fs-bar" id="ai365FsBar"></div>'
      + '<div class="ai365-fs-main"><aside class="ai365-fs-rail" id="ai365FsRail" hidden></aside>'
      + '<div class="ai365-fs-stage" id="ai365FsStage"></div>'
      + '<aside class="ai365-fs-tree" id="ai365FsTree"><div class="ai365-fs-tree-h"><b>' + IC.folder + esc(L('이 채팅의 파일', 'Files in this chat')) + '</b>'
      + '<label class="ai365-fs-filter">' + IC.search + '<input id="ai365FsFilter" placeholder="' + esc(L('파일 필터링', 'Filter files')) + '" autocomplete="off"></label></div>'
      + '<div class="ai365-fs-tree-l" id="ai365FsTreeL"></div></aside></div></div>';
  }
  function renderAll() {
    if (!FS.active) return;
    if (!document.getElementById('ai365Fs')) body.innerHTML = shellHtml();
    renderTabs(); renderBar(); renderRail(true); renderStage(); renderTree();
  }
  function iconHtml(t) {
    if (t.kind === 'doc') { var f = FMT[t.fmt] || { L: 'D', cls: 'docx' }; return '<span class="ai365-fs-ic ' + f.cls + '">' + f.L + '</span>'; }
    if (t.kind === 'local') return '<span class="ai365-fs-ic local">L</span>';
    if (t.kind === 'web') return '<span class="ai365-fs-ic web">' + IC.globe + '</span>';
    return '<span class="ai365-fs-ic pdf">' + (fmtOf(t.title) === 'pdf' ? 'F' : 'D') + '</span>';
  }
  function renderTabs() {
    var el = document.getElementById('ai365FsTabs');
    if (!el) return;
    var b = bag();
    el.innerHTML = b.tabs.map(function (t) {
      var on = t.key === b.cur;
      var gen = (t.kind === 'doc' && docStatus(t) === 'generating') || (t.kind === 'web' && t.mode === 'probe');
      return '<div class="ai365-fs-tab' + (on ? ' on' : '') + '" role="tab" tabindex="0" aria-selected="' + on + '" data-fs-tab="' + esc(t.key) + '" title="' + esc(t.title) + '">'
        + (gen ? '<span class="spinner ai365-fs-spin"></span>' : iconHtml(t))
        + '<span class="nm">' + esc(t.title) + '</span>'
        + '<span class="x" role="button" tabindex="-1" data-fs-x="' + esc(t.key) + '" aria-label="' + esc(L('탭 닫기', 'Close tab')) + '">' + IC.x + '</span></div>';
    }).join('');
    var w = document.getElementById('ai365FsWide');
    if (w) {
      w.innerHTML = FS.wide ? IC.narrow : IC.wide;
      w.title = FS.wide ? L('기본 폭으로', 'Default width') : L('넓게 보기', 'Wider view');
      w.setAttribute('aria-label', w.title);
      w.classList.toggle('on', FS.wide);
    }
    var tb = document.getElementById('ai365FsTreeBtn');
    if (tb) tb.classList.toggle('on', treeOn());
    var on = el.querySelector('.ai365-fs-tab.on');
    if (on && on.scrollIntoView) { try { on.scrollIntoView({ block: 'nearest', inline: 'nearest' }); } catch (e) { /* noop */ } }
  }

  function zoomLabel(t) { return t.zoom === 'fit' || !t.zoom ? L('맞춤', 'Fit') : Math.round(t.zoom * 100) + '%'; }
  function crumbsHtml(path, name) {
    return '<div class="ai365-fs-crumbs">' + path.map(function (p) { return '<span>' + esc(p) + '</span><span class="sl">/</span>'; }).join('')
      + '<b title="' + esc(name) + '">' + esc(name) + '</b></div>';
  }
  function tool(act, html, extra) { return '<button type="button" class="ai365-fs-tool' + (extra || '') + '" data-fs="' + act + '">' + html + '</button>'; }
  function renderBar() {
    var el = document.getElementById('ai365FsBar');
    if (!el) return;
    var t = curTab();
    if (!t) { el.innerHTML = ''; return; }
    var h = '';
    if (t.kind === 'doc') {
      var n = pagesOf(t).length, total = (t.p && t.p.total) || n, cur = t.p ? t.p.cur : 0;
      var paged = t.fmt !== 'xlsx' && t.fmt !== 'image' && t.view !== 'video';
      h += crumbsHtml([L('이 채팅', 'This chat'), L('만든 파일', 'Created files')], t.title);
      var tools = '';
      if (paged && n) {
        tools += '<span class="ai365-fs-pager"><button type="button" data-fs="pg-1" aria-label="' + esc(L('이전 쪽', 'Previous page')) + '"' + (cur <= 0 ? ' disabled' : '') + '>' + IC.prev + '</button>'
          + '<span>' + (cur + 1) + ' / ' + (total || n) + '</span>'
          + '<button type="button" data-fs="pg1" aria-label="' + esc(L('다음 쪽', 'Next page')) + '"' + (cur >= n - 1 ? ' disabled' : '') + '>' + IC.next + '</button></span>';
      }
      if (t.fmt !== 'mp4') tools += tool('ask', IC.edit + esc(L('변경 요청', 'Request change')), t.busy ? '" disabled="disabled' : '');
      var vIdx = t.fmt === 'xlsx' ? 1 : cur + 1;
      if (t.ver && t.ver[vIdx] > 0 && !t.busy) {
        tools += '<button type="button" class="ai365-fs-tool" data-fs-undo="' + esc(t.docId) + ':' + vIdx + '" title="' + esc(L('이 장을 고치기 전으로', 'Restore this page from before the change')) + '">' + IC.undo + esc(L('되돌리기', 'Undo')) + '</button>';
      }
      if (t.busy) tools += '<span class="ai365-fs-badge"><span class="spinner ai365-fs-spin"></span> ' + esc(L('다시 만드는 중', 'Regenerating')) + '</span>';
      if (t.fmt === 'mp4' && downloadable(t)) {
        tools += tool(t.view === 'video' ? 'cuts' : 'video', esc(t.view === 'video' ? L('장면 보기', 'Scenes') : L('영상 보기', 'Video')));
      }
      if (paged || t.fmt === 'image') {
        tools += '<span class="ai365-fs-sep"></span><span class="ai365-fs-dd">' + tool('zoom', esc(zoomLabel(t)) + ' ' + IC.chev)
          + '<div class="ai365-fs-menu" data-fs-menu="zoom">'
          + [['fit', L('폭 맞춤', 'Fit')], [0.5, '50%'], [0.75, '75%'], [1, '100%'], [1.25, '125%']].map(function (z) {
            return '<button type="button" data-fs-zoom="' + z[0] + '"' + (String(t.zoom || 'fit') === String(z[0]) ? ' class="cur"' : '') + '>' + esc(z[1]) + '</button>';
          }).join('') + '</div></span>';
      }
      if (t.fmt === 'pptx' && n) tools += tool('present', IC.play + 'Present');
      tools += '<span class="ai365-fs-sep"></span>'
        + '<button type="button" class="ai365-fs-tool ico" id="ai365DcDl" title="' + esc(downloadable(t) ? L('다운로드', 'Download') : L('생성 완료 후 다운로드할 수 있습니다', 'Download is available once generation finishes')) + '" aria-label="' + esc(L('다운로드', 'Download')) + '"' + (downloadable(t) ? '' : ' disabled') + '>' + IC.dl + '</button>'
        + tool('share', IC.share + esc(L('공유', 'Share')))
        + '<span class="ai365-fs-dd">' + tool('more', IC.more, ' ico') + '<div class="ai365-fs-menu" data-fs-menu="more">'
        + (t.fmt !== 'mp4' && t.fmt !== 'image' ? '<button type="button" data-fs-more="code">' + esc(t.view === 'code' ? L('미리보기로 돌아가기', 'Back to preview') : L('코드 보기', 'View code')) + '</button>' : '')
        + '<button type="button" data-fs-more="find">' + esc(L('파일 목록에서 찾기', 'Find in file list')) + '</button></div></span>';
      h += '<div class="ai365-fs-tools">' + tools + '</div>';
    } else if (t.kind === 'web') {
      var nav = '<div class="ai365-fs-nav">'
        + '<button type="button" data-fs="back" aria-label="' + esc(L('뒤로', 'Back')) + '"' + (t.hi > 0 ? '' : ' disabled') + '>' + IC.prev + '</button>'
        + '<button type="button" data-fs="fwd" aria-label="' + esc(L('앞으로', 'Forward')) + '"' + (t.hi < t.hist.length - 1 ? '' : ' disabled') + '>' + IC.next + '</button>'
        + '<button type="button" data-fs="reload" aria-label="' + esc(L('새로고침', 'Reload')) + '"' + (t.url ? '' : ' disabled') + '>' + IC.reload + '</button></div>';
      var lock = /^https:/i.test(t.url || '') ? IC.lock : IC.globe;
      var tail = '';
      if (t.mode === 'reader') tail += '<span class="ai365-fs-badge rd">' + esc(L('읽기 보기', 'Reader view')) + '</span>';
      else if (t.mode === 'frame') tail += '<span class="ai365-fs-badge">' + esc(L('창 안에서 보기', 'In this window')) + '</span>';
      var wt = '';
      if (t.url && (t.mode === 'reader' || t.mode === 'frame')) wt += tool('ask', IC.edit + esc(L('채팅에 붙이기', 'Attach to chat')));
      if (t.url) wt += tool('ext', IC.ext, ' ico" title="' + esc(L('새 탭에서 열기', 'Open in a new tab')) + '" aria-label="' + esc(L('새 탭에서 열기', 'Open in a new tab')));
      tail += '<div class="ai365-fs-tools">' + wt + '</div>';
      /* 주소창에 커서가 있는 동안에는(쓰는 중) 그 입력 칸을 다시 만들지 않고 둘레만 바꾼다. 페이지를 여는 중에 새 주소를 치면
         로딩이 끝나며 줄을 통째로 다시 그려 쓰던 글자와 커서가 지워지고, Enter 가 옛 주소로 다시 가던 문제(2026-12-26).
         While the caret is in the address bar (typing) its input is left alone and only its surroundings are redrawn. A load that
         finished while a new address was being typed used to redraw the whole bar, wiping the typed text and the caret, so Enter
         went to the old address again (2026-12-26). */
      var ain = document.getElementById('ai365FsAddrIn'), aform = ain && ain.form;
      if (aform && aform.parentNode === el && document.activeElement === ain && ain.getAttribute('data-fs-addr') === t.key) {
        while (aform.previousSibling) el.removeChild(aform.previousSibling);
        while (aform.nextSibling) el.removeChild(aform.nextSibling);
        aform.insertAdjacentHTML('beforebegin', nav);
        aform.insertAdjacentHTML('afterend', tail);
        var lk = aform.querySelector('.lock');
        if (lk) lk.innerHTML = lock;
        return;
      }
      h += nav + '<form class="ai365-fs-addr" id="ai365FsAddr" autocomplete="off"><span class="lock">' + lock + '</span>'
        + '<input id="ai365FsAddrIn" data-fs-addr="' + esc(t.key) + '" value="' + esc(t.url || '') + '" placeholder="' + esc(L('웹 주소를 입력하세요 (예: example.com)', 'Enter a web address (e.g. example.com)')) + '" spellcheck="false" aria-label="' + esc(L('주소', 'Address')) + '"></form>'
        + tail;
    } else {
      var reg = t.sid && srcReg()[t.sid];
      var path = t.kind === 'local' ? [L('로컬 지식', 'Local knowledge')] : [L('리소스 센터', 'Resource Center'), L('지식', 'Knowledge')];
      h += crumbsHtml(path, t.title);
      var tl = '';
      if (reg) tl += tool('reslist', IC.back + esc(L('리소스 목록', 'Resource list')));
      tl += tool('ask', IC.edit + esc(L('이 문서로 질문', 'Ask about this')));
      tl += tool('ext', IC.ext, ' ico" title="' + esc(L('새 탭에서 열기', 'Open in a new tab')) + '" aria-label="' + esc(L('새 탭에서 열기', 'Open in a new tab')));
      h += '<div class="ai365-fs-tools">' + tl + '</div>';
    }
    el.innerHTML = h;
  }

  /* 왼쪽 쪽 썸네일 — 쪽이 늘면 뒤에 붙이고, 바뀐 쪽만 다시 그린다(생성 중 깜빡임 방지)
     Left page thumbnails: new pages are appended and only changed pages redrawn (no flicker while generating) */
  function railFits(t) { return t && t.kind === 'doc' && t.fmt !== 'xlsx' && t.fmt !== 'image' && pagesOf(t).length > 0; }
  function sigOf(pg) { return (pg.title || '') + ':' + String(pg.html || '').length + ':' + String(pg.html || '').slice(-40); }
  function renderRail(full) {
    var el = document.getElementById('ai365FsRail');
    if (!el) return;
    var t = curTab();
    if (!railFits(t)) { el.hidden = true; el.innerHTML = ''; el.removeAttribute('data-doc'); return; }
    el.hidden = false;
    var pages = pagesOf(t);
    var cv = canvasOf(t.fmt);
    var tw = cv[0] >= cv[1] ? 128 : 92, th = Math.round(tw * cv[1] / cv[0]), s = tw / cv[0];
    if (full || el.getAttribute('data-doc') !== t.docId) {
      el.setAttribute('data-doc', t.docId);
      el.innerHTML = '<h6 id="ai365FsRailH"></h6><div class="ai365-fs-thumbs" id="ai365FsThumbs"></div>';
    }
    var head = document.getElementById('ai365FsRailH');
    if (head) {
      var unit = t.fmt === 'pptx' ? L('슬라이드', 'slides') : t.fmt === 'mp4' ? L('장면', 'scenes') : L('쪽', 'pages');
      head.textContent = (isEn() ? pages.length + ' ' + unit : unit + ' ' + pages.length + (t.p && t.p.total > pages.length ? ' / ' + t.p.total : ''));
    }
    var box = document.getElementById('ai365FsThumbs');
    pages.forEach(function (pg, i) {
      var sig = sigOf(pg);
      var btn = box.querySelector('[data-fs-pg="' + i + '"]');
      if (btn && btn.getAttribute('data-sig') === sig) return;
      var html = '<em>' + (i + 1) + '</em><span class="box" style="width:' + tw + 'px;height:' + th + 'px">'
        + '<iframe sandbox="" tabindex="-1" aria-hidden="true" style="width:' + cv[0] + 'px;height:' + cv[1] + 'px;transform:scale(' + s + ')"></iframe></span>';
      if (!btn) {
        btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'ai365-fs-th';
        btn.setAttribute('data-fs-pg', String(i));
        box.appendChild(btn);
      }
      btn.setAttribute('data-sig', sig);
      btn.setAttribute('aria-label', (i + 1) + ' ' + (pg.title || ''));
      btn.innerHTML = html;
      btn.querySelector('iframe').srcdoc = pg.html || '';
    });
    markRail(t);
  }
  function markRail(t) {
    var box = document.getElementById('ai365FsThumbs');
    if (!box || !t || !t.p) return;
    var cur = t.p.cur;
    box.querySelectorAll('.ai365-fs-th').forEach(function (b) {
      var i = +b.getAttribute('data-fs-pg');
      b.classList.toggle('on', i === cur && t.view !== 'video');
      b.classList.toggle('busy', !!t.busy && i === t.busy - 1);
    });
    var on = box.querySelector('.ai365-fs-th.on');
    if (on && on.scrollIntoView) { try { on.scrollIntoView({ block: 'nearest' }); } catch (e) { /* noop */ } }
  }

  function renderStage() {
    var st = document.getElementById('ai365FsStage');
    if (!st) return;
    var t = curTab();
    st.removeAttribute('data-sig');
    if (!t) { st.innerHTML = ''; return; }
    st.className = 'ai365-fs-stage k-' + t.kind;
    if (t.kind === 'doc') return renderDocStage(st, t);
    if (t.kind === 'kn') {
      var p = parseInt(t.page, 10) || 1;
      st.innerHTML = '<iframe class="ai365-fs-pdf" src="/api/resources/knowledge/file/' + encodeURIComponent(t.doc) + '#page=' + p + '" title="' + esc(t.title) + '"></iframe>';
      return;
    }
    if (t.kind === 'local') return renderLocalStage(st, t);
    if (t.kind === 'web') return renderWebStage(st, t);
  }
  function loadingHtml(msg) { return '<div class="ai365-fs-load"><span class="spinner"></span>' + esc(msg) + '</div>'; }
  function renderDocStage(st, t) {
    if (t.failed && !t.p) { st.innerHTML = '<div class="ai365-fs-load">' + esc(L('문서 데이터를 찾을 수 없습니다', 'Document data not found')) + '</div>'; return; }
    if (!t.p) { st.innerHTML = loadingHtml(L('불러오는 중', 'Loading')); return; }
    var p = t.p, pages = pagesOf(t), stat = docStatus(t);
    if (t.fmt === 'mp4' && t.view === 'video' && (stat === 'done' || stat === 'partial')) {
      st.innerHTML = '<div class="ai365-dc-video ai365-fs-video"><video controls preload="auto" src="/api/docgen/' + encodeURIComponent(p.docId) + '/file"></video>'
        + '<div class="ai365-dc-vcap">' + esc(L('영상 파일을 준비 중이면 재생까지 잠시 걸릴 수 있습니다', 'If the video file is still being prepared, playback may take a moment')) + '</div></div>';
      return;
    }
    if (!pages.length) { st.innerHTML = loadingHtml(stat === 'generating' ? L('페이지 생성 중', 'Generating pages') : L('불러오는 중', 'Loading')); return; }
    if (p.cur > pages.length - 1) p.cur = pages.length - 1;
    if (p.cur < 0) p.cur = 0;
    var page = pages[p.cur];
    if (t.view === 'code') {
      st.innerHTML = '<div class="code-view ai365-fs-code"><pre></pre></div>';
      st.querySelector('pre').textContent = (t.fmt === 'xlsx' && page.sheet) ? (page.csv || '') : (page.html || '');
      return;
    }
    if (t.fmt === 'xlsx' && page.sheet) {
      var sheetHtml = typeof ai365DcSheetHtml === 'function' ? ai365DcSheetHtml(page.sheet) : '';
      var tabs = pages.length > 1 ? '<div class="ai365-fs-sheets">' + pages.map(function (pg, i) {
        return '<button type="button" data-fs-pg="' + i + '"' + (i === p.cur ? ' class="on"' : '') + '>' + esc((pg.sheet && (pg.sheet.sheet_name || pg.sheet.name)) || pg.title || ('Sheet' + (i + 1))) + '</button>';
      }).join('') + '</div>' : '';
      st.innerHTML = '<div class="ai365-fs-xl">' + sheetHtml + tabs + '</div>';
      return;
    }
    var cv = canvasOf(t.fmt);
    st.innerHTML = '<div class="ai365-fs-page"><iframe class="ai365-fs-frame" sandbox="" title="' + esc(page.title || '') + '"></iframe></div>';
    var fr = st.querySelector('iframe');
    fr.style.width = cv[0] + 'px';
    fr.style.height = cv[1] + 'px';
    fr.srcdoc = page.html || '';
    st.setAttribute('data-sig', t.docId + ':' + p.cur + ':' + sigOf(page));
    scaleStage();
    setTimeout(scaleStage, 0);
  }
  function scaleStage() {
    var t = curTab();
    var st = document.getElementById('ai365FsStage');
    if (!t || !st || t.kind !== 'doc') return;
    var wrap = st.querySelector('.ai365-fs-page');
    var fr = wrap && wrap.querySelector('iframe');
    if (!fr) return;
    var cv = canvasOf(t.fmt);
    var w = Math.max(120, st.clientWidth - 56), h = Math.max(120, st.clientHeight - 56);
    var s;
    if (t.zoom && t.zoom !== 'fit') s = +t.zoom;
    else s = cv[0] >= cv[1] ? Math.min(w / cv[0], h / cv[1]) : Math.min(1.2, w / cv[0]);
    s = Math.max(0.1, s);
    fr.style.transform = 'scale(' + s + ')';
    wrap.style.width = Math.round(cv[0] * s) + 'px';
    wrap.style.height = Math.round(cv[1] * s) + 'px';
  }

  /* 로컬 문서 — 종류는 이름으로(adapter 와 같은 규칙): PDF = iframe, .txt/.md = 본문, 그 밖 = 안내
     Local documents, kind by name (the adapter's rule): PDF = iframe, .txt/.md = text, anything else = a notice */
  var LOCAL_SEQ = 0;
  function renderLocalStage(st, t) {
    var url = typeof ai365LocalPreviewUrl === 'function' ? ai365LocalPreviewUrl(t.agentId, t.docId) : '';
    var kind = typeof ai365LocalPreviewKind === 'function' ? ai365LocalPreviewKind(t.title) : '';
    var p = parseInt(t.page, 10) || 0;
    var badge = typeof ai365LocalBadgeHtml === 'function' ? ai365LocalBadgeHtml() : '';
    if (kind === 'pdf') { st.innerHTML = '<iframe class="ai365-fs-pdf" src="' + esc(url + (p ? '#page=' + p : '')) + '" title="' + esc(t.title) + '"></iframe>'; return; }
    if (kind !== 'text') { st.innerHTML = '<div class="ai365-fs-load">' + badge + ' ' + esc(L('미리보기를 지원하지 않는 형식입니다', 'This format cannot be previewed')) + '</div>'; return; }
    var my = ++LOCAL_SEQ;
    st.innerHTML = '<div class="ai365-fs-text" data-fs-ltext>' + esc(L('불러오는 중…', 'Loading…')) + '</div>';
    fetch(url).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.text(); }).then(function (tx) {
      if (tx.length > 200000) tx = tx.slice(0, 200000) + '\n…';
      var box = my === LOCAL_SEQ && document.querySelector('[data-fs-ltext]');
      if (box) box.innerHTML = '<pre class="ai365-local-text">' + esc(tx) + '</pre>';
    }).catch(function () {
      var box = my === LOCAL_SEQ && document.querySelector('[data-fs-ltext]');
      if (box) box.textContent = L('미리보기를 불러오지 못했습니다', 'Could not load the preview');
    });
  }

  /* 오른쪽 '이 채팅의 파일' — 지금 채팅 화면에 있는 문서 칩 · 리소스 블록에서 모은다
     Right-hand "Files in this chat", gathered from the doc chips and resource blocks shown in the current chat */
  function collectFiles() {
    var made = [], seen = {};
    var inner = document.getElementById('chatInner');
    var b = bag();
    if (inner) {
      inner.querySelectorAll('[data-ai365-docopen]').forEach(function (el) {
        var id = el.getAttribute('data-ai365-docopen');
        if (!id || seen['doc:' + id]) return;
        seen['doc:' + id] = 1;
        var nameEl = el.querySelector('b') || el.querySelector('.ai365-flow-file-tx b') || el;
        var name = (nameEl.textContent || '').trim();
        var snap = docData()[id];
        if (snap && snap.doc && snap.doc.filename) name = snap.doc.filename;
        made.push({ key: 'doc:' + id, kind: 'doc', id: id, title: name, fmt: (snap && snap.doc && snap.doc.format) || fmtOf(name) });
      });
    }
    b.tabs.forEach(function (t) {
      if (t.kind === 'doc' && !seen[t.key]) { seen[t.key] = 1; made.push({ key: t.key, kind: 'doc', id: t.docId, title: t.title, fmt: t.fmt }); }
    });
    var refs = [], webs = [];
    var reg = srcReg();
    var sids = {};
    if (inner) inner.querySelectorAll('[data-ai365-resopen]').forEach(function (el) { sids[el.getAttribute('data-ai365-resopen')] = 1; });
    Object.keys(sids).forEach(function (sid) {
      var s = reg[sid];
      if (!s) return;
      ((s.knowledge && s.knowledge.items) || []).forEach(function (it) {
        var k = 'kn:' + (it.title || '');
        if (!it.title || seen[k]) return;
        seen[k] = 1;
        refs.push({ key: k, kind: 'kn', title: it.title, page: it.page != null ? it.page : 1, sid: sid });
      });
      ((s.local && s.local.items) || []).forEach(function (it) {
        if (!it.doc_id || !it.agent_id) return;
        var k = 'lo:' + it.agent_id + ':' + it.doc_id;
        if (seen[k]) return;
        seen[k] = 1;
        refs.push({ key: k, kind: 'local', title: it.title || it.doc_id, agentId: it.agent_id, docId: it.doc_id, page: it.page, sid: sid });
      });
      (s.external || []).forEach(function (x) {
        if (!x.url || seen['web:' + x.url]) return;
        seen['web:' + x.url] = 1;
        webs.push({ key: 'web:' + x.url, kind: 'web', title: x.title || x.url, url: x.url });
      });
    });
    b.tabs.forEach(function (t) {
      if (t.kind === 'web' && t.url && !seen['web:' + t.url]) { seen['web:' + t.url] = 1; webs.push({ key: 'web:' + t.url, kind: 'web', title: t.title || t.url, url: t.url }); }
    });
    b.tabs.forEach(function (t) {
      if ((t.kind === 'kn' || t.kind === 'local') && !seen[t.key]) { seen[t.key] = 1; refs.push({ key: t.key, kind: t.kind, title: t.title, page: t.page, sid: t.sid, agentId: t.agentId, docId: t.docId }); }
    });
    return { made: made, refs: refs, webs: webs };
  }
  var TREE_ITEMS = {};
  function renderTree() {
    var tr = document.getElementById('ai365FsTree');
    if (!tr) return;
    var root = document.getElementById('ai365Fs');
    if (root) root.classList.toggle('narrow', isNarrow());
    tr.hidden = !treeOn();
    if (tr.hidden) return;
    var list = document.getElementById('ai365FsTreeL');
    var q = ((document.getElementById('ai365FsFilter') || {}).value || '').trim().toLowerCase();
    var c = collectFiles();
    var cur = curTab();
    TREE_ITEMS = {};
    var grp = function (id, label, items) {
      items = items.filter(function (it) { return !q || String(it.title).toLowerCase().indexOf(q) >= 0; });
      if (!items.length) return '';
      return '<div class="ai365-fs-grp" data-fs-grp="' + id + '"><button type="button" class="ai365-fs-grp-h" data-fs-grph="' + id + '">' + IC.chev + '<span>' + esc(label) + '</span><i>' + items.length + '</i></button><div class="ai365-fs-items">'
        + items.map(function (it) {
          TREE_ITEMS[it.key] = it;
          var ic = it.kind === 'doc' ? '<span class="ai365-fs-ic ' + ((FMT[it.fmt] || {}).cls || 'docx') + '">' + ((FMT[it.fmt] || {}).L || 'D') + '</span>'
            : it.kind === 'local' ? '<span class="ai365-fs-ic local">L</span>'
              : it.kind === 'web' ? '<span class="ai365-fs-ic web">' + IC.globe + '</span>' : '<span class="ai365-fs-ic pdf">' + (fmtOf(it.title) === 'pdf' ? 'F' : 'D') + '</span>';
          var on = cur && (cur.key === it.key || (it.kind === 'web' && cur.kind === 'web' && cur.url === it.url));
          return '<button type="button" class="ai365-fs-it' + (on ? ' on' : '') + '" data-fs-item="' + esc(it.key) + '" title="' + esc(it.title) + '">' + ic + '<span>' + esc(it.title) + '</span></button>';
        }).join('') + '</div></div>';
    };
    var h = grp('made', L('만든 파일', 'Created files'), c.made) + grp('refs', L('참조 문서', 'Referenced documents'), c.refs) + grp('web', L('웹 페이지', 'Web pages'), c.webs);
    list.innerHTML = h || '<div class="ai365-fs-empty">' + esc(q ? L('맞는 파일이 없습니다', 'No matching files') : L('이 채팅에서 만든 파일이나 참조한 문서가 여기에 모입니다', 'Files created or referenced in this chat gather here')) + '</div>';
  }
  function openTreeItem(key) {
    var it = TREE_ITEMS[key];
    if (!it) return;
    if (it.kind === 'doc') {
      var b = bag();
      if (b.tabs.some(function (t) { return t.key === key; })) { selectTab(key); return; }
      openTab({ key: key, kind: 'doc', docId: it.id, title: it.title, fmt: it.fmt, p: null, view: 'page', zoom: 'fit' });
      return;
    }
    if (it.kind === 'kn') { window.ai365OpenKnowledgePreview(it.sid || '', it.title, it.page); return; }
    if (it.kind === 'local') { window.ai365OpenLocalPreview(it.sid || '', it.agentId, it.docId, it.title, it.page); return; }
    if (it.kind === 'web') openWeb(it.url, it.title);
  }
  /* ── 웹 탭(2차) — 서버가 먼저 창 안에 넣을 수 있는지 본다(/api/browse/probe): 되면 iframe, 막힌 사이트는 읽기 보기
     (/api/browse/reader, 글자만). 사내망 주소는 서버가 확인하지 않으므로(SSRF 차단) 브라우저가 바로 연다(사용자 PC 의 요청).
     Web tabs (phase 2): the server first checks frameability (/api/browse/probe): frameable → iframe, blocked sites → reader view
     (/api/browse/reader, text only). Intranet addresses are never checked by the server (SSRF guard), so the browser opens them
     directly (a request from the user's own PC). ── */
  var WEB_SEQ = 0;
  function webTab(url, title) {
    return { key: 'web:' + (++WEB_SEQ), kind: 'web', url: url || '', title: title || (url ? hostOf(url) : L('새 탭', 'New tab')),
      mode: url ? '' : 'blank', hist: url ? [url] : [], hi: url ? 0 : -1, reader: null, err: '', direct: false, seq: 0 };
  }
  function hostOf(u) { try { return new URL(u).hostname; } catch (e) { return u; } }
  function normUrl(v) {
    v = String(v || '').trim();
    if (!v) return '';
    if (/^https?:\/\//i.test(v)) return v;
    if (/^[\w-]+(\.[\w-]+)+(:\d+)?([/?#]|$)/.test(v) && !/\s/.test(v)) return 'https://' + v;
    return '';
  }
  // 같은 주소의 웹 탭이 이미 있으면 그 탭으로 / an existing web tab with the same address is reused
  function openWeb(url, title) {
    url = normUrl(url);
    if (!url) return;
    var b = bag();
    var same = b.tabs.find(function (x) { return x.kind === 'web' && x.url === url; });
    if (same) { activate(); selectTab(same.key); return; }
    var t = webTab(url, title);
    openTab(t);
  }
  function newWebTab() { openTab(webTab('', '')); setTimeout(function () { var i = document.getElementById('ai365FsAddrIn'); if (i) i.focus(); }, 0); }
  function navigate(t, url, push) {
    url = normUrl(url);
    if (!url) { say(L('웹 주소를 입력하세요 (예: example.com)', 'Enter a web address (e.g. example.com)')); return; }
    // 옮겨 가기로 했으면 주소창에서 커서를 뗀다 → 주소 줄을 새 주소로 다시 그린다(커서가 있는 동안은 쓰던 글자를 지키므로)
    // Once a navigation is accepted the caret leaves the address bar, so the bar is redrawn with the new address (typed text is kept only while the caret is there)
    var ain = document.getElementById('ai365FsAddrIn');
    if (ain && document.activeElement === ain) ain.blur();
    if (push !== false) { t.hist = t.hist.slice(0, t.hi + 1); t.hist.push(url); t.hi = t.hist.length - 1; }
    t.url = url; t.title = hostOf(url); t.mode = ''; t.reader = null; t.err = ''; t.direct = false;
    persist();
    loadWeb(t);
  }
  function getJson(u) {
    return fetch(u).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) { var e = new Error((d && d.detail) || ('HTTP ' + r.status)); e.status = r.status; throw e; }
        return d;
      });
    });
  }
  function loadWeb(t) {
    if (!t.url) { t.mode = 'blank'; paintWeb(t); return; }
    var my = ++t.seq;
    t.mode = 'probe';
    paintWeb(t);
    getJson('/api/browse/probe?url=' + encodeURIComponent(t.url)).then(function (d) {
      if (my !== t.seq) return;
      if (d.title) t.title = d.title;
      if (d.frameable || !d.html) { t.mode = 'frame'; paintWeb(t); return; }
      return getJson('/api/browse/reader?url=' + encodeURIComponent(t.url)).then(function (r) {
        if (my !== t.seq) return;
        t.reader = r;
        if (r.title) t.title = r.title;
        t.mode = 'reader';
        paintWeb(t);
      });
    }).catch(function (e) {
      if (my !== t.seq) return;
      // 사내망 주소: 서버는 확인하지 않는다 → 브라우저가 바로(사용자 PC 의 요청) / intranet: the server does not check → the browser opens it
      if (e && e.status === 422 && /사내망|내부 주소/.test(e.message || '')) { t.mode = 'frame'; t.direct = true; paintWeb(t); return; }
      t.mode = 'error';
      t.err = (e && e.message) || L('페이지를 열지 못했습니다', 'Could not open the page');
      paintWeb(t);
    });
  }
  function paintWeb(t) {
    persist();
    if (!FS.active || curTab() !== t) { renderTabs(); return; }
    renderTabs(); renderBar(); renderStage(); renderTree();
  }
  function renderWebStage(st, t) {
    if (!t.mode && t.url) { loadWeb(t); return; }
    if (t.mode === 'blank') {
      var recent = collectFiles().webs.slice(0, 6);
      st.innerHTML = '<div class="ai365-fs-web"><div class="ai365-fs-blank"><h3>' + esc(L('어디로 갈까요?', 'Where to?')) + '</h3>'
        + '<p>' + esc(L('위 주소창에 웹 주소를 넣으면 이 창 안에서 엽니다. 다른 화면 안에 넣는 것을 막은 사이트는 본문만 뽑아 읽기 보기로 보여 줍니다.',
          'Type a web address above to open it here. Sites that block being shown inside another page open as a text-only reader view.')) + '</p>'
        + (recent.length ? '<div class="ai365-fs-quick">' + recent.map(function (w) {
          return '<button type="button" data-fs-go="' + esc(w.url) + '"><b>' + esc(w.title) + '</b><span>' + esc(hostOf(w.url)) + '</span></button>';
        }).join('') + '</div>' : '') + '</div></div>';
      return;
    }
    if (t.mode === 'probe') { st.innerHTML = '<div class="ai365-fs-web">' + loadingHtml(L('페이지를 여는 중', 'Opening the page')) + '</div>'; return; }
    if (t.mode === 'error') {
      st.innerHTML = '<div class="ai365-fs-web"><div class="ai365-fs-load"><span class="ai365-fs-err">' + IC.info + esc(t.err) + '</span>'
        + '<button type="button" class="ai365-fs-tool" data-fs="ext">' + IC.ext + esc(L('새 탭에서 열기', 'Open in a new tab')) + '</button></div></div>';
      return;
    }
    if (t.mode === 'frame') {
      st.innerHTML = '<div class="ai365-fs-web">'
        + (t.direct ? '<div class="ai365-fs-notice">' + IC.info + '<span>' + esc(L('사내망 주소라 서버가 확인하지 않고 바로 엽니다. 화면이 비어 있으면 그 사이트가 창 안에 넣는 것을 막은 것입니다.',
          'An intranet address opens directly without a server check. A blank page means the site blocks being shown inside another page.')) + '</span>'
          + '<button type="button" data-fs="ext">' + esc(L('새 탭에서 열기', 'Open in a new tab')) + '</button></div>' : '')
        + '<iframe class="ai365-fs-webframe" sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox allow-downloads" referrerpolicy="no-referrer" title="' + esc(t.title) + '"></iframe></div>';
      st.querySelector('iframe').src = t.url;
      return;
    }
    if (t.mode === 'reader' && t.reader) {
      var r = t.reader;
      var blocks = '', list = '';
      var flushList = function () { if (list) { blocks += '<ul>' + list + '</ul>'; list = ''; } };
      var txt = function (b) { return b.href ? '<a href="' + esc(b.href) + '" data-fs-go="' + esc(b.href) + '">' + esc(b.text) + '</a>' : esc(b.text); };
      (r.blocks || []).forEach(function (b) {
        if (b.type === 'li') { list += '<li>' + txt(b) + '</li>'; return; }
        flushList();
        if (b.type === 'h') blocks += '<h2>' + txt(b) + '</h2>';
        else if (b.type === 'quote') blocks += '<blockquote>' + txt(b) + '</blockquote>';
        else if (b.type === 'pre') blocks += '<pre>' + esc(b.text) + '</pre>';
        else if (b.type === 'cap') blocks += '<p class="cap">' + esc(b.text) + '</p>';
        else if (b.type === 'table') blocks += '<div class="tbl"><table>' + (b.rows || []).map(function (row) {
          return '<tr>' + row.map(function (c) { return '<td>' + esc(c) + '</td>'; }).join('') + '</tr>';
        }).join('') + '</table></div>';
        else blocks += '<p>' + txt(b) + '</p>';
      });
      flushList();
      if (!blocks) blocks = '<p class="cap">' + esc(r.description || L('뽑아낼 본문이 없습니다. 새 탭에서 원본을 열어 보세요.', 'No body text could be extracted. Try the original in a new tab.')) + '</p>';
      st.innerHTML = '<div class="ai365-fs-web"><div class="ai365-fs-notice">' + IC.info + '<span>' + esc(L('이 사이트는 다른 화면 안에 넣는 것을 막아 두어 본문만 뽑아 보여 줍니다.', 'This site blocks being shown inside another page, so only its text is shown.')) + '</span>'
        + '<button type="button" data-fs="ext">' + esc(L('새 탭에서 원본 열기', 'Open the original in a new tab')) + '</button></div>'
        + '<div class="ai365-fs-reader"><article><div class="site">' + esc([r.host || hostOf(t.url), r.site].filter(Boolean).join(' · ')) + '</div>'
        + '<h1>' + esc(r.title || t.title) + '</h1>' + (r.byline ? '<div class="by">' + esc(r.byline) + '</div>' : '') + blocks + '</article></div></div>';
    }
  }

  /* ── 동작 / actions ── */
  function closeMenus() { document.querySelectorAll('.ai365-fs-menu.on').forEach(function (m) { m.classList.remove('on'); }); }
  function gotoPage(t, i) {
    if (!t || !t.p) return;
    var n = pagesOf(t).length;
    t.p.cur = Math.max(0, Math.min(n - 1, i));
    t.p.userNav = true;
    if (t.view === 'video') t.view = 'page';
    renderBar(); renderStage(); markRail(t);
  }
  function refLabel(t) {
    if (t.kind === 'doc') {
      var i = t.p ? t.p.cur + 1 : 1;
      if (t.fmt === 'xlsx') return t.title;
      var unit = t.fmt === 'pptx' ? L(i + '번 슬라이드', 'slide ' + i) : L(i + '쪽', 'page ' + i);
      return t.title + ' · ' + unit;
    }
    if (t.kind === 'web') return t.title + ' · ' + hostOf(t.url);
    return t.title + (t.page ? ' · p.' + t.page : '');
  }
  /* [변경 요청] · [이 문서로 질문] — 입력창 위 칩. 보낼 때 질문 앞에 "[파일 · 쪽]" 을 붙인다(3차: 문서 쪽은 그 쪽만 다시 만들기)
     [Request change] / [Ask about this]: a chip above the composer. On send the question gets a "[file · page]" prefix
     (phase 3: for a document page it regenerates just that page) */
  function attachRef(t) {
    var inp = document.getElementById('chatInput');
    if (!inp) return;
    FS.ref = { label: refLabel(t), kind: t.kind, docId: t.docId || '', idx: (t.p ? t.p.cur + 1 : 1), fmt: t.fmt || '', url: t.url || '' };
    paintRef();
    try { inp.focus(); } catch (e) { /* noop */ }
    say(t.kind === 'doc' ? L('입력창에 붙였습니다. 고칠 내용을 적어 보내세요.', 'Attached to the composer. Describe the change and send.')
      : L('입력창에 붙였습니다. 질문을 적어 보내세요.', 'Attached to the composer. Type your question and send.'));
  }
  function paintRef() {
    var old = document.getElementById('ai365FsRef');
    if (old) old.remove();
    if (!FS.ref) return;
    var inp = document.getElementById('chatInput');
    var comp = inp && inp.closest('.composer');
    if (!comp) return;
    var el = document.createElement('div');
    el.id = 'ai365FsRef';
    el.className = 'ai365-fs-ref';
    el.innerHTML = '<span class="ai365-fs-ref-tag">' + IC.edit + '<span>' + esc(FS.ref.label) + '</span>'
      + '<button type="button" data-fs-refx aria-label="' + esc(L('첨부 빼기', 'Remove')) + '">' + IC.x + '</button></span>';
    comp.insertBefore(el, comp.firstChild);
  }
  function clearRef() { FS.ref = null; paintRef(); }
  // 보내기 직전(창 캡처 단계 = 문서 캡처의 대기열 리스너보다 먼저) 질문 앞에 참조를 붙인다
  // Right before sending (window capture, ahead of the document-capture queue listener) the reference is prefixed to the question
  function applyRef(e) {
    if (!FS.ref) return;
    var inp = document.getElementById('chatInput');
    if (!inp || !(inp.value || '').trim()) return;
    if (reviseSend(FS.ref, inp) === true) {
      clearRef();
      if (e) { e.preventDefault(); e.stopImmediatePropagation(); }
      return;
    }
    inp.value = '[' + FS.ref.label + (FS.ref.kind === 'web' && FS.ref.url ? ' ' + FS.ref.url : '') + '] ' + inp.value;
    clearRef();
  }
  window.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.isComposing && e.target && e.target.id === 'chatInput') applyRef(e);
  }, true);
  window.addEventListener('click', function (e) {
    if (!e.target || !e.target.closest || !e.target.closest('#chatSendBtn')) return;
    try { if (typeof replyActive !== 'undefined' && replyActive) return; } catch (err) { /* noop */ }   // 그때 단추는 멈추기다(검토 2026-12-01) / it is STOP then
    applyRef(e);
  }, true);

  /* ── 3차: 그 장만 다시 만들기 — POST /api/docgen/{id}/pages/{n}/revise. 서버가 지시 · 결과를 채팅 기록에 남기고,
     고치기 전 장을 버전으로 쌓는다([되돌리기]). 스트리밍 중이거나 장 단위로 못 고치는 형식이면 종전대로 질문 앞 접두사.
     Phase 3: regenerate just this page via POST /api/docgen/{id}/pages/{n}/revise. The server records the instruction and the
     result in the chat and keeps the page from before the change as a version ([Undo]). While streaming, or for formats that
     cannot change page by page, the old prefix behaviour applies. ── */
  var REVISABLE = { pptx: 1, pdf: 1, docx: 1, xlsx: 1, image: 1 };
  function docTab(docId) { var k = 'doc:' + docId; var t = null; Object.keys(FS.chats).some(function (c) { t = FS.chats[c].tabs.find(function (x) { return x.key === k; }); return !!t; }); return t; }
  function unitOf(fmt, idx) { return fmt === 'pptx' ? L(idx + '번 슬라이드', 'slide ' + idx) : fmt === 'xlsx' ? L('시트', 'the sheet') : L(idx + '쪽', 'page ' + idx); }
  // 목적격 조사 — 쪽을 · 슬라이드를 · 시트를 / the Korean object particle
  function unitObj(fmt, idx) { var u = unitOf(fmt, idx); return isEn() ? u : u + (/쪽$/.test(u) ? '을' : '를'); }
  function postJson(u, body) {
    return fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) throw new Error((d && d.detail) || ('HTTP ' + r.status));
        return d;
      });
    });
  }
  function applyPage(docId, page, versions) {
    var snap = docData()[docId];
    if (snap && snap.pages) snap.pages[page.idx - 1] = page;
    var t = docTab(docId);
    if (t && t.p) {
      // adapter 의 생성 상태 배열과 같은 배열일 수 있다 — 자리에서 바꾼다 / may be the adapter's generation array: replace in place
      t.p.pages[page.idx - 1] = page;
      t.ver = t.ver || {};
      t.ver[page.idx] = versions;
    }
    if (FS.active && curTab() === t) { renderBar(); renderRail(false); renderStage(); markRail(t); }
  }
  function loadVersions(t) {
    if (!t || t.kind !== 'doc' || t.verLoaded || !REVISABLE[t.fmt]) return;
    t.verLoaded = true;
    getJson('/api/docgen/' + encodeURIComponent(t.docId) + '/versions').then(function (d) {
      t.ver = {};
      Object.keys(d.versions || {}).forEach(function (k) { t.ver[+k] = d.versions[k]; });
      if (FS.active && curTab() === t) renderBar();
    }).catch(function () { t.verLoaded = false; });
  }
  // 문서마다 진행 중인 수정 · 되돌리기 하나(검토 2026-12-01: 수정 중 되돌리기가 원본을 잃게 했다) / one change or undo per document at a time
  var BUSY = {};
  function busy(t, idx, on, docId) {
    var id = docId || (t && t.docId);
    if (id) { if (on) BUSY[id] = idx; else delete BUSY[id]; }
    if (!t) return;
    t.busy = on ? idx : 0;
    if (FS.active && curTab() === t) { renderBar(); var b = document.querySelector('#ai365FsThumbs [data-fs-pg="' + (idx - 1) + '"]'); if (b) b.classList.toggle('busy', !!on); }
  }
  function busySay() { say(L('이 문서를 고치는 중입니다. 끝난 뒤 다시 해 주세요.', 'This document is being changed. Try again when it finishes.')); }
  function aiBubble(fmt) {
    var wrap = document.createElement('div');
    wrap.className = 'msg msg-ai appear';
    var src = (typeof ai365SourceFromString === 'function') ? ai365SourceFromString('문서 생성|' + ({ pptx: 'PPT', pdf: 'PDF', docx: 'Word', xlsx: 'Excel', image: '이미지' }[fmt] || fmt)) : '';
    wrap.innerHTML = (typeof aiHead === 'function' ? aiHead(src, false) : '') + '<div class="ai-body"></div>';
    var inner = document.getElementById('chatInner');
    if (inner) inner.appendChild(wrap);
    return wrap;
  }
  function stick() { try { if (typeof stickToBottom === 'function') stickToBottom(); } catch (e) { /* noop */ } }
  function reviseSend(ref, inp) {
    if (!ref || ref.kind !== 'doc' || !REVISABLE[ref.fmt] || !ref.docId) return false;
    try { if (typeof replyActive !== 'undefined' && replyActive) return false; } catch (e) { /* noop */ }
    var text = (inp.value || '').trim();
    if (!text) return false;
    var t = docTab(ref.docId);
    if (BUSY[ref.docId]) { busySay(); return true; }
    var idx = ref.fmt === 'xlsx' ? 1 : ref.idx;
    inp.value = '';
    if (typeof appendUserMessage === 'function') appendUserMessage('[' + ref.label + '] ' + text);
    var wrap = aiBubble(ref.fmt);
    var bodyEl = wrap.querySelector('.ai-body');
    var unit = unitOf(ref.fmt, idx);
    bodyEl.innerHTML = '<div class="ai365-fs-rev"><span class="spinner"></span>' + esc(L(unitObj(ref.fmt, idx) + ' 다시 만드는 중입니다', 'Regenerating ' + unit)) + '</div>';
    stick();
    busy(t, idx, true, ref.docId);
    postJson('/api/docgen/' + encodeURIComponent(ref.docId) + '/pages/' + idx + '/revise', { instruction: text, acting_user_id: actingId() }).then(function (d) {
      busy(docTab(ref.docId), idx, false, ref.docId);
      applyPage(ref.docId, d.page, d.versions);
      var tt = docTab(ref.docId);
      if (tt && tt.p && FS.active && curTab() === tt && ref.fmt !== 'xlsx') gotoPage(tt, idx - 1);
      var enText = d.file_changed === false
        ? 'Changed the preview of ' + unit + ' as requested. The downloaded file is built from the heading, bullets and note, so this look-only change is not in the file. Press [Undo] if you do not like it.'
        : 'Changed ' + unit + ' as requested. Check it in the file window on the right; press [Undo] if you do not like it.';
      bodyEl.innerHTML = '<p>' + esc(isEn() ? enText : (d.text || '')) + '</p>'
        + '<div class="ai365-fs-revacts"><button type="button" class="ai365-fs-tool" data-fs-show="' + esc(ref.docId) + ':' + idx + '">' + esc(L('파일 창에서 보기', 'Show in the file window')) + '</button>'
        + '<button type="button" class="ai365-fs-tool" data-fs-undo="' + esc(ref.docId) + ':' + idx + '">' + IC.undo + esc(L('되돌리기', 'Undo')) + '</button></div>';
      if (typeof FOOT !== 'undefined') wrap.insertAdjacentHTML('beforeend', FOOT);
      stick();
    }).catch(function (err) {
      busy(docTab(ref.docId), idx, false, ref.docId);
      bodyEl.innerHTML = '<p class="ai365-fs-revfail">' + esc(L(unitObj(ref.fmt, idx) + ' 고치지 못했습니다: ', 'Could not change ' + unit + ': ') + ((err && err.message) || '')) + '</p>';
      stick();
    });
    return true;
  }
  function actingId() { try { return window.AI365_ACTING_USER ? String(window.AI365_ACTING_USER.no) : ''; } catch (e) { return ''; } }
  function undo(docId, idx, btn) {
    if (BUSY[docId]) { busySay(); return; }
    if (btn) btn.disabled = true;
    var t = docTab(docId);
    busy(t, idx, true, docId);
    postJson('/api/docgen/' + encodeURIComponent(docId) + '/pages/' + idx + '/undo').then(function (d) {
      busy(docTab(docId), idx, false, docId);
      applyPage(docId, d.page, d.versions);
      say(L('고치기 전으로 되돌렸습니다.', 'Restored the page from before the change.'));
      if (btn) btn.textContent = L('되돌렸습니다', 'Undone');
    }).catch(function (err) {
      busy(docTab(docId), idx, false, docId);
      if (btn) btn.disabled = false;
      say((err && err.message) || L('되돌리지 못했습니다', 'Could not undo'));
    });
  }
  document.addEventListener('click', function (e) {
    if (!e.target || !e.target.closest) return;
    var u = e.target.closest('[data-fs-undo]');
    if (u) { var a = u.getAttribute('data-fs-undo').split(':'); undo(a[0], +a[1], u.closest('#ai365FsBar') ? null : u); return; }
    var sh = e.target.closest('[data-fs-show]');
    if (sh) {
      var b2 = sh.getAttribute('data-fs-show').split(':');
      var tt = docTab(b2[0]);
      if (tt && bag().tabs.indexOf(tt) >= 0) { activate(); selectTab(tt.key); if (tt.fmt !== 'xlsx') gotoPage(tt, +b2[1] - 1); }
      else if (typeof ai365DocReopen === 'function') ai365DocReopen(b2[0]);
    }
  });

  function share(t) {
    if (t.kind !== 'doc') return;
    var url = location.origin + '/api/docgen/' + encodeURIComponent(t.docId) + '/file';
    var done = function () { say(L('파일 링크를 복사했습니다.', 'File link copied.')); };
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(done, function () { say(url); });
      else say(url);
    } catch (e) { say(url); }
  }

  /* 발표(Present) — 전체 화면, ← → 넘김, Esc 닫기 / Present: full screen, arrows to move, Esc to close */
  var PV = { t: null, i: 0 };
  function present(t) {
    var pages = pagesOf(t);
    if (!pages.length) return;
    PV.t = t; PV.i = t.p ? t.p.cur : 0;
    var ov = document.getElementById('ai365FsPresent');
    if (!ov) {
      ov = document.createElement('div');
      ov.id = 'ai365FsPresent';
      ov.className = 'ai365-fs-present';
      ov.setAttribute('role', 'dialog');
      ov.setAttribute('aria-label', 'Present');
      ov.innerHTML = '<div class="ai365-fs-pframe"><iframe sandbox="" title="slide"></iframe></div>'
        + '<div class="ai365-fs-hud"><button type="button" data-pv="-1" aria-label="' + esc(L('이전', 'Previous')) + '">' + IC.prev + '</button><span></span>'
        + '<button type="button" data-pv="1" aria-label="' + esc(L('다음', 'Next')) + '">' + IC.next + '</button>'
        + '<button type="button" data-pv="x" aria-label="' + esc(L('닫기', 'Close')) + '">' + IC.x + '</button></div>';
      document.body.appendChild(ov);
      ov.addEventListener('click', function (e) {
        var b = e.target.closest('[data-pv]');
        if (!b) return;
        if (b.getAttribute('data-pv') === 'x') closePresent(); else pstep(+b.getAttribute('data-pv'));
      });
    }
    ov.classList.add('on');
    pdraw();
  }
  function pstep(d) { var n = pagesOf(PV.t).length; PV.i = Math.max(0, Math.min(n - 1, PV.i + d)); pdraw(); }
  function pdraw() {
    var ov = document.getElementById('ai365FsPresent');
    if (!ov || !PV.t) return;
    var pages = pagesOf(PV.t), cv = canvasOf(PV.t.fmt);
    var s = Math.min(window.innerWidth / cv[0], (window.innerHeight - 72) / cv[1]);
    var fr = ov.querySelector('.ai365-fs-pframe');
    fr.style.width = Math.round(cv[0] * s) + 'px';
    fr.style.height = Math.round(cv[1] * s) + 'px';
    var f = fr.querySelector('iframe');
    f.style.width = cv[0] + 'px'; f.style.height = cv[1] + 'px'; f.style.transform = 'scale(' + s + ')';
    f.srcdoc = (pages[PV.i] && pages[PV.i].html) || '';
    ov.querySelector('.ai365-fs-hud span').textContent = (PV.i + 1) + ' / ' + pages.length;
  }
  function closePresent() { var ov = document.getElementById('ai365FsPresent'); if (ov) ov.classList.remove('on'); PV.t = null; }

  body.addEventListener('click', function (e) {
    if (!FS.active) return;
    var el;
    if ((el = e.target.closest('[data-fs-x]'))) { e.stopPropagation(); closeTab(el.getAttribute('data-fs-x')); return; }
    if ((el = e.target.closest('[data-fs-tab]'))) { selectTab(el.getAttribute('data-fs-tab')); return; }
    if ((el = e.target.closest('[data-fs-item]'))) { if (isNarrow()) FS.treeNarrow = false; openTreeItem(el.getAttribute('data-fs-item')); return; }
    if ((el = e.target.closest('[data-fs-grph]'))) { el.parentElement.classList.toggle('shut'); return; }
    if ((el = e.target.closest('[data-fs-go]'))) {
      e.preventDefault();
      var tg = curTab();
      if (tg && tg.kind === 'web') navigate(tg, el.getAttribute('data-fs-go')); else openWeb(el.getAttribute('data-fs-go'));
      return;
    }
    if ((el = e.target.closest('[data-fs-pg]'))) { gotoPage(curTab(), +el.getAttribute('data-fs-pg')); return; }
    if ((el = e.target.closest('[data-fs-zoom]'))) {
      var tz = curTab(), z = el.getAttribute('data-fs-zoom');
      tz.zoom = z === 'fit' ? 'fit' : +z;
      closeMenus(); renderBar(); scaleStage();
      return;
    }
    if ((el = e.target.closest('[data-fs-more]'))) {
      var tm = curTab(), m = el.getAttribute('data-fs-more');
      closeMenus();
      if (m === 'code') { tm.view = tm.view === 'code' ? 'page' : 'code'; renderBar(); renderStage(); }
      else if (m === 'find') {
        if (isNarrow()) FS.treeNarrow = true; else { FS.tree = true; savePref(); }
        renderTabs(); renderTree();
        var on = document.querySelector('#ai365FsTreeL .ai365-fs-it.on');
        if (on && on.scrollIntoView) on.scrollIntoView({ block: 'center' });
        setTimeout(scaleStage, 0);
      }
      return;
    }
    if ((el = e.target.closest('[data-fs]'))) {
      var a = el.getAttribute('data-fs'), t = curTab();
      if (a === 'zoom' || a === 'more') {
        var menu = el.parentElement.querySelector('.ai365-fs-menu');
        var was = menu && menu.classList.contains('on');
        closeMenus();
        if (menu && !was) menu.classList.add('on');
        return;
      }
      closeMenus();
      if (a === 'wide') { FS.wide = !FS.wide; savePref(); applyWide(FS.wide); renderTabs(); setTimeout(function () { renderTabs(); renderTree(); scaleStage(); }, 320); return; }
      if (a === 'tree') {
        if (isNarrow()) FS.treeNarrow = !FS.treeNarrow; else { FS.tree = !FS.tree; savePref(); }
        renderTabs(); renderTree(); setTimeout(scaleStage, 0); return;
      }
      if (a === 'close') { hide(); return; }
      if (a === 'newtab') { newWebTab(); return; }
      if (!t) return;
      if (t.kind === 'web') {
        if (a === 'back' && t.hi > 0) { t.hi--; navigate(t, t.hist[t.hi], false); }
        else if (a === 'fwd' && t.hi < t.hist.length - 1) { t.hi++; navigate(t, t.hist[t.hi], false); }
        else if (a === 'reload') loadWeb(t);
        else if (a === 'ext') { if (t.url) window.open(t.url, '_blank', 'noopener'); }
        else if (a === 'ask') attachRef(t);
        return;
      }
      if (a === 'pg-1') gotoPage(t, t.p.cur - 1);
      else if (a === 'pg1') gotoPage(t, t.p.cur + 1);
      else if (a === 'ask') attachRef(t);
      else if (a === 'present') present(t);
      else if (a === 'share') share(t);
      else if (a === 'video') { t.view = 'video'; renderBar(); renderStage(); markRail(t); }
      else if (a === 'cuts') { t.view = 'page'; renderBar(); renderStage(); markRail(t); }
      else if (a === 'reslist') { if (t.sid && typeof ai365OpenSources === 'function') ai365OpenSources(t.sid); }
      else if (a === 'ext') {
        var u = t.kind === 'kn' ? '/api/resources/knowledge/file/' + encodeURIComponent(t.doc) + '#page=' + (parseInt(t.page, 10) || 1)
          : (typeof ai365LocalPreviewUrl === 'function' ? ai365LocalPreviewUrl(t.agentId, t.docId) : '');
        if (u) window.open(u, '_blank', 'noopener');
      }
      return;
    }
    if (!e.target.closest('.ai365-fs-menu')) closeMenus();
  });
  document.addEventListener('click', function (e) {
    if (!e.target.closest || e.target.closest('.ai365-fs-dd')) return;
    closeMenus();
    if (e.target.closest('[data-fs-refx]')) clearRef();
  });
  body.addEventListener('input', function (e) { if (e.target && e.target.id === 'ai365FsFilter') renderTree(); });
  body.addEventListener('submit', function (e) {
    if (!e.target || e.target.id !== 'ai365FsAddr') return;
    e.preventDefault();
    var t = curTab(), inp = document.getElementById('ai365FsAddrIn');
    if (t && t.kind === 'web' && inp) navigate(t, inp.value);
  });

  /* 답변 속 웹 링크 → 창 안 웹 탭(Ctrl · Shift · 가운데 클릭은 종전대로 새 탭). 리소스 목록의 외부 행 · 각주 · OpenUI 링크도 같다
     Web links inside answers → an in-shell web tab (Ctrl, Shift or middle click still open a new tab). External rows of the
     resource list, footnotes and OpenUI links behave the same */
  function plainClick(e) { return e.button === 0 && !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.altKey; }
  document.addEventListener('click', function (e) {
    if (!plainClick(e) || !e.target || !e.target.closest) return;
    var ex = e.target.closest('[data-ai365-exturl]');
    if (ex) {
      var u = ex.getAttribute('data-ai365-exturl');
      if (normUrl(u)) { e.preventDefault(); e.stopImmediatePropagation(); openWeb(u, ex.querySelector('.t') ? ex.querySelector('.t').textContent.replace(/^\d+/, '').trim() : ''); }
      return;
    }
    var fn = e.target.closest('sup.ai365-fn[data-cite]');
    if (fn) {
      var holder = fn.closest('[data-ai365-csid]');
      var src = holder ? srcReg()[holder.getAttribute('data-ai365-csid')] : null;
      var c = src && (src.cites || [])[(+fn.getAttribute('data-cite')) - 1];
      if (c && c.kind === 'external' && normUrl(c.url)) { e.preventDefault(); e.stopImmediatePropagation(); openWeb(c.url, c.title); }
      return;
    }
    var a = e.target.closest('#chatInner .ai-body a[href]');
    if (a && a.closest('.ai365-wg,.ai365-wgs,.ai365-mapx,[data-ai365-wg]')) a = null;   // 위젯 출처 링크는 제외(검토 2026-12-01) / widget source links excluded
    if (a && !a.hasAttribute('download') && /^https?:\/\//i.test(a.getAttribute('href') || '') && !a.closest('.ai365-fs-ref')) {
      e.preventDefault();
      e.stopImmediatePropagation();
      openWeb(a.href, (a.textContent || '').trim().slice(0, 80));
    }
  }, true);
  if (typeof window.ai365OuiLink === 'function') {
    var prevOui = window.ai365OuiLink;
    window.ai365OuiLink = function (url) {
      if (normUrl(url) && /^https?:/i.test(String(url).trim())) { openWeb(String(url).trim()); return; }
      return prevOui.apply(this, arguments);
    };
  }
  body.addEventListener('keydown', function (e) {
    if (!FS.active) return;
    var tab = e.target.closest && e.target.closest('[data-fs-tab]');
    if (tab && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); selectTab(tab.getAttribute('data-fs-tab')); return; }
    if (/INPUT|TEXTAREA|SELECT/.test((e.target && e.target.tagName) || '')) return;
    var t = curTab();
    if (!t || t.kind !== 'doc' || !t.p) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowRight' || e.key === 'PageDown') { e.preventDefault(); gotoPage(t, t.p.cur + 1); }
    if (e.key === 'ArrowUp' || e.key === 'ArrowLeft' || e.key === 'PageUp') { e.preventDefault(); gotoPage(t, t.p.cur - 1); }
  });
  document.addEventListener('keydown', function (e) {
    var ov = document.getElementById('ai365FsPresent');
    if (!ov || !ov.classList.contains('on')) return;
    if (e.key === 'Escape') { e.preventDefault(); closePresent(); }
    else if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown') { e.preventDefault(); pstep(1); }
    else if (e.key === 'ArrowLeft' || e.key === 'PageUp') { e.preventDefault(); pstep(-1); }
  }, true);
  window.addEventListener('resize', function () { if (FS.active) { renderTabs(); renderTree(); scaleStage(); } if (PV.t) pdraw(); });
  panel.addEventListener('transitionend', function (e) {
    if (e.target === panel && e.propertyName === 'width' && FS.active) { renderTabs(); renderTree(); scaleStage(); }
  });

  /* ── adapter 함수 감싸기 / wrapping the adapter functions ── */
  // 문서 생성 패널 → 문서 탭. 상태 객체(AI365_DOC_PANEL)는 adapter 와 같은 모양으로 탭이 들고 있고, 활성 탭의 것이 전역에 걸린다
  // Document-generation panel → a document tab. The tab holds the state object (the AI365_DOC_PANEL shape); the active tab's is the global one
  window.ai365DocOpenPanel = function (meta, state) {
    var key = 'doc:' + meta.doc_id;
    var b = bag();
    var t = b.tabs.find(function (x) { return x.key === key; });
    var p = {
      docId: meta.doc_id, format: meta.format, filename: meta.filename,
      pages: state ? state.doc.pages : (t && t.p ? t.p.pages : []), total: meta.total || 0,
      cur: 0, tab: 'preview', userNav: false, status: state ? 'generating' : ((t && t.p && t.p.status) || 'done'),
    };
    var view = meta.format === 'mp4' && !state ? 'video' : 'page';
    openTab({ key: key, kind: 'doc', docId: meta.doc_id, title: meta.filename || '', fmt: meta.format, p: p, view: view, zoom: t ? t.zoom : 'fit', failed: false });
    setDocPanel(p);
    renderAll();
  };
  // adapter 의 다시 그리기 요청(쪽 도착 · 완료 · 재열기) → 그 문서 탭이 지금 탭이면 그 부분만
  // The adapter's repaint requests (page arrived, done, reopen) → only the affected parts, when that document tab is current
  window.ai365DcPaint = function () {
    if (!FS.active) return;
    var p = docPanel();
    var t = curTab();
    if (!p || !t || t.p !== p) { renderTabs(); return; }
    if (t.fmt === 'mp4' && (p.status === 'done' || p.status === 'partial') && !p.userNav && t.view === 'page' && t.autoVideo !== false) { t.view = 'video'; t.autoVideo = false; }
    var st = document.getElementById('ai365FsStage');
    var pages = pagesOf(t);
    var page = pages[p.cur];
    var sig = page ? t.docId + ':' + p.cur + ':' + sigOf(page) : '';
    renderTabs(); renderBar(); renderRail(false);
    if (!st || st.getAttribute('data-sig') !== sig || t.view !== 'page' || !sig) renderStage();
    markRail(t);
    renderTree();
  };
  window.ai365OpenKnowledgePreview = function (sid, doc, page) {
    if (!doc) return;
    openTab({ key: 'kn:' + doc, kind: 'kn', doc: doc, title: doc, page: parseInt(page, 10) || 1, sid: sid || '' });
  };
  window.ai365OpenLocalPreview = function (sid, agentId, docId, title, page) {
    if (!agentId || !docId) return;
    openTab({ key: 'lo:' + agentId + ':' + docId, kind: 'local', agentId: agentId, docId: docId, title: title || docId, page: parseInt(page, 10) || 0, sid: sid || '' });
  };
  // 다른 화면이 패널을 가져가면 파일 창은 물러난다(탭은 남는다) / when another screen takes the panel, the shell steps aside (tabs stay)
  var prevClose = closeArtifact;
  closeArtifact = window.closeArtifact = function () {
    if (!FS.suppress) deactivate();
    return prevClose.apply(this, arguments);
  };
  var prevOpenArt = openArtifact;
  openArtifact = window.openArtifact = function () { deactivate(); return prevOpenArt.apply(this, arguments); };
  ['ai365OpenSources', 'ai365OpenReport', 'ai365KxExploreOpen'].forEach(function (name) {
    var prev = window[name];
    if (typeof prev !== 'function') return;
    window[name] = function () { deactivate(); return prev.apply(this, arguments); };
  });
  if (window.MutationObserver) {
    new MutationObserver(function () {
      if (FS.active && !document.getElementById('ai365Fs')) deactivate();
      if (FS.active && !panel.classList.contains('open')) deactivate();
    }).observe(body, { childList: true });
    new MutationObserver(function () {
      if (FS.active && !panel.classList.contains('open')) deactivate();
    }).observe(panel, { attributes: true, attributeFilter: ['class'] });
  }
  // 생성 완료 — adapter 는 mp4 가 아니면 다시 그리기를 부르지 않는다. 탭의 생성 중 표시 · 도구를 바로 바꾼다
  // Generation done: the adapter only repaints for mp4, so refresh the tab's generating mark and tools here
  if (typeof window.ai365DocDone === 'function') {
    var prevDone = window.ai365DocDone;
    window.ai365DocDone = function () {
      var r = prevDone.apply(this, arguments);
      if (FS.active) { renderTabs(); renderBar(); renderTree(); }
      return r;
    };
  }
  // 채팅을 바꾸면 그 채팅의 참조 칩을 비운다 · 새 채팅은 이전 '_' 탭을 물려받지 않는다
  // Switching chats clears the reference chip; a new chat never inherits earlier '_' tabs
  if (typeof openChat === 'function') {
    var prevOpenChat = openChat;
    openChat = window.openChat = function () { clearRef(); return prevOpenChat.apply(this, arguments); };
  }
  // 언어를 바꾸면 열린 파일 창 · 참조 칩을 그 언어로 다시 그린다(글자는 사전이 아니라 이 파일이 고른다)
  // A language switch redraws the open shell and the reference chip (labels come from this file, not the dictionary)
  if (typeof ai365ApplyLang === 'function') {
    var prevLang = ai365ApplyLang;
    ai365ApplyLang = window.ai365ApplyLang = function () {
      var r = prevLang.apply(this, arguments);
      if (FS.active) { body.innerHTML = shellHtml(); renderAll(); }
      if (FS.ref && FS.ref.kind) paintRef();
      return r;
    };
  }
  if (typeof openBlankChat === 'function') {
    var prevBlank = openBlankChat;
    openBlankChat = window.openBlankChat = function () { clearRef(); delete FS.chats._; return prevBlank.apply(this, arguments); };
  }

  /* ── 모양 / styles ── */
  var css = [
    '.artifact-panel.open.ai365-fs-mode{width:62%;}',
    '.artifact-panel.open.ai365-fs-mode.ai365-fs-wide{width:max(62%,calc(100% - 400px));}',
    '.artifact-panel.ai365-fs-mode .artifact-head{display:none;}',
    '.artifact-panel.ai365-fs-mode .artifact-body{padding:0;overflow:hidden;display:flex;flex-direction:column;min-width:0;}',
    '.ai365-fs{flex:1;min-height:0;display:flex;flex-direction:column;background:#fff;min-width:520px;}',
    '.ai365-fs-tabbar{height:44px;flex:none;display:flex;align-items:flex-end;gap:2px;padding:0 8px;background:var(--sidebar-bg,#F6F8FD);border-bottom:1px solid var(--border-2,#DCE0EB);}',
    '.ai365-fs-tabs{display:flex;gap:2px;min-width:0;overflow-x:auto;scrollbar-width:none;}',
    '.ai365-fs-tabs::-webkit-scrollbar{display:none;}',
    '.ai365-fs-tab{display:flex;align-items:center;gap:7px;height:36px;max-width:230px;padding:0 6px 0 10px;border:1px solid transparent;border-bottom:0;border-radius:10px 10px 0 0;color:var(--ink-3,#5D616A);font-size:13px;white-space:nowrap;flex:none;cursor:pointer;}',
    '.ai365-fs-tab:hover{background:var(--soft-3,#E7EBF6);}',
    '.ai365-fs-tab.on{background:#fff;border-color:var(--border-2,#DCE0EB);color:var(--ink,#21242C);font-weight:600;height:37px;margin-bottom:-1px;}',
    '.ai365-fs-tab .nm{overflow:hidden;text-overflow:ellipsis;}',
    '.ai365-fs-tab .x{width:20px;height:20px;border-radius:6px;display:inline-flex;align-items:center;justify-content:center;color:var(--muted,#6C707A);opacity:0;}',
    '.ai365-fs-tab .x svg{width:13px;height:13px;}',
    '.ai365-fs-tab:hover .x,.ai365-fs-tab.on .x,.ai365-fs-tab:focus-visible .x{opacity:1;}',
    '.ai365-fs-tab .x:hover{background:var(--border-2,#DCE0EB);}',
    '.ai365-fs-spin{width:14px!important;height:14px!important;border-width:2px!important;flex:none;}',
    '.ai365-fs-sp{flex:1;}',
    '.ai365-fs-tb{width:30px;height:30px;flex:none;margin-bottom:6px;border:0;border-radius:8px;background:none;color:var(--ink-3,#5D616A);display:inline-flex;align-items:center;justify-content:center;cursor:pointer;}',
    '.ai365-fs-tb:hover{background:var(--soft-3,#E7EBF6);}',
    '.ai365-fs-tb.on{color:var(--primary,#4450CE);background:var(--primary-soft,#F2F6FF);}',
    '.ai365-fs-ic{width:18px;height:18px;border-radius:5px;flex:none;display:inline-flex;align-items:center;justify-content:center;color:#fff;font-size:10px;font-weight:700;line-height:1;}',
    '.ai365-fs-ic.pptx{background:#D2532F;}.ai365-fs-ic.docx{background:#2B5CC4;}.ai365-fs-ic.xlsx{background:#1F7A4D;}.ai365-fs-ic.pdf{background:#C8312B;}',
    '.ai365-fs-ic.mp4{background:#7B4BD6;}.ai365-fs-ic.img{background:#0F8A9D;}.ai365-fs-ic.local{background:var(--orange,#F59E0B);}.ai365-fs-ic.web{background:var(--ink-3,#5D616A);}',
    '.ai365-fs-bar{height:48px;flex:none;display:flex;align-items:center;gap:8px;padding:0 12px 0 16px;border-bottom:1px solid var(--border-2,#DCE0EB);min-width:0;}',
    '.ai365-fs-crumbs{flex:1;min-width:60px;display:flex;align-items:center;gap:6px;font-size:13px;color:var(--muted,#6C707A);white-space:nowrap;overflow:hidden;}',
    '.ai365-fs-crumbs .sl{color:var(--muted-2,#9FA3AD);}',
    '.ai365-fs-crumbs b{color:var(--ink-2,#3E424B);font-weight:700;overflow:hidden;text-overflow:ellipsis;}',
    '.ai365-fs-tools{display:flex;align-items:center;gap:4px;flex:none;}',
    '.ai365-fs-tool{height:32px;display:inline-flex;align-items:center;gap:6px;padding:0 11px;border:1px solid var(--border,#CDD1DC);border-radius:9999px;background:#fff;color:var(--ink-2,#3E424B);font-size:13px;font-weight:600;white-space:nowrap;cursor:pointer;}',
    '.ai365-fs-tool:hover:not(:disabled){background:var(--sidebar-bg,#F6F8FD);}',
    '.ai365-fs-tool:disabled{opacity:.45;cursor:default;}',
    '.ai365-fs-tool.ico{width:32px;padding:0;justify-content:center;}',
    '.ai365-fs-sep{width:1px;height:20px;background:var(--border-2,#DCE0EB);margin:0 4px;}',
    '.ai365-fs-pager{display:inline-flex;align-items:center;gap:2px;font-size:12.5px;color:var(--ink-3,#5D616A);font-variant-numeric:tabular-nums;margin-right:4px;}',
    '.ai365-fs-pager button{width:26px;height:26px;border:0;border-radius:7px;background:none;color:var(--ink-3,#5D616A);display:inline-flex;align-items:center;justify-content:center;cursor:pointer;}',
    '.ai365-fs-pager button:hover:not(:disabled){background:var(--soft-3,#E7EBF6);}',
    '.ai365-fs-pager button:disabled{opacity:.35;cursor:default;}',
    '.ai365-fs-dd{position:relative;display:inline-flex;}',
    '.ai365-fs-menu{position:absolute;top:38px;right:0;min-width:168px;background:#fff;border:1px solid var(--border-2,#DCE0EB);border-radius:12px;box-shadow:var(--shadow-pop,0 8px 16px rgba(21,19,82,.14));padding:6px;z-index:30;display:none;}',
    '.ai365-fs-menu.on{display:block;}',
    '.ai365-fs-menu button{display:block;width:100%;text-align:left;border:0;background:none;padding:8px 10px;border-radius:8px;font-size:13px;color:var(--ink-2,#3E424B);cursor:pointer;white-space:nowrap;}',
    '.ai365-fs-menu button:hover{background:var(--sidebar-bg,#F6F8FD);}',
    '.ai365-fs-menu button.cur{color:var(--primary,#4450CE);font-weight:600;}',
    '.ai365-fs-main{flex:1;min-height:0;display:flex;position:relative;}',
    '.ai365-fs.narrow .ai365-fs-tree{position:absolute;right:0;top:0;bottom:0;z-index:6;box-shadow:var(--shadow-pop,0 8px 16px rgba(21,19,82,.14));}',
    '.ai365-fs-rail{width:164px;flex:none;border-right:1px solid var(--border-2,#DCE0EB);overflow-y:auto;padding:12px 12px 20px;background:#fff;}',
    '.ai365-fs-rail[hidden]{display:none;}',
    '.ai365-fs-rail h6{margin:0 0 10px;font-size:12.5px;font-weight:600;color:var(--muted,#6C707A);}',
    '.ai365-fs-th{display:flex;align-items:flex-start;gap:6px;width:100%;margin:0 0 12px;padding:0;border:0;background:none;text-align:left;cursor:pointer;}',
    '.ai365-fs-th em{font-style:normal;font-size:12px;color:var(--muted,#6C707A);width:14px;flex:none;text-align:right;padding-top:2px;}',
    '.ai365-fs-th .box{position:relative;display:block;overflow:hidden;border:1px solid var(--border-2,#DCE0EB);border-radius:8px;background:#fff;}',
    '.ai365-fs-th .box iframe{position:absolute;left:0;top:0;border:0;transform-origin:0 0;pointer-events:none;background:#fff;}',
    '.ai365-fs-th.on .box{border:2px solid var(--primary,#4450CE);box-shadow:0 0 0 3px var(--primary-soft,#F2F6FF);}',
    '.ai365-fs-th:focus-visible .box{outline:2px solid var(--primary,#4450CE);outline-offset:2px;}',
    '.ai365-fs-stage{flex:1;min-width:0;overflow:auto;background:#F1F3F8;position:relative;}',
    '.ai365-fs-stage.k-kn,.ai365-fs-stage.k-local{overflow:hidden;background:#fff;display:flex;}',
    '.ai365-fs-page{position:relative;margin:28px auto;overflow:hidden;border-radius:6px;box-shadow:0 6px 24px rgba(20,30,80,.12);background:#fff;}',
    '.ai365-fs-page iframe{position:absolute;left:0;top:0;border:0;transform-origin:0 0;background:#fff;}',
    '.ai365-fs-pdf{flex:1;width:100%;height:100%;border:0;}',
    '.ai365-fs-text{flex:1;overflow:auto;padding:20px 24px;}',
    '.ai365-fs-load{min-height:320px;height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:16px;color:var(--muted,#6C707A);font-size:14px;}',
    '.ai365-fs-load .spinner{width:32px;height:32px;border-width:3px;}',
    '.ai365-fs-code{margin:20px;}',
    '.ai365-fs-xl{margin:20px;background:#fff;border:1px solid var(--border-2,#DCE0EB);border-radius:10px;overflow:hidden;}',
    '.ai365-fs-xl .grid-wrap{max-height:none;}',
    '.ai365-fs-sheets{display:flex;gap:2px;padding:6px 8px;border-top:1px solid var(--border-2,#DCE0EB);background:var(--table-head,#EFF2FA);}',
    '.ai365-fs-sheets button{border:0;background:none;padding:4px 12px;border-radius:6px;font-size:12.5px;color:var(--ink-3,#5D616A);cursor:pointer;}',
    '.ai365-fs-sheets button.on{background:#fff;color:#1F7A4D;font-weight:700;}',
    '.ai365-fs-video{padding:24px;}',
    '.ai365-fs-tree{width:244px;flex:none;border-left:1px solid var(--border-2,#DCE0EB);background:#fff;display:flex;flex-direction:column;min-height:0;}',
    '.ai365-fs-tree[hidden]{display:none;}',
    '.ai365-fs-tree-h{padding:12px 12px 8px;display:flex;flex-direction:column;gap:8px;}',
    '.ai365-fs-tree-h b{display:flex;align-items:center;gap:6px;font-size:13px;color:var(--ink-2,#3E424B);}',
    '.ai365-fs-filter{display:flex;align-items:center;gap:6px;height:30px;padding:0 10px;border:1px solid var(--border,#CDD1DC);border-radius:8px;color:var(--muted,#6C707A);}',
    '.ai365-fs-filter:focus-within{border-color:var(--primary,#4450CE);}',
    '.ai365-fs-filter input{flex:1;min-width:0;border:0;outline:none;font:inherit;font-size:12.5px;background:none;}',
    '.ai365-fs-tree-l{flex:1;overflow-y:auto;padding:0 8px 16px;}',
    '.ai365-fs-grp{margin-top:6px;}',
    '.ai365-fs-grp-h{display:flex;align-items:center;gap:6px;width:100%;border:0;background:none;padding:6px;font-size:12.5px;font-weight:600;color:var(--ink-3,#5D616A);cursor:pointer;text-align:left;}',
    '.ai365-fs-grp-h i{font-style:normal;font-weight:400;color:var(--muted,#6C707A);}',
    '.ai365-fs-grp-h svg{transition:transform .15s;}',
    '.ai365-fs-grp.shut .ai365-fs-grp-h svg{transform:rotate(-90deg);}',
    '.ai365-fs-grp.shut .ai365-fs-items{display:none;}',
    '.ai365-fs-it{display:flex;align-items:center;gap:8px;width:100%;border:0;background:none;padding:6px 8px 6px 20px;border-radius:8px;font-size:13px;color:var(--ink-2,#3E424B);text-align:left;cursor:pointer;}',
    '.ai365-fs-it span:last-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
    '.ai365-fs-it:hover{background:var(--sidebar-bg,#F6F8FD);}',
    '.ai365-fs-it.on{background:var(--primary-soft,#F2F6FF);color:var(--primary,#4450CE);font-weight:600;}',
    '.ai365-fs-empty{padding:12px 8px;font-size:12.5px;line-height:1.5;color:var(--muted,#6C707A);}',
    '.ai365-fs-ref{display:flex;margin:0 0 6px;}',
    '.ai365-fs-ref-tag{display:inline-flex;align-items:center;gap:6px;max-width:100%;height:28px;padding:0 6px 0 10px;border-radius:9999px;background:var(--primary-soft,#F2F6FF);color:var(--primary,#4450CE);font-size:13px;font-weight:600;}',
    '.ai365-fs-ref-tag span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
    '.ai365-fs-ref-tag button{width:20px;height:20px;border:0;border-radius:9999px;background:none;color:inherit;display:inline-flex;align-items:center;justify-content:center;cursor:pointer;flex:none;}',
    '.ai365-fs-ref-tag button svg{width:12px;height:12px;}',
    '.ai365-fs-ref-tag button:hover{background:var(--soft-2,#E4EDFF);}',
    '.ai365-fs-present{position:fixed;inset:0;z-index:9000;background:#0B0D18;display:none;align-items:center;justify-content:center;}',
    '.ai365-fs-present.on{display:flex;}',
    '.ai365-fs-pframe{position:relative;overflow:hidden;}',
    '.ai365-fs-pframe iframe{position:absolute;left:0;top:0;border:0;transform-origin:0 0;background:#fff;}',
    '.ai365-fs-hud{position:absolute;left:50%;bottom:18px;transform:translateX(-50%);display:flex;align-items:center;gap:10px;padding:6px 12px;border-radius:9999px;background:rgba(255,255,255,.12);color:#fff;font-size:13px;font-variant-numeric:tabular-nums;}',
    '.ai365-fs-hud button{width:30px;height:30px;border:0;border-radius:50%;background:none;color:#fff;display:inline-flex;align-items:center;justify-content:center;cursor:pointer;}',
    '.ai365-fs-hud button:hover{background:rgba(255,255,255,.16);}',
    '.ai365-fs-ic.web svg{width:11px;height:11px;}',
    '.ai365-fs-nav{display:flex;gap:2px;flex:none;}',
    '.ai365-fs-nav button{width:30px;height:30px;border:0;border-radius:8px;background:none;color:var(--ink-3,#5D616A);display:inline-flex;align-items:center;justify-content:center;cursor:pointer;}',
    '.ai365-fs-nav button:hover:not(:disabled){background:var(--soft-3,#E7EBF6);}',
    '.ai365-fs-nav button:disabled{opacity:.35;cursor:default;}',
    '.ai365-fs-addr{flex:1;min-width:120px;display:flex;align-items:center;gap:8px;height:32px;padding:0 12px;border:1px solid var(--border,#CDD1DC);border-radius:9999px;background:var(--sidebar-bg,#F6F8FD);}',
    '.ai365-fs-addr:focus-within{background:#fff;border-color:var(--primary,#4450CE);}',
    '.ai365-fs-addr .lock{display:inline-flex;color:var(--muted,#6C707A);}',
    '.ai365-fs-addr input{flex:1;min-width:0;border:0;outline:none;background:none;font:inherit;font-size:13px;color:var(--ink,#21242C);}',
    '.ai365-fs-badge{flex:none;font-size:11.5px;font-weight:600;padding:3px 9px;border-radius:9999px;background:var(--table-head,#EFF2FA);color:var(--ink-3,#5D616A);white-space:nowrap;}',
    '.ai365-fs-badge.rd{background:#FFF4E0;color:#8A5300;}',
    '.ai365-fs-stage.k-web{overflow:hidden;background:#fff;}',
    '.ai365-fs-web{position:absolute;inset:0;display:flex;flex-direction:column;background:#fff;}',
    '.ai365-fs-webframe{flex:1;width:100%;border:0;background:#fff;}',
    '.ai365-fs-notice{flex:none;display:flex;align-items:center;gap:8px;padding:8px 16px;background:#FFF8EA;border-bottom:1px solid #F1E2C2;font-size:12.5px;color:#7A5200;}',
    '.ai365-fs-notice svg{flex:none;}',
    '.ai365-fs-notice span{flex:1;min-width:0;}',
    '.ai365-fs-notice button{flex:none;height:26px;padding:0 10px;border:1px solid #E4CC9A;border-radius:9999px;background:#fff;font:inherit;font-size:12px;font-weight:600;color:#7A5200;cursor:pointer;}',
    '.ai365-fs-reader{flex:1;overflow-y:auto;}',
    '.ai365-fs-reader article{max-width:700px;margin:0 auto;padding:36px 24px 64px;color:#222;}',
    '.ai365-fs-reader .site{font-size:12.5px;color:var(--muted,#6C707A);margin-bottom:10px;}',
    '.ai365-fs-reader h1{font-size:26px;line-height:1.35;margin:0 0 12px;text-wrap:balance;}',
    '.ai365-fs-reader .by{font-size:13px;color:var(--muted,#6C707A);margin-bottom:22px;}',
    '.ai365-fs-reader h2{font-size:19px;line-height:1.4;margin:26px 0 10px;}',
    '.ai365-fs-reader p,.ai365-fs-reader li{font-size:15.5px;line-height:1.8;margin:0 0 14px;}',
    '.ai365-fs-reader ul{padding-left:22px;margin:0 0 14px;}',
    '.ai365-fs-reader li{margin-bottom:6px;}',
    '.ai365-fs-reader p.cap{font-size:13px;color:var(--muted,#6C707A);}',
    '.ai365-fs-reader blockquote{margin:16px 0;padding:4px 16px;border-left:3px solid var(--border,#CDD1DC);color:var(--ink-3,#5D616A);}',
    '.ai365-fs-reader pre{white-space:pre-wrap;background:var(--sidebar-bg,#F6F8FD);border-radius:8px;padding:12px;font-size:13px;}',
    '.ai365-fs-reader a{color:var(--primary,#4450CE);text-decoration:none;}',
    '.ai365-fs-reader a:hover{text-decoration:underline;}',
    '.ai365-fs-reader .tbl{overflow-x:auto;margin:16px 0;}',
    '.ai365-fs-reader table{border-collapse:collapse;font-size:14px;min-width:60%;}',
    '.ai365-fs-reader td{border-bottom:1px solid var(--border-2,#DCE0EB);padding:7px 10px;font-variant-numeric:tabular-nums;}',
    '.ai365-fs-blank{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;padding:24px;text-align:center;color:var(--ink-3,#5D616A);}',
    '.ai365-fs-blank h3{margin:0;font-size:18px;color:var(--ink-2,#3E424B);}',
    '.ai365-fs-blank p{margin:0;max-width:460px;font-size:13.5px;line-height:1.6;}',
    '.ai365-fs-quick{display:flex;flex-wrap:wrap;justify-content:center;gap:10px;max-width:560px;margin-top:8px;}',
    '.ai365-fs-quick button{display:flex;flex-direction:column;align-items:flex-start;gap:3px;width:170px;padding:12px 14px;border:1px solid var(--border-2,#DCE0EB);border-radius:12px;background:var(--sidebar-bg,#F6F8FD);text-align:left;cursor:pointer;}',
    '.ai365-fs-quick button:hover{background:var(--soft-3,#E7EBF6);}',
    '.ai365-fs-quick b{font-size:13px;color:var(--ink-2,#3E424B);max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
    '.ai365-fs-quick span{font-size:11.5px;color:var(--muted,#6C707A);}',
    '.ai365-fs-err{display:flex;align-items:center;gap:8px;color:var(--ink-2,#3E424B);}',
    '.ai365-fs-rev{display:flex;align-items:center;gap:10px;color:var(--muted,#6C707A);font-size:14px;}',
    '.ai365-fs-rev .spinner{width:16px;height:16px;border-width:2px;}',
    '.ai365-fs-revacts{display:flex;gap:6px;margin-top:10px;flex-wrap:wrap;}',
    '.ai365-fs-revfail{color:var(--danger,#CC2635);}',
    '.ai365-fs-th.busy .box::after{content:"";position:absolute;inset:0;background:rgba(255,255,255,.6) url("data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 width=%2724%27 height=%2724%27 viewBox=%270 0 24 24%27%3E%3Ccircle cx=%2712%27 cy=%2712%27 r=%279%27 fill=%27none%27 stroke=%27%234450CE%27 stroke-width=%273%27 stroke-dasharray=%2740 20%27/%3E%3C/svg%3E") center/22px no-repeat;}',
    '.ai365-fs-badge .ai365-fs-spin{display:inline-block;vertical-align:-2px;}',
    '@media (prefers-reduced-motion:reduce){.ai365-fs-grp-h svg{transition:none;}}',
  ].join('\n');
  var styleEl = document.createElement('style');
  styleEl.id = 'ai365FsStyle';
  styleEl.textContent = css;
  document.head.appendChild(styleEl);

  window.AI365_FS = {
    state: FS,
    open: openTab,
    select: selectTab,
    close: closeTab,
    current: curTab,
    tabs: function () { return bag().tabs.slice(); },
    active: function () { return FS.active; },
    render: renderAll,
    revise: reviseSend,
    undo: undo,
    openWeb: openWeb,
  };
})();
