((nonce, master = 0) => {
  // Private-world, document-scoped visual treatment; no network, consent,
  // login, navigation, media-state changes, synthetic inputs or DOM deletion.
  if (!/^[0-9A-Fa-f]{32}$/.test(nonce) || globalThis.__sandiumPageCleanupOverlaysV1)
    return;
  globalThis.__sandiumPageCleanupOverlaysV1 = true;
  const marker = 'data-sandium-page-cleanup-v1';
  const tags = 'div,aside,section,footer';
  const protectedNode = 'form,input,textarea,select,fieldset,dialog,nav,header,menu,details,summary,[inert],[contenteditable],[role="dialog"],[role="alertdialog"],[role="navigation"],[role="menu"],[role="alert"],[role="status"],[aria-live],[aria-modal="true"],[aria-busy="true"],[popover],[hidden],[data-loading],[data-placeholder],[data-skeleton],[data-state="loading"],.skeleton,.placeholder,.loading';
  const protectedChild = 'form,input,textarea,select,fieldset,dialog,nav,header,menu,details,summary,iframe,object,embed,canvas,[inert],[contenteditable],[role="dialog"],[role="alertdialog"],[role="navigation"],[role="menu"],[role="alert"],[role="status"],[aria-live],[aria-modal="true"],[aria-busy="true"],[popover],raws-video-pill';
  // An access or consent signal is a veto, never a classification target.
  const accessIdentity = /(?:^| )(?:pay ?wall|login|log in|signin|sign in|auth(?:entication)?|captcha|turnstile|cookie|consent|gdpr|privacy consent|permission|age gate|age verification|verification|challenge|payment|checkout|checkout modal|metered|register|registration|restricted|access gate)(?: |$)/i;
  const accessText = /(?:sign\s*in\s+to|log\s*in\s+to|continue\s+reading|unlock\s+(?:this|the|full)|subscribe\s+to\s+(?:read|continue|access)|subscribers?\s+only|members?\s+only|(?:account|age|identity|human)\s+verification|accept\s+(?:all\s+)?cookies|cookie\s+(?:consent|preferences)|consent\s+(?:choices|settings|required)|access\s+(?:denied|restricted)|payment\s+required)/i;
  const floating = /(?:^| )(?:floating|fixed|sticky|docked|overlay|flyout|fly out|bottom bar|pinned)(?: |$)/;
  const marked = new Map();
  const terminalChains=new WeakSet();
  const visited = new WeakSet();
  const touched = new WeakSet();
  const pending = new Set();
  let userClick = false;
  let domScanDone = false;
  let scrollScanDone = false;
  let finalScanDone = false;
  let frames = 0;
  let observer = null;
  let pendingFrame = false;
  let batches = 0;
  let observed = 0;
  let callbacks = 0;
  let deferredBatches = 0, deferredCancelled = false;
  const startTime = performance.now();
  const within = () => performance.now() - startTime < 6000;
  function normalized(s) {
    return String(s || '').slice(0, 512).replace(/([a-z0-9])([A-Z])/g, '$1 $2')
      .replace(/[^a-zA-Z0-9]+/g, ' ').trim().toLowerCase();
  }
  function identity(e) {
    return normalized((e.id || '') + ' ' + (e.getAttribute('class') || '') + ' ' +
      (e.getAttribute('aria-label') || '') + ' ' + (e.getAttribute('data-testid') || ''));
  }
  function paintAlready() {
    try { return performance.getEntriesByType('paint').length > 0; }
    catch { return true; }
  }
  // Bounded local text/element evidence; no output or telemetry.
  // Unknown or large structures fail closed rather than read unbounded text.
  function inspect(e) {
    let text = '', count = 0, links = 0, buttons = 0, videos = 0;
    let video = null, expanded = false, dismiss = false;
    const walk = document.createTreeWalker(e, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
    let n;
    while ((n = walk.nextNode())) {
      if (++count > 96) return null;
      if (n.nodeType === Node.TEXT_NODE) {
        text += ' ' + (n.nodeValue || '').slice(0, 250);
        if (text.length > 1200) return null;
      } else {
        if (n.shadowRoot || n.matches(protectedChild) || accessIdentity.test(identity(n)))
          return null;
        if (n.matches('a[href]')) ++links;
        if (n.matches('button,[role="button"]')) ++buttons;
        if (n.matches('video')) { ++videos; video = n; }
        if (n.matches('[aria-expanded="true"],[data-state="open"],[data-state="active"]'))
          expanded = true;
        if (n.matches('button,[role="button"],a[href]')) {
          const label = normalized((n.textContent || '').slice(0, 80));
          if (/(?:^| )(?:close|dismiss|not now|no thanks|maybe later)(?: |$)/.test(identity(n)) ||
              /^(?:close|dismiss|not now|no thanks|maybe later)$/.test(label))
            dismiss = true;
        }
      }
    }
    text = text.replace(/\s+/g, ' ').trim();
    if (accessText.test(text)) return null;
    return {text, links, buttons, videos, video, expanded, dismiss};
  }
  function hasAccessGuard() {
    if (!document.body || !document.documentElement) return true;
    const body = document.body, root = document.documentElement;
    if (body.matches('[inert]') || root.matches('[inert]') ||
        accessIdentity.test(identity(body)) || accessIdentity.test(identity(root)))
      return true;
    // Preserve active gates. A display:none modal template is not active.
    const guards = document.querySelectorAll('dialog[open],[aria-modal="true"],[role="alertdialog"],[data-paywall="true" i],[data-paywall="required" i],[data-paywall="active" i]');
    if (guards.length > 16) return true;
    for (const gate of guards) {
      if (gate.matches('dialog[open]')) return true;
      const style = getComputedStyle(gate);
      if (style.display !== 'none' && style.visibility !== 'hidden' &&
          gate.getClientRects().length) return true;
    }
    // Scroll lock or blurred reading surface can be associated with a
    // restriction. Do not try to dismiss or undo it.
    for (const node of [body, root]) {
      const s = getComputedStyle(node);
      if (s.overflowY === 'hidden' || s.overflowY === 'clip' ||
          s.filter !== 'none') return true;
    }
    return false;
  }
  function compactGraphicDestination(e) {
    if(!e?.matches('a[href]'))return false;
    if(externalAppDestination(e))return true;
    try{
      const u=new URL(e.href,document.baseURI);
      if(u.origin!==location.origin||!/^https?:$/.test(u.protocol))return false;
      let path=u.pathname;try{path=decodeURIComponent(path);}catch{return false;}
      const t=normalized(path);
      return !/(?:^| )(?:account|settings|auth|login|signin|checkout|payment|billing|profile|password|verify|register|cart)(?: |$)/.test(t)&&
        /(?:^| )(?:app|apps|mobile|reader)(?: |$)/.test(t)&&/(?:^| )(?:get|install|download|open|distribution)(?: |$)/.test(t);
    }catch{return false;}
  }
  function compactGraphicCopy(e) {
    if(!e?.matches('a[href][aria-label]'))return '';
    const t=normalized((e.getAttribute('aria-label')||'').trim());
    if(!/^(?:get app|get apps|get the app|install app|download app|open app|read in app|watch on app)$/.test(t)||
       e.childElementCount<1||e.childElementCount>3||
       e.childElementCount===1&&e.firstElementChild.matches('svg')||
       !Array.from(e.children).every(c=>c.matches('svg,img,i,span,b,em'))||
       (e.innerText||'').trim()||e.querySelector('a,button,input,textarea,select,iframe,video,audio,[role="button"]'))return '';
    return compactGraphicDestination(e)?t:'';
  }
  function ctaCopy(e) {
    const graphic=compactGraphicCopy(e);if(graphic)return graphic;
    if (!e.matches('a[href],button,[role="button"]') || e.childElementCount > 3)
      return '';
    let raw = '', n, count = 0;
    const aria=(e.getAttribute('aria-label')||'').trim();
    // Use the authored accessible name of a sole SVG action before walking
    // SVG internals (title/metadata/path formatting may exceed text bounds).
    // Exact copy, destination and protected navigation predicates below
    // still decide admission; no arbitrary graphical label is hidden.
    if(aria&&e.childElementCount===1&&e.firstElementChild.matches('svg'))raw=aria;
    else {
      const walk=document.createTreeWalker(e,NodeFilter.SHOW_TEXT);
      while((n=walk.nextNode())) {
        if(++count>8||raw.length+(n.nodeValue||'').length>40)return '';
        raw+=n.nodeValue||'';
      }
    }
    raw = (raw || aria).trim();
    if (raw.length > 40) return '';
    const unicode=raw.normalize('NFC').replace(/\s+/g,' ').trim();
    if (/^(?:इंस्टॉल ऐप|ऐप इंस्टॉल करें|ऐप में पढ़ें|ऐप डाउनलोड करें|ऐप खोलें)$/.test(unicode))return 'install app';
    const t = normalized(raw);
    return /^(?:install app|install our app|subscribe|watch on app|watch on the app|read in app|read in the app|read on app|read on the app|open app|open the app|get app|get apps|get the app|get the apps|download app|download the app|go pro now|go pro|upgrade to pro)$/.test(t) ? t : '';
  }
  function appCopy(e) {
    const c=ctaCopy(e);
    return !!c && c!=='subscribe' && !/^go pro|^upgrade to pro/.test(c);
  }
  // An exact app-looking CTA is not an unsolicited promotion on a genuine
  // installation/help/settings surface. Evaluate the actual link path and
  // bounded functional context independently of the app-copy classifier.
  function appFunctionalHeading(copy) {
    const t=normalized(copy);
    return /(?:^| )(?:app|apps|application|applications)(?: |$)/.test(t)&&
      /(?:^| )(?:support|help|settings|configuration|troubleshooting|troubleshoot|installation instructions|install instructions|installation guide|install guide|setup guide|setup instructions|download instructions|download guide|user manual|how to install|how to download|how to configure)(?: |$)/.test(t) ||
      /(?:ऐप सहायता|ऐप सेटिंग्स|ऐप कैसे इंस्टॉल करें|ऐप इंस्टॉल करने के निर्देश)/.test(String(copy||''));
  }
  function appFunctionalURL(a) {
    if(!a?.matches('a[href]'))return false;
    if(a.hasAttribute('download'))return true;
    try{
      const u=new URL(a.href,document.baseURI);let p=u.pathname;
      try{p=decodeURIComponent(p);}catch{return true;}
      const id=normalized(p);
      return /(?:^| )(?:support|help|faq|docs|documentation|manual|troubleshoot|settings|account|billing|payment|checkout|profile|privacy|password|verify|verification|auth|login|signin|register|registration|download manager|manage subscriptions?)(?: |$)/.test(id)||
        [...u.searchParams.keys()].some(k=>/^(?:auth|token|login|payment|checkout|verify|access_token)$/i.test(k));
    }catch{return true;}
  }
  function appFunctionalPage(context) {
    // Only bounded primary headings, not arbitrary body words. A technology
    // article mentioning an app in ordinary reading copy does not veto.
    const h=context?.querySelector('h1');
    if(h&&appFunctionalHeading((h.textContent||'').slice(0,180)))return true;
    const hs=document.getElementsByTagName('h1');
    for(let i=0;i<Math.min(hs.length,6);++i){
      const n=hs.item(i);if(!n||n.closest('header,nav,footer,form,dialog,[hidden],[inert],[aria-hidden="true"]'))continue;
      if(appFunctionalHeading((n.textContent||'').slice(0,180))&&getComputedStyle(n).display!=='none'&&getComputedStyle(n).visibility==='visible')return true;
    }
    return false;
  }
  function appFunctionalSurface(e,context) {
    if(appFunctionalPage(context))return true;
    if(!e||appFunctionalURL(e))return !!e;
    const links=e.querySelectorAll('a[href]');if(links.length>8)return true;
    if(Array.from(links).some(appFunctionalURL))return true;
    for(let a=e,i=0;a&&a!==document.body&&a!==context&&i<6;a=a.parentElement,++i){
      const id=identity(a);
      if(appFunctionalHeading(id)||/(?:^| )(?:app account|app help|app support|app settings|app configuration|app installation instructions|app download instructions)(?: |$)/.test(id))return true;
      const h=a.querySelector(':scope > h1,:scope > h2,:scope > h3,:scope > legend');
      if(h&&appFunctionalHeading((h.textContent||'').slice(0,180)))return true;
    }
    return false;
  }
  function appOfferCandidate(k,e) {
    if(['appBadge','storePair','navImageApp','appBanner','appStoryPromo'].includes(k)||k==='cta'&&appCopy(e))return true;
    if(!['promotion','badge','imagePromo','productPromo','paid','card','offerBanner'].includes(k))return false;
    if(learnedSemanticEvidence?.get(e)===2)return true;
    const t=normalized((boundedText(e,180)||'')+' '+identity(e));
    return /(?:^| )(?:get|install|download|open|read in|watch on) (?:our |the )?(?:[a-z0-9]+ ){0,3}apps?(?: |$)|(?:^| )(?:app install|app download|app promotion|app support)(?: |$)/.test(t);
  }
  function externalAppDestination(e) {
    if(!e.matches('a[href]'))return false;
    try {
      const u=new URL(e.href,document.baseURI);
      if(u.protocol==='market:'||u.protocol==='intent:')return true;
      return u.protocol==='https:' && (/^(?:play\.google\.com|apps\.apple\.com)$/.test(u.hostname) ||
        /(?:^|\.)(?:sng\.link|page\.link|app\.link|onelink\.me)$/.test(u.hostname));
    }catch{return false;}
  }
  function appDestination(e) {
    if (!e.matches('a[href]')) return false;
    if(compactGraphicCopy(e))return true;
    try {
      const u=new URL(e.href,document.baseURI);
      if (u.protocol==='market:'||u.protocol==='intent:')return true;
      if(u.protocol!=='https:')return false;
      if (/^(?:play\.google\.com|apps\.apple\.com)$/.test(u.hostname))return true;
      // Recognized distribution/deep-link providers plus exact visible app
      // intent elsewhere, never a link suppressor by hostname alone.
      if (/(?:^|\.)(?:sng\.link|page\.link|app\.link|onelink\.me)$/.test(u.hostname))return true;
      return /(?:^|\/)(?:install-app|get-app|open-app|download-app|app-install|app-download|mobile-app|app-promo|watch-on-app|web-to-app-banner)(?:\/|$)/i.test(u.pathname);
    } catch {return false;}
  }
  function explicitHeader(e) {
    const semantic=e.closest('header,[role="banner"]');
    if(semantic)return semantic;
    for(let a=e.parentElement,i=0;a&&i<5&&a!==document.body;a=a.parentElement,++i) {
      if(a.matches('nav,[role="navigation"],form,footer'))return null;
      const r=a.getBoundingClientRect();
      if(r.height>20&&r.height<190&&r.top>=-40&&r.bottom<200&&
         /(?:^| )(?:header|masthead|topbar|top bar|toolbar)(?: |$)/.test(identity(a)))return a;
    }
    return null;
  }
  function boundedText(e,limit) {
    const walk=document.createTreeWalker(e,NodeFilter.SHOW_TEXT);
    let n,count=0,text='';
    while((n=walk.nextNode())) {
      const value=n.nodeValue||'';
      if(++count>16||text.length+value.length>limit)return null;
      text+=value;
    }
    return text.trim();
  }
  function boundedStoryLinks(e) {
    if(e.childElementCount!==1||e.firstElementChild.childElementCount>6)return null;
    const walk=document.createTreeWalker(e,NodeFilter.SHOW_ELEMENT);
    let n,count=0,links=[];
    while((n=walk.nextNode())) {
      if(++count>40)return null;
      if(n.matches('a[href]')){links.push(n);if(links.length>2)return null;}
    }
    return links.length===2?links:null;
  }
  function publicReadingWitness(article) {
    if(!article||!article.querySelector('h1'))return false;
    // A rendered restriction, including an offscreen gate, is not marketing.
    const gates=document.querySelectorAll('[data-paywall],[class*="paywall" i],[id*="paywall" i],[class*="access-gate" i],[id*="access-gate" i],[class*="subscription-gate" i]');
    if(gates.length>24)return false;
    for(const gate of gates) {
      const style=getComputedStyle(gate);
      if(style.display!=='none'&&style.visibility!=='hidden'&&gate.getClientRects().length)return false;
    }
    const walk=document.createTreeWalker(article,NodeFilter.SHOW_ELEMENT);
    let n,i=0,count=0;
    while((n=walk.nextNode())&&++i<=300) {
      if(n.matches('div,section,aside,button,[role="button"]')&&n.childElementCount<=2) {
        const copy=boundedText(n,180);
        if(copy!==null&&accessText.test(copy)&&getComputedStyle(n).visibility==='visible'&&n.getClientRects().length)return false;
      }
      if(count<2&&genuineParagraph(n)&&n.textContent.trim().length>=65&&
          n.getBoundingClientRect().height>12&&getComputedStyle(n).visibility==='visible')++count;
    }
    return count>=2;
  }
  function headerOfferDestination(e) {
    if(!e.matches('a[href]'))return false;
    try {
      const u=new URL(e.href,document.baseURI);
      return u.origin===location.origin && /^\/(?:account\/)?(?:subscribe|subscription)\/(?:offer|promotion)\/?$/i.test(u.pathname);
    } catch {return false;}
  }
  function headerSubscribeOffer(e,header,article) {
    if(!header||ctaCopy(e)!=='subscribe'||e.closest('nav,[role="navigation"],form,footer,li')||
       !publicReadingWitness(article))return false;
    if(e.matches('a[href]')) {
      try {const u=new URL(e.href,document.baseURI);if(u.origin!==location.origin||!/(?:^|\/)(?:subscribe|subscription)\/?$/i.test(u.pathname)&&!headerOfferDestination(e))return false;}catch{return false;}
    } else if(!e.matches('button,[role="button"]'))return false;
    const r=e.getBoundingClientRect(),st=getComputedStyle(e);
    if(r.width<35||r.width>210||r.height<18||r.height>65||r.top<-10||r.bottom>190)return false;
    const accent=!['transparent','rgba(0, 0, 0, 0)'].includes(st.backgroundColor) ||
      ['borderTopWidth','borderRightWidth','borderBottomWidth','borderLeftWidth'].some(k=>parseFloat(st[k])>0);
    if(!accent&&!headerOfferDestination(e))return false;
    const controls=header.querySelectorAll('a[href],button,[role="button"],[aria-label]');
    if(controls.length>48)return false;
    let login=false,search=false;
    for(const c of controls) {
      if(c===e||e.contains(c)||c.contains(e))continue;
      const label=normalized(identity(c)+' '+(c.textContent||'').slice(0,40)+' '+(c.getAttribute('href')||'').slice(0,80));
      if(/(?:^| )(?:login|log in|sign in|signin|account)(?: |$)/.test(label))login=true;
      if(/(?:^| )(?:search)(?: |$)/.test(label))search=true;
    }
    const namedButton=/(?:^| )(?:subscribe|subscription|subscribebtn|subscribe btn)(?: |$)/.test(identity(e)+' '+identity(e.parentElement));
    // Opaque buttons require independent account and search witnesses.
    // Explicit subscribe-button identity plus separate search is also a
    // narrow marketing cue on free article header, never a route by itself.
    // Some mobile browser chrome uses icon-only clickable DIVs with no
    // reliable accessible names. Count distinct rendered small controls,
    // not their inferred function; the Subscribe target itself is exact.
    const iconNodes=new Set();
    const walk=document.createTreeWalker(header,NodeFilter.SHOW_ELEMENT);
    let n,steps=0;
    while((n=walk.nextNode())&&++steps<=120&&iconNodes.size<3) {
      if(n===e||e.contains(n)||n.contains(e)||!n.matches('div,button,a[href]'))continue;
      if(n.querySelectorAll('svg').length!==1||n.textContent.trim().length>8)continue;
      const x=n.getBoundingClientRect();
      if(x.width>=20&&x.width<=65&&x.height>=20&&x.height<=65&&getComputedStyle(n).visibility==='visible'&&getComputedStyle(n).display!=='none')iconNodes.add(n.querySelector('svg'));
    }
    return search&&(login||namedButton||headerOfferDestination(e)) || namedButton&&iconNodes.size>=1 || iconNodes.size>=2;
  }
  function officialStoreKind(e) {
    if(!e.matches('a[href]'))return '';
    try{const u=new URL(e.href,document.baseURI);
      if(u.protocol==='https:'&&u.hostname==='play.google.com'&&u.pathname==='/store/apps/details')return 'android';
      if(u.protocol==='https:'&&u.hostname==='apps.apple.com'&&/(?:^|\/)app\//.test(u.pathname))return 'ios';
    }catch{}
    return '';
  }
  function navImageApp(e) {
    if(!e.matches('a[href]')||!externalAppDestination(e)||e.querySelectorAll('img').length!==1)return false;
    const img=e.querySelector('img');
    if(!img||e.textContent.trim().length>8)return false;
    const src=(img.getAttribute('src')||img.getAttribute('data-src')||'').slice(-180);
    const words=normalized((img.getAttribute('alt')||'')+' '+(img.getAttribute('title')||'')+' '+src);
    return /(?:^| )(?:app|application|install app|get app|download app)(?: |$)/.test(words);
  }
  const promoIdentity = /(?:^| )(?:promo|promotion|promotional|upsell|app install|app download|app upsell|subscribe banner|subscription offer|pro offer|upgrade offer|marketing|ad banner|sponsored|advertisement|paid content)(?: |$)/;
  function terminalPublicReadingWitness(article) {
    if(!article||!article.querySelector('h1'))return false;
    // A rendered restriction, including an offscreen gate, is not marketing.
    const gates=document.querySelectorAll('[data-paywall],[class*="paywall" i],[id*="paywall" i],[class*="access-gate" i],[id*="access-gate" i],[class*="subscription-gate" i]');
    if(gates.length>24)return false;
    for(const gate of gates) {
      const style=getComputedStyle(gate);
      if(style.display!=='none'&&style.visibility!=='hidden'&&gate.getClientRects().length)return false;
    }
    const walk=document.createTreeWalker(article,NodeFilter.SHOW_ELEMENT);
    let n,i=0,count=0;
    while((n=walk.nextNode())&&++i<=300) {
      if(n.matches('div,section,aside,button,[role="button"]')&&n.childElementCount<=2) {
        const copy=boundedText(n,180);
        if(copy!==null&&accessText.test(copy)&&getComputedStyle(n).visibility==='visible'&&n.getClientRects().length)return false;
      }
    }
    const nested=article.querySelector('article'),h=article.querySelector('h1');
    const core=nested&&h&&nested.contains(h)&&nested.querySelector('p')?nested:article,paragraphs=core.getElementsByTagName('p');
    let chars=0,long=false;
    for(let j=0;j<24&&!(count>=2&&chars>=150&&long);++j){
      const p=paragraphs.item(j);if(!p)break;
      if(genuineParagraph(p)&&p.getBoundingClientRect().height>12&&getComputedStyle(p).visibility==='visible'){
        const len=Math.min(250,p.textContent.trim().length);++count;chars+=len;if(len>=65)long=true;
      }
    }
    return count>=2&&chars>=150&&long;
  }
  function explicitTerminalAdLeaf(e) {
    if(!e?.matches('div,ins')||e.childNodes.length||e.shadowRoot||e.matches(protectedNode)||
       !(/^(?:div[-_]gpt[-_]ad[-_]|gpt[-_]ad[-_])/i.test(e.id||'')||
         /(?:^| )(?:adsbygoogle|ad slot|ad unit)(?: |$)/.test(identity(e))))return false;
    const r=e.getBoundingClientRect(),st=getComputedStyle(e);
    return st.display==='none'&&r.width<=1&&r.height<=1&&st.backgroundImage==='none'&&
      !e.matches('[data-src],[data-lazy-src],[data-href],[data-loading],[data-placeholder],[data-skeleton],[aria-busy="true"]');
  }
  function terminalChainRoot(leaf) {
    if(!explicitTerminalAdLeaf(leaf))return null;
    let branch=leaf,best=null;
    for(let i=0;i<4;++i) {
      const a=branch.parentElement;
      if(!a?.matches(tags)||a.childElementCount!==1||a.firstElementChild!==branch||a.shadowRoot||
         a===document.body||a===document.documentElement||a.matches(protectedNode)||a.matches('[data-src],[data-lazy-src],[data-href]')||a.closest(protectedNode)||
         [...a.childNodes].some(n=>n!==branch&&(n.nodeType!==Node.TEXT_NODE||n.textContent.trim())))break;
      const st=getComputedStyle(a),r=a.getBoundingClientRect();
      if(!['static','relative'].includes(st.position)||st.backgroundImage!=='none'||st.boxShadow!=='none')break;
      let pseudo=false;for(const k of ['::before','::after']){const q=getComputedStyle(a,k);if(!['none','normal'].includes(q.content)||q.backgroundImage!=='none')pseudo=true;}
      if(pseudo)break;
      if(st.visibility==='visible'&&st.display!=='none'&&r.width>=100&&r.height>=50&&r.height<=320)best=a;
      branch=a;
    }
    return best;
  }
  function terminalNeighbour(e,article,dir) {
    const before=dir==='previousElementSibling';
    let n=e[dir];
    for(let i=0;n&&i<2&&n.matches('style,script');++i)n=n[dir];
    if(!n||!article.contains(n)||n.closest('form,nav,footer,dialog,[role="dialog"],[aria-modal="true"],[aria-live],[inert],[contenteditable]'))return null;
    const visible=p=>{if(!genuineParagraph(p))return false;const r=p.getBoundingClientRect(),st=getComputedStyle(p);return r.width>=70&&r.height>=15&&st.visibility==='visible'&&st.display!=='none';};
    if(visible(n))return n;
    if(!n.matches('div,section,article,header'))return null;
    const ps=n.getElementsByTagName('p');
    let match=null;
    for(let j=0;j<32;++j){const p=ps.item(j);if(!p)break;if(visible(p)){match=p;if(!before)break;}}
    if(match)return match;
    if(before){
      const h=article.querySelector('h1');
      if(h&&n.contains(h)){const r=h.getBoundingClientRect();if(r.width>=70&&r.height>=15&&getComputedStyle(h).visibility==='visible')return h;}
    }
    return null;
  }
  function terminalChainWitness(e,article) {
    if(!article?.contains(e)||!safeNode(e)||e.contains(article))return null;
    let leaf=e;
    for(let i=0;i<4&&!explicitTerminalAdLeaf(leaf);++i){if(leaf.childElementCount!==1)return null;leaf=leaf.firstElementChild;}
    if(!explicitTerminalAdLeaf(leaf)||terminalChainRoot(leaf)!==e)return null;
    const prev=terminalNeighbour(e,article,'previousElementSibling'),next=terminalNeighbour(e,article,'nextElementSibling');
    if(prev&&next)return {prev,next};
    // A mixed reading wrapper can end with an exact terminal slot. Require
    // a direct preceding sibling holding real rendered reading, current
    // local last sibling and at least one distinct genuine reading witness.
    if(prev&&genuineParagraph(prev)&&!e.nextElementSibling&&e.parentElement!==article&&terminalPublicReadingWitness(article))return {prev,next:null};
    if(!e.previousElementSibling&&next&&genuineParagraph(next)&&e.parentElement!==article&&terminalPublicReadingWitness(article)){
      const h=article.querySelector('h1');
      if(h&&(h.compareDocumentPosition(e)&Node.DOCUMENT_POSITION_FOLLOWING))return {prev:h,next};
    }
    return null;
  }
  function safeTerminalChain(e,article){return !!terminalChainWitness(e,article);}
  function collapseTerminalChain(e,article,early) {
    const local=terminalChainWitness(e,article);if(!local)return;
    if(early&&!paintAlready()){mark(e,'c','offerBanner');return;}
    const r=e.getBoundingClientRect(),st=getComputedStyle(e),y=scrollY;
    const margins=Math.max(0,parseFloat(st.marginTop)||0)+Math.max(0,parseFloat(st.marginBottom)||0);
    if(r.height<50||r.height>320||margins>64||!['static','relative'].includes(st.position))return;
    const rows=new Map();
    for(const v of readingRects(article).concat(readingControlRects(article)))rows.set(v.e,v.rect);
    for(const n of [local.prev,local.next,article.querySelector('h1')])if(n)rows.set(n,n.getBoundingClientRect());
    const imgs=article.getElementsByTagName('img');
    for(let i=0;i<16;++i){const n=imgs.item(i);if(!n)break;const q=n.getBoundingClientRect();if(q.width>=100&&q.height>=50&&q.top<innerHeight&&q.bottom>0&&getComputedStyle(n).visibility==='visible')rows.set(n,q);}
    if(rows.size<2)return;
    const oldNext=local.next&&rows.get(local.next);
    mark(e,'c','offerBanner');if(!marked.has(e))return;
    const y2=scrollY,nextRect=local.next?.getBoundingClientRect();
    const removed=oldNext?oldNext.top+y-nextRect.top-y2:null,limit=r.height+margins+16;
    let stable=getComputedStyle(e).display==='none'&&Math.abs(y2-y)<=limit&&
      (!oldNext||(removed>0.5&&removed<=limit));
    let followingDelta=removed;
    for(const [n,old] of rows){
      const q=n.getBoundingClientRect(),following=!!(e.compareDocumentPosition(n)&Node.DOCUMENT_POSITION_FOLLOWING),delta=old.top+y-q.top-y2;
      if(following&&followingDelta===null)followingDelta=delta;
      if(!n.isConnected||['left','width','height'].some(k=>Math.abs(q[k]-old[k])>1.1)||
         following&&(delta < -1.1||delta>limit||Math.abs(delta-followingDelta)>2.1)||!following&&Math.abs(delta)>2.1||
         (r.bottom<=0||r.top>=innerHeight)&&old.top<innerHeight&&old.bottom>0&&Math.abs(old.top-q.top)>2.1)stable=false;
    }
    if(!stable)restore(e);
  }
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
  const learnedSemanticEvidence = (master & 0x1fe) ? new WeakMap() : null;
  const learnedQualifiers = [
    [2,'newsletter overlay','promotion'],
    [4,'app install overlay','promotion'],
    [8,'share dock','social'],
    [16,'feedback dock','chat'],
    [32,'news strip','breaking'],
    [64,'promo dock','badge'],
    [128,'mini video dock','video'],
    [256,'ad reservation','emptyad'],
  ];
  function learnedCandidateSelector() {
    const selectors=[];
    for(const [bit,words] of learnedQualifiers) {
      if(!(master & bit))continue;
      const parts=words.split(' ');
      const variants=[parts.join('-'),parts.join('_'),parts[0]+parts.slice(1).map(x=>x[0].toUpperCase()+x.slice(1)).join('')];
      for(const alias of variants)for(const attr of ['id','class']) selectors.push('['+attr+'*="'+alias+'" i]');
    }
    return selectors.join(',');
  }
  function learnedSemanticSelector() {
    const selectors=[];
    // Fixed finite semantic discovery hints, not imported/learned CSS.
    // Destination evidence and ordinary SPC protections still decide.
    if(master&4)selectors.push('a[href^="market:" i]','a[href^="intent:" i]','a[href*="play.google.com/store/apps/details" i]','a[href*="apps.apple.com/" i]','a[href*="onelink.me" i]','a[href*="/get-app" i]','a[href*="/install-app" i]','a[aria-label="Get App" i]');
    if(master&8)selectors.push('a[href*="facebook.com/sharer" i]','a[href*="/intent/tweet" i]','a[href*="api.whatsapp.com/send" i]','a[href*="t.me/share/url" i]','a[href*="linkedin.com/sharing/share-offsite" i]');
    if(master&2)selectors.push('[aria-label*="newsletter" i]','[class*="newsletter" i]');
    if(master&16)selectors.push('[aria-label="Give feedback" i]','[aria-label="Send feedback" i]');
    if(master&32)selectors.push('[class*="news-ticker" i]','[class*="breaking-news" i]');
    if(master&64)selectors.push('a[href*="/offers" i]','a[href*="/promotions" i]');
    if(master&128)selectors.push('[class*="mini-player" i]','[class*="video-dock" i]');
    if(master&256)selectors.push('[class*="ad-placeholder" i]','[class*="ad-reservation" i]');
    return selectors.join(',');
  }
  function kind(e) {
    if(terminalChains.has(e))return 'terminalAdChain';
    if (ctaCopy(e)) return 'cta';
    if(e.matches('div,aside')&&/^(?:इंस्टॉल ऐप|ऐप इंस्टॉल करें|ऐप में पढ़ें|ऐप डाउनलोड करें|ऐप खोलें|install app|get app)$/i.test((e.getAttribute('aria-label')||'').trim())&&e.childElementCount<=2)return 'appBadge';
    if (navImageApp(e)) return 'navImageApp';
    if(e.matches(tags)&&e.childElementCount===2&&Array.from(e.children).every(x=>officialStoreKind(x)))return 'storePair';
    if(e.matches(tags)&&e.childElementCount===1&&/(?:^| )(?:ad carousel|ads carousel|advertisement carousel)(?: |$)/.test(identity(e.firstElementChild)))return 'emptyCarousel';
    if (e.matches(tags) && e.childElementCount===1 && e.firstElementChild.matches('a[href]') &&
        /(?:^| )(?:read in app|read on app|app banner|app prompt|app install|app promotion)(?: |$)/.test(identity(e)) &&
        appDestination(e.firstElementChild)) return 'appBanner';
    if(e.matches('a[href]')&&e.childElementCount===1&&
       /(?:^| )(?:instant loan|loan offer|investment promo|digital gold|market news promo|promo badge|promotion badge|promotional badge|offer badge|promo widget)(?: |$)/.test(identity(e))&&
       /(?:^| )(?:slideshow|touchpoint|promo badge|promotion badge|offer badge)(?: |$)/.test(identity(e.firstElementChild))&&
       e.querySelector('img[alt],img[title]'))return 'imagePromo';
    if (e.matches('a[href]') && e.querySelector('img[alt],img[title]')) {
      try {
        const u=new URL(e.href,document.baseURI);
        if (u.protocol==='https:' && /^(?:wa\.me|api\.whatsapp\.com|whatsapp\.com|t\.me|telegram\.me)$/.test(u.hostname))
          return 'imageSocial';
      } catch {}
    }
    if (!e.matches(tags)) return '';
    const id = identity(e);
    if (accessIdentity.test(id)) return '';
    if (/(?:^| )(?:ad slot|ad container|ad wrapper|advertisement|adsbygoogle|ad strip|ad banner|ad div|ads div|ad placeholder|ad holder)(?: |$)/.test(id) &&
        /(?:^| )(?:sticky|fixed|floating|bottom|anchor)(?: |$)/.test(id)) return 'emptyad';
    if (/(?:^| )(?:breaking news|news ticker|headline ticker)(?: |$)/.test(id))
      return 'breaking';
    if (e.matches('footer,[role="contentinfo"]') ||
        /(?:^| )(?:floating footer|sticky footer|fixed footer|footer overlay|footer banner|footer dock)(?: |$)/.test(id))
      return 'footer';
    if (/(?:^| )(?:slideshow|touchpoint|social badge|social dock|share badge|share widget)(?: |$)/.test(id) && e.querySelector('img[alt],img[title]')) return 'imageSocial';
    if (/(?:^| )(?:social share|social sharing|share bar|sharebar|share buttons|floating share|sticky share|floating social)(?: |$)/.test(id))
      return 'social';
    if (/(?:^| )(?:newsletter|app install|install app|app banner|app download|subscription|subscribe)(?: |$)/.test(id) &&
        /(?:^| )(?:promo|promotion|popup|pop up|banner|offer|teaser|floating|sticky)(?: |$)/.test(id))
      return 'promotion';
    if (/(?:^| )(?:video|player|mini player|miniplayer)(?: |$)/.test(id) &&
        (floating.test(id) || /(?:^| )(?:mini player|miniplayer|picture in picture|pip video)(?: |$)/.test(id)))
      return 'video';
    if (/(?:^| )(?:chat|feedback|support chat)(?: |$)/.test(id) &&
        (floating.test(id) || /(?:^| )(?:widget|launcher|bubble)(?: |$)/.test(id)))
      return 'chat';
    if (/(?:^| )(?:promo badge|promotion badge|promotional badge|investment promo|market news promo|offer badge|marketing widget|promo widget|promotional widget)(?: |$)/.test(id)) return 'badge';
    if (floating.test(id) && promoIdentity.test(id)) {
      const local=' '+normalized((e.id||'')+' '+(e.getAttribute('class')||''))+' ';
      if ((master & 4) && local.includes(' app install overlay ')) return 'promotion';
      return 'badge';
    }
    if (e.matches('section,aside,div') && e.childElementCount===1 && e.firstElementChild.matches('a[href]') &&
        /(?:^| )(?:banner|promotion|promo|offer)(?: |$)/.test(identity(e.firstElementChild))) return 'offerBanner';
    if (e.matches('div,section') && e.childElementCount===1 &&
        /(?:^| )(?:video player|media player|player)(?: |$)/.test(identity(e.firstElementChild)) &&
        e.firstElementChild.matches('[data-state="failed"],[data-state="unavailable"],[data-state="empty"],[data-player-state="failed"],[data-player-state="unavailable"],[data-player-state="empty"]')) return 'terminalMedia';
    if (e.matches('section,aside,div') && e.childElementCount<=5 && e.childElementCount>0) {
      const action=e.querySelector(':scope > a[href],:scope > button,:scope > [role="button"],:scope > div > a[href],:scope > div > button');
      if(action) {
        const label=normalized(boundedText(action,60)||action.getAttribute('aria-label')||'');
        if(/^(?:read e paper|read epaper|check offer|get offer|download now|open in app)$/.test(label))return 'productPromo';
        if(e.childElementCount===1&&action.querySelector('img[alt]')&&
           /(?:loan|ऋण|लोन).*(?:check|see|view|get)\s+(?:the\s+)?offer/i.test(action.querySelector('img[alt]').alt.slice(0,180)))return 'productPromo';
      }
    }
    if(e.matches('div,section,aside')&&e.childElementCount===1&&e.firstElementChild.childElementCount<=6) {
      const links=boundedStoryLinks(e);
      if(links&&links.some(a=>normalized(a.textContent.trim())==='open in app')&&
         links.every(a=>{try{return /(?:^|\/)(?:deeplink|deep-link|web-to-app)(?:\/|$)/i.test(new URL(a.href,document.baseURI).pathname);}catch{return false;}}))return 'appStoryPromo';
    }
    if(e.matches('div,section')&&e.childElementCount===1&&e.firstElementChild.childNodes.length===0&&
        /(?:^| )(?:video player|media player|player)(?: |$)/.test(identity(e.firstElementChild)))return 'reserve';
    if (/(?:^| )(?:paid content|sponsored content|product promo|product promotion|advertisement|paid promotion|promotional module|sponsored module)(?: |$)/.test(id)) return 'paid';
    if (/(?:^| )(?:sponsored|promoted|promo card|promotional card|recommended content|recommended stories|recommended articles|related articles|recirculation)(?: |$)/.test(id))
      return 'card';
    // Local learned qualifiers never override a built-in category. Match
    // identity tokens only (ID/class), not text, labels, URL or selectors.
    // The ordinary destination safety path still independently authorizes a hide.
    if (master & 0x1fe) {
      const local = ' '+normalized((e.id||'')+' '+(e.getAttribute('class')||''))+' ';
      for(const [bit,words,category] of learnedQualifiers)
        if((master & bit) && local.includes(' '+words+' '))return category;
      const type=learnedSemanticEvidence.get(e);
      if(type&&(master&(1<<type))&&semanticMasterType(e)===type)return learnedQualifiers[type-1][2];
    }
    return '';
  }
  function safeNode(e) {
    if (!e.isConnected || visited.has(e) || e.shadowRoot || touched.has(e) ||
        e.matches(protectedNode) || e.closest(protectedNode) ||
        e.contains(document.activeElement) || e.matches('[tabindex]') ||
        e.matches('[data-state="open"],[data-state="active"],[aria-expanded="true"]'))
      return false;
    const role = e.getAttribute('role');
    if (role && !['none','presentation','complementary','contentinfo','region'].includes(role))
      return false;
    // Preserve an author-hidden or interactive state; never re-label it.
    return !e.hasAttribute(marker);
  }
  function genuineParagraph(e) {
    if (!e || !e.matches('p') || e.closest(protectedNode)) return false;
    const first = e.textContent.slice(0, 120).trim();
    return first.length >= 35;
  }
  const functionalPage = /(?:^| )(?:account settings|account management|account subscription|subscription settings|subscription management|manage (?:your )?subscription|billing settings|payment settings|payment details|checkout|profile settings|your account|your subscription|your plan)(?: |$)/;
  function isFunctionalSurface(candidate, h) {
    return functionalPage.test(identity(candidate)) ||
        functionalPage.test(normalized((h.textContent || '').slice(0,160)));
  }
  function readingSurface(candidate, h, fallback) {
    if (!candidate || candidate.shadowRoot || candidate.closest(protectedNode) ||
        isFunctionalSurface(candidate,h)) return null;
    const style = getComputedStyle(candidate);
    if (style.filter !== 'none' || style.visibility !== 'visible' || style.display === 'none') return null;
    if (!fallback) return candidate.querySelector('p') ? candidate : null;
    // Nonsemantic news readers often put a title and paragraphs in ordinary
    // divs. Require at least two genuine paragraphs in the same narrow
    // visible ancestor, never body/root or a functional/settings container.
    if (!candidate.matches('div,section,article,main,[role="main"]') ||
        candidate === document.body || candidate === document.documentElement) return null;
    // The bound counts paragraph candidates, not SVG/layout descendants.
    // Blink's tag collection is lazy; cap item() pulls without enumerating
    // the entire DOM or forcing style/geometry for decorative nodes.
    const paragraphs=candidate.getElementsByTagName('p');
    let matches=0;
    for(let i=0;i<24;++i) {
      const n=paragraphs.item(i);if(!n)break;
      if (!genuineParagraph(n)) continue;
      const r=n.getBoundingClientRect();
      if (r.width>70 && r.height>12 && getComputedStyle(n).visibility==='visible' && ++matches>=2)
        return candidate;
    }
    return null;
  }
  function articleRoot() {
    const semantic=document.querySelector('article,main,[role="main"]');
    if (semantic) {
      const h=semantic.querySelector('h1');
      if (h && isFunctionalSurface(semantic,h)) return null;
      if (h) {
        const hit=readingSurface(semantic,h,false);
        if (hit) return hit;
      }
    }
    const headings=document.getElementsByTagName('h1');
    for(let j=0;j<6;++j) {
      const h=headings.item(j);if(!h)break;
      if(h.closest(protectedNode)||h.getBoundingClientRect().width<70||
         getComputedStyle(h).visibility!=='visible')continue;
      if(functionalPage.test(normalized(h.textContent.slice(0,160))))return null;
      for(let a=h.parentElement,i=0;a&&i<8&&a!==document.body&&a!==document.documentElement;a=a.parentElement,++i) {
        if(isFunctionalSurface(a,h))return null;
        if(a.closest(protectedNode))break;
        const hit=readingSurface(a,h,true);
        if(hit)return hit;
      }
    }
    return null;
  }
  function listingRoot() {
    const h=document.querySelector('h1');
    if(h && functionalPage.test(normalized(h.textContent.slice(0,160))))return null;
    // News home/list pages may lack h1+p entirely. A group of >=3
    // distinct visible semantic headline links in a nonfunctional common
    // ancestor is a narrower listing witness, not an article proxy.
    const walk=document.createTreeWalker(document.body,NodeFilter.SHOW_ELEMENT);
    let n,steps=0,headlines=[];
    while((n=walk.nextNode())&&++steps<=768&&headlines.length<8) {
      if(!n.matches('h2,h3,[role="heading"][aria-level="2"],[role="heading"][aria-level="3"]')||n.closest(protectedNode))continue;
      const a=n.closest('a[href]')||n.querySelector('a[href]');
      if(!a||a.matches('[aria-current],[role="menuitem"],[role="tab"]')||n.textContent.trim().length<12)continue;
      const r=n.getBoundingClientRect();
      if(r.width<70||r.height<10||getComputedStyle(n).visibility!=='visible')continue;
      try {const u=new URL(a.href,document.baseURI);if(!/^https?:$/.test(u.protocol))continue;}catch{continue;}
      if(!headlines.some(x=>x.a===a))headlines.push({n,a});
    }
    if(headlines.length<3)return null;
    for(let a=headlines[0].n.parentElement,i=0;a&&i<6&&a!==document.body&&a!==document.documentElement;a=a.parentElement,++i) {
      if(a.closest(protectedNode)||functionalPage.test(identity(a)))return null;
      if(headlines.filter(x=>a.contains(x.n)).length>=3)return a;
    }
    return null;
  }
  function readingControlRects(article) {
    const out=[],walk=document.createTreeWalker(article,NodeFilter.SHOW_ELEMENT);
    let n,steps=0;
    while((n=walk.nextNode())&&++steps<=320&&out.length<6) {
      if(!n.matches('a[href],button,[role="button"]')||n.closest(protectedNode)||n.matches('[disabled],[aria-disabled="true"],[hidden]'))continue;
      const text=normalized((n.textContent||n.getAttribute('aria-label')||'').slice(0,80));
      if(!/^(?:show full article|read full article|expand article|show full story|read full story)$/.test(text))continue;
      const r=n.getBoundingClientRect();
      if(r.width>24&&r.height>12&&r.bottom>0&&r.top<innerHeight&&getComputedStyle(n).visibility==='visible')out.push({e:n,rect:r});
    }
    return out;
  }
  function utilityFooter(e,article,reads) {
    if(!e.matches('footer,[role="contentinfo"]')||e.matches('[role="navigation"]')||!safeNode(e)||
       article.contains(e)||e.contains(article)||!(article.compareDocumentPosition(e)&Node.DOCUMENT_POSITION_FOLLOWING))return false;
    const style=getComputedStyle(e),r=e.getBoundingClientRect();
    if(!['fixed','sticky'].includes(style.position)||style.visibility!=='visible'||style.display==='none'||
       r.height<75||r.height>innerHeight*.55||r.width<innerWidth*.45||r.bottom<innerHeight-80)return false;
    if(!obscuresReading(e,r,reads))return false;
    // Footer links and footer-local navigation remain available; don't alter
    // any actual access/consent/login/transaction/urgent interaction surface.
    const unsafe='form,input,textarea,select,dialog,[role="dialog"],[role="alertdialog"],[role="alert"],[role="status"],[aria-live],[aria-modal="true"],[inert],[contenteditable],[popover],video,audio,iframe,object,embed';
    if(e.matches(unsafe)||e.querySelector(unsafe))return false;
    const walk=document.createTreeWalker(e,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT);
    let n,steps=0,links=0,text='';
    while((n=walk.nextNode())) {
      if(++steps>240)return false;
      if(n.nodeType===Node.TEXT_NODE) {
        if(n.parentElement?.matches('script,style'))continue;
        text+=' '+(n.nodeValue||'').slice(0,100);
        if(text.length>2800)return false;
      } else {
        if(n.shadowRoot||n.matches(unsafe)||accessIdentity.test(identity(n)))return false;
        if(n.matches('a[href]'))++links;
      }
    }
    if(links<4||!(/copyright|©|all rights reserved|about (?:us|the site)|editorial policy|advertis(?:e|ing)/i.test(text))||accessText.test(text))return false;
    return true;
  }
  function defloatFooter(e,article,reads) {
    if(!utilityFooter(e,article,reads))return false;
    const oldY=scrollY;
    mark(e,'d','footer');
    if(!marked.has(e))return false;
    // Footer after the reading root may enter normal flow at the end.
    // Never retain a move if current visible reading/control geometry shifts.
    if(getComputedStyle(e).position!=='static'||Math.abs(scrollY-oldY)>1||
       !reads.every(x=>{const n=x.e.getBoundingClientRect();return ['top','left','width','height'].every(k=>Math.abs(n[k]-x.rect[k])<1.1)})) {
      restore(e);return false;
    }
    return true;
  }
  function standaloneAppBanner(e,context) {
    if(userClick||!safeNode(e)||e.childElementCount!==1||!appDestination(e.firstElementChild)||
       e.contains(context)||e.querySelector('h1,h2,h3,article,main,nav,form,input,button,[role="button"],[aria-current],[aria-controls],[aria-expanded],[aria-haspopup]'))return '';
    const bits=inspect(e);
    if(!bits||bits.links!==1||bits.videos||bits.buttons||bits.text.length>180||
       !/(?:read|open|watch|get|install|download) (?:in |on |the |our )*(?:the )?app(?:s)?\b/i.test(bits.text))return '';
    const style=getComputedStyle(e),r=e.getBoundingClientRect();
    if(!['fixed','sticky'].includes(style.position)||style.visibility!=='visible'||style.display==='none'||
       r.height<24||r.height>120||r.width>innerWidth+2||r.width<70)return '';
    return style.position==='fixed'?'f':'s';
  }
  function readingRects(article) {
    const res = [];
    const bottom = innerHeight || document.documentElement.clientHeight;
    for(const [tag,cap] of [['h1',6],['p',64]]) {
      const nodes=article.getElementsByTagName(tag);
      for(let i=0;i<cap&&res.length<12;++i) {
        const e=nodes.item(i);if(!e)break;
        if(e.closest(protectedNode)||tag==='p'&&!genuineParagraph(e))continue;
        const rect=e.getBoundingClientRect();
        if(rect.width>70&&rect.height>12&&rect.bottom>0&&rect.top<bottom) {
          const s=getComputedStyle(e);
          if(s.visibility==='visible'&&s.display!=='none')res.push({e,rect});
        }
      }
    }
    return res;
  }
  function obscuresReading(e, rect, reads) {
    if (!document.elementsFromPoint) return false;
    for (const row of reads) {
      if (e.contains(row.e)) continue;
      const r = row.rect;
      const left = Math.max(0, rect.left, r.left);
      const right = Math.min(innerWidth, rect.right, r.right);
      const top = Math.max(0, rect.top, r.top);
      const bottom = Math.min(innerHeight, rect.bottom, r.bottom);
      if (right-left < 24 || bottom-top < 12) continue;
      const hit = document.elementsFromPoint((left+right)/2, (top+bottom)/2);
      const cover = hit.findIndex(n => e.contains(n));
      const reading = hit.findIndex(n => row.e.contains(n));
      if (cover >= 0 && reading > cover) return true;
    }
    return false;
  }
  function safeStorePair(e,context) {
    if(userClick||visited.has(e)||touched.has(e)||e.hasAttribute(marker)||!e.isConnected||
       e.closest('nav,[role="navigation"],footer,form,dialog,article,p,li')||!explicitHeader(e)||
       e.childElementCount!==2||e.textContent.trim().length>8)return '';
    const kinds=Array.from(e.children).map(officialStoreKind);
    if(!kinds.includes('ios')||!kinds.includes('android'))return '';
    if(Array.from(e.children).some(a=>a.matches('[aria-current],[aria-expanded],[aria-controls],[role="menuitem"],[role="tab"]')||
       a.querySelectorAll('svg,img').length!==1))return '';
    const st=getComputedStyle(e),r=e.getBoundingClientRect();
    if(st.visibility!=='visible'||st.display==='none'||r.width>180||r.width<20||r.height>70||r.height<10)return '';
    return ['fixed','absolute'].includes(st.position)?'f':'s';
  }
  function safeNavImageApp(e,article) {
    if(userClick||visited.has(e)||touched.has(e)||e.hasAttribute(marker)||!e.isConnected||!navImageApp(e)||
       e.matches('[aria-current],[aria-expanded],[aria-controls],[aria-haspopup],[role="menuitem"],[role="tab"],[disabled]')||
       e.closest('form,dialog,footer,p,[role="menu"],[role="tablist"],[aria-modal="true"]'))return false;
    let nav=e.closest('nav,[role="navigation"]');
    if(!nav)for(let a=e.parentElement,i=0;a&&i<5;a=a.parentElement,++i)if(/(?:^| )(?:bottom nav|bottom navigation|mobile nav|mobile navigation)(?: |$)/.test(identity(a))){nav=a;break;}
    if(!nav)for(let a=e.parentElement,i=0;a&&i<4;a=a.parentElement,++i) {
      const r=a.getBoundingClientRect(),st=getComputedStyle(a);
      if(st.position==='fixed'&&r.bottom>=innerHeight-80&&r.height<=120&&r.width>=innerWidth*.6&&a.querySelectorAll('a,button,[role="button"]').length>=3){nav=a;break;}
    }
    if(!nav||nav.querySelectorAll('a,button,[role="button"]').length<3)return false;
    const r=e.getBoundingClientRect(),st=getComputedStyle(e),nr=nav.getBoundingClientRect();
    return st.visibility==='visible'&&st.display!=='none'&&r.width>=24&&r.width<=180&&r.height>=24&&r.height<=90&&
      nr.bottom>=innerHeight-80&&nr.height<=120&&!accessIdentity.test(identity(e));
  }
  function safeFloatingAppCTA(e,article,reads) {
    if(!appCopy(e)||userClick||visited.has(e)||touched.has(e)||e.hasAttribute(marker)||!e.isConnected||
       e.matches('[aria-current],[aria-expanded],[aria-controls],[aria-haspopup],[role="menuitem"],[role="tab"],[disabled]')||
       e.closest('nav,[role="navigation"],form,dialog,footer,p,li,[aria-modal="true"]')||accessIdentity.test(identity(e)))return false;
    const style=getComputedStyle(e);
    return style.position==='fixed'&&floatGeometry(e,'promotion',reads,style);
  }
  function emptyCarousel(e,reads) {
    if(!safeNode(e)||e.childElementCount!==1)return '';
    const style=getComputedStyle(e),r=e.getBoundingClientRect();
    if(!['fixed','sticky'].includes(style.position)||r.height<24||r.height>100||
       r.bottom<innerHeight-112||!floatGeometry(e,'emptyad',reads,style))return '';
    const walk=document.createTreeWalker(e,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT);
    let n,count=0,terminal=0;
    while((n=walk.nextNode())) {
      if(++count>40)return '';
      if(n.nodeType===Node.TEXT_NODE) {
        if(n.parentElement?.matches('script'))continue;
        if((n.nodeValue||'').trim())return '';
      } else if(n.matches('script')) {
        if(getComputedStyle(n).display!=='none')return '';
      } else {
        if(n.shadowRoot||n.matches(protectedChild)||n.matches('a[href],button,img,svg,video,audio,[data-loading],[data-src],[aria-busy="true"],[data-placeholder],[data-skeleton],.loading,.placeholder,.skeleton'))return '';
        if(!/(?:^| )(?:ad|ads|advertisement|carousel|slide|slides|wrapper|slot|container)(?: |$)/.test(identity(n)))return '';
        if(n.matches('div,section')&&/(?:^| )(?:ad slot|ad container|adsbygoogle)(?: |$)/.test(identity(n))&&getComputedStyle(n).display==='none'&&!n.textContent.trim())++terminal;
      }
    }
    if(!terminal)return '';
    return style.position==='fixed'?'f':'s';
  }
  function standaloneProductPromo(e,article) {
    if(userClick||!safeNode(e)||e.contains(article)||
       e.querySelector('h1,h2,h3,p,article,main,nav,form,input,textarea,select,[aria-current],[aria-controls],[aria-expanded],[aria-haspopup]'))return false;
    const bits=inspect(e);
    if(!bits||bits.videos||bits.links+bits.buttons!==1||bits.text.length>350)return false;
    const control=e.querySelector('a[href],button,[role="button"]');
    if(!control)return false;
    const images=e.querySelectorAll('img[alt],img[title]');
    if(images.length>4)return false;
    let alt='';
    for(const image of images)alt+=' '+(image.getAttribute('alt')||'').slice(0,150)+' '+(image.getAttribute('title')||'').slice(0,100);
    const text=bits.text+' '+alt;
    const epaper=/anytime\s*[, ]*anywhere/i.test(text)&&/read\s+e[ -]?paper/i.test(text)&&/e[ -]?paper.*(?:multiple devices|on devices|on your devices)/i.test(alt);
    const loan=/(?:loan|ऋण|लोन)/i.test(text)&&/(?:check|see|view|get)\s+(?:the\s+)?offer/i.test(text)&&
      (/(?:starting|interest|rate|powered by)/i.test(text)&&/\d+(?:[.,]\d+)?\s*(?:%|lakh|crore|₹|rs)/i.test(text));
    const app=/(?:insights|news|reporting).*(?:free|better|smoother).*app/i.test(text)&&
      /(?:download now|get app|open in app|read in app)/i.test(text)&&
      (appDestination(control)||/(?:^| )(?:app download|app promotion|app insights)(?: |$)/.test(identity(e))||/get\s+(?:insights|news|reporting)\s+for\s+free\s+(?:on|in)\s+(?:the\s+)?app/i.test(text));
    if(!epaper&&!loan&&!app)return false;
    const st=getComputedStyle(e),r=e.getBoundingClientRect();
    if(st.visibility!=='visible'||st.display==='none'||r.height<15||r.height>220||r.width<70)return false;
    if(!article.contains(e)&&!(loan&&e.childElementCount===1&&images.length===1&&
       /loan.*(?:check|see|view|get)\s+(?:the\s+)?offer/i.test(alt)&&r.height<=80&&
       (e.compareDocumentPosition(article)&Node.DOCUMENT_POSITION_FOLLOWING)))return false;
    // Don't mistake a genuine finance product tool or the current reading
    // topic for cross-selling; loan promotion requires independent context.
    if(loan&&/(?:loan calculator|apply for (?:a )?loan|personal loan application|loan account)/i.test(article.querySelector('h1')?.textContent||''))return false;
    return true;
  }
  function floatGeometry(e, k, reads, style) {
    if (!['fixed','sticky'].includes(style.position) ||
        style.display === 'none' || style.visibility !== 'visible' ||
        parseFloat(style.opacity) <= 0.1 || style.pointerEvents === 'none') return false;
    const w = innerWidth || document.documentElement.clientWidth;
    const h = innerHeight || document.documentElement.clientHeight;
    if (!w || !h) return false;
    const r = e.getBoundingClientRect();
    const iw = Math.min(w, r.right) - Math.max(0, r.left);
    const ih = Math.min(h, r.bottom) - Math.max(0, r.top);
    // No giant intercepting element, full-screen splash, or non-obstruction.
    if (iw < 24 || ih < 24 || ih > h * 0.46 || iw * ih > w * h * 0.43 ||
        !obscuresReading(e, r, reads)) return false;
    const edge = r.top <= 24 || r.bottom >= h - 24 || r.left <= 20 || r.right >= w - 20;
    return edge || k === 'promotion';  // Explicit non-modal promo may float centrally.
  }
  function emptyAdStrip(e, reads) {
    // Only dedicated fixed advertising strip content. Script remains in DOM
    // and executes as authorized by page; script text is not reading content.
    if (e.childElementCount>4 || e.querySelector('img,svg,canvas,video,audio,iframe,object,embed,a[href],button,form,input,textarea,select,[data-loading],[aria-busy="true"],[data-placeholder],[data-skeleton],.loading,.placeholder,.skeleton')) return '';
    const walk=document.createTreeWalker(e,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT);
    let n,count=0;
    while ((n=walk.nextNode())) {
      if (++count>32) return '';
      if (n.nodeType===Node.TEXT_NODE) {
        if (n.parentElement?.matches('script')) continue;
        if ((n.nodeValue||'').trim()) return '';
      } else if (n.matches('script')) {
        if (getComputedStyle(n).display!=='none') return '';
      } else {
        if (n.shadowRoot || n.matches(protectedChild) ||
            !/(?:^| )(?:ad slot|ad unit|adsbygoogle|advertisement|ad div|ads div|ad container|ad placeholder|ad holder)(?: |$)/.test(identity(n))) return '';
      }
    }
    const style=getComputedStyle(e);
    if (style.position!=='fixed'||style.backgroundImage!=='none'||
        e.getBoundingClientRect().bottom<innerHeight-Math.min(112,innerHeight*.18)) return '';
    for (const pseudo of ['::before','::after']) {
      const p=getComputedStyle(e,pseudo);
      if (!['none','normal'].includes(p.content)||p.backgroundImage!=='none') return '';
    }
    if(floatGeometry(e,'emptyad',reads,style))return 'f';
    const r=e.getBoundingClientRect(),w=innerWidth,h=innerHeight;
    if(style.visibility!=='visible'||style.display==='none'||parseFloat(style.opacity)<=.1||
       style.pointerEvents==='none'||r.width<w*.45||r.width>w+2||r.height<16||r.height>Math.min(112,h*.18)||
       r.bottom<h-Math.min(112,h*.18)||r.top>=h||r.left>=w||r.right<=0)return '';
    // Even above a hero image or blank area, a proven empty dedicated fixed
    // ad strip is optional. Require explicit separate slot and own hit,
    // preserving ordinary navigation/status controls and nonterminal media.
    const child=e.firstElementChild;
    if(e.childElementCount!==1||!child||!/(?:^| )(?:ad slot|ad unit|adsbygoogle|advertisement|ad div|ads div|ad container|ad placeholder|ad holder)(?: |$)/.test(identity(child)))return '';
    const x=Math.max(0,Math.min(w-1,(r.left+r.right)/2)),y=Math.max(0,Math.min(h-1,(r.top+r.bottom)/2));
    return e.contains(document.elementFromPoint(x,y))?'f':'';
  }
  function fixedHeaderSocial(e) {
    if(!e.matches('a[href]')||!e.closest('header,[role="banner"]')||
       e.closest('p,nav,form,footer,[role="navigation"],dialog,[role="dialog"],[aria-modal="true"],[inert],[contenteditable]')||
       e.matches('[aria-current],[aria-controls],[aria-haspopup],[aria-expanded],[aria-pressed],[tabindex],[role="menuitem"],[role="tab"]')||
       e.querySelector('a,button,form,input,video,audio')||getComputedStyle(e).position!=='fixed')return false;
    // Header is the sole ancestor-role exemption, not interactive/consent
    // shells nested inside it.
    for(let a=e;a&&a!==document.body;a=a.parentElement) {
      if((a.matches(protectedNode)&&!a.matches('header'))||accessIdentity.test(identity(a)))return false;
    }
    try{const u=new URL(e.href,document.baseURI);return u.protocol==='https:'&&/^(?:wa\.me|api\.whatsapp\.com|whatsapp\.com|t\.me|telegram\.me)$/.test(u.hostname)}catch{return false;}
  }
  function isolatedImagePromo(e) {
    if(!e.matches('a[href]')||!e.isConnected||visited.has(e)||touched.has(e)||userClick||
       e.hasAttribute(marker)||e.shadowRoot||e.contains(document.activeElement)||
       e.matches('[aria-current],[aria-controls],[aria-haspopup],[aria-expanded],[aria-pressed],[tabindex],[role="menuitem"],[role="tab"],[disabled]')||
       e.closest('p,nav,form,footer,[role="navigation"],dialog,[role="dialog"],[aria-modal="true"],[inert],[contenteditable]')||
       e.querySelector('a,button,form,input,textarea,select,iframe,video,audio,[aria-controls],[aria-haspopup],[aria-expanded]')||
       e.childElementCount!==1||!e.closest('header,[role="banner"]'))return false;
    for(let a=e;a&&a!==document.body;a=a.parentElement)if((a.matches(protectedNode)&&!a.matches('header'))||accessIdentity.test(identity(a)))return false;
    const bits=inspect(e);if(!bits||bits.text||bits.buttons||bits.videos||bits.links||bits.expanded)return false;
    const style=getComputedStyle(e),child=e.firstElementChild,cs=getComputedStyle(child),r=child.getBoundingClientRect();
    if(style.position!=='fixed'||style.visibility!=='visible'||style.display==='none'||cs.visibility!=='visible'||cs.display==='none'||
       r.width<24||r.width>160||r.height<18||r.height>110||r.right<=0||r.left>=innerWidth||r.bottom<=0||r.top>=innerHeight)return false;
    try{const u=new URL(e.href,document.baseURI);if(!/^https?:$/.test(u.protocol)||accessIdentity.test(normalized(u.pathname)))return false;}catch{return false;}
    const images=child.querySelectorAll('img[alt],img[title]');
    if(images.length<2||images.length>3)return false;
    let visible=false;
    for(const image of images) {
      const words=normalized((image.alt||'')+' '+(image.title||''));
      if(!/(?:^| )(?:digital gold|invest in gold|investment offer|instant loan|personal loan|market news|daily market news|special offer|news on whats ?app|follow us on whats ?app)(?: |$)/.test(words))return false;
      let positioned=false;for(let a=image,i=0;a&&a!==child&&i<4;a=a.parentElement,++i)if(['absolute','fixed'].includes(getComputedStyle(a).position)){positioned=true;break;}
      if(positioned){const q=image.getBoundingClientRect();if(q.width>=24&&q.height>=18&&q.right>0&&q.left<innerWidth&&q.bottom>0&&q.top<innerHeight&&e.contains(document.elementFromPoint(Math.max(0,Math.min(innerWidth-1,(q.left+q.right)/2)),Math.max(0,Math.min(innerHeight-1,(q.top+q.bottom)/2)))))visible=true;}
    }
    return visible;
  }
  function socialImageBadge(e,reads) {
    if (e.closest('p,nav,form,footer,[role="navigation"]')||e.closest('header,[role="banner"]')&&!fixedHeaderSocial(e)) return '';
    const bits=inspect(e);
    if (!bits || bits.text || bits.videos || bits.buttons || bits.links>2 || bits.expanded) return '';
    const images=e.querySelectorAll('img[alt],img[title]');
    if (!images.length || images.length>3) return '';
    const s=getComputedStyle(e),r=e.getBoundingClientRect();
    if (!['fixed','absolute','relative','sticky'].includes(s.position)||
        s.visibility!=='visible'||s.display==='none'||r.width>160||r.height>110||
        r.width<24||r.height<18) return '';
    let overlay=false,explicit=0;
    for (const image of images) {
      const label=normalized((image.getAttribute('alt')||'')+' '+(image.getAttribute('title')||''));
      if (!/(?:^| )(?:news on|follow us on|join us on|share on) (?:whats ?app|telegram|facebook|linkedin|twitter)(?: |$)/.test(label)) return '';
      ++explicit;
      let positioned=false;
      for(let a=image,i=0;a&&a!==e&&i<4;a=a.parentElement,++i) {
        if(['absolute','fixed'].includes(getComputedStyle(a).position)) {positioned=true;break;}
      }
      if (positioned && obscuresReading(e,image.getBoundingClientRect(),reads)) overlay=true;
    }
    // Single unlabeled or unpositioned reading illustrations never qualify;
    // two matching image variants independently establish promotional intent.
    if (!overlay || explicit<(e.matches('a[href]')?1:2)) return '';
    return ['fixed','absolute'].includes(s.position)?'f':'s';
  }
  function safeFloat(e, k, reads, article) {
    const headerSocial=k==='imageSocial'&&fixedHeaderSocial(e)&&e.isConnected&&!visited.has(e)&&!touched.has(e)&&
      !e.shadowRoot&&!e.hasAttribute(marker)&&!e.contains(document.activeElement)&&!e.matches(protectedNode)&&!accessIdentity.test(identity(e));
    if ((!safeNode(e)&&!headerSocial) || ['promotion','chat','video','badge'].includes(k) && userClick ||
        document.fullscreenElement || document.pictureInPictureElement) return '';
    // Avoid an article/container that holds the actual reading surface.
    if (e === article || e.contains(article) || e.querySelector('h1,article,main,[role="main"]'))
      return '';
    if (k === 'emptyad') return emptyAdStrip(e,reads);
    if (k === 'imageSocial') return socialImageBadge(e,reads);
    const bits = inspect(e);
    if (!bits || bits.expanded) return '';
    const {text,links,buttons,videos,video,dismiss} = bits;
    const id = identity(e);
    // Category-specific second independent evidence (in addition to position
    // and reading overlap); don't hide arbitrary named or geometrical boxes.
    if (k === 'badge') {
      let offersLink = false;
      const anchor = e.querySelector('a[href]');
      if (anchor && promoIdentity.test(id)) {
        try { const u = new URL(anchor.href,document.baseURI);
          offersLink = /^https?:$/.test(u.protocol) &&
            /(?:^|\/)(?:offer|offers|promotion|promotions)(?:\/|$)/i.test(u.pathname);
        } catch {}
      }
      if (videos || links + buttons !== 1 || text.length > 160 ||
          !offersLink && !/(?:invest\s+in|start\s+small|get\s+daily|special\s+offer|get\s+(?:market|investment)\s+news|upgrade\s+to|try\s+(?:our|the)|shop\s+now|buy\s+now|limited\s+offer)/i.test(text)) return '';
    } else if (k === 'footer') {
      const explicitFooter = /(?:^| )(?:floating footer|sticky footer|fixed footer|footer overlay|footer banner|footer dock)(?: |$)/.test(id);
      const ordinarySignals = /copyright|©|all rights reserved|terms of use|about (?:us|the site)/i.test(text);
      const textualFooter = explicitFooter && /copyright|©|all rights reserved/i.test(text) &&
          /about (?:us|the site)|editorial policy|advertis(?:e|ing)|terms of use/i.test(text);
      if (videos || buttons > 1 || !(links >= 2 && ordinarySignals || textualFooter)) return '';
    } else if (k === 'breaking') {
      if (videos || text.length < 8 ||
          !/breaking\s+news|news\s+alert|just\s+in|latest\s+news|عاجل|أخبار\s+عاجلة|ब्रेकिंग\s*न्यूज़|ताज़ा\s+खबर/i.test(text))
        return '';
    } else if (k === 'social') {
      if (videos || links + buttons < 2 ||
          !/share|social|facebook|whatsapp|twitter|telegram|linkedin/.test(id + ' ' + normalized(text)))
        return '';
    } else if (k === 'promotion') {
      if (videos || !dismiss ||
          !/news\s*letter|sign\s*up\s+for|download\s+(?:our|the)\s+(?:(?:free|news|mobile|official)\s+){0,2}app|install\s+(?:our|the)\s+(?:(?:free|news|mobile|official)\s+){0,2}app|get\s+the\s+app|subscribe|special offer/i.test(text))
        return '';
    } else if (k === 'chat') {
      if (videos || links + buttons !== 1 || text.length > 160 ||
          !/chat|feedback|help|support/i.test(text + ' ' + id)) return '';
    } else if (k === 'video') {
      // Only an explicit floating player with one already autoplaying muted
      // video. Do not touch actual media state or selected/player/fullscreen.
      if (videos !== 1 || !video.autoplay || !video.muted || !video.defaultMuted ||
          video.paused || video.ended || video.controls || video.seeking ||
          touched.has(video) || video === document.activeElement) return '';
    } else return '';
    const s = getComputedStyle(e);
    if (!floatGeometry(e, k, reads, s)) return '';
    // A sticky box still participates in normal flow: conceal it without
    // a layout collapse. Fixed boxes are out of flow; a card is prepaint only.
    return s.position === 'sticky' ? 's' : 'f';
  }
  function trackedHeaderSubscribe(e,header) {
    if (!header || ctaCopy(e)!=='subscribe' || !e.matches('a[href]') ||
        !e.parentElement || e.parentElement.childElementCount!==1) return false;
    const id=identity(e)+' '+identity(e.parentElement);
    if (!/(?:^| )(?:subscribe|subscription|subscribebtn|subscribe button)(?: |$)/.test(id)) return false;
    try {
      const u=new URL(e.href,document.baseURI);
      if(u.origin!==location.origin || !/\/(?:subscribe|subscription)\/?$/i.test(u.pathname))return false;
      for(const key of ['ref','utm_source','utm_medium','campaign']) {
        const v=u.searchParams.get(key)||'';
        if(v.length<=80 && /(?:^| )(?:header|topheader|top header|banner|promo|promotion|marketing|offer)(?: |$)/.test(normalized(v)))return true;
      }
    } catch {}
    return false;
  }
  function isSharedLoginToolbar(a,e,header) {
    const words=identity(a);
    if(!header || !header.contains(a) || !/(?:^| )(?:login|log in|sign in|signin)(?: |$)/.test(words) ||
       /(?:pay ?wall|captcha|payment|checkout|consent|verification|access gate|restricted|metered)/i.test(words))return false;
    const controls=a.querySelectorAll('a[href],button,[role="button"]');
    if(controls.length>16)return false;
    // Only exemption for a shared toolbar with a separate ordinary sign-in
    // control, never the actual authentication action or open form itself.
    return Array.from(controls).some(c=>c!==e && !e.contains(c) &&
      /(?:^| )(?:login|log in|sign in|signin)(?: |$)/.test(normalized(identity(c)+' '+(c.textContent||'').slice(0,40)+' '+(c.getAttribute('href')||'').slice(0,80))));
  }
  function separateHeaderSearch(a,e,header) {
    if(!header||!header.contains(a)||!a.contains(e)||e.closest('form,[role="form"]'))return false;
    const forms=a.querySelectorAll('form,[role="form"],input,textarea,select,[contenteditable]');
    if(!forms.length||forms.length>16)return false;
    for(const f of forms) {
      if(f.contains(e)||e.contains(f))return false;
      if(f.matches('form,[role="form"]')) {
        const fields=f.querySelectorAll('input,textarea,select,[contenteditable]');
        const interactive=Array.from(fields).filter(x=>!x.matches('input[type="hidden"]'));
        if(!interactive.length||fields.length>8||interactive.some(x=>!searchField(x)))return false;
        const meta=normalized(identity(f)+' '+(f.getAttribute('action')||'')+' '+(f.getAttribute('role')||''));
        if(!/(?:^| )(?:search|topsearch)(?: |$)/.test(meta)&&!interactive.some(x=>x.matches('input[type="search"]')||/^search$/i.test((x.getAttribute('aria-label')||'').trim())))return false;
      } else if(f.matches('input[type="hidden"]')) {
        const owner=f.closest('form,[role="form"]');
        if(!owner||!a.contains(owner))return false;
      } else if(!searchField(f))return false;
    }
    return true;
  }
  function searchField(e) {
    if(!e.matches('input')||e.matches('input[type="password"],input[type="email"],input[type="tel"],input[type="number"],input[type="file"]'))return false;
    if(e.matches('input[type="search"]'))return true;
    const t=normalized(identity(e)+' '+(e.getAttribute('placeholder')||'')+' '+(e.getAttribute('name')||''));
    return /(?:^| )search(?: |$)/.test(t)&&!/(?:payment|password|login|sign in|account|email|phone|otp)/.test(t);
  }
  function isolatedNavAppCTA(e,nav,article) {
    if(!nav||!appCopy(e)||!externalAppDestination(e)||!e.matches('a[href]'))return false;
    const box=nav.getBoundingClientRect(),r=e.getBoundingClientRect();
    if(box.top<-30||box.bottom>200||box.height<20||box.height>120||box.width<innerWidth*.45||
       r.width<24||r.width>210||r.height<15||r.height>90)return false;
    // A genuine menu remains intact: this one independent graphical/text
    // app-distribution action must have separate visible chrome controls.
    const seen=new Set();let menuCue=false;
    for(let a=e.parentElement,branch=e,i=0;a&&i<5;branch=a,a=a.parentElement,++i) {
      if(a.childElementCount<=16)for(const sib of a.children) {
        if(sib===branch||sib.contains(e)||seen.has(sib))continue;
        const q=sib.getBoundingClientRect(),st=getComputedStyle(sib);
        if(q.width<18||q.height<14||q.width>innerWidth*.8||q.height>90||q.right<=0||q.left>=innerWidth||
           st.visibility!=='visible'||st.display==='none')continue;
        if(sib.matches('a[href],button,[role="button"],svg,img')||sib.querySelector('a[href],button,[role="button"],svg,img')) {
          seen.add(sib);
          if(sib.matches('nav,[role="navigation"]')||/(?:^| )(?:nav|navigation|menu|hamburger)(?: |$)/.test(identity(sib)))menuCue=true;
          const cues=sib.querySelectorAll('button,[role="button"],a[href],[aria-label]');
          for(let j=0;j<Math.min(cues.length,8);++j) {
            const c=cues[j],q=c.getBoundingClientRect();
            if(q.width>=14&&q.height>=14&&getComputedStyle(c).visibility==='visible'&&
               /^(?:menu|navigation|open menu|main menu|hamburger)$/.test(normalized(c.getAttribute('aria-label')||'')))menuCue=true;
          }
        }
      }
      if(a===nav)break;
    }
    if(seen.size>=2)return true;
    // Compact responsive top chrome can retain only its genuine menu.
    // For this one-control case require the independently identified menu,
    // an exact aria-named sole SVG with no visible text, a recognized HTTPS
    // app deep link (not an ordinary site/app page or arbitrary URL), and
    // genuine public reading, not an app acquisition/support page.
    if(seen.size!==1||!menuCue||!article||e.childElementCount!==1||
       !e.firstElementChild.matches('svg')||!(e.getAttribute('aria-label')||'').trim()||(e.innerText||'').trim())return false;
    try{const u=new URL(e.href,document.baseURI);if(u.protocol!=='https:'||!/(?:^|\.)(?:sng\.link|page\.link|app\.link|onelink\.me)$/.test(u.hostname))return false;}catch{return false;}
    const h=article.querySelector('h1');
    if(!h||isFunctionalSurface(article,h)||/(?:get|install|download|open|watch|read)\s+(?:our |the |this )?app\b|\bapp\s+(?:download|installation|support)\b/i.test((h.textContent||'').slice(0,160)))return false;
    const ps=article.getElementsByTagName('p');
    for(let i=0;i<24;++i){const p=ps.item(i);if(!p)break;
      const q=p.getBoundingClientRect();
      if(genuineParagraph(p)&&q.width>=70&&q.height>12&&getComputedStyle(p).visibility==='visible')return true;
    }
    return false;
  }
  function separateTrackedLoginShell(a,e,header) {
    // Only a tracked public-header subscription offer may be separated from
    // an independently named, empty hidden login shell and visible search.
    // Never infer this from a generic account name or actual credential form.
    if(!header||!header.contains(a)||!a.contains(e)||a.childElementCount>12||
       !/(?:^| )(?:login|log in|signin|sign in)(?: |$)/.test(identity(a))||
       /(?:pay ?wall|captcha|payment|checkout|consent|verification|access gate|restricted|metered)/i.test(identity(a))||
       a.querySelector('form,input,textarea,select,[contenteditable],[role="form"]'))return false;
    let shell=false,search=false;
    for(const c of a.children) {
      if(c.contains(e)||e.contains(c))continue;
      const words=identity(c),r=c.getBoundingClientRect(),style=getComputedStyle(c);
      if(/(?:^| )(?:sso|login|log in|signin|sign in|authentication|account)(?: |$)/.test(words)&&
         (style.display==='none'||style.visibility==='hidden'||r.width===0&&r.height===0)&&
         !c.textContent.trim()&&!c.querySelector('form,input,button,textarea,select,a[href],[role="dialog"]'))shell=true;
      if(/(?:^| )search(?: |$)/.test(words)&&r.width>=18&&r.height>=18&&
         style.display!=='none'&&style.visibility==='visible'&&
         (c.matches('a[href],button,[role="button"],svg')||!!c.querySelector('a[href],button,[role="button"],svg')))search=true;
    }
    return shell&&search;
  }
  function safeCTA(e, article) {
    // Exact unsolicited, isolated promotional CTA only, in an article context.
    // Do not collapse toolbar/menu/tab destinations, reading links, forms,
    // access gates, pricing/checkouts, or a user-opened control.
    if(appCopy(e)&&appFunctionalSurface(e,article))return false;
    if(/^(?:subscribe|go pro(?: now)?|upgrade to pro)$/.test(ctaCopy(e))&&
       (fallbackPaidPrimary()||fallbackGuard()))return false;
    const nav=e.closest('nav,[role="navigation"]');
    const navApp=!!nav && isolatedNavAppCTA(e,nav,article);
    if (nav && !navApp) return false;
    if (userClick || visited.has(e) || touched.has(e) ||
        e.hasAttribute(marker) || !e.isConnected || e.shadowRoot ||
        e.matches('[aria-current],[aria-haspopup],[aria-controls],[aria-expanded],[aria-pressed],[disabled],[hidden],[tabindex],[role="menuitem"],[role="tab"]') ||
        e.contains(document.activeElement) ||
        e.closest('form,menu,[role="menu"],[role="menubar"],[role="tablist"],footer,p,li,article h1,article h2,article h3,dialog,[role="dialog"],[aria-modal="true"],[inert],[contenteditable],[aria-live],[popover]'))
      return false;
    const functional = /(?:^| )(?:account|billing|settings|payment|checkout|manage subscription|subscription management|membership management|plan management|profile|preferences)(?: |$)/;
    let header = explicitHeader(e);
    if(!header && navApp && nav.getBoundingClientRect().top<160 && nav.getBoundingClientRect().bottom<200 && nav.querySelectorAll('a,button,svg').length>=3)header=nav;
    const trackedSubscribe=trackedHeaderSubscribe(e,header);
    const standaloneSubscribe=headerSubscribeOffer(e,header,article);
    if (!header && !article.contains(e)) return false;
    if (e.querySelector('input,textarea,select,iframe,video,audio,[contenteditable],a,button,[role="button"]'))
      return false;
    // Header and article shell are permitted; preserve an explicitly
    // interactive, transactional or account-related intermediary.
    for (let a=e.parentElement, i=0; a && a!==article && a!==header && a!==document.body && i<5; a=a.parentElement,++i) {
      if (accessIdentity.test(identity(a)) && !((trackedSubscribe||standaloneSubscribe) && isSharedLoginToolbar(a,e,header)) &&
          !(trackedSubscribe&&separateTrackedLoginShell(a,e,header)) || functional.test(identity(a)) ||
          a.matches('[aria-expanded="true"],[data-state="open"],[data-state="active"]') ||
          a.querySelector('form,input,textarea,select,[contenteditable],[role="form"]')&&!separateHeaderSearch(a,e,header)) return false;
      const heading = a.querySelector(':scope > h1,:scope > h2,:scope > h3,:scope > legend');
      if (heading && functional.test(normalized((heading.textContent || '').slice(0,120)))) return false;
    }
    const text = ctaCopy(e);
    const id = identity(e);
    const parentId = identity(e.parentElement || e);
    const namedPromo = promoIdentity.test(id) ||
        (e.parentElement && e.parentElement.childElementCount <= 1 && promoIdentity.test(parentId));
    const href = (e.getAttribute('href') || '').trim();
    let linkSignal = false;
    if (e.matches('a[href]')) {
      try {
        const u = new URL(href,document.baseURI);
        if (accessIdentity.test(normalized(u.pathname)) || functional.test(normalized(u.pathname)) && !(standaloneSubscribe&&headerOfferDestination(e))) return false;
        if (/^(?:https?):$/.test(u.protocol))
          linkSignal = /^(?:play\.google\.com|apps\.apple\.com)$/.test(u.hostname) ||
              /(?:^|\/)(?:install-app|get-app|open-app|download-app|app-install|app-download|mobile-app|app-promo|watch-on-app|go-pro|pro-offer|upgrade-to-pro|subscription-offer)(?:\/|$)/i.test(u.pathname);
        else linkSignal = /^(?:market|intent):$/.test(u.protocol);
      } catch { return false; }
    }
    // Bare "Subscribe" is a genuine site action unless explicitly placed in
    // marketing material. No shortcut for normal /subscribe or /pro links.
    if (functional.test(id)) return false;
    if (text === 'go pro' && !namedPromo) return false;
    if (text === 'subscribe') {
      if (!trackedSubscribe && !standaloneSubscribe && (!namedPromo || !/(?:^| )(?:offer|promo|promotion|marketing|upsell|banner)(?: |$)/.test(id+' '+parentId))) return false;
    } else if (!namedPromo && !linkSignal && !(appCopy(e)&&appDestination(e))) return false;
    const style = getComputedStyle(e);
    if (style.display === 'none' || style.visibility !== 'visible' ||
        e.getBoundingClientRect().width < (header&&compactGraphicCopy(e)?16:24) || e.getBoundingClientRect().height < 15)
      return false;
    if (!accessIdentity.test(id)) return true;
    // Some upsell buttons carry implementation sign-in naming even though
    // their visible copy is a Pro marketing offer. Admit only explicit
    // independent promotion + non-member targeting + header + self link.
    if (text !== 'go pro now' || !header || !namedPromo ||
        !/(?:^| )(?:non pro|nonpro|non member|nonmember)(?: |$)/.test(id) ||
        !/(?:^| )(?:pro promotion|pro promo|pro offer)(?: |$)/.test(id) ||
        !e.matches('a[href]')) return false;
    try {
      const target=new URL(href,document.baseURI), current=new URL(location.href);
      target.hash='';current.hash='';
      return target.href===current.href && /(?:^| )(?:link sign in|link signin)(?: |$)/.test(id) &&
          !/(?:pay ?wall|captcha|payment|checkout|consent|verification|access gate|restricted|metered)/i.test(id);
    } catch {return false;}
  }
  function safeCompactGraphicCTA(e,article) {
    const header=explicitHeader(e),h=article?.querySelector('h1'),first=article?.querySelector('p');
    if(!article||!header||article.contains(e)||!compactGraphicCopy(e)||!safeCTA(e,article)||
       /^(?:get|install|download|open)\s+(?:our |the |this )?app\b|\bfor (?:android|ios|iphone|ipad|windows|mac|macos)\b|^(?:app support|app download|product|pricing|plans)\b/i.test((h?.textContent||'').trim().slice(0,160))||
       /^(?:product details|product information|features|system requirements|pricing|compatibility)\b/i.test((first?.textContent||'').trim().slice(0,180)))return false;
    const gates=document.querySelectorAll('[data-paywall],[class*="paywall" i],[id*="paywall" i],[class*="access-gate" i],[id*="access-gate" i]');
    if(gates.length>24)return false;
    for(const g of gates)if(g.getClientRects().length&&getComputedStyle(g).visibility!=='hidden')return false;
    const ps=article.getElementsByTagName('p');let count=0,total=0;
    for(let i=0;i<24;++i){const p=ps.item(i);if(!p)break;if(genuineParagraph(p)&&p.getBoundingClientRect().height>12&&getComputedStyle(p).visibility==='visible'){++count;total+=Math.min(250,p.textContent.trim().length);if(count>=2&&total>=150)break;}}
    if(count<2||total<150)return false;
    const hr=header.getBoundingClientRect(),r=e.getBoundingClientRect(),controls=header.querySelectorAll('a[href],button,[role="button"]');
    if(hr.height<15||hr.height>190||r.width<16||r.width>100||r.height<15||r.height>70||controls.length>32)return false;
    let distinct=0;
    for(const c of controls){if(c===e||c.contains(e)||e.contains(c))continue;const q=c.getBoundingClientRect(),s=getComputedStyle(c);if(q.width>=14&&q.height>=12&&s.visibility==='visible'&&s.display!=='none')++distinct;}
    return distinct>=2;
  }
  function strictOfficialHeaderAppCTA(e,article) {
    if(!article||!e.matches('a[href]')||!appCopy(e))return false;
    const header=e.closest('header,[role="banner"]');if(!header||article.contains(e))return false;
    const r=e.getBoundingClientRect(),hr=header.getBoundingClientRect(),style=getComputedStyle(e);
    if(!['absolute','fixed'].includes(style.position)||r.width<16||r.width>160||r.height<15||r.height>80||r.left<0||r.right>innerWidth||r.top<0||r.bottom>innerHeight||hr.height<15||hr.height>190)return false;
    try{
      const u=new URL(e.href,document.baseURI);
      if(u.protocol!=='https:'||u.username||u.password||
        !(u.hostname==='play.google.com'&&u.pathname==='/store/apps/details'&&/^[a-z0-9_]+(?:\.[a-z0-9_]+)+$/i.test(u.searchParams.get('id')||'')||
          u.hostname==='apps.apple.com'&&/(?:^|\/)app\/[^/]+\/id[0-9]+\/?$/.test(u.pathname)))return false;
    }catch{return false;}
    const controls=header.querySelectorAll('a[href],button,[role="button"]');if(controls.length>32)return false;
    let utilities=0;
    for(const c of controls){
      if(c===e||e.contains(c)||c.contains(e)||c.matches('[disabled],[aria-disabled="true"],[hidden]'))continue;
      const label=normalized((boundedText(c,48)||c.getAttribute('aria-label')||'').slice(0,48));
      const q=c.getBoundingClientRect(),st=getComputedStyle(c);
      if(!/^(?:home|menu|search|sections|navigation|news|about|back|sign in|log in)$/.test(label)||q.width<14||q.height<12||q.left<0||q.right>innerWidth||q.top<0||q.bottom>innerHeight||st.visibility!=='visible'||st.display==='none')continue;
      const hit=document.elementFromPoint((q.left+q.right)/2,(q.top+q.bottom)/2);
      if(hit&&c.contains(hit))++utilities;
    }
    return utilities>=2&&!appFunctionalSurface(e,article)&&safeCTA(e,article)&&publicReadingWitness(article);
  }
  function collapseCompactGraphicCTA(e,article,early,strict=false) {
    // strict is a synchronous successful strictOfficialHeaderAppCTA from process.
    if(!strict&&!safeCompactGraphicCTA(e,article))return;
    if(!strict&&early&&!paintAlready()){mark(e,'a','cta');return;}
    const header=explicitHeader(e),hr=header.getBoundingClientRect(),y=scrollY,rows=[];
    for(const c of header.querySelectorAll('a[href],button,[role="button"]')){
      if(c===e||e.contains(c)||c.contains(e))continue;
      const r=c.getBoundingClientRect(),s=getComputedStyle(c);
      if(r.width<14||r.height<12||r.bottom<=0||r.top>=innerHeight||r.left>=innerWidth||r.right<=0||s.visibility!=='visible'||s.display==='none')continue;
      const hit=document.elementFromPoint(Math.max(0,Math.min(innerWidth-1,(r.left+r.right)/2)),Math.max(0,Math.min(innerHeight-1,(r.top+r.bottom)/2)));
      rows.push({c,r,hit:!!hit&&c.contains(hit)});
    }
    const reads=readingRects(article).concat(readingControlRects(article));const h=article.querySelector('h1');if(h&&!reads.some(x=>x.e===h))reads.push({e:h,rect:h.getBoundingClientRect()});
    if(rows.length<2||!reads.length)return;
    mark(e,'a','cta');if(!marked.has(e))return;
    const nr=header.getBoundingClientRect();
    let stable=getComputedStyle(e).display==='none'&&Math.abs(scrollY-y)<1.1&&['top','left','width','height'].every(k=>Math.abs(hr[k]-nr[k])<1.1)&&
      reads.every(row=>['top','left','width','height'].every(k=>Math.abs(row.rect[k]-row.e.getBoundingClientRect()[k])<1.1));
    for(const row of rows){
      const r=row.c.getBoundingClientRect(),s=getComputedStyle(row.c);
      if(!row.c.isConnected||(strict?['top','left','width','height']:['top','width','height']).some(k=>Math.abs(r[k]-row.r[k])>1.1)||s.visibility!=='visible'||s.display==='none'||r.left<Math.min(0,row.r.left)-1||r.right>Math.max(innerWidth,row.r.right)+1)stable=false;
      if(row.hit){const hit=document.elementFromPoint(Math.max(0,Math.min(innerWidth-1,(r.left+r.right)/2)),Math.max(0,Math.min(innerHeight-1,(r.top+r.bottom)/2)));if(!hit||!row.c.contains(hit))stable=false;}
    }
    if(!stable){restore(e);visited.delete(e);mark(e,'l','cta');}
  }
  function standaloneOfferBanner(e,article) {
    if (userClick || !article.contains(e) || !safeNode(e)||e.childElementCount!==1 ||
        !e.firstElementChild.matches('a[href]') ||
        e.querySelector('h1,p,article,main,nav,form,input,textarea,select,[aria-current],[aria-controls],[aria-expanded],[aria-haspopup]')) return false;
    const anchor=e.firstElementChild,controls=e.querySelectorAll('button,[role="button"]');
    if(controls.length>1)return false;
    const headings=e.querySelectorAll('h2,h3');
    // A single explicit linked marketing card can have short promotional
    // subheadings. Never exempt the reading title, body, a nested article,
    // multiple cards, independent heading links, or a functional control.
    // Require the same exact nested marketing CTA below, plus the existing
    // benefit, premium artwork and genuine outside reading neighbour.
    if(headings.length) {
      if(headings.length>2||controls.length!==1)return false;
      for(const h of headings) {
        const text=boundedText(h,80);
        if(!anchor.contains(h)||!text||text.length<3||h.matches('[role],[tabindex],[contenteditable]')||
           h.querySelector('a,button,[role="button"],h1,h2,h3,[contenteditable]'))return false;
      }
    }
    if(controls.length===1) {
      const b=controls[0],copy=normalized(boundedText(b,60)||'');
      if(!anchor.contains(b)||b.matches('[form],[type="submit"],[type="reset"],[disabled],[aria-pressed],[tabindex]')||
         !/^(?:view all (?:trades|offers|reports|calls|alerts)|try now|get started|join now|see offer|upgrade now)$/.test(copy))return false;
    }
    const bits=inspect(e);
    if(!bits || bits.links!==1 || bits.videos || bits.buttons!==controls.length ||
       !/\d+\+?\s*(?:calls|trades|reports|alerts|recommendations|credits|classes|sessions)\s*(?:\/|per)\s*(?:month|week|day)/i.test(bits.text) ||
       !/(?:view all|try now|get started|join now|see offer|upgrade now)/i.test(bits.text)) return false;
    const images=e.querySelectorAll('img[alt],img[title]');
    if(!images.length || images.length>4 ||
       !Array.from(images).some(i=>/(?:^| )(?:premium|pro|plus|membership|subscription)(?: |$)/.test(normalized((i.alt||'')+' '+(i.title||''))))) return false;
    let next=e.nextElementSibling;
    for(let i=0;next&&i<2&&next.matches('style,script');++i) next=next.nextElementSibling;
    if(!genuineParagraph(next)) return false;
    const style=getComputedStyle(e);
    return ['static','relative'].includes(style.position) && style.display!=='none' && style.visibility==='visible';
  }
  function collapseQualifiedOffer(e,article,early) {
    if(early&&!paintAlready()){mark(e,'c','offerBanner');return;}
    // The caller already established the sole optional promotional link,
    // exact offer evidence and genuine next reading paragraph. Only this
    // category gets late removal of the reserved flow space.
    const rect=e.getBoundingClientRect(),style=getComputedStyle(e);
    const margins=Math.max(0,parseFloat(style.marginTop)||0)+Math.max(0,parseFloat(style.marginBottom)||0);
    if(rect.height<15||rect.height>220||margins>40||
       !['static','relative'].includes(style.position)) {mark(e,'s','offerBanner');return;}
    let next=e.nextElementSibling;
    for(let i=0;next&&i<2&&next.matches('style,script');++i)next=next.nextElementSibling;
    if(!genuineParagraph(next)){mark(e,'s','offerBanner');return;}
    const y=scrollY,view=innerHeight;
    const witnesses=new Map();
    function add(n) {
      if(!n||e.contains(n)||!n.isConnected||witnesses.size>=16)return;
      const r=n.getBoundingClientRect();
      if(r.width>70&&r.height>12)witnesses.set(n,r);
    }
    for(const row of readingRects(article).concat(readingControlRects(article)))add(row.e);
    // Article hero/illustration may be the only visible reading surface
    // before first paragraph, so witness its geometry too.
    const images=article.getElementsByTagName('img');
    for(let i=0;i<16;++i){const n=images.item(i);if(!n)break;
      const r=n.getBoundingClientRect();
      if(!n.closest(protectedNode)&&r.width>=100&&r.height>=50&&r.top<view&&r.bottom>0&&getComputedStyle(n).visibility==='visible')add(n);
    }
    add(next);
    if(!witnesses.has(next)||witnesses.size<2){mark(e,'s','offerBanner');return;}
    const oldNext=witnesses.get(next);
    mark(e,'c','offerBanner');
    if(!marked.has(e))return;
    const newY=scrollY,newNext=next.getBoundingClientRect();
    const removed=oldNext.top+y-newNext.top-newY;
    let stable=getComputedStyle(e).display==='none'&&removed>0.5&&removed<=rect.height+margins+12&&Math.abs(newY-y)<=removed+2;
    for(const [n,old] of witnesses) {
      const r=n.getBoundingClientRect(),following=!!(e.compareDocumentPosition(n)&Node.DOCUMENT_POSITION_FOLLOWING);
      const documentDelta=old.top+y-r.top-newY,expected=following?removed:0;
      if(!n.isConnected||Math.abs(old.left-r.left)>1||Math.abs(old.width-r.width)>1||Math.abs(old.height-r.height)>1||
         Math.abs(documentDelta-expected)>2)stable=false;
      // When the offer was completely outside the viewport, never retain a
      // collapse that visibly moved existing reading/controls.
      if((rect.bottom<=0||rect.top>=view)&&old.top<view&&old.bottom>0&&Math.abs(old.top-r.top)>2)stable=false;
    }
    if(!stable) {
      restore(e);visited.delete(e);
      mark(e,'s','offerBanner');
    }
  }
  function terminalMediaBox(e,article) {
    if (paintAlready() || !article.contains(e) || !safeNode(e) ||
        e.childElementCount!==1 || e.textContent.trim() ||
        !readingNeighbour(e,'previousElementSibling') || !readingNeighbour(e,'nextElementSibling')) return false;
    const child=e.firstElementChild;
    if (!child || child.childNodes.length || child.shadowRoot ||
        child.matches('[aria-busy="true"],[data-loading],[data-src],[data-lazy-src],[loading="lazy"],[data-placeholder],[data-skeleton],.loading,.placeholder,.skeleton') ||
        child.closest(protectedNode)) return false;
    // An explicit terminal flag is necessary; empty lazy placeholders lack it.
    if(!child.matches('[data-state="failed"],[data-state="unavailable"],[data-state="empty"],[data-player-state="failed"],[data-player-state="unavailable"],[data-player-state="empty"]')) return false;
    for (const node of [e,child]) {
      const style=getComputedStyle(node);
      if (!['static','relative'].includes(style.position) || style.backgroundImage!=='none') return false;
      for(const pseudo of ['::before','::after']) {
        const p=getComputedStyle(node,pseudo);
        if(!['none','normal'].includes(p.content)||p.backgroundImage!=='none') return false;
      }
    }
    return true;
  }
  function safeAppStoryPromo(e,article) {
    if(userClick||!article.contains(e)||!safeNode(e)||e.childElementCount!==1||
       !readingNeighbour(e,'previousElementSibling')||!readingNeighbour(e,'nextElementSibling')||
       !publicReadingWitness(article)||e.querySelector('h1,h2,h3,p,article,main,form,button,input,video,audio,[aria-current],[aria-controls],[aria-expanded],[aria-haspopup]'))return false;
    const bits=inspect(e);
    if(!bits||bits.links!==2||bits.buttons||bits.videos||
       !/article unlocked/i.test(bits.text)||!/article expires in/i.test(bits.text)||!/open in app/i.test(bits.text))return false;
    const links=boundedStoryLinks(e);
    if(!links)return false;
    const app=links.find(a=>normalized(a.textContent.trim())==='open in app');
    const story=links.find(a=>a!==app);
    if(!app||!story)return false;
    const headline=normalized(story.textContent.trim()),current=normalized(article.querySelector('h1')?.textContent||'');
    if(headline.length<16||!current||headline===current||headline.includes(current)||current.includes(headline))return false;
    try {
      const a=new URL(app.href,document.baseURI),b=new URL(story.href,document.baseURI);
      if(a.origin!==location.origin||b.origin!==a.origin||a.pathname!==b.pathname||
         !/(?:^|\/)(?:deeplink|deep-link|web-to-app)(?:\/|$)/i.test(a.pathname))return false;
    }catch{return false;}
    const st=getComputedStyle(e);
    return ['static','relative'].includes(st.position)&&st.visibility==='visible'&&st.display!=='none';
  }
  function readingNeighbour(e, direction) {
    const first = e[direction];
    if (genuineParagraph(first)) return true;
    return first && first.matches('p') && !first.closest(protectedNode) &&
        first.textContent.trim().length >= 15 && genuineParagraph(first[direction]);
  }
  function safeCard(e, article, paid) {
    if (paintAlready() || !article.contains(e) || !safeNode(e) ||
        !readingNeighbour(e,'previousElementSibling') || !readingNeighbour(e,'nextElementSibling') ||
        e.querySelector('h1,article,main,[role="main"]')) return false;
    const bits = inspect(e);
    if (!bits || bits.videos || bits.buttons || bits.links < 1) return false;
    if (paid) {
      // Independently identified advertising module plus explicit paid or
      // promotional copy. An ordinary singleton recommendation stays.
      if (!/^(?:advertisement|sponsored|paid content|promoted|from our partners|special offer)(?:\b|\s|:)/i.test(bits.text) &&
          !(promoIdentity.test(identity(e)) &&
            /(?:try\s+(?:our|the)|upgrade\s+to|special offer|go pro now|buy\s+now|start\s+trading|live trades|super pro)/i.test(bits.text))) return false;
    } else if (!/^(?:sponsored|promoted|advertisement|paid content|recommended (?:content|stories|articles|for you)|related articles|from our partners)(?:\b|\s|:)/i.test(bits.text)) return false;
    const style = getComputedStyle(e);
    return ['static','relative'].includes(style.position) && style.display !== 'none' &&
        style.visibility === 'visible';
  }
  function restore(e) {
    const old = marked.get(e);
    if (!old) return;
    old.watch.disconnect();
    if (old.video) {
      old.video.removeEventListener('volumechange', old.restore);
      old.video.removeEventListener('pause', old.restore);
    }
    marked.delete(e);
    if (e.getAttribute(marker) === old.value) e.removeAttribute(marker);
  }
  function mark(e, mode, k) {
    if (marked.size + geometryHidden.size + geometryAcquisitionSize() >= 12 || geometryAcquisitionOverlap(e) || visited.has(e) || e.hasAttribute(marker) ||
        Array.from(geometryHidden.keys()).some(m=>m.contains(e)||e.contains(m))) return;
    if (Array.from(marked.keys()).some(m => m.contains(e) || e.contains(m))) return;
    const value = nonce + '-' + mode;
    const watch = new MutationObserver(() => restore(e));
    const video = k === 'video' ? e.querySelector('video') : null;
    const restoreFn = () => restore(e);
    // Capture actual legacy app/paid role before the marker changes layout.
    // A same-document route may reuse this node as a primary acquisition control.
    const legacyApp=k!=='shipped-fallback'&&appOfferCandidate(k,e);
    const legacyPaid=k==='cta'&&/^(?:subscribe|go pro(?: now)?|upgrade to pro)$/.test(ctaCopy(e));
    visited.add(e);
    e.setAttribute(marker, value);
    marked.set(e, {value, watch, video, restore: restoreFn, legacyApp, legacyPaid});
    watch.observe(e, {attributes:true, childList:true, characterData:true, subtree:true});
    if (video) {
      video.addEventListener('volumechange', restoreFn, {once:true});
      video.addEventListener('pause', restoreFn, {once:true});
    }
  }
  function onInteraction(event) {
    if (!event.isTrusted) return;
    deferredCancelled=true;
    if (event.type === 'click' || event.type === 'keydown') userClick = true;
    let e = event.target instanceof Element ? event.target : null;
    for (let i = 0; e && i < 8; ++i, e = e.parentElement) {
      touched.add(e);
      if (marked.has(e)) restore(e);
      if (geometryHidden.has(e)) geometryRestore(e);
    }
  }
  for (const type of ['pointerdown','click','keydown','focusin'])
    document.addEventListener(type, onInteraction, {capture:true, passive:true});
  document.addEventListener('fullscreenchange', () => {
    if (document.fullscreenElement) {
      for (const e of Array.from(marked.keys())) restore(e);
      for (const e of Array.from(reservations.keys())) reserveRestore(e);
      geometryRestoreAll();
      geometryStopAcquisition();
    }
  });
  // A later scroll lock/permission or access state invalidates our work.
  // Only two roots watched, no permanent whole-page mutation observer.
  const guard = new MutationObserver(() => {
    if ((marked.size || reservations.size || geometryHidden.size || geometryAcquisitionSize()) && hasAccessGuard()) {
      for (const e of Array.from(marked.keys())) restore(e);
      for (const e of Array.from(reservations.keys())) reserveRestore(e);
      geometryRestoreAll();
      geometryStopAcquisition();
    }
  });
  function armGuard() {
    for (const root of [document.documentElement, document.body]) {
      if (root) guard.observe(root, {attributes:true, attributeFilter:['class','style','inert','aria-hidden']});
    }
  }
  const reserveMarker='data-sandium-reservation-exp';
  const reserveHeight='data-sandium-reservation-height';
  const reservations=new Map();
  const reserveVisited=new WeakSet();
  const reserveUnsafe='form,input,button,a[href],textarea,select,video,audio,iframe,img,svg,canvas,object,embed,dialog,nav,header,[aria-live],[aria-busy="true"],[data-loading],[data-placeholder],[data-src],[data-lazy-src],[loading="lazy"],[data-skeleton],[data-state="loading"],.loading,.placeholder,.skeleton,[inert],[contenteditable]';
  function reservationInspect(e,article) {
    if(!e?.isConnected||!article?.contains(e)||e.hasAttribute(reserveMarker)||e.hasAttribute(reserveHeight)||
       e.hasAttribute(marker)||e.childElementCount!==1||e.textContent.trim()||
       e.matches(reserveUnsafe)||e.closest(reserveUnsafe)||e.querySelector(reserveUnsafe)||e.shadowRoot||touched.has(e)||
       !readingNeighbour(e,'previousElementSibling')||!readingNeighbour(e,'nextElementSibling'))return null;
    const c=e.firstElementChild;
    if(!c||c.childNodes.length||c.shadowRoot||
       !/(?:^| )(?:video player|media player|player)(?: |$)/.test(identity(c)))return null;
    const style=getComputedStyle(e),child=getComputedStyle(c);
    if(!['block','flex'].includes(style.display)||style.position!=='static'||style.float!=='none'||
       style.writingMode!=='horizontal-tb'||style.backgroundImage!=='none'||child.backgroundImage!=='none'||
       ![style,child].every(x=>['transparent','rgba(0, 0, 0, 0)'].includes(x.backgroundColor)&&x.boxShadow==='none'&&
        ['borderTopWidth','borderRightWidth','borderBottomWidth','borderLeftWidth'].every(k=>parseFloat(x[k])===0))||
       style.visibility!=='visible'||child.visibility!=='visible'||child.display==='none'||style.overflowY!=='visible')return null;
    for(const n of [e,c])for(const pseudo of ['::before','::after']){
      const p=getComputedStyle(n,pseudo);
      if(!['none','normal'].includes(p.content)||p.backgroundImage!=='none')return null;
    }
    const r=e.getBoundingClientRect(),cr=c.getBoundingClientRect();
    if(r.height<80||r.height>350||r.width<100||cr.height<60||cr.height>r.height+2||cr.width<80||cr.width>r.width+30)return null;
    const margin=parseFloat(style.marginBottom);
    if(!Number.isFinite(margin)||margin<0||margin>40)return null;
    return {c,r,cr,margin};
  }
  const sameReserveRect=(a,b)=>['top','left','width','height'].every(k=>Math.abs(a[k]-b[k])<1.1);
  function reserveRestore(e) {
    const x=reservations.get(e);
    x?.watch?.disconnect();x?.io?.disconnect();
    if(e.getAttribute(reserveMarker)===nonce){e.removeAttribute(reserveMarker);e.removeAttribute(reserveHeight);}
    reservations.delete(e);
  }
  function reserveAttempt(e,article) {
    if(document.hidden||hasAccessGuard()||userClick||!CSS.supports('margin-block-end','calc(-1 * attr(data-sandium-reservation-height px))'))return false;
    const old=reservations.get(e),now=reservationInspect(e,article);
    if(!old||!now||old.c!==now.c||performance.now()-old.time<1300||document.readyState!=='complete')return false;
    if(Math.abs(now.r.height-old.height)>1||Math.abs(now.cr.height-old.childHeight)>1)return false;
    const onScreen=now.r.top<innerHeight+16&&now.r.bottom>-16;
    if(now.r.top>=innerHeight+16&&document.scrollingElement.scrollHeight-innerHeight-scrollY<now.r.height+now.margin+16)return false;
    const before=readingRects(article).concat(readingControlRects(article)),oldY=scrollY;
    if(!before.length||before.length>12)return false;
    const prior=e.previousElementSibling,next=e.nextElementSibling;
    // A currently visible reservation needs stricter evidence than an
    // offscreen one: it is an empty transparent player shell between two
    // real paragraphs, with the same settled dimensions and no source,
    // skeleton, controls or content. Never remove the child box itself.
    if(onScreen&&(!genuineParagraph(prior)||!genuineParagraph(next)))return false;
    const oldPrior=onScreen?prior.getBoundingClientRect():null,oldNext=onScreen?next.getBoundingClientRect():null;
    const witnesses=new Map(before.map(x=>[x.e,x.rect]));
    if(onScreen){witnesses.set(prior,oldPrior);witnesses.set(next,oldNext);}
    reserveVisited.add(e);
    e.setAttribute(reserveHeight,String(Math.ceil(now.r.height)));e.setAttribute(reserveMarker,nonce);
    let stable;
    if(onScreen) {
      // Preserve the actual empty child geometry/IntersectionObserver and
      // let reading occupy its former transparent reserve. Verify exactly
      // the expected single flow shift, not a general layout redistribution.
      const nr=next.getBoundingClientRect(),cr=now.c.getBoundingClientRect(),newY=scrollY;
      const removed=oldNext.top+oldY-nr.top-newY;
      const expected=Math.ceil(now.r.height)+now.margin;
      stable=Math.abs(removed-expected)<2.1&&Math.abs(newY-oldY)<=removed+2&&
        Math.abs(cr.top+newY-now.cr.top-oldY)<1.1&&['left','width','height'].every(k=>Math.abs(cr[k]-now.cr[k])<1.1)&&
        Math.abs(nr.top-e.getBoundingClientRect().top)<2.1&&
        getComputedStyle(e).pointerEvents==='none'&&getComputedStyle(now.c).pointerEvents==='none';
      for(const [n,r] of witnesses) {
        const rr=n.getBoundingClientRect(),following=!!(e.compareDocumentPosition(n)&Node.DOCUMENT_POSITION_FOLLOWING);
        if(!n.isConnected||['left','width','height'].some(k=>Math.abs(r[k]-rr[k])>1.1)||
          Math.abs(r.top+oldY-rr.top-newY-(following?removed:0))>2.1)stable=false;
      }
      // If following reading now occupies visible space, ensure the empty
      // shell cannot intercept it. On genuine content mutation CSS and the
      // observer immediately restore normal flow and player interaction.
      if(nr.bottom>0&&nr.top<innerHeight) {
        const x=Math.max(0,Math.min(innerWidth-1,(nr.left+nr.right)/2));
        const y=Math.max(0,Math.min(innerHeight-1,Math.max(0,nr.top)+Math.min(15,(nr.bottom-Math.max(0,nr.top))/2)));
        const hit=document.elementFromPoint(x,y);
        if(!hit||e.contains(hit)||!next.contains(hit))stable=false;
      }
    } else {
      stable=before.every(x=>sameReserveRect(x.rect,x.e.getBoundingClientRect()))&&
        sameReserveRect(now.cr,now.c.getBoundingClientRect())&&getComputedStyle(e).pointerEvents==='none'&&
        getComputedStyle(now.c).pointerEvents==='none'&&(now.r.top<0||Math.abs(scrollY-oldY)<1);
    }
    if(!stable){reserveRestore(e);return false;}
    const watch=new MutationObserver(()=>reserveRestore(e));old.watch=watch;
    watch.observe(e,{attributes:true,childList:true,characterData:true,subtree:true});old.io?.disconnect();
    return true;
  }
  function queueReservation(e,article) {
    if(reservations.size>=4||marked.size+reservations.size>=12||reserveVisited.has(e)||reservations.has(e))return;
    const x=reservationInspect(e,article);if(!x)return;
    const data={c:x.c,height:x.r.height,childHeight:x.cr.height,time:performance.now()};reservations.set(e,data);
    setTimeout(()=>reserveAttempt(e,article),1600);
    setTimeout(()=>reserveAttempt(e,article),3200);
    const io=new IntersectionObserver(entries=>{if(entries.some(v=>!v.isIntersecting))reserveAttempt(e,article);});
    data.io=io;io.observe(e);
    setTimeout(()=>{io.disconnect();if(!data.watch)reservations.delete(e);},60000);
  }
  // Held bounded terminal reservation lane. Existing behavior is unchanged
  // unless a dedicated empty owner passes both independently measured phases.
  const geometryTernarySelector='[data-ad-status="unfilled"],ins.adsbygoogle,[id^="div-gpt-ad-"],[id^="gpt-ad-"],[data-ad-slot],.ad-slot,.ad-wrapper';
  const geometryTerminalBlocked='header,nav,footer,form,fieldset,dialog,button,a[href],input,textarea,select,[contenteditable],[role="dialog"],[aria-live],[aria-busy="true"],[tabindex],video,audio,iframe,object,embed,img,svg,canvas';
  const geometryTerminalPending='[data-src],[data-lazy-src],[data-loading],[data-placeholder],[data-skeleton],[data-ad-status="filled"],[data-ad-status="loading"],.skeleton,.loading,.placeholder';
  const geometryTag=e=>e.matches('div,section,aside,ins');
  const geometryRect=e=>e.getBoundingClientRect();
  let geometryRunning=false,geometryQuietUntil=0;
  const geometryHidden=new Map();
  let geometryAcquisition=null,geometryAcquisitionRunning=false,geometryAcquisitionStopped=false;
  let geometryRestoreFrames=0;
  function geometryQuietRestore(){
    geometryQuietUntil=Math.max(geometryQuietUntil,performance.now()+150);
    ++geometryRestoreFrames;
    requestAnimationFrame(()=>requestAnimationFrame(()=>{geometryRestoreFrames=Math.max(0,geometryRestoreFrames-1);}));
  }
  const geometryOuterTouched=e=>touched.has(e);
  const geometryAcquisitionSize=()=>geometryAcquisition?.size()||0;
  const geometryAcquisitionOverlap=e=>!!geometryAcquisition?.overlaps(e);
  function geometryOtherOverlap(e){
    return Array.from(marked.keys()).some(m=>m.contains(e)||e.contains(m))||
      Array.from(reservations.keys()).some(m=>m.contains(e)||e.contains(m))||
      Array.from(geometryHidden.keys()).some(m=>m.contains(e)||e.contains(m));
  }
  function geometryStopAcquisition(){geometryAcquisitionStopped=true;geometryAcquisition?.stop();}
  async function geometryCombinedScan(){
    if(geometryRunning||geometryAcquisitionRunning||geometryRestoreFrames||geometryAcquisitionStopped||document.hidden||userClick||!within()||hasAccessGuard())return;
    geometryAcquisitionRunning=true;
    try{
      await geometryTerminalScan();
      if(document.readyState!=='complete'||document.hidden||userClick||!within()||hasAccessGuard()||geometryAcquisitionStopped)return;
      geometryAcquisition??=geometryCreateAcquisition();
      await geometryAcquisition.scan();
      if(within()&&!userClick&&!geometryAcquisitionStopped)await geometryExtensionScan();
    }finally{geometryQuietUntil=performance.now()+150;geometryAcquisitionRunning=false;}
  }
  function geometryCreateAcquisition(){
    return (()=>{
      const {qualifyOwner,Reason}=(()=>{
/* Stage-only ownership classifier. It never changes a document. */
const Reason=Object.freeze({ALLOW:'eligible-owner',NO_RENDER:'no-rendered-owner',NO_PURPOSE:'no-independent-purpose',UNTRUSTED:'insufficient-destination-proof',MIXED:'mixed-purpose-owner',PROTECTED:'protected-context-or-control',PRIMARY:'primary-or-ambiguous-header-action',PENDING:'pending-owner',TOUCHED:'active-user-interaction',POSITION:'needs-geometry-witness'});
const actions=new Set(['app-install','app-read','app-watch','publisher-channel','publisher-source','newsletter','membership-offer','publisher-follow-group','commercial-offer']);
const destByPurpose=Object.freeze({'app-install':['official-store','verified-app-distribution'],'app-read':['official-store','verified-app-distribution'],'app-watch':['official-store','verified-app-distribution'],'publisher-channel':['verified-publisher-channel'],'publisher-source':['verified-publisher-source'],'newsletter':['explicit-newsletter-route'],'membership-offer':['explicit-publisher-marketing-route'],'publisher-follow-group':['verified-publisher-channel','verified-publisher-source'],'commercial-offer':['explicit-sponsored-marketing-route']});
function qualifyOwner(x){
  const fail=reason=>({eligible:false,reason});
  if(!x||!x.visible||!x.ownerRendered||!x.ownerRect||x.ownerRect.width<1||x.ownerRect.height<1)return fail(Reason.NO_RENDER);
  if(x.activeUserInteraction||x.ownerTouched||x.focusWithin)return fail(Reason.TOUCHED);
  if(x.primaryService||x.actualAccessContext||x.hasRealForm||x.hasActualMedia||x.hasGenuineControl||x.hasGenuineReadingChild)return fail(Reason.PROTECTED);
  if(x.pendingResource||x.ownerUnsettled)return fail(Reason.PENDING);
  if(!x.independentOptionalOwner||!x.explicitOptionalCopy||!actions.has(x.purpose))return fail(Reason.NO_PURPOSE);
  if(x.headerOrNav&&(!x.explicitSeparateCampaign||!x.independentUtilityControls||!x.genuinePublicContent))return fail(Reason.PRIMARY);
  if(!Array.isArray(x.actions)||x.actions.length<1||x.actions.length>4||x.actions.some(a=>a.purpose!==x.purpose))return fail(Reason.MIXED);
  if(x.actions.some(a=>!destByPurpose[x.purpose].includes(a.destination)||!a.identityConfirmed))return fail(Reason.UNTRUSTED);
  if(x.purpose==='publisher-follow-group'&&(x.actions.length<2||new Set(x.actions.map(a=>a.destination)).size<2))return fail(Reason.MIXED);
  if(x.position==='fixed'||x.position==='sticky'){
    if(!x.actualReadingObstruction||!x.hitRestorationCanBeMeasured)return fail(Reason.POSITION);
  }else if(!x.genuinePublicContent||!x.readingAnchorCanBeMeasured||!x.completeOwnerFlow){return fail(Reason.POSITION);}
  return {eligible:true,reason:Reason.ALLOW,action:'review-reversible-complete-owner-collapse',purpose:x.purpose};
}

return {qualifyOwner,Reason};})();
      const {discoverOwners,rect,exactPurpose,ownerDescription,headerEvidence,functionalOwnerContext}=(()=>{
/* Read-only diagnostic. No element marking, hiding, navigation or click. */
const protectedSelector='form,input,button,textarea,select,[contenteditable],video,audio,iframe,object,embed,[aria-live],[role="dialog"],[role="menu"],[aria-current],[aria-expanded="true"],[aria-controls]';
const pendingSelector='[aria-busy="true"],[data-loading],[data-placeholder],[data-skeleton],[data-src],[data-lazy-src]';
const governingPage='[data-paywall],dialog[open],[aria-modal="true"],[role="alertdialog"],.paywall,.access-gate';
const words=s=>String(s||'').normalize('NFC').toLowerCase().replace(/[^\p{L}\p{M}\p{N}]+/gu,' ').trim();
function text(e,limit=240){let s='',i=0,n;const w=e.ownerDocument.createTreeWalker(e,NodeFilter.SHOW_TEXT);while((n=w.nextNode())&&++i<=24){if(n.parentElement?.matches('script,style'))continue;s+=' '+n.nodeValue;if(s.length>limit)return null;}return n?null:words(s);}
// Bounded Range geometry for display:contents is shared by discovery and
// the reversible transaction. An ambiguous or excessive fragmented box is
// never replaced with a guessed parent rectangle.
function rect(e){
  const r=e.getBoundingClientRect();if(r.width>0&&r.height>0)return r;
  if(getComputedStyle(e).display!=='contents'||e.getClientRects().length)return r;
  const z=e.ownerDocument.createRange();z.selectNodeContents(e);const list=z.getClientRects();
  if(!list.length||list.length>12)return r;
  const v=Array.from(list).filter(x=>x.width>0&&x.height>0);if(!v.length)return r;
  const left=Math.min(...v.map(x=>x.left)),top=Math.min(...v.map(x=>x.top)),right=Math.max(...v.map(x=>x.right)),bottom=Math.max(...v.map(x=>x.bottom));
  return {x:left,y:top,left,top,right,bottom,width:right-left,height:bottom-top};
}
function rendered(e){const r=rect(e),s=getComputedStyle(e);return r.width>1&&r.height>1&&s.display!=='none'&&s.visibility==='visible'&&Number(s.opacity)!==0&&!e.closest('[hidden],[inert],[aria-hidden="true"]');}
const functionalPurpose=/(?:^| )(?:account|billing|settings|payment|checkout|cart|basket|password|verify|registration|login|sign in|privacy|auth|authentication|captcha|consent|security|preferences management|subscription management|manage subscription|download manager|support center|help center|app settings|order entry)(?: |$)/;
const accessPurpose=/(?:paywall|access gate|continue reading|unlock (?:this|the|full)|subscribe to (?:read|continue|access)|members only|subscribers only|payment required|click to verify|age verification|accept cookies)/;
function optionalLabel(e){
 const c=text(e,110);if(c===null)return null;
 if(c)return c;
 const name=e.getAttribute('aria-label')||'',title=e.getAttribute('title')||'';
 if(name.length>100||title.length>100)return null;
 return words(name||title);
}
function exactPurpose(copy){
 if(!copy||copy.length>110||functionalPurpose.test(copy)||accessPurpose.test(copy))return 'unknown';
 if(/^(?:follow|join) (?:us |our )?(?:on )?whatsapp channel$/.test(copy))return 'publisher-channel';
 if(/^(?:(?:add us|follow us) on google news|(?:add us as (?:a |your )?)?(?:preferred|favorite) source)$/.test(copy))return 'publisher-source';
 if(/^(?:subscribe|sign up) (?:to|for) (?:our |the )?newsletter$/.test(copy))return 'newsletter';
 if(/^(?:get|download|install) (?:our |the )?(?:[\p{L}\p{N}]+ ){0,3}apps?$/u.test(copy)||/^(?:ऐप डाउनलोड करें|ऐप इंस्टॉल करें|इंस्टॉल ऐप)$/.test(copy))return 'app-install';
 if(/^watch (?:in|on) (?:our |the )?app$/.test(copy))return 'app-watch';
 if(/^(?:(?:read|open) (?:in|on) (?:our |the )?apps?|open (?:our |the )?app)$/.test(copy)||/^(?:ऐप में पढ़ें|ऐप खोलें)$/.test(copy))return 'app-read';
 if(/^(?:sponsored offer|sponsored promotion|advertisement offer)(?: (?:get offer|check offer|view offer|see offer|learn more))?$/.test(copy))return 'commercial-offer';
 return 'unknown';
}
function destination(a){
 try{
  const original=a.getAttribute('href')||'';if(!original||original.length>512||a.hasAttribute('download'))return 'other';
  const u=new URL(original,a.ownerDocument.baseURI),h=u.hostname,p=u.pathname.toLowerCase(),pathWords=words(p);
  if([...u.searchParams.keys()].some(k=>/^(?:auth|token|login|payment|checkout|verify|return_url|redirect_uri|access_token)$/i.test(k)))return 'other';
  if(functionalPurpose.test(pathWords)||accessPurpose.test(pathWords)||/(?:^|\/)(?:support|help|documentation|docs|product|pricing|plans|subscribe|purchase|orders?)(?:\/|$)/.test(p)) {
    // Newsletter is the sole explicit subscription-copy route; real access
    // and payment/subscription management remain excluded elsewhere.
    if(/^https?:$/.test(u.protocol)&&u.origin===location.origin&&/^\/newsletter\/subscribe\/?$/.test(p)&&!u.username&&!u.password)return 'explicit-newsletter-route';
    return 'other';
  }
  if(u.protocol==='market:'&&h==='details'&&/^[a-z0-9_]+(?:\.[a-z0-9_]+)+$/i.test(u.searchParams.get('id')||''))return 'verified-app-distribution';
  if(u.protocol==='intent:'&&/#Intent;(?:[^;]{1,160};){0,12}package=[a-z0-9_]+(?:\.[a-z0-9_]+)+;[^#]*end$/i.test(original)&&!/(?:S\.browser_fallback_url|action=android\.intent\.action\.(?!VIEW))/i.test(original))return 'verified-app-distribution';
  if(u.protocol!=='https:'||u.username||u.password)return 'other';
  if((h==='apps.apple.com'&&/(?:^|\/)app\/[^/]+/.test(p))||(h==='play.google.com'&&p==='/store/apps/details'&&/^[a-z0-9_]+(?:\.[a-z0-9_]+)+$/i.test(u.searchParams.get('id')||'')))return 'official-store';
  if(/(?:^|\.)(?:sng\.link|page\.link|app\.link|onelink\.me)$/.test(h)&&p.length>1&&!/(?:^|\/)(?:redirect|login|auth)(?:\/|$)/.test(p))return 'verified-app-distribution';
  if(u.origin===location.origin&&/(?:^|\/)(?:install-app|get-app|open-app|download-app|app-install|app-download|mobile-app|app-promo|watch-on-app|web-to-app-banner)\/?$/.test(p))return 'verified-app-distribution';
  if(/^(?:www\.)?whatsapp\.com$/.test(h)&&/^\/channel\/[a-z0-9_-]+\/?$/i.test(p))return 'verified-publisher-channel';
  if(/^(?:www\.)?google\.com$/.test(h)&&/^\/preferences\/source\/?$/.test(p))return 'verified-publisher-source';
  if(h==='news.google.com'&&/^\/publications\/[^/]+\/?$/.test(p))return 'verified-publisher-source';
  if(u.origin===location.origin&&/^\/newsletter\/subscribe\/?$/.test(p))return 'explicit-newsletter-route';
  if(u.origin!==location.origin&&/(?:^|\/)(?:offers?|promotions?)\/?$/.test(p)&&!u.searchParams.has('checkout')&&!u.searchParams.has('payment'))return 'explicit-sponsored-marketing-route';
  return 'other';
 }catch{return 'other';}
}
function purposeMatchesDestination(p,d){return ({
 'app-install':['official-store','verified-app-distribution'],'app-read':['official-store','verified-app-distribution'],'app-watch':['official-store','verified-app-distribution'],
 'publisher-channel':['verified-publisher-channel'],'publisher-source':['verified-publisher-source'],'newsletter':['explicit-newsletter-route'],'commercial-offer':['explicit-sponsored-marketing-route']
 })[p]?.includes(d)===true;}
function ownerDescription(owner){
 let textCopy=optionalLabel(owner);const links=owner.matches('a[href]')?[owner]:Array.from(owner.querySelectorAll('a[href]'));
 if(!links.length||links.length>4||textCopy===null)return null;
 if(links.length===1){
  const a=links[0],d=destination(a),leaf=optionalLabel(a);if(leaf===null)return null;
  // Icon-only action inside a contentless isolated owner: only exact leaf
  // accessible name, and no other authored nondecorative children.
  if(!textCopy&&owner!==a&&leaf&&Array.from(owner.children).every(c=>c===a||c.contains(a)||c.matches('img,svg,i,span')&&!c.querySelector('a,button,input')&&!optionalLabel(c)))textCopy=leaf;
  const p=exactPurpose(textCopy);
  if(!purposeMatchesDestination(p,d))return null;
  // An icon-only leaf must corroborate its owner or a bounded exact action
  // label. A genuinely different visible caption is not a removable owner.
  if(leaf&&exactPurpose(leaf)!==p&&!(p==='commercial-offer'&&/^(?:get|check|view|see) offer$|^learn more$/.test(leaf)))return null;
  if(p==='commercial-offer'&&owner===a&&!/^sponsored (?:offer|promotion)$|^advertisement offer$/.test(textCopy))return null;
  return {purpose:p,actions:[{purpose:p,destination:d,identityConfirmed:true}]};
 }
 // A whole group is eligible only when every independent child is a
 // recognized publisher acquisition action. Mixed share/print/navigation
 // groups are not collapsed; a separately owned child may qualify instead.
 const rows=links.map(a=>({copy:optionalLabel(a),p:exactPurpose(optionalLabel(a)),d:destination(a)}));
 if(rows.some(x=>!['publisher-source','publisher-channel'].includes(x.p)||!purposeMatchesDestination(x.p,x.d))||new Set(rows.map(x=>x.d)).size<2)return null;
 if(textCopy!==words(rows.map(x=>x.copy).join(' ')))return null;
 return {purpose:'publisher-follow-group',actions:rows.map(x=>({purpose:'publisher-follow-group',destination:x.d,identityConfirmed:true}))};
}
function boundedOwner(e){
 if(!e||e.shadowRoot||e.childElementCount>8)return false;
 let count=0,n;const w=e.ownerDocument.createTreeWalker(e,NodeFilter.SHOW_ELEMENT);
 while((n=w.nextNode()))if(++count>48||n.shadowRoot||n.matches('[download],[aria-current],[aria-haspopup],[aria-controls],[aria-expanded],[aria-pressed],[tabindex]')||functionalPurpose.test(words((n.id||'')+' '+(n.getAttribute('class')||''))))return false;
 return !e.matches('[download],[aria-current],[aria-haspopup],[aria-controls],[aria-expanded],[aria-pressed],[tabindex]')&&!functionalPurpose.test(words((e.id||'')+' '+(e.getAttribute('class')||'')));
}
function lowestOwner(a){
 let n=a,smallest=null;
 for(let i=0;i<4&&n.parentElement;i++){
  const p=n.parentElement;
  if(!p.matches('p,div,section,aside,span,strong,em')||!boundedOwner(p)||p.querySelector(protectedSelector))break;
  if(p.matches('span,strong,em')&&[...p.childNodes].some(x=>x!==n&&((x.nodeType===3&&x.nodeValue.trim())||x.nodeType===1)))break;
  const q=ownerDescription(p);if(!q||!rendered(p))break;
  if(q.purpose==='publisher-follow-group')return p;
  if(!p.matches('span,strong,em')&&!smallest)smallest=p;
  n=p;
 }
 return smallest||n;
}
function functionalOwnerContext(owner){
 for(let a=owner,j=0;a&&a!==document.body&&j<6;a=a.parentElement,++j){
  if(functionalPurpose.test(words((a.id||'')+' '+(a.getAttribute('class')||'')+' '+(a.getAttribute('aria-label')||''))))return true;
  const h=a.querySelector(':scope > h1,:scope > h2,:scope > h3,:scope > legend');
  if(h&&(functionalPurpose.test(optionalLabel(h)||'')||accessPurpose.test(optionalLabel(h)||'')))return true;
 }return false;
}
function headerEvidence(owner,desc){
 const header=owner.closest('header,[role="banner"]');if(!header||!desc||!['app-install','app-read','app-watch'].includes(desc.purpose)||desc.actions.length!==1||owner===header)return false;
 const r=rect(owner),hr=rect(header);if(r.width<8||r.width>230||r.height<8||r.height>90||r.right<=0||r.left>=innerWidth||r.bottom<=0||r.top>=innerHeight||hr.height<15||hr.height>190||hr.bottom<0||hr.top>160)return false;
 const controls=header.querySelectorAll('a[href],button,[role="button"]');if(controls.length>32)return false;
 let distinct=0;
 for(const c of controls){if(c===owner||c.contains(owner)||owner.contains(c)||!rendered(c))continue;
  const t=optionalLabel(c);if(!t||exactPurpose(t)!=='unknown')continue;
  if(/^(?:home|menu|search|sections|navigation|news|about|back|sign in|log in)$/.test(t)||c.matches('[aria-haspopup],[aria-controls]')&&/^(?:menu|search|sections)$/.test(t))++distinct;
 }
 return distinct>=2;
}
function independentLeaf(owner,a,desc,fixed,hit){
 if(owner!==a||!desc)return false;
 if(fixed&&hit)return true;
 if(headerEvidence(owner,desc))return true;
 // A leaf in a control-only group is not a reading link. Do not promote its
 // containing group unless all children independently meet purpose+route.
 if(!['publisher-channel','publisher-source'].includes(desc.purpose))return false;
 const p=owner.parentElement;if(!p||!p.matches('div,aside,section')||p.closest('p,li,nav,header,footer,[role="navigation"]')||p.querySelector(protectedSelector))return false;
 const links=Array.from(p.querySelectorAll('a[href]'));if(links.length<2||links.length>5||!links.includes(owner))return false;
 return optionalLabel(p)===words(links.map(x=>optionalLabel(x)||'').join(' '))&&links.every(x=>!!optionalLabel(x));
}
function readingContext(doc){
 const blocked='header,nav,footer,form,dialog,[role="dialog"],[role="navigation"],[hidden],[inert],[aria-hidden="true"]';
 const functional=/(?:account settings|manage subscription|checkout|payment details|billing settings|profile settings|your account|sign in|access gate|^(?:get|install|download|open) (?:our |the |this )?app\b|^(?:app support|app download|app installation|app help|software download|product details|pricing|plans)\b|\bfor (?:android|ios|iphone|ipad|windows|mac|macos)\b)/i;
 function witness(root,h){
  if(!root||root===doc.body||root===doc.documentElement||root.shadowRoot||root.closest(blocked)||!root.contains(h)||functional.test((h.textContent||'').slice(0,160))||functional.test([root.id,root.className].join(' ')))return false;
  if(!rendered(root)||getComputedStyle(root).filter!=='none')return false;
  const ps=root.getElementsByTagName('p');let count=0;
  for(let i=0;i<Math.min(ps.length,24);i++){const p=ps.item(i);if(p.closest(blocked)||!rendered(p)||(p.textContent||'').trim().length<65)continue;if(++count>=2)return true;}
  return false;
 }
 const hs=doc.getElementsByTagName('h1');
 for(let i=0;i<Math.min(hs.length,6);i++){const h=hs.item(i);if(h.closest(blocked)||!rendered(h)||functional.test((h.textContent||'').slice(0,160)))continue;
  const semantic=h.closest('article,main,[role="main"]');if(witness(semantic,h))return true;
  for(let a=h.parentElement,n=0;a&&n<6&&a!==doc.body&&a!==doc.documentElement;a=a.parentElement,n++)if(a.matches('article,main,section,div,[role="main"]')&&witness(a,h))return true;
 }
 return false;
}
function discoverOwners(doc=document,{maxCandidates=24,maxLinks=96,maxMs=30,onEligible=null}={}){const start=performance.now(),expired=()=>performance.now()-start>maxMs;const context=readingContext(doc);
 const gate=Array.from(doc.querySelectorAll(governingPage)).slice(0,24).some(rendered);const seen=new Set(),records=[];let scanned=0;
 const hints=doc.querySelectorAll('a[href*="apps.apple.com" i],a[href*="play.google.com/store/apps/details" i],a[href^="market:" i],a[href^="intent:" i],a[href*="sng.link" i],a[href*="page.link" i],a[href*="app.link" i],a[href*="onelink.me" i],a[href*="/get-app" i],a[href*="/install-app" i],a[href*="/open-app" i],a[href*="/download-app" i],a[href*="/app-install" i],a[href*="/app-download" i],a[href*="/mobile-app" i],a[href*="/app-promo" i],a[href*="/watch-on-app" i],a[href*="/web-to-app-banner" i],a[href*="whatsapp.com/channel" i],a[href*="google.com/preferences/source" i],a[href*="news.google.com/publications" i],a[href*="newsletter" i][href*="subscribe" i],a[href*="/offer" i],a[href*="/promotion" i]');
 for(const a of hints){
  if(expired()||++scanned>maxLinks||records.length>=maxCandidates)break;
  if(!rendered(a)||destination(a)==='other'||!boundedOwner(a))continue;
  const owner=['fixed','sticky'].includes(getComputedStyle(a).position)?a:lowestOwner(a);
  if(seen.has(owner)||!boundedOwner(owner))continue;seen.add(owner);
  const desc=ownerDescription(owner);if(!desc)continue;
  const p=desc.purpose,b=rect(owner),style=getComputedStyle(owner),r={left:b.left,top:b.top,width:b.width,height:b.height};
  if(['app-install','app-read','app-watch'].includes(p)&&appFunctionalSurface(owner,null))continue;
  const links=owner.matches('a[href]')?[owner]:Array.from(owner.querySelectorAll('a[href]'));
  const header=!!owner.closest('header,nav,[role="navigation"],[role="banner"]'),headerOK=header&&headerEvidence(owner,desc),fixed=['fixed','sticky'].includes(style.position);
  let hit=false;
  if(fixed&&b.top<innerHeight&&b.bottom>0){const x=Math.max(0,Math.min(innerWidth-1,b.left+b.width/2)),y=Math.max(0,Math.min(innerHeight-1,b.top+b.height/2));const stack=doc.elementsFromPoint(x,y);hit=stack[0]&&owner.contains(stack[0])&&stack.some(e=>!owner.contains(e)&&e.closest('p,article,main'));}
  const independent=(!owner.matches('a[href],span,strong,em')||independentLeaf(owner,a,desc,fixed,hit));
  const blockedAncestor=owner.closest('form,dialog,[role="dialog"],footer,[aria-modal="true"],[contenteditable],[inert],[aria-current],[aria-controls],[aria-expanded],[tabindex]');
  const x={visible:rendered(owner),ownerRendered:rendered(owner),ownerRect:r,independentOptionalOwner:independent,explicitOptionalCopy:true,purpose:p,actions:desc.actions,primaryService:!context,actualAccessContext:gate||!!blockedAncestor||functionalOwnerContext(owner),hasRealForm:!!owner.querySelector('form,input,textarea,select'),hasActualMedia:!!owner.querySelector('video,audio,iframe,object,embed'),hasGenuineControl:!!owner.querySelector(protectedSelector),hasGenuineReadingChild:!!owner.querySelector('p,h1,h2,ul,ol,table,article,nav'),pendingResource:!!owner.querySelector(pendingSelector)||owner.matches(pendingSelector),focusWithin:owner.contains(doc.activeElement)&&doc.activeElement!==doc.body,headerOrNav:header,explicitSeparateCampaign:headerOK,independentUtilityControls:headerOK,genuinePublicContent:context,position:style.position,actualReadingObstruction:!!hit,hitRestorationCanBeMeasured:!!hit,readingAnchorCanBeMeasured:context,completeOwnerFlow:!fixed};
  const outcome=qualifyOwner(x);if(outcome.eligible&&typeof onEligible==='function')onEligible(owner,x);
  records.push({source:'visible-action',ownerTag:owner.tagName,rect:Object.fromEntries(Object.entries(r).map(([k,v])=>[k,Math.round(v)])),purpose:p,destinations:x.actions.map(a=>a.destination),actionCount:links.length,position:style.position,protectedContext:gate,genuinePublicContent:context,eligible:outcome.eligible,reason:outcome.reason});
 }return {schema:'spc-owned-diagnostic-v1',hintCount:hints.length,scanned,elapsedMs:Math.round(performance.now()-start),budgetStopped:expired()||scanned>maxLinks,records};}

return {discoverOwners,rect,exactPurpose,ownerDescription,headerEvidence,functionalOwnerContext};})();
      const createOwnedAcquisitionTransaction=(()=>{
/* Owned document geometry proof. No network, navigation, click, or element removal.
 * A qualified optional campaign must still independently pass exact-content and
 * whole-page reading/control geometry gates. No integration in Sandium yet. */
const visible=e=>{let r=rect(e),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility==='visible'&&s.display!=='none'&&!e.closest('[hidden],[inert],[aria-hidden="true"]');};
const box=e=>rect(e);
const text=e=>(e.textContent||'').normalize('NFC').toLowerCase().replace(/\s+/g,' ').trim();
// Deliberately complete short-copy matches rather than any keyword in a
// reading paragraph; no membership/payment/login or access language allowed.
const exactCopy={
  'app-install':/^(?:get|download|install) (?:our |the )?(?:[\p{L}\p{N}]+ ){0,3}apps?[.!]?$/u,
  'app-watch':/^watch (?:in|on) (?:our |the )?app[.!]?$/u,
  'app-read':/^(?:read|open) (?:in|on) (?:our |the )?apps?[.!]?$/u,
  'publisher-channel':/^(?:follow|join) (?:us |our )?(?:on )?whatsapp channel[.!]?$/,
  'publisher-source':/^(?:(?:add us|follow us) on google news|(?:add us as (?:a |your )?)?(?:preferred|favorite) source)[.!]?$/,
  'newsletter':/^(?:subscribe|sign up) (?:to|for) (?:our |the )?newsletter[.!]?$/
};
function point(e,r){const x=(Math.max(0,r.left)+Math.min(innerWidth,r.right))/2,y=(Math.max(0,r.top)+Math.min(innerHeight,r.bottom))/2;const q=e.ownerDocument.elementFromPoint(x,y);return !!q&&e.contains(q);}
function inView(r){return r.bottom>0&&r.top<innerHeight&&r.right>0&&r.left<innerWidth;}
function same(a,b){return ['x','y','width','height'].every(k=>Math.abs(a[k]-b[k])<=1);}
function createOwnedAcquisitionTransaction(doc=document){
  const applied=new Map(),trace=[],touched=new WeakSet();
  let stopped=false;
  const fail=(reason)=>{trace.push(reason);return false;};
  const protectedSelector='form,input,button,textarea,select,dialog,[role="dialog"],[role="alertdialog"],[contenteditable],video,audio,iframe,object,embed,[aria-live],[aria-controls],[aria-expanded],[aria-current],[tabindex]';
  const access=/(?:login|sign in|checkout|paywall|access gate|consent|verification|unlock|payment required|continue reading|subscribers only|members only)/i;
  function contextSafe(){
    const root=doc.documentElement,body=doc.body;
    if(stopped||!root||!body||doc.hidden||doc.fullscreenElement||hasAccessGuard())return false;
    for(const e of [root,body]){const s=getComputedStyle(e);if(e.inert||s.overflowY==='hidden'||s.overflowY==='clip'||s.filter!=='none'||access.test([e.id,e.className].join(' ')))return false;}
    return !Array.from(doc.querySelectorAll('dialog[open],[aria-modal="true"],[role="alertdialog"],[data-paywall],.paywall,.access-gate')).some(visible);
  }
  function restore(e){
    const saved=applied.get(e);if(!saved)return;geometryQuietRestore();applied.delete(e);saved.observer?.disconnect();
    if(e.style.getPropertyValue('display')==='none'&&e.style.getPropertyPriority('display')==='important'){
      if(saved.value)e.style.setProperty('display',saved.value,saved.priority);else e.style.removeProperty('display');
      if(!saved.hadStyle&&!e.getAttribute('style'))e.removeAttribute('style');
    }
  }
  function witness(owner){
    const all=doc.querySelectorAll('h1,h2,h3,p,li,table,button,a[href],input,select,textarea,[role="button"]');
    if(all.length>800)return null;const out=[];
    for(const e of all){if(e.contains(owner)||owner.contains(e)||!visible(e))continue;const r=box(e);if(!inView(r))continue;if(out.length>=48)return null;out.push({e,r,hit:point(e,r)});}
    return out;
  }
  function valid(owner,meta){
    if(!contextSafe()||userClick||!within()||geometryOuterTouched(owner)||geometryOtherOverlap(owner)||marked.size+reservations.size+geometryHidden.size+applied.size>=12||!owner.isConnected||!visible(owner)||!meta||applied.has(owner)||touched.has(owner)||owner.contains(doc.activeElement)||owner.shadowRoot||owner.matches(protectedSelector)||owner.closest('footer,'+protectedSelector)||owner.querySelector(protectedSelector))return false;
    const fresh=ownerDescription(owner);
    if(functionalOwnerContext(owner)||['app-install','app-read','app-watch'].includes(meta.purpose)&&appFunctionalSurface(owner,null)||!fresh||fresh.purpose!==meta.purpose||fresh.actions.length!==meta.actions.length||fresh.actions.some((a,i)=>a.destination!==meta.actions[i].destination||!a.identityConfirmed))return false;
    if(owner.closest('header,nav,[role="banner"],[role="navigation"]')&&(!meta.explicitSeparateCampaign||!meta.independentUtilityControls||!headerEvidence(owner,fresh)))return false;
    return !access.test(text(owner));
  }
  async function apply(owner,meta){
    if(!valid(owner,meta))return fail('owner-recheck-veto');
    const before=witness(owner),r=box(owner),fixed=['fixed','sticky'].includes(getComputedStyle(owner).position);
    if(!before||!before.length)return fail('witness-budget-or-none');
    // Never disturb visible in-flow reading. A fixed owner can only uncover
    // genuine reading and never remove/access a functional control.
    if(!fixed&&inView(r)&&!meta.explicitSeparateCampaign&&before.some(w=>owner.compareDocumentPosition(w.e)&Node.DOCUMENT_POSITION_FOLLOWING))return fail('visible-reading-veto');
    const saved={value:owner.style.getPropertyValue('display'),priority:owner.style.getPropertyPriority('display'),hadStyle:owner.hasAttribute('style')};
    applied.set(owner,saved);owner.style.setProperty('display','none','important');
    let gained=false;const measure=()=>{gained=false;return before.every(w=>{
      const rr=box(w.e),h=point(w.e,rr);if(!w.e.isConnected||!same(w.r,rr)||w.hit&&!h)return false;
      if(!w.hit&&h&&w.e.matches('p,h1,h2,h3,li,table'))gained=true;return fixed||h===w.hit;
    });};
    if(box(owner).height!==0||!measure()||fixed&&!gained){restore(owner);return fail('geometry-or-hit-veto');}
    saved.observer=new MutationObserver(()=>restore(owner));saved.observer.observe(owner,{subtree:true,childList:true,characterData:true,attributes:true});
    await geometryFrame();
    if(!applied.has(owner)||!contextSafe()||userClick||!within()||!measure()||fixed&&!gained){restore(owner);return fail('settled-frame-veto');}
    trace.push('committed-optional-owner');return true;
  }
  function interaction(ev){if(!ev.isTrusted)return;for(let e=ev.target;e instanceof Element;e=e.parentElement){touched.add(e);if(applied.has(e))restore(e);}}
  for(const n of ['pointerdown','focusin'])doc.addEventListener(n,interaction,true);
  const guard=new MutationObserver(()=>{if(!contextSafe())for(const e of applied.keys())restore(e);});
  for(const e of [doc.documentElement,doc.body])if(e)guard.observe(e,{attributes:true,attributeFilter:['class','style','inert','aria-hidden']});
  // An in-flow collapse can legitimately move another below-viewport owner.
  // Never bypass its stability check: requalify only the original eligible
  // nodes, each against a new independent 250ms pair and exact link identity.
  function ownerIdentity(owner,meta){
    const links=owner.matches('a[href]')?[owner]:Array.from(owner.querySelectorAll('a[href]'));
    if(!meta||!Array.isArray(meta.actions)||links.length!==meta.actions.length||!links.length||links.length>4)return null;
    const actions=[];
    for(let i=0;i<links.length;i++){const a=meta.actions[i],node=links[i];if(!a.identityConfirmed||a.purpose!==meta.purpose||!a.destination||!node.href)return null;actions.push({node,href:node.href,purpose:a.purpose,destination:a.destination});}
    return {purpose:meta.purpose,actions};
  }
  function sameIdentity(a,b){return !!a&&!!b&&a.purpose===b.purpose&&a.actions.length===b.actions.length&&a.actions.every((v,i)=>{const w=b.actions[i];return v.node===w.node&&v.href===w.href&&v.purpose===w.purpose&&v.destination===w.destination;});}
  function eligibleSnapshot(){
    const candidates=new Map();discoverOwners(doc,{onEligible:(e,m)=>{const id=ownerIdentity(e,m);if(id)candidates.set(e,{m,id,r:box(e)});}});return candidates;
  }
  async function scan(){
    if(!contextSafe()||userClick||!within())return {committed:0,attempts:0,trace:trace.slice()};
    const start=performance.now(),initial=eligibleSnapshot();let committed=0,attempts=0,priorInFlowCommit=false;
    for(const [e,original] of initial){
      if(committed>=8||attempts>=8||performance.now()-start+250>2000){trace.push('requalification-budget-stop');break;}
      ++attempts;
      if(!contextSafe()||userClick||!within()||!e.isConnected||applied.has(e)||touched.has(e)){trace.push('initial-owner-no-longer-applicable');continue;}
      // Every remaining initially eligible owner gets a fresh first snapshot;
      // no previously unqualified or newly discovered owner can enter this scan.
      const fresh=eligibleSnapshot().get(e);
      if(!fresh||!sameIdentity(original.id,fresh.id)){trace.push('fresh-owner-identity-or-eligibility-veto');continue;}
      if(!same(original.r,fresh.r)){
        if(!priorInFlowCommit){trace.push('stale-initial-geometry-veto');continue;}
        trace.push('stale-geometry-fresh-requalification');
      }
      if(performance.now()-start+250>2000){trace.push('requalification-budget-stop');break;}
      await new Promise(r=>setTimeout(r,250));
      if(!contextSafe()||userClick||!within()||performance.now()-start>2000){trace.push('requalification-context-or-budget-stop');break;}
      const second=eligibleSnapshot().get(e);
      if(!second||!sameIdentity(original.id,second.id)||!sameIdentity(fresh.id,second.id)){trace.push('fresh-pair-identity-or-eligibility-veto');continue;}
      if(!same(fresh.r,second.r)||!same(second.r,box(e))){trace.push('fresh-pair-geometry-veto');continue;}
      if(performance.now()-start>2000){trace.push('requalification-budget-stop');break;}
      const inFlow=!['fixed','sticky'].includes(getComputedStyle(e).position);
      if(await apply(e,second.m)){committed++;if(inFlow)priorInFlowCommit=true;}
    }
    return {committed,attempts,trace:trace.slice()};
  }
  return {scan,size:()=>applied.size,overlaps:e=>Array.from(applied.keys()).some(x=>x.contains(e)||e.contains(x)),stop(){stopped=true;guard.disconnect();for(const n of ['pointerdown','focusin'])doc.removeEventListener(n,interaction,true);for(const e of applied.keys())restore(e);return trace.slice();}};
}

return createOwnedAcquisitionTransaction;})();
      return createOwnedAcquisitionTransaction(document);
    })();
  }

  function geometryRestore(e){
    const old=geometryHidden.get(e);if(!old)return;geometryQuietRestore();
    geometryHidden.delete(e);old.watch?.disconnect();
    if(old.kind==='defloat'){
      // Restore an untouched authored style byte-for-byte. If the page
      // changed styling meanwhile, restore only still-owned property values.
      if(e.getAttribute('style')===old.appliedStyle) {
        if(old.authoredStyle===null)e.removeAttribute('style');else e.setAttribute('style',old.authoredStyle);
      } else {
        for(const row of old.properties)if(e.style.getPropertyValue(row.name)===row.set&&e.style.getPropertyPriority(row.name)==='important'){
          if(row.value)e.style.setProperty(row.name,row.value,row.priority);else e.style.removeProperty(row.name);
        }
        if(old.authoredStyle===null&&!e.getAttribute('style'))e.removeAttribute('style');
      }
      return;
    }
    if(e.style.getPropertyValue('display')==='none'&&e.style.getPropertyPriority('display')==='important'){
      if(old.display)e.style.setProperty('display',old.display,old.priority);else e.style.removeProperty('display');
      if(!old.hadStyle&&!e.getAttribute('style'))e.removeAttribute('style');
    }
  }
  function geometryRestoreAll(){for(const e of Array.from(geometryHidden.keys()))geometryRestore(e);}
  function geometryCommit(e){
    if(marked.size+reservations.size+geometryHidden.size+geometryAcquisitionSize()>=12||geometryAcquisitionOverlap(e)||geometryHidden.has(e)||marked.has(e)||
       Array.from(marked.keys()).some(m=>m.contains(e)||e.contains(m))||
       Array.from(geometryHidden.keys()).some(m=>m.contains(e)||e.contains(m)))return false;
    const old={display:e.style.getPropertyValue('display'),priority:e.style.getPropertyPriority('display'),hadStyle:e.hasAttribute('style'),watch:null};
    e.style.setProperty('display','none','important');
    geometryHidden.set(e,old);old.watch=new MutationObserver(()=>geometryRestore(e));
    old.watch.observe(e,{subtree:true,childList:true,attributes:true,characterData:true});
    return true;
  }
  function geometryPainted(e) {
    const s=getComputedStyle(e);
    if(s.backgroundImage!=='none'||s.boxShadow!=='none')return true;
    for(const pseudo of ['::before','::after']){const q=getComputedStyle(e,pseudo);if(!['none','normal'].includes(q.content)||q.backgroundImage!=='none')return true;}
    return false;
  }
  function geometryEmptyTree(e,depth=0) {
    if(depth>4||!geometryTag(e)||e.shadowRoot||e.matches(geometryTerminalBlocked+','+geometryTerminalPending)||geometryPainted(e))return false;
    if(e.childElementCount>1)return false;
    for(const n of e.childNodes)if(n.nodeType===3&&n.textContent.trim()||n.nodeType===1&&!geometryEmptyTree(n,depth+1)||![1,3,8].includes(n.nodeType))return false;
    return true;
  }
  function geometryTerminalQualifies(e) {
    if(document.readyState!=='complete'||document.hidden||document.fullscreenElement||hasAccessGuard()||
       userClick||!within()||!articleRoot()||!e.isConnected||!e.matches(geometryTernarySelector)||
       !geometryTag(e)||geometryHidden.has(e)||visited.has(e)||touched.has(e)||e.contains(document.activeElement)||e.hasAttribute(marker)||e.closest(geometryTerminalBlocked+','+protectedNode)||
       e.querySelector(geometryTerminalBlocked+','+geometryTerminalPending)||!geometryEmptyTree(e))return false;
    for(let a=e,n=0;a&&a!==document.body&&n<8;a=a.parentElement,n++)if(accessIdentity.test(identity(a)))return false;
    const s=getComputedStyle(e),b=geometryRect(e);
    if(s.display==='none'||s.visibility!=='visible'||!['static','relative'].includes(s.position)||b.width<100||b.height<48||b.height>400)return false;
    // Author-disabled scroll anchor is an immediate conservative above-fold veto.
    if(b.bottom<=0)for(let p=e;p;p=p.parentElement)if(getComputedStyle(p).overflowAnchor==='none')return false;
    return true;
  }
  function geometryHit(e,b) {
    const l=Math.max(0,b.left),r=Math.min(innerWidth,b.right),t=Math.max(0,b.top),d=Math.min(innerHeight,b.bottom);
    return r-l>=1&&d-t>=1&&e.contains(document.elementFromPoint((l+r)/2,(t+d)/2));
  }
  function geometryWitness(owner) {
    const all=document.querySelectorAll('p,h1,h2,h3,table,button,a[href],input,select,textarea,[role="button"]');
    if(all.length>800)return null;
    const rows=[];
    for(const e of all){
      if(owner.contains(e)||e.contains(owner))continue;
      const b=geometryRect(e);
      if(b.width<=0||b.height<=0||b.bottom<=0||b.top>=innerHeight||b.right<=0||b.left>=innerWidth||getComputedStyle(e).visibility!=='visible')continue;
      if(rows.length>=48)return null;rows.push({e,x:b.x,y:b.y,width:b.width,height:b.height,hit:geometryHit(e,b)});
    }
    return rows;
  }
  function geometryStable(rows) {
    return rows.every(w=>{if(!w.e.isConnected)return false;const b=geometryRect(w.e);return ['x','y','width','height'].every(k=>Math.abs(b[k]-w[k])<=1)&&geometryHit(w.e,b)===w.hit;});
  }
  function geometryFrame(){return new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));}
  async function geometryTryTerminal(e) {
    if(!geometryTerminalQualifies(e))return false;
    const before=geometryWitness(e),box=geometryRect(e);
    if(!before||!before.length)return false;
    if(box.top<innerHeight&&box.bottom>0&&before.some(w=>e.compareDocumentPosition(w.e)&Node.DOCUMENT_POSITION_FOLLOWING))return false;
    // Match the standalone proof's reversible inline display transaction.
    // The native CSS roster stays byte-identical; no general selector widening.
    if(!geometryCommit(e)||geometryRect(e).height!==0||!geometryStable(before)){geometryRestore(e);return false;}
    await geometryFrame();
    if(!geometryHidden.has(e)||hasAccessGuard()||userClick||!geometryStable(before)){geometryRestore(e);return false;}
    return true;
  }
  async function geometryTerminalScan() {
    if(geometryRunning||document.readyState!=='complete'||document.hidden||userClick||!within()||hasAccessGuard()||marked.size+reservations.size+geometryHidden.size>=12)return;
    geometryRunning=true;armGuard();
    try{
      const begin=performance.now(),first=[];let examined=0;
      for(const e of document.querySelectorAll(geometryTernarySelector)){
        if(++examined>64||first.length>=4||performance.now()-begin>12)break;
        if(geometryTerminalQualifies(e)){const b=geometryRect(e);first.push({e,width:b.width,height:b.height});}
      }
      if(!first.length)return;
      await new Promise(resolve=>setTimeout(resolve,250));
      for(const v of first)if(marked.size+reservations.size+geometryHidden.size<12&&geometryTerminalQualifies(v.e)){
        const b=geometryRect(v.e);
        if(Math.abs(b.width-v.width)<1&&Math.abs(b.height-v.height)<1)await geometryTryTerminal(v.e);
      }
    }finally{geometryQuietUntil=performance.now()+150;geometryRunning=false;}
  }

  // Small proof-driven extensions. No site names, personal selectors,
  // extra observer, forced scrolling, navigation or synthetic clicks.
  // Reuse the existing geometry map/guard/caps and scheduled late scan.
  let geometryExtensionRounds=0;
  const extensionPending='[hidden],[inert],[aria-hidden="true"],[data-src],[data-lazy-src],[data-href],[data-loading],[aria-busy="true"],[data-placeholder],[data-skeleton],[data-ad-status="filled"],[data-ad-status="loading"],[loading="lazy"],.skeleton,.loading,.placeholder';
  const extensionUnsafe='form,input,textarea,select,fieldset,dialog,nav,header,footer,menu,details,summary,[role="navigation"],[role="menu"],[role="dialog"],[role="alertdialog"],[role="alert"],[role="status"],[aria-live],[aria-modal="true"],[contenteditable],[popover],video,audio,iframe,object,embed,canvas,[aria-current],[aria-haspopup],[aria-controls],[aria-expanded],[aria-pressed],[tabindex],[download]';
  const extensionAdIdentity=e=>/(?:^| )(?:ad slot|ad wrapper|ad container|ad reservation|ad strip|advertisement)(?: |$)/.test(identity(e))||e.hasAttribute('data-ad-slot');
  function extensionBox(e){
    const r=e.getBoundingClientRect(),st=getComputedStyle(e);
    return r.width>0&&r.height>0&&st.display!=='none'&&st.visibility==='visible'&&Number(st.opacity)>0.1&&!e.closest('[hidden],[inert],[aria-hidden="true"]')?r:null;
  }
  function extensionCommon(e,article){
    if(!article||!e?.matches('div,section,aside')||!safeNode(e)||e.contains(article)||geometryOtherOverlap(e)||
       e.matches(extensionUnsafe+','+extensionPending)||e.closest(extensionUnsafe+','+extensionPending)||
       e.querySelector(extensionUnsafe+','+extensionPending)||e.childElementCount>8)return false;
    let n,count=0;const w=document.createTreeWalker(e,NodeFilter.SHOW_ELEMENT);
    while((n=w.nextNode()))if(++count>48||n.shadowRoot||accessIdentity.test(identity(n)))return false;
    for(let a=e,i=0;a&&a!==article&&a!==document.body&&i<6;a=a.parentElement,++i)if(accessIdentity.test(identity(a)))return false;
    return true;
  }
  function extensionSimpleChildren(e,allowed){
    for(const n of e.childNodes){
      if(n.nodeType===Node.TEXT_NODE){if((n.nodeValue||'').trim())return false;}
      else if(n.nodeType===Node.ELEMENT_NODE){if(!allowed.includes(n))return false;}
      else if(n.nodeType!==Node.COMMENT_NODE)return false;
    }
    return true;
  }
  function extensionVerifiedAppLink(a){
    if(!a?.matches('a[href]')||!appCopy(a)||appFunctionalURL(a)||a.childElementCount>2||!Array.from(a.children).every(n=>n.matches('span,svg,img'))||a.querySelector('a,button,input,select,textarea,script,[role="button"]'))return false;
    try{
      const u=new URL(a.href,document.baseURI);if(u.protocol!=='https:'||u.username||u.password)return false;
      if(u.hostname==='play.google.com'&&u.pathname==='/store/apps/details'&&/^[a-z0-9_]+(?:\.[a-z0-9_]+)+$/i.test(u.searchParams.get('id')||''))return true;
      if(u.hostname==='apps.apple.com'&&/(?:^|\/)app\/[^/]+\/id[0-9]+\/?$/.test(u.pathname))return true;
      if(/(?:^|\.)(?:sng\.link|page\.link|app\.link|onelink\.me)$/.test(u.hostname)&&u.pathname.length>1)return true;
      return u.origin===location.origin&&/(?:^|\/)(?:install-app|get-app|open-app|download-app|app-install|app-download|mobile-app|app-promo|watch-on-app|web-to-app-banner)\/?$/i.test(u.pathname);
    }catch{return false;}
  }
  function extensionAppClose(e,article){
    if(!extensionCommon(e,article)||appFunctionalSurface(e,article)||!publicReadingWitness(article))return null;
    const r=extensionBox(e),st=getComputedStyle(e);if(!r||st.position!=='fixed'||r.width>innerWidth||r.height>120||r.height<24)return null;
    const children=Array.from(e.children),links=e.querySelectorAll('a[href]'),bs=e.querySelectorAll('button,[role="button"]');
    if(links.length!==1||bs.length!==1||links[0].parentElement!==e||bs[0].parentElement!==e||children.length<2||children.length>3||!extensionVerifiedAppLink(links[0]))return null;
    const a=links[0],b=bs[0];
    if(!b.matches('button')||b.matches('[form],[type="submit"],[type="reset"],[disabled],[aria-disabled="true"]')||b.form||b.childElementCount>1||!Array.from(b.children).every(n=>n.matches('svg,span'))||b.querySelector('a,button,input,textarea,select,script,[role="button"]'))return null;
    const aria=normalized(b.getAttribute('aria-label')||''),copy=(boundedText(b,24)||'').trim();
    if(!/^(?:close|dismiss|not now|no thanks)$/.test(aria)&&!/^(?:close|dismiss|not now|no thanks|×|x)$/i.test(copy))return null;
    if(aria&&!/^(?:close|dismiss|not now|no thanks)$/.test(aria)||copy&&!/^(?:close|dismiss|not now|no thanks|×|x)$/i.test(copy))return null;
    const extra=children.filter(x=>x!==a&&x!==b);
    if(extra.length&&(!extra[0].matches('span,strong,div')||extra[0].childElementCount||!/^(?:get|install|download) (?:our |the )?apps?$/.test(normalized(boundedText(extra[0],60)||''))))return null;
    if(!extensionSimpleChildren(e,children)||!extensionBox(a)||!extensionBox(b))return null;
    return {type:'app-close',owner:e,nodes:[a,b,...extra],texts:[a.href,copy,aria,...extra.map(x=>boundedText(x,60))]};
  }
  function extensionSponsoredRoute(a){
    if(!a?.matches('a[href][rel~="sponsored" i]')||a.hasAttribute('download'))return false;
    try{
      const u=new URL(a.href,document.baseURI),p=decodeURIComponent(u.pathname);
      if(u.protocol!=='https:'||u.origin===location.origin||u.username||u.password||u.href.length>512||
         !/(?:^|\/)(?:offers?|promotions?)(?:\/[a-z0-9_-]{1,60})?\/?$/i.test(p)||
         /(?:^| )(?:account|payment|checkout|cart|pricing|purchase|subscribe|membership|login|auth|order|billing|apply|quote|support|help|settings)(?: |$)/.test(normalized(p))||
         [...u.searchParams.keys()].some(k=>/^(?:auth|token|login|payment|checkout|verify|access_token|order|cart|price)$/i.test(k)))return false;
      return true;
    }catch{return false;}
  }
  function extensionBelowOwner(e,article,maxHeight){
    const r=extensionBox(e),st=getComputedStyle(e);
    if(!r||!article.contains(e)||r.top<innerHeight||r.width<70||r.height<15||r.height>maxHeight||!['static','relative'].includes(st.position))return null;
    const next=terminalNeighbour(e,article,'nextElementSibling');
    return next&&genuineParagraph(next)?next:null;
  }
  function extensionSponsor(e,article){
    if(!extensionCommon(e,article)||!publicReadingWitness(article)||e.querySelector('h1,h2,h3,p,article,main,ul,ol,table,button,[role="button"],img,svg'))return null;
    const primary=normalized(article.querySelector('h1')?.textContent||'');
    if(/^(?:your account|account settings|billing|checkout|payment|pricing|plans and pricing|compare plans|choose a plan|purchase|order|apply for|get a quote|loan calculator)(?: |$)/.test(primary))return null;
    for(let p=e.parentElement,i=0;p&&p!==article&&p!==document.body&&i<5;p=p.parentElement,++i)if(/(?:^| )(?:account|billing|settings|payment|checkout|purchase|pricing|order|cart|login|support|help)(?: |$)/.test(identity(p)))return null;
    const next=extensionBelowOwner(e,article,220);if(!next||e.childElementCount!==2)return null;
    const children=Array.from(e.children),links=e.querySelectorAll('a[href]');if(links.length!==1||links[0].parentElement!==e||!extensionSponsoredRoute(links[0]))return null;
    const a=links[0],label=children.find(x=>x!==a);
    if(!label?.matches('span,div,strong')||label.childElementCount||a.childElementCount||!extensionSimpleChildren(e,children))return null;
    const disclosure=(boundedText(label,110)||'').trim(),copy=normalized(boundedText(a,60)||'');
    if(!/^(?:sponsored (?:offer|promotion)|advertisement)(?:: [\p{L}\p{N} ,'-]{1,70})?$/iu.test(disclosure)||
       !/^(?:view|see|check|get) (?:the |special |sponsored )?offer$|^learn more$/.test(copy))return null;
    const all=disclosure+' '+copy;
    if(/[₹$€£%]|\d/.test(all)||accessText.test(all)||/(?:^| )(?:checkout|payment|buy|purchase|order|subscribe|apply|sign in|login|quote|calculator|account|price|pricing|investment advice|compare your)(?: |$)/.test(normalized(all)))return null;
    return {type:'sponsor',owner:e,nodes:[label,a,next],texts:[disclosure,a.href,copy],next};
  }
  function extensionExactGpt(e){
    return !!e&&/^(?:div[-_]gpt[-_]ad[-_]|gpt[-_]ad[-_])/i.test(e.id||'')&&explicitTerminalAdLeaf(e);
  }
  function extensionTerminal(e,article){
    if(!extensionCommon(e,article)||!extensionAdIdentity(e)||geometryPainted(e)||!publicReadingWitness(article))return null;
    const children=Array.from(e.children),leaves=children.filter(extensionExactGpt);if(leaves.length!==1||!extensionSimpleChildren(e,children))return null;
    const leaf=leaves[0],r=extensionBox(e),st=getComputedStyle(e);if(!r||r.width<100||r.height<48)return null;
    if(st.position==='fixed'){
      if(children.length!==1||r.height>Math.min(112,innerHeight*.18)||r.width<innerWidth*.45||r.bottom<innerHeight-Math.min(112,innerHeight*.18))return null;
      return {type:'fixed-terminal',owner:e,nodes:[leaf],texts:[leaf.id]};
    }
    const next=extensionBelowOwner(e,article,320);if(!next||r.height<50||children.length<2||children.length>3)return null;
    const labels=children.filter(n=>n!==leaf&&n.matches('span,div,small')),scripts=children.filter(n=>n!==leaf&&n.matches('script[type="application/json"]'));
    if(labels.length!==1||scripts.length!==children.length-2)return null;
    const label=labels[0],text=normalized(boundedText(label,48)||'');
    if(label.childElementCount||!['advertisement','ad'].includes(text)||geometryPainted(label))return null;
    for(const script of scripts){
      if(script.hasAttribute('src')||script.hasAttribute('href')||getComputedStyle(script).display!=='none'||(script.textContent||'').length>128)return null;
      try{const v=JSON.parse(script.textContent||'');if(!v||typeof v!=='object'||Object.keys(v).length)return null;}catch{return null;}
    }
    return {type:'label-terminal',owner:e,nodes:[leaf,label,...scripts,next],texts:[leaf.id,text,...scripts.map(x=>x.textContent)],next};
  }
  function extensionRecirc(e,article){
    if(!extensionCommon(e,article)||article.contains(e)||!(article.compareDocumentPosition(e)&Node.DOCUMENT_POSITION_FOLLOWING)||!publicReadingWitness(article)||
       !/(?:^| )(?:recommended stories|recommended articles|related stories|related articles|recirculation)(?: |$)/.test(identity(e))||
       e.querySelector('button,[role="button"],h1,h2,h3,p,img,svg,table'))return null;
    const r=extensionBox(e),st=getComputedStyle(e);if(!r||st.position!=='fixed'||r.width<innerWidth*.45||r.height<32||r.height>Math.min(160,innerHeight*.35)||r.bottom<innerHeight-24)return null;
    const a=Array.from(e.querySelectorAll('a[href]'));if(a.length<3||a.length>6||a.some(x=>x.parentElement!==e)||!extensionSimpleChildren(e,a))return null;
    const seen=new Set(),texts=[];
    for(const n of a){
      if(n.childElementCount||n.matches('[disabled],[aria-disabled="true"]')||!extensionBox(n)||getComputedStyle(n).pointerEvents==='none')return null;
      const t=(boundedText(n,100)||'').trim();
      if(t.length<3||accessText.test(t)||/^(?:home|menu|search|news|sports|business|politics|weather|login|sign in|subscribe|settings|payment|account|share|print|next|previous)$/i.test(t))return null;
      try{
        const u=new URL(n.href,document.baseURI),current=new URL(location.href);
        if(!/^https?:$/.test(u.protocol)||u.origin!==location.origin||u.pathname===current.pathname||!/(?:^|\/)(?:article|articles|story|stories|news)\/[^/]+/i.test(u.pathname)||seen.has(u.href))return null;
        seen.add(u.href);texts.push(n.href,t);
      }catch{return null;}
    }
    return {type:'recirc',owner:e,nodes:a,texts};
  }
  function extensionQualify(e,article,type){
    if(document.hidden||document.fullscreenElement||document.pictureInPictureElement||!within()||hasAccessGuard()||userClick||geometryAcquisitionStopped||geometryOtherOverlap(e))return null;
    const q=type==='app-close'?extensionAppClose(e,article):type==='sponsor'?extensionSponsor(e,article):type==='recirc'?extensionRecirc(e,article):extensionTerminal(e,article);
    if(!q||q.type!==type)return null;
    const r=e.getBoundingClientRect();q.box={x:r.x,y:r.y,width:r.width,height:r.height};return q;
  }
  function extensionSame(a,b){
    return !!a&&!!b&&a.owner===b.owner&&a.type===b.type&&a.nodes.length===b.nodes.length&&a.nodes.every((n,i)=>n===b.nodes[i])&&
      a.texts.length===b.texts.length&&a.texts.every((t,i)=>t===b.texts[i])&&['x','y','width','height'].every(k=>Math.abs(a.box[k]-b.box[k])<=1);
  }
  function extensionOverlapPoint(e,article){
    const r=e.getBoundingClientRect();
    for(const row of readingRects(article)){
      const q=row.rect,l=Math.max(0,r.left,q.left),rr=Math.min(innerWidth,r.right,q.right),t=Math.max(0,r.top,q.top),b=Math.min(innerHeight,r.bottom,q.bottom);
      if(rr-l<24||b-t<12)continue;
      const x=(l+rr)/2,y=(t+b)/2,stack=document.elementsFromPoint(x,y),cover=stack.findIndex(n=>e.contains(n)),reading=stack.findIndex(n=>row.e.contains(n));
      if(cover===0&&reading>cover)return {e:row.e,x,y};
    }
    return null;
  }
  function extensionStableFixed(rows,point,y){
    if(Math.abs(scrollY-y)>1||!point.e.isConnected||!point.e.contains(document.elementFromPoint(point.x,point.y)))return false;
    return rows.every(w=>{
      if(!w.e.isConnected)return false;const b=geometryRect(w.e),hit=geometryHit(w.e,b);
      return ['x','y','width','height'].every(k=>Math.abs(b[k]-w[k])<=1)&&(!w.hit||hit)&&
        (w.hit===hit||w.e.matches('p,h1,h2,h3,li,table'));
    });
  }
  function extensionDefloatCommit(e){
    if(marked.size+reservations.size+geometryHidden.size+geometryAcquisitionSize()>=12||geometryAcquisitionOverlap(e)||geometryOtherOverlap(e))return false;
    const old={kind:'defloat',authoredStyle:e.getAttribute('style'),properties:[],watch:null};
    for(const [name,set] of [['position','static'],['top','auto'],['right','auto'],['bottom','auto'],['left','auto'],['transform','none']]){
      old.properties.push({name,set,value:e.style.getPropertyValue(name),priority:e.style.getPropertyPriority(name)});
    }
    for(const row of old.properties)e.style.setProperty(row.name,row.set,'important');
    old.appliedStyle=e.getAttribute('style');geometryHidden.set(e,old);
    old.watch=new MutationObserver(()=>geometryRestore(e));old.watch.observe(e,{subtree:true,childList:true,attributes:true,characterData:true});
    return true;
  }
  function extensionRecircRetained(q){
    if(getComputedStyle(q.owner).position!=='static'||getComputedStyle(q.owner).display==='none')return false;
    const r=q.owner.getBoundingClientRect();
    return q.nodes.every((n,i)=>{
      const b=extensionBox(n),st=getComputedStyle(n);
      if(!n.isConnected||!q.owner.contains(n)||n.href!==q.texts[i*2]||(boundedText(n,100)||'').trim()!==q.texts[i*2+1]||!b||
        st.pointerEvents==='none'||b.left<r.left-2||b.right>r.right+2||b.top<r.top-2||b.bottom>r.bottom+2)return false;
      // A link now below viewport remains rendered in normal flow; never
      // force scroll. If reachable in current viewport it must be hit.
      return b.bottom<=0||b.top>=innerHeight||b.right<=0||b.left>=innerWidth||geometryHit(n,b);
    });
  }
  async function extensionApply(q,article){
    const e=q.owner,b=geometryRect(e),rows=geometryWitness(e),y=scrollY;
    if(!rows?.length||!extentEligible())return false;
    const fixed=['app-close','fixed-terminal','recirc'].includes(q.type),defloat=q.type==='recirc';
    let point=null,prevNext=null,limit=0;
    if(fixed){
      const reads=readingRects(article);
      if(!floatGeometry(e,q.type==='app-close'?'promotion':'emptyad',reads,getComputedStyle(e)))return false;
      point=extensionOverlapPoint(e,article);if(!point)return false;
    } else {
      if(!q.next||b.top<innerHeight)return false;
      prevNext=q.next.getBoundingClientRect();const st=getComputedStyle(e);
      const margins=Math.max(0,parseFloat(st.marginTop)||0)+Math.max(0,parseFloat(st.marginBottom)||0);
      if(margins>64)return false;limit=b.height+margins+16;
    }
    if(defloat?!extensionDefloatCommit(e):!geometryCommit(e))return false;
    const valid=()=>{
      if(!geometryHidden.has(e)||!extentEligible())return false;
      if(fixed)return extensionStableFixed(rows,point,y)&&(defloat?extensionRecircRetained(q):geometryRect(e).height===0);
      const n=q.next.getBoundingClientRect(),delta=prevNext.top+y-n.top-scrollY;
      return geometryRect(e).height===0&&Math.abs(scrollY-y)<=1&&delta>0.5&&delta<=limit&&['left','width','height'].every(k=>Math.abs(n[k]-prevNext[k])<=1)&&geometryStable(rows);
    };
    if(!valid()){geometryRestore(e);return false;}
    await geometryFrame();
    if(!valid()){geometryRestore(e);return false;}
    return true;
  }
  function extentEligible(){
    return within()&&!geometryRestoreFrames&&!userClick&&!document.hidden&&!document.fullscreenElement&&!document.pictureInPictureElement&&!hasAccessGuard()&&!geometryAcquisitionStopped;
  }
  async function geometryExtensionScan(){
    if(++geometryExtensionRounds>2||document.readyState!=='complete'||!extentEligible()||marked.size+reservations.size+geometryHidden.size+geometryAcquisitionSize()>=12)return;
    const article=articleRoot();if(!article)return;
    const begin=performance.now(),initial=[],seen=new Set();let examined=0;
    const hint='a[rel~="sponsored" i][href],a[href*="play.google.com/store/apps/details" i],a[href*="apps.apple.com/" i],a[href*="onelink.me" i],a[href*="app.link" i],a[href*="page.link" i],a[href*="sng.link" i],a[href*="/get-app" i],a[href*="/install-app" i],a[href*="/open-app" i],a[href*="/download-app" i],a[href*="/app-install" i],a[href*="/app-download" i],a[href*="/mobile-app" i],[id^="div-gpt-ad-" i],[id^="gpt-ad-" i],aside[class*="recommend" i],section[class*="recommend" i],div[class*="recommend" i],aside[class*="related" i],section[class*="related" i],div[class*="related" i],aside[class*="recirculation" i],section[class*="recirculation" i],div[class*="recirculation" i]';
    for(const n of document.querySelectorAll(hint)){
      if(++examined>64||initial.length>=4||performance.now()-begin>12)break;
      let owner=n,type='recirc';
      if(n.matches('a[href]')){owner=n.parentElement;type=n.matches('[rel~="sponsored" i]')?'sponsor':'app-close';}
      else if(extensionExactGpt(n)){owner=n.parentElement;type=getComputedStyle(owner).position==='fixed'?'fixed-terminal':'label-terminal';}
      if(!owner||seen.has(owner))continue;seen.add(owner);
      const q=extensionQualify(owner,article,type);if(q)initial.push(q);
    }
    const deadline=Math.min(startTime+6000,performance.now()+1250);
    for(const old of initial){
      if(!extentEligible()||performance.now()+250>deadline||marked.size+reservations.size+geometryHidden.size+geometryAcquisitionSize()>=12)break;
      const fresh=extensionQualify(old.owner,article,old.type);if(!extensionSame(old,fresh))continue;
      await new Promise(r=>setTimeout(r,250));
      const second=extensionQualify(old.owner,article,old.type);if(!extensionSame(fresh,second)||performance.now()>deadline)continue;
      await extensionApply(second,article);
    }
  }

  function process(inputs, allowCards) {
    if (document.hidden || !within() || marked.size >= 12 || hasAccessGuard()) return;
    const article = articleRoot();
    const context = article || (inputs.some(e=>appCopy(e)||['appBanner','storePair','navImageApp'].includes(kind(e)))?listingRoot():null);
    if (!context) return;
    armGuard();
    const begin = performance.now();
    let reads = null;
    const cardRows = [];
    let checked = 0;
    for (let i=0;i<inputs.length;++i) {
      const e=inputs[i];
      if (++checked > 32 || marked.size >= 12) break;
      if(performance.now()-begin>6) {
        // A costly early candidate must not starve the remaining already
        // bounded queue. At most four document-wide continuation callbacks,
        // no discovery scan, no prepaint-only collapse and no post-interaction
        // continuation. process() revalidates current root/access/visibility.
        if(i>0&&!deferredCancelled&&deferredBatches<4&&within()) {
          const remaining=inputs.slice(i,32);
          ++deferredBatches;
          requestAnimationFrame(()=>{
            if(!deferredCancelled&&within()&&!document.hidden)process(remaining,false);
          });
        }
        break;
      }
      if (!e.isConnected || visited.has(e)) continue;
      const k = kind(e);
      if (!k || !article && !['appBanner','storePair','navImageApp'].includes(k) && !(k==='cta'&&appCopy(e))) continue;
      try {
        if(appOfferCandidate(k,e)&&(fallbackAcquisitionPrimary()||appFunctionalSurface(e,context)))continue;
        if(k==='cta'&&article&&appCopy(e)&&e.parentElement?.childElementCount>=2&&e.parentElement.childElementCount<=3&&getComputedStyle(e.parentElement).position==='fixed'&&extensionAppClose(e.parentElement,article))continue;
        if (k === 'cta') {
          if(article&&strictOfficialHeaderAppCTA(e,article))collapseCompactGraphicCTA(e,article,allowCards,true);
          else if(compactGraphicCopy(e)) {if(article)collapseCompactGraphicCTA(e,article,allowCards);}
          else if (safeCTA(e, context)) mark(e, allowCards && !paintAlready() ? 'a' : 'l', k);
          else if(article&&appCopy(e)) {
            if(!reads)reads=readingRects(article).concat(readingControlRects(article));
            if(safeFloatingAppCTA(e,article,reads))mark(e,'a',k);
          }
        } else if(k==='imagePromo') {
          if(article&&isolatedImagePromo(e))mark(e,'f',k);
        } else if(k==='appBadge') {
          if(article&&!userClick&&safeNode(e)&&!e.querySelector('a[href],button,form,input,video,audio,iframe')&&
             !accessIdentity.test(identity(e))) {
            if(!reads)reads=readingRects(article).concat(readingControlRects(article));
            const style=getComputedStyle(e);
            if(style.position==='fixed'&&floatGeometry(e,'promotion',reads,style))mark(e,'f',k);
          }
        } else if(k==='storePair') {
          const mode=safeStorePair(e,context);
          if(mode)mark(e,mode==='s'&&allowCards&&!paintAlready()?'c':mode,k);
        } else if(k==='navImageApp') {
          if(safeNavImageApp(e,context))mark(e,allowCards&&!paintAlready()?'a':'l',k);
        } else if(k==='terminalAdChain') {
          collapseTerminalChain(e,article,allowCards);
        } else if(k==='emptyCarousel') {
          if(!reads)reads=readingRects(article).concat(readingControlRects(article));
          const mode=emptyCarousel(e,reads);
          if(mode)mark(e,mode==='s'&&allowCards&&!paintAlready()?'c':mode,k);
        } else if(k==='productPromo') {
          if(standaloneProductPromo(e,article))mark(e,allowCards&&!paintAlready()?'c':'s',k);
        } else if(k==='appBanner') {
          const mode=standaloneAppBanner(e,context);
          if(mode)mark(e,mode==='s'&&allowCards&&!paintAlready()?'c':mode,k);
        } else if (k === 'offerBanner') {
          if (standaloneOfferBanner(e,article)) collapseQualifiedOffer(e,article,allowCards);
        } else if(k==='appStoryPromo') {
          if(safeAppStoryPromo(e,article))mark(e,allowCards&&!paintAlready()?'c':'s',k);
        } else if(k==='reserve') {
          queueReservation(e,article);
        } else if (k === 'terminalMedia') {
          if (allowCards && terminalMediaBox(e,article)) mark(e,'c',k);
        } else if (k === 'paid') {
          if (allowCards && safeCard(e, article, true)) mark(e, 'c', k);
        } else if (k === 'card') {
          if (allowCards && safeCard(e, article, false)) cardRows.push(e);
        } else {
          if (!reads) reads = readingRects(article).concat(readingControlRects(article));
          if (!reads.length) continue;
          if(k==='footer'&&e.matches('footer,[role="contentinfo"]')&&e.querySelectorAll('a[href]').length>=4) {
            defloatFooter(e,article,reads);
            continue;  // Utility-bearing footer never falls through to hide.
          }
          const mode = safeFloat(e, k, reads, article);
          if (mode) mark(e, mode, k);
        }
      } catch { /* Uncertain content or state: preserve. */ }
    }
    // In-flow repeated modules are only admitted before first paint,
    // alongside genuine reading paragraphs before and after EACH module.
    if (allowCards && !paintAlready()) {
      const groups = new Map();
      for (const e of cardRows) {
        const parent = e.parentElement;
        const rows = groups.get(parent) || [];
        rows.push(e); groups.set(parent, rows);
      }
      for (const rows of groups.values()) {
        if (rows.length < 2 || rows.length > 4 || marked.size + rows.length > 12 ||
            paintAlready() || performance.now() - begin > 6) continue;
        for (const e of rows) mark(e, 'c', 'card');
      }
    }
  }
  function scan(allowCards = false) {
    if (!document.body || !within() || document.hidden) return;
    const candidates = [], added=new Set();
    function add(e) {
      if(!e||added.has(e)||visited.has(e)||candidates.length>=32)return;
      added.add(e);if(kind(e))candidates.push(e);
    }
    // Candidate-first discovery: native selector indexes avoid consuming the
    // entire quota on arbitrary markup preceding an ad or headline. Each lane
    // has an independent count cap; all candidates still pass full classifiers.
    const lanes=[
      ['[id*="sticky" i],[class*="sticky" i],[id*="fixed" i],[class*="fixed" i],footer,[role="contentinfo"]',false],
      ['a[href][class*="promo" i],a[href][class*="subscribe" i],button[class*="subscribe" i],a[href*="app" i],a[href*="subscribe" i],a[href*="wa.me" i],a[href*="telegram.me" i],a[aria-label="get app" i],a[aria-label="get-app" i],a[aria-label="get apps" i],a[aria-label="get-apps" i],a[aria-label="install app" i],a[aria-label="open app" i],a[aria-label="download app" i],a[aria-label="read in app" i],header button,header a[href]',true],
      ['a[href][class*="banner" i],a[href][class*="offer" i],button[class*="offer" i],[class*="promo" i],[class*="slideshow" i],[class*="touchpoint" i]',true]
    ];
    const leafSelector='[id^="div-gpt-ad-" i],[id^="gpt-ad-" i],.adsbygoogle,[class*="ad-slot" i]';
    const leaves=[];
    for(let li=0;li<lanes.length;++li) {
      const [selector,parent]=lanes[li],last=li===lanes.length-1;
      const nodes=document.body.querySelectorAll(last?selector+','+leafSelector:selector);
      let hits=0;const before=candidates.length;
      if(!last){
        for(let i=0;i<Math.min(nodes.length,48)&&candidates.length-before<8;++i){
          const e=nodes[i];add(e);if(parent)add(e.parentElement);++hits;
        }
        continue;
      }
      // Reuse existing last candidate query for exact terminal leaves. No
      // additional full document query on ordinary pages. Independent small
      // matched-node cap keeps new leaf work bounded; legacy candidate order
      // and quota retained even when a page has pathological matched noise.
      for(let i=0;i<Math.min(nodes.length,192);++i){
        const e=nodes[i];
        if(leaves.length<24&&e.matches(leafSelector))leaves.push(e);
        if(hits<48&&candidates.length-before<8&&e.matches(selector)){
          add(e);if(parent)add(e.parentElement);++hits;
        }
        if(leaves.length>=24&&(hits>=48||candidates.length-before>=8))break;
      }
      if(nodes.length>192&&hits<48&&candidates.length-before<8){
        const legacy=document.body.querySelectorAll(selector);
        for(let i=0;i<Math.min(legacy.length,48)&&candidates.length-before<8;++i){
          const e=legacy[i];add(e);if(parent)add(e.parentElement);
        }
      }
    }
    let chainCount=0;
    for(let i=0;i<leaves.length&&chainCount<4&&candidates.length<32;++i){
      const chain=terminalChainRoot(leaves[i]);
      if(chain){terminalChains.add(chain);add(chain);++chainCount;}
    }
    if (master & 0x1fe) {
      const selector=learnedCandidateSelector();
      if(selector) {
        const nodes=document.body.querySelectorAll(selector);
        const before=candidates.length;
        for(let i=0;i<Math.min(nodes.length,48)&&candidates.length-before<8;++i)add(nodes[i]);
      }
      const hints=learnedSemanticSelector();
      if(hints) {
        const start=performance.now(), nodes=document.body.querySelectorAll(hints);
        const before=candidates.length;
        let checked=0;
        const seen=new Set();
        for(let i=0;i<Math.min(nodes.length,24)&&checked<12&&
            candidates.length-before<8&&performance.now()-start<2;++i) {
          // Match a leaf or its own compact dock, never a positional selector.
          for(let a=nodes[i],j=0;a&&a!==document.body&&j<4&&
              checked<12&&candidates.length-before<8&&performance.now()-start<2;a=a.parentElement,++j) {
            if(seen.has(a))continue;
            seen.add(a);++checked;
            const type=semanticMasterType(a);
            if(type&&(master&(1<<type))) {
              learnedSemanticEvidence.set(a,type);
              // An earlier ordinary lane may have probed this exact node
              // before verified semantic evidence existed. Re-admit only
              // that unqueued typed owner; never duplicate a queued action.
              if(added.has(a)&&!candidates.includes(a))added.delete(a);
              add(a);
            }
          }
        }
      }
    }
    const legacyStart=performance.now();
    const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
    let n, seen = 0;
    while ((n = walk.nextNode()) && ++seen <= 768 && candidates.length < 32 &&
           performance.now() - legacyStart < 3) {
      add(n);
    }
    process(candidates, allowCards && !paintAlready());
  }
  function initialRound() {
    if (!document.body) {
      if (++frames < 4) requestAnimationFrame(initialRound);
      return;
    }
    scan(true);
  }
  requestAnimationFrame(initialRound);
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', event => {
      if (!event.isTrusted || domScanDone) return;
      domScanDone = true; scan(true);
    }, {once:true});
  }
  function onCleanupScroll(event) {
    // Natural anchoring during a transaction cannot re-enter SPC. A future
    // genuine scroll still gets the original single deferred scan.
    if (!event.isTrusted || scrollScanDone || geometryRunning || geometryAcquisitionRunning || geometryRestoreFrames || performance.now()<geometryQuietUntil) return;
    scrollScanDone = true;
    document.removeEventListener('scroll',onCleanupScroll,true);
    requestAnimationFrame(() => { scan(false); geometryCombinedScan(); });
  }
  document.addEventListener('scroll',onCleanupScroll,{passive:true,capture:true});
  function startGeometryAfterLoad(){
    setTimeout(()=>{if(within())geometryCombinedScan();},1450);
  }
  if(document.readyState==='complete')startGeometryAfterLoad();
  else window.addEventListener('load',startGeometryAfterLoad,{once:true});
  // A single bounded delayed pass plus at most four batches of newly added
  // structured roots. Never maintain a perpetual subtree geometry scan.
  setTimeout(() => {
    if (!finalScanDone) {
      finalScanDone = true;
      scan();
    }
  }, 1300);
  function stopObserving() {
    if (observer) observer.disconnect();
    observer = null; pending.clear();
  }
  function observeAdded(records) {
    if (!within() || ++callbacks > 64 || batches >= 4 || observed >= 512 ||
        marked.size >= 12) return stopObserving();
    for (const record of records) {
      for (const node of record.addedNodes) {
        if (!(node instanceof Element)) continue;
        let count = 0, e = node;
        const walk = document.createTreeWalker(node, NodeFilter.SHOW_ELEMENT);
        do {
          if (++count > 32 || ++observed > 512 || pending.size >= 16) break;
          if(kind(e))pending.add(e);
          if(pending.size<16&&e.matches('[id^="div-gpt-ad-" i],[id^="gpt-ad-" i],.adsbygoogle,[class*="ad-slot" i]')){
            const chain=terminalChainRoot(e);if(chain){terminalChains.add(chain);pending.add(chain);}
          }
        } while ((e = walk.nextNode()));
        if (observed >= 512 || pending.size >= 16) break;
      }
      if (observed >= 512 || pending.size >= 16) break;
    }
    if (pending.size && !pendingFrame) {
      pendingFrame = true;
      requestAnimationFrame(() => {
        pendingFrame = false;
        if (++batches > 4 || !within()) return stopObserving();
        const rows = Array.from(pending); pending.clear();
        process(rows, false);  // No late in-flow card collapse.
        if (batches >= 4 || observed >= 512) stopObserving();
      });
    }
  }
  observer = new MutationObserver(observeAdded);
  observer.observe(document, {childList:true, subtree:true});
  setTimeout(()=>{stopObserving();document.removeEventListener('scroll',onCleanupScroll,true);},6000);

  // Immutable user-approved source selectors are discovery seeds only.
  // A structural selector never grants permission to hide arbitrary content.
  const shippedFallbacks = {"https://gulfnews.com":["#deeper-dive-container-1"],"https://indianexpress.com":["#fixedMenu > div:nth-child(2) > div:nth-child(2) > a:nth-child(1)"],"https://news24online.com":[":root > body:nth-child(2) > div:nth-child(1) > header:nth-child(1) > div:nth-child(1) > div:nth-child(2) > div:nth-child(2) > a:nth-child(5)",":root > body:nth-child(2) > div:nth-child(1) > main:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(5) > div:nth-child(2) > article:nth-child(1) > div:nth-child(8) > button:nth-child(2)",":root > body:nth-child(2) > div:nth-child(1) > main:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(5) > div:nth-child(2) > article:nth-child(1) > div:nth-child(8) > button:nth-child(3)",":root > body:nth-child(2) > div:nth-child(1) > main:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > article:nth-child(3) > div:nth-child(3) > div:nth-child(2)",":root > body:nth-child(2) > div:nth-child(1) > main:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > article:nth-child(3) > div:nth-child(3) > span:nth-child(1)",":root > body:nth-child(2) > div:nth-child(1) > main:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > article:nth-child(3) > div:nth-child(3)",":root > body:nth-child(2) > div:nth-child(1) > main:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > article:nth-child(3) > div:nth-child(5) > div:nth-child(1) > a:nth-child(2)",":root > body:nth-child(2) > div:nth-child(1) > main:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(5) > div:nth-child(2) > article:nth-child(1) > div:nth-child(1) > div:nth-child(2) > div:nth-child(1) > span:nth-child(1)",":root > body:nth-child(2) > div:nth-child(1) > main:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(5) > div:nth-child(2) > article:nth-child(1) > div:nth-child(1) > div:nth-child(2) > div:nth-child(1)",":root > body:nth-child(2) > div:nth-child(1) > main:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(5) > div:nth-child(2) > article:nth-child(1) > div:nth-child(1) > div:nth-child(4) > div:nth-child(1)",":root > body:nth-child(2) > div:nth-child(1) > main:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(5) > div:nth-child(2) > article:nth-child(1) > div:nth-child(1) > div:nth-child(7) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > span:nth-child(1)",":root > body:nth-child(2) > div:nth-child(1) > main:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(5) > div:nth-child(2) > article:nth-child(1) > div:nth-child(1) > div:nth-child(7) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(2)",":root > body:nth-child(2) > div:nth-child(1) > main:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(5) > div:nth-child(2) > article:nth-child(1) > div:nth-child(1) > div:nth-child(7) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1)",":root > body:nth-child(2) > div:nth-child(1) > main:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(5) > div:nth-child(2) > article:nth-child(1) > div:nth-child(1) > div:nth-child(10) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(2)",":root > body:nth-child(2) > div:nth-child(1) > main:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(5) > div:nth-child(2) > article:nth-child(1) > div:nth-child(1) > div:nth-child(10) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > span:nth-child(1)",":root > body:nth-child(2) > div:nth-child(1) > main:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(5) > div:nth-child(2) > article:nth-child(1) > div:nth-child(1) > div:nth-child(10) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1)"],"https://odishatv.in":["#left-col > div:nth-child(1) > aside:nth-child(6) > div:nth-child(1) > div:nth-child(2) > a:nth-child(1) > img:nth-child(1)","#article_div_12276587 > div:nth-child(1) > div:nth-child(1) > div:nth-child(2)"],"https://scroll.in":["#main_navigation > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > ul:nth-child(2) > li:nth-child(1) > a:nth-child(1)","#article-unique-1097954 > div:nth-child(1) > section:nth-child(1) > header:nth-child(1) > div:nth-child(5) > div:nth-child(1) > div:nth-child(2) > a:nth-child(1)","#article-unique-1097954 > div:nth-child(1) > section:nth-child(1) > header:nth-child(1) > div:nth-child(5) > div:nth-child(1) > div:nth-child(2) > a:nth-child(2)","#article-contents > div:nth-child(3)","#article-unique-1097954 > div:nth-child(1) > section:nth-child(1) > div:nth-child(7)"],"https://telanganatoday.com":["#main-content > div:nth-child(8) > div:nth-child(4) > div:nth-child(1) > div:nth-child(1) > div:nth-child(3) > div:nth-child(5) > div:nth-child(2)","#tt-install-app > img:nth-child(1)","#main-content > div:nth-child(8) > div:nth-child(4) > div:nth-child(1) > div:nth-child(1) > div:nth-child(3) > div:nth-child(17) > a:nth-child(1)"],"https://testbook.com":["#tbProMaxStrip > div:nth-child(1)","#getStartedBtn","#downloadAppBtn","#tb-social-widget"],"https://theprint.in":["#article-mobile-top-support-banner","#google-source-button"],"https://timesofindia.indiatimes.com":["#toi-article-container-137212856 > div:nth-child(2) > div:nth-child(2) > div:nth-child(6) > div:nth-child(2)","#toi-article-container-137212856 > div:nth-child(2) > div:nth-child(2) > div:nth-child(1) > a:nth-child(1) > img:nth-child(1)","#app > div:nth-child(1) > div:nth-child(8) > div:nth-child(1) > div:nth-child(1) > a:nth-child(2)","#toi-article-container-137181421 > div:nth-child(2) > div:nth-child(2) > div:nth-child(1) > a:nth-child(1) > img:nth-child(1)"],"https://www.91mobiles.com":["#post-727481 > footer:nth-child(3) > a:nth-child(2) > img:nth-child(1)"],"https://www.aajtak.in":["#getAudio","#aud-wrapper",":root > body:nth-child(2) > div:nth-child(13) > div:nth-child(1) > div:nth-child(1) > div:nth-child(9) > div:nth-child(4)"],"https://www.amarujala.com":[":root > body:nth-child(2) > section:nth-child(3) > div:nth-child(5) > a:nth-child(2)",":root > body:nth-child(2) > section:nth-child(3) > div:nth-child(5) > a:nth-child(1)",":root > body:nth-child(2) > section:nth-child(3) > div:nth-child(5)",":root > body:nth-child(2) > section:nth-child(3)",":root > body:nth-child(2) > main:nth-child(20) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > article:nth-child(1) > div:nth-child(9) > h3:nth-child(2) > a:nth-child(2) > div:nth-child(1)"],"https://www.androidauthority.com":["#__next > main:nth-child(5) > div:nth-child(3) > div:nth-child(6) > div:nth-child(1) > div:nth-child(2) > a:nth-child(2)","#__next > main:nth-child(5) > div:nth-child(3) > div:nth-child(6) > div:nth-child(1) > div:nth-child(15) > a:nth-child(2)"],"https://www.autocarindia.com":[":root > body:nth-child(2) > main:nth-child(8) > div:nth-child(3) > div:nth-child(1) > div:nth-child(2) > div:nth-child(2)","#article-441530 > div:nth-child(3) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1)","#article-441530 > div:nth-child(3) > div:nth-child(1)","#article-441530 > div:nth-child(3)","#article-441530 > div:nth-child(4) > div:nth-child(1) > div:nth-child(1) > div:nth-child(4) > button:nth-child(9)","#article-441530 > div:nth-child(4) > div:nth-child(1) > div:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1)","#article-441530 > div:nth-child(4) > div:nth-child(1) > div:nth-child(2) > div:nth-child(1)","#article-441530 > div:nth-child(4) > div:nth-child(1) > div:nth-child(2)"],"https://www.bikewale.com":["#bw-header > div:nth-child(1) > div:nth-child(2) > a:nth-child(1) > div:nth-child(2) > button:nth-child(1)","#bw-header > div:nth-child(1) > div:nth-child(2) > a:nth-child(1)","#bw-header > div:nth-child(1) > div:nth-child(2)","#bw-header > div:nth-child(1)"],"https://www.business-standard.com":["#__next > div:nth-child(4) > div:nth-child(1) > main:nth-child(6) > div:nth-child(1) > a:nth-child(1)","#__next > div:nth-child(4) > div:nth-child(1) > header:nth-child(2) > nav:nth-child(3) > button:nth-child(3)"],"https://www.businesstoday.in":["#sana_audio"],"https://www.cardekho.com":["#sponsoredHeaderAd > div:nth-child(4) > a:nth-child(1) > span:nth-child(4)","#sponsoredHeaderAd > div:nth-child(4) > a:nth-child(1)","#sponsoredHeaderAd > div:nth-child(4)"],"https://www.cricbuzz.com":["#main-header > div:nth-child(1) > div:nth-child(1) > a:nth-child(3)"],"https://www.financialexpress.com":["#openFePopupBtn"],"https://www.gadgets360.com":[":root > body:nth-child(2) > nav:nth-child(6) > div:nth-child(1) > div:nth-child(3) > a:nth-child(1) > i:nth-child(1)",":root > body:nth-child(2) > nav:nth-child(6) > div:nth-child(1) > div:nth-child(3) > a:nth-child(1)",":root > body:nth-child(2) > div:nth-child(9) > div:nth-child(5) > div:nth-child(3) > a:nth-child(1) > span:nth-child(1) > img:nth-child(1)",":root > body:nth-child(2) > div:nth-child(9) > div:nth-child(5) > div:nth-child(3)"],"https://www.goodreturns.in":[":root > body:nth-child(2) > section:nth-child(3) > div:nth-child(1)","#article-content-div > div:nth-child(3) > div:nth-child(2) > a:nth-child(1) > div:nth-child(1)"],"https://www.hindustantimes.com":["#mWebSubcBtn > a:nth-child(1) > img:nth-child(1)","#storyProgressBar","#__next > div:nth-child(18) > div:nth-child(13) > main:nth-child(1) > section:nth-child(1) > div:nth-child(1) > div:nth-child(2) > div:nth-child(1)"],"https://www.indiatv.in":[":root > body:nth-child(2) > main:nth-child(4) > section:nth-child(1) > div:nth-child(1) > div:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(11) > a:nth-child(1)",":root > body:nth-child(2) > main:nth-child(4) > section:nth-child(1) > div:nth-child(1) > div:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(9)"],"https://www.indiatvnews.com":[":root > body:nth-child(2) > main:nth-child(4) > section:nth-child(2) > div:nth-child(1) > div:nth-child(2) > div:nth-child(1) > article:nth-child(1) > div:nth-child(9)"],"https://www.jagran.com":["#__next > div:nth-child(1) > div:nth-child(3) > header:nth-child(1) > div:nth-child(1) > div:nth-child(2) > a:nth-child(2)","#__next > div:nth-child(1) > div:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(4) > a:nth-child(1)"],"https://www.khaleejtimes.com":["#app > div:nth-child(1) > div:nth-child(1) > div:nth-child(1)","#header-wrap > section:nth-child(1) > div:nth-child(1) > div:nth-child(1)","#header-wrap > section:nth-child(1)","#app > div:nth-child(3) > section:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(2) > div:nth-child(5) > div:nth-child(2)","#floater-article-next-button > a:nth-child(1)"],"https://www.livehindustan.com":["#parentBottomNavigationButton3Of5 > a:nth-child(1) > img:nth-child(1)","#story-201798588498519 > div:nth-child(1) > div:nth-child(2) > div:nth-child(2) > div:nth-child(1) > a:nth-child(1) > img:nth-child(1)","#story-201798588498519 > div:nth-child(1) > div:nth-child(4)","#story-201798588498519 > div:nth-child(1) > div:nth-child(5) > a:nth-child(1) > span:nth-child(2)"],"https://www.livemint.com":["#header > div:nth-child(1) > header:nth-child(1) > button:nth-child(3)","#header > div:nth-child(1) > header:nth-child(1) > div:nth-child(2) > div:nth-child(2) > button:nth-child(2)","#premium-article-11798767797054-1 > footer:nth-child(3) > a:nth-child(2)","#premium-article-11798728153163-1 > footer:nth-child(3) > a:nth-child(2)","#premium-article-11798728153163-1"],"https://www.moneycontrol.com":["#goldSheet > div:nth-child(1)","#osv_player_wap"],"https://www.ndtv.com":[":root > body:nth-child(2) > footer:nth-child(14) > div:nth-child(1)"],"https://www.ndtvprofit.com":[":root > body:nth-child(2) > div:nth-child(4) > div:nth-child(1)","#TxSS_selct > div:nth-child(2) > a:nth-child(1)"],"https://www.oneindia.com":["#adImage","#containerMain > section:nth-child(7) > div:nth-child(1)"],"https://www.onmanorama.com":["#subscribecta-05a0b3a40e-85229531","#container-9db2a1b93a > div:nth-child(1) > header:nth-child(2) > div:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(2)","#container-9db2a1b93a > div:nth-child(1) > header:nth-child(2) > div:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1)","#container-9db2a1b93a > div:nth-child(1) > header:nth-child(2) > div:nth-child(2) > div:nth-child(1)","#container-a88dad370a > div:nth-child(3) > section:nth-child(2) > div:nth-child(2) > div:nth-child(1) > div:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(2) > div:nth-child(2)","#container-a88dad370a > div:nth-child(3) > section:nth-child(2) > div:nth-child(2) > div:nth-child(1) > div:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1)","#container-a88dad370a > div:nth-child(3) > section:nth-child(2) > div:nth-child(2) > div:nth-child(1) > div:nth-child(2) > div:nth-child(1) > div:nth-child(1)"],"https://www.pinkvilla.com":["#header > div:nth-child(3) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > a:nth-child(3) > img:nth-child(1)"],"https://www.shiksha.com":["#adp_pwav1 > div:nth-child(1) > div:nth-child(2) > div:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(2) > div:nth-child(1) > button:nth-child(1)","#adp_pwav1 > div:nth-child(1) > div:nth-child(2) > div:nth-child(2) > div:nth-child(1) > div:nth-child(1) > div:nth-child(2)","#adp_pwav1 > div:nth-child(1) > div:nth-child(2) > div:nth-child(2) > div:nth-child(1) > div:nth-child(1)"],"https://www.theguardian.com":["#article > article:nth-child(1) > aside:nth-child(5) > div:nth-child(1) > svg:nth-child(1)","#bannerandheader > header:nth-child(2) > section:nth-child(1) > div:nth-child(1) > div:nth-child(1) > gu-island:nth-child(1) > div:nth-child(1) > div:nth-child(1)"],"https://www.thehindu.com":[":root > body:nth-child(2) > header:nth-child(6) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(3) > div:nth-child(1) > div:nth-child(2) > a:nth-child(2)","#piano-element-content-315ad98c-2de4-488a-92ce-0803f19eb719 > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > div:nth-child(1) > p:nth-child(1)","#piano-element-content-315ad98c-2de4-488a-92ce-0803f19eb719 > div:nth-child(1) > div:nth-child(1) > div:nth-child(1)","#artmeterpvcr"],"https://www.tv9hindi.com":[":root > body:nth-child(2) > header:nth-child(1) > div:nth-child(2) > div:nth-child(1) > div:nth-child(2) > a:nth-child(4) > svg:nth-child(1)"],"https://yourstory.com":["#app_root > div:nth-child(6) > div:nth-child(1)"]};
  const fallbackOrigin = location.origin;
  const fallbackOwn = new WeakMap();
  const fallbackApplied = new Map();
  const fallbackGateSelector = '[data-paywall],[class~="paywall" i],[id="paywall" i],[class*="access-gate" i],[class*="subscription-gate" i],dialog[open],[aria-modal="true"],[role="alertdialog"]';
  const fallbackDeadline = performance.now() + 20000;
  const fallbackBlocked = 'form,input,textarea,select,fieldset,dialog,[role="dialog"],[role="alertdialog"],[aria-modal="true"],[aria-live],[contenteditable],[inert],[aria-current],[aria-controls],[aria-expanded],[data-state="open"],[data-state="active"],[data-loading],[aria-busy="true"],[data-placeholder],[data-skeleton]';
  const fallbackMedia = 'video,audio,iframe,object,embed,canvas,raws-video-pill';
  const fallbackAction = 'a[href],button,[role="button"]';
  const fallbackAd = /(?:^| )(?:ad|ads|advertisement|advertising|gpt ad|adsbygoogle|dfp)(?: |$)/i;
  const fallbackCampaign = /(?:^| )(?:promo|promotion|campaign|sponsored|offer|offers|marketing|ad image)(?: |$)/i;
  const fallbackCopy = /^(?:subscribe|go pro(?: now)?|upgrade to pro|get (?:the )?apps?|install (?:our )?app|download (?:the )?app|(?:read|watch) (?:in|on) (?:the )?app|open (?:the )?app)$/i;
  function fallbackVisible(e) {
    if (!e?.isConnected) return false;
    const s = getComputedStyle(e), r = e.getBoundingClientRect();
    return s.display !== 'none' && s.visibility === 'visible' && r.width > 0 && r.height > 0;
  }
  function fallbackGuard() {
    if (document.hidden || document.fullscreenElement || hasAccessGuard()) return true;
    const gates = document.querySelectorAll(fallbackGateSelector);
    return gates.length > 24 || Array.from(gates).some(fallbackVisible);
  }
  function fallbackLocal(e) {
    if (!e?.isConnected || e === document.body || e === document.documentElement ||
        e.shadowRoot || touched.has(e) || e.contains(document.activeElement) ||
        e.closest(fallbackBlocked) || e.querySelector(fallbackBlocked+','+fallbackMedia) ||
        e.matches(fallbackMedia)) return false;
    if(accessIdentity.test(identity(e))){
      let ok=false;try{ok=e.matches('a[href]')&&/^go pro(?: now)?$/i.test((e.innerText||'').trim())&&fallbackCampaign.test(identity(e))&&new URL(e.href).origin===fallbackOrigin&&new URL(e.href).pathname===location.pathname;}catch{}
      if(!ok)return false;
    }
    const out = inspect(e);
    return !!out && !out.videos && !out.expanded;
  }
  function fallbackPageSafe() {
    // Universal candidate qualification: no mandatory article, news, listing,
    // heading-count or paragraph gate. Only positive functional-purpose vetoes.
    if(appFunctionalPage(null)) return false;
    const functionalSegments=/^(?:account|my account|login|log in|sign in|signin|register|checkout|billing|payment|subscribe|subscriptions?|membership|help|support|settings|manage subscription|subscribe newsletter|newsletter signup|newsletter subscription|app help|app support|app download|verify|verification)$/;
    let parts;try{parts=location.pathname.split('/').filter(Boolean).map(x=>normalized(decodeURIComponent(x)));}catch{return false;}
    if(parts.some(x=>functionalSegments.test(x)))return false;
    const headings=document.getElementsByTagName('h1');
    for(let i=0;i<Math.min(headings.length,6);++i){
      const h=headings.item(i);if(fallbackVisible(h)&&functionalPage.test(normalized((h.innerText||'').slice(0,160))))return false;
    }
    return true;
  }
  const fallbackUtilityCursor=new WeakMap();
  // A true independent rendered home-logo anchor is a header utility
  // even when the publisher's SVG has no accessible name or class metadata.
  function fallbackHomeLogoUtility(c,e){
    if(!c?.matches('a[href]')||c===e||e.contains(c)||c.contains(e)||c.querySelector(fallbackAction))return false;
    try{
      const u=new URL(c.href,document.baseURI);
      if(u.origin!==fallbackOrigin||u.pathname!=='/'||u.search||u.hash)return false;
    }catch{return false;}
    const r=c.getBoundingClientRect();
    return fallbackVisible(c)&&r.width>=24&&r.width<=200&&r.height>=16&&r.height<=100&&r.top>=-8&&r.bottom<=180&&
      c.querySelectorAll('svg,img').length===1;
  }
  function fallbackChrome(e) {
    const utility=/(?:^| )(?:search|menu|logo|home|login|log in|sign in|signin|account|profile)(?: |$)/;
    for (let a=e.parentElement,i=0;a&&a!==document.body&&i<7;a=a.parentElement,++i) {
      const ar=a.getBoundingClientRect(),as=getComputedStyle(a);
      const topChrome=['fixed','sticky'].includes(as.position)&&ar.height>16&&ar.height<=190&&ar.top>=-16&&ar.top<120&&ar.bottom<=220&&ar.width>=Math.min(innerWidth*0.65,220);
      if (!a.matches('header,nav,[role="navigation"],[role="banner"]') && !topChrome &&
          !/(?:^| )(?:header|fixedheader|stickyheader|mobileheader|siteheader|masthead|topbar|top bar|toolbar|fixed menu|bottomnav|bottomnavigation|bottom nav|bottom navigation)(?: |$)/.test(identity(a))) continue;
      const controls=a.querySelectorAll(fallbackAction+', [aria-label], [id*="search" i], [class*="search" i], [id*="logo" i], [class*="logo" i], [class*="menu" i]');
      const explicit=a.querySelectorAll('[aria-label*="search" i],[aria-label*="menu" i],[aria-label*="login" i],[aria-label*="sign in" i],[id*="search" i],[class*="search" i],[id*="logo" i],[class*="logo" i],[id*="menu" i],[class*="menu" i],a[href*="/search" i]');
      for(let j=0;j<Math.min(explicit.length,32);++j){
        const c=explicit[j];if(c!==e&&!e.contains(c)&&!c.contains(e)&&utility.test(identity(c)+' '+normalized((c.innerText||'').slice(0,40)))&&fallbackVisible(c))return true;
      }
      // Only exact homepage anchors, bounded head/tail, after the ordinary
      // utility witnesses. Never classify a generic unlabeled sibling.
      const homes=a.querySelectorAll('a[href="/"],a[href="'+fallbackOrigin+'/"],a[href="'+fallbackOrigin+'"]');
      for(let j=0;j<Math.min(homes.length,8);++j){
        const at=j%2===0?Math.floor(j/2):homes.length-1-Math.floor(j/2);
        if(fallbackHomeLogoUtility(homes[at],e))return true;
      }
      const start=fallbackUtilityCursor.get(a)||0;
      for(let j=0;j<Math.min(controls.length,128);++j){
        const at=(start+j)%controls.length,c=controls[at];if(c===e||e.contains(c)||c.contains(e))continue;
        if(utility.test(identity(c)+' '+normalized((c.innerText||'').slice(0,40)))&&fallbackVisible(c))return true;
      }
      if(controls.length)fallbackUtilityCursor.set(a,(start+Math.min(controls.length,128))%controls.length);
    }
    return false;
  }
  // Paid-header acquisition only: exact visible Subscribe, exact offer
  // destination, independent compact button presentation and public chrome.
  // Ordinary subscription navigation / account or purchase surfaces are vetoes.
  function fallbackPaidPrimary(){
    let parts;try{parts=location.pathname.split('/').filter(Boolean).map(x=>normalized(decodeURIComponent(x)));}catch{return true;}
    if(parts.some(x=>/^(?:subscribe|subscriptions?|subscription cart|membership|account|billing|payment|checkout|cart|pricing|plans?|products?)$/.test(x)))return true;
    const hs=document.getElementsByTagName('h1');
    for(let i=0;i<Math.min(hs.length,6);++i){
      const h=hs.item(i);if(!fallbackVisible(h)||h.closest('header,nav,footer,form'))continue;
      const t=normalized((h.innerText||'').slice(0,120));
      if(/^(?:subscribe(?: now| today)?|subscriptions?|subscription plans?|membership(?: plans?| options)?|pricing|(?:select|choose) (?:your |a |the )?(?:subscription|membership|plan)|manage (?:your )?subscription)$/.test(t))return true;
    }
    return false;
  }
  function fallbackPaidOfferDestination(a,nested){
    if(!a?.matches('a[href]')||a.hasAttribute('download'))return '';
    try{
      const u=new URL(a.href,document.baseURI);
      if(u.protocol!=='https:'||u.username||u.password||
         Array.from(u.searchParams.keys()).some(k=>/^(?:auth|token|login|payment|checkout|verify|access_token)$/i.test(k)))return '';
      const p=decodeURIComponent(u.pathname).replace(/\/$/,'').toLowerCase();
      if(u.origin===fallbackOrigin){
        if(/^\/(?:subscribe|subscription|subscriptions)(?:\/(?:offer|offers|plan|plans))?$/.test(p))return /\/(?:offer|offers|plan|plans)$/.test(p)?'offer':'subscribe';
        if(p==='/account/subscribe/offer')return 'offer';
        if(nested&&p==='/subscription-cart/product')return 'offer';
        return '';
      }
      // Explicit publisher acquisition subdomain, exact nav acquisition leaf.
      // No general account/product/external URL exception.
      const host=location.hostname.toLowerCase();
      if(host.startsWith('www.')&&u.hostname==='subscribe.'+host.slice(4)&&p==='/rr/navsub')return 'offer';
    }catch{}
    return '';
  }
  function fallbackPaidButtonLike(e,a,offer,nested){
    const id=identity(e)+' '+identity(a);
    const name=/(?:^| )(?:subscribe|subscription|subscriptions|subscribbtn|subscribebtn)(?: |$)/.test(id);
    const button=e.matches('button')||/(?:^| )(?:btn|button|cta|pill|subscribbtn|subscribebtn)(?: |$)/.test(id);
    const style=getComputedStyle(e),parent=e.parentElement&&getComputedStyle(e.parentElement);
    const fill=style.backgroundColor!=='rgba(0, 0, 0, 0)'&&style.backgroundColor!=='transparent'&&
      (!parent||style.backgroundColor!==parent.backgroundColor);
    const border=style.borderTopStyle!=='none'&&parseFloat(style.borderTopWidth)>0;
    const rounded=parseFloat(style.borderTopLeftRadius)>=3;
    const accent=fill&&(rounded||button)||border&&rounded&&(button||name);
    // Nested invalid interactive markup is accepted only as one explicitly
    // named subscribe button and its sole exact destination. Never a generic
    // wrapper or detached visual text.
    if(nested)return button&&name;
    return button&&name||accent||offer==='offer'&&button;
  }
  function fallbackPaidOffer(seed){
    if(!seed?.matches('a[href],button'))return null;
    let a=seed,owner=seed,nested=false;
    if(seed.matches('button')){
      if(seed.childElementCount!==1||!seed.firstElementChild.matches('a[href]'))return null;
      a=seed.firstElementChild;owner=seed;nested=true;
    }else if(seed.parentElement?.matches('button')){
      owner=seed.parentElement;
      if(owner.childElementCount!==1||owner.firstElementChild!==seed)return null;
      nested=true;
    }
    const copy=ctaCopy(a)||normalized((a.innerText||a.getAttribute('aria-label')||'').trim());
    if(copy!=='subscribe'||fallbackPaidPrimary()||!fallbackLocal(owner)||!fallbackLocal(a)||
       !fallbackVisible(owner)||!fallbackVisible(a)||!fallbackChrome(owner))return null;
    if(owner.matches('[aria-current],[aria-haspopup],[aria-controls],[aria-expanded],[aria-pressed],[disabled],[hidden],[tabindex],[role="menuitem"],[role="tab"]')||
       a.matches('[aria-current],[aria-haspopup],[aria-controls],[aria-expanded],[aria-pressed],[disabled],[hidden],[tabindex],[role="menuitem"],[role="tab"]'))return null;
    if(owner.closest('form,dialog,footer,[role="menu"],[role="tablist"],[aria-modal="true"]')||
       owner.hasAttribute('form')||/^(?:submit|reset)$/i.test(owner.getAttribute('type')||''))return null;
    if(nested){
      const rows=owner.querySelectorAll(fallbackAction);
      if(rows.length!==1||rows[0]!==a||normalized((owner.innerText||'').trim())!==normalized((a.innerText||'').trim()))return null;
    }else if(owner.querySelector(fallbackAction))return null;
    const r=owner.getBoundingClientRect();
    if(r.width<30||r.width>190||r.height<15||r.height>75||r.top<-8||r.bottom>180)return null;
    const offer=fallbackPaidOfferDestination(a,nested);
    if(!offer||!fallbackPaidButtonLike(owner,a,offer,nested))return null;
    return owner;
  }
  function fallbackCta(e, exact, publicPage) {
    if (!publicPage || !e?.matches(fallbackAction) || !fallbackLocal(e) || !fallbackVisible(e) ||
        !fallbackChrome(e) || e.querySelector(fallbackAction)) return false;
    const r=e.getBoundingClientRect();
    if (r.width>220 || r.height>84 || r.width<16 || r.height<12) return false;
    const raw=(e.innerText||e.getAttribute('aria-label')||'').normalize('NFC').trim();
    const c=ctaCopy(e)||(/^(?:सब्सक्राइब करें|सदस्यता लें)$/.test(raw)?'subscribe':normalized(raw));
    if (!fallbackCopy.test(c)) return false;
    const id=identity(e);
    if (c==='subscribe'||/^(?:go pro|upgrade to pro)/.test(c)) {
      if(fallbackPaidPrimary())return false;
      if (!/(?:^| )(?:subscribe|subscription|pro|premium)(?: |$)/.test(id) && !exact) return false;
      // On a generic page, require explicit independently marketed CTA, not
      // ordinary primary navigation. Exact picker seed still needs own copy.
      if (e.matches('a[href]')) {
        try {
          const u=new URL(e.href,document.baseURI);
          if (u.origin!==fallbackOrigin || /(?:^|\/)(?:account|checkout|payment|billing|login|signin|register|help|support|settings|manage|privacy|terms|contact)(?:\/|$)/i.test(u.pathname))return false;
          if (c==='subscribe' && !/(?:^|\/)(?:subscribe|subscription)(?:\/|$)/i.test(u.pathname) && !exact)return false;
          return exact || fallbackCampaign.test(id) || /(?:^|[?&])(?:utm_[^=]+|ref|source)=/i.test(u.search);
        } catch {return false;}
      }
      return exact || fallbackCampaign.test(id) ||
          (/(?:^| )(?:subscribe|subscription)(?: |$)/.test(id) && /(?:^| )(?:btn primary|subscribe btn|subscription btn)(?: |$)/.test(id));
    }
    if (fallbackAcquisitionPrimary()||appFunctionalSurface(e,null)) return false;
    return appDestination(e) || compactGraphicDestination(e) || (exact && /(?:^| )(?:app install|app download|install app|download app|get app|open app)(?: |$)/.test(id));
  }
  function fallbackAdOwner(seed) {
    // Only terminal, dedicated empty fixed ad reserves. In-flow cleanup is
    // still governed by the existing stronger geometry transaction.
    for (let e=seed,i=0;e&&i<5&&e!==document.body;e=e.parentElement,++i) {
      if (!e.isConnected||e.shadowRoot||touched.has(e)||e.contains(document.activeElement)||e.closest(fallbackBlocked)||e.querySelector(fallbackBlocked+','+fallbackMedia)||accessIdentity.test(identity(e))||e.matches('header,nav,footer,article,main') ||
          e.querySelector(fallbackAction+',img,svg,table,p,h1,h2,h3,[data-src],[data-lazy-src],[loading="lazy"],[data-ad-status="filled"],[data-state="loading"]')) break;
      let ad=fallbackAd.test(identity(e)),terminal=false,scriptOnly=false,bad=false,steps=0;
      const walk=document.createTreeWalker(e,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT);
      while(walk.nextNode()) {
        const n=walk.currentNode;
        if(++steps>40){bad=true;break;}
        if(n.nodeType===3){const t=(n.nodeValue||'').trim();if(t&&!n.parentElement?.matches('script,style')&&!/^advertisement$/i.test(t)){bad=true;break;}}
        else {if(!n.matches('div,aside,section,span,ins,script,style')){bad=true;break;}if(fallbackAd.test(identity(n)))ad=true;if(n.matches('script'))scriptOnly=true;
          if((/^(?:div-gpt-ad|gpt-ad)(?:-|$)/i.test(n.id||'')&&getComputedStyle(n).display==='none')||n.getAttribute('data-ad-status')==='unfilled')terminal=true;}
      }
      const r=e.getBoundingClientRect();
      const position=getComputedStyle(e).position;
      if(!bad&&ad&&fallbackVisible(e)&&r.width>=100&&r.height>=24&&r.height<=180){
        if(position==='fixed')return {owner:e,mode:'f'};
        if(terminal&&document.readyState==='complete'&&['static','relative','sticky'].includes(position))return {owner:e,mode:'c'};
        if(position==='sticky'&&scriptOnly&&document.readyState==='complete'&&/(?:^| )dfp(?: |$)/.test(identity(e)))return {owner:e,mode:'c'};
      }
      if (bad || !e.parentElement || Array.from(e.parentElement.children).filter(n=>!n.matches('script,style')).length!==1) break;
    }
    return null;
  }
  function fallbackSameProductAction(owner) {
    // A floating transaction shortcut can be the primary service itself.
    // Protect matching product-purpose routes without exempting entire
    // financial publishers or articles merely mentioning a product.
    const segments=path=>{try{return path.split('/').filter(Boolean).map(x=>normalized(decodeURIComponent(x)));}catch{return [];}};
    const family=x=>{
      if(/^(?:personal |business |home |education |auto |instant )?loans?$|^mortgages?$/.test(x))return 'loan';
      if(/^(?:credit|debit) cards?$/.test(x))return 'card';
      if(/^(?:insurance|life insurance|health insurance|car insurance)$/.test(x))return 'insurance';
      if(/^(?:trade|trading|brokerage|stock trading|demat|investment account)$/.test(x))return 'trade';
      if(/^(?:gold|digital gold)$/.test(x))return 'gold';
      return '';
    };
    const page=segments(location.pathname);
    if(page.some(x=>/^(?:news|article|articles|story|stories|blog|opinion|insights|editorial)$/.test(x)))return false;
    const families=new Set(page.map(family).filter(Boolean));
    if(!families.size){
      const headings=document.getElementsByTagName('h1');
      for(let i=0;i<Math.min(headings.length,6);++i){
        const h=headings.item(i);if(!fallbackVisible(h)||h.closest('header,nav,footer,form'))continue;
        const t=normalized((h.innerText||'').slice(0,100));
        const f=family(t)||family(t.replace(/^(?:apply for|get|compare) (?:a |your )?/,''));if(f)families.add(f);
      }
    }
    if(!families.size)return false;
    const links=[...(owner.matches('a[href]')?[owner]:[]),...owner.querySelectorAll('a[href]')];
    if(links.length>4)return true;
    for(const a of links){
      try {
        const u=new URL(a.href,document.baseURI);
        if(!/^https?:$/.test(u.protocol))continue;
        const p=segments(u.pathname);
        if(p.some(x=>families.has(family(x)))&&(u.origin===fallbackOrigin&&u.pathname.replace(/\/$/,'')===location.pathname.replace(/\/$/,'')||p.some(x=>/^(?:apply|apply now|application|quote|get quote|trade|buy|invest|open account|check eligibility|purchase|checkout|payment|calculate|calculator)$/.test(x))))return true;
      }catch{}
    }
    return false;
  }
  function fallbackFloat(seed,exact,publicPage) {
    if(!publicPage)return null;
    for(let e=seed,i=0;e&&i<5&&e!==document.body;e=e.parentElement,++i) {
      if (!fallbackLocal(e)||e.matches('header,nav,footer,article,main')||e.querySelector('p,h1,h2,table,nav,header,footer'))break;
      if(getComputedStyle(e).position!=='fixed'||!fallbackVisible(e))continue;
      const r=e.getBoundingClientRect();if(r.width>innerWidth+4||r.height>240||r.height<25||r.width<30)return null;
      const info=inspect(e);if(!info||info.links>1||info.buttons>2||fallbackSameProductAction(e))return null;
      const images=Array.from(e.querySelectorAll('img'));if(images.length>3)return null;
      const copy=normalized(info.text+' '+images.map(n=>[n.alt,n.title].join(' ')).join(' '));
      const id=identity(e);
      if(/(?:download app|install app)/.test(copy)&&fallbackAcquisitionPrimary())return null;
      // Small explicit digital-gold acquisition artwork pair; preserve product route itself.
      let goldArt=false;try{const a=e.matches('a[href]')?e:e.querySelector('a[href]');const u=a&&new URL(a.href,document.baseURI);goldArt=!!u&&u.origin===fallbackOrigin&&/(?:^|\/)digital-gold\/?$/i.test(u.pathname)&&r.width<=110&&r.height<=100&&images.length>=1&&images.length<=2&&images.every(n=>/\bdigital gold\b/i.test((n.alt||'')+' '+(n.title||'')))&&!(info.text||'').trim()&&/(?:^| )(?:loan|gold|promotion|promo)(?: |$)/.test(id);}catch{}
      if(goldArt)return e;
      if ((fallbackCampaign.test(id)||fallbackAd.test(id)||(/(?:^| )(?:loan|gold)(?: |$)/.test(id)&&info.links<=1)) &&
          (/(?:new loan offers|loan offers unlocked|invest in gold|get daily market news|news on whatsapp|start small|download app|install app)/.test(copy)||
           (exact&&fallbackAd.test(id)&&info.links===1&&images.length>0)))return e;
    }
    return null;
  }
  function fallbackGraphicApp(seed) {
    if(!seed?.matches('img[src]')||!fallbackVisible(seed)||!fallbackPageSafe()||fallbackAcquisitionPrimary())return null;
    let name,u;try{u=new URL(seed.src,document.baseURI);name=decodeURIComponent(u.pathname.split('/').pop()).replace(/[+_-]+/g,' ').toLowerCase();}catch{return null;}
    const opaqueMint=fallbackOrigin==='https://www.livemint.com'&&u.origin===fallbackOrigin&&
      u.pathname==='/lm-img/cdp/Storefront_Images/178660303893995.png'&&seed.alt==='Nav5';
    const semanticAlt=/^(?:install|download|get|open) (?:the )?app$/i.test((seed.alt||'').trim())&&
      seed.parentElement?.matches('a[href]')&&externalAppDestination(seed.parentElement)&&!fallbackAcquisitionPrimary();
    if(!opaqueMint&&!semanticAlt&&!/^(?:install|download|get|open) (?:the )?app(?: (?:unselected|selected|icon|button|mobile))*\.(?:svg|png|webp|gif|jpe?g)$/.test(name))return null;
    const action=seed.parentElement;
    if(!action?.matches('a,button,[role="button"]')||action.childElementCount!==1||action.firstElementChild!==seed||
        (action.innerText||'').trim()||!fallbackLocal(action)||appFunctionalSurface(action,null))return null;
    if(action.matches('a[href]')&&!appDestination(action)&&!compactGraphicDestination(action))return null;
    if(semanticAlt){
      const bar=action.parentElement,br=bar?.getBoundingClientRect(),st=bar&&getComputedStyle(bar);
      if(bar&&br&&st&&br.bottom>=innerHeight-85&&br.top>=innerHeight-140&&br.height>24&&br.height<=100&&br.width>=Math.min(innerWidth*.65,220)&&
         ['fixed','sticky','absolute'].includes(st.position)){
        const peers=Array.from(bar.children).filter(c=>c!==action&&fallbackVisible(c)&&(c.matches('a,button,[role="button"],img')||c.querySelector('a,button,[role="button"],img')));
        if(peers.length>=2&&peers.length<=8)return {owner:action,peers};
      }
    }
    let owner=action.parentElement;
    for(let depth=0;owner&&depth<4;owner=owner.parentElement,depth++){
      if(!owner.matches('div,aside,section')||!fallbackLocal(owner)||owner.querySelectorAll('a,button,[role="button"]').length!==1||
         owner.querySelectorAll('img').length!==1||(owner.innerText||'').trim())return null;
      const bar=owner.parentElement;if(!bar)break;
      const r=bar.getBoundingClientRect(),st=getComputedStyle(bar);
      const nearBottom=r.bottom>=innerHeight-85&&r.top>=innerHeight-140&&r.height>24&&r.height<=100&&r.width>=Math.min(innerWidth*.65,220);
      if(nearBottom&&['fixed','sticky','absolute'].includes(st.position)){
        const peers=Array.from(bar.children).filter(c=>c!==owner&&fallbackVisible(c)&&c.querySelector('a,button,[role="button"],img'));
        if(opaqueMint&&(!bar.matches('div.btmMenu')||bar.childElementCount!==5||peers.length<3||peers.length>4||
           owner.id!=='ECH_LM_MWEB_ALL_BUT_ATF5'||!owner.querySelector('div#parentBottomNavigationButton5Of5')||
           !action.matches('a:not([href])')))return null;
        if(peers.length>=2&&peers.length<=8)return {owner,peers};
      }
      if(bar.childElementCount!==1)break;
    }
    return null;
  }
  function fallbackGraphicApply(hit){
    const before=hit.peers.map(e=>({e,r:e.getBoundingClientRect()}));
    fallbackApply(hit.owner,'f');
    const record=marked.get(hit.owner);if(!record)return;
    requestAnimationFrame(()=>{
      if(marked.get(hit.owner)!==record)return;
      if(before.some(({e,r})=>!fallbackVisible(e)||Math.abs(e.getBoundingClientRect().height-r.height)>1)){
        restore(hit.owner);fallbackApplied.delete(hit.owner);fallbackPrune();
      }
    });
  }
  function fallbackNewsletterImage(e) {
    if(!e?.matches('a[href]')||!fallbackLocal(e)||!fallbackVisible(e)||!fallbackChrome(e)||
       e.childElementCount!==1||!e.firstElementChild.matches('img')||(e.innerText||'').trim())return false;
    const image=e.firstElementChild,r=e.getBoundingClientRect();
    if(!/^(?:subscribe (?:to )?(?:our )?newsletter|newsletter signup|sign up (?:for )?(?:our )?newsletter)$/i.test((image.alt||'').trim())||r.width<35||r.width>220||r.height<16||r.height>85)return false;
    try{const u=new URL(e.href,document.baseURI);return u.origin===fallbackOrigin&&/\/(?:subscribe-newsletter|newsletter-signup|newsletter\/subscribe)\/?$/i.test(u.pathname)&&!u.username&&!u.password;}catch{return false;}
  }
  function fallbackOpaqueApp(e) {
    // A recorded, opaque acquisition art link may lack an accessible name.
    // No generic admission from a deeplink host alone.
    if(fallbackOrigin!=='https://www.ndtv.com'||!e?.matches('a.crs-stk[href]')||!fallbackLocal(e)||
       !fallbackVisible(e)||!fallbackChrome(e)||fallbackAcquisitionPrimary()||appFunctionalSurface(e,null)||e.childElementCount!==1||
       !e.firstElementChild.matches('svg')||e.querySelector('title,desc,a,button')||(e.innerText||'').trim())return false;
    const r=e.getBoundingClientRect();if(r.width<55||r.width>130||r.height<22||r.height>65||r.top<-8||r.bottom>110)return false;
    try{const u=new URL(e.href,document.baseURI);return u.protocol==='https:'&&u.hostname==='ndtv.sng.link'&&u.pathname.startsWith('/E2bsqi/');}catch{return false;}
  }
  // Independently witnessed app/channel acquisition owners. Positive local
  // intent plus destination and geometry; no generic text-only or modal hide.
  function fallbackAcquisitionPrimary(){
    let parts;try{parts=location.pathname.split('/').filter(Boolean).map(x=>normalized(decodeURIComponent(x)));}catch{return true;}
    if(parts.some(x=>/^(?:app|apps|app store|mobile app|install app|download app|get app|open app|app install|app download|app onboarding|channel|channels)$/.test(x)))return true;
    if(/^(?:www\.)?whatsapp\.com$/i.test(location.hostname))return true;
    const hs=document.getElementsByTagName('h1');
    for(let i=0;i<Math.min(hs.length,6);++i){
      const h=hs.item(i);if(!fallbackVisible(h)||h.closest('header,nav,footer,form'))continue;
      if(/^(?:download|install|get|open) (?:the |our )?(?:[a-z0-9]+ ){0,4}app(?: now)?$/.test(normalized((h.innerText||'').slice(0,100))))return true;
    }
    return false;
  }
  function fallbackAppCampaignLink(a){
    if(!a?.matches('a[href]')||appFunctionalURL(a))return false;
    if(appDestination(a)||compactGraphicDestination(a))return true;
    try{
      const u=new URL(a.href,document.baseURI),host=location.hostname.toLowerCase();
      // A known acquisition-specific leaf, also supported on a same-brand
      // subdomain of the ordinary www site; never arbitrary external URLs.
      const base=host.startsWith('www.')?host.slice(4):host;
      const sameBrand=u.origin===fallbackOrigin||host.startsWith('www.')&&
        u.hostname!==base&&u.hostname.endsWith('.'+base);
      return u.protocol==='https:'&&sameBrand&&!u.username&&!u.password&&
        /\/(?:get-app-header|install-app-header|download-app-header)\/?$/i.test(u.pathname)&&
        !Array.from(u.searchParams.keys()).some(k=>/^(?:auth|token|login|payment|checkout|verify|access_token)$/i.test(k));
    }catch{return false;}
  }
  function fallbackExactAppAction(a){
    const raw=(a?.getAttribute('aria-label')||'').trim();
    const c=ctaCopy(a)||normalized(raw);
    return /^(?:get (?:the )?apps?|install (?:our )?app|download (?:the )?app|open (?:the )?app|read (?:in|on) (?:the )?app|watch on (?:the )?app)$/.test(c);
  }
  function fallbackCompactAppPromo(e){
    if(!e?.matches('a[href]')||!fallbackAppCampaignLink(e)||!fallbackExactAppAction(e)||
       !fallbackLocal(e)||!fallbackVisible(e)||fallbackAcquisitionPrimary()||appFunctionalSurface(e,null)||
       e.querySelector(fallbackAction))return null;
    const r=e.getBoundingClientRect();if(r.width<24||r.width>220||r.height<12||r.height>84||r.top<-8||r.bottom>180)return null;
    if(fallbackChrome(e))return e;
    // Actual isolated top strip: explicit app link + own download icon,
    // sole local action, and rendered compact fixed/sticky chrome. Do not
    // require unrelated search/logo to be inside that separate app strip.
    if(!externalAppDestination(e)||e.querySelectorAll('img').length!==1||
       !e.parentElement||e.parentElement.childElementCount!==1)return null;
    const img=e.querySelector('img');
    if(!/^(?:download icon|download app|app download|install app|app icon)$/i.test((img.alt||img.title||'').trim()))return null;
    for(let a=e.parentElement,i=0;a&&a!==document.body&&i<5;a=a.parentElement,++i){
      const b=a.getBoundingClientRect(),p=getComputedStyle(a).position;
      if(['fixed','sticky'].includes(p)&&b.width>=Math.min(innerWidth*.65,220)&&b.height>=20&&b.height<=80&&b.top>=-8&&b.bottom<=160)return e;
    }
    return null;
  }
  const fallbackAppOwnerId=/(?:^| )(?:app (?:download|install|promotion|promo|sticky popup|banner)|(?:download|install) app (?:banner|strip)|top download banner|push to app strip)(?: |$)/;
  function fallbackAppOwnerEvidence(e){
    return e?.matches('div,section,aside')&&
      (/^app download banner$/i.test((e.getAttribute('aria-label')||'').trim())||fallbackAppOwnerId.test(identity(e)));
  }
  function fallbackOwnDismiss(e){
    if(!e?.matches('button,[role="button"],a[href="#"]'))return false;
    const r=e.getBoundingClientRect(),copy=normalized((e.innerText||e.getAttribute('aria-label')||'').trim());
    return r.width<=56&&r.height<=56&&
      (/^(?:x|close|dismiss|not now|no thanks|maybe later)$/.test(copy)||
       /(?:^| )(?:close|dismiss)(?: |$)/.test(identity(e)));
  }
  function fallbackAppGroup(seed){
    for(let e=seed,i=0;e&&e!==document.body&&i<5;e=e.parentElement,++i){
      if(!fallbackAppOwnerEvidence(e))continue;
      if(!fallbackLocal(e)||!fallbackVisible(e)||fallbackAcquisitionPrimary()||appFunctionalSurface(e,null)||
         e.matches('header,nav,footer,article,main')||e.querySelector('header,nav,footer,article,main,table,h1,form,input,video,audio,iframe'))return null;
      const r=e.getBoundingClientRect(),p=getComputedStyle(e).position;
      const popup=p==='fixed'&&r.height>140;
      if(r.width<100||r.width>innerWidth+4||r.height<24||
         (popup?r.height>Math.min(420,innerHeight*.65):r.height>140))return null;
      if(!popup&&(r.width<Math.min(innerWidth*.65,220)||r.top<-8||r.bottom>260))return null;
      const info=inspect(e);if(!info||info.text.length>240||info.links>3||info.buttons>2)return null;
      const actions=Array.from(e.querySelectorAll(fallbackAction));
      if(actions.length<1||actions.length>4||actions.some(a=>actions.some(b=>a!==b&&a.contains(b))))return null;
      const dismiss=actions.filter(fallbackOwnDismiss),acq=actions.filter(a=>!dismiss.includes(a));
      const explicitBanner=/^app download banner$/i.test((e.getAttribute('aria-label')||'').trim())&&fallbackAppOwnerId.test(identity(e));
      const selfFragment=a=>{try{const u=new URL(a.href,document.baseURI);return a.matches('a[href="#"]')&&
        u.origin===fallbackOrigin&&u.pathname===location.pathname&&fallbackAppOwnerId.test(identity(a));}catch{return false;}};
      const appBrandIcon=a=>!fallbackExactAppAction(a)&&a.childElementCount===1&&
        !a.querySelector(fallbackAction)&&!(a.innerText||'').trim()&&
        /^(?:[a-z0-9]+ ){1,5}app$/.test(normalized(a.getAttribute('aria-label')||''));
      // Explicit owner with precisely two independently authored app-only
      // fragments: localized install CTA and its named app-brand icon.
      // Neither arbitrary self-links nor a third/mixed action is permitted.
      const dualSelf=!popup&&explicitBanner&&acq.length===2&&acq.every(selfFragment)&&
        acq.filter(fallbackExactAppAction).length===1&&acq.filter(appBrandIcon).length===1;
      if(!acq.length||dismiss.length>1||(!popup&&acq.length!==1&&!dualSelf)||popup&&!dismiss.length&&!info.dismiss)return null;
      const copy=normalized((info.text||'')+' '+(e.getAttribute('aria-label')||''));
      const appCopy=/(?:^| )(?:download|install|get|open) (?:the |our )?(?:[a-z0-9]+ ){0,2}app(?: |$)/.test(copy)||acq.some(fallbackExactAppAction);
      if(!appCopy&&!explicitBanner)return null;
      // Self-route is exceptional only for an explicitly labeled app-banner
      // owner with a sole exact accessible app action. No generic self link.
      const selfExplicit=a=>{try{const u=new URL(a.href,document.baseURI);return explicitBanner&&acq.length===1&&
        fallbackExactAppAction(a)&&a.matches('a[href]')&&u.origin===fallbackOrigin&&u.pathname===location.pathname;}catch{return false;}};
      if(!dualSelf&&!acq.every(a=>fallbackAppCampaignLink(a)||selfExplicit(a)))return null;
      if(popup&&!acq.some(externalAppDestination))return null;
      return {owner:e,mode:p==='fixed'?'f':'c'};
    }
    return null;
  }
  function fallbackChannelLink(a){
    if(!a?.matches('a[href]'))return false;
    try{const u=new URL(a.href,document.baseURI);return u.protocol==='https:'&&!u.username&&!u.password&&
      /^(?:www\.)?whatsapp\.com$/i.test(u.hostname)&&/^\/channel\/[A-Za-z0-9_-]{6,}\/?$/.test(u.pathname);}catch{return false;}
  }
  function fallbackChannelPromo(seed){
    const a=seed?.matches('a[href]')?seed:seed?.closest('a[href]');
    // Compact publisher channel acquisition is distinct from ordinary social
    // sharing, contact and in-article cited links.
    if(a&&fallbackChannelLink(a)&&fallbackLocal(a)&&fallbackVisible(a)&&!fallbackAcquisitionPrimary()){
      const r=a.getBoundingClientRect(),copy=normalized((a.innerText||a.getAttribute('aria-label')||'').trim());
      if(/^(?:channel|join (?:our )?whats ?app channel|follow (?:our )?whats ?app channel)$/.test(copy)&&
         r.width>=24&&r.width<=180&&r.height>=12&&r.height<=80&&r.top>=-8&&r.bottom<=180&&fallbackChrome(a))
        return {owner:a,mode:'a'};
    }
    for(let e=seed,i=0;e&&e!==document.body&&i<4;e=e.parentElement,++i){
      if(!e.matches('div,section,aside')||!/(?:^| )(?:promo|promotion|prmo|channel|follow)(?: |$)/.test(identity(e)))continue;
      if(!fallbackVisible(e))continue;
      const r=e.getBoundingClientRect();if(r.width<100||r.height<20||r.height>140||e.childElementCount>8)continue;
      if(!e.querySelector('a[href*="whatsapp.com/channel/" i]'))continue;
      if(!fallbackLocal(e)||fallbackAcquisitionPrimary()||e.querySelector('header,nav,footer,article,main,table,h1,form,input,video,audio,iframe'))return null;
      const info=inspect(e),actions=Array.from(e.querySelectorAll(fallbackAction));
      if(!info||info.text.length>180||actions.length!==1||!fallbackChannelLink(actions[0])||
         !/(?:^| )(?:join|follow) (?:our |the )?whats ?app channel(?: |$)/.test(normalized(info.text)))return null;
      return {owner:e,mode:getComputedStyle(e).position==='fixed'?'f':'c'};
    }
    return null;
  }
  function fallbackNotice(seed) {
    // Optional passive solicitation only, never browser permission interaction.
    if(!fallbackLocal(seed)||!fallbackVisible(seed)||getComputedStyle(seed).position!=='fixed'||
       seed.querySelector(fallbackAction+','+fallbackMedia)||seed.matches(fallbackAction))return false;
    const r=seed.getBoundingClientRect(),label=normalized(seed.getAttribute('aria-label')||seed.innerText||'');
    if(r.width<24||r.width>100||r.height<24||r.height>100)return false;
    if(/^(?:enable notifications|get news updates|turn on notifications)$/.test(label))return true;
    // Observed OneIndia mobile-only passive, unlabeled bell. Preserve its
    // ordinary header notification control and any active/preferences state.
    if(!seed.matches('div.sticky-notification')||
       seed.childElementCount!==1||!seed.firstElementChild.matches('span')||label||
       seed.hasAttribute('role')||seed.hasAttribute('tabindex')||seed.hasAttribute('aria-pressed')||!/(?:^| )(?:notf|notification|bell)(?: |$)/.test(identity(seed.firstElementChild)))return false;
    return true; // visual passive widget only; no browser permission API action
  }
  // Separate, bounded interaction-aware lane (held experimental V11).
  // Existing legacy userClick remains unchanged.
  let fallbackLifecycleStopped=false, fallbackLastInteraction=-Infinity, fallbackIntentNodes=[], fallbackIntentIds=[];
  function fallbackRecentlyInteracted(){return performance.now()-fallbackLastInteraction<1200;}
  function fallbackIntentProtect(e){
    if(!e||touched.has(e)||e.contains(document.activeElement))return true;
    for(const target of fallbackIntentNodes)if(target.isConnected&&(e.contains(target)||target.contains(e)))return true;
    for(const id of fallbackIntentIds){
      const target=document.getElementById(id);if(target&&(e.contains(target)||target.contains(e)))return true;
    }
    return false;
  }
  function fallbackTrackInteraction(ev){
    if(fallbackLifecycleStopped||!ev.isTrusted)return;
    fallbackLastInteraction=performance.now();
    const node=ev.target instanceof Element?ev.target:null;
    const fallbackIntent=node?.closest('a,button,[role="button"],[aria-controls],[data-target]')||null;
    if(fallbackIntent){
      fallbackIntentNodes=fallbackIntentNodes.filter(e=>e.isConnected&&e!==fallbackIntent);
      fallbackIntentNodes.push(fallbackIntent);
      if(fallbackIntentNodes.length>8)fallbackIntentNodes.shift();
      const values=[(fallbackIntent.getAttribute('aria-controls')||'').split(/\s+/),[fallbackIntent.getAttribute('data-target')||'',fallbackIntent.getAttribute('href')||'']].flat();
      for(const value of values){
        const id=value.startsWith('#')?value.slice(1):value;
        if(/^[A-Za-z_][A-Za-z0-9_-]{0,80}$/.test(id)&&!fallbackIntentIds.includes(id)){fallbackIntentIds.push(id);if(fallbackIntentIds.length>8)fallbackIntentIds.shift();}
      }
    }
  }
  for(const type of ['pointerdown','click','keydown'])document.addEventListener(type,fallbackTrackInteraction,{capture:true,passive:true});
  let fallbackRoute=location.href, fallbackRevoker=null;
  function fallbackRestoreOwned() {
    for(const [e,record] of fallbackApplied)if(marked.get(e)===record)restore(e);
    fallbackApplied.clear();
    fallbackRevoker?.disconnect();fallbackRevoker=null;
  }
  function fallbackPrune() {
    for(const [e,record] of fallbackApplied)if(marked.get(e)!==record)fallbackApplied.delete(e);
    if(!fallbackApplied.size){fallbackRevoker?.disconnect();fallbackRevoker=null;}
  }
  function fallbackRestoreLegacyPurpose(access=null){
    if(!Array.from(marked.values()).some(r=>r.legacyApp||r.legacyPaid))return;
    if(access===null)access=fallbackGuard();
    const app=access||fallbackAcquisitionPrimary(),paid=access||fallbackPaidPrimary();
    if(!app&&!paid)return;
    for(const [e,r] of Array.from(marked.entries()))
      if(app&&r.legacyApp||paid&&r.legacyPaid)restore(e);
  }
  function fallbackRevalidate() {
    if(location.href!==fallbackRoute){
      fallbackRoute=location.href;fallbackRestoreOwned();
      fallbackRestoreLegacyPurpose();return;
    }
    fallbackPrune();
    if(fallbackApplied.size){
      const access=fallbackGuard();
      if(access||!fallbackPageSafe()){fallbackRestoreOwned();fallbackRestoreLegacyPurpose(access);}
    }
  }
  function fallbackWatch() {
    if(fallbackRevoker||!fallbackApplied.size)return;
    fallbackRevoker=new MutationObserver(records=>{
      fallbackPrune();if(!fallbackApplied.size)return;
      if(location.href!==fallbackRoute){fallbackRevalidate();return;}
      if(records.length>64){fallbackRevalidate();return;}
      for(const row of records){
        if(row.type==='attributes'){
          const e=row.target;
          if(e===document.body||e===document.documentElement||e.matches?.(fallbackGateSelector)||e.querySelector?.(fallbackGateSelector)){fallbackRevalidate();return;}
        }else{
          if(row.addedNodes.length>32){fallbackRevalidate();return;}
          for(const e of row.addedNodes)if(e instanceof Element&&(e.matches(fallbackGateSelector)||e.querySelector(fallbackGateSelector))){fallbackRevalidate();return;}
        }
      }
    });
    fallbackRevoker.observe(document,{childList:true,subtree:true,attributes:true,attributeFilter:['class','style','hidden','aria-modal','data-paywall','inert','aria-hidden']});
  }
  window.addEventListener('popstate',fallbackRevalidate);
  window.addEventListener('hashchange',fallbackRevalidate);
  window.addEventListener('pageshow',fallbackRevalidate);
  try{window.navigation?.addEventListener('currententrychange',fallbackRevalidate);}catch{}
  function fallbackFlowAnchor(e) {
    for(let n=e,i=0;n&&n!==document.body&&i<4;n=n.parentElement,++i){
      const prev=n.previousElementSibling;
      if(!prev||!fallbackVisible(prev))continue;
      const r=prev.getBoundingClientRect();
      if(r.bottom>0&&r.top<innerHeight&&r.width>0&&(prev.innerText||'').trim().length>=12)return {e:prev,r};
    }
    return null;
  }
  function fallbackApply(e,mode) {
    if(!e||fallbackIntentProtect(e)||marked.has(e)||e.hasAttribute(marker)||
       (mode==='a'?!e.matches(fallbackAction):!e.matches('div,aside,section,footer,a[href]')))return;
    const prior=fallbackOwn.get(e)||0;
    if(visited.has(e)){if(prior!==1||fallbackIntentProtect(e))return;visited.delete(e);}
    if(prior>=2)return;
    const anchor=mode==='c'?fallbackFlowAnchor(e):null;
    if(mode==='c'&&!anchor&&scrollY>0)return;
    armGuard();mark(e,mode,'shipped-fallback');
    if(!marked.has(e))return;
    const record=marked.get(e);
    if(getComputedStyle(e).display!=='none'||e.getBoundingClientRect().height!==0){restore(e);return;}
    fallbackOwn.set(e,prior+1);fallbackApplied.set(e,record);fallbackWatch();
    if(mode==='c'&&anchor)requestAnimationFrame(()=>{
      if(marked.get(e)!==record)return;
      const r=anchor.e.getBoundingClientRect();
      if(!anchor.e.isConnected||Math.abs(r.x-anchor.r.x)>1||Math.abs(r.y-anchor.r.y)>1||Math.abs(r.width-anchor.r.width)>1||Math.abs(r.height-anchor.r.height)>1){restore(e);fallbackApplied.delete(e);fallbackPrune();}
    });
  }
  let fallbackScans=0, fallbackMutationScans=0, fallbackTimer=0, fallbackObserver=null;
  // Category priority and forward progress, independent of document type.
  // Resume the same lane after a budget yield; never replay a fixed prefix.
  const fallbackLanes=[
    'a[class*="pro_promotion" i],a[class*="go-pro" i],a[href*="/subscribe" i],button[class*="subscribe" i],button[class*="subscription" i],a[aria-label*="app" i],button[aria-label*="app" i],a[href*="play.google.com/store/apps/details" i],a[href*="apps.apple.com/" i],a[href^="market:" i],a[href^="intent:" i],a[href*="onelink.me" i],a[href*="sng.link" i],a[href*="page.link" i],a[href*="/get-app" i],a[href*="/download-app" i],a[href*="/install-app" i],a[href*="/promo" i],a[href*="subscribe-newsletter" i],a[href*="newsletter-signup" i],a[href*="newsletter/subscribe" i],img[src*="install+app" i],img[src*="install-app" i],img[src*="install_app" i],img[src*="install%20app" i],img[src*="download+app" i],img[src*="get+app" i]',
    '[id*="sticky" i][id*="dfp" i],[class*="sticky" i][class*="dfp" i],[id*="sticky" i][id*="ad" i],[class*="sticky-ad" i],[class*="ads-div" i],[id^="div-gpt-ad-" i],[class*="ad-slot" i]',
    '[id*="adImage" i],[class*="floating-promo" i],[class*="promo-badge" i],[id*="loan-offer" i],[class*="loan-offer" i],[class*="slideshow" i],[class*="instant" i][class*="loan" i],[aria-label="Enable notifications" i],[aria-label="Get news updates" i],[aria-label="Turn on notifications" i],.sticky-notification',
    '[id*="subscribe" i],[class*="subscribe" i],[id*="subscription" i],[class*="subscription" i],[class*="loan" i]'
  ];
  // Independent high-specificity acquisition discovery lanes. The ordinary
  // large combined selector lane is DOM ordered, not selector-list ordered.
  // A hidden desktop/navigation prefix must not starve a rendered mobile
  // paid promo before the original 16ms budget ends. No classifier exemption.
  const fallbackPaidPriority=[
    'a[class*="pro_promotion" i],a[class*="pro-promotion" i],a[class*="go-pro" i],a[class*="go_pro" i],button[class*="go-pro" i],button[class*="pro_promotion" i],a[class*="upgrade" i][class*="promo" i]',
    'a[href*="/subscribe" i][href*="ref=" i],a[href*="/subscription" i][href*="ref=" i],a[href*="/subscribe" i][href*="utm_" i],a[href*="/subscription" i][href*="utm_" i],button[class*="subscribe" i][class*="promo" i],a[href="/subscribe" i],a[href="/subscribe/" i],a[href="/subscription" i],a[href="/subscription/" i],a[href="/subscriptions" i],a[href="/subscriptions/" i],a[href$="/subscription/" i][class*="subscrib" i],a[href$="/subscribe/" i][class*="subscrib" i],a[href$="/subscriptions" i][class*="subscrib" i],a[href*="/account/subscribe/offer" i],a[href*="/subscription-cart/product" i],a[href*="/subscribe/plan" i],a[href*="/subscribe/offer" i],a[href*="/subscription/plan" i],a[href*="/subscription/offer" i],button[class*="subscrib" i],a[href*="subscribe." i][href*="/rr/navsub" i]',
    'a[href*="/get-app-header" i],a[href*="/install-app-header" i],a[href*="/download-app-header" i],a[href*=".page.link/" i],a[href*="whatsapp.com/channel/" i],img[alt="Install App" i],img[alt="Download App" i],img[alt="Get App" i],img[src*="/lm-img/cdp/Storefront_Images/178660303893995.png"]',
    '[aria-label="App download banner" i],[id*="appStickyPopup" i],[class*="appStickyPopup" i],[class*="pushToAppStrip" i],[class*="cmp-premium-prmo" i]'
  ];
  const fallbackPaidCursor=new Array(fallbackPaidPriority.length).fill(0);
  function fallbackPriorityVisibility(e){
    if(!e?.isConnected)return 0;
    const s=getComputedStyle(e),r=e.getBoundingClientRect();
    if(s.display==='none'||s.visibility!=='visible'||r.width<=0||r.height<=0)return 0;
    return r.right>0&&r.left<innerWidth&&r.bottom>0&&r.top<innerHeight?2:1;
  }
  function fallbackPaidVisibleLanes(){
    return fallbackPaidPriority.map((q,i)=>{
      const rows=document.querySelectorAll(q),out=[],seen=new Set();
      if(!rows.length)return out;
      const start=fallbackPaidCursor[i]%rows.length,cap=Math.min(rows.length,10);
      let first=-1,offscreen=null;
      // Advance past the FIRST actually offered onscreen candidate, not a
      // fixed modulo stride. Previously length2/5/10 and offscreen head/tail
      // duplicates could starve the visible middle CTA forever.
      for(let j=0;j<cap&&out.length<2;++j){
        const at=(start+j)%rows.length;seen.add(at);
        const e=rows[at],v=fallbackPriorityVisibility(e);
        if(v===1){if(!offscreen)offscreen=e;continue;}
        if(v!==2)continue;
        if(first<0)first=at;
        out.push(e);
      }
      fallbackPaidCursor[i]=(first>=0?first+1:start+cap)%rows.length;
      // Preserve a small head/tail opportunity when the forward window is
      // entirely hidden, without converting the cursor back to a fixed prefix.
      if(!out.length)for(const at of [0,rows.length-1]){
        if(seen.has(at))continue;seen.add(at);
        const e=rows[at],v=fallbackPriorityVisibility(e);
        if(v===2)out.push(e);else if(v===1&&!offscreen)offscreen=e;
      }
      // Retain original bounded non-viewport admission when no onscreen role
      // candidate was found. Subsequent scroll/addition processing is unchanged.
      if(!out.length&&offscreen)out.push(offscreen);
      return out;
    });
  }
  function fallbackPaidPass(){
    const begin=performance.now(),lanes=fallbackPaidVisibleLanes(),seen=new Set();
    // One rendered candidate per role has an independent slot before broad
    // document queries consume the ordinary budget. At most four role checks and two extras.
    for(const rows of lanes){
      const e=rows[0];if(e&&!seen.has(e)){seen.add(e);fallbackConsider(e,false);}
    }
    let extra=0;
    if(performance.now()-begin<5)for(const rows of lanes){
      const e=rows[1];if(e&&!seen.has(e)){seen.add(e);fallbackConsider(e,false);}
      if(++extra>=2||performance.now()-begin>=5)break;
    }
    return seen;
  }
  const fallbackCursors=[0,0,0,0,0];
  let fallbackLaneStart=0;
  function fallbackConsider(seed,exact) {
    if(!seed?.isConnected||marked.has(seed)||fallbackIntentProtect(seed))return;
    if(visited.has(seed)&&!fallbackOwn.has(seed))return;
    const graphic=fallbackGraphicApp(seed);if(graphic){fallbackGraphicApply(graphic);return;}
    const compact=fallbackCompactAppPromo(seed);if(compact){fallbackApply(compact,'a');return;}
    const appGroup=fallbackAppGroup(seed);if(appGroup){fallbackApply(appGroup.owner,appGroup.mode);return;}
    const channel=fallbackChannelPromo(seed);if(channel){fallbackApply(channel.owner,channel.mode);return;}
    const paid=fallbackPaidOffer(seed);if(paid){fallbackApply(paid,'a');return;}
    const ad=fallbackAdOwner(seed);if(ad){fallbackApply(ad.owner,ad.mode);return;}
    const action=seed.matches(fallbackAction)?seed:seed.closest(fallbackAction);
    if(action&&(fallbackOpaqueApp(action)||fallbackNewsletterImage(action))){fallbackApply(action,'a');return;}
    if(action&&fallbackCta(action,exact,true)){fallbackApply(action,'a');return;}
    if(exact&&seed.childElementCount<=3){const actions=seed.querySelectorAll(fallbackAction);if(actions.length===1&&fallbackCta(actions[0],true,true)){fallbackApply(actions[0],'a');return;}}
    if(fallbackNotice(seed)){fallbackApply(seed,'f');return;}
    const promo=fallbackFloat(seed,exact,true);if(promo)fallbackApply(promo,'f');
  }
  function fallbackScan() {
    fallbackTimer=0;
    if(fallbackLifecycleStopped)return;
    fallbackRevalidate();
    if(++fallbackScans>10||performance.now()>fallbackDeadline||fallbackRecentlyInteracted()||fallbackGuard()||!fallbackPageSafe())return;
    const prioritySeen=fallbackPaidPass();
    const begin=performance.now(), lanes=fallbackLanes.map(q=>document.querySelectorAll(q));
    const exact=[];
    for (const selector of shippedFallbacks[fallbackOrigin]||[]) {
      try {const rows=document.querySelectorAll(selector);if(rows.length===1)exact.push(rows[0]);} catch {}
    }
    lanes.push(exact);const exactSet=new Set(exact);
    const count=lanes.length, seen=new Set(prioritySeen),steps=[0,0,0,0,0];let done=0;
    while(done<48){
      let advanced=false;
      for(let j=0;j<count;j++){
        const i=(fallbackLaneStart+j)%count,rows=lanes[i];
        if(!rows.length||steps[i]>=Math.min(rows.length,16))continue;
        const index=fallbackCursors[i]%rows.length, e=rows[index];
        fallbackCursors[i]=(index+1)%rows.length;steps[i]++;advanced=true;
        if(!seen.has(e)){seen.add(e);fallbackConsider(e,exactSet.has(e));done++;}
      }
      fallbackLaneStart=(fallbackLaneStart+1)%count;
      if(!advanced||done>=48||performance.now()-begin>16)break;
    }
  }
  function fallbackSchedule(){
    if(fallbackLifecycleStopped||fallbackTimer||fallbackMutationScans>=4||fallbackRecentlyInteracted()||performance.now()>fallbackDeadline)return;
    ++fallbackMutationScans;fallbackTimer=setTimeout(fallbackScan,200);
  }
  for(const delay of [400,1800,4500,9000,15000])setTimeout(fallbackScan,delay);
  fallbackObserver=new MutationObserver(rows=>{if(rows.some(r=>r.addedNodes.length))fallbackSchedule();});
  fallbackObserver.observe(document,{childList:true,subtree:true});
  setTimeout(()=>{fallbackObserver.disconnect();if(fallbackTimer)clearTimeout(fallbackTimer);},20000);
  // V12 lifetime lane. No whole-document scan or descendant selector query
  // is performed by discovery. Mutation intake and zero-result slices spend
  // credits too; direct semantic candidates have their own qualification budget.
  const fallbackLateSelector=[...fallbackLanes,...fallbackPaidPriority].join(',');
  const fallbackLateRoots=[], fallbackLateQueue=new Set();
  const fallbackLateQueuedRoots=new WeakSet(),fallbackLateSeen=new WeakMap();
  let fallbackLateObserver=null,fallbackLateTimer=0,fallbackLateRoute=location.href;
  let fallbackLateWindow=performance.now(),fallbackLateNextIntake=0;
  const fallbackLateStart=fallbackLateWindow+1000;
  let fallbackLateIntakes=0,fallbackLateProbes=0,fallbackLateSlices=0,fallbackLateChecks=0;
  const fallbackLateStats={intakes:0,probes:0,slices:0,nodes:0,checks:0,callbacks:0,matched:0,dropped:0,
                           maxIntakeMs:0,maxDiscoveryMs:0,maxCheckMs:0};
  function fallbackLateRefill(){
    const now=performance.now();
    if(now-fallbackLateWindow>=60000){
      fallbackLateWindow=now;fallbackLateIntakes=0;fallbackLateProbes=0;fallbackLateSlices=0;fallbackLateChecks=0;
    }
  }
  function fallbackLateCanIntake(){
    return fallbackLateIntakes<24&&fallbackLateStats.intakes<192;
  }
  function fallbackLateCanProbe(){
    return fallbackLateProbes<60&&fallbackLateStats.probes<360;
  }
  function fallbackLateCanDiscover(){
    return fallbackLateSlices<8&&fallbackLateStats.slices<96;
  }
  function fallbackLateCanCheck(){
    return fallbackLateChecks<24&&fallbackLateStats.checks<128;
  }
  function fallbackLateClearRoots(){
    for(const job of fallbackLateRoots)fallbackLateQueuedRoots.delete(job.root);
    fallbackLateRoots.length=0;
  }
  function fallbackLateClear(){
    fallbackLateClearRoots();fallbackLateQueue.clear();
  }
  function fallbackLateSyncRoute(){
    if(location.href===fallbackLateRoute)return false;
    fallbackLateRoute=location.href;
    fallbackLateClear();
    fallbackIntentNodes=[];fallbackIntentIds=[];
    fallbackRevalidate();
    return true;
  }
  function fallbackLateOffer(e,changed=false){
    if(!(e instanceof Element)||!e.isConnected||fallbackLateQueue.size>=24||
       !fallbackLateCanCheck()||!e.matches(fallbackLateSelector)||fallbackIntentProtect(e))return;
    if(visited.has(e)&&!fallbackOwn.has(e))return;
    const now=performance.now(),last=fallbackLateSeen.get(e);
    if(last!==undefined&&now-last<(changed?300:1000))return;
    fallbackLateSeen.set(e,now);fallbackLateQueue.add(e);++fallbackLateStats.matched;
  }
  function fallbackLatePushRoot(e){
    if(!(e instanceof Element)||!e.isConnected)return;
    // Direct exact semantic hints do not depend on the subtree discovery quota.
    for(let a=e,i=0;a&&a!==document.body&&a!==document.documentElement&&i<4;a=a.parentElement,++i)
      fallbackLateOffer(a);
    if(!fallbackLateCanDiscover()||fallbackLateRoots.length>=12||
       fallbackLateQueuedRoots.has(e)||!e.firstChild)return;
    fallbackLateQueuedRoots.add(e);fallbackLateRoots.push({root:e,walker:null,count:0});
  }
  function fallbackLateDiscover(){
    if(!fallbackLateRoots.length||!fallbackLateCanDiscover())return;
    ++fallbackLateSlices;++fallbackLateStats.slices;
    const begin=performance.now();let nodes=0;
    // Every traversed node (including text/comment) spends a credit, unlike
    // querySelectorAll with an ineffective result-count limit. Rotate roots.
    while(fallbackLateRoots.length&&nodes<128&&performance.now()-begin<6&&fallbackLateQueue.size<24){
      const job=fallbackLateRoots.shift(),root=job.root;
      if(!root.isConnected){fallbackLateQueuedRoots.delete(root);continue;}
      if(!job.walker)job.walker=document.createTreeWalker(root,NodeFilter.SHOW_ALL);
      if(!root.contains(job.walker.currentNode)){fallbackLateQueuedRoots.delete(root);continue;}
      let n=null,step=0;
      while(step<16&&nodes<128&&job.count<256&&performance.now()-begin<6&&fallbackLateQueue.size<24){
        n=job.walker.nextNode();if(!n)break;
        ++step;++nodes;++job.count;++fallbackLateStats.nodes;
        if(n instanceof Element)fallbackLateOffer(n);
      }
      if(n&&job.count<256)fallbackLateRoots.push(job);
      else fallbackLateQueuedRoots.delete(root);
    }
    fallbackLateStats.maxDiscoveryMs=Math.max(fallbackLateStats.maxDiscoveryMs,performance.now()-begin);
    if(!fallbackLateCanDiscover())fallbackLateClearRoots();
  }
  function fallbackLateSmall(e){
    // Do not hand enormous class-matching wrappers to local owner predicates.
    const walk=document.createTreeWalker(e,NodeFilter.SHOW_ALL);let count=0;
    while(walk.nextNode())if(++count>120)return false;
    return true;
  }
  function fallbackLateSchedule(){
    fallbackLateRefill();
    if(fallbackLifecycleStopped||fallbackLateTimer||document.hidden||
       (!fallbackLateQueue.size&&!fallbackLateRoots.length))return;
    if(!fallbackLateCanCheck())fallbackLateQueue.clear();
    if(!fallbackLateCanDiscover())fallbackLateClearRoots();
    if(!fallbackLateQueue.size&&!fallbackLateRoots.length)return;
    const wait=Math.max(220,1200-(performance.now()-fallbackLastInteraction)+50);
    fallbackLateTimer=setTimeout(fallbackLateFlush,wait);
  }
  function fallbackLateFlush(){
    fallbackLateTimer=0;
    if(fallbackLifecycleStopped||document.hidden){fallbackLateClear();return;}
    fallbackLateSyncRoute();fallbackLateRefill();
    if(fallbackRecentlyInteracted()){fallbackLateSchedule();return;}
    fallbackLateDiscover();
    if(fallbackLateQueue.size&&fallbackLateCanCheck()){
      // Only plausible candidates pay the shared document guard/layout costs.
      // Zero-match feed churn never calls these predicates.
      const begin=performance.now();
      if(fallbackGuard()||!fallbackPageSafe()){fallbackLateClear();return;}
      let checks=0;
      for(const e of fallbackLateQueue){
        fallbackLateQueue.delete(e);
        if(!fallbackLateCanCheck())break;
        ++checks;++fallbackLateChecks;++fallbackLateStats.checks;
        if(e.isConnected&&!fallbackIntentProtect(e)&&fallbackLateSmall(e)){
          // Exact shipped selectors remain an initial-pass admission lane.
          // Avoid whole-document uniqueness queries on late generic matches.
          fallbackConsider(e,false);
        }
        if(checks>=4||performance.now()-begin>8)break;
      }
      fallbackLateStats.maxCheckMs=Math.max(fallbackLateStats.maxCheckMs,performance.now()-begin);
    }
    fallbackLateSchedule();
  }
  function fallbackLateIntake(records){
    ++fallbackLateStats.callbacks;
    if(fallbackLifecycleStopped||document.hidden||performance.now()<fallbackLateStart)return;
    fallbackLateSyncRoute();fallbackLateRefill();
    const begin=performance.now();
    if(begin<fallbackLateNextIntake||(!fallbackLateCanDiscover()&&!fallbackLateCanCheck())){++fallbackLateStats.dropped;return;}
    fallbackLateNextIntake=begin+120;
    // Initial construction uses direct-only probes; the existing bounded V10
    // intake still handles initial broad discovery. When subtree intake is
    // exhausted, reserve separate small direct probes for genuine late changes.
    const directOnly=performance.now()<fallbackDeadline&&!userClick&&!fallbackRecentlyInteracted()||!fallbackLateCanIntake();
    if(directOnly){if(!fallbackLateCanProbe()){++fallbackLateStats.dropped;return;}++fallbackLateProbes;++fallbackLateStats.probes;}
    else {++fallbackLateIntakes;++fallbackLateStats.intakes;}
    let roots=0;
    // Head/tail sampling bounds callback work even for one very large fragment
    // or thousands of MutationRecords. No retention of MutationRecord objects.
    for(let i=0;i<Math.min(records.length,directOnly?4:12)&&roots<(directOnly?4:12)&&performance.now()-begin<4;++i){
      const at=i%2===0?Math.floor(i/2):records.length-1-Math.floor(i/2),row=records[at];
      if(!row)continue;
      const target=row.target instanceof Element?row.target:row.target.parentElement;
      if(target){
        for(let a=target,j=0;a&&a!==document.body&&a!==document.documentElement&&j<3;a=a.parentElement,++j)
          fallbackLateOffer(a,row.type!=='childList');
      }
      for(let j=0;j<Math.min(row.addedNodes.length,directOnly?2:4)&&roots<(directOnly?4:12)&&performance.now()-begin<4;++j){
        const k=j%2===0?Math.floor(j/2):row.addedNodes.length-1-Math.floor(j/2);
        const e=row.addedNodes[k];if(!(e instanceof Element))continue;
        ++roots;
        if(directOnly){for(let a=e,j=0;a&&a!==document.body&&a!==document.documentElement&&j<3;a=a.parentElement,++j)fallbackLateOffer(a,true);}
        else fallbackLatePushRoot(e);
      }
    }
    fallbackLateStats.maxIntakeMs=Math.max(fallbackLateStats.maxIntakeMs,performance.now()-begin);
    fallbackLateSchedule();
  }
  function fallbackLateOnRoute(){
    if(fallbackLifecycleStopped||!fallbackLateSyncRoute()||document.hidden)return;
    fallbackLateRefill();
    // Sparse route-change discovery only; not an unbounded new page scan.
    if(fallbackLateCanDiscover()&&document.body)fallbackLatePushRoot(document.body);
    fallbackLateSchedule();
  }
  fallbackLateObserver=new MutationObserver(fallbackLateIntake);
  fallbackLateObserver.observe(document,{childList:true,characterData:true,subtree:true,attributes:true,
    attributeFilter:['class','id','href','src','aria-label','hidden','style']});
  window.addEventListener('popstate',fallbackLateOnRoute);
  window.addEventListener('hashchange',fallbackLateOnRoute);
  window.addEventListener('pageshow',fallbackLateOnRoute);
  try{window.navigation?.addEventListener('currententrychange',fallbackLateOnRoute);}catch{}
  function fallbackStopLifecycle(){
    fallbackLifecycleStopped=true;
    fallbackObserver?.disconnect();fallbackLateObserver?.disconnect();
    if(fallbackTimer)clearTimeout(fallbackTimer);
    if(fallbackLateTimer)clearTimeout(fallbackLateTimer);
    fallbackLateClear();fallbackRestoreOwned();
  }

})
