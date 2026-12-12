# Tests « Une histoire » en mode démo : verrou (date piège + visage) et décor photo.
# Les photos de test ne sont PAS dans le dépôt : PHOTOS=/chemin/vers/dossier (p1.jpg p2.jpg p3.jpg selfie.jpg autre.jpg)
import asyncio,subprocess,time,sys,os,shutil,tempfile,json
from playwright.async_api import async_playwright
racine=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));PH=os.environ.get('PHOTOS','/home/claude/uhtest')
site=tempfile.mkdtemp()
for f in ['index.html','sw.js','manifest.webmanifest','icon-192.png','icon-512.png']: shutil.copy(os.path.join(racine,f),site)
shutil.copytree(os.path.join(racine,'ia'),os.path.join(site,'ia'))
import re;_s=open(os.path.join(site,'index.html'),encoding='utf-8').read()
open(os.path.join(site,'index.html'),'w',encoding='utf-8').write(re.sub(r'apiKey: "[^"]*"','apiKey: "A_REMPLIR"',_s,count=1))
for f in ['p1.jpg','p2.jpg','p3.jpg','selfie.jpg','autre.jpg']: shutil.copy(os.path.join(PH,f),site)
srv=subprocess.Popen([sys.executable,'-m','http.server','8766','-d',site],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
res=[];t=lambda n,c:(res.append(bool(c)),print(('✔ ' if c else '✘ ')+n))
BUREAU=os.environ.get('BUREAU')
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-unsafe-swiftshader'])
    async def contexte():
      return await b.new_context(**({'viewport':{'width':1280,'height':860}} if BUREAU else {'viewport':{'width':390,'height':844},'is_mobile':True,'has_touch':True}))
    errs=[]
    # A) sans décor : seule la question piège
    ctx=await contexte();pg=await ctx.new_page();pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.goto('http://localhost:8766/index.html');await pg.wait_for_timeout(2500)
    t('verrou affiché avec la question piège',await pg.is_visible('#verrou') and "date d'anniversaire" in (await pg.text_content('#vQuestion')))
    t('sans photos du décor : pas de bouton visage',not await pg.is_visible('#vVisage'))
    t('« Une autre question » masqué (une seule question)',not await pg.is_visible('#vAutre'))
    await pg.fill('#vRep','14/07/2005');await pg.click('#vForm button');await pg.wait_for_timeout(700)
    t('mauvaise date refusée',await pg.is_visible('#verrou') and 'pas ça' in (await pg.text_content('#vErreur')))
    for rep in ['18 février 2007','18/02/2007']:
      pass
    await pg.fill('#vRep','18/02/2007');await pg.click('#vForm button');await pg.wait_for_timeout(700)
    t('sa propre date (18/02/2007) refusée pour Gillio',await pg.is_visible('#verrou'))
    await pg.fill('#vRep','8 avril');await pg.click('#vForm button');await pg.wait_for_timeout(1500)
    t('« 8 avril » (date de Richmine) ouvre l\'appli',not await pg.is_visible('#verrou') and await pg.is_visible('#appli'))
    # décor via le menu
    await pg.click('#menuBtn');await pg.click('#mDecor');await pg.wait_for_timeout(300)
    t('menu → Photos du décor',await pg.is_visible('#decorFeuille'))
    await pg.set_input_files('#decorFichiers',[os.path.join(site,f) for f in ['p1.jpg','p2.jpg','p3.jpg']]);await pg.wait_for_timeout(2500)
    t('3 photos ajoutées au décor',await pg.locator('#decorGrille img').count()==3 and await pg.locator('#decor img').count()==3)
    await pg.click('#decorFeuille',position={'x':10,'y':10});await pg.wait_for_timeout(2800)
    t('photos visibles en fond (une à la fois)',await pg.locator('#decor img.vue').count()==1 and 'on' in (await pg.get_attribute('#decor','class')))
    await pg.screenshot(path='/tmp/uh-appli.png')
    await ctx.close()
    for nom,rep in [('08/04','08/04'),('08/04/2006','08/04/2006'),('8 Avril','8 Avril')]:
      ctx=await contexte();pg=await ctx.new_page();await pg.goto('http://localhost:8766/index.html');await pg.wait_for_timeout(2000)
      await pg.fill('#vRep',rep);await pg.click('#vForm button');await pg.wait_for_timeout(1300)
      t(f'« {nom} » ouvre l\'appli',not await pg.is_visible('#verrou'));await ctx.close()
    # B) avec décor : reconnaissance du visage
    ctx=await contexte();pg=await ctx.new_page();pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.add_init_script("sessionStorage.setItem('uh-decor-demo',JSON.stringify(['p1.jpg','p2.jpg','p3.jpg']))")
    await pg.goto('http://localhost:8766/index.html');await pg.wait_for_timeout(3500)
    t('verrou immersif : photos en fond + bouton visage',await pg.is_visible('#vVisage') and await pg.locator('#decor img.vue').count()==1)
    await pg.screenshot(path='/tmp/uh-verrou.png')
    await pg.set_input_files('#vPhoto',os.path.join(site,'autre.jpg'))
    await pg.wait_for_function("()=>/familier|vois pas|pas pu|pas encore/.test(document.querySelector('#vVisageEtat').textContent)",timeout=180000)
    t('autre visage refusé',await pg.is_visible('#verrou') and 'familier' in (await pg.text_content('#vVisageEtat')))
    t('empreintes de référence gardées sur le téléphone',await pg.evaluate("JSON.parse(localStorage.getItem('uh-visage-ref')).d.length")==3)
    await pg.set_input_files('#vPhoto',os.path.join(site,'selfie.jpg'))
    await pg.wait_for_function("()=>document.querySelector('#verrou').classList.contains('cache')||/familier|vois pas/.test(document.querySelector('#vVisageEtat').textContent)",timeout=180000)
    t('selfie de Richmine reconnu → appli ouverte',await pg.is_visible('#appli') and not await pg.is_visible('#verrou'))
    await pg.screenshot(path='/tmp/uh-ouverte.png')
    await ctx.close()
    t('aucune erreur JavaScript',not errs);[print('  ',e) for e in errs]
    await b.close()
asyncio.run(main());srv.terminate()
print(f"{sum(res)} réussis, {len(res)-sum(res)} échoués")
