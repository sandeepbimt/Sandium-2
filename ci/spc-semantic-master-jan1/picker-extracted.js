// SPDX-License-Identifier: MPL-2.0
// Derived from Brave Android element_picker.html/.ts at 44a84b1.
// Page realm receives no native binding. This paint-only picker never installs CSS.
(() => {
  const cancelKey = '__rawsCancelElementPicker';
  const watchKey = '__rawsWatchElementPicker';
  const readKey = '__rawsReadElementPicker';
  const editKey = '__rawsEditElementPicker';
  if (typeof globalThis[cancelKey] === 'function') globalThis[cancelKey]();
  if (!document.documentElement || document.contentType !== 'text/html') return false;

  const root = document.documentElement;
  const svgNS = 'http://www.w3.org/2000/svg';
  const svgNode = (name, attributes) => {
    const node = document.createElementNS(svgNS, name);
    for (const [key, value] of Object.entries(attributes))
      node.setAttribute(key, String(value));
    return node;
  };
  const cover = document.createElement('div');
  cover.style.cssText = 'position:fixed!important;inset:0!important;z-index:2147483647!important;display:block!important;pointer-events:auto!important;touch-action:pan-y!important;';
  const shadow = cover.attachShadow({mode: 'closed'});
  const style = document.createElement('style');
  style.textContent = "\n  :host {\n    background: transparent;\n    color: black;\n    font: 14px 'Inter Variable', 'Inter', sans-serif;\n    height: 100%;\n    width: 100%;\n    margin: 0;\n    overflow: hidden;\n    --text-color: #1b1b1f;\n    --dynamic-bg-color: color-mix(in srgb, var(--dynamic-color-rgb), var(--text-color) 10%);\n    --dynamic-secondary-btn-bg-color: color-mix(in srgb, var(--dynamic-color-rgb), var(--text-color) 3%);\n\n    --primary: #3E37D4;\n    --title-bar: #f0f0f4;\n    --block-btn-bg-disabled: #46464a33;\n    --block-btn-color-disabled: #21272a80;\n    --button-text: white;\n    --text-area-bg-color: white;\n  }\n\n  @media (prefers-color-scheme: dark) {\n    :host {\n      --text-color: #e3e3e8;\n\n      --primary: #C1C4FF;\n      --title-bar: #303034;\n      --block-btn-bg-disabled: #ebeef033;\n      --block-btn-color-disabled: #ebeef080;\n      --button-text: #251491;\n      --text-area-bg-color: var(--dynamic-bg-color);\n    }\n  }\n\n  #rules-box {\n    height: 8em;\n    margin-bottom: 5px;\n    background-color: #fff;\n    border-radius: .1em;\n    display: none;\n  }\n\n  .desktop.minimized>#rules-box {\n    display: none !important;\n  }\n\n  #rules-box>textarea {\n    box-sizing: border-box;\n    height: 100%;\n    width: 100%;\n    resize: none;\n    border: none;\n    padding: 5px;\n    overflow: auto;\n    overflow-wrap: break-word;\n    background-color: var(--text-area-bg-color);\n    color: var(--text-color);\n  }\n\n  #main-section {\n    background-color: var(--theme-background-color);\n    border-radius: 16px;\n    color-scheme: light only;\n    bottom: 4px;\n    left: unset;\n    right: 4px;\n    width: min(360px, calc(100vw - 32px));\n    box-sizing: border-box;\n    padding-top: 56px;\n    padding-right: 16px;\n    padding-left: 16px;\n    position: fixed;\n    opacity: 1;\n    height: auto;\n  }\n\n  #main-section.minimized.desktop {\n    width: 56px;\n    padding: 0px;\n    height: 56px;\n    min-width: auto;\n    border-radius: 12px;\n    background-color: var(--primary);\n  }\n\n  #main-section.minimized:not(.desktop) {\n    width: 30px;\n    padding: 0px;\n    height: 30px;\n    margin-inline: auto;\n    margin-bottom: 24px;\n    margin-right: 24px;\n    border-radius: 28px;\n    background-color: var(--dynamic-color-rgb);\n  }\n\n  #main-section.minimized .card-header {\n    display: none;\n  }\n\n  #main-section.minimized .minimized-icon {\n    display: block;\n    height: 18px;\n    width: 18px;\n    cursor: pointer;\n    margin: 6px;\n  }\n\n  #main-section.minimized .minimized-icon path {\n    fill: var(--primary);\n  }\n\n  #main-section.minimized.desktop .minimized-icon {\n    height: 25px;\n    width: 25px;\n    margin: 15px;\n  }\n\n  #main-section.minimized.desktop .minimized-icon path {\n    fill: var(--dynamic-color-rgb);\n  }\n\n  #main-section.minimized.desktop #slider-container,\n  #main-section.minimized #buttons {\n    display: none;\n  }\n\n  @media (orientation: portrait) {\n    #main-section:not(.desktop) {\n      bottom: 0;\n      right: 0;\n      left: 0;\n      border-radius: 28px 28px 0 0;\n      padding-top: 41px;\n      border: none;\n      width: 100%;\n    }\n  }\n\n  @media (orientation: landscape) {\n    #main-section:not(.desktop) {\n      padding-top: 36px;\n    }\n  }\n\n\n  .card-header {\n    position: absolute;\n    top: 0;\n    left: 0;\n    width: 100%;\n    height: 28px;\n    display: flex;\n    justify-content: center;\n    align-items: center;\n    border-radius: 16px 16px 0 0;\n  }\n\n  .desktop .card-header {\n    height: 48px;\n    justify-content: right;\n    background-color: var(--dynamic-bg-color);\n    color: var(--text-color);\n  }\n\n  .collapse-button {\n    width: 30px;\n    height: 30px;\n    background-color: var(--dynamic-color-rgb);\n    border-radius: 15px;\n    margin-bottom: 28px;\n    border: 1px solid var(--primary);\n  }\n\n  .desktop .collapse-button {\n      display: none;\n  }\n\n  #title {\n    display: none;\n  }\n\n  .desktop #title {\n    display: block;\n    flex-grow: 1;\n    text-align: left;\n    padding-left: 16px;\n    padding-right: 16px;\n    font-size: 16px;\n    font-weight: 400;\n    color: var(--text-color);\n  }\n\n  .desktop #btn-quit,\n  .minimize-dlg-btn,\n  .close-dlg-btn {\n    display: none;\n  }\n\n  .desktop .minimize-dlg-btn,\n  .desktop .close-dlg-btn {\n    display: block;\n  }\n\n  .title-control-btn svg {\n    width: 25px;\n    height: 25px;\n    margin-right: 20px;\n    cursor: pointer;\n    position: unset;\n  }\n\n  .minimized-icon {\n    display: none;\n  }\n\n  #main-section input {\n    width: calc(100% - 4px);\n  }\n\n  #buttons {\n    display: flex;\n    justify-content: space-between;\n    flex-direction: column;\n  }\n\n  .buttons-line {\n    display: flex;\n    justify-content: space-between;\n    flex-direction: row;\n    padding-bottom: 16px;\n  }\n\n  .button {\n    min-height: 36px;\n    justify-content: center;\n    align-items: center;\n    border-radius: 16px;\n    font-size: 12px;\n    font-weight: 600;\n    flex-grow: 1;\n    border-width: 0px;\n    margin: 3px;\n  }\n\n  .block-button {\n    background-color: var(--primary);\n    color: var(--button-text);\n  }\n\n  .block-button.disabled {\n    background: var(--block-btn-bg-disabled);\n    color: var(--block-btn-color-disabled);\n  }\n\n  .secondary-button {\n    background-color: var(--dynamic-secondary-btn-bg-color);\n    cursor: pointer;\n    padding: 4px 6px;\n    flex-grow: 1;\n    border-width: 0px;\n    color: var(--primary);\n  }\n\n  .secondary-button-bordered {\n    border-width: 1px;\n    border-color: #4036d3;\n  }\n\n  svg {\n    cursor: crosshair;\n    box-sizing: border-box;\n    height: 100%;\n    width: 100%;\n    top: 0;\n    left: 0;\n    position: absolute;\n  }\n\n  .collapse-button svg {\n    position: static;\n  }\n  .collapse-button svg path{\n    fill: var(--primary);\n  }\n\n  #darken {\n    fill: rgba(0, 0, 0, 0.5);\n  }\n\n  #slider-container {\n    padding-bottom: 10px;\n    padding-top: 10px;\n    padding-left: 4px;\n    padding-right: 6px;\n  }\n\n  .target {\n    stroke: #3d39c8;\n    stroke-width: 2px;\n    fill: rgba(121, 116, 224, 0.25);\n  }\n\n  input[type=\"range\"] {\n    appearance: none;\n    width: 100%;\n    height: 10px;\n    background: transparent;\n    margin: 10px 0;\n    cursor: pointer;\n  }\n\n  input[type=\"range\"]::-webkit-slider-runnable-track {\n    width: 100%;\n    height: 10px;\n    border-radius: 5px;\n    transition: background-image 0.2s ease-in-out;\n    background-image:\n        linear-gradient(to right,\n            transparent calc(100%/3 - 1px), var(--theme-background-color) calc(100%/3 - 1px), var(--theme-background-color) calc(100%/3 + 1px), transparent calc(100%/3 + 1px),\n            transparent calc(200%/3 - 1px), var(--theme-background-color) calc(200%/3 - 1px), var(--theme-background-color) calc(200%/3 + 1px), transparent calc(200%/3 + 1px)\n        ),\n        linear-gradient(to right, var(--primary) 0%, var(--primary) var(--value, 0%), transparent var(--value, 0%), transparent 100%);\n    background-size: 100% 100%, 100% 100%;\n    background-position: center, center;\n    background-repeat: no-repeat, no-repeat;\n    background-color: var(--dynamic-bg-color);\n  }\n\n  input[type=\"range\"]::-webkit-slider-thumb {\n    -webkit-appearance: none;\n    border: 2px solid var(--primary);\n    height: 24px;\n    width: 24px;\n    border-radius: 50%;\n    background: var(--primary);\n    margin-top: -7px;\n    box-shadow: 0 2px 5px rgba(0, 0, 0, 0.2);\n    transition: background 0.2s ease-in-out, border-color 0.2s ease-in-out;\n  }\n";
  const svg = svgNode('svg', {id: 'picker-ui', 'aria-hidden': 'true'});
  const defs = svgNode('defs', {});
  const mask = svgNode('mask', {id: 'highlight-mask'});
  mask.append(svgNode('rect', {x: 0, y: 0, width: '100%', height: '100%', fill: 'white'}));
  defs.append(mask);
  const tint = svgNode('rect', {id: 'darken', x: 0, y: 0, width: '100%',
                               height: '100vh', mask: 'url(#highlight-mask)'});
  svg.append(defs, tint);
  shadow.append(style, svg);

  // Explicit manual picking is independent of automatic cosmetics.
  const identifier = /^[A-Za-z_][A-Za-z_0-9-]{0,63}$/;
  const safeTag = /^[a-z][a-z0-9-]{0,30}$/;
  const maxSelectorBytes = 4096;
  const maxRevision = 65535;
  const maxPicks = 12;
  let picked = [], undoStack = [], initialTap = null, waitForChange = null;
  let done = false, preview = false, redraw = 0, watchdog, revision = 1;
  let previewEffects = [];
  // A typed observation is bound to each exact selected node. The optional
  // three-byte prefix fits the existing IPC size budget; oversized selectors
  // remain site-only. No label, URL, class, or DOM record crosses the bridge.
  // A finite semantic observation, never a selector generator or exported DOM record.
  // 1 newsletter, 2 app, 3 share, 4 feedback, 5 news, 6 promo, 7 mini video, 8 ad.
  function semanticMasterType(e) {
    if (!(e instanceof Element) || !e.isConnected || e.getRootNode() !== document ||
        e === document.body || e === document.documentElement || e.shadowRoot ||
        e.matches('[hidden],[inert],[disabled],[aria-current],[aria-expanded="true"],[aria-haspopup],[aria-controls],[aria-pressed],[contenteditable],[tabindex]') ||
        e.closest('form,fieldset,input,textarea,select,dialog,[role="dialog"],[role="alertdialog"],[aria-modal="true"],[contenteditable],[inert]')) return 0;
    const norm = x => String(x || '').normalize('NFC').replace(/\s+/g,' ').trim().toLowerCase();
    const identity = n => String((n.id||'')+' '+(n.getAttribute('class')||'')+' '+(n.getAttribute('aria-label')||'')).slice(0,300)
        .replace(/([a-z0-9])([A-Z])/g,'$1 $2').replace(/[^a-zA-Z0-9]+/g,' ').toLowerCase();
    const veto = /(?:^| )(?:paywall|pay wall|login|log in|signin|sign in|account|checkout|payment|captcha|turnstile|auth|authentication|consent|cookie preferences|age gate|verification|settings|order entry|trade order|cart|basket|access gate|password|security)(?: |$)/;
    const vetoCopy = /(?:sign\s*in\s*to|log\s*in\s*to|continue\s+reading|unlock\s+(?:this|the|full)|subscribe\s+to\s+(?:read|continue|access)|members?\s+only|subscribers?\s+only|payment\s+required|age\s+verification|accept\s+(?:all\s+)?cookies|confirm\s+(?:order|purchase|payment)|place\s+(?:an?\s+)?order)/i;
    let dock=false;
    for(let a=e,i=0;a&&a!==document.body&&i<5;a=a.parentElement,++i) {
      if(veto.test(identity(a)) || a.matches('[aria-busy="true"],[data-loading],[data-state="loading"],[aria-expanded="true"]')) return 0;
      const s=getComputedStyle(a);
      if(s.display==='none'||s.visibility!=='visible'||Number(s.opacity)===0)return 0;
      if(i<4&&(s.position==='fixed'||s.position==='sticky'))dock=true;
    }
    const box=e.getBoundingClientRect();
    if(!(box.width>=8&&box.height>=8&&box.right>0&&box.left<innerWidth&&box.bottom>0&&box.top<innerHeight)||
       box.width>innerWidth+4||box.height>Math.min(240,innerHeight*.48)||e.childElementCount>8)return 0;
    let text='',n,count=0,links=[],controls=[],videos=[],protectedChild=false,pending=false;
    const walk=document.createTreeWalker(e,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT);
    const inspectNode=x=>{
      if(x.nodeType===Node.TEXT_NODE){
        const v=x.nodeValue||'';if(text.length+v.length>220)return false;text+=' '+v;return true;
      }
      if(x.matches('form,input,textarea,select,fieldset,dialog,nav,[role="navigation"],iframe,object,embed,canvas,audio,[inert],[contenteditable],[aria-haspopup],[aria-controls],[aria-current],[aria-expanded="true"],[tabindex],[role="dialog"],[role="menuitem"]'))protectedChild=true;
      if(x.matches('[aria-busy="true"],[data-loading],[data-src],[data-lazy-src],[data-placeholder],[loading="lazy"],.loading,.skeleton,.placeholder'))pending=true;
      if(x.matches('a[href]'))links.push(x);
      if(x.matches('a[href],button,[role="button"]'))controls.push(x);
      if(x.matches('video'))videos.push(x);
      return !veto.test(identity(x));
    };
    if(!inspectNode(e))return 0;
    while((n=walk.nextNode()))if(++count>64||!inspectNode(n))return 0;
    if(protectedChild||pending||vetoCopy.test(text)||controls.length>5||videos.length>1)return 0;
    const label=x=>{
      const a=x.getAttribute('aria-label')||'', t=x.getAttribute('title')||'';
      if(a.length>100||t.length>100)return '';
      let r='',k=0,v;const w=document.createTreeWalker(x,NodeFilter.SHOW_TEXT);
      while((v=w.nextNode())){if(++k>12||r.length+(v.nodeValue||'').length>100)return '';r+=v.nodeValue||'';}
      // Visible text takes precedence; icon-only control may use its authored label.
      return norm(r||a||t);
    };
    const url=x=>{try{const a=x.getAttribute('href')||'';if(!a||a.length>512)return null;return new URL(a,document.baseURI);}catch{return null;}};
    const appLabel=x=>/^(?:get (?:the |our )?apps?|install (?:the |our )?app|download (?:the |our )?app|open (?:the |our )?app|(?:read|watch|open) (?:in|on) (?:the |our )?app|इंस्टॉल ऐप|ऐप इंस्टॉल करें|ऐप में पढ़ें|ऐप डाउनलोड करें|ऐप खोलें)$/i.test(label(x));
    const appRoute=x=>{const u=url(x);return !!u&&(
      u.protocol==='market:'||u.protocol==='intent:'||
      u.protocol==='https:'&&((u.hostname==='play.google.com'&&u.pathname==='/store/apps/details')||
        (u.hostname==='apps.apple.com'&&u.pathname.includes('/app/'))||
        /(?:^|\.)(?:sng\.link|page\.link|app\.link|onelink\.me)$/.test(u.hostname)||
        /(?:^|\/)(?:install-app|get-app|open-app|download-app|app-install|app-download|mobile-app|app-promo|watch-on-app|web-to-app-banner)(?:\/|$)/i.test(u.pathname)));};
    const dismiss=x=>x.matches('button,[role="button"]')&&/^(?:close|dismiss|not now|no thanks|skip|×|x)$/.test(label(x));
    const copy=norm(text), id=identity(e);
    const app=links.filter(x=>appLabel(x)&&appRoute(x));
    if(!videos.length&&app.length===1&&controls.every(x=>x===app[0]||dismiss(x))&&
       ((e===app[0]&&controls.length===1&&box.width<=Math.min(230,innerWidth*.8)&&box.height<=90)||
        (dock&&controls.length<=2&&app[0]!==e&&copy.length<=120&&controls.some(dismiss))))return 2;
    if(!dock)return 0;
    const shareRoute=x=>{
      const u=url(x);if(!u||u.protocol!=='https:')return '';
      const h=u.hostname.replace(/^www\./,'');
      if(h==='facebook.com'&&/^\/sharer(?:\.php|\/)/.test(u.pathname))return 'facebook';
      if((h==='twitter.com'||h==='x.com')&&/^\/intent\/(?:tweet|post)\/?$/.test(u.pathname))return 'x';
      if(h==='api.whatsapp.com'&&u.pathname==='/send'&&u.searchParams.has('text'))return 'whatsapp';
      if(h==='wa.me'&&u.searchParams.has('text')&&(u.pathname==='/'||u.pathname===''))return 'whatsapp';
      if(h==='t.me'&&u.pathname==='/share/url')return 'telegram';
      if(h==='linkedin.com'&&u.pathname==='/sharing/share-offsite/')return 'linkedin';
      return '';
    };
    const shares=links.map(shareRoute);
    if(!videos.length&&links.length>=2&&links.length<=4&&shares.every(Boolean)&&new Set(shares).size>=2&&
       controls.every(x=>links.includes(x)||dismiss(x))&&copy.length<=100&&
       (/(?:share|social)/.test(id+' '+copy)||links.every(x=>!!label(x)&&/(?:share|facebook|whatsapp|twitter|telegram|linkedin|\bx\b)/.test(label(x)))))return 3;
    if(!videos.length&&controls.length<=2&&controls.some(dismiss)&&
       /(?:subscribe|sign up|join|get)\s+(?:for\s+|our\s+|the\s+)?(?:\w+\s+){0,2}newsletter/i.test(copy)&&
       (/(?:newsletter|promotion|promo|overlay|banner)/.test(id)||controls.some(x=>!dismiss(x)&&/newsletter/.test(label(x)))))return 1;
    if(!videos.length&&controls.length===1&&/^(?:feedback|give feedback|send feedback|share feedback)$/.test(label(controls[0]))&&
       /(?:feedback|widget|launcher|dock|floating)/.test(id)&&copy.length<=100)return 4;
    if(!videos.length&&controls.length<=2&&/(?:^| )(?:breaking news|news ticker|headline ticker|news strip)(?: |$)/.test(id)&&
       /(?:breaking news|news alert|just in|latest news|ब्रेकिंग न्यूज़|ताज़ा खबर)/i.test(copy)&&copy.length<=160)return 5;
    if(!videos.length&&controls.length===1&&links.length===1&&
       /(?:special offer|limited (?:time )?offer|get offer|check offer|promotional offer|sponsored offer)/i.test(copy+' '+label(links[0]))&&
       /(?:promo|offer|marketing|sponsored)/.test(id)&&
       (()=>{const u=url(links[0]);return !!u&&u.protocol==='https:'&&/(?:^|\/)(?:offers?|promotions?)(?:\/|$)/i.test(u.pathname);})())return 6;
    if(videos.length===1&&controls.length===0&&
       /(?:mini player|mini video|video dock|floating video|pip video|miniplayer)/.test(id)){
      const v=videos[0];if(v.autoplay&&v.muted&&v.defaultMuted&&!v.controls&&!v.paused&&!v.seeking&&!v.ended&&document.activeElement!==v)return 7;
    }
    if(!videos.length&&!controls.length&&!copy&&
       /(?:^| )(?:ad slot|ad reservation|ad placeholder|ad container|ad wrapper|advertisement|adsbygoogle)(?: |$)/.test(id)&&
       !e.querySelector('img,svg,picture,video,audio,iframe,object,embed,canvas,[data-src],[data-lazy-src]'))return 8;
    return 0;
  }
  const selection = (recheck = false) => picked.map(item => {
    const type = item.semanticType && (!recheck || semanticMasterType(item.node) === item.semanticType)
      ? item.semanticType : 0;
    return type && item.selector.length <= maxSelectorBytes - 3
      ? '!' + type + ':' + item.selector : item.selector;
  }).join('\n');
  const state = () => [revision, (preview ? '1' : '0') +
      (undoStack.length ? '1\n' : '0\n') + selection()];
  const stopEvent = event => { event.preventDefault(); event.stopImmediatePropagation(); };
  const selectorOf = element => {
    if (!element || !element.isConnected || element.getRootNode() !== document)
      return '';
    const steps = [];
    for (let node = element; node; node = node.parentElement) {
      const token = node.id;
      if (identifier.test(token)) {
        const matches = document.querySelectorAll('#' + token);
        if (matches.length === 1 && matches[0] === node)
          return ['#' + token, ...steps.reverse()].join(' > ');
      }
      if (node === root) return [':root', ...steps.reverse()].join(' > ');
      const parent = node.parentElement;
      if (!parent || steps.length >= 128) return '';
      let index = 1;
      for (let sibling = node.previousElementSibling; sibling;
           sibling = sibling.previousElementSibling) {
        if (++index > 1000000) return '';
      }
      const tag = safeTag.test(node.localName) ? node.localName : '*';
      steps.push(tag + ':nth-child(' + index + ')');
    }
    return '';
  };
  const previewMatches = (node, selector) => {
    if (!selector || selector.length > maxSelectorBytes || selectorOf(node) !== selector)
      return null;
    const matches = document.querySelectorAll(selector);
    return matches.length === 1 && matches[0] === node ? [node] : null;
  };
  const candidateAt = node => {
    // Do not allow a tap to hide the complete page or the picker itself.
    if (!node || node === root || node === document.body || node === cover) return null;
    const selector = selectorOf(node);
    const matches = previewMatches(node, selector);
    return matches ? {node, selector, matches, semanticType: semanticMasterType(node)} : null;
  };
  const clearPreview = () => {
    for (const effect of previewEffects) effect.cancel();
    previewEffects = [];
  };
  const setPreview = enabled => {
    clearPreview();
    preview = enabled && picked.length > 0;
    tint.style.display = preview ? 'none' : '';
    if (!preview) return;
    // Reversible visual preview; no inline-style mutation or layout shift.
    for (const {node} of picked) {
      if (typeof node.animate !== 'function') continue;
      const effect = node.animate(
          [{opacity: 0}, {opacity: 0}], {duration: 1, fill: 'both', composite: 'replace'});
      effect.pause();
      effect.currentTime = 0;
      previewEffects.push(effect);
    }
  };
  const paint = matches => {
    svg.querySelectorAll('.mask').forEach(node => node.remove());
    if (preview || !matches) return;
    const holes = document.createDocumentFragment();
    const highlights = document.createDocumentFragment();
    for (const target of matches) {
      const rect = target.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) continue;
      const hole = svgNode('rect', {class: 'mask', x: rect.x, y: rect.y,
                                   width: rect.width, height: rect.height, rx: 10,
                                   'stroke-linejoin': 'round'});
      holes.append(hole);
      const highlight = hole.cloneNode(false);
      highlight.classList.add('target');
      highlights.append(highlight);
    }
    mask.append(holes);
    svg.append(highlights);
  };
  const changed = () => {
    if (++revision > maxRevision) { cancel(); return; }
    if (waitForChange) {
      const settle = waitForChange;
      waitForChange = null;
      settle(state());
    }
  };
  const refresh = () => {
    if (done || !cover.isConnected || cover.parentNode !== root) return false;
    const valid = picked.filter(item => previewMatches(item.node, item.selector));
    if (valid.length !== picked.length) {
      picked = valid;
      setPreview(preview);
      changed();
    }
    paint(picked.map(item => item.node));
    return !done;
  };
  const scheduleRefresh = () => {
    if (!done && !redraw && picked.length)
      redraw = requestAnimationFrame(() => { redraw = 0; refresh(); });
  };
  const watch = after => {
    if (done || !cover.isConnected || !Number.isInteger(after)) return 0;
    if (after < revision) return state();
    if (after !== revision || waitForChange) return 0;
    return new Promise(resolve => { waitForChange = resolve; });
  };
  const read = () => {
    if (!refresh()) return '';
    // Preview is a reversible opacity animation. Remove it synchronously
    // while rechecking the same exact nodes, then restore before painting.
    const wasPreview = preview;
    if (wasPreview) clearPreview();
    const wire = selection(true);  // May only downgrade earlier evidence.
    if (wasPreview) setPreview(true);
    return wire;
  };
  const edit = undo => {
    if (!refresh() || (!undo && !picked.length)) return;
    if (undo) {
      if (!undoStack.length) return;
      picked = undoStack.pop().filter(item => previewMatches(item.node, item.selector));
    }
    setPreview(undo ? preview : !preview);
    paint(picked.map(item => item.node));
    changed();
  };
  const escape = event => {
    if (event.isTrusted && event.key === 'Escape') { stopEvent(event); cancel(); }
  };
  const cancel = () => {
    if (done) return;
    done = true;
    picked = [];
    undoStack = [];
    clearPreview();
    clearTimeout(watchdog);
    if (redraw) cancelAnimationFrame(redraw);
    overlayLifetime.disconnect();
    window.removeEventListener('pagehide', cancel);
    window.removeEventListener('keydown', escape, true);
    window.removeEventListener('resize', scheduleRefresh);
    window.removeEventListener('scroll', scheduleRefresh, true);
    if (waitForChange) waitForChange(0);
    waitForChange = null;
    cover.remove();
    if (globalThis[cancelKey] === cancel) delete globalThis[cancelKey];
    if (globalThis[watchKey] === watch) delete globalThis[watchKey];
    if (globalThis[readKey] === read) delete globalThis[readKey];
    if (globalThis[editKey] === edit) delete globalThis[editKey];
  };
  const overlayLifetime = new MutationObserver(() => {
    if (!cover.isConnected || cover.parentNode !== root) cancel();
  });
  overlayLifetime.observe(root, {childList:true});
  svg.addEventListener('pointerdown', event => {
    stopEvent(event);
    if (event.isTrusted && event.isPrimary && event.button === 0)
      initialTap = {id: event.pointerId, x: event.clientX, y: event.clientY};
  }, true);
  svg.addEventListener('pointerup', event => {
    stopEvent(event);
    if (!event.isTrusted || !event.isPrimary || event.button !== 0 || done) return;
    const down = initialTap;
    initialTap = null;
    if (!down || event.pointerId !== down.id ||
        Math.hypot(event.clientX - down.x, event.clientY - down.y) > 12) return;
    cover.style.setProperty('pointer-events', 'none', 'important');
    const selected = document.elementFromPoint(event.clientX, event.clientY);
    cover.style.setProperty('pointer-events', 'auto', 'important');
    if (preview || !refresh()) return;
    const next = candidateAt(selected);
    if (!next) return;
    const existing = picked.findIndex(item => item.node === selected);
    if (existing < 0 && picked.length >= maxPicks) return;
    if (undoStack.length === 24) undoStack.shift();
    undoStack.push(picked.slice());
    if (existing >= 0) picked.splice(existing, 1);
    else picked.push(next);
    paint(picked.map(item => item.node));
    changed();
  }, true);
  for (const type of ['click', 'contextmenu']) svg.addEventListener(type, stopEvent, true);
  svg.addEventListener('pointercancel', event => { stopEvent(event); initialTap = null; }, true);
  window.addEventListener('pagehide', cancel, {once:true});
  window.addEventListener('keydown', escape, true);
  window.addEventListener('resize', scheduleRefresh);
  window.addEventListener('scroll', scheduleRefresh, true);
  globalThis[cancelKey] = cancel;
  globalThis[watchKey] = watch;
  globalThis[readKey] = read;
  globalThis[editKey] = edit;
  watchdog = setTimeout(cancel, 60000);
  root.append(cover);
  return true;
})()
