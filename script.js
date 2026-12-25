'use strict';

(() => {
  const cfg = Object.assign(
    { owner: 'Roager22', repo: 'rusttypos-ru', assetName: 'rusttypos-ru.zip', version: '', updated: '' },
    window.SITE_CONFIG || {}
  );

  const owner = String(cfg.owner || '').trim();
  const repo = String(cfg.repo || '').trim();
  const assetName = String(cfg.assetName || 'rusttypos-ru.zip').trim();
  const releaseBase = 'https://github.com/' + owner + '/' + repo + '/releases';
  const downloadUrl = releaseBase + '/latest/download/' + encodeURIComponent(assetName);

  document.querySelectorAll('[data-download]').forEach((a) => {
    a.href = downloadUrl;
    a.setAttribute('download', assetName);
  });
  document.querySelectorAll('[data-releases]').forEach((a) => {
    a.href = releaseBase;
  });

  function setVersion(version) {
    if (!version) return;
    document.querySelectorAll('[data-version]').forEach((el) => { el.textContent = version; });
  }

  function formatDate(value) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(value || ''));
    return m ? m[3] + '.' + m[2] + '.' + m[1] : String(value || '');
  }

  function setUpdated(value) {
    if (!value) return;
    document.querySelectorAll('[data-updated]').forEach((el) => { el.textContent = formatDate(value); });
  }

  setVersion(cfg.version);
  setUpdated(cfg.updated);

  // Подтягиваем актуальную версию из version.json (обновляется скриптом релиза).
  fetch('version.json', { cache: 'no-store' })
    .then((res) => (res.ok ? res.json() : null))
    .then((data) => {
      if (!data) return;
      setVersion(data.version);
      setUpdated(data.updated);
    })
    .catch(() => { /* оставляем значения из site-config.js */ });

  // Шапка и кнопка «наверх»
  const header = document.getElementById('top');
  const toTop = document.getElementById('to-top');
  function onScroll() {
    const y = window.scrollY || 0;
    if (header) header.classList.toggle('scrolled', y > 8);
    if (toTop) toTop.classList.toggle('visible', y > 620);
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();
  if (toTop) toTop.addEventListener('click', () => window.scrollTo({ top: 0, behavior: 'smooth' }));

  // Мобильное меню
  const nav = document.getElementById('nav');
  const menuBtn = document.getElementById('menu-btn');
  function closeMenu() {
    if (!nav || !menuBtn) return;
    nav.classList.remove('open');
    menuBtn.setAttribute('aria-expanded', 'false');
  }
  if (nav && menuBtn) {
    menuBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      const open = nav.classList.toggle('open');
      menuBtn.setAttribute('aria-expanded', String(open));
    });
    nav.querySelectorAll('a').forEach((a) => a.addEventListener('click', closeMenu));
    document.addEventListener('click', (e) => {
      if (!nav.classList.contains('open')) return;
      if (nav.contains(e.target) || menuBtn.contains(e.target)) return;
      closeMenu();
    });
  }

  // Вкладки Windows / Linux/macOS
  document.querySelectorAll('.tabs').forEach((tabs) => {
    const card = tabs.closest('.code-card');
    if (!card) return;
    tabs.addEventListener('click', (e) => {
      const btn = e.target.closest('.tab');
      if (!btn || !tabs.contains(btn)) return;
      const name = btn.dataset.tab;
      tabs.querySelectorAll('.tab').forEach((t) => {
        const active = t === btn;
        t.classList.toggle('active', active);
        t.setAttribute('aria-selected', active ? 'true' : 'false');
      });
      card.querySelectorAll('.tab-panel').forEach((panel) => {
        panel.classList.toggle('active', panel.dataset.panel === name);
      });
    });
  });

  // Копирование команд
  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (e) {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      let ok = false;
      try { ok = document.execCommand('copy'); } catch (err) { ok = false; }
      ta.remove();
      return ok;
    }
  }

  document.querySelectorAll('[data-copy]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const block = btn.closest('.code-block');
      const code = block ? block.querySelector('code') : null;
      if (!code) return;
      const ok = await copyText(code.textContent.trim());
      const original = btn.textContent;
      btn.textContent = ok ? 'Скопировано' : 'Не удалось';
      btn.classList.toggle('copied', ok);
      setTimeout(() => {
        btn.textContent = original;
        btn.classList.remove('copied');
      }, 1800);
    });
  });

  // Лайтбокс для скриншотов
  const lightbox = document.getElementById('lightbox');
  const lightboxImg = document.getElementById('lightbox-img');
  const lightboxClose = document.getElementById('lightbox-close');
  if (lightbox && lightboxImg && lightboxClose) {
    const openLightbox = (img) => {
      lightboxImg.src = img.currentSrc || img.src;
      lightboxImg.alt = img.alt || '';
      lightbox.hidden = false;
      document.body.style.overflow = 'hidden';
      lightboxClose.focus();
    };
    const closeLightbox = () => {
      lightbox.hidden = true;
      lightboxImg.src = '';
      document.body.style.overflow = '';
    };
    document.querySelectorAll('.shot img, .browser-frame img, .popup-frame img').forEach((img) => {
      img.setAttribute('tabindex', '0');
      img.setAttribute('role', 'button');
      img.addEventListener('click', () => openLightbox(img));
      img.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          openLightbox(img);
        }
      });
    });
    lightboxClose.addEventListener('click', closeLightbox);
    lightbox.addEventListener('click', (e) => { if (e.target === lightbox) closeLightbox(); });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !lightbox.hidden) closeLightbox();
    });
  }
})();
