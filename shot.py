"""Screenshot a URL at 1440 and 390; print console errors and scrollWidth."""
import sys, asyncio
from playwright.async_api import async_playwright
url, tag = sys.argv[1], sys.argv[2]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w in (1440, 390):
            pg = await b.new_page(viewport={"width": w, "height": 900})
            errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(url, wait_until="load", timeout=60000)
            await pg.wait_for_timeout(2500)
            sw = await pg.evaluate("document.documentElement.scrollWidth")
            wide = await pg.evaluate("""() => [...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > window.innerWidth + 1 && getComputedStyle(e).position !== 'fixed').slice(0,5).map(e => e.tagName + '.' + e.className + ' ' + Math.round(e.getBoundingClientRect().right))""")
            await pg.screenshot(path=f"shots/{tag}_{w}.png", full_page=True)
            await pg.screenshot(path=f"shots/{tag}_{w}_top.png")
            print(w, "scrollWidth", sw, "errors", errs[:5], "overflowing", wide)
        await b.close()
asyncio.run(main())
