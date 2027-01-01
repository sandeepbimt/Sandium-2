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
    const guards = document.querySelectorAll('dialog[open],[aria-modal="true"],[role="alertdialog"]');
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
  function collapseCompactGraphicCTA(e,article,early) {
    if(!safeCompactGraphicCTA(e,article))return;
    if(early&&!paintAlready()){mark(e,'a','cta');return;}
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
      if(!row.c.isConnected||['top','width','height'].some(k=>Math.abs(r[k]-row.r[k])>1.1)||s.visibility!=='visible'||s.display==='none'||r.left<Math.min(0,row.r.left)-1||r.right>Math.max(innerWidth,row.r.right)+1)stable=false;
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
    if (marked.size >= 12 || visited.has(e) || e.hasAttribute(marker)) return;
    if (Array.from(marked.keys()).some(m => m.contains(e) || e.contains(m))) return;
    const value = nonce + '-' + mode;
    const watch = new MutationObserver(() => restore(e));
    const video = k === 'video' ? e.querySelector('video') : null;
    const restoreFn = () => restore(e);
    visited.add(e);
    e.setAttribute(marker, value);
    marked.set(e, {value, watch, video, restore: restoreFn});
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
    }
  }
  for (const type of ['pointerdown','click','keydown','focusin'])
    document.addEventListener(type, onInteraction, {capture:true, passive:true});
  document.addEventListener('fullscreenchange', () => {
    if (document.fullscreenElement) {
      for (const e of Array.from(marked.keys())) restore(e);
      for (const e of Array.from(reservations.keys())) reserveRestore(e);
    }
  });
  // A later scroll lock/permission or access state invalidates our work.
  // Only two roots watched, no permanent whole-page mutation observer.
  const guard = new MutationObserver(() => {
    if ((marked.size || reservations.size) && hasAccessGuard()) {
      for (const e of Array.from(marked.keys())) restore(e);
      for (const e of Array.from(reservations.keys())) reserveRestore(e);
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
        if (k === 'cta') {
          if(compactGraphicCopy(e)) {if(article)collapseCompactGraphicCTA(e,article,allowCards);}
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
  document.addEventListener('scroll', event => {
    if (!event.isTrusted || scrollScanDone) return;
    scrollScanDone = true;
    requestAnimationFrame(() => scan(false));
  }, {once:true, passive:true, capture:true});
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
  setTimeout(stopObserving, 6000);
})
