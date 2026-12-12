// Inspect rendered controls after the offline replay harness establishes its origin.
export async function audit(page) {
  const results = [];
  for (const [theme,width] of [["light",1280],["dark",375]]) {
    await page.setViewportSize({width,height:812});
    await page.selectOption("#theme",theme);
    await page.keyboard.press("Tab");
    const state = await page.evaluate(() => {
      const controls = [...document.querySelectorAll("button,select,input,summary,nav a")]
        .filter(e => e.getClientRects().length && !e.disabled);
      function luminance(rgb) {
        return rgb.match(/\d+/g).slice(0,3).reduce((sum,n,i)=>{
          const v=Number(n)/255;
          return sum + [0.2126,0.7152,0.0722][i]*(v<=0.04045?v/12.92:((v+0.055)/1.055)**2.4);
        },0);
      }
      const ratios = controls.filter(e=>e.matches("button,select")).map(e=>{
        const s=getComputedStyle(e);
        const a=luminance(s.borderTopColor), b=luminance(s.backgroundColor);
        return (Math.max(a,b)+0.05)/(Math.min(a,b)+0.05);
      });
      const focus=getComputedStyle(document.activeElement);
      return {
        border:Math.min(...ratios), count:controls.length,
        unlabeled:controls.filter(e=>!(e.getAttribute("aria-label")||e.labels?.length||e.innerText.trim())).length,
        missing:[...document.querySelectorAll("[aria-controls],[aria-describedby],[aria-labelledby]")]
          .flatMap(e=>["aria-controls","aria-describedby","aria-labelledby"].flatMap(k=>
            (e.getAttribute(k)||"").split(/\s+/).filter(id=>id&&!document.getElementById(id)))),
        small:controls.filter(e=>e.offsetHeight<24||e.offsetWidth<24).length,
        focus:focus.outlineStyle!=="none" && parseFloat(focus.outlineWidth)>=2,
        overflow:document.documentElement.scrollWidth>innerWidth,
        status:!!document.querySelector('[role="status"]'),
      };
    });
    results.push({theme,...state});
  }
  return results;
}

export function assertAudit(results) {
  for (const r of results) {
    if (r.count < 12 || !Number.isFinite(r.border) || r.border < 3 ||
        r.unlabeled || r.small || r.missing.length || r.overflow || !r.focus || !r.status) {
      throw Error(JSON.stringify(r));
    }
  }
}
