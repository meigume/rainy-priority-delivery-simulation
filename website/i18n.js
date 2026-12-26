'use strict';

// 显式链接优先。浏览器禁用本地存储时仍可切换当前页面的语言。
(() => {
  const url = new URL(location.href);
  const key = 'rainy-delivery-language';
  let lang = url.searchParams.get('lang');
  if (lang !== 'en' && lang !== 'zh') {
    try { lang = localStorage.getItem(key); }
    catch { lang = null; }
  }
  if (lang !== 'en') lang = 'zh';
  const t = (zh, en) => lang === 'en' ? en : zh;
  window.I18n = {get lang() { return lang; }, t};

  // 只更新标记过的文本节点，保留同一元素内的图标、控件和事件监听器。
  const bindings = [];
  for (const el of document.querySelectorAll('[data-en]')) {
    const node = Array.from(el.childNodes).find(n => n.nodeType === Node.TEXT_NODE && n.data.trim());
    const zh = node.data;
    bindings.push(() => { node.data = t(zh, el.dataset.en); });
  }
  for (const attr of ['aria-label', 'title', 'content']) {
    const name = 'data-en-' + attr;
    for (const el of document.querySelectorAll('[' + name + ']')) {
      const zh = el.getAttribute(attr);
      bindings.push(() => el.setAttribute(attr, t(zh, el.getAttribute(name))));
    }
  }
  const button = document.getElementById('language');
  function translate() {
    document.documentElement.lang = t('zh-CN','en');
    button.lang = t('en','zh-CN');
    button.textContent = t('English','中文');
    button.setAttribute('aria-label', t('Switch to English','切换到中文'));
    for (const update of bindings) update();
  }
  button.addEventListener('click', () => {
    lang = t('en','zh');
    translate();
    window.dispatchEvent(new Event('languagechange-app'));
    try { localStorage.setItem(key, lang); }
    catch { /* 隐私模式下仅保留本页选择。 */ }
    if (location.protocol === 'https:' || location.protocol === 'http:') {
      const current = new URL(location.href);
      current.searchParams.set('lang', lang);
      history.replaceState(history.state, '', current);
    }
  });
  translate();
})();
