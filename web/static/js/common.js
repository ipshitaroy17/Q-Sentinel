export const $ = selector => document.querySelector(selector);
export const $$ = selector => [...document.querySelectorAll(selector)];
export const RM = matchMedia('(prefers-reduced-motion: reduce)').matches;

export async function api(path, body, method = body === undefined ? 'GET' : 'POST') {
  let response;
  try {
    response = await fetch(path, {
      method, credentials: 'same-origin',
      headers: method === 'GET' ? {} : {'Content-Type': 'application/json', 'X-QSentinel-Action': '1'},
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw Error('The local server is unavailable. Check the Uvicorn terminal and retry.');
  }
  if (response.status === 204) return null;
  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = Error(result.error?.message || 'This request could not be completed.');
    error.code = result.error?.code;
    throw error;
  }
  return result;
}

export function toast(message) {
  const node = $('#toast');
  node.textContent = message;
  node.classList.add('on');
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => node.classList.remove('on'), 2800);
}

export function reveal() {
  const nodes = $$('.reveal');
  if (RM || !('IntersectionObserver' in window)) {
    nodes.forEach(node => node.classList.add('in'));
    return;
  }
  const observer = new IntersectionObserver(entries => {
    entries.filter(entry => entry.isIntersecting).forEach(({target}) => {
      target.classList.add('in');
      observer.unobserve(target);
    });
  }, {threshold: 0.08});
  nodes.forEach(node => observer.observe(node));
}

const menu = $('.mb');
if (menu) {
  const nav = $('#nv');
  const toggle = open => {
    nav.classList.toggle('open', open);
    menu.setAttribute('aria-expanded', String(open));
  };
  menu.onclick = () => toggle(!nav.classList.contains('open'));
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && nav.classList.contains('open')) {
      toggle(false);
      menu.focus();
    }
  });
}
const decorations=$$('svg').filter(svg=>svg.querySelector('animateMotion, animateTransform, animate'));
const visible=new Set();
function syncMotion(){
  document.body.classList.toggle('motion-paused',document.hidden);
  for(const svg of decorations){
    if(RM||document.hidden||!visible.has(svg))svg.pauseAnimations?.();
    else svg.unpauseAnimations?.();
  }
}
if('IntersectionObserver' in window){
  const observer=new IntersectionObserver(entries=>{
    for(const entry of entries){if(entry.isIntersecting)visible.add(entry.target);else visible.delete(entry.target);}
    syncMotion();
  });
  decorations.forEach(svg=>observer.observe(svg));
}else decorations.forEach(svg=>visible.add(svg));
document.addEventListener('visibilitychange',syncMotion);
syncMotion();
