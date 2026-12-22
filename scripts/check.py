from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch()
 p=b.new_page(viewport={'width':1360,'height':900})
 p.on('pageerror',lambda e:print(e))
 root=Path('docs') if Path('docs/index.html').exists() else Path('site/dist')
 p.goto((root/'index.html').resolve().as_uri())
 assert not (root/'report.pdf').exists() and p.locator('a[download][href*=pdf]').count()==0
 p.wait_for_timeout(500)
 p.screenshot(path='/tmp/atlas.png')
 p.set_default_timeout(3000)
 for t in ['Вакансии','Зарплаты','Объекты']:
  p.get_by_text(t,exact=True).first.click()
  p.select_option('#city',label='Казань')
  print(p.inner_text('#total'))
  p.click('#reset')
 p.fill('#query','магнит')
 p.click('#total')
 p.locator('#list button').first.click()
 print(p.inner_text('.leaflet-popup-content')[:120])
 p.set_viewport_size({'width':390,'height':820})
 p.reload()
 print(p.evaluate('document.body.scrollWidth'))
 b.close()
